"""
Test suite for Binary Authorization Breakglass Alerting and Notification Channels.
"""

import pytest
from pathlib import Path
from scripts.verify_breakglass_alerting import verify_alerting_policy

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
