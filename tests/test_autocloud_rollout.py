"""
Test suite for AutoCloud Autonomous Rollout Review Evaluator.
Covers offline simulation compatibility and live GCP Cloud Monitoring / Cloud Audit Log polling.
"""

import io
import json
import urllib.error
from unittest.mock import patch

import pytest

import scripts.evaluate_autocloud_rollout as autocloud_mod
from scripts.evaluate_autocloud_rollout import AutoCloudRolloutEvaluator


class TestAutoCloudRolloutReview:
    def test_evaluator_advance_when_healthy(self):
        evaluator = AutoCloudRolloutEvaluator()
        decision, scorecard = evaluator.evaluate_rollout({
            "error_rate": 0.0001,
            "p99_latency_ms": 110.0,
            "groundedness_score": 0.95,
            "hallucination_rate": 0.01,
            "security_violations": 0,
        })
        assert decision == "ADVANCE"
        assert len(scorecard["critical_failures"]) == 0
        assert len(scorecard["warnings"]) == 0

    def test_evaluator_hold_on_elevated_latency(self):
        evaluator = AutoCloudRolloutEvaluator(max_p99_latency_ms=200.0)
        decision, scorecard = evaluator.evaluate_rollout({
            "error_rate": 0.0001,
            "p99_latency_ms": 250.0,  # within 1.5x warning threshold
            "groundedness_score": 0.90,
            "hallucination_rate": 0.02,
            "security_violations": 0,
        })
        assert decision == "HOLD"
        assert len(scorecard["warnings"]) == 1
        assert "within warning threshold" in scorecard["warnings"][0]

    def test_evaluator_rollback_on_error_spike(self):
        evaluator = AutoCloudRolloutEvaluator(error_rate_ceiling=0.001)
        decision, scorecard = evaluator.evaluate_rollout({
            "error_rate": 0.02,  # 2% error rate
            "p99_latency_ms": 150.0,
            "groundedness_score": 0.90,
            "hallucination_rate": 0.02,
            "security_violations": 0,
        })
        assert decision == "ROLLBACK"
        assert any("Error rate" in f for f in scorecard["critical_failures"])

    def test_evaluator_rollback_on_low_groundedness(self):
        evaluator = AutoCloudRolloutEvaluator(min_groundedness=0.80)
        decision, scorecard = evaluator.evaluate_rollout({
            "error_rate": 0.0001,
            "p99_latency_ms": 100.0,
            "groundedness_score": 0.65,  # Hallucinated answer
            "hallucination_rate": 0.15,
            "security_violations": 0,
        })
        assert decision == "ROLLBACK"
        assert any("Groundedness" in f for f in scorecard["critical_failures"])

    def test_evaluator_rollback_on_security_violation(self):
        evaluator = AutoCloudRolloutEvaluator()
        decision, scorecard = evaluator.evaluate_rollout({
            "error_rate": 0.0001,
            "p99_latency_ms": 100.0,
            "groundedness_score": 0.90,
            "hallucination_rate": 0.01,
            "security_violations": 3,
        })
        assert decision == "ROLLBACK"
        assert any("Security violations" in f for f in scorecard["critical_failures"])

    def test_default_offline_mode_backward_compatible(self):
        evaluator = AutoCloudRolloutEvaluator()
        decision, scorecard = evaluator.evaluate_rollout()
        assert decision == "ADVANCE"
        assert scorecard["data_source"] == "simulated"
        assert scorecard["metrics"]["groundedness_score"] == 0.94
        checks_by_name = {c["name"]: c for c in scorecard["checks"]}
        assert checks_by_name["Semantic Groundedness"]["status"] == "PASS"
        assert checks_by_name["Semantic Groundedness"]["value"] == "0.94"


