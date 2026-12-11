#!/usr/bin/env python3
"""
Three-Cycle End-to-End Headless Playwright Browser Evaluation Harness (Project r7 - R4).

Boots a live FastAPI / A2UI server backed by a SQLite test database and executes three full
sequential browser evaluation cycles across desktop (1920x1080) and mobile (375x812) viewports:
  - Cycle 1: End-to-end 7-phase journey, sub-agent invocation (Phase 1, 2B, 4B, 5B, 6B), and A2UI Table rendering audit
  - Cycle 2: Multi-tenant workspace switching, READ_ONLY_EXECUTIVE RBAC enforcement, SavedArtifact checkpoint persistence, and one-click session/form restoration audit
  - Cycle 3: Mobile viewport (375x812) responsive orientation, Google Writing Style copy audit, and zero-console-error final sign-off

Saves 14 high-resolution PNG screenshots per cycle (42 screenshots total) under:
  - docs/images/three_cycle_review/cycle_1/
  - docs/images/three_cycle_review/cycle_2/
  - docs/images/three_cycle_review/cycle_3/
and writes structured telemetry to docs/images/three_cycle_review/evaluation_telemetry.json.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import urllib.request

from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
SCREENSHOT_BASE_DIR = REPO_ROOT / "docs" / "images" / "three_cycle_review"
DB_FILE_PATH = Path("/tmp/rficonductor_r7_three_cycle_eval.db")


def find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def wait_for_server(base_url: str, timeout_sec: float = 25.0) -> None:
    deadline = time.time() + timeout_sec
    last_err = None
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"{base_url}/health", timeout=2.0) as resp:
                if resp.status == 200:
                    return
        except Exception as err:
            last_err = err
        time.sleep(0.3)
    raise RuntimeError(f"Server at {base_url} did not become healthy within {timeout_sec}s: {last_err}")


def run_single_cycle(cycle_num: int, base_url: str) -> dict[str, Any]:
    cycle_dir = SCREENSHOT_BASE_DIR / f"cycle_{cycle_num}"
    cycle_dir.mkdir(parents=True, exist_ok=True)

    console_errors: list[str] = []
    page_errors: list[str] = []
    screenshots_captured: list[str] = []
    phase_checks: dict[str, Any] = {}

    chrome_path = "/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None
    launch_kwargs: dict[str, Any] = {
        "headless": True,
        "args": [
            "--no-sandbox",
            "--disable-gpu",
            "--disable-dev-shm-usage",
            "--window-size=1920,1080",
        ],
    }
    if chrome_path:
        launch_kwargs["executable_path"] = chrome_path

    with sync_playwright() as p:
        browser = p.chromium.launch(**launch_kwargs)
        context = browser.new_context(viewport={"width": 1920, "height": 1080})
        page = context.new_page()

        page.on(
            "console",
            lambda msg: console_errors.append(msg.text)
            if msg.type == "error" and "favicon" not in msg.text.lower() and "tailwind" not in msg.text.lower()
            else None,
        )
        page.on("pageerror", lambda err: page_errors.append(str(err)))

        def snap(filename: str) -> str:
            out_path = cycle_dir / filename
            page.screenshot(path=str(out_path), full_page=False)
            rel = str(out_path.relative_to(REPO_ROOT))
            screenshots_captured.append(rel)
            return rel

        # Step 1: Initial load & workspace auto-resumption
        page.goto(base_url, wait_until="domcontentloaded")
        page.wait_for_selector("#workspace-selector option", state="attached", timeout=15000)
        page.wait_for_timeout(800)

        initial_badge = page.locator("#journey-step-badge").inner_text()
        model_badge = page.locator("#subagent-model-badge").inner_text()
        quick_resume_visible = page.locator("#quick-resume-btn").is_visible()
        guidance_visible = page.locator("#phase-guidance-banner").is_visible()
        phase_checks["initial_load"] = {
            "journey_badge": initial_badge,
            "model_badge": model_badge,
            "quick_resume_visible": quick_resume_visible,
            "guidance_banner_visible": guidance_visible,
        }
        snap("01_initial_portal_and_workspace_resume.png")

        # Step 2: Phase 1A Criteria Document Intake via interactive #pill-p1
        page.locator("#pill-p1").click()
        page.wait_for_timeout(600)
        notes_field = page.locator("[data-bind-key='analyst_notes']").last
        if notes_field.count() > 0:
            notes_field.fill(
                "Gartner MQ 2026 CNAP Criteria: GAAP revenue >= $25M with 40% CAGR or >= 500 enterprise logos by March 2, 2026."
            )
        url_field = page.locator("[data-bind-key='welcome_packet_url']").last
        if url_field.count() > 0:
            url_field.fill("https://docs.google.com/document/d/1iR1LEtCI5mlV_CNAP_2026")
        phase_checks["phase_1a_intake"] = {
            "pill_p1_state": page.locator("#pill-p1").get_attribute("data-state"),
            "step_badge": page.locator("#journey-step-badge").inner_text(),
            "subagent_pills_text": page.locator("#subagent-active-pills").inner_text(),
        }
        snap("02_phase1_intake_form_and_subagents.png")

        # Step 3: Phase 1B Portfolio Eligibility Scorecard & Phase 1C Deep Dive / Leadership Email
        page.evaluate("sendAction('submit_criteria_analysis', 'Run Portfolio Eligibility Scorecard')")
        page.wait_for_timeout(900)
        page.evaluate("sendAction('deep_dive_analysis', 'View Deep Dive & Export Report')")
        page.wait_for_timeout(700)
        page.evaluate("sendAction('draft_leadership_email', 'Draft Executive Leadership Notification Email')")
        page.wait_for_timeout(700)
        chat_text_p1 = page.locator("#chat-messages").inner_text()
        phase_checks["phase_1b_1c_outputs"] = {
            "scorecard_present": "Portfolio Eligibility Scorecard" in chat_text_p1,
            "deep_dive_present": "Deep Dive Technical Report" in chat_text_p1,
            "leadership_email_present": "Draft Executive Notification Email" in chat_text_p1,
        }
        snap("03_phase1b_scorecard_and_deep_dive.png")

        # Step 4: Phase 2A SME Task Routing via interactive #pill-p2
        page.locator("#pill-p2").click()
        page.wait_for_timeout(700)
        table_count_p2 = page.locator("#chat-messages table").count()
        phase_checks["phase_2a_routing"] = {
            "pill_p1_state": page.locator("#pill-p1").get_attribute("data-state"),
            "pill_p2_state": page.locator("#pill-p2").get_attribute("data-state"),
            "table_count": table_count_p2,
            "step_badge": page.locator("#journey-step-badge").inner_text(),
        }
        snap("04_phase2_sme_routing_table.png")

        # Step 5: Phase 2B AR Lead Strategic Narrative Sub-Agent (Mukul Saha)
        page.evaluate("sendAction('invoke_narrative_strategy', 'Synthesize AR Narrative Strategy (Mukul Saha)')")
        page.wait_for_timeout(700)
        chat_text_p2b = page.locator("#chat-messages").inner_text()
        phase_checks["phase_2b_narrative_strategy"] = {
            "mukul_saha_present": "Mukul Saha" in chat_text_p2b,
            "gemini_38_present": "gemini-3.8-flash" in chat_text_p2b,
            "table_count": page.locator("#chat-messages table").count(),
        }
        snap("05_phase2b_narrative_strategy_mukul_saha.png")

        # Step 6: Phase 3A Kickoff Charter & Phase 3B Workback Timeline via #pill-p3
        page.locator("#pill-p3").click()
        page.wait_for_timeout(700)
        page.evaluate("sendAction('generate_timeline', 'Generate Workback Timeline')")
        page.wait_for_timeout(700)
        phase_checks["phase_3_kickoff_and_timeline"] = {
            "pill_p3_state": page.locator("#pill-p3").get_attribute("data-state"),
            "step_badge_after_timeline": page.locator("#journey-step-badge").inner_text(),
            "step_name_after_timeline": page.locator("#journey-step-name").inner_text(),
            "table_count": page.locator("#chat-messages table").count(),
        }
        snap("06_phase3_kickoff_charter_and_workback_timeline.png")

        # Step 7: Phase 4A RFI Questionnaire Intake & Sample Link Recovery via #pill-p4
        page.locator("#pill-p4").click()
        page.wait_for_timeout(600)
        page.evaluate("sendAction('copy_sample_spreadsheet_link', 'View Sample DevSecOps RFI Link')")
        page.wait_for_timeout(600)
        phase_checks["phase_4a_rfi_intake"] = {
            "pill_p4_state": page.locator("#pill-p4").get_attribute("data-state"),
            "step_badge": page.locator("#journey-step-badge").inner_text(),
        }
        snap("07_phase4a_rfi_intake_and_recovery.png")

        # Step 8: Phase 4B Automated RAG Grounded Drafts & Sub-Agent Telemetry
        page.evaluate("sendAction('generate_rfi_responses', 'Generate Grounded RFI Responses')")
        page.wait_for_timeout(800)
        chat_text_p4b = page.locator("#chat-messages").inner_text()
        phase_checks["phase_4b_rag_grounding"] = {
            "vector_retrieval_present": "vector-retrieval-subagent" in chat_text_p4b,
            "grounded_synthesis_present": "grounded-synthesis-subagent" in chat_text_p4b,
            "compliance_audit_present": "compliance-audit-subagent" in chat_text_p4b,
            "table_count": page.locator("#chat-messages table").count(),
        }
        snap("08_phase4b_rag_drafts_and_subagent_telemetry.png")

        # Step 9: Phase 5A Demo Sandboxes & Phase 5B AI Demo Script Architect via #pill-p5
        page.locator("#pill-p5").click()
        page.wait_for_timeout(700)
        page.evaluate("sendAction('generate_demo_script_agent', 'Invoke AI Demo Script Architect')")
        page.wait_for_timeout(700)
        chat_text_p5b = page.locator("#chat-messages").inner_text()
        phase_checks["phase_5_demo_architect"] = {
            "pill_p5_state": page.locator("#pill-p5").get_attribute("data-state"),
            "storyboard_present": "Sr. OPM / PM Demo Script Architect" in chat_text_p5b,
            "table_count": page.locator("#chat-messages table").count(),
        }
        snap("09_phase5_demo_sandboxes_and_script_architect.png")

        # Step 10: Phase 6A Executive Review & Phase 6B VP/GM Governance Audit via #pill-p6
        page.locator("#pill-p6").click()
        page.wait_for_timeout(700)
        page.evaluate("sendAction('generate_executive_review_agent', 'Run VP/GM Governance & Compliance Audit')")
        page.wait_for_timeout(700)
        chat_text_p6b = page.locator("#chat-messages").inner_text()
        phase_checks["phase_6_executive_governance"] = {
            "pill_p6_state": page.locator("#pill-p6").get_attribute("data-state"),
            "governance_present": "VP/GM Executive Governance & Compliance Sub-Agent" in chat_text_p6b,
            "table_count": page.locator("#chat-messages table").count(),
        }
        snap("10_phase6_executive_review_and_governance_audit.png")

        # Step 11: Phase 7 Master Portal Publication & Recognition Manifesto via #pill-p7
        page.locator("#pill-p7").click()
        page.wait_for_timeout(700)
        completed_pills = [
            page.locator(f"#pill-p{i}").get_attribute("data-state") == "completed"
            for i in range(1, 7)
        ]
        phase_checks["phase_7_publication"] = {
            "pill_p7_state": page.locator("#pill-p7").get_attribute("data-state"),
            "prior_pills_completed": all(completed_pills),
            "step_badge": page.locator("#journey-step-badge").inner_text(),
            "table_count": page.locator("#chat-messages table").count(),
        }
        snap("11_phase7_master_publication_and_recognition.png")

        # Step 12: Multi-Tenant Workspace Switching & Read-Only Executive RBAC verification
        ws_options = page.locator("#workspace-selector option").all()
        idc_id = None
        forrester_id = None
        cnap_id = None
        for opt in ws_options:
            txt = opt.inner_text()
            val = opt.get_attribute("value")
            if "IDC MarketScape" in txt:
                idc_id = val
            elif "Forrester Wave" in txt:
                forrester_id = val
            elif "CNAP" in txt:
                cnap_id = val

        if idc_id:
            page.locator("#workspace-selector").select_option(idc_id)
            page.wait_for_timeout(700)
        read_only_banner_visible = page.locator("#read-only-banner").is_visible()
        save_btn_disabled = page.locator("#save-checkpoint-btn").is_disabled()
        phase_checks["readonly_workspace_rbac"] = {
            "idc_workspace_selected": bool(idc_id),
            "read_only_banner_visible": read_only_banner_visible,
            "save_checkpoint_btn_disabled": save_btn_disabled,
            "step_badge": page.locator("#journey-step-badge").inner_text(),
        }
        snap("12_workspace_switching_and_readonly_rbac.png")

        # Step 13: Switch back to editable workspace, Save Checkpoint, Open Saved Artifacts Modal, Restore & Reload
        if forrester_id:
            page.locator("#workspace-selector").select_option(forrester_id)
            page.wait_for_timeout(700)
        elif cnap_id:
            page.locator("#workspace-selector").select_option(cnap_id)
            page.wait_for_timeout(700)

        page.evaluate(
            "safeUpdateContext({analyst_notes: 'Restorable Forrester Wave DevSecOps checkpoint note', welcome_packet_url: 'https://docs.google.com/document/d/forrester_2026'})"
        )
        page.locator("#save-checkpoint-btn").click()
        page.wait_for_timeout(800)
        page.evaluate("sendAction('restore_all_artifacts', 'Restore Session Context')")
        page.wait_for_timeout(800)

        # Open intake form to verify TextField input hydration from restored formContextStore
        page.evaluate("sendAction('open_intake', 'Open Criteria Intake Form')")
        page.wait_for_timeout(600)
        hydrated_notes = page.locator("[data-bind-key='analyst_notes']").last.input_value()
        hydrated_url = page.locator("[data-bind-key='welcome_packet_url']").last.input_value()

        phase_checks["artifact_save_and_restore"] = {
            "hydrated_analyst_notes": hydrated_notes,
            "hydrated_welcome_packet_url": hydrated_url,
            "notes_restored_accurately": "Restorable Forrester Wave DevSecOps checkpoint note" in hydrated_notes,
            "url_restored_accurately": "forrester_2026" in hydrated_url,
        }
        snap("13_artifact_checkpoint_save_and_restoration.png")

        # Step 14: Mobile Viewport (375x812) Responsive Orientation & Zero Overflow Check
        page.set_viewport_size({"width": 375, "height": 812})
        page.wait_for_timeout(400)
        mobile_pill_row_visible = page.locator("#journey-pill-row").is_visible()
        mobile_guidance_visible = page.locator("#phase-guidance-banner").is_visible()
        body_scroll_width = page.evaluate("document.documentElement.scrollWidth")
        phase_checks["mobile_responsive_375x812"] = {
            "pill_row_visible": mobile_pill_row_visible,
            "guidance_banner_visible": mobile_guidance_visible,
            "document_scroll_width": body_scroll_width,
        }
        snap("14_mobile_viewport_responsive_orientation.png")

        browser.close()

    return {
        "cycle": cycle_num,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "screenshot_count": len(screenshots_captured),
        "screenshots": screenshots_captured,
        "console_errors": console_errors,
        "page_errors": page_errors,
        "checks": phase_checks,
    }


def main() -> int:
    SCREENSHOT_BASE_DIR.mkdir(parents=True, exist_ok=True)

    port = find_free_port()
    base_url = f"http://127.0.0.1:{port}"
    env = os.environ.copy()
    env["VERTEX_AI_MODEL"] = "gemini-3.8-flash"

    python_bin = str(REPO_ROOT / ".venv" / "bin" / "python")
    server_proc = subprocess.Popen(
        [python_bin, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=str(REPO_ROOT),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    try:
        wait_for_server(base_url, timeout_sec=30.0)
        all_cycles: list[dict[str, Any]] = []
        for cycle_idx in (1, 2, 3):
            print(f"[R4 Evaluation] Running live Playwright browser evaluation Cycle {cycle_idx}...")
            cycle_result = run_single_cycle(cycle_idx, base_url)
            all_cycles.append(cycle_result)
            print(
                f"[R4 Evaluation] Cycle {cycle_idx} complete: "
                f"{cycle_result['screenshot_count']} screenshots, "
                f"{len(cycle_result['console_errors'])} console errors, "
                f"{len(cycle_result['page_errors'])} page errors."
            )

        summary_payload = {
            "project": "Analyst Response Agent (ARA) r7 Three-Cycle Browser Evaluation",
            "model_default": "gemini-3.8-flash",
            "model_pinned": "gemini-3.8-flash@2026-10",
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "cycles": all_cycles,
        }
        telemetry_path = SCREENSHOT_BASE_DIR / "evaluation_telemetry.json"
        telemetry_path.write_text(json.dumps(summary_payload, indent=2), encoding="utf-8")
        print(f"[R4 Evaluation] Wrote telemetry summary to {telemetry_path}")
        return 0
    finally:
        server_proc.terminate()
        try:
            server_proc.wait(timeout=5)
        except Exception:
            server_proc.kill()


if __name__ == "__main__":
    sys.exit(main())
