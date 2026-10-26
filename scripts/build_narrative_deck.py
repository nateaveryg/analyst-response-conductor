#!/usr/bin/env python3
"""Builds the 13-slide RFI Conductor v3 narrative presentation in Google Slides.

Title: "Paved Roads for the Agentic Enterprise: The Build, Deploy, and Operate Story of RFI Conductor v3"
Theme: Google Enterprise Light Theme (720 x 405 pt canvas, #FFFFFF background, 4-color header bar,
       modular cards with #F8F9FA fill and #DADCE0 border, embedded 16:9 Nano Banana diagrams,
       and structured speaker notes).
"""

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import time

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS_IMAGES_DIR = REPO_ROOT / "docs" / "images"
GSLIDES_BIN = "/google/bin/releases/gemini-agents-gslides/gslides"

DECK_TITLE = "Paved Roads for the Agentic Enterprise: The Build, Deploy, and Operate Story of RFI Conductor v3"
DEFAULT_PRES_ID = "1YDpkTh54REcKUh6JF59r0_oLU2oiuwT2lAgNmNviK3s"

BLUE = "#4285F4"
RED = "#EA4335"
YELLOW = "#FBBC05"
GREEN = "#34A853"
DARK_BLUE = "#1967D2"
DARK_GREEN = "#137333"
CHARCOAL = "#202124"
BODY_TEXT = "#3C4043"
MUTED_GRAY = "#5F6368"
CARD_BG = "#F8F9FA"
CARD_BORDER = "#DADCE0"
CHIP_BLUE_BG = "#E8F0FE"
CHIP_GREEN_BG = "#E6F4EA"


def run_cmd(cmd: list[str]) -> str:
    for attempt in range(5):
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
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
        raise RuntimeError(f"Command failed: {' '.join(cmd)}\nStderr: {res.stderr}")
    raise RuntimeError(f"Command failed after retries: {' '.join(cmd)}")


def add_top_frame(ops: list[dict], slide_id: str) -> None:
    """Adds #FFFFFF background and 4-color Google top accent bar."""
    ops.append({"op": "set-background", "slide": slide_id, "color": "#FFFFFF"})
    colors = [BLUE, RED, YELLOW, GREEN]
    for i, c in enumerate(colors):
        ops.append({
            "op": "add-shape",
            "slide": slide_id,
            "shape_type": "RECTANGLE",
            "x": i * 180,
            "y": 0,
            "width": 180,
            "height": 4,
            "background_color": c,
        })


def add_slide_header(
    ops: list[dict],
    slide_id: str,
    idx: int,
    cat_badge: str,
    phase_badge: str,
    title: str,
    subtitle: str,
) -> None:
    """Adds standard non-overlapping header chips, 1-line title, and 1-line subtitle."""
    ops.append({
        "op": "add-shape",
        "slide": slide_id,
        "shape_type": "ROUND_RECTANGLE",
        "x": 30,
        "y": 10,
        "width": 245,
        "height": 20,
        "background_color": CHIP_BLUE_BG,
    })
    ops.append({
        "op": "add-textbox",
        "slide": slide_id,
        "text": cat_badge,
        "x": 36,
        "y": 11,
        "width": 233,
        "height": 18,
        "font_size": 9,
        "bold": True,
        "color": DARK_BLUE,
        "font_family": "Google Sans",
    })
    ops.append({
        "op": "add-shape",
        "slide": slide_id,
        "shape_type": "ROUND_RECTANGLE",
        "x": 510,
        "y": 10,
        "width": 180,
        "height": 20,
        "background_color": CHIP_GREEN_BG,
    })
    ops.append({
        "op": "add-textbox",
        "slide": slide_id,
        "text": phase_badge,
        "x": 515,
        "y": 11,
        "width": 170,
        "height": 18,
        "font_size": 9,
        "bold": True,
        "color": DARK_GREEN,
        "alignment": "CENTER",
        "font_family": "Google Sans",
    })
    ops.append({
        "op": "add-textbox",
        "slide": slide_id,
        "text": title,
        "x": 30,
        "y": 33,
        "width": 660,
        "height": 24,
        "font_size": 16,
        "bold": True,
        "color": CHARCOAL,
        "font_family": "Google Sans",
    })
    ops.append({
        "op": "add-textbox",
        "slide": slide_id,
        "text": subtitle,
        "x": 30,
        "y": 58,
        "width": 660,
        "height": 22,
        "font_size": 11,
        "color": MUTED_GRAY,
        "font_family": "Google Sans",
    })


def add_takeaway_banner(
    ops: list[dict], slide_id: str, idx: int, text: str, blue_style: bool = False
) -> None:
    """Adds bottom takeaway banner."""
    card_id = f"BANNER_{idx}"
    bg = CHIP_BLUE_BG if blue_style else CHIP_GREEN_BG
    border = DARK_BLUE if blue_style else GREEN
    fg = DARK_BLUE if blue_style else DARK_GREEN
    ops.append({
        "op": "add-shape",
        "slide": slide_id,
        "id": card_id,
        "shape_type": "RECTANGLE",
        "x": 30,
        "y": 356,
        "width": 660,
        "height": 34,
        "background_color": bg,
    })
    ops.append({
        "op": "style-shape",
        "element": card_id,
        "background_color": bg,
        "outline_color": border,
        "outline_weight": 1.0,
    })
    ops.append({
        "op": "add-textbox",
        "slide": slide_id,
        "text": text,
        "x": 40,
        "y": 359,
        "width": 640,
        "height": 28,
        "font_size": 11,
        "bold": True,
        "color": fg,
        "font_family": "Google Sans",
        "content_alignment": "MIDDLE",
    })


def add_bordered_card(
    ops: list[dict],
    slide_id: str,
    card_id: str,
    x: float,
    y: float,
    w: float,
    h: float,
    accent_color: str,
) -> None:
    """Adds a bordered #F8F9FA card with a 4pt colored top accent strip."""
    ops.append({
        "op": "add-shape",
        "slide": slide_id,
        "id": card_id,
        "shape_type": "RECTANGLE",
        "x": x,
        "y": y,
        "width": w,
        "height": h,
        "background_color": CARD_BG,
    })
    ops.append({
        "op": "style-shape",
        "element": card_id,
        "background_color": CARD_BG,
        "outline_color": CARD_BORDER,
        "outline_weight": 1.0,
    })
    ops.append({
        "op": "add-shape",
        "slide": slide_id,
        "shape_type": "RECTANGLE",
        "x": x,
        "y": y,
        "width": w,
        "height": 4,
        "background_color": accent_color,
    })


def add_visual_frame_left(
    ops: list[dict], slide_id: str, idx: int, caption: str, accent_color: str = BLUE
) -> None:
    """Adds left-hand visual frame (x=30, y=88, w=344, h=258) for 16:9 diagram + caption."""
    add_bordered_card(ops, slide_id, f"VIS_CARD_{idx}", 30, 88, 344, 258, accent_color)
    ops.append({
        "op": "add-textbox",
        "slide": slide_id,
        "text": caption,
        "x": 38,
        "y": 290,
        "width": 328,
        "height": 50,
        "font_size": 11,
        "color": BODY_TEXT,
        "font_family": "Google Sans",
        "line_spacing": 112,
    })


def add_right_stacked_cards(
    ops: list[dict],
    slide_id: str,
    idx: int,
    cards: list[tuple[str, str, str]],
) -> None:
    """Adds 2 or 3 non-overlapping stacked cards in right column (x=386, w=304)."""
    if len(cards) == 2:
        coords = [(88, 124), (222, 124)]
        header_h = 19
        body_offset = 25
        body_h = 93
        title_pt = 11.5
    else:
        coords = [(88, 82), (176, 82), (264, 82)]
        header_h = 18
        body_offset = 21
        body_h = 58
        title_pt = 11.5

    for c_idx, ((title, body, accent), (cy, ch)) in enumerate(zip(cards, coords)):
        if len(title) > 44:
            raise ValueError(
                f"Slide {idx} card header too long ({len(title)} chars > 44): {title!r}"
            )
        add_bordered_card(
            ops, slide_id, f"RCARD_{idx}_{c_idx}", 386, cy, 304, ch, accent
        )
        ops.append({
            "op": "add-textbox",
            "slide": slide_id,
            "text": title,
            "x": 394,
            "y": cy + 4,
            "width": 288,
            "height": header_h,
            "font_size": title_pt,
            "bold": True,
            "color": CHARCOAL,
            "font_family": "Google Sans",
        })
        ops.append({
            "op": "add-textbox",
            "slide": slide_id,
            "text": body,
            "x": 394,
            "y": cy + body_offset,
            "width": 288,
            "height": body_h,
            "font_size": 11,
            "color": BODY_TEXT,
            "font_family": "Google Sans",
            "line_spacing": 103,
        })


