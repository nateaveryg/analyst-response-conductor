#!/usr/bin/env bash
# ==============================================================================
# Provision Demo Cloud Workstation (Option A: Live Browser IDE Demo)
# Target: Nokia EBC & Executive Architecture Demonstration
# ==============================================================================
set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
REPO_ROOT=$(cd "${SCRIPT_DIR}/../.." && pwd)

PROJECT_ID="${PROJECT_ID:-riccardo-blog-test-v1}"
REGION="${REGION:-us-central1}"
CLUSTER_NAME="${CLUSTER_NAME:-conductor-v3-workstation-cluster}"
CONFIG_NAME="${CONFIG_NAME:-conductor-v3-dev-workstation}"
WORKSTATION_NAME="${WORKSTATION_NAME:-nokia-ebc-demo}"
DRY_RUN="${DRY_RUN:-false}"

PYTHON_BIN="python3"
if [ -x "${REPO_ROOT}/.venv/bin/python3" ]; then
  PYTHON_BIN="${REPO_ROOT}/.venv/bin/python3"
fi

echo "================================================================================"
echo " Cloud Workstations Provisioning: Option A (Live Browser IDE Demo)"
echo " Project:     ${PROJECT_ID}"
echo " Region:      ${REGION}"
echo " Cluster:     ${CLUSTER_NAME}"
echo " Config:      ${CONFIG_NAME} (e2-standard-16, CMEK, Antigravity, 3GPP)"
echo " Workstation: ${WORKSTATION_NAME}"
echo "================================================================================"

if [ "$DRY_RUN" = "true" ]; then
  echo "[DRY-RUN] Validating Cloud Workstations configuration schema..."
  "${PYTHON_BIN}" - "${SCRIPT_DIR}" <<'PYEOF'
import pathlib
import sys
import yaml

script_dir = pathlib.Path(sys.argv[1])
with open(script_dir / "workstation-cluster.yaml", encoding="utf-8") as f:
    cluster = yaml.safe_load(f)
with open(script_dir / "workstation-config.yaml", encoding="utf-8") as f:
    cfg = yaml.safe_load(f)

assert cluster.get("kind") == "WorkstationCluster", "Invalid kind in workstation-cluster.yaml"
assert cluster["metadata"]["name"] == "conductor-v3-workstation-cluster", "Unexpected cluster name"
assert cluster["spec"]["privateClusterConfig"]["enablePrivateEndpoint"] is True, "enablePrivateEndpoint must be true"
assert cluster["metadata"]["labels"]["sovereignty-level"] == "3gpp-compliant", "sovereignty-level must be 3gpp-compliant"
assert "telecom_perimeter" in cluster["spec"]["annotations"]["workstations.cloud.google.com/vpc-sc-perimeter"], "Missing telecom_perimeter VPC-SC annotation"

gce = cfg["spec"]["host"]["gceInstance"]
shielded = gce.get("shieldedInstanceConfig", {})
pd = cfg["spec"]["persistentDirectories"][0]["gcePd"]
env = cfg["spec"]["container"]["env"]
kms_key = cfg["spec"]["encryptionKey"]["kmsKey"]
assert cfg.get("kind") == "WorkstationConfig", "Invalid kind in workstation-config.yaml"
assert cfg["metadata"]["name"] == "conductor-v3-dev-workstation", "Unexpected config name"
assert gce["machineType"] == "e2-standard-16", "machineType must be e2-standard-16"
assert gce["bootDiskSizeGb"] == 200, "bootDiskSizeGb must be 200"
assert gce["disablePublicIpAddresses"] is True, "disablePublicIpAddresses must be true"
assert shielded.get("enableSecureBoot") is True and shielded.get("enableVtpm") is True and shielded.get("enableIntegrityMonitoring") is True, "Shielded VM flags must be enabled"
assert pd["sizeGb"] == 250 and pd["diskType"] == "pd-ssd" and pd["reclaimPolicy"] == "RETAIN", "Persistent disk spec mismatch"
assert "workstation-cmek" in kms_key, "CMEK key must reference workstation-cmek"
assert env.get("ANTIGRAVITY_ENABLED") == "true", "ANTIGRAVITY_ENABLED must be 'true'"
assert env.get("SOVEREIGN_TELECOM_MODE") == "3GPP_RELEASE_18", "SOVEREIGN_TELECOM_MODE must be '3GPP_RELEASE_18'"

print("✓ Cluster schema valid:", cluster["metadata"]["name"])
print("✓ Private endpoint enforcement: enablePrivateEndpoint =", cluster["spec"]["privateClusterConfig"]["enablePrivateEndpoint"])
print("✓ Config schema valid: machineType =", gce["machineType"])
print("✓ Private IP enforcement: disablePublicIpAddresses =", gce["disablePublicIpAddresses"])
print("✓ Disk & Shielded VM valid: bootDiskSizeGb =", gce["bootDiskSizeGb"], "/ pdSizeGb =", pd["sizeGb"])
print("✓ CMEK key valid:", kms_key)
print("✓ Antigravity & 3GPP mode valid:", env["ANTIGRAVITY_ENABLED"], "/", env["SOVEREIGN_TELECOM_MODE"])
PYEOF
  echo "[DRY-RUN] Validation completed successfully. Set DRY_RUN=false to spin up live compute."
  exit 0
fi

