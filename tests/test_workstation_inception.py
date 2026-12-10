"""
Test suite for Cloud Workstations & Antigravity Developer Inception.
"""

import os
from pathlib import Path
import subprocess
import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
CLUSTER_MANIFEST = REPO_ROOT / "infra" / "workstations" / "workstation-cluster.yaml"
CONFIG_MANIFEST = REPO_ROOT / "infra" / "workstations" / "workstation-config.yaml"
README_FILE = REPO_ROOT / "infra" / "workstations" / "README.md"
ARTIFACT_DIR = Path("/usr/local/google/home/averyn/.gemini/jetski/brain/628981e3-23d7-432a-b87c-34a1eacc04af")


class TestWorkstationInception:
    def test_workstation_cluster_configuration(self):
        assert CLUSTER_MANIFEST.exists()
        with open(CLUSTER_MANIFEST, "r") as f:
            cluster = yaml.safe_load(f)

        assert cluster.get("kind") == "WorkstationCluster"
        spec = cluster.get("spec", {})
        private_config = spec.get("privateClusterConfig", {})
        assert private_config.get("enablePrivateEndpoint") is True
        labels = cluster.get("metadata", {}).get("labels", {})
        assert labels.get("sovereignty-level") == "3gpp-compliant"

    def test_workstation_config_spec(self):
        assert CONFIG_MANIFEST.exists()
        with open(CONFIG_MANIFEST, "r") as f:
            cfg = yaml.safe_load(f)

        assert cfg.get("kind") == "WorkstationConfig"
        spec = cfg.get("spec", {})
        host = spec.get("host", {}).get("gceInstance", {})
        assert host.get("disablePublicIpAddresses") is True
        assert host.get("machineType") == "e2-standard-16"

        container = spec.get("container", {})
        env = container.get("env", {})
        assert env.get("ANTIGRAVITY_ENABLED") == "true"
        assert env.get("SOVEREIGN_TELECOM_MODE") == "3GPP_RELEASE_18"
        assert env.get("GO_VERSION") == "1.27.5"

        encryption = spec.get("encryptionKey", {})
        assert "workstation-cmek" in encryption.get("kmsKey", "")

        # Verify automation scripts default to manifest cluster and config names and execute cleanly in DRY_RUN mode
        prov_script = REPO_ROOT / "infra" / "workstations" / "provision_demo_workstation.sh"
        tear_script = REPO_ROOT / "infra" / "workstations" / "teardown_demo_workstation.sh"
        assert prov_script.exists() and tear_script.exists()
        assert 'CLUSTER_NAME="${CLUSTER_NAME:-conductor-v3-workstation-cluster}"' in prov_script.read_text()
        assert 'CONFIG_NAME="${CONFIG_NAME:-conductor-v3-dev-workstation}"' in prov_script.read_text()
        assert 'CLUSTER_NAME="${CLUSTER_NAME:-conductor-v3-workstation-cluster}"' in tear_script.read_text()
        assert 'CONFIG_NAME="${CONFIG_NAME:-conductor-v3-dev-workstation}"' in tear_script.read_text()

        dry_env = {**os.environ, "DRY_RUN": "true"}
        for run_cwd in (REPO_ROOT, REPO_ROOT / "infra" / "workstations"):
            prov_res = subprocess.run(
                ["bash", str(prov_script)],
                cwd=str(run_cwd),
                env=dry_env,
                capture_output=True,
                text=True,
                check=False,
            )
            assert prov_res.returncode == 0, f"provision_demo_workstation.sh DRY_RUN failed from {run_cwd}: {prov_res.stderr}"
            assert "Cluster schema valid: conductor-v3-workstation-cluster" in prov_res.stdout
            assert "enablePrivateEndpoint = True" in prov_res.stdout
            assert "machineType = e2-standard-16" in prov_res.stdout
            assert "disablePublicIpAddresses = True" in prov_res.stdout
            assert "Disk & Shielded VM valid: bootDiskSizeGb = 200 / pdSizeGb = 250" in prov_res.stdout
            assert "Antigravity & 3GPP mode valid: true / 3GPP_RELEASE_18" in prov_res.stdout

        tear_res = subprocess.run(
            ["bash", str(tear_script)],
            cwd=str(REPO_ROOT / "infra" / "workstations"),
            env=dry_env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert tear_res.returncode == 0, f"teardown_demo_workstation.sh DRY_RUN failed: {tear_res.stderr}"
        assert "Simulating teardown for workstation nokia-ebc-demo, config conductor-v3-dev-workstation, and cluster conductor-v3-workstation-cluster" in tear_res.stdout

    def test_workstation_scripts_dry_run_false_with_mock_gcloud(self, tmp_path: Path):
        prov_script = REPO_ROOT / "infra" / "workstations" / "provision_demo_workstation.sh"
        tear_script = REPO_ROOT / "infra" / "workstations" / "teardown_demo_workstation.sh"
        gcloud_log = tmp_path / "gcloud_calls.log"
        fake_gcloud = tmp_path / "gcloud"
        fake_gcloud.write_text(
            "#!/usr/bin/env bash\n"
            f'echo "$*" >> "{gcloud_log}"\n'
            'if [[ "$*" == *"describe"* ]]; then\n'
            '  if [[ "${MOCK_DESCRIBE_EXISTS:-false}" == "true" ]]; then\n'
            '    echo "mock-workstation.cloud.google.com"\n'
            '    exit 0\n'
            '  fi\n'
            '  exit 1\n'
            'fi\n'
            'if [[ "$*" == *"workstations ssh"* ]]; then\n'
            '  cat >/dev/null || true\n'
            '  exit 0\n'
            'fi\n'
            'exit 0\n',
            encoding="utf-8",
        )
        fake_gcloud.chmod(0o755)

        env_prov = {
            **os.environ,
            "DRY_RUN": "false",
            "MOCK_DESCRIBE_EXISTS": "false",
            "PATH": f"{tmp_path}:{os.environ.get('PATH', '')}",
        }
        prov_res = subprocess.run(
            ["bash", str(prov_script)],
            cwd=str(tmp_path),
            env=env_prov,
            capture_output=True,
            text=True,
            check=False,
        )
        assert prov_res.returncode == 0, f"provision_demo_workstation.sh DRY_RUN=false failed: {prov_res.stderr}\n{prov_res.stdout}"
        calls = gcloud_log.read_text(encoding="utf-8")
        assert "workstations clusters create conductor-v3-workstation-cluster" in calls
        assert "--enable-private-endpoint" in calls
        assert "workstations configs create conductor-v3-dev-workstation" in calls
        assert "--machine-type=e2-standard-16" in calls
        assert "--boot-disk-size=200" in calls
        assert "--pd-disk-size=250" in calls
        assert "--pd-reclaim-policy=RETAIN" in calls
        assert "--service-account=105792947502-compute@developer.gserviceaccount.com" in calls
        assert "--disable-public-ip-addresses" in calls
        assert "workstation-cmek" in calls
        assert "dev-workstation:latest" in calls
        assert "ANTIGRAVITY_ENABLED=true" in calls
        assert "SOVEREIGN_TELECOM_MODE=3GPP_RELEASE_18" in calls
        assert "workstations create nokia-ebc-demo" in calls
        assert "workstations start nokia-ebc-demo" in calls

        gcloud_log.write_text("", encoding="utf-8")
        env_tear = {
            **env_prov,
            "MOCK_DESCRIBE_EXISTS": "true",
        }
        tear_res = subprocess.run(
            ["bash", str(tear_script)],
            cwd=str(tmp_path),
            env=env_tear,
            capture_output=True,
            text=True,
            check=False,
        )
        assert tear_res.returncode == 0, f"teardown_demo_workstation.sh DRY_RUN=false failed: {tear_res.stderr}\n{tear_res.stdout}"
        tear_calls = gcloud_log.read_text(encoding="utf-8")
        assert "workstations delete nokia-ebc-demo" in tear_calls
        assert "workstations configs delete conductor-v3-dev-workstation" in tear_calls
        assert "workstations clusters delete conductor-v3-workstation-cluster" in tear_calls
        assert "compute routers nats delete conductor-demo-nat" in tear_calls
        assert "compute routers delete conductor-demo-router" in tear_calls

    def test_readme_contains_sovereignty_and_antigravity(self):
        assert README_FILE.exists()
        content = README_FILE.read_text()
        assert "3GPP" in content
        assert "Antigravity" in content
        assert "Developer Connect" in content

    def test_one_pager_workstations_developer_connect_jetski_and_diagram(self):
        one_pager = REPO_ROOT / "docs" / "DEV2PROD_PIPELINE_ONE_PAGER.md"
        docx_file = REPO_ROOT / "docs" / "DEV2PROD_PIPELINE_ONE_PAGER.docx"
        diagram_file = REPO_ROOT / "docs" / "images" / "workstation_jetski_sandbox_pipeline_diagram.jpg"
        artifact_md = ARTIFACT_DIR / "rficonductor_pipeline_one_pager.md"
        artifact_diagram = ARTIFACT_DIR / "workstation_jetski_sandbox_pipeline_diagram.jpg"

        assert one_pager.exists() and one_pager.stat().st_size > 0
        assert docx_file.exists() and docx_file.stat().st_size > 0
        assert diagram_file.exists() and diagram_file.stat().st_size > 100_000
        assert artifact_md.exists() and artifact_md.stat().st_size > 0
        assert artifact_diagram.exists() and artifact_diagram.stat().st_size > 100_000

        # Validate JPEG header/footer and byte parity of the Nano Banana diagram
        raw_img = diagram_file.read_bytes()
        assert raw_img[:3] == b"\xff\xd8\xff"
        assert raw_img[-2:] == b"\xff\xd9"
        assert artifact_diagram.read_bytes() == raw_img

        content = one_pager.read_text(encoding="utf-8")
        artifact_content = artifact_md.read_text(encoding="utf-8")
        assert "images/workstation_jetski_sandbox_pipeline_diagram.jpg" in content
        assert str(artifact_diagram) in artifact_content

        # R1: Cloud Workstations & Developer Connect
        for required_r1 in [
            "conductor-v3-workstation-cluster",
            "conductor-v3-dev-workstation",
            "workstation-cluster.yaml",
            "workstation-config.yaml",
            "enablePrivateEndpoint: true",
            "disablePublicIpAddresses: true",
            "e2-standard-16",
            "workstation-cmek",
            "telecom_perimeter",
            "3GPP_RELEASE_18",
            "provision_demo_workstation.sh",
            "teardown_demo_workstation.sh",
            "projects/riccardo-blog-test-v1/locations/us-east4/connections/github-testing-02/gitRepositoryLinks/nateaveryg-analyst-response-conductor",
            "conductor-v3-frontend-ci-trigger.yaml",
            "conductor-v3-ci-trigger.yaml",
            "cloudbuild-agent-engine.yaml",
        ]:
            assert required_r1 in content, f"Missing R1 term in 1-pager: {required_r1}"
            assert required_r1 in artifact_content, f"Missing R1 term in artifact 1-pager: {required_r1}"

        # R2: Dual-Layer Sandbox Architecture
        for required_r2 in [
            "infra/terraform/demo_sandboxes/",
            "google_cloud_run_v2_service",
            "test_and_deploy_sandboxes.sh",
            "SANDBOX_MODE",
            "--sandbox",
            "skaffold-v3.yaml",
            "evaluate_production_agent.py",
            "golden_eval_dataset.json",
            "canary-25",
            "canary-50",
        ]:
            assert required_r2 in content, f"Missing R2 term in 1-pager: {required_r2}"
            assert required_r2 in artifact_content, f"Missing R2 term in artifact 1-pager: {required_r2}"

        # R3: Jetski (Antigravity) Inner-Loop & Outer-Loop
        for required_r3 in [
            "Jetski",
            "dev-workstation:latest",
            "ANTIGRAVITY_ENABLED",
            "/teamwork-preview",
            "Playwright",
            "verify_frontend.py",
            "verify_cloudrun_v3.sh",
            "verify_gateway.py",
            "verify_agent_engine.go",
        ]:
            assert required_r3 in content, f"Missing R3 term in 1-pager: {required_r3}"
            assert required_r3 in artifact_content, f"Missing R3 term in artifact 1-pager: {required_r3}"