class TestAutoCloudLivePolling:
    @staticmethod
    def _mock_service_response(revision: str = "conductor-v3-backend-prod-live123", pct: int = 100):
        return {
            "name": "projects/riccardo-blog-test-v1/locations/us-central1/services/conductor-v3-backend-prod",
            "latestReadyRevision": f"projects/riccardo-blog-test-v1/locations/us-central1/services/conductor-v3-backend-prod/revisions/{revision}",
            "trafficStatuses": [
                {
                    "type": "TRAFFIC_TARGET_ALLOCATION_TYPE_REVISION",
                    "revision": revision,
                    "percent": pct,
                }
            ],
            "uri": "https://conductor-v3-backend-prod-4izasuhqpq-uc.a.run.app",
        }

    def test_live_mode_polls_monitoring_and_emits_not_evaluated_without_scorecard(
        self, tmp_path, monkeypatch
    ):
        # Create a stale decoy scorecard.json in cwd to prove --live NEVER auto-reads it
        (tmp_path / "scorecard.json").write_text(
            json.dumps(
                {
                    "timestamp": "2026-09-08T00:00:00Z",
                    "mock_mode": True,
                    "average_groundedness": 0.99,
                    "average_hallucination_rate": 0.0,
                }
            ),
            encoding="utf-8",
        )
        monkeypatch.chdir(tmp_path)

        def fake_http_json(url, token, method="GET", body=None):
            if url.startswith("https://run.googleapis.com/"):
                return self._mock_service_response()
            if url.startswith("https://monitoring.googleapis.com/") and "request_count" in url and "pageToken=page2" not in url:
                return {
                    "timeSeries": [
                        {
                            "metric": {"labels": {"response_code": "200", "response_code_class": "2xx"}},
                            "points": [{"value": {"int64Value": "90"}}],
                        }
                    ],
                    "nextPageToken": "page2",
                }
            if url.startswith("https://monitoring.googleapis.com/") and "request_count" in url and "pageToken=page2" in url:
                return {
                    "timeSeries": [
                        {
                            "metric": {"labels": {"response_code": "403", "response_code_class": "4xx"}},
                            "points": [{"value": {"int64Value": "10"}}],
                        }
                    ]
                }
            if url.startswith("https://monitoring.googleapis.com/") and "request_latencies" in url:
                return {
                    "timeSeries": [
                        {
                            "metric": {"labels": {"response_code": "200", "response_code_class": "2xx"}},
                            "points": [{"value": {"doubleValue": 82.4}}],
                        },
                        {
                            "metric": {"labels": {"response_code": "403", "response_code_class": "4xx"}},
                            "points": [{"value": {"doubleValue": 12.1}}],
                        },
                    ]
                }
            if url.startswith("https://logging.googleapis.com/"):
                return {"entries": []}
            raise AssertionError(f"Unexpected URL: {url}")

        evaluator = AutoCloudRolloutEvaluator(live=True, window_minutes=60)
        with (
            patch.object(autocloud_mod, "_get_access_token", return_value="fake-token"),
            patch.object(evaluator, "_http_json", side_effect=fake_http_json),
        ):
            decision, scorecard = evaluator.evaluate_rollout()

        assert decision == "ADVANCE"
        assert scorecard["data_source"] == "live_cloud_monitoring_api"
        assert scorecard["service_name"] == "conductor-v3-backend-prod"
        assert scorecard["revision_name"] == "conductor-v3-backend-prod-live123"
        assert scorecard["region"] == "us-central1"
        assert scorecard["total_requests"] == 100
        assert scorecard["error_5xx_count"] == 0
        assert scorecard["time_series_count"] == 4
        assert scorecard["p99_latency_ms"] == 82.4
        assert scorecard["ai_eval_source"] == "not_provided"
        assert scorecard["ai_eval_provenance"] is None
        assert scorecard["metrics"]["groundedness_score"] is None
        assert scorecard["metrics"]["hallucination_rate"] is None

        checks = {c["name"]: c for c in scorecard["checks"]}
        assert checks["Error Rate SLA"]["status"] == "PASS"
        assert checks["P99 Latency SLA"]["status"] == "PASS"
        assert checks["Semantic Groundedness"]["status"] == "NOT_EVALUATED"
        assert checks["Hallucination Rate"]["status"] == "NOT_EVALUATED"
        assert checks["Runtime Security & DLP"]["status"] == "PASS"

    def test_live_mode_5xx_spike_and_security_violations_trigger_rollback(self):
        def fake_http_json(url, token, method="GET", body=None):
            if url.startswith("https://run.googleapis.com/"):
                return self._mock_service_response()
            if url.startswith("https://monitoring.googleapis.com/") and "request_count" in url:
                return {
                    "timeSeries": [
                        {
                            "metric": {"labels": {"response_code": "200", "response_code_class": "2xx"}},
                            "points": [{"value": {"int64Value": "95"}}],
                        },
                        {
                            "metric": {"labels": {"response_code": "503", "response_code_class": "5xx"}},
                            "points": [{"value": {"int64Value": "5"}}],
                        },
                    ]
                }
            if url.startswith("https://monitoring.googleapis.com/") and "request_latencies" in url:
                return {
                    "timeSeries": [
                        {
                            "metric": {"labels": {"response_code": "503", "response_code_class": "5xx"}},
                            "points": [{"value": {"doubleValue": 145.0}}],
                        }
                    ]
                }
            if url.startswith("https://logging.googleapis.com/"):
                return {"entries": [{"insertId": "deny-1"}, {"insertId": "deny-2"}]}
            raise AssertionError(f"Unexpected URL: {url}")

        evaluator = AutoCloudRolloutEvaluator(live=True, error_rate_ceiling=0.001)
        with (
            patch.object(autocloud_mod, "_get_access_token", return_value="fake-token"),
            patch.object(evaluator, "_http_json", side_effect=fake_http_json),
        ):
            decision, scorecard = evaluator.evaluate_rollout()

        assert decision == "ROLLBACK"
        assert scorecard["total_requests"] == 100
        assert scorecard["error_5xx_count"] == 5
        assert scorecard["metrics"]["error_rate"] == pytest.approx(0.05)
        assert scorecard["metrics"]["security_violations"] == 2
        assert any("Error rate" in f for f in scorecard["critical_failures"])
        assert any("Security violations" in f for f in scorecard["critical_failures"])

    def test_live_mode_zero_requests_window_handled_without_zero_division(self):
        def fake_http_json(url, token, method="GET", body=None):
            if url.startswith("https://run.googleapis.com/"):
                return self._mock_service_response()
            if url.startswith("https://monitoring.googleapis.com/"):
                return {}
            if url.startswith("https://logging.googleapis.com/"):
                return {}
            raise AssertionError(f"Unexpected URL: {url}")

        evaluator = AutoCloudRolloutEvaluator(live=True)
        with (
            patch.object(autocloud_mod, "_get_access_token", return_value="fake-token"),
            patch.object(evaluator, "_http_json", side_effect=fake_http_json),
        ):
            decision, scorecard = evaluator.evaluate_rollout()

        assert decision == "ADVANCE"
        assert scorecard["total_requests"] == 0
        assert scorecard["error_5xx_count"] == 0
        assert scorecard["metrics"]["error_rate"] == 0.0
        assert scorecard["p99_latency_ms"] is None
        checks = {c["name"]: c for c in scorecard["checks"]}
        assert checks["Error Rate SLA"]["status"] == "PASS"
        assert checks["P99 Latency SLA"]["status"] == "NOT_EVALUATED"
        assert checks["Semantic Groundedness"]["status"] == "NOT_EVALUATED"
        assert checks["Hallucination Rate"]["status"] == "NOT_EVALUATED"

    def test_live_mode_explicit_eval_scorecard_loaded_with_provenance(self, tmp_path):
        scorecard_file = tmp_path / "eval_real.json"
        scorecard_file.write_text(
            json.dumps(
                {
                    "timestamp": "2026-12-31T06:45:00Z",
                    "mock_mode": False,
                    "average_groundedness": 0.91,
                    "average_hallucination_rate": 0.02,
                }
            ),
            encoding="utf-8",
        )

        def fake_http_json(url, token, method="GET", body=None):
            if url.startswith("https://run.googleapis.com/"):
                return self._mock_service_response()
            if url.startswith("https://monitoring.googleapis.com/") and "request_count" in url:
                return {
                    "timeSeries": [
                        {
                            "metric": {"labels": {"response_code": "200", "response_code_class": "2xx"}},
                            "points": [{"value": {"int64Value": "40"}}],
                        }
                    ]
                }
            if url.startswith("https://monitoring.googleapis.com/") and "request_latencies" in url:
                return {
                    "timeSeries": [
                        {
                            "metric": {"labels": {"response_code": "200", "response_code_class": "2xx"}},
                            "points": [{"value": {"doubleValue": 64.2}}],
                        }
                    ]
                }
            if url.startswith("https://logging.googleapis.com/"):
                return {"entries": []}
            raise AssertionError(f"Unexpected URL: {url}")

        evaluator = AutoCloudRolloutEvaluator(
            live=True, eval_scorecard_path=str(scorecard_file)
        )
        with (
            patch.object(autocloud_mod, "_get_access_token", return_value="fake-token"),
            patch.object(evaluator, "_http_json", side_effect=fake_http_json),
        ):
            decision, scorecard = evaluator.evaluate_rollout()

        assert decision == "ADVANCE"
        assert scorecard["ai_eval_source"] == str(scorecard_file)
        assert scorecard["ai_eval_provenance"] == {
            "path": str(scorecard_file),
            "timestamp": "2026-12-31T06:45:00Z",
            "mock_mode": False,
        }
        checks = {c["name"]: c for c in scorecard["checks"]}
        assert checks["Semantic Groundedness"]["status"] == "PASS"
        assert checks["Semantic Groundedness"]["value"] == "0.91"
        assert checks["Hallucination Rate"]["status"] == "PASS"
        assert checks["Hallucination Rate"]["value"] == "2.0%"

    @pytest.mark.parametrize("status_code,reason", [(403, "Forbidden"), (500, "Internal Server Error")])
    def test_live_mode_fail_closed_on_http_errors(self, status_code, reason):
        http_err = urllib.error.HTTPError(
            url="https://monitoring.googleapis.com/v3/projects/riccardo-blog-test-v1/timeSeries",
            code=status_code,
            msg=reason,
            hdrs={},
            fp=io.BytesIO(b'{"error":"denied"}'),
        )
        evaluator = AutoCloudRolloutEvaluator(live=True)
        with (
            patch.object(autocloud_mod, "_get_access_token", return_value="fake-token"),
            patch("urllib.request.urlopen", side_effect=http_err),
        ):
            with pytest.raises(RuntimeError, match=str(status_code)):
                evaluator.evaluate_rollout()

    def test_live_mode_fail_closed_on_missing_revision_descriptor(self):
        evaluator = AutoCloudRolloutEvaluator(live=True)
        with (
            patch.object(autocloud_mod, "_get_access_token", return_value="fake-token"),
            patch.object(evaluator, "_http_json", return_value={}),
        ):
            with pytest.raises(RuntimeError, match="Missing active or ready revision descriptor"):
                evaluator.evaluate_rollout()

    def test_cli_live_mode_exits_3_on_fail_closed_error(self, monkeypatch, capsys):
        monkeypatch.setattr("sys.argv", ["evaluate_autocloud_rollout.py", "--live"])
        with patch.object(
            AutoCloudRolloutEvaluator,
            "evaluate_rollout",
            side_effect=RuntimeError("GCP API request failed (403 Forbidden)"),
        ):
            with pytest.raises(SystemExit) as exc_info:
                autocloud_mod.main()

        assert exc_info.value.code == 3
        err = capsys.readouterr().err
        assert "fail-closed" in err
        assert "403 Forbidden" in err

    def test_query_security_violations_scopes_system_event_separately_from_status_code_9(self):
        """Regression (B1): system_event must not match unqualified status.code=9 startup probes."""
        captured_filters = []

        def fake_http_json(url, token, method="GET", body=None):
            captured_filters.append(body["filter"])
            return {"entries": []}

        evaluator = AutoCloudRolloutEvaluator(live=True)
        with patch.object(evaluator, "_http_json", side_effect=fake_http_json):
            count = evaluator._query_security_violations(
                token="fake-token",
                start_ts="2026-12-31T06:00:00Z",
                end_ts="2026-12-31T07:00:00Z",
            )

        assert count == 0
        assert len(captured_filters) == 1
        flt = " ".join(captured_filters[0].split())
        assert 'cloudaudit.googleapis.com%2Factivity" OR logName=' not in flt
        assert 'cloudaudit.googleapis.com%2Factivity" AND protoPayload.status.code=9' in flt
        sys_idx = flt.index('cloudaudit.googleapis.com%2Fsystem_event"')
        sys_branch = flt[sys_idx:]
        assert sys_branch.startswith(
            'cloudaudit.googleapis.com%2Fsystem_event" AND protoPayload.status.code=7'
        )
        assert "status.code=9" not in sys_branch
        assert 'is not authorized by policy' in sys_branch

    def test_get_access_token_bounds_google_auth_refresh_timeout(self):
        """Regression (B2/Note 1): google.auth refresh transport uses bounded timeout (<= 10s)."""
        import google.auth
        from google.auth.transport.requests import Request as GoogleAuthRequest

        recorded_timeouts = []

        class FakeCreds:
            valid = False
            token = None

            def refresh(self, request):
                request("https://oauth2.googleapis.com/token", method="POST")
                request("https://oauth2.googleapis.com/token", method="POST", timeout=120)
                self.valid = True
                self.token = "live-token"

        def fake_super_call(self, url, method="GET", body=None, headers=None, timeout=120, **kwargs):
            recorded_timeouts.append(timeout)
            return None

        with (
            patch.object(google.auth, "default", return_value=(FakeCreds(), "proj")),
            patch.object(GoogleAuthRequest, "__call__", fake_super_call),
        ):
            token = autocloud_mod._get_access_token(timeout_seconds=45.0)

        assert token == "live-token"
        assert recorded_timeouts == [10.0, 10.0]

    def test_query_monitoring_time_series_enforces_pagination_cap(self):
        """Regression (Note 1): unbounded nextPageToken fails closed at MAX_MONITORING_PAGES."""
        calls = 0

        def fake_http_json(url, token, method="GET", body=None):
            nonlocal calls
            calls += 1
            return {"timeSeries": [], "nextPageToken": f"page-{calls}"}

        evaluator = AutoCloudRolloutEvaluator(live=True)
        with patch.object(evaluator, "_http_json", side_effect=fake_http_json):
            with pytest.raises(RuntimeError, match="pagination exceeded safety cap"):
                evaluator._query_monitoring_time_series(
                    token="fake-token",
                    metric_filter='metric.type="run.googleapis.com/request_count"',
                    start_ts="2026-12-31T06:00:00Z",
                    end_ts="2026-12-31T07:00:00Z",
                    aligner="ALIGN_SUM",
                    alignment_seconds=3600,
                )

        assert calls == autocloud_mod.MAX_MONITORING_PAGES

    def test_live_mode_partial_eval_scorecard_reports_metric_absent(self, tmp_path):
        """Regression (Note 1): partial scorecard distinguishes absent metric from omitted file."""
        partial_file = tmp_path / "partial_eval.json"
        partial_file.write_text(
            json.dumps(
                {
                    "timestamp": "2026-12-31T07:30:00Z",
                    "mock_mode": False,
                    "average_groundedness": 0.91,
                }
            ),
            encoding="utf-8",
        )

        def fake_http_json(url, token, method="GET", body=None):
            if url.startswith("https://run.googleapis.com/"):
                return self._mock_service_response()
            if url.startswith("https://monitoring.googleapis.com/"):
                return {}
            if url.startswith("https://logging.googleapis.com/"):
                return {}
            raise AssertionError(f"Unexpected URL: {url}")

        evaluator = AutoCloudRolloutEvaluator(
            live=True, eval_scorecard_path=str(partial_file)
        )
        with (
            patch.object(autocloud_mod, "_get_access_token", return_value="fake-token"),
            patch.object(evaluator, "_http_json", side_effect=fake_http_json),
        ):
            decision, scorecard = evaluator.evaluate_rollout()

        assert decision == "ADVANCE"
        checks = {c["name"]: c for c in scorecard["checks"]}
        assert checks["Semantic Groundedness"]["status"] == "PASS"
        assert checks["Semantic Groundedness"]["value"] == "0.91"
        assert checks["Hallucination Rate"]["status"] == "NOT_EVALUATED"
        assert "metric absent in --eval-scorecard" in checks["Hallucination Rate"]["value"]
