# Architectural decision record: Cloud SQL `pgvector` persistence, live Vertex AI Gemini 4, Cloud IAP frontend identity, and GFE JWT forwarding

> **ADR ID:** ADR-20261231-15  
> **Status:** Accepted  
> **Date:** 2026-12-31  
> **Deciders:** Outbound Product Management Lead and Platform Engineering  
> **Scope:** Go Cloud Run BFF (`conductor-v3-backend-*`), Flutter WASM frontend (`conductor-v3-frontend-*`), Go ADK Vertex AI Agent Engine (`app/agent_engine_go`), Cloud SQL PostgreSQL 16 + `pgvector` schema migrations, and Cloud Deploy frontend IAP OIDC verification (`skaffold-frontend.yaml`)  
> **Related:** [ADR-20261210-13](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/ADR-20261210-13-a2ui-v1-gemini4-model-router-and-toolchain-modernization.md), [ADR-20261230-14](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/ADR-20261230-14-cloud-run-iap-go-rbac-cve-remediation-and-v2-retirement.md)

---

## 1. Context and problem statement

Following P0 security hardening (`ADR-20261230-14`), five P1 production readiness gaps blocked live multi-user operation on Conductor v3:

1. **Volatile in-memory Go repository state:** Although `backend/cmd/server/main.go` connected to Cloud SQL PostgreSQL 16, [`backend/internal/db/repository.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/internal/db/repository.go) stored workspaces, artifacts, RFI questions, waivers, provenance, and RAG chunks inside process-local Go maps. Container restarts wiped tenant data, and pre-existing Python v2 tables lacked newly added columns (for example, `rag_document_chunks.chunk_type`).
2. **Mocked Go reasoning and embedding calls:** Both the Go BFF (`inclusion_analyzer.go`, `embedding.go`) and the Go ADK Agent Engine (`app/agent_engine_go/agent/conductor_agent.go`) lacked a live `google.golang.org/genai` Vertex AI client, and several manifests still defaulted to `gemini-3.8-flash`.
3. **Hardcoded frontend user identity and static RFI rows:** [`frontend/lib/main.dart`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/frontend/lib/main.dart) hardcoded `'averyn@google.com'` and seeded five static RFI sample rows (`SEC-01` through `SEC-05`) instead of fetching authenticated Cloud IAP identity and Cloud SQL-backed RFI questions from the BFF.
4. **Built-in Cloud Run IAP breaking frontend Cloud Deploy verification:** Once `run.googleapis.com/iap-enabled: "true"` gated `conductor-v3-frontend-*`, [`infra/frontend/verify_frontend.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/infra/frontend/verify_frontend.py) received `HTTP 302` redirects to `accounts.google.com`, and `skaffold-frontend.yaml` ran an older frozen script baked into `agent-engine-deployer:slim`.
5. **Cloud Run GFE stripping `x-goog-iap-jwt-assertion` across tiers:** When Frontend Nginx reverse-proxied `/api/` calls to non-IAP `conductor-v3-backend-prod`, Google Frontend (GFE) stripped the reserved `x-goog-iap-jwt-assertion` header, causing authenticated browser loads to receive `HTTP 401 Missing verified Cloud IAP JWT assertion`.

---

## 2. Decision

We execute four P1 engineering pillars across PRs #7 through #10 (`9cceb24`, `1c78e59`, `9faf9e9`, and `e9d5ab3`) and roll all three pipelines to `100%` production:

### Pillar 1: Cloud SQL PostgreSQL 16 + `pgvector` persistence and legacy column migrations

