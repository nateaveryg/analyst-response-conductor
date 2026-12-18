# Architectural decision record: A2UI 1.0 unification, Gemini 4 model router, security hardening, and toolchain modernization

> **ADR ID:** ADR-20261210-13  
> **Status:** Accepted  
> **Date:** 2026-12-10 (updated 2026-12-11)  
> **Deciders:** Outbound Product Management Lead, Principal Solutions Architect, and Platform Engineering  
> **Scope:** Python FastAPI orchestrator, Go Cloud Run BFF, Flutter WebAssembly frontend, Vertex AI Gemini 4 routing, A2UI 1.0 / A2A wire contracts, and Dev2Prod CI/CD  
> **Related:** [ADR-20260829-01](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/ADR-20260829-01-hybrid-go-python-architecture.md), [ADR-20260903-08](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/ADR-20260903-08-production-canary-agent-evaluation.md), [ADR-20260908-10](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/ADR-20260908-10-cloud-run-functional-type-agent-and-identity.md), [ADR-20260908-11](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/ADR-20260908-11-cloud-workstations-sovereign-git-delivery-and-developer-connect.md)

---

## 1. Context and problem statement

Following the `r7` (`gemini-3.8-flash`) release, a full architectural and sub-agent audit identified four structural limitations across Conductor v2 and v3:

1. **Single-model mismatch across heterogeneous sub-agents:** Running every sub-agent on one uniform Flash model under-served high-judgment Phase 1, Phase 2, Phase 5, and Phase 6 reasoning while over-allocating compute to closed-set routing and tab classification.
2. **Protocol drift between v2 and v3:** Conductor v2 (FastAPI + HTML portal) and Conductor v3 (Go BFF + Flutter WASM) maintained separate A2UI payloads without a shared A2UI 1.0 catalog, standardized action envelope, or cross-runtime A2A JSON-RPC endpoint.
3. **End-of-life and aging toolchains:** `Dockerfile.frontend` depended on the retired `ghcr.io/cirruslabs/flutter` base image and legacy Flutter `3.24` / `flutter_markdown`, while Go services lagged behind `Go 1.27.5`.
4. **Fail-open security and deployment gaps:** Code inspection uncovered unverified IAP identity headers, silent production mock fallback risks, short-prefix attestation hashes, unbounded upstream proxy reads in Go, missing Cloud Run `agent-identity` annotations on frontend manifests, and shared Cloud Deploy target names colliding across backend and frontend pipelines.

---

## 2. Decision

We unify Conductor v2 and v3 across four architectural pillars:

### Pillar 1: Centralized 15-role Gemini 4 model router and unified `google-genai` adapter

* **Centralized router (`app/core/model_router.py`, mirrored in `backend/internal/services/a2ui_v1.go`):** Maps all 15 sub-agent roles to explicit model tiers, thinking levels, and confidence-triggered escalations, inspectable at `GET /api/v1/model-router`.
* **Dual lifecycle policies (`MODEL_LIFECYCLE_POLICY`):**
  * `standard`: Routes to `gemini-4-hydrogen` (workhorse synthesis), `gemini-4-neon` (criteria, portfolio mapping, strategy, and demo storyboards), `gemini-4-carbon` (Phase 6 governance review), `gemini-3.5-flash-lite` (fast classification and routing), `gemini-decision-1` (structured compliance screening), `gemini-embedding-2` (768-d RAG vectors), and `deterministic` calendar arithmetic.
  * `long_ga_only`: Routes frontier roles to `gemini-4-argon` and high-volume roles to `gemini-3.5-flash-lite`.
* **Unified SDK client (`app/core/genai_client.py`):** Standardizes inference on `google-genai` via `VertexGenAIProvider` (including structured `evaluate_decisions()`), `MockGenAIProvider` for offline development, and deterministic 768-d semantic unit vectors (`compute_semantic_unit_vector`, mirrored in `backend/internal/rag/embedding.go`).

