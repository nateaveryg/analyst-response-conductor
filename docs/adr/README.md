# Conductor v3 Architectural Decision Records (ADRs)

This directory maintains the formal Architectural Decision Records (ADRs) governing Conductor v3's architecture, delivery pipelines, and governance standards.

---

## Index of decisions

| ADR ID | Date | Title | Status | Scope |
| :--- | :---: | :--- | :---: | :--- |
| [**ADR-20260829-01**](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/ADR-20260829-01-hybrid-go-python-architecture.md) | 2026-08-29 | **Retention of Hybrid Go and Python Architecture** | Accepted | Go Backend on Cloud Run vs. Python Reasoning Engine on Vertex AI; Tier-by-tier change examples. |
| [**ADR-20260829-02**](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/ADR-20260829-02-cloud-deploy-verification-and-automations.md) | 2026-08-29 | **Cloud Deploy Verification and Automated Stage Promotion** | Accepted | Verification prober hooks, automated stage progression from Dev to Staging, and manual canary gates for Production. |
| [**ADR-20260829-03**](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/ADR-20260829-03-in-pipeline-sbom-generation.md) | 2026-08-29 | **In-Pipeline Software Bill of Materials (SBOM) Generation** | Accepted | Syft SPDX 2.3 JSON generation, Google Artifact Analysis occurrence registration, and Cloud Storage archival. |
| [**ADR-20260831-04**](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/ADR-20260831-04-application-gateway-vs-agent-platform-gateway.md) | 2026-08-31 | **Differentiation between Application Gateway and Agent Platform Gateway** | Accepted | Layer 7 Application Backend on Cloud Run vs. Google Cloud Managed L4/L7 Agent Platform Gateway (AGW). |
| [**ADR-20260901-02**](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/ADR-20260901-02-adk-go-agent-engine-migration.md) | 2026-09-01 | **Migration to Go ADK on Vertex AI Agent Engine** | Accepted | Go ADK v2 migration, elimination of Python serialization, and Cloud Deploy custom target integration. |
| [**ADR-20260902-05**](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/ADR-20260902-05-cloud-deploy-private-pools-and-single-artifact-promotion.md) | 2026-09-02 | **Cloud Deploy Private Worker Pools & Single-Artifact Promotion** | Accepted | Single immutable container build across Dev/Staging/Prod, dedicated private worker pools, and manifest parameterization. |
| [**ADR-20260902-06**](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/ADR-20260902-06-vertex-agent-engine-lifecycle-and-in-place-updates.md) | 2026-09-02 | **Vertex AI Agent Engine Lifecycle & In-Place Updates** | Accepted | Strict 1:1 tier mapping, removal of orphaned instances, and mandatory in-place updates via Skaffold. |
| [**ADR-20260902-07**](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/ADR-20260902-07-three-tier-environment-strategy-and-canary-evaluation.md) | 2026-09-02 | **Retention of Dev Tier & Production Canary Evaluation** | Accepted | Dedicated Dev pairing for Flutter Web frontend, Staging operational gate, and live semantic evaluation in Production Canaries. |
| [**ADR-20260903-08**](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/ADR-20260903-08-production-canary-agent-evaluation.md) | 2026-09-03 | **Production Canary Agent Evaluation** | Accepted | Embed evaluation in canary verify phases, custom deterministic scorers, Vertex AI Experiments tracking, and automated rollback gates. |
| [**ADR-20260903-09**](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/ADR-20260903-09-binary-authorization-cloud-run-provenance.md) | 2026-09-03 | **Binary Authorization for Cloud Run Build Provenance** | Accepted | Built-by-cloud-build platform and project policies, SLSA Level 3 provenance verification, breakglass procedures, and admission gating. |
| [**ADR-20260908-10**](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/ADR-20260908-10-cloud-run-functional-type-agent-and-identity.md) | 2026-09-08 | **Cloud Run Functional Type Declaration & Agent Identity** | Accepted | Top-level agent classification on Cloud Run, automated central Agent Registry discovery, and system-managed SPIFFE identities. |
| [**ADR-20260908-11**](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/ADR-20260908-11-cloud-workstations-sovereign-git-delivery-and-developer-connect.md) | 2026-09-08 | **Cloud Workstations Sovereign Git Delivery & Developer Connect Pattern** | Accepted | Local workstation staging, elimination of personal Git credentials, Developer Connect mediation, and selective Cloud NAT exception governance. |
| [**ADR-20260909-12**](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/ADR-20260909-12-deterministic-presenter-inception-and-fail-safe-demonstration-architecture.md) | 2026-09-09 | **Deterministic Presenter Inception & Fail-Safe Demonstration Architecture** | Accepted | 3-surface executive narrative, three-tier inception model, CDP browser automation, live GCP pipeline coordination, and presenter guided rehearsal. |
| [**ADR-20261210-13**](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/ADR-20261210-13-a2ui-v1-gemini4-model-router-and-toolchain-modernization.md) | 2026-12-10 (updated 2026-12-18) | **A2UI 1.0 Unification, Gemini 4 Model Router, Security Hardening, and Toolchain Modernization** | Accepted | Centralized 15-role Gemini 4 `ModelRouter` (`standard` vs. `long_ga_only`), unified A2UI 1.0 and A2A JSON-RPC contracts, Go `1.27.5` and SHA-256 Flutter `3.50.2` / Dart `3.14.2` upgrades, Nginx `1.30` Alpine `0`-CVE frontend, disjoint `fe-*` Cloud Deploy targets, symmetrical `conductor-v3-backend-*` Zero-Trust OIDC cutover, and `43/43` post-retirement live production verification. |
| [**ADR-20261230-14**](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/ADR-20261230-14-cloud-run-iap-go-rbac-cve-remediation-and-v2-retirement.md) | 2026-12-30 | **Built-in Cloud Run IAP, Go BFF Auth and RBAC Hardening, CVE Remediation, and Legacy `conductor-v2` Retirement** | Accepted | Go backend `golang.org/x/crypto` (`v0.54.0`) and `golang.org/x/net` (`v0.57.0`) `0`-CVE remediation, built-in Cloud Run IAP with External Custom OAuth (`domain:google.com`), cryptographic ES256/RS256 IAP JWT verification, strict 6-origin CORS allowlist, Go `CanEdit` RBAC (`"*@google.com"` default workspace edit rights), `adk-deployer:latest` Go `1.27.5` rebuild, and live `conductor-v2` retirement. |

