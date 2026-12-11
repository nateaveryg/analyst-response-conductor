# Enterprise architecture and operational blueprint: Analyst Response Agent (Conductor v2 and v3)

**Author:** Senior Outbound Product Manager (L6/L7), Google Cloud  
**Target audience:** Google Cloud Product Managers (L6+), OPM leads, Principal Technical Solution Architects (TSAs), AR practice directors, and engineering leads  
**Target system:** Analyst Response Agent (`rficonductorv2` / unified Conductor v2 and v3 platform)  
**Last updated:** 2026-12-10  
**Classification:** Google Cloud internal architectural reference  

---

## Executive summary

Preparing responses for top-tier industry analyst evaluations (**Gartner Magic Quadrants**, **Forrester Waves**, and **IDC MarketScapes**) is a high-leverage motion for Google Cloud. A single evaluation directly shapes enterprise procurement decisions, multi-billion-dollar pipeline, and market credibility.

Historically, analyst response preparation was a manual, 6-to-8-week cross-functional scramble:
* **Criteria parsing friction:** 40+ page methodology documents hide complex inclusion thresholds, revenue floors, and strict **General Availability (GA) cutoff dates**.
* **Siloed multi-tab questionnaires:** Spreadsheets with 15 to 30 tabs and 100+ technical questions get split across dozens of SMEs, causing inconsistent messaging and outdated claims.
* **False deficit exclusions:** Failing to aggregate cross-portfolio capabilities under umbrella GA platforms causes premature disqualification or lower capability scores.
* **Demo storyboard gaps:** Video demonstrations often miss weighted criteria or implicit analyst expectations ("what is not on the page"), exceed strict time limits, or lack timecoded table-of-contents proofs.
* **Late governance surprises:** Pricing rate sheets, open-source license checks, and Sovereign Cloud residency rules often surface during final approvals and stall submissions.

The **Analyst Response Agent (Conductor v2 and v3)** turns that scramble into a deterministic, multi-agent operational platform. It guides teams through a standardized **7-phase operational lifecycle** built on a **centralized Gemini 4 Model Router**, **A2UI 1.0 declarative surfaces**, **A2A JSON-RPC delegation**, **PostgreSQL 16 + `pgvector` RAG grounding**, and **multi-tenant workspace isolation**.

> **What is new (December 10, 2026):** Conductor v2 (Python FastAPI + Web Portal) and Conductor v3 (Flutter `3.50.2` WASM + Go `1.27.5` Cloud Run BFF + Go ADK Agent Engine) now share a unified **A2UI 1.0** wire contract, a 15-role **Gemini 4 Model Router** (`standard` and `long_ga_only` policies), a unified `google-genai` SDK adapter, strict cryptographic Cloud IAP and HMAC-SHA256 attestation hardening, and upgraded **Go `1.27.5`**, **Flutter `3.50.2`**, and **Dart `3.14.2`** toolchains verified in live production.
>
> **Why it matters:** Every sub-agent now runs on the right model tier for its reasoning stakes instead of a single uniform Flash model. Both web and Flutter clients render identical A2UI 1.0 surfaces, security boundaries fail closed in production, and decoupled CI/CD pipelines build under `20 MB` with zero EOL base images.

---

## 1. High-level system architecture

Conductor runs as a decoupled, multi-runtime platform on **Google Cloud Run** and **Vertex AI Agent Engine**, backed by **Cloud SQL for PostgreSQL 16 with `pgvector`** and integrated directly with **Vertex AI** through the unified `google-genai` SDK.

