"""Empirical verification and adversarial review suite for Google Slides presentations.

Validates:
1. v2 17-slide narrative deck cloned from [Google Cloud Tech] Slide Deck Template 2025
   ("Paved Roads for the Agentic Enterprise (v2): The Build, Deploy, and Operate Story of RFI Conductor v3")
2. Untouched v1 13-slide narrative deck (1YDpkTh54REcKUh6JF59r0_oLU2oiuwT2lAgNmNviK3s)
3. Untouched 11-slide technical pipeline deck (1EXtNoj3Hp9G2WlBH3dkTaLmc8Jb9cZdpDkH3KpLBg3Q)
4. All 8 embedded Nano Banana & pipeline diagram assets in docs/images/ (and artifact copies)

Supports both `python3 tests/test_slides_adversarial_review.py` and `pytest tests/test_slides_adversarial_review.py`.
"""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from PIL import Image
import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS_IMAGES_DIR = REPO_ROOT / "docs" / "images"
ARTIFACT_DIR = Path(
    "/usr/local/google/home/averyn/.gemini/jetski/brain/628981e3-23d7-432a-b87c-34a1eacc04af"
)

LEGACY_PRES_ID = "1EXtNoj3Hp9G2WlBH3dkTaLmc8Jb9cZdpDkH3KpLBg3Q"
LEGACY_TECH_PRES_ID = LEGACY_PRES_ID
LEGACY_EXPECTED_TITLE = (
    "Conductor v3 Delivery Pipelines & Architecture: An Executive Guide"
)
LEGACY_EXPECTED_SLIDE_IDS = [
    "p",
    "SLIDES_API1269573880_0",
    "SLIDES_API266321193_0",
    "SLIDES_API917575843_0",
    "SLIDES_API1711756445_0",
    "SLIDES_API10183922_0",
    "SLIDES_API1135710062_0",
    "SLIDES_API157473999_0",
    "SLIDES_API1975669569_0",
    "SLIDES_API260746188_0",
    "SLIDES_API1729033635_0",
]

V1_NARRATIVE_PRES_ID = "1YDpkTh54REcKUh6JF59r0_oLU2oiuwT2lAgNmNviK3s"
V1_EXPECTED_TITLE = (
    "Paved Roads for the Agentic Enterprise: The Build, Deploy, and Operate Story of RFI Conductor v3"
)
V1_EXPECTED_SLIDE_IDS = [
    "p",
    "slide_1790831444439271742_36",
    "slide_1790831444439348982_66",
    "slide_1790831444439444453_106",
    "slide_1790831444439543432_140",
    "slide_1790831444439611563_170",
    "slide_1790831444439695272_205",
    "slide_1790831444439771823_235",
    "slide_1790831444439855552_270",
    "slide_1790831444439924343_300",
    "slide_1790831444440001163_335",
    "slide_1790831444440087153_369",
    "slide_1790831444440147353_399",
]
BASELINE_EXPECTED_PAGE_SIZE_EMU = {
    "width": {"magnitude": 9144000, "unit": "EMU"},
    "height": {"magnitude": 5143500, "unit": "EMU"},
}
BASELINE_EXPECTED_CANVAS_PT = (720.0, 405.0)
NEW_PRES_ID = os.environ.get("NARRATIVE_PRES_ID", V1_NARRATIVE_PRES_ID)
PRES_ID = NEW_PRES_ID

DEFAULT_V2_PRES_ID = "1M04GAFm-WV7CXIxrAVJG5RzmNd0e6o0ilOJTziBRdFI"
V2_NARRATIVE_PRESENTATION_ID = os.environ.get(
    "V2_NARRATIVE_PRES_ID", DEFAULT_V2_PRES_ID
)

DEFAULT_V3_PRES_ID = "1xFG8hvDDQ3L4EDT7lJmC-qo-P0DYo9q1c8wX4UNyVOQ"
V3_NARRATIVE_PRESENTATION_ID = os.environ.get(
    "V3_NARRATIVE_PRES_ID", DEFAULT_V3_PRES_ID
)

UNTOUCHED_DRAFT_PRES_ID = "1iAOH9KPZEjFs5rhHvVwwkdNUl-PaldwalHvY7ZGm0sc"
UNTOUCHED_GEAP_PRES_ID = "1iXaHVc76ToPeAKeD4wi_5c7M0RdtaMa5OBznA9Ud1SA"

V4_SOURCE_PRES_ID = "1pT3sCGxCZU_NZT9iwLxBEufdcPbDVu2j2ZYkOi30TtA"
OPENNESS_DECK_PRES_ID = "1HpW37FS4hYRJNx0LwjG3fPqZNGa9dZ3QBKlX-9D-FZY"
CAB_SOURCE_DECK_PRES_ID = "1cFMKyBPhNqbDHP4MecweYfAx21SSOqkKAB3BjEJmTlA"
ALL_HANDS_DECK_PRES_ID = "1oiVrEk7NzAqd893NjJc5Mfk882BLGvN5RbXHkPT8OvE"

DEFAULT_V4_PRES_ID = "1T3X65fNWK5k1M80sKseVBKnreyt2ZXdzvQnecUZ-eso"
V4_NARRATIVE_PRESENTATION_ID = os.environ.get(
    "V4_NARRATIVE_PRES_ID", DEFAULT_V4_PRES_ID
)
V4_EXPECTED_TITLE = (
    "Agentic Governance for the Enterprise: "
    "Paved Roads to Build, Secure Deploy, and Operate (v4)"
)

DEFAULT_V5_PRES_ID = "16AKFmLjDhImk7GrHCrROnN9v06d00mD5b6OMA6WnRoM"
V5_NARRATIVE_PRESENTATION_ID = os.environ.get(
    "V5_NARRATIVE_PRES_ID", DEFAULT_V5_PRES_ID
)
V5_EXPECTED_TITLE = (
    "Agentic Governance for the Enterprise: "
    "Paved Roads to Build, Operate, Secure & Scale, and Optimize (v5)"
)

DEFAULT_CAB_KEYNOTE_PRES_ID = "1GmKl6uDWr4uT_PeHRw-xoLH9KoHyvj1zibpQaqP38fc"
CAB_KEYNOTE_PRESENTATION_ID = os.environ.get(
    "CAB_KEYNOTE_PRES_ID", DEFAULT_CAB_KEYNOTE_PRES_ID
)
CAB_KEYNOTE_EXPECTED_TITLE = (
    "Cloud Foundations Advisory Council 2026: "
    "Opening Keynote – From Agent Velocity to Autonomous Cloud Operations"
)

V3_FORBIDDEN_SLIDE_IDS = {
    "slide_1790873605654137096_126",
    "slide_1790873605654287116_223",
    "slide_1790873605654436046_338",
}
V3_FORBIDDEN_SCREENSHOT_ELEMENT_IDS = {
    "h57c6b61f997b5f7c_1_6247",
    "h57c6b61f997b5f7c_1_6243",
    "h57c6b61f997b5f7c_1_6251",
}
V3_REBUILT_SLIDE_IDS = [
    "h57c6b61f997b5f7c_1_6246",
    "h57c6b61f997b5f7c_1_6242",
    "h57c6b61f997b5f7c_1_6250",
]
V3_USER_ADDED_SLIDE_IDS = {"h4fae771a3f838097_0_0"}
# User-inserted slides in the untouched 57-slide v4 baseline (remediated in v5)
V4_USER_ADDED_SLIDE_IDS = {
    "h5abbd8925724a286_0_947",
    "h5abbd8925724a286_0_0",
}
V3_EXPECTED_SLIDE_ORDER = [
    "h57c6b61f997b5f7c_1_243",          # 0: Title
    "h57c6b61f997b5f7c_1_1146",         # 1: Contents
    "h57c6b61f997b5f7c_1_3452",         # 2: Why Google Cloud?
    "h57c6b61f997b5f7c_1_3490",         # 3: Google Cloud is the only provider...
    "h57c6b61f997b5f7c_1_3496",         # 4: How do enterprises achieve high quality...
    "h57c6b61f997b5f7c_1_3513",         # 5: How Gemini Enterprise addresses these challenges
    "h57c6b61f997b5f7c_1_6760",         # 6: Gemini Enterprise (Architecture)
    "slide_1790873605653975387_9",      # 7: The Autonomy Maturity Gap
    "slide_1790873605654019867_27",     # 8: Meet the Cast: Enterprise Personas
    "slide_1790873605654071107_52",     # 9: End-to-End CUJ Map
    "h57c6b61f997b5f7c_1_5406",         # 10: Build (3D Section Divider)
    "h57c6b61f997b5f7c_1_6246",         # 11: Elastic, anti-exfiltration cloud workspaces (Rebuilt)
    "slide_1790873605654190256_187",    # 12: CUJ 1: Sovereign Inner-Loop & Sandboxes
    "h57c6b61f997b5f7c_1_6242",         # 13: Automating compliance (Rebuilt)
    "slide_1790873605654253026_205",    # 14: CUJ 2: Artifact Security
    "h57c6b61f997b5f7c_1_5410",         # 15: Deploy (3D Section Divider)
    "h4fae771a3f838097_0_0",            # 16: User-added slide in untouched v3 baseline
    "slide_1790873605654320246_284",    # 17: CUJ 3: Decoupled Pipelines & Sandboxes
    "slide_1790873605654359206_302",    # 18: CUJ 4A: Verification & Canary Sandbox
    "slide_1790873605654390596_320",    # 19: CUJ 4B: Admission Controls
    "h57c6b61f997b5f7c_1_5414",         # 20: Operate (3D Section Divider)
    "h57c6b61f997b5f7c_1_6250",         # 21: Visibility, governance, proactive defense (Rebuilt)
    "slide_1790873605654469326_399",    # 22: CUJ 5A: Agent Data Protection
    "slide_1790873605654546437_438",    # 23: CUJ 6: Compliance
    "slide_1790873605654579206_456",    # 24: Conclusion: Freedom Through Guardrails
    "h57c6b61f997b5f7c_1_2060",         # 25: Executive Impact Stats (Remediated)
    "h57c6b61f997b5f7c_1_2985",         # 26: Thank you
]
V3_IMAGE_SLIDE_INDICES = [7, 12, 14, 17, 18, 19, 22, 23]
V3_DECORATIVE_BLEED_ELEMENT_IDS = {
    "h57c6b61f997b5f7c_1_244",
    "h57c6b61f997b5f7c_1_2986",
    "h57c6b61f997b5f7c_1_2988",
    "h504fb189ea1ab80_1_14800",
    "h504fb189ea1ab80_1_20423",
    "h504fb189ea1ab80_1_1479",
    "h504fb189ea1ab80_1_1480",
    "h504fb189ea1ab80_1_1489",
    "h504fb189ea1ab80_1_1490",
    "h504fb189ea1ab80_1_1491",
    "h504fb189ea1ab80_1_25214",
    "h504fb189ea1ab80_1_17853",
    "h504fb189ea1ab80_1_17875",
    "h504fb189ea1ab80_1_17880",
    "h504fb189ea1ab80_1_17885",
    "h504fb189ea1ab80_1_17888",
}
V4_LABELED_CONTAINER_SHAPE_IDS = {
    "h504fb189ea1ab80_1_1453",
    "h504fb189ea1ab80_1_1454",
    "h504fb189ea1ab80_1_1455",
    "h504fb189ea1ab80_1_1463",
    "h504fb189ea1ab80_1_25212",
    "h504fb189ea1ab80_1_24926",
    "h504fb189ea1ab80_1_24928",
    "h504fb189ea1ab80_1_24930",
    "h504fb189ea1ab80_1_24932",
    "h504fb189ea1ab80_1_24938",
}

V4_FORBIDDEN_SLIDE_IDS = {
    "h504fb189ea1ab80_1_14161",
    "h504fb189ea1ab80_1_14776",
    "h504fb189ea1ab80_1_17791",
    "h504fb189ea1ab80_1_17836",
    "h504fb189ea1ab80_1_24556",
    "h504fb189ea1ab80_1_12884",
    "h504fb189ea1ab80_1_13858",
    "h504fb189ea1ab80_1_26709",
    "h504fb189ea1ab80_1_13517",
    "h504fb189ea1ab80_1_1544",
    "h504fb189ea1ab80_1_1557",
    "h504fb189ea1ab80_1_20577",
    "h504fb189ea1ab80_1_27434",
    "h504fb189ea1ab80_1_25229",
    "h504fb189ea1ab80_1_24993",
    "h504fb189ea1ab80_1_25006",
    "h504fb189ea1ab80_1_25602",
    "h504fb189ea1ab80_1_3755",
}

V4_EXPECTED_SLIDE_ORDER = [
    "h57c6b61f997b5f7c_1_243",          # 00: Title Slide
    "h57c6b61f997b5f7c_1_1146",         # 01: Contents (01–06)
    "h57c6b61f997b5f7c_1_3452",         # 02: Why Google Cloud?
    "h504fb189ea1ab80_1_14793",         # 03: With new opportunities come new challenges ($15.7T / 52%)
    "h504fb189ea1ab80_1_17808",         # 04: Proven in production at Google scale (Customer Zero / From lab to launch)
    "h504fb189ea1ab80_1_17896",         # 05: Customer momentum & unicorn stats (9M+, 9 of the top 10, Nearly all)
    "h504fb189ea1ab80_1_8946",          # 06: Why Google Cloud for Agentic Development differentiators
    "h504fb189ea1ab80_1_20422",         # 07: Google Cloud first-party AI stack
    "h5abbd8925724a286_0_947",          # 08: User-inserted Openness and Standards slide in v4 baseline
    "h57c6b61f997b5f7c_1_3496",         # 09: How do enterprises achieve high quality business outcomes with AI Agents?
    "h57c6b61f997b5f7c_1_3513",         # 10: How Gemini Enterprise addresses these challenges
    "h5abbd8925724a286_0_0",            # 11: User-inserted Our Hypothesis slide in v4 baseline
    "h57c6b61f997b5f7c_1_6760",         # 12: Gemini Enterprise & Agent Platform architecture
    "h504fb189ea1ab80_1_11960",         # 13: Evolving Roles of Agents (Typist -> Collaborator -> Factory Operator)
    "slide_1790873605653975387_9",      # 14: The Autonomy Persona Gap
    "h504fb189ea1ab80_1_10073",         # 15: Seamless Collaboration through Gemini Enterprise
    "h504fb189ea1ab80_1_25385",         # 16: The "Shift Down" platform engineering philosophy
    "h504fb189ea1ab80_1_9549",          # 17: AutoCloud Operator Agent
    "h504fb189ea1ab80_1_1452",          # 18: Agent Governance Lifecycle
    "slide_1790873605654019867_27",     # 19: Meet the Cast: Enterprise Personas
    "slide_1790873605654071107_52",     # 20: End-to-End CUJ Map
    "h57c6b61f997b5f7c_1_5406",         # 21: Section Divider – Build
    "h504fb189ea1ab80_1_13430",         # 22: Application Design Center
    "h504fb189ea1ab80_1_7890",          # 23: Google Antigravity
    "h57c6b61f997b5f7c_1_6246",         # 24: Cloud Workstations
    "h57c6b61f997b5f7c_1_6242",         # 25: Automating compliance (Developer Connect, Cloud Build, Artifact Registry, AOSS)
    "slide_1790873605654190256_187",    # 26: CUJ 1: Sovereign Inner-Loop & Sandboxes
    "slide_1790873605654253026_205",    # 27: CUJ 2: Artifact Security & SBOM Provenance
    "v4_slide_build_takeaways",         # 28: Key Takeaways: Sovereign Velocity & Provenance
    "h57c6b61f997b5f7c_1_5410",         # 29: Section Divider – Secure Deploy
    "h504fb189ea1ab80_1_11029",         # 30: Why to Embrace Agentic AI in SDLC?
    "h504fb189ea1ab80_1_5441",          # 31: Agent Runtime
    "h504fb189ea1ab80_1_5459",          # 32: Agent Sandbox
    "v4_slide_cloud_deploy_binauthz",   # 33: Cloud Deploy & Binary Authorization
    "h504fb189ea1ab80_1_27414",         # 34: Moving Beyond Vanity Metrics (DORA)
    "slide_1790873605654320246_284",    # 35: CUJ 3: Decoupled Pipelines & Sandboxes
    "slide_1790873605654359206_302",    # 36: CUJ 4A: Verification & Canary Sandbox
    "slide_1790873605654390596_320",    # 37: CUJ 4B: Admission Controls
    "v4_slide_deploy_takeaways",        # 38: Secure Deploy Key Takeaways
    "h57c6b61f997b5f7c_1_5414",         # 39: Section Divider – Operate
    "h504fb189ea1ab80_1_13681",         # 40: App Hub: Application-Centric Topology & Ownership
    "h504fb189ea1ab80_1_24978",         # 41: Security Command Center & Agent Inventory
    "h504fb189ea1ab80_1_25185",         # 42: Agent Registry & SPIFFE Agent Identity
    "h504fb189ea1ab80_1_25198",         # 43: Agent Gateway
    "h504fb189ea1ab80_1_24921",         # 44: Model Armor
    "h504fb189ea1ab80_1_3746",          # 45: Agent Observability
    "slide_1790873605654469326_399",    # 46: CUJ 5: Runtime Agent Data Protection
    "slide_1790873605654546437_438",    # 47: CUJ 6: Continuous Runtime Compliance
    "h57c6b61f997b5f7c_1_6250",         # 48: Key Takeaways: Visibility, governance, proactive defense
    "v4_slide_unified_synthesis",       # 49: Unified Agentic SDLC Synthesis
    "slide_1790873605654579206_456",    # 50: Section Divider – Conclusion
    "h504fb189ea1ab80_1_17850",         # 51: Customer Stories Across Industries
    "h504fb189ea1ab80_1_20860",         # 52: Customer Case Study – Mars
    "h504fb189ea1ab80_1_22681",         # 53: Leading organizations innovating with Gemini Enterprise
    "v4_slide_roadmap",                 # 54: Enterprise Agentic Governance Adoption Roadmap
    "v4_slide_qa",                      # 55: Executive Q&A & Architectural Discussion
    "h57c6b61f997b5f7c_1_2985",         # 56: Thank you
]
V4_CUJ_IMAGE_SLIDE_INDICES = [14, 26, 27, 35, 36, 37, 46, 47]
REQUIRED_V4_DIAGRAMS = [
    "v4_cuj1_sovereign_inner_loop.jpg",
    "v4_cuj2_artifact_security.jpg",
    "v4_cuj3_decoupled_pipelines.jpg",
    "v4_cuj4a_canary_verification.jpg",
    "v4_cuj4b_admission_controls.jpg",
    "v4_cuj5_agent_data_protection.jpg",
    "v4_cuj6_continuous_compliance.jpg",
]

