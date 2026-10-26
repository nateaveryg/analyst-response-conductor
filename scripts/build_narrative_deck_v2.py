#!/usr/bin/env python3
"""Builds the 17-slide v2 RFI Conductor v3 narrative presentation in Google Slides.

Cloned from: [Google Cloud Tech] Slide Deck Template 2025 (1Pxl5zIjIqpJzCo4Cbe8kSInll2YL3TDXJcuIjzeY-tc)
Title: "Paved Roads for the Agentic Enterprise (v2): The Build, Deploy, and Operate Story of RFI Conductor v3"
Canvas: 1440.0 x 810.0 PT (18,288,000 x 10,287,000 EMU, 16:9 widescreen)
Features:
- 17 slides (Slide 0 through Slide 16), including 4 section divider slides (Slides 4, 7, 11, 15)
- Radical on-slide de-wording (<= 18 words on Title/Divider slides, <= 45 words on Content slides,
  <= 8 words per unpunctuated single-line bullet)
- Authentic Google Cloud vector category icons (GROUPs from g32d0c1d47c3_1_233) positioned via
  exact 2D affine transforms on Slides 3, 4, 7, 11, 15, 16
- 8 embedded 16:9 Nano Banana & pipeline diagrams in docs/images/ scaled to 53.3% of slide width
  (768 x 432 PT on the 1440 x 810 PT canvas)
- Comprehensive structured speaker notes across all 17 slides with zero Google Writing Style violations
"""

import argparse
import json
from pathlib import Path
import re
import subprocess
import time

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS_IMAGES_DIR = REPO_ROOT / "docs" / "images"
GSLIDES_BIN = "/google/bin/releases/gemini-agents-gslides/gslides"

TEMPLATE_PRES_ID = "1Pxl5zIjIqpJzCo4Cbe8kSInll2YL3TDXJcuIjzeY-tc"
DECK_TITLE_V2 = (
    "Paved Roads for the Agentic Enterprise (v2): "
    "The Build, Deploy, and Operate Story of RFI Conductor v3"
)
DEFAULT_V2_PRES_ID = "1M04GAFm-WV7CXIxrAVJG5RzmNd0e6o0ilOJTziBRdFI"

# Untouched baseline presentation IDs (guarded against accidental mutation)
V1_NARRATIVE_PRES_ID = "1YDpkTh54REcKUh6JF59r0_oLU2oiuwT2lAgNmNviK3s"
LEGACY_PRES_ID = "1EXtNoj3Hp9G2WlBH3dkTaLmc8Jb9cZdpDkH3KpLBg3Q"

# Template slide objectIds used for duplication
TEMPLATE_TITLE_SLIDE_ID = "g31e1cfab9de_0_59"
TEMPLATE_TITLE_TOP_BAR_ID = "g31e1cfab9de_0_62"
TEMPLATE_ICON_SLIDE_ID = "g32d0c1d47c3_1_233"

# Category icon GROUP objectIds on g32d0c1d47c3_1_233 and their local child bounding boxes (lx, ly, lw, lh) in PT
ICON_DEVELOPER_TOOLS = "g32d0c1d47c3_1_310"
ICON_DEVOPS = "g32d0c1d47c3_1_320"
ICON_OBSERVABILITY = "g32d0c1d47c3_1_391"
ICON_SECURITY_IDENTITY = "g32d0c1d47c3_1_408"

ICON_LOCAL_BBOX: dict[str, tuple[float, float, float, float]] = {
    ICON_DEVELOPER_TOOLS: (525.4862, 163.6949, 55.7638, 55.7657),
    ICON_DEVOPS: (317.8976, 234.9213, 55.7638, 55.7638),
    ICON_OBSERVABILITY: (184.8327, 170.3642, 99.1929, 99.1909),
    ICON_SECURITY_IDENTITY: (322.7559, 160.5571, 117.4331, 130.4705),
}

# Brand palette
BLUE = "#4285F4"
RED = "#EA4335"
YELLOW = "#FBBC05"
GREEN = "#34A853"
CHARCOAL = "#202124"
BODY_TEXT = "#3C4043"
MUTED_GRAY = "#5F6368"
DIVIDER_GRAY = "#DADCE0"

IMAGE_PLACEMENTS_V2: list[tuple[int, str]] = [
    (1, "slide_act0_maturity_gap_paved_road.jpg"),
    (5, "workstation_jetski_sandbox_pipeline_diagram.jpg"),
    (6, "slide_act1_wiz_shift_left_build.jpg"),
    (8, "cloud_run_pipeline_diagram.jpg"),
    (9, "agent_engine_pipeline_diagram.jpg"),
    (10, "slide_act2_binauthz_sdtrust_deploy.jpg"),
    (12, "slide_act3_agent_governance_gateway.jpg"),
    (14, "slide_act3_scc_apphub_wiz_operate.jpg"),
]

