"""
Test suite for Demo Enablement and Cloud Workstation Automation (Option A).
"""

from pathlib import Path
import os
import subprocess
import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
RUNBOOK_FILE = REPO_ROOT / "docs" / "nokia_ebc_demo_runbook.md"
PROVISION_SCRIPT = REPO_ROOT / "infra" / "workstations" / "provision_demo_workstation.sh"
TEARDOWN_SCRIPT = REPO_ROOT / "infra" / "workstations" / "teardown_demo_workstation.sh"


class TestDemoEnablement:
    def test_runbook_content_and_structure(self):
        if not RUNBOOK_FILE.exists():
            pytest.skip("Confidential customer runbook is not tracked in public repository")
        content = RUNBOOK_FILE.read_text()
        assert "Cloud Workstations" in content
        assert "Binary Authorization" in content
        assert "HTTP 412" in content
        assert "AutoCloud" in content
        assert "SPIFFE" in content
        assert "3GPP" in content

    def test_scripts_executable(self):
        assert PROVISION_SCRIPT.exists()
        assert TEARDOWN_SCRIPT.exists()
        assert os.access(PROVISION_SCRIPT, os.X_OK)
        assert os.access(TEARDOWN_SCRIPT, os.X_OK)

    def test_scripts_dry_run(self):
        env = os.environ.copy()
        env["DRY_RUN"] = "true"

        res_prov = subprocess.run(
            [str(PROVISION_SCRIPT)],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        assert res_prov.returncode == 0
        assert "Validation completed successfully" in res_prov.stdout

        res_tear = subprocess.run(
            [str(TEARDOWN_SCRIPT)],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        assert res_tear.returncode == 0
        assert "Simulating teardown" in res_tear.stdout
