# RFI Conductor Dev2Prod delivery pipelines – 1-pager

**Headline**: Sovereign Workstations, Jetski, Binary Authorization, and dual-layer sandboxes power Dev2Prod delivery.

* **What's new**: Connects Cloud Workstations (`conductor-v3-workstation-cluster`) and Jetski (`ANTIGRAVITY_ENABLED: "true"`) via 2nd-generation Developer Connect and dual-layer sandboxes. Delivers decoupled Frontend (`conductor-v3-frontend`), Backend (`conductor-v3-backend`), and Vertex AI Agent Engine & Gateway (`conductor-agent-engine-pipeline`) tracks. Enforces built-in Cloud Run IAP, 0-CVE containers, Binary Authorization, App Hub topology, and automated canary advancement.
* **Why it matters**: Engineers author and test code in 3GPP-compliant private workstations with zero credentials on disk. Every release validates inside ephemeral Terraform sandboxes and isolated `--sandbox` canary gates before reaching production traffic. Cryptographic SLSA Level 3 attestations block unattested containers from cluster admission deterministically with HTTP 412.

---

## 1. Pipeline overview and runtime topology

RFI Conductor runs in project `riccardo-blog-test-v1` (`us-central1` and `us-east4`) across four architectural layers:

* **Inception – Cloud Workstations, Jetski, and Developer Connect**: Runs inner-loop work on private `e2-standard-16` workstations (`conductor-v3-dev-workstation`) with Jetski (`dev-workstation:latest`). Routes commits via Developer Connect (`gitRepositoryLinks/nateaveryg-analyst-response-conductor`).
* **Track 1A – Cloud Run Frontend (`conductor-v3-frontend-pipeline`)**: Packages Flutter 3.50.2 WASM into Nginx 1.30 Alpine (`< 20 MB`). Enforces built-in Cloud Run IAP, 0-CVE scans, OIDC/IAP proxying, Binary Authorization, and App Hub type `agent`.
* **Track 1B – Cloud Run Backend (`conductor-v3-pipeline`)**: Runs 0-CVE Go 1.27.5 on Cloud SQL (`pgvector`) and Gemini 4. Routes reasoning requests (`AGENT_ENGINE_ENDPOINT_URL`) through the Agent Gateway. Enforces ES256/RS256 IAP JWT checks, 6-origin CORS, `CanEdit` RBAC, CEL egress filtering, and Binary Authorization.
* **Track 2 – Vertex AI Agent Engine & Gateway (`conductor-agent-engine-pipeline`)**: Deploys Go 1.27.5 ADK agents via `adk-deployer:latest`. Synchronizes environment-scoped Agent Gateway route rules (`infra/gateway/route_rules.yaml`). Live legacy `conductor-v2` and `conductor-v2-pipeline` resources were retired on December 30, 2026.

---

## 2. Cloud Workstations, Developer Connect, sandboxes, and Jetski across the Agentic SDLC

Code moves from sovereign Cloud Workstations and Jetski inner-loop pairing through Developer Connect into outer-loop pipelines and dual-layer sandboxes.

![Cloud Workstations, Jetski Agentic SDLC, Developer Connect, and Dual-Layer Sandboxes](images/workstation_jetski_sandbox_pipeline_diagram.jpg)