V5_EXPECTED_SLIDE_ORDER = [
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
V5_CUJ_IMAGE_SLIDE_INDICES = [15, 30, 31, 32, 39, 40, 47, 48, 54]
REQUIRED_V5_DIAGRAMS = ["v5_cuj7_optimize.jpg"]

CAB_KEYNOTE_EXPECTED_SLIDE_ORDER = [
    "h57c6b61f997b5f7c_1_243",          # 00: Title Slide – Cloud Foundations Advisory Council 2026
    "cab_slide_02",                     # 01: Welcome to the Cloud Foundations CAB
    "cab_slide_03",                     # 02: What We Heard From You: Four Top-of-Mind Themes
    "cab_slide_04",                     # 03: The Industry Inflection Point & DORA Trust Paradox
    "cab_slide_05",                     # 04: Old World vs. New World: Autonomous Cloud Operations
    "cab_slide_06",                     # 05: Our Thesis: Developer Choice + Shift-Down Guardrails
    "cab_slide_07",                     # 06: The Cloud Foundations Architecture: Four-Stage Loop
    "cab_slide_08",                     # 07: Spotlight: Build & Operate Foundations
    "cab_slide_09",                     # 08: Spotlight: Secure & Scale + Optimize
    "cab_slide_10",                     # 09: 2026 – 2027 Strategic Roadmap Pillars
    "cab_slide_11",                     # 10: 4 Priorities to Keep in Mind During the CAB
]

GSLIDES_BIN = (
    shutil.which("gslides")
    or "/google/bin/releases/gemini-agents-gslides/gslides"
)

REQUIRED_NEW_DIAGRAMS = [
    "slide_act0_maturity_gap_paved_road.jpg",
    "slide_act1_wiz_shift_left_build.jpg",
    "slide_act2_binauthz_sdtrust_deploy.jpg",
    "slide_act3_agent_governance_gateway.jpg",
    "slide_act3_scc_apphub_wiz_operate.jpg",
]

REQUIRED_EXISTING_DIAGRAMS = [
    "workstation_jetski_sandbox_pipeline_diagram.jpg",
    "cloud_run_pipeline_diagram.jpg",
    "agent_engine_pipeline_diagram.jpg",
]

# 0-based slide indices in V1_NARRATIVE_PRES_ID (13 slides) that must contain an embedded diagram image:
NEW_DECK_IMAGE_SLIDE_INDICES = [1, 4, 5, 6, 7, 8, 9, 11]

# 0-based slide indices in V2_NARRATIVE_PRESENTATION_ID (17 slides):
V2_TITLE_AND_DIVIDER_INDICES = [0, 4, 7, 11, 15]
V2_CONTENT_SLIDE_INDICES = [1, 2, 3, 5, 6, 8, 9, 10, 12, 13, 14, 16]
V2_IMAGE_SLIDE_INDICES = [1, 5, 6, 8, 9, 10, 12, 14]
V2_SECTION_DIVIDER_KEYWORDS = {
    4: "01 Build",
    7: "02 Deploy",
    11: "03 Operate",
    15: "Conclusion",
}

_AST_CACHE: dict[str, dict] = {}


def run_cmd(cmd: list[str]) -> str:
    resolved_cmd = list(cmd)
    if resolved_cmd and resolved_cmd[0] == "gslides":
        resolved_cmd[0] = GSLIDES_BIN
    res = subprocess.run(
        resolved_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
    )
    if res.returncode != 0:
        raise RuntimeError(
            f"Command failed: {' '.join(resolved_cmd)}\nStderr: {res.stderr}"
        )
    return res.stdout


def get_presentation_ast(pres_id: str = PRES_ID) -> dict:
    """Fetches and caches the full Google Slides AST in a single CLI call."""
    if pres_id not in _AST_CACHE:
        out = run_cmd([GSLIDES_BIN, "readonly", "info", pres_id, "--json"])
        _AST_CACHE[pres_id] = json.loads(out)
    return _AST_CACHE[pres_id]


def get_canvas_size_pt(ast: dict) -> tuple[float, float]:
    """Returns the presentation canvas (width_pt, height_pt), e.g. (720.0, 405.0) or (1440.0, 810.0)."""
    ps = ast.get("pageSize", {})
    w_obj = ps.get("width", {})
    h_obj = ps.get("height", {})
    w_mag = w_obj.get("magnitude", 9144000.0)
    h_mag = h_obj.get("magnitude", 5143500.0)
    w_pt = w_mag / 12700.0 if w_obj.get("unit", "EMU") == "EMU" else w_mag
    h_pt = h_mag / 12700.0 if h_obj.get("unit", "EMU") == "EMU" else h_mag
    return (w_pt, h_pt)


def get_slides(pres_id: str = PRES_ID) -> list[str]:
    ast = get_presentation_ast(pres_id)
    return [slide["objectId"] for slide in ast.get("slides", [])]


def get_notes(slide_id: str, pres_id: str = PRES_ID) -> str:
    ast = get_presentation_ast(pres_id)
    for slide in ast.get("slides", []):
        if slide.get("objectId") == slide_id:
            notes_page = slide.get("slideProperties", {}).get("notesPage", {})
            notes_id = notes_page.get("notesProperties", {}).get(
                "speakerNotesObjectId"
            )
            for el in notes_page.get("pageElements", []):
                if el.get("objectId") == notes_id:
                    chunks = []
                    for tr in (
                        el.get("shape", {})
                        .get("text", {})
                        .get("textElements", [])
                    ):
                        chunks.append(tr.get("textRun", {}).get("content", ""))
                    return "".join(chunks).strip()
    return ""


def _iter_slide_elements_recursive(elements: list[dict]):
    """Yields all pageElements on a slide, recursing into elementGroup children."""
    for el in elements:
        yield el
        if "elementGroup" in el:
            yield from _iter_slide_elements_recursive(
                el["elementGroup"].get("children", [])
            )


def get_shape_text(el: dict) -> str:
    """Concatenates all textRun.content within a single shape so multi-run lines stay intact."""
    runs = []
    for te in el.get("shape", {}).get("text", {}).get("textElements", []):
        if "textRun" in te:
            runs.append(te["textRun"].get("content", ""))
    return "".join(runs).strip()


def get_slide_text(pres_id: str = PRES_ID) -> dict[str, str]:
    ast = get_presentation_ast(pres_id)
    slides_text: dict[str, str] = {}
    for slide in ast.get("slides", []):
        s_id = slide["objectId"]
        chunks = []
        for el in _iter_slide_elements_recursive(slide.get("pageElements", [])):
            if "shape" in el:
                shape_txt = get_shape_text(el)
                if shape_txt:
                    chunks.append(shape_txt)
            if "table" in el:
                for row in el["table"].get("tableRows", []):
                    for cell in row.get("tableCells", []):
                        cell_runs = [
                            tr.get("textRun", {}).get("content", "")
                            for tr in cell.get("text", {}).get(
                                "textElements", []
                            )
                            if "textRun" in tr
                        ]
                        cell_txt = "".join(cell_runs).strip()
                        if cell_txt:
                            chunks.append(cell_txt)
        slides_text[s_id] = "\n".join(chunks).strip()
    return slides_text


def parse_speaker_notes(notes_text: str) -> dict:
    lines = notes_text.splitlines()
    main_takeaway = None
    storylines = []
    qa_pairs = []

    current_section = None
    current_q = None

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("Main Takeaway:"):
            current_section = "main_takeaway"
            main_takeaway = stripped[len("Main Takeaway:") :].strip()
        elif stripped.startswith("Storylines:"):
            current_section = "storylines"
        elif stripped.startswith("Anticipated Q&A:"):
            current_section = "qa"
        elif current_section == "storylines":
            if (
                stripped.startswith("•")
                or stripped.startswith("-")
                or stripped.startswith("*")
            ):
                storylines.append(stripped.lstrip("•-* ").strip())
        elif current_section == "qa":
            if stripped.startswith("• Q:") or stripped.startswith("Q:"):
                current_q = stripped.lstrip("• ").strip()
            elif stripped.startswith("• A:") or stripped.startswith("A:"):
                if current_q:
                    qa_pairs.append((current_q, stripped.lstrip("• ").strip()))
                    current_q = None

    return {
        "raw": notes_text,
        "main_takeaway": main_takeaway,
        "storylines": storylines,
        "qa_pairs": qa_pairs,
    }


def count_words(text: str) -> int:
    return len([w for w in text.split() if w not in ("•", "●", "▪", "◦")])


def check_single_sentence(text: str) -> tuple[bool, str]:
    if not text:
        return False, "Empty text"
    terminators = list(re.finditer(r"[.!?](?:\s+|$)", text))
    if not terminators:
        return False, "No terminating punctuation"
    if len(terminators) == 1 and terminators[0].end() >= len(text):
        return True, "Single sentence"
    clean = re.sub(r"\bv\d+\.\d+(?:\.\d+)?\b", "version", text)
    clean = re.sub(r"\b[A-Za-z]\.[A-Za-z]\b", "abbr", clean)
    parts = [
        s.strip() for s in re.split(r"[.!?]\s+(?=[A-Z])", clean) if s.strip()
    ]
    if len(parts) > 1:
        return False, f"Multiple sentences detected: {parts}"
    return True, "Single sentence"


def scan_style_violations(text: str, context_name: str = "") -> list[str]:
    violations = []

    for m in re.finditer(r"\bnative\b", text, re.IGNORECASE):
        violations.append(
            f"[{context_name}] Forbidden term 'native' found at pos {m.start()} (use 'built-in')"
        )

    for m in re.finditer(r"\bmaster\b|\bslave\b", text, re.IGNORECASE):
        violations.append(
            f"[{context_name}] Forbidden term '{m.group(0)}' found at pos {m.start()} (use 'primary'/'secondary')"
        )

    for m in re.finditer(
        r"\bwhite-?lists?\b|\bwhite-?listed\b|\bblack-?lists?\b|\bblack-?listed\b",
        text,
        re.IGNORECASE,
    ):
        violations.append(
            f"[{context_name}] Forbidden term '{m.group(0)}' found at pos {m.start()} (use 'allowlist'/'blocklist')"
        )

    for m in re.finditer(r"first[- ]class citizens?", text, re.IGNORECASE):
        violations.append(
            f"[{context_name}] Forbidden term '{m.group(0)}' found (use 'top-level' / 'core primitive')"
        )

    for m in re.finditer(
        r"\bwalkthroughs?\b|\bwalk through\b", text, re.IGNORECASE
    ):
        violations.append(
            f"[{context_name}] Ableist phrasing '{m.group(0)}' found (use 'guide' / 'overview')"
        )

    for m in re.finditer(r"every step of the way", text, re.IGNORECASE):
        violations.append(
            f"[{context_name}] Ableist phrasing '{m.group(0)}' found (use 'all along the way')"
        )

    for m in re.finditer(r"\[here\]|\bclick here\b", text, re.IGNORECASE):
        violations.append(
            f"[{context_name}] Non-descriptive hyperlink '{m.group(0)}' found"
        )

    for m in re.finditer(r"drink the kool[- ]aid", text, re.IGNORECASE):
        violations.append(
            f"[{context_name}] Troubled idiom '{m.group(0)}' found"
        )

    for m in re.finditer(r"tipping points?", text, re.IGNORECASE):
        violations.append(
            f"[{context_name}] Troubled idiom '{m.group(0)}' found (use 'turning point' / 'critical threshold')"
        )

    for m in re.finditer(r"no can do", text, re.IGNORECASE):
        violations.append(
            f"[{context_name}] Troubled idiom '{m.group(0)}' found"
        )

    for m in re.finditer(r"grandfathered", text, re.IGNORECASE):
        violations.append(
            f"[{context_name}] Troubled idiom '{m.group(0)}' found (use 'legacy')"
        )

    # Catch unspaced em-dashes ('—') and typographic double-hyphens ('--'),
    # while ignoring CLI long-option flags such as '--functional-type' or '--sandbox'.
    for m in re.finditer(r"—|(?<!-)--(?![a-zA-Z0-9])", text):
        violations.append(
            f"[{context_name}] Improper dash '{m.group(0)}' found (use en dash with spaces ' – ')"
        )

    # Catch raw Markdown bold syntax ('**') leaked into slide text or notes
    for m in re.finditer(r"\*\*[^*]+\*\*", text):
        violations.append(
            f"[{context_name}] Raw Markdown bold syntax '{m.group(0)}' found"
        )

    return violations


def get_element_bbox_pt(el: dict) -> tuple[float, float, float, float] | None:
    size = el.get("size", {})
    tf = el.get("transform", {})
    w_obj, h_obj = size.get("width", {}), size.get("height", {})
    if not w_obj or not h_obj:
        return None
    w_mag = w_obj.get("magnitude", 0.0)
    h_mag = h_obj.get("magnitude", 0.0)
    w_base = w_mag / 12700.0 if w_obj.get("unit") == "EMU" else w_mag
    h_base = h_mag / 12700.0 if h_obj.get("unit") == "EMU" else h_mag
    sx = abs(tf.get("scaleX", 1.0))
    sy = abs(tf.get("scaleY", 1.0))
    tx = tf.get("translateX", 0.0)
    ty = tf.get("translateY", 0.0)
    x_pt = tx / 12700.0 if tf.get("unit", "EMU") == "EMU" else tx
    y_pt = ty / 12700.0 if tf.get("unit", "EMU") == "EMU" else ty
    return (x_pt, y_pt, w_base * sx, h_base * sy)


def extract_slide_paragraphs(slide: dict) -> list[dict]:
    """Extracts paragraphs from all shapes on a slide, tagging bullet paragraphs."""
    paragraphs: list[dict] = []
    for el in _iter_slide_elements_recursive(slide.get("pageElements", [])):
        if "shape" not in el:
            continue
        text_els = el["shape"].get("text", {}).get("textElements", [])
        if not text_els:
            continue
        current_has_native_bullet = False
        current_runs: list[str] = []
        for te in text_els:
            if "paragraphMarker" in te:
                if current_runs:
                    raw_para = "".join(current_runs)
                    for subline in raw_para.splitlines():
                        s_line = subline.strip()
                        if s_line:
                            is_bul = current_has_native_bullet or s_line.startswith(
                                ("•", "●", "▪", "◦", "- ", "* ")
                            )
                            clean = re.sub(r"^[•●▪◦\-*]+\s*", "", s_line).strip()
                            paragraphs.append({
                                "element_id": el.get("objectId", ""),
                                "raw": s_line,
                                "clean": clean,
                                "is_bullet": is_bul,
                            })
                    current_runs = []
                pm = te["paragraphMarker"]
                current_has_native_bullet = "bullet" in pm
            elif "textRun" in te:
                current_runs.append(te["textRun"].get("content", ""))
        if current_runs:
            raw_para = "".join(current_runs)
            for subline in raw_para.splitlines():
                s_line = subline.strip()
                if s_line:
                    is_bul = current_has_native_bullet or s_line.startswith(
                        ("•", "●", "▪", "◦", "- ", "* ")
                    )
                    clean = re.sub(r"^[•●▪◦\-*]+\s*", "", s_line).strip()
                    paragraphs.append({
                        "element_id": el.get("objectId", ""),
                        "raw": s_line,
                        "clean": clean,
                        "is_bullet": is_bul,
                    })
    return paragraphs


def is_google_blue_4285f4(style: dict) -> bool:
    """Returns True if textRun style uses Google Blue #4285F4 (either explicit RGB or template ACCENT1)."""
    opaque = style.get("foregroundColor", {}).get("opaqueColor", {})
    if opaque.get("themeColor") == "ACCENT1":
        return True
    rgb = opaque.get("rgbColor", {})
    if not rgb:
        return False
    r = rgb.get("red", 0.0)
    g = rgb.get("green", 0.0)
    b = rgb.get("blue", 0.0)
    return (
        abs(r - (0x42 / 255.0)) < 0.04
        and abs(g - (0x85 / 255.0)) < 0.04
        and abs(b - (0xF4 / 255.0)) < 0.04
    )


def slide_has_google_sans_and_blue_highlight(slide: dict) -> tuple[bool, bool]:
    """Checks if a slide has Google Sans typography and at least one #4285F4 highlighted textRun."""
    has_google_sans = False
    has_blue_highlight = False
    for el in _iter_slide_elements_recursive(slide.get("pageElements", [])):
        if "shape" not in el:
            continue
        for te in el["shape"].get("text", {}).get("textElements", []):
            if "textRun" not in te:
                continue
            tr = te["textRun"]
            content = tr.get("content", "").strip()
            if not content:
                continue
            style = tr.get("style", {})
            ff = style.get("fontFamily", "") or style.get(
                "weightedFontFamily", {}
            ).get("fontFamily", "")
            if "Google Sans" in ff:
                has_google_sans = True
            if is_google_blue_4285f4(style):
                has_blue_highlight = True
    return has_google_sans, has_blue_highlight


def slide_has_category_icon(slide: dict, canvas_w: float = 720.0) -> bool:
    """Checks if a slide contains a template category icon (elementGroup, icon image, or non-textbox vector shape)."""
    for el in slide.get("pageElements", []):
        if "elementGroup" in el:
            return True
        if "image" in el:
            bbox = get_element_bbox_pt(el)
            if bbox is None or (bbox[2] / canvas_w) < 0.40:
                return True
        if "shape" in el:
            st = el["shape"].get("shapeType", "")
            bbox = get_element_bbox_pt(el)
            if st != "TEXT_BOX" and bbox:
                norm_w = bbox[2] * (720.0 / canvas_w)
                norm_h = bbox[3] * (720.0 / canvas_w)
                if 8.0 <= norm_w <= 260.0 and 8.0 <= norm_h <= 260.0:
                    return True
    return False


def _mat_mul_3x3(
    mat_a: list[list[float]], mat_b: list[list[float]]
) -> list[list[float]]:
    """Multiplies two 3x3 homogeneous affine transformation matrices."""
    return [
        [
            mat_a[0][0] * mat_b[0][0] + mat_a[0][1] * mat_b[1][0],
            mat_a[0][0] * mat_b[0][1] + mat_a[0][1] * mat_b[1][1],
            mat_a[0][0] * mat_b[0][2] + mat_a[0][1] * mat_b[1][2] + mat_a[0][2],
        ],
        [
            mat_a[1][0] * mat_b[0][0] + mat_a[1][1] * mat_b[1][0],
            mat_a[1][0] * mat_b[0][1] + mat_a[1][1] * mat_b[1][1],
            mat_a[1][0] * mat_b[0][2] + mat_a[1][1] * mat_b[1][2] + mat_a[1][2],
        ],
        [0.0, 0.0, 1.0],
    ]


def _get_tf_matrix_pt(el: dict) -> list[list[float]]:
    """Returns the 3x3 affine transformation matrix in PT for a slide element."""
    tf = el.get("transform", {})
    div = 12700.0 if tf.get("unit", "EMU") == "EMU" else 1.0
    return [
        [
            tf.get("scaleX", 1.0),
            tf.get("shearX", 0.0),
            tf.get("translateX", 0.0) / div,
        ],
        [
            tf.get("shearY", 0.0),
            tf.get("scaleY", 1.0),
            tf.get("translateY", 0.0) / div,
        ],
        [0.0, 0.0, 1.0],
    ]


def get_world_bbox_pt(
    el: dict, parent_mat: list[list[float]] | None = None
) -> tuple[tuple[float, float, float, float] | None, list[list[float]]]:
    """Computes the world-space (page-level) bounding box in PT by composing parent and local affine transforms."""
    if parent_mat is None:
        parent_mat = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
    comp_mat = _mat_mul_3x3(parent_mat, _get_tf_matrix_pt(el))
    sz = el.get("size", {})
    w_obj, h_obj = sz.get("width", {}), sz.get("height", {})
    if not w_obj or not h_obj:
        return None, comp_mat
    w = w_obj.get("magnitude", 0.0) / (
        12700.0 if w_obj.get("unit") == "EMU" else 1.0
    )
    h = h_obj.get("magnitude", 0.0) / (
        12700.0 if h_obj.get("unit") == "EMU" else 1.0
    )
    corners = [(0.0, 0.0), (w, 0.0), (0.0, h), (w, h)]
    xs = [
        comp_mat[0][0] * cx + comp_mat[0][1] * cy + comp_mat[0][2]
        for cx, cy in corners
    ]
    ys = [
        comp_mat[1][0] * cx + comp_mat[1][1] * cy + comp_mat[1][2]
        for cx, cy in corners
    ]
    return (min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)), comp_mat


