#!/usr/bin/env python3
"""Builds the 55-slide consolidated, generalized Cloudstyle v4 presentation in Google Slides.

Cloned from: 1pT3sCGxCZU_NZT9iwLxBEufdcPbDVu2j2ZYkOi30TtA (67 slides)
Title: "Agentic Governance for the Enterprise: Paved Roads to Build, Secure Deploy, and Operate (v4)"
Canvas: 1440.0 x 810.0 PT (18,288,000 x 10,287,000 EMU, 16:9 widescreen)

Key Features & Remediations:
- Consolidates the 67-slide source presentation into a tight 55-slide executive and technical blueprint
  (49 retained/remediated source slides + 6 new Cloudstyle blank slides; 18 redundant/broken/skipped slides removed)
- 100% generalizes all slide text, callouts, speaker notes, and CUJ architecture diagrams to remove all
  demo-specific identifiers (Conductor, Jetski, Riccardo, Telecom RFI, 3GPP, 13.56 MB, trace IDs) and
  competitor references (Cursor, Nokia)
- Embeds 7 freshly generated 16:9 Cloudstyle CUJ architecture diagrams (docs/images/v4_cuj1..v4_cuj6.jpg)
- Remediates App Hub (Slide 38) into a balanced 2-column Cloudstyle layout with 3 left cards and framed screenshot
- Adds Build Key Takeaways (Slide 26), Cloud Deploy & Binary Authorization (Slide 31), Secure Deploy Key Takeaways
  (Slide 36), Unified Agentic SDLC Synthesis (Slide 47), Adoption Roadmap (Slide 52), and Executive Q&A (Slide 53)
- Fixes all out-of-bounds text elements and overlapping textboxes across all 55 slides
- Populates structured speaker notes (Main Takeaway <= 20 words, 3 Storylines bullets, 2 Anticipated Q&A pairs)
  across all 55 slides with zero Google Writing Style violations
"""

import argparse
import json
from pathlib import Path
import re
import subprocess

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS_IMAGES_DIR = REPO_ROOT / "docs" / "images"
GSLIDES_BIN = "/google/bin/releases/gemini-agents-gslides/gslides"

SOURCE_PRES_ID = "1pT3sCGxCZU_NZT9iwLxBEufdcPbDVu2j2ZYkOi30TtA"
DECK_TITLE_V4 = (
    "Agentic Governance for the Enterprise: "
    "Paved Roads to Build, Secure Deploy, and Operate (v4)"
)
DEFAULT_V4_PRES_ID = "1T3X65fNWK5k1M80sKseVBKnreyt2ZXdzvQnecUZ-eso"

# All 7 protected baseline presentation IDs (must NEVER be mutated)
PROTECTED_PRES_IDS = {
    "1pT3sCGxCZU_NZT9iwLxBEufdcPbDVu2j2ZYkOi30TtA",  # 67-slide v4 source deck
    "1xFG8hvDDQ3L4EDT7lJmC-qo-P0DYo9q1c8wX4UNyVOQ",  # 27-slide v3 deck
    "1iAOH9KPZEjFs5rhHvVwwkdNUl-PaldwalHvY7ZGm0sc",  # 29-slide v3 source draft
    "1iXaHVc76ToPeAKeD4wi_5c7M0RdtaMa5OBznA9Ud1SA",  # 29-slide backup copy
    "1M04GAFm-WV7CXIxrAVJG5RzmNd0e6o0ilOJTziBRdFI",  # 17-slide v2 deck
    "1YDpkTh54REcKUh6JF59r0_oLU2oiuwT2lAgNmNviK3s",  # 13-slide v1 deck
    "1EXtNoj3Hp9G2WlBH3dkTaLmc8Jb9cZdpDkH3KpLBg3Q",  # 11-slide legacy technical deck
}

BASE_SIZE_PT = 236.2204724409449

# Cloudstyle palette
BLUE = "#4285F4"
CHARCOAL = "#202124"
BODY_TEXT = "#3C4043"
MUTED_GRAY = "#5F6368"
CARD_BG = "#F8F9FA"
CARD_BORDER = "#E8EAED"
WHITE = "#FFFFFF"

# 18 redundant, skipped, broken, or consolidated source slide IDs to delete from the cloned deck
DELETED_SOURCE_SLIDE_IDS = [
    "h504fb189ea1ab80_1_14161",  # Src 03: Duplicate AI momentum ($15.7T / 52% merged into Src 05)
    "h504fb189ea1ab80_1_14776",  # Src 04: Duplicate AI opportunity
    "h504fb189ea1ab80_1_17791",  # Src 06: Meta "Optional slides" divider
    "h504fb189ea1ab80_1_17836",  # Src 08: Consolidated Customer Zero / lab-to-launch into Src 07
    "h504fb189ea1ab80_1_24556",  # Src 14: Skipped slide
    "h504fb189ea1ab80_1_12884",  # Src 20: Skipped slide
    "h504fb189ea1ab80_1_13858",  # Src 22: Skipped slide
    "h504fb189ea1ab80_1_26709",  # Src 29: Skipped slide
    "h504fb189ea1ab80_1_13517",  # Src 30: Duplicate Cloud Workstations (consolidated into Src 31)
    "h504fb189ea1ab80_1_1544",   # Src 39: Duplicate Agent Registry in Secure Deploy
    "h504fb189ea1ab80_1_1557",   # Src 40: Duplicate Agent Gateway in Secure Deploy
    "h504fb189ea1ab80_1_20577",  # Src 41: Broken pasted screenshot of DORA metrics
    "h504fb189ea1ab80_1_27434",  # Src 43: Consolidated DORA metrics into Src 42
    "h504fb189ea1ab80_1_25229",  # Src 51: Consolidated SPIFFE Agent Identity into Src 50 & Src 52
    "h504fb189ea1ab80_1_24993",  # Src 55: Consolidated Integrated Security into Src 49 & Src 57
    "h504fb189ea1ab80_1_25006",  # Src 56: Consolidated Anomaly Detection into Src 49 & Src 57
    "h504fb189ea1ab80_1_25602",  # Src 58: Consolidated OTel Telemetry Router into Src 57
    "h504fb189ea1ab80_1_3755",   # Src 59: Consolidated Multi-Turn Autoraters into Src 57
]

# 6 deterministic blank (p12) slides added for Stage Takeaways, Cloud Deploy/BinAuthz, Synthesis, Roadmap, and Q&A
NEW_V4_SLIDE_IDS = [
    "v4_slide_build_takeaways",
    "v4_slide_cloud_deploy_binauthz",
    "v4_slide_deploy_takeaways",
    "v4_slide_unified_synthesis",
    "v4_slide_roadmap",
    "v4_slide_qa",
]

# Exact 55-slide sequence (Slide 00 through Slide 54)
TARGET_SLIDE_ORDER = [
    # Part 1: Title & Executive Agenda (2 slides: 00..01)
    "h57c6b61f997b5f7c_1_243",          # 00: Title Slide – Agentic Governance for the Enterprise
    "h57c6b61f997b5f7c_1_1146",         # 01: Contents (01–06)
    # Part 2: Why Google Cloud & Agentic Development Differentiators (10 slides: 02..11)
    "h57c6b61f997b5f7c_1_3452",         # 02: Why Google Cloud?
    "h504fb189ea1ab80_1_14793",         # 03: With new opportunities come new challenges ($15.7T / 52%)
    "h504fb189ea1ab80_1_17808",         # 04: Proven in production at Google scale (Customer Zero / From lab to launch)
    "h504fb189ea1ab80_1_17896",         # 05: Customer momentum & unicorn stats (9M+, 9 of the top 10, Nearly all)
    "h504fb189ea1ab80_1_8946",          # 06: Why Google Cloud for Agentic Development differentiators
    "h504fb189ea1ab80_1_20422",         # 07: Google Cloud first-party AI stack
    "h57c6b61f997b5f7c_1_3496",         # 08: How do enterprises achieve high quality business outcomes with AI Agents?
    "h57c6b61f997b5f7c_1_3513",         # 09: How Gemini Enterprise addresses these challenges
    "h57c6b61f997b5f7c_1_6760",         # 10: Gemini Enterprise & Agent Platform architecture
    "h504fb189ea1ab80_1_11960",         # 11: Evolving Roles of Agents (Typist -> Collaborator -> Factory Operator)
    # Part 3: The Enterprise Trust Hypothesis & Cloud Foundations Spotlights (5 slides: 12..16)
    "slide_1790873605653975387_9",      # 12: The Autonomy Persona Gap
    "h504fb189ea1ab80_1_10073",         # 13: Seamless Collaboration through Gemini Enterprise (Bridging the Persona Gap)
    "h504fb189ea1ab80_1_25385",         # 14: The "Shift Down" platform engineering philosophy
    "h504fb189ea1ab80_1_9549",          # 15: AutoCloud Operator Agent
    "h504fb189ea1ab80_1_1452",          # 16: Agent Governance Lifecycle (Registry, Identity, Gateway, Model Armor, SCC)
    # Part 4: Enterprise Personas & End-to-End CUJ Map (2 slides: 17..18)
    "slide_1790873605654019867_27",     # 17: Meet the Cast: Enterprise Personas (Maya, Priya, Alex, Elena)
    "slide_1790873605654071107_52",     # 18: End-to-End CUJ Map (Build, Secure Deploy, Operate)
    # Stage 1 – Build (8 slides: 19..26)
    "h57c6b61f997b5f7c_1_5406",         # 19: Section Divider – Build
    "h504fb189ea1ab80_1_13430",         # 20: Product Blurb – Application Design Center
    "h504fb189ea1ab80_1_7890",          # 21: Product Blurb – Google Antigravity
    "h57c6b61f997b5f7c_1_6246",         # 22: Product Blurb – Cloud Workstations: Elastic, anti-exfiltration cloud workspaces
    "h57c6b61f997b5f7c_1_6242",         # 23: Product Blurb – Automating compliance (Developer Connect, Cloud Build, Artifact Registry, AOSS)
    "slide_1790873605654190256_187",    # 24: CUJ 1: Sovereign Inner-Loop & Sandboxes (v4_cuj1_sovereign_inner_loop.jpg)
    "slide_1790873605654253026_205",    # 25: CUJ 2: Artifact Security & SBOM Provenance (v4_cuj2_artifact_security.jpg)
    "v4_slide_build_takeaways",         # 26: Build Key Takeaways: Sovereign Velocity & Provenance
    # Stage 2 – Secure Deploy (10 slides: 27..36)
    "h57c6b61f997b5f7c_1_5410",         # 27: Section Divider – Secure Deploy
    "h504fb189ea1ab80_1_11029",         # 28: Framing Blurb – Why to Embrace Agentic AI in SDLC?
    "h504fb189ea1ab80_1_5441",          # 29: Product Blurb – Agent Runtime
    "h504fb189ea1ab80_1_5459",          # 30: Product Blurb – Agent Sandbox
    "v4_slide_cloud_deploy_binauthz",   # 31: Product Blurb – Cloud Deploy & Binary Authorization
    "h504fb189ea1ab80_1_27414",         # 32: Product/Metrics Blurb – Moving Beyond Vanity Metrics (DORA & Outcome Metrics)
    "slide_1790873605654320246_284",    # 33: CUJ 3: Decoupled Pipelines & Sandboxes (v4_cuj3_decoupled_pipelines.jpg)
    "slide_1790873605654359206_302",    # 34: CUJ 4A: Verification & Canary Sandbox (v4_cuj4a_canary_verification.jpg)
    "slide_1790873605654390596_320",    # 35: CUJ 4B: Admission Controls (v4_cuj4b_admission_controls.jpg)
    "v4_slide_deploy_takeaways",        # 36: Secure Deploy Key Takeaways: Progressive Delivery & Trust
    # Stage 3 – Operate & Unified Synthesis (11 slides: 37..47)
    "h57c6b61f997b5f7c_1_5414",         # 37: Section Divider – Operate
    "h504fb189ea1ab80_1_13681",         # 38: Product Blurb – App Hub: Application-Centric Topology & Ownership
    "h504fb189ea1ab80_1_24978",         # 39: Product Blurb – Security Command Center & Agent Inventory
    "h504fb189ea1ab80_1_25185",         # 40: Product Blurb – Agent Registry & SPIFFE Agent Identity
    "h504fb189ea1ab80_1_25198",         # 41: Product Blurb – Agent Gateway
    "h504fb189ea1ab80_1_24921",         # 42: Product Blurb – Model Armor
    "h504fb189ea1ab80_1_3746",          # 43: Product Blurb – Agent Observability (Tracing, Topology, OTel, Autoraters)
    "slide_1790873605654469326_399",    # 44: CUJ 5: Runtime Agent Data Protection (v4_cuj5_agent_data_protection.jpg)
    "slide_1790873605654546437_438",    # 45: CUJ 6: Continuous Runtime Compliance (v4_cuj6_continuous_compliance.jpg)
    "h57c6b61f997b5f7c_1_6250",         # 46: Operate Key Takeaways: Visibility, governance, proactive defense
    "v4_slide_unified_synthesis",       # 47: Unified Agentic SDLC Synthesis: Build, Secure Deploy & Operate
    # Part 5: Conclusion Section (7 slides: 48..54)
    "slide_1790873605654579206_456",    # 48: Section Divider – Conclusion: Freedom and Velocity Through Guardrails
    "h504fb189ea1ab80_1_17850",         # 49: Customer Stories Across Industries (Retail, HCLS, FinServ, Media, Auto)
    "h504fb189ea1ab80_1_20860",         # 50: Customer Case Study – Mars (Accelerating campaigns from months to weeks)
    "h504fb189ea1ab80_1_22681",         # 51: Leading organizations innovating with Gemini Enterprise (NASCAR logos)
    "v4_slide_roadmap",                 # 52: Enterprise Agentic Governance Adoption Roadmap
    "v4_slide_qa",                      # 53: Executive Q&A & Architectural Discussion
    "h57c6b61f997b5f7c_1_2985",         # 54: Thank you
]

# Map of the 7 CUJ slide IDs to their newly generated 16:9 generalized diagrams
CUJ_SLIDE_NEW_IMAGES = [
    ("slide_1790873605654190256_187", DOCS_IMAGES_DIR / "v4_cuj1_sovereign_inner_loop.jpg"),
    ("slide_1790873605654253026_205", DOCS_IMAGES_DIR / "v4_cuj2_artifact_security.jpg"),
    ("slide_1790873605654320246_284", DOCS_IMAGES_DIR / "v4_cuj3_decoupled_pipelines.jpg"),
    ("slide_1790873605654359206_302", DOCS_IMAGES_DIR / "v4_cuj4a_canary_verification.jpg"),
    ("slide_1790873605654390596_320", DOCS_IMAGES_DIR / "v4_cuj4b_admission_controls.jpg"),
    ("slide_1790873605654469326_399", DOCS_IMAGES_DIR / "v4_cuj5_agent_data_protection.jpg"),
    ("slide_1790873605654546437_438", DOCS_IMAGES_DIR / "v4_cuj6_continuous_compliance.jpg"),
]

