"""Unit and integration tests for scripts/enable_dci_apphub.sh."""

import os
from pathlib import Path
import stat
import subprocess
import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = REPO_ROOT / "scripts" / "enable_dci_apphub.sh"


def test_script_exists_and_is_executable():
    """Validates that enable_dci_apphub.sh exists and is marked executable."""
    assert SCRIPT_PATH.exists(), f"Script not found at {SCRIPT_PATH}"
    mode = SCRIPT_PATH.stat().st_mode
    assert bool(mode & stat.S_IXUSR), "Script is not user-executable (chmod +x required)"


def test_script_structure_and_safety_flags():
    """Validates shebang and bash safety flags in enable_dci_apphub.sh."""
    content = SCRIPT_PATH.read_text()
    lines = [line.strip() for line in content.splitlines() if line.strip()]

    assert lines[0] == "#!/usr/bin/env bash"
    assert "set -euo pipefail" in content


def test_script_declares_target_configuration():
    """Validates that script specifies the correct project, region, app, and insights IDs."""
    content = SCRIPT_PATH.read_text()

    assert 'PROJECT_ID="riccardo-blog-test-v1"' in content
    assert 'REGION="us-central1"' in content
    assert 'APP_ID="conductor-app"' in content
    assert 'SERVICE_NAME="conductor-v3-backend-prod"' in content
    assert 'INSIGHTS_CONFIG_ID="conductor-insights"' in content


def test_script_enables_required_apis():
    """Validates that all required Google Cloud APIs are explicitly enabled."""
    content = SCRIPT_PATH.read_text()

    assert "developerconnect.googleapis.com" in content
    assert "apphub.googleapis.com" in content
    assert "cloudasset.googleapis.com" in content
    assert "containeranalysis.googleapis.com" in content
    assert "logging.googleapis.com" in content


def test_script_provisions_service_agent_and_roles():
    """Validates service agent creation and required IAM role grants."""
    content = SCRIPT_PATH.read_text()

    assert "gcloud beta services identity create" in content
    assert "--service=developerconnect.googleapis.com" in content
    assert "roles/developerconnect.serviceAgent" in content
    assert "roles/developerconnect.insightsAgent" in content
    assert "@gcp-sa-devconnect.iam.gserviceaccount.com" in content


def test_script_configures_app_hub_and_dci():
    """Validates App Hub application, service registration, and DCI config creation."""
    content = SCRIPT_PATH.read_text()

    assert "gcloud apphub applications create" in content
    assert "--scope-type=REGIONAL" in content
    assert "--criticality-type=MISSION_CRITICAL" in content
    assert "--environment-type=PRODUCTION" in content
    assert "gcloud apphub applications services create" in content
    assert "gcloud developer-connect insights-configs create" in content
    assert "--app-hub-application=" in content
    assert "--quiet" in content


def test_script_syntax_with_bash_n():
    """Validates bash syntax without execution using bash -n."""
    res = subprocess.run(
        ["bash", "-n", str(SCRIPT_PATH)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, f"Bash syntax check failed:\n{res.stderr}"