```mermaid
flowchart LR
    subgraph InnerLoop["1. Inner-loop: Cloud Workstations & Jetski (infra/workstations/)"]
        WS["Cloud Workstation: conductor-v3-workstation-cluster & conductor-v3-dev-workstation (e2-standard-16, Private GKE, CMEK, VPC-SC, & 3GPP_RELEASE_18)"]
        JK_IN["Jetski Inner-Loop (dev-workstation:latest, ANTIGRAVITY_ENABLED=true): 16-thread indexing, /teamwork-preview, go test, pytest, & Playwright red-team"]
        WS --> JK_IN
    end

    subgraph DevConnect["2. Repository connectivity: Developer Connect (infra/triggers/)"]
        DC["2nd-Gen Developer Connect Link: gitRepositoryLinks/nateaveryg-analyst-response-conductor (^main$, zero PATs on disk)"]
        T_FE["Frontend Trigger: conductor-v3-frontend-ci-trigger.yaml (frontend/**)"]
        T_BE["Backend Trigger: conductor-v3-ci-trigger.yaml (backend/**)"]
        T_AE["Agent Engine Trigger: conductor-agent-engine-ci-trigger.yaml -> cloudbuild-agent-engine.yaml (app/agent_engine_go/**)"]
        JK_IN --> DC
        DC --> T_FE
        DC --> T_BE
        DC --> T_AE
    end

    subgraph OuterLoop["3. Outer-loop: Dual-layer sandboxes & Jetski autonomous delivery"]
        SB1["Layer 1 Pre-Prod Sandbox (infra/terraform/demo_sandboxes/): Cloud Run v2, GKE Autopilot mesh, SLSA L3 Artifact Registry, & WIF (test_and_deploy_sandboxes.sh)"]
        SB2["Layer 2 Canary Eval Sandbox (SANDBOX_MODE=true / --sandbox): skaffold-v3.yaml + evaluate_production_agent.py on canary-25 & canary-50 (golden_eval_dataset.json)"]
        JK_OUT["Jetski Outer-Loop Probes & Remediation: verify_frontend.py, verify_cloudrun_v3.sh, verify_gateway.py, verify_agent_engine.go, & auto-rollback"]
        T_FE & T_BE & T_AE --> SB1 --> SB2 --> JK_OUT
    end
```

### Cloud Workstations and Developer Connect repository connectivity (`infra/workstations/` and `infra/triggers/`)

Defined in `infra/workstations/workstation-cluster.yaml`, `infra/workstations/workstation-config.yaml`, `infra/workstations/provision_demo_workstation.sh`, `infra/workstations/teardown_demo_workstation.sh`, and `infra/triggers/`:

* **Cloud Workstations (`conductor-v3-workstation-cluster` and `conductor-v3-dev-workstation`)**: Runs on a private GKE cluster (`enablePrivateEndpoint: true`). Shielded `e2-standard-16` hosts disable public IPs (`disablePublicIpAddresses: true`). Enforces CMEK (`workstation-cmek`), VPC Service Controls (`telecom_perimeter`), and 3GPP Release 18 (`SOVEREIGN_TELECOM_MODE: "3GPP_RELEASE_18"`, `sovereignty-level: 3gpp-compliant`). Demo instances spin up and tear down via `provision_demo_workstation.sh` and `teardown_demo_workstation.sh`.
* **Developer Connect repository connectivity**: Workstations store zero personal access tokens (PATs) or SSH keys on disk. Commits push to `^main$` through the 2nd-generation Developer Connect link (`projects/riccardo-blog-test-v1/locations/us-east4/connections/github-testing-02/gitRepositoryLinks/nateaveryg-analyst-response-conductor`). This link feeds `conductor-v3-frontend-ci-trigger.yaml` (`frontend/**`), `conductor-v3-ci-trigger.yaml` (`backend/**`), and `conductor-agent-engine-ci-trigger.yaml` (`app/agent_engine_go/**`, `cloudbuild-agent-engine.yaml`).

### Dual-layer sandbox architecture (pre-production and canary evaluation)

RFI Conductor isolates pre-production infrastructure tests and live production canary evaluations across two complementary sandbox layers:

* **Layer 1 – Ephemeral sandboxes (`infra/terraform/demo_sandboxes/`)**: Terraform provisions Cloud Run v2 (`google_cloud_run_v2_service`) and GKE Autopilot (`google_container_cluster`, `enable_autopilot = true`). Includes a SLSA Level 3 immutable Artifact Registry (`google_artifact_registry_repository`, `immutable_tags = true`) and federated Workload Identity Pool (`google_iam_workload_identity_pool`). Automated HCL validation and deployment execute via `infra/terraform/demo_sandboxes/test_and_deploy_sandboxes.sh` before production rollout.
* **Layer 2 – In-pipeline canary evaluation sandbox (`SANDBOX_MODE="true"` / `--sandbox`)**: Configured in `skaffold-v3.yaml` and `scripts/evaluate_production_agent.py` (`EvaluationSandbox`). Blocks unauthorized filesystem writes, subprocess spawns, and outbound sockets while scoring `data/golden_eval_dataset.json` during `canary-25` and `canary-50` phases. Enforces groundedness (`>= 0.80`), hallucination rate (`<= 0.05`), and tool-call accuracy (`>= 0.90`) gates without mutating production tenant workspaces.

### Jetski (Antigravity) across the inner-loop and outer-loop pipeline

Running inside `us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/dev-workstation:latest` with `ANTIGRAVITY_ENABLED: "true"`, **Jetski** accelerates both loops of the Agentic SDLC:

* **Inner-loop (Cloud Workstation + Antigravity IDE)**: Powers pair programming (`agy -i`), 16-thread indexing (`ANTIGRAVITY_INDEXING_THREADS: "16"`), and `/teamwork-preview` task decomposition. Runs hermetic local sandbox and test suites (`go test`, `pytest`, and Playwright red-team UI agents) before commits push.
* **Outer-loop (CI/CD orchestration, canary verification, and live remediation)**: Authors Skaffold, Cloud Deploy, and Agent Gateway manifests (`deploy_gateway.py --validate-only`). Pushes commits through Developer Connect to trigger automated Cloud Build and Cloud Deploy releases. Executes post-deploy smoke, DLP, and gateway probes (`verify_frontend.py`, `verify_cloudrun_v3.sh`, `verify_gateway.py`, and `verify_agent_engine.go`), and autonomously remediates rollout regressions.

---

## 3. Deploying to Google Cloud Run (decoupled frontend and backend)

Splitting the frontend and backend into separate images and triggers isolates UI updates from backend connections and rollbacks.

![Track 1: Decoupled Cloud Run Frontend and Backend delivery pipelines](images/cloud_run_pipeline_diagram.jpg)

```mermaid
flowchart LR
    subgraph FE["1A. Cloud Run Frontend pipeline (conductor-v3-frontend-pipeline)"]
        F1["Trigger: frontend/** (cloudbuild-frontend.yaml)"]
        F2["Multi-stage build: Flutter 3.50.2 WASM + Nginx 1.30 Alpine (18.37 MB, 0 CVEs)"]
        F3["Syft SPDX 2.3 SBOM, Artifact Analysis, Binary Authz, & Built-in Cloud Run IAP"]
        F4["Cloud Deploy: fe-dev -> fe-staging -> Manual Approval -> fe-prod Canary (25%/50%/100%)"]
        F5["Automations: auto-promote-dev-to-staging & auto-advance-canary"]
        F6["Verify: verify_frontend.py on cloud-sdk:slim (6-point IAP OIDC, WASM, & SPA probe)"]
        F1 --> F2 --> F3 --> F4 --> F5 --> F6
    end

    subgraph BE["1B. Cloud Run Backend pipeline (conductor-v3-pipeline)"]
        B1["Trigger: backend/** (cloudbuild-v3.yaml + Go 1.27.5 -race tests, 10/10)"]
        B2["Headless build: Go 1.27.5 static binary on Distroless non-root (0 CVEs)"]
        B3["Syft SPDX 2.3 SBOM, SLSA L3, Binary Authz, & ES256/RS256 IAP JWT + RBAC"]
        B4["Cloud Deploy: dev -> staging -> Manual Approval -> prod Canary"]
        B5["Automations: auto-promote-dev-to-staging & auto-advance-canary"]
        B6["Verify: verify_cloudrun_v3.sh + evaluate_production_agent.py + AutoCloud"]
        B1 --> B2 --> B3 --> B4 --> B5 --> B6
    end

    subgraph RT["Runtime data plane & governance"]
        DB["Cloud SQL (pgvector): /api/v1/auth/me, /workspaces, /artifacts, /rfi/*, /export"]
        CACHE["Memorystore Redis: conductor-cache session state"]
        GW["Agent Gateway (Model Armor DLP & CEL Egress): /query, /streamQuery, /getAgentCard"]
        AH["App Hub: conductor-app application inventory & DCI DORA metrics"]
    end

    F6 -. "Nginx /api/ reverse proxy" .-> B6
    B6 --> DB
    B6 --> CACHE
    B6 --> GW
    B6 -. "Topology & telemetry" .-> AH
```

