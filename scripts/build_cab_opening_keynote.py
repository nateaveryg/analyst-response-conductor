#!/usr/bin/env python3
"""Builds the standalone 11-slide Cloudstyle CAB Opening Keynote presentation in Google Slides.

Cloned from: 1T3X65fNWK5k1M80sKseVBKnreyt2ZXdzvQnecUZ-eso (retaining Title Slide h57c6b61f997b5f7c_1_243
             and Cloudstyle CUSTOM_1_2 master, deleting the remaining 56 slides, and adding 10 blank
             Cloudstyle slides cab_slide_02..cab_slide_11)
Title: "Cloud Foundations Advisory Council 2026: Opening Keynote – From Agent Velocity to Autonomous Cloud Operations"
Canvas: 1440.0 x 810.0 PT (18,288,000 x 10,287,000 EMU, 16:9 widescreen)

Slide Sequence (11 slides: 00..10):
  00 (Slide 1): Title Slide – Cloud Foundations Advisory Council 2026
  01 (Slide 2): Welcome to the Cloud Foundations CAB (Chatham House / NDA, Why You Are Here, Agenda)
  02 (Slide 3): What We Heard From You: Four Top-of-Mind Themes
  03 (Slide 4): The Industry Inflection Point & DORA Trust Paradox
  04 (Slide 5): Old World vs. New World: Autonomous Cloud Operations
  05 (Slide 6): Our Thesis: Developer Choice + Shift-Down Guardrails
  06 (Slide 7): The Cloud Foundations Architecture: Four-Stage Loop (Build -> Operate -> Secure & Scale -> Optimize)
  07 (Slide 8): Spotlight: Build & Operate Foundations (CUJs 1, 2, 6)
  08 (Slide 9): Spotlight: Secure & Scale + Optimize (CUJs 3, 4A, 4B, 5, 7)
  09 (Slide 10): 2026 – 2027 Strategic Roadmap Pillars
  10 (Slide 11): 4 Priorities to Keep in Mind During the CAB
"""

import argparse
import concurrent.futures
import json
from pathlib import Path
import re
import subprocess

REPO_ROOT = Path(__file__).resolve().parent.parent
GSLIDES_BIN = "/google/bin/releases/gemini-agents-gslides/gslides"

SOURCE_V4_PRES_ID = "1T3X65fNWK5k1M80sKseVBKnreyt2ZXdzvQnecUZ-eso"
DECK_TITLE_CAB = (
    "Cloud Foundations Advisory Council 2026: "
    "Opening Keynote – From Agent Velocity to Autonomous Cloud Operations"
)
DEFAULT_CAB_PRES_ID = "1GmKl6uDWr4uT_PeHRw-xoLH9KoHyvj1zibpQaqP38fc"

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

# Cloudstyle palette
BLUE = "#4285F4"
CHARCOAL = "#202124"
BODY_TEXT = "#3C4043"
MUTED_GRAY = "#5F6368"
CARD_BG = "#F8F9FA"
CARD_BORDER = "#E8EAED"
WHITE = "#FFFFFF"

TITLE_SLIDE_ID = "h57c6b61f997b5f7c_1_243"
NEW_CAB_SLIDE_IDS = [f"cab_slide_{i:02d}" for i in range(2, 12)]
TARGET_CAB_SLIDE_ORDER = [TITLE_SLIDE_ID] + NEW_CAB_SLIDE_IDS

def _note(takeaway: str, storylines: list[str], qa_pairs: list[tuple[str, str]]) -> str:
    """Formats structured speaker notes with Main Takeaway (<=20 words), Storylines (>=3), and Anticipated Q&A (>=2)."""
    words = [w for w in takeaway.strip().split() if w]
    assert len(words) <= 20 and takeaway.endswith("."), f"Invalid takeaway ({len(words)}w): {takeaway}"
    assert len(storylines) >= 3, "Need >= 3 storylines"
    assert len(qa_pairs) >= 2, "Need >= 2 QA pairs"
    lines = [f"Main Takeaway: {takeaway}", "", "Storylines:"]
    for s in storylines:
        lines.append(f"• {s}")
    lines.append("")
    lines.append("Anticipated Q&A:")
    for q, a in qa_pairs:
        lines.append(f"• Q: {q}")
        lines.append(f"• A: {a}")
    return "\n".join(lines)