# Structured speaker notes for all 55 slides (Main Takeaway <= 20 words, 3 Storylines bullets, 2 Anticipated Q&A pairs)
SLIDE_NOTES_V4: list[str] = [
    # 00: Title Slide – Agentic Governance for the Enterprise
    (
        "Main Takeaway: Google Cloud empowers enterprises to build, deploy, and operate agentic software safely at machine velocity.\n\n"
        "Storylines:\n"
        "• Enterprise engineering organizations are transitioning from manual coding loops to autonomous multi-agent software delivery across complex cloud estates.\n"
        "• Our hardened Agentic SDLC blueprint embeds shift-left and shift-down guardrails across Build, Secure Deploy, and Operate so teams innovate safely.\n"
        "• Uniting Google Cloud Foundations, Wiz, and Vertex AI delivers SLSA Level 3 provenance, NIST 800-53 controls, SOC 2, PCI-DSS, and ISO 42001 compliance.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why do enterprises need an integrated Dev2Prod governance plane beyond coding assistants?\n"
        "• A: Coding speed alone creates downstream bottlenecks unless platform orchestration, supply-chain security, and runtime verification scale together.\n"
        "• Q: How do Google Cloud Foundations, Wiz, and Vertex AI work together in this architecture?\n"
        "• A: Application Design Center and Wiz secure code early, Cloud Deploy gates progressive releases, and Agent Gateway governs runtime workloads."
    ),
    # 01: Contents
    (
        "Main Takeaway: Six cohesive sections connect Google Cloud AI foundations to hardened build, deploy, and operate workflows.\n\n"
        "Storylines:\n"
        "• Sections 01 and 02 establish Why Google Cloud for Agentic Development alongside the Enterprise Trust Hypothesis and Cloud Foundations spotlights.\n"
        "• Sections 03, 04, and 05 detail Critical User Journeys 1 through 6 across Stage 1 Build, Stage 2 Secure Deploy, and Stage 3 Operate.\n"
        "• Section 06 concludes with cross-industry customer outcomes, a 90-day enterprise adoption roadmap, and executive architectural Q&A.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How do the six agenda sections align with both executive and platform engineering priorities?\n"
        "• A: Sections 01 and 02 frame strategic architecture, Sections 03 to 05 detail technical execution, and Section 06 guides enterprise rollout.\n"
        "• Q: Can organizations adopt individual stages of this blueprint incrementally?\n"
        "• A: Yes, teams can start with Cloud Workstations in Build, Cloud Deploy verification in Secure Deploy, or Agent Gateway and App Hub in Operate."
    ),
    # 02: Why Google Cloud?
    (
        "Main Takeaway: Google Cloud combines a co-designed full AI stack, open multicloud flexibility, and hyperscale trust.\n\n"
        "Storylines:\n"
        "• First, our full-stack advantage co-designs every layer from custom TPUs and Gemini models to agent lifecycle management for superior efficiency.\n"
        "• Second, our open multicloud platform integrates with existing developer tools, open models, and enterprise systems so your strategy evolves – without lock-in.\n"
        "• Third, our planet-scale infrastructure delivers built-in resilience, security, scalability, and sovereignty backed by Google zero-trust engineering.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How does Google Cloud prevent vendor lock-in while offering an integrated first-party AI stack?\n"
        "• A: We support open-source models, Model Context Protocol, Agent2Agent interoperability, and third-party tools across multicloud environments.\n"
        "• Q: How does Google Cloud satisfy strict regional data residency and sovereignty requirements?\n"
        "• A: Customer-managed encryption keys, VPC Service Controls, and Assured Workloads keep code, prompts, and telemetry inside sovereign boundaries."
    ),
    # 03: With new opportunities come new challenges ($15.7T / 52%)
    (
        "Main Takeaway: Capturing the $15.7T AI opportunity requires turning experimentation into governed, production-grade outcomes.\n\n"
        "Storylines:\n"
        "• AI is projected to contribute $15.7T to the global economy by 2030, and 52% of enterprises have already deployed AI agents in production.\n"
        "• Engineering leaders must balance rapid experimentation with operational stability so autonomous changes never jeopardize mission-critical systems.\n"
        "• Regulated industries require built-in risk mitigation, cryptographic provenance, and runtime policy enforcement before scaling agent autonomy.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why do many enterprise AI pilots stall before reaching full production scale?\n"
        "• A: Pilots often bypass security, compliance, and observability gates that become mandatory blockers during Change Advisory Board reviews.\n"
        "• Q: How do paved roads resolve the tension between AI velocity and enterprise risk mitigation?\n"
        "• A: Paved roads embed security scanning, sandbox evaluation, and runtime DLP directly into developer templates and deployment pipelines."
    ),
    # 04: Proven in production at Google scale (Customer Zero / From lab to launch)
    (
        "Main Takeaway: Google serves as Customer Zero, proving agentic architectures from lab to launch at hyperscale.\n\n"
        "Storylines:\n"
        "• Through our Customer Zero model – From lab to launch – Google validates agentic development, DevOps, and security patterns across internal production workspaces.\n"
        "• Across core business functions and marketing, multi-agent orchestrators process millions of compliant interactions and accelerate campaign launches.\n"
        "• In DevOps and security operations, autonomous agents accelerate complex code migrations and reduce threat triage times compared to manual workflows.\n\n"
        "Anticipated Q&A:\n"
        "• Q: What does Google as Customer Zero mean for enterprise platform engineering teams?\n"
        "• A: Every guardrail, evaluation harness, and runtime sandbox in Vertex AI and Cloud Foundations reflects lessons learned operating Google production systems.\n"
        "• Q: How did agentic workflows improve Google internal engineering and security velocity?\n"
        "• A: Agents automated multi-repository code migrations and security alert triage while human engineers retained cryptographic approval over rollouts."
    ),
    # 05: Customer momentum & unicorn stats (9M+, 9 of the top 10, Nearly all)
    (
        "Main Takeaway: Over 9M developers, 9 of the top 10 AI labs, and nearly all generative AI unicorns build on Google Cloud.\n\n"
        "Storylines:\n"
        "• More than 9M developers build monthly with Google models and developer platforms, validating the ergonomics of our inner-loop tooling.\n"
        "• Nine of the top 10 frontier AI research labs rely on Google Cloud AI Hypercomputer and planet-scale infrastructure for training and inference.\n"
        "• Nearly all generative AI unicorns build on Google Cloud to scale from early prototypes to enterprise-ready multi-agent production systems.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why do frontier AI labs and unicorns standardize on Google Cloud infrastructure?\n"
        "• A: Co-designed TPUs, high-throughput networking, and managed Vertex AI runtimes deliver predictable latency and industry-leading price-performance.\n"
        "• Q: How do traditional enterprises benefit from this developer and unicorn ecosystem?\n"
        "• A: Enterprises gain immediate access to the same hardened runtimes, open protocols, and partner integrations proven by AI-first leaders."
    ),
    # 06: Why Google Cloud for Agentic Development differentiators
    (
        "Main Takeaway: Four core differentiators make Google Cloud the trusted foundation for enterprise agentic development.\n\n"
        "Storylines:\n"
        "• Safe Agents Everywhere combines hardened Agent Runtime and Agent Sandbox isolation with Preemptive, Built-In Security via Model Armor and Wiz.\n"
        "• Agent Observability and Quality provide turnkey OpenTelemetry tracing, multi-agent topology maps, and automated evaluation rubrics.\n"
        "• Cost Governance and Model Routing optimize token spend and latency by dynamically routing tasks across Gemini Flash, Gemini Pro, and partner models.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How does Cost Governance and Model Routing prevent runaway token consumption in multi-agent loops?\n"
        "• A: Intelligent model routing pairs simple classification steps with cost-efficient models while reserving frontier reasoning for complex synthesis.\n"
        "• Q: How does Preemptive, Built-In Security differ from bolt-on perimeter firewalls?\n"
        "• A: Security is embedded directly into the agent identity, registry, gateway, and model inference layer rather than relying on network perimeter checks alone."
    ),
    # 07: Google Cloud first-party AI stack
    (
        "Main Takeaway: Google Cloud is the only provider offering first-party solutions across all six layers of the AI stack.\n\n"
        "Storylines:\n"
        "• The bottom layers unite AI Hypercomputer hardware with Research and Frontier Models including Gemini and open weights.\n"
        "• The middle layers combine Agentic Data Cloud and Agentic Defense with the managed Vertex AI Agent Platform.\n"
        "• The top layer delivers turnkey Agents and Applications alongside custom enterprise agents governed by a single control plane.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Can enterprises bring third-party models or external databases into this six-layer AI stack?\n"
        "• A: Yes, Vertex AI Model Garden, Agent Gateway, and BigQuery federated connectors integrate third-party models and multicloud data seamlessly.\n"
        "• Q: How does Agentic Defense protect workloads across all six layers of the stack?\n"
        "• A: Google Threat Intelligence, Mandiant, Wiz, and Security Command Center correlate telemetry from silicon to application endpoints."
    ),
    # 08: How do enterprises achieve high quality business outcomes with AI Agents?
    (
        "Main Takeaway: Scaling AI agents requires solving creation, integration, trust, and continuous innovation challenges.\n\n"
        "Storylines:\n"
        "• Creation and Integration require empowering both domain experts and software engineers to connect agents safely to enterprise data and workflows.\n"
        "• Trust demands governing tens of thousands of agents with least-privilege identities, policy enforcement, and real-time auditability.\n"
        "• Innovation requires modular architectures that adopt new frontier models and protocols without rewriting core application pipelines.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why is Trust the primary blocker when scaling from ten agents to ten thousand agents?\n"
        "• A: Without centralized identity, discovery, and policy gateways, unvetted agents create shadow access paths and compliance blind spots.\n"
        "• Q: How do enterprises avoid rebuilding pipelines every time model capabilities advance?\n"
        "• A: Decoupling agent reasoning tracks from core infrastructure tracks allows teams to upgrade models behind stable evaluation gates."
    ),
    # 09: How Gemini Enterprise addresses these challenges
    (
        "Main Takeaway: Gemini Enterprise unifies Build, Scale, Govern, and Optimize capabilities in one enterprise platform.\n\n"
        "Storylines:\n"
        "• Build empowers every technical and business persona to create grounded agents at the right level of abstraction.\n"
        "• Scale and Govern provide centralized registries, SPIFFE workload identities, Agent Gateway policies, and Security Command Center visibility.\n"
        "• Optimize accelerates continuous improvement using Vertex AI Evaluation autoraters, OpenTelemetry tracing, and partner ecosystem extensions.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How do the Govern and Scale pillars work together during enterprise rollouts?\n"
        "• A: Scale registers and deploys agents across organizational units while Govern enforces uniform IAM, Model Armor, and DLP policies.\n"
        "• Q: What role does Optimize play after an agent reaches production?\n"
        "• A: Optimize monitors live quality scores, latency, and token economics so teams can refine prompts and model routing continuously."
    ),
    # 10: Gemini Enterprise & Agent Platform architecture
    (
        "Main Takeaway: The Gemini Enterprise architecture connects business applications to governed agent runtimes and infrastructure.\n\n"
        "Storylines:\n"
        "• The top tier serves packaged Google Cloud agents, partner solutions, and custom applications built by internal engineering teams.\n"
        "• The middle Agent Platform tier unifies model tuning, ADK frameworks, Agent Runtimes, Sandboxes, Agent Governance, and observability.\n"
        "• The foundational tier powers every workload with AI Hypercomputer scale, Agentic Data Cloud grounding, and Agentic Defense protection.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Where do custom developer-built agents sit within this reference architecture?\n"
        "• A: Custom agents run on the Agent Platform tier using Agent Development Kit, Agent Runtime, and Agent Sandbox while inheriting full governance.\n"
        "• Q: How does the Agent Platform tier enforce policy across both first-party and third-party models?\n"
        "• A: Policy and security gateways intercept all model and tool invocations before requests reach underlying foundation models or APIs."
    ),
    # 11: Evolving Roles of Agents (Typist -> Collaborator -> Factory Operator)
    (
        "Main Takeaway: Software engineering is rising up the abstraction ladder from typist to collaborator to factory operator.\n\n"
        "Storylines:\n"
        "• In the Typist era, accelerated autocomplete assisted line-by-line coding inside the traditional manual write-run-debug loop.\n"
        "• In the Collaborator era, synchronous chat agents paired with developers in real time to draft functions and unit tests.\n"
        "• In the Factory Operator era, autonomous agents run asynchronously in parallel sandboxes and deliver verified pull requests and logs.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why does the Factory Operator role require a fundamentally different SDLC architecture?\n"
        "• A: When asynchronous agents generate dozens of pull requests per hour, human reviewers cannot manually inspect every line without automated verification gates.\n"
        "• Q: How does the engineer role change when operating an autonomous software factory?\n"
        "• A: Engineers focus on specifying architectural constraints, acceptance rubrics, and security guardrails while agents execute implementation tasks."
    ),
    # 12: The Autonomy Persona Gap
    (
        "Main Takeaway: Bridging the Autonomy Persona Gap requires paved roads that align developer velocity with operational trust.\n\n"
        "Storylines:\n"
        "• Developers eagerly adopt autonomous coding agents, but unguarded code generation stalls at manual security and Change Advisory Board gates.\n"
        "• Security, platform, and SRE teams face compounding risks from hallucinated packages, unverified behavior drift, and untracked runtime ownership.\n"
        "• Shift-down platform guardrails embed compliance, evaluation, and observability directly into the paved road across Build, Secure Deploy, and Operate.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why do application security and SRE teams often resist autonomous coding tools?\n"
        "• A: Traditional coding tools increase pull-request volume without providing cryptographic provenance, blast-radius isolation, or runtime owner mapping.\n"
        "• Q: How does a paved-road architecture turn security and SRE teams into velocity enablers?\n"
        "• A: By codifying security policies into Application Design Center templates and Cloud Deploy verification gates, compliant code promotes automatically."
    ),
    # 13: Seamless Collaboration through Gemini Enterprise (Bridging the Persona Gap)
    (
        "Main Takeaway: Gemini Enterprise bridges non-technical stakeholders and technical executors through a shared Enterprise Context Hub.\n\n"
        "Storylines:\n"
        "• Product owners, business analysts, and program managers collaborate in Gemini Enterprise grounded in live organizational knowledge.\n"
        "• Software engineers, security architects, and SREs execute in Google Antigravity and Cloud Workstations connected to the same shared context.\n"
        "• Grounding both business intent and engineering execution in one governed workspace eliminates translation drift across the SDLC.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How does the Enterprise Context Hub prevent specification drift between product managers and developers?\n"
        "• A: Architectural requirements, compliance policies, and operational telemetry live in a shared context graph accessible to both workspace and IDE agents.\n"
        "• Q: What access controls govern the Enterprise Context Hub across different personas?\n"
        "• A: Fine-grained IAM and VPC Service Controls ensure each persona and agent only accesses authorized documents, repositories, and telemetry."
    ),
    # 14: The "Shift Down" platform engineering philosophy
    (
        "Main Takeaway: Shift-down platform engineering absorbs security, compliance, and observability into the cloud foundation.\n\n"
        "Storylines:\n"
        "• Shifting everything left onto developers creates cognitive overload when teams must manually configure IAM, encryption, SBOMs, and telemetry.\n"
        "• The Shift Down philosophy moves infrastructure policy, network perimeters, and compliance attestation into pre-approved platform templates.\n"
        "• Developers focus on high-value business and agent logic while platform teams guarantee uniform governance at scale.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How do Shift Left and Shift Down complement each other in an enterprise SDLC?\n"
        "• A: Shift Left provides early feedback in the IDE and CI pipeline, while Shift Down automates the underlying infrastructure and policy enforcement.\n"
        "• Q: Which Google Cloud services implement the Shift Down philosophy directly?\n"
        "• A: Application Design Center, Cloud Workstations, Cloud Deploy, Agent Gateway, and App Hub bake governance directly into platform primitives."
    ),
    # 15: AutoCloud Operator Agent
    (
        "Main Takeaway: AutoCloud Operator Agent brings built-in cloud operations and architecture intelligence into enterprise IDEs.\n\n"
        "Storylines:\n"
        "• Operating under the engineer's own IAM credentials, AutoCloud Operator respects existing organizational permissions and audit trails.\n"
        "• Through Model Context Protocol plugins, it integrates into Google Antigravity, Gemini CLI, Claude Code, Gemini Enterprise, and Cloud Console.\n"
        "• Grounded in App Hub OneGraph topology, Cloud Trace, and support intelligence, it accelerates infrastructure design, rollout reports, and incident mitigation.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How does AutoCloud Operator prevent unauthorized infrastructure mutations?\n"
        "• A: It executes strictly under the authenticated user's IAM principal and requires human-in-the-loop approval before mutating cloud resources.\n"
        "• Q: How does App Hub OneGraph context improve AutoCloud Operator incident diagnosis?\n"
        "• A: OneGraph correlates metrics, logs, traces, and recent deployments across logical application boundaries to pinpoint root causes rapidly."
    ),
    # 16: Agent Governance Lifecycle
    (
        "Main Takeaway: The agent governance lifecycle unites Agent Registry, SPIFFE Identity, Agent Gateway, Model Armor, and SCC.\n\n"
        "Storylines:\n"
        "• Administrators register approved agents, MCP tools, and skills in Agent Registry while binding each workload to a cryptographic SPIFFE Agent Identity.\n"
        "• At runtime, Agent Gateway and Model Armor intercept all ingress, egress, model prompts, and tool calls to enforce authorization and DLP.\n"
        "• Continuous telemetry flows into Cloud Observability and Security Command Center to detect anomalies, vulnerabilities, and overprivileged identities.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How do Agent Registry and Agent Gateway interact when an agent invokes an external MCP tool?\n"
        "• A: The runtime checks Agent Registry for approved tool bindings and routes the call through Agent Gateway for SPIFFE authentication and policy enforcement.\n"
        "• Q: Where do security operations teams monitor policy violations across the governance lifecycle?\n"
        "• A: Security Command Center aggregates Agent Inventory, Model Armor detections, and IAM least-privilege recommendations in a unified console."
    ),
    # 17: Meet the Cast: Enterprise Personas
    (
        "Main Takeaway: Four enterprise personas collaborate across Build, Secure Deploy, and Operate through shared guardrails.\n\n"
        "Storylines:\n"
        "• Maya (AI-Oriented Developer) builds microservices and agent workflows inside sovereign Cloud Workstations using Google Antigravity and Gemini CLI.\n"
        "• Priya (Application Security Engineer) and Alex (Release and Platform Engineer) codify shift-left Wiz checks, ADC templates, and decoupled Cloud Deploy gates.\n"
        "• Elena (SRE and Cloud Operations Lead) governs live production topology, Agent Gateway policies, Model Armor DLP, and continuous compliance in App Hub.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How do these four personas reflect typical enterprise engineering organizations?\n"
        "• A: They represent the four functional pillars – Application Development, AppSec, Platform Engineering, and SRE/SecOps – that must align to ship AI safely.\n"
        "• Q: How does this blueprint eliminate handoff friction between Maya, Priya, Alex, and Elena?\n"
        "• A: Automated SPDX 2.3 SBOMs, Binary Authorization attestations, and App Hub ownership metadata flow automatically from Maya's commit to Elena's dashboard."
    ),
    # 18: End-to-End CUJ Map
    (
        "Main Takeaway: Six Critical User Journeys trace an enterprise change from sovereign inner-loop coding to runtime compliance.\n\n"
        "Storylines:\n"
        "• Stage 1 Build covers CUJ 1 (Sovereign Cloud Workstations and ADC templates) and CUJ 2 (Shift-Left Wiz scanning and SPDX 2.3 SBOM provenance).\n"
        "• Stage 2 Secure Deploy covers CUJ 3 (Decoupled multi-track Cloud Deploy pipelines), CUJ 4A (Canary evaluation sandboxes), and CUJ 4B (Binary Authorization).\n"
        "• Stage 3 Operate covers CUJ 5 (Runtime Agent Gateway, Model Armor DLP, and trace playback) and CUJ 6 (App Hub, Wiz, and SCC Audit Manager reconciliation).\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why is CUJ 4 split into CUJ 4A (Verification) and CUJ 4B (Admission Controls)?\n"
        "• A: Separating automated functional and groundedness verification (CUJ 4A) from cryptographic Binary Authorization and CAB governance (CUJ 4B) clarifies accountability.\n"
        "• Q: How do the six CUJs form a closed feedback loop across the software lifecycle?\n"
        "• A: Runtime findings in CUJ 6 automatically update Application Design Center templates in CUJ 1 so future deployments inherit remediated baselines."
    ),
    # 19: Section Divider – Build
    (
        "Main Takeaway: Stage 1 Build combines sovereign developer workspaces, governed infrastructure templates, and shift-left provenance.\n\n"
        "Storylines:\n"
        "• Developers gain high-velocity inner-loop environments on Cloud Workstations and Google Antigravity inside VPC Service Controls perimeters.\n"
        "• Platform and security teams embed architectural guardrails through Application Design Center templates and Assured Open Source Software packages.\n"
        "• Every commit through 2nd-Gen Developer Connect triggers Cloud Build, Wiz scanning, and Syft SPDX 2.3 SBOM attestation in Artifact Registry.\n\n"
        "Anticipated Q&A:\n"
        "• Q: What is the primary security objective of Stage 1 Build?\n"
        "• A: Ensure zero source-code exfiltration during development and guarantee that every built container artifact carries cryptographic SLSA Level 3 provenance.\n"
        "• Q: How does Stage 1 Build accelerate onboarding for new enterprise developers?\n"
        "• A: Pre-configured Cloud Workstations and Application Design Center templates let developers write compliant code on day one without local setup."
    ),
    # 20: Product Blurb – Application Design Center
    (
        "Main Takeaway: Application Design Center lets platform teams publish governed, reusable infrastructure templates for developers.\n\n"
        "Storylines:\n"
        "• Platform architects compose pre-approved Google Cloud topologies visually or via code, baking in IAM, networking, and security best practices.\n"
        "• Developers instantiate consistent application environments across dev, staging, and production without writing raw boilerplate Terraform.\n"
        "• Built-in drift detection and versioned template updates keep deployed application infrastructure aligned with evolving enterprise standards.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How does Application Design Center prevent developers from provisioning unapproved shadow resources?\n"
        "• A: Developers deploy from curated catalog templates that enforce organizational policy constraints and pre-wired App Hub service registration.\n"
        "• Q: Does Application Design Center integrate with existing GitOps and Terraform workflows?\n"
        "• A: Yes, Application Design Center exports standard Terraform modules directly into enterprise Git repositories for GitOps pipeline execution."
    ),
    # 21: Product Blurb – Google Antigravity
    (
        "Main Takeaway: Google Antigravity is an agent-first development platform built for autonomous multi-step software engineering.\n\n"
        "Storylines:\n"
        "• Antigravity elevates developers from writing boilerplate lines to orchestrating asynchronous coding, testing, and refactoring agents.\n"
        "• Deep integration with Gemini models, Model Context Protocol servers, and Cloud Workstations grounds agents in full repository context.\n"
        "• Built-in verification loops run unit tests, linters, and security checks inside isolated workspaces before presenting diffs for human review.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How does Google Antigravity differ from traditional autocomplete IDE extensions?\n"
        "• A: Antigravity coordinates multi-step planning, code generation, terminal test execution, and artifact verification as a cohesive agentic workflow.\n"
        "• Q: How is enterprise intellectual property protected when using Google Antigravity?\n"
        "• A: Antigravity runs inside customer-governed Cloud Workstations with zero training on customer code and strict VPC Service Controls."
    ),
    # 22: Product Blurb – Cloud Workstations: Elastic, anti-exfiltration cloud workspaces
    (
        "Main Takeaway: Cloud Workstations provide elastic, anti-exfiltration cloud workspaces inside sovereign enterprise perimeters.\n\n"
        "Storylines:\n"
        "• Managed Cloud Workstations run Google Antigravity and Gemini CLI inside private VPC Service Controls perimeters with no local code residency.\n"
        "• Customer-managed encryption keys (CMEK), disablement of local clipboard/file exfiltration, and private ingress protect sensitive intellectual property.\n"
        "• On-demand compute elasticity scales CPU, memory, and GPU resources instantly for large repository indexing and multi-agent test suites.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How do Cloud Workstations eliminate laptop data-loss risks for contractors and distributed teams?\n"
        "• A: Source code, credentials, and build artifacts remain inside encrypted Google Cloud persistent disks and never touch local endpoint storage.\n"
        "• Q: Can platform teams customize the base container image for Cloud Workstations?\n"
        "• A: Yes, platform teams publish custom container images pre-loaded with approved compilers, internal certificates, and security scanners."
    ),
    # 23: Product Blurb – Automating compliance (Developer Connect, Cloud Build, Artifact Registry, AOSS)
    (
        "Main Takeaway: Automated compliance unites Developer Connect, Cloud Build, Artifact Registry, and Assured OSS.\n\n"
        "Storylines:\n"
        "• Second-generation Developer Connect links GitHub, GitLab, and Bitbucket repositories to private Cloud Build pools without static personal access tokens.\n"
        "• Cloud Build and Artifact Registry standardize container compilation, vulnerability scanning, and SLSA Level 3 provenance signing across every commit.\n"
        "• Assured Open Source Software (AOSS) vets upstream packages against supply-chain tampering and blocks hallucinated dependencies.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why is Assured Open Source Software critical when developers use AI coding agents?\n"
        "• A: Coding agents can occasionally suggest non-existent or typosquatted package names; pulling exclusively from Assured OSS blocks dependency confusion attacks.\n"
        "• Q: How does 2nd-Gen Developer Connect improve credential hygiene over traditional webhooks?\n"
        "• A: It uses short-lived federated OAuth and GitHub App installations audited through Cloud IAM rather than long-lived static tokens."
    ),
    # 24: CUJ 1: Sovereign Inner-Loop & Sandboxes
    (
        "Main Takeaway: In CUJ 1, Maya builds inside zero-trust Cloud Workstations using governed Application Design Center templates.\n\n"
        "Storylines:\n"
        "• Maya launches her browser-based Cloud Workstation protected by VPC Service Controls and CMEK encryption, running Google Antigravity and Gemini CLI.\n"
        "• When Maya requests a new persistence layer, Application Design Center templates enforce approved Cloud SQL configurations and block shadow databases.\n"
        "• Pre-commit hooks and Assured Open Source Software repositories validate every dependency before code ever leaves the inner-loop sandbox.\n\n"
        "Anticipated Q&A:\n"
        "• Q: What happens if an autonomous coding agent attempts to pull an unvetted public package during CUJ 1?\n"
        "• A: VPC Service Controls block direct public registry egress and force resolution through Artifact Registry and Assured Open Source Software.\n"
        "• Q: How does Application Design Center assist Maya during inner-loop development?\n"
        "• A: Maya selects a pre-approved ADC architecture template that automatically provisions compliant IAM bindings, network policies, and App Hub tags."
    ),
    # 25: CUJ 2: Artifact Security & SBOM Provenance
    (
        "Main Takeaway: In CUJ 2, Priya enforces shift-left Wiz scanning, SPDX 2.3 SBOM generation, and SLSA Level 3 provenance.\n\n"
        "Storylines:\n"
        "• Maya's pull request triggers Cloud Build via 2nd-Gen Developer Connect, eliminating static tokens and executing inside isolated private worker pools.\n"
        "• Wiz CLI and Artifact Analysis scan source code, infrastructure-as-code, secrets, and container layers, blocking critical vulnerabilities pre-artifact.\n"
        "• Syft generates a comprehensive SPDX 2.3 Software Bill of Materials stored alongside SLSA Level 3 cryptographic attestations in Artifact Registry.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why does Priya enforce Wiz and SBOM checks before pushing to the release registry?\n"
        "• A: Catching secrets, misconfigurations, and vulnerable transitive packages during Cloud Build prevents tainted images from ever entering deployment tracks.\n"
        "• Q: How is the SPDX 2.3 SBOM used later in the software lifecycle?\n"
        "• A: Binary Authorization verifies the SBOM attestation prior to deployment, and Security Command Center reconciles it against live CVE feeds in Operate."
    ),
    # 26: Build Key Takeaways: Sovereign Velocity & Provenance
    (
        "Main Takeaway: Stage 1 Build delivers zero-exfiltration developer velocity, shift-down templates, and cryptographic provenance.\n\n"
        "Storylines:\n"
        "• Sovereign Cloud Workstations and Google Antigravity let developers and coding agents iterate rapidly inside VPC Service Controls perimeters.\n"
        "• Application Design Center and Assured Open Source Software prevent architectural drift and dependency hallucination by default.\n"
        "• Developer Connect, Cloud Build, Wiz, and Artifact Registry ensure every build artifact carries verified SPDX 2.3 SBOM and SLSA Level 3 attestations.\n\n"
        "Anticipated Q&A:\n"
        "• Q: What measurable outcome does an enterprise achieve upon completing Stage 1 Build?\n"
        "• A: 100% of developer workspaces run inside zero-trust perimeters and 100% of release candidate artifacts carry signed SBOM and SLSA attestations.\n"
        "• Q: How does Stage 1 Build prepare artifacts for Stage 2 Secure Deploy?\n"
        "• A: Cryptographic build and security attestations in Artifact Registry serve as the exact admission credentials verified by Cloud Deploy and Binary Authorization."
    ),
    # 27: Section Divider – Secure Deploy
    (
        "Main Takeaway: Stage 2 Secure Deploy automates progressive delivery, isolated canary evaluation, and cryptographic admission.\n\n"
        "Storylines:\n"
        "• Decoupled Cloud Deploy pipelines separate frontend, backend API, and AI agent release tracks to minimize deployment blast radius.\n"
        "• Managed Agent Runtime and Agent Sandbox environments execute automated functional probers and Vertex AI Evaluation groundedness gates.\n"
        "• Binary Authorization and SD Trust enforce cryptographic Kritis attestations and progressive Change Advisory Board governance.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why must enterprises modernize deployment pipelines for the Agentic Development Life Cycle?\n"
        "• A: Probabilistic agent prompts and model upgrades require continuous behavioral evaluation gates in addition to deterministic unit tests.\n"
        "• Q: How does Stage 2 Secure Deploy reduce Change Advisory Board review lead times?\n"
        "• A: Automated canary verification and signed Binary Authorization attestations replace manual spreadsheet checklists with cryptographic proof."
    ),
    # 28: Framing Blurb – Why to Embrace Agentic AI in SDLC?
    (
        "Main Takeaway: Agentic AI amplifies engineering velocity across complex cloud topologies while demanding governed delivery.\n\n"
        "Storylines:\n"
        "• As a Velocity Amplifier, AI collapses multi-hour research, code synthesis, and test authoring loops into minutes.\n"
        "• Compounding Complexity across distributed microservices, multi-agent topologies, and security standards makes manual coordination unsustainable.\n"
        "• Embedding autonomous verification agents directly into the delivery pipeline turns SDLC complexity into a repeatable competitive advantage.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why is applying AI only to code generation insufficient for enterprise SDLC transformation?\n"
        "• A: If code generation accelerates by 5x while testing, security review, and deployment remain manual, the bottleneck simply shifts downstream.\n"
        "• Q: Where do agents deliver the highest leverage during the Secure Deploy stage?\n"
        "• A: Agents excel at generating synthetic canary test cases, evaluating multi-turn groundedness rubrics, and validating deployment rollout health."
    ),
    # 29: Product Blurb – Agent Runtime
    (
        "Main Takeaway: Vertex AI Agent Runtime deploys and scales containerized agents with sub-second startups and IAM bindings.\n\n"
        "Storylines:\n"
        "• Agent Runtime provisions managed execution environments in seconds with sub-second cold starts and scales to thousands of agents per project.\n"
        "• Bring Your Own Container support across Python, Java, TypeScript, and Go ensures local development mirrors cloud execution identically.\n"
        "• Resource-level IAM policy bindings and built-in session state management isolate multi-tenant enterprise workloads securely.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How does Agent Runtime simplify the transition from local prototype to cloud production?\n"
        "• A: Its local-equals-cloud container contract lets engineers deploy the exact container image verified in Cloud Build without proprietary rewrites.\n"
        "• Q: How does Agent Runtime enforce least-privilege access across multiple agents in one project?\n"
        "• A: Resource-level IAM policy bindings attach distinct permissions and SPIFFE identities to each individual agent runtime instance."
    ),
    # 30: Product Blurb – Agent Sandbox
    (
        "Main Takeaway: Agent Sandbox isolates untrusted code execution and GUI automation inside ephemeral, hardened environments.\n\n"
        "Storylines:\n"
        "• Autonomous agents frequently need to execute generated code, parse complex files, or drive headless browsers to complete tasks.\n"
        "• Agent Sandbox provides kernel-isolated, ephemeral execution environments with strict network egress controls and zero persistent state leakage.\n"
        "• Platform teams integrate Agent Sandbox into both pre-production canary verification and live runtime tool execution.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why should agent code-execution tools never run inside the primary application container?\n"
        "• A: Running untrusted or LLM-generated code in the main container exposes service credentials, memory state, and internal VPC networks.\n"
        "• Q: How quickly does Agent Sandbox spin up and tear down isolated execution sessions?\n"
        "• A: Agent Sandbox provisions micro-isolated execution environments on demand and destroys all ephemeral state immediately upon task completion."
    ),
    # 31: Product Blurb – Cloud Deploy & Binary Authorization
    (
        "Main Takeaway: Cloud Deploy and Binary Authorization enforce progressive delivery and cryptographic admission gating.\n\n"
        "Storylines:\n"
        "• Cloud Deploy standardizes multi-stage promotion pipelines across dev, staging, canary, and production with built-in rollback and freeze windows.\n"
        "• Skaffold verifyJob hooks run automated integration tests and Vertex AI Evaluation harnesses inside isolated sandboxes at every promotion gate.\n"
        "• Binary Authorization and SD Trust verify cryptographic Kritis attestations at runtime admission and block unsigned or unverified images.\n\n"
        "Anticipated Q&A:\n"
        "• Q: What happens if someone attempts to deploy a container image directly to production bypassing Cloud Deploy?\n"
        "• A: Binary Authorization rejects the admission request immediately because the image lacks the required build, security, and verification attestations.\n"
        "• Q: How do Cloud Deploy freeze windows protect enterprise reliability during peak business events?\n"
        "• A: Platform teams configure date-based freeze windows that automatically pause non-emergency promotions while allowing authorized hotfix overrides."
    ),
    # 32: Product/Metrics Blurb – Moving Beyond Vanity Metrics (DORA & Outcome Metrics)
    (
        "Main Takeaway: Leading enterprises measure AI success through DORA and business outcome metrics rather than token volume.\n\n"
        "Storylines:\n"
        "• Vanity metrics like raw token consumption or lines of AI-generated code fail to capture software quality, stability, or business value.\n"
        "• Industry leaders pair Agentic Work Units and circuit-breaker dashboards with the five core DORA metrics to govern AI delivery.\n"
        "• Tracking Deployment Frequency, Lead Time for Changes, Change Fail Rate, Failed Deployment Recovery Time, and Rework Rate proves real ROI.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why is Rework Rate a critical metric when evaluating AI-assisted software delivery?\n"
        "• A: High code generation velocity that produces high rework or post-deployment rollbacks indicates missing shift-left verification gates.\n"
        "• Q: How do circuit breakers protect engineering budgets during autonomous agent testing?\n"
        "• A: Automated quota and token circuit breakers halt runaway agent loops in staging before they consume production capacity."
    ),
    # 33: CUJ 3: Decoupled Pipelines & Sandboxes
    (
        "Main Takeaway: In CUJ 3, Alex isolates blast radius using decoupled Cloud Deploy pipelines and ephemeral replica sandboxes.\n\n"
        "Storylines:\n"
        "• Alex configures path-isolated Cloud Deploy pipelines so web frontend, backend API, and AI agent tracks release independently.\n"
        "• Each pipeline provisions an ephemeral Terraform replica sandbox that mirrors production Cloud Run, GKE, and Agent Runtime topologies.\n"
        "• Pre-production database schema migrations and OS security patches are validated in the replica sandbox before touching live traffic.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How do decoupled delivery tracks improve both deployment frequency and incident recovery?\n"
        "• A: Updating an agent prompt or UI asset triggers only its dedicated pipeline in under two minutes without redeploying the core transactional API.\n"
        "• Q: How are ephemeral Terraform sandboxes cleaned up after verification completes?\n"
        "• A: Cloud Deploy post-verification hooks automatically tear down ephemeral sandbox resources to eliminate idle cloud spend."
    ),
    # 34: CUJ 4A: Verification & Canary Sandbox
    (
        "Main Takeaway: In CUJ 4A, automated Skaffold verifyJob probers and Vertex AI Evaluation gate every canary phase.\n\n"
        "Storylines:\n"
        "• Before promoting a candidate release, Cloud Deploy launches a Skaffold verifyJob container inside an isolated canary evaluation sandbox.\n"
        "• Vertex AI Evaluation runs golden-dataset multi-turn rubrics and enforces a minimum 0.80 groundedness and tool-use accuracy threshold.\n"
        "• Synthetic functional probers validate API contracts, latency SLOs, and Agent Gateway policy rules before any live user traffic shifts.\n\n"
        "Anticipated Q&A:\n"
        "• Q: What happens if a new prompt or model version scores below the 0.80 groundedness threshold in CUJ 4A?\n"
        "• A: The Skaffold verifyJob exits non-zero, Cloud Deploy halts canary promotion automatically, and the release never receives a verification attestation.\n"
        "• Q: Why does canary verification run in sandbox mode before shifting live traffic?\n"
        "• A: Sandbox evaluation catches hallucinations, regressions, and latency spikes using synthetic golden datasets with zero impact on real users."
    ),
    # 35: CUJ 4B: Admission Controls
    (
        "Main Takeaway: In CUJ 4B, Binary Authorization and progressive CAB governance enforce cryptographic runtime admission.\n\n"
        "Storylines:\n"
        "• Once CUJ 4A passes, Cloud Build and Cloud Deploy sign Kritis attestations confirming SLSA Level 3 provenance, Wiz clearance, and canary verification.\n"
        "• At runtime admission, Binary Authorization and SD Trust verify all required cryptographic signatures and block any unsigned container digest.\n"
        "• Organizations transition smoothly across Crawl (human CAB review), Walk (automated low-risk promotion), and Run (autonomous policy-gated delivery).\n\n"
        "Anticipated Q&A:\n"
        "• Q: How does the Crawl-Walk-Run Change Advisory Board model satisfy enterprise auditors?\n"
        "• A: Every promotion decision is backed by immutable cryptographic attestations and Cloud Audit Logs, whether approved by a human CAB or automated policy.\n"
        "• Q: Can emergency security hotfixes bypass a scheduled Cloud Deploy freeze window safely?\n"
        "• A: Yes, authorized incident commanders can invoke a break-glass override that is cryptographically logged and audited in Security Command Center."
    ),
    # 36: Secure Deploy Key Takeaways: Progressive Delivery & Trust
    (
        "Main Takeaway: Stage 2 Secure Deploy replaces manual release bottlenecks with automated verification and cryptographic trust.\n\n"
        "Storylines:\n"
        "• Decoupled Cloud Deploy tracks and ephemeral Agent Sandboxes isolate blast radius across UI, API, and agent workloads.\n"
        "• Skaffold verifyJob probers and Vertex AI Evaluation enforce quantitative groundedness, safety, and latency SLOs on every release.\n"
        "• Binary Authorization and SD Trust guarantee that only cryptographically attested artifacts execute in production runtimes.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How do Stage 2 Secure Deploy controls impact DORA Change Fail Rate and Lead Time?\n"
        "• A: Automated canary evaluation catches defects pre-production while cryptographic attestation eliminates multi-day manual CAB queues.\n"
        "• Q: How does Stage 2 Secure Deploy hand off metadata to Stage 3 Operate?\n"
        "• A: Deployed container digests, SBOM attestations, and App Hub service registrations flow directly into runtime monitoring and Security Command Center."
    ),
    # 37: Section Divider – Operate
    (
        "Main Takeaway: Stage 3 Operate delivers application-centric topology, runtime agent protection, and continuous compliance.\n\n"
        "Storylines:\n"
        "• App Hub and Agent Registry organize distributed microservices, agents, and MCP tools into logical applications with explicit ownership.\n"
        "• Agent Gateway, SPIFFE Agent Identity, and Model Armor enforce authentication, authorization, and inline DLP across live runtime traffic.\n"
        "• Agent Observability, Wiz, and Security Command Center provide turnkey OpenTelemetry tracing, live autoraters, and automated compliance reconciliation.\n\n"
        "Anticipated Q&A:\n"
        "• Q: What is the primary operational risk when autonomous agents run in production without Stage 3 Operate controls?\n"
        "• A: Without runtime identity, gateway policy, and inline DLP, agents can be manipulated via prompt injection or leak sensitive data through tool calls.\n"
        "• Q: How does Stage 3 Operate unify visibility for both SRE and SecOps teams?\n"
        "• A: App Hub maps every runtime workload to its business owner while Cloud Trace and Security Command Center correlate performance and threat signals."
    ),
    # 38: Product Blurb – App Hub: Application-Centric Topology & Ownership
    (
        "Main Takeaway: App Hub organizes cloud resources and AI agents into logical applications with explicit owner attribution.\n\n"
        "Storylines:\n"
        "• App Hub replaces flat infrastructure resource lists with an application-centric topology spanning Cloud Run, GKE, Vertex AI agents, and databases.\n"
        "• Every registered service and workload binds directly to designated business, developer, and operator owners for instant accountability.\n"
        "• Live topology metadata feeds Cloud Monitoring, AutoCloud Operator, and Security Command Center to route incidents and CVEs in seconds.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How are services and agents registered into App Hub across large enterprise estates?\n"
        "• A: Application Design Center templates and Terraform modules register services and owner attributes automatically during pipeline provisioning.\n"
        "• Q: Why is App Hub critical for zero-day vulnerability response?\n"
        "• A: When a new CVE emerges, App Hub maps the affected container digest immediately to the owning engineering team without manual war-room triage."
    ),
    # 39: Product Blurb – Security Command Center & Agent Inventory
    (
        "Main Takeaway: Security Command Center provides unified agent inventory, vulnerability management, and active threat detection.\n\n"
        "Storylines:\n"
        "• Agent Inventory automatically discovers and catalogs every agent project, owner, runtime environment, connected tool, and model endpoint.\n"
        "• Vulnerability Management and Least-Privilege IAM Recommendations identify vulnerable agent skills and overprivileged service principals.\n"
        "• Real-time Threat Detection monitors runtime execution for malicious code, prompt injection patterns, and anomalous outbound connections.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How does Security Command Center eliminate shadow AI across an enterprise organization?\n"
        "• A: Organization-level asset discovery continuously scans projects to surface unregistered agents, MCP servers, and model endpoints.\n"
        "• Q: How does Security Command Center help teams right-size agent IAM permissions?\n"
        "• A: IAM Recommender analyzes actual runtime tool invocations and generates least-privilege policy bindings to remove unused permissions."
    ),
    # 40: Product Blurb – Agent Registry & SPIFFE Agent Identity
    (
        "Main Takeaway: Agent Registry and built-in SPIFFE Agent Identity deliver scalable discovery and cryptographic authentication.\n\n"
        "Storylines:\n"
        "• Centralized Agent Registry and Tool Registry catalog approved enterprise agents, Model Context Protocol servers, endpoints, and reusable skills.\n"
        "• Every registered agent receives a built-in Google Cloud IAM principal backed by open SPIFFE cryptographic workload identity standards.\n"
        "• Policy engines restrict tool and data access based on verified agent registration status and mutual TLS SPIFFE identity.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why do AI agents need a dedicated SPIFFE Agent Identity distinct from standard service accounts?\n"
        "• A: Dedicated SPIFFE agent principals provide cryptographic mTLS workload attestation, fine-grained audit attribution, and automated credential rotation.\n"
        "• Q: How does the Tool Registry prevent agents from invoking unapproved external APIs?\n"
        "• A: Agents can only bind to MCP servers and tools that have been vetted and published in the centralized Tool Registry."
    ),
    # 41: Product Blurb – Agent Gateway
    (
        "Main Takeaway: Agent Gateway serves as the centralized control plane for agent-to-agent and agent-to-tool communication.\n\n"
        "Storylines:\n"
        "• Agent Gateway replaces fragmented point-to-point network configurations with a managed ingress and egress control plane for AI agents.\n"
        "• Built-in authentication, authorization, auth-token injection, and AI security policies govern traffic across agents, MCP servers, and APIs.\n"
        "• Automated OpenTelemetry trace headers and loop-prevention guards provide end-to-end visibility and block recursive agent storms.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How does Agent Gateway handle credentials when an agent calls a downstream enterprise API?\n"
        "• A: Agent Gateway performs secure auth-token injection at the proxy layer so downstream API secrets never reside inside the agent prompt or container.\n"
        "• Q: What protocols does Agent Gateway support for multi-agent and tool interoperability?\n"
        "• A: It supports HTTP/gRPC REST APIs, Model Context Protocol (MCP) for tool invocation, and Agent2Agent (A2A) protocol for multi-agent orchestration."
    ),
    # 42: Product Blurb – Model Armor
    (
        "Main Takeaway: Model Armor inspects prompts and responses inline to block prompt injections, jailbreaks, and PII leaks.\n\n"
        "Storylines:\n"
        "• Content and Prompt Safety models detect jailbreak attempts, indirect prompt injections, and policy-violating content categories in real time.\n"
        "• Sensitive Data Protection (DLP) templates redact or mask regulated PII, credentials, and financial data before prompts reach an LLM or return to users.\n"
        "• Google Anti-Virus and Safe Browsing integration scans uploaded documents and URLs to block malicious payloads inline.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Is Model Armor tied to a single model family, or does it protect multi-model architectures?\n"
        "• A: Model Armor operates as a model-agnostic security layer protecting Gemini, Anthropic Claude, Llama, and custom endpoints uniformly.\n"
        "• Q: What happens when Model Armor detects sensitive PII in an outbound agent response?\n"
        "• A: Depending on policy, Model Armor either redacts the sensitive fields inline or blocks the response fail-closed while emitting an alert to SCC."
    ),
    # 43: Product Blurb – Agent Observability
    (
        "Main Takeaway: Agent Observability unifies turnkey tracing, multi-agent topology, OTel routing, and live traffic autoraters.\n\n"
        "Storylines:\n"
        "• Turnkey dashboards and multi-agent topology graphs visualize token consumption, latency, error rates, and inter-agent delegation paths.\n"
        "• An OpenTelemetry (OTel) Telemetry Router correlates distributed traces across user sessions, Agent Gateway hops, MCP tools, and model calls.\n"
        "• Multi-turn online and offline autoraters continuously score live production traffic for groundedness while feeding anomaly alerts to Security Command Center.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How do online autoraters evaluate live production traffic without adding user-facing latency?\n"
        "• A: The OpenTelemetry router mirrors sampled production traces asynchronously to Vertex AI Evaluation autoraters out of band.\n"
        "• Q: How does Agent Observability integrate with Security Command Center?\n"
        "• A: High-fidelity signals such as sudden token spikes, repeated Model Armor blocks, or quality drift surface as in-context alerts in SCC."
    ),
    # 44: CUJ 5: Runtime Agent Data Protection
    (
        "Main Takeaway: In CUJ 5, Elena governs live enterprise agent traffic with Agent Gateway, SPIFFE mTLS, and Model Armor DLP.\n\n"
        "Storylines:\n"
        "• Every user and sub-agent request routes through Agent Gateway, which verifies SPIFFE mTLS workload identity and injects X-Correlation-ID trace headers.\n"
        "• Inline Model Armor inspects prompts and retrieved context with a strict fail-closed timeout, masking sensitive PII and blocking prompt injections.\n"
        "• Hop-limit loop-guard headers prevent recursive multi-agent call cycles while Cloud Trace records deterministic session playback.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How do Agent Gateway loop-guard headers protect production availability and FinOps budgets?\n"
        "• A: If an agent delegates a task that loops back to an upstream agent beyond the hop threshold, Agent Gateway terminates the cycle immediately.\n"
        "• Q: How does Elena investigate a flagged user interaction during an audit review?\n"
        "• A: Elena queries Cloud Trace by X-Correlation-ID to replay the exact sequence of gateway policy checks, redacted prompts, tool calls, and model outputs."
    ),
    # 45: CUJ 6: Continuous Runtime Compliance
    (
        "Main Takeaway: In CUJ 6, Elena eliminates zero-day war rooms using live SBOM-to-owner reconciliation across App Hub and SCC.\n\n"
        "Storylines:\n"
        "• Wiz and Artifact Analysis continuously reconcile live container digests and SPDX 2.3 SBOMs against emerging CVE advisories.\n"
        "• App Hub maps every running workload digest with 100% attribution to its designated developer and operator owners.\n"
        "• Security Command Center Audit Manager aggregates continuous compliance evidence across NIST 800-53, SOC 2, PCI-DSS, and ISO 42001 frameworks.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How does CUJ 6 transform zero-day vulnerability response from days to minutes?\n"
        "• A: Instead of manually scanning clusters to guess who owns a container, App Hub and Wiz pinpoint the affected package, digest, and owner instantly.\n"
        "• Q: How do remediation updates flow back into the paved road after a CVE is discovered?\n"
        "• A: Platform engineers update the base Application Design Center template and Assured OSS package pin, triggering automated Cloud Deploy rollouts."
    ),
    # 46: Operate Key Takeaways: Visibility, governance, proactive defense
    (
        "Main Takeaway: Stage 3 Operate delivers single-pane visibility, cryptographic identity, and proactive runtime defense.\n\n"
        "Storylines:\n"
        "• Deterministic Cloud Trace playback and OpenTelemetry routing make every multi-agent reasoning step and tool invocation auditable.\n"
        "• App Hub, Agent Registry, Wiz, and Security Command Center provide 100% asset inventory and live SBOM-to-owner attribution.\n"
        "• SPIFFE Agent Identity, Agent Gateway, and inline Model Armor DLP protect live workloads against data exfiltration and prompt injection.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How do Stage 3 Operate controls support continuous regulatory audits such as SOC 2 and ISO 42001?\n"
        "• A: SCC Audit Manager collects runtime policy logs, Model Armor inspection metrics, and SBOM attestations automatically as audit-ready evidence.\n"
        "• Q: Can Elena quarantine a misbehaving agent in production without taking down the entire application?\n"
        "• A: Yes, Elena can revoke the specific agent's policy binding in Agent Gateway or isolate its Agent Runtime service while core APIs stay online."
    ),
    # 47: Unified Agentic SDLC Synthesis: Build, Secure Deploy & Operate
    (
        "Main Takeaway: Build, Secure Deploy, and Operate unite into a closed-loop enterprise governance architecture on Google Cloud.\n\n"
        "Storylines:\n"
        "• Stage 1 Build establishes sovereign inner-loop velocity with Cloud Workstations, Google Antigravity, Application Design Center, Assured OSS, and Wiz.\n"
        "• Stage 2 Secure Deploy enforces progressive delivery and behavioral trust with Cloud Deploy, Agent Sandbox, Vertex AI Evaluation, and Binary Authorization.\n"
        "• Stage 3 Operate governs live production through App Hub, Agent Registry, SPIFFE Identity, Agent Gateway, Model Armor, and Security Command Center.\n\n"
        "Anticipated Q&A:\n"
        "• Q: What is the single thread that connects Stage 1 Build, Stage 2 Secure Deploy, and Stage 3 Operate?\n"
        "• A: Cryptographic identity and metadata – from SPDX 2.3 SBOMs in Build to Binary Authorization in Deploy to SPIFFE and App Hub ownership in Operate.\n"
        "• Q: How does this unified architecture impact both developer experience and CISO confidence?\n"
        "• A: Developers ship code faster on paved roads with zero manual ticket queues, while CISOs gain verifiable enforcement at every lifecycle boundary."
    ),
    # 48: Section Divider – Conclusion: Freedom and Velocity Through Guardrails
    (
        "Main Takeaway: Shift-left and shift-down guardrails turn autonomous coding velocity into safe, measurable enterprise software delivery.\n\n"
        "Storylines:\n"
        "• Guardrails are not brakes; they are the high-banked paved roads that allow enterprise engineering teams to run at autonomous velocity safely.\n"
        "• Leading global organizations across retail, healthcare, financial services, media, and manufacturing are realizing measurable outcomes today.\n"
        "• A phased 30-60-90 day adoption roadmap enables any enterprise to implement these Cloud Foundations and Agent Platform capabilities incrementally.\n\n"
        "Anticipated Q&A:\n"
        "• Q: What is the most important cultural shift required to succeed with Agentic Governance?\n"
        "• A: Shifting from manual gatekeeping to automated platform engineering where security, SRE, and development teams co-own the paved road.\n"
        "• Q: How quickly can an enterprise pilot this end-to-end Build, Secure Deploy, and Operate blueprint?\n"
        "• A: Organizations typically stand up the Phase 1 foundation for their first target application within 30 days."
    ),
    # 49: Customer Stories Across Industries
    (
        "Main Takeaway: Global enterprises across every major industry are turning Google Cloud AI breakthroughs into measurable outcomes.\n\n"
        "Storylines:\n"
        "• In Retail and Healthcare, FairPrice achieved 100x lower campaign creation costs and HCA Healthcare streamlined 20K daily nursing shift handoffs.\n"
        "• In Financial Services, BNY deployed over 100 active agents on Gemini Enterprise for payment validation and automated code repair.\n"
        "• In Media and Automotive, MLB reduced root-cause analysis from hours to seconds and Mercedes-Benz launched its virtual assistant in 10 months.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Which of these customer examples directly highlights agentic software engineering and operations?\n"
        "• A: BNY uses active agents for automated code repair and payment validation, while MLB uses generative AI to automate infrastructure monitoring and root-cause analysis.\n"
        "• Q: What common platform pattern enabled these organizations to move from concept to production rapidly?\n"
        "• A: Each organization combined grounded Gemini Enterprise context with pre-built security, evaluation, and observability guardrails."
    ),
    # 50: Customer Case Study – Mars
    (
        "Main Takeaway: Mars accelerated complex multi-brand workflows from months to weeks using a governed agentic layer on Gemini Enterprise.\n\n"
        "Storylines:\n"
        "• Mars replaced months of manual cross-team orchestration with a managed multi-agent system built on Gemini Enterprise.\n"
        "• A governed agentic layer lets internal teams securely build, scale, govern, and optimize custom agents across global business units.\n"
        "• Unified enterprise search grounds every agent action in authoritative company knowledge while enforcing strict data governance.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How did a managed agentic layer help Mars scale beyond a single point solution?\n"
        "• A: Standardizing on a shared governance and orchestration layer allowed multiple teams to reuse approved agent skills and security policies.\n"
        "• Q: How does this pattern apply to enterprise software engineering organizations?\n"
        "• A: Just as Mars orchestrated multi-agent campaign workflows, engineering teams orchestrate coding, security, and verification agents on a shared control plane."
    ),
    # 51: Leading organizations innovating with Gemini Enterprise (NASCAR logos)
    (
        "Main Takeaway: Industry leaders across finance, technology, retail, healthcare, and manufacturing innovate on Gemini Enterprise.\n\n"
        "Storylines:\n"
        "• Hundreds of global enterprises trust Google Cloud and Gemini Enterprise to run mission-critical customer and internal operations.\n"
        "• Regulated institutions in banking, insurance, healthcare, and public sector rely on our sovereign data controls and compliance certifications.\n"
        "• Shared architectural patterns from these deployments directly inform the paved-road blueprints in Cloud Foundations and Vertex AI.\n\n"
        "Anticipated Q&A:\n"
        "• Q: What compliance certifications support these regulated enterprise deployments on Google Cloud?\n"
        "• A: Google Cloud supports SOC 1/2/3, ISO 27001/42001, PCI-DSS, HIPAA, FedRAMP High, and regional sovereignty frameworks.\n"
        "• Q: How can our teams engage with Google Cloud specialists to benchmark against peer architectures?\n"
        "• A: Google Cloud Customer Engineering and Professional Services offer architectural workshops tailored to your industry and regulatory profile."
    ),
    # 52: Enterprise Agentic Governance Adoption Roadmap
    (
        "Main Takeaway: A phased 30-60-90 day roadmap guides enterprises from foundational workspaces to autonomous operations.\n\n"
        "Storylines:\n"
        "• Phase 1 (Days 1–30) establishes private Cloud Workstations, Application Design Center templates, 2nd-Gen Developer Connect, and App Hub inventory.\n"
        "• Phase 2 (Days 31–60) decouples Cloud Deploy pipelines, enforces Wiz and SPDX 2.3 SBOM attestations via Binary Authorization, and gates canaries with Vertex AI Evaluation.\n"
        "• Phase 3 (Days 61–90+) activates SPIFFE Agent Identity, Agent Gateway with inline Model Armor DLP, and continuous compliance via AutoCloud Operator and SCC.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Do we need to pause active feature development while implementing Phase 1 of the roadmap?\n"
        "• A: No, Phase 1 runs alongside existing pipelines by onboarding a pilot application into Cloud Workstations, ADC, and App Hub with zero downtime.\n"
        "• Q: What is the recommended milestone criteria for advancing from Phase 2 to Phase 3?\n"
        "• A: Once 100% of pilot releases pass automated canary evaluation and Binary Authorization admission, teams enable full runtime Agent Gateway and autonomous CAB promotion."
    ),
    # 53: Executive Q&A & Architectural Discussion
    (
        "Main Takeaway: Aligning platform, security, and operations leaders around shared guardrails unlocks immediate next steps.\n\n"
        "Storylines:\n"
        "• Platform and Developer leaders focus on onboarding teams onto Cloud Workstations, Google Antigravity, and Application Design Center templates.\n"
        "• Application Security leaders align Wiz scanning, Assured Open Source Software, SPDX 2.3 SBOMs, and Binary Authorization with CAB governance.\n"
        "• SRE and SecOps leaders establish runtime control through App Hub, Agent Registry, Agent Gateway, Model Armor, and OpenTelemetry observability.\n\n"
        "Anticipated Q&A:\n"
        "• Q: What is the fastest first step to validate this architecture in our own Google Cloud environment?\n"
        "• A: Select one high-priority service or agent workload for a two-week paved-road workshop covering Build, Secure Deploy, and Operate.\n"
        "• Q: How do we measure success during the initial pilot engagement?\n"
        "• A: Track DORA Lead Time for Changes, Change Fail Rate, 100% SBOM-to-owner attribution in App Hub, and Vertex AI Evaluation groundedness scores."
    ),
    # 54: Thank you
    (
        "Main Takeaway: Partner with Google Cloud to build, deploy, and operate enterprise AI agents with confidence.\n\n"
        "Storylines:\n"
        "• Google Cloud combines planet-scale infrastructure, frontier Gemini models, and end-to-end SDLC governance in one unified platform.\n"
        "• Shift-left and shift-down guardrails empower your developers, security architects, platform engineers, and SREs to move fast together.\n"
        "• Our team is ready to support your hands-on architectural workshop and 30-60-90 day paved-road rollout.\n\n"
        "Anticipated Q&A:\n"
        "• Q: What artifacts and reference templates are available immediately after today's session?\n"
        "• A: We provide reference Terraform modules, Application Design Center blueprints, Skaffold verification harnesses, and Binary Authorization policy templates.\n"
        "• Q: Who should attend the follow-up technical architecture workshop?\n"
        "• A: Invite lead representatives from Application Development, Application Security, Platform Engineering, and SRE/Cloud Operations."
    ),
]


