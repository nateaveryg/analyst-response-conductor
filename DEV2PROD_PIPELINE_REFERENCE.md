# Google Cloud Dev2Prod CI/CD pipeline: Architecture, workflow, and manifest reference

**Target application:** Analyst Response Agent (`rficonductorv2` / unified Conductor v2 and v3)  
**Target platform:** Google Cloud Run (Go `1.27.5` BFF + Flutter `3.50.2` WASM Nginx frontend) and Vertex AI Agent Engine (Go `1.27.5` ADK v2)  
**Last updated:** 2026-12-31  
**Baseline commit:** `e9d5ab3` (`main`, PRs #7–#10) + P1 Cloud SQL `pgvector`, live Vertex AI Gemini 4, IAP frontend identity, and GFE JWT forwarding (`r13`)  
**Pipeline components:** Developer Connect Git Proxy, Google Cloud Build (CI), Syft SPDX 2.3 SBOM, Google Artifact Registry, Binary Authorization, Built-in Cloud Run IAP, Google Cloud Deploy (CD), Headless Playwright, Pytest, Go `1.27.5`, Flutter `3.50.2`, Cloud Secret Manager, and Cloud SQL for PostgreSQL.

---

## Executive summary and pipeline intent

**What's new:** As of December 31, 2026 (`r13`), all three Conductor v3 tracks run live P1 workloads in production at `100%` traffic: `conductor-v3-frontend-pipeline` (`conductor-v3-frontend:iap-jwt-fwd-v1`, **`18.37 MB`**, **`0` CVEs**, `20/20` Flutter tests, built-in Cloud Run IAP OIDC verifier on `cloud-sdk:slim`, and `X-Conductor-IAP-JWT` GFE passthrough, active revision `myb3rxhi`), `conductor-v3-pipeline` (`conductor-v3:v3-3-2`, **`0` CVEs** on `grpc v1.83.2` / `otel v1.47.0`, `9/9` Go `-race` packages, live Cloud SQL `pgvector` + legacy column migrations + Vertex AI Gemini 4 `genai v1.69.0`, active revision `myb3w0gj`), and `conductor-agent-engine-pipeline` (`release-ae-2797dad8`, Go `1.27.5` + `genai v1.69.0`, `0` Go CRITICAL CVEs).

**Why it matters:** Independent backend, frontend, and Agent Engine releases build, scan, verify, and promote concurrently with **`0` CVEs** across both live Cloud Run tiers, authenticated Cloud Run IAP OIDC verification at every frontend stage, end-to-end cryptographic `X-Conductor-IAP-JWT` identity propagation across Cloud Run GFE, durable Cloud SQL `pgvector` storage, and `< 20 MB` frontend packaging (`18.37 MB` measured).

The **Google Cloud Dev2Prod (Development-to-Production)** CI/CD pipeline enforces five delivery guarantees across the decoupled Conductor v3 tracks (with legacy Python v2 repo manifests retained only for audit reference after live `conductor-v2` retirement):

1. **Hermetic pre-release verification:** Cloud Build runs Go `1.27.5` unit and `-race` tests (`go test -mod=vendor`, `9/9` packages), Flutter `3.50.2` static analysis and tests (`flutter analyze` with `0` issues and `flutter test` with `20/20` passing), or Python Pytest and Playwright suites before publishing container images.
2. **Immutable supply-chain provenance:** Images build on pinned, SHA-256-verified toolchains, receive immutable commit tags in Artifact Registry, produce **SPDX 2.3 SBOMs** via `anchore/syft:v1.18.1` (`requestedVerifyOption: VERIFIED`), and declare Binary Authorization in Cloud Run manifests.
3. **Strict image size and `0`-CVE security gates:** The decoupled Flutter `3.50.2` / Dart `3.14.2` Nginx `1.30` Alpine container enforces a hard `< 20 MB` (`20,971,520` bytes) compressed ceiling (`19,260,662` bytes / `18.37 MB`, `0` CVEs), while the Go BFF runs on `gcr.io/distroless/static-debian12:nonroot` (`google.golang.org/genai v1.69.0`, `google.golang.org/grpc v1.83.2`, `go.opentelemetry.io/otel v1.47.0`, `golang.org/x/crypto v0.55.0`, `golang.org/x/net v0.58.0`, `0` CVEs).
4. **Disjoint multi-stage progressive delivery:** Cloud Deploy promotes one immutable artifact per pipeline across non-overlapping target namespaces (`dev`/`staging`/`prod` for backend, `fe-dev`/`fe-staging`/`fe-prod` for frontend, and `agent-engine-dev`/`agent-engine-staging`/`agent-engine-prod` for Agent Engine), running automated verification hooks at every stage.
5. **Sovereign GitOps delivery:** Pull requests push through **Developer Connect Account Connector** `code-assist-github-m9j0w4sc` (`us-central1`) with short-lived OAuth tokens and zero personal access tokens or SSH keys stored on disk.

---

## End-to-end architectural flow (Conductor v3 decoupled tracks)

```mermaid
flowchart TD
    subgraph SCM["Sovereign Git delivery (Developer Connect)"]
        DevConnect["Developer Connect Git Proxy<br>(Account Connector: code-assist-github-m9j0w4sc)<br>Merged PRs #1–#10 -> main (e9d5ab3)"]
    end

    subgraph CI["Continuous integration – Google Cloud Build"]
        Track1B["Track 1B Backend (cloudbuild-v3.yaml)<br>• Go 1.27.5 tests (go test -mod=vendor, 9/9)<br>• Dockerfile.v3 -> Distroless nonroot (0 CVEs)<br>• Syft v1.18.1 SPDX 2.3 SBOM"]
        Track1A["Track 1A Frontend (cloudbuild-frontend.yaml)<br>• SHA-256 Flutter 3.50.2 / Dart 3.14.2<br>• flutter analyze + flutter test (20/20) + WASM<br>• Nginx 1.30 COOP/COEP + X-Conductor-IAP-JWT (18.37 MB, 0 CVEs)<br>• Syft v1.18.1 SPDX 2.3 SBOM"]
        Track2["Track 2 Agent Engine (cloudbuild-agent-engine.yaml)<br>• Go 1.27.5 ADK v2 + genai v1.69.0 tests<br>• ADK deployer + Agent Gateway validation"]
    end

    subgraph CD["Continuous delivery – Google Cloud Deploy (disjoint targets)"]
        BackendCD["Backend targets:<br>dev -> staging -> Approval -> prod (25/50/100)"]
        FrontendCD["Frontend targets:<br>fe-dev -> fe-staging -> Approval -> fe-prod (25/50/100)"]
        AgentCD["Agent Engine targets:<br>agent-engine-dev -> agent-engine-staging -> agent-engine-prod"]
    end

    DevConnect --> Track1B
    DevConnect --> Track1A
    DevConnect --> Track2
    Track1B --> BackendCD
    Track1A --> FrontendCD
    Track2 --> AgentCD
```

---

## Pipeline file and directory inventory

The following files define the active Conductor v3 pipelines alongside the legacy Python v2 reference pipeline:

| File path | Component area | Responsibility |
| :--- | :--- | :--- |
| [`cloudbuild-v3.yaml`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/cloudbuild-v3.yaml) | **v3 Backend CI** | Runs Go `1.27.5` tests, builds Distroless `Dockerfile.v3`, generates and loads an SPDX 2.3 SBOM via Syft `v1.18.1`, and creates a `conductor-v3-pipeline` release. |
| [`Dockerfile.v3`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/Dockerfile.v3) | **v3 Backend image** | Multi-stage `golang:1.27.5-bookworm` static build copied onto `gcr.io/distroless/static-debian12:nonroot` (`SERVICE_VERSION=3.3.2`). |
| [`clouddeploy-v3.yaml`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/clouddeploy-v3.yaml) | **v3 Backend CD** | Defines `conductor-v3-pipeline`, `dev`/`staging`/`prod` Cloud Run targets, and `25% -> 50% -> 100%` production canary stages. |
| [`skaffold-v3.yaml`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/skaffold-v3.yaml) | **v3 Backend deploy** | Renders `infra/cloudrun/service-v3.yaml.template` and runs `verify-conductor-v3` plus `verify-agent-evaluation` (with dynamic bundled `python3` resolution). |
| [`cloudbuild-frontend.yaml`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/cloudbuild-frontend.yaml) | **v3 Frontend CI** | Builds `Dockerfile.frontend`, enforces the `< 20 MB` compressed ceiling, uploads SPDX 2.3 SBOM, and creates a `conductor-v3-frontend-pipeline` release. |
| [`Dockerfile.frontend`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/Dockerfile.frontend) | **v3 Frontend image** | Downloads SHA-256-verified official Flutter `3.50.2` / Dart `3.14.2` on `debian:bookworm-slim`, runs `flutter analyze` + `flutter test` + `--wasm`, strips `.map`/`.symbols`, and serves on flattened `nginx:1.30-alpine-slim` (`apk upgrade --no-cache`, `0` CVEs). |
| [`clouddeploy-frontend.yaml`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/clouddeploy-frontend.yaml) | **v3 Frontend CD** | Defines `conductor-v3-frontend-pipeline`, disjoint targets `fe-dev`/`fe-staging`/`fe-prod`, and progressive `25% -> 50% -> 100%` canary delivery. |
| [`infra/frontend/automations.yaml`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/infra/frontend/automations.yaml) | **Frontend automations** | Automates `fe-dev` -> `fe-staging` promotion and `fe-prod` `canary-25`/`canary-50` advancement post-verification. |
| [`infra/frontend/nginx.conf.template`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/infra/frontend/nginx.conf.template) | **Frontend Nginx** | Serves Flutter WASM, repeats COOP/COEP (`same-origin` / `credentialless`) across every static `location` block, injects `X-Serverless-Authorization`, and forwards `$http_x_goog_iap_jwt_assertion` in `X-Conductor-IAP-JWT` across Cloud Run GFE. |
| [`skaffold-frontend.yaml`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/skaffold-frontend.yaml) | **Frontend deploy & verify** | Renders frontend manifests and runs base64-embedded [`infra/frontend/verify_frontend.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/infra/frontend/verify_frontend.py) on `gcr.io/google.com/cloudsdktool/cloud-sdk:slim` with Cloud Run IAP OIDC token acquisition. |
| [`infra/cloudrun/service-frontend-prod.yaml`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/infra/cloudrun/service-frontend-prod.yaml) | **Frontend Cloud Run** | Declares `apphub.cloud.google.com/functional-type: agent`, `run.googleapis.com/functional-type: agent`, `identity-type: agent-identity`, and `identity-certificate-enabled: "true"` (mirrored in `dev` and `staging`). |
| [`infra/cloudrun/service-v3.yaml.template`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/infra/cloudrun/service-v3.yaml.template) | **Backend Cloud Run** | Parameterized Knative template setting `VERTEX_AI_MODEL: gemini-4-hydrogen`, `SERVICE_VERSION: 3.3.2`, SPIFFE agent identity, and Binary Authorization. |
| [`cloudbuild-agent-engine.yaml`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/cloudbuild-agent-engine.yaml) | **Agent Engine CI** | Defines Go `1.27.5` ADK v2 tests, `adk-deployer`, Agent Gateway route validation, and `conductor-agent-engine-pipeline` release creation. |
| [`.gcloudignore`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/.gcloudignore) | **Upload filter** | Anchors `/build/` and un-ignores `frontend/build/web/version.json`, `frontend/web/*.png`, and `frontend/web/icons/*.png` in Cloud Build uploads. |
| [`cloudbuild.yaml`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/cloudbuild.yaml) | **v2 Python CI** | Legacy Python FastAPI pipeline running Pytest and Playwright before building `Dockerfile`. |
| [`clouddeploy.yaml`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/clouddeploy.yaml) | **v2 Python CD** | Legacy `conductor-v2-pipeline` delivery definition (`dev`, `staging`, `prod`). |
| [`skaffold.yaml`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/skaffold.yaml) | **v2 Deploy config** | Legacy Skaffold manifest for `infra/cloudrun/service.yaml` and `postdeploy-e2e-test`. |
| [`infra/cloudrun/service.yaml`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/infra/cloudrun/service.yaml) | **v2 Cloud Run service** | Declarative Knative manifest for the Python FastAPI service with Cloud SQL socket and Secret Manager bindings. |
| [`tests/test_ci_cd_pipeline_configurations.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/tests/test_ci_cd_pipeline_configurations.py) | **Pipeline tests** | Pytest suite validating YAML schemas, step ordering, substitutions, and service annotations across v2 and v3 pipelines. |
| [`tests/test_frontend_governance.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/tests/test_frontend_governance.py) | **Frontend governance** | Verifies frontend Cloud Run `agent-identity` annotations and `< 20 MB` build compliance. |

---

## Historical v2 pipeline manifests and source files

> **Note:** Sections 1 through 12 below preserve the original Conductor v2 Python reference manifests for audit traceability. See [Conductor v3 decoupled Dev2Prod pipelines (December 2026)](#conductor-v3-decoupled-dev2prod-pipelines-december-2026) and the [Appendix: Pipeline change log](#appendix-pipeline-change-log) for the active production pipelines.

---

### 1. `cloudbuild.yaml`
```yaml
steps:
  # Step 1: Run Hermetic Unit, Integration & Headless Playwright UI Tests
  - name: 'mcr.microsoft.com/playwright/python:v1.49.0-noble'
    id: 'unit-and-ui-tests'
    entrypoint: 'bash'
    args:
      - '-c'
      - |
        pip install --no-cache-dir --extra-index-url https://us-central1-python.pkg.dev/riccardo-blog-test-v1/python-pypi/simple/ -r requirements.txt pytest pytest-asyncio
        pytest tests/ -v

  # Step 2: Build Container Image via Docker
  - name: 'gcr.io/cloud-builders/docker'
    id: 'build-container-image'
    args:
      - 'build'
      - '-t'
      - '${_REGION}-docker.pkg.dev/${PROJECT_ID}/${_REPO_NAME}/${_SERVICE_NAME}:${COMMIT_SHA}'
      - '-t'
      - '${_REGION}-docker.pkg.dev/${PROJECT_ID}/${_REPO_NAME}/${_SERVICE_NAME}:latest'
      - '.'

  # Step 3: Push Immutable Container Image to Artifact Registry
  - name: 'gcr.io/cloud-builders/docker'
    id: 'push-to-artifact-registry'
    args:
      - 'push'
      - '${_REGION}-docker.pkg.dev/${PROJECT_ID}/${_REPO_NAME}/${_SERVICE_NAME}:${COMMIT_SHA}'

  # Step 4: Push Latest Tag to Artifact Registry
  - name: 'gcr.io/cloud-builders/docker'
    id: 'push-latest-tag'
    args:
      - 'push'
      - '${_REGION}-docker.pkg.dev/${PROJECT_ID}/${_REPO_NAME}/${_SERVICE_NAME}:latest'

  # Step 5: Create Google Cloud Deploy Release for Automated Stage Progression
  - name: 'gcr.io/google.com/cloudsdktool/cloud-sdk'
    id: 'create-cloud-deploy-release'
    entrypoint: 'gcloud'
    args:
      - 'deploy'
      - 'releases'
      - 'create'
      - 'release-${SHORT_SHA}'
      - '--delivery-pipeline=${_DELIVERY_PIPELINE_NAME}'
      - '--region=${_REGION}'
      - '--images=${_SERVICE_NAME}=${_REGION}-docker.pkg.dev/${PROJECT_ID}/${_REPO_NAME}/${_SERVICE_NAME}:${COMMIT_SHA}'
      - '--annotations=commitId=${COMMIT_SHA},trigger=cloudbuild'

images:
  - '${_REGION}-docker.pkg.dev/${PROJECT_ID}/${_REPO_NAME}/${_SERVICE_NAME}:${COMMIT_SHA}'
  - '${_REGION}-docker.pkg.dev/${PROJECT_ID}/${_REPO_NAME}/${_SERVICE_NAME}:latest'

substitutions:
  _REGION: 'us-central1'
  _REPO_NAME: 'conductor-repo'
  _SERVICE_NAME: 'conductor-v2'
  _DELIVERY_PIPELINE_NAME: 'conductor-v2-pipeline'

options:
  logging: CLOUD_LOGGING_ONLY
  substitution_option: 'ALLOW_LOOSE'
```

---

### 2. `clouddeploy.yaml`
```yaml
apiVersion: deploy.cloud.google.com/v1
kind: DeliveryPipeline
metadata:
  name: conductor-v2-pipeline
  labels:
    app: conductor-v2
description: Enterprise Dev2Prod Delivery Pipeline for Analyst Response Agent (Conductor v2)
serialPipeline:
  stages:
    - targetId: dev
      profiles:
        - dev
      strategy:
        standard:
          postdeploy:
            actions:
              - postdeploy-e2e-test
    - targetId: staging
      profiles:
        - staging
      strategy:
        standard:
          postdeploy:
            actions:
              - postdeploy-e2e-test
    - targetId: prod
      profiles:
        - prod
      strategy:
        canary:
          runtimeConfig:
            cloudRun:
              automaticTrafficControl: true
          canaryDeployment:
            percentages:
              - 25
              - 50
            postdeploy:
              actions:
                - postdeploy-e2e-test
---
apiVersion: deploy.cloud.google.com/v1
kind: Target
metadata:
  name: dev
  labels:
    env: dev
    app: conductor-v2
description: Development Environment (Cloud Run - us-central1)
run:
  location: projects/riccardo-blog-test-v1/locations/us-central1
---
apiVersion: deploy.cloud.google.com/v1
kind: Target
metadata:
  name: staging
  labels:
    env: staging
    app: conductor-v2
description: Staging Pre-Production Environment (Cloud Run - us-central1)
run:
  location: projects/riccardo-blog-test-v1/locations/us-central1
---
apiVersion: deploy.cloud.google.com/v1
kind: Target
metadata:
  name: prod
  labels:
    env: prod
    app: conductor-v2
description: Production Environment with Approval Gate and Canary Deployment (Cloud Run - us-central1)
requireApproval: true
run:
  location: projects/riccardo-blog-test-v1/locations/us-central1
```

---

### 3. `skaffold.yaml`
```yaml
apiVersion: skaffold/v4beta7
kind: Config
metadata:
  name: conductor-v2
build:
  artifacts:
    - image: conductor-v2
      context: .
      docker:
        dockerfile: Dockerfile
manifests:
  rawYaml:
    - infra/cloudrun/service.yaml
deploy:
  cloudrun: {}
profiles:
  - name: dev
    manifests:
      rawYaml:
        - infra/cloudrun/service-dev.yaml
  - name: staging
    manifests:
      rawYaml:
        - infra/cloudrun/service-staging.yaml
  - name: prod
    manifests:
      rawYaml:
        - infra/cloudrun/service.yaml
customActions:
  - name: postdeploy-e2e-test
    containers:
      - name: postdeploy-test-runner
        image: conductor-v2
        command:
          - /bin/bash
          - -c
          - |
            cd /app
            python infra/ci_cd/run_post_deploy_verification.py
```

---

### 4. `infra/cloudrun/service.yaml`
```yaml
apiVersion: serving.knative.dev/v1
kind: Service
metadata:
  name: conductor-v2
  labels:
    cloud.googleapis.com/location: us-central1
    app.kubernetes.io/name: conductor-v2
    app.kubernetes.io/part-of: analyst-response-agent
    apphub.googleapis.com/functional-type: agent
  annotations:
    run.googleapis.com/ingress: all
    run.googleapis.com/launch-stage: GA
    apphub.cloud.google.com/functional-type: agent
    apphub.cloud.google.com/display-name: "Analyst Response Agent (Conductor v2)"
    apphub.cloud.google.com/description: "Autonomous multi-agent enterprise response platform for Gartner, Forrester, and IDC analyst evaluations"
spec:
  template:
    metadata:
      labels:
        app.kubernetes.io/name: conductor-v2
        apphub.googleapis.com/functional-type: agent
      annotations:
        run.googleapis.com/client.name: cloud-deploy
        run.googleapis.com/functional-type: agent
        run.googleapis.com/identity-type: agent-identity
        run.googleapis.com/cpu-throttling: "false"
        run.googleapis.com/startup-cpu-boost: "true"
        run.googleapis.com/cloudsql-instances: riccardo-blog-test-v1:us-central1:genai-rag-db-859a1005
        autoscaling.knative.dev/minScale: "1"
        autoscaling.knative.dev/maxScale: "10"
    spec:
      containerConcurrency: 80
      timeoutSeconds: 3600
      serviceAccountName: conductor-agent@riccardo-blog-test-v1.iam.gserviceaccount.com
      containers:
        - name: conductor-v2
          image: conductor-v2
          ports:
            - name: http1
              containerPort: 8080
          resources:
            limits:
              cpu: "2000m"
              memory: "4Gi"
          env:
            - name: VERTEX_AI_PROJECT
              value: "riccardo-blog-test-v1"
            - name: VERTEX_AI_MODEL
              value: "gemini-3.8-flash"
            - name: ENVIRONMENT
              value: "production"
            - name: AGENT_REGISTRY_ENABLED
              value: "true"
            - name: AGENT_FUNCTIONAL_TYPE
              value: "agent"
            - name: AGENT_DISPLAY_NAME
              value: "Analyst Response Agent (Conductor v2)"
            - name: CLOUD_SQL_INSTANCE_CONNECTION_NAME
              value: "riccardo-blog-test-v1:us-central1:genai-rag-db-859a1005"
            - name: DATABASE_URL
              valueFrom:
                secretKeyRef:
                  name: CONDUCTOR_DATABASE_URL
                  key: latest
            - name: SECURITY_SECRET_KEY
              valueFrom:
                secretKeyRef:
                  name: CONDUCTOR_SECURITY_SECRET_KEY
                  key: latest
          startupProbe:
            httpGet:
              path: /health
              port: 8080
            initialDelaySeconds: 2
            periodSeconds: 5
            failureThreshold: 10
            timeoutSeconds: 3
          livenessProbe:
            httpGet:
              path: /health
              port: 8080
            periodSeconds: 15
            failureThreshold: 3
            timeoutSeconds: 5
```

---

### 5. `infra/ci_cd/run_post_deploy_verification.py`
```python
#!/usr/bin/env python3
"""
Google Cloud Deploy Post-Deploy Verification Hook Runner
Executes comprehensive synthetic and live integration tests against the newly deployed Cloud Run target URL.
Compatible with Cloud Deploy customActions and Cloud Build verification steps.
"""

import os
import sys
import subprocess

def main():
    target_url = os.getenv("CLOUD_RUN_URL") or os.getenv("TARGET_URL")
    if not target_url and len(sys.argv) > 1:
        target_url = sys.argv[1]

    if not target_url:
        print("[WARN] No CLOUD_RUN_URL or TARGET_URL provided. Defaulting to production benchmark URL.")
        target_url = "https://conductor-v2-105792947502.us-central1.run.app"

    print(f"==========================================================================")
    print(f"🚀 Cloud Deploy Post-Deploy Verification Hook Starting")
    print(f"🎯 Target URL: {target_url}")
    print(f"==========================================================================")

    env = os.environ.copy()
    env["TARGET_URL"] = target_url
    env["CLOUD_RUN_URL"] = target_url

    # 1. Run Standard Workflow & Exploratory E2E Tests
    print("\n--- [Step 1/2] Running Live Full E2E Workflow Test ---")
    ret1 = subprocess.run([sys.executable, "test_live_cloud_run_full_e2e.py"], env=env)
    if ret1.returncode != 0:
        print("[FAIL] Post-deploy full E2E workflow verification failed!")
        sys.exit(ret1.returncode)

    # 2. Run Defensive Error Interception Test
    print("\n--- [Step 2/2] Running Live Error Handling & Resilience Test ---")
    ret2 = subprocess.run([sys.executable, "test_live_cloud_run_error_scenarios.py"], env=env)
    if ret2.returncode != 0:
        print("[FAIL] Post-deploy error scenario resilience verification failed!")
        sys.exit(ret2.returncode)

    print("\n==========================================================================")
    print("✅ All Cloud Deploy Post-Deploy Verification Checks Passed (100%)")
    print("==========================================================================")

if __name__ == "__main__":
    main()
```

---

### 6. `infra/deploy_cloud_run.sh`
```bash
#!/usr/bin/env bash
# deploy_cloud_run.sh
# Automated build & deployment script for Analyst Response Agent (ARA) on Google Cloud Run
# Supports both Google Cloud Deploy (Dev2Prod release pipeline) and Direct Cloud Run deployment via Artifact Registry.

set -euo pipefail

# Auto-configure ADC access token for gcloud CLI when running on developer Cloudtop / workstation environments
if command -v gcloud >/dev/null 2>&1 && [ -f "${HOME}/.config/gcloud/application_default_credentials.json" ]; then
    gcloud auth application-default print-access-token > /tmp/adc_token 2>/dev/null || true
    if [ -s /tmp/adc_token ]; then
        export CLOUDSDK_AUTH_ACCESS_TOKEN_FILE="/tmp/adc_token"
    fi
fi

# Configuration Environment Variables (Override via environment or replace defaults)
: "${VERTEX_AI_PROJECT:=riccardo-blog-test-v1}"
: "${VERTEX_AI_MODEL:=gemini-3.8-flash}"
: "${REGION:=us-central1}"
: "${REPO_NAME:=conductor-repo}"
: "${SERVICE_NAME:=conductor-v2}"
: "${CLOUD_SQL_INSTANCE:=genai-rag-db-859a1005}"
: "${CLOUD_SQL_CONNECTION_NAME:=${VERTEX_AI_PROJECT}:${REGION}:${CLOUD_SQL_INSTANCE}}"
: "${SERVICE_ACCOUNT_EMAIL:=conductor-agent@${VERTEX_AI_PROJECT}.iam.gserviceaccount.com}"
: "${ENVIRONMENT:=production}"
: "${DEPLOY_METHOD:=direct}"  # 'direct' or 'cloud-deploy'

# Compute immutable image tags
GIT_TAG="$(git rev-parse --short HEAD 2>/dev/null || date +%Y%m%d%H%M%S)"
IMAGE_TAG="${REGION}-docker.pkg.dev/${VERTEX_AI_PROJECT}/${REPO_NAME}/${SERVICE_NAME}:${GIT_TAG}"
LATEST_TAG="${REGION}-docker.pkg.dev/${VERTEX_AI_PROJECT}/${REPO_NAME}/${SERVICE_NAME}:latest"

echo "=========================================================================="
echo "Google Cloud Dev2Prod CI/CD Build"
echo "Project:        ${VERTEX_AI_PROJECT}"
echo "Region:         ${REGION}"
echo "Repository:     ${REPO_NAME}"
echo "Service:        ${SERVICE_NAME}"
echo "Image Tag:      ${IMAGE_TAG}"
echo "Deploy Method:  ${DEPLOY_METHOD}"
echo "=========================================================================="

# Ensure Artifact Registry repository exists
gcloud artifacts repositories describe "${REPO_NAME}" \
    --project="${VERTEX_AI_PROJECT}" \
    --location="${REGION}" >/dev/null 2>&1 || \
gcloud artifacts repositories create "${REPO_NAME}" \
    --project="${VERTEX_AI_PROJECT}" \
    --location="${REGION}" \
    --repository-format=docker \
    --description="Docker repository for Conductor v2 agent images" \
    --quiet

# Execute Cloud Build
echo "Building and pushing container image via Google Cloud Build..."
gcloud builds submit \
    --project="${VERTEX_AI_PROJECT}" \
    --tag="${IMAGE_TAG}" \
    .

# Also tag as latest in Artifact Registry
gcloud artifacts docker tags add "${IMAGE_TAG}" "${LATEST_TAG}" --quiet 2>/dev/null || true

if [ "${DEPLOY_METHOD}" = "cloud-deploy" ]; then
    echo "=========================================================================="
    echo "Creating Google Cloud Deploy Release in pipeline: conductor-v2-pipeline"
    echo "=========================================================================="
    gcloud deploy releases create "release-${GIT_TAG}" \
        --project="${VERTEX_AI_PROJECT}" \
        --region="${REGION}" \
        --delivery-pipeline="conductor-v2-pipeline" \
        --images="${SERVICE_NAME}=${IMAGE_TAG}" \
        --annotations="commit=${GIT_TAG},deployer=deploy_cloud_run_sh"
else
    echo "=========================================================================="
    echo "Deploying ${SERVICE_NAME} directly to Google Cloud Run (${REGION})"
    echo "Model:              ${VERTEX_AI_MODEL}"
    echo "Cloud SQL Instance: ${CLOUD_SQL_CONNECTION_NAME}"
    echo "Agent Registry:     Enabled (functional-type=agent, identity-type=agent-identity)"
    echo "=========================================================================="

    # Ensure Cloud Run and App Hub / Agent Registry APIs are enabled
    gcloud services enable run.googleapis.com apphub.googleapis.com --project="${VERTEX_AI_PROJECT}" --quiet 2>/dev/null || true

    gcloud run deploy "${SERVICE_NAME}" \
        --project="${VERTEX_AI_PROJECT}" \
        --region="${REGION}" \
        --image="${IMAGE_TAG}" \
        --service-account="${SERVICE_ACCOUNT_EMAIL}" \
        --functional-type="agent" \
        --identity-type="agent-identity" \
        --labels="apphub.googleapis.com/functional-type=agent,app.kubernetes.io/name=conductor-v2,app.kubernetes.io/part-of=analyst-response-agent" \
        --timeout=3600 \
        --no-cpu-throttling \
        --cpu-boost \
        --ingress=all \
        --allow-unauthenticated \
        --add-cloudsql-instances="${CLOUD_SQL_CONNECTION_NAME}" \
        --set-env-vars="VERTEX_AI_PROJECT=${VERTEX_AI_PROJECT},VERTEX_AI_MODEL=${VERTEX_AI_MODEL},CLOUD_SQL_INSTANCE_CONNECTION_NAME=${CLOUD_SQL_CONNECTION_NAME},ENVIRONMENT=${ENVIRONMENT},AGENT_REGISTRY_ENABLED=true,AGENT_FUNCTIONAL_TYPE=agent,AGENT_NAME=conductor-v2" \
        --set-secrets="DATABASE_URL=CONDUCTOR_DATABASE_URL:latest,SECURITY_SECRET_KEY=CONDUCTOR_SECURITY_SECRET_KEY:latest"
fi

echo "=========================================================================="
echo "Deployment operations for ${SERVICE_NAME} completed successfully!"
echo "=========================================================================="
```

---

### 7. `infra/DEV2PROD_SETUP.md`
```markdown
# Google Cloud Dev2Prod CI/CD Pipeline Specification (`rficonductorv2`)

This document outlines the complete Google Cloud Development-to-Production (Dev2Prod) continuous integration and continuous delivery pipeline for the **Analyst Response Agent (ARA / Conductor v2)**.

---

## 📋 Required Google Cloud APIs

Ensure the following APIs are enabled in your Google Cloud Project (`riccardo-blog-test-v1`):

\`\`\`bash
gcloud services enable \
    artifactregistry.googleapis.com \
    cloudbuild.googleapis.com \
    clouddeploy.googleapis.com \
    run.googleapis.com \
    secretmanager.googleapis.com \
    sqladmin.googleapis.com \
    aiplatform.googleapis.com \
    logging.googleapis.com \
    cloudtrace.googleapis.com
\`\`\`

---

## 📦 1. Artifact Registry Setup

Create the Docker artifact repository:

\`\`\`bash
export PROJECT_ID="riccardo-blog-test-v1"
export REGION="us-central1"
export REPO_NAME="conductor-repo"

gcloud artifacts repositories create ${REPO_NAME} \
    --project=${PROJECT_ID} \
    --location=${REGION} \
    --repository-format=docker \
    --description="Docker repository for Conductor v2 agent images"
\`\`\`

---

## 🔐 2. Service Accounts & IAM Permissions

### A. Cloud Build Service Account Permissions
Grant Cloud Build permissions to trigger Cloud Deploy releases and access Artifact Registry:

\`\`\`bash
export CB_SA="$(gcloud projects describe ${PROJECT_ID} --format='value(projectNumber)')@cloudbuild.gserviceaccount.com"

# Grant Cloud Deploy Releaser
gcloud projects add-iam-policy-binding ${PROJECT_ID} \
    --member="serviceAccount:${CB_SA}" \
    --role="roles/clouddeploy.releaser"

# Grant Artifact Registry Writer
gcloud projects add-iam-policy-binding ${PROJECT_ID} \
    --member="serviceAccount:${CB_SA}" \
    --role="roles/artifactregistry.writer"

# Grant Service Account User to act as the runtime service account
gcloud iam service-accounts add-iam-policy-binding \
    conductor-agent@${PROJECT_ID}.iam.gserviceaccount.com \
    --member="serviceAccount:${CB_SA}" \
    --role="roles/iam.serviceAccountUser"
\`\`\`

### B. Cloud Deploy Service Account Permissions
Grant Cloud Deploy permissions to deploy to Cloud Run:

\`\`\`bash
export CD_SA="service-$(gcloud projects describe ${PROJECT_ID} --format='value(projectNumber)')@gcp-sa-clouddeploy.iam.gserviceaccount.com"

gcloud projects add-iam-policy-binding ${PROJECT_ID} \
    --member="serviceAccount:${CD_SA}" \
    --role="roles/run.developer"
\`\`\`

---

## 🚀 3. Registering the Cloud Deploy Pipeline & Targets

Apply the delivery pipeline and targets defined in `clouddeploy.yaml`:

\`\`\`bash
gcloud deploy apply \
    --file=clouddeploy.yaml \
    --region=us-central1 \
    --project=riccardo-blog-test-v1
\`\`\`

Verify the pipeline status:

\`\`\`bash
gcloud deploy delivery-pipelines describe conductor-v2-pipeline \
    --region=us-central1 \
    --project=riccardo-blog-test-v1
\`\`\`

---

## 🔄 4. Triggering Releases

### Option A: Via Google Cloud Build (Recommended for CI/CD)
When code is pushed to your source repository, Cloud Build executes `cloudbuild.yaml`:
\`\`\`bash
gcloud builds submit --config=cloudbuild.yaml --project=riccardo-blog-test-v1 .
\`\`\`

### Option B: Via Local Automation Script
\`\`\`bash
DEPLOY_METHOD=cloud-deploy bash infra/deploy_cloud_run.sh
\`\`\`

---

## 🛡️ 5. Cloud Deploy Stage Promotion & Approval

To promote a release from `dev` to `staging`:
\`\`\`bash
gcloud deploy releases promote \
    --release="release-<TAG>" \
    --delivery-pipeline="conductor-v2-pipeline" \
    --region="us-central1"
\`\`\`

To approve promotion into `prod`:
\`\`\`bash
gcloud deploy rollouts approve <ROLLOUT_NAME> \
    --delivery-pipeline="conductor-v2-pipeline" \
    --region="us-central1"
\`\`\`
```

---

### 8. `infra/iam_permissions.md`
```markdown
# IAM & Workload Identity Setup Specification

This document details the least-privilege runtime Identity and Access Management (IAM) security posture required for deploying **Analyst Response Agent (ARA)** on Google Cloud Run using Workload Identity.

## Service Account Definition

- **Service Account Name:** `conductor-agent`
- **Fully Qualified Email:** `conductor-agent@${VERTEX_AI_PROJECT}.iam.gserviceaccount.com`

---

## Least-Privilege Runtime Roles

To adhere to the principle of least privilege, assign only the following exact roles to the `conductor-agent` service account:

| Role | Role ID | Justification |
| :--- | :--- | :--- |
| **Vertex AI User** | `roles/aiplatform.user` | Required for invoking Vertex AI LLM (`gemini-3.8-flash`, `gemini-1.5-pro`) and text-embedding APIs (`text-embedding-004`). |
| **Cloud SQL Client** | `roles/cloudsql.client` | Required for connecting to Cloud SQL for PostgreSQL / AlloyDB instances via high-performance Unix domain sockets. |
| **Secret Manager Secret Accessor** | `roles/secretmanager.secretAccessor` | Required for securely mounting `DATABASE_URL` and `SECURITY_SECRET_KEY` from Google Secret Manager as runtime environment variables. |
| **Logs Writer** | `roles/logging.logWriter` | Required for emitting structured JSON audit logs correlated with Cloud Trace headers (`X-Cloud-Trace-Context`). |
| **Cloud Trace Agent** | `roles/cloudtrace.agent` | Required for exporting distributed OpenTelemetry trace spans (`opentelemetry-exporter-gcp-trace`) across HTTP, DB, and AI layers. |

---

## Workload Identity Binding for Cloud Run

When deploying the Cloud Run service, ensure `--service-account=${SA_EMAIL}` is explicitly passed so the container inherits this exact IAM posture without requiring physical JSON service account keys.
```

---

### 9. `tests/test_ci_cd_pipeline_configurations.py`
```python
#!/usr/bin/env python3
"""
Unit and Integration Tests for Google Cloud Dev2Prod CI/CD Configuration Files
Validates syntax, schemas, cross-references, environment profiles, and security postures
across cloudbuild.yaml, clouddeploy.yaml, skaffold.yaml, and infra/cloudrun/service.yaml.
"""

import os
import yaml
import pytest
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent

def load_yaml_file(filepath: Path):
    assert filepath.exists(), f"Configuration file {filepath} does not exist"
    with open(filepath, "r", encoding="utf-8") as f:
        # Load all documents if multi-document YAML
        docs = list(yaml.safe_load_all(f))
    return docs

def test_cloudbuild_yaml_structure_and_steps():
    """Validates Cloud Build CI pipeline configuration."""
    cloudbuild_path = REPO_ROOT / "cloudbuild.yaml"
    docs = load_yaml_file(cloudbuild_path)
    assert len(docs) == 1, "cloudbuild.yaml should contain a single document"
    cb = docs[0]

    assert "steps" in cb, "cloudbuild.yaml must declare 'steps'"
    steps = cb["steps"]
    step_ids = [s.get("id") for s in steps]

    # Verify key CI steps exist in order
    assert any("test" in s_id for s_id in step_ids), "Must contain unit/UI testing step"
    assert "build-container-image" in step_ids, "Must contain container build step"
    assert "push-to-artifact-registry" in step_ids, "Must contain push step to Artifact Registry"
    assert "create-cloud-deploy-release" in step_ids, "Must contain Cloud Deploy release step"

    # Verify Step 1 uses Playwright container for UI testing support
    test_step = next(s for s in steps if "test" in s.get("id", ""))
    assert "playwright" in test_step["name"].lower() or "python" in test_step["name"].lower()

    # Verify substitutions and image registry
    assert "substitutions" in cb
    assert cb["substitutions"].get("_SERVICE_NAME") == "conductor-v2"
    assert cb["substitutions"].get("_DELIVERY_PIPELINE_NAME") == "conductor-v2-pipeline"
    assert cb["substitutions"].get("_REPO_NAME") == "conductor-repo"

    # Ensure Artifact Registry format is used
    images = cb.get("images", [])
    assert any("pkg.dev" in img for img in images), "Images must be pushed to Artifact Registry (pkg.dev)"

def test_clouddeploy_yaml_pipeline_and_targets():
    """Validates Google Cloud Deploy delivery pipeline, targets, and canary stages."""
    clouddeploy_path = REPO_ROOT / "clouddeploy.yaml"
    docs = load_yaml_file(clouddeploy_path)
    assert len(docs) >= 4, "clouddeploy.yaml should contain DeliveryPipeline and at least 3 Target documents"

    pipeline_doc = next((d for d in docs if d.get("kind") == "DeliveryPipeline"), None)
    assert pipeline_doc is not None, "DeliveryPipeline kind not found in clouddeploy.yaml"
    assert pipeline_doc["metadata"]["name"] == "conductor-v2-pipeline"

    # Verify stage progression
    stages = pipeline_doc["serialPipeline"]["stages"]
    stage_target_ids = [s["targetId"] for s in stages]
    assert stage_target_ids == ["dev", "staging", "prod"], "Stages must progress dev -> staging -> prod"

    # Verify prod stage has canary rollout strategy and postdeploy actions
    prod_stage = next(s for s in stages if s["targetId"] == "prod")
    assert "canary" in prod_stage["strategy"], "Prod stage must have canary deployment strategy"

    # Verify targets
    targets = [d for d in docs if d.get("kind") == "Target"]
    target_names = [t["metadata"]["name"] for t in targets]
    assert "dev" in target_names
    assert "staging" in target_names
    assert "prod" in target_names

    prod_target = next(t for t in targets if t["metadata"]["name"] == "prod")
    assert prod_target.get("requireApproval") is True, "Production target must require manual approval gate"

def test_skaffold_yaml_profiles_and_custom_actions():
    """Validates Skaffold configuration for Cloud Deploy rendering."""
    skaffold_path = REPO_ROOT / "skaffold.yaml"
    docs = load_yaml_file(skaffold_path)
    assert len(docs) == 1
    sk = docs[0]

    assert sk.get("apiVersion", "").startswith("skaffold/")
    assert sk.get("kind") == "Config"
    assert "manifests" in sk
    assert "infra/cloudrun/service.yaml" in sk["manifests"]["rawYaml"]

    # Verify environment profiles
    profiles = sk.get("profiles", [])
    profile_names = [p["name"] for p in profiles]
    assert "dev" in profile_names
    assert "staging" in profile_names
    assert "prod" in profile_names

    # Verify custom post-deploy actions
    custom_actions = sk.get("customActions", [])
    action_names = [a["name"] for a in custom_actions]
    assert "postdeploy-e2e-test" in action_names

def test_declarative_cloud_run_service_manifest():
    """Validates the declarative Knative/Cloud Run service manifest."""
    service_path = REPO_ROOT / "infra" / "cloudrun" / "service.yaml"
    docs = load_yaml_file(service_path)
    assert len(docs) == 1
    svc = docs[0]

    assert svc.get("apiVersion") == "serving.knative.dev/v1"
    assert svc.get("kind") == "Service"
    assert svc["metadata"]["name"] == "conductor-v2"

    template = svc["spec"]["template"]
    annotations = template["metadata"]["annotations"]

    # Performance and Cloud SQL checks
    assert annotations.get("run.googleapis.com/cpu-throttling") == "false"
    assert annotations.get("run.googleapis.com/startup-cpu-boost") == "true"
    assert "run.googleapis.com/cloudsql-instances" in annotations

    spec = template["spec"]
    assert spec["timeoutSeconds"] == 3600
    assert spec["containerConcurrency"] == 80
    assert "conductor-agent@" in spec["serviceAccountName"]

    container = spec["containers"][0]
    assert container["ports"][0]["containerPort"] == 8080

    # Verify Secret Manager secret bindings
    env_vars = container["env"]
    secret_names = [e["name"] for e in env_vars if "valueFrom" in e]
    assert "DATABASE_URL" in secret_names
    assert "SECURITY_SECRET_KEY" in secret_names

def test_post_deploy_runner_file_exists_and_executable():
    """Validates the post-deploy verification script."""
    runner_path = REPO_ROOT / "infra" / "ci_cd" / "run_post_deploy_verification.py"
    assert runner_path.exists(), "Post-deploy verification runner must exist"
    assert os.access(runner_path, os.R_OK), "Post-deploy verification runner must be readable"

def test_pip_extra_index_url_cloudbuild_pipelines():
    """Validates that all pip install commands across CloudBuild pipelines configure --extra-index-url for Artifact Registry."""
    import re
    expected_url = "https://us-central1-python.pkg.dev/riccardo-blog-test-v1/python-pypi/simple/"
    expected_pattern = re.compile(rf"--extra-index-url(?:=|\s+)[\"']?{re.escape(expected_url)}[\"']?")
    pip_pattern = re.compile(r"(?:^|[;&|\s])(?:pip|pip3|python[0-9.]*\s+-m\s+pip)\s+install\b")

    # Validate all CloudBuild pipeline manifests
    cb_files = sorted(set(list(REPO_ROOT.glob("cloudbuild*.yaml")) + list(REPO_ROOT.glob("infra/**/cloudbuild*.yaml"))))
    assert len(cb_files) >= 2, "Must find at least cloudbuild.yaml and cloudbuild-agent-engine.yaml"

    checked_required = {"cloudbuild.yaml": False, "cloudbuild-agent-engine.yaml": False}

    for cb_path in cb_files:
        docs = load_yaml_file(cb_path)
        for doc in docs:
            if not isinstance(doc, dict):
                continue
            for step in doc.get("steps", []):
                scripts_to_check = []
                if "script" in step and step["script"]:
                    scripts_to_check.append(step["script"])
                
                entrypoint = step.get("entrypoint", "")
                args = step.get("args", [])
                args_str = " ".join(args)
                if entrypoint:
                    scripts_to_check.append(f"{entrypoint} {args_str}")
                else:
                    scripts_to_check.append(args_str)

                for raw_script in scripts_to_check:
                    normalized_script = raw_script.replace("\\\n", " ").replace("\\\r\n", " ")
                    for line in normalized_script.splitlines():
                        if pip_pattern.search(line) or (entrypoint in ("pip", "pip3") and "install" in line):
                            if cb_path.name in checked_required:
                                checked_required[cb_path.name] = True
                            assert expected_pattern.search(line), (
                                f"Python package installation in {cb_path.name} (step: {step.get('id', 'unnamed')}) "
                                f"missing extra-index-url: {line.strip()}"
                            )

    for req_name, found in checked_required.items():
        assert found, f"{req_name} must contain at least one pip install invocation"

def test_dockerfile_and_requirements_extra_index_url():
    """Validates that Dockerfile builder stage and requirements files configure --extra-index-url for python-pypi."""
    import re
    expected_url = "https://us-central1-python.pkg.dev/riccardo-blog-test-v1/python-pypi/simple/"
    expected_flag_pattern = re.compile(rf"--extra-index-url(?:=|\s+)[\"']?{re.escape(expected_url)}[\"']?")
    pip_pattern = re.compile(r"(?:^|[;&|\s])(?:pip|pip3|python[0-9.]*\s+-m\s+pip)\s+install\b")

    # Validate all Dockerfiles across the repository
    dockerfiles = sorted(set(list(REPO_ROOT.glob("Dockerfile*")) + list(REPO_ROOT.glob("**/Dockerfile*"))))
    found_pip_in_dockerfile = False
    for df in dockerfiles:
        if ".venv" in df.parts or ".agents" in df.parts:
            continue
        content = df.read_text(encoding="utf-8")
        normalized = content.replace("\\\n", " ").replace("\\\r\n", " ")
        for line in normalized.splitlines():
            if pip_pattern.search(line):
                found_pip_in_dockerfile = True
                assert expected_flag_pattern.search(line), f"{df.name} pip install missing extra-index-url: {line.strip()}"

    assert found_pip_in_dockerfile, "Repository Dockerfiles must contain at least one pip install invocation"

    # Validate infra/agent_engine/requirements.txt
    ae_req_path = REPO_ROOT / "infra" / "agent_engine" / "requirements.txt"
    assert ae_req_path.exists(), "infra/agent_engine/requirements.txt must exist"
    ae_req_lines = [l.strip() for l in ae_req_path.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
    assert any(expected_flag_pattern.search(l) for l in ae_req_lines), (
        f"infra/agent_engine/requirements.txt must retain --extra-index-url configuration for {expected_url}"
    )

    # Validate root requirements.txt
    root_req_path = REPO_ROOT / "requirements.txt"
    assert root_req_path.exists(), "requirements.txt must exist"
    root_req_lines = [l.strip() for l in root_req_path.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
    assert any(expected_flag_pattern.search(l) for l in root_req_lines), (
        f"requirements.txt must configure --extra-index-url for {expected_url}"
    )

def test_extra_index_url_security_and_format_edge_cases():
    """Validates security posture and formatting of Artifact Registry extra-index-url configurations."""
    import re
    expected_url = "https://us-central1-python.pkg.dev/riccardo-blog-test-v1/python-pypi/simple/"
    extra_index_pattern = re.compile(r"--extra-index-url(?:=|\s+)(\S+)")
    isolated_index_pattern = re.compile(r"(?<!-)--index-url\b")

    files_to_check = [
        REPO_ROOT / "cloudbuild.yaml",
        REPO_ROOT / "cloudbuild-agent-engine.yaml",
        REPO_ROOT / "Dockerfile",
        REPO_ROOT / "requirements.txt",
        REPO_ROOT / "infra" / "agent_engine" / "requirements.txt",
    ]
    for filepath in files_to_check:
        text = filepath.read_text(encoding="utf-8")

        # 1. Ensure no pipeline or build file uses dangerous --index-url (which would override public PyPI)
        for line in text.splitlines():
            if isolated_index_pattern.search(line):
                assert False, f"Found dangerous --index-url overriding PyPI in {filepath.name}: {line.strip()}"

        # 2. Extract every configured --extra-index-url from actual file content and validate
        urls = extra_index_pattern.findall(text)
        assert len(urls) > 0, f"{filepath.name} must declare at least one --extra-index-url"
        for raw_url in urls:
            url = raw_url.strip('"\'')
            assert url == expected_url, f"Unexpected extra-index-url in {filepath.name}: {url}"
            assert url.startswith("https://"), f"Artifact Registry URL must enforce HTTPS transport in {filepath.name}: {url}"
            assert url.endswith("/simple/"), f"Artifact Registry URL must follow PEP 503 trailing slash convention in {filepath.name}: {url}"
```

---

### 10. `tests/test_ui_portal.py`
```python
#!/usr/bin/env python3
"""
Automated Headless Playwright UI Test Suite for Analyst Response Agent (ARA) Web Portal
Validates DOM structure, A2UI executive client components, modal drawers, workspace switcher,
and client-side defensive error trapping without external network dependencies.
"""

import os
from pathlib import Path
import pytest
from playwright.sync_api import sync_playwright

STATIC_HTML_PATH = Path(__file__).parent.parent / "app" / "static" / "index.html"

@pytest.fixture(scope="module")
def browser_context():
    """Launches headless Chromium for UI test scenarios."""
    with sync_playwright() as p:
        chrome_path = "/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None
        launch_kwargs = {
            "headless": True,
            "args": [
                "--no-sandbox",
                "--disable-gpu",
                "--disable-dev-shm-usage",
                "--window-size=1920,1080"
            ]
        }
        if chrome_path:
            launch_kwargs["executable_path"] = chrome_path

        browser = p.chromium.launch(**launch_kwargs)
        context = browser.new_context(viewport={"width": 1920, "height": 1080})
        yield context
        browser.close()

def test_ui_portal_header_and_workspace_selector(browser_context):
    """Verifies portal header, connection badge, and workspace selector initialization."""
    page = browser_context.new_page()
    page.goto(f"file://{STATIC_HTML_PATH.resolve()}")

    # 1. Verify Page Title and Header
    title = page.title()
    assert "Analyst Response Agent" in title

    header_text = page.locator("header").inner_text()
    assert "Analyst Response Agent" in header_text

    # 2. Verify Cloud Run Connection Badge
    assert "Cloud Run Connected" in header_text

    # 3. Verify Workspace Selector Dropdown is Present
    workspace_select = page.locator("#workspace-selector")
    assert workspace_select.is_visible()
    page.close()

def test_ui_portal_chat_controls_and_quick_actions(browser_context):
    """Verifies the chat input container, submit button, and quick action buttons."""
    page = browser_context.new_page()
    page.goto(f"file://{STATIC_HTML_PATH.resolve()}")

    # 1. Chat input textarea
    user_input = page.locator("#user-input")
    assert user_input.is_visible()
    user_input.fill("Test inquiry for criteria extraction")
    assert user_input.input_value() == "Test inquiry for criteria extraction"

    # 2. Chat form submit button (scoped to #chat-form)
    submit_btn = page.locator("#chat-form button[type='submit']")
    assert submit_btn.is_visible()

    # 3. Verify Quick Action Chips
    quick_actions = page.locator("button:has-text('Document Intake Form'), button:has-text('Saved Artifacts')")
    assert quick_actions.count() > 0
    page.close()

def test_ui_saved_artifacts_modal_drawer(browser_context):
    """Verifies opening and closing the right-side Saved Artifacts drawer modal."""
    page = browser_context.new_page()
    page.goto(f"file://{STATIC_HTML_PATH.resolve()}")

    modal = page.locator("#saved-artifacts-modal")
    # Modal starts hidden
    assert not modal.is_visible() or "hidden" in (modal.get_attribute("class") or "")

    # Trigger modal open via UI helper or button
    page.evaluate("openSavedArtifactsModal()")
    page.wait_for_timeout(200)

    # Modal should now be visible or have hidden class removed
    modal_class = modal.get_attribute("class") or ""
    assert "hidden" not in modal_class or modal.is_visible()

    # Close modal
    page.evaluate("closeSavedArtifactsModal()")
    page.wait_for_timeout(200)
    modal_class_closed = modal.get_attribute("class") or ""
    assert "hidden" in modal_class_closed
    page.close()

def test_ui_responsive_mobile_viewport(browser_context):
    """Verifies that the UI renders without horizontal breakage on mobile viewports."""
    page = browser_context.new_page()
    page.set_viewport_size({"width": 375, "height": 812})  # iPhone dimensions
    page.goto(f"file://{STATIC_HTML_PATH.resolve()}")

    # Verify header still visible
    assert page.locator("header").is_visible()
    # Verify chat input remains visible
    assert page.locator("#user-input").is_visible()
    page.close()

def test_ui_defensive_error_trap_elements(browser_context):
    """Verifies client-side JavaScript contains defensive DOM error trapping handlers."""
    page = browser_context.new_page()
    page.goto(f"file://{STATIC_HTML_PATH.resolve()}")

    html_content = page.content()
    # Verify defensive catch blocks are present in DOM
    assert "Failed to render A2UI surface" in html_content
    assert "Error connecting to Cloud Run" in html_content or "formatMarkdown" in html_content
    page.close()
```

---

### 11. `requirements.txt`
```ini
fastapi>=0.111.0
uvicorn[standard]>=0.30.0
pydantic>=2.7.0
pydantic-settings>=2.3.0
sqlalchemy[asyncio]>=2.0.30
asyncpg>=0.29.0
pgvector>=0.2.5
google-cloud-aiplatform>=1.55.0
google-cloud-logging>=3.10.0
google-cloud-trace>=1.11.0
opentelemetry-api>=1.25.0
opentelemetry-sdk>=1.25.0
opentelemetry-exporter-gcp-trace>=1.6.0
opentelemetry-instrumentation-fastapi>=0.46b0
opentelemetry-instrumentation-sqlalchemy>=0.46b0
pytest>=8.2.0
pytest-asyncio>=0.23.6
playwright>=1.40.0
```

---

### 12. `Dockerfile`
```dockerfile
# Stage 1: Builder
FROM python:3.11-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /build

# Install build dependencies required for compiling Python packages (e.g., asyncpg C extensions)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Create virtual environment and install dependencies
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements.txt .
RUN pip install --no-cache-dir --extra-index-url https://us-central1-python.pkg.dev/riccardo-blog-test-v1/python-pypi/simple/ --upgrade pip && \
    pip install --no-cache-dir --extra-index-url https://us-central1-python.pkg.dev/riccardo-blog-test-v1/python-pypi/simple/ -r requirements.txt


# Stage 2: Production Runtime
FROM python:3.11-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

WORKDIR /app

# Install runtime PostgreSQL client library required for database connectivity
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    && rm -rf /var/lib/apt/lists/*

# Create dedicated non-root user and group for runtime execution
RUN groupadd -r conductor-group && \
    useradd -r -g conductor-group -s /sbin/nologin -d /app conductor-runtime

# Copy virtual environment from builder stage
COPY --from=builder /opt/venv /opt/venv

# Copy application source code and set proper ownership
COPY --chown=conductor-runtime:conductor-group . /app

# Switch to non-root user
USER conductor-runtime

# Expose HTTP service port
EXPOSE 8080

# Execute FastAPI via Uvicorn with 2 workers tailored for Cloud Run concurrency
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
```

---

## Conductor v3 decoupled Dev2Prod pipelines (December 2026)

Conductor v3 separates backend API delivery, Flutter WebAssembly frontend delivery, and Vertex AI Agent Engine delivery into three independent pipelines inside project `riccardo-blog-test-v1` (`us-central1`).

### Track 1A: Flutter `3.50.2` / Dart `3.14.2` frontend (`cloudbuild-frontend.yaml` and `Dockerfile.frontend`)

* **EOL builder replacement:** `Dockerfile.frontend` replaces the end-of-life Cirrus Labs Flutter container with `debian:bookworm-slim` downloading the official `flutter_linux_3.50.2-stable.tar.xz` archive verified against SHA-256 `7a625ddf6a3370342e36e9a8b81092150f02455457ba81a17286e1ad0fd71462`.
* **In-build quality gates:** Stage 1 runs `flutter pub get`, `flutter analyze` (`0` issues), `flutter test` (`20/20` passing, including authenticated `/api/v1/auth/me` and `/api/v1/rfi/*` tests), and `flutter build web --wasm --release`, then deletes `*.map` and `*.symbols` files before copying assets to `nginx:1.30-alpine-slim` (with `apk upgrade --no-cache`, `openssl` `3.5.10-r0`, and a flattened final stage).
* **Size ceiling, COOP/COEP headers, Zero-Trust OIDC, and `X-Conductor-IAP-JWT` forwarding:** `verify-image-size` enforces a hard `< 20 MB` (`20,971,520` bytes) compressed ceiling (`19,260,662` bytes / `18.37 MB` measured in production build `5e6ff550`, `0` CVEs in Artifact Analysis). `infra/frontend/nginx.conf.template` repeats `Cross-Origin-Opener-Policy: same-origin` and `Cross-Origin-Embedder-Policy: credentialless` inside every static `location` block (`crossOriginIsolated: true`), includes `/tmp/backend_auth.inc` inside `location /api/`, and copies `$http_x_goog_iap_jwt_assertion` into `X-Conductor-IAP-JWT` (PR #10, `e9d5ab3`) so Cloud Run GFE does not strip the Google-signed IAP JWT before it reaches the non-IAP backend. `infra/frontend/40-refresh-oidc-token.sh` fetches a signed OIDC identity token from the GCE Metadata Server on startup and every 30 minutes to inject `X-Serverless-Authorization` for IAM-authenticated `conductor-v3-backend-{dev,staging,prod}`. `.gcloudignore` anchors `/build/` and un-ignores `frontend/build/web/version.json`, `frontend/web/*.png`, and `frontend/web/icons/*.png`.
* **Built-in Cloud Run IAP, IAP OIDC verifier, and agent identity annotations:** All three manifests (`infra/cloudrun/service-frontend-{dev,staging,prod}.yaml`) declare `run.googleapis.com/iap-enabled: "true"`, `apphub.cloud.google.com/functional-type: agent`, `run.googleapis.com/functional-type: agent`, `run.googleapis.com/identity-type: agent-identity`, and `run.googleapis.com/identity-certificate-enabled: "true"`. Live frontend services remove `allUsers`, bind `roles/run.invoker` exclusively to `serviceAccount:service-105792947502@gcp-sa-iap.iam.gserviceaccount.com`, grant `roles/iap.httpsResourceAccessor` to `domain:google.com`, `domain:averyn.joonix.net`, and authorized principals, and authenticate interactive `@google.com` users through External Custom OAuth client `105792947502-hgipivkm9gg9ff6mbferqtd468ep7ei6.apps.googleusercontent.com`. `skaffold-frontend.yaml` runs base64-embedded `infra/frontend/verify_frontend.py` on `gcr.io/google.com/cloudsdktool/cloud-sdk:slim` (PR #9, `9faf9e9`), probing `[0/6] HTTP 302 -> accounts.google.com`, acquiring an IAP OIDC bearer token via `metadata:identity` / `iamcredentials:generateIdToken` / `gcloud`, and executing all 6 authenticated WASM, MIME, gzip, SPA, COOP/COEP, and `/api/` checks (`test_08_verify_frontend_iap_oidc_discovery_and_bearer_auth` enforces base64 parity).

### Track 1B: Go `1.27.5` Cloud Run BFF (`cloudbuild-v3.yaml`, `Dockerfile.v3`, and `skaffold-v3.yaml`)

* **Hermetic Go tests, `0`-CVE modules, and minimal runtime:** Step 1 executes `go test -mod=vendor -v ./...` (`9/9` backend packages) on `golang:1.27.5-bookworm` with `google.golang.org/genai v1.69.0` and patched transitive dependencies `google.golang.org/grpc v1.83.2` (`CVE-2026-84445`), `go.opentelemetry.io/otel v1.47.0` (`CVE-2026-128085`), `golang.org/x/crypto v0.55.0`, and `golang.org/x/net v0.58.0` (`0` total CVEs in Artifact Analysis). `Dockerfile.v3` compiles a static binary (`CGO_ENABLED=0`) into `gcr.io/distroless/static-debian12:nonroot` (`SERVICE_VERSION=3.3.2`, `VERIFICATION_MARKER=v3.3.2-verified`, `VERTEX_AI_MODEL=gemini-4-hydrogen`).
* **Live Cloud SQL `pgvector` persistence and Vertex AI Gemini 4:** Startup runs `EnsureSchema` (including idempotent `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` migrations for pre-existing `products`, `workspaces`, `saved_artifacts`, `rfi_questions`, and `rag_document_chunks` tables, PR #8 `1c78e59`) and `EnsureDefaultSeeds` (upgrading pre-existing `Default Enterprise Workspace` rows to retain `"*@google.com"` edit rights), transactional `SELECT ... FOR UPDATE` waiver signing, 768-d `pgvector` cosine search, and live `genai.BackendVertexAI` calls.
* **SBOM and Artifact Analysis:** `anchore/syft:v1.18.1` generates `sbom.spdx.json` (SPDX 2.3), loads it via `gcloud artifacts sbom load`, and archives it to `gs://riccardo-blog-test-v1_cloudbuild/sboms/${BUILD_ID}`.
* **Symmetrical naming, IAP JWT audience parameters, and Zero-Trust OIDC verification:** Backend targets deploy `conductor-v3-backend-{dev,staging,prod}` with per-tier `IAP_AUDIENCE` parameters (`/projects/105792947502/locations/us-central1/services/conductor-v3-frontend-{dev,staging,prod}`), strict 6-origin CORS allowlists, cryptographic ES256/RS256 IAP JWT verification (`iap_verifier.go` + `middleware.go` reading `x-goog-iap-jwt-assertion` or `X-Conductor-IAP-JWT`), `/api/v1/auth/me` and `/api/v1/rfi/*` routes, `CanEdit` RBAC enforcement, Revision-only `run.googleapis.com/identity-*` annotations, and zero `allUsers` IAM bindings. `skaffold-v3.yaml` executes `verify-conductor-v3` (using `iamcredentials:generateIdToken` for private worker-pool OIDC authentication across health, version marker, and Model Armor DLP/SQLi checks) and `verify-agent-evaluation` on production canaries, locating bundled `python3` dynamically inside `gcr.io/google.com/cloudsdktool/cloud-sdk:slim`.

### Track 2: Vertex AI Agent Engine (`cloudbuild-agent-engine.yaml`)

* Configures Go `1.27.5` ADK v2 tests in `app/agent_engine_go` (including live `google.golang.org/genai v1.69.0`, `google.golang.org/grpc v1.83.2`, `go.opentelemetry.io/otel v1.47.0`, `golang.org/x/crypto v0.57.0`, and `golang.org/x/net v0.59.0`), builds `infra/agent_engine/Dockerfile.adk-deployer`, validates Agent Platform Gateway routes (`infra/gateway/deploy_gateway.py --validate-only`), and targets disjoint Cloud Deploy targets `agent-engine-dev`, `agent-engine-staging`, and `agent-engine-prod`. On December 31, 2026, `adk-deployer:latest` was rebuilt with P1 Vertex AI Gemini 4 routing and `0`-CVE Go dependencies (`2797dad8`, `0` Go stdlib/CRITICAL CVEs; 2 upstream Debian 13 `perl` CVEs remain in `cloud-sdk:slim`), and `release-ae-2797dad8` succeeded across all three Agent Engine targets (`1423301859237429248` in `prod`). Live legacy `conductor-v2` and `conductor-v2-pipeline` resources remain retired (`NOT_FOUND` verified).

### Disjoint Cloud Deploy target isolation (resolved December 11, 2026)

* Prior to `8d09e10`, both `clouddeploy-v3.yaml` and `clouddeploy-frontend.yaml` declared regional targets named `dev`, `staging`, and `prod`, causing frontend pipeline applies to overwrite backend `deployParameters`.
* `clouddeploy-frontend.yaml` and `infra/frontend/automations.yaml` now use dedicated frontend target IDs **`fe-dev`**, **`fe-staging`**, and **`fe-prod`**, verified by `test_06_disjoint_targets_nginx_coop_coep_and_assets` in [`tests/test_frontend_pipeline_and_automations.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/tests/test_frontend_pipeline_and_automations.py) and live parallel rollouts on December 11.

### Sovereign Git pull requests via Developer Connect

* Pull request branches push through **Developer Connect Account Connector** `code-assist-github-m9j0w4sc` (`us-central1`, `proxyConfig.enabled: true`, `repo` scope):
  `https://us-central1-git.developerconnect.dev/a/105792947502/code-assist-github-m9j0w4sc/nateaveryg/analyst-response-conductor.git`
* Short-lived OAuth bearer tokens authenticate via `gcloud auth print-access-token` with zero PATs or SSH keys stored on disk. System connection `github-testing-02` remains read-only for CI ingestion.

### Verified production release ledger (`riccardo-blog-test-v1`, `us-central1`)

| Date | Track | Cloud Build ID | Image tag, SBOM digest, and verified metrics | Cloud Deploy release | Production URL and status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **2026-12-31** | **Track 1B (Go `1.27.5` BFF – PR #10)** | `e7a51adb-4376-437b-8bfc-ebded7de74b7` (`e9d5ab3`) | `conductor-v3:v3-3-2` (`sha256:2d1ab93a81e6...`, **`0` CVEs** in Artifact Analysis, live Cloud SQL `pgvector` + legacy column migrations, Vertex AI Gemini 4 `genai v1.69.0`, `grpc v1.83.2`, `otel v1.47.0`, `/api/v1/auth/me` + `/api/v1/rfi/*`, `X-Conductor-IAP-JWT` ES256/RS256 JWKS validation, `9/9` Go `-race` packages) | `release-v3-e7a51adb-4376-437b-8bfc-ebded7de74b7` (`dev`, `staging`, `prod` 25/50/100 all `SUCCEEDED`) | `https://conductor-v3-backend-prod-4izasuhqpq-uc.a.run.app` (`100% SUCCEEDED`, `myb3w0gj`, live Chrome `HTTP 200` on `/auth/me`, `/workspaces`, `/a2ui/chat`, `/rfi/questions`) |
| **2026-12-31** | **Track 1A (Flutter `3.50.2` UI – PR #10)** | `5e6ff550-0032-40b5-b950-332ec8a0d26a` (`e9d5ab3`) | `conductor-v3-frontend:iap-jwt-fwd-v1` (`sha256:70e3e7d97bd8...`, **`19,260,662` bytes / `18.37 MB`** `< 20 MB`, `nginx:1.30-alpine-slim`, **`0` CVEs** in Artifact Analysis, `20/20` Flutter tests, `0` analyze issues, IAP `/api/v1/auth/me` + `/api/v1/rfi/*`, `X-Conductor-IAP-JWT` GFE passthrough) | `release-fe-5e6ff550-0032-40b5-b950-332ec8a0d26a` (`fe-dev`, `fe-staging`, `fe-prod` 25/50/100 all `SUCCEEDED` with `6/6` IAP OIDC verification on `cloud-sdk:slim`) | `https://conductor-v3-frontend-prod-4izasuhqpq-uc.a.run.app` (`100% SUCCEEDED`, `myb3rxhi`, live Chrome `@google.com` IAP login verified) |
| **2026-12-31** | **Track 2 (ADK Go Agent Engine – PR #8)** | `2797dad8-83f1-4893-bddd-efcb8113671e` (`1c78e59`) | `adk-deployer:latest` (Go `1.27.5`, live `google.golang.org/genai v1.69.0`, `grpc v1.83.2`, `otel v1.47.0`, **`0` Go stdlib/CRITICAL CVEs**; 2 upstream Debian 13 `perl` CVEs remain in `cloud-sdk:slim`) | `release-ae-2797dad8` (`agent-engine-dev`, `agent-engine-staging`, `agent-engine-prod` all `SUCCEEDED`) | Reasoning Engine `1423301859237429248` (`SUCCEEDED`) |
| **2026-12-30** | **Track 1B (Go `1.27.5` BFF – PR #5)** | `e410fa18-aff0-42ee-9a9f-1de888655703` (`acd4e8c`) | `conductor-v3:v3-3-2` (`sha256:8ce338eee898...`, **`0` CVEs** in Artifact Analysis, `"*@google.com"` edit rights on `Default Enterprise Workspace`, ES256/RS256 IAP JWT + 6-origin CORS + `CanEdit` RBAC, `5/5` Go `-race` packages) | `release-v3-e410fa18-aff0-42ee-9a9f-1de888655703` (`dev`, `staging`, `prod` 25/50/100 all `SUCCEEDED`, `myan71lb`) | Superseded by `release-v3-e7a51adb` |
| **2026-12-30** | **Track 1B (Go `1.27.5` BFF – PR #4)** | `735d8100-9e82-460a-94f5-7af35665ed22` (`20532cf`) | `conductor-v3:v3-3-2` (`golang.org/x/crypto v0.54.0`, `golang.org/x/net v0.57.0`, **`0` CVEs** in Artifact Analysis, P0 IAP JWT + CORS + RBAC + docs merge) | `release-v3-735d8100-9e82-460a-94f5-7af35665ed22` (`dev`, `staging`, `prod` 25/50/100 all `SUCCEEDED`, `myakl8tt`) | Superseded by `release-v3-e410fa18` |
| **2026-12-30** | **Track 1B (Go `1.27.5` BFF – P0 hotfix)** | `99cb57af-bfa5-4702-afae-fce574db5320` | `conductor-v3:v3-3-2-sec-p0-1708` (`sha256:c3a98cf73d89...`, `golang.org/x/crypto v0.54.0`, `golang.org/x/net v0.57.0`, **`0` CVEs** in Artifact Analysis, `5/5` Go `-race` packages) | `release-v3-99cb57af-bfa5-4702-afae-fce574db5320` (`dev`, `staging`, `prod` all `SUCCEEDED`, `myae67ly`) | Superseded by `release-v3-735d8100` |
| **2026-12-30** | **Track 2 (ADK Go Agent Engine)** | `5d9b86ad` | `adk-deployer:latest` (`sha256:a1cc3ef3ed38...`, Go `1.27.5`, **`0` Go stdlib/CRITICAL CVEs**; 2 upstream Debian `perl` CVEs remain in `cloud-sdk:slim`, `2/2` ADK tests) | `release-ae-5d9b86ad` (`agent-engine-dev`, `agent-engine-staging`, `agent-engine-prod` all `SUCCEEDED`) | Superseded by `release-ae-2797dad8` |
| **2026-12-18** | **Track 1A (Flutter `3.50.2` UI)** | `2b7021d7-6673-4995-bf2e-fd4b6821e7c1` (`5m 03s`) | `conductor-v3-frontend:8d67af8-openssl-fix` (`sha256:97696441e8b5...`, **`19,248,240` bytes / `18.36 MB`** < `20 MB`, `nginx:1.30-alpine-slim` / Alpine 3.24.4, `openssl` `3.5.10-r0`, **`0` CVEs** in Artifact Analysis, SLSA Level 3, SPDX 2.3 SBOM uploaded, 8/8 Flutter tests, `0` analyze issues) | `release-fe-2b7021d7-6673-4995-bf2e-fd4b6821e7c1` (`fe-dev`, `fe-staging`, `fe-prod` 25/50/100) + built-in Cloud Run IAP + External Custom OAuth enabled `2026-12-30` | Superseded by `release-fe-5e6ff550` |
| **2026-12-11** | **Track 1B (Go `1.27.5` BFF)** | `52350312-9840-4783-bbeb-cd77955af41a` (`2m 22s`) | `conductor-v3:5c8608a-backend-rename` (`sha256:746fd2653d7c...`, SPDX 2.3 SBOM uploaded, 5/5 Go packages, Zero-Trust IAM `0` `allUsers`) | `release-v3-52350312-r5` (`dev`, `staging`, `prod` all `SUCCEEDED` via `generateIdToken`) | Superseded by `release-v3-99cb57af` |
| **2026-12-12** | **Track 1A (Flutter `3.50.2` UI)** | `36f34d45-622b-4349-9368-04c08261ae46` (`5m 52s`) | `conductor-v3-frontend:5c8608a-fe-oidc-r2` (`sha256:f3362113aaaa...`, `19,619,520` bytes / `18.71 MB` < `20 MB`, Zero-Trust OIDC proxy, 8/8 Flutter tests, `0` analyze issues, SPDX 2.3 SBOM uploaded) | `release-fe-36f34d45-622b-4349-9368-04c08261ae46` (`fe-dev`, `fe-staging`, `fe-prod` 25/50/100) | Superseded by `release-fe-2b7021d7` |
| **2026-12-11** | **Track 1B (Go `1.27.5` BFF)** | `cb12ee6f-0670-4b38-ad44-f16609abb745` (`2m 36s`) | `conductor-v3:8d09e10` (`sha256:743b98ce9f08...`, SPDX 2.3 SBOM uploaded, 5/5 Go packages) | `release-v3-cb12ee6f-0670-4b38-ad44-f16609abb745` (`dev`, `staging`, `prod` 25/50/100) | Retired (`conductor-v3-prod` deleted after zero-downtime cutover) |
| **2026-12-11** | **Track 1A (Flutter `3.50.2` UI)** | `d10a6e9e-4ecb-48d4-8381-ab263ffaf584` (`5m 14s`) | `conductor-v3-frontend:92a0b19` (`sha256:02d9bfbe5bbf...`, `19,610,971` bytes / `18.70 MB` < `20 MB`, 8/8 Flutter tests, `0` analyze issues, SPDX 2.3 SBOM uploaded) | `release-fe-d10a6e9e-4ecb-48d4-8381-ab263ffaf584` (`fe-dev`, `fe-staging`, `fe-prod` 25/50/100) | Superseded by `release-fe-36f34d45` |
| **2026-12-10** | **Track 1B (Go `1.27.5` BFF)** | `42c61505-c5ce-4715-a14e-e87133f47451` (`2m 56s`) | `conductor-v3:3dab887` (SPDX 2.3 SBOM + 5/5 Go tests) | `release-v3-0c2d45a-r2` (`dev`, `staging`, `prod` 25/50/100) | Superseded by `release-v3-cb12ee6f` |
| **2026-12-10** | **Track 1A (Flutter `3.50.2` UI)** | `52d6c8e6-34d0-419b-af2c-087f21a03516` (`5m 19s`) | `conductor-v3-frontend:3dab887` (`18.66 MB` < `20 MB`, 6/6 tests) | `release-fe-0c2d45a` (`dev`, `staging`, `prod` 25/50/100) | Superseded by `release-fe-d10a6e9e` |

---

## Appendix: Pipeline change log

| Date | Commit / release | Pipeline component | Summary of changes |
| :--- | :--- | :--- | :--- |
| **2026-12-31** | `r13` (`e9d5ab3`, `release-fe-5e6ff550`, `release-v3-e7a51adb`, `release-ae-2797dad8`, PRs #7–#10, `ADR-20261231-15`) | `backend/go.mod`, `backend/internal/db/`, `backend/internal/genai/`, `backend/internal/api/`, `app/agent_engine_go/`, `frontend/lib/`, `infra/frontend/verify_frontend.py`, `infra/frontend/nginx.conf.template`, `skaffold-frontend.yaml` | Wired live Cloud SQL `pgvector` persistence with idempotent `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` legacy column migrations and `"*@google.com"` workspace upgrade; integrated live Vertex AI Gemini 4 (`google.golang.org/genai v1.69.0`) across Go BFF and Go ADK Agent Engine (`release-ae-2797dad8`) and patched transitive `grpc v1.83.2` (`CVE-2026-84445`), `otel v1.47.0` (`CVE-2026-128085`), `x/crypto`, and `x/net` for **`0` CVEs** (`myb3w0gj`); added `/api/v1/auth/me` and `/api/v1/rfi/*` and removed hardcoded Flutter user emails and sample RFI rows (`20/20` tests); switched `skaffold-frontend.yaml` to `cloud-sdk:slim` with base64-embedded IAP OIDC `verify_frontend.py`; added `X-Conductor-IAP-JWT` passthrough in Frontend Nginx (`18.37 MB`, `0` CVEs, `myb3rxhi`) and ES256/RS256 JWKS verification in Go BFF; verified live Chrome `@google.com` sign-in returning `HTTP 200` across `/auth/me`, `/workspaces`, `/a2ui/chat`, and `/rfi/questions`. |
| **2026-12-30** | `r12` (`release-v3-e410fa18`, `release-ae-5d9b86ad`, PR #4 + PR #5, `ADR-20261230-14`) | `backend/go.mod`, `backend/internal/api/`, `backend/internal/db/repository.go`, `clouddeploy-v3.yaml`, `infra/cloudrun/service-frontend-*.yaml`, `infra/cloudrun/service-v3*.yaml*`, `cloudbuild-agent-engine.yaml` | Remediated all 14 Go backend CVEs (`golang.org/x/crypto v0.54.0`, `golang.org/x/net v0.57.0`, `conductor-v3:v3-3-2`, **`0` CVEs**, active `prod` revision `myan71lb`); enabled built-in Cloud Run IAP (`run.googleapis.com/iap-enabled: "true"`) on `conductor-v3-frontend-{dev,staging,prod}` with `domain:google.com` access and External Custom OAuth (`105792947502-hgipivkm9gg9ff6mbferqtd468ep7ei6.apps.googleusercontent.com`, `0` `allUsers`); added per-tier `IAP_AUDIENCE` in `clouddeploy-v3.yaml`, cryptographic ES256/RS256 IAP JWT verification (`iap_verifier.go`), strict 6-origin CORS, and `CanEdit` RBAC with `"*@google.com"` edit rights on `Default Enterprise Workspace` (PR #5 `acd4e8c`); rebuilt `adk-deployer:latest` on Go `1.27.5` (`release-ae-5d9b86ad`, `0` Go CRITICAL CVEs); deleted live `conductor-v2` Cloud Run service and `conductor-v2-pipeline` Cloud Deploy pipeline. |
| **2026-12-18** | `8d67af8-openssl-fix` (`release-fe-2b7021d7`) | `Dockerfile.frontend`, `cloudbuild-frontend.yaml`, `tests/test_frontend_pipeline_and_automations.py` | Remediated `CVE-2025-15467` and all 59 OS CVEs in `conductor-v3-frontend` by upgrading from EOL `nginx:1.27-alpine-slim` (Alpine 3.21.3, `openssl` `3.3.3-r0`) to flattened `nginx:1.30-alpine-slim` (Alpine 3.24.4 with `apk upgrade --no-cache`: `libcrypto3`/`libssl3` `3.5.10-r0`, `nginx` `1.30.9-r1`, `busybox` `1.37.0-r35`, `zlib` `1.4-r0`), stripping `/usr/sbin/nginx-debug`, and verifying `19,248,240` bytes (`18.36 MB` < `20 MB`), `0` CVEs in Artifact Analysis, SLSA Build Level 3, and `100%` rollout across `fe-dev`, `fe-staging`, and `fe-prod` (`mxt78i93`). |
| **2026-12-11** | `refactor/backend-service-names` (`release-v3-52350312-r5`, `release-fe-36f34d45`) | `clouddeploy-v3.yaml`, `skaffold-v3.yaml`, `Dockerfile.frontend`, `infra/cloudrun/service-v3*.yaml*`, `infra/cloudrun/verify_cloudrun_v3.sh`, `infra/cloudrun/service-frontend-*.yaml`, `infra/frontend/nginx.conf.template`, `infra/frontend/40-refresh-oidc-token.sh` | Renamed backend Cloud Run services to `conductor-v3-backend-{dev,staging,prod}` with zero downtime; removed unsupported Revision-only annotations from top-level `kind: Service` metadata; replicated per-service Agent Identity IAM bindings and enforced Zero-Trust IAM (`0` `allUsers`, scoped `roles/run.invoker`); added `iamcredentials:generateIdToken` OIDC fallback in `verify_cloudrun_v3.sh` and `40-refresh-oidc-token.sh` (`X-Serverless-Authorization`) in frontend Nginx (`18.71 MB` < `20 MB`); updated App Hub `conductor-app`, retired `conductor-v3-{dev,staging,prod}`, and passed `43/43` post-retirement live checks. |
| **2026-12-11** | `5c8608a` (`8d09e10`, `92a0b19`, PR #2) | `clouddeploy-frontend.yaml`, `infra/frontend/automations.yaml`, `infra/frontend/nginx.conf.template`, `infra/cloudrun/service-v3.yaml.template`, `.gcloudignore`, `tests/test_frontend_pipeline_and_automations.py` | Namespaced frontend Cloud Deploy targets to `fe-dev`/`fe-staging`/`fe-prod` (eliminating target collision with backend `dev`/`staging`/`prod`); repeated COOP/COEP headers across static Nginx `location` blocks (`crossOriginIsolated: true`); un-ignored `frontend/web/*.png` and `frontend/web/icons/*.png` in `.gcloudignore`; updated `VERTEX_AI_MODEL` in `service-v3.yaml.template` to `gemini-4-hydrogen`; promoted `release-v3-cb12ee6f` and `release-fe-d10a6e9e` to `100%` production (`42/42` live checks passing); merged PR #2 and synced `main`. |
| **2026-12-10** | `fde1402` (`9f27282`..`93dbcd6`, PR #1) | `Dockerfile.v3`, `Dockerfile.frontend`, `cloudbuild-v3.yaml`, `cloudbuild-frontend.yaml`, `cloudbuild-agent-engine.yaml`, `skaffold-v3.yaml`, `infra/cloudrun/service-frontend-*.yaml`, `.gcloudignore` | Upgraded Go to `1.27.5` and Flutter to `3.50.2` / Dart `3.14.2` on SHA-256-verified `debian:bookworm-slim` (replacing EOL Cirrus Labs image); aligned Cloud Run `agent-identity` annotations on frontend manifests; added dynamic bundled `python3` lookup in `skaffold-v3.yaml`; anchored `/build/` in `.gcloudignore`; promoted `release-v3-0c2d45a-r2` and `release-fe-0c2d45a`; merged PR #1 via Developer Connect Account Connector `code-assist-github-m9j0w4sc`. |
| **2026-10-26** | `eb58ee3` | `cloudbuild.yaml`, `tests/` | Synchronized `gemini-3.8-flash` defaults and expanded Playwright and adversarial UI verification coverage (`r7`). |
| **2026-09-09** | `c7337b3`..`c8ba342` | `cloudbuild-v3.yaml`, `cloudbuild-frontend.yaml`, `cloudbuild-agent-engine.yaml`, `skaffold-v3.yaml` | Added Syft `v1.18.1` SPDX 2.3 SBOM upload, Binary Authorization manifest declarations, production canary agent evaluation, Cloud Run SPIFFE agent identity, and Developer Connect workstation Git workflows (`ADR-01` through `ADR-12`). |
| **2026-08-24** | Initial baseline | `cloudbuild.yaml`, `clouddeploy.yaml`, `skaffold.yaml`, `Dockerfile` | Created initial Python FastAPI Cloud Build and Cloud Deploy pipeline with Pytest, Playwright, and post-deploy verification hooks. |