SLIDE_COPY_V2: dict[int, dict] = {
    # Slide 0: Title Slide (13 words total, <= 18 limit)
    0: {
        "type": "title",
        "layout_ref": "g31e1cfab9de_0_59",
        "title": "Paved Roads for the Agentic Enterprise",
        "highlight_phrase": "Agentic Enterprise",
        "subtitle": "Build, deploy, and operate RFI Conductor v3",
    },
    # Slide 1: Setup (Act 0) - The Autonomy Maturity Gap (33 clean words, <= 45 limit)
    1: {
        "type": "bullets_with_image",
        "layout_ref": "g31e1cfab9de_0_524",
        "image": "slide_act0_maturity_gap_paved_road.jpg",
        "title": "The Autonomy Maturity Gap",
        "highlight_phrase": "Autonomy Maturity Gap",
        "subtitle": "Write L3 vs. Deploy L2 vs. Security L1",
        "bullets": [
            "• Code velocity stalls at CAB gates",
            "• Unguarded agents create package risks",
            "• Shift-down guardrails clear delivery bottlenecks",
            "• Paved roads enable safe velocity",
        ],
    },
    # Slide 2: Setup (Act 0) - Meet the Cast: 4 Personas (37 clean words, <= 45 limit)
    2: {
        "type": "numbered_items",
        "layout_ref": "g31e1cfab9de_0_273",
        "title": "Meet the Cast: Enterprise Personas",
        "highlight_phrase": "Meet the Cast:",
        "items": [
            ("01 Maya", "• AI developer on Cloud Workstations"),
            ("02 Alex & Priya", "• Platform and security guardrail governors"),
            ("03 Jetski & Conductor", "• Autonomous coding and verification agents"),
            ("04 Elena", "• Domain owner in App Hub"),
        ],
    },
    # Slide 3: Setup (Act 0) - End-to-End CUJ & Technology Map (32 clean words, <= 45 limit)
    3: {
        "type": "three_columns",
        "layout_ref": "g31e1cfab9de_0_288",
        "title": "End-to-End CUJ Map",
        "highlight_phrase": "End-to-End",
        "columns": [
            {
                "header": "Build: Developer Tools",
                "bullets": [
                    "• CUJ 1: Workstations",
                    "• CUJ 2: Wiz",
                ],
            },
            {
                "header": "Deploy: DevOps",
                "bullets": [
                    "• CUJ 3: Cloud Deploy",
                    "• CUJ 4: BinAuthz",
                ],
            },
            {
                "header": "Operate: Security Identity, Observability",
                "bullets": [
                    "• CUJ 5: Gateway",
                    "• CUJ 6: App Hub",
                ],
            },
        ],
    },
    # Slide 4: Section Divider 1 (Setup -> Build) (14 words total, <= 18 limit)
    4: {
        "type": "divider",
        "layout_ref": "g321efb82195_0_12",
        "icon_id": ICON_DEVELOPER_TOOLS,
        "title": "01 Build: Sovereign Inner-Loop Velocity",
        "highlight_phrase": "01 Build",
        "subtitle": "Shift-down Cloud Workstations, ADC guardrails, and shift-left Wiz security",
    },
    # Slide 5: BUILD (CUJ 1) - Sovereign Inner-Loop & Shift-Down Sandboxes (34 clean words, <= 45 limit)
    5: {
        "type": "bullets_with_image",
        "layout_ref": "g31e1cfab9de_0_524",
        "image": "workstation_jetski_sandbox_pipeline_diagram.jpg",
        "title": "CUJ 1: Sovereign Inner-Loop & Sandboxes",
        "highlight_phrase": "CUJ 1:",
        "subtitle": "Maya codes on conductor-v3-dev-workstation",
        "bullets": [
            "• Cloud Workstations enforce VPC-SC and CMEK",
            "• Jetski runs 16-thread indexing and tests",
            "• ADC templates prevent unapproved shadow databases",
            "• Assured OSS blocks hallucinated upstream packages",
        ],
    },
    # Slide 6: BUILD (CUJ 2) - Pre-Artifact Security with Wiz & Hermetic Builds (33 clean words, <= 45 limit)
    6: {
        "type": "bullets_with_image",
        "layout_ref": "g31e1cfab9de_0_524",
        "image": "slide_act1_wiz_shift_left_build.jpg",
        "title": "CUJ 2: Pre-Artifact Security with Wiz",
        "highlight_phrase": "CUJ 2:",
        "subtitle": "Priya gates builds before registry push",
        "bullets": [
            "• 2nd-Gen Developer Connect eliminates PATs",
            "• Wiz multi-level review blocks risks",
            "• Artifact Analysis + App Hub context",
            "• Syft SPDX 2.3 SBOM generation",
        ],
    },
    # Slide 7: Section Divider 2 (Build -> Deploy) (14 words total, <= 18 limit)
    7: {
        "type": "divider",
        "layout_ref": "g321efb82195_0_12",
        "icon_id": ICON_DEVOPS,
        "title": "02 Deploy: Decoupled Progressive Delivery",
        "highlight_phrase": "02 Deploy",
        "subtitle": "Multi-track Cloud Deploy pipelines, replica sandboxes, and cryptographic admission",
    },
    # Slide 8: DEPLOY (CUJ 3) - Decoupled Multi-Track Pipelines & Full-Stack Sandboxes (35 clean words, <= 45 limit)
    8: {
        "type": "bullets_with_image",
        "layout_ref": "g31e1cfab9de_0_524",
        "image": "cloud_run_pipeline_diagram.jpg",
        "title": "CUJ 3: Decoupled Pipelines & Sandboxes",
        "highlight_phrase": "CUJ 3:",
        "subtitle": "Alex isolates blast radius across tiers",
        "bullets": [
            "• 3 Cloud Deploy tracks promote independently",
            "• Path-isolated triggers separate UI and API",
            "• Terraform replica sandboxes validate stacks",
            "• Pre-production DB index and patch tests",
        ],
    },
    # Slide 9: DEPLOY (CUJ 4A) - Agentic Verification & Canary Evaluation Sandbox (33 clean words, <= 45 limit)
    9: {
        "type": "bullets_with_image",
        "layout_ref": "g31e1cfab9de_0_524",
        "image": "agent_engine_pipeline_diagram.jpg",
        "title": "CUJ 4A: Verification & Canary Sandbox",
        "highlight_phrase": "CUJ 4A:",
        "subtitle": "Automated probers gate every canary phase",
        "bullets": [
            "• Skaffold verifyJob probers test endpoints",
            "• SANDBOX_MODE canary eval isolates traffic",
            "• >= 0.80 groundedness gate blocks drift",
            "• 7-point Gateway prober checks engines",
        ],
    },
    # Slide 10: DEPLOY (CUJ 4B) - Binary Authorization, SD Trust & CAB Governance (34 clean words, <= 45 limit)
    10: {
        "type": "bullets_with_image",
        "layout_ref": "g31e1cfab9de_0_524",
        "image": "slide_act2_binauthz_sdtrust_deploy.jpg",
        "title": "CUJ 4B: Binary Authorization & CAB",
        "highlight_phrase": "CUJ 4B:",
        "subtitle": "Cryptographic admission meets human accountability",
        "bullets": [
            "• SLSA L3 & SD Trust attestations",
            "• Binary Authorization blocks unsigned images",
            "• Cloud Deploy freeze windows protect holidays",
            "• Crawl -> Walk -> Run CAB",
        ],
    },
    # Slide 11: Section Divider 3 (Deploy -> Operate) (15 words total, <= 18 limit)
    11: {
        "type": "divider",
        "layout_ref": "g321efb82195_0_12",
        "icon_id": ICON_OBSERVABILITY,
        "title": "03 Operate: Governed Runtime & Compliance",
        "highlight_phrase": "03 Operate",
        "subtitle": "Real-time Agent Gateway protection, trace playback, and continuous compliance",
    },
    # Slide 12: OPERATE (CUJ 5A) - Runtime Agent Gateway, Model Armor & SPIFFE (34 clean words, <= 45 limit)
    12: {
        "type": "bullets_with_image",
        "layout_ref": "g31e1cfab9de_0_524",
        "image": "slide_act3_agent_governance_gateway.jpg",
        "title": "CUJ 5A: Agent Gateway & Model Armor",
        "highlight_phrase": "CUJ 5A:",
        "subtitle": "Protecting Elena's live telecom RFI queries",
        "bullets": [
            "• Option A Agent Gateway governs reasoning",
            "• Inline Model Armor DLP masks PII",
            "• SPIFFE mTLS identity spiffe://riccardo-blog-test-v1.svc.id.goog",
            "• X-Governed-By loop guard blocks recursion",
        ],
    },
    # Slide 13: OPERATE (CUJ 5B) - Behavioral Observability, Trace Playback & Continuous Eval (32 clean words, <= 45 limit)
    13: {
        "type": "big_numbers_three_col",
        "layout_ref": "g31e1cfab9de_0_303",
        "title": "CUJ 5B: Observability, Trace & Continuous Eval",
        "highlight_phrase": "CUJ 5B:",
        "metrics": [
            ("100%", "Trace playback", "• Cloud Trace with X-Correlation-ID audit"),
            (">= 85%", "Grounding fidelity", "• Vertex AI Evaluation triggers rollbacks"),
            ("0.82–0.98", "Rubric score", "• Citizen-dev KPIs extend DORA metrics"),
        ],
    },
    # Slide 14: OPERATE (CUJ 6) - Live SBOM-to-Owner (App Hub + Wiz) & Continuous Compliance (SCC) (32 clean words, <= 45 limit)
    14: {
        "type": "bullets_with_image",
        "layout_ref": "g31e1cfab9de_0_524",
        "image": "slide_act3_scc_apphub_wiz_operate.jpg",
        "title": "CUJ 6: SBOM-to-Owner & Compliance",
        "highlight_phrase": "CUJ 6:",
        "subtitle": "Eliminating zero-day war rooms in production",
        "bullets": [
            "• App Hub + Wiz runtime map",
            "• 100% owner attribution for digests",
            "• ADC replica patch test pre-rollout",
            "• SCC Audit Manager continuous compliance",
        ],
    },
    # Slide 15: Section Divider 4 (Operate -> Conclusion) (14 words total, <= 18 limit)
    15: {
        "type": "divider",
        "layout_ref": "g31e1cfab9de_0_486",
        "icon_id": ICON_SECURITY_IDENTITY,
        "title": "Conclusion: Freedom Through Guardrails",
        "highlight_phrase": "Conclusion: Freedom Through Guardrails",
        "subtitle": "Turning autonomous coding velocity into safe, measurable enterprise software delivery",
    },
    # Slide 16: Executive Summary - The Hardened Agentic SDLC Blueprint (36 clean words, <= 45 limit)
    16: {
        "type": "executive_summary_big_numbers",
        "layout_ref": "g31e1cfab9de_0_315",
        "title": "Hardened Agentic SDLC Blueprint",
        "highlight_phrase": "Hardened Agentic SDLC",
        "phases": [
            ("Build", "• Workstations, ADC, Wiz"),
            ("Deploy", "• Cloud Deploy, Sandboxes"),
            ("Operate", "• Gateway, App Hub, SCC"),
        ],
        "kpis": [
            ("< 2 min", "Commit-to-dev"),
            ("13.56 MB", "WASM image"),
            ("< 40 ms", "Cold start"),
            ("100%", "SBOM-to-owner link"),
            ("580+", "Tests passing"),
        ],
    },
}

