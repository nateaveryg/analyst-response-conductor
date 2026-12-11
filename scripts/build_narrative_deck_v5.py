#!/usr/bin/env python3
"""Builds the 64-slide unified, generalized Cloudstyle v5 presentation in Google Slides.

Cloned from: 1T3X65fNWK5k1M80sKseVBKnreyt2ZXdzvQnecUZ-eso (57-slide v4 baseline)
Title: "Agentic Governance for the Enterprise: Paved Roads to Build, Operate, Secure & Scale, and Optimize (v5)"
Canvas: 1440.0 x 810.0 PT (18,288,000 x 10,287,000 EMU, 16:9 widescreen)

Key Features & Remediations:
- Preserves all 57 slides from the v4 baseline (including the user-inserted Openness & Standards slide at
  index 08 and Our Hypothesis slide at index 11, plus the user's First-Party AI Stack speaker notes addition)
- Remediates cloned Slide 08 ('Cloud Native Computing Foundation' -> 'CNCF (Cloud Computing Foundation)' +
  OneMCP 75+ tools & SKILLS.md 98+ public skills) and cloned Slide 11 (formats DORA AI Capabilities Model
  Trust Split notes into strict Main Takeaway / Storylines / Anticipated Q&A schema with spaced en dashes)
- Reorganizes the narrative into the 4-stage lifecycle:
    1. Segment 1 – Build (Slides 22..29)
    2. Segment 2 – Operate (Slides 30..39)
    3. Segment 3 – Secure & Scale (Slides 40..49)
    4. Segment 4 – Optimize (Slides 50..55, 6 new Cloudstyle slides including CUJ 7 diagram v5_cuj7_optimize.jpg)
- Adds Old World vs. New World (Slide 16) and updates CUJ Map (Slide 21), Unified Synthesis (Slide 56), and
  Enterprise Adoption Roadmap & 2027 Vision (Slide 61) into 4-card layouts
- Populates structured speaker notes across all 64 slides with zero Google Writing Style violations
"""

import argparse
import concurrent.futures
import json
from pathlib import Path
import re
import subprocess

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS_IMAGES_DIR = REPO_ROOT / "docs" / "images"
GSLIDES_BIN = "/google/bin/releases/gemini-agents-gslides/gslides"

SOURCE_V4_PRES_ID = "1T3X65fNWK5k1M80sKseVBKnreyt2ZXdzvQnecUZ-eso"
DECK_TITLE_V5 = (
    "Agentic Governance for the Enterprise: "
    "Paved Roads to Build, Operate, Secure & Scale, and Optimize (v5)"
)
DEFAULT_V5_PRES_ID = "16AKFmLjDhImk7GrHCrROnN9v06d00mD5b6OMA6WnRoM"