def collect_elements_with_world_bbox(
    elements: list[dict], parent_mat: list[list[float]] | None = None
) -> list[tuple[str, dict, tuple[float, float, float, float] | None]]:
    """Recursively collects all elements (including group children) with their world-space bounding boxes."""
    collected: list[
        tuple[str, dict, tuple[float, float, float, float] | None]
    ] = []
    for el in elements:
        bbox, comp_mat = get_world_bbox_pt(el, parent_mat)
        oid = el.get("objectId", "")
        collected.append((oid, el, bbox))
        if "elementGroup" in el:
            collected.extend(
                collect_elements_with_world_bbox(
                    el["elementGroup"].get("children", []), comp_mat
                )
            )
    return collected


def check_overlapping_textboxes(
    slide: dict, pres_id: str, slide_idx_1based: int
) -> list[str]:
    """Detects overlapping non-empty text shapes (top-level and group-nested) on a single slide."""
    findings: list[str] = []
    s_id = slide.get("objectId", "")
    text_boxes: list[tuple[str, tuple[float, float, float, float], str]] = []
    for oid, el, bbox in collect_elements_with_world_bbox(
        slide.get("pageElements", [])
    ):
        if oid in V4_LABELED_CONTAINER_SHAPE_IDS:
            continue
        if "shape" in el and bbox:
            txt = get_shape_text(el)
            if txt:
                text_boxes.append((oid, bbox, txt[:30]))
    for i in range(len(text_boxes)):
        for j in range(i + 1, len(text_boxes)):
            id_a, (xa, ya, wa, ha), ta = text_boxes[i]
            id_b, (xb, yb, wb, hb), tb = text_boxes[j]
            ow = min(xa + wa, xb + wb) - max(xa, xb)
            oh = min(ya + ha, yb + hb) - max(ya, yb)
            if ow > 2.0 and oh > 2.0:
                findings.append(
                    f"[{pres_id}] Slide {slide_idx_1based} ({s_id}): Overlapping textboxes {id_a} ('{ta}') and {id_b} ('{tb}') by {ow:.1f}x{oh:.1f}pt"
                )
    return findings


def audit_presentation(
    pres_id: str,
    expected_slides: int = 13,
    min_qa: int = 2,
    max_qa: int = 3,
    check_geometry_and_images: bool = True,
    image_slide_indices: list[int] | None = None,
    verbose: bool = True,
) -> list[str]:
    ast = get_presentation_ast(pres_id)
    canvas_w, canvas_h = get_canvas_size_pt(ast)
    slides = ast.get("slides", [])
    slide_texts = get_slide_text(pres_id)
    findings: list[str] = []
    req_img_indices = (
        NEW_DECK_IMAGE_SLIDE_INDICES
        if image_slide_indices is None
        else image_slide_indices
    )

    if verbose:
        print(
            f"\nAuditing presentation {pres_id}: {len(slides)} slides found (expected {expected_slides}, canvas {canvas_w:.0f}x{canvas_h:.0f}pt)"
        )
    if len(slides) != expected_slides:
        findings.append(
            f"Presentation {pres_id}: expected {expected_slides} slides, found {len(slides)}"
        )

    for idx, slide in enumerate(slides, start=1):
        s_id = slide["objectId"]
        if s_id in V3_USER_ADDED_SLIDE_IDS:
            continue
        if (
            pres_id == V4_NARRATIVE_PRESENTATION_ID
            and s_id in V4_USER_ADDED_SLIDE_IDS
        ):
            continue
        notes = get_notes(s_id, pres_id)
        parsed = parse_speaker_notes(notes)
        s_text = slide_texts.get(s_id, "")

        # 1. Main Takeaway Check
        mt = parsed["main_takeaway"]
        if not mt:
            findings.append(
                f"[{pres_id}] Slide {idx} ({s_id}): Missing 'Main Takeaway' section in speaker notes!"
            )
        else:
            w_count = count_words(mt)
            is_single, reason = check_single_sentence(mt)
            if w_count > 20:
                findings.append(
                    f"[{pres_id}] Slide {idx} ({s_id}): Main Takeaway exceeds 20 words ({w_count}): '{mt}'"
                )
            if not is_single:
                findings.append(
                    f"[{pres_id}] Slide {idx} ({s_id}): Main Takeaway is not a single sentence ({reason}): '{mt}'"
                )
            if not mt.endswith("."):
                findings.append(
                    f"[{pres_id}] Slide {idx} ({s_id}): Main Takeaway must end with a period '.': '{mt}'"
                )

        # 2. Storylines Check
        sl = parsed["storylines"]
        if len(sl) != 3:
            findings.append(
                f"[{pres_id}] Slide {idx} ({s_id}): Storylines count is {len(sl)}, expected exactly 3!"
            )

        # 3. Anticipated Q&A Check
        qa = parsed["qa_pairs"]
        if len(qa) < min_qa or len(qa) > max_qa:
            findings.append(
                f"[{pres_id}] Slide {idx} ({s_id}): Anticipated Q&A count is {len(qa)}, expected {min_qa} to {max_qa} pairs!"
            )

        # 4. Style violations scan
        findings.extend(
            scan_style_violations(notes, f"{pres_id} Slide {idx} Notes")
        )
        findings.extend(
            scan_style_violations(s_text, f"{pres_id} Slide {idx} SlideText")
        )

        # 5. Geometry & embedded image checks
        if check_geometry_and_images:
            elements = slide.get("pageElements", [])
            if (idx - 1) in req_img_indices:
                images = [el for el in elements if "image" in el]
                if not images:
                    findings.append(
                        f"[{pres_id}] Slide {idx} (0-based {idx-1}, {s_id}): Missing required embedded Nano Banana diagram image!"
                    )
            for el in elements:
                if el.get("objectId") in V3_DECORATIVE_BLEED_ELEMENT_IDS:
                    continue
                bbox = get_element_bbox_pt(el)
                if bbox:
                    x, y, w, h = bbox
                    if (
                        x < -10
                        or y < -10
                        or (x + w) > (canvas_w + 10)
                        or (y + h) > (canvas_h + 10)
                    ):
                        findings.append(
                            f"[{pres_id}] Slide {idx} ({s_id}) element {el.get('objectId')} out of {canvas_w:.0f}x{canvas_h:.0f}pt canvas bounds: x={x:.1f}, y={y:.1f}, w={w:.1f}, h={h:.1f}"
                        )

    return findings


def run_audit(
    pres_id: str,
    expected_slide_count: int = 13,
    **kwargs,
) -> list[str]:
    """Runs adversarial presentation audit with deterministic defaults per deck."""
    if expected_slide_count == 64 or pres_id == V5_NARRATIVE_PRESENTATION_ID:
        return audit_v5_presentation(
            pres_id, verbose=kwargs.get("verbose", False)
        )
    if pres_id == CAB_KEYNOTE_PRESENTATION_ID:
        return audit_cab_keynote_presentation(
            pres_id, verbose=kwargs.get("verbose", False)
        )
    if expected_slide_count in (55, 57) or pres_id == V4_NARRATIVE_PRESENTATION_ID:
        return audit_v4_presentation(
            pres_id, verbose=kwargs.get("verbose", False)
        )
    if expected_slide_count in (26, 27) or pres_id == V3_NARRATIVE_PRESENTATION_ID:
        return audit_v3_presentation(
            pres_id, verbose=kwargs.get("verbose", False)
        )
    if expected_slide_count == 17 or pres_id == V2_NARRATIVE_PRESENTATION_ID:
        return audit_v2_presentation(
            pres_id, verbose=kwargs.get("verbose", False)
        )
    is_legacy = expected_slide_count == 11 or pres_id == LEGACY_PRES_ID
    return audit_presentation(
        pres_id,
        expected_slides=expected_slide_count,
        min_qa=kwargs.get("min_qa", 1 if is_legacy else 2),
        max_qa=kwargs.get("max_qa", 3),
        check_geometry_and_images=kwargs.get(
            "check_geometry_and_images", not is_legacy
        ),
        image_slide_indices=kwargs.get("image_slide_indices"),
        verbose=kwargs.get("verbose", False),
    )


def audit_v2_presentation(
    pres_id: str = V2_NARRATIVE_PRESENTATION_ID, verbose: bool = True
) -> list[str]:
    """Comprehensive adversarial audit for the 17-slide v2 narrative presentation."""
    findings = audit_presentation(
        pres_id,
        expected_slides=17,
        min_qa=2,
        max_qa=3,
        check_geometry_and_images=True,
        image_slide_indices=V2_IMAGE_SLIDE_INDICES,
        verbose=verbose,
    )
    ast = get_presentation_ast(pres_id)
    canvas_w, _ = get_canvas_size_pt(ast)
    slides = ast.get("slides", [])
    slide_texts = get_slide_text(pres_id)

    if len(slides) != 17:
        return findings

    for slide_idx, slide in enumerate(slides):
        s_id = slide["objectId"]
        s_text = slide_texts.get(s_id, "")
        total_words = count_words(s_text)

        # 1. Word-count checks: <= 18 words on Title/Dividers (0, 4, 7, 11, 15); <= 45 words on Content slides
        if slide_idx in V2_TITLE_AND_DIVIDER_INDICES:
            if total_words > 18:
                findings.append(
                    f"[{pres_id}] Slide {slide_idx} ({s_id}) [Title/Divider]: word count is {total_words}, exceeds <= 18 word limit! Text: {s_text!r}"
                )
            has_gs, has_blue = slide_has_google_sans_and_blue_highlight(slide)
            if not has_gs:
                findings.append(
                    f"[{pres_id}] Slide {slide_idx} ({s_id}) [Title/Divider]: missing 'Google Sans' typography!"
                )
            if not has_blue:
                findings.append(
                    f"[{pres_id}] Slide {slide_idx} ({s_id}) [Title/Divider]: missing Google Blue (#4285F4 / ACCENT1) keyword highlight!"
                )
        else:
            if total_words > 45:
                findings.append(
                    f"[{pres_id}] Slide {slide_idx} ({s_id}) [Content]: word count is {total_words}, exceeds <= 45 word limit! Text: {s_text!r}"
                )

        # 2. Section Divider specific checks (Slides 4, 7, 11, 15)
        if slide_idx in V2_SECTION_DIVIDER_KEYWORDS:
            expected_kw = V2_SECTION_DIVIDER_KEYWORDS[slide_idx]
            if expected_kw.lower() not in s_text.lower():
                findings.append(
                    f"[{pres_id}] Section Divider Slide {slide_idx} ({s_id}): missing expected keyword '{expected_kw}' in '{s_text}'"
                )
            if not slide_has_category_icon(slide, canvas_w=canvas_w):
                findings.append(
                    f"[{pres_id}] Section Divider Slide {slide_idx} ({s_id}): missing required template category icon!"
                )

        # 3. Bullet brevity (<= 8 words) and zero trailing periods
        paragraphs = extract_slide_paragraphs(slide)
        bullet_paras = [p for p in paragraphs if p["is_bullet"]]
        if slide_idx in V2_IMAGE_SLIDE_INDICES and len(bullet_paras) < 3:
            findings.append(
                f"[{pres_id}] Slide {slide_idx} ({s_id}): expected at least 3 bullet lines on image-with-bullets slide, found {len(bullet_paras)}"
            )
        for p in bullet_paras:
            b_words = count_words(p["clean"])
            if b_words > 8:
                findings.append(
                    f"[{pres_id}] Slide {slide_idx} ({s_id}): bullet exceeds 8 words ({b_words} words): '{p['raw']}'"
                )
            if p["clean"].endswith("."):
                findings.append(
                    f"[{pres_id}] Slide {slide_idx} ({s_id}): bullet has forbidden trailing period: '{p['raw']}'"
                )

        # Also verify no content slide line exceeds 8 words or ends with a trailing period
        if slide_idx in V2_CONTENT_SLIDE_INDICES:
            for p in paragraphs:
                l_words = count_words(p["clean"])
                if l_words > 8:
                    findings.append(
                        f"[{pres_id}] Slide {slide_idx} ({s_id}): content line exceeds 8 words ({l_words} words): '{p['raw']}'"
                    )
                if p["clean"].endswith("."):
                    findings.append(
                        f"[{pres_id}] Slide {slide_idx} ({s_id}): content line has trailing period: '{p['raw']}'"
                    )

        # 4. Embedded 16:9 diagram scaling check (50%–60% of slide width) on Slides 1, 5, 6, 8, 9, 10, 12, 14
        if slide_idx in V2_IMAGE_SLIDE_INDICES:
            diagram_imgs = []
            for el in slide.get("pageElements", []):
                if "image" in el:
                    bbox = get_element_bbox_pt(el)
                    if bbox and (bbox[2] / canvas_w) >= 0.35:
                        diagram_imgs.append((el.get("objectId", ""), bbox))
            if not diagram_imgs:
                findings.append(
                    f"[{pres_id}] Slide {slide_idx} ({s_id}): no large embedded diagram image found!"
                )
            else:
                for img_id, (ix, iy, iw, ih) in diagram_imgs:
                    width_ratio = iw / canvas_w
                    if not (0.495 <= width_ratio <= 0.605):
                        findings.append(
                            f"[{pres_id}] Slide {slide_idx} ({s_id}) diagram {img_id}: width {iw:.1f}pt is {width_ratio*100:.1f}% of {canvas_w:.0f}pt slide width (expected 50%–60%, i.e. 360–432pt on 720pt canvas)"
                        )

        # 5. Overlapping textboxes check across all 17 slides
        findings.extend(
            check_overlapping_textboxes(slide, pres_id, slide_idx + 1)
        )

    return findings


def test_v2_narrative_presentation_17_slides_and_section_dividers():
    """Validates the 17-slide v2 presentation structure, 4 section dividers, word limits, diagrams, and notes."""
    assert (
        V2_NARRATIVE_PRESENTATION_ID
        and V2_NARRATIVE_PRESENTATION_ID != "<V2_PRES_ID>"
    ), "V2_NARRATIVE_PRESENTATION_ID must be set to the created 17-slide v2 presentation ID."
    findings = audit_v2_presentation(
        V2_NARRATIVE_PRESENTATION_ID, verbose=False
    )
    assert len(findings) == 0, (
        "Violations in v2 17-slide narrative presentation:\n"
        + "\n".join(findings)
    )


def test_v2_narrative_word_counts_and_bullet_brevity():
    """Explicitly verifies <= 18 words on Title/Divider slides, <= 45 words on Content slides, and <= 8-word unpunctuated bullets."""
    ast = get_presentation_ast(V2_NARRATIVE_PRESENTATION_ID)
    slides = ast.get("slides", [])
    slide_texts = get_slide_text(V2_NARRATIVE_PRESENTATION_ID)
    assert len(slides) == 17

    for idx, slide in enumerate(slides):
        s_id = slide["objectId"]
        s_text = slide_texts.get(s_id, "")
        w_count = count_words(s_text)
        if idx in V2_TITLE_AND_DIVIDER_INDICES:
            assert 1 <= w_count <= 18, (
                f"Slide {idx} ({s_id}) Title/Divider has {w_count} words (expected <= 18): {s_text!r}"
            )
        else:
            assert 1 <= w_count <= 45, (
                f"Slide {idx} ({s_id}) Content has {w_count} words (expected <= 45): {s_text!r}"
            )
        paras = extract_slide_paragraphs(slide)
        for p in paras:
            if p["is_bullet"] or idx in V2_CONTENT_SLIDE_INDICES:
                bw = count_words(p["clean"])
                assert bw <= 8, (
                    f"Slide {idx} ({s_id}) line exceeds 8 words ({bw}): {p['raw']!r}"
                )
                assert not p["clean"].endswith("."), (
                    f"Slide {idx} ({s_id}) line ends with period: {p['raw']!r}"
                )