```mermaid
flowchart TD
    subgraph ClientLayer["1. Enterprise client layer (A2UI 1.0)"]
        Browser["Enterprise browser (Chrome / BeyondCorp)"]
        FlutterUI["Flutter 3.50.2 / Dart 3.14.2 WASM UI<br>(Nginx 1.27 Alpine, 18.66 MB)"]
        WebPortal["A2UI 1.0 dynamic web portal<br>(app/static/index.html)"]
        WorkspaceControls["Workspace selector, 7-phase bar,<br>and saved artifacts drawer"]
    end

    subgraph APILayer["2. API gateway and orchestration layer"]
        GoBFF["Go 1.27.5 Cloud Run BFF (v3.3.2)<br>conductor-v3-prod"]
        FastAPIApp["Python FastAPI orchestrator (v2.4.0)<br>app.main:app"]
        CoreRoutes["Unified endpoints:<br>• /api/v1/a2ui/chat & /api/v1/a2ui/v1/action<br>• /api/v1/a2ui/v1/catalog & /api/v1/model-router<br>• /api/v1/a2a (JSON-RPC 2.0)<br>• /api/v1/workspaces, /artifacts, /export, /governance"]
    end

    subgraph AgenticCore["3. Centralized Gemini 4 model router and multi-agent core"]
        ModelRouterNode["ModelRouter (15 roles)<br>standard vs. long_ga_only (12-mo GA / 0-day ZDR)"]
        GenAIAdapter["Unified google-genai adapter<br>(VertexGenAIProvider / MockGenAIProvider)"]
        Phase1["Phase 1: Intake & Go/No-Go<br>(Hydrogen + Neon)"]
        Phase2["Phase 2: Strategy & SME Routing<br>(Neon + Flash-Lite)"]
        Phase3["Phase 3: Workback & Kickoff<br>(Deterministic + Hydrogen)"]
        Phase4["Phase 4: Multi-Tab RAG & Audit<br>(Embedding-2 + Hydrogen + Decision-1 -> Neon)"]
        Phase5["Phase 5: Demo Script & Sandboxes<br>(Neon + Agentic Video QA)"]
        Phase6["Phase 6: VP/GM Governance & Waiver<br>(Carbon / Argon + HMAC-SHA256)"]
        Phase7["Phase 7: Final Publication & Archive<br>(Hydrogen Orchestrator)"]
        AgentEngine["Vertex AI Agent Engine (Go ADK v2)<br>via Agent Platform Gateway"]
    end

    subgraph DataStorage["4. Persistent data and grounding storage"]
        PostgresDB[("Cloud SQL for PostgreSQL 16")]
        RelationalTables["Relational tables:<br>• products & report_evaluations<br>• rfi_questions<br>• workspaces & saved_artifacts"]
        VectorStore["pgvector HNSW index (768-d):<br>• gemini-embedding-2 semantic unit vectors<br>• rag_document_chunks"]
    end

    subgraph InfraPipeline["5. Dev2Prod CI/CD and governance"]
        CloudBuild["Cloud Build CI (Go 1.27.5, Flutter 3.50.2,<br>Pytest + Playwright, Syft SPDX 2.3 SBOM)"]
        CloudDeploy["Cloud Deploy CD<br>(dev -> staging -> prod canary 25/50/100)"]
        DevConnect["Developer Connect Git Proxy<br>and Binary Authorization (SLSA L3)"]
    end

    Browser --> FlutterUI
    Browser --> WebPortal
    FlutterUI --> GoBFF
    WebPortal --> FastAPIApp
    FlutterUI --> WorkspaceControls
    WebPortal --> WorkspaceControls

    GoBFF --> CoreRoutes
    FastAPIApp --> CoreRoutes
    GoBFF -.->|A2A / unified proxy| FastAPIApp
    GoBFF --> AgentEngine

    CoreRoutes --> ModelRouterNode
    ModelRouterNode --> GenAIAdapter
    GenAIAdapter --> Phase1
    GenAIAdapter --> Phase2
    GenAIAdapter --> Phase3
    GenAIAdapter --> Phase4
    GenAIAdapter --> Phase5
    GenAIAdapter --> Phase6
    GenAIAdapter --> Phase7

    AgenticCore --> PostgresDB
    RelationalTables --> PostgresDB
    VectorStore --> PostgresDB

    DevConnect --> CloudBuild
    CloudBuild --> CloudDeploy
    CloudDeploy --> GoBFF
    CloudDeploy --> FlutterUI
```

### 1.1 Centralized Gemini 4 model router

Conductor replaces uniform single-model inference with a centralized router in [`app/core/model_router.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/app/core/model_router.py), mirrored for Go BFF telemetry in [`backend/internal/services/a2ui_v1.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/internal/services/a2ui_v1.go). Callers inspect the active routing table via `GET /api/v1/model-router?policy=standard|long_ga_only`.

Operators control lifecycle compliance globally via `MODEL_LIFECYCLE_POLICY` (`standard` or `long_ga_only`) and can override any individual sub-agent at runtime with `MODEL_OVERRIDE_<ROLE>`.

| Role (`AgentRole`) | Phase | `standard` model | `long_ga_only` model | Thinking level | Auto-escalation path |
| :--- | :---: | :--- | :--- | :---: | :--- |
| `rfi_document_parser` | 1 | `gemini-4-hydrogen` | `gemini-3.5-flash-lite` | `LOW` | None |
| `criteria_extraction` | 1 | `gemini-4-neon` | `gemini-4-argon` | `HIGH` | None |
| `portfolio_mapping` | 1 | `gemini-4-neon` | `gemini-4-argon` | `MEDIUM` | None |
| `governance_go_no_go` | 1 | `gemini-4-neon` | `gemini-4-argon` | `HIGH` | None |
| `sme_routing` | 2 | `gemini-3.5-flash-lite` | `gemini-3.5-flash-lite` | `MINIMAL` | `gemini-decision-1` (`gemini-3.5-flash-lite` in Long-GA) |
| `narrative_strategy` | 2 | `gemini-4-neon` | `gemini-4-argon` | `HIGH` | None |
| `charter_synthesis` | 3 | `gemini-4-hydrogen` | `gemini-3.5-flash-lite` | `MEDIUM` | None |
| `timeline_workback` | 3 | `deterministic` | `deterministic` | `None` | `gemini-3.5-flash-lite` (`MINIMAL`, blackout parsing) |
| `workbook_classifier` | 4 | `gemini-3.5-flash-lite` | `gemini-3.5-flash-lite` | `MINIMAL` | None |
| `vector_retrieval` | 4 | `gemini-embedding-2` | `gemini-embedding-2` | `None` | None |
| `grounded_synthesis` | 4 | `gemini-4-hydrogen` | `gemini-3.5-flash-lite` | `MEDIUM` | `gemini-4-neon` (`HIGH`) below `0.85` confidence (`gemini-4-argon` in Long-GA) |
| `compliance_audit` | 4 | `gemini-decision-1` | `gemini-3.5-flash-lite` | `None` | `gemini-4-neon` (`HIGH`) below `0.90` confidence (`gemini-4-argon` in Long-GA) |
| `demo_script_architect` | 5 | `gemini-4-neon` | `gemini-4-argon` | `HIGH` | None (`AGENTIC` video QA enabled) |
| `executive_review` | 6 | `gemini-4-carbon` | `gemini-4-argon` | `HIGH` | None |
| `orchestrator_chat` | 7 | `gemini-4-hydrogen` | `gemini-3.5-flash-lite` | `LOW` | None |