### Pillar 2: Official A2UI 1.0 and A2A JSON-RPC unification

* Both Python (`app/services/a2ui_v1.py`) and Go (`backend/internal/services/a2ui_v1.go`) emit official **A2UI 1.0** envelopes (`version: "1.0"`, `createSurface`, `updateComponents`, `updateDataModel`, catalog `https://a2ui.org/specification/v1_0/standard_catalog.json`) alongside backward-compatible `a2ui_payloads`.
* Both runtimes expose `POST /api/v1/a2ui/v1/action`, `GET /api/v1/a2ui/v1/catalog`, and `GET /api/v1/model-router`.
* Go BFF handles `jump_to_phase` (`1–7`), `resume_workspace`, and `invoke_narrative_strategy` (with compiled A2UI 1.0 `Table` and `SectionBox` nodes), and delegates ad-hoc open-ended chat through `agentEngineClient`.
* FastAPI exposes `POST /api/v1/a2a` (JSON-RPC 2.0 `agent/card` and `tasks/send`) so the Go BFF (`UNIFIED_BACKEND_URL`) and peer agents can delegate tasks across runtimes.

### Pillar 3: Fail-closed security and governance hardening

* **Cryptographic Cloud IAP verification:** `/api/v1/workspaces` and `/api/v1/a2a` validate signed Cloud IAP JWT assertions rather than trusting raw email headers in production.
* **Production guardrails:** Production mode (`ENVIRONMENT=prod|production`) disables silent `GENAI_MOCK_MODE` fallback and fails `/ready` (`HTTP 503`) if the default `SECURITY_SECRET_KEY` is configured.
* **Full-payload attestation:** Phase 6 waiver signing computes full-payload **HMAC-SHA256** digests.
* **Go BFF proxy and Model Armor bounds:** Enforces a `10 MiB` `io.LimitReader` ceiling on upstream proxy responses, propagates upstream `4xx` denials instead of falling back locally, enforces Model Armor output error handling, and guards map reads with `safeMapString`.
* **Web and Flutter client safety:** `app/static/index.html` adds `Row` recursion depth and cycle guards plus duplicate-surface DOM cleanup; Flutter separates `A2UIField.placeholder` from editable `defaultValue`, formats `PlutoGrid` confidence via `formatConfidencePercent`, and filters tabs via `PlutoGridStateManager.setFilter`.

### Pillar 4: Modernized toolchains, disjoint Cloud Deploy targets, and sovereign PR delivery

* **Go `1.27.5`:** Upgraded `backend/go.mod`, `app/agent_engine_go/go.mod`, `Dockerfile.v3`, `backend/Dockerfile`, `infra/agent_engine/Dockerfile.adk-deployer`, `cloudbuild-v3.yaml`, `cloudbuild-agent-engine.yaml`, and workstation manifests, and updated `VERTEX_AI_MODEL` in `infra/cloudrun/service-v3.yaml.template` to `gemini-4-hydrogen`.
* **Flutter `3.50.2` / Dart `3.14.2` and multi-threaded Skwasm:** Migrated `Dockerfile.frontend` onto `debian:bookworm-slim` downloading the SHA-256-verified official Flutter archive (`7a625ddf6a3370342e36e9a8b81092150f02455457ba81a17286e1ad0fd71462`), stripped `.map`/`.symbols` to keep the Nginx Alpine image under `20 MB` (`18.70 MB` measured), upgraded dependencies (`material_ui: ^1.13.0` with `MaterialUiCompatibilityBridge`, `flutter_markdown_plus: ^1.1.0`, `google_fonts: ^9.0.0`, `flutter_riverpod: ^3.5.0`, `pluto_grid: ^8.1.0`, `flutter_lints: ^6.0.0`), repeated COOP/COEP headers across every static Nginx `location` block (`crossOriginIsolated: true`), added `favicon.ico`, `favicon.png`, `manifest.json`, and PWA icons, and updated `.gcloudignore` to retain `frontend/build/web/version.json` and `frontend/web/**/*.png`.
* **Disjoint Cloud Deploy targets, symmetrical naming, and Zero-Trust IAM:** Updated backend services to `conductor-v3-backend-{dev,staging,prod}` (mirroring `conductor-v3-frontend-{dev,staging,prod}`), moved Revision-only `run.googleapis.com/identity-*` annotations exclusively onto `spec.template.metadata.annotations`, namespaced frontend targets to `fe-dev`/`fe-staging`/`fe-prod` (disjoint from backend `dev`/`staging`/`prod` and Agent Engine `agent-engine-*`), added dynamic `python3` discovery plus `iamcredentials:generateIdToken` OIDC verification in `skaffold-v3.yaml`/`verify_cloudrun_v3.sh`, and enforced Zero-Trust IAM on all three backend services (`0` `allUsers` bindings) using `infra/frontend/40-refresh-oidc-token.sh` (`X-Serverless-Authorization` OIDC injection in Nginx, `18.71 MB` `< 20 MB`).
* **Sovereign Git PRs:** Pull requests push through Developer Connect Account Connector `code-assist-github-m9j0w4sc` (`us-central1`) with short-lived OAuth tokens and zero stored credentials.