---

## Architectural visual references

* [**ADR-01 Hybrid Architecture Diagram**](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr_20260829_01_arch.jpg)
* [**ADR-04 Core Distinction Gateway Diagram**](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/core_distinction_arch.jpg)

---

## Appendix: Change log

| Date | ADR / commit | Summary of changes |
| :--- | :--- | :--- |
| **2026-12-30** | `ADR-20261230-14` (`release-v3-e410fa18`, `release-ae-5d9b86ad`, PR #4 + PR #5) | Added ADR-14 documenting `0`-CVE Go backend remediation (`golang.org/x/crypto v0.54.0`, `golang.org/x/net v0.57.0`), built-in Cloud Run IAP with External Custom OAuth (`domain:google.com`), Go ES256/RS256 IAP JWT verification, strict 6-origin CORS and `CanEdit` RBAC (`"*@google.com"` default workspace edit rights in `acd4e8c`, `myan71lb`), `adk-deployer:latest` Go `1.27.5` rebuild, and live `conductor-v2` retirement. |
| **2026-12-18** | `ADR-20261210-13` (`7dc2fb2`, `release-fe-2b7021d7`) | Updated ADR-13 with `nginx:1.30-alpine-slim` frontend upgrade (`18.36 MB`, `openssl 3.5.10-r0`, `0` CVEs in Artifact Analysis). |
| **2026-12-11** | `ADR-20261210-13` (`refactor/backend-service-names`) | Updated ADR-13 with symmetrical `conductor-v3-backend-{dev,staging,prod}` rename, Zero-Trust IAM OIDC proxy (`X-Serverless-Authorization`), `iamcredentials:generateIdToken` verifier, retirement of `conductor-v3-{dev,staging,prod}`, and `43/43` post-retirement live checks. |
| **2026-12-11** | `ADR-20261210-13` (`5c8608a`, PR #2) | Updated ADR-13 with December 11 production remediation (disjoint `fe-dev`/`fe-staging`/`fe-prod` Cloud Deploy targets, Go phase/strategy routing, `PlutoGrid` precision and tab filtering, Nginx COOP/COEP Skwasm headers, PWA icons, and `42/42` live production checks). |
| **2026-12-10** | `ADR-20261210-13` (`fde1402`, PR #1) | Added ADR-13 documenting unified A2UI 1.0 + A2A contracts, the 15-role Gemini 4 `ModelRouter`, fail-closed security hardening, Go `1.27.5` / Flutter `3.50.2` / Dart `3.14.2` upgrades, and live production rollout verification. |
| **2026-09-09** | `ADR-20260909-12` (`ab23444`) | Added deterministic presenter inception and fail-safe demonstration architecture. |
| **2026-09-08** | `ADR-20260908-10`, `ADR-20260908-11` (`a4dbd46`) | Added Cloud Run agent functional type, SPIFFE identity, and Cloud Workstations Developer Connect Git delivery records. |
| **2026-08-29 – 2026-09-03** | `ADR-20260829-01`..`ADR-20260903-09` | Established Conductor v3 hybrid Go/Python topology, Cloud Deploy verification, Syft SBOMs, Go ADK Agent Engine migration, canary agent evaluation, and Binary Authorization provenance. |