def run_cmd(cmd: list[str]) -> str:
    """Executes a subprocess command and returns stdout, raising RuntimeError on failure."""
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        raise RuntimeError(
            f"Command failed ({res.returncode}): {' '.join(cmd)}\nSTDERR: {res.stderr}\nSTDOUT: {res.stdout}"
        )
    return res.stdout.strip()


def utf16_len(text: str) -> int:
    """Returns length of text in UTF-16 code units."""
    return len(text.encode("utf-16-le")) // 2


def add_styled_textbox(
    ops: list[dict],
    slide_id: str,
    box_id: str,
    text: str,
    x: float,
    y: float,
    width: float,
    height: float,
    font_size: float = 20.0,
    bold: bool = False,
    color: str = CHARCOAL,
    font_family: str = "Google Sans",
    alignment: str = "left",
    content_alignment: str = "TOP",
    highlight_phrase: str | None = None,
    highlight_color: str = BLUE,
) -> None:
    """Adds a styled textbox and optionally highlights a specific phrase in Google Blue."""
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
        "color": color,
        "font_family": font_family,
        "alignment": alignment,
        "content_alignment": content_alignment,
    })
    if highlight_phrase and highlight_phrase in text:
        start_char = text.index(highlight_phrase)
        start_u16 = utf16_len(text[:start_char])
        end_u16 = start_u16 + utf16_len(highlight_phrase)
        ops.append({
            "op": "style-text",
            "element": box_id,
            "start": start_u16,
            "end": end_u16,
            "color": highlight_color,
            "bold": bold,
            "font_size": font_size,
            "font_family": font_family,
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
    """Adds a #F8F9FA rounded rectangle card with #E8EAED 1pt border."""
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
    """Creates a #4285F4 circular badge (ELLIPSE) with a centered white label textbox."""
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


def add_cloudstyle_footer(ops: list[dict], slide_id: str, prefix: str) -> None:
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
    """Populates a slide as a 3-card Cloudstyle layout (card backgrounds first, then badges & text)."""
    ops.append({
        "op": "set-background",
        "slide": slide_id,
        "color": WHITE,
    })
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

    add_styled_textbox(
        ops,
        slide_id=slide_id,
        box_id=f"{prefix}_title",
        text=title,
        x=72.0,
        y=56.0,
        width=1296.0,
        height=64.0,
        font_size=42.0,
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
        y=132.0,
        width=1296.0,
        height=44.0,
        font_size=22.0,
        bold=False,
        color=MUTED_GRAY,
        font_family="Google Sans",
    )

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
            y=318.0,
            width=352.0,
            height=56.0,
            font_size=24.0,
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
            y=384.0,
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
    """Builds a 4-card Cloudstyle layout."""
    ops.append({
        "op": "set-background",
        "slide": slide_id,
        "color": WHITE,
    })
    card_xs = [72.5, 399.3, 726.5, 1056.7]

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
            font_size=44.0,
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
            y=136.0,
            width=1296.0,
            height=44.0,
            font_size=22.0,
            bold=False,
            color=MUTED_GRAY,
            font_family="Google Sans",
        )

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
            font_size=23.0,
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


def rebuild_cuj_slide_v4(
    ops: list[dict],
    slide_obj: dict,
    prefix: str,
    title: str,
    highlight_phrase: str,
    subtitle: str,
    bullets: list[str],
    preserved_ids: set[str],
) -> None:
    """Rebuilds a 2-column CUJ or Autonomy Gap slide with generalized title, subtitle, and 4 left callout cards."""
    slide_id = slide_obj["objectId"]
    ops.append({
        "op": "set-background",
        "slide": slide_id,
        "color": WHITE,
    })

    for el in slide_obj.get("pageElements", []):
        eid = el["objectId"]
        if eid not in preserved_ids:
            ops.append({"op": "delete-element", "element": eid})

    add_styled_textbox(
        ops,
        slide_id=slide_id,
        box_id=f"{prefix}_title",
        text=title,
        x=72.0,
        y=52.0,
        width=1296.0,
        height=64.0,
        font_size=44.0,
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
        y=126.0,
        width=1296.0,
        height=44.0,
        font_size=22.0,
        bold=False,
        color=MUTED_GRAY,
        font_family="Google Sans",
    )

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


def ensure_new_v4_slides(pres_id: str, ast: dict) -> dict:
    """Creates the 6 deterministic blank (p12) slides via raw-batch if not already present."""
    existing_ids = {s["objectId"] for s in ast.get("slides", [])}
    reqs = []
    for new_sid in NEW_V4_SLIDE_IDS:
        if new_sid not in existing_ids:
            reqs.append({
                "createSlide": {
                    "objectId": new_sid,
                    "slideLayoutReference": {"layoutId": "h57c6b61f997b5f7c_1_3066"},
                }
            })
    if reqs:
        raw_path = Path("/tmp/v4_create_slides_raw.json")
        raw_path.write_text(json.dumps({"requests": reqs}, indent=2))
        print(f"Creating {len(reqs)} new blank Cloudstyle slides via raw-batch...")
        run_cmd([GSLIDES_BIN, "mutate", "raw-batch", pres_id, "-f", str(raw_path)])
        ast = json.loads(run_cmd([GSLIDES_BIN, "readonly", "info", pres_id, "--json"]))
    else:
        # Clear any existing elements on the 6 new slides if re-running on an existing v4 deck
        slide_by_id = {s["objectId"]: s for s in ast.get("slides", [])}
        del_reqs = []
        for new_sid in NEW_V4_SLIDE_IDS:
            for el in slide_by_id.get(new_sid, {}).get("pageElements", []):
                del_reqs.append({"deleteObject": {"objectId": el["objectId"]}})
        if del_reqs:
            raw_path = Path("/tmp/v4_clear_new_slides_raw.json")
            raw_path.write_text(json.dumps({"requests": del_reqs}, indent=2))
            run_cmd([GSLIDES_BIN, "mutate", "raw-batch", pres_id, "-f", str(raw_path)])
            ast = json.loads(run_cmd([GSLIDES_BIN, "readonly", "info", pres_id, "--json"]))
    return ast


def build_v4_batch_ops(ast: dict) -> list[dict]:
    """Constructs the complete deterministic batch operations list for the 55-slide v4 presentation."""
    slide_by_id = {s["objectId"]: s for s in ast.get("slides", [])}
    all_element_ids = {
        el.get("objectId")
        for s in ast.get("slides", [])
        for el in s.get("pageElements", [])
    }
    ops: list[dict] = []

    def safe_delete(eid: str) -> None:
        if eid in all_element_ids or eid in slide_by_id:
            ops.append({"op": "delete-element", "element": eid})

    # -------------------------------------------------------------------------
    # 1. Delete the 18 redundant, skipped, broken, or consolidated source slides
    # -------------------------------------------------------------------------
    for del_sid in DELETED_SOURCE_SLIDE_IDS:
        if del_sid in slide_by_id:
            ops.append({"op": "delete-element", "element": del_sid})

    # -------------------------------------------------------------------------
    # 2. Update Slide 01 (Contents – h57c6b61f997b5f7c_1_1146)
    # -------------------------------------------------------------------------
    toc_updates = [
        ("textbox_1790920350427433059_9", "Why Google Cloud & Agentic Development"),
        ("textbox_1790920350427438499_11", "The Enterprise Trust Hypothesis & Cloud Foundations"),
        ("textbox_1790920350427443530_13", "Stage 1 – Build: Sovereign Workspaces & Provenance"),
        ("textbox_1790920350427448690_15", "Stage 2 – Secure Deploy: Progressive Delivery & Sandboxes"),
        ("textbox_1790920350427454099_17", "Stage 3 – Operate: Runtime Governance & Observability"),
        ("textbox_1790920350427458450_19", "Conclusion: Customer Impact, Roadmap & Q&A"),
    ]
    for el_id, new_txt in toc_updates:
        if el_id in all_element_ids:
            ops.append({"op": "update-text", "element": el_id, "text": new_txt})
            ops.append({
                "op": "style-text",
                "element": el_id,
                "font_size": 28.0,
                "font_family": "Google Sans",
                "color": CHARCOAL,
            })

    # -------------------------------------------------------------------------
    # 3. Remediate Retained Slides (OOB elements, overlaps, consolidated stats)
    # -------------------------------------------------------------------------
    # Slide 03 (Src 05: h504fb189ea1ab80_1_14793) – Add $15.7T and 52% stats & delete off-canvas shape
    safe_delete("h504fb189ea1ab80_1_14801")
    for el in slide_by_id.get("h504fb189ea1ab80_1_14793", {}).get("pageElements", []):
        if el["objectId"].startswith("textbox_") or el["objectId"] == "v4_s03_momentum_callout":
            ops.append({"op": "delete-element", "element": el["objectId"]})
    add_styled_textbox(
        ops,
        slide_id="h504fb189ea1ab80_1_14793",
        box_id="v4_s03_momentum_callout",
        text="Market momentum: AI is projected to contribute $15.7T to the global economy by 2030, with 52% of enterprises already deploying AI agents in production.",
        x=55.2,
        y=665.0,
        width=680.0,
        height=65.0,
        font_size=18.0,
        bold=True,
        color=BLUE,
        font_family="Google Sans",
    )

    # Slide 04 (Src 07: h504fb189ea1ab80_1_17808) – Delete OOB copyright & add Customer Zero / From lab to launch
    safe_delete("h504fb189ea1ab80_1_17814")
    for el in slide_by_id.get("h504fb189ea1ab80_1_17808", {}).get("pageElements", []):
        if el["objectId"].startswith("textbox_") or el["objectId"] == "v4_s04_customer_zero":
            ops.append({"op": "delete-element", "element": el["objectId"]})
    add_styled_textbox(
        ops,
        slide_id="h504fb189ea1ab80_1_17808",
        box_id="v4_s04_customer_zero",
        text="Google as Customer Zero – From lab to launch: Every agentic architecture, guardrail, and evaluation pipeline is proven across Google production workspaces.",
        x=46.5,
        y=705.0,
        width=1348.0,
        height=48.0,
        font_size=18.0,
        bold=True,
        color=BLUE,
        font_family="Google Sans",
    )

    # Slide 05 (Src 10: h504fb189ea1ab80_1_17896) – Fix overlapping stat boxes
    for el_id, rx, ry, rw_pt, rh_pt in [
        ("h504fb189ea1ab80_1_17900", 29.4, 37.0, 439.4, 132.0),
        ("h504fb189ea1ab80_1_17898", 918.2, 54.5, 494.4, 114.0),
    ]:
        if el_id in all_element_ids:
            ops.append({
                "op": "resize-element",
                "element": el_id,
                "x": rx,
                "y": ry,
                "width": round(rw_pt / BASE_SIZE_PT, 6),
                "height": round(rh_pt / BASE_SIZE_PT, 6),
            })
    safe_delete("h504fb189ea1ab80_1_17908")
    safe_delete("h504fb189ea1ab80_1_17912")
    for el in slide_by_id.get("h504fb189ea1ab80_1_17896", {}).get("pageElements", []):
        if el["objectId"].startswith("textbox_") or el["objectId"] in ("v4_s05_top10_num", "v4_s05_top10_lbl"):
            ops.append({"op": "delete-element", "element": el["objectId"]})
    add_styled_textbox(
        ops,
        slide_id="h504fb189ea1ab80_1_17896",
        box_id="v4_s05_top10_num",
        text="9 of the top 10",
        x=518.0,
        y=54.5,
        width=360.0,
        height=114.0,
        font_size=54.0,
        bold=True,
        color=BLUE,
        font_family="Google Sans",
    )
    add_styled_textbox(
        ops,
        slide_id="h504fb189ea1ab80_1_17896",
        box_id="v4_s05_top10_lbl",
        text="AI labs use Google Cloud",
        x=538.0,
        y=177.5,
        width=340.0,
        height=120.0,
        font_size=28.0,
        bold=False,
        color=WHITE,
        font_family="Google Sans",
    )

    # Slide 06 (Src 11: h504fb189ea1ab80_1_8946) – Fix OOB width on "Differentiators"
    if "h504fb189ea1ab80_1_8968" in all_element_ids:
        ops.append({
            "op": "resize-element",
            "element": "h504fb189ea1ab80_1_8968",
            "x": 13.4,
            "y": 11.4,
            "width": round(1400.0 / BASE_SIZE_PT, 6),
            "height": round(41.0 / BASE_SIZE_PT, 6),
        })

    # Slide 07 (Src 12: h504fb189ea1ab80_1_20422) – Delete OOB authoring note
    safe_delete("h504fb189ea1ab80_1_20433")

    # Slide 13 (Src 19: h504fb189ea1ab80_1_10073) – Delete duplicate footer textbox
    safe_delete("h504fb189ea1ab80_1_10091")

    # Slide 15 (Src 25: h504fb189ea1ab80_1_9549) – Scrub 'native' and 'Cursor' on AutoCloud Operator slide
    if "h504fb189ea1ab80_1_9555" in all_element_ids:
        ops.append({
            "op": "update-text",
            "element": "h504fb189ea1ab80_1_9555",
            "text": "Personal Operator agent in your 1P or 3P IDE with a built-in AI experience",
        })
        ops.append({
            "op": "style-text",
            "element": "h504fb189ea1ab80_1_9555",
            "font_size": 24.0,
            "font_family": "Google Sans",
            "color": MUTED_GRAY,
        })
    if "h504fb189ea1ab80_1_9563" in all_element_ids:
        ops.append({
            "op": "update-text",
            "element": "h504fb189ea1ab80_1_9563",
            "text": "MCP plugin for enterprise coding and CLI agents (Google Antigravity, Gemini CLI, Claude Code) and cloud surfaces (Gemini Enterprise, Cloud Console).",
        })
        ops.append({
            "op": "style-text",
            "element": "h504fb189ea1ab80_1_9563",
            "font_size": 19.0,
            "font_family": "Google Sans Text",
            "color": BODY_TEXT,
        })

    # Slide 16 (Src 50: h504fb189ea1ab80_1_1452) – Enrich Agent Governance Lifecycle header
    if "h504fb189ea1ab80_1_1467" in all_element_ids:
        ops.append({
            "op": "update-text",
            "element": "h504fb189ea1ab80_1_1467",
            "text": "Agent governance lifecycle\nAgent Registry, SPIFFE Agent Identity, Agent Gateway, Model Armor, and Security Command Center govern execution end to end.",
        })
        ops.append({
            "op": "style-text",
            "element": "h504fb189ea1ab80_1_1467",
            "font_size": 24.0,
            "font_family": "Google Sans",
            "color": CHARCOAL,
        })
        ops.append({
            "op": "style-text",
            "element": "h504fb189ea1ab80_1_1467",
            "start": 0,
            "end": utf16_len("Agent governance lifecycle"),
            "font_size": 40.0,
            "bold": True,
            "font_family": "Google Sans",
            "color": CHARCOAL,
        })

    # Slide 22 (Src 31: h57c6b61f997b5f7c_1_6246) – Scrub 'Jetski' & name Cloud Workstations + workspaces
    if "textbox_1790920350427508370_53" in all_element_ids:
        ops.append({
            "op": "update-text",
            "element": "textbox_1790920350427508370_53",
            "text": "Cloud Workstations: Elastic, anti-exfiltration cloud workspaces",
        })
        ops.append({
            "op": "style-text",
            "element": "textbox_1790920350427508370_53",
            "font_size": 42.0,
            "bold": True,
            "font_family": "Google Sans",
            "color": CHARCOAL,
        })
    if "textbox_1790920350427522610_59" in all_element_ids:
        ops.append({
            "op": "update-text",
            "element": "textbox_1790920350427522610_59",
            "text": "High-spec environments running Google Antigravity and Gemini CLI securely inside private VPC Service Controls perimeters.",
        })
        ops.append({
            "op": "style-text",
            "element": "textbox_1790920350427522610_59",
            "font_size": 20.0,
            "font_family": "Google Sans Text",
            "color": BODY_TEXT,
        })

    # Slide 23 (Src 34: h57c6b61f997b5f7c_1_6242) – Include Artifact Registry alongside Cloud Build
    if "textbox_1790920350427605289_88" in all_element_ids:
        ops.append({
            "op": "update-text",
            "element": "textbox_1790920350427605289_88",
            "text": "Standardize artifact promotion across tiers with automated Cloud Build, Artifact Registry, and Cloud Deploy compliance gates.",
        })
        ops.append({
            "op": "style-text",
            "element": "textbox_1790920350427605289_88",
            "font_size": 20.0,
            "font_family": "Google Sans Text",
            "color": BODY_TEXT,
        })

    # Slide 27 (Src 35: h57c6b61f997b5f7c_1_5410) – Fix dash spacing in Secure Deploy divider subtitle
    if "textbox_1790920350427699960_127" in all_element_ids:
        ops.append({
            "op": "update-text",
            "element": "textbox_1790920350427699960_127",
            "text": "Agentic Development Life Cycle (ADLC) – Multi-track pipelines, replica sandboxes, and cryptographic admission",
        })
        ops.append({
            "op": "style-text",
            "element": "textbox_1790920350427699960_127",
            "font_size": 28.0,
            "font_family": "Google Sans",
            "color": WHITE,
        })

    # Slides 29 & 30 (Src 37 & 38: Agent Runtime & Agent Sandbox) – Resize header width to clear GA badge
    for el_id, rh_pt in [
        ("h504fb189ea1ab80_1_5443", 138.0),
        ("h504fb189ea1ab80_1_5461", 225.3),
    ]:
        if el_id in all_element_ids:
            ops.append({
                "op": "resize-element",
                "element": el_id,
                "x": 52.6,
                "y": 47.1,
                "width": round(1150.0 / BASE_SIZE_PT, 6),
                "height": round(rh_pt / BASE_SIZE_PT, 6),
            })

    # Slide 32 (Src 42: h504fb189ea1ab80_1_27414) – Enrich DORA Metric Alignment card with the 5 DORA metrics
    if "h504fb189ea1ab80_1_27427" in all_element_ids:
        dora_txt = (
            "DORA Metric Alignment\n"
            "Track Deployment Frequency, Lead Time for Changes, Change Fail Rate, "
            "Failed Deployment Recovery Time, and Rework Rate for an undistorted view of AI value."
        )
        ops.append({
            "op": "update-text",
            "element": "h504fb189ea1ab80_1_27427",
            "text": dora_txt,
        })
        ops.append({
            "op": "style-text",
            "element": "h504fb189ea1ab80_1_27427",
            "font_size": 12.0,
            "font_family": "Google Sans Text",
            "color": BODY_TEXT,
        })
        ops.append({
            "op": "style-text",
            "element": "h504fb189ea1ab80_1_27427",
            "start": 0,
            "end": utf16_len("DORA Metric Alignment"),
            "font_size": 14.0,
            "bold": True,
            "font_family": "Google Sans",
            "color": BLUE,
        })

    # Slide 38 (Src 48: h504fb189ea1ab80_1_13681 – App Hub): Remediate into balanced 2-column Cloudstyle slide
    s48_id = "h504fb189ea1ab80_1_13681"
    layout_element_ids = {
        el.get("objectId")
        for l in ast.get("layouts", [])
        for el in l.get("pageElements", [])
    }
    for l_eid in [
        "h504fb189ea1ab80_1_13937",
        "h504fb189ea1ab80_1_13938",
        "h504fb189ea1ab80_1_13939",
        "h504fb189ea1ab80_1_13940",
        "h504fb189ea1ab80_1_13941",
        "h504fb189ea1ab80_1_13942",
        "h504fb189ea1ab80_1_13943",
    ]:
        if l_eid in layout_element_ids:
            ops.append({"op": "delete-element", "element": l_eid})
    for el in slide_by_id.get(s48_id, {}).get("pageElements", []):
        if el["objectId"] != "h504fb189ea1ab80_1_13683":
            ops.append({"op": "delete-element", "element": el["objectId"]})
    ops.append({"op": "set-background", "slide": s48_id, "color": WHITE})
    if "h504fb189ea1ab80_1_13683" in all_element_ids:
        # Intrinsic size of 13683 is 81925 x 51200 EMU (6.4507874 x 4.031496 PT)
        ops.append({
            "op": "resize-element",
            "element": "h504fb189ea1ab80_1_13683",
            "x": 640.0,
            "y": 200.0,
            "width": round(728.0 / (81925.0 / 12700.0), 6),
            "height": round(455.0 / (51200.0 / 12700.0), 6),
        })
    add_styled_textbox(
        ops,
        slide_id=s48_id,
        box_id="v4_apphub_title",
        text="App Hub: Application-Centric Topology & Ownership",
        x=72.0,
        y=48.0,
        width=1296.0,
        height=60.0,
        font_size=42.0,
        bold=True,
        color=CHARCOAL,
        font_family="Google Sans",
        highlight_phrase="Application-Centric Topology",
        highlight_color=BLUE,
    )
    add_styled_textbox(
        ops,
        slide_id=s48_id,
        box_id="v4_apphub_sub",
        text="Organize cloud resources and AI agents into logical business applications with explicit owner attribution",
        x=72.0,
        y=118.0,
        width=1296.0,
        height=44.0,
        font_size=22.0,
        bold=False,
        color=MUTED_GRAY,
        font_family="Google Sans",
    )
    apphub_cards = [
        (
            "Application-centric topology",
            "Group distributed services, GKE workloads, and Vertex AI agents into logical applications.",
        ),
        (
            "Explicit owner attribution",
            "Bind every service and agent to designated business, developer, and operator owners.",
        ),
        (
            "Automated incident routing",
            "Feed live dependency graphs into Cloud Monitoring, AutoCloud Operator, and Security Command Center.",
        ),
    ]
    for i, (ah_head, ah_body) in enumerate(apphub_cards):
        cy = 196.0 + i * 176.0
        add_cloudstyle_card_bg(
            ops,
            slide_id=s48_id,
            card_id=f"v4_apphub_card_{i}",
            x=72.0,
            y=cy,
            width=540.0,
            height=160.0,
        )
        add_circular_badge(
            ops,
            slide_id=s48_id,
            badge_id=f"v4_apphub_badge_{i}",
            label=f"0{i + 1}",
            x=92.0,
            y=cy + 22.0,
            size=44.0,
            font_size=17.0,
        )
        add_styled_textbox(
            ops,
            slide_id=s48_id,
            box_id=f"v4_apphub_head_{i}",
            text=ah_head,
            x=150.0,
            y=cy + 18.0,
            width=444.0,
            height=38.0,
            font_size=21.0,
            bold=True,
            color=CHARCOAL,
            font_family="Google Sans",
        )
        add_styled_textbox(
            ops,
            slide_id=s48_id,
            box_id=f"v4_apphub_body_{i}",
            text=ah_body,
            x=150.0,
            y=cy + 62.0,
            width=444.0,
            height=86.0,
            font_size=17.0,
            bold=False,
            color=BODY_TEXT,
            font_family="Google Sans Text",
        )
    add_cloudstyle_card_bg(
        ops,
        slide_id=s48_id,
        card_id="v4_apphub_cap_bg",
        x=640.0,
        y=668.0,
        width=728.0,
        height=56.0,
    )
    add_styled_textbox(
        ops,
        slide_id=s48_id,
        box_id="v4_apphub_cap_txt",
        text="App Hub Console: Live service dependencies, workload health, and 100% owner traceability",
        x=656.0,
        y=676.0,
        width=696.0,
        height=40.0,
        font_size=17.0,
        bold=True,
        color=BLUE,
        font_family="Google Sans",
        content_alignment="MIDDLE",
    )
    add_cloudstyle_footer(ops, s48_id, "v4_apphub")

    # Slide 40 (Src 52: h504fb189ea1ab80_1_25185) – Consolidate SPIFFE Agent Identity from Src 51
    if "h504fb189ea1ab80_1_25190" in all_element_ids:
        spiffe_txt = (
            "Built-in SPIFFE Agent Identity & Policy\n"
            "Assign every registered agent a unique Google Cloud IAM principal based on open SPIFFE standards to enforce least-privilege access."
        )
        ops.append({
            "op": "update-text",
            "element": "h504fb189ea1ab80_1_25190",
            "text": spiffe_txt,
        })
        ops.append({
            "op": "style-text",
            "element": "h504fb189ea1ab80_1_25190",
            "font_size": 16.0,
            "font_family": "Google Sans Text",
            "color": BODY_TEXT,
        })
        ops.append({
            "op": "style-text",
            "element": "h504fb189ea1ab80_1_25190",
            "start": 0,
            "end": utf16_len("Built-in SPIFFE Agent Identity & Policy"),
            "font_size": 18.0,
            "bold": True,
            "font_family": "Google Sans",
            "color": CHARCOAL,
        })

    # Slide 43 (Src 57: h504fb189ea1ab80_1_3746) – Consolidate OTel Router, Autoraters, Anomaly Detection & SCC
    if "h504fb189ea1ab80_1_3749" in all_element_ids:
        obs_txt = (
            "Turnkey Tracing, Multi-Agent Topology, OTel Telemetry Router & Autoraters:\n"
            "• Turnkey dashboards & topology graphs monitor token usage, latency, error rates, and multi-agent flows.\n"
            "• OpenTelemetry (OTel) Telemetry Router correlates distributed traces across gateways, tools, and models.\n"
            "• Multi-turn online & offline autoraters score live traffic and surface anomaly alerts in Security Command Center."
        )
        ops.append({
            "op": "update-text",
            "element": "h504fb189ea1ab80_1_3749",
            "text": obs_txt,
        })
        ops.append({
            "op": "style-text",
            "element": "h504fb189ea1ab80_1_3749",
            "font_size": 18.0,
            "font_family": "Google Sans Text",
            "color": BODY_TEXT,
        })
        ops.append({
            "op": "style-text",
            "element": "h504fb189ea1ab80_1_3749",
            "start": 0,
            "end": utf16_len("Turnkey Tracing, Multi-Agent Topology, OTel Telemetry Router & Autoraters:"),
            "font_size": 19.0,
            "bold": True,
            "font_family": "Google Sans",
            "color": CHARCOAL,
        })

    # Slide 46 (Src 62: h57c6b61f997b5f7c_1_6250) – Update title to Operate Key Takeaways
    if "textbox_1790920350427645269_105" in all_element_ids:
        ops.append({
            "op": "update-text",
            "element": "textbox_1790920350427645269_105",
            "text": "Operate Key Takeaways: Visibility, governance, proactive defense",
        })
        ops.append({
            "op": "style-text",
            "element": "textbox_1790920350427645269_105",
            "font_size": 40.0,
            "bold": True,
            "font_family": "Google Sans",
            "color": CHARCOAL,
        })

    # Slide 49 (Src 09: h504fb189ea1ab80_1_17850) – Fix 5 overlapping industry header boxes
    for el_id, rx, ry, rw_pt, rh_pt in [
        ("h504fb189ea1ab80_1_17868", 67.6, 350.0, 188.4, 42.0),
        ("h504fb189ea1ab80_1_17872", 344.5, 350.0, 188.4, 42.0),
        ("h504fb189ea1ab80_1_17877", 620.9, 350.0, 188.4, 42.0),
        ("h504fb189ea1ab80_1_17882", 899.8, 350.0, 188.4, 42.0),
        ("h504fb189ea1ab80_1_17892", 1137.6, 339.7, 269.9, 56.0),
    ]:
        if el_id in all_element_ids:
            ops.append({
                "op": "resize-element",
                "element": el_id,
                "x": rx,
                "y": ry,
                "width": round(rw_pt / BASE_SIZE_PT, 6),
                "height": round(rh_pt / BASE_SIZE_PT, 6),
            })

    # Slide 50 (Src 64: h504fb189ea1ab80_1_20860) – Delete OOB banner and bottom off-canvas shape,
    # and restyle bottom-line text to dark charcoal (#202124) on the white canvas
    safe_delete("h504fb189ea1ab80_1_20880")
    safe_delete("h504fb189ea1ab80_1_20863")
    if "h504fb189ea1ab80_1_20872" in all_element_ids:
        ops.append({
            "op": "style-text",
            "element": "h504fb189ea1ab80_1_20872",
            "color": CHARCOAL,
        })

    # -------------------------------------------------------------------------
    # 4. Rebuild Personas (Slide 17) and End-to-End CUJ Map (Slide 18)
    # -------------------------------------------------------------------------
    s17_id = "slide_1790873605654019867_27"
    for el in slide_by_id.get(s17_id, {}).get("pageElements", []):
        ops.append({"op": "delete-element", "element": el["objectId"]})
    build_four_card_slide(
        ops,
        slide_id=s17_id,
        prefix="v4_personas",
        title="Meet the Cast: Enterprise Personas",
        highlight_phrase="Enterprise Personas",
        subtitle="Four core enterprise roles united by shift-left and shift-down guardrails across Build, Secure Deploy, and Operate",
        cards=[
            (
                "Maya – Developer",
                "AI-oriented developer building microservices and agent workflows on private Cloud Workstations with Google Antigravity and Gemini CLI.",
                "Maya",
            ),
            (
                "Priya – AppSec",
                "Application security architect enforcing shift-left Wiz scanning, Assured Open Source Software packages, and SPDX 2.3 SBOM provenance.",
                "Priya",
            ),
            (
                "Alex – Platform",
                "Release and platform engineer governing Application Design Center templates, decoupled Cloud Deploy tracks, and Binary Authorization.",
                "Alex",
            ),
            (
                "Elena – SRE & Ops",
                "Cloud operations lead governing App Hub topology, Agent Registry, Agent Gateway, Model Armor DLP, and Security Command Center.",
                "Elena",
            ),
        ],
    )

    s18_id = "slide_1790873605654071107_52"
    s18_preserved = {
        "s03_g32d0c1d47c3_1_310",
        "s03_g32d0c1d47c3_1_320",
        "s03_g32d0c1d47c3_1_391",
        "s03_g32d0c1d47c3_1_408",
    }
    for el in slide_by_id.get(s18_id, {}).get("pageElements", []):
        if el["objectId"] not in s18_preserved:
            ops.append({"op": "delete-element", "element": el["objectId"]})
    ops.append({"op": "set-background", "slide": s18_id, "color": WHITE})
    add_styled_textbox(
        ops,
        slide_id=s18_id,
        box_id="v4_cujmap_title",
        text="End-to-End Critical User Journey (CUJ) Map",
        x=72.0,
        y=48.0,
        width=1296.0,
        height=60.0,
        font_size=44.0,
        bold=True,
        color=CHARCOAL,
        font_family="Google Sans",
        highlight_phrase="Critical User Journey (CUJ) Map",
        highlight_color=BLUE,
    )
    add_styled_textbox(
        ops,
        slide_id=s18_id,
        box_id="v4_cujmap_sub",
        text="Six enterprise workflows connecting sovereign inner-loop coding, progressive delivery, and runtime governance",
        x=72.0,
        y=118.0,
        width=1296.0,
        height=44.0,
        font_size=22.0,
        bold=False,
        color=MUTED_GRAY,
        font_family="Google Sans",
    )
    for i in range(3):
        card_x = 72.0 + i * 444.0
        add_cloudstyle_card_bg(
            ops,
            slide_id=s18_id,
            card_id=f"v4_cujmap_card_{i}",
            x=card_x,
            y=268.0,
            width=408.0,
            height=420.0,
        )
    cujmap_cols = [
        (
            "Build: Developer & AppSec",
            "Build:",
            [
                "• CUJ 1: Sovereign Cloud Workstations & ADC",
                "• CUJ 2: Shift-left Wiz & SPDX 2.3 SBOM",
            ],
        ),
        (
            "Secure Deploy: Release & Platform",
            "Secure Deploy:",
            [
                "• CUJ 3: Decoupled Cloud Deploy & Sandboxes",
                "• CUJ 4A & 4B: Canary Eval & Binary Authorization",
            ],
        ),
        (
            "Operate: SRE & SecOps",
            "Operate:",
            [
                "• CUJ 5: Agent Gateway, Model Armor & Trace",
                "• CUJ 6: App Hub, Wiz & SCC Audit Manager",
            ],
        ),
    ]
    for i, (col_hdr, col_hl, col_buls) in enumerate(cujmap_cols):
        card_x = 72.0 + i * 444.0
        add_circular_badge(
            ops,
            slide_id=s18_id,
            badge_id=f"v4_cujmap_badge_{i}",
            label=f"0{i + 1}",
            x=card_x + 28.0,
            y=292.0,
            size=48.0,
            font_size=18.0,
        )
        add_styled_textbox(
            ops,
            slide_id=s18_id,
            box_id=f"v4_cujmap_hdr_{i}",
            text=col_hdr,
            x=card_x + 28.0,
            y=356.0,
            width=352.0,
            height=68.0,
            font_size=24.0,
            bold=True,
            color=CHARCOAL,
            font_family="Google Sans",
            highlight_phrase=col_hl,
            highlight_color=BLUE,
        )
        for b_idx, b_txt in enumerate(col_buls):
            add_styled_textbox(
                ops,
                slide_id=s18_id,
                box_id=f"v4_cujmap_col_{i}_b{b_idx}",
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
    add_cloudstyle_footer(ops, s18_id, "v4_cujmap")

    # -------------------------------------------------------------------------
    # 5. Rebuild the 8 Two-Column Diagram Slides (Autonomy Gap + CUJs 1..6)
    #    Note: On the 7 CUJ slides, we delete the old image and insert the new
    #    generalized 16:9 diagram via insert-image-from-file after batch runs.
    # -------------------------------------------------------------------------
    cuj_configs = [
        (
            "slide_1790873605653975387_9",
            "v4_gap",
            "The Autonomy Persona Gap",
            "Autonomy Persona Gap",
            "Bridging developer coding speed and enterprise operational trust across Build, Secure Deploy, and Operate",
            {"SLIDES_API558098596_0"},  # Keep clean Autonomy Gap diagram image
            [
                "Code velocity stalls at manual CAB gates",
                "Unguarded agents introduce supply chain risks",
                "Shift-down guardrails remove manual review bottlenecks",
                "Paved roads unite Build, Deploy, Operate",
            ],
        ),
        (
            "slide_1790873605654190256_187",
            "v4_cuj1",
            "CUJ 1: Sovereign Inner-Loop & Sandboxes",
            "CUJ 1:",
            "Maya builds inside zero-trust Cloud Workstations with Application Design Center templates",
            set(),  # Delete legacy diagram SLIDES_API1755420697_0
            [
                "Cloud Workstations enforce VPC-SC and CMEK",
                "Antigravity IDE accelerates inner-loop coding",
                "ADC templates prevent unapproved shadow resources",
                "Assured OSS blocks hallucinated upstream packages",
            ],
        ),
        (
            "slide_1790873605654253026_205",
            "v4_cuj2",
            "CUJ 2: Artifact Security & SBOM Provenance",
            "CUJ 2:",
            "Priya enforces shift-left Wiz scanning, SPDX 2.3 SBOM generation, and SLSA Level 3 provenance",
            set(),  # Delete legacy diagram SLIDES_API499341501_0
            [
                "2nd-Gen Developer Connect eliminates static tokens",
                "Wiz multi-level checks block critical risks",
                "Artifact Analysis links App Hub owners",
                "Syft generates SPDX 2.3 SBOM attestations",
            ],
        ),
        (
            "slide_1790873605654320246_284",
            "v4_cuj3",
            "CUJ 3: Decoupled Pipelines & Sandboxes",
            "CUJ 3:",
            "Alex isolates blast radius across independent frontend, API, and agent release tracks",
            set(),  # Delete legacy diagram SLIDES_API1410622475_0
            [
                "Opinionated Cloud Deploy progressive delivery tracks",
                "Path-isolated triggers separate frontend and API",
                "Ephemeral Terraform sandboxes validate full stacks",
                "Pre-production database migration and rollback checks",
            ],
        ),
        (
            "slide_1790873605654359206_302",
            "v4_cuj4a",
            "CUJ 4A: Verification & Canary Sandbox",
            "CUJ 4A:",
            "Automated Skaffold verifyJob probers and Vertex AI Evaluation gate every canary phase",
            set(),  # Delete legacy diagram SLIDES_API471577965_0
            [
                "Skaffold verifyJob probers validate live endpoints",
                "Isolated canary sandbox protects production traffic",
                "Vertex AI Evaluation blocks reasoning drift",
                "Automated probers verify gateway policy rules",
            ],
        ),
        (
            "slide_1790873605654390596_320",
            "v4_cuj4b",
            "CUJ 4B: Admission Controls",
            "CUJ 4B:",
            "Cryptographic Binary Authorization admission meets progressive CAB governance",
            set(),  # Delete legacy diagram SLIDES_API1267225493_0
            [
                "SLSA L3 and SD Trust attestations",
                "Binary Authorization blocks unsigned container images",
                "Cloud Deploy freeze windows protect peak seasons",
                "Progressive Crawl to Walk to Run CAB",
            ],
        ),
        (
            "slide_1790873605654469326_399",
            "v4_cuj5",
            "CUJ 5: Runtime Agent Data Protection",
            "CUJ 5:",
            "Elena governs live enterprise agent traffic with Agent Gateway, SPIFFE mTLS, and Model Armor",
            set(),  # Delete legacy diagram SLIDES_API1167493760_0
            [
                "Agent Gateway governs model and tool calls",
                "Inline Model Armor DLP masks sensitive PII",
                "SPIFFE mTLS identity enforces workload authentication",
                "Correlation headers and loop guards prevent recursion",
            ],
        ),
        (
            "slide_1790873605654546437_438",
            "v4_cuj6",
            "CUJ 6: Continuous Runtime Compliance",
            "CUJ 6:",
            "Eliminating zero-day war rooms with live SBOM-to-owner reconciliation in App Hub and SCC",
            set(),  # Delete legacy diagram SLIDES_API1603003118_0
            [
                "App Hub and Wiz map runtime topology",
                "100% owner attribution for container digests",
                "ADC security standards built into templates",
                "SCC Audit Manager automates compliance evidence",
            ],
        ),
    ]
    for sid, pfx, title, hl, sub, kept_ids, buls in cuj_configs:
        rebuild_cuj_slide_v4(
            ops,
            slide_obj=slide_by_id[sid],
            prefix=pfx,
            title=title,
            highlight_phrase=hl,
            subtitle=sub,
            bullets=buls,
            preserved_ids=kept_ids,
        )
    if "SLIDES_API558098596_0" in all_element_ids:
        # Intrinsic size of SLIDES_API558098596_0 is 34400 x 19200 EMU (2.7086614 x 1.511811 PT)
        ops.append({
            "op": "resize-element",
            "element": "SLIDES_API558098596_0",
            "x": 616.0,
            "y": 204.0,
            "width": round(752.0 / (34400.0 / 12700.0), 6),
            "height": round(420.0 / (19200.0 / 12700.0), 6),
        })

    # -------------------------------------------------------------------------
    # 6. Populate the 6 New Blank Cloudstyle Slides
    # -------------------------------------------------------------------------
    # Slide 26: Build Key Takeaways
    build_three_card_slide(
        ops,
        slide_id="v4_slide_build_takeaways",
        prefix="v4_build_sum",
        title="Build Key Takeaways: Sovereign Velocity & Provenance",
        highlight_phrase="Sovereign Velocity & Provenance",
        subtitle="Stage 1 – Build establishes zero-exfiltration workspaces, governed templates, and verifiable supply-chain provenance",
        cards=[
            (
                "Sovereign workspaces",
                "Cloud Workstations and Google Antigravity keep proprietary source code inside VPC Service Controls with CMEK encryption.",
            ),
            (
                "Shift-down templates",
                "Application Design Center (ADC) and Assured Open Source Software embed approved topologies and vetted packages into developer templates.",
            ),
            (
                "Cryptographic provenance",
                "2nd-Gen Developer Connect, Cloud Build, Wiz, and Syft generate SPDX 2.3 SBOMs and SLSA Level 3 attestations on every commit.",
            ),
        ],
    )

    # Slide 31: Cloud Deploy & Binary Authorization Product Blurb
    build_three_card_slide(
        ops,
        slide_id="v4_slide_cloud_deploy_binauthz",
        prefix="v4_cd_binauthz",
        title="Cloud Deploy & Binary Authorization",
        highlight_phrase="Binary Authorization",
        subtitle="Standardize progressive delivery pipelines, automated canary verification, and cryptographic admission controls",
        cards=[
            (
                "Decoupled delivery tracks",
                "Cloud Deploy orchestrates independent release tracks for web frontends, backend APIs, and Vertex AI agents with zero cross-tier blast radius.",
            ),
            (
                "Canary verification gates",
                "Skaffold verifyJob containers run Vertex AI Evaluation groundedness gates and synthetic probers inside isolated Agent Sandboxes.",
            ),
            (
                "Cryptographic admission",
                "Binary Authorization and SD Trust enforce Kritis attestations at runtime admission and block unsigned or unverified artifacts.",
            ),
        ],
    )

    # Slide 36: Secure Deploy Key Takeaways
    build_three_card_slide(
        ops,
        slide_id="v4_slide_deploy_takeaways",
        prefix="v4_deploy_sum",
        title="Secure Deploy Key Takeaways: Progressive Delivery & Trust",
        highlight_phrase="Progressive Delivery & Trust",
        subtitle="Stage 2 – Secure Deploy replaces manual CAB bottlenecks with automated canary verification and cryptographic admission",
        cards=[
            (
                "Isolated release velocity",
                "Decoupled Cloud Deploy pipelines and ephemeral Agent Sandboxes let UI, API, and agent tracks ship independently.",
            ),
            (
                "Continuous evaluation gates",
                "Skaffold verifyJob probers and Vertex AI Evaluation enforce >= 0.80 groundedness and tool-use accuracy before promotion.",
            ),
            (
                "Cryptographic admission",
                "Binary Authorization and SD Trust verify SLSA Level 3 attestations so only policy-compliant artifacts reach production.",
            ),
        ],
    )

    # Slide 47: Unified Agentic SDLC Synthesis
    build_three_card_slide(
        ops,
        slide_id="v4_slide_unified_synthesis",
        prefix="v4_synthesis",
        title="Unified Agentic SDLC Synthesis: Build, Secure Deploy & Operate",
        highlight_phrase="Build, Secure Deploy & Operate",
        subtitle="How Cloud Foundations, Wiz, and Vertex AI connect into a closed-loop enterprise governance architecture",
        cards=[
            (
                "Build: Shift-Left & Down",
                "Cloud Workstations, Antigravity IDE, Application Design Center, Assured OSS, and Wiz establish sovereign code and SPDX 2.3 SBOM provenance.",
            ),
            (
                "Secure Deploy: Trust",
                "Decoupled Cloud Deploy tracks, Agent Sandboxes, Vertex AI Evaluation, and Binary Authorization gate every release with cryptographic proof.",
            ),
            (
                "Operate: Control Plane",
                "App Hub, Agent Registry, SPIFFE Agent Identity, Agent Gateway, Model Armor, and Security Command Center govern live agents continuously.",
            ),
        ],
    )

    # Slide 52: Enterprise Agentic Governance Adoption Roadmap
    build_three_card_slide(
        ops,
        slide_id="v4_slide_roadmap",
        prefix="v4_roadmap",
        title="Enterprise Agentic Governance Adoption Roadmap",
        highlight_phrase="Adoption Roadmap",
        subtitle="Phased 30-60-90 day implementation guide across Foundation, Progressive Gating, and Autonomous Operations",
        cards=[
            (
                "Phase 1: Foundation",
                "Days 1 – 30: Provision private Cloud Workstations, publish Application Design Center templates, enable Developer Connect, and map App Hub.",
            ),
            (
                "Phase 2: Progressive Gates",
                "Days 31 – 60: Decouple Cloud Deploy release tracks, enforce Wiz and SPDX 2.3 SBOM attestations via Binary Authorization, and gate canaries.",
            ),
            (
                "Phase 3: Autonomous Ops",
                "Days 61 – 90+: Enforce SPIFFE Agent Identity, route traffic through Agent Gateway with inline Model Armor DLP, and automate SCC compliance.",
            ),
        ],
    )

    # Slide 53: Executive Q&A & Architectural Discussion
    build_three_card_slide(
        ops,
        slide_id="v4_slide_qa",
        prefix="v4_qa",
        title="Executive Q&A & Architectural Discussion",
        highlight_phrase="Architectural Discussion",
        subtitle="Key discussion topics for platform engineering, application security, and cloud operations leaders",
        cards=[
            (
                "Platform & Velocity",
                "How do we onboard engineering teams onto Cloud Workstations, Google Antigravity, and Application Design Center templates seamlessly?",
            ),
            (
                "Supply-Chain Security",
                "How do Wiz, Assured Open Source Software, SPDX 2.3 SBOMs, and Binary Authorization integrate with enterprise CAB workflows?",
            ),
            (
                "Runtime Control & FinOps",
                "How do Agent Registry, Agent Gateway, Model Armor, and OpenTelemetry tracing prevent data exfiltration and runaway token spend?",
            ),
        ],
    )

    # -------------------------------------------------------------------------
    # 7. Reorder all 55 slides into exact TARGET_SLIDE_ORDER (Slide 00..54)
    # -------------------------------------------------------------------------
    for sid in reversed(TARGET_SLIDE_ORDER):
        ops.append({
            "op": "reorder-slide",
            "slide": sid,
            "position": 0,
        })

    # -------------------------------------------------------------------------
    # 8. Populate Structured Speaker Notes across all 55 slides
    # -------------------------------------------------------------------------
    for idx, sid in enumerate(TARGET_SLIDE_ORDER):
        ops.append({
            "op": "set-notes",
            "slide": sid,
            "text": SLIDE_NOTES_V4[idx],
        })

    return ops


def preflight_verify(ops: list[dict]) -> None:
    """Runs strict preflight verification on all slide text operations and speaker notes."""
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
        r"Optional slide",
        r"\bNokia\b",
        r"\bCursor\b",
        r"\bconductor\b",
        r"\briccardo\b",
        r"\bnateavery",
        r"\brfi\b",
        r"\btelecom\b",
        r"\b3gpp\b",
        r"7652483831332601856",
        r"313868238532378624",
        r"1423301859237429248",
        r"13\.56",
        r"\bjetski\b",
        r"workstation-cmek",
        r"verify_gateway\.py",
        r"verify_agent_engine\.go",
        r"golden_eval_dataset\.json",
        r"x-governed-by",
        r"elysco",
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
    if len(TARGET_SLIDE_ORDER) != 55:
        raise ValueError(
            f"Expected 55 target slides, got {len(TARGET_SLIDE_ORDER)}"
        )
    if len(SLIDE_NOTES_V4) != 55:
        raise ValueError(
            f"Expected 55 slide notes, got {len(SLIDE_NOTES_V4)}"
        )
    for sid, img_path in CUJ_SLIDE_NEW_IMAGES:
        if not img_path.is_file():
            raise FileNotFoundError(f"Missing required v4 CUJ diagram file for {sid}: {img_path}")
    print("Preflight verification passed with 0 violations across all 55 slides.")


def export_all_thumbnails(pres_id: str, ordered_slides: list[dict]) -> None:
    """Exports /tmp/v4_narrative_slide_0..54.png concurrently."""
    import concurrent.futures

    def _export_one(args_tuple: tuple[int, str]) -> str:
        idx, sid = args_tuple
        out_png = f"/tmp/v4_narrative_slide_{idx}.png"
        run_cmd([
            GSLIDES_BIN,
            "readonly",
            "export-thumbnail",
            pres_id,
            out_png,
            "--slide",
            sid,
        ])
        return out_png

    tasks = [(idx, s_obj["objectId"]) for idx, s_obj in enumerate(ordered_slides)]
    print(f"Exporting {len(tasks)} slide thumbnails for {pres_id}...")
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        for out_png in pool.map(_export_one, tasks):
            pass
    print(f"Exported all {len(tasks)} thumbnails to /tmp/v4_narrative_slide_0..{len(tasks)-1}.png")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--pres-id",
        default=DEFAULT_V4_PRES_ID,
        help="Presentation ID to mutate (pass 'NEW' to clone 1pT3sCGxCZU_NZT9iwLxBEufdcPbDVu2j2ZYkOi30TtA)",
    )
    parser.add_argument(
        "--export-thumbnails",
        action="store_true",
        help="Export /tmp/v4_narrative_slide_0..54.png after building",
    )
    parser.add_argument(
        "--thumbnails-only",
        action="store_true",
        help="Only export /tmp/v4_narrative_slide_0..54.png without mutating",
    )
    args = parser.parse_args()

    pres_id = args.pres_id
    if pres_id in PROTECTED_PRES_IDS:
        raise RuntimeError(
            f"Refusing to mutate protected baseline presentation {pres_id}!"
        )

    if args.thumbnails_only:
        ast_now = json.loads(
            run_cmd([GSLIDES_BIN, "readonly", "info", pres_id, "--json"])
        )
        slides_now = ast_now.get("slides", [])
        if len(slides_now) != 55:
            raise RuntimeError(f"Expected 55 slides, found {len(slides_now)}")
        export_all_thumbnails(pres_id, slides_now)
        return

    if not pres_id or pres_id in ("NEW", "<V4_PRES_ID>"):
        print(f"Cloning {SOURCE_PRES_ID} -> '{DECK_TITLE_V4}'...")
        copy_out = run_cmd([
            GSLIDES_BIN,
            "mutate",
            "copy",
            SOURCE_PRES_ID,
            DECK_TITLE_V4,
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
        print(f"Cloned new v4 presentation: {pres_id}")
        print(f"URL: https://docs.google.com/presentation/d/{pres_id}/edit")

    if pres_id in PROTECTED_PRES_IDS:
        raise RuntimeError(
            f"Refusing to mutate protected baseline presentation {pres_id}!"
        )

    ast = json.loads(
        run_cmd([GSLIDES_BIN, "readonly", "info", pres_id, "--json"])
    )
    ast = ensure_new_v4_slides(pres_id, ast)
    ops = build_v4_batch_ops(ast)
    preflight_verify(ops)

    batch_path = Path("/tmp/v4_narrative_deck_batch.json")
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

    # Insert the 7 clean generalized 16:9 CUJ diagrams at (x=616, y=204, width=752, height=423)
    for sid, img_path in CUJ_SLIDE_NEW_IMAGES:
        print(f"Inserting generalized 16:9 diagram {img_path.name} onto slide {sid}...")
        run_cmd([
            GSLIDES_BIN,
            "mutate",
            "insert-image-from-file",
            pres_id,
            "--slide",
            sid,
            "--file",
            str(img_path),
            "--x",
            "616",
            "--y",
            "204",
            "--width",
            "752",
            "--height",
            "423",
        ])

    ast_after = json.loads(
        run_cmd([GSLIDES_BIN, "readonly", "info", pres_id, "--json"])
    )
    ordered_slides = ast_after.get("slides", [])
    if len(ordered_slides) != 55:
        raise RuntimeError(
            f"Expected 55 slides after batch, found {len(ordered_slides)}"
        )

    if args.export_thumbnails:
        export_all_thumbnails(pres_id, ordered_slides)

    print(f"\nSUCCESS! v4 Presentation ID: {pres_id}")
    print(f"Editable URL: https://docs.google.com/presentation/d/{pres_id}/edit")


if __name__ == "__main__":
    main()
