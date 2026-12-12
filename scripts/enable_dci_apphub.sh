#!/usr/bin/env bash
# ==============================================================================
# Enable Developer Connect Insights (DCI) GA and App Hub
# Project: riccardo-blog-test-v1 | Region: us-central1
# ==============================================================================
set -euo pipefail

# Configuration variables
PROJECT_ID="riccardo-blog-test-v1"
REGION="us-central1"
APP_ID="conductor-app"
APP_DISPLAY_NAME="Conductor Autonomous Agent Platform"
SERVICE_NAME="conductor-v3-backend-prod"
INSIGHTS_CONFIG_ID="conductor-insights"

echo "=== [1/6] Verifying project and credentials ==="
gcloud config set project "${PROJECT_ID}"
PROJECT_NUM=$(gcloud projects describe "${PROJECT_ID}" --format="value(projectNumber)")
echo "Target project: ${PROJECT_ID} (${PROJECT_NUM})"

echo "=== [2/6] Enabling required Google Cloud APIs ==="
gcloud services enable \
  developerconnect.googleapis.com \
  apphub.googleapis.com \
  cloudasset.googleapis.com \
  containeranalysis.googleapis.com \
  logging.googleapis.com

echo "=== [3/6] Provisioning Developer Connect Service Identity ==="
gcloud beta services identity create \
  --service=developerconnect.googleapis.com \
  --project="${PROJECT_NUM}" || true

SERVICE_AGENT="service-${PROJECT_NUM}@gcp-sa-devconnect.iam.gserviceaccount.com"
echo "Developer Connect Service Agent: ${SERVICE_AGENT}"

echo "=== [4/6] Granting IAM roles to Service Agent ==="
gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
  --member="serviceAccount:${SERVICE_AGENT}" \
  --role="roles/developerconnect.serviceAgent" \
  --condition=None

gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
  --member="serviceAccount:${SERVICE_AGENT}" \
  --role="roles/developerconnect.insightsAgent" \
  --condition=None

echo "=== [5/6] Provisioning App Hub Application and Service ==="
# Check if App Hub application exists
if ! gcloud apphub applications describe "${APP_ID}" --location="${REGION}" &>/dev/null; then
  echo "Creating App Hub application: ${APP_ID}..."
  gcloud apphub applications create "${APP_ID}" \
    --location="${REGION}" \
    --scope-type=REGIONAL \
    --display-name="${APP_DISPLAY_NAME}" \
    --description="Enterprise multi-agent conductor platform spanning Cloud Run and Vertex AI." \
    --criticality-type=MISSION_CRITICAL \
    --environment-type=PRODUCTION
else
  echo "App Hub application ${APP_ID} already exists."
fi

if gcloud apphub applications services describe "${SERVICE_NAME}" --application="${APP_ID}" --location="${REGION}" &>/dev/null; then
  echo "Service ${SERVICE_NAME} already registered in ${APP_ID}."
else
  # Locate discovered service ID for conductor-v3-backend-prod
  DISCOVERED_SERVICE_ID=$(gcloud apphub discovered-services list \
    --location="${REGION}" \
    --filter="conductor-v3-backend-prod" \
    --format="value(name)" | head -n 1)

  if [ -n "${DISCOVERED_SERVICE_ID}" ]; then
    echo "Discovered service located: ${DISCOVERED_SERVICE_ID}"
    echo "Registering ${SERVICE_NAME} to ${APP_ID}..."
    gcloud apphub applications services create "${SERVICE_NAME}" \
      --application="${APP_ID}" \
      --location="${REGION}" \
      --discovered-service="${DISCOVERED_SERVICE_ID}" \
      --display-name="Conductor Production Engine" \
      --criticality-type=MISSION_CRITICAL \
      --environment-type=PRODUCTION
  else
    echo "WARNING: Discovered service for conductor-v3-backend-prod not found and not registered."
  fi
fi

echo "=== [6/6] Creating Developer Connect Insights Configuration ==="
APP_RESOURCE_URI="projects/${PROJECT_ID}/locations/${REGION}/applications/${APP_ID}"

if ! gcloud developer-connect insights-configs describe "${INSIGHTS_CONFIG_ID}" --location="${REGION}" &>/dev/null; then
  echo "Creating insights configuration: ${INSIGHTS_CONFIG_ID}..."
  gcloud developer-connect insights-configs create "${INSIGHTS_CONFIG_ID}" \
    --location="${REGION}" \
    --app-hub-application="${APP_RESOURCE_URI}" \
    --artifact-config="uri=${REGION}-docker.pkg.dev/${PROJECT_ID}/conductor-repo/conductor-v3,buildProject=${PROJECT_ID}" \
    --quiet
else
  echo "Insights configuration ${INSIGHTS_CONFIG_ID} already exists."
fi

echo "=== Verification ==="
gcloud developer-connect insights-configs describe "${INSIGHTS_CONFIG_ID}" --location="${REGION}"
echo "Developer Connect Insights and App Hub successfully configured!"