---

## 3. Verification and production rollout evidence

* **Offline and preflight suites:** `624` targeted regression and preflight Pytest tests pass (`0` failures, including `13/13` adversarial UI tests, `7/7` frontend OIDC/pipeline tests, `33/33` verification prober tests, `114/114` agent governance tests, and live `--preflight` against Zero-Trust `conductor-v3-backend-prod`), `5/5` Go `1.27.5` backend packages pass (`go test -count=1 -mod=vendor ./...`), and `flutter analyze` (`0` issues) plus `flutter test` (`8/8`) pass.
* **Cloud Build and Cloud Deploy (`riccardo-blog-test-v1`, `us-central1`, December 11–12, 2026):**
  * Backend build `52350312-9840-4783-bbeb-cd77955af41a` (`2m 22s`, SPDX 2.3 SBOM at `sha256:746fd2653d7c4e2ae3cb60ee1609a893cac64be0b6e283a658403db93ed6b037`) promoted via `release-v3-52350312-r5` across `dev`, `staging`, and `prod` to `100% SUCCEEDED` at `https://conductor-v3-backend-prod-4izasuhqpq-uc.a.run.app` (`mxjn19nv`, Zero-Trust IAM with `0` `allUsers` bindings).
  * Frontend build `36f34d45-622b-4349-9368-04c08261ae46` (`5m 52s`, **`18.71 MB`** / `19,619,520` bytes `< 20 MB`, SPDX 2.3 SBOM at `sha256:f3362113aaaa9b3ea0a8daaee718600578423a355df606a3a464f72228b8459b`) promoted via `release-fe-36f34d45-622b-4349-9368-04c08261ae46` across `fe-dev`, `fe-staging`, and `fe-prod` (`canary-25` → `canary-50` → `stable`) to `100% SUCCEEDED` at `https://conductor-v3-frontend-prod-4izasuhqpq-uc.a.run.app` (`mxjnsjgp`).
  * Retired `conductor-v3-{dev,staging,prod}` were unregistered from App Hub `conductor-app` and deleted from Cloud Run after `100%` cutover.
* **Post-retirement live Zero-Trust Playwright and API audit (`100%` traffic):** **`43/43` checks passed** (`26/26` API checks including `HTTP 403` on unauthenticated direct backend access, `17/17` browser checks), measuring `28 ms` TTFB, `134 ms` DOMContentLoaded, `225 ms` load, `1.81 s` (`1,814.0 ms`) Flutter WASM boot, `crossOriginIsolated: true`, `0` Skwasm warnings, `0` console errors, `0` page errors, and `0` failed HTTP requests.

