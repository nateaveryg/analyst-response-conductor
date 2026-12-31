# Enterprise architecture and operational blueprint: Analyst Response Agent (Conductor v2 and v3)

**Target audience:** Google Cloud Product Managers, OPM leads, Principal Technical Solution Architects (TSAs), AR practice leads, and engineering leads  
**Target system:** Analyst Response Agent (`rficonductorv2` / unified Conductor v2 and v3 platform)  
**Last updated:** 2026-12-31  
**Baseline commit:** `e9d5ab3` (`main`, PRs #7–#10) + P1 Cloud SQL `pgvector`, live Vertex AI Gemini 4, IAP frontend identity, and GFE JWT forwarding (`r13`)

---

## Executive summary

**What's new:** As of December 31, 2026 (`r13`), Conductor v3 runs live **Cloud SQL PostgreSQL 16 + `pgvector`** persistence (with idempotent legacy column migrations and transactional waiver signing), live **Vertex AI Gemini 4** (`google.golang.org/genai v1.69.0`) across both Go BFF and Go ADK Agent Engine, authenticated **Cloud IAP frontend identity** (`/api/v1/auth/me` and `/api/v1/rfi/*`), and **`X-Conductor-IAP-JWT`** GFE forwarding with ES256/RS256 Google JWKS validation. Both production Cloud Run images (`conductor-v3-frontend-prod-myb3rxhi` at `18.37 MB` and `conductor-v3-backend-prod-myb3w0gj` on `grpc v1.83.2` / `otel v1.47.0`) carry **`0` CVEs**, verified live in Chrome across `/api/v1/auth/me`, `/api/v1/workspaces`, `/api/v1/a2ui/chat`, and `/api/v1/rfi/questions`.

**Why it matters:** Product, AR, and engineering teams run analyst evaluations (Gartner Magic Quadrant, Forrester Wave, and IDC MarketScape) through one structured 7-phase workflow backed by durable Cloud SQL `pgvector` storage, live Gemini 4 reasoning, end-to-end Zero-Trust Cloud IAP identity, and 0-CVE production containers.

### Agent overview videos

Two narrated 97-second step-by-step overview videos demonstrate the complete seven-phase journey and live Gemini 4 grounded chat using dummy data (`Cymbal Cloud DevSecOps Demo 2027`) on `conductor-v3-frontend-dev`:

* **Studio edition (1920×1080 landscape with editorial side panel):** [Play Conductor_v3_Agent_Overview_Studio.mp4 on Google Drive](https://drive.google.com/file/d/1A01Q9VqIS1zqFchCbh4LkIhM7LdH_00z/view?usp=drivesdk)
* **Overlay edition (1600×900 full-screen annotated UI):** [Play Conductor_v3_Agent_Overview_Overlay.mp4 on Google Drive](https://drive.google.com/file/d/1VLyTOJGSMQtV99yUI0McziFBt5JNEemN/view?usp=drivesdk)

> **Access note:** Both Google Drive files are stored privately under `averyn@google.com` unless explicitly shared.

### Core operational problems addressed

* **Criteria parsing and cutoff checks:** Methodology documents combine revenue floors, customer counts, and General Availability (GA) cutoff dates that teams must validate against product catalogs.
* **Multi-tab RFI questionnaires:** Spreadsheets span multiple worksheet tabs and require consistent technical answers grounded in prior approved submissions.
* **Cross-portfolio GA aggregation:** Evaluating individual SKUs in isolation can understate Google Cloud's qualifying GA portfolio capabilities.
* **Demo storyboard alignment:** Recorded demonstrations must stay within time budgets and align with explicit rubric criteria and timecoded table-of-contents bookmarks.
* **Pre-submission governance:** Commercial pricing checks, open-source license reviews, Sovereign Cloud residency checks, and preview-feature waivers require auditable sign-offs before portal upload.

---

## 1. High-level system architecture

Conductor runs on **Google Cloud Run** and **Vertex AI Agent Engine**, stores relational state and vector embeddings in **Cloud SQL for PostgreSQL 16 with `pgvector`**, and invokes Gemini models through the `google-genai` SDK.

```mermaid
flowchart TD
    subgraph ClientLayer["1. Enterprise client layer (A2UI 1.0)"]
        Browser["Enterprise browser (Chrome / BeyondCorp)"]
        FlutterUI["Flutter 3.50.2 / Dart 3.14.2 WASM UI<br>(Built-in Cloud Run IAP, Nginx 1.30 Alpine, 18.37 MB, 0 CVEs, OIDC + X-Conductor-IAP-JWT)"]
        WebPortal["A2UI 1.0 web portal<br>(app/static/index.html, local reference)"]
        WorkspaceControls["Workspace selector, 7-phase stepper,<br>and saved artifacts dialog"]
    end

    subgraph APILayer["2. API gateway and orchestration layer"]
        GoBFF["Go 1.27.5 Cloud Run BFF (v3.3.2, 0 CVEs)<br>conductor-v3-backend-prod (Zero-Trust IAM + ES256/RS256 IAP JWT + Cloud SQL + Gemini 4)"]
        FastAPIApp["Python FastAPI orchestrator (v2.2.0)<br>app.main:app (repo reference; live conductor-v2 retired)"]
        CoreRoutes["Unified endpoints:<br>• /api/v1/auth/me & /api/v1/rfi/* (Cloud SQL)<br>• /api/v1/a2ui/chat & /api/v1/a2ui/v1/action<br>• /api/v1/a2ui/v1/catalog & /api/v1/model-router<br>• /api/v1/a2a (JSON-RPC 2.0)<br>• /api/v1/workspaces, /artifacts, /export, /governance"]
    end

    subgraph AgenticCore["3. Centralized Gemini 4 model router and multi-agent core"]
        ModelRouterNode["ModelRouter (15 roles)<br>standard vs. long_ga_only policies"]
        GenAIAdapter["Unified google-genai adapter<br>(VertexGenAIProvider / MockGenAIProvider)"]
        Phase1["Phase 1: Intake & Go/No-Go<br>(Hydrogen + Neon)"]
        Phase2["Phase 2: SME Routing & Narrative Strategy<br>(Flash-Lite + Neon)"]
        Phase3["Phase 3: Workback & Kickoff<br>(Deterministic + Hydrogen)"]
        Phase4["Phase 4: Multi-Tab RAG & Audit<br>(Embedding-2 + Hydrogen + Decision-1 -> Neon)"]
        Phase5["Phase 5: Demo Script & Sandboxes<br>(Neon + Terraform HCL)"]
        Phase6["Phase 6: VP/GM Governance & Waiver<br>(Carbon / Argon + HMAC-SHA256)"]
        Phase7["Phase 7: Primary Publication & Archive<br>(Hydrogen Orchestrator)"]
        AgentEngine["Vertex AI Agent Engine (Go ADK v2)<br>via Agent Platform Gateway"]
    end

    subgraph DataStorage["4. Persistent data and grounding storage"]
        PostgresDB[("Cloud SQL for PostgreSQL 16")]
        RelationalTables["Relational tables:<br>• products & report_evaluations<br>• rfi_questions<br>• workspaces & saved_artifacts"]
        VectorStore["pgvector HNSW index (768-d):<br>• gemini-embedding-2 vectors<br>• rag_document_chunks"]
    end

    subgraph InfraPipeline["5. Dev2Prod CI/CD and governance"]
        CloudBuild["Cloud Build CI (Go 1.27.5, Flutter 3.50.2,<br>Pytest + Playwright, Syft SPDX 2.3 SBOM)"]
        CloudDeploy["Cloud Deploy CD<br>(BE: dev/staging/prod | FE: fe-dev/fe-staging/fe-prod)"]
        DevConnect["Developer Connect Git Proxy<br>and Binary Authorization"]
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

Conductor centralizes model routing in [`app/core/model_router.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/app/core/model_router.py) and mirrors phase routing telemetry in [`backend/internal/services/a2ui_v1.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/internal/services/a2ui_v1.go). Callers inspect active routes at `GET /api/v1/model-router?policy=standard|long_ga_only`.

Operators switch lifecycle posture globally with `MODEL_LIFECYCLE_POLICY` (`standard` or `long_ga_only`) and override any individual sub-agent using `MODEL_OVERRIDE_<ROLE>`.

| Role (`AgentRole`) | Phase | `standard` model | `long_ga_only` model | Thinking level | Escalation path |
| :--- | :---: | :--- | :--- | :---: | :--- |
| `rfi_document_parser` | 1 | `gemini-4-hydrogen` | `gemini-3.5-flash-lite` | `LOW` | None |
| `criteria_extraction` | 1 | `gemini-4-neon` | `gemini-4-argon` | `HIGH` | None |
| `portfolio_mapping` | 1 | `gemini-4-neon` | `gemini-4-argon` | `MEDIUM` | None |
| `governance_go_no_go` | 1 | `gemini-4-neon` | `gemini-4-argon` | `HIGH` | None |
| `sme_routing` | 2 | `gemini-3.5-flash-lite` | `gemini-3.5-flash-lite` | `MINIMAL` | `gemini-decision-1` (`gemini-3.5-flash-lite` in `long_ga_only`) |
| `narrative_strategy` | 2 | `gemini-4-neon` | `gemini-4-argon` | `HIGH` | None |
| `charter_synthesis` | 3 | `gemini-4-hydrogen` | `gemini-3.5-flash-lite` | `MEDIUM` | None |
| `timeline_workback` | 3 | `deterministic` | `deterministic` | None | `gemini-3.5-flash-lite` (`MINIMAL`, blackout parsing) |
| `workbook_classifier` | 4 | `gemini-3.5-flash-lite` | `gemini-3.5-flash-lite` | `MINIMAL` | None |
| `vector_retrieval` | 4 | `gemini-embedding-2` | `gemini-embedding-2` | None | None |
| `grounded_synthesis` | 4 | `gemini-4-hydrogen` | `gemini-3.5-flash-lite` | `MEDIUM` | `gemini-4-neon` (`HIGH`) below `0.85` confidence (`gemini-4-argon` in `long_ga_only`) |
| `compliance_audit` | 4 | `gemini-decision-1` | `gemini-3.5-flash-lite` | None | `gemini-4-neon` (`HIGH`) below `0.90` confidence (`gemini-4-argon` in `long_ga_only`) |
| `demo_script_architect` | 5 | `gemini-4-neon` | `gemini-4-argon` | `HIGH` | None |
| `executive_review` | 6 | `gemini-4-carbon` | `gemini-4-argon` | `HIGH` | None |
| `orchestrator_chat` | 7 | `gemini-4-hydrogen` | `gemini-3.5-flash-lite` | `LOW` | None |

* **Standard policy (`standard`):** Routes parsing, bulk drafting, and chat to `gemini-4-hydrogen`, high-judgment criteria, strategy, and demo storyboards to `gemini-4-neon`, Phase 6 review to `gemini-4-carbon`, fast classification to `gemini-3.5-flash-lite`, structured compliance screening to `gemini-decision-1`, and embeddings to `gemini-embedding-2`.
* **Long-GA policy (`long_ga_only`):** Routes frontier tasks to `gemini-4-argon` and high-volume tasks to `gemini-3.5-flash-lite`.
* **Unified SDK adapter:** [`app/core/genai_client.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/app/core/genai_client.py) implements `VertexGenAIProvider` on `google-genai` (including structured `evaluate_decisions()`, static prompt-prefix prepending, and `deferred_tier_eligible` route metadata) alongside a hermetic `MockGenAIProvider` for local testing.

### 1.2 Unified A2UI 1.0 and A2A protocol layer

Both the Python FastAPI backend and the Go BFF compile declarative surfaces to the **A2UI 1.0** wire format (`version: "1.0"`, catalog `https://a2ui.org/specification/v1_0/standard_catalog.json`):

* **Standardized message envelopes:** Responses emit `createSurface`, `updateComponents`, and `updateDataModel` frames alongside legacy `a2ui_payloads`. Supported catalog components include `Badge`, `Button`, `Card`, `Column`, `Divider`, `Row`, `SectionBox`, `Table`, `Text`, and `TextField`.
* **Client action ingestion:** Both runtimes accept A2UI 1.0 `userAction` payloads on `POST /api/v1/a2ui/v1/action` and `POST /api/v1/a2ui/chat`, and expose the catalog at `GET /api/v1/a2ui/v1/catalog`.
* **Go BFF phase routing and Agent Engine synthesis:** [`backend/internal/api/a2ui_handler.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/internal/api/a2ui_handler.go) handles `jump_to_phase` (`1` through `7` with out-of-bounds clamping), `resume_workspace`, and `invoke_narrative_strategy` (emitting compiled A2UI 1.0 `Table` components), and delegates ad-hoc chat queries through `agentEngineClient` instead of returning static echoes.
* **Cross-runtime A2A delegation:** FastAPI exposes `POST /api/v1/a2a` (JSON-RPC 2.0 `agent/card` and `tasks/send`) protected by Cloud IAP authentication, enabling the Go BFF (`UNIFIED_BACKEND_URL`) and peer agents to delegate tasks across runtimes.
* **Renderer safety guards:** Python and Go compilers validate URL schemes (`http`, `https`, `mailto`, `tel`) and sanitize node identifiers (`safeMapString` nil-safety in Go). The web client enforces `Row` recursion depth and cycle guards plus duplicate-surface DOM cleanup, while the Flutter client keeps form `placeholder` hints separate from editable `defaultValue` text.

---

## 2. The 7-phase operational lifecycle

Conductor structures every analyst evaluation into 7 sequential phases. Each phase renders an interactive **A2UI 1.0 surface**, displays active Gemini 4 model routing metadata, tracks progress in the 7-phase stepper, and supports session resumption.

```mermaid
flowchart LR
    P1["Phase 1:<br>Intake & Criteria"] --> P2["Phase 2:<br>Routing & Strategy"]
    P2 --> P3["Phase 3:<br>Workback & Kickoff"]
    P3 --> P4["Phase 4:<br>Multi-Tab RAG Grid"]
    P4 --> P5["Phase 5:<br>Demo Sandboxes"]
    P5 --> P6["Phase 6:<br>VP/GM Governance"]
    P6 --> P7["Phase 7:<br>Primary Publication"]
```

### Phase 1: Criteria document intake and Go/No-Go evaluation

* **Lead sub-agents:** `RfiDocumentParserSubAgent` (`gemini-4-hydrogen`), `CriteriaExtractionSubAgent`, `PortfolioMappingSubAgent`, and `GovernanceGoNoGoSubAgent` (`gemini-4-neon`).
* **Objective:** Parse methodology text, extract inclusion thresholds (revenue floors, CAGR, enterprise customer counts, and GA cutoff dates), and evaluate portfolio eligibility.
* **Key mechanism:** Compares parsed criteria against `Product.current_ga_date`, `Product.total_revenue_usd`, `Product.cagr_percentage`, and `Product.enterprise_customer_count`, flagging unmatched capabilities as `Unmet` and returning `PROCEED_WITH_PARTICIPATION`, `DECLINE_PARTICIPATION`, or `CONDITIONAL_WAIVER_REQUIRED`.
* **Deliverable:** Phase 1 Intake Surface and Portfolio Eligibility Scorecard.

### Phase 2: SME task routing and narrative strategy

* **Lead sub-agents:** `RoutingEngine` (`gemini-3.5-flash-lite` with `gemini-decision-1` escalation) and `NarrativeStrategySubAgent` (`gemini-4-neon`).
* **Objective:** Assign domain SME owners across qualifying portfolio workstreams and synthesize competitive positioning pillars with prior-year caution rebuttals.
* **Key mechanism:** Routes questions to SME teams in Phase 2A (`assign_tasks`) and compiles structured messaging pillars into an A2UI 1.0 `Table` surface in Phase 2B (`invoke_narrative_strategy`).
* **Deliverable:** SME Routing Surface, Narrative Strategy Surface, and Deep-Dive Report export (`/api/v1/export/deep-dive-report`).

### Phase 3: Workback schedule and kickoff alignment

* **Lead services:** `TimelineEngine` (`deterministic` backward date arithmetic) and `CharterSynthesisSubAgent` (`gemini-4-hydrogen`).
* **Objective:** Build backward-scheduled milestones from the analyst submission deadline and draft leadership kickoff materials.
* **Key mechanism:** Applies deterministic offsets in [`app/services/timeline_engine.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/app/services/timeline_engine.py) and [`backend/internal/services/timeline_engine.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/internal/services/timeline_engine.go) – `T-20` (Eligibility & Go/No-Go), `T-19` (Schedule & Routing), `T-18` (Stakeholder Kickoff), `T-16` (Automated RAG Drafts), `T-15` (SME Curation), `T-12` (Sandbox Deployment), `T-10` (Demo Rehearsal), `T-9` (OPM/SME Review), `T-8` (Final Video & TOC), `T-5` (Executive Approval Panel), `T-2` (Final QA & Packaging), and `T-0` (External Deadline / Primary Portal Upload) – shifting dates backward around exclusion windows.
* **Deliverable:** Interactive Kickoff Charter Surface and Workback Schedule export (`/api/v1/export/workback-schedule?format=md|csv`).

### Phase 4: Multi-tab questionnaire ingestion and Principal TSA grounding

* **Lead sub-agents:** `WorkbookClassifier` (`gemini-3.5-flash-lite`), `VectorRetrievalSubAgent` (`gemini-embedding-2`), `GroundedSynthesisSubAgent` (`gemini-4-hydrogen` with `gemini-4-neon` escalation below `0.85`), and `ComplianceAuditSubAgent` (`gemini-decision-1` with `gemini-4-neon` escalation below `0.90`).
* **Objective:** Ingest multi-tab spreadsheets, draft RAG-grounded technical answers with citations, and allow SMEs to inspect and filter answers side by side.
* **Key mechanism:**
  * **Workbook traversal and recovery:** Scans questionnaire tabs while skipping administrative tabs (`EXEC REVIEW`, `Instructions`, and `Data`), and handles malformed links via `generate_rfi_recovery_surface`.
  * **Split-screen `PlutoGrid` workspace (Flutter v3):** Renders virtualized multi-tab rows in [`frontend/lib/widgets/pluto_spreadsheet_view.dart`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/frontend/lib/widgets/pluto_spreadsheet_view.dart) with `formatConfidencePercent` precision formatting (for example, `98.4%`), working worksheet tab `ChoiceChip` filters via `PlutoGridStateManager.setFilter`, and live row-count indicators.
  * **Iterative refinement:** Supports conversational draft updates via `refine_draft_response`.
* **Deliverable:** Multi-Tab Questionnaire Surface, interactive `PlutoGrid` view, and Markdown/CSV export (`/api/v1/export/rfi-responses`).

### Phase 5: Demo sandboxes and storyboard playbooks

* **Lead sub-agent:** `DemoScriptAgentService` (`gemini-4-neon`) and Terraform sandbox definitions.
* **Objective:** Turn written RFI responses into structured video storyboards and repeatable cloud demo environments.
* **Key mechanism:** Synthesizes voice-over dialogue, visual cues, and GA-versus-roadmap framing paired with the HCL configuration in [`infra/terraform/demo_sandboxes/main.tf`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/infra/terraform/demo_sandboxes/main.tf) (provisioning Cloud Run, GKE Autopilot, Artifact Registry, and Workload Identity Pool resources covering 5 demo modules).
* **Deliverable:** Demo Sandbox Surface and Markdown Playbook export (`/api/v1/export/demo-playbook`).

### Phase 6: VP/GM executive governance and deficit waivers

* **Lead sub-agent:** `ExecutiveReviewAgentService` (`gemini-4-carbon` in `standard` mode or `gemini-4-argon` in `long_ga_only` mode).
* **Objective:** Run pre-submission governance reviews and issue signed deficit attestation waivers for preview capabilities.
* **Key mechanism:**
  * **Governance Radar modal:** Displays overall compliance score, RAG grounding fidelity, Sovereign Cloud residency status, open-source license clearance, and dual-custody Product GM / Legal waiver sign-offs with a wired **Export Cryptographic Audit Bundle** download (`/api/v1/governance/audit-bundle`).
  * **Full-payload HMAC-SHA256 attestation:** Signs the full `panel_verdict`, `risk_assessment_matrix`, and `deficit_waiver_dossier` payload in [`app/services/executive_review_agent.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/app/services/executive_review_agent.py).
* **Deliverable:** Executive Governance Surface, Governance Radar modal, and Deficit Waiver Memo export (`/api/v1/export/executive-review-memo`).

### Phase 7: Primary portal publication and contributor recognition

* **Lead services:** `ConductorOrchestrator` (`gemini-4-hydrogen`), `A2UIGenerator`, `ExportRouter`, and `RfiArchitectAgentService.archive_approved_rfi_to_corpus`.
* **Objective:** Package submission exports, recognize contributors, and archive approved Q&A pairs for future cycles.
* **Key mechanism:** Generates the Markdown publication package (`/api/v1/export/final-publication-bundle`), renders the **Primary Publication** surface, and computes 768-dimensional embeddings to index approved responses into `rag_document_chunks` (`chunk_type="Prior_RFI_Answer"`).
* **Deliverable:** Phase 7 Primary Publication Surface and Markdown bundle export.

---

## 3. Data model and grounding engine architecture

Conductor stores relational entities and vector embeddings in **Cloud SQL for PostgreSQL 16 with `pgvector`**, queried asynchronously through **SQLAlchemy 2.0** (Python) and **`pgxpool`** (Go).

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

### Vector search and provenance recall

* **Embedding generation:** Uses 768-dimensional vectors from **`gemini-embedding-2`** via `VertexGenAIProvider`, paired with deterministic 768-d semantic unit vectors (`compute_semantic_unit_vector` in [`app/core/genai_client.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/app/core/genai_client.py), mirrored in [`backend/internal/rag/embedding.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/internal/rag/embedding.go)) for hermetic offline testing.
* **HNSW indexing:** [`app/models/core_models.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/app/models/core_models.py) defines an HNSW index (`ix_rag_document_chunks_embedding_hnsw`, `m=16`, `ef_construction=64`, `vector_cosine_ops`) on `rag_document_chunks.embedding`.
* **Provenance fields:** Draft rows persist `source_rfi_title`, `source_question_text`, `source_answer_text`, and `grounding_confidence_score` so reviewers can verify citations against historical submissions.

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

### Tenancy and security controls

1. **Built-in Cloud Run IAP frontend gating and `@google.com` OAuth:** All three frontend services (`conductor-v3-frontend-{dev,staging,prod}`) enforce `run.googleapis.com/iap-enabled: "true"`, remove `allUsers`, bind `roles/run.invoker` exclusively to `serviceAccount:service-105792947502@gcp-sa-iap.iam.gserviceaccount.com`, and grant `roles/iap.httpsResourceAccessor` to `domain:google.com`, `domain:averyn.joonix.net`, and authorized principals. Project-level External Custom OAuth (`105792947502-hgipivkm9gg9ff6mbferqtd468ep7ei6.apps.googleusercontent.com`, `scope=openid+email`) enables direct interactive `@google.com` sign-in across all three tiers (`HTTP 302` redirects for unauthenticated callers).
2. **Cryptographic Cloud IAP JWT verification and `X-Conductor-IAP-JWT` GFE forwarding:** Because Cloud Run GFE strips the reserved `x-goog-iap-jwt-assertion` header on inbound requests to non-IAP backend services, Frontend Nginx ([`infra/frontend/nginx.conf.template`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/infra/frontend/nginx.conf.template)) copies `$http_x_goog_iap_jwt_assertion` into `X-Conductor-IAP-JWT`. Go's [`backend/internal/api/iap_verifier.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/internal/api/iap_verifier.go) and [`backend/internal/api/middleware.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/internal/api/middleware.go) verify either header cryptographically using ES256/RS256 JWKS from `https://www.gstatic.com/iap/verify/public_key-jwk`, mandatory issuer `https://cloud.google.com/iap`, timestamp bounds, and per-tier `IAP_AUDIENCE` values across `/api/v1/*` (including `/api/v1/auth/me` and `/api/v1/rfi/*`), rejecting missing or forged tokens with `HTTP 401`. The Flutter frontend reads live signed-in identity from `GET /api/v1/auth/me` with zero hardcoded emails. Python `/api/v1/workspaces` and `/api/v1/a2a` maintain matching cryptographic IAP JWT checks.
3. **Strict CORS allowlist and `CanEdit` RBAC enforcement:** [`SecurityHeadersMiddleware`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/internal/api/middleware.go) restricts CORS exclusively to the six deployed `conductor-v3-frontend-*` origins (`Vary: Origin`, `HTTP 403` on untrusted preflight `OPTIONS`, allowing `x-goog-iap-jwt-assertion` and `X-Conductor-IAP-JWT`). `Default Enterprise Workspace` grants `"*@google.com"` wildcard domain edit rights (`backend/internal/db/repository.go`, PR #5 `acd4e8c`, idempotently upgraded on pre-existing Cloud SQL rows in PR #8 `1c78e59`), while non-editors receive `HTTP 403` across `CreateWorkspace`, `UpdateWorkspace`, `CreateArtifact`, `UpdateArtifact`, `DeleteArtifact`, `RfiHandler`, `GovernanceHandler`, and `A2UIHandler.HandleChat`.
4. **Group-owned workspaces and fail-closed production checks:** Workspaces bind ownership to Google Groups so evaluations survive role transitions. When `ENVIRONMENT` is `prod` or `production`, Python `/ready` returns `HTTP 503` if the default `SECURITY_SECRET_KEY` is set, and `should_use_mock_provider()` defaults to `False`.
5. **Go BFF proxy and Model Armor enforcement:** Upstream proxy reads enforce a `10 MiB` `io.LimitReader` ceiling, propagate upstream `4xx` denials without local fallback, return `HTTP 400` on SQLi/XSS prompt injections, and redact sensitive discount or PII patterns via Model Armor.
6. **Workspace and artifact dialogs:** Both the web portal and Flutter client support creating new workspaces (`POST /api/v1/workspaces`) and listing or restoring `SavedArtifact` checkpoints (`GET /api/v1/artifacts`, `POST /api/v1/artifacts/restore`).

---

## 5. Deployment, security, and Dev2Prod pipeline

Conductor v3 separates CI/CD across the Go BFF, Flutter WebAssembly frontend, and Vertex AI Agent Engine runtime. Full manifests and the release ledger appear in [`DEV2PROD_PIPELINE_REFERENCE.md`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/DEV2PROD_PIPELINE_REFERENCE.md).

```mermaid
flowchart LR
    subgraph SCM["Sovereign Git delivery"]
        DevConnect["Developer Connect Git Proxy<br>(Account Connector PRs, 0 PATs)"]
    end

    subgraph CI["Google Cloud Build (SLSA L3 + SPDX 2.3 SBOM)"]
        BackendCI["cloudbuild-v3.yaml<br>• Go 1.27.5 -race tests (9/9)<br>• Distroless image (0 CVEs)<br>• Syft SPDX 2.3 SBOM"]
        FrontendCI["cloudbuild-frontend.yaml<br>• SHA-256 Flutter 3.50.2 / Dart 3.14.2<br>• flutter analyze & test (20/20)<br>• Nginx 1.30 Alpine, 0 CVEs (18.37 MB < 20 MB)"]
        AgentCI["cloudbuild-agent-engine.yaml<br>• Go 1.27.5 ADK v2 + genai v1.69.0<br>• Agent Gateway route validation"]
    end

    subgraph CD["Google Cloud Deploy (disjoint targets)"]
        BackendCD["Backend targets:<br>dev -> staging -> prod (25/50/100)"]
        FrontendCD["Frontend targets:<br>fe-dev -> fe-staging -> fe-prod (25/50/100)"]
        AgentCD["Agent Engine targets:<br>agent-engine-dev/staging/prod"]
    end

    DevConnect --> BackendCI
    DevConnect --> FrontendCI
    DevConnect --> AgentCI
    BackendCI --> BackendCD
    FrontendCI --> FrontendCD
    AgentCI --> AgentCD
```

* **Go `1.27.5` Cloud Run BFF (`conductor-v3-backend-{dev,staging,prod}`):** Runs `gcr.io/distroless/static-debian12:nonroot` (`SERVICE_VERSION=3.3.2`, `VERTEX_AI_MODEL=gemini-4-hydrogen`, `google.golang.org/genai v1.69.0`, `google.golang.org/grpc v1.83.2`, `go.opentelemetry.io/otel v1.47.0`, `golang.org/x/crypto v0.55.0`, `golang.org/x/net v0.58.0`, **`0` CVEs** in Artifact Analysis on `conductor-v3:v3-3-2`, `sha256:2d1ab93a81e6...`, active production revision **`conductor-v3-backend-prod-myb3w0gj`**) on Cloud Run (`us-central1`) with live Cloud SQL PostgreSQL 16 + `pgvector` persistence, idempotent startup schema/column migrations (`EnsureSchema` + `EnsureDefaultSeeds`), live Vertex AI Gemini 4 client initialization, Secret Manager bindings, per-tier `IAP_AUDIENCE` validation across `x-goog-iap-jwt-assertion` / `X-Conductor-IAP-JWT`, SPIFFE workload identity (declared on Revision `spec.template.metadata.annotations`), and Zero-Trust IAM (`0` `allUsers` bindings; direct unauthenticated calls return `HTTP 403`). Scoped `roles/run.invoker` is granted strictly to matching frontend Agent Identities, the Cloud Deploy verifier service account, and authorized operators; `verify_cloudrun_v3.sh` obtains OIDC tokens via `iamcredentials:generateIdToken`.
* **Flutter `3.50.2` / Dart `3.14.2` WebAssembly frontend (`conductor-v3-frontend-{dev,staging,prod}`):** Built from the official SHA-256-verified Flutter archive on `debian:bookworm-slim` (`20/20` Flutter tests passing, `0` analyze issues) and served on flattened `nginx:1.30-alpine-slim` (Alpine 3.24.4 with `apk upgrade --no-cache`, `openssl` `3.5.10-r0`, **`0` CVEs** in Artifact Analysis, active production revision **`conductor-v3-frontend-prod-myb3rxhi`**) at **`18.37 MB`** (`19,260,662` bytes) compressed. Protected by built-in Cloud Run IAP (`run.googleapis.com/iap-enabled: "true"`, `0` `allUsers` bindings, `roles/run.invoker` restricted to the IAP service agent) and verified on every Cloud Deploy stage via IAP OIDC token acquisition in `verify_frontend.py` on `cloud-sdk:slim`. Static Nginx locations explicitly emit `Cross-Origin-Opener-Policy: same-origin` and `Cross-Origin-Embedder-Policy: credentialless`, enabling multi-threaded Skwasm (`crossOriginIsolated: true`). On startup and every 30 minutes, [`infra/frontend/40-refresh-oidc-token.sh`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/infra/frontend/40-refresh-oidc-token.sh) fetches a signed OIDC identity token from the GCE Metadata Server and injects `X-Serverless-Authorization` on `/api/` proxy calls alongside `X-Conductor-IAP-JWT` (`$http_x_goog_iap_jwt_assertion`) to `conductor-v3-backend-{dev,staging,prod}`.
* **Disjoint Cloud Deploy targets and legacy `conductor-v2` retirement:** Backend (`dev`, `staging`, `prod` -> `conductor-v3-backend-{dev,staging,prod}`), frontend (`fe-dev`, `fe-staging`, `fe-prod` -> `conductor-v3-frontend-{dev,staging,prod}`), and Agent Engine (`agent-engine-dev`, `agent-engine-staging`, `agent-engine-prod`) declare non-overlapping target IDs so parallel pipeline runs never overwrite `deployParameters`. Live legacy `conductor-v2` Cloud Run and `conductor-v2-pipeline` Cloud Deploy resources were deleted on December 30, 2026 (repo files preserved for reference), and `adk-deployer:latest` was rebuilt on Go `1.27.5` with `google.golang.org/genai v1.69.0`, `grpc v1.83.2`, and `otel v1.47.0` (`release-ae-2797dad8`, `0` Go stdlib/CRITICAL CVEs).
* **Verified test and production audit baselines (December 31, 2026):**
  * **Offline & verification suites:** `9/9` Go backend packages pass under `-race` (`go test -mod=vendor -race -count=1 ./...`), Go ADK Agent Engine `-race` tests pass, `20/20` Flutter tests pass (`0` analyze issues), adversarial UI tests (`tests/test_ui_adversarial_agent.py`) pass, `1,015/1,015` non-Slides Pytest tests pass (`0` failed, `1` skipped), and `21/21` `infra/gateway/verify_gateway.py` checks pass.
  * **Live December 31 P1 production verification:** Artifact Analysis confirms **`0` CVEs** on both `conductor-v3-frontend:iap-jwt-fwd-v1` (`myb3rxhi`, `18.37 MB`) and `conductor-v3:v3-3-2` (`myb3w0gj`); Cloud Deploy `verify_frontend.py` passes `6/6` authenticated IAP OIDC probes across `fe-dev`, `fe-staging`, and `fe-prod`; live `@google.com` Chrome sign-in verified `HTTP 200` on `GET /api/v1/auth/me` (`30.7 ms`), `GET /api/v1/workspaces` (`77.0 ms`, Cloud SQL), `POST /api/v1/a2ui/chat` (`12.4–33.4 ms`), and `GET /api/v1/rfi/questions` (`6.8–55.0 ms`, Cloud SQL), alongside Cloud Logging confirmation of live Cloud SQL ping, schema/seed migrations, and live Vertex AI Gemini 4 initialization; forged or missing `X-Conductor-IAP-JWT` tokens return `HTTP 401`. Prior UI telemetry baseline (`43/43` checks) measured `28 ms` TTFB, `1.81 s` Flutter WASM boot, and `crossOriginIsolated: true`.

---

## 6. Peer onboarding and operational guide

When a product team starts an analyst evaluation, follow this sequence:

```mermaid
sequenceDiagram
    autonumber
    actor OPM as Lead OPM / AR Lead
    participant App as Conductor Portal (A2UI 1.0)
    participant Router as Gemini 4 ModelRouter
    participant DB as Cloud SQL / pgvector

    OPM->>App: 1. Create workspace ("2026 Gartner MQ - Cloud AI")
    App->>DB: Initialize isolated tenant context
    OPM->>App: 2. Submit welcome packet or criteria document
    App->>Router: Phase 1: Criteria extraction & Go/No-Go (Hydrogen + Neon)
    Router-->>App: Render Go/No-Go decision & eligibility scorecard
    OPM->>App: 3. Generate SME routing, narrative strategy, & workback schedule
    App->>Router: Phases 2-3: Routing, narrative table, & deterministic timeline
    Router-->>App: Render strategy table & kickoff charter
    OPM->>App: 4. Open Phase 4 RFI questionnaire & PlutoGrid
    App->>Router: Phase 4: pgvector RAG grounding & compliance audit
    Router-->>App: Populate grounded drafts, citations, & confidence scores
    OPM->>App: 5. Filter tabs in PlutoGrid & refine drafts via chat
    OPM->>App: 6. Invoke Demo Architect (Phase 5, Neon)
    Router-->>App: Generate storyboard playbook & Terraform sandbox references
    OPM->>App: 7. Open Governance Radar & Executive Review (Phase 6, Carbon / Argon)
    Router-->>App: Verify compliance, sign HMAC-SHA256 waiver, & export audit bundle
    OPM->>App: 8. Export Final Publication Bundle (Phase 7)
```

### Operational guide

For a narrated visual tour of this sequence recorded with dummy data (`Cymbal Cloud DevSecOps Demo 2027` on `dev`), open the [Studio edition overview video (1920×1080)](https://drive.google.com/file/d/1A01Q9VqIS1zqFchCbh4LkIhM7LdH_00z/view?usp=drivesdk) or the [Overlay edition overview video (1600×900)](https://drive.google.com/file/d/1VLyTOJGSMQtV99yUI0McziFBt5JNEemN/view?usp=drivesdk).

1. **Initialize a workspace:** Open `https://conductor-v3-frontend-prod-4izasuhqpq-uc.a.run.app` (proxying via Zero-Trust OIDC to `https://conductor-v3-backend-prod-4izasuhqpq-uc.a.run.app`), click **Create New Workspace** (`+`), enter the evaluation title and report type, and select the new workspace.
2. **Run Phase 1 intake and eligibility:** Enter the Welcome Packet URL, Demo Guidelines URL, and analyst notes in the Phase 1 card, then run **Portfolio Eligibility Evaluation** to verify revenue, customer-count, and GA cutoff thresholds.
3. **Complete Phase 2 routing and narrative strategy:** Review SME workstream assignments (`assign_tasks`) and click **Synthesize Phase 2B Narrative Strategy** (`invoke_narrative_strategy`) to generate competitive positioning tables.
4. **Lock Phase 3 workback milestones:** Generate the backward-calculated schedule (`T-20` through `T-0`) and export Markdown or CSV (`/api/v1/export/workback-schedule?format=md|csv`).
5. **Review Phase 4 grounded drafts in `PlutoGrid`:** Filter rows by worksheet tab using the `ChoiceChip` controls, verify confidence percentages and historical provenance sources, and refine drafts in chat.
6. **Prepare Phase 5 demo playbooks and sandboxes:** Generate the storyboard playbook (`/api/v1/export/demo-playbook`) and provision testbeds from [`infra/terraform/demo_sandboxes/`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/infra/terraform/demo_sandboxes/).
7. **Complete Phase 6 governance and export Phase 7 bundle:** Open **Governance Radar** to inspect compliance scores, sign dual-custody waivers, and download the audit bundle (`/api/v1/governance/audit-bundle`), then export `/api/v1/export/final-publication-bundle` from Phase 7 (**Primary Publication**).

---

## 7. Key file and architecture reference directory

| Component | Path / location | Purpose |
| :--- | :--- | :--- |
| **Gemini 4 Model Router** | [`app/core/model_router.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/app/core/model_router.py) | 15-role model routing (`standard` and `long_ga_only`), thinking tiers, and escalation rules |
| **Unified `google-genai` Adapter** | [`app/core/genai_client.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/app/core/genai_client.py) | `VertexGenAIProvider`, structured `evaluate_decisions()`, `MockGenAIProvider`, and 768-d semantic unit vectors |
| **A2UI 1.0 Python Compiler** | [`app/services/a2ui_v1.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/app/services/a2ui_v1.py) | A2UI 1.0 wire serializer, validator, sanitizer, and catalog registry |
| **A2UI 1.0 & Router (Go BFF)** | [`backend/internal/services/a2ui_v1.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/internal/services/a2ui_v1.go) | Go A2UI 1.0 compiler (`Table`, `SectionBox`, `safeMapString`), catalog, and Gemini 4 router |
| **Go BFF IAP Auth, CORS & RBAC** | [`backend/internal/api/iap_verifier.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/internal/api/iap_verifier.go), [`backend/internal/api/middleware.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/internal/api/middleware.go), [`backend/internal/api/auth_handler.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/internal/api/auth_handler.go), [`backend/internal/api/rfi_handler.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/internal/api/rfi_handler.go) | Cryptographic ES256/RS256 Cloud IAP JWT verification (`x-goog-iap-jwt-assertion` + `X-Conductor-IAP-JWT`), `/api/v1/auth/me`, `/api/v1/rfi/*`, 6-origin CORS allowlist, and `CanEdit` RBAC enforcement |
| **Go Cloud SQL `pgvector` & Gemini 4** | [`backend/internal/db/database.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/internal/db/database.go), [`backend/internal/db/repository.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/internal/db/repository.go), [`backend/internal/db/offline_store.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/internal/db/offline_store.go), [`backend/internal/genai/client.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/internal/genai/client.go), [`backend/internal/vector/semantic.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/internal/vector/semantic.go) | Parameterized Cloud SQL PostgreSQL 16 + `pgvector` persistence, idempotent legacy column migrations, transactional waiver signing, and live Vertex AI Gemini 4 (`google.golang.org/genai v1.69.0`) |
| **Go ADK Agent Engine & Router** | [`app/agent_engine_go/agent/model_router.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/app/agent_engine_go/agent/model_router.go), [`app/agent_engine_go/agent/conductor_agent.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/app/agent_engine_go/agent/conductor_agent.go) | Go ADK v2 Gemini 4 `ModelRouter` and live Vertex AI `google.golang.org/genai v1.69.0` execution |
| **Go BFF Chat & Proxy Handler** | [`backend/internal/api/a2ui_handler.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/internal/api/a2ui_handler.go) | `jump_to_phase`, `resume_workspace`, `invoke_narrative_strategy`, `AgentEngine` chat synthesis, `10 MiB` proxy limit, `4xx` propagation, and Model Armor checks |
| **Go Semantic Embedding Mirror** | [`backend/internal/rag/embedding.go`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/backend/internal/rag/embedding.go) | Live `gemini-embedding-2` and deterministic 768-d semantic unit vector mirror matching Python RAG |
| **Flutter `3.50.2` WASM Frontend** | [`frontend/lib/`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/frontend/lib/) | Cross-platform A2UI 1.0 client (Cloud IAP `/api/v1/auth/me` identity, Cloud SQL `/api/v1/rfi/*` CRUD, `PlutoGrid` precision/filtering, responsive header, Governance Radar modal, `20/20` unit tests) |
| **Frontend Web Assets, Nginx & OIDC** | [`frontend/web/`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/frontend/web/), [`infra/frontend/nginx.conf.template`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/infra/frontend/nginx.conf.template), [`infra/frontend/40-refresh-oidc-token.sh`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/infra/frontend/40-refresh-oidc-token.sh), [`infra/frontend/verify_frontend.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/infra/frontend/verify_frontend.py) | PWA icons, COOP/COEP headers for Skwasm, Zero-Trust OIDC `X-Serverless-Authorization` + `X-Conductor-IAP-JWT` proxy injection, and Cloud Run IAP OIDC verification |
| **A2UI 1.0 Web Portal** | [`app/static/index.html`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/app/static/index.html) | Single-page portal with interactive 7-phase bar, cycle-guarded `Row` renderer, and session resumption |
| **A2UI Surface Engine** | [`app/services/a2ui_generator.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/app/services/a2ui_generator.py) | Declarative generator for Phase 1 through 7 surfaces |
| **Conversational & A2A Routers** | [`app/api/v1/a2ui_chat.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/app/api/v1/a2ui_chat.py), [`app/main.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/app/main.py) | Natural-language intent routing, `/api/v1/a2a` JSON-RPC 2.0, `/api/v1/model-router`, and `/ready` guardrails |
| **RFI Architect Agent** | [`app/services/rfi_architect_agent.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/app/services/rfi_architect_agent.py) | Multi-tab workbook ingestion, `pgvector` RAG grounding, confidence escalation, and Phase 7 corpus archiving |
| **Demo Script Agent** | [`app/services/demo_script_agent.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/app/services/demo_script_agent.py) | Demo storyboards, voice-over scripts, and visual cues |
| **Executive Governance Agent** | [`app/services/executive_review_agent.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/app/services/executive_review_agent.py) | VP/GM compliance audit and full-payload HMAC-SHA256 deficit waiver synthesis |
| **Database Models** | [`app/models/core_models.py`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/app/models/core_models.py) | SQLAlchemy 2.0 models with `pgvector` 768-d HNSW embeddings |
| **Terraform Sandboxes** | [`infra/terraform/demo_sandboxes/`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/infra/terraform/demo_sandboxes/) | Replicable HCL configuration for demonstration testbeds |
| **Architecture Decision Records** | [`docs/adr/README.md`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/adr/README.md) | Formal ADR index including `ADR-20261210-13`, `ADR-20261230-14`, and `ADR-20261231-15` |
| **Dev2Prod CI/CD Reference** | [`DEV2PROD_PIPELINE_REFERENCE.md`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/DEV2PROD_PIPELINE_REFERENCE.md) | Complete Cloud Build, Cloud Deploy, Skaffold, and Developer Connect reference |
| **Agent Overview Videos** | [Studio (1920×1080)](https://drive.google.com/file/d/1A01Q9VqIS1zqFchCbh4LkIhM7LdH_00z/view?usp=drivesdk) / [Overlay (1600×900)](https://drive.google.com/file/d/1VLyTOJGSMQtV99yUI0McziFBt5JNEemN/view?usp=drivesdk) | Narrated 97-second step-by-step overview of Phases 1–7, Governance Radar, and live Gemini 4 chat (dummy data on `dev`) |

---

## Appendix: Architecture and feature change log

| Date | Release / commit | Area | Summary of changes |
| :--- | :--- | :--- | :--- |
| **2026-12-31** | `r13` (`e9d5ab3`, `myb3rxhi`, `myb3w0gj`, `release-ae-2797dad8`, PRs #7–#10, `ADR-20261231-15`) | P1 Cloud SQL `pgvector` persistence, live Vertex AI Gemini 4, Cloud IAP frontend identity, and GFE JWT forwarding | Replaced in-memory Go maps with parameterized Cloud SQL PostgreSQL 16 + `pgvector` queries (`DBTX`, `repository.go`, `offline_store.go`), startup `EnsureSchema` + `EnsureDefaultSeeds` with idempotent `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` legacy migrations and `"*@google.com"` workspace upgrade, transactional `SELECT ... FOR UPDATE` waiver signing, and 768-d `pgvector` cosine search; integrated live Vertex AI Gemini 4 (`google.golang.org/genai v1.69.0`) across Go BFF and Go ADK Agent Engine (`release-ae-2797dad8`) and patched transitive `google.golang.org/grpc v1.83.2` (`CVE-2026-84445`), `go.opentelemetry.io/otel v1.47.0` (`CVE-2026-128085`), `x/crypto`, and `x/net` for **`0` CVEs** (`conductor-v3:v3-3-2`, `myb3w0gj`); added `/api/v1/auth/me` and `/api/v1/rfi/*` and removed hardcoded emails and static RFI rows from Flutter (`20/20` tests); upgraded `verify_frontend.py` + `skaffold-frontend.yaml` to Cloud Run IAP OIDC auth on `cloud-sdk:slim`; added `X-Conductor-IAP-JWT` passthrough in Frontend Nginx (`conductor-v3-frontend:iap-jwt-fwd-v1`, `18.37 MB`, `0` CVEs, `myb3rxhi`) with ES256/RS256 JWKS verification in Go BFF; verified live `@google.com` Chrome login returning `HTTP 200` across `/api/v1/auth/me`, `/api/v1/workspaces`, `/api/v1/a2ui/chat`, and `/api/v1/rfi/questions`. |
| **2026-12-30** | `r12` (`release-v3-e410fa18`, `release-ae-5d9b86ad`, PR #4 + PR #5, `ADR-20261230-14`) | P0 security hardening, `@google.com` IAP OAuth, CVE remediation, and `conductor-v2` retirement | Upgraded `golang.org/x/crypto` (`v0.54.0`) and `golang.org/x/net` (`v0.57.0`) in Go backend (`conductor-v3:v3-3-2`, `sha256:8ce338eee898...`, **`0` CVEs** across `dev`, `staging`, and `prod`, active revision `myan71lb`); enabled built-in Cloud Run IAP on `conductor-v3-frontend-{dev,staging,prod}` with `domain:google.com` access and External Custom OAuth (`105792947502-hgipivkm9gg9ff6mbferqtd468ep7ei6.apps.googleusercontent.com`, `0` `allUsers`); added cryptographic ES256/RS256 IAP JWT verification (`iap_verifier.go`), 6-origin CORS allowlist, and `CanEdit` RBAC with `"*@google.com"` edit rights on `Default Enterprise Workspace` (PR #5 `acd4e8c`); deleted live `conductor-v2` Cloud Run service and `conductor-v2-pipeline` Cloud Deploy pipeline; rebuilt `adk-deployer:latest` on Go `1.27.5` (`release-ae-5d9b86ad`, `0` Go CRITICAL CVEs). |
| **2026-12-19** | Docs update | Agent overview videos | Added Google Drive links to the narrated 97-second Conductor v3 overview videos ([Studio edition](https://drive.google.com/file/d/1A01Q9VqIS1zqFchCbh4LkIhM7LdH_00z/view?usp=drivesdk) and [Overlay edition](https://drive.google.com/file/d/1VLyTOJGSMQtV99yUI0McziFBt5JNEemN/view?usp=drivesdk)) covering workspace setup, Phases 1–7, Governance Radar, and live Gemini 4 chat with dummy data (`Cymbal Cloud DevSecOps Demo 2027` on `dev`). |
| **2026-12-18** | `8d67af8-openssl-fix` (`release-fe-2b7021d7`) | Frontend OpenSSL / Alpine CVE remediation (`CVE-2025-15467`) | Upgraded [`Dockerfile.frontend`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/Dockerfile.frontend) and [`cloudbuild-frontend.yaml`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/cloudbuild-frontend.yaml) from EOL `nginx:1.27-alpine-slim` (Alpine 3.21.3 / `openssl` `3.3.3-r0`, 59 CVEs) to flattened `nginx:1.30-alpine-slim` (Alpine 3.24.4 with `apk upgrade --no-cache`: `libcrypto3`/`libssl3` `3.5.10-r0`, `nginx` `1.30.9-r1`, `busybox` `1.37.0-r35`, `zlib` `1.4-r0`); stripped `/usr/sbin/nginx-debug` and flattened the final stage to **`18.36 MB`** (`19,248,240` bytes `< 20 MB`) with **`0` CVEs** in Artifact Analysis, SLSA Build Level 3 provenance, and SPDX 2.3 SBOM; rolled out `release-fe-2b7021d7-6673-4995-bf2e-fd4b6821e7c1` (`mxt78i93`) to `100%` across `fe-dev`, `fe-staging`, and `fe-prod` (`25% -> 50% -> 100%` verified canary) and confirmed `6/6` frontend checks plus Zero-Trust OIDC `HTTP 200` `/api/v1/model-router` across all three environments. |
| **2026-12-11** | `refactor/backend-service-names` (`release-v3-52350312-r5`, `release-fe-36f34d45`) | Symmetrical backend rename and Zero-Trust IAM | Renamed Cloud Run backend services to `conductor-v3-backend-{dev,staging,prod}` matching `conductor-v3-frontend-{dev,staging,prod}` with zero downtime; moved Revision-only `run.googleapis.com/identity-*` annotations off top-level `kind: Service` metadata; enforced Zero-Trust IAM on all three backend services (`0` `allUsers` bindings, `HTTP 403` to unauthenticated direct callers); added [`infra/frontend/40-refresh-oidc-token.sh`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/infra/frontend/40-refresh-oidc-token.sh) (`+8.3 KB`, `18.71 MB` total `< 20 MB`) for automatic `X-Serverless-Authorization` OIDC injection in Nginx and `iamcredentials:generateIdToken` fallback in [`infra/cloudrun/verify_cloudrun_v3.sh`](file:///usr/local/google/home/averyn/agentdemos/rficonductorv2/infra/cloudrun/verify_cloudrun_v3.sh); updated App Hub `conductor-app`, retired `conductor-v3-{dev,staging,prod}`, and passed `43/43` post-retirement live Zero-Trust checks (`TTFB 28 ms`, `WASM boot 1.81 s`). |
| **2026-12-11** | `5c8608a` (`8d09e10`, `92a0b19`, PR #2) | Production audit remediation (all 9 P0–P2 items) | Added Go BFF `jump_to_phase`, `resume_workspace`, `invoke_narrative_strategy` (with A2UI 1.0 `Table` compilation), and `AgentEngine` ad-hoc chat synthesis; fixed `PlutoGrid` `9,840.0%` formatting (`formatConfidencePercent`) and `PlutoGridStateManager.setFilter` tab filtering; separated `A2UIField.placeholder` from `defaultValue`; wired **Create New Workspace**, **Saved Artifacts**, and **Export Cryptographic Audit Bundle**; made `WorkspaceHeader` responsive at `768px` and equalized Governance Radar KPI card heights; repeated COOP/COEP headers across Nginx static locations (`crossOriginIsolated: true`); added `favicon.ico`, `favicon.png`, `manifest.json`, and PWA icons (un-ignored in `.gcloudignore`); namespaced frontend Cloud Deploy targets to `fe-dev`/`fe-staging`/`fe-prod`; renamed Phase 7 to `Primary Publication`; updated `VERTEX_AI_MODEL` to `gemini-4-hydrogen`; promoted `release-v3-cb12ee6f` and `release-fe-d10a6e9e` to `100%` production (`42/42` live Playwright and API checks passing). |
| **2026-12-10** | `fde1402` (`9f27282`..`93dbcd6`, PR #1) | Model router, A2UI 1.0, security, and toolchains | Introduced centralized 15-role Gemini 4 `ModelRouter` (`standard` and `long_ga_only`) and unified `google-genai` SDK adapter; unified Conductor v2 and v3 on official **A2UI 1.0** (`/api/v1/a2ui/v1/action`, `/api/v1/a2ui/v1/catalog`) and **A2A JSON-RPC** (`/api/v1/a2a`); hardened Cloud IAP JWT verification, fail-closed production guardrails, full-payload HMAC-SHA256 attestations, Go BFF `10 MiB` proxy bounds and `4xx` propagation, and web `Row` cycle guards; upgraded toolchains to **Go `1.27.5`**, **Flutter `3.50.2`**, and **Dart `3.14.2`** on SHA-256-verified `debian:bookworm-slim`; added Cloud Run `agent-identity` annotations on frontend manifests and dynamic `python3` lookup in `skaffold-v3.yaml`. |
| **2026-10-26** | `eb58ee3` (`r7`) | Journey UX and `gemini-3.8-flash` | Upgraded legacy model defaults to `gemini-3.8-flash`, wired Phase 1 through 4 sub-agents, added interactive 7-phase navigation pills, `Table` rendering, one-click session resumption, and `READ_ONLY_EXECUTIVE` workspace RBAC. |
| **2026-09-09** | `c7337b3`..`c8ba342` (`ADR-01`..`ADR-12`) | Conductor v3 decoupling and governance | Introduced decoupled Go BFF on Cloud Run, Flutter WASM frontend (`< 20 MB`), Go ADK v2 on Vertex AI Agent Engine via Agent Platform Gateway, Syft SPDX 2.3 SBOMs, Binary Authorization, production canary evaluation hooks, and Cloud Workstations sovereign Git delivery. |
| **2026-08-24** | Initial baseline | Conductor v2 foundation | Launched FastAPI 7-phase orchestration, Cloud SQL PostgreSQL 16 + `pgvector` HNSW RAG, group-based workspace tenancy, Terraform demo sandboxes, and initial Cloud Build + Cloud Deploy pipeline. |
