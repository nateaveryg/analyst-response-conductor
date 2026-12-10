# Architectural decision record: A2UI 1.0 unification, Gemini 4 model router, security hardening, and toolchain modernization

> **ADR ID:** ADR-20261210-13  
> **Status:** Accepted  
> **Date:** 2026-12-10  
> **Deciders:** Outbound Product Management Lead, Principal Solutions Architect, and Platform Engineering  
> **Scope:** Python FastAPI orchestrator, Go Cloud Run BFF, Flutter WebAssembly frontend, Vertex AI Gemini 4 routing, A2UI 1.0 / A2A wire contracts, and Dev2Prod CI/CD  
> **Related:** [ADR-20260829-01](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/ADR-20260829-01-hybrid-go-python-architecture.md), [ADR-20260903-08](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/ADR-20260903-08-production-canary-agent-evaluation.md), [ADR-20260908-10](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/ADR-20260908-10-cloud-run-functional-type-agent-and-identity.md), [ADR-20260908-11](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/ADR-20260908-11-cloud-workstations-sovereign-git-delivery-and-developer-connect.md)

---

## 1. Context and problem statement

Following the `r7` (`gemini-3.8-flash`) release, a full architectural and sub-agent review exposed four structural limitations across Conductor v2 and v3:

1. **Single-model mismatch across heterogeneous sub-agents:** Running every sub-agent on one uniform Flash model under-served high-judgment Phase 1, Phase 2, Phase 5, and Phase 6 reasoning (criteria cutoff extraction, competitive strategy, demo storyboarding, and VP/GM legal red-teaming), while over-spending on closed-set routing and tab classification.
2. **Protocol drift between v2 and v3:** Conductor v2 (FastAPI + HTML portal) and Conductor v3 (Go BFF + Flutter WASM) maintained diverging v0.9 A2UI structures without a shared A2UI 1.0 catalog, action envelope, or cross-runtime A2A JSON-RPC contract.
3. **End-of-life and aging toolchains:** `Dockerfile.frontend` depended on the retired `ghcr.io/cirruslabs/flutter` base image (EOL May 1, 2026) and legacy Flutter `3.24` / `flutter_markdown`, while Go services lagged behind `Go 1.27.5`.
4. **Fail-open security and deployment gaps:** Security review identified unverified IAP identity headers, silent production mock fallback risks, short-prefix attestation hashes, unbounded upstream proxy reads in Go, and missing Cloud Run `agent-identity` annotations on frontend manifests.

---

## 2. Decision

We unify Conductor v2 and v3 across four architectural pillars:

### Pillar 1: Centralized 15-role Gemini 4 model router and unified `google-genai` adapter
* **Centralized router (`app/core/model_router.py`, mirrored in `backend/internal/services/a2ui_v1.go`):** Maps all 15 sub-agent roles to explicit model tiers, thinking levels, and confidence-triggered escalations, inspectable at `GET /api/v1/model-router`.
* **Dual lifecycle policies (`MODEL_LIFECYCLE_POLICY`):**
  - `standard`: Uses `gemini-4-hydrogen` (workhorse with implicit caching and Deferred Tier), `gemini-4-neon` (frontier criteria, strategy, and demo reasoning plus `AGENTIC` video QA), `gemini-4-carbon` (peak Phase 6 governance red-teaming), `gemini-3.5-flash-lite` (fast classification and routing), `gemini-decision-1` (structured compliance sweeps), `gemini-embedding-2` (768-d Matryoshka RAG), and `deterministic` calendar math.
  - `long_ga_only`: Anchors frontier tasks on `gemini-4-argon` and high-volume tasks on `gemini-3.5-flash-lite` for 12-month Long-Term GA and 0-day Zero Data Retention (ZDR).
* **Unified SDK client (`app/core/genai_client.py`):** Standardizes inference on `google-genai` via `VertexGenAIProvider` (including live structured `evaluate_decisions()`), `MockGenAIProvider` for offline development, and deterministic 768-d semantic unit vectors (`compute_semantic_unit_vector`, mirrored in `backend/internal/rag/embedding.go`).

### Pillar 2: Official A2UI 1.0 and A2A JSON-RPC unification
* Both Python (`app/services/a2ui_v1.py`) and Go (`backend/internal/services/a2ui_v1.go`) emit official **A2UI 1.0** envelopes (`version: "1.0"`, `createSurface`, `updateComponents`, `updateDataModel`, catalog `a2ui.org:standard_catalog_1_0_0`) alongside backward-compatible `a2ui_payloads`.
* Both runtimes expose `POST /api/v1/a2ui/v1/action`, `GET /api/v1/a2ui/v1/catalog`, and `GET /api/v1/model-router`.
* FastAPI exposes `POST /api/v1/a2a` (JSON-RPC 2.0 `agent/card` and `tasks/send`) so the Go BFF (`UNIFIED_BACKEND_URL`) and peer agents can delegate tasks across runtimes.

### Pillar 3: Fail-closed security and governance hardening
* **Cryptographic Cloud IAP verification:** `/api/v1/workspaces` and `/api/v1/a2a` validate signed Cloud IAP JWT assertions rather than trusting spoofable email headers.
* **Production guardrails:** Production mode (`ENVIRONMENT=prod|production`) disables silent `GENAI_MOCK_MODE` fallback and fails `/ready` (`HTTP 503`) if the default `SECURITY_SECRET_KEY` is still configured.
* **Full-payload attestation:** Phase 6 waiver signing computes full-payload **HMAC-SHA256** digests.
* **Go BFF proxy and Model Armor bounds:** Enforces a `10 MiB` `io.LimitReader` ceiling on upstream proxy responses, propagates upstream `4xx` denials instead of masking authorization failures, enforces Model Armor output error handling, and guards map reads with `safeMapString`.
* **Web renderer safety:** `app/static/index.html` adds `Row` recursion depth and cycle guards plus duplicate-surface DOM cleanup.