### Track 1A – Cloud Run Frontend (`conductor-v3-frontend`)

Defined in `infra/triggers/conductor-v3-frontend-ci-trigger.yaml`, `cloudbuild-frontend.yaml`, `Dockerfile.frontend`, `clouddeploy-frontend.yaml`, `skaffold-frontend.yaml`, and `infra/frontend/automations.yaml`:

* **Development products used**: Engineers author Flutter Web code inside private Workstations (`conductor-v3-dev-workstation`). They pair with Jetski (`agy -i`). They validate UI journeys using Playwright headless test suites (`mcr.microsoft.com/playwright/python:v1.49.0-noble`). Commits push without credentials on disk via Developer Connect (`gitRepositoryLinks/nateaveryg-analyst-response-conductor`).
* **Deployment products used**: Cloud Build compiles multi-stage containers (`Dockerfile.frontend`) using Flutter 3.50.2 and Nginx 1.30 Alpine. Anchore Syft (v1.18.1) generates SPDX 2.3 SBOMs registered into Google Artifact Analysis (`0` CVEs). Images publish to Artifact Registry (`conductor-repo`). They deploy to Cloud Run with built-in IAP, Binary Authorization, and App Hub.
* **Path-isolated CI trigger**: Fires only on changes to `frontend/**`, `infra/frontend/**`, or frontend pipeline manifests.
* **Hermetic build and size gate**: Compiles Flutter 3.50.2 WASM onto flattened `nginx:1.30-alpine-slim` (`18.37 MB`, `< 20 MB`). Emits COOP/COEP headers and forwards OIDC `X-Serverless-Authorization` plus `X-Conductor-IAP-JWT` on `/api/` proxy calls.
* **Built-in IAP and canary automations**: Enables `run.googleapis.com/iap-enabled: "true"` with zero `allUsers` bindings across `fe-dev`, `fe-staging`, and `fe-prod`. Grants interactive `@google.com` access via External Custom OAuth and `domain:google.com` IAP bindings. Auto-promotes `fe-dev` to `fe-staging` and requires approval before `fe-prod` canary progression (`25% -> 50% -> 100%`).
* **6-point synthetic verification gate**: Gates every stage via `infra/frontend/verify_frontend.py` on `cloud-sdk:slim`. Probes verify IAP OIDC auth, WASM, MIME, gzip, SPA routing, proxy, and headers.

### Track 1B – Cloud Run Backend (`conductor-v3-backend`)

Defined in `infra/triggers/conductor-v3-ci-trigger.yaml`, `cloudbuild-v3.yaml`, `Dockerfile.v3`, `clouddeploy-v3.yaml`, `skaffold-v3.yaml`, `infra/cloudrun/service-v3.yaml.template`, and `infra/security/unified_access_policy.yaml`:

* **Development products used**: Backend developers write Go 1.27.5 code within Cloud Workstations using Jetski and Gin. They validate logic locally with `go test -mod=vendor -race ./...`. Pytest suites test against Cloud SQL (`pgvector`).
* **Deployment products used**: Cloud Build compiles 0-CVE static binaries onto Google Distroless non-root runtimes (`gcr.io/distroless/static-debian12:nonroot`). Anchore Syft (v1.18.1) creates SPDX 2.3 SBOMs loaded into Google Artifact Analysis. Cloud Deploy releases containers to Cloud Run v2 (`conductor-v3-backend-{dev,staging,prod}`). Releases enforce Zero-Trust IAM, ES256/RS256 IAP JWT validation, 6-origin CORS, `CanEdit` RBAC, and Binary Authorization.
* **Path-isolated CI trigger and Go tests**: Fires on `backend/**` changes while ignoring `frontend/**` commits. Runs `go test -mod=vendor` with patched `grpc v1.83.2`, `otel v1.47.0`, `x/crypto`, and `x/net`.
* **Split runtime routing and egress governance**: Persists `/api/v1/workspaces`, `/api/v1/artifacts`, `/api/v1/rfi/*`, and `/api/v1/export` in Cloud SQL (`pgvector`). Executes live Vertex AI Gemini 4 (`genai v1.69.0`) and caches state in Redis (`conductor-cache`). Forwards reasoning requests to `AGENT_ENGINE_ENDPOINT_URL` with `.cloud.google.com` allowlisting, `x-goog-spiffe-id` identity, and `X-Governed-By` loop prevention.
* **Binary Authorization and breakglass alerting**: Project policy `default` (`built-by-cloud-build`) and declarative `conductor-built-by-cloud-build` block unattested images. Policy `alerting-policy.yaml` alerts within 300 seconds on denials (`status.code=7` or `9`) and breakglass (`run.googleapis.com/binary-authorization-breakglass`).
* **3-tier DLP probe and live AI evaluation**: Gates every rollout stage with `infra/cloudrun/verify_cloudrun_v3.sh`. Canary phases evaluate `scripts/evaluate_production_agent.py` (`groundedness >= 0.80`, `hallucination <= 0.05`, `tool_call_accuracy >= 0.90`). AutoCloud rollout reviews (`evaluate_autocloud_rollout.py`) gate progression.

---

## 4. Deploying to Vertex AI Agent Engine and Agent Gateway

The Agent Engine pipeline uses Cloud Deploy Custom Target Types to deploy Go ADK agents and synchronize Gateway routes.

![Track 2: Vertex AI Agent Engine and Gateway delivery pipeline](images/agent_engine_pipeline_diagram.jpg)

```mermaid
flowchart LR
    subgraph CI_AE["1. Continuous integration (cloudbuild-agent-engine.yaml)"]
        A1["Go 1.27.5 ADK tests (app/agent_engine_go) + deploy_gateway.py --validate-only"]
        A2["Build & push adk-deployer:latest (Go 1.27.5, adkgo v2.3.0, 0 Go CRITICAL CVEs)"]
        A3["Apply clouddeploy-agent-engine.yaml & create release"]
        A1 --> A2 --> A3
    end

    subgraph CustomTarget["2. Cloud Deploy custom target (vertex-ai-agent-engine)"]
        C1["Render action: render-agent-engine (manifest.txt)"]
        C2["Deploy action: adk deploy agentengine + deploy_gateway.py --env <tier>"]
        C3["Verify action: verify_agent_engine.go + verify_gateway.py (7-point DLP/CORS)"]
        A3 --> C1 --> C2 --> C3
    end

    subgraph Promotion["3. Autonomous stage progression (Reasoning Engines & Gateway)"]
        P1["agent-engine-dev (ID: 7652483831332601856)"]
        P2["Auto-promote rule (promote-dev-to-staging)"]
        P3["agent-engine-staging (ID: 313868238532378624)"]
        P4["Auto-promote rule (promote-staging-to-prod)"]
        P5["agent-engine-prod (ID: 1423301859237429248)"]
        C3 --> P1 --> P2 --> P3 --> P4 --> P5
    end
```

### Continuous integration and custom target delivery