* Replaced volatile map storage in [`backend/internal/db/repository.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/internal/db/repository.go) with parameterized `pgxpool` queries (`DBTX` interface in [`backend/internal/db/database.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/internal/db/database.go)), isolating offline map fallback strictly into [`backend/internal/db/offline_store.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/internal/db/offline_store.go) for hermetic `DATABASE_URL`-unset tests.
* Wired `EnsureSchema` and `EnsureDefaultSeeds` at startup in [`backend/cmd/server/main.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/cmd/server/main.go), including idempotent `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` migrations across pre-existing `products`, `workspaces`, `saved_artifacts`, `rfi_questions`, and `rag_document_chunks` tables (PR #8, `1c78e59`) and an idempotent `UPDATE workspaces` upgrade ensuring existing `Default Enterprise Workspace` rows retain `"*@google.com"` edit rights.
* Added transactional `SELECT ... FOR UPDATE` dual-custody waiver signing (`SignWaiver`) and real 768-dimensional `pgvector` cosine similarity persistence and retrieval (`UpsertRagChunk` and `SearchRagChunks`) across [`backend/internal/rag/`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/internal/rag/) and [`backend/internal/vector/semantic.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/internal/vector/semantic.go).

### Pillar 2: Live Vertex AI Gemini 4 SDK integration and `0`-CVE transitive patching

* Added `google.golang.org/genai v1.69.0` (`genai.BackendVertexAI`) to [`backend/go.mod`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/go.mod) (+ `backend/vendor/`) and [`app/agent_engine_go/go.mod`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/app/agent_engine_go/go.mod).
* Implemented [`backend/internal/genai/client.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/internal/genai/client.go) and wired live Gemini 4 generation and `gemini-embedding-2` vectors across [`backend/internal/services/inclusion_analyzer.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/internal/services/inclusion_analyzer.go), [`backend/internal/rag/embedding.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/internal/rag/embedding.go), [`app/agent_engine_go/agent/model_router.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/app/agent_engine_go/agent/model_router.go), and [`app/agent_engine_go/agent/conductor_agent.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/app/agent_engine_go/agent/conductor_agent.go), remaining hermetic under `ENVIRONMENT=test*`. Replaced all residual `gemini-3.8-flash` defaults with `gemini-4-hydrogen`.
* Upgraded transitive Go modules introduced by `genai v1.69.0` in PR #8 (`1c78e59`): `google.golang.org/grpc` (`v1.83.1` → `v1.83.2`, fixing HIGH `CVE-2026-84445`), `go.opentelemetry.io/otel*` (`v1.45.0` → `v1.47.0`, fixing MEDIUM `CVE-2026-128085`), `golang.org/x/crypto` (`v0.55.0` in backend; `v0.57.0` in Agent Engine), and `golang.org/x/net` (`v0.58.0` in backend; `v0.59.0` in Agent Engine), restoring **`0` CVEs** in Google Artifact Analysis.

### Pillar 3: Authenticated Cloud IAP frontend identity and live RFI persistence

* Added [`backend/internal/api/auth_handler.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/internal/api/auth_handler.go) (`GET /api/v1/auth/me`) and [`backend/internal/api/rfi_handler.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/internal/api/rfi_handler.go) (`GET /api/v1/rfi/questions`, `POST /api/v1/rfi/ingest`, `PUT /api/v1/rfi/questions/:question_id`), and hardened [`backend/internal/api/governance_handler.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/internal/api/governance_handler.go) with strict workspace RBAC checks.
* Updated [`frontend/lib/main.dart`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/frontend/lib/main.dart), [`frontend/lib/services/api_service.dart`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/frontend/lib/services/api_service.dart), [`frontend/lib/widgets/pluto_spreadsheet_view.dart`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/frontend/lib/widgets/pluto_spreadsheet_view.dart), and [`frontend/lib/widgets/workspace_header.dart`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/frontend/lib/widgets/workspace_header.dart) to resolve the signed-in user from `/api/v1/auth/me`, eliminate hardcoded `'averyn@google.com'` and static sample RFI rows (`SEC-01`..`SEC-05`), and persist edits directly to Cloud SQL via `/api/v1/rfi/*`.

### Pillar 4: Built-in Cloud Run IAP OIDC verifier and `X-Conductor-IAP-JWT` GFE header forwarding

* Updated [`infra/frontend/verify_frontend.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/infra/frontend/verify_frontend.py) (PR #9, `9faf9e9`) to run a `[0/6]` IAP gate check (`HTTP 302` → `accounts.google.com`), extract the IAP OAuth `client_id`, obtain an IAP OIDC bearer token via `metadata:identity` / `iamcredentials:generateIdToken` / `gcloud`, and execute all 6 authenticated WASM, MIME, gzip, SPA, COOP/COEP, and `/api/` probes.
* Switched [`skaffold-frontend.yaml`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/skaffold-frontend.yaml) from frozen `agent-engine-deployer:slim` to `gcr.io/google.com/cloudsdktool/cloud-sdk:slim` with base64-embedded `verify_frontend.py` and dynamic `python3` discovery (matching `skaffold-v3.yaml` and enforced byte-for-byte by `test_08_verify_frontend_iap_oidc_discovery_and_bearer_auth` in [`tests/test_frontend_pipeline_and_automations.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/tests/test_frontend_pipeline_and_automations.py)).
* Added `proxy_set_header X-Conductor-IAP-JWT $http_x_goog_iap_jwt_assertion;` in [`infra/frontend/nginx.conf.template`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/infra/frontend/nginx.conf.template) and fallback header reading in [`backend/internal/api/middleware.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/internal/api/middleware.go) (PR #10, `e9d5ab3`). Because the Go BFF still enforces full ES256/RS256 Google JWKS signature, issuer, timestamp, and `IAP_AUDIENCE` validation against `https://www.gstatic.com/iap/verify/public_key-jwk`, forwarding the unmodified Google-signed JWT across Cloud Run GFE preserves complete Zero-Trust integrity while keeping Cloud Run IAP exclusively on frontends.

---

## 3. Verification and live production rollout evidence (`2026-12-31`)

* **Track 1A – Frontend (`conductor-v3-frontend-prod`):**
  * Cloud Build `5e6ff550-0032-40b5-b950-332ec8a0d26a` (`SUCCESS`), image `conductor-v3-frontend:iap-jwt-fwd-v1` (`sha256:70e3e7d97bd88ad5f78c439c724500f9e584303ea2ff57db7153603cb8af71fb`), **`19,260,662` bytes (`18.37 MB` `< 20 MB`)**, **`0` CVEs** in Artifact Analysis, `20/20` Flutter tests passing, `0` `flutter analyze` issues.
  * Cloud Deploy `release-fe-5e6ff550-0032-40b5-b950-332ec8a0d26a` promoted `fe-dev` → `fe-staging` → `fe-prod` (`canary-25`, `canary-50`, and `stable` all `SUCCEEDED` with `6/6` IAP OIDC probes passing); active revision **`conductor-v3-frontend-prod-myb3rxhi`** at `100%` traffic.
* **Track 1B – Backend (`conductor-v3-backend-prod`):**
  * Cloud Build `e7a51adb-4376-437b-8bfc-ebded7de74b7` (`e9d5ab3`, `SUCCESS`), image `conductor-v3:v3-3-2` (`sha256:2d1ab93a81e67b3f0e62071ed9552097f87773376e15cddae85ceacbd77c81db`), **`0` CVEs** in Artifact Analysis, `9/9` Go `-race` packages passing.
  * Cloud Deploy `release-v3-e7a51adb-4376-437b-8bfc-ebded7de74b7` promoted `dev` → `staging` → `prod` (`canary-25`, `canary-50`, and `stable` all `SUCCEEDED`); active revision **`conductor-v3-backend-prod-myb3w0gj`** at `100%` traffic.
* **Track 2 – Agent Engine (`conductor-agent-engine-pipeline`):**
  * Cloud Build `2797dad8-83f1-4893-bddd-efcb8113671e` (`1c78e59`, `SUCCESS`), `release-ae-2797dad8` (`agent-engine-dev`, `agent-engine-staging`, and `agent-engine-prod` all `SUCCEEDED`, Reasoning Engine `1423301859237429248`), `0` Go stdlib/CRITICAL CVEs.
* **Live production browser and Cloud Logging verification (`2026-12-31T05:38:19–42Z`):**
  * Interactive `@google.com` Chrome reload on `https://conductor-v3-frontend-prod-4izasuhqpq-uc.a.run.app` returned `HTTP 200` across `GET /api/v1/auth/me` (`30.7 ms`), `GET /api/v1/workspaces` (`77.0 ms`, Cloud SQL), `POST /api/v1/a2ui/chat` (`12.4–33.4 ms`), and `GET /api/v1/rfi/questions` (`6.8–55.0 ms`, Cloud SQL).
  * Production startup logs verified `Successfully connected and pinged Cloud SQL PostgreSQL database`, `Cloud SQL schema and default seeds verified`, and `Initialized live Vertex AI Gemini 4 client`.
  * Security negative probes confirmed forged `X-Conductor-IAP-JWT` tokens return `HTTP 401 Invalid Cloud IAP JWT assertion` and missing tokens return `HTTP 401 Missing verified Cloud IAP JWT assertion`.
* **Automated test suites:**
  * `cd backend && go test -mod=vendor -race -count=1 ./...` – **PASS** (`9/9` packages, `0` races).
  * `cd app/agent_engine_go && go test -race -count=1 ./...` – **PASS**.
  * `.venv/bin/pytest tests/test_ui_adversarial_agent.py -v` – **PASS**.
  * `.venv/bin/pytest tests/ --ignore=tests/test_slides_adversarial_review.py -q` – **PASS** (`1,015 passed, 0 failed, 1 skipped`).

---

## 4. Consequences and operational caveats

### Positive consequences

* Tenant workspaces, artifacts, RFI questions, dual-custody waivers, and 768-d `pgvector` RAG chunks persist durably in Cloud SQL PostgreSQL 16 across Cloud Run restarts.
* Both Go BFF and Go ADK Agent Engine execute live Vertex AI Gemini 4 calls (`google.golang.org/genai v1.69.0`) while remaining hermetic during tests and maintaining `0` CVEs across both Cloud Run production images.
* Authenticated `@google.com` users sign in once via Cloud Run IAP and receive end-to-end cryptographic identity validation across Nginx and Cloud Run GFE without exposing backend services publicly.

### Known caveats

* **Concurrent `test_demo_autopilot.py` safety:** `tests/test_demo_autopilot.py` invokes a live `gcloud deploy rollouts cancel` helper; avoid executing it while a Cloud Deploy rollout is actively progressing.
* **Base64 verifier parity:** Whenever `infra/frontend/verify_frontend.py` changes, its base64 block inside `skaffold-frontend.yaml` must be refreshed in the same commit (`test_08_verify_frontend_iap_oidc_discovery_and_bearer_auth` enforces byte-for-byte parity).
* **Remaining P2/P3 backlog:** Live Cloud Build triggers for `frontend/**` and `app/agent_engine_go/**`, App Hub frontend registration, live DCI/AutoCloud/Memorystore Redis VPC telemetry validation, and upstream Debian 13 `perl` CVEs in `adk-deployer:latest` remain tracked for P2 and P3.
