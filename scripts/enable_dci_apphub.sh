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
BACKEND_ARTIFACT_URI="${REGION}-docker.pkg.dev/${PROJECT_ID}/conductor-repo/conductor-v3"
FRONTEND_ARTIFACT_URI="${REGION}-docker.pkg.dev/${PROJECT_ID}/conductor-repo/conductor-v3-frontend"

register_apphub_cloudrun_service() {
  local svc_id="$1"
  local display_name="$2"
  local criticality_type="$3"
  local environment_type="$4"

  if gcloud apphub applications services describe "${svc_id}" \
    --application="${APP_ID}" \
    --location="${REGION}" \
    --project="${PROJECT_ID}" &>/dev/null; then
    echo "Service ${svc_id} already registered in ${APP_ID}."
    return 0
  fi

  local service_uri="//run.googleapis.com/projects/${PROJECT_NUM}/locations/${REGION}/services/${svc_id}"
  local discovered_service_id
  discovered_service_id=$(gcloud apphub discovered-services list \
    --location="${REGION}" \
    --project="${PROJECT_ID}" \
    --filter="serviceReference.uri=\"${service_uri}\"" \
    --format="value(name)" | head -n 1 || true)

  if [ -n "${discovered_service_id}" ]; then
    echo "Discovered service located for ${svc_id}: ${discovered_service_id}"
    echo "Registering ${svc_id} to ${APP_ID}..."
    gcloud apphub applications services create "${svc_id}" \
      --application="${APP_ID}" \
      --location="${REGION}" \
      --project="${PROJECT_ID}" \
      --discovered-service="${discovered_service_id}" \
      --display-name="${display_name}" \
      --criticality-type="${criticality_type}" \
      --environment-type="${environment_type}"
  else
    echo "WARNING: Discovered service for ${svc_id} not found and not registered."
  fi
}

echo "=== [1/7] Verifying project and credentials ==="
gcloud config set project "${PROJECT_ID}"
PROJECT_NUM=$(gcloud projects describe "${PROJECT_ID}" --format="value(projectNumber)")
echo "Target project: ${PROJECT_ID} (${PROJECT_NUM})"

echo "=== [2/7] Enabling required Google Cloud APIs ==="
gcloud services enable \
  developerconnect.googleapis.com \
  apphub.googleapis.com \
  cloudasset.googleapis.com \
  containeranalysis.googleapis.com \
  logging.googleapis.com \
  --project="${PROJECT_ID}"

echo "=== [3/7] Provisioning Developer Connect Service Identity ==="
gcloud beta services identity create \
  --service=developerconnect.googleapis.com \
  --project="${PROJECT_NUM}" || true

SERVICE_AGENT="service-${PROJECT_NUM}@gcp-sa-devconnect.iam.gserviceaccount.com"
echo "Developer Connect Service Agent: ${SERVICE_AGENT}"

echo "=== [4/7] Granting IAM roles to Service Agent ==="
gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
  --member="serviceAccount:${SERVICE_AGENT}" \
  --role="roles/developerconnect.serviceAgent" \
  --condition=None

gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
  --member="serviceAccount:${SERVICE_AGENT}" \
  --role="roles/developerconnect.insightsAgent" \
  --condition=None

echo "=== [5/7] Provisioning App Hub Application and Services ==="
if ! gcloud apphub applications describe "${APP_ID}" --location="${REGION}" --project="${PROJECT_ID}" &>/dev/null; then
  echo "Creating App Hub application: ${APP_ID}..."
  gcloud apphub applications create "${APP_ID}" \
    --location="${REGION}" \
    --project="${PROJECT_ID}" \
    --scope-type=REGIONAL \
    --display-name="${APP_DISPLAY_NAME}" \
    --description="Enterprise multi-agent conductor platform spanning Cloud Run and Vertex AI." \
    --criticality-type=MISSION_CRITICAL \
    --environment-type=PRODUCTION
else
  echo "App Hub application ${APP_ID} already exists."
fi

# Register backend services (dev, staging, prod)
register_apphub_cloudrun_service "conductor-v3-backend-dev" "The Conductor v3 - Backend (Development)" "LOW" "DEVELOPMENT"
register_apphub_cloudrun_service "conductor-v3-backend-staging" "The Conductor v3 - Backend (Staging)" "MEDIUM" "STAGING"
register_apphub_cloudrun_service "${SERVICE_NAME}" "The Conductor v3 - Backend (Production)" "MISSION_CRITICAL" "PRODUCTION"

