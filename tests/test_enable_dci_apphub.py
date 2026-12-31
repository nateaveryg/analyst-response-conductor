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


def test_script_registers_all_backend_and_frontend_apphub_services():
    """Validates idempotent registration of all backend and frontend Cloud Run tiers in App Hub."""
    content = SCRIPT_PATH.read_text()

    expected_registrations = [
        ("conductor-v3-backend-dev", "LOW", "DEVELOPMENT"),
        ("conductor-v3-backend-staging", "MEDIUM", "STAGING"),
        ("${SERVICE_NAME}", "MISSION_CRITICAL", "PRODUCTION"),
        ("conductor-v3-frontend-dev", "LOW", "DEVELOPMENT"),
        ("conductor-v3-frontend-staging", "MEDIUM", "STAGING"),
        ("conductor-v3-frontend-prod", "MISSION_CRITICAL", "PRODUCTION"),
    ]
    for svc_token, criticality, env in expected_registrations:
        assert svc_token in content, f"Missing App Hub registration for {svc_token}"
        assert f'"{criticality}" "{env}"' in content, (
            f"Missing criticality/environment pair ({criticality}, {env}) for {svc_token}"
        )

    assert "//run.googleapis.com/projects/${PROJECT_NUM}/locations/${REGION}/services/${svc_id}" in content


def test_script_splits_dci_discovery_and_artifact_linking_safely():
    """Validates --run-discovery and --artifact-uri/--build-project are split into separate commands."""
    raw = SCRIPT_PATH.read_text()
    # Join backslash-continued lines into logical commands
    joined = raw.replace("\\\n", " ")
    update_cmds = [
        line.strip()
        for line in joined.splitlines()
        if "gcloud developer-connect insights-configs update" in line
    ]

    assert len(update_cmds) >= 2, (
        f"Expected separate discovery and artifact-linking update commands, got: {update_cmds}"
    )

    discovery_cmds = [c for c in update_cmds if "--run-discovery" in c]
    artifact_cmds = [c for c in update_cmds if "--artifact-uri=" in c]

    assert len(discovery_cmds) == 1, f"Expected 1 --run-discovery update command, got {discovery_cmds}"
    assert len(artifact_cmds) == 1, f"Expected 1 --artifact-uri update command, got {artifact_cmds}"

    assert "--artifact-uri" not in discovery_cmds[0], (
        "--run-discovery must not be combined with --artifact-uri"
    )
    assert "--build-project" not in discovery_cmds[0], (
        "--run-discovery must not be combined with --build-project"
    )

    assert "--run-discovery" not in artifact_cmds[0], (
        "--artifact-uri update must not be combined with --run-discovery"
    )
    assert "--build-project=" in artifact_cmds[0], (
        "--artifact-uri update must supply --build-project"
    )
    assert "FRONTEND_ARTIFACT_URI" in artifact_cmds[0]
    assert 'conductor-repo/conductor-v3-frontend"' in raw
    assert artifact_cmds[0].startswith("if ! "), (
        "Post-discovery artifact linking must be guarded under set -euo pipefail"
    )

    # Confirm ordering: discovery -> describe poll -> artifact linking
    idx_discovery = raw.index("--run-discovery")
    idx_describe_poll = raw.index("Discovery poll")
    idx_artifact_link = raw.index("--artifact-uri=")
    assert idx_discovery < idx_describe_poll < idx_artifact_link


def test_script_verifies_live_dora_telemetry():
    """Validates script checks App Hub services, DCI deployment-events, and sdlc_deployment logs."""
    content = SCRIPT_PATH.read_text()

    assert "gcloud apphub applications services list" in content
    assert "gcloud developer-connect insights-configs deployment-events list" in content
    assert "gcloud logging read" in content
    assert "developerconnect.googleapis.com%2Fsdlc_deployment" in content


@pytest.mark.parametrize("fail_artifact_link", [False, True])
def test_script_executes_idempotently_with_stubbed_gcloud(tmp_path, fail_artifact_link):
    """Runs enable_dci_apphub.sh against a stubbed gcloud binary to verify split updates and error guards."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log_file = tmp_path / "gcloud_calls.log"

    stub_gcloud = bin_dir / "gcloud"
    stub_gcloud.write_text(
        "#!/usr/bin/env bash\n"
        f'echo "$*" >> "{log_file}"\n'
        'case "$*" in\n'
        '  *"projects describe"*) echo "105792947502" ;;\n'
        '  *"insights-configs describe"*"value(state)"*) echo "COMPLETE" ;;\n'
        '  *"insights-configs describe"*"--format=json"*)\n'
        '    echo \'{"state": "COMPLETE", "runtimeConfigs": [{"uri": "//run.googleapis.com/projects/105792947502/locations/us-central1/services/conductor-v3-frontend-prod", "state": "LINKED"}]}\'\n'
        '    ;;\n'
        '  *"insights-configs update"*"--artifact-uri="*)\n'
        + ('    exit 1\n' if fail_artifact_link else '    echo "{}"\n')
        + '    ;;\n'
        '  *) echo "ok" ;;\n'
        'esac\n'
    )
    stub_gcloud.chmod(0o755)

    env = os.environ.copy()
    env["PATH"] = f"{bin_dir}:{env.get('PATH', '')}"

    res = subprocess.run(
        ["bash", str(SCRIPT_PATH)],
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert res.returncode == 0, f"Script failed under stubbed gcloud:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"

    calls = log_file.read_text().splitlines()
    update_calls = [c for c in calls if "insights-configs update" in c]
    assert len(update_calls) == 2, f"Expected 2 separate update calls, got: {update_calls}"
    assert "--run-discovery" in update_calls[0] and "--artifact-uri=" not in update_calls[0]
    assert "--artifact-uri=" in update_calls[1] and "--build-project=riccardo-blog-test-v1" in update_calls[1]
    assert "--run-discovery" not in update_calls[1]

    if fail_artifact_link:
        assert "NOTICE: Frontend artifact linking deferred" in res.stdout
    assert any("deployment-events list" in c for c in calls)
    assert any("developerconnect.googleapis.com%2Fsdlc_deployment" in c for c in calls)