SLIDE_NOTES: list[str] = [
    # Slide 0
    (
        "Main Takeaway: Google Cloud empowers enterprises to build, deploy, and operate agentic software safely at machine velocity.\n\n"
        "Storylines:\n"
        "• RFI Conductor v3 serves as our production telecom analyst platform running live in project riccardo-blog-test-v1.\n"
        "• Our hardened SDLC blueprint pairs shift-left and shift-down guardrails across Build, Deploy, and Operate.\n"
        "• Uniting Google Cloud, Wiz, and GEAP delivers SLSA Level 3 provenance, NIST 800-53 controls, and 3GPP Release 18 compliance.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why do enterprises need a hardened Dev2Prod control plane beyond coding assistants?\n"
        "• A: Coding speed alone creates a deployment bottleneck unless platform, security, and runtime verification scale together.\n"
        "• Q: How do Google Cloud, Wiz, and Vertex AI Agent Engine work together in this blueprint?\n"
        "• A: Wiz and Artifact Analysis secure code and containers early, Cloud Deploy gates progressive rollouts, and Agent Engine runs governed workloads."
    ),
    # Slide 1
    (
        "Main Takeaway: Code generation speed does not equal delivery speed without deterministic deployment and security guardrails.\n\n"
        "Storylines:\n"
        "• Field research from the Boston unscripted conference shows enterprises write code at Level 3, deploy at Level 2, and govern security at Level 1.\n"
        "• Unguarded coding agents can write 2,000 lines to fix a 4-line bug, pull hallucinated packages, or lock up production database I/O.\n"
        "• Google Cloud provides paved roads where the freedom to operate comes from built-in ADC, Assured OSS, Cloud Deploy, App Hub, and Wiz guardrails.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why do regulated enterprises like banks remain stuck at Level 1 security and deployment maturity?\n"
        "• A: Their primary barrier is risk, human accountability, and Change Advisory Board coordination around maintenance and freeze windows.\n"
        "• Q: How does Google Cloud differ from repository-only playbooks like Anthropic or overlay pipelines like Harness?\n"
        "• A: Google Cloud owns the first-party runtime, identity, App Hub ownership topology, Binary Authorization admission, and Wiz security graph."
    ),
    # Slide 2
    (
        "Main Takeaway: Four enterprise personas collaborate safely when platform guardrails align developer speed with security accountability.\n\n"
        "Storylines:\n"
        "• Maya authors RFI Conductor v3 inside a private Cloud Workstation with Jetski pair programming and zero local credential friction.\n"
        "• Alex and Priya enforce shift-left and shift-down guardrails using Application Design Center, Cloud Deploy, Wiz, App Hub, and SCC Audit Manager.\n"
        "• Elena and autonomous agents operate with 100% owner traceability, grounded responses above 0.80, and zero customer PII leaks.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How are citizen builders and domain owners like Elena governed when creating applications?\n"
        "• A: Every application and agent is registered in App Hub with an accountable senior domain owner and deployed through ADC golden templates.\n"
        "• Q: How is human accountability preserved when autonomous agents write and verify software releases?\n"
        "• A: Agents operate under Crawl, Walk, and Run Change Advisory Board governance with cryptographic attestations and explicit approval gates."
    ),
    # Slide 3
    (
        "Main Takeaway: Six critical user journeys connect inner-loop coding to governed progressive delivery and continuous production operations.\n\n"
        "Storylines:\n"
        "• Phase 1 Build covers CUJ 1 sovereign inner-loop authoring on Cloud Workstations and CUJ 2 pre-artifact security scanning with Wiz and Syft SBOMs.\n"
        "• Phase 2 Deploy covers CUJ 3 decoupled multi-track Cloud Deploy pipelines with Terraform sandboxes and CUJ 4 agentic verification with Binary Authorization.\n"
        "• Phase 3 Operate covers CUJ 5 Option A Agent Gateway governance with Cloud Trace playback and CUJ 6 live App Hub, Wiz, and SCC compliance.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Can enterprises integrate third-party tools like Claude Code, Cursor, or Harness into this six-CUJ architecture?\n"
        "• A: Yes, external coding agents and pipeline orchestrators connect cleanly via Developer Connect and governed Model Context Protocol registries.\n"
        "• Q: Why split the lifecycle into six distinct Critical User Journeys across three phases?\n"
        "• A: Mapping each persona to explicit CUJs ensures no handoff gap exists between developer velocity, platform orchestration, and runtime security."
    ),
    # Slide 4
    (
        "Main Takeaway: Sovereign Cloud Workstations and ADC guardrails give developers peak inner-loop velocity without credential or package risk.\n\n"
        "Storylines:\n"
        "• Maya develops inside conductor-v3-dev-workstation on a private GKE cluster protected by CMEK, VPC Service Controls, and 3GPP Release 18 rules.\n"
        "• Application Design Center templates pre-approve Cloud SQL pgvector while Assured OSS and Artifact Registry block hallucinated or typosquatted packages.\n"
        "• Jetski accelerates inner-loop coding with 16-thread repository indexing, multi-agent task decomposition, and local go test, pytest, and Playwright checks.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How do Cloud Workstations prevent source code or credentials from leaking onto developer laptops?\n"
        "• A: Workstations disable public IP addresses, enforce private GKE endpoints inside telecom_perimeter, and keep zero personal access tokens on disk.\n"
        "• Q: How do Application Design Center and Assured OSS protect autonomous coding agents during inner-loop development?\n"
        "• A: ADC blocks agents from spinning up unapproved shadow databases, and Assured OSS restricts dependencies to vetted upstream packages."
    ),
    # Slide 5
    (
        "Main Takeaway: Shift-left Wiz scanning, deterministic SAST, and Syft SBOMs block vulnerable artifacts before reaching Artifact Registry.\n\n"
        "Storylines:\n"
        "• Commits flow through second-generation Developer Connect into Cloud Build private worker pools without storing long-lived Git tokens.\n"
        "• Because LLM vulnerability scans vary across identical runs, Priya pairs Wiz and deterministic Artifact Analysis with Gemini Code Assist and App Hub context.\n"
        "• Cloud Build enforces a 13.56 MB Flutter WASM frontend, a non-root Distroless Go 1.24 backend, and an in-pipeline Syft SPDX 2.3 SBOM.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why do security leaders require deterministic SAST and SCA alongside LLM code review agents?\n"
        "• A: Industry research shows LLM-only security scans vary in findings, latency, and cost across runs, whereas deterministic scanners provide repeatable baselines.\n"
        "• Q: How does whole-application context prevent an agent from writing 2,000 lines of code to fix a 4-line vulnerability?\n"
        "• A: Feeding App Hub topology and Gemini Code Assist context into code review scopes patches strictly to the affected module and contract."
    ),
    # Slide 6
    (
        "Main Takeaway: Decoupled Cloud Deploy pipelines and full-stack Terraform sandboxes eliminate cross-tier blast radius before production rollout.\n\n"
        "Storylines:\n"
        "• Alex separates RFI Conductor v3 into three path-isolated Cloud Deploy pipelines for the Flutter frontend, Go backend, and Vertex AI Agent Engine.\n"
        "• Layer 1 Terraform demo sandboxes provision isolated Cloud Run v2, GKE Autopilot, SLSA Level 3 Artifact Registry, and Workload Identity resources.\n"
        "• Ephemeral full-stack replicas let teams test zero-day patches, legacy Java or .NET upgrades, and SRE database index changes without locking production I/O.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why decouple the Frontend, Go Backend, and Agent Engine into three separate Cloud Deploy pipelines?\n"
        "• A: A UI style change promotes in under two minutes without resetting backend database connection pools or re-deploying reasoning engines.\n"
        "• Q: How do ephemeral full-stack replica sandboxes protect production databases from autonomous SRE bots?\n"
        "• A: Spinning up a full-stack replica via ADC and Cloud Deploy validates database index I/O impact under synthetic load before touching production."
    ),
    # Slide 7
    (
        "Main Takeaway: Automated Skaffold verification jobs and canary evaluation sandboxes prove both system health and AI grounding.\n\n"
        "Storylines:\n"
        "• Every Cloud Deploy stage and canary increment runs isolated Skaffold verifyJob containers before shifting additional production traffic.\n"
        "• Layer 2 canary evaluation runs in SANDBOX_MODE to score golden_eval_dataset.json for groundedness above 0.80 and hallucination rates below 0.05.\n"
        "• Track 2 updates Reasoning Engine IDs in place across dev 7652483831332601856, staging 313868238532378624, and prod 1423301859237429248 with 7-point gateway probes.\n\n"
        "Anticipated Q&A:\n"
        "• Q: What happens if groundedness drops below 0.80 during the 25 percent canary phase?\n"
        "• A: The Skaffold verification job exits non-zero, halting Cloud Deploy promotion and triggering an immediate canary rollback.\n"
        "• Q: Why does the pipeline update existing Reasoning Engine IDs in place rather than creating new IDs on every release?\n"
        "• A: In-place updates preserve endpoint stability, prevent orphaned microVM sprawl, and keep Agent Gateway route rules synchronized across tiers."
    ),
    # Slide 8
    (
        "Main Takeaway: Binary Authorization and Cloud Deploy policies unite cryptographic admission with human-accountable Change Advisory Board governance.\n\n"
        "Storylines:\n"
        "• SD Trust and SLSA Build Level 3 attest build provenance, Syft SPDX 2.3 SBOMs, and verification signatures at the Binary Authorization gate.\n"
        "• Regulated enterprises progress from manual ServiceNow CAB sign-offs in Crawl, to co-pilot evidence packs in Walk, to autonomous Eventarc promotion in Run.\n"
        "• Built-in Cloud Deploy freeze policies block rollouts during Black Friday, cyber holidays, network maintenance windows, and storage upgrades.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why are Change Advisory Boards still critical for enterprise software deployment?\n"
        "• A: CABs coordinate organizational scheduling across network maintenance, server patching, storage upgrades, and holiday freeze windows.\n"
        "• Q: How can an SRE team deploy an emergency zero-day hotfix during a scheduled holiday freeze window?\n"
        "• A: Authorized responders invoke an audited breakglass override on the Cloud Deploy policy while preserving Binary Authorization cryptographic checks."
    ),
    # Slide 9
    (
        "Main Takeaway: The Agent Gateway enforces inline Model Armor DLP and SPIFFE identity on every production reasoning request.\n\n"
        "Storylines:\n"
        "• Under Option A, the Go backend serves Cloud SQL pgvector CRUD locally while routing reasoning calls through conductor-v3-ingress-gateway to Engine 1423301859237429248.\n"
        "• Inline Model Armor DLP inspects prompts and completions with a 2,000-millisecond fail-closed timeout, masking SSNs, emails, and confidential partner pricing.\n"
        "• Zero-trust SPIFFE mTLS identity, .cloud.google.com egress allowlisting, and X-Governed-By loop headers prevent data exfiltration and recursive agent loops.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Why does Option A keep workspace and artifact CRUD routes on the Go Backend instead of routing everything through the Agent Gateway?\n"
        "• A: Keeping high-frequency Cloud SQL pgvector CRUD on the Go Backend minimizes latency while dedicating the Agent Gateway to model reasoning governance.\n"
        "• Q: What happens at runtime if the remote Vertex AI Reasoning Engine endpoint becomes temporarily unreachable?\n"
        "• A: The Go Backend logs the gateway error and executes a graceful fallback to embedded reasoning so analyst workflows stay available."
    ),
    # Slide 10
    (
        "Main Takeaway: Distributed trace playback and continuous Vertex AI evaluations provide glass-box accountability across every production agent trajectory.\n\n"
        "Storylines:\n"
        "• Cloud Trace and Cloud Logging propagate X-Correlation-ID across tiers to capture multi-step tool calls, retrieval chunks, and token latency.\n"
        "• Continuous Vertex AI Evaluation samples live production traffic for semantic drift, enforcing 85 percent grounding fidelity and 0.82 to 0.98 rubric confidence.\n"
        "• Expanded ASDLC telemetry supplements DORA and SPACE metrics with sandbox experiments authored, citizen-developer apps created, and active adoption rates.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How do engineering leaders measure citizen-developer ROI alongside traditional DORA and SPACE metrics?\n"
        "• A: We track experiments authored, citizen-developer agents registered in App Hub, owner traceability, and sustained production usage.\n"
        "• Q: What happens when continuous production evaluation detects semantic drift or rubric degradation?\n"
        "• A: The monitoring pipeline fires P1 breakglass alerts via verify_breakglass_alerting.py and triggers an automated Cloud Deploy rollback."
    ),
    # Slide 11
    (
        "Main Takeaway: App Hub, Wiz, and SCC Audit Manager connect live production SBOMs to accountable owners and continuous compliance.\n\n"
        "Storylines:\n"
        "• Uniting Artifact Analysis SPDX 2.3 SBOMs, Wiz cloud exposure graphs, and App Hub solves the industry gap between build-time SBOMs and running workloads.\n"
        "• When a zero-day CVE emerges, owner-enriched remediation tickets route into ServiceNow and Jira and validate patches in ephemeral ADC full-stack replicas.\n"
        "• Security Command Center Audit Manager continuously monitors live compliance across NIST 800-53, SOC 2, PCI-DSS, ISO 42001, FedRAMP, and 3GPP Release 18.\n\n"
        "Anticipated Q&A:\n"
        "• Q: How does this architecture eliminate 2:00 AM all-hands war rooms when a zero-day vulnerability is disclosed?\n"
        "• A: App Hub and Wiz immediately map the vulnerable running container digest to its exact logical application and accountable human owner.\n"
        "• Q: How do Wiz and Security Command Center Audit Manager complement each other in production operations?\n"
        "• A: Wiz provides deep code-to-cloud attack-path and CVE graph analysis, while SCC Audit Manager automates continuous regulatory compliance evidence."
    ),
    # Slide 12
    (
        "Main Takeaway: Google Cloud unites developer velocity, progressive delivery, and runtime governance into one hardened agentic SDLC blueprint.\n\n"
        "Storylines:\n"
        "• Across Build, Deploy, and Operate, Maya, Alex, Priya, Elena, and Jetski move at machine speed because deterministic guardrails are built into the platform.\n"
        "• Google Cloud differentiates by uniting first-party runtimes, Cloud Deploy, App Hub, ADC, Binary Authorization, SCC Audit Manager, and Wiz.\n"
        "• RFI Conductor v3 proves this blueprint in production with sub-2-minute dev releases, a 13.56 MB frontend, sub-40ms Go cold starts, and 580+ passing tests.\n\n"
        "Anticipated Q&A:\n"
        "• Q: Where should an enterprise start when adopting this hardened Agentic SDLC blueprint?\n"
        "• A: Start by registering production services in App Hub and standardizing progressive rollouts and verification gates in Google Cloud Deploy.\n"
        "• Q: How does this blueprint accommodate existing developer investments in Anthropic Claude or Harness pipelines?\n"
        "• A: External coding assistants and CI tools plug in via Developer Connect and MCP while inheriting Google Cloud runtime, identity, and security guardrails."
    ),
]