# Register frontend services (dev, staging, prod)
register_apphub_cloudrun_service "conductor-v3-frontend-dev" "The Conductor v3 - Frontend (Development)" "LOW" "DEVELOPMENT"
register_apphub_cloudrun_service "conductor-v3-frontend-staging" "The Conductor v3 - Frontend (Staging)" "MEDIUM" "STAGING"
register_apphub_cloudrun_service "conductor-v3-frontend-prod" "The Conductor v3 - Frontend (Production)" "MISSION_CRITICAL" "PRODUCTION"

echo "=== [6/7] Configuring Developer Connect Insights & Artifact Linking ==="
APP_RESOURCE_URI="projects/${PROJECT_ID}/locations/${REGION}/applications/${APP_ID}"

if ! gcloud developer-connect insights-configs describe "${INSIGHTS_CONFIG_ID}" --location="${REGION}" --project="${PROJECT_ID}" &>/dev/null; then
  echo "Creating insights configuration: ${INSIGHTS_CONFIG_ID}..."
  gcloud developer-connect insights-configs create "${INSIGHTS_CONFIG_ID}" \
    --location="${REGION}" \
    --project="${PROJECT_ID}" \
    --app-hub-application="${APP_RESOURCE_URI}" \
    --artifact-config="uri=${BACKEND_ARTIFACT_URI},buildProject=${PROJECT_ID}" \
    --quiet
else
  echo "Insights configuration ${INSIGHTS_CONFIG_ID} already exists."
fi

# Step 6a: Trigger DCI discovery separately (--run-discovery cannot be combined with --artifact-uri/--build-project)
echo "Running Developer Connect Insights discovery for ${INSIGHTS_CONFIG_ID}..."
gcloud developer-connect insights-configs update "${INSIGHTS_CONFIG_ID}" \
  --location="${REGION}" \
  --project="${PROJECT_ID}" \
  --run-discovery

# Poll insights-configs describe until discovery completes or bounded retries elapse
DCI_STATE=""
DCI_DESCRIBE_JSON=""
FRONTEND_DISCOVERED="false"
for attempt in 1 2 3 4 5 6; do
  DCI_DESCRIBE_JSON=$(gcloud developer-connect insights-configs describe "${INSIGHTS_CONFIG_ID}" \
    --location="${REGION}" \
    --project="${PROJECT_ID}" \
    --format=json || true)
  DCI_STATE=$(gcloud developer-connect insights-configs describe "${INSIGHTS_CONFIG_ID}" \
    --location="${REGION}" \
    --project="${PROJECT_ID}" \
    --format="value(state)" || true)
  if printf '%s' "${DCI_DESCRIBE_JSON}" | grep -q -E "(${FRONTEND_ARTIFACT_URI}|conductor-v3-frontend)"; then
    FRONTEND_DISCOVERED="true"
  fi
  echo "Discovery poll ${attempt}/6: state=${DCI_STATE:-UNKNOWN}, frontend_discovered=${FRONTEND_DISCOVERED}"
  if [ "${DCI_STATE}" = "COMPLETE" ] && [ "${FRONTEND_DISCOVERED}" = "true" ]; then
    break
  fi
  sleep 5
done

# Step 6b: Link frontend artifact URI to Artifact Analysis project once discovered (non-fatal if still propagating)
if [ "${FRONTEND_DISCOVERED}" = "true" ]; then
  echo "Linking frontend artifact URI ${FRONTEND_ARTIFACT_URI} to build project ${PROJECT_ID}..."
  if ! gcloud developer-connect insights-configs update "${INSIGHTS_CONFIG_ID}" \
    --location="${REGION}" \
    --project="${PROJECT_ID}" \
    --artifact-uri="${FRONTEND_ARTIFACT_URI}" \
    --build-project="${PROJECT_ID}"; then
    echo "NOTICE: Frontend artifact linking deferred while DCI discovery propagates; rerun once ${FRONTEND_ARTIFACT_URI} is indexed."
  fi
else
  echo "NOTICE: ${FRONTEND_ARTIFACT_URI} not yet reflected in ${INSIGHTS_CONFIG_ID} discovery output; rerun after propagation."
fi

echo "=== [7/7] Verification & Live DORA Telemetry ==="
gcloud apphub applications services list \
  --application="${APP_ID}" \
  --location="${REGION}" \
  --project="${PROJECT_ID}"

gcloud developer-connect insights-configs describe "${INSIGHTS_CONFIG_ID}" \
  --location="${REGION}" \
  --project="${PROJECT_ID}"

gcloud developer-connect insights-configs deployment-events list \
  --insights-config="${INSIGHTS_CONFIG_ID}" \
  --location="${REGION}" \
  --project="${PROJECT_ID}" \
  --limit=10

gcloud logging read \
  "logName=\"projects/${PROJECT_ID}/logs/developerconnect.googleapis.com%2Fsdlc_deployment\"" \
  --project="${PROJECT_ID}" \
  --limit=5

echo "Developer Connect Insights and App Hub successfully configured!"