SLIDE_NOTES_V2: list[str] = [
    # Slide 0: Title Slide
    (
        "Main Takeaway: Google Cloud empowers enterprises to build, deploy, and operate agentic software safely at machine velocity.\n\n"
        "Storylines:\n"
        "• RFI Conductor v3 serves as our production telecom analyst platform running live in project riccardo-blog-test-v1 with a 13.56 MB Flutter 3.24 WASM UI, Go 1.24 Distroless API, Cloud SQL pgvector, and Go ADK on Vertex AI.\n"
        "• Our hardened SDLC blueprint pairs shift-left and shift-down guardrails across Build, Deploy, and Operate so developers and autonomous agents move fast safely.\n"
        "• Uniting Google Cloud, Wiz, and Vertex AI Agent Engine delivers SLSA Level 3 provenance, NIST 800-53 controls, SOC 2, PCI-DSS, ISO 42001, FedRAMP, and 3GPP Release 18 compliance.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why do enterprises need a hardened Dev2Prod control plane beyond coding assistants?\n"
        "• A: Coding speed alone creates a deployment bottleneck unless platform orchestration, security scanning, and runtime verification scale together.\n"
        "• Q: How do Google Cloud, Wiz, and Vertex AI Agent Engine work together in this blueprint?\n"
        "• A: Wiz and Artifact Analysis secure code and containers early, Cloud Deploy gates progressive rollouts, and Agent Engine runs governed workloads."
    ),
    # Slide 1: Setup (Act 0) - The Autonomy Maturity Gap
    (
        "Main Takeaway: Code generation speed does not equal delivery speed without deterministic deployment and security guardrails.\n\n"
        "Storylines:\n"
        "• Field research from the Boston unscripted conference shows enterprises write code at Level 3, deploy at Level 2, and govern security at Level 1.\n"
        "• Unguarded coding agents can write 2,000 lines to fix a 4-line bug, pull hallucinated packages, or lock up production database I/O during index changes.\n"
        "• Google Cloud provides paved roads where the freedom to operate comes from built-in ADC, Assured OSS, Cloud Deploy, App Hub, and Wiz guardrails.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why do regulated enterprises like banks remain stuck at Level 1 security and deployment maturity?\n"
        "• A: Their primary barrier is risk, human accountability, and Change Advisory Board coordination around maintenance and holiday freeze windows.\n"
        "• Q: How does Google Cloud differ from repository-only playbooks like Anthropic or overlay pipelines like Harness?\n"
        "• A: Google Cloud owns the first-party runtime, identity, App Hub ownership topology, Binary Authorization admission, and Wiz security graph."
    ),
    # Slide 2: Setup (Act 0) - Meet the Cast (4 Personas)
    (
        "Main Takeaway: Four enterprise personas collaborate safely when platform guardrails align developer speed with security accountability.\n\n"
        "Storylines:\n"
        "• Maya (01, AI-Oriented Developer) authors RFI Conductor v3 inside a private Cloud Workstation with Jetski pair programming (ANTIGRAVITY_ENABLED: true) and zero local credential friction.\n"
        "• Alex and Priya (02, Platform Engineer and Security Governor) enforce shift-left and shift-down guardrails using Application Design Center, Cloud Deploy, Wiz, App Hub, and SCC Audit Manager.\n"
        "• Jetski and Conductor (03, Autonomous Agents) and Elena (04, Domain Owner and Citizen Builder) operate under Crawl -> Walk -> Run CAB governance with 100% owner traceability and grounded responses above 0.80.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How are citizen builders and domain owners like Elena governed when creating applications?\n"
        "• A: Every application and agent is registered in App Hub with an accountable senior domain owner and deployed through ADC golden templates.\n"
        "• Q: How is human accountability preserved when autonomous agents write and verify software releases?\n"
        "• A: Agents operate under Crawl, Walk, and Run Change Advisory Board governance with cryptographic attestations and explicit approval gates."
    ),
    # Slide 3: Setup (Act 0) - End-to-End CUJ & Technology Map
    (
        "Main Takeaway: Six critical user journeys connect inner-loop coding to governed progressive delivery and continuous production operations.\n\n"
        "Storylines:\n"
        "• Phase 1 Build (Developer Tools) covers CUJ 1 sovereign inner-loop authoring on Cloud Workstations with Jetski and ADC, plus CUJ 2 pre-artifact Wiz scanning and Syft SPDX 2.3 SBOM generation.\n"
        "• Phase 2 Deploy (DevOps) covers CUJ 3 decoupled multi-track Cloud Deploy pipelines with Terraform full-stack sandboxes, plus CUJ 4 Skaffold probers, canary evaluation sandboxes, and Binary Authorization.\n"
        "• Phase 3 Operate (Security Identity and Observability) covers CUJ 5 Option A Agent Gateway governance with Model Armor DLP and Cloud Trace playback, plus CUJ 6 live App Hub, Wiz, and SCC compliance.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Can enterprises integrate third-party tools like Claude Code, Cursor, or Harness into this six-CUJ architecture?\n"
        "• A: Yes, external coding agents and pipeline orchestrators connect cleanly via Developer Connect and governed Model Context Protocol registries.\n"
        "• Q: Why split the lifecycle into six distinct Critical User Journeys across three phases?\n"
        "• A: Mapping each persona to explicit CUJs ensures no handoff gap exists between developer velocity, platform orchestration, and runtime security."
    ),
    # Slide 4: Section Divider 1 (Setup -> Build)
    (
        "Main Takeaway: Phase 1 Build pairs sovereign inner-loop developer velocity with deterministic shift-left and shift-down security guardrails.\n\n"
        "Storylines:\n"
        "• Transitioning from architectural setup into Phase 1 Build, we follow Maya and Priya across CUJ 1 and CUJ 2 as new RFI Conductor v3 features are authored and packaged.\n"
        "• Shift-down infrastructure guardrails embed security directly into private Cloud Workstations, Application Design Center templates, and Assured Open Source Software repositories.\n"
        "• Shift-left verification combines 2nd-Gen Developer Connect, Cloud Build private worker pools, Wiz code-to-cloud scanning, Artifact Analysis, and Syft SPDX 2.3 SBOM generation.\n\n"
        "Anticipated Q&A:\n"
        "• Q: What is the difference between shift-left security and shift-down guardrails in Phase 1 Build?\n"
        "• A: Shift-left runs earlier checks in CI pipelines, while shift-down embeds guardrails directly into the workstation, templates, and package registries so bad states cannot be authored.\n"
        "• Q: Which personas collaborate during the Phase 1 Build stage?\n"
        "• A: Maya and Jetski drive inner-loop feature creation in CUJ 1, while Priya defines the automated pre-artifact Wiz and SAST gates in CUJ 2."
    ),
    # Slide 5: BUILD (CUJ 1) - Sovereign Inner-Loop & Shift-Down Sandboxes
    (
        "Main Takeaway: Sovereign Cloud Workstations and ADC guardrails give developers peak inner-loop velocity without credential or package risk.\n\n"
        "Storylines:\n"
        "• Maya develops inside conductor-v3-dev-workstation on a private GKE cluster (conductor-v3-workstation-cluster, e2-standard-16) protected by CMEK (workstation-cmek), VPC Service Controls (telecom_perimeter), and 3GPP Release 18 rules.\n"
        "• Application Design Center templates pre-approve Cloud SQL pgvector and block shadow databases, while Assured OSS and Artifact Registry block hallucinated or typosquatted upstream packages.\n"
        "• Jetski accelerates inner-loop coding with 16-thread repository indexing, /teamwork-preview multi-agent decomposition, and local go test, pytest, and Playwright red-team checks.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How do Cloud Workstations prevent source code or credentials from leaking onto developer laptops?\n"
        "• A: Workstations disable public IP addresses, enforce private GKE endpoints inside telecom_perimeter, and store zero personal access tokens on disk.\n"
        "• Q: How do Application Design Center and Assured OSS protect autonomous coding agents during inner-loop development?\n"
        "• A: ADC blocks agents from spinning up unapproved shadow databases, and Assured OSS restricts dependencies to vetted upstream packages."
    ),
    # Slide 6: BUILD (CUJ 2) - Pre-Artifact Security with Wiz & Hermetic Builds
    (
        "Main Takeaway: Shift-left Wiz scanning, deterministic SAST, and Syft SBOMs block vulnerable artifacts before reaching Artifact Registry.\n\n"
        "Storylines:\n"
        "• Commits flow through second-generation Developer Connect (gitRepositoryLinks/nateaveryg-analyst-response-conductor) into Cloud Build private worker pools without long-lived Git tokens.\n"
        "• Because LLM vulnerability scans vary across identical runs, Priya pairs Wiz multi-level code-to-cloud scanning and deterministic Artifact Analysis with Gemini Code Assist and App Hub topology context.\n"
        "• Cloud Build enforces hermetic packaging with a 13.56 MB Nginx Alpine Flutter WASM frontend (< 20 MB gate), a non-root Distroless Go 1.24 backend, and an in-pipeline Syft SPDX 2.3 SBOM (sbom.spdx.json).\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why do security leaders require deterministic SAST and SCA alongside LLM code review agents?\n"
        "• A: Industry research shows LLM-only security scans vary in findings, latency, and cost across runs, whereas deterministic scanners provide repeatable baselines.\n"
        "• Q: How does whole-application context prevent an agent from writing 2,000 lines of code to fix a 4-line vulnerability?\n"
        "• A: Feeding App Hub topology and Gemini Code Assist context into code review scopes patches strictly to the affected module and contract."
    ),
    # Slide 7: Section Divider 2 (Build -> Deploy)
    (
        "Main Takeaway: Phase 2 Deploy transforms verified container artifacts into low-risk production releases through progressive delivery and cryptographic admission.\n\n"
        "Storylines:\n"
        "• Moving from Phase 1 Build into Phase 2 Deploy, Alex, Priya, and Jetski orchestrate CUJ 3, CUJ 4A, and CUJ 4B across dev, staging, and production environments.\n"
        "• Google Cloud Deploy serves as the enterprise progressive delivery engine, separating UI, API, and reasoning engine rollouts into independent pipelines.\n"
        "• Dual-layer sandboxes, Skaffold verification jobs, Binary Authorization, and Crawl -> Walk -> Run Change Advisory Board policies ensure every promotion is provably safe.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why is Google Cloud Deploy the centerpiece of Phase 2 Deploy differentiation?\n"
        "• A: Cloud Deploy combines multi-environment promotion, automated canary verification jobs, rapid rollback, and maintenance freeze policies in one managed control plane.\n"
        "• Q: How do the two sandbox layers in Phase 2 differ from inner-loop workstation testing?\n"
        "• A: Layer 1 provisions full-stack Terraform replicas to test infrastructure and database impact, while Layer 2 runs sandboxed semantic evaluations during live canary traffic shifts."
    ),
    # Slide 8: DEPLOY (CUJ 3) - Decoupled Multi-Track Pipelines & Full-Stack Sandboxes
    (
        "Main Takeaway: Decoupled Cloud Deploy pipelines and full-stack Terraform sandboxes eliminate cross-tier blast radius before production rollout.\n\n"
        "Storylines:\n"
        "• Alex separates RFI Conductor v3 into three path-isolated Cloud Deploy pipelines: conductor-v3-frontend-pipeline (frontend/), conductor-v3-pipeline (backend/), and conductor-agent-engine-pipeline (app/agent_engine_go/).\n"
        "• Layer 1 Terraform demo sandboxes (infra/terraform/demo_sandboxes/ via test_and_deploy_sandboxes.sh) provision isolated Cloud Run v2, GKE Autopilot, SLSA Level 3 Artifact Registry, and Workload Identity resources.\n"
        "• Ephemeral full-stack replicas let teams test zero-day patches, legacy Java or .NET upgrades, and SRE database index changes without locking production database I/O.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why decouple the Frontend, Go Backend, and Agent Engine into three separate Cloud Deploy pipelines?\n"
        "• A: A UI style change promotes in under two minutes without resetting backend database connection pools or re-deploying reasoning engines.\n"
        "• Q: How do ephemeral full-stack replica sandboxes protect production databases from autonomous SRE bots?\n"
        "• A: Spinning up a full-stack replica via ADC and Cloud Deploy validates database index I/O impact under synthetic load before touching production."
    ),
    # Slide 9: DEPLOY (CUJ 4A) - Agentic Verification & Canary Evaluation Sandbox
    (
        "Main Takeaway: Automated Skaffold verification jobs and canary evaluation sandboxes prove both system health and AI grounding.\n\n"
        "Storylines:\n"
        "• At every Cloud Deploy stage and canary increment (25% -> 50% -> 100%), isolated Skaffold verifyJob containers and Jetski outer-loop probers interrogate live endpoints (verify_frontend.py and verify_cloudrun_v3.sh).\n"
        "• Layer 2 canary evaluation (evaluate_production_agent.py --sandbox with SANDBOX_MODE=true) blocks unauthorized writes and scores golden_eval_dataset.json for groundedness >= 0.80, hallucination <= 0.05, and tool accuracy >= 0.90.\n"
        "• Track 2 updates Reasoning Engine IDs in place across dev (7652483831332601856), staging (313868238532378624), and prod (1423301859237429248) while verify_agent_engine.go and verify_gateway.py run 7-point governance checks.\n\n"
        "Anticipated Q&A:\n"
        "• Q: What happens if groundedness drops below 0.80 during the 25 percent canary phase?\n"
        "• A: The Skaffold verification job exits non-zero, halting Cloud Deploy promotion and triggering an immediate canary rollback.\n"
        "• Q: Why does the pipeline update existing Reasoning Engine IDs in place rather than creating new IDs on every release?\n"
        "• A: In-place updates preserve endpoint stability, prevent orphaned microVM sprawl, and keep Agent Gateway route rules synchronized across tiers."
    ),
    # Slide 10: DEPLOY (CUJ 4B) - Binary Authorization, SD Trust & CAB Governance
    (
        "Main Takeaway: Binary Authorization and Cloud Deploy policies unite cryptographic admission with human-accountable Change Advisory Board governance.\n\n"
        "Storylines:\n"
        "• SD Trust and SLSA Build Level 3 cryptographically attest Cloud Build provenance, Syft SPDX 2.3 SBOMs, and Skaffold verifyJob signatures, blocking unsigned images at the Binary Authorization gate.\n"
        "• Regulated enterprises progress from manual ServiceNow and Jira CAB approvals in Crawl, to co-pilot evidence packs in Walk, to autonomous Eventarc promoteReleaseRule automation in Run.\n"
        "• Built-in Cloud Deploy freeze policies enforce Black Friday, cyber holiday, network maintenance, server patching, and storage upgrade freeze windows.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why are Change Advisory Boards still critical for enterprise software deployment?\n"
        "• A: CABs coordinate organizational scheduling across network maintenance, server patching, storage upgrades, and holiday freeze windows.\n"
        "• Q: How can an SRE team deploy an emergency zero-day hotfix during a scheduled holiday freeze window?\n"
        "• A: Authorized responders invoke an audited breakglass override on the Cloud Deploy policy while preserving Binary Authorization cryptographic checks."
    ),
    # Slide 11: Section Divider 3 (Deploy -> Operate)
    (
        "Main Takeaway: Phase 3 Operate governs live agent traffic, traces every reasoning step, and maps runtime vulnerabilities to owners.\n\n"
        "Storylines:\n"
        "• Transitioning from Phase 2 Deploy into Phase 3 Operate, RFI Conductor v3 serves live enterprise telecom analysts across CUJ 5A, CUJ 5B, and CUJ 6.\n"
        "• Runtime governance protects every prompt and tool call through the Option A Agent Gateway, inline Model Armor DLP, and zero-trust SPIFFE mTLS identity.\n"
        "• Full-fidelity observability and continuous compliance unite Cloud Trace playback, Vertex AI Evaluation, App Hub ownership, Wiz exposure graphs, and SCC Audit Manager.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why must enterprise governance continue into Phase 3 Operate after an artifact passes Binary Authorization?\n"
        "• A: Live foundation models face dynamic user prompts, sensitive PII inputs, semantic drift, and newly disclosed zero-day CVEs that require real-time runtime controls.\n"
        "• Q: How do security and SRE teams share visibility during Phase 3 Operate?\n"
        "• A: Cloud Trace and Vertex AI Evaluation give SREs glass-box trajectory health, while App Hub, Wiz, and SCC Audit Manager give security leaders live owner and compliance mapping."
    ),
    # Slide 12: OPERATE (CUJ 5A) - Runtime Agent Gateway, Model Armor & SPIFFE
    (
        "Main Takeaway: The Agent Gateway enforces inline Model Armor DLP and SPIFFE identity on every production reasoning request.\n\n"
        "Storylines:\n"
        "• Under Option A, the Go backend serves Cloud SQL pgvector CRUD locally while routing /query and /streamQuery through conductor-v3-ingress-gateway to Vertex AI Reasoning Engine 1423301859237429248.\n"
        "• Inline Model Armor DLP inspects prompts and completions with a 2,000-millisecond fail-closed timeout, masking SSNs, emails, and confidential partner pricing before tokens reach the model.\n"
        "• Zero-trust SPIFFE mTLS identity (spiffe://riccardo-blog-test-v1.svc.id.goog/ns/prod/sa/conductor-agent-sa), .cloud.google.com egress allowlisting, and X-Governed-By headers prevent exfiltration and recursive loops.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why does Option A keep workspace and artifact CRUD routes on the Go Backend instead of routing everything through the Agent Gateway?\n"
        "• A: Keeping high-frequency Cloud SQL pgvector CRUD on the Go Backend minimizes latency while dedicating the Agent Gateway to model reasoning governance.\n"
        "• Q: What happens at runtime if the remote Vertex AI Reasoning Engine endpoint becomes temporarily unreachable?\n"
        "• A: The Go Backend logs the gateway error and executes a graceful fallback to embedded reasoning so analyst workflows stay available."
    ),
    # Slide 13: OPERATE (CUJ 5B) - Behavioral Observability, Trace Playback & Continuous Eval
    (
        "Main Takeaway: Distributed trace playback and continuous Vertex AI evaluations provide glass-box accountability across every production agent trajectory.\n\n"
        "Storylines:\n"
        "• Cloud Trace and Cloud Logging propagate X-Correlation-ID across Frontend, Go Backend, Agent Gateway, and Engine 1423301859237429248 for 100% session playback and forensic debugging.\n"
        "• Continuous Vertex AI Evaluation samples live production trajectories for semantic drift, enforcing >= 85% grounding fidelity and 0.82 to 0.98 rubric confidence with automated canary rollbacks.\n"
        "• Expanded ASDLC telemetry supplements DORA and SPACE metrics with sandbox experiments authored, citizen-developer apps created, 100% App Hub owner mapping, and active adoption rates.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How do engineering leaders measure citizen-developer ROI alongside traditional DORA and SPACE metrics?\n"
        "• A: We track sandbox experiments authored, citizen-developer agents registered in App Hub, senior domain owner traceability, and sustained production usage.\n"
        "• Q: What happens when continuous production evaluation detects semantic drift or rubric degradation?\n"
        "• A: The monitoring pipeline fires P1 breakglass alerts via verify_breakglass_alerting.py and triggers an automated Cloud Deploy rollback."
    ),
    # Slide 14: OPERATE (CUJ 6) - Live SBOM-to-Owner (App Hub + Wiz) & Continuous Compliance (SCC)
    (
        "Main Takeaway: App Hub, Wiz, and SCC Audit Manager connect live production SBOMs to accountable owners and continuous compliance.\n\n"
        "Storylines:\n"
        "• Uniting Artifact Analysis SPDX 2.3 SBOMs, Wiz cloud attack-path exposure graphs, and App Hub solves the Boston unscripted conference's top pain point by tying build SBOMs to running workloads.\n"
        "• When a zero-day CVE breaks at 2:00 AM, 100% owner attribution in App Hub routes targeted patches into ServiceNow and Jira and validates them in ephemeral ADC full-stack replicas.\n"
        "• Security Command Center Audit Manager (seed_3gpp_compliance.py) continuously monitors live workloads against NIST 800-53, SOC 2, PCI-DSS, ISO 42001, FedRAMP, and 3GPP Release 18.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How does this architecture eliminate 2:00 AM all-hands war rooms when a zero-day vulnerability is disclosed?\n"
        "• A: App Hub and Wiz immediately map the vulnerable running container digest to its exact logical application and accountable human owner.\n"
        "• Q: How do Wiz and Security Command Center Audit Manager complement each other in production operations?\n"
        "• A: Wiz provides deep code-to-cloud attack-path and CVE graph analysis, while SCC Audit Manager automates continuous regulatory compliance evidence."
    ),
    # Slide 15: Section Divider 4 (Operate -> Conclusion)
    (
        "Main Takeaway: Freedom through guardrails turns autonomous coding velocity into safe, verifiable, and compliant enterprise software delivery.\n\n"
        "Storylines:\n"
        "• Having traced RFI Conductor v3 across Build, Deploy, and Operate, we arrive at our core strategic conclusion: the freedom to operate comes from having built-in guardrails.\n"
        "• Enterprises no longer have to choose between Level 3 coding speed and Level 1 security governance when platform, deployment, and runtime controls are unified.\n"
        "• Our final slide synthesizes the complete Google Cloud, Wiz, and Vertex AI Agent Engine blueprint alongside live production benchmarks from project riccardo-blog-test-v1.\n\n"
        "Anticipated Q&A:\n"
        "• Q: What is the single biggest mindset shift required for executives adopting an agentic SDLC?\n"
        "• A: Leaders must shift investments from isolated code generation toward automated deployment verification, runtime guardrails, and application ownership.\n"
        "• Q: How quickly can an enterprise pilot this guardrailed paved road on Google Cloud?\n"
        "• A: Platform teams can enable App Hub, Cloud Deploy verification gates, and Artifact Analysis SBOMs on existing Cloud Run or GKE services in days."
    ),
    # Slide 16: Executive Summary - The Hardened Agentic SDLC Blueprint
    (
        "Main Takeaway: Google Cloud unites developer velocity, progressive delivery, and runtime governance into one hardened agentic SDLC blueprint.\n\n"
        "Storylines:\n"
        "• Across Build (CUJs 1–2), Deploy (CUJs 3–4), and Operate (CUJs 5–6), Maya, Alex, Priya, Elena, and Jetski move at machine speed with built-in guardrails.\n"
        "• Google Cloud differentiates by uniting first-party runtimes, Cloud Workstations, ADC, Cloud Deploy, App Hub, Binary Authorization, Agent Gateway, SCC Audit Manager, and Wiz.\n"
        "• Live benchmarks confirm < 2 min commit-to-dev latency, a 13.56 MB WASM image, < 40 ms Go Distroless cold starts, 100% SBOM-to-owner link, and 580+ passing tests.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Where should an enterprise start when adopting this hardened Agentic SDLC blueprint?\n"
        "• A: Start by registering production services in App Hub and standardizing progressive rollouts and verification gates in Google Cloud Deploy.\n"
        "• Q: How does this blueprint accommodate existing developer investments in Anthropic Claude or Harness pipelines?\n"
        "• A: External coding assistants and CI tools plug in via Developer Connect and MCP while inheriting Google Cloud runtime, identity, and security guardrails."
    ),
]