def test_v2_exported_thumbnails_exist_and_valid_pngs():
    """Verifies that all 17 exported PNG slide thumbnails in /tmp/v2_narrative_slide_0..16.png are valid."""
    for idx in range(17):
        png_path = Path(f"/tmp/v2_narrative_slide_{idx}.png")
        assert png_path.is_file(), (
            f"Missing exported v2 slide thumbnail: {png_path}"
        )
        raw = png_path.read_bytes()
        assert len(raw) > 15_000, (
            f"v2 thumbnail too small ({len(raw)} bytes): {png_path}"
        )
        assert raw[:8] == b"\x89PNG\r\n\x1a\n", (
            f"Invalid PNG magic header: {png_path}"
        )
        with Image.open(png_path) as img:
            w, h = img.size
            assert w >= 800 and h >= 450, (
                f"Unexpected thumbnail dimensions {w}x{h} for {png_path}"
            )


def test_v2_narrative_deck_story_arc_and_personas_coverage():
    """Verifies that the 17-slide v2 deck covers all personas, section dividers, CUJs 1-6, and key metrics across slides + notes."""
    ast = get_presentation_ast(V2_NARRATIVE_PRESENTATION_ID)
    slides = ast.get("slides", [])
    assert len(slides) == 17
    slide_texts = get_slide_text(V2_NARRATIVE_PRESENTATION_ID)
    full_slide_text = "\n".join(slide_texts.values())
    full_notes_text = "\n".join(
        get_notes(s["objectId"], V2_NARRATIVE_PRESENTATION_ID) for s in slides
    )
    combined_text = full_slide_text + "\n" + full_notes_text

    for on_slide_term in [
        "01 Maya",
        "02 Alex & Priya",
        "03 Jetski & Conductor",
        "04 Elena",
        "01 Build",
        "02 Deploy",
        "03 Operate",
        "Conclusion",
        "CUJ 1",
        "CUJ 2",
        "CUJ 3",
        "CUJ 4",
        "CUJ 5",
        "CUJ 6",
        "Wiz",
        "Binary Authorization",
        "SD Trust",
        "Model Armor",
        "App Hub",
        "SCC Audit Manager",
        "13.56 MB",
    ]:
        assert on_slide_term in full_slide_text, (
            f"Missing required on-slide term '{on_slide_term}' in 17-slide v2 deck"
        )

    for narrative_term in [
        "conductor-v3-dev-workstation",
        "spiffe://riccardo-blog-test-v1.svc.id.goog",
        "X-Correlation-ID",
        "7652483831332601856",
        "313868238532378624",
        "1423301859237429248",
    ]:
        assert narrative_term in combined_text, (
            f"Missing required telemetry term '{narrative_term}' in 17-slide v2 deck"
        )


def test_new_narrative_presentation_13_slides():
    """Validates all 13 slides of the untouched v1 Build -> Deploy -> Operate presentation."""
    ast = get_presentation_ast(V1_NARRATIVE_PRES_ID)
    assert (
        isinstance(ast.get("revisionId"), str)
        and len(ast.get("revisionId", "").strip()) > 0
    ), f"Expected non-empty string revisionId for {V1_NARRATIVE_PRES_ID}"
    assert ast.get("title") == V1_EXPECTED_TITLE, (
        f"Untouched v1 presentation title mismatch: {ast.get('title')!r}"
    )
    assert ast.get("pageSize") == BASELINE_EXPECTED_PAGE_SIZE_EMU, (
        f"Untouched v1 presentation pageSize EMU mismatch: {ast.get('pageSize')!r}"
    )
    assert get_canvas_size_pt(ast) == BASELINE_EXPECTED_CANVAS_PT, (
        f"Untouched v1 presentation canvas PT mismatch: {get_canvas_size_pt(ast)!r}"
    )
    slide_ids = [s["objectId"] for s in ast.get("slides", [])]
    assert len(slide_ids) == 13, (
        f"Expected 13 slides in {V1_NARRATIVE_PRES_ID}, found {len(slide_ids)}"
    )
    assert slide_ids == V1_EXPECTED_SLIDE_IDS, (
        f"Untouched v1 presentation slide objectId list mismatch: {slide_ids!r}"
    )
    findings = run_audit(V1_NARRATIVE_PRES_ID, expected_slide_count=13)
    assert len(findings) == 0, (
        "Violations in v1 13-slide presentation:\n" + "\n".join(findings)
    )


def test_existing_technical_presentation_untouched_and_valid():
    """Validates existing untouched 11-slide technical presentation 1EXtNoj3Hp9G2WlBH3dkTaLmc8Jb9cZdpDkH3KpLBg3Q."""
    ast = get_presentation_ast(LEGACY_TECH_PRES_ID)
    assert (
        isinstance(ast.get("revisionId"), str)
        and len(ast.get("revisionId", "").strip()) > 0
    ), f"Expected non-empty string revisionId for {LEGACY_TECH_PRES_ID}"
    assert ast.get("title") == LEGACY_EXPECTED_TITLE, (
        f"Untouched technical presentation title mismatch: {ast.get('title')!r}"
    )
    assert ast.get("pageSize") == BASELINE_EXPECTED_PAGE_SIZE_EMU, (
        f"Untouched technical presentation pageSize EMU mismatch: {ast.get('pageSize')!r}"
    )
    assert get_canvas_size_pt(ast) == BASELINE_EXPECTED_CANVAS_PT, (
        f"Untouched technical presentation canvas PT mismatch: {get_canvas_size_pt(ast)!r}"
    )
    slide_ids = [s["objectId"] for s in ast.get("slides", [])]
    assert len(slide_ids) == 11, (
        f"Expected 11 slides in {LEGACY_TECH_PRES_ID}, found {len(slide_ids)}"
    )
    assert slide_ids == LEGACY_EXPECTED_SLIDE_IDS, (
        f"Untouched technical presentation slide objectId list mismatch: {slide_ids!r}"
    )
    findings = run_audit(LEGACY_TECH_PRES_ID, expected_slide_count=11)
    assert len(findings) == 0, (
        "Violations in legacy presentation:\n" + "\n".join(findings)
    )


def test_all_eight_visual_diagrams_exist_and_valid_16_9_jpegs():
    """Validates the 5 new Nano Banana diagrams + 3 existing pipeline diagrams."""
    for fname in REQUIRED_NEW_DIAGRAMS + REQUIRED_EXISTING_DIAGRAMS:
        path = DOCS_IMAGES_DIR / fname
        assert path.is_file(), f"Missing diagram in docs/images/: {path}"
        raw = path.read_bytes()
        assert len(raw) > 50_000, f"Diagram too small ({len(raw)} bytes): {path}"
        assert raw[:3] == b"\xff\xd8\xff", f"Invalid JPEG SOI header: {path}"
        assert raw[-2:] == b"\xff\xd9", f"Invalid JPEG EOI footer: {path}"
        with Image.open(path) as img:
            w, h = img.size
            ratio_diff = abs((w / h) - (16 / 9)) / (16 / 9)
            assert ratio_diff < 0.03, (
                f"Diagram {fname} aspect ratio {w}x{h} is not 16:9"
            )

    for fname in REQUIRED_NEW_DIAGRAMS:
        art_path = ARTIFACT_DIR / fname
        assert art_path.is_file(), (
            f"Missing artifact copy of new diagram: {art_path}"
        )


def test_narrative_deck_story_arc_and_personas_coverage():
    """Verifies that the untouched 13-slide v1 narrative deck covers all personas, CUJs 1-6, and key telemetry."""
    slide_texts = get_slide_text(V1_NARRATIVE_PRES_ID)
    assert len(slide_texts) == 13
    ordered_texts = list(slide_texts.values())
    full_deck_text = "\n".join(ordered_texts)

    for required_term in [
        "Maya",
        "Alex",
        "Priya",
        "Elena",
        "Jetski",
        "CUJ 1",
        "CUJ 2",
        "CUJ 3",
        "CUJ 4A",
        "CUJ 4B",
        "CUJ 5A",
        "CUJ 5B",
        "CUJ 6",
        "conductor-v3-dev-workstation",
        "Wiz",
        "Binary Authorization",
        "SD Trust",
        "Model Armor",
        "spiffe://riccardo-blog-test-v1.svc.id.goog",
        "X-Correlation-ID",
        "App Hub",
        "SCC Audit Manager",
        "13.56 MB",
    ]:
        assert required_term in full_deck_text, (
            f"Missing required narrative/telemetry term '{required_term}' in 13-slide deck"
        )


def test_exported_thumbnails_exist_and_valid_pngs():
    """Verifies that all 13 exported PNG slide thumbnails in /tmp/narrative_slide_0..12.png are valid."""
    for idx in range(13):
        png_path = Path(f"/tmp/narrative_slide_{idx}.png")
        assert png_path.is_file(), f"Missing exported slide thumbnail: {png_path}"
        raw = png_path.read_bytes()
        assert len(raw) > 20_000, f"Thumbnail too small ({len(raw)} bytes): {png_path}"
        assert raw[:8] == b"\x89PNG\r\n\x1a\n", f"Invalid PNG magic header: {png_path}"
        with Image.open(png_path) as img:
            w, h = img.size
            assert w >= 800 and h >= 450, (
                f"Unexpected thumbnail dimensions {w}x{h} for {png_path}"
            )


def audit_v3_presentation(
    pres_id: str = V3_NARRATIVE_PRESENTATION_ID, verbose: bool = True
) -> list[str]:
    """Comprehensive adversarial audit for the untouched 27-slide v3 narrative presentation."""
    findings = audit_presentation(
        pres_id,
        expected_slides=len(V3_EXPECTED_SLIDE_ORDER),
        min_qa=2,
        max_qa=3,
        check_geometry_and_images=True,
        image_slide_indices=V3_IMAGE_SLIDE_INDICES,
        verbose=verbose,
    )
    ast = get_presentation_ast(pres_id)
    slides = ast.get("slides", [])
    slide_texts = get_slide_text(pres_id)
    slide_ids = [s.get("objectId", "") for s in slides]

    if slide_ids != V3_EXPECTED_SLIDE_ORDER:
        findings.append(
            f"[{pres_id}] Slide ordering mismatch: {slide_ids} != {V3_EXPECTED_SLIDE_ORDER}"
        )

    for forbidden_sid in V3_FORBIDDEN_SLIDE_IDS:
        if forbidden_sid in slide_ids:
            findings.append(
                f"[{pres_id}] Redundant divider slide {forbidden_sid} was not deleted!"
            )

    forbidden_substrings = [
        "Governace",
        "Lorem",
        "ipsum",
        "Doler",
        "Amit",
        "Keep these",
        "Nokia",
    ]
    for idx, slide in enumerate(slides):
        s_id = slide.get("objectId", "")
        if s_id in V3_USER_ADDED_SLIDE_IDS:
            continue
        s_text = slide_texts.get(s_id, "")
        notes = get_notes(s_id, pres_id)
        for bad in forbidden_substrings:
            if bad.lower() in s_text.lower():
                findings.append(
                    f"[{pres_id}] Slide {idx} ({s_id}) contains forbidden placeholder/leak '{bad}' in slide text!"
                )
            if bad.lower() in notes.lower():
                findings.append(
                    f"[{pres_id}] Slide {idx} ({s_id}) contains forbidden placeholder/leak '{bad}' in speaker notes!"
                )
        if s_id == "h57c6b61f997b5f7c_1_6246":
            if "cursor" in s_text.lower() or "cursor" in notes.lower():
                findings.append(
                    f"[{pres_id}] Slide {idx} ({s_id}) contains forbidden 'Cursor' reference!"
                )
        for el in slide.get("pageElements", []):
            if el.get("objectId") in V3_FORBIDDEN_SCREENSHOT_ELEMENT_IDS:
                findings.append(
                    f"[{pres_id}] Slide {idx} ({s_id}) still contains pasted screenshot element {el.get('objectId')}!"
                )
        if idx in V3_IMAGE_SLIDE_INDICES:
            left_callouts: list[tuple[str, str]] = []
            for oid, el, bbox in collect_elements_with_world_bbox(
                slide.get("pageElements", [])
            ):
                if "shape" in el and bbox:
                    txt = get_shape_text(el)
                    if (
                        txt
                        and txt not in {"01", "02", "03", "04"}
                        and 180.0 <= bbox[1] <= 700.0
                    ):
                        left_callouts.append((oid, txt))
            if len(left_callouts) != 4:
                findings.append(
                    f"[{pres_id}] Slide {idx} ({s_id}) expected 4 left-side CUJ callouts, found {len(left_callouts)}"
                )
            for cid, ctxt in left_callouts:
                cw = count_words(ctxt)
                if cw > 8:
                    findings.append(
                        f"[{pres_id}] Slide {idx} ({s_id}) left callout {cid} exceeds 8 words ({cw}): {ctxt!r}"
                    )
                if ctxt.endswith("."):
                    findings.append(
                        f"[{pres_id}] Slide {idx} ({s_id}) left callout {cid} ends with a period: {ctxt!r}"
                    )
        findings.extend(check_overlapping_textboxes(slide, pres_id, idx + 1))

    # Verify Slide 2 (h57c6b61f997b5f7c_1_3452) Card 3 group h57c6b61f997b5f7c_1_3487 z-order & world-space clearance
    slide_by_id = {s.get("objectId", ""): s for s in slides}
    s2 = slide_by_id.get("h57c6b61f997b5f7c_1_3452")
    if s2:
        s2_all = collect_elements_with_world_bbox(s2.get("pageElements", []))
        g3487 = next(
            (
                el
                for oid, el, _ in s2_all
                if oid == "h57c6b61f997b5f7c_1_3487"
            ),
            None,
        )
        if not g3487 or "elementGroup" not in g3487:
            findings.append(
                f"[{pres_id}] Slide 2 missing Card 3 group h57c6b61f997b5f7c_1_3487"
            )
        else:
            children = g3487["elementGroup"].get("children", [])
            card_indices = [
                i
                for i, ch in enumerate(children)
                if ch.get("objectId") == "h57c6b61f997b5f7c_1_3474"
            ]
            if not card_indices:
                findings.append(
                    f"[{pres_id}] Slide 2 group h57c6b61f997b5f7c_1_3487 missing card background h57c6b61f997b5f7c_1_3474"
                )
            else:
                card_idx = card_indices[0]
                expected_ellipses = [
                    "h57c6b61f997b5f7c_1_3478",
                    "h57c6b61f997b5f7c_1_3479",
                    "h57c6b61f997b5f7c_1_3482",
                    "h57c6b61f997b5f7c_1_3484",
                ]
                expected_imgs = [
                    "h57c6b61f997b5f7c_1_3480",
                    "h57c6b61f997b5f7c_1_3481",
                    "h57c6b61f997b5f7c_1_3483",
                    "h57c6b61f997b5f7c_1_3485",
                ]
                fg_ellipses = [
                    ch.get("objectId")
                    for i, ch in enumerate(children)
                    if i > card_idx
                    and ch.get("shape", {}).get("shapeType") == "ELLIPSE"
                ]
                fg_sparkle_imgs = [
                    ch.get("objectId")
                    for i, ch in enumerate(children)
                    if i > card_idx
                    and "image" in ch
                    and ch.get("objectId") != "h57c6b61f997b5f7c_1_3486"
                ]
                if fg_ellipses != expected_ellipses:
                    findings.append(
                        f"[{pres_id}] Slide 2 Card 3 foreground ELLIPSE badges mismatch: {fg_ellipses} != {expected_ellipses}"
                    )
                if fg_sparkle_imgs != expected_imgs:
                    findings.append(
                        f"[{pres_id}] Slide 2 Card 3 foreground sparkle IMAGEs mismatch: {fg_sparkle_imgs} != {expected_imgs}"
                    )
                sparkle_ids = set(expected_ellipses + expected_imgs)
                s2_icons = [
                    (oid, bbox)
                    for oid, _, bbox in s2_all
                    if oid in sparkle_ids and bbox is not None
                ]
                s2_labels = [
                    (oid, bbox, get_shape_text(el))
                    for oid, el, bbox in s2_all
                    if "shape" in el
                    and bbox is not None
                    and get_shape_text(el)
                    in {"Resilience", "Security", "Scalability", "Sovereignty"}
                ]
                if len(s2_labels) != 4:
                    findings.append(
                        f"[{pres_id}] Slide 2 Card 3 expected 4 labels (Resilience, Security, Scalability, Sovereignty), found {len(s2_labels)}"
                    )
                for ioid, (ix, iy, iw, ih) in s2_icons:
                    for loid, (lx, ly, lw, lh), ltxt in s2_labels:
                        ow = min(ix + iw, lx + lw) - max(ix, lx)
                        oh = min(iy + ih, ly + lh) - max(iy, ly)
                        if ow > 0.5 and oh > 0.5:
                            findings.append(
                                f"[{pres_id}] Slide 2 Card 3 icon {ioid} overlaps label {loid} ('{ltxt}') by {ow:.1f}x{oh:.1f}pt"
                            )

    return findings


def test_v3_presentation_slide_count_and_exact_sequence():
    """Verifies that the untouched v3 presentation has 27 slides in the exact narrative order on a 1440x810pt canvas."""
    assert (
        V3_NARRATIVE_PRESENTATION_ID
        and V3_NARRATIVE_PRESENTATION_ID != "<V3_PRES_ID>"
    ), "V3_NARRATIVE_PRESENTATION_ID must be set to the cloned v3 presentation ID"
    ast = get_presentation_ast(V3_NARRATIVE_PRESENTATION_ID)
    assert (
        ast.get("title")
        == "Agentic Governance for the Enterprise: Paved Roads to Build, Deploy, and Operate (v3)"
    )
    canvas_w, canvas_h = get_canvas_size_pt(ast)
    assert (round(canvas_w, 1), round(canvas_h, 1)) == (1440.0, 810.0)
    slides = ast.get("slides", [])
    assert len(slides) == len(V3_EXPECTED_SLIDE_ORDER), (
        f"Expected {len(V3_EXPECTED_SLIDE_ORDER)} slides, got {len(slides)}"
    )
    slide_ids = [s.get("objectId") for s in slides]
    assert slide_ids == V3_EXPECTED_SLIDE_ORDER


