"""
Test suite for Binary Authorization Breakglass Alerting and Notification Channels.
"""

from pathlib import Path
from unittest.mock import patch

import pytest
import yaml

import scripts.verify_breakglass_alerting as alerting_mod
from scripts.verify_breakglass_alerting import (
    inspect_live_alerting,
    verify_alerting_policy,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
ALERTING_POLICY_PATH = REPO_ROOT / "infra" / "binary_authorization" / "alerting-policy.yaml"


class TestBreakglassAlerting:
    def test_verify_alerting_policy_passes_all_checks(self):
        report = verify_alerting_policy(ALERTING_POLICY_PATH)
        assert report["overall_status"] == "PASS"
        assert report["channel_count"] >= 1
        assert len(report["checks"]) == 5
        for check in report["checks"]:
            assert check["status"] == "PASS"

    def test_missing_policy_file_raises_error(self, tmp_path):
        non_existent = tmp_path / "missing-alerting-policy.yaml"
        with pytest.raises(FileNotFoundError):
            verify_alerting_policy(non_existent)

    def test_broadened_alerting_policy_covers_cloud_run_system_event_denials(self):
        with ALERTING_POLICY_PATH.open("r", encoding="utf-8") as f:
            policy = yaml.safe_load(f)
        filter_expr = policy["conditions"][0]["conditionMatchedLog"]["filter"]
        assert "cloudaudit.googleapis.com%2Factivity" in filter_expr
        assert "cloudaudit.googleapis.com%2Fsystem_event" in filter_expr
        assert 'protoPayload.serviceName="run.googleapis.com"' in filter_expr
        assert "run.googleapis.com/binary-authorization-breakglass" in filter_expr
        assert "protoPayload.status.code=9" in filter_expr
        assert "protoPayload.status.code=7" in filter_expr
        assert "is not authorized by policy" in filter_expr

    def test_alerting_policy_scopes_system_event_separately_from_status_code_9(self):
        """Regression (B1): system_event must never be cross-joined with unqualified status.code=9."""
        with ALERTING_POLICY_PATH.open("r", encoding="utf-8") as f:
            policy = yaml.safe_load(f)
        filter_expr = policy["conditions"][0]["conditionMatchedLog"]["filter"]

        # Must NOT have an outer (activity OR system_event) cross-product
        normalized = " ".join(filter_expr.split())
        assert 'cloudaudit.googleapis.com%2Factivity" OR logName=' not in normalized

        # Activity branch must explicitly bind with AND
        assert 'cloudaudit.googleapis.com%2Factivity" AND' in normalized
        # System event branch must explicitly bind with AND and omit status.code=9
        sys_idx = normalized.index('cloudaudit.googleapis.com%2Fsystem_event"')
        system_event_branch = normalized[sys_idx:]
        assert system_event_branch.startswith('cloudaudit.googleapis.com%2Fsystem_event" AND')
        assert "status.code=9" not in system_event_branch
        assert "status.code=7" in system_event_branch
        assert 'is not authorized by policy' in system_event_branch

    def test_get_access_token_bounds_google_auth_refresh_timeout(self):
        """Regression (B2): google.auth refresh transport must enforce <= 10s timeout."""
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
                self.token = "refreshed-token"

        def fake_super_call(self, url, method="GET", body=None, headers=None, timeout=120, **kwargs):
            recorded_timeouts.append(timeout)
            return None

        with (
            patch.object(google.auth, "default", side_effect=lambda **kwargs: (FakeCreds(), "proj")),
            patch.object(GoogleAuthRequest, "__call__", fake_super_call),
        ):
            token_clamped = alerting_mod._get_access_token(timeout_seconds=99.0)
            token_small = alerting_mod._get_access_token(timeout_seconds=4.0)

        assert token_clamped == "refreshed-token"
        assert token_small == "refreshed-token"
        assert recorded_timeouts == [10.0, 10.0, 4.0, 4.0]
        assert all(t <= 10.0 for t in recorded_timeouts)

    def test_inspect_live_alerting_parses_policy_channels_logs_and_alerts(self):
        captured_timeouts = []

        def fake_http_json(url, token, project_id, method="GET", body=None, timeout_seconds=8.0):
            captured_timeouts.append(timeout_seconds)
            if "/alertPolicies/" in url:
                return {
                    "name": "projects/riccardo-blog-test-v1/alertPolicies/14879012329320376349",
                    "displayName": "Binary Authorization: Cloud Run Admission Denials & Breakglass Alert",
                    "enabled": True,
                    "alertStrategy": {"notificationRateLimit": {"period": "300s"}},
                    "notificationChannels": [
                        "projects/riccardo-blog-test-v1/notificationChannels/5639939042298344290"
                    ],
                    "conditions": [
                        {
                            "conditionMatchedLog": {
                                "filter": 'protoPayload.serviceName="run.googleapis.com"'
                            }
                        }
                    ],
                }
            if "logging.googleapis.com" in url:
                return {
                    "entries": [
                        {"insertId": "9gsupxd6rbc", "timestamp": "2026-12-31T06:53:29.150300Z"},
                        {"insertId": "-bx73lze13am2", "timestamp": "2026-12-31T06:52:53.676916Z"},
                    ]
                }
            if "/alerts?" in url:
                return {
                    "alerts": [
                        {
                            "name": "projects/riccardo-blog-test-v1/alerts/0.ogujzhhqqm5k",
                            "state": "OPEN",
                        }
                    ]
                }
            raise AssertionError(f"Unexpected URL: {url}")

        with (
            patch.object(alerting_mod, "_get_access_token", return_value="fake-token"),
            patch.object(alerting_mod, "_http_json", side_effect=fake_http_json),
        ):
            live = inspect_live_alerting(timeout_seconds=99.0)

        assert live["available"] is True
        assert live["enabled"] is True
        assert live["rate_limit_period"] == "300s"
        assert live["notification_channels"] == [
            "projects/riccardo-blog-test-v1/notificationChannels/5639939042298344290"
        ]
        assert live["recent_matching_audit_logs"] == 2
        assert live["latest_matching_log_insert_id"] == "9gsupxd6rbc"
        assert live["recent_alerts_count"] == 1
        assert live["latest_alert_name"] == "projects/riccardo-blog-test-v1/alerts/0.ogujzhhqqm5k"
        assert live["latest_alert_state"] == "OPEN"
        assert all(t <= 10.0 for t in captured_timeouts)

    def test_inspect_live_alerting_non_fatal_when_logs_aged_out(self):
        def fake_http_json(url, token, project_id, method="GET", body=None, timeout_seconds=8.0):
            if "/alertPolicies/" in url:
                return {
                    "displayName": "Binary Authorization: Cloud Run Admission Denials & Breakglass Alert",
                    "enabled": True,
                    "alertStrategy": {"notificationRateLimit": {"period": "300s"}},
                    "notificationChannels": [
                        "projects/riccardo-blog-test-v1/notificationChannels/5639939042298344290"
                    ],
                    "conditions": [{"conditionMatchedLog": {"filter": 'protoPayload.serviceName="run.googleapis.com"'}}],
                }
            if "logging.googleapis.com" in url:
                return {}
            if "/alerts?" in url:
                return {}
            raise AssertionError(f"Unexpected URL: {url}")

        with (
            patch.object(alerting_mod, "_get_access_token", return_value="fake-token"),
            patch.object(alerting_mod, "_http_json", side_effect=fake_http_json),
        ):
            live = inspect_live_alerting()

        assert live["available"] is True
        assert live["recent_matching_audit_logs"] == 0
        assert live["latest_matching_log_insert_id"] is None
        assert live["recent_alerts_count"] == 0
        assert live["error"] is None

    def test_inspect_live_alerting_non_fatal_when_offline(self):
        with patch.object(
            alerting_mod,
            "_get_access_token",
            side_effect=RuntimeError("offline environment"),
        ):
            live = inspect_live_alerting()

        assert live["available"] is False
        assert "offline environment" in live["error"]

    def test_cli_live_mode_preserves_exit_zero_and_banner_when_offline(self, monkeypatch, capsys):
        monkeypatch.setattr("sys.argv", ["verify_breakglass_alerting.py", "--live"])
        with patch.object(
            alerting_mod,
            "inspect_live_alerting",
            return_value={"available": False, "error": "no network"},
        ):
            with pytest.raises(SystemExit) as exc_info:
                alerting_mod.main()

        assert exc_info.value.code == 0
        out = capsys.readouterr().out
        assert "RESULT: ALL 5 ALERTING & NOTIFICATION CHECKS PASSED" in out
        assert "Live GCP inspection unavailable (non-fatal): no network" in out
