#!/usr/bin/env python3
"""Builds the 26-slide v3 RFI Conductor v3 narrative presentation in Google Slides.

Cloned from: 1iAOH9KPZEjFs5rhHvVwwkdNUl-PaldwalHvY7ZGm0sc
Title: "Agentic Governance for the Enterprise: Paved Roads to Build, Deploy, and Operate (v3)"
Canvas: 1440.0 x 810.0 PT (18,288,000 x 10,287,000 EMU, 16:9 widescreen)

Remediations & Features:
- Fixes Slide 0 title typo ("Agentic Governace For The Enterprise" -> "Agentic Governance\\nfor the Enterprise")
- Populates Slide 1 ("Contents") with the 6-part presentation structure (01 through 06)
- Fixes Slide 2 ("Why Google Cloud?") Card 2 dash ("evolves – without"), deletes hidden duplicate elements,
  and fixes Card 3 Gemini sparkle icon/label overlaps on "Resilience", "Security", "Scalability", "Sovereignty"
- Cleans up off-canvas empty textboxes/masks on Slides 4, 5, and 25, and resolves 6 overlapping label pairs on Slide 6
- Deletes the 3 pasted bitmap screenshots (Slides 11, 13, 20) and rebuilds them as editable Cloudstyle card slides
  with zero customer-specific "Nokia" references
- Consolidates the 3 pairs of duplicate section dividers (Build, Deploy, Operate), adds white subtitles to the
  3D gradient dividers, and styles the Conclusion divider in Cloudstyle break layout
- Unifies visual styling across all 10 Persona and CUJ slides to match the GEAP Pitch Deck and Cloudstyle template
- Populates the Executive Impact Stats slide (Slide 24) with verified RFI Conductor v3 metrics (< 2 Minutes,
  13.56 Megabytes, 100% Traceability)
- Reorders all 26 slides into the exact narrative sequence (Slide 0 through Slide 25)
- Injects structured speaker notes (Main Takeaway, 3 Storylines bullets, 2 Anticipated Q&A pairs) across all 26 slides
"""

import argparse
import json
from pathlib import Path
import re
import subprocess
import time

GSLIDES_BIN = "/google/bin/releases/gemini-agents-gslides/gslides"

SOURCE_PRES_ID = "1iAOH9KPZEjFs5rhHvVwwkdNUl-PaldwalHvY7ZGm0sc"
DECK_TITLE_V3 = (
    "Agentic Governance for the Enterprise: "
    "Paved Roads to Build, Deploy, and Operate (v3)"
)
DEFAULT_V3_PRES_ID = "1xFG8hvDDQ3L4EDT7lJmC-qo-P0DYo9q1c8wX4UNyVOQ"

# Protected baseline presentation IDs (must never be mutated)
PROTECTED_PRES_IDS = {
    "1iAOH9KPZEjFs5rhHvVwwkdNUl-PaldwalHvY7ZGm0sc",
    "1iXaHVc76ToPeAKeD4wi_5c7M0RdtaMa5OBznA9Ud1SA",
    "1M04GAFm-WV7CXIxrAVJG5RzmNd0e6o0ilOJTziBRdFI",
    "1YDpkTh54REcKUh6JF59r0_oLU2oiuwT2lAgNmNviK3s",
    "1EXtNoj3Hp9G2WlBH3dkTaLmc8Jb9cZdpDkH3KpLBg3Q",
}

# Standard base size in PT for resize-element scale calculations (3,000,000 EMU = 236.2204724409449 PT)
BASE_SIZE_PT = 236.2204724409449

# Cloudstyle palette
BLUE = "#4285F4"
CHARCOAL = "#202124"
BODY_TEXT = "#3C4043"
MUTED_GRAY = "#5F6368"
CARD_BG = "#F8F9FA"
CARD_BORDER = "#E8EAED"
WHITE = "#FFFFFF"

# Redundant white section divider slides to delete
REDUNDANT_DIVIDER_SLIDE_IDS = [
    "slide_1790873605654137096_126",  # Old Build white divider
    "slide_1790873605654287116_223",  # Old Deploy white divider
    "slide_1790873605654436046_338",  # Old Operate white divider
]

# Exact target 26-slide sequence (Slide 0 through Slide 25)
TARGET_SLIDE_ORDER = [
    "h57c6b61f997b5f7c_1_243",          # 00: Title Slide
    "h57c6b61f997b5f7c_1_1146",         # 01: Contents
    "h57c6b61f997b5f7c_1_3452",         # 02: Why Google Cloud?
    "h57c6b61f997b5f7c_1_3490",         # 03: Google Cloud is the only provider...
    "h57c6b61f997b5f7c_1_3496",         # 04: How do enterprises achieve high quality business outcomes...
    "h57c6b61f997b5f7c_1_3513",         # 05: How Gemini Enterprise addresses these challenges
    "h57c6b61f997b5f7c_1_6760",         # 06: Gemini Enterprise (Architecture Stack)
    "slide_1790873605653975387_9",      # 07: The Autonomy Maturity Gap
    "slide_1790873605654019867_27",     # 08: Meet the Cast: Enterprise Personas
    "slide_1790873605654071107_52",     # 09: End-to-End CUJ Map
    "h57c6b61f997b5f7c_1_5406",         # 10: Build (3D Section Divider)
    "h57c6b61f997b5f7c_1_6246",         # 11: Elastic, anti-exfiltration cloud workspaces (Rebuilt)
    "slide_1790873605654190256_187",    # 12: CUJ 1: Sovereign Inner-Loop & Sandboxes
    "h57c6b61f997b5f7c_1_6242",         # 13: Automating compliance (Rebuilt)
    "slide_1790873605654253026_205",    # 14: CUJ 2: Artifact Security
    "h57c6b61f997b5f7c_1_5410",         # 15: Deploy (3D Section Divider)
    "slide_1790873605654320246_284",    # 16: CUJ 3: Decoupled Pipelines & Sandboxes
    "slide_1790873605654359206_302",    # 17: CUJ 4A: Verification & Canary Sandbox
    "slide_1790873605654390596_320",    # 18: CUJ 4B: Admission Controls
    "h57c6b61f997b5f7c_1_5414",         # 19: Operate (3D Section Divider)
    "h57c6b61f997b5f7c_1_6250",         # 20: Visibility, governance, proactive defense (Rebuilt)
    "slide_1790873605654469326_399",    # 21: CUJ 5A: Agent Data Protection
    "slide_1790873605654546437_438",    # 22: CUJ 6: Compliance
    "slide_1790873605654579206_456",    # 23: Conclusion: Freedom Through Guardrails
    "h57c6b61f997b5f7c_1_2060",         # 24: Hardened Agentic SDLC impact (Remediated Stats)
    "h57c6b61f997b5f7c_1_2985",         # 25: Thank you
]