* **Standard policy:** Uses `gemini-4-hydrogen` for fast workhorse synthesis with implicit context caching and Deferred Tier eligibility, `gemini-4-neon` for high-judgment criteria and strategy analysis, `gemini-4-carbon` for peak Phase 6 red-team governance review, `gemini-3.5-flash-lite` for sub-second classification, `gemini-decision-1` for structured compliance sweeps, and `gemini-embedding-2` for 768-d multimodal RAG.
* **Long-GA regulated policy (`long_ga_only`):** Anchors frontier reasoning on `gemini-4-argon` and high-volume tasks on `gemini-3.5-flash-lite` to meet 12-month Long-Term GA and 0-day Zero Data Retention (ZDR) requirements.
* **Unified SDK adapter:** [`app/core/genai_client.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/app/core/genai_client.py) exposes `VertexGenAIProvider` (built on `google-genai` with live structured `evaluate_decisions()`) and a hermetic `MockGenAIProvider` for local testing.

### 1.2 Unified A2UI 1.0 and A2A protocol layer

Both the Python FastAPI runtime and the Go BFF compile declarative surfaces to the official **A2UI 1.0** wire format (`version: "1.0"`, catalog `a2ui.org:standard_catalog_1_0_0`):
* **Standardized message envelopes:** Responses emit `createSurface`, `updateComponents`, and `updateDataModel` frames alongside backward-compatible `a2ui_payloads` for smooth client upgrades.
* **Client action ingestion:** Both runtimes accept A2UI 1.0 `userAction` payloads on `POST /api/v1/a2ui/v1/action` and `POST /api/v1/a2ui/chat`, and advertise supported components on `GET /api/v1/a2ui/v1/catalog`.
* **Cross-runtime A2A delegation:** `POST /api/v1/a2a` implements JSON-RPC 2.0 (`agent/card` and `tasks/send`), enabling peer agents and the Go BFF (`UNIFIED_BACKEND_URL`) to delegate tasks and receive A2UI 1.0 surfaces with routing metadata.
* **Renderer safety guards:** Python and Go compilers sanitize URL schemes and normalize payloads (`safeMapString` nil-safety in Go). The web client enforces recursion depth and cycle guards on `Row` layouts and removes duplicate surface DOM nodes on re-render.

---

## 2. The 7-phase operational lifecycle

Conductor organizes every analyst evaluation into 7 sequential phases. Each phase renders an interactive **A2UI 1.0 surface**, displays active sub-agent model badges, tracks completion across the interactive 7-phase navigation bar (`#pill-p1` through `#pill-p7`), and supports one-click session resumption.

```mermaid
flowchart LR
    P1["Phase 1:<br>Intake & Criteria"] --> P2["Phase 2:<br>Strategy & Scoring"]
    P2 --> P3["Phase 3:<br>Workback & Kickoff"]
    P3 --> P4["Phase 4:<br>Multi-Tab RAG Ingestion"]
    P4 --> P5["Phase 5:<br>Demo Script & Sandboxes"]
    P5 --> P6["Phase 6:<br>Executive & Legal Waiver"]
    P6 --> P7["Phase 7:<br>Final Publication & Archive"]
```

### Phase 1: Criteria document intake and Go/No-Go evaluation
* **Lead sub-agents:** `RfiDocumentParser` (`gemini-4-hydrogen`), `CriteriaExtractionAgent`, `PortfolioMappingAgent`, and `GovernanceGoNoGoAgent` (`gemini-4-neon`).
* **Objective:** Parse analyst methodology documents (PDF, Text, or Markdown), extract inclusion thresholds (revenue minimums, customer references, and GA cutoff dates), and verify portfolio eligibility.
* **Key mechanism:** Matches criteria against `Product.current_ga_date` and `Product.total_revenue_usd`, evaluates strict cutoff alignment, and outputs `PROCEED_WITH_PARTICIPATION`, `DECLINE_PARTICIPATION`, or `CONDITIONAL_WAIVER_REQUIRED`.
* **Deliverable:** Declarative Intake Form and Initial Briefing Surface.

### Phase 2: Evaluation matrix and scoring deep-dive
* **Lead sub-agents:** `NarrativeStrategySubAgent` (`gemini-4-neon`) and `SmeRoutingEngine` (`gemini-3.5-flash-lite` with `gemini-decision-1` escalation).
* **Objective:** Map criteria across 13 core dimensions, surface strategic leadership pillars, and detect scoring gaps before drafting begins.
* **Key mechanism (Option 2 – Dynamic GA Capability Aggregation):** Evaluates capabilities across Google Cloud's qualifying GA umbrella to prevent false deficits and generates competitive positioning against AWS and Azure.
* **Deliverable:** Strategic Evaluation Matrix Surface, Narrative Strategy Preview Surface, and Deep-Dive Report export (`/api/v1/export/deep-dive-report`).

### Phase 3: Workback schedule and executive kickoff alignment
* **Lead services:** `TimelineEngine` (`deterministic` arithmetic with `gemini-3.5-flash-lite` blackout parsing) and `CharterSynthesisSubAgent` (`gemini-4-hydrogen`).
* **Objective:** Build backward-scheduled milestones from the analyst's submission deadline and draft VP/GM kickoff communications.
* **Key mechanism:** Applies standard offsets – RFI Draft Complete ($T-14$ days), Sandbox Deployment ($T-12$ days), Demo Rehearsal ($T-10$ days), Video Recording and TOC Verification ($T-8$ days), Legal and VP/GM Sign-Off ($T-3$ days), and Final Submission ($T-0$) – with automatic shifts when deficit waivers are needed.
* **Deliverable:** Interactive Timeline Surface and Markdown/CSV Workback Schedule export (`/api/v1/export/workback-schedule?format=md|csv`).

### Phase 4: Multi-tab questionnaire ingestion and Principal TSA grounding
* **Lead sub-agents:** `WorkbookClassifier` (`gemini-3.5-flash-lite`), `VectorRetrievalSubAgent` (`gemini-embedding-2`), `GroundedSynthesisSubAgent` (`gemini-4-hydrogen` -> `gemini-4-neon` escalation), and `ComplianceAuditSubAgent` (`gemini-decision-1` -> `gemini-4-neon` escalation).
* **Objective:** Ingest multi-tab analyst spreadsheets (Google Sheets or Excel) containing 100+ questions, draft RAG-grounded technical answers, and attach historical RFI citations.
* **Key mechanism:**
  - **Workbook traversal:** Scans all worksheet tabs while filtering out administrative sheets (`EXEC REVIEW`, `Instructions`, and `Data`).
  - **Hybrid RAG + confidence escalation:** Runs `pgvector` HNSW cosine lookup, drafts bulk answers on `gemini-4-hydrogen`, and automatically escalates drafts below `0.85` confidence to `gemini-4-neon`.
  - **Automated compliance sweep:** Screens every draft via `gemini-decision-1`, escalating flagged claims below `0.90` confidence to `gemini-4-neon`.
  - **Self-service recovery and refinement:** Traps malformed links or zero-question sheets with `generate_rfi_recovery_surface`, supports natural-language edits via `refine_draft_response`, and indexes approved responses back into `pgvector` at Phase 7.
* **Deliverable:** Multi-Tab Questionnaire Surface, Interactive Q&A Grid, and Markdown/CSV export (`/api/v1/export/rfi-responses`).

### Phase 5: Demo sandboxes and storyboard playbooks
* **Lead sub-agent:** `DemoScriptAgentService` (`gemini-4-neon` with `AGENTIC` video processing) and Terraform sandbox modules.
* **Objective:** Convert static RFI answers into cohesive live video demonstrations that satisfy explicit criteria and implicit analyst expectations.
* **Key mechanism:** Balances live GA bedrock (Cloud Run, GKE Autopilot, Artifact Registry SLSA L3, and SCC Enterprise) with roadmap previews, generates verbatim voice-over scripts and visual cues, and pairs them with 5 deployable Terraform sandboxes in [`infra/terraform/demo_sandboxes/`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/infra/terraform/demo_sandboxes/).
* **Deliverable:** Declarative Demo Sandbox Surface and Markdown Playbook export (`/api/v1/export/demo-playbook`).

### Phase 6: VP/GM executive governance and deficit waivers
* **Lead sub-agent:** `ExecutiveReviewAgentService` (`gemini-4-carbon` in `standard` mode or `gemini-4-argon` in `long_ga_only` mode).
* **Objective:** Run pre-submission compliance red-teaming and eliminate GA cutoff exclusions through signed deficit attestation waivers.
* **Key mechanism:**
  - **Multi-point audit:** Verifies commercial rate sheets, open-source licenses (MIT/Apache vs. GPL restrictions), video TOC timecodes, and Sovereign Cloud residency boundaries.
  - **Cryptographic attestation:** Generates full-payload **HMAC-SHA256** attestation digests for every signed waiver memo instead of hashing short identifier prefixes.
* **Deliverable:** Executive Governance Surface, Compliance Radar Scorecard, and Deficit Waiver Memo export (`/api/v1/export/executive-review-memo`).

### Phase 7: Final portal publication and recognition manifesto
* **Lead services:** `ConductorOrchestrator` (`gemini-4-hydrogen`), `A2UIGenerator`, and `ExportRouter`.
* **Objective:** Compile the tamper-proof final submission archive and recognize cross-functional contributors.
* **Key mechanism:** Packages all Phase 1 through 6 artifacts into one release bundle (`final-publication-bundle`), produces the **Contributor Recognition Manifesto**, and closes the RAG knowledge loop.
* **Deliverable:** Final Portal Publication Surface and Release Bundle export (`/api/v1/export/final-publication-bundle`).

---

## 3. Data model and grounding engine architecture

Conductor stores relational state and vector embeddings together in **Cloud SQL for PostgreSQL 16 with `pgvector`**, accessed asynchronously via **SQLAlchemy 2.0** (Python) and **`pgxpool`** (Go).

```mermaid
erDiagram
    WORKSPACES ||--o{ SAVED_ARTIFACTS : contains
    REPORT_EVALUATIONS ||--o{ RFI_QUESTIONS : contains
    RFI_QUESTIONS }o--|| RAG_DOCUMENT_CHUNKS : "grounded by"
    PRODUCTS ||--o{ REPORT_EVALUATIONS : "evaluated against"

    WORKSPACES {
        uuid id PK
        string name UK
        string report_type
        string owner_email
        text co_editors_json
        boolean is_default
        datetime created_at
    }

    SAVED_ARTIFACTS {
        uuid id PK
        uuid workspace_id FK
        string title
        string artifact_type
        text summary
        text content
        text metadata_json
        datetime created_at
    }

    REPORT_EVALUATIONS {
        uuid id PK
        string firm_name
        string report_type
        text market_definition
        datetime submission_deadline
        string status
    }

    RFI_QUESTIONS {
        uuid id PK
        uuid evaluation_id FK
        string section_identifier
        text question_text
        string assigned_sme_id
        text draft_response
        string worksheet_tab
        string source_rfi_title
        text source_question_text
        text source_answer_text
        float grounding_confidence_score
        string response_status
    }

    RAG_DOCUMENT_CHUNKS {
        uuid id PK
        string source_document_id
        int publication_year
        string product_tag
        string ga_status_at_time_of_writing
        string chunk_type
        string source_rfi_title
        text original_question_text
        text original_answer_text
        text chunk_text
        vector_768 embedding
    }

    PRODUCTS {
        uuid id PK
        string name UK
        date current_ga_date
        numeric total_revenue_usd
        numeric cagr_percentage
        int enterprise_customer_count
    }
```

### Hybrid vector search and provenance recall
* **Embedding model:** 768-dimensional Matryoshka vectors produced by **`gemini-embedding-2`** via `VertexGenAIProvider`, paired with deterministic semantic unit vectors (`compute_semantic_unit_vector` in [`app/core/genai_client.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/app/core/genai_client.py) and mirrored in [`backend/internal/rag/embedding.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/internal/rag/embedding.go)) for hermetic offline testing.
* **HNSW indexing:** `rag_document_chunks` uses an HNSW index (`m=16`, `ef_construction=64`, `vector_cosine_ops`) for sub-millisecond nearest-neighbor retrieval.
* **Explicit provenance attribution:** Every generated draft stores `source_rfi_title`, `source_question_text`, and `grounding_confidence_score`, ensuring verifiable citations instead of ungrounded text.

---

## 4. Multi-tenant enterprise workspace and security architecture

Multiple Google Cloud product teams run evaluations concurrently using **group-based workspace tenancy** backed by fail-closed authentication and governance guardrails.

```mermaid
flowchart TD
    subgraph EnterpriseIdentity["Enterprise user identity"]
        User["Authenticated Googler / OPM<br>(Cloud IAP cryptographic JWT)"]
    end

    subgraph WorkspaceTenancy["Workspace access control layer"]
        WS1["Workspace 1: Gartner MQ 2026 - CNAP<br>Owner: cloud-ar-leads@google.com<br>Co-editors: opm-team@google.com, tsa-leads@google.com"]
        WS2["Workspace 2: Forrester Wave Q3 2026 - Public Cloud<br>Owner: cloud-platforms-ar@google.com<br>Co-editors: serverless-pm@google.com"]
        WS3["Workspace 3: IDC MarketScape 2026 - AI Code Assistants<br>Owner: gemini-code-assist-ar@google.com<br>Co-editors: codeassist-opm@google.com"]
    end

    subgraph PolicyEngine["Tenancy enforcement policy"]
        OwnerCheck{"Is user an owner or co-editor?"}
        AllowEdit["Full read-write access<br>• Edit drafts and ingest sheets<br>• Save and restore artifacts"]
        ReadOnly["Enterprise read-only view<br>• View scorecards and demos<br>• Export reports; edits blocked (HTTP 403)"]
    end

    User --> WS1
    User --> WS2
    User --> WS3

    WS1 --> OwnerCheck
    OwnerCheck -->|Yes| AllowEdit
    OwnerCheck -->|No| ReadOnly
```

### Tenancy and security hardening principles
1. **Zero personal identity lock-in:** Workspaces belong to organizational Google Groups (such as `cloud-ar-leads@google.com`), preserving continuity across role changes.
2. **Cryptographic Cloud IAP verification:** `/api/v1/workspaces` and `/api/v1/a2a` validate signed Cloud IAP JWT tokens (`x-goog-iap-jwt-assertion`) instead of trusting raw client email headers in production.
3. **Read-only workspace RBAC (`can_edit`):** Peer workspaces enforce read-only access for `READ_ONLY_EXECUTIVE` roles, returning HTTP `403` on unauthorized mutations.
4. **Fail-closed production guardrails:** Production environments (`ENVIRONMENT=prod|production`) reject the default `SECURITY_SECRET_KEY` on `/ready` (`HTTP 503`) and disable silent fallback to `GENAI_MOCK_MODE`.
5. **Go BFF proxy and Model Armor protections:** Upstream proxy reads enforce a `10 MiB` `io.LimitReader` ceiling, propagate upstream `4xx` authorization denials instead of masking them as fallback content, and fail closed when Model Armor flags DLP or SQL injection patterns.
6. **Session restoration engine:** `SavedArtifact` snapshots capture `current_phase`, `last_completed_step`, `last_action_id`, and `formContextStore` values so OPMs can pause and resume sessions across days.

---

## 5. Deployment, security, and Dev2Prod pipeline

Conductor v3 splits CI/CD into decoupled pipelines for the Go BFF, Flutter WebAssembly frontend, and Vertex AI Agent Engine runtime. Full manifests and live release evidence appear in [`DEV2PROD_PIPELINE_REFERENCE.md`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/DEV2PROD_PIPELINE_REFERENCE.md).

```mermaid
flowchart LR
    subgraph SCM["Sovereign Git delivery"]
        DevConnect["Developer Connect Git Proxy<br>(Account Connector PRs, 0 PATs)"]
    end

    subgraph CI["Google Cloud Build (SLSA L3 + SPDX 2.3 SBOM)"]
        BackendCI["cloudbuild-v3.yaml<br>• Go 1.27.5 tests<br>• Distroless image<br>• Syft SPDX 2.3 SBOM"]
        FrontendCI["cloudbuild-frontend.yaml<br>• SHA-256 Flutter 3.50.2 / Dart 3.14.2<br>• flutter analyze & test<br>• Nginx 1.27 (< 20 MB gate)"]
        AgentCI["cloudbuild-agent-engine.yaml<br>• Go 1.27.5 ADK v2<br>• Agent Gateway sync"]
    end

    subgraph CD["Google Cloud Deploy (dev -> staging -> prod)"]
        Dev["dev<br>(Auto rollout + verify)"]
        Staging["staging<br>(Auto promote + verify)"]
        Prod["prod<br>(Manual gate + 25/50/100 canary)"]
    end

    DevConnect --> BackendCI
    DevConnect --> FrontendCI
    DevConnect --> AgentCI
    BackendCI --> Dev
    FrontendCI --> Dev
    AgentCI --> Dev
    Dev --> Staging --> Prod
```

* **Go `1.27.5` Cloud Run BFF (`conductor-v3-prod`):** Runs a minimal `gcr.io/distroless/static-debian12:nonroot` binary on Cloud Run (`us-central1`) with Cloud SQL Unix sockets, Secret Manager bindings, and SPIFFE workload identity.
* **Flutter `3.50.2` / Dart `3.14.2` WebAssembly frontend (`conductor-v3-frontend-prod`):** Built from the official SHA-256-verified Flutter archive on `debian:bookworm-slim` (replacing EOL `ghcr.io/cirruslabs/flutter`) and served on `nginx:1.27-alpine-slim` at **`18.66 MB`** compressed (under the strict `20 MB` ceiling).
* **Agent identity governance:** Both backend and frontend Cloud Run manifests declare `run.googleapis.com/functional-type: agent`, `run.googleapis.com/identity-type: agent-identity`, and `run.googleapis.com/identity-certificate-enabled: true` alongside Binary Authorization (`SLSA Level 3`).
* **Automated verification suites:** Offline verification passes `603` Pytest tests (including `13/13` adversarial UI security tests), `5/5` Go `1.27.5` packages (`go test -mod=vendor` + `go vet`), and `6/6` Flutter `3.50.2` tests (`flutter analyze` with `0` issues), supplemented by live production Playwright audits.

---

## 6. Peer onboarding and operational playbook

When your product team receives an invitation to an analyst evaluation (Gartner MQ, Forrester Wave, or IDC MarketScape), follow this operational sequence:

```mermaid
sequenceDiagram
    autonumber
    actor OPM as Lead OPM / AR Lead
    participant App as Conductor Portal (A2UI 1.0)
    participant Router as Gemini 4 ModelRouter
    participant DB as Cloud SQL / pgvector

    OPM->>App: 1. Create workspace ("2026 Gartner MQ - Cloud AI")
    App->>DB: Initialize isolated tenant context
    OPM->>App: 2. Paste welcome packet or criteria document
    App->>Router: Phase 1: Criteria extraction & Go/No-Go (Hydrogen + Neon)
    Router-->>App: Render Go/No-Go decision & evaluation matrix
    OPM->>App: 3. Set submission deadline (T-45 days)
    App->>Router: Phase 3: Workback schedule & kickoff charter (Deterministic + Hydrogen)
    Router-->>App: Render timeline surface & leadership email
    OPM->>App: 4. Paste multi-tab RFI Google Sheets URL
    App->>Router: Phase 4: Ingest tabs, pgvector RAG, & audit (Embedding-2 + Hydrogen + Decision-1)
    Router-->>App: Populate grounded drafts with citations & confidence scores
    OPM->>App: 5. Refine technical drafts via chat
    OPM->>App: 6. Invoke Demo Architect (Phase 5, Neon)
    Router-->>App: Generate scripted actions & voice-over playbook
    OPM->>App: 7. Invoke VP/GM Executive Review (Phase 6, Carbon / Argon)
    Router-->>App: Run legal audit & sign HMAC-SHA256 deficit waiver
    OPM->>App: 8. Download Final Publication Bundle (/api/v1/export/final-publication-bundle)
```

### Operational guide

#### Step 1: Initialize workspace and access
1. Open the production Conductor v3 portal at `https://conductor-v3-frontend-prod-4izasuhqpq-uc.a.run.app` (backed by `https://conductor-v3-prod-4izasuhqpq-uc.a.run.app`), or run the local A2UI 1.0 web portal (`/`).
2. Select the workspace dropdown in the header and choose **New Workspace**.
3. Enter your evaluation title (for example, `Gartner MQ 2026 - Database Platforms`), assign your AR Google Group alias, and create the workspace.

#### Step 2: Ingest criteria and verify Go/No-Go clearance (Phases 1 and 2)
1. Paste the analyst methodology text or upload the criteria document in the **Document Intake** card.
2. Review the automated **Go/No-Go Recommendation** and the **13-Dimension Strategic Evaluation Matrix**.
3. Confirm that multi-SKU capabilities aggregate cleanly under your qualifying GA portfolio.

#### Step 3: Align leadership and lock the workback schedule (Phase 3)
1. Enter the analyst submission deadline.
2. Review the generated milestones and export **Markdown** or **CSV** for program TPMs.
3. Share the drafted **VP/GM Kickoff Email** with engineering and product directors.

#### Step 4: Ingest the multi-tab questionnaire and review RAG citations (Phase 4)
1. Paste your Google Sheets or Excel URL into the **Phase 4 Questionnaire** card and start multi-tab processing.
2. Inspect each populated answer along with its historical RFI citation, confidence score, and compliance badge.
3. Refine specific drafts conversationally in the chat box:
   > *"In Tab 3, Question 4.2 regarding BigQuery fine-grained access control, emphasize our recent integration with Dataplex attribute-based access tags."*

#### Step 5: Generate demo storyboards and deploy sandboxes (Phase 5)
1. Invoke the **Sr. OPM Demo Architect**.
2. Review the GA bedrock versus future roadmap narrative, verbatim voice-over dialogue, and visual cues.
3. Deploy the matching Terraform templates from [`infra/terraform/demo_sandboxes/`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/infra/terraform/demo_sandboxes/).

#### Step 6: Run executive governance and attest roadmaps (Phase 6)
1. Invoke the **VP/GM Governance Agent**.
2. Inspect the pricing, license, video TOC, and data residency checks.
3. If pre-GA features appear in the submission, download and sign the **Deficit Attestation Waiver Memo** (`/api/v1/export/executive-review-memo`).

#### Step 7: Publish and archive (Phase 7)
1. Download the **Final Publication Bundle** (`/api/v1/export/final-publication-bundle`).
2. Submit the verified responses and timecoded demonstration videos to the analyst firm.
3. Approved answers index back into `pgvector` to accelerate the next evaluation cycle.

---

## 7. Key file and architecture reference directory

| Component | Path / location | Purpose |
| :--- | :--- | :--- |
| **Gemini 4 Model Router** | [`app/core/model_router.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/app/core/model_router.py) | 15-role model routing (`standard` and `long_ga_only`), thinking tiers, and escalation rules |
| **Unified `google-genai` Adapter** | [`app/core/genai_client.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/app/core/genai_client.py) | `VertexGenAIProvider`, live `evaluate_decisions()`, `MockGenAIProvider`, and 768-d semantic unit vectors |
| **A2UI 1.0 Python Compiler** | [`app/services/a2ui_v1.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/app/services/a2ui_v1.py) | A2UI 1.0 wire serializer, validator, sanitizer, and catalog registry |
| **A2UI 1.0 & Router (Go BFF)** | [`backend/internal/services/a2ui_v1.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/internal/services/a2ui_v1.go) | Go mirror of A2UI 1.0 compiler (`safeMapString` nil-safety), catalog, and Gemini 4 router |
| **Go BFF Chat & Proxy Handler** | [`backend/internal/api/a2ui_handler.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/internal/api/a2ui_handler.go) | A2UI 1.0 action routing, `10 MiB` upstream reader limit, `4xx` propagation, and Model Armor checks |
| **Go Semantic Embedding Mirror** | [`backend/internal/rag/embedding.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/internal/rag/embedding.go) | Deterministic 768-d semantic unit vector mirror matching Python RAG |
| **Flutter `3.50.2` WASM Frontend** | [`frontend/lib/`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/frontend/lib/) | Cross-platform A2UI 1.0 client (`material_ui` bridge, `flutter_markdown_plus`, Riverpod 3.5, PlutoGrid 8.1) |
| **A2UI 1.0 Web Portal** | [`app/static/index.html`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/app/static/index.html) | Single-page portal with interactive 7-phase bar, cycle-guarded `Row` renderer, and session resumption |
| **A2UI Surface Engine** | [`app/services/a2ui_generator.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/app/services/a2ui_generator.py) | Declarative generator for Phase 1 through 7 surfaces |
| **Conversational & A2A Routers** | [`app/api/v1/a2ui_chat.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/app/api/v1/a2ui_chat.py), [`app/main.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/app/main.py) | Natural-language intent routing, `/api/v1/a2a` JSON-RPC 2.0, `/api/v1/model-router`, and `/ready` guardrails |
| **RFI Architect Agent** | [`app/services/rfi_architect_agent.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/app/services/rfi_architect_agent.py) | Multi-tab workbook ingestion, `pgvector` RAG grounding, and confidence escalation |
| **Demo Script Agent** | [`app/services/demo_script_agent.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/app/services/demo_script_agent.py) | Sr. OPM demo storyboards, verbatim voice-over scripts, and action sequences |
| **Executive Governance Agent** | [`app/services/executive_review_agent.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/app/services/executive_review_agent.py) | VP/GM compliance audit and full-payload HMAC-SHA256 deficit waiver synthesis |
| **Database Models** | [`app/models/core_models.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/app/models/core_models.py) | SQLAlchemy 2.0 models with `pgvector` 768-d HNSW embeddings |
| **Terraform Sandboxes** | [`infra/terraform/demo_sandboxes/`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/infra/terraform/demo_sandboxes/) | Replicable HCL modules for demonstration testbeds |
| **Architecture Decision Records** | [`docs/adr/README.md`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/README.md) | Formal ADR index including `ADR-20261210-13` |
| **Dev2Prod CI/CD Reference** | [`DEV2PROD_PIPELINE_REFERENCE.md`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/DEV2PROD_PIPELINE_REFERENCE.md) | Complete Cloud Build, Cloud Deploy, Skaffold, and Developer Connect reference |

---

## 8. Summary and next steps

Conductor replaces reactive analyst fire-drills with a unified, deterministic multi-agent platform. By pairing right-sized Gemini 4 model routing with A2UI 1.0 surfaces, verified `pgvector` memory, and fail-closed Cloud Run security, Google Cloud teams deliver accurate, auditable analyst submissions with minimal manual toil.

For onboarding or feature requests, contact the Google Cloud AR and OPM tooling leads.

---

## Appendix: Architecture and feature change log

| Date | Release / commit | Area | Summary of changes |
| :--- | :--- | :--- | :--- |
| **2026-12-10** | `0c2d45a`, `46ab4f0`, `3dab887` | Production rollout and CI/CD | Added Cloud Run `agent-identity` SPIFFE annotations across `infra/cloudrun/service-frontend-{dev,staging,prod}.yaml`, updated `functional-type` to `agent`, added dynamic bundled `python3` discovery in `skaffold-v3.yaml`, anchored `/build/` in `.gcloudignore`, rolled out `release-v3-0c2d45a-r2` and `release-fe-0c2d45a` to 100% production, pushed PR branch `feat/a2ui-v1-gemini4-toolchains` via Developer Connect Account Connector `code-assist-github-m9j0w4sc`, and completed live production Playwright validation. |
| **2026-12-10** | `9f27282` | Model router, A2UI 1.0, security, and toolchains | Introduced centralized 15-role Gemini 4 `ModelRouter` (`standard` and `long_ga_only`) and unified `google-genai` SDK adapter (`app/core/model_router.py`, `app/core/genai_client.py`); unified Conductor v2 and v3 on official **A2UI 1.0** (`/api/v1/a2ui/v1/action`, `/api/v1/a2ui/v1/catalog`) and **A2A JSON-RPC** (`/api/v1/a2a`); hardened Cloud IAP JWT checks, production `SECURITY_SECRET_KEY`/`GENAI_MOCK_MODE` guardrails, full-payload HMAC-SHA256 attestations, Go BFF `10 MiB` proxy bounds and `4xx` propagation, and web `Row` cycle guards; upgraded toolchains to **Go `1.27.5`**, **Flutter `3.50.2`**, and **Dart `3.14.2`** on SHA-256-verified `debian:bookworm-slim` (replacing EOL `ghcr.io/cirruslabs/flutter`). |
| **2026-10-26** | `eb58ee3` (`r7`) | Journey UX and `gemini-3.8-flash` | Upgraded legacy model defaults to `gemini-3.8-flash`, wired Phase 1 through 4 sub-agents (`PortfolioMappingSubAgent`, `NarrativeStrategySubAgent`, `VectorRetrievalSubAgent`, `GroundedSynthesisSubAgent`, `ComplianceAuditSubAgent`), added interactive 7-phase navigation pills, `Table` rendering, one-click session resumption, and `READ_ONLY_EXECUTIVE` workspace RBAC. |
| **2026-09-09** | `c7337b3`..`c8ba342` (`ADR-01`..`ADR-12`) | Conductor v3 decoupling and governance | Introduced decoupled Go BFF on Cloud Run, Flutter WASM frontend (`< 20 MB`), Go ADK v2 on Vertex AI Agent Engine via Agent Platform Gateway, Syft SPDX 2.3 SBOMs, Binary Authorization SLSA L3, production canary evaluation hooks, and Cloud Workstations sovereign Git delivery. |
| **2026-08-24** | Initial baseline | Conductor v2 foundation | Launched FastAPI 7-phase orchestration, Cloud SQL PostgreSQL 16 + `pgvector` HNSW RAG, group-based workspace tenancy, Terraform demo sandboxes, and initial Cloud Build + Cloud Deploy pipeline. |

### Open post-deployment backlog (from December 10, 2026 live Playwright audit)
* **P0 – Go BFF phase action routing:** Wire explicit `jump_to_phase` and `invoke_narrative_strategy` handlers in `backend/internal/api/a2ui_handler.go` so they do not fall through to default conversational guidance.
* **P0 – Flutter Phase 4 `PlutoGrid` precision and tab filtering:** Fix double-percent formatting (`9,840.0%` vs. `98.4%`) and wire worksheet tab filter chips to filter grid rows.
* **P1 – Dedicated Cloud Deploy target names:** Separate target names in `clouddeploy-v3.yaml` and `clouddeploy-frontend.yaml` (for example, `backend-dev`/`frontend-dev`) to eliminate shared `dev`/`staging`/`prod` `deployParameters` collisions.
* **P1 – Frontend polish:** Wire placeholder toolbar buttons (`+`, Export, Saved Artifacts), replace `initialValue` placeholders with `hintText`, refine `768px` tablet header layout, and add COOP/COEP headers for multi-threaded Skwasm plus `/favicon.ico`.