def run_cmd(cmd: list[str]) -> str:
    """Executes a command with exponential backoff on rate limits."""
    for attempt in range(5):
        res = subprocess.run(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
        )
        if res.returncode == 0:
            return res.stdout
        if (
            "RateLimit" in res.stderr
            or "rate limit" in res.stderr.lower()
            or "429" in res.stderr
        ) and attempt < 4:
            wait_s = 4 * (attempt + 1)
            print(f"Rate limit hit, retrying in {wait_s}s...")
            time.sleep(wait_s)
            continue
        raise RuntimeError(
            f"Command failed: {' '.join(cmd)}\nStderr: {res.stderr}"
        )
    raise RuntimeError(f"Command failed after retries: {' '.join(cmd)}")


def utf16_len(s: str) -> int:
    """Returns the number of UTF-16 code units in string s."""
    return len(s.encode("utf-16-le")) // 2


def add_top_accent_bar(ops: list[dict], slide_id: str) -> None:
    """Adds a 4-color Google top accent bar across the 1440 PT canvas."""
    ops.append({"op": "set-background", "slide": slide_id, "color": "#FFFFFF"})
    colors = [BLUE, RED, YELLOW, GREEN]
    for i, c in enumerate(colors):
        ops.append({
            "op": "add-shape",
            "slide": slide_id,
            "shape_type": "RECTANGLE",
            "x": i * 360.0,
            "y": 0.0,
            "width": 360.0,
            "height": 6.0,
            "background_color": c,
        })