SLIDE_NOTES_V3: list[str] = [
    # Slide 0: Title Slide – Agentic Governance for the Enterprise (MT: 15 words)
    (
        "Main Takeaway: Google Cloud empowers enterprises to build, deploy, and operate agentic software safely at machine velocity.\n\n"
        "Storylines:\n"
        "• RFI Conductor v3 serves as our production telecom analyst platform running live in project riccardo-blog-test-v1 with a 13.56 MB Flutter 3.24 WASM UI, Go 1.24 Distroless API, Cloud SQL pgvector, and Go ADK on Vertex AI.\n"
        "• Our hardened SDLC blueprint pairs shift-left and shift-down guardrails across Build, Deploy, and Operate so developers and autonomous agents move fast safely.\n"
        "• Uniting Google Cloud, Wiz, and Gemini Enterprise Agent Platform delivers SLSA Level 3 provenance, NIST 800-53 controls, SOC 2, PCI-DSS, ISO 42001, FedRAMP, and 3GPP Release 18 compliance.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why do enterprises need a hardened Dev2Prod control plane beyond coding assistants?\n"
        "• A: Coding speed alone creates a deployment bottleneck unless platform orchestration, security scanning, and runtime verification scale together.\n"
        "• Q: How do Google Cloud, Wiz, and Vertex AI Agent Engine work together in this blueprint?\n"
        "• A: Wiz and Artifact Analysis secure code and containers early, Cloud Deploy gates progressive rollouts, and Agent Engine runs governed workloads."
    ),
    # Slide 1: Contents (01–06 populated) (MT: 15 words)
    (
        "Main Takeaway: Six cohesive chapters connect Google Cloud platform foundations to hardened build, deploy, and operate workflows.\n\n"
        "Storylines:\n"
        "• Sections 01 and 02 establish Why Google Cloud and Gemini Enterprise alongside the enterprise Autonomy Maturity Gap and our four core personas.\n"
        "• Sections 03, 04, and 05 trace Critical User Journeys 1 through 6 across Build sovereign workspaces, Deploy progressive pipelines, and Operate runtime governance.\n"
        "• Section 06 concludes with quantified enterprise impact from RFI Conductor v3, proving that shift-down guardrails accelerate software delivery without sacrificing trust.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How do the six agenda sections align with executive and platform engineering priorities?\n"
        "• A: Sections 01 and 02 frame the strategic architecture, Sections 03 to 05 detail technical execution, and Section 06 quantifies production ROI.\n"
        "• Q: Can teams adopt individual phases of this agenda incrementally?\n"
        "• A: Yes, organizations can start with Cloud Workstations in Build, Cloud Deploy verification in Deploy, or Agent Gateway and App Hub in Operate."
    ),
    # Slide 2: Why Google Cloud? (MT: 14 words)
    (
        "Main Takeaway: Google Cloud combines a co-designed full AI stack, open multicloud flexibility, and hyperscale trust.\n\n"
        "Storylines:\n"
        "• First, our full-stack advantage co-designs every layer from custom silicon to agent lifecycle management, delivering superior velocity, precision, and cost efficiency.\n"
        "• Second, our open multicloud platform integrates with existing tools, open models, and enterprise systems like SAP and Salesforce so your strategy evolves – without lock-in.\n"
        "• Third, our planet-scale infrastructure delivers built-in resilience, security, scalability, and sovereignty backed by the zero-trust foundation that powers Google Search and YouTube.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How does Google Cloud prevent vendor lock-in while offering an integrated first-party AI stack?\n"
        "• A: We support open-source models, Model Context Protocol, Agent2Agent interoperability, and third-party tools across multicloud environments.\n"
        "• Q: How does Google Cloud satisfy strict regional data residency and sovereignty requirements?\n"
        "• A: Customer-managed encryption keys, VPC Service Controls, and Assured Workloads keep code, prompts, and telemetry inside sovereign boundaries."
    ),
    # Slide 3: Google Cloud is the only provider to offer first-party solutions across the entire AI stack. (MT: 14 words)
    (
        "Main Takeaway: Google Cloud researches, engineers, and operates every layer of the enterprise AI stack in-house.\n\n"
        "Storylines:\n"
        "• At the foundation, AI Hypercomputer and Google DeepMind frontier models like Gemini provide purpose-built compute and intelligence alongside open third-party models.\n"
        "• In the middle, the Agentic Data Cloud and Agentic Defense ground agents in real-time enterprise truth while enforcing autonomous code-to-cloud zero-trust security.\n"
        "• At the top, the Gemini Enterprise Agent Platform and Agentic Taskforce empower teams to build, govern, observe, and orchestrate specialized agents at scale.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why does owning all six layers of the AI stack matter for enterprise software delivery?\n"
        "• A: Co-designing compute, models, data grounding, defense, and runtime platforms eliminates integration friction and cross-vendor security blind spots.\n"
        "• Q: Can enterprises mix third-party or open-weight models into this six-layer stack?\n"
        "• A: Yes, Vertex AI and the Agent Platform host third-party and open models alongside Gemini under the exact same security and governance guardrails."
    ),
    # Slide 4: How do enterprises achieve high quality business outcomes with AI Agents? (MT: 13 words)
    (
        "Main Takeaway: Scaling enterprise AI agents requires solving quality, integration, trust, and continuous innovation simultaneously.\n\n"
        "Storylines:\n"
        "• Quality and Integration require agents that deliver accurate domain outcomes while connecting securely to everyday employee workflows and enterprise data systems.\n"
        "• Trust becomes paramount when tens of thousands of autonomous agents execute across corporate networks, demanding strict identity, access management, and security governance.\n"
        "• Innovation requires an adaptable platform architecture that keeps pace with rapid foundation model advances without forcing costly application rewrites.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Which of these four challenges most frequently blocks enterprise AI agents from reaching production?\n"
        "• A: Trust and governance block the majority of deployments because security leaders cannot approve unmonitored agents accessing sensitive production data.\n"
        "• Q: How do we prevent agent quality from degrading after initial deployment?\n"
        "• A: Continuous golden-dataset evaluation in CI/CD and live production trajectory sampling detect semantic drift before users are impacted."
    ),
    # Slide 5: How Gemini Enterprise addresses these challenges (MT: 14 words)
    (
        "Main Takeaway: Gemini Enterprise unites agent building, organization-wide scaling, distinct agent identity governance, and open optimization.\n\n"
        "Storylines:\n"
        "• Build and Scale empower every developer and domain expert with Antigravity and centralized registries, extending governed agents into Google Chat, Slack, and Microsoft Teams.\n"
        "• Govern establishes dedicated Agent Security, Identity, Gateways, and Registries, logging short-lived agent tokens separately from human credentials for clear forensic audit trails.\n"
        "• Optimize combines the best of Google AI with open frameworks like ADK, LangChain, and CrewAI so enterprises innovate rapidly without architectural lock-in.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why is distinct Agent Identity critical compared to running agents under a human user's credentials?\n"
        "• A: Distinct SPIFFE and IAM agent identities ensure system logs prove whether an action was taken by an employee or an autonomous agent using a scoped token.\n"
        "• Q: How does centralized registry governance prevent shadow AI sprawl across business units?\n"
        "• A: IT administrators control publishing and access policies in the registry while employees discover and use pre-approved agents through a governed interface."
    ),
    # Slide 6: Gemini Enterprise (Full architecture stack) (MT: 16 words)
    (
        "Main Takeaway: Gemini Enterprise connects user-facing agent surfaces with the core Gemini Enterprise Agent Platform without handoff tax.\n\n"
        "Storylines:\n"
        "• Top-level application surfaces – including Gemini Enterprise app, Google Antigravity, Customer Experience solutions, and custom partner apps – share one unified runtime fabric.\n"
        "• The Gemini Enterprise Agent Platform provides eight built-in capabilities across Build, Scale, Govern, and Optimize: models, tuning, ADK APIs, sandboxes, governance, security gateways, threat detection, and evaluation.\n"
        "• Sitting directly on AI Hypercomputer, Agentic Data Cloud, and Agentic Defense, this architecture eliminates context loss between business ideation and engineering delivery.\n\n"
        "Anticipated Q&A:\n"
        "• Q: What does eliminating the handoff tax mean in practice for enterprise teams?\n"
        "• A: Business owners and developers share governed registries, sandboxes, and evaluation pipelines so prototypes transition to production without re-architecting.\n"
        "• Q: How does RFI Conductor v3 map onto this Gemini Enterprise architecture stack?\n"
        "• A: Developers author RFI Conductor v3 in Google Antigravity and deploy it onto Vertex AI Agent Engine behind the Agent Platform security gateway and Model Armor."
    ),
    # Slide 7: The Autonomy Maturity Gap (MT: 14 words)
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
    # Slide 8: Meet the Cast: Enterprise Personas (MT: 14 words)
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
    # Slide 9: End-to-End CUJ Map (MT: 15 words)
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
    # Slide 10: Section Divider – Build (MT: 15 words)
    (
        "Main Takeaway: Phase 1 Build pairs sovereign inner-loop developer velocity with deterministic shift-left and shift-down security guardrails.\n\n"
        "Storylines:\n"
        "• Transitioning from architectural setup into Phase 1 Build, we follow Maya and Priya across our cloud workspace foundation, CUJ 1, automated compliance, and CUJ 2.\n"
        "• Shift-down infrastructure guardrails embed security directly into private Cloud Workstations, Application Design Center templates, and Assured Open Source Software repositories.\n"
        "• Shift-left verification combines 2nd-Gen Developer Connect, Cloud Build private worker pools, Wiz code-to-cloud scanning, Artifact Analysis, and Syft SPDX 2.3 SBOM generation.\n\n"
        "Anticipated Q&A:\n"
        "• Q: What is the difference between shift-left security and shift-down guardrails in Phase 1 Build?\n"
        "• A: Shift-left runs earlier checks in CI pipelines, while shift-down embeds guardrails directly into the workstation, templates, and package registries so bad states cannot be authored.\n"
        "• Q: Which personas collaborate during the Phase 1 Build stage?\n"
        "• A: Maya and Jetski drive inner-loop feature creation in CUJ 1, while Priya defines the automated pre-artifact Wiz and SAST gates in CUJ 2."
    ),
    # Slide 11: Elastic, anti-exfiltration cloud workspaces (MT: 13 words)
    (
        "Main Takeaway: Elastic, anti-exfiltration Cloud Workstations replace local hardware bottlenecks with sovereign, on-demand developer environments.\n\n"
        "Storylines:\n"
        "• Managed workstations run Jetski and Antigravity securely inside private VPC Service Controls perimeters, eliminating local laptop drift and credential exposure.\n"
        "• Built-in data protection ensures source code and intellectual property stay inside sovereign enterprise boundaries with customer-managed encryption keys (CMEK) and inline DLP.\n"
        "• Hardware elasticity gives developers instant on-demand access to high-spec e2-standard-16 instances, GPUs, and TPUs for heavy simulations that scale down automatically.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How do anti-exfiltration workspaces protect sensitive enterprise intellectual property during AI-assisted coding?\n"
        "• A: All code execution and AI indexing occur inside VPC Service Controls perimeters with CMEK encryption, blocking clipboard, USB, or public internet exfiltration.\n"
        "• Q: How does hardware elasticity reduce cloud infrastructure spend across large engineering teams?\n"
        "• A: Developers burst onto high-memory or GPU profiles only during active indexing or simulation runs and auto-suspend instances when idle."
    ),
    # Slide 12: CUJ 1: Sovereign Inner-Loop & Sandboxes (MT: 16 words)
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
    # Slide 13: Automating compliance (MT: 15 words)
    (
        "Main Takeaway: Automated compliance gates integrate with existing Git and Gerrit repositories while vetting every open-source dependency.\n\n"
        "Storylines:\n"
        "• Seamless integration via 2nd-Gen Developer Connect lets enterprises keep on-premises Gerrit or GitHub repositories while processing builds securely inside Google Cloud private worker pools.\n"
        "• Guided delivery standardizes code promotion through automated compliance gates, ensuring security policies accelerate rather than bottleneck engineering teams.\n"
        "• Trusted code pipelines vet every third-party library through Google Cloud Assured Open Source Software (AOSS), blocking upstream supply-chain attacks before build packaging.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Can enterprises keep existing on-premises Gerrit repositories while adopting Google Cloud build compliance gates?\n"
        "• A: Yes, 2nd-Gen Developer Connect and private pools bridge on-premises Gerrit or GitHub repositories into Cloud Build without exposing public endpoints.\n"
        "• Q: How does Assured Open Source Software protect against dependency confusion and malicious packages?\n"
        "• A: AOSS provides Google-built, fuzz-tested, and cryptographically signed open-source packages with verified provenance."
    ),
    # Slide 14: CUJ 2: Artifact Security (MT: 15 words)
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
    # Slide 15: Section Divider – Deploy (MT: 17 words)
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
    # Slide 16: CUJ 3: Decoupled Pipelines & Sandboxes (MT: 15 words)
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
    # Slide 17: CUJ 4A: Verification & Canary Sandbox (MT: 15 words)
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
    # Slide 18: CUJ 4B: Admission Controls (MT: 15 words)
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
    # Slide 19: Section Divider – Operate (MT: 17 words)
    (
        "Main Takeaway: Phase 3 Operate governs live agent traffic, traces every reasoning step, and maps runtime vulnerabilities to owners.\n\n"
        "Storylines:\n"
        "• Transitioning from Phase 2 Deploy into Phase 3 Operate, RFI Conductor v3 serves live enterprise telecom analysts across proactive runtime defense, CUJ 5A, and CUJ 6.\n"
        "• Runtime governance protects every prompt and tool call through the Option A Agent Gateway, inline Model Armor DLP, and zero-trust SPIFFE mTLS identity.\n"
        "• Full-fidelity observability and continuous compliance unite Cloud Trace playback, Vertex AI Evaluation, App Hub ownership, Wiz exposure graphs, and SCC Audit Manager.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why must enterprise governance continue into Phase 3 Operate after an artifact passes Binary Authorization?\n"
        "• A: Live foundation models face dynamic user prompts, sensitive PII inputs, semantic drift, and newly disclosed zero-day CVEs that require real-time runtime controls.\n"
        "• Q: How do security and SRE teams share visibility during Phase 3 Operate?\n"
        "• A: Cloud Trace and Vertex AI Evaluation give SREs glass-box trajectory health, while App Hub, Wiz, and SCC Audit Manager give security leaders live owner and compliance mapping."
    ),
    # Slide 20: Visibility, governance, proactive defense (MT: 15 words)
    (
        "Main Takeaway: Single-pane observability, traceable agent actions, and inline Model Armor deliver proactive defense across production runtimes.\n\n"
        "Storylines:\n"
        "• Traceable actions and safe debugging capture every AI agent tool call and reasoning trajectory with X-Correlation-ID inside rigid VPC Service Controls boundaries.\n"
        "• Single-pane visibility integrates Security Command Center, Wiz, Cloud Trace, and Vertex AI Evaluation (>= 85% grounding and 0.82 to 0.98 rubric scores) with citizen-developer KPIs.\n"
        "• Model Armor inspects prompts and responses inline in real time to block prompt injection, mask sensitive PII, and trigger breakglass rollbacks (verify_breakglass_alerting.py) on drift.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How do engineering leaders measure citizen-developer ROI alongside traditional DORA and SPACE metrics?\n"
        "• A: We track sandbox experiments authored, citizen-developer agents registered in App Hub, senior domain owner traceability, and sustained production usage.\n"
        "• Q: What happens when continuous production evaluation detects semantic drift or rubric degradation?\n"
        "• A: The monitoring pipeline fires P1 breakglass alerts via verify_breakglass_alerting.py and triggers an automated Cloud Deploy rollback."
    ),
    # Slide 21: CUJ 5A: Agent Data Protection (MT: 16 words)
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
    # Slide 22: CUJ 6: Compliance (MT: 17 words)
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
    # Slide 23: Section Divider – Conclusion: Freedom Through Guardrails (MT: 15 words)
    (
        "Main Takeaway: Freedom through guardrails turns autonomous coding velocity into safe, verifiable, and compliant enterprise software delivery.\n\n"
        "Storylines:\n"
        "• Having traced RFI Conductor v3 across Build, Deploy, and Operate, we arrive at our core strategic conclusion: the freedom to operate comes from having built-in guardrails.\n"
        "• Enterprises no longer have to choose between Level 3 coding speed and Level 1 security governance when platform, deployment, and runtime controls are unified.\n"
        "• Our executive impact summary synthesizes the complete Google Cloud, Wiz, and Vertex AI Agent Engine blueprint alongside live production benchmarks from project riccardo-blog-test-v1.\n\n"
        "Anticipated Q&A:\n"
        "• Q: What is the single biggest mindset shift required for executives adopting an agentic SDLC?\n"
        "• A: Leaders must shift investments from isolated code generation toward automated deployment verification, runtime guardrails, and application ownership.\n"
        "• Q: How quickly can an enterprise pilot this guardrailed paved road on Google Cloud?\n"
        "• A: Platform teams can enable App Hub, Cloud Deploy verification gates, and Artifact Analysis SBOMs on existing Cloud Run or GKE services in days."
    ),
    # Slide 24: Hardened Agentic SDLC impact (Stats, few) (MT: 16 words)
    (
        "Main Takeaway: Google Cloud unites developer velocity, progressive delivery, and runtime governance into measurable enterprise software delivery outcomes.\n\n"
        "Storylines:\n"
        "• Across Build (CUJs 1–2), Deploy (CUJs 3–4), and Operate (CUJs 5–6), Maya, Alex, Priya, Elena, and Jetski achieve under 2 minutes commit-to-dev velocity across three decoupled pipelines.\n"
        "• Hermetic packaging produces a 13.56 MB Flutter WASM frontend image paired with under 40 ms Go 1.24 Distroless cold starts on Cloud Run.\n"
        "• App Hub, Wiz, Binary Authorization, and SCC Audit Manager deliver 100% live SBOM-to-owner traceability backed by 580+ passing automated verification tests.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Where should an enterprise start when adopting this hardened Agentic SDLC blueprint?\n"
        "• A: Start by registering production services in App Hub and standardizing progressive rollouts and verification gates in Google Cloud Deploy.\n"
        "• Q: How does this blueprint accommodate existing developer investments in Anthropic Claude or Harness pipelines?\n"
        "• A: External coding assistants and CI tools plug in via Developer Connect and MCP while inheriting Google Cloud runtime, identity, and security guardrails."
    ),
    # Slide 25: Thank you (MT: 15 words)
    (
        "Main Takeaway: Partner with Google Cloud to deploy guardrailed paved roads across your enterprise software lifecycle today.\n\n"
        "Storylines:\n"
        "• We invite your platform, security, and application leaders to pilot Cloud Workstations, Application Design Center, and Cloud Deploy on a high-priority agentic workload.\n"
        "• Our reference implementation in project riccardo-blog-test-v1 provides reusable Terraform sandboxes, Skaffold verification probers, Agent Gateway route rules, and App Hub templates.\n"
        "• Together with Wiz and Gemini Enterprise Agent Platform, Google Cloud turns autonomous coding speed into trusted, compliant production impact.\n\n"
        "Anticipated Q&A:\n"
        "• Q: What artifacts and reference templates are available to jumpstart our pilot after today's presentation?\n"
        "• A: We provide the complete RFI Conductor v3 repository including Cloud Deploy manifests, Skaffold verifyJob probers, and Agent Gateway configurations.\n"
        "• Q: Who should participate in an initial Architecture and Governance Workshop with Google Cloud?\n"
        "• A: Bring your platform engineering lead, CISO or application security architect, and an AI lead to map your six Critical User Journeys."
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
    alignment: str = "",
    content_alignment: str = "TOP",
) -> None:
    """Creates a non-overlapping textbox and optionally highlights a phrase in Google Blue (#4285F4)."""
    base_color = (
        highlight_color
        if (highlight_phrase and highlight_phrase == text)
        else color
    )
    tb_op = {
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
    }
    if alignment:
        tb_op["alignment"] = alignment
    ops.append(tb_op)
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


def add_cloudstyle_card_bg(
    ops: list[dict],
    slide_id: str,
    card_id: str,
    x: float,
    y: float,
    width: float,
    height: float,
) -> None:
    """Creates an empty #F8F9FA ROUND_RECTANGLE card container in the background."""
    ops.append({
        "op": "add-shape",
        "slide": slide_id,
        "id": card_id,
        "shape_type": "ROUND_RECTANGLE",
        "x": x,
        "y": y,
        "width": width,
        "height": height,
        "background_color": CARD_BG,
    })
    ops.append({
        "op": "style-shape",
        "element": card_id,
        "background_color": CARD_BG,
        "outline_color": CARD_BORDER,
        "outline_weight": 1.0,
    })


def add_circular_badge(
    ops: list[dict],
    slide_id: str,
    badge_id: str,
    label: str,
    x: float,
    y: float,
    size: float = 48.0,
    font_size: float = 18.0,
) -> None:
    """Creates an empty #4285F4 circular badge (ELLIPSE) with a centered white label textbox."""
    ops.append({
        "op": "add-shape",
        "slide": slide_id,
        "id": badge_id,
        "shape_type": "ELLIPSE",
        "x": x,
        "y": y,
        "width": size,
        "height": size,
        "background_color": BLUE,
    })
    add_styled_textbox(
        ops,
        slide_id=slide_id,
        box_id=f"{badge_id}_lbl",
        text=label,
        x=x - 4.0,
        y=y,
        width=size + 8.0,
        height=size,
        font_size=font_size,
        bold=True,
        color=WHITE,
        font_family="Google Sans",
        alignment="center",
        content_alignment="MIDDLE",
    )


def add_cloudstyle_footer(
    ops: list[dict], slide_id: str, prefix: str
) -> None:
    """Adds standard 'Google Cloud | Proprietary & Confidential' footer textboxes at y=756 PT."""
    add_styled_textbox(
        ops,
        slide_id=slide_id,
        box_id=f"{prefix}_ftr_left",
        text="Google Cloud",
        x=72.0,
        y=756.0,
        width=260.0,
        height=26.0,
        font_size=16.0,
        bold=False,
        color=MUTED_GRAY,
        font_family="Google Sans",
    )
    add_styled_textbox(
        ops,
        slide_id=slide_id,
        box_id=f"{prefix}_ftr_right",
        text="Proprietary & Confidential",
        x=820.0,
        y=756.0,
        width=420.0,
        height=26.0,
        font_size=16.0,
        bold=False,
        color=MUTED_GRAY,
        font_family="Google Sans",
        alignment="right",
    )


def build_three_card_slide(
    ops: list[dict],
    slide_id: str,
    prefix: str,
    title: str,
    highlight_phrase: str,
    subtitle: str,
    cards: list[tuple[str, str]],
) -> None:
    """Rebuilds a slide as a 3-card Cloudstyle layout (card backgrounds first, then badges & text)."""
    ops.append({
        "op": "set-background",
        "slide": slide_id,
        "color": WHITE,
    })
    # 1. Create all 3 background #F8F9FA ROUND_RECTANGLE cards FIRST (z-order behind text)
    for i in range(3):
        card_x = 72.0 + i * 444.0
        add_cloudstyle_card_bg(
            ops,
            slide_id=slide_id,
            card_id=f"{prefix}_card_bg_{i}",
            x=card_x,
            y=220.0,
            width=408.0,
            height=460.0,
        )

    # 2. Add slide title and subtitle
    add_styled_textbox(
        ops,
        slide_id=slide_id,
        box_id=f"{prefix}_title",
        text=title,
        x=72.0,
        y=56.0,
        width=1296.0,
        height=64.0,
        font_size=46.0,
        bold=True,
        color=CHARCOAL,
        font_family="Google Sans",
        highlight_phrase=highlight_phrase,
        highlight_color=BLUE,
    )
    add_styled_textbox(
        ops,
        slide_id=slide_id,
        box_id=f"{prefix}_subtitle",
        text=subtitle,
        x=72.0,
        y=128.0,
        width=1296.0,
        height=44.0,
        font_size=24.0,
        bold=False,
        color=MUTED_GRAY,
        font_family="Google Sans",
    )

    # 3. Add circular badges, card headings, and card bodies (strictly disjoint y-intervals)
    for i, (card_title, card_body) in enumerate(cards):
        card_x = 72.0 + i * 444.0
        add_circular_badge(
            ops,
            slide_id=slide_id,
            badge_id=f"{prefix}_badge_{i}",
            label=f"0{i + 1}",
            x=card_x + 28.0,
            y=248.0,
            size=52.0,
            font_size=20.0,
        )
        add_styled_textbox(
            ops,
            slide_id=slide_id,
            box_id=f"{prefix}_head_{i}",
            text=card_title,
            x=card_x + 28.0,
            y=320.0,
            width=352.0,
            height=48.0,
            font_size=26.0,
            bold=True,
            color=CHARCOAL,
            font_family="Google Sans",
        )
        add_styled_textbox(
            ops,
            slide_id=slide_id,
            box_id=f"{prefix}_body_{i}",
            text=card_body,
            x=card_x + 28.0,
            y=378.0,
            width=352.0,
            height=270.0,
            font_size=20.0,
            bold=False,
            color=BODY_TEXT,
            font_family="Google Sans Text",
        )

    add_cloudstyle_footer(ops, slide_id, prefix)


def build_four_card_slide(
    ops: list[dict],
    slide_id: str,
    prefix: str,
    title: str | None,
    highlight_phrase: str | None,
    subtitle: str | None,
    cards: list[tuple[str, str, str | None]],
) -> None:
    """Builds a 4-card Cloudstyle layout matching Slides 4 & 5."""
    ops.append({
        "op": "set-background",
        "slide": slide_id,
        "color": WHITE,
    })
    card_xs = [72.5, 399.3, 726.5, 1056.7]

    # 1. Create all 4 background #F8F9FA ROUND_RECTANGLE cards FIRST
    for i, card_x in enumerate(card_xs):
        add_cloudstyle_card_bg(
            ops,
            slide_id=slide_id,
            card_id=f"{prefix}_card_bg_{i}",
            x=card_x,
            y=220.0,
            width=312.8,
            height=460.0,
        )

    # 2. Add title and subtitle if requested
    if title:
        add_styled_textbox(
            ops,
            slide_id=slide_id,
            box_id=f"{prefix}_title",
            text=title,
            x=72.0,
            y=56.0,
            width=1296.0,
            height=64.0,
            font_size=46.0,
            bold=True,
            color=CHARCOAL,
            font_family="Google Sans",
            highlight_phrase=highlight_phrase,
            highlight_color=BLUE,
        )
    if subtitle:
        add_styled_textbox(
            ops,
            slide_id=slide_id,
            box_id=f"{prefix}_subtitle",
            text=subtitle,
            x=72.0,
            y=140.0,
            width=1296.0,
            height=44.0,
            font_size=24.0,
            bold=False,
            color=MUTED_GRAY,
            font_family="Google Sans",
        )

    # 3. Add circular badges, card headings, and card bodies
    for i, (card_title, card_body, head_highlight) in enumerate(cards):
        card_x = card_xs[i]
        add_circular_badge(
            ops,
            slide_id=slide_id,
            badge_id=f"{prefix}_badge_{i}",
            label=f"0{i + 1}",
            x=card_x + 24.0,
            y=248.0,
            size=48.0,
            font_size=18.0,
        )
        add_styled_textbox(
            ops,
            slide_id=slide_id,
            box_id=f"{prefix}_head_{i}",
            text=card_title,
            x=card_x + 24.0,
            y=316.0,
            width=264.0,
            height=56.0,
            font_size=24.0,
            bold=True,
            color=CHARCOAL,
            font_family="Google Sans",
            highlight_phrase=head_highlight,
            highlight_color=BLUE,
        )
        add_styled_textbox(
            ops,
            slide_id=slide_id,
            box_id=f"{prefix}_body_{i}",
            text=card_body,
            x=card_x + 24.0,
            y=382.0,
            width=264.0,
            height=265.0,
            font_size=19.0,
            bold=False,
            color=BODY_TEXT,
            font_family="Google Sans Text",
        )

    add_cloudstyle_footer(ops, slide_id, prefix)


def restyle_cuj_diagram_slide(
    ops: list[dict],
    slide_obj: dict,
    prefix: str,
    bullets: list[str],
    preserved_ids: set[str],
) -> None:
    """Restyles a 2-column CUJ/Maturity Gap slide with Cloudstyle left callout cards + badges + footer."""
    slide_id = slide_obj["objectId"]
    ops.append({
        "op": "set-background",
        "slide": slide_id,
        "color": WHITE,
    })

    # Delete all legacy top-bar shapes, left stripes, and old bullet textboxes while keeping title, subtitle, and image
    for el in slide_obj.get("pageElements", []):
        eid = el["objectId"]
        if eid not in preserved_ids:
            ops.append({"op": "delete-element", "element": eid})

    # 1. Create 4 stacked #F8F9FA ROUND_RECTANGLE callout cards on the left FIRST
    for i in range(4):
        card_y = 204.0 + i * 124.0
        add_cloudstyle_card_bg(
            ops,
            slide_id=slide_id,
            card_id=f"{prefix}_pill_bg_{i}",
            x=72.0,
            y=card_y,
            width=516.0,
            height=108.0,
        )

    # 2. Create 4 #4285F4 circular badges (x=90..138) and 4 callout textboxes (x=152..572)
    for i, bul_text in enumerate(bullets):
        card_y = 204.0 + i * 124.0
        add_circular_badge(
            ops,
            slide_id=slide_id,
            badge_id=f"{prefix}_badge_{i}",
            label=f"0{i + 1}",
            x=90.0,
            y=card_y + 30.0,
            size=48.0,
            font_size=18.0,
        )
        add_styled_textbox(
            ops,
            slide_id=slide_id,
            box_id=f"{prefix}_bul_{i}",
            text=bul_text,
            x=152.0,
            y=card_y + 14.0,
            width=420.0,
            height=80.0,
            font_size=20.0,
            bold=False,
            color=CHARCOAL,
            font_family="Google Sans Text",
            content_alignment="MIDDLE",
        )

    add_cloudstyle_footer(ops, slide_id, prefix)


def build_v3_batch_ops(ast: dict) -> list[dict]:
    """Constructs the complete deterministic batch operations list to transform the cloned deck into v3."""
    slide_by_id = {s["objectId"]: s for s in ast.get("slides", [])}
    ops: list[dict] = []

    # -------------------------------------------------------------------------
    # 1. Delete the 3 redundant white section divider slides
    # -------------------------------------------------------------------------
    for del_sid in REDUNDANT_DIVIDER_SLIDE_IDS:
        if del_sid in slide_by_id:
            ops.append({"op": "delete-element", "element": del_sid})

    # -------------------------------------------------------------------------
    # 2. Slide 0 (h57c6b61f997b5f7c_1_243 – Title Slide): Fix "Governace" typo
    # -------------------------------------------------------------------------
    s0_id = "h57c6b61f997b5f7c_1_243"
    ops.append({"op": "delete-element", "element": "h57c6b61f997b5f7c_1_244"})
    add_styled_textbox(
        ops,
        slide_id=s0_id,
        box_id="s0_title",
        text="Agentic Governance\nfor the Enterprise",
        x=72.0,
        y=100.8,
        width=880.0,
        height=360.0,
        font_size=104.0,
        bold=False,
        color=CHARCOAL,
        font_family="Google Sans",
        highlight_phrase="Agentic Governance",
        highlight_color=BLUE,
    )
    add_styled_textbox(
        ops,
        slide_id=s0_id,
        box_id="s0_date",
        text="October 2026",
        x=72.0,
        y=490.0,
        width=500.0,
        height=60.0,
        font_size=32.0,
        bold=False,
        color=MUTED_GRAY,
        font_family="Google Sans",
    )

    # -------------------------------------------------------------------------
    # 3. Slide 1 (h57c6b61f997b5f7c_1_1146 – Contents): Populate 01–06 TOC
    # -------------------------------------------------------------------------
    s1_id = "h57c6b61f997b5f7c_1_1146"
    ops.append({"op": "delete-element", "element": "h57c6b61f997b5f7c_1_1148"})
    toc_items = [
        ("01", "Why Google Cloud & Gemini Enterprise"),
        ("02", "The Autonomy Maturity Gap & Personas"),
        ("03", "Build: Sovereign Workspaces & Shift-Left Security"),
        ("04", "Deploy: Progressive Delivery & Admission Controls"),
        ("05", "Operate: Runtime Governance & Compliance"),
        ("06", "Conclusion: Quantified Enterprise Impact"),
    ]
    for i, (num_str, title_str) in enumerate(toc_items):
        row_y = 104.0 + i * 96.0
        add_styled_textbox(
            ops,
            slide_id=s1_id,
            box_id=f"s1_num_{i}",
            text=num_str,
            x=528.0,
            y=row_y,
            width=80.0,
            height=72.0,
            font_size=38.0,
            bold=True,
            color=BLUE,
            font_family="Google Sans",
            content_alignment="MIDDLE",
        )
        add_styled_textbox(
            ops,
            slide_id=s1_id,
            box_id=f"s1_toc_{i}",
            text=title_str,
            x=620.0,
            y=row_y,
            width=748.0,
            height=72.0,
            font_size=32.0,
            bold=False,
            color=CHARCOAL,
            font_family="Google Sans",
            content_alignment="MIDDLE",
        )

    # -------------------------------------------------------------------------
    # 4. Slide 2 (h57c6b61f997b5f7c_1_3452 – Why Google Cloud?):
    #    Delete hidden duplicates, fix Card 2 dash, fix Card 3 sparkle overlaps
    # -------------------------------------------------------------------------
    s2_id = "h57c6b61f997b5f7c_1_3452"
    for del_el in [
        "h57c6b61f997b5f7c_1_3453",
        "h57c6b61f997b5f7c_1_3454",
        "h57c6b61f997b5f7c_1_3476",
        "h57c6b61f997b5f7c_1_3477",
        "h57c6b61f997b5f7c_1_3470",
        "h57c6b61f997b5f7c_1_3471",
        "h57c6b61f997b5f7c_1_3472",
        "h57c6b61f997b5f7c_1_3473",
    ]:
        ops.append({"op": "delete-element", "element": del_el})

    ops.append({
        "op": "update-text",
        "element": "h57c6b61f997b5f7c_1_3465",
        "text": (
            "Our open platform works with the tools you already use and gives you "
            "the freedom to adapt as your strategy evolves – without the risk of lock-in."
        ),
    })
    ops.append({
        "op": "style-text",
        "element": "h57c6b61f997b5f7c_1_3465",
        "font_size": 24.0,
        "font_family": "Google Sans",
        "color": CHARCOAL,
    })

    add_styled_textbox(
        ops,
        slide_id=s2_id,
        box_id="s2_c3_sub",
        text="Global infrastructure delivering the gold standard for:",
        x=996.0,
        y=566.0,
        width=380.0,
        height=68.0,
        font_size=22.0,
        bold=False,
        color=CHARCOAL,
        font_family="Google Sans",
    )
    for lbl_id, lbl_txt, lx, ly, lw in [
        ("s2_c3_resilience", "Resilience", 1042.0, 646.0, 120.0),
        ("s2_c3_security", "Security", 1042.0, 690.0, 120.0),
        ("s2_c3_scalability", "Scalability", 1206.0, 646.0, 180.0),
        ("s2_c3_sovereignty", "Sovereignty", 1206.0, 690.0, 180.0),
    ]:
        add_styled_textbox(
            ops,
            slide_id=s2_id,
            box_id=lbl_id,
            text=lbl_txt,
            x=lx,
            y=ly,
            width=lw,
            height=36.0,
            font_size=21.0,
            bold=False,
            color=CHARCOAL,
            font_family="Google Sans",
            content_alignment="MIDDLE",
        )

    # -------------------------------------------------------------------------
    # 5. Slides 4, 5, 6, and 25 Hidden Geometry & Bounds Cleanup
    # -------------------------------------------------------------------------
    for oob_el in [
        "h57c6b61f997b5f7c_1_3498",  # Slide 4 OOB empty slide number
        "h57c6b61f997b5f7c_1_3516",  # Slide 5 OOB empty slide number
        "h57c6b61f997b5f7c_1_2989",  # Slide 25 OOB white mask
        "h57c6b61f997b5f7c_1_2990",  # Slide 25 OOB white mask
    ]:
        ops.append({"op": "delete-element", "element": oob_el})

    # Slide 6 (h57c6b61f997b5f7c_1_6760) overlapping label resize fixes
    slide6_resizes = [
        ("h57c6b61f997b5f7c_1_6799", 414.57, 461.78, 155.0, 47.95),
        ("h57c6b61f997b5f7c_1_6798", 576.58, 461.79, 135.0, 47.81),
        ("h57c6b61f997b5f7c_1_6767", 716.21, 461.78, 140.0, 47.95),
        ("h57c6b61f997b5f7c_1_6800", 862.05, 461.78, 116.0, 47.95),
        ("h57c6b61f997b5f7c_1_6768", 982.81, 461.78, 156.0, 47.95),
        ("h57c6b61f997b5f7c_1_6782", 715.25, 561.08, 275.0, 47.95),
    ]
    for el_id, rx, ry, rw_pt, rh_pt in slide6_resizes:
        ops.append({
            "op": "resize-element",
            "element": el_id,
            "x": rx,
            "y": ry,
            "width": round(rw_pt / BASE_SIZE_PT, 6),
            "height": round(rh_pt / BASE_SIZE_PT, 6),
        })

    # -------------------------------------------------------------------------
    # 6. Rebuild the 3 Pasted Screenshot Slides (Target Slides 11, 13, 20)
    # -------------------------------------------------------------------------
    # Target Slide 11: h57c6b61f997b5f7c_1_6246 (Elastic, anti-exfiltration cloud workspaces)
    ops.append({"op": "delete-element", "element": "h57c6b61f997b5f7c_1_6247"})
    build_three_card_slide(
        ops,
        slide_id="h57c6b61f997b5f7c_1_6246",
        prefix="s11",
        title="Elastic, anti-exfiltration cloud workspaces",
        highlight_phrase="anti-exfiltration cloud workspaces",
        subtitle="Replace hardware bottlenecks with secure environments that scale on demand",
        cards=[
            (
                "Managed workstations",
                "High-spec environments running Jetski and Antigravity securely inside private VPC-SC perimeters.",
            ),
            (
                "Data protection",
                "Code and IP stay inside sovereign enterprise boundaries with CMEK and built-in DLP.",
            ),
            (
                "Hardware elasticity",
                "Instant on-demand access to GPUs and TPUs for high-spec indexing and simulation workloads.",
            ),
        ],
    )

    # Target Slide 13: h57c6b61f997b5f7c_1_6242 (Automating compliance)
    ops.append({"op": "delete-element", "element": "h57c6b61f997b5f7c_1_6243"})
    build_three_card_slide(
        ops,
        slide_id="h57c6b61f997b5f7c_1_6242",
        prefix="s13",
        title="Automating compliance",
        highlight_phrase="compliance",
        subtitle="Shift-left source connectivity, automated policy gates, and vetted open-source dependencies",
        cards=[
            (
                "Seamless integration",
                "Connect on-premises Gerrit and GitHub repositories via 2nd-Gen Developer Connect while processing builds in private pools.",
            ),
            (
                "Guided delivery",
                "Standardize code promotion across tiers with automated Cloud Build and Cloud Deploy compliance gates.",
            ),
            (
                "Trusted code",
                "Vet every third-party dependency through our Assured Open Source Software (AOSS) pipeline.",
            ),
        ],
    )

    # Target Slide 20: h57c6b61f997b5f7c_1_6250 (Visibility, governance, proactive defense)
    ops.append({"op": "delete-element", "element": "h57c6b61f997b5f7c_1_6251"})
    build_four_card_slide(
        ops,
        slide_id="h57c6b61f997b5f7c_1_6250",
        prefix="s20",
        title="Visibility, governance, proactive defense",
        highlight_phrase="proactive defense",
        subtitle="Single-pane-of-glass visibility for runtime compliance, trace playback, and threat tracking",
        cards=[
            (
                "Traceable actions",
                "Deterministic Cloud Trace session playback (X-Correlation-ID) for all AI agent behaviors and tool calls.",
                None,
            ),
            (
                "Single-pane visibility",
                "Deep runtime integrations with Security Command Center, Wiz, and Vertex AI Evaluation (>= 85% grounding).",
                None,
            ),
            (
                "Safe debugging",
                "Secure core compute runtimes with rigid VPC Service Controls and SPIFFE mTLS workload identity.",
                None,
            ),
            (
                "Model Armor",
                "Inspect prompts and responses inline in real time (2000ms fail-closed) to prevent PII leaks.",
                None,
            ),
        ],
    )

    # -------------------------------------------------------------------------
    # 7. Section Dividers: Add white subtitles to 3D dividers & style Conclusion
    # -------------------------------------------------------------------------
    divider_subtitles = [
        (
            "h57c6b61f997b5f7c_1_5406",
            "s10_sub",
            "Sovereign inner-loop velocity, ADC guardrails, and shift-left Wiz security",
        ),
        (
            "h57c6b61f997b5f7c_1_5410",
            "s15_sub",
            "Multi-track Cloud Deploy pipelines, replica sandboxes, and cryptographic admission",
        ),
        (
            "h57c6b61f997b5f7c_1_5414",
            "s19_sub",
            "Real-time Agent Gateway protection, trace playback, and continuous compliance",
        ),
    ]
    for div_sid, sub_box_id, sub_text in divider_subtitles:
        add_styled_textbox(
            ops,
            slide_id=div_sid,
            box_id=sub_box_id,
            text=sub_text,
            x=52.0,
            y=355.0,
            width=700.0,
            height=110.0,
            font_size=28.0,
            bold=False,
            color=WHITE,
            font_family="Google Sans",
        )

    # Target Slide 23: Conclusion divider (slide_1790873605654579206_456)
    s23_id = "slide_1790873605654579206_456"
    for bar_el in [
        "shape_1790873605654597906_508",
        "shape_1790873605654599646_509",
        "shape_1790873605654601266_510",
        "shape_1790873605654603166_511",
        "textbox_1790873605654605146_513",
    ]:
        ops.append({"op": "delete-element", "element": bar_el})
    add_styled_textbox(
        ops,
        slide_id=s23_id,
        box_id="s23_title",
        text="Conclusion: Freedom Through Guardrails",
        x=72.0,
        y=250.0,
        width=1296.0,
        height=150.0,
        font_size=64.0,
        bold=True,
        color=CHARCOAL,
        font_family="Google Sans",
        highlight_phrase="Freedom Through Guardrails",
        highlight_color=BLUE,
    )
    add_cloudstyle_footer(ops, s23_id, "s23")

    # -------------------------------------------------------------------------
    # 8. Unify Visual Styling on All 10 Persona & CUJ Content Slides
    # -------------------------------------------------------------------------
    # Target Slide 8: Meet the Cast (slide_1790873605654019867_27)
    s8_id = "slide_1790873605654019867_27"
    s8_preserved = {"textbox_1790873605654031407_33"}
    for el in slide_by_id[s8_id].get("pageElements", []):
        if el["objectId"] not in s8_preserved:
            ops.append({"op": "delete-element", "element": el["objectId"]})
    build_four_card_slide(
        ops,
        slide_id=s8_id,
        prefix="s8",
        title=None,  # Preserves textbox_1790873605654031407_33
        highlight_phrase=None,
        subtitle="Four core roles united by shift-left and shift-down guardrails across Build, Deploy, and Operate",
        cards=[
            (
                "Maya",
                "AI-oriented developer building on private Cloud Workstations with Jetski pair programming.",
                None,
            ),
            (
                "Alex & Priya",
                "Platform and security governors enforcing shift-left and shift-down ADC, Cloud Deploy, and Wiz guardrails.",
                None,
            ),
            (
                "Jetski & Conductor",
                "Autonomous coding and verification agents operating under Crawl, Walk, and Run CAB governance.",
                None,
            ),
            (
                "Elena",
                "Domain owner and citizen builder in App Hub with 100% owner traceability and grounded answers.",
                None,
            ),
        ],
    )

    # Target Slide 9: End-to-End CUJ Map (slide_1790873605654071107_52)
    s9_id = "slide_1790873605654071107_52"
    s9_preserved = {
        "textbox_1790873605654101667_108",
        "s03_g32d0c1d47c3_1_310",
        "s03_g32d0c1d47c3_1_320",
        "s03_g32d0c1d47c3_1_391",
        "s03_g32d0c1d47c3_1_408",
    }
    for el in slide_by_id[s9_id].get("pageElements", []):
        if el["objectId"] not in s9_preserved:
            ops.append({"op": "delete-element", "element": el["objectId"]})
    ops.append({"op": "set-background", "slide": s9_id, "color": WHITE})
    # Create 3 #F8F9FA ROUND_RECTANGLE cards below the y=184..252 category icons FIRST
    for i in range(3):
        card_x = 72.0 + i * 444.0
        add_cloudstyle_card_bg(
            ops,
            slide_id=s9_id,
            card_id=f"s9_card_bg_{i}",
            x=card_x,
            y=268.0,
            width=408.0,
            height=420.0,
        )
    s9_cols = [
        (
            "Build: Developer Tools",
            "Build:",
            [
                "• CUJ 1: Sovereign Cloud Workstations & ADC",
                "• CUJ 2: Shift-left Wiz & Syft SPDX 2.3 SBOM",
            ],
        ),
        (
            "Deploy: DevOps",
            "Deploy:",
            [
                "• CUJ 3: Decoupled Cloud Deploy & Sandboxes",
                "• CUJ 4: Canary Evaluation & Binary Authorization",
            ],
        ),
        (
            "Operate: Security Identity, Observability",
            "Operate:",
            [
                "• CUJ 5: Agent Gateway, Model Armor & Trace",
                "• CUJ 6: App Hub, Wiz & SCC Audit Manager",
            ],
        ),
    ]
    for i, (col_hdr, col_hl, col_buls) in enumerate(s9_cols):
        card_x = 72.0 + i * 444.0
        add_circular_badge(
            ops,
            slide_id=s9_id,
            badge_id=f"s9_badge_{i}",
            label=f"0{i + 1}",
            x=card_x + 28.0,
            y=292.0,
            size=48.0,
            font_size=18.0,
        )
        add_styled_textbox(
            ops,
            slide_id=s9_id,
            box_id=f"s9_hdr_{i}",
            text=col_hdr,
            x=card_x + 28.0,
            y=356.0,
            width=352.0,
            height=68.0,
            font_size=25.0,
            bold=True,
            color=CHARCOAL,
            font_family="Google Sans",
            highlight_phrase=col_hl,
            highlight_color=BLUE,
        )
        for b_idx, b_txt in enumerate(col_buls):
            add_styled_textbox(
                ops,
                slide_id=s9_id,
                box_id=f"s9_col_{i}_b{b_idx}",
                text=b_txt,
                x=card_x + 28.0,
                y=440.0 + b_idx * 96.0,
                width=352.0,
                height=76.0,
                font_size=20.0,
                bold=False,
                color=BODY_TEXT,
                font_family="Google Sans Text",
            )
    add_cloudstyle_footer(ops, s9_id, "s9")

    # 8 Two-Column Diagram Slides (The Autonomy Maturity Gap + CUJs 1, 2, 3, 4A, 4B, 5A, 6)
    cuj_diagram_slides = [
        (
            "slide_1790873605653975387_9",
            "s7",
            {
                "textbox_1790873605653990076_15",
                "textbox_1790873605653995847_17",
                "SLIDES_API558098596_0",
            },
            [
                "Code velocity stalls at CAB gates",
                "Unguarded agents create package risks",
                "Shift-down guardrails clear delivery bottlenecks",
                "Paved roads enable safe velocity",
            ],
        ),
        (
            "slide_1790873605654190256_187",
            "s12",
            {
                "textbox_1790873605654209466_193",
                "textbox_1790873605654213606_195",
                "SLIDES_API1755420697_0",
            },
            [
                "Cloud Workstations enforce VPC-SC and CMEK",
                "Jetski runs 16-thread indexing and tests",
                "ADC templates prevent unapproved shadow databases",
                "Assured OSS blocks hallucinated upstream packages",
            ],
        ),
        (
            "slide_1790873605654253026_205",
            "s14",
            {
                "textbox_1790873605654264266_211",
                "textbox_1790873605654267806_213",
                "SLIDES_API499341501_0",
            },
            [
                "2nd-Gen Developer Connect eliminates PATs",
                "Wiz multi-level review blocks risks",
                "Artifact Analysis + App Hub context",
                "Syft SPDX 2.3 SBOM generation",
            ],
        ),
        (
            "slide_1790873605654320246_284",
            "s16",
            {
                "textbox_1790873605654333216_290",
                "textbox_1790873605654337126_292",
                "SLIDES_API1410622475_0",
            },
            [
                "Opinionated Cloud Deploy progressive delivery patterns",
                "Path-isolated triggers separate UI and API",
                "Terraform replica sandboxes validate full stacks",
                "Pre-production DB and patch tests",
            ],
        ),
        (
            "slide_1790873605654359206_302",
            "s17",
            {
                "textbox_1790873605654368166_308",
                "textbox_1790873605654371716_310",
                "SLIDES_API471577965_0",
            },
            [
                "Skaffold verifyJob probers test endpoints",
                "SANDBOX_MODE canary eval isolates traffic",
                ">= 0.80 groundedness gate blocks drift",
                "7-point Gateway prober checks engines",
            ],
        ),
        (
            "slide_1790873605654390596_320",
            "s18",
            {
                "textbox_1790873605654403246_326",
                "textbox_1790873605654407106_328",
                "SLIDES_API1267225493_0",
            },
            [
                "SLSA L3 & SD Trust attestations",
                "Binary Authorization blocks unsigned images",
                "Cloud Deploy freeze windows protect holidays",
                "Crawl to Walk to Run CAB",
            ],
        ),
        (
            "slide_1790873605654469326_399",
            "s21",
            {
                "textbox_1790873605654479586_405",
                "textbox_1790873605654483697_407",
                "SLIDES_API1167493760_0",
            },
            [
                "Option A Agent Gateway governs reasoning",
                "Inline Model Armor DLP masks PII",
                "SPIFFE mTLS identity spiffe://riccardo-blog-test-v1.svc.id.goog",
                "X-Governed-By loop guard blocks recursion",
            ],
        ),
        (
            "slide_1790873605654546437_438",
            "s22",
            {
                "textbox_1790873605654556737_444",
                "textbox_1790873605654560857_446",
                "SLIDES_API1603003118_0",
            },
            [
                "App Hub + Wiz runtime map",
                "100% owner attribution for digests",
                "ADC standards built into templates",
                "SCC Audit Manager continuous compliance",
            ],
        ),
    ]
    for sid, pfx, kept_ids, bullets in cuj_diagram_slides:
        restyle_cuj_diagram_slide(
            ops,
            slide_obj=slide_by_id[sid],
            prefix=pfx,
            bullets=bullets,
            preserved_ids=kept_ids,
        )

    # -------------------------------------------------------------------------
    # 9. Executive Impact Stats Slide (h57c6b61f997b5f7c_1_2060 -> Target Slide 24)
    # -------------------------------------------------------------------------
    s24_id = "h57c6b61f997b5f7c_1_2060"
    for stat_el in [
        "h57c6b61f997b5f7c_1_2061",
        "h57c6b61f997b5f7c_1_2062",
        "h57c6b61f997b5f7c_1_2063",
        "h57c6b61f997b5f7c_1_2064",
        "h57c6b61f997b5f7c_1_2065",
        "h57c6b61f997b5f7c_1_2066",
        "h57c6b61f997b5f7c_1_2067",
        "h57c6b61f997b5f7c_1_2068",
    ]:
        ops.append({"op": "delete-element", "element": stat_el})

    add_styled_textbox(
        ops,
        slide_id=s24_id,
        box_id="s24_title",
        text="Hardened Agentic SDLC impact",
        x=72.5,
        y=96.0,
        width=410.0,
        height=180.0,
        font_size=42.0,
        bold=True,
        color=CHARCOAL,
        font_family="Google Sans",
        highlight_phrase="Agentic SDLC",
        highlight_color=BLUE,
    )
    add_styled_textbox(
        ops,
        slide_id=s24_id,
        box_id="s24_summary",
        text=(
            "Shift-left and shift-down guardrails accelerate software delivery across "
            "Build, Deploy, and Operate. Enterprises ship autonomous agents at machine "
            "speed with full security and ownership traceability."
        ),
        x=72.5,
        y=295.0,
        width=410.0,
        height=270.0,
        font_size=21.0,
        bold=False,
        color=BODY_TEXT,
        font_family="Google Sans Text",
    )

    stats_rows = [
        (
            "< 2",
            "Minutes",
            "Commit-to-dev velocity across 3 decoupled pipelines",
            180.0,
            96.0,
        ),
        (
            "13.56",
            "Megabytes",
            "Hermetic WASM frontend image with < 40 ms Go cold start",
            360.0,
            92.0,
        ),
        (
            "100%",
            "Traceability",
            "Live SBOM-to-owner mapping across 580+ verified tests",
            540.0,
            92.0,
        ),
    ]
    for i, (num_val, unit_lbl, desc_lbl, sy, num_fs) in enumerate(stats_rows):
        add_styled_textbox(
            ops,
            slide_id=s24_id,
            box_id=f"s24_num_{i}",
            text=num_val,
            x=514.0,
            y=sy,
            width=265.0,
            height=130.0,
            font_size=num_fs,
            bold=True,
            color=BLUE,
            font_family="Google Sans",
            content_alignment="MIDDLE",
        )
        full_lbl = f"{unit_lbl}\n{desc_lbl}"
        add_styled_textbox(
            ops,
            slide_id=s24_id,
            box_id=f"s24_lbl_{i}",
            text=full_lbl,
            x=797.0,
            y=sy + 12.0,
            width=565.0,
            height=115.0,
            font_size=24.0,
            bold=False,
            color=CHARCOAL,
            font_family="Google Sans Text",
            highlight_phrase=unit_lbl,
            highlight_color=CHARCOAL,
            content_alignment="MIDDLE",
        )


    # -------------------------------------------------------------------------
    # 10. Reorder all 26 slides into exact TARGET_SLIDE_ORDER (Slide 0..25)
    # -------------------------------------------------------------------------
    for sid in reversed(TARGET_SLIDE_ORDER):
        ops.append({
            "op": "reorder-slide",
            "slide": sid,
            "position": 0,
        })

    # -------------------------------------------------------------------------
    # 11. Populate Structured Speaker Notes across all 26 slides
    # -------------------------------------------------------------------------
    for idx, sid in enumerate(TARGET_SLIDE_ORDER):
        ops.append({
            "op": "set-notes",
            "slide": sid,
            "text": SLIDE_NOTES_V3[idx],
        })

    return ops


def preflight_verify(ops: list[dict]) -> None:
    """Runs strict preflight verification on all slide text and speaker notes."""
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
        r"Governace",
        r"\bLorem\b",
        r"\bipsum\b",
        r"\bDoler\b",
        r"\bAmit\b",
        r"Keep these",
        r"\bNokia\b",
    ]
    for op in ops:
        txt = op.get("text", "")
        if not txt:
            continue
        for pat in forbidden_patterns:
            m = re.search(pat, txt, re.IGNORECASE)
            if m:
                raise ValueError(
                    f"Preflight violation ({pat}) in slide={op.get('slide')}: '{m.group(0)}' in {txt!r}"
                )
    if len(TARGET_SLIDE_ORDER) != 26:
        raise ValueError(
            f"Expected 26 target slides, got {len(TARGET_SLIDE_ORDER)}"
        )
    if len(SLIDE_NOTES_V3) != 26:
        raise ValueError(
            f"Expected 26 slide notes, got {len(SLIDE_NOTES_V3)}"
        )
    print("Preflight verification passed with 0 violations across all 26 slides.")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--pres-id",
        default=DEFAULT_V3_PRES_ID,
        help="Presentation ID to mutate (pass 'NEW' to clone 1iAOH9KPZEjFs5rhHvVwwkdNUl-PaldwalHvY7ZGm0sc)",
    )
    parser.add_argument(
        "--export-thumbnails",
        action="store_true",
        help="Export /tmp/v3_narrative_slide_0..25.png",
    )
    args = parser.parse_args()

    pres_id = args.pres_id
    if pres_id in PROTECTED_PRES_IDS:
        raise RuntimeError(
            f"Refusing to mutate protected baseline presentation {pres_id}!"
        )

    if not pres_id or pres_id in ("NEW", "<V3_PRES_ID>"):
        print(f"Cloning {SOURCE_PRES_ID} -> '{DECK_TITLE_V3}'...")
        copy_out = run_cmd([
            GSLIDES_BIN,
            "mutate",
            "copy",
            SOURCE_PRES_ID,
            DECK_TITLE_V3,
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
        print(f"Cloned new v3 presentation: {pres_id}")
        print(f"URL: https://docs.google.com/presentation/d/{pres_id}/edit")

    ast = json.loads(
        run_cmd([GSLIDES_BIN, "readonly", "info", pres_id, "--json"])
    )
    ops = build_v3_batch_ops(ast)
    preflight_verify(ops)

    batch_path = Path("/tmp/v3_narrative_deck_batch.json")
    batch_path.write_text(json.dumps(ops, indent=2))
    print(f"Applying {len(ops)} batch operations to {pres_id}...")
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

    ast_after = json.loads(
        run_cmd([GSLIDES_BIN, "readonly", "info", pres_id, "--json"])
    )
    ordered_slides = ast_after.get("slides", [])
    if len(ordered_slides) != 26:
        raise RuntimeError(
            f"Expected 26 slides after batch, found {len(ordered_slides)}"
        )

    if args.export_thumbnails:
        for idx, s_obj in enumerate(ordered_slides):
            sid = s_obj["objectId"]
            out_png = f"/tmp/v3_narrative_slide_{idx}.png"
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

    print(f"\nSUCCESS! v3 Presentation ID: {pres_id}")
    print(f"Editable URL: https://docs.google.com/presentation/d/{pres_id}/edit")


if __name__ == "__main__":
    main()
