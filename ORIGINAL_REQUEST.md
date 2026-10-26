# Original User Request

## Initial Request — 2026-09-17T21:34:23Z

Requested team: Full multi-agent team

Act as a Senior Outbound Product Manager (OPM) providing strategic input on the Google Cloud Agentic Software Development Lifecycle (ASDLC) North Star Document (`https://docs.google.com/document/d/13JZApwvymQxAEf-uF2azmmAy086poc_AlKc5rHTQ7IU/edit?usp=sharing`). Synthesize competitive positioning against Harness (`https://www.harness.io/why-harness`) and Anthropic (`https://academy.claude.com/courses/ai-native-sdlc-playbook`), incorporate Nate Avery's field observations from attending the Harness `{unscripted}` Conference in Boston (`1a0afd89a5afeb7b` / `https://mail.google.com/mail/u/0/#inbox/FMfcgzQhWTpvWhZTtGJlvxckDKnxSJnD`), and publish a Google Docs-formatted strategic insight document directly in the user's Google Drive analyzing where Google Cloud currently offers differentiation and where we can supply new value to customers during **software deployment**, complete with copy-pasteable redline additions mapped to the North Star Doc.

Working directory: /usr/local/google/home/averyn/agentdemos/rficonductorv2
Integrity mode: development

Reference Material & Pre-Extracted Corpus:
- Local Pre-Extracted Research Corpus (contains full text of all 4 sources + all 22 inline reviewer comments): `/usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/asdlc_north_star_research/reference_corpus.md`
- ASDLC North Star Google Doc ID: `13JZApwvymQxAEf-uF2azmmAy086poc_AlKc5rHTQ7IU`
- Unscripted Conference Boston Email Message ID: `1a0afd89a5afeb7b` (`FMfcgzQhWTpvWhZTtGJlvxckDKnxSJnD`)
- Mandatory Writing Style Skill: `/usr/local/google/home/averyn/.gemini/config/skills/google-writing-style-and-tone/SKILL.md`

## Requirements