echo "[1/5] Checking/Creating Workstation Cluster: ${CLUSTER_NAME}..."
if ! gcloud workstations clusters describe "${CLUSTER_NAME}" --region="${REGION}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
  echo "Creating cluster ${CLUSTER_NAME} with private endpoint..."
  gcloud workstations clusters create "${CLUSTER_NAME}" \
    --region="${REGION}" \
    --project="${PROJECT_ID}" \
    --network="projects/${PROJECT_ID}/global/networks/conductor-v3-vpc" \
    --subnetwork="projects/${PROJECT_ID}/regions/${REGION}/subnetworks/workstation-subnet" \
    --enable-private-endpoint \
    --quiet
else
  echo "✓ Workstation cluster ${CLUSTER_NAME} already exists."
fi

echo "[2/5] Checking/Creating Workstation Configuration: ${CONFIG_NAME}..."
if ! gcloud workstations configs describe "${CONFIG_NAME}" --cluster="${CLUSTER_NAME}" --region="${REGION}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
  echo "Creating config ${CONFIG_NAME} (e2-standard-16, private IP, CMEK, Antigravity, 3GPP)..."
  gcloud workstations configs create "${CONFIG_NAME}" \
    --cluster="${CLUSTER_NAME}" \
    --region="${REGION}" \
    --project="${PROJECT_ID}" \
    --machine-type="e2-standard-16" \
    --boot-disk-size=200 \
    --disable-public-ip-addresses \
    --shielded-secure-boot \
    --shielded-vtpm \
    --shielded-integrity-monitoring \
    --service-account="105792947502-compute@developer.gserviceaccount.com" \
    --kms-key="projects/${PROJECT_ID}/locations/${REGION}/keyRings/binauthz/cryptoKeys/workstation-cmek" \
    --container-custom-image="us-central1-docker.pkg.dev/${PROJECT_ID}/conductor-repo/dev-workstation:latest" \
    --container-env="ANTIGRAVITY_ENABLED=true,ANTIGRAVITY_INDEXING_THREADS=16,ANTIGRAVITY_MAX_FILE_SIZE_MB=100,SOVEREIGN_TELECOM_MODE=3GPP_RELEASE_18,GO_VERSION=1.27.5,PYTHON_VERSION=3.11,GOPATH=/home/user/go,CLOUDSDK_CORE_PROJECT=${PROJECT_ID}" \
    --pd-disk-size=250 \
    --pd-disk-type="pd-ssd" \
    --pd-reclaim-policy="RETAIN" \
    --idle-timeout=7200 \
    --running-timeout=43200 \
    --quiet
else
  echo "✓ Workstation config ${CONFIG_NAME} already exists."
fi

echo "[3/5] Checking/Creating Workstation Instance: ${WORKSTATION_NAME}..."
if ! gcloud workstations describe "${WORKSTATION_NAME}" --cluster="${CLUSTER_NAME}" --config="${CONFIG_NAME}" --region="${REGION}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
  echo "Creating workstation instance ${WORKSTATION_NAME}..."
  gcloud workstations create "${WORKSTATION_NAME}" \
    --cluster="${CLUSTER_NAME}" \
    --config="${CONFIG_NAME}" \
    --region="${REGION}" \
    --project="${PROJECT_ID}" \
    --quiet
else
  echo "✓ Workstation instance ${WORKSTATION_NAME} already exists."
fi

echo "[4/5] Starting Workstation Instance: ${WORKSTATION_NAME}..."
gcloud workstations start "${WORKSTATION_NAME}" \
  --cluster="${CLUSTER_NAME}" \
  --config="${CONFIG_NAME}" \
  --region="${REGION}" \
  --project="${PROJECT_ID}" \
  --quiet

echo "[5/5] Synchronizing repository files into workstation workspace..."
tar -C "${REPO_ROOT}" --exclude='.git' --exclude='.venv' --exclude='.pytest_cache' --exclude='.agents' --exclude='__pycache__' --exclude='*.log' -cf - . | gcloud workstations ssh "${WORKSTATION_NAME}" \
  --cluster="${CLUSTER_NAME}" \
  --config="${CONFIG_NAME}" \
  --region="${REGION}" \
  --project="${PROJECT_ID}" \
  --command="mkdir -p /home/user/rficonductorv2 && tar -xf - -C /home/user/rficonductorv2 && cd /home/user/rficonductorv2 && rm -rf .git && git init -b main && git config user.email 'averyn@google.com' && git config user.name 'Nate Avery' && git add . && git commit -m 'feat(conductor): sovereign telecom reference architecture v3.3.1' && git remote add origin https://github.com/nateaveryg/analyst-response-conductor.git" \
  --quiet || echo "⚠️ Notice: Files can also be synced manually via gcloud workstations ssh."

HOST_URL=$(gcloud workstations describe "${WORKSTATION_NAME}" \
  --cluster="${CLUSTER_NAME}" \
  --config="${CONFIG_NAME}" \
  --region="${REGION}" \
  --project="${PROJECT_ID}" \
  --format="value(host)" 2>/dev/null || echo "workstations.cloud.google.com")

echo ""
echo "================================================================================"
echo " ✓ Cloud Workstation Ready for Live Demonstration!"
echo " IDE Access URL: https://${HOST_URL}"
echo " Web Console:    https://console.cloud.google.com/workstations/details/${REGION}/${CLUSTER_NAME}/${CONFIG_NAME}/${WORKSTATION_NAME}?project=${PROJECT_ID}"
echo "================================================================================"
echo "Remember to run ./infra/workstations/teardown_demo_workstation.sh after the demo."