def build_batch_ops(existing_slide_ids: list[str] | None = None) -> list[dict]:
    ops: list[dict] = []

    if existing_slide_ids and len(existing_slide_ids) == 13:
        slide_id_map = {0: existing_slide_ids[0]}
        for i in range(1, 13):
            slide_id_map[i] = existing_slide_ids[i]
    else:
        ops.extend([
            {"op": "delete-element", "element": "i0"},
            {"op": "delete-element", "element": "i1"},
        ])
        slide_id_map = {0: "p"}
        for i in range(1, 13):
            slide_id_map[i] = f"SLIDE_{i}"

    # =========================================================================
    # SLIDE 0: Title Slide ("p")
    # =========================================================================
    s0 = slide_id_map[0]
    add_top_frame(ops, s0)
    ops.append({
        "op": "add-shape",
        "slide": s0,
        "shape_type": "ROUND_RECTANGLE",
        "x": 45,
        "y": 28,
        "width": 265,
        "height": 22,
        "background_color": CHIP_BLUE_BG,
    })
    ops.append({
        "op": "add-textbox",
        "slide": s0,
        "text": "AGENTIC SDLC EXECUTIVE NARRATIVE",
        "x": 52,
        "y": 30,
        "width": 250,
        "height": 18,
        "font_size": 9.5,
        "bold": True,
        "color": DARK_BLUE,
        "font_family": "Google Sans",
    })
    ops.append({
        "op": "add-textbox",
        "slide": s0,
        "text": "Paved Roads for the Agentic Enterprise: Build, Deploy, and Operate at Peak Velocity",
        "x": 45,
        "y": 58,
        "width": 630,
        "height": 74,
        "font_size": 24,
        "bold": True,
        "color": CHARCOAL,
        "font_family": "Google Sans",
    })
    ops.append({
        "op": "add-textbox",
        "slide": s0,
        "text": "How shift-left and shift-down guardrails empower developers, platform teams, and autonomous agents on Google Cloud",
        "x": 45,
        "y": 136,
        "width": 630,
        "height": 40,
        "font_size": 13,
        "color": MUTED_GRAY,
        "font_family": "Google Sans",
    })
    ops.append({
        "op": "add-shape",
        "slide": s0,
        "shape_type": "RECTANGLE",
        "x": 45,
        "y": 186,
        "width": 630,
        "height": 1.5,
        "background_color": CARD_BORDER,
    })

    s0_cards = [
        (
            "REFERENCE APP",
            "RFI Conductor v3\nFlutter 3.24 WASM UI, Go 1.24 Distroless API, Cloud SQL pgvector, and Go ADK on Vertex AI.",
            BLUE,
        ),
        (
            "LIFECYCLE ARC",
            "Build -> Deploy -> Operate\nSix Critical User Journeys uniting inner-loop speed with progressive delivery.",
            RED,
        ),
        (
            "CORE PILLARS",
            "Google Cloud + Wiz + GEAP\nWorkstations, ADC, Cloud Deploy, App Hub, Wiz, Agent Gateway, and SCC.",
            YELLOW,
        ),
        (
            "COMPLIANCE POSTURE",
            "SLSA L3, NIST 800-53, 3GPP Rel 18\nContinuous assurance across SOC 2, PCI-DSS, ISO 42001, and FedRAMP.",
            GREEN,
        ),
    ]
    for i, (label, val, col) in enumerate(s0_cards):
        cx = 45 + i * 160
        add_bordered_card(ops, s0, f"S0_CARD_{i}", cx, 200, 150, 138, col)
        ops.append({
            "op": "add-textbox",
            "slide": s0,
            "text": label,
            "x": cx + 8,
            "y": 208,
            "width": 134,
            "height": 18,
            "font_size": 9,
            "bold": True,
            "color": MUTED_GRAY,
            "font_family": "Google Sans",
        })
        ops.append({
            "op": "add-textbox",
            "slide": s0,
            "text": val,
            "x": cx + 8,
            "y": 228,
            "width": 134,
            "height": 104,
            "font_size": 11,
            "color": CHARCOAL,
            "font_family": "Google Sans",
            "line_spacing": 112,
        })

    add_takeaway_banner(
        ops,
        s0,
        0,
        "Hardening the agentic SDLC pairs L3 coding velocity with deterministic verification, App Hub ownership, and continuous compliance.",
        blue_style=True,
    )
    ops.append({"op": "set-notes", "slide": s0, "text": SLIDE_NOTES[0]})

    def get_or_create_slide(idx: int) -> str:
        sid = slide_id_map[idx]
        if not (existing_slide_ids and len(existing_slide_ids) == 13):
            ops.append({"op": "add-slide", "layout": "BLANK", "id": sid})
        add_top_frame(ops, sid)
        return sid

    # =========================================================================
    # SLIDE 1: The Story Hook – Autonomy Maturity Gap & Freedom Through Guardrails
    # =========================================================================
    s1 = get_or_create_slide(1)
    add_slide_header(
        ops,
        s1,
        1,
        "ACT 0 • THE ENTERPRISE BOTTLENECK",
        "MATURITY ASYMMETRY",
        "The autonomy maturity gap: Why freedom to operate requires guardrails",
        "Enterprise AI adoption is asymmetric (Write L3 vs. Deploy L2 vs. Security L1) until paved roads clear delivery bottlenecks",
    )
    add_visual_frame_left(
        ops,
        s1,
        1,
        "Unscripted Boston insight: Code velocity != delivery velocity until shift-down guardrails bridge L3 writing to L1 security.",
        RED,
    )
    add_right_stacked_cards(
        ops,
        s1,
        1,
        [
            (
                "1. Enterprise maturity asymmetry",
                "• Software Writing (L3) outpaces Deployment (L2) and Security (L1; banks at L1 -> L2).\n"
                "• Bottlenecks: CAB freeze windows, small-batch discipline, and human accountability.\n"
                "• Unguarded agents write 2,000-line fixes for 4-line bugs or lock up DB I/O.",
                RED,
            ),
            (
                "2. Google Cloud guardrailed paved road",
                "• Shift-down build gates: Cloud Workstations, ADC golden templates, and Assured OSS.\n"
                "• Progressive delivery: Cloud Deploy verifyJob probers and full-stack replica sandboxes.\n"
                "• Runtime ownership: Binary Authorization, Agent Gateway, App Hub, Wiz, and SCC.",
                GREEN,
            ),
        ],
    )
    add_takeaway_banner(
        ops,
        s1,
        1,
        "The freedom to operate comes from having guardrails – uniting L3 coding speed with deterministic delivery and security.",
    )
    ops.append({"op": "set-notes", "slide": s1, "text": SLIDE_NOTES[1]})

    # =========================================================================
    # SLIDE 2: Meet the Cast – Enterprise Personas, Needs & CUJs
    # =========================================================================
    s2 = get_or_create_slide(2)
    add_slide_header(
        ops,
        s2,
        2,
        "CAST & CRITICAL USER JOURNEYS",
        "4 ENTERPRISE PERSONAS",
        "Meet the cast: Enterprise personas, needs, and critical user journeys",
        "Four interdependent personas from Hardened SDLC in an Agentic World driving RFI Conductor v3 across CUJs 1 to 6",
    )
    personas = [
        (
            "1. Maya – AI-Oriented Developer",
            "Stack: Cloud Workstations & Jetski IDE",
            "• Builds RFI Conductor v3 on private workstations (ANTIGRAVITY_ENABLED: true) with zero PATs.\n"
            "• Uses 16-thread indexing, /teamwork-preview, and ADC templates (CUJs 1 & 2).",
            30,
            88,
            BLUE,
        ),
        (
            "2. Alex & Priya – Platform & Security",
            "Stack: ADC, Cloud Deploy, Wiz, App Hub & SCC",
            "• Enforce shift-left and shift-down guardrails across build, deploy, and runtime.\n"
            "• Block hallucinated packages, shadow DBs, and unverified rollouts (CUJs 2, 3, 4 & 6).",
            368,
            88,
            RED,
        ),
        (
            "3. Jetski & Conductor – Autonomous Agents",
            "Stack: agy -i, Skaffold Probers & Agent Engine",
            "• Pair-program in inner loop (/teamwork-preview) and probe outer-loop CI/CD canaries.\n"
            "• Governed by Crawl -> Walk -> Run CAB policies and SPIFFE mTLS (CUJs 1, 4 & 5).",
            30,
            222,
            YELLOW,
        ),
        (
            "4. Elena – Domain Owner & Citizen Builder",
            "Stack: Conversational UI, App Hub & Vertex Eval",
            "• Needs grounded telecom RFI answers (>= 0.80) and zero customer PII leaks.\n"
            "• Requires 100% owner traceability in App Hub and DORA/SPACE ROI (CUJs 5 & 6).",
            368,
            222,
            GREEN,
        ),
    ]
    for p_idx, (p_title, p_tools, p_body, px, py, p_col) in enumerate(personas):
        add_bordered_card(ops, s2, f"PERSONA_{p_idx}", px, py, 322, 124, p_col)
        ops.append({
            "op": "add-textbox",
            "slide": s2,
            "text": p_title,
            "x": px + 8,
            "y": py + 6,
            "width": 306,
            "height": 18,
            "font_size": 11.5,
            "bold": True,
            "color": CHARCOAL,
            "font_family": "Google Sans",
        })
        ops.append({
            "op": "add-textbox",
            "slide": s2,
            "text": p_tools,
            "x": px + 8,
            "y": py + 25,
            "width": 306,
            "height": 17,
            "font_size": 11,
            "bold": True,
            "color": DARK_BLUE,
            "font_family": "Google Sans",
        })
        ops.append({
            "op": "add-textbox",
            "slide": s2,
            "text": p_body,
            "x": px + 8,
            "y": py + 44,
            "width": 306,
            "height": 74,
            "font_size": 11,
            "color": BODY_TEXT,
            "font_family": "Google Sans",
            "line_spacing": 110,
        })
    add_takeaway_banner(
        ops,
        s2,
        2,
        "Every persona operates at peak velocity because platform, security, and ownership guardrails are built into the paved road.",
    )
    ops.append({"op": "set-notes", "slide": s2, "text": SLIDE_NOTES[2]})

    # =========================================================================
    # SLIDE 3: End-to-End CUJ & Technology Map (Build -> Deploy -> Operate)
    # =========================================================================
    s3 = get_or_create_slide(3)
    add_slide_header(
        ops,
        s3,
        3,
        "END-TO-END ARCHITECTURE MAP",
        "CUJ 1 TO CUJ 6 MATRIX",
        "End-to-end CUJ and technology map across build, deploy, and operate",
        "Mapping all six Critical User Journeys to first-party Google Cloud, Wiz, and Vertex AI Agent Engine capabilities",
    )
    s3_cols = [
        (
            "Phase 1: BUILD",
            "Shift-Left & Shift-Down Inception",
            "• CUJ 1 (Inner-Loop Authoring): Cloud Workstations (e2-standard-16, VPC-SC, CMEK), Jetski, ADC golden templates, Assured OSS, and Artifact Registry.\n\n"
            "• CUJ 2 (Pre-Artifact Security): 2nd-Gen Developer Connect, Cloud Build Private Pools, Wiz scan, Artifact Analysis, Cyber Flash, App Hub context, and Syft SPDX 2.3 SBOM.",
            30,
            BLUE,
        ),
        (
            "Phase 2: DEPLOY",
            "Progressive Delivery & Admission",
            "• CUJ 3 (Decoupled Delivery & Sandboxes): 3 Cloud Deploy pipelines (Frontend, Backend, Agent Engine) + Layer 1 Terraform full-stack replica sandboxes.\n\n"
            "• CUJ 4 (Verification & Binary Authz): Skaffold verifyJob probers, Layer 2 SANDBOX_MODE canary evals, SD Trust SLSA L3, Binary Authorization, and CAB freeze policies.",
            255,
            YELLOW,
        ),
        (
            "Phase 3: OPERATE",
            "Governed Runtime & Compliance",
            "• CUJ 5 (Agent Governance & Trace): Option A Agent Gateway, Model Armor inline DLP, SPIFFE mTLS, Cloud Trace playback, Vertex AI Eval, and DORA/SPACE metrics.\n\n"
            "• CUJ 6 (SBOM-to-Owner & SCC): App Hub + Wiz + Artifact Analysis live CVE-to-owner routing into ServiceNow/Jira, plus SCC Audit Manager compliance.",
            480,
            GREEN,
        ),
    ]
    for c_idx, (c_title, c_sub, c_body, cx, c_col) in enumerate(s3_cols):
        add_bordered_card(ops, s3, f"S3_COL_{c_idx}", cx, 88, 210, 258, c_col)
        ops.append({
            "op": "add-textbox",
            "slide": s3,
            "text": c_title,
            "x": cx + 8,
            "y": 95,
            "width": 194,
            "height": 20,
            "font_size": 13,
            "bold": True,
            "color": CHARCOAL,
            "font_family": "Google Sans",
        })
        ops.append({
            "op": "add-textbox",
            "slide": s3,
            "text": c_sub,
            "x": cx + 8,
            "y": 116,
            "width": 194,
            "height": 17,
            "font_size": 11,
            "bold": True,
            "color": DARK_BLUE,
            "font_family": "Google Sans",
        })
        ops.append({
            "op": "add-textbox",
            "slide": s3,
            "text": c_body,
            "x": cx + 8,
            "y": 136,
            "width": 194,
            "height": 204,
            "font_size": 11,
            "color": BODY_TEXT,
            "font_family": "Google Sans",
            "line_spacing": 110,
        })
    add_takeaway_banner(
        ops,
        s3,
        3,
        "Six interconnected CUJs unite inner-loop developer productivity with deterministic delivery and continuous runtime governance.",
        blue_style=True,
    )
    ops.append({"op": "set-notes", "slide": s3, "text": SLIDE_NOTES[3]})

    # =========================================================================
    # SLIDE 4: BUILD (CUJ 1) – Sovereign Inner-Loop Velocity & Shift-Down Sandboxes
    # =========================================================================
    s4 = get_or_create_slide(4)
    add_slide_header(
        ops,
        s4,
        4,
        "PHASE 1: BUILD • CUJ 1",
        "PERSONA: MAYA & JETSKI",
        "Build (CUJ 1): Sovereign inner-loop velocity and shift-down sandboxes",
        "Maya authors RFI Conductor v3 inside a private 3GPP-compliant Cloud Workstation with ADC and Assured OSS guardrails",
    )
    add_visual_frame_left(
        ops,
        s4,
        4,
        "Inner-loop workstation flow: Private GKE Workstation + Jetski 16-thread agent -> Developer Connect -> Dual-Layer Sandboxes.",
        BLUE,
    )
    add_right_stacked_cards(
        ops,
        s4,
        4,
        [
            (
                "1. Sovereign Cloud Workstation",
                "• infra/workstations/: conductor-v3-dev-workstation on private cluster conductor-v3-workstation-cluster (e2-standard-16, no public IPs).\n"
                "• Enforces CMEK (workstation-cmek), VPC-SC (telecom_perimeter), and 3GPP_RELEASE_18.",
                BLUE,
            ),
            (
                "2. Shift-down guardrails & Jetski IDE",
                "• ADC golden templates pre-approve Cloud SQL pgvector and block shadow databases; AOSS and Artifact Registry block hallucinated packages.\n"
                "• Jetski runs 16-thread indexing, /teamwork-preview, go test, pytest, and Playwright.",
                GREEN,
            ),
        ],
    )
    add_takeaway_banner(
        ops,
        s4,
        4,
        "Cloud Workstations, ADC templates, and Assured OSS give Maya and Jetski peak inner-loop speed with zero credentials on disk.",
    )
    ops.append({"op": "set-notes", "slide": s4, "text": SLIDE_NOTES[4]})

    # =========================================================================
    # SLIDE 5: BUILD (CUJ 2) – Multi-Level Pre-Artifact Security Review with Wiz
    # =========================================================================
    s5 = get_or_create_slide(5)
    add_slide_header(
        ops,
        s5,
        5,
        "PHASE 1: BUILD • CUJ 2",
        "PERSONA: MAYA & PRIYA",
        "Build (CUJ 2): Pre-artifact security review with Wiz and SAST/SCA",
        "Priya's shift-left gates inspect code, whole-app context, and container layers in Cloud Build before Artifact Registry push",
    )
    add_visual_frame_left(
        ops,
        s5,
        5,
        "Zero-PAT Developer Connect (gitRepositoryLinks) triggers Cloud Build Private Pools with Wiz, SAST/SCA, and Syft SPDX 2.3 SBOMs.",
        BLUE,
    )
    add_right_stacked_cards(
        ops,
        s5,
        5,
        [
            (
                "1. Wiz code-to-cloud pre-artifact scan",
                "• 2nd-Gen Developer Connect (zero PATs) triggers Cloud Build Private Pools.\n"
                "• Wiz scans IaC, secrets, attack paths, and container layers pre-push.",
                BLUE,
            ),
            (
                "2. Deterministic SAST/SCA & App Hub context",
                "• Repeatable Artifact Analysis and Cyber Flash pair with Gemini Code Assist.\n"
                "• App Hub topology context blocks 2,000-line agent fixes for 4-line bugs.",
                YELLOW,
            ),
            (
                "3. Hermetic packaging & Syft SPDX 2.3 SBOM",
                "• Enforces 13.56 MB Nginx Alpine UI (< 20 MB gate) and Distroless Go 1.24.\n"
                "• Attaches Syft SPDX 2.3 SBOM (sbom.spdx.json) to conductor-repo.",
                GREEN,
            ),
        ],
    )
    add_takeaway_banner(
        ops,
        s5,
        5,
        "Pairing deterministic SAST/SCA and Wiz with App Hub context stops vulnerable or bloated artifacts before registry admission.",
    )
    ops.append({"op": "set-notes", "slide": s5, "text": SLIDE_NOTES[5]})

    # =========================================================================
    # SLIDE 6: DEPLOY (CUJ 3) – Decoupled Multi-Track Progressive Delivery & Sandboxes
    # =========================================================================
    s6 = get_or_create_slide(6)
    add_slide_header(
        ops,
        s6,
        6,
        "PHASE 2: DEPLOY • CUJ 3",
        "PERSONA: ALEX (PLATFORM)",
        "Deploy (CUJ 3): Decoupled multi-track delivery and full-stack sandboxes",
        "Alex architects Build Once, Deploy Everywhere across three Cloud Deploy pipelines and ephemeral Terraform replica sandboxes",
    )
    add_visual_frame_left(
        ops,
        s6,
        6,
        "Path-isolated triggers (frontend/, backend/, and app/agent_engine_go/) promote independently across dev, staging, and prod.",
        BLUE,
    )
    add_right_stacked_cards(
        ops,
        s6,
        6,
        [
            (
                "1. Three decoupled Cloud Deploy pipelines",
                "• Track 1A (conductor-v3-frontend-pipeline): Promotes WASM UI in < 2m without resetting backend DB pools.\n"
                "• Track 1B (conductor-v3-pipeline) & Track 2 (conductor-agent-engine-pipeline): Promote Go API and Go ADK engine independently.",
                BLUE,
            ),
            (
                "2. Layer 1 full-stack Terraform sandboxes",
                "• infra/terraform/demo_sandboxes/ (test_and_deploy_sandboxes.sh) spins up Cloud Run v2, GKE Autopilot, SLSA L3 AR, and WIF.\n"
                "• Validates zero-day patches, legacy upgrades, and DB index I/O impact pre-prod.",
                GREEN,
            ),
        ],
    )
    add_takeaway_banner(
        ops,
        s6,
        6,
        "Decoupled Cloud Deploy pipelines and ephemeral full-stack sandboxes isolate blast radius and validate cross-tier changes before rollout.",
    )
    ops.append({"op": "set-notes", "slide": s6, "text": SLIDE_NOTES[6]})

    # =========================================================================
    # SLIDE 7: DEPLOY (CUJ 4A) – Agentic Verification Probers & Canary Sandbox
    # =========================================================================
    s7 = get_or_create_slide(7)
    add_slide_header(
        ops,
        s7,
        7,
        "PHASE 2: DEPLOY • CUJ 4A",
        "PERSONA: ALEX & JETSKI",
        "Deploy (CUJ 4A): Agentic verification probers and canary eval sandbox",
        "Skaffold verifyJob containers and Jetski outer-loop probers interrogate live endpoints at every stage and canary phase",
    )
    add_visual_frame_left(
        ops,
        s7,
        7,
        "Track 2 updates Reasoning Engine IDs in place (7652483831332601856 -> 313868238532378624 -> 1423301859237429248) with 7-point probes.",
        BLUE,
    )
    add_right_stacked_cards(
        ops,
        s7,
        7,
        [
            (
                "1. Track 1A Frontend contract prober",
                "• verify_frontend.py runs 6-point check across canary-25% -> 50% -> 100%.\n"
                "• Verifies WASM binary, MIME, gzip, SPA routing, and /api/ proxy.",
                BLUE,
            ),
            (
                "2. Track 1B Backend & Layer 2 Canary Sandbox",
                "• verify_cloudrun_v3.sh + evaluate_production_agent.py (SANDBOX_MODE).\n"
                "• Golden evals: groundedness >= 0.80, hallucination <= 0.05, tool >= 0.90.",
                YELLOW,
            ),
            (
                "3. Track 2 Agent Engine & Gateway probers",
                "• verify_agent_engine.go tests dev/staging/prod Reasoning Engines in place.\n"
                "• verify_gateway.py enforces 7-point DLP, CORS, and SPIFFE checks.",
                GREEN,
            ),
        ],
    )
    add_takeaway_banner(
        ops,
        s7,
        7,
        "Every Cloud Deploy phase enforces deterministic contract probers and sandboxed semantic evaluations before advancing traffic.",
    )
    ops.append({"op": "set-notes", "slide": s7, "text": SLIDE_NOTES[7]})

    # =========================================================================
    # SLIDE 8: DEPLOY (CUJ 4B) – Cryptographic Admission & CAB Freeze Windows
    # =========================================================================
    s8 = get_or_create_slide(8)
    add_slide_header(
        ops,
        s8,
        8,
        "PHASE 2: DEPLOY • CUJ 4B",
        "PERSONA: PRIYA & ALEX",
        "Deploy (CUJ 4B): Binary Authorization, SD Trust, and CAB freeze windows",
        "Moving from manual Change Advisory Boards to autonomous delivery with cryptographic provenance and deploy freeze policies",
    )
    add_visual_frame_left(
        ops,
        s8,
        8,
        "SD Trust SLSA L3 attestations feed Binary Authorization gates while Crawl -> Walk -> Run CAB policies govern production promotion.",
        YELLOW,
    )
    add_right_stacked_cards(
        ops,
        s8,
        8,
        [
            (
                "1. SD Trust, SLSA L3 & Binary Authorization",
                "• Cryptographically attests Cloud Build provenance, Syft SPDX 2.3 SBOMs, and Skaffold verifyJob signatures.\n"
                "• Blocks unsigned or unverified images across Cloud Run, GKE, and Agent Engine.",
                BLUE,
            ),
            (
                "2. Crawl -> Walk -> Run CAB & freeze windows",
                "• Routes requireApproval: true gates via ServiceNow/Jira (Crawl), co-pilot evidence packs (Walk), and Eventarc promoteReleaseRule (Run).\n"
                "• Cloud Deploy policies block Black Friday, holiday, and maintenance windows.",
                GREEN,
            ),
        ],
    )
    add_takeaway_banner(
        ops,
        s8,
        8,
        "Binary Authorization and Cloud Deploy freeze policies bridge manual Change Advisory Boards to trusted autonomous delivery.",
    )
    ops.append({"op": "set-notes", "slide": s8, "text": SLIDE_NOTES[8]})

    # =========================================================================
    # SLIDE 9: OPERATE (CUJ 5A) – Runtime Agent Governance: Gateway, Model Armor & SPIFFE
    # =========================================================================
    s9 = get_or_create_slide(9)
    add_slide_header(
        ops,
        s9,
        9,
        "PHASE 3: OPERATE • CUJ 5A",
        "PERSONA: ELENA & AGENT",
        "Operate (CUJ 5A): Agent Gateway, Model Armor DLP, and SPIFFE identity",
        "Protecting Elena's live telecom RFI queries in real time with Option A gateway routing, fail-closed DLP, and zero-trust mTLS",
    )
    add_visual_frame_left(
        ops,
        s9,
        9,
        "Option A data plane: Frontend -> Go Backend -> Agent Gateway (conductor-v3-ingress-gateway) -> Vertex AI Agent Engine (1423301859237429248).",
        BLUE,
    )
    add_right_stacked_cards(
        ops,
        s9,
        9,
        [
            (
                "1. Option A governed data plane",
                "• Routes /query and /streamQuery via Gateway to Engine 1423301859237429248.\n"
                "• Keeps Cloud SQL pgvector CRUD (/api/v1/workspaces) local to Go Backend.",
                BLUE,
            ),
            (
                "2. Inline Model Armor DLP defense",
                "• Inspects prompts and completions inline (2000ms fail-closed timeout).\n"
                "• Masks SSNs, emails, and partner pricing before tokens reach the model.",
                YELLOW,
            ),
            (
                "3. Zero-trust SPIFFE mTLS & loop guard",
                "• SPIFFE mTLS: spiffe://riccardo-blog-test-v1.svc.id.goog identity.\n"
                "• Restricts egress to .cloud.google.com allowlist with X-Governed-By.",
                GREEN,
            ),
        ],
    )
    add_takeaway_banner(
        ops,
        s9,
        9,
        "Option A routing through the Agent Gateway enforces fail-closed Model Armor DLP and SPIFFE mTLS on every reasoning call.",
    )
    ops.append({"op": "set-notes", "slide": s9, "text": SLIDE_NOTES[9]})

    # =========================================================================
    # SLIDE 10: OPERATE (CUJ 5B) – Full-Fidelity Observability & Continuous Eval
    # =========================================================================
    s10 = get_or_create_slide(10)
    add_slide_header(
        ops,
        s10,
        10,
        "PHASE 3: OPERATE • CUJ 5B",
        "PERSONA: ALEX & ELENA",
        "Operate (CUJ 5B): Distributed traces, session playback, and continuous eval",
        "Glass-box visibility into multi-step agent trajectories, automated drift rollbacks, and expanded ASDLC outcome telemetry",
    )
    s10_cols = [
        (
            "1. Trace & Session Playback",
            "Cloud Trace + Cloud Logging",
            "• Propagates X-Correlation-ID across Frontend, Go Backend, Agent Gateway, and Engine 1423301859237429248.\n\n"
            "• Captures multi-step reasoning trajectories, tool calls, pgvector chunks, and token latency for deterministic session playback and forensic debugging.",
            30,
            BLUE,
        ),
        (
            "2. Continuous Prod Eval",
            "Vertex AI Evaluation + Rollback",
            "• Continuously samples live trajectories for semantic drift, grounding fidelity (>= 85%), and rubric confidence (0.82 to 0.98).\n\n"
            "• Triggers automated Cloud Deploy canary rollbacks or P1 breakglass alerts (verify_breakglass_alerting.py) if quality degrades.",
            255,
            YELLOW,
        ),
        (
            "3. Expanded ASDLC Metrics",
            "DORA + SPACE + Outcome ROI",
            "• Preserves core DORA (deployment frequency, lead time, CFR, MTTR) and SPACE metrics.\n\n"
            "• Supplements with enterprise outcome telemetry: sandbox experiments authored, citizen-developer apps created, 100% App Hub owner mapping, and active adoption.",
            480,
            GREEN,
        ),
    ]
    for c_idx, (c_title, c_sub, c_body, cx, c_col) in enumerate(s10_cols):
        add_bordered_card(ops, s10, f"S10_COL_{c_idx}", cx, 88, 210, 258, c_col)
        ops.append({
            "op": "add-textbox",
            "slide": s10,
            "text": c_title,
            "x": cx + 8,
            "y": 95,
            "width": 194,
            "height": 20,
            "font_size": 12.5,
            "bold": True,
            "color": CHARCOAL,
            "font_family": "Google Sans",
        })
        ops.append({
            "op": "add-textbox",
            "slide": s10,
            "text": c_sub,
            "x": cx + 8,
            "y": 116,
            "width": 194,
            "height": 17,
            "font_size": 11,
            "bold": True,
            "color": DARK_BLUE,
            "font_family": "Google Sans",
        })
        ops.append({
            "op": "add-textbox",
            "slide": s10,
            "text": c_body,
            "x": cx + 8,
            "y": 136,
            "width": 194,
            "height": 204,
            "font_size": 11,
            "color": BODY_TEXT,
            "font_family": "Google Sans",
            "line_spacing": 112,
        })
    add_takeaway_banner(
        ops,
        s10,
        10,
        "Glass-box trace playback, continuous Vertex AI Evaluation, and expanded DORA/SPACE metrics turn agents into auditable systems.",
    )
    ops.append({"op": "set-notes", "slide": s10, "text": SLIDE_NOTES[10]})

    # =========================================================================
    # SLIDE 11: OPERATE (CUJ 6) – Closing SBOM-to-Prod Gap (App Hub + Wiz) & SCC
    # =========================================================================
    s11 = get_or_create_slide(11)
    add_slide_header(
        ops,
        s11,
        11,
        "PHASE 3: OPERATE • CUJ 6",
        "PERSONA: PRIYA & ELENA",
        "Operate (CUJ 6): SBOM-to-production ownership (App Hub + Wiz) and SCC",
        "Eliminating 2:00 AM zero-day war rooms by tying running digests to App Hub owners and SCC Audit Manager",
    )
    add_visual_frame_left(
        ops,
        s11,
        11,
        "Live container digests + Syft SPDX 2.3 SBOMs + Wiz exposure graph map to accountable owners in App Hub and SCC Audit Manager.",
        GREEN,
    )
    add_right_stacked_cards(
        ops,
        s11,
        11,
        [
            (
                "1. Live SBOM-to-owner (App Hub + Wiz)",
                "• Solves the #1 unscripted Boston pain point: connects running container digests, SPDX 2.3 SBOMs, and Wiz attack-path exposure to accountable owners in App Hub.\n"
                "• Routes targeted patches to ServiceNow/Jira and tests them in ADC full-stack replicas.",
                BLUE,
            ),
            (
                "2. Continuous compliance (SCC Audit Manager)",
                "• Continuously monitors live workloads against NIST 800-53, SOC 2, PCI-DSS, ISO 42001, FedRAMP, and 3GPP Release 18 (seed_3gpp_compliance.py).\n"
                "• Replaces manual audit evidence gathering with automated drift verification.",
                GREEN,
            ),
        ],
    )
    add_takeaway_banner(
        ops,
        s11,
        11,
        "App Hub, Wiz, and SCC Audit Manager tie every running container digest to an accountable owner and continuous compliance proof.",
    )
    ops.append({"op": "set-notes", "slide": s11, "text": SLIDE_NOTES[11]})

    # =========================================================================
    # SLIDE 12: Executive Summary – The Hardened Agentic SDLC Blueprint
    # =========================================================================
    s12 = get_or_create_slide(12)
    add_slide_header(
        ops,
        s12,
        12,
        "EXECUTIVE SUMMARY & OUTCOMES",
        "VICTORY CONFIRMED",
        "Executive summary: The hardened agentic SDLC blueprint",
        "Synthesizing the Build, Deploy, and Operate story of RFI Conductor v3 across personas, CUJs, and production KPIs",
    )
    s12_cols = [
        (
            "Phase 1: BUILD (CUJs 1–2)",
            "Maya, Priya & Jetski",
            "• Sovereign Cloud Workstations (e2-standard-16, VPC-SC, CMEK, 3GPP Rel 18) + Jetski.\n"
            "• ADC golden templates, Assured OSS, and 2nd-Gen Developer Connect.\n"
            "• Wiz pre-artifact scan, Artifact Analysis, Cyber Flash, and Syft SPDX 2.3 SBOMs.",
            30,
            BLUE,
        ),
        (
            "Phase 2: DEPLOY (CUJs 3–4)",
            "Alex, Priya & Jetski",
            "• 3 decoupled Cloud Deploy pipelines (Frontend, Backend, Agent Engine).\n"
            "• Layer 1 Terraform full-stack replicas + Layer 2 SANDBOX_MODE canary evals (>= 0.80).\n"
            "• SD Trust SLSA L3, Binary Authorization, and Crawl -> Walk -> Run CAB freeze windows.",
            255,
            YELLOW,
        ),
        (
            "Phase 3: OPERATE (CUJs 5–6)",
            "Elena, Alex, Priya & Agent",
            "• Option A Agent Gateway (conductor-v3-ingress-gateway), Model Armor DLP, and SPIFFE mTLS.\n"
            "• Cloud Trace playback, Vertex AI Eval, and expanded DORA/SPACE metrics.\n"
            "• App Hub + Wiz SBOM-to-owner routing and SCC Audit Manager compliance.",
            480,
            GREEN,
        ),
    ]
    for c_idx, (c_title, c_sub, c_body, cx, c_col) in enumerate(s12_cols):
        add_bordered_card(ops, s12, f"S12_COL_{c_idx}", cx, 88, 210, 182, c_col)
        ops.append({
            "op": "add-textbox",
            "slide": s12,
            "text": c_title,
            "x": cx + 8,
            "y": 94,
            "width": 194,
            "height": 19,
            "font_size": 12,
            "bold": True,
            "color": CHARCOAL,
            "font_family": "Google Sans",
        })
        ops.append({
            "op": "add-textbox",
            "slide": s12,
            "text": c_sub,
            "x": cx + 8,
            "y": 113,
            "width": 194,
            "height": 16,
            "font_size": 11,
            "bold": True,
            "color": DARK_BLUE,
            "font_family": "Google Sans",
        })
        ops.append({
            "op": "add-textbox",
            "slide": s12,
            "text": c_body,
            "x": cx + 8,
            "y": 131,
            "width": 194,
            "height": 134,
            "font_size": 11,
            "color": BODY_TEXT,
            "font_family": "Google Sans",
            "line_spacing": 110,
        })

    # 5 Quantified KPI Badges Row (y=278, height=68)
    kpis = [
        ("< 2m", "Commit-to-dev\npipeline latency", BLUE),
        ("13.56 MB", "WASM Nginx UI\n(< 20 MB gate)", RED),
        ("< 40ms", "Go 1.24 Distroless\ncold starts", YELLOW),
        ("100%", "SBOM-to-owner\nin App Hub", GREEN),
        ("580+ Tests", "Passing across\nall test suites", DARK_BLUE),
    ]
    for k_idx, (k_num, k_desc, k_col) in enumerate(kpis):
        kx = 30 + k_idx * 134
        add_bordered_card(ops, s12, f"S12_KPI_{k_idx}", kx, 278, 126, 68, k_col)
        ops.append({
            "op": "add-textbox",
            "slide": s12,
            "text": k_num,
            "x": kx + 6,
            "y": 284,
            "width": 114,
            "height": 20,
            "font_size": 13.5,
            "bold": True,
            "color": k_col,
            "alignment": "CENTER",
            "font_family": "Google Sans",
        })
        ops.append({
            "op": "add-textbox",
            "slide": s12,
            "text": k_desc,
            "x": kx + 6,
            "y": 306,
            "width": 114,
            "height": 34,
            "font_size": 11,
            "color": CHARCOAL,
            "alignment": "CENTER",
            "font_family": "Google Sans",
            "line_spacing": 105,
        })

    add_takeaway_banner(
        ops,
        s12,
        12,
        "Google Cloud turns AI coding velocity into safe, verifiable enterprise software delivery across Build, Deploy, and Operate.",
        blue_style=True,
    )
    ops.append({"op": "set-notes", "slide": s12, "text": SLIDE_NOTES[12]})

    return ops