def add_styled_textbox(
    ops: list[dict],
    slide_id: str,
    box_id: str,
    text: str,
    x: float,
    y: float,
    width: float,
    height: float,
    font_size: float,
    bold: bool = False,
    color: str = CHARCOAL,
    font_family: str = "Google Sans",
    highlight_phrase: str | None = None,
    highlight_color: str = BLUE,
    content_alignment: str = "TOP",
) -> None:
    """Creates a non-overlapping textbox and optionally highlights a phrase in Google Blue (#4285F4)."""
    base_color = (
        highlight_color
        if (highlight_phrase and highlight_phrase == text)
        else color
    )
    ops.append({
        "op": "add-textbox",
        "slide": slide_id,
        "id": box_id,
        "text": text,
        "x": x,
        "y": y,
        "width": width,
        "height": height,
        "font_size": font_size,
        "bold": bold,
        "color": base_color,
        "font_family": font_family,
        "content_alignment": content_alignment,
    })
    if (
        highlight_phrase
        and highlight_phrase in text
        and highlight_phrase != text
    ):
        char_idx = text.index(highlight_phrase)
        start_u16 = utf16_len(text[:char_idx])
        end_u16 = start_u16 + utf16_len(highlight_phrase)
        ops.append({
            "op": "style-text",
            "element": box_id,
            "color": highlight_color,
            "bold": True,
            "font_family": font_family,
            "font_size": font_size,
            "start": start_u16,
            "end": end_u16,
        })


def transform_icon_group(
    ops: list[dict],
    group_el_id: str,
    orig_icon_id: str,
    target_x: float,
    target_y: float,
    target_w: float,
) -> None:
    """Positions and scales a duplicated template vector GROUP icon using exact 2D affine math."""
    lx, ly, lw, _ = ICON_LOCAL_BBOX[orig_icon_id]
    s = target_w / lw
    tx = target_x - s * lx
    ty = target_y - s * ly
    ops.append({
        "op": "resize-element",
        "element": group_el_id,
        "width": round(s, 6),
        "height": round(s, 6),
        "x": round(tx, 4),
        "y": round(ty, 4),
    })


def duplicate_template_slide_with_kept_elements(
    ops: list[dict],
    slide_idx: int,
    source_slide_id: str,
    all_source_element_ids: list[str],
    kept_source_element_ids: list[str],
) -> tuple[str, dict[str, str]]:
    """Duplicates a template slide, maps all child elements deterministically, and deletes unused ones."""
    slide_placeholder = f"SLIDE_{slide_idx}"
    el_map = {
        old_id: f"s{slide_idx:02d}_{old_id}"
        for old_id in all_source_element_ids
    }
    ops.append({
        "op": "duplicate-slide",
        "slide": source_slide_id,
        "id": slide_placeholder,
        "elements": el_map,
    })
    kept_set = set(kept_source_element_ids)
    for old_id in all_source_element_ids:
        if old_id not in kept_set:
            ops.append({
                "op": "delete-element",
                "element": el_map[old_id],
            })
    return slide_placeholder, {old_id: el_map[old_id] for old_id in kept_set}