# Structured speaker notes for all 11 slides (Main Takeaway <= 20 words, 3 Storylines bullets, 2 Anticipated Q&A pairs)
SLIDE_NOTES_CAB: list[str] = [
    # Slide 1 (index 0): Title Slide
    _note(
        "Google Cloud Foundations empowers enterprises to move from inner-loop agent velocity to autonomous cloud operations.",
        [
            "Welcome to the 2026 Cloud Foundations Customer Advisory Board in Sunnyvale with Michael Bachman, Ines Envid, and Vikas Anand.",
            "Today we examine how enterprise engineering and operations leaders bridge the gap between rapid AI code generation and Day-2 reliability.",
            "Across our 11-slide executive arc, we connect Build, Operate, Secure & Scale, and Optimize into one governed platform.",
        ],
        [
            (
                "How does the CAB Opening Keynote connect to the 64-slide technical architecture blueprint?",
                "This keynote frames the strategic thesis, 22 production telemetry benchmarks, and 2027 roadmap pillars that anchor the 64-slide deep dive.",
            ),
            (
                "What role do Advisory Council members play during today's sessions?",
                "Members stress-test our 2027 roadmap priorities under Chatham House and NDA guidelines to directly shape product investments.",
            ),
        ],
    ),
    # Slide 2 (index 1): Welcome to the Cloud Foundations CAB
    _note(
        "Our Advisory Council convenes under NDA to co-design autonomous cloud foundations with candid executive feedback.",
        [
            "All sessions operate under Chatham House and NDA rules so leaders can share candid production lessons and architectural bottlenecks.",
            "You are here as Customer Zero partners and global enterprise pioneers shaping how AI agents run safely at scale.",
            "Today's agenda moves from the DORA Trust Paradox and four-stage architecture to deep-dive breakouts and roadmap roundtables.",
        ],
        [
            (
                "How will feedback from today's CAB roundtables be incorporated into the 2027 product roadmap?",
                "Product leads capture prioritized friction points from each breakout to sequence our H1 and H2 2027 engineering deliverables.",
            ),
            (
                "Can member organizations request follow-up architectural workshops on specific CUJs?",
                "Yes, our Cloud Foundations specialist teams schedule dedicated customer workshops covering Build, Operate, Secure & Scale, and Optimize.",
            ),
        ],
    ),
    # Slide 3 (index 2): What We Heard From You: Four Top-of-Mind Themes
    _note(
        "Enterprise leaders consistently highlight four urgent challenges across velocity, Day-2 toil, security, and token economics.",
        [
            "Engineering leaders see 43.2M monthly GitHub PRs (+23% YoY) and 75% AI-generated code, yet 19-step brownfield setup slows delivery.",
            "Operations and security leaders battle 84% maintenance toil, shadow agent sprawl, and multi-day Change Advisory Board review queues.",
            "FinOps and platform leaders need Model Router, Token Manager, and EDoS financial circuit breakers to stop runaway token spend.",
        ],
        [
            (
                "Why are 95% of enterprise AI pilots failing to reach production according to MIT research?",
                "Pilots focus solely on inner-loop prompt generation while ignoring Day-2 topology, security admission controls, and token FinOps.",
            ),
            (
                "How does Gartner's projection of 40%+ agentic project cancellations by 2027 relate to these four themes?",
                "Projects lacking automated evaluation gates, quota governance, and financial circuit breakers get cancelled when costs and incidents spike.",
            ),
        ],
    ),
    # Slide 4 (index 3): The Industry Inflection Point & DORA Trust Paradox
    _note(
        "AI accelerates code generation, but uneven developer trust and manual outer-loop gates create an enterprise bottleneck.",
        [
            "Industry-wide, GitHub processes 43.2M monthly pull requests (+23% YoY), and at Google 75% of new code is AI-generated.",
            "The DORA AI Capabilities Model shows 76%–90% inner-loop AI adoption (89% coding), yet only 24% trust AI a lot and 30% trust it little or not at all.",
            "Without automated outer-loop verification, 95% of enterprise AI pilots fail (MIT) and 40%+ of agentic projects face cancellation by 2027 (Gartner).",
        ],
        [
            (
                "What explains the gap between 89% coding adoption and only 24% high developer trust?",
                "Developers see AI generate plausible code quickly, but without automated sandbox testing and security attestation they must manually verify every line.",
            ),
            (
                "How does AI act as an organizational amplifier in the DORA model?",
                "AI magnifies existing strengths in high-trust automated platforms while amplifying toil, rework, and review bottlenecks in manual pipelines.",
            ),
        ],
    ),
    # Slide 5 (index 4): Old Way vs. New Way with Cloud Foundations
    _note(
        "Cloud Foundations shifts enterprises from legacy ticket toil to autonomous operations across four core dimensions.",
        [
            "In Innovation Velocity and Autonomous Operations, teams move from 19-step setup and 84% toil to 7-step ADC onboarding and 89% automated alert resolution.",
            "In Security & Scalability, enterprises move from shadow agents and global SPOF risks to 88,000+ SCC orgs, Model Armor (400B tokens/day), and >90% faster SOC mitigation.",
            "In Cost & Quality, teams replace static frontier routing and EDoS risk with Model Router, Token Manager, DSQ (35% to 15% friction), and Trust Clustering (27% to 0.7% abuse).",
        ],
        [
            (
                "How was the 89% automated alert resolution benchmark validated in production?",
                "Production deployments with Waze and Palo Alto Networks demonstrated 89% automated resolution and 50%–90% faster root-cause analysis using AutoCloud Operator.",
            ),
            (
                "How do Dynamic Shared Quotas and Online Trust Clustering improve reliability and security simultaneously?",
                "Dynamic Shared Quotas cut legitimate quota friction from 35% to 15%, while Online Trust Clustering isolates abusive token traffic from 27% down to 0.7%.",
            ),
        ],
    ),
    # Slide 6 (index 5): Our Thesis: Developer Choice + Shift-Down Guardrails
    _note(
        "Preserving open developer choice while shifting guardrails down into the platform unlocks governed enterprise velocity.",
        [
            "Developers choose their preferred IDE and framework across 5.5M+ active developers and 560K+ active agent projects (+49% MoM on Cloud Run).",
            "OneMCP (75+ managed tools) and Public Skills (98+ skills) standardize agent capabilities alongside A2A, AGENTS.md, and CNCF open standards.",
            "Application Design Center shifts compliance down, compressing brownfield onboarding from 19 steps to 7 steps across Maya, Priya, Alex, and Elena.",
        ],
        [
            (
                "What is the difference between shifting left and shifting down in Cloud Foundations?",
                "Shifting left gives developers early feedback in the IDE, while shifting down embeds IAM, VPC-SC, SBOM, and App Hub registration directly into platform templates.",
            ),
            (
                "How do OneMCP (75+ managed tools) and Public Skills (98+ skills) reduce integration toil?",
                "Teams consume pre-hardened, IAM-governed MCP servers and reusable skills rather than building custom brittle connectors for every agent project.",
            ),
        ],
    ),
    # Slide 7 (index 6): The Cloud Foundations Architecture: Four-Stage Loop
    _note(
        "A closed four-stage loop unites Build, Operate, Secure & Scale, and Optimize on Google Cloud.",
        [
            "Stage 1 Build (ADC 19 to 7 steps, Antigravity, Cloud Workstations, Wiz, SPDX 2.3 SBOM) and Stage 2 Operate (App Hub, AutoCloud Operator) establish the foundation.",
            "Stage 3 Secure & Scale enforces decoupled Cloud Deploy pipelines, Agent Sandboxes, CodeMender, Binary Authorization, Agent Gateway, and Model Armor.",
            "Stage 4 Optimize closes the flywheel with Evaluation Services (Agent Simulation, AutoRaters), Model Router, Token Manager, App Optimize, and DORA Rework Rate.",
        ],
        [
            (
                "Why is Operate positioned as Stage 2 before Secure & Scale in the v5 lifecycle?",
                "Establishing App Hub application topology, SPIFFE identity, and observability first ensures every workload scaled in Stage 3 is visible and governed from day one.",
            ),
            (
                "How does Stage 4 Optimize feed back into Stage 1 Build?",
                "Production traces, AutoRater scores, DORA Rework Rate, and App Optimize right-sizing insights automatically update Application Design Center templates.",
            ),
        ],
    ),
    # Slide 8 (index 7): Spotlight: Build & Operate Foundations
    _note(
        "Build and Operate combine 19-to-7 step onboarding with 89% automated alert resolution and 50%–90% faster RCA.",
        [
            "In Build (CUJs 1 & 2), Application Design Center cuts setup from 19 to 7 steps with OneMCP (75+ tools) and 98+ skills across 5.5M+ developers and 560K+ projects (+49% MoM).",
            "In Operate (CUJ 6), App Hub OneGraph and Security Command Center eliminate the 84% maintenance toil tax with 100% SBOM-to-owner attribution.",
            "AutoCloud Operator serves 12K+ internal SRE/support DAUs, achieving 89% automated resolution (Waze, Palo Alto Networks), 50%–90% faster RCA, and a 90% ticket redirection target.",
        ],
        [
            (
                "How does AutoCloud Operator achieve 50%–90% faster root-cause analysis during incidents?",
                "It correlates App Hub application topology, Cloud Trace OpenTelemetry spans, and recent deployment diffs under the operator's own IAM credentials.",
            ),
            (
                "What drives the 49% month-over-month growth in active agent projects on Cloud Run?",
                "Serverless container scaling paired with turnkey ADC templates, OneMCP tools, and built-in SPIFFE identity lets teams launch governed agents in minutes.",
            ),
        ],
    ),
    # Slide 9 (index 8): Spotlight: Secure & Scale + Optimize
    _note(
        "Secure & Scale and Optimize pair CodeMender, Model Armor, and 88,000+ SCC orgs with Model Router and AutoRaters.",
        [
            "In Secure & Scale (CUJs 3–5), Cloud Deploy, Agent Sandbox, Binary Authorization, and CodeMender join 88,000+ SCC/Wiz orgs across 280+ services.",
            "Model Armor has grown 3x YTD to inspect 400B tokens daily inline at the Agent Gateway, driving >90% faster SOC threat mitigation.",
            "In Optimize (CUJ 7), Model Router (Gemini, Gemma, Mistral), Token Manager (EDoS circuit breakers), App Optimize, Flexible Savings Plan, DSQ (35% to 15%), Trust Clustering (27% to 0.7%), and Evaluation Services (Agent Simulation, AutoRaters) close the loop.",
        ],
        [
            (
                "How do Model Router and Token Manager protect enterprises against Economic Denial of Sustainability (EDoS)?",
                "Model Router tiers prompts across Gemini, Gemma, and Mistral for 15x cost efficiency while Token Manager enforces hard tenant budgets and financial circuit breakers.",
            ),
            (
                "What role does CodeMender play alongside Wiz and Security Command Center?",
                "CodeMender automatically synthesizes and verifies vulnerability patches inside isolated sandboxes, accelerating SOC and AppSec remediation by >90%.",
            ),
        ],
    ),
    # Slide 10 (index 9): 2026 – 2027 Strategic Roadmap Pillars
    _note(
        "Our 2027 roadmap delivers a model-agnostic platform, Zero-SPOF resilience, an AI-First Console, and EasyGCP simplicity.",
        [
            "Pillar 1 delivers a model-agnostic Agent Platform everywhere (Vertex AI, Cloud Run, GKE) supporting Gemini, Claude, GPT, Gemma, Llama, DeepSeek, and Mistral.",
            "Pillar 2 establishes Zero-SPOF regional resilience with cell-based zoning and regionalized control planes across 280+ services.",
            "Pillar 3 scales the Autonomous Cloud Operator & AI-First Console (90% non-defect ticket redirection), while Pillar 4 brings web-platform simplicity on hyperscale foundations (EasyGCP).",
        ],
        [
            (
                "How does Pillar 1 prevent model lock-in as frontier and open-weight models evolve?",
                "Agent Gateway, Model Router, and Evaluation Services provide a uniform control plane across Gemini, Claude, GPT, Gemma, Llama, DeepSeek, and Mistral.",
            ),
            (
                "What is EasyGCP in Pillar 4 of the 2027 roadmap?",
                "EasyGCP delivers web-platform developer simplicity backed by hyperscale Google Cloud security, Zero-SPOF resilience, and automated FinOps.",
            ),
        ],
    ),
    # Slide 11 (index 10): 4 Priorities to Keep in Mind During the CAB
    _note(
        "Four guiding priorities anchor our CAB breakouts across onboarding velocity, autonomous operations, regional resilience, and tokenomics.",
        [
            "Evaluate how 19-to-7 step ADC onboarding, OneMCP (75+ tools), and 98+ public skills can accelerate your 2027 agentic roadmap.",
            "Assess where AutoCloud Operator (89% resolution, 50%–90% faster RCA) and the AI-First Console can eliminate 84% maintenance toil.",
            "Prioritize Zero-SPOF regional boundaries (280+ services), Model Armor (400B tokens/day), Model Router, Token Manager, and Evaluation Services.",
        ],
        [
            (
                "What concrete artifact should each CAB member take away from today's breakout sessions?",
                "Each member leaves with a tailored 30-60-90 day adoption sequence aligned to our four 2027 Strategic Roadmap Pillars.",
            ),
            (
                "How do we continue co-designing with the Cloud Foundations team after today's summit?",
                "CAB members join quarterly roadmap reviews and early-access design partnerships for EasyGCP, AutoCloud Operator, and Model Router.",
            ),
        ],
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
    bottom_callout: str | None = None,
) -> None:
    """Populates a slide as a 3-card Cloudstyle layout."""
    ops.append({
        "op": "set-background",
        "slide": slide_id,
        "color": WHITE,
    })
    card_h = 445.0 if bottom_callout else 460.0
    body_h = 255.0 if bottom_callout else 270.0
    for i in range(3):
        card_x = 72.0 + i * 444.0
        add_cloudstyle_card_bg(
            ops,
            slide_id=slide_id,
            card_id=f"{prefix}_card_bg_{i}",
            x=card_x,
            y=220.0,
            width=408.0,
            height=card_h,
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
        font_size=21.0,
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
            font_size=23.0,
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
            height=body_h,
            font_size=19.0,
            bold=False,
            color=BODY_TEXT,
            font_family="Google Sans Text",
        )

    if bottom_callout:
        add_styled_textbox(
            ops,
            slide_id=slide_id,
            box_id=f"{prefix}_callout",
            text=bottom_callout,
            x=72.0,
            y=682.0,
            width=1296.0,
            height=54.0,
            font_size=16.5,
            bold=True,
            color=CHARCOAL,
            font_family="Google Sans",
        )

    add_cloudstyle_footer(ops, slide_id, prefix)


def build_four_card_slide(
    ops: list[dict],
    slide_id: str,
    prefix: str,
    title: str,
    highlight_phrase: str,
    subtitle: str,
    cards: list[tuple[str, str, str | None]],
    bottom_callout: str | None = None,
) -> None:
    """Builds a 4-card Cloudstyle layout."""
    ops.append({
        "op": "set-background",
        "slide": slide_id,
        "color": WHITE,
    })
    card_xs = [72.5, 399.3, 726.5, 1056.7]
    card_h = 445.0 if bottom_callout else 460.0
    body_h = 250.0 if bottom_callout else 265.0

    for i, card_x in enumerate(card_xs):
        add_cloudstyle_card_bg(
            ops,
            slide_id=slide_id,
            card_id=f"{prefix}_card_bg_{i}",
            x=card_x,
            y=220.0,
            width=312.8,
            height=card_h,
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
            font_size=21.5,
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
            height=body_h,
            font_size=18.0,
            bold=False,
            color=BODY_TEXT,
            font_family="Google Sans Text",
        )

    if bottom_callout:
        add_styled_textbox(
            ops,
            slide_id=slide_id,
            box_id=f"{prefix}_callout",
            text=bottom_callout,
            x=72.0,
            y=682.0,
            width=1296.0,
            height=54.0,
            font_size=16.5,
            bold=True,
            color=CHARCOAL,
            font_family="Google Sans",
        )

    add_cloudstyle_footer(ops, slide_id, prefix)


def ensure_cab_slides(pres_id: str, ast: dict) -> dict:
    """Creates cab_slide_02..cab_slide_11 and deletes all cloned slides except TITLE_SLIDE_ID."""
    existing_ids = {s["objectId"] for s in ast.get("slides", [])}
    reqs = []
    for new_sid in NEW_CAB_SLIDE_IDS:
        if new_sid not in existing_ids:
            reqs.append({
                "createSlide": {
                    "objectId": new_sid,
                    "slideLayoutReference": {"layoutId": "h5abbd8925724a286_0_1057"},
                }
            })
    for s in ast.get("slides", []):
        sid = s["objectId"]
        if sid not in TARGET_CAB_SLIDE_ORDER:
            reqs.append({"deleteObject": {"objectId": sid}})
    if reqs:
        raw_path = Path("/tmp/cab_setup_slides_raw.json")
        raw_path.write_text(json.dumps({"requests": reqs}, indent=2))
        print(f"Applying {len(reqs)} slide setup requests via raw-batch...")
        run_cmd([GSLIDES_BIN, "mutate", "raw-batch", pres_id, "-f", str(raw_path)])
        ast = json.loads(run_cmd([GSLIDES_BIN, "readonly", "info", pres_id, "--json"]))
    else:
        slide_by_id = {s["objectId"]: s for s in ast.get("slides", [])}
        del_reqs = []
        for new_sid in NEW_CAB_SLIDE_IDS:
            for el in slide_by_id.get(new_sid, {}).get("pageElements", []):
                del_reqs.append({"deleteObject": {"objectId": el["objectId"]}})
        if del_reqs:
            raw_path = Path("/tmp/cab_clear_slides_raw.json")
            raw_path.write_text(json.dumps({"requests": del_reqs}, indent=2))
            run_cmd([GSLIDES_BIN, "mutate", "raw-batch", pres_id, "-f", str(raw_path)])
            ast = json.loads(run_cmd([GSLIDES_BIN, "readonly", "info", pres_id, "--json"]))
    return ast


def build_cab_batch_ops(ast: dict) -> list[dict]:
    """Constructs the complete deterministic batch operations list for the 11-slide CAB Opening Keynote."""
    slide_by_id = {s["objectId"]: s for s in ast.get("slides", [])}
    ops: list[dict] = []

    for new_sid in NEW_CAB_SLIDE_IDS:
        for el in slide_by_id.get(new_sid, {}).get("pageElements", []):
            ops.append({"op": "delete-element", "element": el["objectId"]})

    # -------------------------------------------------------------------------
    # Slide 1 (00: h57c6b61f997b5f7c_1_243) – Title Slide
    # Keep 3D artwork (h57c6b61f997b5f7c_1_246) and Google Cloud logo (h57c6b61f997b5f7c_1_245)
    # -------------------------------------------------------------------------
    kept_title_elements = {"h57c6b61f997b5f7c_1_245", "h57c6b61f997b5f7c_1_246"}
    for el in slide_by_id.get(TITLE_SLIDE_ID, {}).get("pageElements", []):
        if el["objectId"] not in kept_title_elements:
            ops.append({"op": "delete-element", "element": el["objectId"]})

    add_styled_textbox(
        ops,
        slide_id=TITLE_SLIDE_ID,
        box_id="cab_s01_title",
        text="Cloud Foundations\nAdvisory Council 2026",
        x=72.0,
        y=110.0,
        width=640.0,
        height=240.0,
        font_size=50.0,
        bold=True,
        color=CHARCOAL,
        font_family="Google Sans",
        highlight_phrase="Cloud Foundations",
        highlight_color=BLUE,
    )
    add_styled_textbox(
        ops,
        slide_id=TITLE_SLIDE_ID,
        box_id="cab_s01_sub",
        text="Opening Keynote: From Agent Velocity to Autonomous Cloud Operations\nMichael Bachman, Ines Envid & Vikas Anand | Sunnyvale, CA | October 2026",
        x=72.0,
        y=415.0,
        width=640.0,
        height=140.0,
        font_size=22.0,
        bold=False,
        color=MUTED_GRAY,
        font_family="Google Sans",
    )

    # -------------------------------------------------------------------------
    # Slide 2 (01: cab_slide_02) – Why Google Cloud in the Agentic Era
    # -------------------------------------------------------------------------
    build_three_card_slide(
        ops,
        slide_id="cab_slide_02",
        prefix="cab_s02",
        title="Why Google Cloud in the Agentic Era",
        highlight_phrase="Agentic Era",
        subtitle="Mission statement, Customer Zero scale (75% AI-generated code, >90% faster SOC mitigation), full-stack co-design, and openness",
        cards=[
            (
                "1. Customer Zero Scale",
                "Proven at Google scale: 75% of new code is AI-generated and our SOC achieves >90% faster threat mitigation across planet-scale infrastructure.",
            ),
            (
                "2. Full-Stack Co-Design",
                "Co-designed from custom TPUs and AI Hypercomputer up through Gemini models, Vertex AI, and Cloud Foundations for end-to-end context.",
            ),
            (
                "3. Openness by Design",
                "Built on open standards: MCP & OneMCP (75+ tools), A2A multi-agent interoperability, OpenTelemetry tracing, SKILLS.md (98+ skills), and CNCF.",
            ),
        ],
        bottom_callout="Chatham House & NDA Forum | Executive Hosts: Michael Bachman, Ines Envid, and Vikas Anand",
    )

    # -------------------------------------------------------------------------
    # Slide 3 (02: cab_slide_03) – The State of the Market & Our Core Thesis
    # -------------------------------------------------------------------------
    build_three_card_slide(
        ops,
        slide_id="cab_slide_03",
        prefix="cab_s03",
        title="The State of the Market & Our Core Thesis",
        highlight_phrase="Our Core Thesis",
        subtitle="Agents are everywhere – platforms built around human operational limits are becoming obsolete",
        cards=[
            (
                "1. Market Velocity & Risk",
                "43.2M monthly GitHub PRs (+23% YoY) and 75% AI-generated code meet 95% isolated greenfield pilot failure (MIT) and 40%+ cancellation risk (Gartner).",
            ),
            (
                "2. The DORA Trust Split",
                "76%–90% of developers use AI in the inner loop (89% coding), yet only 24% trust it a lot (4% fully, 20% a lot, 30% somewhat, 23% a little, 7% not at all).",
            ),
            (
                "3. Brownfield Reality",
                "90% of enterprise value lives in existing brownfield applications where 84% of the developer week is consumed by Day-2 maintenance toil.",
            ),
        ],
        bottom_callout="Core Thesis: AI is an amplifier – without automated outer-loop verification and brownfield governance, velocity amplifies rework.",
    )

    # -------------------------------------------------------------------------
    # Slide 4 (03: cab_slide_04) – The 4 Customer Priorities & Cloud Foundations Principles
    # -------------------------------------------------------------------------
    build_four_card_slide(
        ops,
        slide_id="cab_slide_04",
        prefix="cab_s04",
        title="The 4 Customer Priorities & Cloud Foundations Principles",
        highlight_phrase="Cloud Foundations Principles",
        subtitle="What we heard from you: four foundational principles guiding every architectural investment",
        cards=[
            (
                "1. Innovation Velocity",
                "Open & brownfield-ready: preserve developer choice across any IDE and model while cutting brownfield setup from 19 steps to 7 steps.",
                "Innovation Velocity",
            ),
            (
                "2. Autonomous Operations",
                "Shift down operational toil: replace manual ticket queues and 84% maintenance toil with intent-based automation and 89% alert resolution.",
                "Autonomous Operations",
            ),
            (
                "3. Security & Scalability",
                "Built-in governance from 5 to 500+ agents: cryptographic SPIFFE identity, inline Model Armor DLP, and Zero-SPOF regional boundaries.",
                "Security & Scalability",
            ),
            (
                "4. Cost & Quality",
                "Continuous evaluation & token economics: enforce >= 0.80 groundedness with AutoRaters while governing spend via Model Router and Token Manager.",
                "Cost & Quality",
            ),
        ],
        bottom_callout="Every Cloud Foundations capability maps directly to these four customer-driven principles.",
    )

    # -------------------------------------------------------------------------
    # Slide 5 (04: cab_slide_05) – Old Way vs. New Way with Cloud Foundations
    # -------------------------------------------------------------------------
    build_four_card_slide(
        ops,
        slide_id="cab_slide_05",
        prefix="cab_s05",
        title="Old Way vs. New Way with Cloud Foundations",
        highlight_phrase="New Way with Cloud Foundations",
        subtitle="Shifting from manual ticket queues and fragmented gates to autonomous operations across four enterprise dimensions",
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
        bottom_callout="Result: 98.4% faster remediation (4 hours to 4 minutes), 100% SBOM attribution, >= 0.80 groundedness, and 15x model routing efficiency.",
    )

    # -------------------------------------------------------------------------
    # Slide 6 (05: cab_slide_06) – Segment 1: Build
    # -------------------------------------------------------------------------
    build_three_card_slide(
        ops,
        slide_id="cab_slide_06",
        prefix="cab_s06",
        title="Segment 1: Build – Sovereign Velocity & Provenance",
        highlight_phrase="Segment 1: Build",
        subtitle="Open tools, OneMCP, Application Design Center, Cloud Workstations, and Dev2Prod provenance",
        cards=[
            (
                "1. OneMCP & Public Skills",
                "Standardize inner-loop velocity with Google Antigravity, Gemini CLI, OneMCP (75+ managed tools), Public Skills (98+ skills), A2A, and AGENTS.md.",
            ),
            (
                "2. ADC & Workstations",
                "Application Design Center cuts brownfield setup from 19 steps to 7 steps inside anti-exfiltration Cloud Workstations (VPC-SC, CMEK).",
            ),
            (
                "3. Dev2Prod Provenance",
                "Developer Connect, Cloud Build, Assured OSS, Wiz, and Artifact Registry enforce SLSA Level 3 and SPDX 2.3 SBOM provenance.",
            ),
        ],
        bottom_callout="Expected Council Outcome & Feedback Question: Where can 19-to-7 step ADC templates and OneMCP remove your biggest brownfield bottlenecks?",
    )

    # -------------------------------------------------------------------------
    # Slide 7 (06: cab_slide_07) – Segment 2: Operate
    # -------------------------------------------------------------------------
    build_three_card_slide(
        ops,
        slide_id="cab_slide_07",
        prefix="cab_s07",
        title="Segment 2: Operate – Autonomous Day-2 Operations",
        highlight_phrase="Segment 2: Operate",
        subtitle="Cloud Run, Agent Runtime, Agent Sandbox, App Hub, OpenTelemetry Tracing, and AutoCloud Operator",
        cards=[
            (
                "1. Cloud Run & Runtimes",
                "5.5M+ active developers and 560K+ active agent projects (+49% MoM on Cloud Run) run on managed Agent Runtime and isolated Agent Sandbox.",
            ),
            (
                "2. App Hub & OpenTelemetry",
                "App Hub application-centric topology and OpenTelemetry (OTel) Cloud Trace eliminate 84% maintenance toil with 100% owner attribution.",
            ),
            (
                "3. AutoCloud Operator",
                "Serves 12K+ internal SRE/support DAUs, achieving 89% automated resolution (Waze, Palo Alto Networks), 50%–90% faster RCA, and 90% ticket redirection.",
            ),
        ],
        bottom_callout="Expected Council Outcome & Feedback Question: Which Day-2 incident and triage workflows should AutoCloud Operator automate next?",
    )

    # -------------------------------------------------------------------------
    # Slide 8 (07: cab_slide_08) – Segment 3: Secure & Scale
    # -------------------------------------------------------------------------
    build_three_card_slide(
        ops,
        slide_id="cab_slide_08",
        prefix="cab_s08",
        title="Segment 3: Secure & Scale – Zero-Trust Defense",
        highlight_phrase="Segment 3: Secure & Scale",
        subtitle="SPIFFE Identity, Agent Registry, Agent Gateway, Binary Authorization, Model Armor, CodeMender, and SCC + Wiz",
        cards=[
            (
                "1. Identity, Registry & Gateway",
                "Scale governance from 5 to 500+ agents with Agent Registry, built-in SPIFFE Agent Identity, Agent Gateway, and Binary Authorization.",
            ),
            (
                "2. Model Armor & CodeMender",
                "Model Armor (up 3x YTD, inspecting 400B tokens daily) and CodeMender automated vulnerability remediation protect every release track.",
            ),
            (
                "3. SCC, Wiz & Regional Scale",
                "88,000+ organizations on Security Command Center + Wiz achieve >90% faster SOC threat mitigation across 280+ regionalized services.",
            ),
        ],
        bottom_callout="Expected Council Outcome & Feedback Question: How should we prioritize SPIFFE identity, Model Armor, and CodeMender across your estate?",
    )

    # -------------------------------------------------------------------------
    # Slide 9 (08: cab_slide_09) – Segment 4: Optimize
    # -------------------------------------------------------------------------
    build_three_card_slide(
        ops,
        slide_id="cab_slide_09",
        prefix="cab_s09",
        title="Segment 4: Optimize – Cost, Tokenomics & Quality",
        highlight_phrase="Segment 4: Optimize",
        subtitle="Evaluation Services, Agent Simulation, AutoRaters, Model Router, Token Manager, EDoS protection, and App Optimize",
        cards=[
            (
                "1. Evaluation Services",
                "Multi-turn Agent Simulation and LLM-as-a-Judge AutoRaters enforce >= 0.80 groundedness alongside DORA Rework Rate telemetry.",
            ),
            (
                "2. Model Router & EDoS",
                "Model Router (Gemini, Gemma, Mistral) and Token Manager enforce EDoS financial circuit breakers while App Optimize and Flexible Savings Plan cut spend.",
            ),
            (
                "3. DSQ & Trust Clustering",
                "Dynamic Shared Quotas reduce quota friction from 35% to 15%, while Online Trust Clustering cuts token abuse from 27% to 0.7%.",
            ),
        ],
        bottom_callout="Key Takeaways: Cost, Tokenomics & Quality Flywheel – Expected Outcome & Feedback Question: What FinOps and AutoRater guardrails matter most?",
    )

    # -------------------------------------------------------------------------
    # Slide 10 (09: cab_slide_10) – 2027 Strategic Roadmap Pillars
    # -------------------------------------------------------------------------
    build_four_card_slide(
        ops,
        slide_id="cab_slide_10",
        prefix="cab_s10",
        title="2027 Strategic Roadmap Pillars",
        highlight_phrase="Strategic Roadmap Pillars",
        subtitle="Four strategic engineering investments guiding Cloud Foundations through 2027",
        cards=[
            (
                "1. Model-Agnostic Platform",
                "Model-agnostic Agent Platform everywhere (Vertex AI, Cloud Run, GKE) supporting Gemini, Claude, GPT, Gemma, Llama, DeepSeek, and Mistral.",
                "Model-Agnostic",
            ),
            (
                "2. Zero-SPOF Resilience",
                "Zero-SPOF regional resilience with cell-based zoning, blast-radius isolation, and regionalized control planes across 280+ services.",
                "Zero-SPOF",
            ),
            (
                "3. Autonomous Operator",
                "Autonomous Cloud Operator & AI-First Console scaling 12K+ internal SRE DAUs, 50%–90% faster RCA, and 90% non-defect ticket redirection.",
                "Autonomous Operator",
            ),
            (
                "4. EasyGCP Simplicity",
                "Web-platform simplicity on hyperscale foundations (EasyGCP): 19-to-7 step setup, Model Router, Token Manager, and App Optimize.",
                "EasyGCP",
            ),
        ],
        bottom_callout="Phased 30-60-90 Day Enterprise Rollout: Days 1–30 Foundation -> Days 31–60 Progressive Scale -> Days 61–90 Autonomous Optimization.",
    )

    # -------------------------------------------------------------------------
    # Slide 11 (10: cab_slide_11) – 4 Priorities to Keep in Mind During the CAB
    # -------------------------------------------------------------------------
    build_four_card_slide(
        ops,
        slide_id="cab_slide_11",
        prefix="cab_s11",
        title="4 Priorities to Keep in Mind During the CAB",
        highlight_phrase="4 Priorities",
        subtitle="Closing guidance for our breakout roundtables, roadmap prioritization, and customer co-design sessions",
        cards=[
            (
                "1. Brownfield Platform",
                "Update the brownfield platform you have: compress setup from 19 steps to 7 steps with ADC, OneMCP (75+ tools), and 98+ public skills.",
                "Brownfield",
            ),
            (
                "2. Built-In Security",
                "Peace-of-mind security and governance that follow operations: scale from 5 to 500+ agents with SPIFFE, Model Armor (400B tokens/day), and CodeMender.",
                "Security",
            ),
            (
                "3. Shift Down Toil",
                "Shift down operational toil: eliminate 84% maintenance toil with App Hub, AutoCloud Operator (89% resolution, 50%–90% faster RCA), and AI-First Console.",
                "Shift Down",
            ),
            (
                "4. Accuracy, SLAs & Spend",
                "Keep accuracy and SLAs high while controlling token and infrastructure spend: AutoRaters, Model Router, Token Manager (EDoS), DSQ, and App Optimize.",
                "Accuracy, SLAs",
            ),
        ],
        bottom_callout="Thank You | Let's co-design the future of autonomous Cloud Foundations together today.",
    )

    # -------------------------------------------------------------------------
    # Reorder all 11 slides into exact TARGET_CAB_SLIDE_ORDER (00..10)
    # -------------------------------------------------------------------------
    for sid in reversed(TARGET_CAB_SLIDE_ORDER):
        ops.append({
            "op": "reorder-slide",
            "slide": sid,
            "position": 0,
        })

    # -------------------------------------------------------------------------
    # Populate Structured Speaker Notes across all 11 slides
    # -------------------------------------------------------------------------
    for idx, sid in enumerate(TARGET_CAB_SLIDE_ORDER):
        ops.append({
            "op": "set-notes",
            "slide": sid,
            "text": SLIDE_NOTES_CAB[idx],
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
    if len(TARGET_CAB_SLIDE_ORDER) != 11:
        raise ValueError(
            f"Expected 11 target slides, got {len(TARGET_CAB_SLIDE_ORDER)}"
        )
    if len(SLIDE_NOTES_CAB) != 11:
        raise ValueError(
            f"Expected 11 slide notes, got {len(SLIDE_NOTES_CAB)}"
        )
    for idx, note in enumerate(SLIDE_NOTES_CAB):
        lines = [ln.strip() for ln in note.strip().splitlines() if ln.strip()]
        mt = next((ln[len("Main Takeaway:"):].strip() for ln in lines if ln.startswith("Main Takeaway:")), "")
        words = [w for w in re.split(r"\s+", mt) if w]
        if not mt or len(words) > 20 or not mt.endswith("."):
            raise ValueError(f"CAB Slide {idx:02d} Main Takeaway invalid ({len(words)} words): {mt!r}")
    print("Preflight verification passed with 0 violations across all 11 CAB Opening Keynote slides.")


def export_all_thumbnails(pres_id: str, ordered_slides: list[dict]) -> None:
    """Exports /tmp/cab_opening_slide_0..10.png concurrently."""
    def _export_one(args_tuple: tuple[int, str]) -> str:
        idx, sid = args_tuple
        out_png = f"/tmp/cab_opening_slide_{idx}.png"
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
    print(f"Exported all {len(tasks)} thumbnails to /tmp/cab_opening_slide_0..{len(tasks)-1}.png")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--pres-id",
        default=DEFAULT_CAB_PRES_ID,
        help="Presentation ID to mutate (pass 'NEW' to clone 1T3X65fNWK5k1M80sKseVBKnreyt2ZXdzvQnecUZ-eso)",
    )
    parser.add_argument(
        "--export-thumbnails",
        action="store_true",
        help="Export /tmp/cab_opening_slide_0..10.png after building",
    )
    parser.add_argument(
        "--thumbnails-only",
        action="store_true",
        help="Only export /tmp/cab_opening_slide_0..10.png without mutating",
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
        if len(slides_now) != 11:
            raise RuntimeError(f"Expected 11 slides, found {len(slides_now)}")
        export_all_thumbnails(pres_id, slides_now)
        return

    if not pres_id or pres_id in ("NEW", "<CAB_KEYNOTE_PRES_ID>"):
        print(f"Cloning {SOURCE_V4_PRES_ID} -> '{DECK_TITLE_CAB}'...")
        copy_out = run_cmd([
            GSLIDES_BIN,
            "mutate",
            "copy",
            SOURCE_V4_PRES_ID,
            DECK_TITLE_CAB,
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
        print(f"Cloned new CAB Opening Keynote presentation: {pres_id}")
        print(f"URL: https://docs.google.com/presentation/d/{pres_id}/edit")

    if pres_id in PROTECTED_PRES_IDS:
        raise RuntimeError(
            f"Refusing to mutate protected baseline presentation {pres_id}!"
        )

    ast = json.loads(
        run_cmd([GSLIDES_BIN, "readonly", "info", pres_id, "--json"])
    )
    ast = ensure_cab_slides(pres_id, ast)
    ops = build_cab_batch_ops(ast)
    preflight_verify(ops)

    batch_path = Path("/tmp/cab_opening_keynote_batch.json")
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
    if len(ordered_slides) != 11:
        raise RuntimeError(
            f"Expected 11 slides after batch, found {len(ordered_slides)}"
        )

    if args.export_thumbnails:
        export_all_thumbnails(pres_id, ordered_slides)

    print(f"\nSUCCESS! CAB Opening Keynote Presentation ID: {pres_id}")
    print(f"Editable URL: https://docs.google.com/presentation/d/{pres_id}/edit")


if __name__ == "__main__":
    main()