Defined in `infra/triggers/conductor-agent-engine-ci-trigger.yaml`, `cloudbuild-agent-engine.yaml`, `clouddeploy-agent-engine.yaml`, `infra/agent_engine/skaffold-agent-engine.yaml`, `infra/agent_engine/automations.yaml`, and `infra/gateway/route_rules.yaml`:

* **Development and deployment products used**: Reasoning agents utilize the Vertex AI Agent Development Kit (ADK) Go framework in `app/agent_engine_go`. Deployment automation packages into `adk-deployer:latest` (`infra/agent_engine/Dockerfile.adk-deployer`) using Cloud Build. Cloud Deploy coordinates custom target `vertex-ai-agent-engine` across environments and updates Agent Platform Agent Gateway (`conductor-v3-ingress-gateway`) route rules.
* **ADK deployer and gateway validation**: Runs `go test -v ./...` in `app/agent_engine_go` and validates routes (`python3 infra/gateway/deploy_gateway.py --validate-only`). Builds `adk-deployer:latest` and creates Cloud Deploy release `release-ae-${SHORT_ID}`.
* **Environment-scoped Reasoning Engines and Gateway routes**: Invokes `adk deploy agentengine` and `python3 infra/gateway/deploy_gateway.py --env <tier>` across environments. Targets `7652483831332601856` (`dev`), `313868238532378624` (`staging`), and `1423301859237429248` (`prod`).
* **Dual verification gate**: Runs `infra/agent_engine/verify_agent_engine.go` (3 smoke scenarios) and `infra/gateway/verify_gateway.py` (21-check IAP, DLP, CORS, and SPIFFE suite) before auto-promotion.

---

## 5. Side-by-side pipeline comparison