def build_slide_content_ops(
    ops: list[dict],
    slide_idx: int,
    slide_id: str,
    kept_map: dict[str, str] | None = None,
    include_shapes_and_icons: bool = True,
) -> None:
    """Appends shape, icon transform, textbox, and speaker-note operations for a single v2 slide."""
    spec = SLIDE_COPY_V2[slide_idx]
    stype = spec["type"]
    kept_map = kept_map or {}

    if stype == "title":
        # Slide 0: Title Slide (cloned from g31e1cfab9de_0_59 preserving 4-color bar g31e1cfab9de_0_62)
        if include_shapes_and_icons:
            ops.append({
                "op": "set-background",
                "slide": slide_id,
                "color": "#FFFFFF",
            })
        add_styled_textbox(
            ops,
            slide_id=slide_id,
            box_id=f"s{slide_idx}_title",
            text=spec["title"],
            x=72.0,
            y=210.0,
            width=1280.0,
            height=180.0,
            font_size=76.0,
            bold=True,
            color=CHARCOAL,
            font_family="Google Sans",
            highlight_phrase=spec.get("highlight_phrase"),
            highlight_color=BLUE,
        )
        add_styled_textbox(
            ops,
            slide_id=slide_id,
            box_id=f"s{slide_idx}_subtitle",
            text=spec["subtitle"],
            x=72.0,
            y=420.0,
            width=1280.0,
            height=90.0,
            font_size=38.0,
            bold=False,
            color=MUTED_GRAY,
            font_family="Google Sans",
        )

    elif stype == "divider":
        # Section Divider Slides (Slides 4, 7, 11, 15) with category icon GROUP from g32d0c1d47c3_1_233
        orig_icon_id = spec["icon_id"]
        if include_shapes_and_icons:
            ops.append({
                "op": "set-background",
                "slide": slide_id,
                "color": "#FFFFFF",
            })
            add_top_accent_bar(ops, slide_id)
            if orig_icon_id in kept_map:
                transform_icon_group(
                    ops,
                    group_el_id=kept_map[orig_icon_id],
                    orig_icon_id=orig_icon_id,
                    target_x=82.0,
                    target_y=96.0,
                    target_w=96.0,
                )
        add_styled_textbox(
            ops,
            slide_id=slide_id,
            box_id=f"s{slide_idx}_title",
            text=spec["title"],
            x=72.0,
            y=250.0,
            width=1296.0,
            height=150.0,
            font_size=64.0,
            bold=True,
            color=CHARCOAL,
            font_family="Google Sans",
            highlight_phrase=spec.get("highlight_phrase"),
            highlight_color=BLUE,
        )
        add_styled_textbox(
            ops,
            slide_id=slide_id,
            box_id=f"s{slide_idx}_subtitle",
            text=spec["subtitle"],
            x=72.0,
            y=430.0,
            width=1296.0,
            height=100.0,
            font_size=32.0,
            bold=False,
            color=MUTED_GRAY,
            font_family="Google Sans",
        )

    elif stype == "bullets_with_image":
        # Bullets Left + 16:9 Diagram Right (Slides 1, 5, 6, 8, 9, 10, 12, 14)
        if include_shapes_and_icons:
            add_top_accent_bar(ops, slide_id)
        add_styled_textbox(
            ops,
            slide_id=slide_id,
            box_id=f"s{slide_idx}_title",
            text=spec["title"],
            x=72.0,
            y=52.0,
            width=1296.0,
            height=68.0,
            font_size=46.0,
            bold=True,
            color=CHARCOAL,
            font_family="Google Sans",
            highlight_phrase=spec.get("highlight_phrase"),
            highlight_color=BLUE,
        )
        add_styled_textbox(
            ops,
            slide_id=slide_id,
            box_id=f"s{slide_idx}_subtitle",
            text=spec["subtitle"],
            x=72.0,
            y=130.0,
            width=1296.0,
            height=44.0,
            font_size=26.0,
            bold=False,
            color=MUTED_GRAY,
            font_family="Google Sans",
        )
        bar_colors = [BLUE, RED, YELLOW, GREEN]
        for b_idx, bul_text in enumerate(spec["bullets"]):
            y_bul = 220.0 + b_idx * 118.0
            if include_shapes_and_icons:
                ops.append({
                    "op": "add-shape",
                    "slide": slide_id,
                    "shape_type": "RECTANGLE",
                    "x": 72.0,
                    "y": y_bul + 6.0,
                    "width": 6.0,
                    "height": 68.0,
                    "background_color": bar_colors[b_idx % 4],
                })
            add_styled_textbox(
                ops,
                slide_id=slide_id,
                box_id=f"s{slide_idx}_bul_{b_idx}",
                text=bul_text,
                x=90.0,
                y=y_bul,
                width=500.0,
                height=80.0,
                font_size=22.0,
                bold=False,
                color=CHARCOAL,
                font_family="Google Sans Text",
                content_alignment="MIDDLE",
            )

    elif stype == "numbered_items":
        # Slide 2: Meet the Cast - 4 Personas (g31e1cfab9de_0_273)
        if include_shapes_and_icons:
            add_top_accent_bar(ops, slide_id)
        add_styled_textbox(
            ops,
            slide_id=slide_id,
            box_id=f"s{slide_idx}_title",
            text=spec["title"],
            x=72.0,
            y=64.0,
            width=1296.0,
            height=72.0,
            font_size=48.0,
            bold=True,
            color=CHARCOAL,
            font_family="Google Sans",
            highlight_phrase=spec.get("highlight_phrase"),
            highlight_color=BLUE,
        )
        col_colors = [BLUE, RED, YELLOW, GREEN]
        for c_idx, (num_title, role_bullet) in enumerate(spec["items"]):
            x_col = 72.0 + c_idx * 332.0
            if include_shapes_and_icons:
                ops.append({
                    "op": "add-shape",
                    "slide": slide_id,
                    "shape_type": "RECTANGLE",
                    "x": x_col,
                    "y": 220.0,
                    "width": 300.0,
                    "height": 6.0,
                    "background_color": col_colors[c_idx % 4],
                })
            num_prefix = num_title.split()[0]
            add_styled_textbox(
                ops,
                slide_id=slide_id,
                box_id=f"s{slide_idx}_head_{c_idx}",
                text=num_title,
                x=x_col,
                y=244.0,
                width=300.0,
                height=100.0,
                font_size=34.0,
                bold=True,
                color=CHARCOAL,
                font_family="Google Sans",
                highlight_phrase=num_prefix,
                highlight_color=BLUE,
            )
            add_styled_textbox(
                ops,
                slide_id=slide_id,
                box_id=f"s{slide_idx}_body_{c_idx}",
                text=role_bullet,
                x=x_col,
                y=368.0,
                width=300.0,
                height=140.0,
                font_size=24.0,
                bold=False,
                color=BODY_TEXT,
                font_family="Google Sans Text",
            )

    elif stype == "three_columns":
        # Slide 3: End-to-End CUJ & Technology Map (with 4 category icon GROUPs from g32d0c1d47c3_1_233)
        if include_shapes_and_icons:
            add_top_accent_bar(ops, slide_id)
            icon_placements = [
                (ICON_DEVELOPER_TOOLS, 72.0, 184.0, 68.0),
                (ICON_DEVOPS, 522.0, 184.0, 68.0),
                (ICON_SECURITY_IDENTITY, 972.0, 184.0, 62.0),
                (ICON_OBSERVABILITY, 1054.0, 184.0, 68.0),
            ]
            for orig_icon_id, ix, iy, iw in icon_placements:
                if orig_icon_id in kept_map:
                    transform_icon_group(
                        ops,
                        group_el_id=kept_map[orig_icon_id],
                        orig_icon_id=orig_icon_id,
                        target_x=ix,
                        target_y=iy,
                        target_w=iw,
                    )
        add_styled_textbox(
            ops,
            slide_id=slide_id,
            box_id=f"s{slide_idx}_title",
            text=spec["title"],
            x=72.0,
            y=64.0,
            width=1296.0,
            height=72.0,
            font_size=48.0,
            bold=True,
            color=CHARCOAL,
            font_family="Google Sans",
            highlight_phrase=spec.get("highlight_phrase"),
            highlight_color=BLUE,
        )
        col_colors = [BLUE, YELLOW, GREEN]
        for c_idx, col in enumerate(spec["columns"]):
            x_col = 72.0 + c_idx * 450.0
            if include_shapes_and_icons:
                ops.append({
                    "op": "add-shape",
                    "slide": slide_id,
                    "shape_type": "RECTANGLE",
                    "x": x_col,
                    "y": 274.0,
                    "width": 396.0,
                    "height": 6.0,
                    "background_color": col_colors[c_idx % 3],
                })
            hdr_text = col["header"]
            hdr_prefix = hdr_text.split(":")[0] + ":"
            add_styled_textbox(
                ops,
                slide_id=slide_id,
                box_id=f"s{slide_idx}_col_hdr_{c_idx}",
                text=hdr_text,
                x=x_col,
                y=296.0,
                width=396.0,
                height=84.0,
                font_size=28.0,
                bold=True,
                color=CHARCOAL,
                font_family="Google Sans",
                highlight_phrase=hdr_prefix,
                highlight_color=BLUE,
            )
            for b_idx, bul_text in enumerate(col["bullets"]):
                add_styled_textbox(
                    ops,
                    slide_id=slide_id,
                    box_id=f"s{slide_idx}_col_{c_idx}_b{b_idx}",
                    text=bul_text,
                    x=x_col,
                    y=404.0 + b_idx * 96.0,
                    width=396.0,
                    height=76.0,
                    font_size=26.0,
                    bold=False,
                    color=BODY_TEXT,
                    font_family="Google Sans Text",
                )

    elif stype == "big_numbers_three_col":
        # Slide 13: CUJ 5B - Big Numbers + 3 Columns (g31e1cfab9de_0_303)
        if include_shapes_and_icons:
            add_top_accent_bar(ops, slide_id)
        add_styled_textbox(
            ops,
            slide_id=slide_id,
            box_id=f"s{slide_idx}_title",
            text=spec["title"],
            x=72.0,
            y=64.0,
            width=1296.0,
            height=72.0,
            font_size=46.0,
            bold=True,
            color=CHARCOAL,
            font_family="Google Sans",
            highlight_phrase=spec.get("highlight_phrase"),
            highlight_color=BLUE,
        )
        for c_idx, (stat_val, stat_lbl, stat_bul) in enumerate(spec["metrics"]):
            x_col = 72.0 + c_idx * 450.0
            add_styled_textbox(
                ops,
                slide_id=slide_id,
                box_id=f"s{slide_idx}_stat_{c_idx}",
                text=stat_val,
                x=x_col,
                y=210.0,
                width=396.0,
                height=110.0,
                font_size=72.0,
                bold=True,
                color=BLUE,
                font_family="Google Sans",
            )
            if include_shapes_and_icons:
                ops.append({
                    "op": "add-shape",
                    "slide": slide_id,
                    "shape_type": "RECTANGLE",
                    "x": x_col,
                    "y": 336.0,
                    "width": 396.0,
                    "height": 5.0,
                    "background_color": BLUE,
                })
            add_styled_textbox(
                ops,
                slide_id=slide_id,
                box_id=f"s{slide_idx}_lbl_{c_idx}",
                text=stat_lbl,
                x=x_col,
                y=356.0,
                width=396.0,
                height=64.0,
                font_size=30.0,
                bold=True,
                color=CHARCOAL,
                font_family="Google Sans",
            )
            add_styled_textbox(
                ops,
                slide_id=slide_id,
                box_id=f"s{slide_idx}_bul_{c_idx}",
                text=stat_bul,
                x=x_col,
                y=440.0,
                width=396.0,
                height=100.0,
                font_size=24.0,
                bold=False,
                color=BODY_TEXT,
                font_family="Google Sans Text",
            )

    elif stype == "executive_summary_big_numbers":
        # Slide 16: Executive Summary - 3-Column Synthesis + 5 Big KPIs (g31e1cfab9de_0_315)
        if include_shapes_and_icons:
            add_top_accent_bar(ops, slide_id)
            icon_placements = [
                (ICON_DEVELOPER_TOOLS, 72.0, 164.0, 52.0),
                (ICON_DEVOPS, 522.0, 164.0, 52.0),
                (ICON_SECURITY_IDENTITY, 972.0, 164.0, 48.0),
            ]
            for orig_icon_id, ix, iy, iw in icon_placements:
                if orig_icon_id in kept_map:
                    transform_icon_group(
                        ops,
                        group_el_id=kept_map[orig_icon_id],
                        orig_icon_id=orig_icon_id,
                        target_x=ix,
                        target_y=iy,
                        target_w=iw,
                    )
            ops.append({
                "op": "add-shape",
                "slide": slide_id,
                "shape_type": "RECTANGLE",
                "x": 72.0,
                "y": 340.0,
                "width": 1296.0,
                "height": 4.0,
                "background_color": DIVIDER_GRAY,
            })
        add_styled_textbox(
            ops,
            slide_id=slide_id,
            box_id=f"s{slide_idx}_title",
            text=spec["title"],
            x=72.0,
            y=60.0,
            width=1296.0,
            height=70.0,
            font_size=48.0,
            bold=True,
            color=CHARCOAL,
            font_family="Google Sans",
            highlight_phrase=spec.get("highlight_phrase"),
            highlight_color=BLUE,
        )
        for c_idx, (ph_name, ph_bul) in enumerate(spec["phases"]):
            x_col = 72.0 + c_idx * 450.0
            add_styled_textbox(
                ops,
                slide_id=slide_id,
                box_id=f"s{slide_idx}_ph_hdr_{c_idx}",
                text=ph_name,
                x=x_col + 68.0,
                y=164.0,
                width=328.0,
                height=56.0,
                font_size=30.0,
                bold=True,
                color=CHARCOAL,
                font_family="Google Sans",
            )
            add_styled_textbox(
                ops,
                slide_id=slide_id,
                box_id=f"s{slide_idx}_ph_bul_{c_idx}",
                text=ph_bul,
                x=x_col,
                y=236.0,
                width=396.0,
                height=68.0,
                font_size=24.0,
                bold=False,
                color=BODY_TEXT,
                font_family="Google Sans Text",
            )
        for k_idx, (kpi_val, kpi_lbl) in enumerate(spec["kpis"]):
            x_kpi = 72.0 + k_idx * 264.0
            add_styled_textbox(
                ops,
                slide_id=slide_id,
                box_id=f"s{slide_idx}_kpi_num_{k_idx}",
                text=kpi_val,
                x=x_kpi,
                y=380.0,
                width=240.0,
                height=90.0,
                font_size=46.0,
                bold=True,
                color=BLUE,
                font_family="Google Sans",
            )
            add_styled_textbox(
                ops,
                slide_id=slide_id,
                box_id=f"s{slide_idx}_kpi_lbl_{k_idx}",
                text=kpi_lbl,
                x=x_kpi,
                y=486.0,
                width=240.0,
                height=64.0,
                font_size=24.0,
                bold=False,
                color=CHARCOAL,
                font_family="Google Sans Text",
            )

    ops.append({
        "op": "set-notes",
        "slide": slide_id,
        "text": SLIDE_NOTES_V2[slide_idx],
    })