IMAGE_PLACEMENTS: list[tuple[int, str]] = [
    (1, "slide_act0_maturity_gap_paved_road.jpg"),
    (4, "workstation_jetski_sandbox_pipeline_diagram.jpg"),
    (5, "slide_act1_wiz_shift_left_build.jpg"),
    (6, "cloud_run_pipeline_diagram.jpg"),
    (7, "agent_engine_pipeline_diagram.jpg"),
    (8, "slide_act2_binauthz_sdtrust_deploy.jpg"),
    (9, "slide_act3_agent_governance_gateway.jpg"),
    (11, "slide_act3_scc_apphub_wiz_operate.jpg"),
]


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
        r"—|--",
        r"\*\*",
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
    if len(SLIDE_NOTES) != 13:
        raise ValueError(f"Expected 13 slide notes, got {len(SLIDE_NOTES)}")
    print("Preflight verification passed with 0 violations across all 13 slides.")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--pres-id",
        default=DEFAULT_PRES_ID,
        help="Presentation ID to populate (pass 'NEW' to create a brand-new presentation)",
    )
    parser.add_argument(
        "--export-thumbnails",
        action="store_true",
        help="Export /tmp/narrative_slide_0..12.png",
    )
    parser.add_argument(
        "--only-missing-images",
        action="store_true",
        help="Skip batch rebuild and only insert images onto slides missing an image element",
    )
    parser.add_argument(
        "--update-text-only",
        action="store_true",
        help="Delete only TEXT_BOX elements and recreate textboxes/notes while preserving shapes and images",
    )
    args = parser.parse_args()

    pres_id = args.pres_id
    if not pres_id or pres_id == "NEW":
        res = subprocess.run(
            [GSLIDES_BIN, "mutate", "create", "--title", DECK_TITLE, "--json"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=True,
        )
        combined = (res.stdout + "\n" + res.stderr).strip()
        try:
            pres_id = json.loads(res.stdout)["presentationId"]
        except Exception:
            m = re.search(r"([a-zA-Z0-9_-]{30,})", combined)
            if not m:
                raise RuntimeError(f"Could not parse presentation ID from: {combined}")
            pres_id = m.group(1)
        print(f"Created new presentation: {pres_id}")
        print(f"URL: https://docs.google.com/presentation/d/{pres_id}/edit")

    # Inspect existing presentation state so rebuilds are idempotent
    ast = json.loads(run_cmd([GSLIDES_BIN, "readonly", "info", pres_id, "--json"]))
    slides = ast.get("slides", [])
    existing_slide_ids = [s["objectId"] for s in slides] if len(slides) == 13 else None

    ops = build_batch_ops(existing_slide_ids=existing_slide_ids)
    preflight_verify(ops)

    resolved_ids: dict[str, str] = {}
    slides_with_images: set[int] = set()
    for idx, s in enumerate(slides):
        if any("image" in el for el in s.get("pageElements", [])):
            slides_with_images.add(idx)

    if args.only_missing_images and existing_slide_ids:
        print(f"Skipping batch; slides already containing images: {sorted(slides_with_images)}")
    elif args.update_text_only and existing_slide_ids:
        cleanup_ops: list[dict] = []
        for s in slides:
            for el in s.get("pageElements", []):
                if el.get("shape", {}).get("shapeType") == "TEXT_BOX":
                    cleanup_ops.append({"op": "delete-element", "element": el["objectId"]})
        text_ops = [op for op in ops if op.get("op") in ("add-textbox", "set-notes")]
        full_ops = cleanup_ops + text_ops
        batch_path = Path("/tmp/narrative_deck_batch.json")
        batch_path.write_text(json.dumps(full_ops, indent=2))
        batch_out = run_cmd([GSLIDES_BIN, "mutate", "batch", pres_id, "-f", str(batch_path), "--json"])
        batch_res = json.loads(batch_out)
        print(f"Applied {batch_res.get('operations')} text-only batch operations (preserved shapes & images).")
    else:
        cleanup_ops = []
        if existing_slide_ids:
            for s in slides:
                for el in s.get("pageElements", []):
                    cleanup_ops.append({"op": "delete-element", "element": el["objectId"]})
        slides_with_images.clear()
        full_ops = cleanup_ops + ops
        batch_path = Path("/tmp/narrative_deck_batch.json")
        batch_path.write_text(json.dumps(full_ops, indent=2))
        batch_out = run_cmd([GSLIDES_BIN, "mutate", "batch", pres_id, "-f", str(batch_path), "--json"])
        batch_res = json.loads(batch_out)
        resolved_ids = batch_res.get("resolved_ids", {})
        print(f"Applied {batch_res.get('operations')} batch operations.")

    for slide_idx, img_filename in IMAGE_PLACEMENTS:
        if slide_idx in slides_with_images:
            print(f"Slide {slide_idx} already has image ({img_filename}), skipping.")
            continue
        if existing_slide_ids:
            actual_slide_id = existing_slide_ids[slide_idx]
        else:
            placeholder = f"SLIDE_{slide_idx}"
            actual_slide_id = resolved_ids.get(placeholder, placeholder)
        img_path = DOCS_IMAGES_DIR / img_filename
        if not img_path.is_file():
            raise FileNotFoundError(f"Missing diagram file: {img_path}")
        print(f"Inserting {img_filename} onto Slide {slide_idx} ({actual_slide_id})...")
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
            "36",
            "--y",
            "96",
            "--width",
            "332",
            "--height",
            "186",
        ])
        time.sleep(2.5)

    if args.export_thumbnails:
        slides_list = json.loads(run_cmd([GSLIDES_BIN, "readonly", "list-slides", pres_id, "--json"]))
        for idx, s_obj in enumerate(slides_list):
            sid = s_obj["objectId"]
            out_png = f"/tmp/narrative_slide_{idx}.png"
            print(f"Exporting thumbnail Slide {idx} ({sid}) -> {out_png}")
            run_cmd([GSLIDES_BIN, "readonly", "export-thumbnail", pres_id, out_png, "--slide", sid])

    print(f"\nSUCCESS! Presentation ID: {pres_id}")
    print(f"Editable URL: https://docs.google.com/presentation/d/{pres_id}/edit")


if __name__ == "__main__":
    main()