def test_v3_redundant_dividers_and_pasted_screenshots_removed():
    """Verifies that the 3 duplicate white dividers and 3 pasted screenshot images are deleted in v3."""
    ast = get_presentation_ast(V3_NARRATIVE_PRESENTATION_ID)
    slides = ast.get("slides", [])
    slide_ids = {s.get("objectId") for s in slides}
    assert V3_FORBIDDEN_SLIDE_IDS.isdisjoint(slide_ids)

    all_element_ids = {
        el.get("objectId")
        for s in slides
        for el in s.get("pageElements", [])
    }
    assert V3_FORBIDDEN_SCREENSHOT_ELEMENT_IDS.isdisjoint(all_element_ids)


def test_v3_zero_placeholders_and_zero_customer_leaks():
    """Verifies zero occurrences of Governace, Lorem ipsum, Doler, Amit, Keep these, or Nokia across all v3 slides, and zero Cursor on Slide 11."""
    ast = get_presentation_ast(V3_NARRATIVE_PRESENTATION_ID)
    slide_texts = get_slide_text(V3_NARRATIVE_PRESENTATION_ID)
    for idx, slide in enumerate(ast.get("slides", [])):
        s_id = slide["objectId"]
        if s_id in V3_USER_ADDED_SLIDE_IDS:
            continue
        combined = (
            slide_texts.get(s_id, "")
            + "\n"
            + get_notes(s_id, V3_NARRATIVE_PRESENTATION_ID)
        )
        for forbidden in [
            "Governace",
            "Lorem",
            "ipsum",
            "Doler",
            "Amit",
            "Keep these",
            "Nokia",
        ]:
            assert forbidden.lower() not in combined.lower(), (
                f"Slide {idx} ({s_id}) contains forbidden string '{forbidden}'"
            )
        if s_id == "h57c6b61f997b5f7c_1_6246":
            assert "cursor" not in combined.lower(), (
                f"Slide {idx} ({s_id}) contains forbidden string 'Cursor'"
            )

    # Verify Slide 0 title is fixed and Slide 1 Contents has 01-06
    s0_text = slide_texts["h57c6b61f997b5f7c_1_243"]
    assert "Agentic Governance" in s0_text
    s1_text = slide_texts["h57c6b61f997b5f7c_1_1146"]
    for num in ["01", "02", "03", "04", "05", "06"]:
        assert num in s1_text, f"Slide 1 Contents missing section number {num}"


def test_v3_rebuilt_slides_have_structured_cards():
    """Verifies that rebuilt Slides 11, 13, and 20 have native Cloudstyle cards and concise copy."""
    ast = get_presentation_ast(V3_NARRATIVE_PRESENTATION_ID)
    slide_by_id = {s["objectId"]: s for s in ast.get("slides", [])}
    slide_texts = get_slide_text(V3_NARRATIVE_PRESENTATION_ID)

    expected_min_cards = {
        "h57c6b61f997b5f7c_1_6246": 3,  # Slide 11: 3 cards
        "h57c6b61f997b5f7c_1_6242": 3,  # Slide 13: 3 cards
        "h57c6b61f997b5f7c_1_6250": 4,  # Slide 20: 4 cards
    }
    for s_id, min_cards in expected_min_cards.items():
        slide = slide_by_id[s_id]
        els = slide.get("pageElements", [])
        images = [el for el in els if "image" in el]
        assert not images, (
            f"Rebuilt slide {s_id} must not contain full-slide screenshot images"
        )
        card_shapes = [
            el
            for el in els
            if "shape" in el
            and el["shape"].get("shapeType") in ("ROUND_RECTANGLE", "RECTANGLE")
        ]
        assert len(card_shapes) >= min_cards, (
            f"Rebuilt slide {s_id} expected >= {min_cards} card shapes, found {len(card_shapes)}"
        )
        assert len(slide_texts.get(s_id, "")) >= 120


def test_v3_cuj_slides_have_styled_containers_and_diagrams():
    """Verifies that all 8 diagram CUJ slides preserve their diagrams and have Cloudstyle card containers, and Slide 8/9 have cards."""
    ast = get_presentation_ast(V3_NARRATIVE_PRESENTATION_ID)
    slides = ast.get("slides", [])
    for idx in V3_IMAGE_SLIDE_INDICES:
        slide = slides[idx]
        els = slide.get("pageElements", [])
        images = [el for el in els if "image" in el]
        assert images, (
            f"Slide {idx} ({slide['objectId']}) missing embedded architecture diagram image"
        )
        cards = [
            el
            for el in els
            if "shape" in el
            and el["shape"].get("shapeType")
            in ("ROUND_RECTANGLE", "RECTANGLE", "ELLIPSE")
        ]
        assert len(cards) >= 4, (
            f"Slide {idx} ({slide['objectId']}) missing styled card/badge containers (found {len(cards)})"
        )

    # Slide 8 (Personas) and Slide 9 (CUJ Map) must also have styled card containers
    for idx, min_shapes in [(8, 4), (9, 3)]:
        slide = slides[idx]
        cards = [
            el
            for el in slide.get("pageElements", [])
            if "shape" in el
            and el["shape"].get("shapeType")
            in ("ROUND_RECTANGLE", "RECTANGLE", "ELLIPSE")
        ]
        assert len(cards) >= min_shapes, (
            f"Slide {idx} ({slide['objectId']}) expected >= {min_shapes} card shapes"
        )


def test_v3_slide2_card3_sparkle_icons_z_order_and_world_bbox_clearance():
    """Verifies that Slide 2 Card 3 group h57c6b61f997b5f7c_1_3487 has all 4 Gemini sparkle ELLIPSE badges and 4 IMAGEs after 3474 with 0 label overlaps."""
    ast = get_presentation_ast(V3_NARRATIVE_PRESENTATION_ID)
    s2 = ast["slides"][2]
    assert s2["objectId"] == "h57c6b61f997b5f7c_1_3452"
    s2_all = collect_elements_with_world_bbox(s2.get("pageElements", []))
    g3487 = next(
        el for oid, el, _ in s2_all if oid == "h57c6b61f997b5f7c_1_3487"
    )
    children = g3487["elementGroup"]["children"]
    card_idx = next(
        i
        for i, ch in enumerate(children)
        if ch["objectId"] == "h57c6b61f997b5f7c_1_3474"
    )
    assert card_idx == 0, (
        f"Expected opaque card h57c6b61f997b5f7c_1_3474 at child index 0 with no occluded elements behind it, got {card_idx}"
    )
    expected_ellipses = [
        "h57c6b61f997b5f7c_1_3478",
        "h57c6b61f997b5f7c_1_3479",
        "h57c6b61f997b5f7c_1_3482",
        "h57c6b61f997b5f7c_1_3484",
    ]
    expected_imgs = [
        "h57c6b61f997b5f7c_1_3480",
        "h57c6b61f997b5f7c_1_3481",
        "h57c6b61f997b5f7c_1_3483",
        "h57c6b61f997b5f7c_1_3485",
    ]
    fg_ellipses = [
        ch["objectId"]
        for i, ch in enumerate(children)
        if i > card_idx and ch.get("shape", {}).get("shapeType") == "ELLIPSE"
    ]
    fg_sparkle_imgs = [
        ch["objectId"]
        for i, ch in enumerate(children)
        if i > card_idx
        and "image" in ch
        and ch["objectId"] != "h57c6b61f997b5f7c_1_3486"
    ]
    assert fg_ellipses == expected_ellipses
    assert fg_sparkle_imgs == expected_imgs

    sparkle_ids = set(expected_ellipses + expected_imgs)
    s2_icons = [
        (oid, bbox)
        for oid, _, bbox in s2_all
        if oid in sparkle_ids and bbox is not None
    ]
    assert len(s2_icons) == 8
    s2_labels = [
        (oid, bbox, get_shape_text(el))
        for oid, el, bbox in s2_all
        if "shape" in el
        and bbox is not None
        and get_shape_text(el)
        in {"Resilience", "Security", "Scalability", "Sovereignty"}
    ]
    assert len(s2_labels) == 4
    for ioid, (ix, iy, iw, ih) in s2_icons:
        for loid, (lx, ly, lw, lh), ltxt in s2_labels:
            ow = min(ix + iw, lx + lw) - max(ix, lx)
            oh = min(iy + ih, ly + lh) - max(iy, ly)
            assert not (ow > 0.5 and oh > 0.5), (
                f"Slide 2 icon {ioid} overlaps label {loid} ({ltxt}) by {ow:.1f}x{oh:.1f}pt"
            )


def test_v3_cuj_left_callouts_brevity_and_no_trailing_periods():
    """Verifies that all 4 left-side callouts on each v3 CUJ diagram slide (Slides 7, 12, 14, 16, 17, 18, 21, 22) have <= 8 words and no trailing period."""
    ast = get_presentation_ast(V3_NARRATIVE_PRESENTATION_ID)
    slides = ast.get("slides", [])
    for idx in V3_IMAGE_SLIDE_INDICES:
        slide = slides[idx]
        s_id = slide["objectId"]
        left_callouts = []
        for oid, el, bbox in collect_elements_with_world_bbox(
            slide.get("pageElements", [])
        ):
            if "shape" in el and bbox:
                txt = get_shape_text(el)
                if (
                    txt
                    and txt not in {"01", "02", "03", "04"}
                    and 180.0 <= bbox[1] <= 700.0
                ):
                    left_callouts.append((oid, txt))
        assert len(left_callouts) == 4, (
            f"Slide {idx} ({s_id}) expected 4 left-side callouts, found {len(left_callouts)}"
        )
        for cid, ctxt in left_callouts:
            cw = count_words(ctxt)
            assert 1 <= cw <= 8, (
                f"Slide {idx} ({s_id}) callout {cid} has {cw} words (expected <= 8): {ctxt!r}"
            )
            assert not ctxt.endswith("."), (
                f"Slide {idx} ({s_id}) callout {cid} ends with a period: {ctxt!r}"
            )


def test_v3_zero_overlapping_textboxes_and_canvas_bounds():
    """Verifies zero overlapping non-empty textboxes across all original slides in the v3 presentation."""
    ast = get_presentation_ast(V3_NARRATIVE_PRESENTATION_ID)
    overlaps: list[str] = []
    for idx, slide in enumerate(ast.get("slides", []), start=1):
        if slide.get("objectId") in V3_USER_ADDED_SLIDE_IDS:
            continue
        overlaps.extend(
            check_overlapping_textboxes(
                slide, V3_NARRATIVE_PRESENTATION_ID, idx
            )
        )
    assert not overlaps, "Overlapping textboxes found in v3 deck:\n" + "\n".join(
        overlaps
    )


def test_v3_speaker_notes_and_writing_style_compliance():
    """Runs the full adversarial audit on the v3 presentation and asserts zero findings."""
    findings = audit_v3_presentation(V3_NARRATIVE_PRESENTATION_ID, verbose=False)
    assert not findings, "v3 presentation audit failed:\n" + "\n".join(findings)


def test_v3_executive_stats_slide_populated_with_real_metrics():
    """Verifies that Slide 25 (h57c6b61f997b5f7c_1_2060) displays real RFI Conductor v3 metrics."""
    slide_texts = get_slide_text(V3_NARRATIVE_PRESENTATION_ID)
    s24_text = slide_texts["h57c6b61f997b5f7c_1_2060"]
    for metric in ["< 2", "13.56", "100%"]:
        assert metric in s24_text, (
            f"Executive stats slide missing metric '{metric}' in: {s24_text!r}"
        )


def test_v3_exported_thumbnails_exist_and_valid_pngs():
    """Verifies that all 26 exported PNG thumbnails /tmp/v3_narrative_slide_0..25.png exist and are valid."""
    for idx in range(26):
        png_path = Path(f"/tmp/v3_narrative_slide_{idx}.png")
        assert png_path.is_file(), (
            f"Missing exported v3 slide thumbnail: {png_path}"
        )
        raw = png_path.read_bytes()
        assert len(raw) > 15_000, (
            f"v3 thumbnail too small ({len(raw)} bytes): {png_path}"
        )
        assert raw[:8] == b"\x89PNG\r\n\x1a\n", (
            f"Invalid PNG header: {png_path}"
        )
        with Image.open(png_path) as img:
            w, h = img.size
            assert w >= 800 and h >= 450, (
                f"Unexpected thumbnail dimensions {w}x{h} for {png_path}"
            )


def test_untouched_draft_deck_preserved():
    """Verifies that the original 29-slide draft presentation 1iAOH9KPZEjFs5rhHvVwwkdNUl-PaldwalHvY7ZGm0sc is untouched."""
    ast = get_presentation_ast(UNTOUCHED_DRAFT_PRES_ID)
    slides = ast.get("slides", [])
    assert len(slides) == 29, (
        f"Untouched draft deck expected 29 slides, found {len(slides)}"
    )
    assert slides[0]["objectId"] == "h57c6b61f997b5f7c_1_243"
    assert slides[-1]["objectId"] == "h57c6b61f997b5f7c_1_2985"


def test_untouched_geap_reference_deck_preserved():
    """Verifies that the untouched reference deck 1iXaHVc76ToPeAKeD4wi_5c7M0RdtaMa5OBznA9Ud1SA is preserved."""
    ast = get_presentation_ast(UNTOUCHED_GEAP_PRES_ID)
    slides = ast.get("slides", [])
    assert len(slides) == 29, (
        f"Untouched reference deck expected 29 slides, found {len(slides)}"
    )


def audit_v4_presentation(
    pres_id: str = V4_NARRATIVE_PRESENTATION_ID, verbose: bool = True
) -> list[str]:
    """Comprehensive adversarial audit for the 57-slide consolidated, generalized Cloudstyle v4 baseline presentation."""
    findings = audit_presentation(
        pres_id,
        expected_slides=len(V4_EXPECTED_SLIDE_ORDER),
        min_qa=2,
        max_qa=3,
        check_geometry_and_images=True,
        image_slide_indices=V4_CUJ_IMAGE_SLIDE_INDICES,
        verbose=verbose,
    )
    ast = get_presentation_ast(pres_id)
    slides = ast.get("slides", [])
    slide_texts = get_slide_text(pres_id)
    slide_ids = [s.get("objectId", "") for s in slides]

    if ast.get("title") != V4_EXPECTED_TITLE:
        findings.append(
            f"[{pres_id}] Title mismatch: {ast.get('title')!r} != {V4_EXPECTED_TITLE!r}"
        )

    canvas_w, canvas_h = get_canvas_size_pt(ast)
    if (round(canvas_w, 1), round(canvas_h, 1)) != (1440.0, 810.0):
        findings.append(
            f"[{pres_id}] Canvas mismatch: ({canvas_w:.1f}, {canvas_h:.1f}) != (1440.0, 810.0)"
        )

    if slide_ids != V4_EXPECTED_SLIDE_ORDER:
        findings.append(
            f"[{pres_id}] 57-slide sequence mismatch: {slide_ids} != {V4_EXPECTED_SLIDE_ORDER}"
        )

    for forbidden_sid in V4_FORBIDDEN_SLIDE_IDS:
        if forbidden_sid in slide_ids:
            findings.append(
                f"[{pres_id}] Consolidated/skipped/broken slide {forbidden_sid} was not deleted!"
            )

    forbidden_v4_regexes = [
        (r"\bconductor\b", "conductor"),
        (r"\briccardo\b", "riccardo"),
        (r"\bnateavery", "nateavery*"),
        (r"\brfi\b", "rfi"),
        (r"\btelecom\b", "telecom"),
        (r"\b3gpp\b", "3gpp"),
        (r"7652483831332601856", "7652483831332601856"),
        (r"313868238532378624", "313868238532378624"),
        (r"1423301859237429248", "1423301859237429248"),
        (r"13\.56", "13.56"),
        (r"\bjetski\b", "jetski"),
        (r"\bnokia\b", "Nokia"),
        (r"\bcursor\b", "Cursor"),
        (r"governace", "Governace"),
        (r"\blorem\b", "Lorem"),
        (r"\bipsum\b", "ipsum"),
        (r"\bdoler\b", "Doler"),
        (r"\bamit\b", "Amit"),
        (r"keep these", "Keep these"),
        (r"optional slide", "Optional slide"),
        (r"workstation-cmek", "workstation-cmek"),
        (r"verify_gateway\.py", "verify_gateway.py"),
        (r"verify_agent_engine\.go", "verify_agent_engine.go"),
        (r"golden_eval_dataset\.json", "golden_eval_dataset.json"),
        (r"x-governed-by", "x-governed-by"),
        (r"elysco", "elysco"),
    ]

    for idx, slide in enumerate(slides):
        s_id = slide.get("objectId", "")
        if slide.get("slideProperties", {}).get("isSkipped"):
            findings.append(
                f"[{pres_id}] Slide {idx} ({s_id}) is marked isSkipped=True!"
            )
        if s_id in V4_USER_ADDED_SLIDE_IDS:
            continue
        s_text = slide_texts.get(s_id, "")
        notes = get_notes(s_id, pres_id)
        alt_texts = []
        for el in _iter_slide_elements_recursive(slide.get("pageElements", [])):
            if el.get("title"):
                alt_texts.append(el["title"])
            if el.get("description"):
                alt_texts.append(el["description"])
        combined_text = "\n".join([s_text, notes, "\n".join(alt_texts)])

        for pat, label in forbidden_v4_regexes:
            if re.search(pat, combined_text, re.IGNORECASE):
                findings.append(
                    f"[{pres_id}] Slide {idx} ({s_id}) contains forbidden/demo string '{label}'!"
                )

        if idx in V4_CUJ_IMAGE_SLIDE_INDICES:
            images = [
                el for el in slide.get("pageElements", []) if "image" in el
            ]
            if not images:
                findings.append(
                    f"[{pres_id}] Slide {idx} ({s_id}) missing embedded CUJ diagram image!"
                )
            else:
                img_bbox = get_element_bbox_pt(images[0])
                if img_bbox:
                    ix, iy, iw, ih = img_bbox
                    if ix < 580.0 or iw < 500.0:
                        findings.append(
                            f"[{pres_id}] Slide {idx} ({s_id}) diagram image improperly positioned: x={ix:.1f}, w={iw:.1f}"
                        )
            left_callouts: list[tuple[str, str]] = []
            for oid, el, bbox in collect_elements_with_world_bbox(
                slide.get("pageElements", [])
            ):
                if "shape" in el and bbox:
                    txt = get_shape_text(el)
                    if (
                        txt
                        and txt not in {"01", "02", "03", "04"}
                        and 180.0 <= bbox[1] <= 700.0
                        and bbox[0] < 500.0
                    ):
                        left_callouts.append((oid, txt))
            if len(left_callouts) != 4:
                findings.append(
                    f"[{pres_id}] Slide {idx} ({s_id}) expected 4 left-side CUJ callouts, found {len(left_callouts)}"
                )
            for cid, ctxt in left_callouts:
                cw = count_words(ctxt)
                if cw > 8:
                    findings.append(
                        f"[{pres_id}] Slide {idx} ({s_id}) left callout {cid} exceeds 8 words ({cw}): {ctxt!r}"
                    )
                if ctxt.endswith("."):
                    findings.append(
                        f"[{pres_id}] Slide {idx} ({s_id}) left callout {cid} ends with a period: {ctxt!r}"
                    )

        findings.extend(check_overlapping_textboxes(slide, pres_id, idx + 1))

    return findings


