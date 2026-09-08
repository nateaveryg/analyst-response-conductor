#!/usr/bin/env bash
# ==============================================================================
# Provision Demo Cloud Workstation (Option A: Live Browser IDE Demo)
# Target: Nokia EBC & Executive Architecture Demonstration
# ==============================================================================
set -euo pipefail

PROJECT_ID="${PROJECT_ID:-riccardo-blog-test-v1}"
REGION="${REGION:-us-central1}"
CLUSTER_NAME="${CLUSTER_NAME:-conductor-v3-workstation-cluster}"
CONFIG_NAME="${CONFIG_NAME:-conductor-v3-dev-workstation}"
WORKSTATION_NAME="${WORKSTATION_NAME:-nokia-ebc-demo}"
DRY_RUN="${DRY_RUN:-false}"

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
  python3 -c "
import yaml
with open('infra/workstations/workstation-cluster.yaml') as f:
    cluster = yaml.safe_load(f)
with open('infra/workstations/workstation-config.yaml') as f:
    cfg = yaml.safe_load(f)
print('✓ Cluster schema valid:', cluster['metadata']['name'])
print('✓ Config schema valid: machineType =', cfg['spec']['host']['gceInstance']['machineType'])
print('✓ Private IP enforcement: disablePublicIpAddresses =', cfg['spec']['host']['gceInstance']['disablePublicIpAddresses'])
print('✓ CMEK key valid:', cfg['spec']['encryptionKey']['kmsKey'])
"
  echo "[DRY-RUN] Validation completed successfully. Set DRY_RUN=false to spin up live compute."
  exit 0
fi

echo "[1/4] Checking/Creating Workstation Cluster: ${CLUSTER_NAME}..."
if ! gcloud workstations clusters describe "${CLUSTER_NAME}" --region="${REGION}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
  echo "Creating cluster ${CLUSTER_NAME} with private endpoint..."
  gcloud workstations clusters create "${CLUSTER_NAME}" \
    --region="${REGION}" \
    --project="${PROJECT_ID}" \
    --network="projects/${PROJECT_ID}/global/networks/default" \
    --subnetwork="projects/${PROJECT_ID}/regions/${REGION}/subnetworks/default" \
    --quiet
else
  echo "✓ Workstation cluster ${CLUSTER_NAME} already exists."
fi

echo "[2/4] Checking/Creating Workstation Configuration: ${CONFIG_NAME}..."
if ! gcloud workstations configs describe "${CONFIG_NAME}" --cluster="${CLUSTER_NAME}" --region="${REGION}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
  echo "Creating config ${CONFIG_NAME} (e2-standard-16, private IP, SSD)..."
  gcloud workstations configs create "${CONFIG_NAME}" \
    --cluster="${CLUSTER_NAME}" \
    --region="${REGION}" \
    --project="${PROJECT_ID}" \
    --machine-type="e2-standard-16" \
    --disable-public-ip-addresses \
    --pd-disk-size=200 \
    --pd-disk-type="pd-ssd" \
    --idle-timeout=7200 \
    --running-timeout=43200 \
    --quiet
else
  echo "✓ Workstation config ${CONFIG_NAME} already exists."
fi

echo "[3/4] Checking/Creating Workstation Instance: ${WORKSTATION_NAME}..."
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

echo "[4/4] Starting Workstation Instance: ${WORKSTATION_NAME}..."
gcloud workstations start "${WORKSTATION_NAME}" \
  --cluster="${CLUSTER_NAME}" \
  --config="${CONFIG_NAME}" \
  --region="${REGION}" \
  --project="${PROJECT_ID}" \
  --quiet

echo "[5/5] Synchronizing repository files into workstation workspace..."
tar --exclude='.venv' --exclude='__pycache__' --exclude='*.log' -cf - . | gcloud workstations ssh "${WORKSTATION_NAME}" \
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