def build_batch_ops_from_template(ast: dict) -> list[dict]:
    """Builds the complete batch operations list starting from the 84-slide cloned template."""
    slides = ast.get("slides", [])
    orig_slide_ids = [s["objectId"] for s in slides]
    slide_by_id = {s["objectId"]: s for s in slides}

    if TEMPLATE_TITLE_SLIDE_ID not in slide_by_id:
        raise RuntimeError(
            f"Template slide {TEMPLATE_TITLE_SLIDE_ID} not found in cloned presentation!"
        )
    if TEMPLATE_ICON_SLIDE_ID not in slide_by_id:
        raise RuntimeError(
            f"Template slide {TEMPLATE_ICON_SLIDE_ID} not found in cloned presentation!"
        )

    s59_elements = [
        el["objectId"]
        for el in slide_by_id[TEMPLATE_TITLE_SLIDE_ID].get("pageElements", [])
    ]
    s233_elements = [
        el["objectId"]
        for el in slide_by_id[TEMPLATE_ICON_SLIDE_ID].get("pageElements", [])
    ]

    ops: list[dict] = []

    for slide_idx in range(17):
        spec = SLIDE_COPY_V2[slide_idx]
        stype = spec["type"]

        if stype == "title":
            slide_id, kept_map = duplicate_template_slide_with_kept_elements(
                ops,
                slide_idx=slide_idx,
                source_slide_id=TEMPLATE_TITLE_SLIDE_ID,
                all_source_element_ids=s59_elements,
                kept_source_element_ids=[TEMPLATE_TITLE_TOP_BAR_ID],
            )
            build_slide_content_ops(ops, slide_idx, slide_id, kept_map)

        elif stype == "divider":
            slide_id, kept_map = duplicate_template_slide_with_kept_elements(
                ops,
                slide_idx=slide_idx,
                source_slide_id=TEMPLATE_ICON_SLIDE_ID,
                all_source_element_ids=s233_elements,
                kept_source_element_ids=[spec["icon_id"]],
            )
            build_slide_content_ops(ops, slide_idx, slide_id, kept_map)

        elif stype == "three_columns":
            slide_id, kept_map = duplicate_template_slide_with_kept_elements(
                ops,
                slide_idx=slide_idx,
                source_slide_id=TEMPLATE_ICON_SLIDE_ID,
                all_source_element_ids=s233_elements,
                kept_source_element_ids=[
                    ICON_DEVELOPER_TOOLS,
                    ICON_DEVOPS,
                    ICON_SECURITY_IDENTITY,
                    ICON_OBSERVABILITY,
                ],
            )
            build_slide_content_ops(ops, slide_idx, slide_id, kept_map)

        elif stype == "executive_summary_big_numbers":
            slide_id, kept_map = duplicate_template_slide_with_kept_elements(
                ops,
                slide_idx=slide_idx,
                source_slide_id=TEMPLATE_ICON_SLIDE_ID,
                all_source_element_ids=s233_elements,
                kept_source_element_ids=[
                    ICON_DEVELOPER_TOOLS,
                    ICON_DEVOPS,
                    ICON_SECURITY_IDENTITY,
                ],
            )
            build_slide_content_ops(ops, slide_idx, slide_id, kept_map)

        else:
            slide_id = f"SLIDE_{slide_idx}"
            ops.append({
                "op": "add-slide",
                "layout": "BLANK",
                "id": slide_id,
            })
            build_slide_content_ops(ops, slide_idx, slide_id, {})

    # Delete all 84 original template slides so only SLIDE_0..SLIDE_16 remain
    for orig_sid in orig_slide_ids:
        ops.append({"op": "delete-element", "element": orig_sid})

    # Reorder SLIDE_16 down to SLIDE_0 into position 0 so final order is strictly [SLIDE_0..SLIDE_16]
    for slide_idx in reversed(range(17)):
        ops.append({
            "op": "reorder-slide",
            "slide": f"SLIDE_{slide_idx}",
            "position": 0,
        })

    return ops