FORBIDDEN_V5_AND_CAB_REGEXES: list[tuple[str, str]] = [
    (r"\bconductor\b", "conductor"),
    (r"\briccardo\b", "riccardo"),
    (r"\bnateavery", "nateavery*"),
    (r"\brfi\b", "rfi"),
    (r"\btelecom\b", "telecom"),
    (r"\b3gpp\b", "3gpp"),
    (r"7652483831332601856", "7652483831332601856"),
    (r"313868238532378624", "313868238532378624"),
    (r"1423301859237429248", "1423301859237429248"),
    (r"13\.56", "13.56"),
    (r"\bjetski\b", "jetski"),
    (r"\bnokia\b", "Nokia"),
    (r"\bcursor\b", "Cursor"),
    (r"governace", "Governace"),
    (r"\blorem\b", "Lorem"),
    (r"\bipsum\b", "ipsum"),
    (r"\bdoler\b", "Doler"),
    (r"\bamit\b", "Amit"),
    (r"keep these", "Keep these"),
    (r"optional slide", "Optional slide"),
    (r"workstation-cmek", "workstation-cmek"),
    (r"verify_gateway\.py", "verify_gateway.py"),
    (r"verify_agent_engine\.go", "verify_agent_engine.go"),
    (r"golden_eval_dataset\.json", "golden_eval_dataset.json"),
    (r"x-governed-by", "x-governed-by"),
    (r"elysco", "elysco"),
    (r"\bnative\b", "native"),
]


def get_slide_alt_texts(slide: dict) -> list[str]:
    """Extracts all non-empty element title and description (alt-text) fields from a slide."""
    alt_texts: list[str] = []
    for el in _iter_slide_elements_recursive(slide.get("pageElements", [])):
        if el.get("title"):
            alt_texts.append(str(el["title"]))
        if el.get("description"):
            alt_texts.append(str(el["description"]))
    return alt_texts


def audit_v5_presentation(
    pres_id: str = V5_NARRATIVE_PRESENTATION_ID, verbose: bool = True
) -> list[str]:
    """Comprehensive adversarial audit for the 64-slide unified Cloudstyle v5 presentation."""
    findings = audit_presentation(
        pres_id,
        expected_slides=len(V5_EXPECTED_SLIDE_ORDER),
        min_qa=2,
        max_qa=3,
        check_geometry_and_images=True,
        image_slide_indices=V5_CUJ_IMAGE_SLIDE_INDICES,
        verbose=verbose,
    )
    ast = get_presentation_ast(pres_id)
    slides = ast.get("slides", [])
    slide_texts = get_slide_text(pres_id)
    slide_ids = [s.get("objectId", "") for s in slides]

    if ast.get("title") != V5_EXPECTED_TITLE:
        findings.append(
            f"[{pres_id}] Title mismatch: {ast.get('title')!r} != {V5_EXPECTED_TITLE!r}"
        )

    canvas_w, canvas_h = get_canvas_size_pt(ast)
    if (round(canvas_w, 1), round(canvas_h, 1)) != (1440.0, 810.0):
        findings.append(
            f"[{pres_id}] Canvas mismatch: ({canvas_w:.1f}, {canvas_h:.1f}) != (1440.0, 810.0)"
        )

    if slide_ids != V5_EXPECTED_SLIDE_ORDER:
        findings.append(
            f"[{pres_id}] 64-slide sequence mismatch: {slide_ids} != {V5_EXPECTED_SLIDE_ORDER}"
        )

    for forbidden_sid in V4_FORBIDDEN_SLIDE_IDS:
        if forbidden_sid in slide_ids:
            findings.append(
                f"[{pres_id}] Consolidated/skipped/broken slide {forbidden_sid} was not deleted!"
            )

    for idx, slide in enumerate(slides):
        s_id = slide.get("objectId", "")
        if slide.get("slideProperties", {}).get("isSkipped"):
            findings.append(
                f"[{pres_id}] Slide {idx} ({s_id}) is marked isSkipped=True!"
            )
        s_text = slide_texts.get(s_id, "")
        notes = get_notes(s_id, pres_id)
        alt_texts = get_slide_alt_texts(slide)
        alt_joined = "\n".join(alt_texts)
        combined_text = "\n".join([s_text, notes, alt_joined])

        for pat, label in FORBIDDEN_V5_AND_CAB_REGEXES:
            if re.search(pat, combined_text, re.IGNORECASE):
                findings.append(
                    f"[{pres_id}] Slide {idx} ({s_id}) contains forbidden/demo string '{label}'!"
                )
        if alt_joined:
            findings.extend(
                scan_style_violations(alt_joined, f"{pres_id} Slide {idx + 1} AltText")
            )

        if idx in V5_CUJ_IMAGE_SLIDE_INDICES:
            images = [
                el for el in slide.get("pageElements", []) if "image" in el
            ]
            if not images:
                findings.append(
                    f"[{pres_id}] Slide {idx} ({s_id}) missing embedded CUJ diagram image!"
                )
            else:
                img_bbox = get_element_bbox_pt(images[0])
                if img_bbox:
                    ix, iy, iw, ih = img_bbox
                    if ix < 580.0 or iw < 500.0:
                        findings.append(
                            f"[{pres_id}] Slide {idx} ({s_id}) diagram image improperly positioned: x={ix:.1f}, w={iw:.1f}"
                        )
            left_callouts: list[tuple[str, str]] = []
            for oid, el, bbox in collect_elements_with_world_bbox(
                slide.get("pageElements", [])
            ):
                if "shape" in el and bbox:
                    txt = get_shape_text(el)
                    if (
                        txt
                        and txt not in {"01", "02", "03", "04"}
                        and 180.0 <= bbox[1] <= 700.0
                        and bbox[0] < 500.0
                    ):
                        left_callouts.append((oid, txt))
            if len(left_callouts) != 4:
                findings.append(
                    f"[{pres_id}] Slide {idx} ({s_id}) expected 4 left-side CUJ callouts, found {len(left_callouts)}"
                )
            for cid, ctxt in left_callouts:
                cw = count_words(ctxt)
                if cw > 8:
                    findings.append(
                        f"[{pres_id}] Slide {idx} ({s_id}) left callout {cid} exceeds 8 words ({cw}): {ctxt!r}"
                    )
                if ctxt.endswith("."):
                    findings.append(
                        f"[{pres_id}] Slide {idx} ({s_id}) left callout {cid} ends with a period: {ctxt!r}"
                    )

        findings.extend(check_overlapping_textboxes(slide, pres_id, idx + 1))

    return findings


def audit_cab_keynote_presentation(
    pres_id: str = CAB_KEYNOTE_PRESENTATION_ID, verbose: bool = True
) -> list[str]:
    """Comprehensive adversarial audit for the 11-slide standalone CAB Opening Keynote presentation."""
    findings = audit_presentation(
        pres_id,
        expected_slides=len(CAB_KEYNOTE_EXPECTED_SLIDE_ORDER),
        min_qa=2,
        max_qa=3,
        check_geometry_and_images=True,
        image_slide_indices=[],
        verbose=verbose,
    )
    ast = get_presentation_ast(pres_id)
    slides = ast.get("slides", [])
    slide_texts = get_slide_text(pres_id)
    slide_ids = [s.get("objectId", "") for s in slides]

    if ast.get("title") != CAB_KEYNOTE_EXPECTED_TITLE:
        findings.append(
            f"[{pres_id}] Title mismatch: {ast.get('title')!r} != {CAB_KEYNOTE_EXPECTED_TITLE!r}"
        )

    canvas_w, canvas_h = get_canvas_size_pt(ast)
    if (round(canvas_w, 1), round(canvas_h, 1)) != (1440.0, 810.0):
        findings.append(
            f"[{pres_id}] Canvas mismatch: ({canvas_w:.1f}, {canvas_h:.1f}) != (1440.0, 810.0)"
        )

    if slide_ids != CAB_KEYNOTE_EXPECTED_SLIDE_ORDER:
        findings.append(
            f"[{pres_id}] 11-slide sequence mismatch: {slide_ids} != {CAB_KEYNOTE_EXPECTED_SLIDE_ORDER}"
        )

    for idx, slide in enumerate(slides):
        s_id = slide.get("objectId", "")
        if slide.get("slideProperties", {}).get("isSkipped"):
            findings.append(
                f"[{pres_id}] Slide {idx} ({s_id}) is marked isSkipped=True!"
            )
        s_text = slide_texts.get(s_id, "")
        notes = get_notes(s_id, pres_id)
        alt_texts = get_slide_alt_texts(slide)
        alt_joined = "\n".join(alt_texts)
        combined_text = "\n".join([s_text, notes, alt_joined])
        for pat, label in FORBIDDEN_V5_AND_CAB_REGEXES:
            if re.search(pat, combined_text, re.IGNORECASE):
                findings.append(
                    f"[{pres_id}] Slide {idx} ({s_id}) contains forbidden string '{label}'!"
                )
        if alt_joined:
            findings.extend(
                scan_style_violations(alt_joined, f"{pres_id} Slide {idx + 1} AltText")
            )
        findings.extend(check_overlapping_textboxes(slide, pres_id, idx + 1))

    return findings


def test_v4_generalized_cuj_diagrams_exist_and_valid_16_9_jpegs():
    """Verifies that all 7 generalized v4 CUJ architecture diagrams in docs/images/v4_cuj*.jpg exist and are valid 16:9 JPEGs."""
    for fname in REQUIRED_V4_DIAGRAMS:
        path = DOCS_IMAGES_DIR / fname
        assert path.is_file(), f"Missing v4 CUJ diagram in docs/images/: {path}"
        raw = path.read_bytes()
        assert len(raw) > 50_000, f"v4 diagram too small ({len(raw)} bytes): {path}"
        assert raw[:3] == b"\xff\xd8\xff", f"Invalid JPEG SOI header: {path}"
        assert raw[-2:] == b"\xff\xd9", f"Invalid JPEG EOI footer: {path}"
        with Image.open(path) as img:
            w, h = img.size
            ratio_diff = abs((w / h) - (16 / 9)) / (16 / 9)
            assert ratio_diff < 0.03, (
                f"v4 diagram {fname} aspect ratio {w}x{h} is not 16:9"
            )


def test_v4_presentation_slide_count_and_exact_55_slide_sequence():
    """Verifies that the untouched v4 baseline presentation has 57 slides in the exact sequence on a 1440x810pt canvas."""
    assert (
        V4_NARRATIVE_PRESENTATION_ID
        and V4_NARRATIVE_PRESENTATION_ID != "<V4_PRES_ID>"
    ), "V4_NARRATIVE_PRESENTATION_ID must be set to the cloned v4 presentation ID"
    ast = get_presentation_ast(V4_NARRATIVE_PRESENTATION_ID)
    assert ast.get("title") == V4_EXPECTED_TITLE
    canvas_w, canvas_h = get_canvas_size_pt(ast)
    assert (round(canvas_w, 1), round(canvas_h, 1)) == (1440.0, 810.0)
    slides = ast.get("slides", [])
    assert len(slides) == len(V4_EXPECTED_SLIDE_ORDER), (
        f"Expected {len(V4_EXPECTED_SLIDE_ORDER)} slides in v4 presentation, got {len(slides)}"
    )
    slide_ids = [s.get("objectId") for s in slides]
    assert slide_ids == V4_EXPECTED_SLIDE_ORDER


def test_v4_deleted_and_skipped_slides_removed():
    """Verifies that all 18 redundant/skipped/broken/consolidated source slides are deleted and 0 slides are skipped."""
    ast = get_presentation_ast(V4_NARRATIVE_PRESENTATION_ID)
    slides = ast.get("slides", [])
    slide_ids = {s.get("objectId") for s in slides}
    assert V4_FORBIDDEN_SLIDE_IDS.isdisjoint(slide_ids)
    for idx, s in enumerate(slides):
        assert not s.get("slideProperties", {}).get("isSkipped"), (
            f"Slide {idx} ({s.get('objectId')}) is marked isSkipped=True"
        )


def test_v4_zero_demo_leaks_and_zero_forbidden_strings():
    """Verifies zero occurrences of demo-specific or forbidden strings across all v4 slides and speaker notes."""
    ast = get_presentation_ast(V4_NARRATIVE_PRESENTATION_ID)
    slide_texts = get_slide_text(V4_NARRATIVE_PRESENTATION_ID)
    forbidden_patterns = [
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
        r"\bnokia\b",
        r"\bcursor\b",
        r"governace",
        r"\blorem\b",
        r"\bipsum\b",
        r"\bdoler\b",
        r"\bamit\b",
        r"keep these",
        r"optional slide",
        r"workstation-cmek",
        r"verify_gateway\.py",
        r"verify_agent_engine\.go",
        r"golden_eval_dataset\.json",
        r"x-governed-by",
        r"elysco",
    ]
    for idx, slide in enumerate(ast.get("slides", [])):
        s_id = slide["objectId"]
        if s_id in V4_USER_ADDED_SLIDE_IDS:
            continue
        combined = (
            slide_texts.get(s_id, "")
            + "\n"
            + get_notes(s_id, V4_NARRATIVE_PRESENTATION_ID)
        )
        for pat in forbidden_patterns:
            assert not re.search(pat, combined, re.IGNORECASE), (
                f"Slide {idx} ({s_id}) contains forbidden pattern '{pat}'"
            )


def test_v4_cuj_slides_have_styled_containers_diagrams_and_concise_callouts():
    """Verifies all 8 two-column diagram slides in v4 have right-column diagrams, styled cards, and 4 concise left callouts."""
    ast = get_presentation_ast(V4_NARRATIVE_PRESENTATION_ID)
    slides = ast.get("slides", [])
    for idx in V4_CUJ_IMAGE_SLIDE_INDICES:
        slide = slides[idx]
        s_id = slide["objectId"]
        els = slide.get("pageElements", [])
        images = [el for el in els if "image" in el]
        assert images, f"Slide {idx} ({s_id}) missing embedded CUJ diagram image"
        img_bbox = get_element_bbox_pt(images[0])
        assert img_bbox is not None
        assert img_bbox[0] >= 580.0 and img_bbox[2] >= 500.0, (
            f"Slide {idx} ({s_id}) diagram bbox {img_bbox} does not sit cleanly in right column"
        )
        cards = [
            el
            for el in els
            if "shape" in el
            and el["shape"].get("shapeType")
            in ("ROUND_RECTANGLE", "RECTANGLE", "ELLIPSE")
        ]
        assert len(cards) >= 8, (
            f"Slide {idx} ({s_id}) expected >= 8 card/badge shapes, found {len(cards)}"
        )
        left_callouts = []
        for oid, el, bbox in collect_elements_with_world_bbox(els):
            if "shape" in el and bbox:
                txt = get_shape_text(el)
                if (
                    txt
                    and txt not in {"01", "02", "03", "04"}
                    and 180.0 <= bbox[1] <= 700.0
                    and bbox[0] < 500.0
                ):
                    left_callouts.append((oid, txt))
        assert len(left_callouts) == 4, (
            f"Slide {idx} ({s_id}) expected 4 left callouts, found {len(left_callouts)}"
        )
        for cid, ctxt in left_callouts:
            cw = count_words(ctxt)
            assert 1 <= cw <= 8, (
                f"Slide {idx} ({s_id}) callout {cid} has {cw} words (expected <= 8): {ctxt!r}"
            )
            assert not ctxt.endswith("."), (
                f"Slide {idx} ({s_id}) callout {cid} ends with a period: {ctxt!r}"
            )


def test_v4_new_and_remediated_slides_coverage():
    """Verifies that all new blank slides, remediated App Hub slide, and consolidated stats/product blurbs are present in v4."""
    slide_texts = get_slide_text(V4_NARRATIVE_PRESENTATION_ID)
    full_text = "\n".join(slide_texts.values())

    for required_phrase in [
        "$15.7T",
        "52%",
        "Customer Zero",
        "From lab to launch",
        "9 of the top 10",
        "Application Design Center",
        "Google Antigravity",
        "Cloud Workstations",
        "Developer Connect",
        "Artifact Registry",
        "Assured Open Source Software",
        "Key Takeaways: Sovereign Velocity & Provenance",
        "Why to Embrace Agentic AI in SDLC?",
        "Agent Runtime",
        "Agent Sandbox",
        "Cloud Deploy & Binary Authorization",
        "DORA Metric Alignment",
        "Secure Deploy Key Takeaways",
        "App Hub: Application-Centric Topology & Ownership",
        "Security Command Center",
        "Built-in SPIFFE Agent Identity",
        "Agent Gateway",
        "Model Armor",
        "OTel Telemetry Router & Autoraters",
        "Key Takeaways: Visibility, governance, proactive defense",
        "Unified Agentic SDLC Synthesis",
        "Enterprise Agentic Governance Adoption Roadmap",
        "Executive Q&A & Architectural Discussion",
    ]:
        assert required_phrase in full_text, (
            f"Missing required phrase '{required_phrase}' in v4 presentation"
        )