### R1. Senior OPM Strategic Analysis of Software Deployment Differentiation ("Where We Differentiate Today" vs. "Where We Can Supply New Value")
Produce a comprehensive Senior OPM strategic analysis grounded in all four primary sources (`13JZApwvymQxAEf-uF2azmmAy086poc_AlKc5rHTQ7IU` + its 22 inline comments, the Unscripted Boston conference notes, Harness AI, and Anthropic's AI-Native SDLC Playbook) covering:
1. **The Deployment & Governance Bottleneck (Why Code Velocity != Delivery Velocity)**:
   - Address the enterprise maturity asymmetry observed at `{unscripted}` Boston: **Software Writing is at L3, Deployment is at L2, and Security is at L1** (regulated enterprises like banks are at L1 striving for L2).
   - Explain why the primary barrier to L3 deployment is **risk, human accountability, and organizational coordination** (Change Advisory Boards scheduling around network maintenance windows, storage upgrades, server patching, and holiday freezes; small batch discipline; finishing vs. starting).
   - Address why security leaders require deterministic SAST/SCA alongside LLMs (citing Harness's own `{unscripted}` research showing LLM vulnerability scanning varies in results, duration, and cost across identical runs, plus the risk of an agent writing 2,000 lines to fix a 4-line vulnerability).
2. **Where Google Cloud Differentiates Today During Software Deployment**:
   - **Cloud Deploy as the Enterprise Progressive Delivery & Verification Engine**: Position **Cloud Deploy** as the centerpiece of deployment orchestration (currently missing from the North Star Doc), highlighting customer-defined verification (`verifyJob` / `postdeployJob`), multi-environment promotion (`Dev -> Stage -> Prod`), rapid rollback, and policy guardrails such as deployment freeze windows (Black Friday / maintenance windows).
   - **Closing the SBOM-to-Production & Ownership Gap (`App Hub` + `Artifact Analysis` + `Wiz`)**: Solve the industry's #1 unsolved pain point identified at `{unscripted}` ("a tie between the SBOM and what's running in production") by mapping live container digests, SBOMs, and zero-day vulnerabilities directly to running services and **application owners via App Hub**, routing actionable update recommendations into PRs or enterprise Change / Incident Management systems (`Crawl -> Walk -> Run` approval automation).
   - **Guardrailed Golden Paths & Supply Chain Integrity (`Application Design Center (ADC)` + `Artifact Registry` + `Assured OSS`)**: Enable platform teams to give humans and agents "the freedom to operate through guardrails" (preventing agents from spinning up unapproved database types via ADC templates, and blocking dependency confusion/typosquatting via AOSS and Artifact Registry).
   - **Deterministic Gatekeeping + Multi-Runtime Hosting (`Binary Authorization`, `SCC Audit Manager`, `Cloud Run`, `Agent Engine`, `GKE`)**: Enforce cryptographic source-to-production admission via Binary Authorization, continuous compliance drift monitoring via **SCC Audit Manager** (NIST 800-53, SOC 2, PCI, FedRAMP), and support for heterogeneous runtimes including **GKE** (`vLLM` + `ADK`), **Cloud Run**, and **Vertex AI Agent Engine (GEAP)**.
3. **Where Google Cloud Can Supply Next-Generation Deployment Value ("Blue Sky" & Roadmap Differentiation)**:
   - **Ephemeral Full-Stack Multi-Tier Replica Environments for Patch & Upgrade Validation**: Define the long-term North Star capability to spin up ephemeral, full-environment replicas (Frontend, Backend, Databases) via ADC/Cloud Deploy to run end-to-end regression and database I/O impact tests (e.g., validating that an SRE bot adding a missing DB index won't lock up production DB I/O, or safely testing zero-day patches and Java/.NET version upgrades on 20-year-old legacy apps where packages are pinned).
   - **Application-Context-Aware Security & Deployment Review Agents + MCP Governance**: Equip security and PR review agents with whole-application context (App Hub + live runtime topology) and governed MCP registries so outdated/bad context cannot multiply bad code across the enterprise.
   - **Expanded ASDLC Value & Citizen-Developer Telemetry**: Supplement DORA, SPACE, and token ROI metrics with enterprise outcome metrics: number of experiments authored, number of apps/agents created by citizen developers, ownership traceability back to senior domain experts, and production adoption/usage rates.

### R2. Competitive Teardown & Positioning Matrix (Google Cloud vs. Harness AI vs. Anthropic)
Include a structured OPM competitive matrix and strategic teardown comparing Google Cloud against:
- **Anthropic (`The AI-Native SDLC Playbook`)**: Analyzes their 6-stage Markdown artifact loop (`intent.md`, `spec.md`, `plan.md`, `CLAUDE.md`, `Skills`, CLI `hooks` as approval gates, continuous evals in CI). Highlights that Anthropic's playbook stops at the Git repository and developer CLI boundary — lacking an enterprise deployment orchestrator, CAB/freeze-window scheduling, App Hub ownership topology, SBOM-to-runtime mapping, cryptographic cluster admission, and full-stack replica testing.
- **Harness (`Harness AI — Make It Safe to Ship Fast`)**: Analyzes their Software Delivery Knowledge Graph, 15+ Expert Agents, governed Worker Agents, and ML Continuous Verification. Highlights how Google Cloud differentiates as the **first-party cloud runtime, identity, and security fabric** (owning Cloud Run, GKE, Agent Engine, IAM Agent Identity, App Hub, Binary Authorization, SCC Audit Manager, and Wiz integration) while still welcoming Harness/Cursor/Claude Code as open ecosystem partners via Developer Connect and MCP.

### R3. Actionable Redline & Section-by-Section Update Guide for the ASDLC North Star Document
Include a dedicated section containing **copy-pasteable redline text blocks and table rows** mapped directly to the sections and all 22 inline reviewer comments (`[^1]` through `[^22]`) of the ASDLC North Star Doc (`13JZApwvymQxAEf-uF2azmmAy086poc_AlKc5rHTQ7IU`), so the authors can immediately merge the software deployment, Cloud Deploy, App Hub, ADC, GKE, Wiz, Code Review, and SCC Audit Manager updates into the master doc.

### R4. Google Drive Document Publication & Mandatory Google Writing Style Compliance
1. Create and format a brand-new Google Doc in the user's Google Drive using the `workspace` MCP server (`create_document` / `update_document` / `replace_paragraph`), and save the complete Markdown master copy to `/usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/asdlc_north_star_research/ASDLC_Software_Deployment_Differentiation_OPM_Brief.md`.
2. Strictly follow `/usr/local/google/home/averyn/.gemini/config/skills/google-writing-style-and-tone/SKILL.md`:
   - Voice: Helpful, Human, Clear, Optimistic; Smart Brevity structure (*Headline*, *What's new*, *Why it matters*); sentences crisp and targeted under 15–20 words where practical.
   - Mechanics: AP style, mandatory serial (Oxford) commas, spaced en dashes (` – `), and sentence-style capitalization for headings.
   - Terminology: Strictly zero ableist or imprecise terms (use *guide/overview* instead of *walkthrough*, *all along the way* instead of *every step of the way*, *built-in* instead of *native*, *top-level* instead of *first-class citizen*, *allowlist/blocklist*, *primary/secondary*, *turning point* instead of *tipping point*, *legacy* instead of *grandfathered in*, and never hyperlink *"here"*).

## Acceptance Criteria

### Deliverable & Content Verification
- [ ] A live Google Doc is created in the user's Google Drive via the `workspace` MCP server, and verified by calling `read_document` on the newly created `doc_id` to confirm all sections (Executive Summary, Unscripted Boston Field Insights, Software Deployment Differentiation Today & Tomorrow, Competitive Matrix vs. Harness & Anthropic, and North Star Redline Additions) are present and properly formatted.
- [ ] The local Markdown deliverable exists at `/usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/asdlc_north_star_research/ASDLC_Software_Deployment_Differentiation_OPM_Brief.md` and is verified by a Python verification test script (`tests/test_asdlc_opm_deliverable.py`) asserting coverage of all 4 sources, all key `{unscripted}` Boston themes, and all North Star gaps (`Cloud Deploy`, `App Hub`, `Application Design Center`, `Assured OSS`, `Binary Authorization`, `SCC Audit Manager`, `Wiz`, `GKE`, `Code Review`, `Crawl -> Walk -> Run`, and `full-stack replica testing`).

### Style & Tone Verification
- [ ] Programmatic verification (`tests/test_asdlc_opm_deliverable.py`) confirms 0 occurrences of forbidden terms from the Google Writing Style and Tone invariant (`walkthrough`, `every step of the way`, `first-class citizen`, `master/slave`, `whitelist/blacklist`, `grandfathered`, `drink the kool-aid`, `tipping point`, `no can do`, or `click here`).


## Follow-up — 2026-09-30T22:32:18Z

Wire the Agent Platform Agent Gateway (`conductor-v3-ingress-gateway`) into the decoupled RFI Conductor v3 application using Option A (Frontend → Go Backend → Agent Gateway → Vertex AI Agent Engine), integrate Agent Gateway deployment and verification into the CI/CD pipelines, verify via local test suites and live Cloud Build / Cloud Deploy releases in `riccardo-blog-test-v1`, and synchronize the architecture 1-pager and Google Doc.

Working directory: /usr/local/google/home/averyn/agentdemos/rficonductorv2
Integrity mode: development

## Requirements

### R1. Backend-to-Agent Gateway Runtime Wiring (Option A)
Configure the headless Go Backend (`conductor-v3`) so that agent reasoning requests (`/query`, `/streamQuery`, `/getAgentCard`, and `/api/v1/agent-engine/*`) route outbound through the Agent Platform Agent Gateway (`AGENT_ENGINE_ENDPOINT_URL`) when configured, while preserving graceful fallback to embedded reasoning if the remote endpoint is unreachable. Keep database CRUD and `pgvector` RAG endpoints (`/api/v1/workspaces`, `/api/v1/artifacts`, `/api/v1/export`) served directly by the Go Backend, and keep the decoupled Frontend container (`conductor-v3-frontend`) proxying `/api/` to the Go Backend.

### R2. Agent Gateway Route Alignment Across Environments
Update the Agent Gateway routing configuration (`infra/gateway/route_rules.yaml` and gateway deployment/verification scripts) to replace the legacy Reasoning Engine ID (`5851800444384313344`) with the active Go ADK Reasoning Engine IDs (`7652483831332601856` for `dev`, `313868238532378624` for `staging`, and `1423301859237429248` for `prod`).

### R3. CI/CD Pipeline Integration and Live Release Execution
Integrate Agent Gateway provisioning (`infra/gateway/deploy_gateway.py`) and the 7-point post-deployment governance prober (`infra/gateway/verify_gateway.py`) into the Vertex AI Agent Engine delivery pipeline (`cloudbuild-agent-engine.yaml`, `clouddeploy-agent-engine.yaml`, and `infra/agent_engine/skaffold-agent-engine.yaml`), propagate `AGENT_ENGINE_ENDPOINT_URL` across the Cloud Run Backend manifests (`infra/cloudrun/service-v3.yaml.template` and `clouddeploy-v3.yaml`), and trigger live Cloud Build / Cloud Deploy releases in project `riccardo-blog-test-v1` (`us-central1`) to verify end-to-end progression.

### R4. Architecture 1-Pager and Google Doc Synchronization
Update the repository 1-pager (`docs/DEV2PROD_PIPELINE_ONE_PAGER.md`), the user-facing 1-pager artifact, the local Word export (`docs/DEV2PROD_PIPELINE_ONE_PAGER.docx`), and the live Pageless Google Doc (`1Z3hvPhUVAhWR29hnoCC6Jyq0r4Xfj3svz-xA_mNqqvg`) to document Option A's end-to-end runtime and CI/CD architecture, following the Google Writing Style and Tone Guide.

### R5. Controlled Cloud & Workspace Infrastructure Constraints
Scope all Google Cloud operations strictly to project `riccardo-blog-test-v1` in region `us-central1` using existing Artifact Registry repositories (`conductor-repo`), Cloud Deploy pipelines (`conductor-v3-frontend-pipeline`, `conductor-v3-pipeline`, and `conductor-agent-engine-pipeline`), and Reasoning Engines (`7652483831332601856`, `313868238532378624`, `1423301859237429248`). For Google Docs updates, modify existing document `1Z3hvPhUVAhWR29hnoCC6Jyq0r4Xfj3svz-xA_mNqqvg` via `/google/bin/releases/gemini-agents-gdocs/gdocs` rather than creating duplicate documents.

## Verification Resources

- Go backend unit and integration tests: `cd backend && go test -mod=vendor -v ./...`
- Agent Gateway deployment validator and 7-point prober: `python3 infra/gateway/deploy_gateway.py --validate-only` and `python3 infra/gateway/verify_gateway.py`
- Repository CI/CD, container, SBOM, and gateway integration suites: `pytest tests/test_agent_gateway_integration.py tests/test_v3_container_and_pipeline.py tests/test_frontend_pipeline_and_automations.py tests/test_frontend_governance.py tests/test_ci_cd_pipeline_configurations.py tests/test_cloudbuild_sbom_conformance.py tests/test_agent_engine_verification.py -v`

## Acceptance Criteria

### Runtime & Gateway Routing
- [ ] `cd backend && go test -mod=vendor -v ./...` passes with 100% pass rate, including unit tests covering `AGENT_ENGINE_ENDPOINT_URL` configuration and outbound routing through the Agent Gateway with fallback.
- [ ] `infra/gateway/route_rules.yaml` references active Reasoning Engine ID `1423301859237429248` (and supports environment-specific overrides for `dev` and `staging`), and `python3 infra/gateway/deploy_gateway.py --validate-only` exits `0`.

### CI/CD Pipeline & Live GCP Verification
- [ ] `skaffold-agent-engine.yaml` executes Agent Gateway deployment (`deploy_gateway.py`) and 7-point verification (`verify_gateway.py`) alongside Reasoning Engine verification (`verify_agent_engine.go`).
- [ ] `pytest tests/test_agent_gateway_integration.py tests/test_v3_container_and_pipeline.py tests/test_frontend_pipeline_and_automations.py tests/test_frontend_governance.py tests/test_ci_cd_pipeline_configurations.py tests/test_cloudbuild_sbom_conformance.py tests/test_agent_engine_verification.py -v` passes with zero regressions.
- [ ] Live Cloud Build / Cloud Deploy releases are triggered in `riccardo-blog-test-v1` (`us-central1`) and verified against the target endpoints.

### Documentation Deliverables
- [ ] `docs/DEV2PROD_PIPELINE_ONE_PAGER.md`, `docs/DEV2PROD_PIPELINE_ONE_PAGER.docx`, and Google Doc `1Z3hvPhUVAhWR29hnoCC6Jyq0r4Xfj3svz-xA_mNqqvg` are updated and synchronized with Option A's architecture and diagram.

## Follow-up — 2026-10-01T02:04:56Z

This is a single self-contained fix; keep it small and focused. Expand the RFI Conductor Dev2Prod Pipeline 1-Pager (`docs/DEV2PROD_PIPELINE_ONE_PAGER.md`, `.docx`, user-facing artifact `/usr/local/google/home/averyn/.gemini/jetski/brain/628981e3-23d7-432a-b87c-34a1eacc04af/rficonductor_pipeline_one_pager.md`, and live Google Doc `1Z3hvPhUVAhWR29hnoCC6Jyq0r4Xfj3svz-xA_mNqqvg`) and visual diagrams to cover Cloud Workstations, Sandboxes, Developer Connect repository connectivity, and Jetski's inner-loop and outer-loop role as an agent across the pipeline.

Working directory: /usr/local/google/home/averyn/agentdemos/rficonductorv2
Integrity mode: development

## Requirements

### R1. Cloud Workstations & Developer Connect Repository Connectivity
Add a dedicated section to the 1-pager detailing the secure developer inception and source connectivity architecture from `infra/workstations/` and `infra/triggers/`:
- **Cloud Workstations (`conductor-v3-workstation-cluster` & `conductor-v3-dev-workstation`)**: Private GKE-backed cluster (`enablePrivateEndpoint: true`, `disablePublicIpAddresses: true`), `e2-standard-16` hosts, CMEK encryption (`workstation-cmek`), VPC Service Controls (`telecom_perimeter`), and 3GPP Release 18 compliance (`provision_demo_workstation.sh` / `teardown_demo_workstation.sh`).
- **Developer Connect Repository Connectivity**: How commits push from Cloud Workstations through the 2nd-generation Google Cloud Developer Connect link (`projects/riccardo-blog-test-v1/locations/us-east4/connections/github-testing-02/gitRepositoryLinks/nateaveryg-analyst-response-conductor`) into path-isolated Cloud Build triggers (`conductor-v3-frontend-ci-trigger.yaml` for `frontend/**`, `conductor-v3-ci-trigger.yaml` for `backend/**`, and `cloudbuild-agent-engine.yaml` for `app/agent_engine_go/**`).

### R2. Dual-Layer Sandbox Architecture (Pre-Production & Canary Evaluation)
Document both sandbox layers in the 1-pager:
- **Ephemeral Full-Stack Demo & Replica Sandboxes (`infra/terraform/demo_sandboxes/`)**: Terraform-provisioned isolated environments (`google_cloud_run_v2_service`, GKE Autopilot mesh, SLSA Level 3 immutable Artifact Registry, and Workload Identity Pool) validated via `test_and_deploy_sandboxes.sh` before production rollout.
- **In-Pipeline Canary Evaluation Sandbox (`SANDBOX_MODE="true"` / `--sandbox`)**: Isolated sandbox mode in `skaffold-v3.yaml` and `scripts/evaluate_production_agent.py` that evaluates groundedness (`>= 0.80`), hallucination rate (`<= 0.05`), and tool-call accuracy (`>= 0.90`) against `data/golden_eval_dataset.json` during `canary-25` and `canary-50` phases without mutating production tenant workspaces.

### R3. Jetski (Antigravity) Across the Inner-Loop and Outer-Loop Pipeline
Detail how **Jetski** (running inside `dev-workstation:latest` with `ANTIGRAVITY_ENABLED: "true"`) participates across both loops of the Agentic SDLC:
- **Inner-Loop (Cloud Workstation + Antigravity IDE)**: Interactive pair programming, 16-thread repository indexing, multi-agent task decomposition (`/teamwork-preview`), and hermetic local sandbox and test verification (`go test`, `pytest`, Playwright red-team UI agents).
- **Outer-Loop (CI/CD Orchestration, Canary Verification & Live Remediation)**: Authoring and validating Skaffold/Cloud Deploy/Gateway manifests, pushing through Developer Connect to trigger Cloud Build and Cloud Deploy pipelines, executing post-deploy smoke/DLP/gateway probes (`verify_frontend.py`, `verify_cloudrun_v3.sh`, `verify_gateway.py`, `verify_agent_engine.go`), and autonomously diagnosing or remediating rollout regressions.

### R4. Nano Banana Diagram, 1-Pager, `.docx`, and Google Doc Synchronization
Generate a new Nano Banana architecture diagram (`docs/images/workstation_jetski_sandbox_pipeline_diagram.jpg` and artifact copy) illustrating the end-to-end flow from Cloud Workstations + Jetski (`inner-loop`) → Developer Connect → Path-Isolated CI/CD Pipelines + Sandboxes (`outer-loop`); embed it alongside a matching Mermaid diagram in `docs/DEV2PROD_PIPELINE_ONE_PAGER.md` and `/usr/local/google/home/averyn/.gemini/jetski/brain/628981e3-23d7-432a-b87c-34a1eacc04af/rficonductor_pipeline_one_pager.md`; and update `docs/DEV2PROD_PIPELINE_ONE_PAGER.docx` and existing Pageless Google Doc `1Z3hvPhUVAhWR29hnoCC6Jyq0r4Xfj3svz-xA_mNqqvg` in place via `/google/bin/releases/gemini-agents-gdocs/gdocs` following the Google Writing Style and Tone Guide.

## Verification Resources

- Workstation and sandbox test suites: `pytest tests/test_workstation_inception.py tests/test_terraform_demo_sandboxes.py -v`
- Pipeline, container, and trigger suites: `pytest tests/test_v3_container_and_pipeline.py tests/test_frontend_pipeline_and_automations.py tests/test_ci_cd_pipeline_configurations.py -v`

## Acceptance Criteria

### Documentation, Diagram & Test Verification
- [ ] A new Nano Banana diagram (`docs/images/workstation_jetski_sandbox_pipeline_diagram.jpg`) is generated and embedded in `docs/DEV2PROD_PIPELINE_ONE_PAGER.md`, `/usr/local/google/home/averyn/.gemini/jetski/brain/628981e3-23d7-432a-b87c-34a1eacc04af/rficonductor_pipeline_one_pager.md`, `docs/DEV2PROD_PIPELINE_ONE_PAGER.docx`, and Google Doc `1Z3hvPhUVAhWR29hnoCC6Jyq0r4Xfj3svz-xA_mNqqvg`.
- [ ] The 1-pager explicitly covers Cloud Workstations (`workstation-cluster.yaml`, `workstation-config.yaml`), Sandboxes (`infra/terraform/demo_sandboxes/` and `--sandbox` canary evaluation), Developer Connect repository connectivity (`gitRepositoryLinks/nateaveryg-analyst-response-conductor`), and Jetski's inner-loop and outer-loop roles.
- [ ] `pytest tests/test_workstation_inception.py tests/test_terraform_demo_sandboxes.py tests/test_v3_container_and_pipeline.py tests/test_frontend_pipeline_and_automations.py tests/test_ci_cd_pipeline_configurations.py -v` passes with 100% pass rate (including assertions verifying the new 1-pager sections and diagram exist).

## Follow-up — 2026-10-01T04:39:45Z

Create a brand-new, 13-slide narrative-driven Google Slides presentation (`Build -> Deploy -> Operate`) styled with the **Google Enterprise Light Theme** (`#FFFFFF` canvas, 4-color Google header bar, modular cards, and embedded Nano Banana visual diagrams) that guides an audience through the end-to-end development, progressive deployment, and enterprise operation of **RFI Conductor v3**, grounding every phase in user personas, Critical User Journeys (CUJs), Google Cloud + Wiz + Agent Governance technologies, and structured speaker notes. Keep the existing technical pipeline deck (`1EXtNoj3Hp9G2WlBH3dkTaLmc8Jb9cZdpDkH3KpLBg3Q`) untouched.

Working directory: /usr/local/google/home/averyn/agentdemos/rficonductorv2
Integrity mode: development

## Requirements

### R1. Narrative Arc, Personas, and Critical User Journeys (`Build -> Deploy -> Operate` across 13 Slides)
Create a brand-new Google Slides presentation via `/google/bin/releases/gemini-agents-gslides/gslides mutate create` titled **"Paved Roads for the Agentic Enterprise: The Build, Deploy, and Operate Story of RFI Conductor v3"** (13 slides, Slide 0 through Slide 12) anchored in the personas from *Hardened SDLC in an Agentic World* (`13JZApwvymQxAEf-uF2azmmAy086poc_AlKc5rHTQ7IU` and `docs/asdlc_north_star_research/ASDLC_Software_Deployment_Differentiation_OPM_Brief.md`) and the RFI Conductor v3 architecture (`docs/DEV2PROD_PIPELINE_ONE_PAGER.md`):

1. **Slide 0 – Title Slide (`AGENTIC SDLC EXECUTIVE NARRATIVE`)**:
   - Title: *Paved Roads for the Agentic Enterprise: Build, Deploy, and Operate at Peak Velocity*
   - Subtitle: *How shift-left and shift-down guardrails empower developers, platform teams, and autonomous agents on Google Cloud*
   - 4 Metadata Cards: **Reference App** (`RFI Conductor v3`), **Lifecycle Arc** (`Build -> Deploy -> Operate`), **Core Pillars** (`Google Cloud + Wiz + GEAP`), **Compliance Posture** (`SLSA L3, NIST 800-53, 3GPP Rel 18`).
2. **Slide 1 – The Story Hook: The Autonomy Maturity Gap & Freedom Through Guardrails**:
   - Narrative: Enterprise AI adoption is asymmetric (`Software Writing at L3` vs. `Deployment at L2` vs. `Security at L1`). Code generation speed does not equal delivery speed unless enterprises clear bottlenecks with paved roads where *"the freedom to operate comes from having guardrails."*
   - Visual: Embedded Nano Banana diagram (`docs/images/slide_act0_maturity_gap_paved_road.jpg`) + summary cards contrasting unguarded velocity vs. Google Cloud's hardened Dev2Prod paved road.
3. **Slide 2 – Meet the Cast: Enterprise Personas, Needs & Critical User Journeys (CUJs)**:
   - 4 Persona Cards mapped from *Hardened SDLC in an Agentic World*:
     1. **Maya (AI-Oriented Developer)**: Uses **Cloud Workstations** & **Jetski (`ANTIGRAVITY_ENABLED: true`)**. Needs peak inner-loop speed to build RFI Conductor v3 without credential friction or infrastructure guesswork.
     2. **Alex & Priya (Platform Engineer & Security Governor)**: Use **ADC**, **Cloud Deploy**, **Wiz**, **App Hub**, and **SCC Audit Manager**. Need shift-left and shift-down guardrails so non-deterministic code, hallucinated packages, or unapproved databases never reach production.
     3. **Jetski & Conductor Agent (Autonomous Software & SRE Agents)**: Operate across inner-loop pair programming (`agy -i`, `/teamwork-preview`) and outer-loop CI/CD probers under **`Crawl -> Walk -> Run` CAB governance**.
     4. **Elena (Business / Domain Owner & Citizen Builder)**: Uses conversational building & **App Hub**. Needs grounded answers (`>= 0.80`), zero PII leaks, and 100% owner traceability.
4. **Slide 3 – End-to-End CUJ & Technology Map (`Build -> Deploy -> Operate`)**:
   - Process map overview connecting all 6 CUJs across **Phase 1: Build** (CUJ 1 Inner-Loop Authoring, CUJ 2 Pre-Artifact Security & Wiz Review), **Phase 2: Deploy** (CUJ 3 Decoupled Multi-Track Delivery & Sandboxes, CUJ 4 Agentic Verification & Binary Authorization), and **Phase 3: Operate** (CUJ 5 Observability & Agent Governance, CUJ 6 App Hub Ownership & SCC Compliance) with their exact Google Cloud products.
5. **Slide 4 – BUILD (CUJ 1): Sovereign Inner-Loop Velocity & Shift-Down Sandboxes**:
   - Story: Maya starts her morning writing a new RFI Conductor reasoning feature. Instead of wrestling with local laptops or exposed API keys, she opens her private **Cloud Workstation (`conductor-v3-dev-workstation`, `e2-standard-16`)** inside a **VPC Service Controls (`telecom_perimeter`)** and **CMEK** boundary (`3GPP_RELEASE_18`).
   - Guardrails in action: **Application Design Center (ADC)** golden-path templates pre-approve Cloud SQL `pgvector` and block shadow databases; **Assured Open Source Software (AOSS)** and **Artifact Registry** block dependency confusion and hallucinated packages; **Jetski** runs 16-thread indexing, `/teamwork-preview`, `go test`, `pytest`, and Playwright red-team checks locally.
   - Visual: Embedded Nano Banana diagram (`docs/images/workstation_jetski_sandbox_pipeline_diagram.jpg` or custom Phase 1 inner-loop visual).
6. **Slide 5 – BUILD (CUJ 2): Multi-Level Pre-Artifact Security Review with Wiz & Deterministic SAST/SCA**:
   - Story: Maya commits her code via **2nd-Gen Developer Connect (`gitRepositoryLinks/nateaveryg-analyst-response-conductor`)** with zero PATs on disk. Before a container image ever reaches **Artifact Registry**, Priya's shift-left security gates inspect every layer in **Cloud Build Private Worker Pools**.
   - Guardrails in action:
     - **Wiz Code-to-Cloud & Multi-Level Review**: Catches IaC misconfigurations, exposed secrets, vulnerability attack paths, and container layer risks before registry push.
     - **Deterministic SAST/SCA + Whole-App Context Review**: Pairs repeatable **Artifact Analysis** and **Cyber Flash** scans with **Gemini Code Assist** + **App Hub** topology context (preventing 2,000-line agent over-fixes for 4-line bugs).
     - **Hermetic Packaging & SBOMs**: Enforces `< 20 MB` Nginx Alpine Frontend (`13.56 MB` actual), Distroless non-root Go 1.24 Backend, and in-pipeline **Syft SPDX 2.3 SBOM** generation (`sbom.spdx.json`).
   - Visual: Embedded Nano Banana diagram (`docs/images/slide_act1_wiz_shift_left_build.jpg`).
7. **Slide 6 – DEPLOY (CUJ 3): Decoupled Multi-Track Progressive Delivery & Full-Stack Sandboxes**:
   - Story: Why should a CSS button tweak risk rolling back database connection pools or AI reasoning engines? Alex architects **Build Once, Deploy Everywhere** across three decoupled **Google Cloud Deploy** pipelines (`conductor-v3-frontend-pipeline`, `conductor-v3-pipeline`, and `conductor-agent-engine-pipeline`).
   - Guardrails in action: Path-isolated CI triggers (`frontend/**`, `backend/**`, `app/agent_engine_go/**`); **Layer 1 Ephemeral Full-Stack Terraform Sandboxes (`infra/terraform/demo_sandboxes/`)** spinning up Cloud Run v2, GKE Autopilot, and databases to regression-test patches and upgrades before production rollout.
   - Visual: Embedded Nano Banana diagram (`docs/images/cloud_run_pipeline_diagram.jpg`).
8. **Slide 7 – DEPLOY (CUJ 4A): Agentic Verification Probers & In-Pipeline Canary Evaluation Sandbox**:
   - Story: As release `v3.3.1` promotes across `dev -> staging -> prod`, **Cloud Deploy** never trusts a blind container start. At every phase (`canary-25% -> 50% -> 100%`), isolated **Skaffold `verifyJob`** containers and **Jetski** outer-loop probers interrogate the live endpoints.
   - Guardrails in action:
     - **Track 1A Frontend Prober (`verify_frontend.py`)**: 6-point WASM, MIME, gzip, and SPA contract check.
     - **Track 1B Backend Prober (`verify_cloudrun_v3.sh`) & Layer 2 Canary Sandbox (`evaluate_production_agent.py --sandbox`)**: Enforces `SANDBOX_MODE="true"` (blocking unauthorized file writes, subprocesses, and sockets) while scoring `golden_eval_dataset.json` for **groundedness (`>= 0.80`)**, **hallucination rate (`<= 0.05`)**, and **tool-call accuracy (`>= 0.90`)**.
     - **Track 2 Agent Engine & Gateway Probers (`verify_agent_engine.go` + `verify_gateway.py`)**: Validates in-place Reasoning Engine updates (`7652483831332601856` -> `313868238532378624` -> `1423301859237429248`) and 7-point Gateway governance.
   - Visual: Embedded Nano Banana diagram (`docs/images/agent_engine_pipeline_diagram.jpg`).
9. **Slide 8 – DEPLOY (CUJ 4B): Cryptographic Admission (`Binary Authorization` & `SD Trust`) & CAB Freeze Windows**:
   - Story: How do regulated enterprises move from manual Change Advisory Boards (CABs) to autonomous delivery without losing human accountability?
   - Guardrails in action:
     - **SD Trust & SLSA Build Level 3 + Binary Authorization**: Cryptographically attests build provenance, Syft SBOMs, and verification signatures – blocking any unsigned or unverified image at the Cloud Run, GKE, and Agent Engine admission gate.
     - **`Crawl -> Walk -> Run` CAB Governance & Freeze Windows**: Routes `requireApproval: true` production gates through **ServiceNow / Jira** (*Crawl*), policy-verified co-pilot approvals (*Walk*), and **Eventarc `promoteReleaseRule`** automation (*Run*), while **Cloud Deploy deploy policies** enforce holiday, Black Friday, and network/storage maintenance freeze windows.
   - Visual: Embedded Nano Banana diagram (`docs/images/slide_act2_binauthz_sdtrust_deploy.jpg`).
10. **Slide 9 – OPERATE (CUJ 5A): Runtime Agent Governance – Agent Gateway, Model Armor & SPIFFE Identity**:
    - Story: RFI Conductor v3 is live in production serving enterprise analysts. Elena submits a sensitive telecom RFI containing partner pricing and customer PII. How does the runtime protect the enterprise in real time?
    - Guardrails in action:
      - **Option A Governed Data Plane**: `Frontend -> Go Backend -> Agent Platform Agent Gateway (conductor-v3-ingress-gateway) -> Vertex AI Agent Engine (1423301859237429248)` while keeping Cloud SQL `pgvector` CRUD routes local to the Backend.
      - **Inline Model Armor DLP & Prompt Injection Defense**: Inspects prompts and responses inline (`2000ms` timeout, fail-closed), masking SSNs, emails, and partner pricing before tokens reach the model.
      - **Zero-Trust SPIFFE Agent Identity & Loop Prevention**: Enforces mTLS `spiffe://riccardo-blog-test-v1.svc.id.goog/ns/prod/sa/conductor-agent-sa`, `.cloud.google.com` egress allowlisting, and `X-Governed-By` loop protection.
    - Visual: Embedded Nano Banana diagram (`docs/images/slide_act3_agent_governance_gateway.jpg`).
11. **Slide 10 – OPERATE (CUJ 5B): Full-Fidelity Observability – Distributed Traces, Session Playback & Continuous Eval**:
    - Story: When an agent orchestrates multi-step tool calls across vector search and foundation models, traditional HTTP status codes aren't enough. SREs and domain owners need glass-box visibility into every reasoning step.
    - Guardrails in action:
      - **Distributed Tracing & Session Playback (`Cloud Trace` + `Cloud Logging`)**: Captures end-to-end reasoning trajectories, tool invocations, token latency, and immutable audit trails (`X-Correlation-ID`) for deterministic session playback and forensic debugging.
      - **Continuous Production Model Evaluation (`Vertex AI Evaluation`)**: Continuously samples live trajectories for semantic drift, grounding fidelity (`>= 85%`), and rubric confidence (`0.82–0.98`), triggering automated Cloud Deploy canary rollbacks or breakglass alerts (`verify_breakglass_alerting.py`) if quality degrades.
      - **Expanded ASDLC Telemetry**: Supplements **DORA** and **SPACE** metrics with experiments authored, citizen-developer apps created, and active production adoption rates.
12. **Slide 11 – OPERATE (CUJ 6): Closing the SBOM-to-Production Gap (`App Hub` + `Wiz`) & Continuous Compliance (`SCC`)**:
    - Story: A zero-day CVE breaks at 2:00 AM. In traditional enterprises, security teams scramble in all-hands war rooms because build-time SBOMs don't match what is running in production or who owns it.
    - Guardrails in action:
      - **Live SBOM-to-Owner Reconciliation (`App Hub` + `Artifact Analysis` + `Wiz`)**: Connects live running container digests, SPDX 2.3 SBOMs, and **Wiz** cloud attack-path exposure directly to logical business applications and **accountable application owners in App Hub** – routing targeted patches into ServiceNow/Jira and validating them in ephemeral **ADC** full-stack replicas.
      - **Continuous Compliance Paved Roads (`Security Command Center Audit Manager`)**: Continuously monitors live workloads against **NIST 800-53, SOC 2, PCI-DSS, ISO 42001, FedRAMP, and 3GPP Release 18**, eliminating manual compliance bottlenecks.
    - Visual: Embedded Nano Banana diagram (`docs/images/slide_act3_scc_apphub_wiz_operate.jpg`).
13. **Slide 12 – Executive Summary: The Hardened Agentic SDLC Blueprint**:
    - Synthesizes the complete `Build -> Deploy -> Operate` story across Personas, CUJs, and Google Cloud + Wiz + GEAP technologies, concluding with key quantified outcomes from RFI Conductor v3 (`< 2m` commit-to-dev latency, `13.56 MB` WASM frontend, `< 40ms` Go Distroless cold starts, `100%` SBOM-to-owner traceability, and `VICTORY CONFIRMED` across 580+ automated tests).

### R2. Nano Banana (`generate_image`) Visual Assets
Generate 5 new high-resolution (`16:9` aspect ratio) architectural/story diagrams using `generate_image` (Nano Banana), save them in `docs/images/` (and copy to the artifact directory `/usr/local/google/home/averyn/.gemini/jetski/brain/628981e3-23d7-432a-b87c-34a1eacc04af/`), and embed them on the slides alongside the 3 existing verified pipeline diagrams (`docs/images/workstation_jetski_sandbox_pipeline_diagram.jpg`, `docs/images/cloud_run_pipeline_diagram.jpg`, and `docs/images/agent_engine_pipeline_diagram.jpg`):
1. `docs/images/slide_act0_maturity_gap_paved_road.jpg` (Slide 1: Autonomy Maturity Gap `Write L3 / Deploy L2 / Security L1` bridged by Google Cloud's Guardrailed Paved Road).
2. `docs/images/slide_act1_wiz_shift_left_build.jpg` (Slide 5: Shift-Left & Shift-Down Build Gate with Cloud Workstations, Jetski, ADC, AOSS, Wiz Multi-Level Code Review, and Syft SPDX 2.3 SBOM before Artifact Registry).
3. `docs/images/slide_act2_binauthz_sdtrust_deploy.jpg` (Slide 8: Progressive Delivery, Binary Authorization, SLSA L3 / SD Trust, and `Crawl -> Walk -> Run` CAB Freeze-Window Governance).
4. `docs/images/slide_act3_agent_governance_gateway.jpg` (Slide 9: Option A Runtime Agent Governance with Agent Gateway, Model Armor DLP, SPIFFE mTLS Identity, Cloud Trace Playback, and Continuous Eval).
5. `docs/images/slide_act3_scc_apphub_wiz_operate.jpg` (Slide 11: Closing the SBOM-to-Production Gap with App Hub + Wiz + Artifact Analysis and Continuous Compliance with Security Command Center Audit Manager).

### R3. Google Enterprise Light Theme, Style Invariant & Structured Speaker Notes
- **Google Enterprise Light Theme (`executive-presentations-gslides` & `executive-tech-deck-creator`)**:
  - Canvas background `#FFFFFF`; top 4-color Google accent bar (`#4285F4`, `#EA4335`, `#FBBC05`, `#34A853` across `y=0, height=4pt`); category badge chip top-left/top-right (`#E8F0FE` fill, `#1967D2` bold text); modular content cards (`#F8F9FA` fill, `#DADCE0` border, 3–4pt colored top accent strips); bottom takeaway banner on every content slide (`#E6F4EA` / `#137333` or `#E8F0FE` / `#1967D2`).
  - Zero raw Markdown syntax (`**bold**`) in slide text; minimum `11pt` font size on card body text; separate textboxes for headers vs. body copy to avoid Google Slides multi-line overlap quirks.
- **Google Writing Style & Tone Invariant (`/usr/local/google/home/averyn/.gemini/config/rules/google_writing_style.md`)**:
  - Helpful, Human, Clear, Optimistic voice; Smart Brevity (`<= 15–20` words per sentence); AP Stylebook, serial commas, spaced en dashes (` – `), sentence-case headings.
  - Zero forbidden or ableist terms across both slide text and speaker notes: never use *native* (use *built-in*), *walkthrough* / *walk through* (use *guide* / *overview*), *every step of the way* (use *all along the way*), *first-class citizen* (use *top-level*), *master/slave* (use *primary/secondary*), *whitelist/blacklist* (use *allowlist/blocklist*), *grandfathered* (use *legacy*), *tipping point* (use *turning point*), *click here*, or unspaced em-dashes/double-hyphens (`—` / `--`).
- **Structured Speaker Notes on Every Slide (`speakernotes` skill)**:
  - Inject speaker notes on all 13 slides via `gslides mutate set-notes` using the exact structure validated by `tests/test_slides_adversarial_review.py`:
    - `Main Takeaway: <Single sentence, <= 20 words, ending with a period.>`
    - `Storylines:` followed by **exactly 3** bullets (`• ...`) expanding the persona narrative, CUJ, and Google Cloud tech mapping without repeating slide text verbatim.
    - `Anticipated Q&A:` followed by **2 to 3** `• Q: ...` / `• A: ...` pairs addressing realistic executive, CISO, and platform engineering questions.

## Verification Resources

- Google Slides CLI: `/google/bin/releases/gemini-agents-gslides/gslides`
- Adversarial slide & speaker-notes verifier: Update or parameterize `tests/test_slides_adversarial_review.py` (or add a dedicated test function in `tests/test_slides_adversarial_review.py` that validates the new presentation ID alongside `1EXtNoj3Hp9G2WlBH3dkTaLmc8Jb9cZdpDkH3KpLBg3Q`) to verify all 13 slides pass:
  - `Main Takeaway` present, single sentence, `<= 20` words
  - `Storylines` has exactly 3 bullets
  - `Anticipated Q&A` has 2–3 Q&A pairs
  - Zero Google Writing Style violations across all slide text and speaker notes
- Visual thumbnail inspection: Export PNG thumbnails for all 13 slides using `/google/bin/releases/gemini-agents-gslides/gslides readonly export-thumbnail <NEW_PRES_ID> /tmp/narrative_slide_<N>.png --slide <SLIDE_ID>` and inspect them via `view_file` to confirm zero overlapping text, clean image placement, and crisp visual hierarchy.

## Acceptance Criteria

- [ ] A brand-new 13-slide Google Slides presentation telling the persona-driven `Build -> Deploy -> Operate` story of RFI Conductor v3 is created in Google Enterprise Light Theme, and its editable URL (`https://docs.google.com/presentation/d/<NEW_PRES_ID>/edit`) is returned.
- [ ] All 5 new Nano Banana diagrams (`slide_act0_maturity_gap_paved_road.jpg`, `slide_act1_wiz_shift_left_build.jpg`, `slide_act2_binauthz_sdtrust_deploy.jpg`, `slide_act3_agent_governance_gateway.jpg`, `slide_act3_scc_apphub_wiz_operate.jpg`) are generated via `generate_image`, saved in `docs/images/` (and copied to the artifact directory), and embedded cleanly onto the corresponding slides alongside the existing pipeline diagrams.
- [ ] Every slide (Slides 0–12) has structured speaker notes (`Main Takeaway` single sentence `<= 20` words, 3 `Storylines` bullets, and 2–3 `Anticipated Q&A` pairs) injected into the bottom speaker notes section.
- [ ] PNG thumbnails for all 13 slides are exported via `gslides readonly export-thumbnail` and visually verified via `view_file` with zero text overlap, zero literal Markdown syntax, and clean card/diagram layout.
- [ ] `python3 tests/test_slides_adversarial_review.py` (and `pytest tests/test_slides_adversarial_review.py`) passes with **0 findings / 0 violations** across all 13 slides of the new presentation (while keeping the existing presentation `1EXtNoj3Hp9G2WlBH3dkTaLmc8Jb9cZdpDkH3KpLBg3Q` untouched).

## Follow-up — 2026-10-01T15:58:15Z

Requested team: Full multi-agent team

Create a brand-new **v2 revision** of the **RFI Conductor v3 (`Build -> Deploy -> Operate`)** executive narrative Google Slides presentation cloned from the **[Google Cloud Tech] Slide Deck Template 2025** (`https://docs.google.com/presentation/d/1Pxl5zIjIqpJzCo4Cbe8kSInll2YL3TDXJcuIjzeY-tc/edit?slide=id.g32d0c1d47c3_1_233#slide=id.g32d0c1d47c3_1_233`), replacing dense on-slide text with punchy visual storytelling (`<= 45` words per content slide, `<= 8` words per unpunctuated single-line bullet, large `16:9` diagrams, and product/category icons from template slide `g32d0c1d47c3_1_233`), inserting **4 section divider slides** (*Setup -> Build*, *Build -> Deploy*, *Deploy -> Operate*, and *Operate -> Conclusion*), and moving detailed talking points into structured speaker notes on every slide. Keep both the v1 narrative presentation (`1YDpkTh54REcKUh6JF59r0_oLU2oiuwT2lAgNmNviK3s`) and the technical pipeline presentation (`1EXtNoj3Hp9G2WlBH3dkTaLmc8Jb9cZdpDkH3KpLBg3Q`) untouched.

Working directory: /usr/local/google/home/averyn/agentdemos/rficonductorv2
Integrity mode: development

Reference Material & Skills:
- **Google Cloud Tech 2025 Template Deck**: `1Pxl5zIjIqpJzCo4Cbe8kSInll2YL3TDXJcuIjzeY-tc` (specifically product/category icon library slide `g32d0c1d47c3_1_233` and slides `24–35`, Title layout `g31e1cfab9de_0_59`, Section/Headline layout `g321efb82195_0_12`, Numbered items layout `g31e1cfab9de_0_273`, Big numbers layout `g31e1cfab9de_0_303` / `g31e1cfab9de_0_315`, Bullets with image layout `g31e1cfab9de_0_524`, and Pause/Statement layout `g31e1cfab9de_0_486`).
- **v1 Narrative Presentation (keep untouched as baseline)**: `1YDpkTh54REcKUh6JF59r0_oLU2oiuwT2lAgNmNviK3s` (`scripts/build_narrative_deck.py`)
- **Existing Technical Pipeline Deck (keep untouched)**: `1EXtNoj3Hp9G2WlBH3dkTaLmc8Jb9cZdpDkH3KpLBg3Q`
- **Google Slides & Writing Skills**:
  - `/usr/local/google/home/averyn/.gemini/config/skills/gslides/SKILL.md`
  - `/usr/local/google/home/averyn/.gemini/config/skills/executive-presentations-gslides/SKILL.md`
  - `/usr/local/google/home/averyn/.gemini/config/skills/executive-tech-deck-creator/SKILL.md`
  - `/usr/local/google/home/averyn/.gemini/config/skills/slide-creator/SKILL.md`
  - `/usr/local/google/home/averyn/.gemini/config/skills/slide-designer/SKILL.md`
  - `/usr/local/google/home/averyn/.gemini/config/skills/speakernotes/SKILL.md`
  - `/usr/local/google/home/averyn/.gemini/config/skills/google-writing-style-and-tone/SKILL.md`

## Requirements

### R1. Template-Cloned 17-Slide Structure & 4 Section Divider Slides (`1Pxl5zIjIqpJzCo4Cbe8kSInll2YL3TDXJcuIjzeY-tc`)
Create a brand-new v2 Google Slides presentation titled **"Paved Roads for the Agentic Enterprise (v2): The Build, Deploy, and Operate Story of RFI Conductor v3"** by cloning template `1Pxl5zIjIqpJzCo4Cbe8kSInll2YL3TDXJcuIjzeY-tc` via `/google/bin/releases/gemini-agents-gslides/gslides mutate copy` (preserving the template's master theme, `Google Sans` / `Google Sans Text` typography, 4-color bar, and vector icon groups from slide `g32d0c1d47c3_1_233` and slides `24–35`, while removing all unused template instruction slides). Structure the deck into **17 slides** (`Slide 0` through `Slide 16`), including **4 dedicated section divider slides**:
1. **Slide 0 – Title Slide**: Styled after template slide `g31e1cfab9de_0_59` (4-color Google top bar, large `Google Sans` headline with Google Blue `#4285F4` keyword highlight, concise subtitle).
2. **Slide 1 – Setup (Act 0): The Autonomy Maturity Gap**: Visualizes `Write L3` vs. `Deploy L2` vs. `Security L1` with large embedded `docs/images/slide_act0_maturity_gap_paved_road.jpg` and 3–4 short single-line bullets.
3. **Slide 2 – Setup (Act 0): Meet the Cast (4 Personas)**: Styled after template Numbered Items slide `g31e1cfab9de_0_273` (`01 Maya`, `02 Alex & Priya`, `03 Jetski & Conductor`, `04 Elena`) with ultra-concise role & guardrail tags.
4. **Slide 3 – Setup (Act 0): End-to-End CUJ & Technology Map**: Clean 3-column visual map (`Build`, `Deploy`, `Operate`) with category badges/icons from `g32d0c1d47c3_1_233` (`Developer Tools`, `DevOps`, `Security Identity`, `Observability`) mapping `CUJ 1` through `CUJ 6`.
5. **Slide 4 – Section Divider 1 (`Setup -> Build`)**: Styled after template headline/icon slide `g321efb82195_0_12` with `Developer Tools` / `AI / Machine Learning` icon from `g32d0c1d47c3_1_233`, large `Google Sans` headline highlighting **01 Build** in `#4285F4`, and a 1-line subhead on sovereign inner-loop velocity and shift-left security.
6. **Slide 5 – BUILD (CUJ 1): Sovereign Inner-Loop & Shift-Down Sandboxes**: Styled after template Bullets-with-Image slide `g31e1cfab9de_0_524` — large `docs/images/workstation_jetski_sandbox_pipeline_diagram.jpg` (`50–60%` slide width) + 4–5 punchy single-line bullets (`Cloud Workstations`, `Jetski`, `ADC`, `Assured OSS`).
7. **Slide 6 – BUILD (CUJ 2): Pre-Artifact Security with Wiz & Hermetic Builds**: Large `docs/images/slide_act1_wiz_shift_left_build.jpg` + 4–5 punchy single-line bullets (`2nd-Gen Developer Connect`, `Wiz multi-level review`, `Artifact Analysis + App Hub`, `Syft SPDX 2.3 SBOM`).
8. **Slide 7 – Section Divider 2 (`Build -> Deploy`)**: Styled after template headline/icon slide `g321efb82195_0_12` with `DevOps` / `Containers` icon from `g32d0c1d47c3_1_233`, large `Google Sans` headline highlighting **02 Deploy** in `#4285F4`, and a 1-line subhead on decoupled progressive delivery and cryptographic admission.
9. **Slide 8 – DEPLOY (CUJ 3): Decoupled Multi-Track Pipelines & Full-Stack Sandboxes**: Large `docs/images/cloud_run_pipeline_diagram.jpg` + 4–5 punchy single-line bullets (`3 Cloud Deploy tracks`, `Path-isolated triggers`, `Terraform replica sandboxes`).
10. **Slide 9 – DEPLOY (CUJ 4A): Agentic Verification & Canary Evaluation Sandbox**: Large `docs/images/agent_engine_pipeline_diagram.jpg` + 4–5 punchy single-line bullets (`Skaffold verifyJob probers`, `SANDBOX_MODE canary eval`, `>= 0.80 groundedness gate`, `7-point Gateway prober`).
11. **Slide 10 – DEPLOY (CUJ 4B): Binary Authorization, SD Trust & CAB Governance**: Large `docs/images/slide_act2_binauthz_sdtrust_deploy.jpg` + 4–5 punchy single-line bullets (`SLSA L3 & SD Trust`, `Binary Authorization`, `Cloud Deploy freeze windows`, `Crawl -> Walk -> Run CAB`).
12. **Slide 11 – Section Divider 3 (`Deploy -> Operate`)**: Styled after template headline/icon slide `g321efb82195_0_12` with `Observability` / `Security Identity` icon from `g32d0c1d47c3_1_233`, large `Google Sans` headline highlighting **03 Operate** in `#4285F4`, and a 1-line subhead on runtime agent governance, observability, and continuous compliance.
13. **Slide 12 – OPERATE (CUJ 5A): Runtime Agent Gateway, Model Armor & SPIFFE**: Large `docs/images/slide_act3_agent_governance_gateway.jpg` + 4–5 punchy single-line bullets (`Option A Agent Gateway`, `Inline Model Armor DLP`, `SPIFFE mTLS identity`, `X-Governed-By loop guard`).
14. **Slide 13 – OPERATE (CUJ 5B): Behavioral Observability, Trace Playback & Continuous Eval**: Styled after template Big Numbers + 3-column layout (`g31e1cfab9de_0_303` / `g31e1cfab9de_0_288`) featuring bold metric callouts (`>= 85%` grounding, `0.82–0.98` rubric score, `100%` trace playback) and short single-line bullets (`Cloud Trace`, `Vertex AI Evaluation`, `Citizen-dev KPIs`).
15. **Slide 14 – OPERATE (CUJ 6): Live SBOM-to-Owner (`App Hub` + `Wiz`) & Continuous Compliance (`SCC`)**: Large `docs/images/slide_act3_scc_apphub_wiz_operate.jpg` + 4–5 punchy single-line bullets (`App Hub + Wiz runtime map`, `100% owner attribution`, `ADC replica patch test`, `SCC Audit Manager`).
16. **Slide 15 – Section Divider 4 (`Operate -> Conclusion`)**: Styled after template statement/headline divider (`g31e1cfab9de_0_486` / `g321efb82195_0_12`), highlighting **Conclusion: Freedom Through Guardrails** in `#4285F4` with a 1-line subhead transitioning from production operations to enterprise impact.
17. **Slide 16 – Executive Summary: The Hardened Agentic SDLC Blueprint**: Styled after template Big Numbers layout (`g31e1cfab9de_0_315`) + 3-column phase synthesis (`Build`, `Deploy`, `Operate`) showcasing the 5 headline metrics (`< 2 min` commit-to-dev, `13.56 MB` WASM image, `< 40 ms` cold start, `100%` SBOM-to-owner link, `580+` tests passing).

### R2. Radical On-Slide De-Wording, Template Iconography & Visual Prominence
Follow the `[Google Cloud Tech] Slide Deck Template 2025` rules (`g31e1cfab9de_0_446` and `g31e1cfab9de_0_524`: *"Bullets should be clear & punchy / Single lines when possible / Use no more than 6-8 bullets / Don't punctuate bullet points / Images help do the heavy-lifting in a slide"*):
- **Total words per slide**:
  - Title Slide (`Slide 0`) and Section Divider Slides (`Slides 4, 7, 11, 15`): **`<= 18` words total** on the slide.
  - Content Slides (`Slides 1, 2, 3, 5, 6, 8, 9, 10, 12, 13, 14, 16`): **`<= 45` words total** on the slide (a ~65–75% reduction compared to v1).
- **Bullet & item brevity**:
  - Maximum **4 to 5 bullets** (or 3–4 numbered/metric items) per content slide.
  - Every bullet must be **8 words or fewer** (`<= 8` words), formatted as a single scannable line with **no trailing period**.
  - Zero multi-sentence paragraphs or dense gray text boxes on any slide.
- **Visuals & Template Icons**:
  - Scale embedded `16:9` Nano Banana diagrams on image slides (`Slides 1, 5, 6, 8, 9, 10, 12, 14`) to occupy **50%–60% of the slide width** on a clean `#FFFFFF` canvas.
  - Incorporate category/product icons from template slide `g32d0c1d47c3_1_233` (and slides `24–31`) on the Section Divider slides and Lifecycle/Summary slides.

### R3. Comprehensive Structured Speaker Notes & Google Writing Style Compliance
While the slides themselves remain visual and minimal, preserve the complete narrative depth, persona stories, CUJ walkthroughs, and technical details in the **Speaker Notes** on all 17 slides (`Slides 0–16`):
- Inject structured speaker notes via `gslides mutate set-notes` on every slide (including the 4 Section Divider slides) following the exact schema:
  - `Main Takeaway: <Single sentence, <= 20 words, ending with a period.>`
  - `Storylines:` followed by **exactly 3** detailed narrative bullets (`• ...`) that give the speaker the full rich story, persona context, and Google Cloud + Wiz + GEAP architecture details removed from the slide face.
  - `Anticipated Q&A:` followed by **2 to 3** `• Q: ...` / `• A: ...` pairs.
- Strictly enforce the **Google Writing Style and Tone Invariant** (`/usr/local/google/home/averyn/.gemini/config/rules/google_writing_style.md`) across all slide text and speaker notes (zero occurrences of *native*, *walkthrough* / *walk through*, *every step of the way*, *first-class citizen*, *master/slave*, *whitelist/blacklist*, *grandfathered*, *tipping point*, *click here*, or unspaced em-dashes/double-hyphens `—` / `--`).

## Verification Resources

- Google Slides CLI: `/google/bin/releases/gemini-agents-gslides/gslides`
- Adversarial slide & speaker-notes test suite: Update `tests/test_slides_adversarial_review.py` to validate the new 17-slide v2 presentation alongside the untouched v1 narrative deck (`1YDpkTh54REcKUh6JF59r0_oLU2oiuwT2lAgNmNviK3s`) and untouched 11-slide technical deck (`1EXtNoj3Hp9G2WlBH3dkTaLmc8Jb9cZdpDkH3KpLBg3Q`), including programmatic word-count assertions (`<= 18` words on title/divider slides, `<= 45` words on content slides, `<= 8` words per bullet).
- Visual thumbnail inspection: Export PNG thumbnails for all 17 slides of the v2 presentation using `/google/bin/releases/gemini-agents-gslides/gslides readonly export-thumbnail <V2_PRES_ID> /tmp/v2_narrative_slide_<N>.png --slide <SLIDE_ID>` and inspect them via `view_file` to verify clean visual layout, zero text overlap, and adherence to the `[Google Cloud Tech] Slide Deck Template 2025` aesthetic.

## Acceptance Criteria

- [ ] A brand-new 17-slide v2 Google Slides presentation cloned from `1Pxl5zIjIqpJzCo4Cbe8kSInll2YL3TDXJcuIjzeY-tc` is created, all unused template instruction slides are removed, and its editable URL (`https://docs.google.com/presentation/d/<V2_PRES_ID>/edit`) is returned while keeping `1YDpkTh54REcKUh6JF59r0_oLU2oiuwT2lAgNmNviK3s` and `1EXtNoj3Hp9G2WlBH3dkTaLmc8Jb9cZdpDkH3KpLBg3Q` untouched.
- [ ] All 4 section divider slides (`Slide 4: 01 Build`, `Slide 7: 02 Deploy`, `Slide 11: 03 Operate`, `Slide 15: Conclusion`) are present at the exact narrative transitions and incorporate template typography (`Google Sans` with `#4285F4` keyword highlights) and category icons from template slide `g32d0c1d47c3_1_233`.
- [ ] Programmatic word-count verification in `tests/test_slides_adversarial_review.py` confirms that every Title/Divider slide (`Slides 0, 4, 7, 11, 15`) has `<= 18` words, every Content slide (`Slides 1, 2, 3, 5, 6, 8, 9, 10, 12, 13, 14, 16`) has `<= 45` words, and every bullet line has `<= 8` words with zero trailing periods.
- [ ] All 17 slides (`Slides 0–16`) have rich structured speaker notes (`Main Takeaway` single sentence `<= 20` words, 3 detailed `Storylines` bullets carrying the full spoken narrative, and 2–3 `Anticipated Q&A` pairs) injected into the bottom speaker notes section.
- [ ] All 17 slide thumbnails (`/tmp/v2_narrative_slide_0.png` through `/tmp/v2_narrative_slide_16.png`) are exported and visually verified via `view_file` with zero overlapping text, large readable diagrams (`50–60%` width), and zero raw Markdown syntax.
- [ ] `python3 tests/test_slides_adversarial_review.py` and `.venv/bin/pytest tests/test_slides_adversarial_review.py -v` pass with **0 findings / 0 violations** across all three presentations (v2 narrative, v1 narrative, and technical pipeline deck).

## Follow-up — 2026-10-02T04:28:15Z

Requested team: Full multi-agent team

Clean up and rebuild `/usr/local/google/home/averyn/Desktop/Paved Roads for the Agentic Enterprise_  Build, Deploy, and Operate v2.pdf` (sourced from live Google Slides presentation `1iAOH9KPZEjFs5rhHvVwwkdNUl-PaldwalHvY7ZGm0sc`) into a brand-new, cohesive **26-slide Google Slides presentation** guided by the **Gemini Enterprise Agent Platform Pitch Deck** (`1pvuBo2gw-25Iqr4HxV2-971ekOa3DakLZZH8CqCplzY`, slide `g3efb9012787_3728_0`) and the **Cloudstyle Slides Template** (`1d_e5F_fxixzu1zpFU8iQISPiCLkSSlvgjrMwU-ePods`, slide `g3d86b35270b_737_1311`). Fix the Title typo (`Governace` -> `Governance`), replace all `Lorem ipsum` placeholders (`Contents` and `Stats, few`), fix the overlapping icons on `Why Google Cloud?`, convert the 3 pasted screenshot slides (`Automating compliance`, `Elastic, anti-exfiltration cloud workspaces`, and `Visibility, governance, proactive defense`) into native editable Cloudstyle slides (scrubbing customer-specific `"Nokia"` references) placed in their logical sections, consolidate the 3 pairs of duplicate section dividers (`Build`, `Deploy`, `Operate`), unify the visual theme across all Persona and CUJ slides to match `1pvuBo2gw-25Iqr4HxV2-971ekOa3DakLZZH8CqCplzY` and `1d_e5F_fxixzu1zpFU8iQISPiCLkSSlvgjrMwU-ePods`, and populate structured speaker notes across all 26 slides. Keep existing presentations (`1iAOH9KPZEjFs5rhHvVwwkdNUl-PaldwalHvY7ZGm0sc`, `1iXaHVc76ToPeAKeD4wi_5c7M0RdtaMa5OBznA9Ud1SA`, `1M04GAFm-WV7CXIxrAVJG5RzmNd0e6o0ilOJTziBRdFI`, `1YDpkTh54REcKUh6JF59r0_oLU2oiuwT2lAgNmNviK3s`, and `1EXtNoj3Hp9G2WlBH3dkTaLmc8Jb9cZdpDkH3KpLBg3Q`) untouched.

Working directory: /usr/local/google/home/averyn/agentdemos/rficonductorv2
Integrity mode: development

Reference Material & Skills:
- **Source PDF to Clean Up**: `/usr/local/google/home/averyn/Desktop/Paved Roads for the Agentic Enterprise_  Build, Deploy, and Operate v2.pdf`
- **Live Google Slides Source Deck (clone from this, keep untouched)**: `1iAOH9KPZEjFs5rhHvVwwkdNUl-PaldwalHvY7ZGm0sc` (and backup copy `1iXaHVc76ToPeAKeD4wi_5c7M0RdtaMa5OBznA9Ud1SA`)
- **Reference Guide Deck 1 — Gemini Enterprise Agent Platform Pitch Deck (`go/pitch-agentplatform`)**: `1pvuBo2gw-25Iqr4HxV2-971ekOa3DakLZZH8CqCplzY` (specifically slide `g3efb9012787_3728_0` and slides `4–9, 14, 35, 40, 50`: rounded `#F8F9FA` / `#F1F3F4` cards, `#4285F4` circular icon badges, `#202124` + `#4285F4` `Google Sans` headlines, 3D gradient section dividers, and `Google Cloud | Proprietary & Confidential` footers).
- **Reference Guide Deck 2 — Cloudstyle Slides Template (`go/googlecloudslides`)**: `1d_e5F_fxixzu1zpFU8iQISPiCLkSSlvgjrMwU-ePods` (specifically slide `g3d86b35270b_737_1311`, `Contents` slide `g3d86b35270b_737_1342`, `Numbered items` slide `g3d86b35270b_737_1584`, `Stats, few` slide `g3d86b35270b_737_1626`, and `Bullets with image` slide `g3d86b35270b_737_1841`).
- **Google Slides & Writing Skills**:
  - `/usr/local/google/home/averyn/.gemini/config/skills/gslides/SKILL.md`
  - `/usr/local/google/home/averyn/.gemini/config/skills/executive-presentations-gslides/SKILL.md`
  - `/usr/local/google/home/averyn/.gemini/config/skills/executive-tech-deck-creator/SKILL.md`
  - `/usr/local/google/home/averyn/.gemini/config/skills/slide-creator/SKILL.md`
  - `/usr/local/google/home/averyn/.gemini/config/skills/slide-designer/SKILL.md`
  - `/usr/local/google/home/averyn/.gemini/config/skills/speakernotes/SKILL.md`
  - `/usr/local/google/home/averyn/.gemini/config/skills/google-writing-style-and-tone/SKILL.md`

## Requirements

### R1. Clone Source Deck & Fix Title, Placeholder (`Lorem ipsum`), and Overlap Defects (Pages 1, 2, 3, 8)
Clone `1iAOH9KPZEjFs5rhHvVwwkdNUl-PaldwalHvY7ZGm0sc` via `/google/bin/releases/gemini-agents-gslides/gslides mutate copy` into a new presentation titled **"Agentic Governance for the Enterprise: Paved Roads to Build, Deploy, and Operate (v3)"** (preserving the `720.0 x 405.0 PT` / `9,144,000 x 5,143,500 EMU` Cloudstyle canvas, master layouts, and 3D gradient divider graphics) and remediate all placeholder and layout defects:
1. **Slide 0 (Page 1, `h57c6b61f997b5f7c_1_243` – Title Slide)**: Fix the spelling typo `"Agentic Governace For The Enterprise"` -> `"Agentic Governance for the Enterprise"` (using sentence-style capitalization and clean `Google Sans` line breaks).
2. **Slide 1 (Page 2, `h57c6b61f997b5f7c_1_1146` – `Contents`)**: Replace all placeholder `Lorem ipsum` items (`01 Keep these`, `02 Short`, `03 Ipsum ase`, `04 Lorem ipsum`, `05 Doler sey`, `06 Amit lorems`, `07 Lorem`) with the real 6-part presentation structure:
   - `01` `Why Google Cloud & Gemini Enterprise`
   - `02` `The Autonomy Maturity Gap & Personas`
   - `03` `Build: Sovereign Workspaces & Shift-Left Security`
   - `04` `Deploy: Progressive Delivery & Admission Controls`
   - `05` `Operate: Runtime Governance & Compliance`
   - `06` `Conclusion: Quantified Enterprise Impact`
   (Remove the unused `07` row or keep the list cleanly aligned to 6 items.)
3. **Slide 2 (Page 3, `h57c6b61f997b5f7c_1_3452` – `Why Google Cloud?`)**: Fix the 3rd card (`Trusted, reliable, enterprise-ready hyperscaler`) where the 4 Gemini sparkle icons currently overlap the text `"Scalability"` and `"Sovereignty"`, and replace the unspaced em-dash in card 2 (`evolves — without`) with a spaced en-dash (`evolves – without`).
4. **Executive Impact Stats Slide (Page 8, `h57c6b61f997b5f7c_1_2060` – `Stats, few`)**: Replace all placeholder text (`Stats, few`, `Lorem ipsum dolor sit amet...`, `100 Billion lorem ipsum dolor`, `9 Million lorem ipsum dolor`, `20 Thousand lorem ipsum dolor`) with real quantified RFI Conductor v3 & Hardened ASDLC outcomes:
   - Headline: `Hardened Agentic SDLC impact` (or `Quantified enterprise outcomes`)
   - Left summary text: Concise 2-sentence summary of how shift-left and shift-down guardrails accelerate delivery without sacrificing security or ownership traceability.
   - 3 Big Stat Callouts (`#4285F4` numbers + bold unit + 1-line description):
     - `< 2` `Minutes` / `Commit-to-dev velocity across 3 decoupled pipelines`
     - `13.56` `Megabytes` / `Hermetic WASM frontend image with < 40 ms Go cold start`
     - `100%` `Traceability` / `Live SBOM-to-owner mapping across 580+ verified tests`
   - Move this populated stats slide to **Slide 24** (immediately after the `Conclusion: Freedom Through Guardrails` divider and right before `Thank you`).

### R2. Rebuild the 3 Pasted Screenshot Slides as Native Editable Cloudstyle Slides & Place in Logical Sections (Pages 10, 11, 12)
In `1iAOH9KPZEjFs5rhHvVwwkdNUl-PaldwalHvY7ZGm0sc`, Slides 10 (`h57c6b61f997b5f7c_1_6242`), 11 (`h57c6b61f997b5f7c_1_6246`), and 12 (`h57c6b61f997b5f7c_1_6250`) are single full-slide pasted bitmap screenshots with mismatched typography and customer-specific `"Nokia"` text. Delete the pasted screenshot images on all three slides, rebuild them using **native editable Google Slides shapes and `Google Sans` textboxes** matching the GEAP Pitch Deck (`1pvuBo2gw-25Iqr4HxV2-971ekOa3DakLZZH8CqCplzY` Slides 7–8) and Cloudstyle (`1d_e5F_fxixzu1zpFU8iQISPiCLkSSlvgjrMwU-ePods`) card layouts (`#F8F9FA` rounded cards, `#4285F4` circular icon badges, `#202124` + `#4285F4` two-tone headlines, and standard `Google Cloud | Proprietary & Confidential` footers), and reorder them into their matching lifecycle sections:
1. **`Elastic, anti-exfiltration cloud workspaces` (`h57c6b61f997b5f7c_1_6246`) -> Move to `Build` section (right after the `Build` section divider)**:
   - Rebuild as a native 3-card Cloudstyle slide (`Managed workstations`, `Data protection`, `Hardware elasticity`).
   - **Scrub customer-specific references**: Replace `"running Cursor securely inside Nokia VPC"` with `"running Jetski and Antigravity securely inside private VPC-SC perimeters"`, and replace `"stay inside Nokia boundaries with baked-in DLP"` with `"stay inside sovereign enterprise boundaries with CMEK and built-in DLP"`.
2. **`Automating compliance` (`h57c6b61f997b5f7c_1_6242`) -> Move to `Build` section (alongside `CUJ 2: Artifact Security`)**:
   - Rebuild as a native 3-card Cloudstyle slide (`Seamless integration`, `Guided delivery`, `Trusted code`) detailing zero-PAT Developer Connect/Gerrit integration, automated Cloud Build compliance gates, and Assured Open Source Software (AOSS) package vetting.
3. **`Visibility, governance, proactive defense` (`h57c6b61f997b5f7c_1_6250`) -> Move to `Operate` section (right after the `Operate` section divider)**:
   - Rebuild as a native 4-card Cloudstyle slide (`Traceable actions`, `Single-pane visibility`, `Safe debugging`, `Model Armor`) matching the 4-card layout of Slides 5 & 6 (`h57c6b61f997b5f7c_1_3496` / `h57c6b61f997b5f7c_1_3513`).

### R3. Consolidate Duplicate Section Dividers & Unify Visual Theme Across All 26 Slides
Eliminate the visual clash between the GEAP Pitch Deck / Cloudstyle slides and the v2 CUJ slides, and merge the back-to-back duplicate section dividers so the final presentation has **26 cohesive slides (`Slide 0` through `Slide 25`)**:
1. **Merge Duplicate Section Dividers (`Build`, `Deploy`, `Operate`)**:
   - Delete the 3 redundant white divider slides (`slide_1790873605654137096_126`, `slide_1790873605654287116_223`, `slide_1790873605654436046_338`).
   - On the 3 vibrant full-bleed 3D gradient section dividers (`h57c6b61f997b5f7c_1_5406` `Build`, `h57c6b61f997b5f7c_1_5410` `Deploy`, `h57c6b61f997b5f7c_1_5414` `Operate`), add a clean white `Google Sans` subtitle directly beneath the section title:
     - **Build Divider**: `Build` + subtitle `"Sovereign inner-loop velocity, ADC guardrails, and shift-left Wiz security"`
     - **Deploy Divider**: `Deploy` + subtitle `"Multi-track Cloud Deploy pipelines, replica sandboxes, and cryptographic admission"`
     - **Operate Divider**: `Operate` + subtitle `"Real-time Agent Gateway protection, trace playback, and continuous compliance"`
   - Style the **Conclusion Divider** (`slide_1790873605654579206_456` – `Conclusion: Freedom Through Guardrails`) in the clean Cloudstyle break layout (removing the 4-color top bar, using large `Google Sans` with `#4285F4` keyword highlight and the standard `Google Cloud | Proprietary & Confidential` footer).
2. **Unify Visual Styling on All Persona & CUJ Content Slides**:
   - On `The Autonomy Maturity Gap`, `Meet the Cast: Enterprise Personas`, `End-to-End CUJ Map`, `CUJ 1`, `CUJ 2`, `CUJ 3`, `CUJ 4A`, `CUJ 4B`, `CUJ 5A`, and `CUJ 6`:
     - Remove the legacy 4-color top accent bars and thin vertical left-border stripes.
     - Apply the Cloudstyle / GEAP Pitch Deck visual language: clean `#FFFFFF` canvas, `Google Sans` two-tone headlines (`#202124` + `#4285F4`), soft rounded `#F8F9FA` cards with `#4285F4` circular Material Icon badges for `Meet the Cast` (4 cards like Slide 5/6) and `End-to-End CUJ Map` (3 cards), clean rounded `#F8F9FA` callout pills/cards for the 4 short bullets on the left side of each CUJ diagram slide (`<= 8` words per bullet, no trailing period), and consistent `Google Cloud | Proprietary & Confidential` footers.
3. **Final 26-Slide Sequence (`Slide 0` to `Slide 25`)**:
   - `Slide 0`: Title Slide – *Agentic Governance for the Enterprise*
   - `Slide 1`: *Contents* (01–06 populated)
   - `Slide 2`: *Why Google Cloud?* (icons fixed)
   - `Slide 3`: *Google Cloud is the only provider to offer first-party solutions across the entire AI stack.*
   - `Slide 4`: *How do enterprises achieve high quality business outcomes with AI Agents?*
   - `Slide 5`: *How Gemini Enterprise addresses these challenges*
   - `Slide 6`: *Gemini Enterprise* (Full architecture stack `g3efb9012787_3728_0`)
   - `Slide 7`: *The Autonomy Maturity Gap* (`Write L3 vs. Deploy L2 vs. Security L1` + diagram)
   - `Slide 8`: *Meet the Cast: Enterprise Personas* (`01 Maya`, `02 Alex & Priya`, `03 Jetski & Conductor`, `04 Elena` in 4 Cloudstyle cards)
   - `Slide 9`: *End-to-End CUJ Map* (`Build`, `Deploy`, `Operate` in 3 Cloudstyle cards)
   - `Slide 10`: **Section Divider – `Build`** (3D gradient + subtitle)
   - `Slide 11`: *Elastic, anti-exfiltration cloud workspaces* (native Cloudstyle 3-card slide, zero `"Nokia"`)
   - `Slide 12`: *CUJ 1: Sovereign Inner-Loop & Sandboxes* (Cloudstyle left callouts + diagram)
   - `Slide 13`: *Automating compliance* (native Cloudstyle 3-card slide)
   - `Slide 14`: *CUJ 2: Artifact Security* (Cloudstyle left callouts + diagram)
   - `Slide 15`: **Section Divider – `Deploy`** (3D gradient + subtitle)
   - `Slide 16`: *CUJ 3: Decoupled Pipelines & Sandboxes* (Cloudstyle left callouts + diagram)
   - `Slide 17`: *CUJ 4A: Verification & Canary Sandbox* (Cloudstyle left callouts + diagram)
   - `Slide 18`: *CUJ 4B: Admission Controls* (Cloudstyle left callouts + diagram)
   - `Slide 19`: **Section Divider – `Operate`** (3D gradient + subtitle)
   - `Slide 20`: *Visibility, governance, proactive defense* (native Cloudstyle 4-card slide)
   - `Slide 21`: *CUJ 5A: Agent Data Protection* (Cloudstyle left callouts + diagram)
   - `Slide 22`: *CUJ 6: Compliance* (Cloudstyle left callouts + diagram)
   - `Slide 23`: **Section Divider – `Conclusion: Freedom Through Guardrails`** (Cloudstyle break slide)
   - `Slide 24`: *Hardened Agentic SDLC impact* (Populated Cloudstyle `Stats, few` slide with `< 2 min`, `13.56 MB`, `100%`)
   - `Slide 25`: *Thank you* (Cloudstyle closing slide)

### R4. Structured Speaker Notes & Google Writing Style Compliance Across All 26 Slides
- Populate structured speaker notes via `gslides mutate set-notes` on **all 26 slides (`Slides 0–25`)** using the exact schema:
  - `Main Takeaway: <Single sentence, <= 20 words, ending with a period.>`
  - `Storylines:` followed by **exactly 3** detailed narrative bullets (`• ...`) expanding the executive pitch, persona story, and Google Cloud + Wiz + GEAP technical details.
  - `Anticipated Q&A:` followed by **2 to 3** `• Q: ...` / `• A: ...` pairs.
- Enforce the **Google Writing Style and Tone Invariant** (`/usr/local/google/home/averyn/.gemini/config/rules/google_writing_style.md`) across all slide text and speaker notes (zero occurrences of `Governace`, `Lorem`, `ipsum`, `Nokia`, `walkthrough`, `every step of the way`, `first-class citizen`, `master/slave`, `whitelist/blacklist`, `grandfathered`, `tipping point`, `click here`, or unspaced em-dashes `—` / `--`).

## Verification Resources

- Google Slides CLI: `/google/bin/releases/gemini-agents-gslides/gslides`
- Builder & cleanup script: Create `scripts/build_narrative_deck_v3.py` in `/usr/local/google/home/averyn/agentdemos/rficonductorv2/scripts/` that clones `1iAOH9KPZEjFs5rhHvVwwkdNUl-PaldwalHvY7ZGm0sc` and deterministically transforms it into the 26-slide v3 presentation.
- Adversarial test suite: Update `tests/test_slides_adversarial_review.py` to verify the new 26-slide v3 presentation alongside the untouched baseline decks, asserting:
  - Exactly 26 slides in the specified sequence
  - Zero occurrences of `"Governace"`, `"Lorem"`, `"ipsum"`, `"Doler"`, `"Amit"`, `"Keep these"`, or `"Nokia"` across all slides and speaker notes
  - Slides 11, 13, and 20 (`Elastic, anti-exfiltration cloud workspaces`, `Automating compliance`, `Visibility, governance, proactive defense`) contain native editable textboxes/cards and zero full-slide pasted screenshot images
  - Zero overlapping textboxes across all 26 slides (including `Why Google Cloud?` Card 3 icons/labels)
  - Structured speaker notes (`Main Takeaway` `<= 20` words, 3 `Storylines` bullets, 2–3 `Anticipated Q&A` pairs) and zero Google Writing Style violations on all 26 slides.
- Visual thumbnail inspection: Export PNG thumbnails for all 26 slides (`/tmp/v3_narrative_slide_0.png` through `/tmp/v3_narrative_slide_25.png`) via `gslides readonly export-thumbnail` and visually verify via `view_file`.

## Acceptance Criteria

- [ ] A brand-new 26-slide v3 Google Slides presentation cloned from `1iAOH9KPZEjFs5rhHvVwwkdNUl-PaldwalHvY7ZGm0sc` is created and its editable URL (`https://docs.google.com/presentation/d/<V3_PRES_ID>/edit`) is returned, while `1iAOH9KPZEjFs5rhHvVwwkdNUl-PaldwalHvY7ZGm0sc` and `1iXaHVc76ToPeAKeD4wi_5c7M0RdtaMa5OBznA9Ud1SA` remain untouched.
- [ ] All placeholder and typo defects are fixed: Slide 0 says `"Agentic Governance for the Enterprise"`, Slide 1 (`Contents`) lists the real 01–06 sections, Slide 2 (`Why Google Cloud?`) has non-overlapping icons/text on `"Scalability"` and `"Sovereignty"`, and Slide 24 (`Stats`) displays real RFI Conductor v3 metrics (`< 2` Minutes, `13.56` Megabytes, `100%` Traceability) with zero `"Lorem ipsum"` text anywhere in the deck.
- [ ] The 3 pasted screenshot slides (`Elastic, anti-exfiltration cloud workspaces`, `Automating compliance`, `Visibility, governance, proactive defense`) are rebuilt as crisp, native editable Cloudstyle slides with zero `"Nokia"` references and placed in their matching `Build` and `Operate` sections.
- [ ] The 3 pairs of duplicate section dividers (`Build`, `Deploy`, `Operate`) are consolidated into single unified 3D gradient dividers with subtitles, and all Persona and CUJ slides are restyled into the cohesive Cloudstyle / GEAP Pitch Deck theme (rounded `#F8F9FA` cards, `#4285F4` circular icon badges, unified footers, no legacy 4-color top bars).
- [ ] All 26 slides (`Slides 0–25`) have valid structured speaker notes (`Main Takeaway` single sentence `<= 20` words, 3 `Storylines` bullets, 2–3 `Anticipated Q&A` pairs) and pass `python3 tests/test_slides_adversarial_review.py` and `.venv/bin/pytest tests/test_slides_adversarial_review.py -v` with **0 findings / 0 violations**, verified visually via all 26 exported PNG thumbnails (`/tmp/v3_narrative_slide_0.png`..`25.png`).

## Follow-up — 2026-10-02T16:39:56Z

Requested team: Full multi-agent team

Clone the 67-slide source presentation (`1pT3sCGxCZU_NZT9iwLxBEufdcPbDVu2j2ZYkOi30TtA`) into a brand-new, consolidated (~45–55 slides), cohesive Cloudstyle v4 Google Slides presentation that tells the story of how Google Cloud and Cloud Foundations products empower enterprise teams across software creation (Build), delivery (Secure Deploy), and operations & security (Operate) to overcome differing AI trust levels and safely deploy agents to production. Generalize all examples, CUJs, diagrams, and speaker notes around a representative enterprise building and deploying software with Google Cloud tools—removing all specifics about the `RFI Conductor` app and its pipelines—and close with stage takeaway summaries, customer stories, a logo ("NASCAR") slide, a Roadmap slide, a Q&A slide, and a Thank You slide.

Working directory: `/usr/local/google/home/averyn/agentdemos/rficonductorv2`
Integrity mode: `development`

Reference materials & skills:
- **Source presentation to clone (67 slides)**: `https://docs.google.com/presentation/d/1pT3sCGxCZU_NZT9iwLxBEufdcPbDVu2j2ZYkOi30TtA/edit?usp=sharing&resourcekey=0--vOToIuYbjyWp1zz52F5pA` (`1pT3sCGxCZU_NZT9iwLxBEufdcPbDVu2j2ZYkOi30TtA`)
- **Style & layout guides**:
  - Gemini Enterprise Agent Platform (GEAP) Pitch Deck: `1pvuBo2gw-25Iqr4HxV2-971ekOa3DakLZZH8CqCplzY`
  - Cloudstyle Slides Template: `1d_e5F_fxixzu1zpFU8iQISPiCLkSSlvgjrMwU-ePods`
- **Google Slides & Writing Skills**:
  - `/usr/local/google/home/averyn/.gemini/config/skills/gslides/SKILL.md`
  - `/usr/local/google/home/averyn/.gemini/config/skills/slide-creator/SKILL.md`
  - `/usr/local/google/home/averyn/.gemini/config/skills/executive-presentations-gslides/SKILL.md`
  - `/usr/local/google/home/averyn/.gemini/config/skills/executive-tech-deck-creator/SKILL.md`
  - `/usr/local/google/home/averyn/.gemini/config/skills/slide-designer/SKILL.md`
  - `/usr/local/google/home/averyn/.gemini/config/skills/speakernotes/SKILL.md`
  - `/usr/local/google/home/averyn/.gemini/config/skills/google-writing-style-and-tone/SKILL.md`

---

## Requirements

### R1. Narrative Organization, Slide Consolidation (~45–55 Slides), and Complete Story Arc
Clone `1pT3sCGxCZU_NZT9iwLxBEufdcPbDVu2j2ZYkOi30TtA` into a new v4 Google Slides presentation and organize/consolidate the deck into a logical, non-repetitive ~45–55 slide flow (deduplicating redundant slides such as duplicate Agent Registry and Agent Gateway slides across Deploy/Operate and removing blank optional placeholder slides while retaining every distinct product blurb and CUJ) following this exact narrative arc:
1. **Title & Updated Table of Contents (`Contents`)**: Reflect the complete v4 narrative sections.
2. **Why Google Cloud & Agentic Development Differentiators**: Start with the general *"Why Google Cloud?"* full-stack advantage, global AI momentum/challenges, *"Customer Zero"* & *"From lab to launch"*, customer momentum/unicorn stats, and then answer *"Why Google Cloud?"* from the perspective of **Agentic Development**—highlighting our full-stack differentiators, Gemini Enterprise, Agent Platform, and the evolving abstraction ladder of software engineering.
3. **The Enterprise Trust Hypothesis & Cloud Foundations Spotlights**: Establish the core thesis that enterprises are eager to deploy agents to production, but teams accountable for **software creation (Build)**, **delivery (Secure Deploy)**, and **operations & security (Operate)** have different levels of trust in AI (*The Autonomy Persona Gap*). Show how Google Cloud bridges this gap via the *"Shift Down"* platform engineering philosophy, and highlight the two flagship Cloud Foundations focus areas: **AutoCloud Operator Agent** and **Agent Governance** (Agent Identity/SPIFFE, Agent Registry, Agent Gateway, Model Armor, and Security Command Center integration).
4. **Enterprise Story, Cloud Foundations Tools, and Persona CUJs across Build, Secure Deploy, and Operate**: Tell a unified story of a representative enterprise with four stakeholders/personas (**Maya** – Developer, **Priya** – Application Security Engineer, **Alex** – Release/Platform Engineer, **Elena** – SRE / Cloud Operations Lead) accountable for different stages of the SDLC:
   - **Stage 1 – Build**: Section divider → Product blurbs supporting Build (**Application Design Center**, **Google Antigravity**, **Cloud Workstations**, elastic anti-exfiltration workspaces, and **Developer Connect / Cloud Build / Artifact Registry / Assured OSS** automated compliance) → Generalized **CUJ 1 (Sovereign Inner-Loop & Sandboxes)** and **CUJ 2 (Pre-Artifact Security & SBOM Provenance)** → **Build Key Takeaways Summary Slide**.
   - **Stage 2 – Secure Deploy**: Section divider → Product blurbs supporting Secure Deploy (*Why Embrace Agentic AI in SDLC*, **Agent Runtime**, **Agent Sandbox**, **Cloud Deploy**, **Binary Authorization**, and DORA / outcome metrics beyond vanity metrics) → Generalized **CUJ 3 (Decoupled Multi-Track Pipelines & Ephemeral Sandboxes)**, **CUJ 4A (Automated Canary Verification & Evaluation Sandboxes)**, and **CUJ 4B (Cryptographic Admission & Progressive Governance)** → **Secure Deploy Key Takeaways Summary Slide**.
   - **Stage 3 – Operate**: Section divider → Product blurbs supporting Operate (**App Hub**, **Governing AI Agents with Google Cloud** [Agent Inventory, Lifecycle, SPIFFE Principal, Centralized Agent & Tool Registry, Agent Gateway Control Plane, Model Armor Content Safety & DLP, Integrated Security in SCC, Agent Anomaly Detection], and **Agent Observability** [Turnkey Tracing, Multi-Agent Topology, OTel Telemetry Router, Live Traffic Autoraters]) → Generalized **CUJ 5 (Runtime Agent Data Protection & Gateway Policy Enforcement)** and **CUJ 6 (Continuous Runtime Compliance & Live SBOM-to-Owner Reconciliation)** → **Operate Key Takeaways Summary Slide**.
   - **Unified Build / Secure Deploy / Operate Synthesis Slide**: A high-level executive takeaway slide right after Stage 3 summarizing how solving trust across Build, Secure Deploy, and Operate unlocks enterprise-wide productivity gains.
5. **Conclusion Section**:
   - **Conclusion Section Divider** (*Freedom and Velocity Through Guardrails*).
   - **Customer Stories & Quantified Impact**: Showcase enterprise customer stories and quantified outcomes for the products discussed (including the customer case studies from the deck and generalized enterprise SDLC impact metrics).
   - **NASCAR Customer Logo Slide**: Leading organizations innovating with Google Cloud and Gemini Enterprise.
   - **Roadmap Slide**: A clear, executive-ready Cloud Foundations & Agentic SDLC / Governance capability roadmap (Near-Term / GA Now → Next Wave → North Star).
   - **Q&A Slide**: A dedicated executive Q&A / Discussion slide.
   - **Thank You Closer Slide**: Clean Cloudstyle closing slide.

### R2. Generalize Story & Scrub All Conductor App / Demo Pipeline Specifics (Text, Diagrams, and Notes)
Generalize all examples, persona descriptions, CUJ callouts, embedded architecture diagrams, impact stats, and speaker notes so the story follows a representative enterprise building and deploying cloud-native and agentic software with Google Cloud tools—with **zero** specifics about the `RFI Conductor` application or its demo environment:
- Scrub all occurrences of `RFI Conductor`, `conductor`, `conductor-v3`, `riccardo-blog-test`, `nateaverygg`, `3GPP`, `telecom RFI`, `7652483831332601856`, `313868238532378624`, `1423301859237429248`, `13.56`, `Nokia`, and internal codename `Jetski` (use **Google Antigravity** / **Gemini Code Assist** instead of `Jetski`) across **both** slide text/notes **and** embedded CUJ diagram images.
- Replace or regenerate any CUJ diagram images (`CUJ 1` through `CUJ 6`) that currently have `conductor-v3`, `Jetski`, `riccardo-blog-test`, `3GPP`, or `1423301859237429248` baked into the image pixels so every diagram visually depicts the generalized enterprise architecture in a crisp, readable 16:9 layout.

### R3. Consistent Cloudstyle Look & Feel and Visual Remediation
Ensure the entire v4 presentation has a consistent, polished executive look and feel guided by `1pvuBo2gw-25Iqr4HxV2-971ekOa3DakLZZH8CqCplzY` and `1d_e5F_fxixzu1zpFU8iQISPiCLkSSlvgjrMwU-ePods`:
- Convert any raw screenshot-only or poorly formatted draft slides (such as the raw UI screenshot on Slide 48 *"App Hub view service or workload details"* or textless screenshot slides) into structured Cloudstyle layouts with clear headlines, concise visual cards/callouts, and properly framed visuals.
- Maintain consistent `Google Sans` typography, cohesive color hierarchy (`#FFFFFF` / `#F8F9FA` surfaces, `#202124` titles, `#3C4043` / `#5F6368` body/subtitles, `#4285F4` primary accents), consistent section dividers for each major transition, and zero overlapping text boxes or clipped elements.
- Keep on-slide copy concise and scannable (following Smart Brevity and the Google Writing Style and Tone Guide).

### R4. Structured Speaker Notes & Google Writing Style Compliance Across Every Slide
Populate every slide in the new v4 presentation with structured speaker notes (`Main Takeaway:` single sentence `<= 20` words ending with a period, `Storylines:` with 3 `• ` bullets, and `Anticipated Q&A:` with 2 `• Q:` / `• A:` pairs) that elaborate on the product blurbs, the persona trust barriers, and the generalized enterprise narrative while strictly complying with the Google Writing Style and Tone invariant.

### R5. Controlled Infrastructure & Baseline Preservation
Use `/google/bin/releases/gemini-agents-gslides/gslides` for all Google Slides operations. Never modify or delete slides in the 67-slide source presentation (`1pT3sCGxCZU_NZT9iwLxBEufdcPbDVu2j2ZYkOi30TtA`) or any of the prior baseline presentations (`1xFG8hvDDQ3L4EDT7lJmC-qo-P0DYo9q1c8wX4UNyVOQ`, `1iAOH9KPZEjFs5rhHvVwwkdNUl-PaldwalHvY7ZGm0sc`, `1iXaHVc76ToPeAKeD4wi_5c7M0RdtaMa5OBznA9Ud1SA`, `1M04GAFm-WV7CXIxrAVJG5RzmNd0e6o0ilOJTziBRdFI`, `1YDpkTh54REcKUh6JF59r0_oLU2oiuwT2lAgNmNviK3s`, `1EXtNoj3Hp9G2WlBH3dkTaLmc8Jb9cZdpDkH3KpLBg3Q`).

---

## Acceptance Criteria

### Narrative Structure & Completeness
- [ ] A new v4 Google Slides presentation is created on Google Drive (`1440.0 x 810.0 PT` / 16:9 widescreen) with total slide count between **44 and 58 slides**, consolidating duplicate product slides and removing blank optional placeholders.
- [ ] The presentation includes all required narrative sections in order: (1) Title & Contents, (2) Why Google Cloud & Agentic Development Differentiators, (3) Enterprise Trust Hypothesis + AutoCloud Operator Agent & Agent Governance focus, (4) Generalized Enterprise Story & Persona CUJs across **Build**, **Secure Deploy**, and **Operate** (each stage having product blurbs, generalized CUJs, and a stage takeaway summary slide, followed by a unified Build/Secure Deploy/Operate synthesis slide), and (5) Conclusion section containing Customer Stories, the NASCAR customer logo slide, a **Roadmap** slide, a **Q&A** slide, and a **Thank You** closer slide.

### Generalization & Content Hygiene
- [ ] **Zero** occurrences (case-insensitive) across all slide text, table cells, alt-text, speaker notes, and newly generated diagram sources of app/demo-specific or forbidden strings: `conductor`, `riccardo`, `nateaverygg`, `rfi `, `telecom`, `3gpp`, `7652483831332601856`, `313868238532378624`, `1423301859237429248`, `13.56`, `jetski`, `nokia`, `cursor`, `governace`, `lorem`, `ipsum`, `doler`, `amit`, `keep these`, `optional slide`.
- [ ] All CUJ slides (`CUJ 1` through `CUJ 6`) use generalized enterprise diagrams (`16:9`) that contain zero `conductor`, `jetski`, `riccardo`, `3gpp`, or hardcoded numeric engine IDs in the rendered images.
- [ ] **Zero** violations of the Google Writing Style and Tone invariant (`walkthrough`, `native`, `first-class`, `master`, `slave`, `whitelist`, `blacklist`, `grandfathered`, `tipping point`, unspaced em dashes `—`, double hyphens `--`, or raw markdown `**`) across all modified/authored slide copy and all speaker notes.

### Visual Consistency, Speaker Notes & Programmatic Verification
- [ ] Zero text-on-text bounding-box overlaps and zero off-canvas text elements across all slides in the v4 presentation.
- [ ] Every slide (`0` through `N-1`) has structured speaker notes containing `Main Takeaway:` (1 sentence, `<= 20` words), `Storylines:` (3 bullets), and `Anticipated Q&A:` (2 Q&A pairs).
- [ ] All slide thumbnails are exported via `gslides readonly export-thumbnail` and visually verified for layout consistency, contrast, and readability.
- [ ] All 7 protected baseline presentations (including `1pT3sCGxCZU_NZT9iwLxBEufdcPbDVu2j2ZYkOi30TtA` and `1xFG8hvDDQ3L4EDT7lJmC-qo-P0DYo9q1c8wX4UNyVOQ`) are verified untouched.
- [ ] An automated builder script (`scripts/build_narrative_deck_v4.py`) and updated adversarial pytest suite (`tests/test_slides_adversarial_review.py`) pass with `0` violations (`pytest` exit code `0`).


## Follow-up — 2026-10-04T22:34:55Z

Clone the 57-slide edited v4 presentation (`1T3X65fNWK5k1M80sKseVBKnreyt2ZXdzvQnecUZ-eso`) into a unified Cloudstyle **v5** Google Slides presentation (`1440.0 x 810.0 PT`) reorganized around the Cloud Foundations Advisory Council's 4 segments (**Build → Operate → Secure & Scale → Optimize**) — adding the **Optimize (Cost, Tokenomics & Quality Flywheel)** pillar (**Model Router**, **Token Manager**, **EDoS financial circuit breakers**, **Agent Simulation**, and **AutoRaters**), the **"Old Way vs. New Way with Cloud Foundations"** executive comparison slide, and the **2026/2027 telemetry proof points and roadmap pillars** from Vikas Anand's Uber narrative. Once the unified v5 presentation is built and verified, extract a standalone **8–12 slide CAB Opening Keynote** Google Slides presentation using the same Cloudstyle widescreen master (`1440.0 x 810.0 PT`) to set the expectations and pace for Day 1 of the Advisory Council.

Working directory: `/usr/local/google/home/averyn/agentdemos/rficonductorv2`
Integrity mode: `development`

Reference materials & verification resources:
- **Protected 57-slide v4 baseline presentation to clone**: `https://docs.google.com/presentation/d/1T3X65fNWK5k1M80sKseVBKnreyt2ZXdzvQnecUZ-eso/edit?usp=sharing&resourcekey=0-jwawFJmvlzbEiNsbBmeN1Q` (`1T3X65fNWK5k1M80sKseVBKnreyt2ZXdzvQnecUZ-eso`)
- **Cloud Foundations Advisory Council 2026 Uber Narrative**: `https://docs.google.com/document/d/1qcDL1nkY4ETiA4FxygEZvDH1KdO61qpZNGzrqrzRPRo/edit?resourcekey=0-zUjt1qkkL7kFx1dSKTs1dQ&tab=t.ndl71duqb65k` (`1qcDL1nkY4ETiA4FxygEZvDH1KdO61qpZNGzrqrzRPRo`, cached in `/tmp/uber_narrative/tab_ndl71duqb65k.txt` and `/tmp/uber_narrative/default_tab.txt`)
- **North America CAB Master Working Deck (protected reference)**: `https://docs.google.com/presentation/d/1cFMKyBPhNqbDHP4MecweYfAx21SSOqkKAB3BjEJmTlA/edit?resourcekey=0-c221WDehNhUjm_X93ybA5g` (`1cFMKyBPhNqbDHP4MecweYfAx21SSOqkKAB3BjEJmTlA`, cached in `/tmp/uber_narrative/na_working_deck.txt`)
- **Cloud Foundations 2027 Strategy Plan (protected reference)**: `https://docs.google.com/presentation/d/1oiVrEk7NzAqd893NjJc5Mfk882BLGvN5RbXHkPT8OvE/edit` (`1oiVrEk7NzAqd893NjJc5Mfk882BLGvN5RbXHkPT8OvE`)
- **v5 Evolution Specification**: `/usr/local/google/home/averyn/agentdemos/rficonductorv2/docs/v5_deck_evolution_options.md`
- **Existing Builder Scripts & Adversarial Test Suite**:
  - `/usr/local/google/home/averyn/agentdemos/rficonductorv2/scripts/build_narrative_deck_v4.py`
  - `/usr/local/google/home/averyn/agentdemos/rficonductorv2/scripts/build_openness_slide_deck.py`
  - `/usr/local/google/home/averyn/agentdemos/rficonductorv2/tests/test_slides_adversarial_review.py`
- **Google Slides & Writing Skills**:
  - `/usr/local/google/home/averyn/.gemini/config/skills/gslides/SKILL.md`
  - `/usr/local/google/home/averyn/.gemini/config/skills/slide-creator/SKILL.md`
  - `/usr/local/google/home/averyn/.gemini/config/skills/executive-presentations-gslides/SKILL.md`
  - `/usr/local/google/home/averyn/.gemini/config/skills/executive-tech-deck-creator/SKILL.md`
  - `/usr/local/google/home/averyn/.gemini/config/skills/slide-designer/SKILL.md`
  - `/usr/local/google/home/averyn/.gemini/config/skills/speakernotes/SKILL.md`
  - `/usr/local/google/home/averyn/.gemini/config/skills/google-writing-style-and-tone/SKILL.md`

---

## Requirements

### R1. Unified Cloudstyle v5 Presentation Reorganized into the 4 CAB Segments (`Build → Operate → Secure & Scale → Optimize`)
Clone the 57-slide edited v4 presentation (`1T3X65fNWK5k1M80sKseVBKnreyt2ZXdzvQnecUZ-eso`) into a new Cloudstyle **v5** presentation (preserving all user additions in v4, including Slide 08 *Openness and Standards*, Slide 11 *Our Hypothesis*, and the expanded Slide 07 full-stack context notes) and re-order/group the lifecycle stages to align with the 4 Cloud Foundations Advisory Council segments:
1. **Part 1 – Title & Updated Table of Contents (`Contents`)**: Update title metadata to `(v5)` and update `Contents` to reflect the 4-segment Cloud Foundations narrative arc (*Build → Operate → Secure & Scale → Optimize*).
2. **Part 2 – Why Google Cloud & Agentic Development Differentiators**: Retain the full-stack advantage, global AI challenges, Customer Zero / Lab to Launch, Unicorn momentum, Differentiators, First-Party AI Stack, and the user's **Openness and Standards** slide.
3. **Part 3 – The Enterprise Trust Hypothesis, Old Way vs. New Way & Cloud Foundations Spotlights**: Include AI Agent Outcomes (*Quality, Scale, Govern*), the user's **Our Hypothesis** slide (with DORA Trust Split speaker notes), a new Cloudstyle **"Old Way vs. New Way with Cloud Foundations"** executive comparison slide (R2), Evolving Roles of Agents, The Autonomy Persona Gap, Gemini Enterprise, *"Shift Down"* Platform Engineering, **AutoCloud Operator Agent**, **Agent Governance Lifecycle**, **Meet the Cast: Enterprise Personas**, and an updated **End-to-End Critical User Journey (CUJ) Map** spanning all 4 segments.
4. **Part 4 – The 4 Cloud Foundations Segments (`Build → Operate → Secure & Scale → Optimize`)**:
   - **Segment 1 – Build**: Section divider → Product blurbs & capabilities supporting open, brownfield-ready development and deterministic CI/CD (**Application Design Center**, **Google Antigravity**, **OneMCP / A2A / Public Skills**, **Cloud Workstations** elastic anti-exfiltration workspaces, **Developer Connect / Cloud Build / Artifact Registry / Assured OSS**, **Why Embrace Agentic AI in SDLC**, **Cloud Deploy** progressive delivery, and **DORA Metric Alignment**) → Generalized CUJs (**CUJ 1: Sovereign Inner-Loop & Sandboxes**, **CUJ 2: Pre-Artifact Security & SBOM Provenance**, and **CUJ 3: Decoupled Multi-Track Pipelines**) → **Key Takeaways: Sovereign Velocity & Provenance**.
   - **Segment 2 – Operate**: Section divider → Product blurbs & capabilities supporting serverless/container agent hosting and autonomous Day 2 operations (**Agent Runtime**, **Agent Sandbox**, **App Hub** application-centric topology & ownership, **Agent Observability** with OpenTelemetry trajectory tracing & multi-agent topology, and **AutoCloud Operator Agent** autonomous Day 2 ops behind HITL approvals) → Generalized CUJs (**CUJ 4A: Automated Canary Verification & Evaluation Sandboxes** and **CUJ 6: Continuous Runtime Compliance & Live SBOM-to-Owner Reconciliation**) → **Key Takeaways: Visibility, governance, proactive defense**.
   - **Segment 3 – Secure & Scale**: Section divider (`Secure & Scale`) → Product blurbs & capabilities supporting enterprise-wide security and governance scaling from 5 pilot agents to 500+ production agents (**Governing AI Agents with Google Cloud**, **Built-in SPIFFE Agent Identity**, **Centralized Agent & Tool Registry**, **Agent Gateway Control Plane**, **Binary Authorization** cryptographic admission, **Model Armor + Sensitive Data Protection**, **CodeMender**, and **Security Command Center + Wiz** with Agent Anomaly Detection) → Generalized CUJs (**CUJ 4B: Cryptographic Admission & Progressive Governance** and **CUJ 5: Runtime Agent Data Protection**) → **Key Takeaways: Progressive Delivery & Trust** (aligned to the `Key Takeaways: ...` title format).
   - **Segment 4 – Optimize (Cost, Tokenomics & Quality Flywheel)**: New section divider (`Optimize`) → New Cloudstyle product & capability slides covering:
     1. **Model Router & Token Manager**: Dynamic prompt routing across Gemini, Gemma, Mistral, and third-party models, shared token budgets, task-level cost attribution, and **App Optimize / Flexible Savings Plan**.
     2. **EDoS Financial Circuit Breakers & Online Trust Clustering**: Preventing bot-driven Economic Denial of Service (EDoS), cutting quota friction from 35% to 15% via Dynamic Shared Quotas, and dropping token abuse from 27% to 0.7%.
     3. **Evaluation Services, Agent Simulation & AutoRaters (The Quality Flywheel)**: Offline golden datasets, synthetic user simulation, trajectory evaluation, and continuous production AutoRaters feeding directly back into Cloud Deploy canary release gates.
     4. **Generalized Optimize CUJ (`CUJ 7: Continuous Quality Flywheel, Model Routing & Financial Guardrails`)**: A new Cloudstyle CUJ slide with a custom-generated 16:9 architecture diagram showing how evaluation scores, AutoRaters, Model Router, and EDoS circuit breakers govern production cost and quality.
     5. **Key Takeaways: Cost, Tokenomics & Quality Flywheel**: Segment summary slide matching the `Key Takeaways: ...` format of the other segments.
   - **Unified 4-Pillar Synthesis Slide**: Updated synthesis slide showing how *Build, Operate, Secure & Scale, and Optimize* converge to turn agent speed into trusted enterprise outcomes.
5. **Part 5 – Conclusion Section**: Conclusion divider → Customer Stories & Quantified Impact → Leading Organizations (NASCAR logo slide) → Updated **Enterprise Adoption & 2027 Strategic Roadmap** slide → **Executive Q&A & Architectural Discussion** → **Thank you** closer.

### R2. "Old Way vs. New Way with Cloud Foundations" Slide & 2026/2027 Telemetry Proof Points
1. Create a Cloudstyle **"Old Way vs. New Way with Cloud Foundations"** executive comparison slide in Part 3 translating Section 6 of Vikas's Uber narrative across all four dimensions:
   - *Innovation Velocity (Build)*: 19-step greenfield setup & manual ticketing vs. 7-step brownfield onboarding, open MCP/A2A protocols, and deterministic Dev2Prod pipelines.
   - *Autonomous Operations (Operate)*: 84% manual ops toil & disconnected logs vs. AutoCloud Operator Agent behind HITL gates, App Hub topology, and OpenTelemetry trajectory tracing.
   - *Security & Scalability (Secure & Scale)*: Static service accounts, shadow MCP servers, and perimeter firewalls vs. SPIFFE Agent Identity, Agent Registry (5 to 500+ agents), Agent Gateway, Binary Authorization, Model Armor, and SCC + Wiz.
   - *Cost & Quality (Optimize)*: Static unit tests, unmonitored token burn, and quota bottlenecks vs. Agent Simulation, AutoRaters, Model Router, Token Manager, and EDoS financial circuit breakers.
2. Integrate the verified 2026/2027 telemetry proof points and 2027 strategic roadmap pillars from Vikas's Uber narrative into the relevant v5 slides and speaker notes:
   - *Market & Build*: `43.2M` monthly GitHub PRs (+23% YoY), `75%` AI-generated code at Google, `95%` isolated greenfield pilot failure rate (MIT), `40%+` agentic project cancellation risk by 2027 (Gartner), `19` to `7` step brownfield onboarding, `75+` OneMCP tools, `98+` public skills.
   - *Operate*: `5.5M+` active developers across Cloud Run/Firebase, `560K+` active agent projects (`+49%` MoM on Cloud Run), `84%` developer week spent on maintenance toil (Chainguard), `89%` automated resolution rate and `50%–90%` faster RCA at Waze and Palo Alto Networks, `12K+` internal Google SRE/support DAUs, `90%` non-defect support ticket redirection target by June 2027.
   - *Secure & Scale*: `88,000+` organizations on Security Command Center, Model Armor up `3x` YTD inspecting `400B` tokens daily, `>90%` faster Google SOC threat mitigation, `280+` services with regional compliance boundaries.
   - *Optimize*: Quota friction reduced from `35%` to `15%` via Dynamic Shared Quotas, token abuse reduced from `27%` to `0.7%` via online trust clustering.

### R3. Extract a Standalone 8–12 Slide CAB Opening Keynote Presentation (`Option 4`)
Once the unified v5 presentation is complete, create a second, standalone **8–12 slide CAB Opening Keynote** Google Slides presentation cloned from the Cloudstyle v4/v5 widescreen master (`1440.0 x 810.0 PT`) designed for Michael Bachman, Ines Envid, and Vikas Anand to open Day 1 of the Cloud Foundations Advisory Council:
1. **Slide 1 – Title Slide**: *Cloud Foundations Advisory Council 2026 – Opening Keynote: From Agent Velocity to Autonomous Cloud Operations*.
2. **Slide 2 – Why Google Cloud in the Agentic Era**: Mission statement, Customer Zero scale (`75%` AI-generated code, `>90%` faster SOC mitigation), full-stack co-design, and openness by design (`MCP`, `A2A`, `OpenTelemetry`).
3. **Slide 3 – The State of the Market & Our Core Thesis**: *"Agents are everywhere — platforms built around human operational limits are becoming obsolete"* + the DORA Trust Split (`76%–90%` adoption vs. `24%` high trust) + brownfield reality (`90%` existing apps, `84%` maintenance toil).
4. **Slide 4 – The 4 Customer Priorities & Cloud Foundations Principles**: Innovation Velocity (Open & brownfield-ready), Autonomous Operations ("Shift down" toil), Security & Scalability (Built-in governance from 5 to 500+ agents), and Cost & Quality (Continuous evaluation & token economics).
5. **Slide 5 – Old Way vs. New Way with Cloud Foundations**: Executive comparison matrix across all 4 dimensions.
6. **Slides 6–9 – The 4 CAB Segments & Expected Council Outcomes (`1` slide per segment or consolidated)**:
   - **Segment 1: Build** (Tools, OneMCP, ADC, Workstations, Dev2Prod + customer outcomes & feedback questions).
   - **Segment 2: Operate** (Cloud Run, Agent Runtime/Sandbox, App Hub, OTel Tracing, AutoCloud Operator + customer outcomes & feedback questions).
   - **Segment 3: Secure & Scale** (SPIFFE Identity, Agent Registry, Agent Gateway, Binary Authz, Model Armor, CodeMender, SCC + Wiz + customer outcomes & feedback questions).
   - **Segment 4: Optimize** (Evaluation Services, Agent Simulation, AutoRaters, Model Router, Token Manager, EDoS protection + customer outcomes & feedback questions).
7. **Slide 10 – 2027 Strategic Roadmap Pillars**: The 4 strategic bets from Section 8 (*Model-agnostic Agent Platform everywhere*, *Zero-SPOF regional resilience & automated compliance*, *Autonomous Cloud Operator & AI-native Console targeting 90% ticket redirection*, *Web-platform simplicity on hyperscale infrastructure*).
8. **Slide 11 – 4 Priorities to Keep in Mind During the CAB**: Closing guidance slide from Section 9 of Vikas's narrative (*1. Update the brownfield platform you have; 2. Peace-of-mind security and governance that follow operations; 3. "Shift down" operational toil; 4. Keep accuracy and SLAs high while controlling token and infrastructure spend*).

### R4. Cloudstyle Visual Quality, Structured Speaker Notes & Google Writing Style Compliance
- Maintain 16:9 widescreen (`1440.0 x 810.0 PT`) Cloudstyle visual consistency across both the **v5** presentation and the **8–12 slide CAB Opening Keynote** presentation, with zero text-on-text bounding-box overlaps and zero off-canvas elements.
- Populate every slide in both presentations with structured speaker notes (`Main Takeaway:` single sentence `<= 20` words ending with a period, `Storylines:` with `>= 3` `• ` bullets, and `Anticipated Q&A:` with `>= 2` `• Q:` / `• A:` pairs) strictly adhering to the Google Writing Style and Tone invariant.
- Ensure zero occurrences of legacy `RFI Conductor` / demo-specific strings across all slides, notes, and diagrams in both presentations.

### R5. Controlled Infrastructure & Protected Baseline Preservation
- Use `/google/bin/releases/gemini-agents-gslides/gslides` for all Google Slides operations.
- Never modify or delete slides in the 57-slide edited v4 baseline (`1T3X65fNWK5k1M80sKseVBKnreyt2ZXdzvQnecUZ-eso`), the standalone Openness slide deck (`1HpW37FS4hYRJNx0LwjG3fPqZNGa9dZ3QBKlX-9D-FZY`), the North America CAB Working Deck (`1cFMKyBPhNqbDHP4MecweYfAx21SSOqkKAB3BjEJmTlA`), the Cloud Foundations 2027 Strategy Plan (`1oiVrEk7NzAqd893NjJc5Mfk882BLGvN5RbXHkPT8OvE`), or any of the 7 prior protected baseline presentations (`1pT3sCGxCZU_NZT9iwLxBEufdcPbDVu2j2ZYkOi30TtA`, `1xFG8hvDDQ3L4EDT7lJmC-qo-P0DYo9q1c8wX4UNyVOQ`, `1iAOH9KPZEjFs5rhHvVwwkdNUl-PaldwalHvY7ZGm0sc`, `1iXaHVc76ToPeAKeD4wi_5c7M0RdtaMa5OBznA9Ud1SA`, `1M04GAFm-WV7CXIxrAVJG5RzmNd0e6o0ilOJTziBRdFI`, `1YDpkTh54REcKUh6JF59r0_oLU2oiuwT2lAgNmNviK3s`, `1EXtNoj3Hp9G2WlBH3dkTaLmc8Jb9cZdpDkH3KpLBg3Q`).

---

## Acceptance Criteria

### Deliverable 1: Unified Cloudstyle v5 Presentation (`Options 1 + 2 + 3`)
- [ ] A new **v5** Google Slides presentation is created on Google Drive (`1440.0 x 810.0 PT` / 16:9 widescreen, `0` skipped slides, total slide count between **60 and 66 slides**), preserving the user's v4 additions (*Openness and Standards*, *Our Hypothesis*, and expanded Slide 07 notes).
- [ ] The v5 presentation is organized into the 4 CAB segments in order: **Segment 1: Build → Segment 2: Operate → Segment 3: Secure & Scale → Segment 4: Optimize**, with each segment ending in a `Key Takeaways: ...` summary slide.
- [ ] **Segment 4: Optimize** includes dedicated Cloudstyle slides covering **Model Router**, **Token Manager**, **EDoS financial circuit breakers**, **Agent Simulation**, and **AutoRaters**, plus a generalized **Optimize CUJ (`CUJ 7`)** slide with a custom 16:9 diagram (`docs/images/v5_cuj7_optimize.jpg`) and a **Key Takeaways: Cost, Tokenomics & Quality Flywheel** slide.
- [ ] Part 3 of the v5 presentation includes the **"Old Way vs. New Way with Cloud Foundations"** comparison slide, and the deck incorporates the verified 2026/2027 telemetry proof points (`43.2M`, `75%`, `84%`, `560K+`, `88,000+`, `400B`, `89%`, `90%`, `35%` to `15%`, `27%` to `0.7%`) and the 4 2027 strategic roadmap pillars.

### Deliverable 2: Standalone 8–12 Slide CAB Opening Keynote Presentation (`Option 4`)
- [ ] A separate **CAB Opening Keynote** Google Slides presentation is created on Google Drive (`1440.0 x 810.0 PT` / 16:9 widescreen, `0` skipped slides) containing between **8 and 12 slides**.
- [ ] The CAB Opening Keynote covers: (1) Title & Opening framing, (2) Why Google Cloud & Customer Zero scale, (3) Market State, Core Thesis & DORA Trust Split, (4) 4 Customer Priorities & Cloud Foundations Principles, (5) Old Way vs. New Way matrix, (6) the 4 CAB Segments (*Build → Operate → Secure & Scale → Optimize*) with expected customer outcomes per segment, (7) 2027 Strategic Roadmap Pillars, and (8) the 4 Customer Priorities to keep in mind during the CAB.

### Visual Hygiene, Writing Style, and Programmatic Verification
- [ ] **Zero** occurrences (case-insensitive) across all slide text, table cells, alt-text, speaker notes, and newly generated diagram sources in both decks of forbidden strings: `conductor`, `riccardo`, `nateaverygg`, `rfi `, `telecom`, `3gpp`, `7652483831332601856`, `313868238532378624`, `1423301859237429248`, `13.56`, `jetski`, `nokia`, `governace`, `lorem`, `ipsum`, `doler`, `amit`, `keep these`, `optional slide`.
- [ ] **Zero** violations of the Google Writing Style and Tone invariant (`walkthrough`, `native`, `first-class`, `master`, `slave`, `whitelist`, `blacklist`, `grandfathered`, `tipping point`, unspaced em dashes `—`, double hyphens `--`, or raw markdown `**`) across all modified/authored slide copy and all speaker notes in both decks.
- [ ] Zero text-on-text bounding-box overlaps and zero off-canvas text elements across all slides in both the **v5** deck and the **CAB Opening Keynote** deck.
- [ ] Every slide in both decks has structured speaker notes containing `Main Takeaway:` (1 sentence, `<= 20` words), `Storylines:` (`>= 3` bullets), and `Anticipated Q&A:` (`>= 2` Q&A pairs).
- [ ] All slide thumbnails for both presentations are exported via `gslides readonly export-thumbnail` (`/tmp/v5_narrative_slide_*.png` and `/tmp/cab_opening_slide_*.png`) and verified as valid PNGs.
- [ ] All protected baseline presentations (including `1T3X65fNWK5k1M80sKseVBKnreyt2ZXdzvQnecUZ-eso` at `57` slides, `1cFMKyBPhNqbDHP4MecweYfAx21SSOqkKAB3BjEJmTlA`, `1oiVrEk7NzAqd893NjJc5Mfk882BLGvN5RbXHkPT8OvE`, and the 7 prior baseline decks) are verified completely untouched.
- [ ] Automated builder scripts (`scripts/build_narrative_deck_v5.py` and `scripts/build_cab_opening_keynote.py`) and the expanded adversarial pytest suite (`tests/test_slides_adversarial_review.py`) pass with `0` violations (`pytest` exit code `0`).


## 2026-10-23T22:11:13Z

Review the architectural intent of the Analyst Response Agent (`rficonductorv2`), evaluate every component and sub-agent through live browser-based end-to-end journeys, upgrade all agent and sub-agent models to `gemini-3.8-flash`, and execute 3 full cycles of review, recommended UI and behavioral refinement, and automated verification. The team is pre-authorized to implement the default recommended actions and improvements across all 3 cycles.

Working directory: /usr/local/google/home/averyn/agentdemos/rficonductorv2
Integrity mode: development

Reference material and verification resources:
- Architectural intent and blueprint documents:
  - `/usr/local/google/home/averyn/agentdemos/rficonductorv2/ANALYST_RESPONSE_AGENT_ARCHITECTURE.md`
  - `/usr/local/google/home/averyn/agentdemos/rficonductorv2/SESSION_STATUS.md`
  - `/usr/local/google/home/averyn/agentdemos/rficonductorv2/PROJECT.md`
- Project engineering and adversarial security rules:
  - `/usr/local/google/home/averyn/agentdemos/rficonductorv2/GEMINI.md`
  - `/usr/local/google/home/averyn/.gemini/config/skills/google-writing-style-and-tone/SKILL.md`
- Application code and sub-agents:
  - FastAPI application, routers, and static A2UI portal (`app/main.py`, `app/api/v1/`, `app/services/`, `app/services/subagents/`, `app/static/index.html`)
  - Agent Engine and Go backend services (`app/agent_engine/`, `app/agent_engine_go/`, `backend/`, `frontend/`, `infra/`)
- Existing test and browser verification suites:
  - `/usr/local/google/home/averyn/agentdemos/rficonductorv2/tests/test_ui_portal.py`
  - `/usr/local/google/home/averyn/agentdemos/rficonductorv2/tests/test_ui_adversarial_agent.py`
  - `/usr/local/google/home/averyn/agentdemos/rficonductorv2/run_visual_resilience_verification.py`

## Requirements

### R1. Application intent audit and live browser-based component evaluation
Review the stated architectural intent of the application across all 7 operational phases, sub-agents (`Phase 1` criteria extraction, portfolio mapping, and go/no-go governance; `Phase 2` narrative strategy and dynamic GA capability aggregation; `Phase 3` timeline and kickoff engine; `Phase 4` multi-tab questionnaire RAG ingestion, vector retrieval, grounded synthesis, and compliance audit; `Phase 5` demo script architect and sandboxes; `Phase 6` executive governance and deficit waiver sub-agent; and `Phase 7` master portal publication and contributor recognition), multi-tenant workspaces, and saved artifacts. Exercise the live running application and each component or sub-agent via automated headless browser sessions (`Playwright` against the live FastAPI / A2UI portal), capturing visual screenshots and recording every gap where actual application behavior, sub-agent invocation, state persistence, or UI flow diverges from the documented intent.

### R2. End-to-end user journey guidance and rapid step resumption improvements
Review the user interface and implement the default recommended usability and workflow improvements so users are clearly guided through the end-to-end 7-phase journey and can rapidly resume from any previous step or workspace. Ensure the interface provides:
- Unambiguous visual orientation across all 7 phases (current step, completion percentage, completed vs. upcoming phases, and direct interactive phase navigation).
- Explicit, contextual next-step guidance and sub-agent status visibility on every phase surface so users always know the recommended action to advance.
- One-click session and step resumption (such as a prominent resume banner, quick-resume header control, and workspace/artifact state restoration) that restores the user's active workspace, phase coordinates, form context, and last completed step without friction.

### R3. Upgrade agent and sub-agent models to Gemini Flash 3.8 (`gemini-3.8-flash`)
Audit all model identifiers and configuration defaults used by the primary agent, sub-agents, Agent Engine modules, Go backend, infrastructure manifests, and evaluation harnesses. Upgrade legacy model defaults (such as `gemini-2.5-flash`, `gemini-3.5-flash`, and dated model version strings like `gemini-3.5-flash@2026-08`) to `gemini-3.8-flash` (and `gemini-3.8-flash@2026-10` where version-pinned strings are required) to improve reasoning quality and processing speed, and synchronize all unit, integration, and configuration tests with the updated model defaults.

### R4. Three full iterative review, implementation, and browser verification cycles
Execute 3 full, sequential cycles of review and refinement (`Cycle 1`, `Cycle 2`, and `Cycle 3`), implementing the default recommended actions in each cycle:
1. **Cycle 1 (Baseline intent gap remediation, model upgrade, and core journey UX)**: Run the full baseline browser evaluation across all 7 phases and sub-agents, document all intent-vs-app mismatches, upgrade models to `gemini-3.8-flash`, implement the first round of UI journey and step-resumption improvements, and verify in the browser.
2. **Cycle 2 (Deep sub-agent interaction, edge-case flow, and resumption refinement)**: Re-test all 7 phases, sub-agent conversational interactions, exports, workspace switching, and step-resumption paths in the browser; identify remaining friction points or visual/functional gaps; implement the second round of recommended refinements; and verify via browser and test suites.
3. **Cycle 3 (End-to-end polish, adversarial hardening, and final verification)**: Conduct a final end-to-end browser evaluation across all components, verify zero remaining intent mismatches, expand adversarial and Playwright UI tests to cover all new UI controls and resumption flows (`GEMINI.md` invariant), and produce a comprehensive report (`docs/THREE_CYCLE_APP_REVIEW_AND_REFINEMENT_REPORT.md`) detailing the findings, changes made, and verification proofs across all 3 cycles.

### R5. Engineering safety, adversarial test invariant, and Google Writing Style compliance
- Maintain full compliance with `GEMINI.md`: update and run `tests/test_ui_adversarial_agent.py` alongside the full `pytest` suite so 100% of unit, integration, browser UI, and adversarial security tests pass (`0` failures).
- Ensure all documentation, UI copy, and reports follow `/usr/local/google/home/averyn/.gemini/config/skills/google-writing-style-and-tone/SKILL.md` (Smart Brevity, sentence-style headings, spaced en dashes ` – `, Oxford commas, and zero forbidden or ableist terms).

## Acceptance Criteria

### Intent alignment and 3-cycle browser evaluation verification
- [ ] A live headless browser verification harness exercises all 7 operational phases, sub-agents, workspace switches, saved artifact drawer actions, and step-resumption flows against the running application across 3 documented cycles (`Cycle 1`, `Cycle 2`, and `Cycle 3`), saving visual screenshots for each cycle.
- [ ] `docs/THREE_CYCLE_APP_REVIEW_AND_REFINEMENT_REPORT.md` documents the application intent audit, every mismatch discovered between intent and implementation, the concrete code/UI fixes applied in Cycles 1, 2, and 3, and before/after verification results.

### UI journey guidance and step resumption verification
- [ ] Playwright browser tests verify that the top 7-phase journey bar, next-step guidance cues, sub-agent invocation actions, and one-click step/workspace resumption controls render and function cleanly across desktop and mobile viewports without console errors or unhandled HTTP 500 responses.
- [ ] Automated tests confirm that switching or reloading a workspace accurately restores `current_phase`, `last_completed_step`, `last_action_id`, and UI surface state, allowing immediate resumption from the user's previous step.

### Model upgrade verification (`gemini-3.8-flash`)
- [ ] Programmatic checks confirm that default model configurations in `app/core/config.py`, `app/agent_engine/conductor_engine.py`, `app/services/`, `app/services/subagents/`, `backend/internal/config/config.go`, `backend/internal/agentengine/client.go`, `backend/internal/governance/`, and `infra/` use `gemini-3.8-flash` (or `gemini-3.8-flash@2026-10` for versioned provenance entries), with zero stale `gemini-2.5-flash` or `gemini-3.5-flash` runtime defaults remaining.

### Test suite and style compliance verification
- [ ] `.venv/bin/pytest tests/test_ui_adversarial_agent.py -v` and `.venv/bin/pytest tests/test_ui_portal.py -v` pass 100% (`0` failures), including new test cases covering the enhanced journey guidance and step-resumption UI controls.
- [ ] All application unit and integration tests in `tests/` and Go backend tests (`go test -mod=vendor ./...` in `backend/`) pass with exit code `0`.
- [ ] Style audit confirms `docs/THREE_CYCLE_APP_REVIEW_AND_REFINEMENT_REPORT.md` and updated UI copy adhere to the Google Writing Style and Tone guide with zero forbidden terms.
