"""
Test suite for Cloud Workstations & Antigravity Developer Inception.
"""

from pathlib import Path
import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
CLUSTER_MANIFEST = REPO_ROOT / "infra" / "workstations" / "workstation-cluster.yaml"
CONFIG_MANIFEST = REPO_ROOT / "infra" / "workstations" / "workstation-config.yaml"
README_FILE = REPO_ROOT / "infra" / "workstations" / "README.md"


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
        assert env.get("GO_VERSION") == "1.24"

        encryption = spec.get("encryptionKey", {})
        assert "workstation-cmek" in encryption.get("kmsKey", "")

        # Verify automation scripts default to manifest cluster and config names
        prov_script = REPO_ROOT / "infra" / "workstations" / "provision_demo_workstation.sh"
        tear_script = REPO_ROOT / "infra" / "workstations" / "teardown_demo_workstation.sh"
        assert prov_script.exists() and tear_script.exists()
        assert 'CLUSTER_NAME="${CLUSTER_NAME:-conductor-v3-workstation-cluster}"' in prov_script.read_text()
        assert 'CONFIG_NAME="${CONFIG_NAME:-conductor-v3-dev-workstation}"' in prov_script.read_text()
        assert 'CLUSTER_NAME="${CLUSTER_NAME:-conductor-v3-workstation-cluster}"' in tear_script.read_text()
        assert 'CONFIG_NAME="${CONFIG_NAME:-conductor-v3-dev-workstation}"' in tear_script.read_text()

    def test_readme_contains_sovereignty_and_antigravity(self):
        assert README_FILE.exists()
        content = README_FILE.read_text()
        assert "3GPP" in content
        assert "Antigravity" in content
        assert "Developer Connect" in content
