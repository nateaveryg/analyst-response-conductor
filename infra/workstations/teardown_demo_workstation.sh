#!/usr/bin/env bash
# ==============================================================================
# Teardown Demo Cloud Workstation & Cluster (Cost Management)
# Target: Clean up compute resources after demo
# ==============================================================================
set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)

PROJECT_ID="${PROJECT_ID:-riccardo-blog-test-v1}"
REGION="${REGION:-us-central1}"
CLUSTER_NAME="${CLUSTER_NAME:-conductor-v3-workstation-cluster}"
CONFIG_NAME="${CONFIG_NAME:-conductor-v3-dev-workstation}"
WORKSTATION_NAME="${WORKSTATION_NAME:-nokia-ebc-demo}"
DRY_RUN="${DRY_RUN:-false}"

echo "================================================================================"
echo " Cloud Workstations Teardown"
echo " Project:     ${PROJECT_ID}"
echo " Region:      ${REGION}"
echo " Cluster:     ${CLUSTER_NAME}"
echo " Config:      ${CONFIG_NAME}"
echo " Workstation: ${WORKSTATION_NAME}"
echo "================================================================================"

if [ "$DRY_RUN" = "true" ]; then
  echo "[DRY-RUN] Simulating teardown for workstation ${WORKSTATION_NAME}, config ${CONFIG_NAME}, and cluster ${CLUSTER_NAME}."
  echo "[DRY-RUN] All resources would be cleanly removed."
  exit 0
fi

echo "[1/4] Deleting Workstation Instance: ${WORKSTATION_NAME}..."
if gcloud workstations describe "${WORKSTATION_NAME}" --cluster="${CLUSTER_NAME}" --config="${CONFIG_NAME}" --region="${REGION}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
  gcloud workstations delete "${WORKSTATION_NAME}" \
    --cluster="${CLUSTER_NAME}" \
    --config="${CONFIG_NAME}" \
    --region="${REGION}" \
    --project="${PROJECT_ID}" \
    --quiet
  echo "✓ Workstation instance ${WORKSTATION_NAME} deleted."
else
  echo "Workstation ${WORKSTATION_NAME} does not exist."
fi

echo "[2/4] Deleting Workstation Configuration: ${CONFIG_NAME}..."
if gcloud workstations configs describe "${CONFIG_NAME}" --cluster="${CLUSTER_NAME}" --region="${REGION}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
  gcloud workstations configs delete "${CONFIG_NAME}" \
    --cluster="${CLUSTER_NAME}" \
    --region="${REGION}" \
    --project="${PROJECT_ID}" \
    --quiet
  echo "✓ Workstation configuration ${CONFIG_NAME} deleted."
else
  echo "Configuration ${CONFIG_NAME} does not exist."
fi

echo "[3/4] Deleting Workstation Cluster: ${CLUSTER_NAME}..."
if gcloud workstations clusters describe "${CLUSTER_NAME}" --region="${REGION}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
  gcloud workstations clusters delete "${CLUSTER_NAME}" \
    --region="${REGION}" \
    --project="${PROJECT_ID}" \
    --quiet
  echo "✓ Workstation cluster ${CLUSTER_NAME} deleted."
else
  echo "Cluster ${CLUSTER_NAME} does not exist."
fi

echo "[4/4] Cleaning up demo Cloud NAT and Router..."
if gcloud compute routers nats describe conductor-demo-nat --router=conductor-demo-router --region="${REGION}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
  gcloud compute routers nats delete conductor-demo-nat --router=conductor-demo-router --region="${REGION}" --project="${PROJECT_ID}" --quiet
  echo "✓ Demo Cloud NAT deleted."
fi
if gcloud compute routers describe conductor-demo-router --region="${REGION}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
  gcloud compute routers delete conductor-demo-router --region="${REGION}" --project="${PROJECT_ID}" --quiet
  echo "✓ Demo Cloud Router deleted."
fi

echo ""
echo "================================================================================"
echo " ✓ All demo workstation resources successfully torn down. Zero ongoing billing."
echo "================================================================================"