def test_v4_zero_overlapping_textboxes_and_canvas_bounds():
    """Verifies zero overlapping non-empty textboxes across all slides in the v4 presentation."""
    ast = get_presentation_ast(V4_NARRATIVE_PRESENTATION_ID)
    overlaps: list[str] = []
    for idx, slide in enumerate(ast.get("slides", []), start=1):
        overlaps.extend(
            check_overlapping_textboxes(
                slide, V4_NARRATIVE_PRESENTATION_ID, idx
            )
        )
    assert not overlaps, "Overlapping textboxes found in v4 deck:\n" + "\n".join(
        overlaps
    )


def test_v4_speaker_notes_and_writing_style_compliance():
    """Runs the full adversarial audit on the v4 baseline presentation and asserts zero findings."""
    findings = audit_v4_presentation(V4_NARRATIVE_PRESENTATION_ID, verbose=False)
    assert not findings, "v4 presentation audit failed:\n" + "\n".join(findings)


def test_v4_exported_thumbnails_exist_and_valid_pngs():
    """Verifies that all 55 exported PNG thumbnails /tmp/v4_narrative_slide_0..54.png exist and are valid."""
    for idx in range(55):
        png_path = Path(f"/tmp/v4_narrative_slide_{idx}.png")
        assert png_path.is_file(), (
            f"Missing exported v4 slide thumbnail: {png_path}"
        )
        raw = png_path.read_bytes()
        assert len(raw) > 15_000, (
            f"v4 thumbnail too small ({len(raw)} bytes): {png_path}"
        )
        assert raw[:8] == b"\x89PNG\r\n\x1a\n", (
            f"Invalid PNG header: {png_path}"
        )
        with Image.open(png_path) as img:
            w, h = img.size
            assert w >= 800 and h >= 450, (
                f"Unexpected thumbnail dimensions {w}x{h} for {png_path}"
            )


def test_v5_cuj7_optimize_diagram_exists_and_valid_16_9_jpeg():
    """Verifies that docs/images/v5_cuj7_optimize.jpg exists and is a valid 16:9 JPEG > 50,000 bytes."""
    for fname in REQUIRED_V5_DIAGRAMS:
        path = DOCS_IMAGES_DIR / fname
        assert path.is_file(), f"Missing v5 Optimize CUJ 7 diagram: {path}"
        raw = path.read_bytes()
        assert len(raw) > 50_000, f"v5 diagram too small ({len(raw)} bytes): {path}"
        assert raw[:3] == b"\xff\xd8\xff", f"Invalid JPEG SOI header: {path}"
        assert raw[-2:] == b"\xff\xd9", f"Invalid JPEG EOI footer: {path}"
        with Image.open(path) as img:
            w, h = img.size
            ratio_diff = abs((w / h) - (16 / 9)) / (16 / 9)
            assert ratio_diff < 0.03, (
                f"v5 diagram {fname} aspect ratio {w}x{h} is not 16:9"
            )


def test_v5_presentation_slide_count_and_exact_64_slide_sequence():
    """Verifies that the v5 presentation has 64 slides in the exact unified 4-stage order on a 1440x810pt canvas."""
    assert (
        V5_NARRATIVE_PRESENTATION_ID
        and V5_NARRATIVE_PRESENTATION_ID != "<V5_PRES_ID>"
    ), "V5_NARRATIVE_PRESENTATION_ID must be set to the cloned v5 presentation ID"
    ast = get_presentation_ast(V5_NARRATIVE_PRESENTATION_ID)
    assert ast.get("title") == V5_EXPECTED_TITLE
    canvas_w, canvas_h = get_canvas_size_pt(ast)
    assert (round(canvas_w, 1), round(canvas_h, 1)) == (1440.0, 810.0)
    slides = ast.get("slides", [])
    assert len(slides) == 64, (
        f"Expected 64 slides in v5 presentation, got {len(slides)}"
    )
    slide_ids = [s.get("objectId") for s in slides]
    assert slide_ids == V5_EXPECTED_SLIDE_ORDER


def test_v5_zero_skipped_slides_and_zero_forbidden_strings():
    """Verifies zero skipped slides and zero occurrences of all 27 forbidden/demo strings across slide text, notes, and alt_texts in v5 and CAB Keynote."""
    for pres_id in (V5_NARRATIVE_PRESENTATION_ID, CAB_KEYNOTE_PRESENTATION_ID):
        ast = get_presentation_ast(pres_id)
        slide_texts = get_slide_text(pres_id)
        for idx, slide in enumerate(ast.get("slides", [])):
            s_id = slide["objectId"]
            assert not slide.get("slideProperties", {}).get("isSkipped"), (
                f"[{pres_id}] Slide {idx} ({s_id}) is marked isSkipped=True"
            )
            alt_texts = get_slide_alt_texts(slide)
            combined = "\n".join([
                slide_texts.get(s_id, ""),
                get_notes(s_id, pres_id),
                "\n".join(alt_texts),
            ])
            for pat, label in FORBIDDEN_V5_AND_CAB_REGEXES:
                assert not re.search(pat, combined, re.IGNORECASE), (
                    f"[{pres_id}] Slide {idx} ({s_id}) contains forbidden pattern '{label}' ({pat})"
                )


def test_v5_preserves_and_remediates_user_v4_additions():
    """Verifies that the user's v4 additions on Slide 07 (expanded full-stack context notes), Slide 08 (CNCF), and Slide 11 (DORA Trust Split statistics) remain intact and style-compliant in v5."""
    slide_texts = get_slide_text(V5_NARRATIVE_PRESENTATION_ID)

    # 1. Slide 07 (h504fb189ea1ab80_1_20422): expanded full-stack context speaker notes
    s07_notes = get_notes("h504fb189ea1ab80_1_20422", V5_NARRATIVE_PRESENTATION_ID)
    for required_s07_phrase in [
        "because we provide a complete stack.",
        "With this stack, comes context across that entire stack.",
        "We can get signals from multiple sources that some may only see as a slice.",
    ]:
        assert required_s07_phrase in s07_notes, (
            f"Slide 07 speaker notes missing user full-stack context phrase: {required_s07_phrase!r}"
        )

    # 2. Slide 08 (h5abbd8925724a286_0_947): Openness and Standards remediated CNCF + OneMCP/SKILLS.md
    s08_text = slide_texts["h5abbd8925724a286_0_947"]
    for required_s08_phrase in [
        "Openness and Standards",
        "CNCF (Cloud Computing Foundation)",
        "OneMCP",
        "75+",
        "SKILLS.md",
        "98+",
        "A2A",
        "AGENTS.md",
    ]:
        assert required_s08_phrase in s08_text, (
            f"Slide 08 missing required openness phrase: {required_s08_phrase!r}"
        )
    assert not re.search(r"\bnative\b", s08_text, re.IGNORECASE), (
        "Slide 08 still contains un-remediated 'native' token"
    )

    # 3. Slide 11 (h5abbd8925724a286_0_0): Our Hypothesis + DORA Trust Split statistics
    s11_text = slide_texts["h5abbd8925724a286_0_0"]
    assert "Our Hypothesis" in s11_text
    assert "Uneven trust slows AI adoption" in s11_text
    s11_notes = get_notes("h5abbd8925724a286_0_0", V5_NARRATIVE_PRESENTATION_ID)
    for dora_stat in ["76%", "90%", "89%", "24%", "30%", "4%", "20%", "23%", "7%"]:
        assert dora_stat in s11_notes, (
            f"Slide 11 speaker notes missing DORA Trust Split statistic '{dora_stat}'"
        )
    assert not scan_style_violations(s11_notes, "v5 Slide 11 Notes")


def test_v5_cuj_slides_have_styled_containers_diagrams_and_concise_callouts():
    """Verifies all 9 two-column diagram slides in v5 (including CUJ 7 Optimize) have right-column diagrams, styled cards, and 4 concise left callouts."""
    ast = get_presentation_ast(V5_NARRATIVE_PRESENTATION_ID)
    slides = ast.get("slides", [])
    for idx in V5_CUJ_IMAGE_SLIDE_INDICES:
        slide = slides[idx]
        s_id = slide["objectId"]
        els = slide.get("pageElements", [])
        images = [el for el in els if "image" in el]
        assert images, f"Slide {idx} ({s_id}) missing embedded CUJ diagram image"
        img_bbox = get_element_bbox_pt(images[0])
        assert img_bbox is not None
        assert img_bbox[0] >= 580.0 and img_bbox[2] >= 500.0, (
            f"Slide {idx} ({s_id}) diagram bbox {img_bbox} does not sit cleanly in right column"
        )
        cards = [
            el
            for el in els
            if "shape" in el
            and el["shape"].get("shapeType")
            in ("ROUND_RECTANGLE", "RECTANGLE", "ELLIPSE")
        ]
        assert len(cards) >= 8, (
            f"Slide {idx} ({s_id}) expected >= 8 card/badge shapes, found {len(cards)}"
        )
        left_callouts = []
        for oid, el, bbox in collect_elements_with_world_bbox(els):
            if "shape" in el and bbox:
                txt = get_shape_text(el)
                if (
                    txt
                    and txt not in {"01", "02", "03", "04"}
                    and 180.0 <= bbox[1] <= 700.0
                    and bbox[0] < 500.0
                ):
                    left_callouts.append((oid, txt))
        assert len(left_callouts) == 4, (
            f"Slide {idx} ({s_id}) expected 4 left callouts, found {len(left_callouts)}"
        )
        for cid, ctxt in left_callouts:
            cw = count_words(ctxt)
            assert 1 <= cw <= 8, (
                f"Slide {idx} ({s_id}) callout {cid} has {cw} words (expected <= 8): {ctxt!r}"
            )
            assert not ctxt.endswith("."), (
                f"Slide {idx} ({s_id}) callout {cid} ends with a period: {ctxt!r}"
            )


REQUIRED_37_SPEC_ITEMS_REGEXES: list[tuple[str, str]] = [
    ("Model Router", r"model router"),
    ("Token Manager", r"token manager"),
    ("EDoS financial circuit breakers", r"\bedos\b|financial circuit breaker"),
    ("Agent Simulation", r"agent simulation"),
    ("AutoRaters", r"autorater"),
    ("App Optimize / Flexible Savings Plan", r"app optimize|flexible savings plan"),
    ("Dynamic Shared Quotas", r"dynamic shared quota"),
    ("Online Trust Clustering", r"online trust clustering|trust clustering"),
    ("Key Takeaways: Cost, Tokenomics & Quality Flywheel", r"Key Takeaways: Cost, Tokenomics & Quality Flywheel"),
    ("Old Way vs. New Way with Cloud Foundations", r"Old Way vs\. New Way"),
    ("43.2M monthly GitHub PRs", r"43\.2M"),
    ("75% AI-generated code at Google", r"75%\s*(?:of\s+new\s+code|AI-generated|AI code)"),
    ("95% pilot failure rate (MIT)", r"95%"),
    ("40%+ cancellation risk (Gartner)", r"40%\+"),
    ("19 to 7 step brownfield onboarding", r"\b19\b[^\n]{0,40}\b7\b"),
    ("75+ OneMCP tools", r"75\+"),
    ("98+ public skills", r"98\+"),
    ("5.5M+ active developers", r"5\.5M\+"),
    ("560K+ active agent projects", r"560K\+"),
    ("+49% MoM on Cloud Run", r"49%"),
    ("84% maintenance toil", r"84%"),
    ("89% automated resolution rate (Waze/PANW)", r"89%[^\n]{0,60}(?:resolution|automated|Waze|Palo Alto)"),
    ("50%-90% faster RCA", r"50%[^\n]{0,20}90%"),
    ("12K+ internal SRE/support DAUs", r"12K\+"),
    ("90% ticket redirection target", r"90%[^\n]{0,40}ticket"),
    ("88,000+ SCC organizations", r"88,000\+|88K\+"),
    ("3x Model Armor YTD", r"\b3x\b"),
    ("400B tokens daily", r"400B"),
    (">90% faster SOC threat mitigation", r">90%|90%[^\n]{0,40}SOC"),
    ("280+ services regional boundaries", r"280\+"),
    ("35% to 15% quota friction", r"35%[^\n]{0,30}15%"),
    ("27% to 0.7% token abuse", r"27%[^\n]{0,30}0\.7%"),
    ("Roadmap: Model-agnostic Agent Platform everywhere", r"model-agnostic[^\n]{0,40}everywhere|Agent Platform everywhere"),
    ("Roadmap: Zero-SPOF regional resilience", r"Zero-SPOF"),
    ("Roadmap: Autonomous Cloud Operator & AI Console", r"AI-First Console|90%[^\n]{0,40}ticket"),
    ("Roadmap: Web-platform simplicity on hyperscale", r"Web-platform simplicity|EasyGCP"),
    ("CodeMender", r"CodeMender"),
]


def test_v5_four_stage_architecture_and_new_slides_coverage():
    """Verifies Segment 1, 2, 3, and 4 slide membership and ordering in v5, 4-dimension Old Way vs. New Way, Segment 4 Optimize capabilities, and 2027 Roadmap Pillars."""
    ast = get_presentation_ast(V5_NARRATIVE_PRESENTATION_ID)
    slide_ids = [s["objectId"] for s in ast.get("slides", [])]
    slide_texts = get_slide_text(V5_NARRATIVE_PRESENTATION_ID)

    # 1. Old Way vs. New Way at index 12 (immediately after Our Hypothesis at index 11)
    assert slide_ids[11] == "h5abbd8925724a286_0_0"
    assert slide_ids[12] == "v5_slide_old_vs_new"
    old_vs_new_txt = slide_texts["v5_slide_old_vs_new"]
    assert "Old Way vs. New Way with Cloud Foundations" in old_vs_new_txt
    for dim in [
        "Innovation Velocity",
        "Autonomous Operations",
        "Security & Scalability",
        "Cost & Quality",
        "Old Way",
        "New Way",
    ]:
        assert dim in old_vs_new_txt, (
            f"v5_slide_old_vs_new missing required 4-dimension phrase '{dim}'"
        )

    # 2. Exact Segment 1 (Build, indices 22..33), Segment 2 (Operate, indices 34..41),
    #    Segment 3 (Secure & Scale, indices 42..49), and Segment 4 (Optimize, indices 50..55) membership
    expected_seg1_build = [
        "h57c6b61f997b5f7c_1_5406",
        "h504fb189ea1ab80_1_13430",
        "h504fb189ea1ab80_1_7890",
        "h57c6b61f997b5f7c_1_6246",
        "h57c6b61f997b5f7c_1_6242",
        "h504fb189ea1ab80_1_11029",
        "v4_slide_cloud_deploy_binauthz",
        "h504fb189ea1ab80_1_27414",
        "slide_1790873605654190256_187",
        "slide_1790873605654253026_205",
        "slide_1790873605654320246_284",
        "v4_slide_build_takeaways",
    ]
    expected_seg2_operate = [
        "h57c6b61f997b5f7c_1_5414",
        "h504fb189ea1ab80_1_5441",
        "h504fb189ea1ab80_1_5459",
        "h504fb189ea1ab80_1_13681",
        "h504fb189ea1ab80_1_3746",
        "slide_1790873605654359206_302",
        "slide_1790873605654546437_438",
        "h57c6b61f997b5f7c_1_6250",
    ]
    expected_seg3_secure_scale = [
        "h57c6b61f997b5f7c_1_5410",
        "h504fb189ea1ab80_1_24978",
        "h504fb189ea1ab80_1_25185",
        "h504fb189ea1ab80_1_25198",
        "h504fb189ea1ab80_1_24921",
        "slide_1790873605654390596_320",
        "slide_1790873605654469326_399",
        "v4_slide_deploy_takeaways",
    ]
    assert slide_ids[22:34] == expected_seg1_build, (
        f"Segment 1 (Build) slide membership mismatch: {slide_ids[22:34]}"
    )
    assert slide_ids[34:42] == expected_seg2_operate, (
        f"Segment 2 (Operate) slide membership mismatch: {slide_ids[34:42]}"
    )
    assert slide_ids[42:50] == expected_seg3_secure_scale, (
        f"Segment 3 (Secure & Scale) slide membership mismatch: {slide_ids[42:50]}"
    )
    assert slide_ids[50] == "v5_slide_optimize_divider"
    assert slide_ids[54] == "v5_slide_cuj7_optimize"
    assert slide_ids[55] == "v5_slide_optimize_takeaways"

    # 3. Verify Key Takeaways titles across all 4 segments
    assert "Key Takeaways: Sovereign Velocity & Provenance" in slide_texts["v4_slide_build_takeaways"]
    assert "Key Takeaways: Visibility, governance, proactive defense" in slide_texts["h57c6b61f997b5f7c_1_6250"]
    assert "Key Takeaways: Progressive Delivery & Trust" in slide_texts["v4_slide_deploy_takeaways"]
    assert "Key Takeaways: Cost, Tokenomics & Quality Flywheel" in slide_texts["v5_slide_optimize_takeaways"]

    # 4. Verify Segment 4 Optimize on-slide coverage (indices 50..55)
    seg4_text = "\n".join(slide_texts[sid] for sid in slide_ids[50:56])
    for opt_term in [
        "Optimize",
        "Model Router",
        "Gemini",
        "Gemma",
        "Mistral",
        "Token Manager",
        "App Optimize",
        "Flexible Savings Plan",
        "EDoS",
        "Dynamic Shared Quotas",
        "35%",
        "15%",
        "Online Trust Clustering",
        "27%",
        "0.7%",
        "Evaluation Services",
        "Agent Simulation",
        "AutoRaters",
        "CUJ 7: Continuous Quality Flywheel, Model Routing & Financial Guardrails",
        "Key Takeaways: Cost, Tokenomics & Quality Flywheel",
    ]:
        assert re.search(re.escape(opt_term), seg4_text, re.IGNORECASE), (
            f"Segment 4 (Optimize) slides missing required term '{opt_term}'"
        )

    # 5. Verify Slide 61 (v4_slide_roadmap) covers all 4 2027 Strategic Roadmap Pillars on-slide
    roadmap_txt = slide_texts["v4_slide_roadmap"]
    for pillar_pat in [
        r"Model-agnostic[^\n]{0,40}everywhere|Agent Platform everywhere",
        r"Zero-SPOF",
        r"AI-First Console",
        r"90%[^\n]{0,40}ticket",
        r"Web-platform simplicity|EasyGCP",
    ]:
        assert re.search(pillar_pat, roadmap_txt, re.IGNORECASE), (
            f"v4_slide_roadmap missing 2027 roadmap pillar pattern '{pillar_pat}'"
        )