### Pillar 4: Modernized toolchains, Cloud Run agent identity, and sovereign PR delivery
* **Go `1.27.5`:** Upgraded `backend/go.mod`, `app/agent_engine_go/go.mod`, `Dockerfile.v3`, `backend/Dockerfile`, `infra/agent_engine/Dockerfile.adk-deployer`, `cloudbuild-v3.yaml`, `cloudbuild-agent-engine.yaml`, and workstation manifests.
* **Flutter `3.50.2` / Dart `3.14.2`:** Migrated `Dockerfile.frontend` onto `debian:bookworm-slim` downloading the SHA-256-verified official Flutter archive (`7a625ddf6a3370342e36e9a8b81092150f02455457ba81a17286e1ad0fd71462`), stripped `.map`/`.symbols` to keep the Nginx Alpine image under `20 MB` (`18.66 MB` measured), upgraded dependencies (`material_ui: ^1.13.0` with `MaterialUiCompatibilityBridge`, `flutter_markdown_plus: ^1.1.0`, `google_fonts: ^9.0.0`, `flutter_riverpod: ^3.5.0`, `pluto_grid: ^8.1.0`, `flutter_lints: ^6.0.0`), and anchored `/build/` in `.gcloudignore` to retain `frontend/build/web/version.json`.
* **Cloud Run `agent-identity` and Skaffold verification:** Updated `infra/cloudrun/service-frontend-{dev,staging,prod}.yaml` to declare `apphub.cloud.google.com/functional-type: agent` and `run.googleapis.com/{functional-type,identity-type,identity-certificate-enabled}`, and updated `skaffold-v3.yaml` to locate bundled `python3` dynamically inside `cloud-sdk:slim`.
* **Sovereign Git PRs:** Pull requests push through Developer Connect Account Connector `code-assist-github-m9j0w4sc` (`us-central1`) with short-lived OAuth tokens and zero stored credentials.

---

## 3. Verification and production rollout evidence

* **Offline suites:** `603` Pytest tests pass (`0` failures, including `13/13` adversarial UI security tests), `5/5` Go `1.27.5` packages + `go vet` pass, and `flutter analyze` (`0` issues) + `flutter test` (`6/6`) pass.
* **Cloud Build and Cloud Deploy (`riccardo-blog-test-v1`, `us-central1`):**
  - Backend build `42c61505-c5ce-4715-a14e-e87133f47451` (`2m 56s`, SPDX 2.3 SBOM) promoted via `release-v3-0c2d45a-r2` to `100% SUCCEEDED` at `https://conductor-v3-prod-4izasuhqpq-uc.a.run.app`.
  - Frontend build `52d6c8e6-34d0-419b-af2c-087f21a03516` (`5m 19s`, **`18.66 MB`** < `20 MB`) promoted via `release-fe-0c2d45a` to `100% SUCCEEDED` at `https://conductor-v3-frontend-prod-4izasuhqpq-uc.a.run.app`.
* **Live production Playwright audit:** Verified `124 ms` TTFB, `352 ms` load, `2.46 s` Flutter WASM boot, `0` page errors, `0` failed API calls, `21/22` API checks passing, and live Model Armor DLP/SQLi enforcement.

---

## 4. Consequences and follow-up work

### Positive consequences
* Higher decision quality on high-stakes criteria, strategy, demo, and governance phases without increasing cost on bulk classification.
* One-flag toggle (`MODEL_LIFECYCLE_POLICY=long_ga_only`) for regulated deployments requiring 12-month Long-Term GA and 0-day ZDR.
* Eliminated EOL build container risk and established reproducible, SHA-256-verified builds across Go `1.27.5` and Flutter `3.50.2`.

### Known follow-up items (identified in live Playwright audit)
1. **P0 – Go BFF phase routing:** Handle `jump_to_phase` and `invoke_narrative_strategy` explicitly in `backend/internal/api/a2ui_handler.go`.
2. **P0 – Flutter `PlutoGrid` formatting and filtering:** Fix double-percent formatting (`9,840.0%` vs. `98.4%`) and connect worksheet tab chips to grid row filters.
3. **P1 – Disjoint Cloud Deploy target names:** Rename shared `dev`/`staging`/`prod` targets across `clouddeploy-v3.yaml` and `clouddeploy-frontend.yaml` so concurrent pipeline applies never overwrite `deployParameters`.
4. **P1/P2 – Frontend UX and headers:** Wire toolbar actions (`+`, Export, Saved Artifacts), replace placeholder `initialValue` fields with `hintText`, refine `768px` tablet header layout, serve `/favicon.ico`, and enable COOP/COEP headers for multi-threaded Skwasm.

---

## Appendix: Change log

| Date | Commit | Summary of changes |
| :--- | :--- | :--- |
| **2026-12-10** | `9f27282` | Initial implementation of A2UI 1.0 unification, 15-role Gemini 4 `ModelRouter`, unified `google-genai` adapter, security hardening, and Go `1.27.5` / Flutter `3.50.2` / Dart `3.14.2` upgrades. |
| **2026-12-10** | `3dab887`, `46ab4f0`, `0c2d45a` | Added `.gcloudignore` `/build/` anchoring, Cloud Run `agent-identity` annotations on frontend manifests, and dynamic `python3` discovery in `skaffold-v3.yaml`; validated full production rollouts and recorded ADR-20261210-13. |