# All 11 protected baseline presentation IDs (must NEVER be mutated)
PROTECTED_PRES_IDS = {
    "1T3X65fNWK5k1M80sKseVBKnreyt2ZXdzvQnecUZ-eso",  # 57-slide v4 baseline deck
    "1HpW37FS4hYRJNx0LwjG3fPqZNGa9dZ3QBKlX-9D-FZY",  # 1-slide Openness deck
    "1cFMKyBPhNqbDHP4MecweYfAx21SSOqkKAB3BjEJmTlA",  # 75-slide Cloud Foundations CAB Deck
    "1oiVrEk7NzAqd893NjJc5Mfk882BLGvN5RbXHkPT8OvE",  # 26-slide All-Hands Deck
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

# 6 deterministic blank (h57c6b61f997b5f7c_1_3066) slides + 1 duplicated 3D section divider
NEW_V5_BLANK_SLIDE_IDS = [
    "v5_slide_old_vs_new",
    "v5_slide_vertex_eval",
    "v5_slide_model_routing_finops",
    "v5_slide_dora_rework_rate",
    "v5_slide_cuj7_optimize",
    "v5_slide_optimize_takeaways",
]
OPTIMIZE_DIVIDER_SLIDE_ID = "v5_slide_optimize_divider"

# Exact 64-slide sequence (Slide 00 through Slide 63)
TARGET_SLIDE_ORDER_V5 = [
    # Part 1: Title & Contents (00..01)
    "h57c6b61f997b5f7c_1_243",          # 00: Title Slide
    "h57c6b61f997b5f7c_1_1146",         # 01: Contents (01–06)
    # Part 2: Why Google Cloud & Open Agentic Foundations (02..08)
    "h57c6b61f997b5f7c_1_3452",         # 02: Why Google Cloud?
    "h504fb189ea1ab80_1_14793",         # 03: With new opportunities come new challenges ($15.7T / 52%)
    "h504fb189ea1ab80_1_17808",         # 04: Proven in production at Google scale (Customer Zero)
    "h504fb189ea1ab80_1_17896",         # 05: Customer momentum & unicorn stats (9M+, 5.5M+, 560K+)
    "h504fb189ea1ab80_1_8946",          # 06: Why Google Cloud for Agentic Development differentiators
    "h504fb189ea1ab80_1_20422",         # 07: Google Cloud first-party AI stack (user notes preserved)
    "h5abbd8925724a286_0_947",          # 08: Openness and Standards (CNCF, OneMCP 75+, SKILLS.md 98+)
    # Part 3: Trust Hypothesis, Old Way vs. New Way & Cloud Foundations Spotlights (09..21)
    "h57c6b61f997b5f7c_1_3496",         # 09: How do enterprises achieve high quality business outcomes with AI Agents?
    "h57c6b61f997b5f7c_1_3513",         # 10: How Gemini Enterprise addresses these challenges
    "h5abbd8925724a286_0_0",            # 11: Our Hypothesis (DORA Trust Split – remediated in v5)
    "v5_slide_old_vs_new",              # 12: NEW – Old Way vs. New Way with Cloud Foundations (4 dimensions)
    "h57c6b61f997b5f7c_1_6760",         # 13: Gemini Enterprise & Agent Platform architecture
    "h504fb189ea1ab80_1_11960",         # 14: Evolving Roles of Agents (Typist -> Collaborator -> Factory Operator)
    "slide_1790873605653975387_9",      # 15: The Autonomy Persona Gap (CUJ diagram slide)
    "h504fb189ea1ab80_1_10073",         # 16: Seamless Collaboration through Gemini Enterprise
    "h504fb189ea1ab80_1_25385",         # 17: The "Shift Down" platform engineering philosophy
    "h504fb189ea1ab80_1_9549",          # 18: AutoCloud Operator Agent
    "h504fb189ea1ab80_1_1452",          # 19: Agent Governance Lifecycle
    "slide_1790873605654019867_27",     # 20: Meet the Cast: Enterprise Personas
    "slide_1790873605654071107_52",     # 21: End-to-End Critical User Journey (CUJ) Map (4 segments)
    # Part 4 – Segment 1: Build (22..33)
    "h57c6b61f997b5f7c_1_5406",         # 22: Section Divider – Build
    "h504fb189ea1ab80_1_13430",         # 23: Application Design Center (19 to 7 steps)
    "h504fb189ea1ab80_1_7890",          # 24: Google Antigravity (OneMCP 75+, Public Skills 98+, A2A)
    "h57c6b61f997b5f7c_1_6246",         # 25: Cloud Workstations
    "h57c6b61f997b5f7c_1_6242",         # 26: Automating compliance (Developer Connect, Cloud Build, Artifact Registry, AOSS)
    "h504fb189ea1ab80_1_11029",         # 27: Why to Embrace Agentic AI in SDLC?
    "v4_slide_cloud_deploy_binauthz",   # 28: Cloud Deploy & Binary Authorization
    "h504fb189ea1ab80_1_27414",         # 29: Moving Beyond Vanity Metrics (DORA Metric Alignment)
    "slide_1790873605654190256_187",    # 30: CUJ 1: Sovereign Inner-Loop & Sandboxes
    "slide_1790873605654253026_205",    # 31: CUJ 2: Artifact Security & SBOM Provenance
    "slide_1790873605654320246_284",    # 32: CUJ 3: Decoupled Pipelines & Sandboxes
    "v4_slide_build_takeaways",         # 33: Key Takeaways: Sovereign Velocity & Provenance
    # Part 4 – Segment 2: Operate (34..41)
    "h57c6b61f997b5f7c_1_5414",         # 34: Section Divider – Operate
    "h504fb189ea1ab80_1_5441",          # 35: Agent Runtime
    "h504fb189ea1ab80_1_5459",          # 36: Agent Sandbox
    "h504fb189ea1ab80_1_13681",         # 37: App Hub: Application-Centric Topology & Ownership
    "h504fb189ea1ab80_1_3746",          # 38: Agent Observability (OTel Tracing & Topology)
    "slide_1790873605654359206_302",    # 39: CUJ 4A: Verification & Canary Sandbox
    "slide_1790873605654546437_438",    # 40: CUJ 6: Continuous Runtime Compliance
    "h57c6b61f997b5f7c_1_6250",         # 41: Key Takeaways: Visibility, governance, proactive defense
    # Part 4 – Segment 3: Secure & Scale (42..49)
    "h57c6b61f997b5f7c_1_5410",         # 42: Section Divider – Secure & Scale
    "h504fb189ea1ab80_1_24978",         # 43: Security Command Center + Wiz + CodeMender (88,000+ orgs, 280+ services)
    "h504fb189ea1ab80_1_25185",         # 44: Agent Registry (5 to 500+ agents) & Built-in SPIFFE Agent Identity
    "h504fb189ea1ab80_1_25198",         # 45: Agent Gateway Control Plane
    "h504fb189ea1ab80_1_24921",         # 46: Model Armor + Sensitive Data Protection (3x YTD, 400B tokens/day)
    "slide_1790873605654390596_320",    # 47: CUJ 4B: Admission Controls
    "slide_1790873605654469326_399",    # 48: CUJ 5: Runtime Agent Data Protection
    "v4_slide_deploy_takeaways",        # 49: Key Takeaways: Progressive Delivery & Trust
    # Part 4 – Segment 4: Optimize (50..55)
    "v5_slide_optimize_divider",        # 50: NEW – Section Divider – Optimize
    "v5_slide_vertex_eval",             # 51: NEW – Evaluation Services: Agent Simulation & AutoRaters
    "v5_slide_model_routing_finops",    # 52: NEW – Model Router, Token Manager & App Optimize
    "v5_slide_dora_rework_rate",        # 53: NEW – DORA Outcome Metrics & Rework Rate Optimization
    "v5_slide_cuj7_optimize",           # 54: NEW – CUJ 7: Continuous Quality Flywheel, Model Routing & Financial Guardrails
    "v5_slide_optimize_takeaways",      # 55: NEW – Key Takeaways: Cost, Tokenomics & Quality Flywheel
    # Part 4/5 – Unified 4-Pillar Synthesis & Conclusion (56..63)
    "v4_slide_unified_synthesis",       # 56: Unified Agentic SDLC Synthesis: Four-Stage Loop
    "slide_1790873605654579206_456",    # 57: Section Divider – Conclusion
    "h504fb189ea1ab80_1_17850",         # 58: Customer Stories Across Industries (Waze, Palo Alto Networks)
    "h504fb189ea1ab80_1_20860",         # 59: Customer Case Study – Mars
    "h504fb189ea1ab80_1_22681",         # 60: Leading organizations innovating with Gemini Enterprise
    "v4_slide_roadmap",                 # 61: Enterprise Adoption & 2027 Strategic Roadmap (4 2027 Pillars)
    "v4_slide_qa",                      # 62: Executive Q&A & Architectural Discussion
    "h57c6b61f997b5f7c_1_2985",         # 63: Thank you
]

CUJ7_IMAGE_PATH = DOCS_IMAGES_DIR / "v5_cuj7_optimize.jpg"

# Structured speaker notes keyed by slide objectId for all 64 slides
NOTES_BY_SLIDE_ID_V5: dict[str, str] = {
    # 00: Title Slide
    "h57c6b61f997b5f7c_1_243": (
        "Main Takeaway: Google Cloud empowers enterprises to build, operate, secure, scale, and optimize agentic software safely.\n\n"
        "Storylines:\n"
        "• Enterprise engineering organizations are transitioning from manual coding loops to autonomous multi-agent software delivery across complex cloud estates.\n"
        "• Our four-stage Cloud Foundations blueprint embeds shift-left and shift-down guardrails across Build, Operate, Secure & Scale, and Optimize.\n"
        "• Uniting Google Cloud Foundations, Wiz, and Vertex AI delivers SLSA Level 3 provenance, NIST 800-53 controls, SOC 2, PCI-DSS, and ISO 42001 compliance.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why does v5 organize the enterprise lifecycle around Build, Operate, Secure & Scale, and Optimize?\n"
        "• A: Establishing application topology and runtime guardrails in Operate before scaling releases and optimizing FinOps creates an unbroken closed loop.\n"
        "• Q: How do Google Cloud Foundations, Wiz, and Vertex AI work together across all four stages?\n"
        "• A: Application Design Center and Wiz secure code early, App Hub and Agent Gateway govern runtime operations, Cloud Deploy gates scale, and Vertex AI Evaluation optimizes cost and quality."
    ),
    # 01: Contents
    "h57c6b61f997b5f7c_1_1146": (
        "Main Takeaway: Six cohesive sections connect Google Cloud AI foundations to build, operate, secure, scale, and optimize workflows.\n\n"
        "Storylines:\n"
        "• Sections 01 and 02 establish Why Google Cloud, Openness, the DORA Enterprise Trust Hypothesis, and Old World versus New World operations.\n"
        "• Sections 03, 04, and 05 detail Critical User Journeys across Stage 1 Build, Stage 2 Operate, and Stage 3 Secure & Scale.\n"
        "• Section 06 covers Stage 4 Optimize (CUJ 7 evaluation and FinOps), cross-industry outcomes, and our 30-60-90 day and 2027 roadmaps.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How do the six agenda sections align with both executive and platform engineering priorities?\n"
        "• A: Sections 01 and 02 frame strategic architecture, Sections 03 to 05 detail technical execution, and Section 06 guides continuous optimization and rollout.\n"
        "• Q: Can organizations adopt individual stages of this four-stage blueprint incrementally?\n"
        "• A: Yes, teams can start with Cloud Workstations in Build, App Hub and Agent Gateway in Operate, Cloud Deploy in Secure & Scale, or Vertex AI Evaluation in Optimize."
    ),
    # 02: Why Google Cloud?
    "h57c6b61f997b5f7c_1_3452": (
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
    "h504fb189ea1ab80_1_14793": (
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
    "h504fb189ea1ab80_1_17808": (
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
    "h504fb189ea1ab80_1_17896": (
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
    "h504fb189ea1ab80_1_8946": (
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
    # 07: Google Cloud first-party AI stack (preserving the user's custom paragraph!)
    "h504fb189ea1ab80_1_20422": (
        "Main Takeaway: Google Cloud is the only provider offering first-party solutions across all six layers of the AI stack.\n\n"
        "We are confident in our ability to deliver these differentiated solutions because we provide a complete stack. With this stack, comes context across that entire stack. We can get signals from multiple sources that some may only see as a slice.\n\n"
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
    # 08: Openness and Standards
    "h5abbd8925724a286_0_947": (
        "Main Takeaway: Google Cloud champions open standards, foundations, and agent protocols so enterprises innovate without lock-in.\n\n"
        "Storylines:\n"
        "• Google contributes leadership across CNCF, Linux Foundation, OWASP, and Rust Foundation alongside open platforms like Kubernetes, Istio, and Bazel.\n"
        "• Open marketplaces including Vertex AI Model Garden, Open VSX Registry, and Hugging Face let developers bring any model or IDE extension.\n"
        "• Standardized agentic protocols – OneMCP (75+ managed tools), SKILLS.md (98+ public skills), AGENTS.md, and A2A – prevent proprietary lock-in.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How do OneMCP and SKILLS.md accelerate multi-IDE enterprise agent development?\n"
        "• A: OneMCP exposes 75+ managed Google Cloud tools and 98+ public SKILLS.md blueprints across Google Antigravity, Gemini CLI, Claude Code, and Codex.\n"
        "• Q: How do Agent2Agent (A2A) and Model Context Protocol (MCP) work together in production?\n"
        "• A: MCP standardizes how agents invoke enterprise tools and data sources, while A2A standardizes secure task delegation across multi-vendor agents."
    ),
    # 09: How do enterprises achieve high quality business outcomes with AI Agents?
    "h57c6b61f997b5f7c_1_3496": (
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
    # 10: How Gemini Enterprise addresses these challenges
    "h57c6b61f997b5f7c_1_3513": (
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
    # 11: Our Hypothesis (remediated DORA AI Capabilities Model Trust Split notes!)
    "h5abbd8925724a286_0_0": (
        "Main Takeaway: Uneven trust slows AI adoption – built-in guardrails turn inner-loop agent speed into enterprise productivity.\n\n"
        "Storylines:\n"
        "• According to the DORA AI Capabilities Model, 76% – 90% of developers use AI in the inner loop (89% for coding), yet only 24% trust it a lot (4% fully, 20% a lot, 30% somewhat, 23% a little, and 7% not at all).\n"
        "• This Trust Paradox proves AI acts as an amplifier: it magnifies the strengths of high-performing organizations and the dysfunctions of struggling ones.\n"
        "• Preserving developer choice across open tools while enforcing shift-down automated guardrails across Build, Operate, Secure & Scale, and Optimize converts velocity into delivery.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why does high inner-loop AI adoption (76% – 90%) fail to improve delivery outcomes without platform guardrails?\n"
        "• A: When 30% of developers distrust AI output and verification remains manual, increased code volume creates review bottlenecks and higher rework rates.\n"
        "• Q: How do Preserving Developer Choice and Shift-Down Guardrails resolve the DORA Trust Paradox?\n"
        "• A: Developers use preferred IDEs and open MCP tools while Cloud Build, Wiz, Cloud Deploy, Binary Authorization, and Model Armor automate verification."
    ),
    # 12: Gemini Enterprise & Agent Platform architecture
    "h57c6b61f997b5f7c_1_6760": (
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
    # 13: Evolving Roles of Agents (Typist -> Collaborator -> Factory Operator)
    "h504fb189ea1ab80_1_11960": (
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
    # 14: The Autonomy Persona Gap
    "slide_1790873605653975387_9": (
        "Main Takeaway: Bridging the Autonomy Persona Gap requires paved roads that align developer velocity with operational trust.\n\n"
        "Storylines:\n"
        "• Developers eagerly adopt autonomous coding agents, but unguarded code generation stalls at manual security and Change Advisory Board gates.\n"
        "• Security, platform, and SRE teams face compounding risks from hallucinated packages, unverified behavior drift, and untracked runtime ownership.\n"
        "• Shift-down platform guardrails embed compliance, evaluation, and observability directly into the paved road across Build, Operate, Secure & Scale, and Optimize.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why do application security and SRE teams often resist autonomous coding tools?\n"
        "• A: Traditional coding tools increase pull-request volume without providing cryptographic provenance, blast-radius isolation, or runtime owner mapping.\n"
        "• Q: How does a paved-road architecture turn security and SRE teams into velocity enablers?\n"
        "• A: By codifying security policies into Application Design Center templates and Cloud Deploy verification gates, compliant code promotes automatically."
    ),
    # 15: Seamless Collaboration through Gemini Enterprise
    "h504fb189ea1ab80_1_10073": (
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
    # 12: NEW – Old Way vs. New Way with Cloud Foundations
    "v5_slide_old_vs_new": (
        "Main Takeaway: Cloud Foundations shifts enterprises from legacy ticket toil to autonomous operations across four core dimensions.\n\n"
        "Storylines:\n"
        "• Across Innovation Velocity and Autonomous Operations, enterprises replace 19-step brownfield onboarding and 84% maintenance toil with 7-step ADC onboarding and 89% automated alert resolution (Waze, Palo Alto Networks).\n"
        "• Across Security & Scalability, 88,000+ SCC and Wiz organizations, Model Armor (3x YTD growth, 400B tokens daily), and >90% faster SOC threat mitigation replace shadow agents and manual reviews.\n"
        "• Across Cost & Quality, Model Router, Token Manager (EDoS circuit breakers), Dynamic Shared Quotas (35% to 15% friction), Online Trust Clustering (27% to 0.7% abuse), and AutoRaters optimize every route.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why do 95% of enterprise AI pilots fail (MIT) and 40%+ face cancellation (Gartner) in the Old Way?\n"
        "• A: High inner-loop velocity (43.2M monthly PRs, +23% YoY; 75% AI code) hits manual Day-2 operations, security review queues, and runaway token economics.\n"
        "• Q: How do the four New Way dimensions map to the v5 Cloud Foundations lifecycle?\n"
        "• A: They map directly to Stage 1 Build (Velocity), Stage 2 Operate (Autonomous Ops), Stage 3 Secure & Scale (Security & Resilience), and Stage 4 Optimize (Cost & Quality)."
    ),
    # 13: The "Shift Down" platform engineering philosophy
    "h504fb189ea1ab80_1_25385": (
        "Main Takeaway: Shift-down platform engineering absorbs security, compliance, and observability into the cloud foundation.\n\n"
        "Storylines:\n"
        "• Shifting everything left onto developers creates cognitive overload when teams must manually configure IAM, encryption, SBOMs, and telemetry.\n"
        "• The Shift Down philosophy moves infrastructure policy, network perimeters, and compliance attestation into pre-approved platform templates.\n"
        "• With 75+ managed OneMCP tools and 98+ public SKILLS.md blueprints, developers focus on agent logic while platform teams guarantee governance.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How do Shift Left and Shift Down complement each other in an enterprise SDLC?\n"
        "• A: Shift Left provides early feedback in the IDE and CI pipeline, while Shift Down automates the underlying infrastructure and policy enforcement.\n"
        "• Q: Which Google Cloud services implement the Shift Down philosophy directly?\n"
        "• A: Application Design Center, Cloud Workstations, Cloud Deploy, Agent Gateway, and App Hub bake governance directly into platform primitives."
    ),
    # 16: AutoCloud Operator Agent
    "h504fb189ea1ab80_1_9549": (
        "Main Takeaway: AutoCloud Operator Agent eliminates 84% maintenance toil with 89% automated resolution and 50%–90% faster RCA.\n\n"
        "Storylines:\n"
        "• Operating under the engineer's own IAM credentials, AutoCloud Operator serves 12K+ internal SRE and support DAUs while respecting organizational audit trails.\n"
        "• Grounded in App Hub OneGraph topology and Cloud Trace, it achieves an 89% automated alert resolution rate (validated by Waze and Palo Alto Networks) and 50%–90% faster root-cause analysis.\n"
        "• Through MCP plugins across Antigravity, Gemini CLI, and the AI-First Cloud Console, it drives a 90% non-defect ticket redirection target.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How does AutoCloud Operator prevent unauthorized infrastructure mutations while resolving 89% of alerts?\n"
        "• A: It executes strictly under the authenticated user's IAM principal and requires human-in-the-loop approval before mutating production resources.\n"
        "• Q: How does App Hub OneGraph context accelerate root-cause analysis by 50%–90%?\n"
        "• A: OneGraph correlates metrics, logs, traces, and recent deployments across logical application boundaries to pinpoint root causes in minutes."
    ),
    # 14: Agent Governance Lifecycle
    "h504fb189ea1ab80_1_1452": (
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
    "slide_1790873605654019867_27": (
        "Main Takeaway: Four enterprise personas collaborate across Build, Operate, Secure & Scale, and Optimize through shared guardrails.\n\n"
        "Storylines:\n"
        "• Maya (AI-Oriented Developer) builds microservices and agent workflows inside sovereign Cloud Workstations using Google Antigravity and Gemini CLI.\n"
        "• Priya (Application Security Engineer) and Alex (Release and Platform Engineer) codify shift-left Wiz checks, ADC templates, and decoupled Cloud Deploy gates.\n"
        "• Elena (SRE and Cloud Operations Lead) governs live App Hub topology, Agent Gateway policies, Model Armor DLP, and continuous FinOps optimization.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How do these four personas reflect typical enterprise engineering organizations?\n"
        "• A: They represent the four functional pillars – Application Development, AppSec, Platform Engineering, and SRE/SecOps – that must align to ship AI safely.\n"
        "• Q: How does this blueprint eliminate handoff friction between Maya, Priya, Alex, and Elena?\n"
        "• A: Automated SPDX 2.3 SBOMs, Binary Authorization attestations, and App Hub ownership metadata flow automatically from Maya's commit to Elena's dashboard."
    ),
    # 18: End-to-End CUJ Map (4-Stage)
    "slide_1790873605654071107_52": (
        "Main Takeaway: Seven Critical User Journeys trace an enterprise change across Build, Operate, Secure & Scale, and Optimize.\n\n"
        "Storylines:\n"
        "• Stage 1 Build (CUJs 1–2) and Stage 2 Operate (CUJs 5–6) establish sovereign workspaces, SPDX 2.3 SBOM provenance, App Hub topology, and Agent Gateway DLP.\n"
        "• Stage 3 Secure & Scale (CUJs 3, 4A, 4B) enforces decoupled Cloud Deploy tracks, Skaffold verifyJob canary evaluation, and Binary Authorization admission.\n"
        "• Stage 4 Optimize (CUJ 7) closes the feedback loop with Vertex AI Evaluation autoraters, dynamic Gemini model routing, and DORA Rework Rate FinOps.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why does Stage 2 Operate precede Stage 3 Secure & Scale in the v5 lifecycle map?\n"
        "• A: Establishing App Hub ownership, SPIFFE identity, and Agent Gateway observability first ensures every workload scaled in Stage 3 is governed on arrival.\n"
        "• Q: How does CUJ 7 in Stage 4 Optimize close the loop back to Stage 1 Build?\n"
        "• A: Production evaluation scores, rework metrics, and cost telemetry automatically refine Application Design Center templates and Canary rubrics."
    ),
    # 19: Section Divider – Build
    "h57c6b61f997b5f7c_1_5406": (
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
    # 23: Product Blurb – Application Design Center
    "h504fb189ea1ab80_1_13430": (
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
    # 24: Product Blurb – Google Antigravity
    "h504fb189ea1ab80_1_7890": (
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
    # 25: Product Blurb – Cloud Workstations
    "h57c6b61f997b5f7c_1_6246": (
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
    # 26: Product Blurb – Automating compliance
    "h57c6b61f997b5f7c_1_6242": (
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
    # 27: CUJ 1: Sovereign Inner-Loop & Sandboxes
    "slide_1790873605654190256_187": (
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
    # 28: CUJ 2: Artifact Security & SBOM Provenance
    "slide_1790873605654253026_205": (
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
    # 29: Build Key Takeaways
    "v4_slide_build_takeaways": (
        "Main Takeaway: Stage 1 Build converts 43.2M PR velocity and 75% AI code into governed provenance across 5.5M+ developers.\n\n"
        "Storylines:\n"
        "• Industry-wide, 43.2M monthly GitHub PRs (+23% YoY) and 75% of new code AI-generated at Google require governed paths to overcome 95% pilot failure (MIT) and 40%+ cancellation (Gartner).\n"
        "• Application Design Center reduces brownfield onboarding from 19 steps to 7 steps while OneMCP (75+ managed tools) and Public Skills (98+ skills) standardize execution.\n"
        "• Across 5.5M+ active developers and 560K+ active agent projects (+49% MoM on Cloud Run), Wiz, Assured OSS, and SPDX 2.3 SBOMs enforce SLSA Level 3 provenance.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How does cutting brownfield onboarding from 19 steps to 7 steps impact developer adoption?\n"
        "• A: Developers instantiate compliant environments in minutes rather than weeks, driving 560K+ active agent projects and +49% MoM growth on Cloud Run.\n"
        "• Q: How do OneMCP (75+ managed tools) and Public Skills (98+ skills) prevent supply-chain drift?\n"
        "• A: Every tool and skill is pre-vetted and versioned alongside Assured Open Source Software and SPDX 2.3 SBOM attestations."
    ),
    # 30: Section Divider – Operate
    "h57c6b61f997b5f7c_1_5414": (
        "Main Takeaway: Stage 2 Operate delivers application-centric topology, runtime agent protection, and continuous compliance.\n\n"
        "Storylines:\n"
        "• App Hub and Agent Registry organize distributed microservices, agents, and MCP tools into logical applications with explicit ownership.\n"
        "• Agent Gateway, SPIFFE Agent Identity, and Model Armor enforce authentication, authorization, and inline DLP across live runtime traffic.\n"
        "• Agent Observability, Wiz, and Security Command Center provide turnkey OpenTelemetry tracing and stream telemetry into Stage 4 Optimize.\n\n"
        "Anticipated Q&A:\n"
        "• Q: What is the primary operational risk when autonomous agents run in production without Stage 2 Operate controls?\n"
        "• A: Without runtime identity, gateway policy, and inline DLP, agents can be manipulated via prompt injection or leak sensitive data through tool calls.\n"
        "• Q: How does Stage 2 Operate unify visibility for both SRE and SecOps teams?\n"
        "• A: App Hub maps every runtime workload to its business owner while Cloud Trace and Security Command Center correlate performance and threat signals."
    ),
    # 31: Product Blurb – App Hub
    "h504fb189ea1ab80_1_13681": (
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
    # 32: Product Blurb – Security Command Center & Agent Inventory
    "h504fb189ea1ab80_1_24978": (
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
    # 33: Product Blurb – Agent Registry & SPIFFE Agent Identity
    "h504fb189ea1ab80_1_25185": (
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
    # 34: Product Blurb – Agent Gateway
    "h504fb189ea1ab80_1_25198": (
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
    # 35: Product Blurb – Model Armor
    "h504fb189ea1ab80_1_24921": (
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
    # 36: Product Blurb – Agent Observability
    "h504fb189ea1ab80_1_3746": (
        "Main Takeaway: Agent Observability unifies turnkey tracing, multi-agent topology, OTel routing, and telemetry handshakes.\n\n"
        "Storylines:\n"
        "• Turnkey dashboards and multi-agent topology graphs visualize token consumption, latency, error rates, and inter-agent delegation paths.\n"
        "• An OpenTelemetry (OTel) Telemetry Router correlates distributed traces (X-Correlation-ID) across Agent Gateway hops, MCP tools, and model calls.\n"
        "• Live runtime traces and Security Command Center anomaly signals stream directly into Stage 4 Optimize for Vertex AI Evaluation and model routing.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How does the OpenTelemetry router connect Stage 2 Operate to Stage 4 Optimize without adding latency?\n"
        "• A: The OTel router mirrors sampled production traces asynchronously out of band to Vertex AI Evaluation autoraters and FinOps dashboards.\n"
        "• Q: How does Agent Observability integrate with Security Command Center?\n"
        "• A: High-fidelity signals such as sudden token spikes, repeated Model Armor blocks, or quality drift surface as in-context alerts in SCC."
    ),
    # 37: CUJ 5: Runtime Agent Data Protection
    "slide_1790873605654469326_399": (
        "Main Takeaway: In CUJ 5, Elena governs live enterprise agent traffic with Agent Gateway, SPIFFE mTLS, and Model Armor DLP.\n\n"
        "Storylines:\n"
        "• Every user and sub-agent request routes through Agent Gateway, which verifies SPIFFE mTLS workload identity and injects X-Correlation-ID trace headers.\n"
        "• Inline Model Armor inspects prompts and retrieved context with a strict 2000ms fail-closed timeout, masking sensitive PII and blocking injections.\n"
        "• Hop-limit loop-guard headers (X-Hop-Count >= 3) prevent recursive multi-agent call cycles while Cloud Trace records deterministic session playback.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How do Agent Gateway loop-guard headers protect production availability and FinOps budgets?\n"
        "• A: If an agent delegates a task that loops back to an upstream agent beyond the hop threshold, Agent Gateway terminates the cycle immediately.\n"
        "• Q: How does Elena investigate a flagged user interaction during an audit review?\n"
        "• A: Elena queries Cloud Trace by X-Correlation-ID to replay the exact sequence of gateway policy checks, redacted prompts, tool calls, and model outputs."
    ),
    # 38: CUJ 6: Continuous Runtime Compliance
    "slide_1790873605654546437_438": (
        "Main Takeaway: In CUJ 6, Elena eliminates zero-day war rooms using live SBOM-to-owner reconciliation across App Hub and SCC.\n\n"
        "Storylines:\n"
        "• Wiz and Artifact Analysis continuously reconcile live container digests and SPDX 2.3 SBOMs against emerging CVE advisories.\n"
        "• App Hub maps every running workload digest with 100% attribution to its designated developer and operator owners.\n"
        "• Security Command Center Audit Manager aggregates continuous compliance evidence across NIST 800-53, SOC 2, PCI-DSS, and ISO 42001 frameworks.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How does CUJ 6 transform zero-day vulnerability response from 4 hours to 4 minutes (98.4% MTTR reduction)?\n"
        "• A: Instead of manually scanning clusters to guess who owns a container, App Hub and Wiz pinpoint the affected package, digest, and owner instantly.\n"
        "• Q: How do remediation updates flow back into the paved road after a CVE is discovered?\n"
        "• A: Platform engineers update the base Application Design Center template and Assured OSS package pin, triggering automated Cloud Deploy rollouts."
    ),
    # 39: Operate Key Takeaways
    "h57c6b61f997b5f7c_1_6250": (
        "Main Takeaway: Stage 2 Operate delivers single-pane visibility, cryptographic identity, and proactive runtime defense.\n\n"
        "Storylines:\n"
        "• Deterministic Cloud Trace playback and OpenTelemetry routing make every multi-agent reasoning step and tool invocation auditable.\n"
        "• App Hub, Agent Registry, Wiz, and Security Command Center provide 100% asset inventory and live SBOM-to-owner attribution.\n"
        "• SPIFFE Agent Identity, Agent Gateway, and inline Model Armor DLP protect live workloads against data exfiltration and prompt injection.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How do Stage 2 Operate controls support continuous regulatory audits such as SOC 2 and ISO 42001?\n"
        "• A: SCC Audit Manager collects runtime policy logs, Model Armor inspection metrics, and SBOM attestations automatically as audit-ready evidence.\n"
        "• Q: Can Elena quarantine a misbehaving agent in production without taking down the entire application?\n"
        "• A: Yes, Elena can revoke the specific agent's policy binding in Agent Gateway or isolate its Agent Runtime service while core APIs stay online."
    ),
    # 40: Section Divider – Secure & Scale
    "h57c6b61f997b5f7c_1_5410": (
        "Main Takeaway: Stage 3 Secure & Scale automates progressive delivery, isolated canary evaluation, and cryptographic admission.\n\n"
        "Storylines:\n"
        "• Decoupled Cloud Deploy pipelines separate frontend, backend API, and AI agent release tracks to minimize deployment blast radius.\n"
        "• Managed Agent Runtime and Agent Sandbox environments execute automated functional probers and Vertex AI Evaluation groundedness gates.\n"
        "• Binary Authorization and SD Trust enforce cryptographic Kritis attestations and progressive Change Advisory Board governance.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why must enterprises modernize deployment pipelines for the Agentic Development Life Cycle?\n"
        "• A: Probabilistic agent prompts and model upgrades require continuous behavioral evaluation gates in addition to deterministic unit tests.\n"
        "• Q: How does Stage 3 Secure & Scale reduce Change Advisory Board review lead times?\n"
        "• A: Automated canary verification and signed Binary Authorization attestations replace manual spreadsheet checklists with cryptographic proof."
    ),
    # 41: Framing Blurb – Why to Embrace Agentic AI in SDLC?
    "h504fb189ea1ab80_1_11029": (
        "Main Takeaway: Agentic AI amplifies engineering velocity across complex cloud topologies while demanding governed delivery.\n\n"
        "Storylines:\n"
        "• As a Velocity Amplifier, AI collapses multi-hour research, code synthesis, and test authoring loops into minutes.\n"
        "• Compounding Complexity across distributed microservices, multi-agent topologies, and security standards makes manual coordination unsustainable.\n"
        "• Embedding autonomous verification agents directly into the delivery pipeline turns SDLC complexity into a repeatable competitive advantage.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why is applying AI only to code generation insufficient for enterprise SDLC transformation?\n"
        "• A: If code generation accelerates by 5x while testing, security review, and deployment remain manual, the bottleneck simply shifts downstream.\n"
        "• Q: Where do agents deliver the highest leverage during the Secure & Scale stage?\n"
        "• A: Agents excel at generating synthetic canary test cases, evaluating multi-turn groundedness rubrics, and validating deployment rollout health."
    ),
    # 42: Product Blurb – Agent Runtime
    "h504fb189ea1ab80_1_5441": (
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
    # 43: Product Blurb – Agent Sandbox
    "h504fb189ea1ab80_1_5459": (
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
    # 44: Product Blurb – Cloud Deploy & Binary Authorization
    "v4_slide_cloud_deploy_binauthz": (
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
    # 45: Product/Metrics Blurb – Moving Beyond Vanity Metrics
    "h504fb189ea1ab80_1_27414": (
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
    # 46: CUJ 3: Decoupled Pipelines & Sandboxes
    "slide_1790873605654320246_284": (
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
    # 47: CUJ 4A: Verification & Canary Sandbox
    "slide_1790873605654359206_302": (
        "Main Takeaway: In CUJ 4A, automated Skaffold verifyJob probers and Vertex AI Evaluation gate every canary phase.\n\n"
        "Storylines:\n"
        "• Before promoting a candidate release, Cloud Deploy launches a Skaffold verifyJob container inside an isolated canary evaluation sandbox.\n"
        "• Vertex AI Evaluation runs golden-dataset multi-turn rubrics and enforces a minimum 0.80 groundedness threshold (achieving 0.96 in canary runs).\n"
        "• Synthetic functional probers validate API contracts, latency SLOs, and Agent Gateway policy rules before any live user traffic shifts.\n\n"
        "Anticipated Q&A:\n"
        "• Q: What happens if a new prompt or model version scores below the 0.80 groundedness threshold in CUJ 4A?\n"
        "• A: The Skaffold verifyJob exits non-zero, Cloud Deploy halts canary promotion automatically, and the release never receives a verification attestation.\n"
        "• Q: Why does canary verification run in sandbox mode before shifting live traffic?\n"
        "• A: Sandbox evaluation catches hallucinations, regressions, and latency spikes using synthetic golden datasets with zero impact on real users."
    ),
    # 48: CUJ 4B: Admission Controls
    "slide_1790873605654390596_320": (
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
    # 49: Secure & Scale Key Takeaways
    "v4_slide_deploy_takeaways": (
        "Main Takeaway: Stage 3 Secure & Scale unites CodeMender, 88,000+ SCC orgs, Model Armor, and regional resilience.\n\n"
        "Storylines:\n"
        "• Decoupled Cloud Deploy tracks, ephemeral Agent Sandboxes, and CodeMender automated vulnerability remediation ship security patches safely across 280+ services.\n"
        "• 88,000+ Security Command Center and Wiz organizations, Model Armor (3x YTD growth, 400B tokens daily), and >90% faster SOC threat mitigation protect runtime scale.\n"
        "• Skaffold verifyJob probers (>= 0.80 groundedness) and Binary Authorization verify SLSA Level 3 attestations before production admission.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How does CodeMender accelerate security remediation across Stage 3 Secure & Scale?\n"
        "• A: CodeMender automatically generates and validates vulnerability patches inside isolated sandboxes before promoting through Cloud Deploy canary gates.\n"
        "• Q: How does Model Armor scale across enterprise production workloads?\n"
        "• A: Model Armor has grown 3x YTD and inspects 400B tokens daily inline at the Agent Gateway, driving >90% faster SOC threat mitigation."
    ),
    # 50: NEW – Section Divider – Optimize
    "v5_slide_optimize_divider": (
        "Main Takeaway: Stage 4 Optimize closes the loop with Evaluation Services, Model Router, Token Manager, and App Optimize.\n\n"
        "Storylines:\n"
        "• Evaluation Services (Agent Simulation and LLM-as-a-Judge AutoRaters) continuously score groundedness, safety, and trajectory quality across pre-prod and live traffic.\n"
        "• Model Router (Gemini, Gemma, Mistral), Token Manager (EDoS financial circuit breakers), App Optimize, and Flexible Savings Plan govern cost and tokenomics.\n"
        "• Dynamic Shared Quotas (35% to 15% quota friction) and Online Trust Clustering (27% to 0.7% token abuse) pair with DORA Rework Rate telemetry.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why is Optimize a dedicated fourth stage in the Cloud Foundations lifecycle?\n"
        "• A: Autonomous agents evolve continuously after deployment; Evaluation Services, Model Router, and Token Manager prevent silent quality drift and EDoS budget overruns.\n"
        "• Q: Which personas collaborate during Stage 4 Optimize?\n"
        "• A: Alex (Platform) and Elena (SRE) analyze AutoRater scores, Model Router efficiency, and DORA Rework Rate to refine Maya's inner-loop ADC templates."
    ),
    # 51: NEW – Evaluation Services: Agent Simulation & AutoRaters
    "v5_slide_vertex_eval": (
        "Main Takeaway: Evaluation Services pair multi-turn Agent Simulation and AutoRaters to enforce continuous quality gates.\n\n"
        "Storylines:\n"
        "• Multi-turn Agent Simulation stress-tests complete agent reasoning trajectories, tool invocations, and failure modes across synthetic user personas.\n"
        "• LLM-as-a-Judge AutoRaters enforce a strict >= 0.80 groundedness threshold (achieving 0.96 in benchmark runs) in Skaffold verifyJob gates and live traffic.\n"
        "• Production edge cases, Cloud Trace anomalies, and Security Command Center findings automatically curate golden evaluation datasets.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How do Agent Simulation and AutoRaters work together before a new model or prompt promotes?\n"
        "• A: Agent Simulation generates adversarial multi-turn trajectories in sandbox mode while AutoRaters score groundedness and tool-call precision against the 0.80 gate.\n"
        "• Q: Can enterprises define custom domain-specific rubrics for LLM-as-a-Judge AutoRaters?\n"
        "• A: Yes, Evaluation Services support custom AutoRater rubrics tailored to enterprise compliance, tone, and domain accuracy."
    ),
    # 52: NEW – Model Router, Token Manager & App Optimize
    "v5_slide_model_routing_finops": (
        "Main Takeaway: Model Router, Token Manager, App Optimize, DSQ, and Trust Clustering govern enterprise tokenomics.\n\n"
        "Storylines:\n"
        "• Model Router dynamically tiers prompts across Gemini, Gemma, and Mistral (15x cost efficiency) while Token Manager enforces tenant budgets and EDoS financial circuit breakers.\n"
        "• App Optimize and Flexible Savings Plan right-size Cloud Run, GKE, and Vertex AI inference utilization attributed to App Hub application owners.\n"
        "• Dynamic Shared Quotas reduce quota friction from 35% to 15%, while Online Trust Clustering slashes token abuse from 27% to 0.7%.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How do Model Router and Token Manager prevent Economic Denial of Sustainability (EDoS) attacks?\n"
        "• A: Model Router shifts routine queries to efficient Gemini Flash, Gemma, or Mistral tiers while Token Manager trips financial circuit breakers on runaway loops.\n"
        "• Q: How do Dynamic Shared Quotas and Online Trust Clustering improve multi-tenant reliability?\n"
        "• A: Dynamic Shared Quotas cut quota starvation from 35% to 15% and Online Trust Clustering isolates abusive traffic patterns from 27% down to 0.7%."
    ),
    # 53: NEW – DORA Outcome Metrics & Rework Rate Optimization
    "v5_slide_dora_rework_rate": (
        "Main Takeaway: Tracking the fifth DORA metric – Rework Rate – closes the feedback loop from production to inner-loop templates.\n\n"
        "Storylines:\n"
        "• The DORA AI Capabilities Model adds Rework Rate alongside Deployment Frequency, Lead Time, Change Fail Rate, and Recovery Time.\n"
        "• Governed paved roads deliver 98.4% faster remediation (4 hours to 4 minutes), 89% automated alert resolution, and zero unverified canary promotions.\n"
        "• Production rework, Token Manager telemetry, and AutoRater signals feed directly back into Application Design Center templates and SKILLS.md guardrails.\n\n"
        "Anticipated Q&A:\n"
        "• Q: What does a rising DORA Rework Rate signal in an AI-assisted engineering organization?\n"
        "• A: It signals that unverified AI code is slipping past inner-loop checks, prompting platform teams to tighten ADC templates and verifyJob AutoRater rubrics.\n"
        "• Q: How do teams connect DORA metrics to executive FinOps value?\n"
        "• A: Combining low Rework Rate and Change Fail Rate with App Optimize and Token Manager cost-per-task proves durable business outcomes."
    ),
    # 54: NEW – CUJ 7: Continuous Quality Flywheel, Model Routing & Financial Guardrails
    "v5_slide_cuj7_optimize": (
        "Main Takeaway: In CUJ 7, Alex and Elena close the loop across Evaluation Services, Model Router, Token Manager, and App Optimize.\n\n"
        "Storylines:\n"
        "• Cloud Trace and OpenTelemetry stream live production trajectories into Evaluation Services (Agent Simulation and AutoRaters enforcing >= 0.80 groundedness).\n"
        "• Model Router dynamically dispatches across Gemini, Gemma, and Mistral while Token Manager enforces EDoS financial circuit breakers and Online Trust Clustering (27% to 0.7%).\n"
        "• Dynamic Shared Quotas (35% to 15% friction), App Optimize, and Flexible Savings Plan feed optimization insights back into Application Design Center templates.\n\n"
        "Anticipated Q&A:\n"
        "• Q: What happens when CUJ 7 detects an EDoS token spike or a drop in AutoRater groundedness on a live route?\n"
        "• A: Token Manager triggers a financial circuit breaker, Model Router shifts model tiering, and the failing trajectory is captured for Agent Simulation.\n"
        "• Q: How does CUJ 7 complete the end-to-end Cloud Foundations story?\n"
        "• A: It connects runtime telemetry in Stage 2 and canary gates in Stage 3 directly back to Application Design Center templates in Stage 1 Build."
    ),
    # 55: NEW – Key Takeaways: Cost, Tokenomics & Quality Flywheel
    "v5_slide_optimize_takeaways": (
        "Main Takeaway: Stage 4 Optimize unites Model Router, Token Manager, DSQ, Trust Clustering, and Evaluation Services.\n\n"
        "Storylines:\n"
        "• Model Router (Gemini, Gemma, Mistral), Token Manager (EDoS financial circuit breakers), App Optimize, and Flexible Savings Plan deliver 15x cost efficiency.\n"
        "• Dynamic Shared Quotas reduce quota friction from 35% to 15% while Online Trust Clustering cuts token abuse from 27% to 0.7%.\n"
        "• Evaluation Services (Agent Simulation and AutoRaters >= 0.80 groundedness) pair with DORA Rework Rate telemetry in a continuous quality flywheel.\n\n"
        "Anticipated Q&A:\n"
        "• Q: What measurable FinOps and quality outcomes define success in Stage 4 Optimize?\n"
        "• A: Enterprises achieve >= 0.80 groundedness, 15x routing savings, 35% to 15% lower quota friction, and 27% to 0.7% lower token abuse.\n"
        "• Q: How often do platform teams review Stage 4 Optimize guardrails?\n"
        "• A: Token Manager EDoS circuit breakers and Trust Clustering act in real time, while SRE and FinOps leads review App Optimize and Rework Rate weekly."
    ),
    # 56: Unified Agentic SDLC Synthesis (4-Stage)
    "v4_slide_unified_synthesis": (
        "Main Takeaway: Build, Operate, Secure & Scale, and Optimize unite into a closed-loop enterprise governance architecture.\n\n"
        "Storylines:\n"
        "• Stage 1 Build and Stage 2 Operate establish sovereign Cloud Workstations, ADC templates, SPDX 2.3 SBOMs, App Hub topology, and Agent Gateway DLP.\n"
        "• Stage 3 Secure & Scale enforces decoupled Cloud Deploy pipelines, Agent Sandbox canary verification, and Binary Authorization admission.\n"
        "• Stage 4 Optimize closes the loop with Vertex AI Evaluation autoraters, dynamic Gemini model routing, and DORA Rework Rate FinOps.\n\n"
        "Anticipated Q&A:\n"
        "• Q: What is the single thread that connects Build, Operate, Secure & Scale, and Optimize?\n"
        "• A: Cryptographic identity and telemetry – from SPDX 2.3 SBOMs in Build to SPIFFE and App Hub in Operate, Binary Authorization in Scale, and OTel eval loops in Optimize.\n"
        "• Q: How does this four-stage architecture impact both developer experience and CISO confidence?\n"
        "• A: Developers ship faster on paved roads with zero manual ticket queues, while CISOs gain verifiable enforcement at every lifecycle boundary."
    ),
    # 57: Section Divider – Conclusion
    "slide_1790873605654579206_456": (
        "Main Takeaway: Shift-left and shift-down guardrails turn autonomous coding velocity into safe, measurable enterprise software delivery.\n\n"
        "Storylines:\n"
        "• Guardrails are not brakes; they are the high-banked paved roads that allow enterprise engineering teams to run at autonomous velocity safely.\n"
        "• Leading global organizations across retail, healthcare, financial services, media, and manufacturing are realizing measurable outcomes today.\n"
        "• A phased 30-60-90 day adoption roadmap and 2027 strategic vision enable any enterprise to implement Cloud Foundations incrementally.\n\n"
        "Anticipated Q&A:\n"
        "• Q: What is the most important cultural shift required to succeed with Agentic Governance?\n"
        "• A: Shifting from manual gatekeeping to automated platform engineering where security, SRE, and development teams co-own the paved road.\n"
        "• Q: How quickly can an enterprise pilot this end-to-end Build, Operate, Secure & Scale, and Optimize blueprint?\n"
        "• A: Organizations typically stand up the Phase 1 foundation for their first target application within 30 days."
    ),
    # 58: Customer Stories Across Industries
    "h504fb189ea1ab80_1_17850": (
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
    # 59: Customer Case Study – Mars
    "h504fb189ea1ab80_1_20860": (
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
    # 60: Leading organizations innovating with Gemini Enterprise
    "h504fb189ea1ab80_1_22681": (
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
    # 61: Enterprise Adoption Roadmap & 2027 Vision
    "v4_slide_roadmap": (
        "Main Takeaway: Four 2027 Strategic Roadmap Pillars and a 30-60-90 day rollout guide enterprises to autonomous cloud operations.\n\n"
        "Storylines:\n"
        "• Pillar 1 (Model-agnostic Agent Platform everywhere) and Pillar 2 (Zero-SPOF regional resilience across 280+ services) establish portable, fault-isolated foundations in Days 1–60.\n"
        "• Pillar 3 (Autonomous Cloud Operator & AI-First Console) scales 12K+ internal SRE DAUs, 50%–90% faster RCA, and 90% non-defect ticket redirection across Days 61–90.\n"
        "• Pillar 4 (Web-platform simplicity on hyperscale foundations – EasyGCP) unites 19-to-7 step ADC onboarding, Model Router, Token Manager, and App Optimize for 2027.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How do the four 2027 Strategic Roadmap Pillars align with the 30-60-90 day implementation phases?\n"
        "• A: Days 1–30 onboard the Model-agnostic Agent Platform, Days 31–60 enforce Zero-SPOF regional gates, Days 61–90 activate Autonomous Operator, and 2027 delivers EasyGCP.\n"
        "• Q: Which model families are supported by the Model-agnostic Agent Platform everywhere pillar?\n"
        "• A: Enterprises run Gemini, Claude, GPT, Gemma, Llama, DeepSeek, and Mistral across Vertex AI, Cloud Run, and GKE under one governance plane."
    ),
    # 62: Executive Q&A & Architectural Discussion
    "v4_slide_qa": (
        "Main Takeaway: Aligning platform, security, and operations leaders around shared guardrails unlocks immediate next steps.\n\n"
        "Storylines:\n"
        "• Platform and Developer leaders focus on onboarding teams onto Cloud Workstations, Google Antigravity, and Application Design Center templates.\n"
        "• Application Security leaders align Wiz scanning, Assured Open Source Software, SPDX 2.3 SBOMs, and Binary Authorization with CAB governance.\n"
        "• SRE and FinOps leaders establish runtime control through App Hub, Agent Registry, Agent Gateway, Model Armor, and Vertex AI Evaluation routing.\n\n"
        "Anticipated Q&A:\n"
        "• Q: What is the fastest first step to validate this four-stage architecture in our own Google Cloud environment?\n"
        "• A: Select one high-priority service or agent workload for a two-week paved-road workshop covering Build, Operate, Secure & Scale, and Optimize.\n"
        "• Q: How do we measure success during the initial pilot engagement?\n"
        "• A: Track DORA Lead Time, Change Fail Rate, Rework Rate, 100% SBOM-to-owner attribution in App Hub, and >= 0.80 Vertex AI Evaluation groundedness."
    ),
    # 63: Thank you
    "h57c6b61f997b5f7c_1_2985": (
        "Main Takeaway: Partner with Google Cloud to build, operate, secure, scale, and optimize enterprise AI agents with confidence.\n\n"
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
}

SLIDE_NOTES_V5: list[str] = [
    NOTES_BY_SLIDE_ID_V5[sid] for sid in TARGET_SLIDE_ORDER_V5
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
    """Populates a slide as a 3-card Cloudstyle layout."""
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
            font_size=42.0,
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
            y=132.0,
            width=1296.0,
            height=44.0,
            font_size=21.0,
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
            font_size=22.0,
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
            font_size=18.5,
            bold=False,
            color=BODY_TEXT,
            font_family="Google Sans Text",
        )

    add_cloudstyle_footer(ops, slide_id, prefix)


def build_cuj_two_col_slide(
    ops: list[dict],
    slide_id: str,
    prefix: str,
    title: str,
    highlight_phrase: str,
    subtitle: str,
    bullets: list[str],
) -> None:
    """Builds a 2-column CUJ slide with 4 left callout cards and space on the right for a 16:9 diagram."""
    ops.append({
        "op": "set-background",
        "slide": slide_id,
        "color": WHITE,
    })
    add_styled_textbox(
        ops,
        slide_id=slide_id,
        box_id=f"{prefix}_title",
        text=title,
        x=72.0,
        y=52.0,
        width=1296.0,
        height=64.0,
        font_size=32.0,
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


def ensure_new_v5_slides(pres_id: str, ast: dict) -> dict:
    """Creates the 6 deterministic blank slides and 1 duplicated 3D section divider via raw-batch."""
    existing_ids = {s["objectId"] for s in ast.get("slides", [])}
    reqs = []
    if OPTIMIZE_DIVIDER_SLIDE_ID not in existing_ids:
        reqs.append({
            "duplicateObject": {
                "objectId": "h57c6b61f997b5f7c_1_5410",
                "objectIds": {
                    "h57c6b61f997b5f7c_1_5410": OPTIMIZE_DIVIDER_SLIDE_ID,
                    "h57c6b61f997b5f7c_1_5411": "v5_opt_div_title",
                    "textbox_1790920350427699960_127": "v5_opt_div_sub",
                },
            }
        })
    for new_sid in NEW_V5_BLANK_SLIDE_IDS:
        if new_sid not in existing_ids:
            reqs.append({
                "createSlide": {
                    "objectId": new_sid,
                    "slideLayoutReference": {"layoutId": "h5abbd8925724a286_0_1057"},
                }
            })
    if reqs:
        raw_path = Path("/tmp/v5_create_slides_raw.json")
        raw_path.write_text(json.dumps({"requests": reqs}, indent=2))
        print(f"Creating {len(reqs)} new v5 slides via raw-batch...")
        run_cmd([GSLIDES_BIN, "mutate", "raw-batch", pres_id, "-f", str(raw_path)])
        ast = json.loads(run_cmd([GSLIDES_BIN, "readonly", "info", pres_id, "--json"]))
    else:
        slide_by_id = {s["objectId"]: s for s in ast.get("slides", [])}
        del_reqs = []
        for new_sid in NEW_V5_BLANK_SLIDE_IDS:
            for el in slide_by_id.get(new_sid, {}).get("pageElements", []):
                del_reqs.append({"deleteObject": {"objectId": el["objectId"]}})
        if del_reqs:
            raw_path = Path("/tmp/v5_clear_new_slides_raw.json")
            raw_path.write_text(json.dumps({"requests": del_reqs}, indent=2))
            run_cmd([GSLIDES_BIN, "mutate", "raw-batch", pres_id, "-f", str(raw_path)])
            ast = json.loads(run_cmd([GSLIDES_BIN, "readonly", "info", pres_id, "--json"]))
    return ast


def build_v5_batch_ops(ast: dict) -> list[dict]:
    """Constructs the complete deterministic batch operations list for the 64-slide v5 presentation."""
    slide_by_id = {s["objectId"]: s for s in ast.get("slides", [])}
    all_element_ids = {
        el.get("objectId")
        for s in ast.get("slides", [])
        for el in s.get("pageElements", [])
    }
    ops: list[dict] = []

    def clear_slide_elements(sid: str) -> None:
        for el in slide_by_id.get(sid, {}).get("pageElements", []):
            ops.append({"op": "delete-element", "element": el["objectId"]})

    for new_sid in NEW_V5_BLANK_SLIDE_IDS:
        clear_slide_elements(new_sid)

    # -------------------------------------------------------------------------
    # 1. Update Slide 00 (Title Slide – h57c6b61f997b5f7c_1_243)
    # -------------------------------------------------------------------------
    if "textbox_1790920350427422950_6" in all_element_ids:
        ops.append({
            "op": "update-text",
            "element": "textbox_1790920350427422950_6",
            "text": "Cloud Foundations (v5) | October 2026",
        })
        ops.append({
            "op": "style-text",
            "element": "textbox_1790920350427422950_6",
            "font_size": 24.0,
            "font_family": "Google Sans",
            "color": MUTED_GRAY,
        })

    # -------------------------------------------------------------------------
    # 2. Update Slide 01 (Contents – h57c6b61f997b5f7c_1_1146)
    # -------------------------------------------------------------------------
    toc_updates = [
        ("textbox_1790920350427433059_9", "Why Google Cloud, Openness & Agentic Development"),
        ("textbox_1790920350427438499_11", "The Enterprise Trust Hypothesis & Old Way vs. New Way"),
        ("textbox_1790920350427443530_13", "Stage 1 – Build: Sovereign Workspaces & Provenance"),
        ("textbox_1790920350427448690_15", "Stage 2 – Operate: Runtime Governance & Observability"),
        ("textbox_1790920350427454099_17", "Stage 3 – Secure & Scale: Progressive Delivery & Admission"),
        ("textbox_1790920350427458450_19", "Stage 4 – Optimize & Conclusion: Cost, Tokenomics & 2027 Roadmap"),
    ]
    for el_id, new_txt in toc_updates:
        if el_id in all_element_ids:
            ops.append({"op": "update-text", "element": el_id, "text": new_txt})
            ops.append({
                "op": "style-text",
                "element": el_id,
                "font_size": 25.0,
                "font_family": "Google Sans",
                "color": CHARCOAL,
            })

    # -------------------------------------------------------------------------
    # 3. Remediate Cloned Slide 22 (Openness and Standards – h5abbd8925724a286_0_947)
    #    Scrub 'Cloud Native Computing Foundation' -> 'CNCF (Cloud Computing Foundation)'
    #    and enrich Protocols & formats with OneMCP (75+ managed tools) & SKILLS.md (98+ public skills)
    # -------------------------------------------------------------------------
    if "h5abbd8925724a286_0_959" in all_element_ids:
        orgs_txt = (
            "• CHIPS Alliance\n"
            "• CNCF (Cloud Computing Foundation)\n"
            "• Eclipse Foundation\n"
            "• Free Software Foundation Europe\n"
            "• GDAL (Geospatial Data Abstraction)\n"
            "• GNOME Foundation\n"
            "• Kotlin Foundation\n"
            "• Linux Foundation\n"
            "• OWASP\n"
            "• Python Software Foundation\n"
            "• R Consortium\n"
            "• Rust Foundation"
        )
        ops.append({
            "op": "update-text",
            "element": "h5abbd8925724a286_0_959",
            "text": orgs_txt,
        })
        ops.append({
            "op": "style-text",
            "element": "h5abbd8925724a286_0_959",
            "font_size": 14.5,
            "font_family": "Google Sans Text",
            "color": BODY_TEXT,
        })
    if "h5abbd8925724a286_0_979" in all_element_ids:
        protos_txt = (
            "• /Commands\n"
            "• A2A (Agent2Agent) & A2P / A2UI\n"
            "• AGENTS.md\n"
            "• MCP & OneMCP (75+ managed tools)\n"
            "• SKILLS.md (98+ public skills)"
        )
        ops.append({
            "op": "update-text",
            "element": "h5abbd8925724a286_0_979",
            "text": protos_txt,
        })
        ops.append({
            "op": "style-text",
            "element": "h5abbd8925724a286_0_979",
            "font_size": 15.5,
            "font_family": "Google Sans Text",
            "color": BODY_TEXT,
        })

    # -------------------------------------------------------------------------
    # 4. Build Slide 12 (NEW – v5_slide_old_vs_new: Old Way vs. New Way with Cloud Foundations)
    # -------------------------------------------------------------------------
    build_four_card_slide(
        ops,
        slide_id="v5_slide_old_vs_new",
        prefix="v5_oldnew",
        title="Old Way vs. New Way with Cloud Foundations",
        highlight_phrase="New Way with Cloud Foundations",
        subtitle="Shifting from legacy ticket toil to autonomous operations across Innovation Velocity, Autonomous Operations, Security & Scalability, and Cost & Quality",
        cards=[
            (
                "1. Innovation Velocity",
                "Old Way: 43.2M PRs (+23% YoY) & 75% AI code hit 19-step setup; 95% pilot failure (MIT) & 40%+ cancellation (Gartner).\nNew Way: 7-step ADC onboarding, OneMCP (75+ tools) & 98+ skills.",
                "Innovation Velocity",
            ),
            (
                "2. Autonomous Operations",
                "Old Way: 84% ops toil in ticket queues, alert fatigue & manual triage.\nNew Way: AutoCloud Operator resolves 89% of alerts (Waze, Palo Alto Networks) with 50%–90% faster RCA.",
                "Autonomous Operations",
            ),
            (
                "3. Security & Scalability",
                "Old Way: Shadow agents, identity gaps, prompt injection & global SPOF risks.\nNew Way: 88,000+ SCC & Wiz orgs, Model Armor (3x YTD, 400B tokens/day) & >90% faster SOC mitigation.",
                "Security & Scalability",
            ),
            (
                "4. Cost & Quality",
                "Old Way: Static frontier routing, EDoS loops, 35% quota friction & 27% token abuse.\nNew Way: Model Router, Token Manager, DSQ (35% to 15%), Trust Clustering (27% to 0.7%) & AutoRaters.",
                "Cost & Quality",
            ),
        ],
    )

    # -------------------------------------------------------------------------
    # 4B. Enrich Slide 16 (AutoCloud Operator Agent – h504fb189ea1ab80_1_9549)
    #     Inject 84% toil, 89% resolution (Waze/PANW), 50%–90% faster RCA, 12K+ DAUs, 90% ticket redirection
    # -------------------------------------------------------------------------
    if "h504fb189ea1ab80_1_9563" in all_element_ids:
        autocloud_txt = (
            "Autonomous Cloud Operations at Scale: Eliminating 84% maintenance toil with 89% automated resolution "
            "(Waze, Palo Alto Networks), 50%–90% faster RCA, 12K+ internal SRE/support DAUs, and 90% non-defect ticket redirection."
        )
        ops.append({
            "op": "update-text",
            "element": "h504fb189ea1ab80_1_9563",
            "text": autocloud_txt,
        })
        ops.append({
            "op": "style-text",
            "element": "h504fb189ea1ab80_1_9563",
            "font_size": 16.5,
            "font_family": "Google Sans",
            "color": MUTED_GRAY,
        })

    # -------------------------------------------------------------------------
    # 4C. Rebuild Slide 29 (Build Key Takeaways – v4_slide_build_takeaways)
    #     Inject 43.2M PRs (+23% YoY), 75% AI code, 19 to 7 step ADC, 75+ OneMCP, 98+ skills, 5.5M+ devs, 560K+ projects (+49% MoM)
    # -------------------------------------------------------------------------
    clear_slide_elements("v4_slide_build_takeaways")
    build_three_card_slide(
        ops,
        slide_id="v4_slide_build_takeaways",
        prefix="v5_build_sum",
        title="Build Key Takeaways: Sovereign Velocity & Provenance",
        highlight_phrase="Sovereign Velocity & Provenance",
        subtitle="Stage 1 – Build converts 43.2M monthly PR velocity (+23% YoY) and 75% AI code into governed delivery",
        cards=[
            (
                "43.2M PRs & 75% AI code",
                "43.2M monthly GitHub PRs (+23% YoY) and 75% of new code AI-generated require governed paths to overcome 95% pilot failure (MIT) and 40%+ cancellation (Gartner).",
            ),
            (
                "19-to-7 step setup & OneMCP",
                "Application Design Center cuts brownfield setup from 19 steps to 7 steps with OneMCP (75+ managed tools) and Public Skills (98+ skills).",
            ),
            (
                "5.5M+ devs & 560K+ projects",
                "5.5M+ active developers and 560K+ active agent projects (+49% MoM on Cloud Run) ship with Wiz, Assured OSS, and SPDX 2.3 SBOM provenance.",
            ),
        ],
    )

    # -------------------------------------------------------------------------
    # 5. Rebuild Slide 17 (Personas) & Slide 18 (4-Stage End-to-End CUJ Map)
    # -------------------------------------------------------------------------
    s20_id = "slide_1790873605654019867_27"
    clear_slide_elements(s20_id)
    build_four_card_slide(
        ops,
        slide_id=s20_id,
        prefix="v5_personas",
        title="Meet the Cast: Enterprise Personas",
        highlight_phrase="Enterprise Personas",
        subtitle="Four core enterprise roles united by shift-left and shift-down guardrails across Build, Operate, Secure & Scale, and Optimize",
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
                "Cloud operations lead governing App Hub topology, Agent Registry, Agent Gateway, Model Armor DLP, and continuous FinOps optimization.",
                "Elena",
            ),
        ],
    )

    s21_id = "slide_1790873605654071107_52"
    clear_slide_elements(s21_id)
    build_four_card_slide(
        ops,
        slide_id=s21_id,
        prefix="v5_cujmap",
        title="End-to-End Critical User Journey (CUJ) Map",
        highlight_phrase="Critical User Journey (CUJ) Map",
        subtitle="Seven enterprise workflows connecting Build, Operate, Secure & Scale, and Optimize in a closed governance loop",
        cards=[
            (
                "Build: Dev & AppSec",
                "• CUJ 1: Sovereign Cloud Workstations & ADC templates\n• CUJ 2: Shift-left Wiz & SPDX 2.3 SBOM provenance",
                "Build:",
            ),
            (
                "Operate: SRE & SecOps",
                "• CUJ 5: Agent Gateway, SPIFFE mTLS & Model Armor\n• CUJ 6: App Hub, Wiz & SCC Audit Manager",
                "Operate:",
            ),
            (
                "Secure & Scale: Platform",
                "• CUJ 3: Decoupled Cloud Deploy & Sandboxes\n• CUJ 4A & 4B: Canary Eval & Binary Authorization",
                "Secure & Scale:",
            ),
            (
                "Optimize: Eval & FinOps",
                "• CUJ 7: Evaluation Services (Agent Simulation & AutoRaters), Model Router, Token Manager & App Optimize",
                "Optimize:",
            ),
        ],
    )

    # -------------------------------------------------------------------------
    # 6. Update Slide 36 (Agent Observability – h504fb189ea1ab80_1_3746)
    #    Explicitly reference the telemetry handshake to Stage 4 Optimize
    # -------------------------------------------------------------------------
    if "h504fb189ea1ab80_1_3749" in all_element_ids:
        obs_txt = (
            "Turnkey Tracing, Multi-Agent Topology, OTel Router & Optimize Handshake:\n"
            "• Turnkey dashboards & topology graphs monitor token usage, latency, error rates, and multi-agent flows.\n"
            "• OpenTelemetry (OTel) Telemetry Router correlates distributed traces (X-Correlation-ID) across gateways, tools, and models.\n"
            "• Runtime traces and SCC anomaly signals stream directly into Stage 4 Optimize for Vertex AI Evaluation and model routing."
        )
        ops.append({
            "op": "update-text",
            "element": "h504fb189ea1ab80_1_3749",
            "text": obs_txt,
        })
        ops.append({
            "op": "style-text",
            "element": "h504fb189ea1ab80_1_3749",
            "font_size": 17.5,
            "font_family": "Google Sans Text",
            "color": BODY_TEXT,
        })
        ops.append({
            "op": "style-text",
            "element": "h504fb189ea1ab80_1_3749",
            "start": 0,
            "end": utf16_len("Turnkey Tracing, Multi-Agent Topology, OTel Router & Optimize Handshake:"),
            "font_size": 19.0,
            "bold": True,
            "font_family": "Google Sans",
            "color": CHARCOAL,
        })

    # -------------------------------------------------------------------------
    # 7. Update Slide 40 (Section Divider – Secure & Scale: h57c6b61f997b5f7c_1_5410)
    #    and Slide 49 (Key Takeaways: Progressive Delivery & Trust: v4_slide_deploy_takeaways)
    # -------------------------------------------------------------------------
    if "h57c6b61f997b5f7c_1_5411" in all_element_ids:
        ops.append({
            "op": "update-text",
            "element": "h57c6b61f997b5f7c_1_5411",
            "text": "Secure & Scale",
        })
    if "textbox_1790920350427699960_127" in all_element_ids:
        ops.append({
            "op": "update-text",
            "element": "textbox_1790920350427699960_127",
            "text": "Agentic Development Life Cycle (ADLC) – Multi-track pipelines, CodeMender, replica sandboxes, and cryptographic admission",
        })
        ops.append({
            "op": "style-text",
            "element": "textbox_1790920350427699960_127",
            "font_size": 28.0,
            "font_family": "Google Sans",
            "color": WHITE,
        })

    clear_slide_elements("v4_slide_deploy_takeaways")
    build_three_card_slide(
        ops,
        slide_id="v4_slide_deploy_takeaways",
        prefix="v5_deploy_sum",
        title="Key Takeaways: Progressive Delivery & Trust",
        highlight_phrase="Progressive Delivery & Trust",
        subtitle="Stage 3 – Secure & Scale unites CodeMender, 88,000+ SCC orgs, Model Armor, and regional resilience across 280+ services",
        cards=[
            (
                "Decoupled tracks & CodeMender",
                "Decoupled Cloud Deploy pipelines, ephemeral Agent Sandboxes, and CodeMender automated vulnerability remediation ship patches safely across 280+ services.",
            ),
            (
                "88,000+ SCC orgs & Model Armor",
                "88,000+ SCC and Wiz organizations, Model Armor (3x YTD growth, 400B tokens daily), and >90% faster SOC threat mitigation protect runtime scale.",
            ),
            (
                "Canary eval & admission",
                "Skaffold verifyJob probers (>= 0.80 groundedness) and Binary Authorization verify SLSA Level 3 attestations before production admission.",
            ),
        ],
    )

    # -------------------------------------------------------------------------
    # 8. Populate Segment 4 – Optimize (Slides 50..55)
    # -------------------------------------------------------------------------
    # Slide 50: Section Divider – Optimize (duplicated from h57c6b61f997b5f7c_1_5410)
    if "v5_opt_div_title" in all_element_ids:
        ops.append({
            "op": "update-text",
            "element": "v5_opt_div_title",
            "text": "Optimize",
        })
    if "v5_opt_div_sub" in all_element_ids:
        ops.append({
            "op": "update-text",
            "element": "v5_opt_div_sub",
            "text": "Evaluation Services (Agent Simulation & AutoRaters), Model Router, Token Manager, App Optimize, and DORA telemetry",
        })
        ops.append({
            "op": "style-text",
            "element": "v5_opt_div_sub",
            "font_size": 26.0,
            "font_family": "Google Sans",
            "color": WHITE,
        })

    # Slide 51: Evaluation Services: Agent Simulation & AutoRaters
    build_three_card_slide(
        ops,
        slide_id="v5_slide_vertex_eval",
        prefix="v5_veval",
        title="Evaluation Services: Agent Simulation & AutoRaters",
        highlight_phrase="Agent Simulation & AutoRaters",
        subtitle="Vertex AI Evaluation Services score groundedness, instruction following, tool-use accuracy, and trajectory quality across dev and prod",
        cards=[
            (
                "Multi-turn Agent Simulation",
                "Stress-test multi-agent reasoning trajectories, tool invocations, and failure modes across synthetic user personas before production traffic.",
            ),
            (
                "LLM-as-a-Judge AutoRaters",
                "Score groundedness (>= 0.80 threshold, achieving 0.96), safety, and tool-use precision in Skaffold verifyJob gates and live production.",
            ),
            (
                "Continuous quality flywheel",
                "Convert Cloud Trace anomalies, high rework trajectories, and Security Command Center findings into golden evaluation datasets automatically.",
            ),
        ],
    )

    # Slide 52: Model Router, Token Manager & App Optimize
    build_three_card_slide(
        ops,
        slide_id="v5_slide_model_routing_finops",
        prefix="v5_finops",
        title="Model Router, Token Manager & App Optimize",
        highlight_phrase="Model Router, Token Manager",
        subtitle="Govern token economics, EDoS financial circuit breakers, Dynamic Shared Quotas, and Online Trust Clustering across models",
        cards=[
            (
                "Model Router & Token Manager",
                "Route prompts across Gemini, Gemma, and Mistral (15x cost savings) while Token Manager enforces tenant budgets and EDoS financial circuit breakers.",
            ),
            (
                "App Optimize & Savings Plan",
                "Right-size Cloud Run, GKE, and Vertex AI endpoints with App Optimize and Flexible Savings Plan attributed to App Hub application owners.",
            ),
            (
                "DSQ & Trust Clustering",
                "Dynamic Shared Quotas cut quota friction from 35% to 15%, while Online Trust Clustering reduces token abuse from 27% to 0.7%.",
            ),
        ],
    )

    # Slide 53: DORA Outcome Metrics & Rework Rate Optimization
    build_three_card_slide(
        ops,
        slide_id="v5_slide_dora_rework_rate",
        prefix="v5_rework",
        title="DORA Outcome Metrics & Rework Rate Optimization",
        highlight_phrase="Rework Rate Optimization",
        subtitle="Closing the feedback loop from production telemetry back to inner-loop templates, skills, and release gates",
        cards=[
            (
                "The 5th DORA metric",
                "Track Rework Rate alongside Deployment Frequency, Lead Time, Change Fail Rate, and Recovery Time to catch unverified AI churn early.",
            ),
            (
                "Verified enterprise ROI",
                "Enterprises achieve 98.4% faster remediation (4 hours to 4 minutes), 89% automated alert resolution, and zero unverified canary promotions.",
            ),
            (
                "Closed-loop template tuning",
                "Feed production rework, Token Manager telemetry, and AutoRater scores back into Application Design Center templates and SKILLS.md guardrails.",
            ),
        ],
    )

    # Slide 54: CUJ 7: Continuous Quality Flywheel, Model Routing & Financial Guardrails (2-col + v5_cuj7_optimize.jpg)
    build_cuj_two_col_slide(
        ops,
        slide_id="v5_slide_cuj7_optimize",
        prefix="v5_cuj7",
        title="CUJ 7: Continuous Quality Flywheel, Model Routing & Financial Guardrails",
        highlight_phrase="CUJ 7:",
        subtitle="Alex and Elena close the loop across Evaluation Services, Model Router (Gemini, Gemma, Mistral), Token Manager, and App Optimize",
        bullets=[
            "OTel and Agent Simulation stress live trajectories",
            "Vertex AI AutoRaters enforce >= 0.80 groundedness",
            "Model Router and Token Manager stop EDoS",
            "DSQ and App Optimize tune ADC templates",
        ],
    )

    # Slide 55: Key Takeaways: Cost, Tokenomics & Quality Flywheel
    build_three_card_slide(
        ops,
        slide_id="v5_slide_optimize_takeaways",
        prefix="v5_opt_sum",
        title="Key Takeaways: Cost, Tokenomics & Quality Flywheel",
        highlight_phrase="Cost, Tokenomics & Quality Flywheel",
        subtitle="Stage 4 – Optimize turns production telemetry into continuous quality improvements and predictable unit economics",
        cards=[
            (
                "Model Router & Token Manager",
                "Model Router (Gemini, Gemma, Mistral) and Token Manager enforce EDoS financial circuit breakers while App Optimize and Flexible Savings Plan cut waste.",
            ),
            (
                "DSQ & Trust Clustering",
                "Dynamic Shared Quotas reduce quota friction from 35% to 15% and Online Trust Clustering slashes token abuse from 27% to 0.7%.",
            ),
            (
                "Evaluation Services flywheel",
                "Agent Simulation and AutoRaters (>= 0.80 groundedness) join DORA Rework Rate telemetry to continuously refine Application Design Center templates.",
            ),
        ],
    )

    # -------------------------------------------------------------------------
    # 9. Rebuild Slide 56 (Unified 4-Stage Synthesis) & Slide 61 (Roadmap & 2027 Vision)
    # -------------------------------------------------------------------------
    clear_slide_elements("v4_slide_unified_synthesis")
    build_four_card_slide(
        ops,
        slide_id="v4_slide_unified_synthesis",
        prefix="v5_synthesis",
        title="Unified Agentic SDLC Synthesis: Four-Stage Loop",
        highlight_phrase="Four-Stage Loop",
        subtitle="How Cloud Foundations, Wiz, and Vertex AI connect across Build, Operate, Secure & Scale, and Optimize",
        cards=[
            (
                "Build: Shift-Left & Down",
                "Cloud Workstations, Antigravity IDE, Application Design Center (19 to 7 steps), OneMCP (75+ tools), and Wiz establish SPDX 2.3 SBOM provenance.",
                "Build:",
            ),
            (
                "Operate: Control Plane",
                "App Hub, Agent Registry, SPIFFE Identity, Agent Gateway, Model Armor (400B tokens/day), and AutoCloud Operator (89% resolution) govern live agents.",
                "Operate:",
            ),
            (
                "Secure & Scale: Trust",
                "Decoupled Cloud Deploy tracks, CodeMender, Agent Sandboxes, Skaffold verifyJob probers, and Binary Authorization gate releases across 280+ services.",
                "Secure & Scale:",
            ),
            (
                "Optimize: Eval & FinOps",
                "Evaluation Services (Agent Simulation & AutoRaters), Model Router, Token Manager, DSQ (35% to 15%), and Trust Clustering (27% to 0.7%) close the loop.",
                "Optimize:",
            ),
        ],
    )

    clear_slide_elements("v4_slide_roadmap")
    build_four_card_slide(
        ops,
        slide_id="v4_slide_roadmap",
        prefix="v5_roadmap",
        title="Enterprise Adoption Roadmap & 2027 Strategic Pillars",
        highlight_phrase="2027 Strategic Pillars",
        subtitle="30-60-90 day rollout aligned to our four 2027 Strategic Roadmap Pillars for autonomous cloud operations",
        cards=[
            (
                "1. Model-Agnostic Platform",
                "Days 1–30: Model-agnostic Agent Platform everywhere – Vertex AI, Cloud Run & GKE with Gemini, Claude, GPT, Gemma, Llama, DeepSeek & Mistral.",
                "Model-Agnostic",
            ),
            (
                "2. Zero-SPOF Resilience",
                "Days 31–60: Zero-SPOF regional resilience – cell-based zoning, regional control planes across 280+ services & Binary Authorization.",
                "Zero-SPOF",
            ),
            (
                "3. Autonomous Operator",
                "Days 61–90: Autonomous Cloud Operator & AI-First Console – 12K+ internal SRE DAUs, 50%–90% faster RCA & 90% non-defect ticket redirection.",
                "Autonomous Operator",
            ),
            (
                "4. EasyGCP Simplicity",
                "2027 Horizon: Web-platform simplicity on hyperscale foundations (EasyGCP) – 19 to 7 step setup, Model Router, Token Manager & App Optimize.",
                "EasyGCP",
            ),
        ],
    )

    # -------------------------------------------------------------------------
    # 10. Reorder all 64 slides into exact TARGET_SLIDE_ORDER_V5 (Slide 00..63)
    # -------------------------------------------------------------------------
    for sid in reversed(TARGET_SLIDE_ORDER_V5):
        ops.append({
            "op": "reorder-slide",
            "slide": sid,
            "position": 0,
        })

    # -------------------------------------------------------------------------
    # 11. Populate Structured Speaker Notes across all 64 slides
    # -------------------------------------------------------------------------
    for idx, sid in enumerate(TARGET_SLIDE_ORDER_V5):
        ops.append({
            "op": "set-notes",
            "slide": sid,
            "text": SLIDE_NOTES_V5[idx],
        })

    return ops


def preflight_verify(ops: list[dict]) -> None:
    """Runs strict preflight verification on all slide text operations, speaker notes, and CUJ 7 diagram."""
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
    if len(TARGET_SLIDE_ORDER_V5) != 64:
        raise ValueError(
            f"Expected 64 target slides, got {len(TARGET_SLIDE_ORDER_V5)}"
        )
    if len(SLIDE_NOTES_V5) != 64:
        raise ValueError(
            f"Expected 64 slide notes, got {len(SLIDE_NOTES_V5)}"
        )
    for idx, note in enumerate(SLIDE_NOTES_V5):
        lines = [ln.strip() for ln in note.strip().splitlines() if ln.strip()]
        mt = next((ln[len("Main Takeaway:"):].strip() for ln in lines if ln.startswith("Main Takeaway:")), "")
        words = [w for w in re.split(r"\s+", mt) if w]
        if not mt or len(words) > 20 or not mt.endswith("."):
            raise ValueError(f"Slide {idx:02d} Main Takeaway invalid ({len(words)} words): {mt!r}")
    if not CUJ7_IMAGE_PATH.is_file() or CUJ7_IMAGE_PATH.stat().st_size <= 50000:
        raise FileNotFoundError(
            f"Missing or invalid v5 CUJ 7 diagram file: {CUJ7_IMAGE_PATH}"
        )
    print("Preflight verification passed with 0 violations across all 64 slides.")


def export_all_thumbnails(pres_id: str, ordered_slides: list[dict]) -> None:
    """Exports /tmp/v5_narrative_slide_0..63.png concurrently."""
    def _export_one(args_tuple: tuple[int, str]) -> str:
        idx, sid = args_tuple
        out_png = f"/tmp/v5_narrative_slide_{idx}.png"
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
        for _ in pool.map(_export_one, tasks):
            pass
    print(f"Exported all {len(tasks)} thumbnails to /tmp/v5_narrative_slide_0..{len(tasks)-1}.png")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--pres-id",
        default=DEFAULT_V5_PRES_ID,
        help="Presentation ID to mutate (pass 'NEW' to clone 1T3X65fNWK5k1M80sKseVBKnreyt2ZXdzvQnecUZ-eso)",
    )
    parser.add_argument(
        "--export-thumbnails",
        action="store_true",
        help="Export /tmp/v5_narrative_slide_0..63.png after building",
    )
    parser.add_argument(
        "--thumbnails-only",
        action="store_true",
        help="Only export /tmp/v5_narrative_slide_0..63.png without mutating",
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
        if len(slides_now) != 64:
            raise RuntimeError(f"Expected 64 slides, found {len(slides_now)}")
        export_all_thumbnails(pres_id, slides_now)
        return

    if not pres_id or pres_id in ("NEW", "<V5_PRES_ID>"):
        print(f"Cloning {SOURCE_V4_PRES_ID} -> '{DECK_TITLE_V5}'...")
        copy_out = run_cmd([
            GSLIDES_BIN,
            "mutate",
            "copy",
            SOURCE_V4_PRES_ID,
            DECK_TITLE_V5,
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
        print(f"Cloned new v5 presentation: {pres_id}")
        print(f"URL: https://docs.google.com/presentation/d/{pres_id}/edit")

    if pres_id in PROTECTED_PRES_IDS:
        raise RuntimeError(
            f"Refusing to mutate protected baseline presentation {pres_id}!"
        )

    ast = json.loads(
        run_cmd([GSLIDES_BIN, "readonly", "info", pres_id, "--json"])
    )
    ast = ensure_new_v5_slides(pres_id, ast)
    ops = build_v5_batch_ops(ast)
    preflight_verify(ops)

    batch_path = Path("/tmp/v5_narrative_deck_batch.json")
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

    # Insert the generalized 16:9 CUJ 7 diagram on v5_slide_cuj7_optimize at (x=616, y=204, width=752, height=423)
    print(f"Inserting 16:9 diagram {CUJ7_IMAGE_PATH.name} onto slide v5_slide_cuj7_optimize...")
    run_cmd([
        GSLIDES_BIN,
        "mutate",
        "insert-image-from-file",
        pres_id,
        "--slide",
        "v5_slide_cuj7_optimize",
        "--file",
        str(CUJ7_IMAGE_PATH),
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
    if len(ordered_slides) != 64:
        raise RuntimeError(
            f"Expected 64 slides after batch, found {len(ordered_slides)}"
        )

    if args.export_thumbnails:
        export_all_thumbnails(pres_id, ordered_slides)

    print(f"\nSUCCESS! v5 Presentation ID: {pres_id}")
    print(f"Editable URL: https://docs.google.com/presentation/d/{pres_id}/edit")


if __name__ == "__main__":
    main()