def test_all_37_audited_spec_items_and_challenger_oracles():
    """Explicitly codifies all 37 specification items in /tmp/challenger_r6_2_audit.py and all telemetry/concept checks in /tmp/challenger_r6_1_oracle.py across both v5 and CAB Keynote."""
    v5_ast = get_presentation_ast(V5_NARRATIVE_PRESENTATION_ID)
    v5_texts = get_slide_text(V5_NARRATIVE_PRESENTATION_ID)
    v5_notes = {
        s["objectId"]: get_notes(s["objectId"], V5_NARRATIVE_PRESENTATION_ID)
        for s in v5_ast["slides"]
    }
    v5_all = "\n".join(list(v5_texts.values()) + list(v5_notes.values()))

    cab_ast = get_presentation_ast(CAB_KEYNOTE_PRESENTATION_ID)
    cab_texts = get_slide_text(CAB_KEYNOTE_PRESENTATION_ID)
    cab_notes = {
        s["objectId"]: get_notes(s["objectId"], CAB_KEYNOTE_PRESENTATION_ID)
        for s in cab_ast["slides"]
    }
    cab_all = "\n".join(list(cab_texts.values()) + list(cab_notes.values()))

    assert len(REQUIRED_37_SPEC_ITEMS_REGEXES) == 37
    missing_v5 = [
        label
        for label, pat in REQUIRED_37_SPEC_ITEMS_REGEXES
        if not re.search(pat, v5_all, re.IGNORECASE)
    ]
    missing_cab = [
        label
        for label, pat in REQUIRED_37_SPEC_ITEMS_REGEXES
        if not re.search(pat, cab_all, re.IGNORECASE)
    ]
    assert not missing_v5, (
        f"v5 presentation missing {len(missing_v5)}/37 audited spec items: {missing_v5}"
    )
    assert not missing_cab, (
        f"CAB Keynote missing {len(missing_cab)}/37 audited spec items: {missing_cab}"
    )

    # Additional +23% YoY check from /tmp/challenger_r6_1_oracle.py
    assert re.search(r"23%", v5_all, re.IGNORECASE), "v5 missing 23% YoY PR growth"
    assert re.search(r"23%", cab_all, re.IGNORECASE), "CAB Keynote missing 23% YoY PR growth"


def test_v5_zero_overlapping_textboxes_and_canvas_bounds():
    """Verifies zero overlapping non-empty textboxes across all 64 slides in the v5 presentation."""
    ast = get_presentation_ast(V5_NARRATIVE_PRESENTATION_ID)
    overlaps: list[str] = []
    for idx, slide in enumerate(ast.get("slides", []), start=1):
        overlaps.extend(
            check_overlapping_textboxes(
                slide, V5_NARRATIVE_PRESENTATION_ID, idx
            )
        )
    assert not overlaps, "Overlapping textboxes found in v5 deck:\n" + "\n".join(
        overlaps
    )


def test_v5_speaker_notes_and_writing_style_compliance():
    """Runs the full adversarial audit on the 64-slide v5 presentation and asserts zero findings."""
    findings = audit_v5_presentation(V5_NARRATIVE_PRESENTATION_ID, verbose=False)
    assert not findings, "v5 presentation audit failed:\n" + "\n".join(findings)


def test_v5_exported_thumbnails_exist_and_valid_pngs():
    """Verifies that all 64 exported PNG thumbnails /tmp/v5_narrative_slide_0..63.png exist and are valid."""
    for idx in range(64):
        png_path = Path(f"/tmp/v5_narrative_slide_{idx}.png")
        assert png_path.is_file(), (
            f"Missing exported v5 slide thumbnail: {png_path}"
        )
        raw = png_path.read_bytes()
        assert len(raw) > 15_000, (
            f"v5 thumbnail too small ({len(raw)} bytes): {png_path}"
        )
        assert raw[:8] == b"\x89PNG\r\n\x1a\n", (
            f"Invalid PNG header: {png_path}"
        )
        with Image.open(png_path) as img:
            w, h = img.size
            assert w >= 800 and h >= 450, (
                f"Unexpected thumbnail dimensions {w}x{h} for {png_path}"
            )


def test_cab_keynote_presentation_slide_count_and_exact_11_slide_sequence():
    """Verifies that the standalone CAB Opening Keynote presentation has 11 slides in exact sequence on a 1440x810pt canvas."""
    assert (
        CAB_KEYNOTE_PRESENTATION_ID
        and CAB_KEYNOTE_PRESENTATION_ID != "<CAB_KEYNOTE_PRES_ID>"
    ), "CAB_KEYNOTE_PRESENTATION_ID must be set to the cloned CAB Keynote presentation ID"
    ast = get_presentation_ast(CAB_KEYNOTE_PRESENTATION_ID)
    assert ast.get("title") == CAB_KEYNOTE_EXPECTED_TITLE
    canvas_w, canvas_h = get_canvas_size_pt(ast)
    assert (round(canvas_w, 1), round(canvas_h, 1)) == (1440.0, 810.0)
    slides = ast.get("slides", [])
    assert len(slides) == 11, (
        f"Expected 11 slides in CAB Opening Keynote presentation, got {len(slides)}"
    )
    slide_ids = [s.get("objectId") for s in slides]
    assert slide_ids == CAB_KEYNOTE_EXPECTED_SLIDE_ORDER


def test_cab_keynote_content_and_executive_story_coverage():
    """Verifies that all 11 slides (00..10) of the standalone CAB Opening Keynote implement the exact R3 slide-by-slide specification."""
    ast = get_presentation_ast(CAB_KEYNOTE_PRESENTATION_ID)
    slide_ids = [s["objectId"] for s in ast.get("slides", [])]
    slide_texts = get_slide_text(CAB_KEYNOTE_PRESENTATION_ID)
    assert len(slide_ids) == 11

    per_slide_required_patterns: list[tuple[int, list[str]]] = [
        # Slide 1 (00): Title Slide
        (0, [r"Advisory Council 2026", r"Opening Keynote"]),
        # Slide 2 (01): Why Google Cloud in the Agentic Era
        (1, [r"Why Google Cloud in the Agentic Era", r"Customer Zero", r"75%", r">90%", r"MCP", r"A2A", r"OpenTelemetry"]),
        # Slide 3 (02): The State of the Market & Our Core Thesis
        (2, [
            r"The State of the Market & Our Core Thesis",
            r"Agents are everywhere – platforms built around human operational limits are becoming obsolete",
            r"43\.2M",
            r"95%",
            r"40%\+",
            r"76%",
            r"24%",
            r"90%",
            r"84%",
        ]),
        # Slide 4 (03): The 4 Customer Priorities & Cloud Foundations Principles
        (3, [
            r"The 4 Customer Priorities & Cloud Foundations Principles",
            r"Innovation Velocity",
            r"Autonomous Operations",
            r"Security & Scalability",
            r"Cost & Quality",
        ]),
        # Slide 5 (04): Old Way vs. New Way with Cloud Foundations (4 dimensions)
        (4, [
            r"Old Way vs\. New Way with Cloud Foundations",
            r"Innovation Velocity",
            r"Autonomous Operations",
            r"Security & Scalability",
            r"Cost & Quality",
            r"Old Way",
            r"New Way",
        ]),
        # Slide 6 (05): Segment 1: Build
        (5, [
            r"Segment 1:\s*Build",
            r"OneMCP",
            r"75\+",
            r"98\+",
            r"Application Design Center",
            r"Cloud Workstations",
            r"\b19\b[^\n]{0,40}\b7\b",
            r"Outcome",
            r"Feedback|Question",
        ]),
        # Slide 7 (06): Segment 2: Operate
        (6, [
            r"Segment 2:\s*Operate",
            r"Cloud Run",
            r"5\.5M\+",
            r"560K\+",
            r"49%",
            r"Agent Runtime",
            r"Agent Sandbox",
            r"App Hub",
            r"OpenTelemetry",
            r"AutoCloud",
            r"89%",
            r"50%[^\n]{0,20}90%",
            r"Outcome",
            r"Feedback|Question",
        ]),
        # Slide 8 (07): Segment 3: Secure & Scale
        (7, [
            r"Segment 3:\s*Secure & Scale",
            r"SPIFFE",
            r"Agent Registry",
            r"500\+",
            r"Agent Gateway",
            r"Binary Authorization",
            r"Model Armor",
            r"\b3x\b",
            r"400B",
            r"CodeMender",
            r"Security Command Center",
            r"88,000\+|88K\+",
            r"Wiz",
            r"280\+",
            r"Outcome",
            r"Feedback|Question",
        ]),
        # Slide 9 (08): Segment 4: Optimize
        (8, [
            r"Segment 4:\s*Optimize",
            r"Evaluation Services",
            r"Agent Simulation",
            r"AutoRaters",
            r"Model Router",
            r"Gemma",
            r"Mistral",
            r"Token Manager",
            r"EDoS",
            r"Dynamic Shared Quotas",
            r"35%[^\n]{0,30}15%",
            r"Online Trust Clustering",
            r"27%[^\n]{0,30}0\.7%",
            r"App Optimize",
            r"Flexible Savings Plan",
            r"Outcome",
            r"Feedback|Question",
        ]),
        # Slide 10 (09): 2027 Strategic Roadmap Pillars
        (9, [
            r"2027 Strategic Roadmap Pillars",
            r"Model-agnostic[^\n]{0,40}everywhere|Agent Platform everywhere",
            r"Zero-SPOF",
            r"AI-First Console",
            r"90%[^\n]{0,40}ticket",
            r"Web-platform simplicity|EasyGCP",
        ]),
        # Slide 11 (10): 4 Priorities to Keep in Mind During the CAB
        (10, [
            r"4 Priorities to Keep in Mind During the CAB",
            r"Update the brownfield platform you have",
            r"Peace-of-mind security and governance",
            r"Shift down",
            r"Keep accuracy and SLAs high",
        ]),
    ]

    for slide_idx, patterns in per_slide_required_patterns:
        sid = slide_ids[slide_idx]
        combined_slide = slide_texts[sid] + "\n" + get_notes(sid, CAB_KEYNOTE_PRESENTATION_ID)
        for pat in patterns:
            assert re.search(pat, combined_slide, re.IGNORECASE), (
                f"CAB Keynote Slide {slide_idx + 1} ({sid}) missing required pattern '{pat}'"
            )


def test_cab_keynote_zero_overlapping_textboxes_and_canvas_bounds():
    """Verifies zero overlapping non-empty textboxes across all 11 slides in the CAB Opening Keynote."""
    ast = get_presentation_ast(CAB_KEYNOTE_PRESENTATION_ID)
    overlaps: list[str] = []
    for idx, slide in enumerate(ast.get("slides", []), start=1):
        overlaps.extend(
            check_overlapping_textboxes(
                slide, CAB_KEYNOTE_PRESENTATION_ID, idx
            )
        )
    assert not overlaps, (
        "Overlapping textboxes found in CAB Opening Keynote deck:\n"
        + "\n".join(overlaps)
    )


def test_cab_keynote_speaker_notes_and_writing_style_compliance():
    """Runs the full adversarial audit on the 11-slide CAB Opening Keynote presentation and asserts zero findings."""
    findings = audit_cab_keynote_presentation(
        CAB_KEYNOTE_PRESENTATION_ID, verbose=False
    )
    assert not findings, (
        "CAB Opening Keynote presentation audit failed:\n"
        + "\n".join(findings)
    )


def test_cab_keynote_exported_thumbnails_exist_and_valid_pngs():
    """Verifies that all 11 exported PNG thumbnails /tmp/cab_opening_slide_0..10.png exist and are valid."""
    for idx in range(11):
        png_path = Path(f"/tmp/cab_opening_slide_{idx}.png")
        assert png_path.is_file(), (
            f"Missing exported CAB Opening Keynote slide thumbnail: {png_path}"
        )
        raw = png_path.read_bytes()
        assert len(raw) > 15_000, (
            f"CAB Opening Keynote thumbnail too small ({len(raw)} bytes): {png_path}"
        )
        assert raw[:8] == b"\x89PNG\r\n\x1a\n", (
            f"Invalid PNG header: {png_path}"
        )
        with Image.open(png_path) as img:
            w, h = img.size
            assert w >= 800 and h >= 450, (
                f"Unexpected thumbnail dimensions {w}x{h} for {png_path}"
            )


def test_all_seven_protected_baseline_presentations_preserved():
    """Verifies that all 10 readable protected baseline presentations are untouched and all 11 protected IDs (including ALL_HANDS_DECK_PRES_ID) are in PROTECTED_PRES_IDS in both builder scripts."""
    import scripts.build_cab_opening_keynote as build_cab
    import scripts.build_narrative_deck_v5 as build_v5

    expected_counts = [
        (DEFAULT_V4_PRES_ID, 57),
        (OPENNESS_DECK_PRES_ID, 1),
        (CAB_SOURCE_DECK_PRES_ID, 135),
        (V4_SOURCE_PRES_ID, 67),
        (DEFAULT_V3_PRES_ID, 27),
        (UNTOUCHED_DRAFT_PRES_ID, 29),
        (UNTOUCHED_GEAP_PRES_ID, 29),
        (DEFAULT_V2_PRES_ID, 17),
        (V1_NARRATIVE_PRES_ID, 13),
        (LEGACY_TECH_PRES_ID, 11),
    ]
    for pid, exp_cnt in expected_counts:
        ast = get_presentation_ast(pid)
        slides = ast.get("slides", [])
        assert len(slides) == exp_cnt, (
            f"Protected baseline presentation {pid} expected {exp_cnt} slides, found {len(slides)}"
        )

    expected_all_11_protected_ids = {pid for pid, _ in expected_counts} | {
        ALL_HANDS_DECK_PRES_ID
    }
    assert len(expected_all_11_protected_ids) == 11
    assert expected_all_11_protected_ids.issubset(
        set(build_v5.PROTECTED_PRES_IDS)
    ), (
        "scripts/build_narrative_deck_v5.py PROTECTED_PRES_IDS missing IDs: "
        f"{expected_all_11_protected_ids - set(build_v5.PROTECTED_PRES_IDS)}"
    )
    assert expected_all_11_protected_ids.issubset(
        set(build_cab.PROTECTED_PRES_IDS)
    ), (
        "scripts/build_cab_opening_keynote.py PROTECTED_PRES_IDS missing IDs: "
        f"{expected_all_11_protected_ids - set(build_cab.PROTECTED_PRES_IDS)}"
    )
    assert V5_NARRATIVE_PRESENTATION_ID not in build_v5.PROTECTED_PRES_IDS
    assert CAB_KEYNOTE_PRESENTATION_ID not in build_cab.PROTECTED_PRES_IDS


def main():
    all_findings = []
    if (
        V5_NARRATIVE_PRESENTATION_ID
        and V5_NARRATIVE_PRESENTATION_ID != "<V5_PRES_ID>"
    ):
        all_findings.extend(
            audit_v5_presentation(V5_NARRATIVE_PRESENTATION_ID, verbose=True)
        )
    else:
        all_findings.append(
            "V5_NARRATIVE_PRESENTATION_ID is not set (still '<V5_PRES_ID>')!"
        )
    if (
        CAB_KEYNOTE_PRESENTATION_ID
        and CAB_KEYNOTE_PRESENTATION_ID != "<CAB_KEYNOTE_PRES_ID>"
    ):
        all_findings.extend(
            audit_cab_keynote_presentation(
                CAB_KEYNOTE_PRESENTATION_ID, verbose=True
            )
        )
    else:
        all_findings.append(
            "CAB_KEYNOTE_PRESENTATION_ID is not set (still '<CAB_KEYNOTE_PRES_ID>')!"
        )
    if (
        V4_NARRATIVE_PRESENTATION_ID
        and V4_NARRATIVE_PRESENTATION_ID != "<V4_PRES_ID>"
    ):
        all_findings.extend(
            audit_v4_presentation(V4_NARRATIVE_PRESENTATION_ID, verbose=True)
        )
    else:
        all_findings.append(
            "V4_NARRATIVE_PRESENTATION_ID is not set (still '<V4_PRES_ID>')!"
        )
    if (
        V3_NARRATIVE_PRESENTATION_ID
        and V3_NARRATIVE_PRESENTATION_ID != "<V3_PRES_ID>"
    ):
        all_findings.extend(
            audit_v3_presentation(V3_NARRATIVE_PRESENTATION_ID, verbose=True)
        )
    else:
        all_findings.append(
            "V3_NARRATIVE_PRESENTATION_ID is not set (still '<V3_PRES_ID>')!"
        )
    if (
        V2_NARRATIVE_PRESENTATION_ID
        and V2_NARRATIVE_PRESENTATION_ID != "<V2_PRES_ID>"
    ):
        all_findings.extend(
            audit_v2_presentation(V2_NARRATIVE_PRESENTATION_ID, verbose=True)
        )
    else:
        all_findings.append(
            "V2_NARRATIVE_PRESENTATION_ID is not set (still '<V2_PRES_ID>')!"
        )
    if V1_NARRATIVE_PRES_ID:
        all_findings.extend(
            audit_presentation(
                V1_NARRATIVE_PRES_ID,
                expected_slides=13,
                min_qa=2,
                max_qa=3,
                check_geometry_and_images=True,
                verbose=True,
            )
        )
    all_findings.extend(
        audit_presentation(
            LEGACY_PRES_ID,
            expected_slides=11,
            min_qa=1,
            max_qa=3,
            check_geometry_and_images=False,
            verbose=True,
        )
    )
    print("\n" + "=" * 50)
    print(f"TOTAL FINDINGS / VIOLATIONS: {len(all_findings)}")
    for f in all_findings:
        print(f" - {f}")
    if all_findings:
        sys.exit(1)


if __name__ == "__main__":
    main()