| Dimension | Cloud Run Frontend (`conductor-v3-frontend`) | Cloud Run Backend (`conductor-v3-backend`) | Vertex AI Agent Engine & Gateway (`conductor-agent-engine`) |
| :--- | :--- | :--- | :--- |
| **Development products** | Cloud Workstations, Jetski (`agy -i`), Flutter 3.50.2 / Dart 3.14.2, Playwright | Cloud Workstations, Jetski, Go 1.27.5, Gin, Cloud SQL, Redis Memorystore | Cloud Workstations, Jetski, Vertex AI ADK Go 1.27.5 |
| **Deployment products** | Cloud Build, Docker, Syft, Artifact Registry, Cloud Run IAP, Cloud Deploy | Cloud Build, Syft, Artifact Registry, Binary Authz, Cloud Deploy, Cloud Run | Cloud Build, Docker, adk-deployer, Cloud Deploy, Agent Gateway |
| **Workstation & Developer Connect** | `conductor-v3-dev-workstation` + `gitRepositoryLinks/nateaveryg-analyst-response-conductor` | `conductor-v3-dev-workstation` + `gitRepositoryLinks/nateaveryg-analyst-response-conductor` | `conductor-v3-dev-workstation` + `gitRepositoryLinks/nateaveryg-analyst-response-conductor` |
| **CI trigger & scope** | `conductor-v3-frontend-ci-trigger.yaml` (`frontend/**`) | `conductor-v3-ci-trigger.yaml` (`backend/**`) | `conductor-agent-engine-ci-trigger.yaml` (`app/agent_engine_go/**`, `infra/agent_engine/**`, & `infra/gateway/**`) |
| **Cloud Build & container base** | `cloudbuild-frontend.yaml` + flattened `nginx:1.30-alpine-slim` (`0` CVEs) | `cloudbuild-v3.yaml` + Distroless static Debian 12 non-root (`0` CVEs) | `cloudbuild-agent-engine.yaml` + Go `1.27.5` `Dockerfile.adk-deployer` |
| **Supply chain & SBOM** | Anchore Syft v1.18.1 SPDX 2.3 loaded into Artifact Analysis (`0` CVEs) | Anchore Syft v1.18.1 SPDX 2.3 + SLSA Level 3 signed provenance (`0` CVEs) | Signed Cloud Build provenance on `adk-deployer:latest` (`0` Go CRITICAL CVEs) |
| **Admission & access control** | Built-in Cloud Run IAP (`0` `allUsers`) + Binary Authz (`HTTP 412`) | Zero-Trust IAM + ES256/RS256 IAP JWT + 6-origin CORS + `CanEdit` RBAC | IAM Workload Identity + SPIFFE trust domain validation |
| **Cloud Deploy pipeline** | `conductor-v3-frontend-pipeline` (`fe-dev` / `fe-staging` / `fe-prod`) | `conductor-v3-pipeline` (`dev` / `staging` / `prod`) | `conductor-agent-engine-pipeline` (Custom Target) |
| **Cloud Deploy automations** | `auto-promote-dev-to-staging` + `auto-advance-canary` | `auto-promote-dev-to-staging` + `auto-advance-canary` | `promote-dev-to-staging` + `promote-staging-to-prod` |
| **Runtime footprint** | Nginx 1.30 Alpine (`18.37 MB`, `< 20 MB`, `256Mi`, concurrency `250`) | Distroless Go 1.27.5 (`512Mi`, Cloud SQL `pgvector`, Memorystore Redis, Vertex AI Gemini 4, `AGENT_ENGINE_ENDPOINT_URL`) | Managed Vertex AI Reasoning Engines + Agent Platform Agent Gateway |
| **Egress & network governance** | Nginx `/api/` proxy with OIDC `X-Serverless-Authorization` and `X-Conductor-IAP-JWT` forwarding | Unified Access Policy CEL egress filter blocking unapproved public internet | Model Armor DLP extension, CORS, and SPIFFE URI validation |
| **Sandbox & canary isolation** | Pre-prod Terraform sandbox (`infra/terraform/demo_sandboxes/`) | Pre-prod Terraform sandbox + `--sandbox` (`SANDBOX_MODE="true"`) on `canary-25`/`canary-50` | Pre-prod Terraform sandbox + `deploy_gateway.py --validate-only` |
| **Production rollout** | Manual approval + `25% -> 50% -> 100%` canary | Manual approval + `25% -> 50% -> 100%` canary | Autonomous promotion (`promote-staging-to-prod`) |
| **Verification gates** | `verify_frontend.py` on `cloud-sdk:slim` (6-point IAP OIDC, WASM, & SPA probe) | `verify_cloudrun_v3.sh` + `evaluate_production_agent.py` + AutoCloud | `verify_agent_engine.go` + `verify_gateway.py` (21-check IAP/DLP/CORS suite) |
| **Application topology & metrics** | App Hub `agent` functional type + Developer Connect Insights | App Hub `conductor-app` + DCI DORA metrics | App Hub service mapping + Agent Gateway telemetry |

---

## 6. Evidence audit and verification status

To forbid ungrounded claims, this section records verified operational evidence. It also lists remaining operational boundaries.

### Empirically verified components

The following components have verified declarative definitions, passing tests, and live project evidence in `riccardo-blog-test-v1`:

* **Hermetic 0-CVE container builds**: `Dockerfile.frontend` (`18.37 MB`, `< 20 MB`) and `Dockerfile.v3` (`grpc v1.83.2`, SLSA L3) report `0` CVEs.
* **Live IAP, Cloud SQL, and Gemini 4**: Chrome sign-in verified `/api/v1/auth/me`, `/workspaces`, `/a2ui/chat`, and `/rfi/questions` (`200`). Production logs confirm Cloud SQL `pgvector`, live Gemini 4, and `X-Conductor-IAP-JWT` checks.
* **Legacy retirement and `adk-deployer:latest` refresh**: Live `conductor-v2` and `conductor-v2-pipeline` return `NOT_FOUND`. `adk-deployer:latest` rebuilt on Go 1.27.5 (`release-ae-2797dad8`) with `0` Go CRITICAL CVEs.
* **Live Cloud Build triggers and App Hub topology**: Three `us-east4` triggers link to `nateaveryg-analyst-response-conductor` (`github-testing-02`). Active triggers cover `conductor-v3-ci-trigger`, `conductor-v3-frontend-ci-trigger`, and `conductor-agent-engine-ci-trigger`. App Hub `conductor-app` registers all 9 active services, including `conductor-v3-frontend-{dev,staging,prod}` with type `AGENT`.
* **Live Developer Connect Insights DORA telemetry**: `conductor-insights` (`state: COMPLETE`) links all 6 backend and frontend services. Live `STATE_ACTIVE` `deployment-events` and `developerconnect.googleapis.com%2Fsdlc_deployment` logs capture DORA telemetry, including `conductor-v3-backend-prod-myb9crxy`.
* **Binary Authorization drill and alerting**: Project policy `default` (`built-by-cloud-build`) enforces strict admission on all 6 services. All 6 services retain `0` breakglass annotations and `0` `allUsers` bindings. Ephemeral `conductor-v3-binauthz-drill` (deleted to `NOT_FOUND`) verified unattested denial (`system_event` `status.code=7`) and `activity` breakglass (`run.googleapis.com/binary-authorization-breakglass`). Policy `14879012329320376349` (`averyn@google.com` channel `5639939042298344290`) fired live incident `0.ogujzhhqqm5k`, while declarative `conductor-built-by-cloud-build` passes 53 tests.
* **Live AutoCloud Cloud Monitoring polling**: `scripts/evaluate_autocloud_rollout.py --live` polled active `conductor-v3-backend-prod-myb9crxy` via Cloud Monitoring (`time_series_count: 6`). Observed metrics recorded `12` requests, `0` 5xx errors, `50.18 ms` P99 latency, and `0` denials (`ADVANCE`). Checks 3–4 report `NOT_EVALUATED` unless `--eval-scorecard` is passed.
* **Live Memorystore Redis VPC connectivity**: SLSA L3 build `d44716fc-a185-4f29-8f06-abc9b91e780b` (`0` CVEs) deployed `conductor-v3-backend-{dev,staging,prod}-myb9crxy` via Cloud Deploy. All three tiers attach `tiered-web-app-vpc-cx` (`private-ranges-only`) to `conductor-cache` (`tiered-web-app-cache`, `10.137.125.91:6379`). Authenticated `/ready` returns `redis: connected` and `redis_mode: memorystore` across all three tiers. Production serves `100%` traffic with `0` `allUsers` bindings and returns `401` on forged IAP JWTs.
* **Supply chain SBOM generation**: Syft SPDX 2.3 SBOM generation and Artifact Analysis upload steps pass in `test_cloudbuild_sbom_conformance.py`.
* **Agent Gateway route rules**: Declarative route rules validate cleanly via `deploy_gateway.py --validate-only` and route to Reasoning Engines in `test_agent_gateway_integration.py`.
* **Dual-layer sandboxes**: Layer 1 Terraform sandboxes pass HCL checks, and Layer 2 `--sandbox` canary evaluations pass on `golden_eval_dataset.json`.

### Flagged missing evidence and operational boundaries

The following operational boundaries and upstream dependencies remain unverified or constrained in live production:

* **Upstream base CVEs in `adk-deployer:latest`**: Two upstream Debian 13 `perl` CVEs remain in `cloud-sdk:slim`. No upstream Debian patch is published yet.
* **Cloud Run `PlatformPolicy` API boundary**: Public Binary Authorization `v1` `PlatformPolicy` exposes only `gkePolicy` and rejects `cloudRunPolicy`. Live Cloud Run enforcement therefore uses project policy `default` (`built-by-cloud-build`).
* **Live AutoCloud AI evaluation inputs**: `scripts/evaluate_autocloud_rollout.py --live` marks groundedness and hallucination checks `NOT_EVALUATED` unless `--eval-scorecard` is passed. It never falls back to stale mock scorecards.
