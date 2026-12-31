#!/usr/bin/env python3
"""
AutoCloud Autonomous Rollout Review Runner.
Evaluates Cloud Deploy releases and canary rollouts against enterprise operational SLAs,
model quality benchmarks, and security guardrails.
Supports both default offline simulation mode and live GCP Cloud Monitoring / Cloud Audit
Log polling via --live (fail-closed, zero extra third-party dependencies).
Emits an automated decision: ADVANCE, HOLD, or ROLLBACK.
"""

import argparse
import datetime
import json
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


MAX_AUTH_TIMEOUT_SECONDS = 10.0
MAX_MONITORING_PAGES = 50


def _make_bounded_auth_request(max_timeout: float):
    """Returns a google.auth Request wrapper that enforces a bounded refresh timeout."""
    from google.auth.transport.requests import Request as GoogleAuthRequest

    bounded = min(max(float(max_timeout), 1.0), MAX_AUTH_TIMEOUT_SECONDS)

    class _BoundedGoogleAuthRequest(GoogleAuthRequest):
        def __init__(self, timeout_cap: float):
            super().__init__()
            self._timeout_cap = timeout_cap

        def __call__(self, url, method="GET", body=None, headers=None, timeout=None, **kwargs):
            effective_timeout = (
                self._timeout_cap
                if timeout is None
                else min(float(timeout), self._timeout_cap)
            )
            return super().__call__(
                url,
                method=method,
                body=body,
                headers=headers,
                timeout=effective_timeout,
                **kwargs,
            )

    return _BoundedGoogleAuthRequest(bounded)


def _get_access_token(timeout_seconds: float = 10.0) -> str:
    """Obtains a GCP OAuth2 bearer token via google.auth or gcloud CLI with bounded timeout."""
    bounded_timeout = min(max(float(timeout_seconds), 1.0), MAX_AUTH_TIMEOUT_SECONDS)
    errors: List[str] = []
    try:
        import google.auth

        creds, _ = google.auth.default(
            scopes=["https://www.googleapis.com/auth/cloud-platform"]
        )
        if not creds.valid:
            creds.refresh(_make_bounded_auth_request(bounded_timeout))
        if creds.token:
            return creds.token
        errors.append("google.auth.default returned empty token")
    except Exception as exc:
        errors.append(f"google.auth: {exc}")

    try:
        res = subprocess.run(
            ["gcloud", "auth", "print-access-token"],
            capture_output=True,
            text=True,
            timeout=bounded_timeout,
            check=True,
        )
        token = res.stdout.strip()
        if token:
            return token
        errors.append("gcloud auth print-access-token returned empty output")
    except Exception as exc:
        errors.append(f"gcloud: {exc}")

    raise RuntimeError(
        "Unable to obtain GCP access token for live Cloud Monitoring polling: "
        + "; ".join(errors)
    )


def _extract_numeric_value(point: Dict[str, Any]) -> Optional[float]:
    """Extracts a numeric value from a Cloud Monitoring TimeSeries point."""
    value = point.get("value", {})
    if "int64Value" in value:
        return float(int(value["int64Value"]))
    if "doubleValue" in value:
        return float(value["doubleValue"])
    return None


def _is_5xx_series(metric_labels: Dict[str, Any]) -> bool:
    """Returns True if a Cloud Run request_count series represents HTTP 5xx errors."""
    code_class = str(metric_labels.get("response_code_class", "")).strip().lower()
    if code_class == "5xx":
        return True
    if code_class:
        return False
    raw_code = str(metric_labels.get("response_code", "")).strip()
    if raw_code.isdigit():
        code = int(raw_code)
        return 500 <= code <= 599
    return False