---

## 4. Consequences

### Positive consequences

* Right-sized Gemini 4 routing across all 15 roles with a single `MODEL_LIFECYCLE_POLICY` toggle between `standard` and `long_ga_only`.
* Concurrent backend and frontend Cloud Deploy rollouts run cleanly without `deployParameters` collisions.
* Multi-threaded Skwasm WebAssembly (`crossOriginIsolated: true`) reduced live Flutter boot time from `2.46 s` to `1.81 s` with zero browser warnings or 404s.
* All three backend services (`conductor-v3-backend-{dev,staging,prod}`) run strictly under Zero-Trust IAM (`0` `allUsers` bindings) while frontend Nginx injects auto-refreshed OIDC `X-Serverless-Authorization` tokens with only `8.3 KB` image overhead (`18.71 MB` total).
* All 9 P0–P2 production Playwright findings from December 10 are resolved and verified in production (`5c8608a`).

---

## Appendix: Change log

| Date | Commit | Summary of changes |
| :--- | :--- | :--- |
| **2026-12-18** | `8d67af8-openssl-fix` (`release-fe-2b7021d7`) | Upgraded `Dockerfile.frontend` and `cloudbuild-frontend.yaml` from EOL `nginx:1.27-alpine-slim` (Alpine 3.21.3, `openssl` `3.3.3-r0`) to flattened `nginx:1.30-alpine-slim` (Alpine 3.24.4 with `apk upgrade --no-cache`, `openssl` `3.5.10-r0`), remediating `CVE-2025-15467` and all 59 OS CVEs (`0` CVEs in Artifact Analysis, `18.36 MB` / `19,248,240` bytes `< 20 MB`, SLSA Build Level 3) and rolling out `mxt78i93` to `100%` across `fe-dev`, `fe-staging`, and `fe-prod`. |
| **2026-12-11** | `refactor/backend-service-names` (`release-v3-52350312-r5`, `release-fe-36f34d45`) | Executed zero-downtime backend service rename to `conductor-v3-backend-{dev,staging,prod}`, fixed Cloud Run Revision-only annotations, enforced Zero-Trust IAM (`0` `allUsers` on backend) via Nginx OIDC `X-Serverless-Authorization` (`40-refresh-oidc-token.sh`) and `iamcredentials:generateIdToken` in `verify_cloudrun_v3.sh`, updated App Hub `conductor-app`, retired `conductor-v3-{dev,staging,prod}`, and passed `43/43` post-retirement live checks (`TTFB 28 ms`, `WASM boot 1.81 s`). |
| **2026-12-11** | `5c8608a` (`8d09e10`, `92a0b19`, PR #2) | Resolved all 9 December 10 live Playwright P0–P2 items: Go `jump_to_phase`/`resume_workspace`/`invoke_narrative_strategy` + `AgentEngine` ad-hoc chat, `PlutoGrid` `formatConfidencePercent` and tab filtering, `A2UIField.placeholder` separation, wired workspace/artifacts/audit-bundle UI actions, responsive `768px` header and uniform Governance Radar KPI cards, disjoint `fe-dev`/`fe-staging`/`fe-prod` Cloud Deploy targets, Nginx per-location COOP/COEP headers (`crossOriginIsolated: true`), favicon/PWA icons (`.gcloudignore` un-ignore), inclusive Phase 7 `Primary Publication` wording, and `gemini-4-hydrogen` template alignment. Verified `42/42` live production checks passing. |
| **2026-12-10** | `fde1402` (`9f27282`..`93dbcd6`, PR #1) | Implemented A2UI 1.0 unification, 15-role Gemini 4 `ModelRouter`, unified `google-genai` adapter, security hardening, Go `1.27.5` / Flutter `3.50.2` / Dart `3.14.2` upgrades, Cloud Run `agent-identity` annotations, and `skaffold-v3.yaml` `python3` lookup; recorded ADR-20261210-13. |