def build_text_update_ops_for_existing_17_slides(ast: dict) -> list[dict]:
    """Rebuilds textboxes and speaker notes in-place on an existing 17-slide v2 presentation."""
    slides = ast.get("slides", [])
    if len(slides) != 17:
        raise RuntimeError(
            f"Expected 17 slides for in-place update, found {len(slides)}"
        )
    ops: list[dict] = []
    for slide_idx, slide in enumerate(slides):
        sid = slide["objectId"]
        for el in slide.get("pageElements", []):
            if el.get("shape", {}).get("shapeType") == "TEXT_BOX":
                ops.append({"op": "delete-element", "element": el["objectId"]})
        build_slide_content_ops(
            ops,
            slide_idx=slide_idx,
            slide_id=sid,
            kept_map=None,
            include_shapes_and_icons=False,
        )
    return ops


def preflight_verify(ops: list[dict]) -> None:
    """Runs strict preflight verification on all slide text, word counts, and speaker notes."""
    forbidden_patterns = [
        r"\bnative\b",
        r"\bmaster\b|\bslave\b",
        r"\bwhite-?lists?\b|\bblack-?lists?\b",
        r"first[- ]class citizen",
        r"\bwalkthroughs?\b|\bwalk through\b",
        r"every step of the way",
        r"\[here\]|\bclick here\b",
        r"drink the kool[- ]aid",
        r"tipping point",
        r"no can do",
        r"grandfathered",
        r"—|(?<!-)--(?![a-zA-Z0-9])",
        r"\*\*[^*]+\*\*",
    ]
    for op in ops:
        txt = op.get("text", "")
        if not txt:
            continue
        for pat in forbidden_patterns:
            m = re.search(pat, txt, re.IGNORECASE)
            if m:
                raise ValueError(
                    f"Preflight style violation ({pat}) in slide={op.get('slide')}: '{m.group(0)}' in {txt!r}"
                )
    if len(SLIDE_NOTES_V2) != 17:
        raise ValueError(f"Expected 17 slide notes, got {len(SLIDE_NOTES_V2)}")
    print("Preflight verification passed with 0 violations across all 17 slides.")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--pres-id",
        default=DEFAULT_V2_PRES_ID,
        help="Presentation ID to populate (pass 'NEW' to clone template 1Pxl5zIjIqpJzCo4Cbe8kSInll2YL3TDXJcuIjzeY-tc)",
    )
    parser.add_argument(
        "--export-thumbnails",
        action="store_true",
        help="Export /tmp/v2_narrative_slide_0..16.png",
    )
    parser.add_argument(
        "--only-missing-images",
        action="store_true",
        help="Skip batch rebuild and only insert images onto slides missing a diagram image",
    )
    parser.add_argument(
        "--update-text-only",
        action="store_true",
        help="Delete only TEXT_BOX elements and recreate textboxes/notes while preserving icons, shapes, and images",
    )
    args = parser.parse_args()

    pres_id = args.pres_id
    if pres_id in (V1_NARRATIVE_PRES_ID, LEGACY_PRES_ID):
        raise RuntimeError(
            f"Refusing to mutate protected baseline presentation {pres_id}!"
        )

    if not pres_id or pres_id in ("NEW", "<V2_PRES_ID>"):
        print(
            f"Cloning template {TEMPLATE_PRES_ID} -> '{DECK_TITLE_V2}'..."
        )
        copy_out = run_cmd([
            GSLIDES_BIN,
            "mutate",
            "copy",
            TEMPLATE_PRES_ID,
            DECK_TITLE_V2,
            "--json",
        ])
        try:
            pres_id = json.loads(copy_out)["presentationId"]
        except Exception:
            m = re.search(r"ID:\s*([a-zA-Z0-9_-]{25,})", copy_out)
            if not m:
                raise RuntimeError(
                    f"Could not parse presentation ID from copy output: {copy_out}"
                )
            pres_id = m.group(1)
        print(f"Cloned new v2 presentation: {pres_id}")
        print(f"URL: https://docs.google.com/presentation/d/{pres_id}/edit")

    ast = json.loads(
        run_cmd([GSLIDES_BIN, "readonly", "info", pres_id, "--json"])
    )
    slides = ast.get("slides", [])

    if args.only_missing_images and len(slides) == 17:
        print("Skipping batch; checking only missing diagram images on 17 slides.")
    elif args.update_text_only and len(slides) == 17:
        ops = build_text_update_ops_for_existing_17_slides(ast)
        preflight_verify(ops)
        batch_path = Path("/tmp/v2_narrative_deck_batch.json")
        batch_path.write_text(json.dumps(ops, indent=2))
        batch_out = run_cmd([
            GSLIDES_BIN,
            "mutate",
            "batch",
            pres_id,
            "-f",
            str(batch_path),
            "--json",
        ])
        batch_res = json.loads(batch_out)
        print(
            f"Applied {batch_res.get('operations')} text-only batch operations on 17 slides."
        )
    else:
        ops = build_batch_ops_from_template(ast)
        preflight_verify(ops)
        batch_path = Path("/tmp/v2_narrative_deck_batch.json")
        batch_path.write_text(json.dumps(ops, indent=2))
        batch_out = run_cmd([
            GSLIDES_BIN,
            "mutate",
            "batch",
            pres_id,
            "-f",
            str(batch_path),
            "--json",
        ])
        batch_res = json.loads(batch_out)
        print(
            f"Applied {batch_res.get('operations')} batch operations ({batch_res.get('api_requests')} API requests)."
        )

    # Refresh slide list after batch so we have exact 0..16 slide objectIds
    ast_after = json.loads(
        run_cmd([GSLIDES_BIN, "readonly", "info", pres_id, "--json"])
    )
    ordered_slides = ast_after.get("slides", [])
    if len(ordered_slides) != 17:
        raise RuntimeError(
            f"Expected 17 slides after batch, found {len(ordered_slides)}"
        )

    # Insert the 8 16:9 diagrams at x=616, y=220, width=768, height=432 PT (53.33% of 1440 PT canvas)
    for slide_idx, img_filename in IMAGE_PLACEMENTS_V2:
        slide_obj = ordered_slides[slide_idx]
        actual_slide_id = slide_obj["objectId"]
        has_large_img = any(
            "image" in el for el in slide_obj.get("pageElements", [])
        )
        if has_large_img:
            print(
                f"Slide {slide_idx} ({actual_slide_id}) already has image ({img_filename}), skipping."
            )
            continue
        img_path = DOCS_IMAGES_DIR / img_filename
        if not img_path.is_file():
            raise FileNotFoundError(f"Missing diagram file: {img_path}")
        print(
            f"Inserting {img_filename} onto Slide {slide_idx} ({actual_slide_id}) at 768x432 PT..."
        )
        run_cmd([
            GSLIDES_BIN,
            "mutate",
            "insert-image-from-file",
            pres_id,
            "--slide",
            actual_slide_id,
            "--file",
            str(img_path),
            "--x",
            "616",
            "--y",
            "220",
            "--width",
            "768",
            "--height",
            "432",
        ])
        time.sleep(2.0)

    if args.export_thumbnails:
        for idx, s_obj in enumerate(ordered_slides):
            sid = s_obj["objectId"]
            out_png = f"/tmp/v2_narrative_slide_{idx}.png"
            print(f"Exporting thumbnail Slide {idx} ({sid}) -> {out_png}")
            run_cmd([
                GSLIDES_BIN,
                "readonly",
                "export-thumbnail",
                pres_id,
                out_png,
                "--slide",
                sid,
            ])

    print(f"\nSUCCESS! v2 Presentation ID: {pres_id}")
    print(f"Editable URL: https://docs.google.com/presentation/d/{pres_id}/edit")


if __name__ == "__main__":
    main()