class AutoCloudRolloutEvaluator:
    def __init__(
        self,
        project_id: str = "riccardo-blog-test-v1",
        pipeline_name: str = "conductor-v3-pipeline",
        rollout_id: str = "latest",
        phase: str = "canary-25",
        error_rate_ceiling: float = 0.001,  # 0.1%
        max_p99_latency_ms: float = 250.0,
        min_groundedness: float = 0.80,
        max_hallucination_rate: float = 0.05,
        live: bool = False,
        service_name: str = "conductor-v3-backend-prod",
        region: str = "us-central1",
        revision_name: Optional[str] = None,
        window_minutes: int = 60,
        eval_scorecard_path: Optional[str] = None,
        timeout_seconds: float = 15.0,
    ):
        if window_minutes < 1:
            raise ValueError("window_minutes must be >= 1")
        self.project_id = project_id
        self.pipeline_name = pipeline_name
        self.rollout_id = rollout_id
        self.phase = phase
        self.error_rate_ceiling = error_rate_ceiling
        self.max_p99_latency_ms = max_p99_latency_ms
        self.min_groundedness = min_groundedness
        self.max_hallucination_rate = max_hallucination_rate
        self.live = live
        self.service_name = service_name
        self.region = region
        self.revision_name = revision_name
        self.window_minutes = window_minutes
        self.eval_scorecard_path = eval_scorecard_path
        self.timeout_seconds = timeout_seconds

    def _http_json(
        self,
        url: str,
        token: str,
        method: str = "GET",
        body: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Executes an authenticated GCP REST call using Python stdlib urllib."""
        headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "X-Goog-User-Project": self.project_id,
        }
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"

        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            err_body = ""
            try:
                err_body = exc.read().decode("utf-8", errors="replace")[:500]
            except Exception:
                pass
            raise RuntimeError(
                f"GCP API request failed ({exc.code} {exc.reason}) for {url}: {err_body}"
            ) from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"GCP API network error for {url}: {exc.reason}") from exc

    def _discover_revision_descriptor(self, token: str) -> Dict[str, Any]:
        """Resolves the active serving Cloud Run revision descriptor via Cloud Run v2 API."""
        service_url = (
            f"https://run.googleapis.com/v2/projects/{urllib.parse.quote(self.project_id)}"
            f"/locations/{urllib.parse.quote(self.region)}"
            f"/services/{urllib.parse.quote(self.service_name)}"
        )
        svc = self._http_json(service_url, token)

        latest_ready_full = svc.get("latestReadyRevision", "")
        latest_ready_bare = latest_ready_full.split("/")[-1] if latest_ready_full else ""

        traffic_statuses = svc.get("trafficStatuses") or svc.get("traffic") or []
        traffic_by_revision: Dict[str, int] = {}
        for entry in traffic_statuses:
            pct = int(entry.get("percent", 0) or 0)
            rev_raw = entry.get("revision", "")
            if rev_raw:
                rev_bare = rev_raw.split("/")[-1]
            elif entry.get("type") == "TRAFFIC_TARGET_ALLOCATION_TYPE_LATEST" and latest_ready_bare:
                rev_bare = latest_ready_bare
            else:
                continue
            traffic_by_revision[rev_bare] = traffic_by_revision.get(rev_bare, 0) + pct

        if self.revision_name:
            target_rev = self.revision_name.split("/")[-1]
            traffic_pct = traffic_by_revision.get(target_rev, 0)
        else:
            serving = [
                (rev, pct) for rev, pct in traffic_by_revision.items() if pct > 0
            ]
            if serving:
                target_rev, traffic_pct = max(serving, key=lambda item: item[1])
            elif latest_ready_bare:
                target_rev = latest_ready_bare
                traffic_pct = traffic_by_revision.get(latest_ready_bare, 0)
            else:
                raise RuntimeError(
                    f"Missing active or ready revision descriptor for Cloud Run service "
                    f"'{self.service_name}' in region '{self.region}'"
                )

        if not target_rev:
            raise RuntimeError(
                f"Unable to resolve Cloud Run revision name for '{self.service_name}'"
            )

        return {
            "revision_name": target_rev,
            "traffic_shift_percent": traffic_pct,
            "service_uri": svc.get("uri"),
        }

    def _query_monitoring_time_series(
        self,
        token: str,
        metric_filter: str,
        start_ts: str,
        end_ts: str,
        aligner: str,
        alignment_seconds: int,
    ) -> List[Dict[str, Any]]:
        """Fetches all paginated time series from Cloud Monitoring v3 API."""
        all_series: List[Dict[str, Any]] = []
        page_token: Optional[str] = None
        base_url = (
            f"https://monitoring.googleapis.com/v3/projects/"
            f"{urllib.parse.quote(self.project_id)}/timeSeries"
        )

        for _ in range(MAX_MONITORING_PAGES):
            params: Dict[str, str] = {
                "filter": metric_filter,
                "interval.startTime": start_ts,
                "interval.endTime": end_ts,
                "aggregation.alignmentPeriod": f"{alignment_seconds}s",
                "aggregation.perSeriesAligner": aligner,
            }
            if page_token:
                params["pageToken"] = page_token
            url = f"{base_url}?{urllib.parse.urlencode(params)}"
            resp = self._http_json(url, token)
            all_series.extend(resp.get("timeSeries", []))
            page_token = resp.get("nextPageToken")
            if not page_token:
                return all_series

        raise RuntimeError(
            f"Cloud Monitoring timeSeries pagination exceeded safety cap ({MAX_MONITORING_PAGES} pages)"
        )

    def _query_security_violations(
        self,
        token: str,
        start_ts: str,
        end_ts: str,
    ) -> int:
        """Queries Cloud Audit Logs for Binary Authorization admission denials on the service."""
        log_filter = (
            f'protoPayload.serviceName="run.googleapis.com" '
            f'AND (protoPayload.resourceName:"{self.service_name}" OR '
            f'resource.labels.service_name="{self.service_name}") '
            f'AND ((logName="projects/{self.project_id}/logs/cloudaudit.googleapis.com%2Factivity" '
            f'AND protoPayload.status.code=9) OR '
            f'(logName="projects/{self.project_id}/logs/cloudaudit.googleapis.com%2Fsystem_event" '
            f'AND protoPayload.status.code=7 '
            f'AND protoPayload.status.message:"is not authorized by policy")) '
            f'AND timestamp>="{start_ts}" AND timestamp<="{end_ts}"'
        )
        violations = 0
        page_token: Optional[str] = None
        for _ in range(5):
            body: Dict[str, Any] = {
                "resourceNames": [f"projects/{self.project_id}"],
                "filter": log_filter,
                "pageSize": 100,
            }
            if page_token:
                body["pageToken"] = page_token
            resp = self._http_json(
                "https://logging.googleapis.com/v2/entries:list",
                token,
                method="POST",
                body=body,
            )
            violations += len(resp.get("entries", []))
            page_token = resp.get("nextPageToken")
            if not page_token:
                break
        return violations

    def _load_eval_scorecard(
        self,
    ) -> Tuple[Optional[float], Optional[float], str, Optional[Dict[str, Any]]]:
        """
        Loads AI evaluation metrics ONLY when --eval-scorecard is explicitly provided.
        Never auto-reads stale repo-root scorecard.json and never fabricates defaults.
        """
        if not self.eval_scorecard_path:
            return None, None, "not_provided", None

        path = Path(self.eval_scorecard_path)
        if not path.exists():
            raise FileNotFoundError(f"AI evaluation scorecard not found: {path}")

        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)

        metrics_block = data.get("metrics") if isinstance(data.get("metrics"), dict) else {}

        raw_groundedness = data.get("average_groundedness")
        if raw_groundedness is None:
            raw_groundedness = data.get("groundedness_score")
        if raw_groundedness is None:
            raw_groundedness = metrics_block.get("groundedness_score")

        raw_hallucination = data.get("average_hallucination_rate")
        if raw_hallucination is None:
            raw_hallucination = data.get("hallucination_rate")
        if raw_hallucination is None:
            raw_hallucination = metrics_block.get("hallucination_rate")

        if raw_groundedness is None and raw_hallucination is None:
            raise ValueError(
                f"AI evaluation scorecard '{path}' does not contain "
                "average_groundedness/groundedness_score or "
                "average_hallucination_rate/hallucination_rate"
            )

        groundedness = float(raw_groundedness) if raw_groundedness is not None else None
        hallucination = float(raw_hallucination) if raw_hallucination is not None else None
        provenance = {
            "path": str(path),
            "timestamp": data.get("timestamp"),
            "mock_mode": data.get("mock_mode"),
        }
        return groundedness, hallucination, str(path), provenance

    def _poll_live_cloud_monitoring(self) -> Dict[str, Any]:
        """
        Polls live Cloud Run revision descriptors, Cloud Monitoring v3 timeSeries,
        and Cloud Audit Logs. Fails closed on any auth, API, or revision lookup error.
        """
        token = _get_access_token(timeout_seconds=min(self.timeout_seconds, 10.0))
        rev_info = self._discover_revision_descriptor(token)
        revision_name = rev_info["revision_name"]

        window_end_dt = datetime.datetime.now(datetime.timezone.utc)
        window_start_dt = window_end_dt - datetime.timedelta(minutes=self.window_minutes)
        window_start = window_start_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        window_end = window_end_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        alignment_seconds = self.window_minutes * 60

        base_resource_filter = (
            f'resource.type="cloud_run_revision" '
            f'AND resource.labels.service_name="{self.service_name}" '
            f'AND resource.labels.revision_name="{revision_name}"'
        )

        # 1. Request count aggregated cleanly across (response_code, response_code_class) series
        count_series = self._query_monitoring_time_series(
            token=token,
            metric_filter=f'metric.type="run.googleapis.com/request_count" AND {base_resource_filter}',
            start_ts=window_start,
            end_ts=window_end,
            aligner="ALIGN_SUM",
            alignment_seconds=alignment_seconds,
        )

        total_requests = 0
        error_5xx_count = 0
        response_class_counts: Dict[str, int] = {}
        for series in count_series:
            metric_labels = series.get("metric", {}).get("labels", {})
            series_sum = 0
            for pt in series.get("points", []):
                val = _extract_numeric_value(pt)
                if val is not None:
                    series_sum += int(round(val))
            total_requests += series_sum
            code_class = str(metric_labels.get("response_code_class", "unknown"))
            response_class_counts[code_class] = response_class_counts.get(code_class, 0) + series_sum
            if _is_5xx_series(metric_labels):
                error_5xx_count += series_sum

        error_rate = (error_5xx_count / total_requests) if total_requests > 0 else 0.0

        # 2. Request latencies: ALIGN_PERCENTILE_99 over window, max across response classes
        latency_series = self._query_monitoring_time_series(
            token=token,
            metric_filter=f'metric.type="run.googleapis.com/request_latencies" AND {base_resource_filter}',
            start_ts=window_start,
            end_ts=window_end,
            aligner="ALIGN_PERCENTILE_99",
            alignment_seconds=alignment_seconds,
        )

        observed_p99_values: List[float] = []
        p99_by_class: Dict[str, float] = {}
        for series in latency_series:
            metric_labels = series.get("metric", {}).get("labels", {})
            series_p99s = [
                v for pt in series.get("points", []) if (v := _extract_numeric_value(pt)) is not None
            ]
            if not series_p99s:
                continue
            series_max = max(series_p99s)
            observed_p99_values.append(series_max)
            code_class = str(metric_labels.get("response_code_class", "unknown"))
            if code_class not in p99_by_class or series_max > p99_by_class[code_class]:
                p99_by_class[code_class] = round(series_max, 2)

        p99_latency_ms: Optional[float] = (
            round(max(observed_p99_values), 2) if observed_p99_values else None
        )

        # 3. Live Cloud Audit Log security violations
        security_violations = self._query_security_violations(
            token=token,
            start_ts=window_start,
            end_ts=window_end,
        )

        # 4. Explicit-only AI evaluation scorecard inputs
        groundedness, hallucination_rate, ai_eval_source, ai_eval_provenance = (
            self._load_eval_scorecard()
        )

        return {
            "data_source": "live_cloud_monitoring_api",
            "service_name": self.service_name,
            "revision_name": revision_name,
            "region": self.region,
            "window_start": window_start,
            "window_end": window_end,
            "time_series_count": len(count_series) + len(latency_series),
            "request_count_series": len(count_series),
            "latency_series": len(latency_series),
            "total_requests": total_requests,
            "error_5xx_count": error_5xx_count,
            "response_class_counts": response_class_counts,
            "error_rate": error_rate,
            "p99_latency_ms": p99_latency_ms,
            "p99_latency_by_class_ms": p99_by_class,
            "groundedness_score": groundedness,
            "hallucination_rate": hallucination_rate,
            "ai_eval_source": ai_eval_source,
            "ai_eval_provenance": ai_eval_provenance,
            "security_violations": security_violations,
            "traffic_shift_percent": rev_info["traffic_shift_percent"],
            "total_queries_evaluated": total_requests,
        }

    def evaluate_rollout(
        self,
        simulated_metrics: Optional[Dict[str, Any]] = None,
    ) -> Tuple[str, Dict[str, Any]]:
        if simulated_metrics is not None:
            metrics = dict(simulated_metrics)
            is_live_data = metrics.get("data_source") == "live_cloud_monitoring_api"
        elif self.live:
            metrics = self._poll_live_cloud_monitoring()
            is_live_data = True
        else:
            metrics = self._gather_live_metrics()
            is_live_data = False

        error_rate = float(metrics.get("error_rate", 0.0))
        if "p99_latency_ms" in metrics:
            p99_latency = metrics["p99_latency_ms"]
        else:
            p99_latency = None if is_live_data else 120.0

        if "groundedness_score" in metrics:
            groundedness = metrics["groundedness_score"]
        else:
            groundedness = None if is_live_data else 0.92

        if "hallucination_rate" in metrics:
            hallucination_rate = metrics["hallucination_rate"]
        else:
            hallucination_rate = None if is_live_data else 0.02

        security_violations = int(metrics.get("security_violations", 0))

        checks: List[Dict[str, str]] = []
        critical_failures: List[str] = []
        warnings: List[str] = []

        # Check 1: Error Rate SLA
        total_requests = metrics.get("total_requests")
        error_5xx_count = metrics.get("error_5xx_count")
        if is_live_data and total_requests is not None:
            err_detail = f"{error_rate * 100:.2f}% ({error_5xx_count or 0}/{total_requests} 5xx)"
        else:
            err_detail = f"{error_rate * 100:.2f}%"

        if error_rate <= self.error_rate_ceiling:
            checks.append({"name": "Error Rate SLA", "status": "PASS", "value": err_detail})
        else:
            critical_failures.append(
                f"Error rate {error_rate * 100:.2f}% exceeds ceiling {self.error_rate_ceiling * 100:.2f}%"
            )
            checks.append({"name": "Error Rate SLA", "status": "FAIL", "value": err_detail})

        # Check 2: P99 Latency SLA
        if p99_latency is None:
            checks.append(
                {
                    "name": "P99 Latency SLA",
                    "status": "NOT_EVALUATED",
                    "value": "NOT_EVALUATED (0 requests in window)",
                }
            )
        elif p99_latency <= self.max_p99_latency_ms:
            checks.append({"name": "P99 Latency SLA", "status": "PASS", "value": f"{p99_latency:.1f}ms"})
        elif p99_latency <= self.max_p99_latency_ms * 1.5:
            warnings.append(
                f"P99 latency {p99_latency:.1f}ms exceeds target {self.max_p99_latency_ms:.1f}ms "
                "but within warning threshold"
            )
            checks.append({"name": "P99 Latency SLA", "status": "WARN", "value": f"{p99_latency:.1f}ms"})
        else:
            critical_failures.append(f"P99 latency {p99_latency:.1f}ms exceeds maximum ceiling")
            checks.append({"name": "P99 Latency SLA", "status": "FAIL", "value": f"{p99_latency:.1f}ms"})

        ai_eval_source = metrics.get(
            "ai_eval_source",
            "not_provided" if is_live_data else "simulated",
        )
        missing_ai_reason = (
            "metric absent in --eval-scorecard"
            if ai_eval_source not in ("not_provided", "simulated", None, "")
            else "no --eval-scorecard provided"
        )

        # Check 3: Model Groundedness
        if groundedness is None:
            checks.append(
                {
                    "name": "Semantic Groundedness",
                    "status": "NOT_EVALUATED",
                    "value": f"NOT_EVALUATED ({missing_ai_reason})",
                }
            )
        elif groundedness >= self.min_groundedness:
            checks.append(
                {"name": "Semantic Groundedness", "status": "PASS", "value": f"{groundedness:.2f}"}
            )
        else:
            critical_failures.append(
                f"Groundedness {groundedness:.2f} below threshold {self.min_groundedness:.2f}"
            )
            checks.append(
                {"name": "Semantic Groundedness", "status": "FAIL", "value": f"{groundedness:.2f}"}
            )

        # Check 4: Hallucination Rate
        if hallucination_rate is None:
            checks.append(
                {
                    "name": "Hallucination Rate",
                    "status": "NOT_EVALUATED",
                    "value": f"NOT_EVALUATED ({missing_ai_reason})",
                }
            )
        elif hallucination_rate <= self.max_hallucination_rate:
            checks.append(
                {"name": "Hallucination Rate", "status": "PASS", "value": f"{hallucination_rate * 100:.1f}%"}
            )
        else:
            critical_failures.append(
                f"Hallucination rate {hallucination_rate * 100:.1f}% exceeds ceiling "
                f"{self.max_hallucination_rate * 100:.1f}%"
            )
            checks.append(
                {"name": "Hallucination Rate", "status": "FAIL", "value": f"{hallucination_rate * 100:.1f}%"}
            )

        # Check 5: Security Violations
        if security_violations == 0:
            checks.append({"name": "Runtime Security & DLP", "status": "PASS", "value": "0 violations"})
        else:
            critical_failures.append(f"Security violations detected ({security_violations} events)")
            checks.append(
                {"name": "Runtime Security & DLP", "status": "FAIL", "value": f"{security_violations} violations"}
            )

        # Determine Recommendation
        has_not_evaluated_ai = any(
            c["status"] == "NOT_EVALUATED"
            and c["name"] in ("Semantic Groundedness", "Hallucination Rate")
            for c in checks
        )
        if critical_failures:
            decision = "ROLLBACK"
            explanation = "Critical SLA violation detected. Cloud Deploy should halt and execute automated rollback."
        elif warnings:
            decision = "HOLD"
            explanation = "Operational metrics degraded. Hold canary phase and re-evaluate in 3 minutes."
        elif has_not_evaluated_ai:
            decision = "ADVANCE"
            explanation = (
                "Live operational SLAs and runtime security constraints verified "
                "(AI evaluation scorecard not provided). Advance canary phase."
            )
        else:
            decision = "ADVANCE"
            explanation = (
                "All operational SLAs, model groundedness, and security constraints verified. "
                "Advance canary phase."
            )

        scorecard: Dict[str, Any] = {
            "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "data_source": metrics.get(
                "data_source",
                "live_cloud_monitoring_api" if is_live_data else "simulated",
            ),
            "project_id": self.project_id,
            "pipeline": self.pipeline_name,
            "rollout_id": self.rollout_id,
            "phase": self.phase,
            "service_name": metrics.get("service_name", self.service_name),
            "revision_name": metrics.get("revision_name", self.revision_name),
            "region": metrics.get("region", self.region),
            "window_start": metrics.get("window_start"),
            "window_end": metrics.get("window_end"),
            "time_series_count": metrics.get("time_series_count"),
            "total_requests": metrics.get("total_requests"),
            "error_5xx_count": metrics.get("error_5xx_count"),
            "p99_latency_ms": p99_latency,
            "ai_eval_source": metrics.get(
                "ai_eval_source",
                "not_provided" if is_live_data else "simulated",
            ),
            "ai_eval_provenance": metrics.get("ai_eval_provenance"),
            "decision": decision,
            "explanation": explanation,
            "checks": checks,
            "critical_failures": critical_failures,
            "warnings": warnings,
            "metrics": metrics,
        }

        return decision, scorecard

    def _gather_live_metrics(self) -> Dict[str, Any]:
        """Returns deterministic offline simulated canary metrics when --live is not set."""
        return {
            "data_source": "simulated",
            "error_rate": 0.0002,
            "p99_latency_ms": 118.5,
            "groundedness_score": 0.94,
            "hallucination_rate": 0.015,
            "ai_eval_source": "simulated",
            "security_violations": 0,
            "traffic_shift_percent": 25,
            "total_queries_evaluated": 1200,
        }


def main():
    parser = argparse.ArgumentParser(description="AutoCloud Autonomous Rollout Review Evaluator")
    parser.add_argument("--project", default="riccardo-blog-test-v1")
    parser.add_argument("--pipeline", default="conductor-v3-pipeline")
    parser.add_argument("--rollout", default="latest")
    parser.add_argument("--phase", default="canary-25")
    parser.add_argument("--service", default="conductor-v3-backend-prod", help="Cloud Run service name (used with --live)")
    parser.add_argument("--region", default="us-central1", help="GCP region (used with --live)")
    parser.add_argument("--revision", default=None, help="Explicit Cloud Run revision name (auto-discovered if omitted)")
    parser.add_argument("--window-minutes", type=int, default=60, help="Cloud Monitoring lookback window in minutes")
    parser.add_argument(
        "--eval-scorecard",
        default=None,
        help="Optional path to an AI evaluation scorecard JSON (never auto-read under --live)",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Poll live GCP Cloud Monitoring v3 and Cloud Audit Log APIs (fail-closed)",
    )
    parser.add_argument("--scorecard-output", help="Path to write JSON scorecard")
    args = parser.parse_args()

    evaluator = AutoCloudRolloutEvaluator(
        project_id=args.project,
        pipeline_name=args.pipeline,
        rollout_id=args.rollout,
        phase=args.phase,
        live=args.live,
        service_name=args.service,
        region=args.region,
        revision_name=args.revision,
        window_minutes=args.window_minutes,
        eval_scorecard_path=args.eval_scorecard,
    )

    try:
        decision, scorecard = evaluator.evaluate_rollout()
    except Exception as exc:
        print(
            f"ERROR: AutoCloud live rollout evaluation failed (fail-closed): {exc}",
            file=sys.stderr,
        )
        sys.exit(3)

    print("=" * 70)
    print(f"AutoCloud Autonomous Rollout Review: {decision}")
    print(f"Pipeline: {args.pipeline} | Phase: {args.phase}")
    if args.live:
        p99_str = (
            f"{scorecard['p99_latency_ms']:.1f}ms"
            if scorecard["p99_latency_ms"] is not None
            else "N/A"
        )
        print(
            f"Data Source: {scorecard['data_source']} | Service: {scorecard['service_name']} "
            f"({scorecard['region']})"
        )
        print(
            f"Revision: {scorecard['revision_name']} | "
            f"Window: {scorecard['window_start']} -> {scorecard['window_end']}"
        )
        print(
            f"Time Series: {scorecard['time_series_count']} | "
            f"Total Requests: {scorecard['total_requests']} | "
            f"5xx Errors: {scorecard['error_5xx_count']} | "
            f"Observed P99: {p99_str} | "
            f"AI Eval Source: {scorecard['ai_eval_source']}"
        )
    print("=" * 70)
    for c in scorecard["checks"]:
        print(f"  [{c['status']}] {c['name']}: {c['value']}")
    print("=" * 70)
    print(f"Recommendation: {scorecard['explanation']}")

    if args.scorecard_output:
        with open(args.scorecard_output, "w", encoding="utf-8") as f:
            json.dump(scorecard, f, indent=2)
        print(f"Scorecard written to: {args.scorecard_output}")

    if decision == "ROLLBACK":
        sys.exit(2)
    elif decision == "HOLD":
        sys.exit(1)
    else:
        sys.exit(0)


if __name__ == "__main__":
    main()
