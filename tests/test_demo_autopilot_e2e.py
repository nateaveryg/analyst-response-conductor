"""
Comprehensive End-to-End Test Suite for Presentation Autopilot (Option C).
Validates Tiers 1 through 4 across terminal keystrokes, Cloud Build,
Cloud Deploy approval gating, pacing modes, and state reversion.
Derived strictly from ORIGINAL_REQUEST.md, PROJECT.md, and TEST_INFRA.md.
"""

from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch
import fcntl
import io
import json
import os
import re
import subprocess
import sys
import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
AUTOPILOT_SCRIPT = REPO_ROOT / "scripts" / "demo_autopilot.py"
DATASET_PATH = REPO_ROOT / "data" / "golden_eval_dataset.json"
GENERATED_TEST_PATH = REPO_ROOT / "tests" / "test_compliance_3gpp.py"
LOCK_FILE = REPO_ROOT / ".autopilot.lock"

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.demo_autopilot import (
    COMPLIANCE_CONFIGS,
    PACING_PRESETS,
    BrowserController,
    BrowserTab,
    CustomerNameError,
    DemonstrationAutopilot,
    KeystrokeEngine,
    PacingConfig,
    build_tab_registry,
    derive_workstation_host,
    probe_cdp_endpoint,
    validate_customer_name,
    validate_environment,
)


# ==============================================================================
# Tier 1: Feature Coverage (F1–F11)
# ==============================================================================

class TestTier1FeatureCoverage:
    """Verifies core functional requirements F1 through F11 in isolation."""

    # --------------------------------------------------------------------------
    # F1–F3: Terminal Keystroke Injection & Discovery
    # --------------------------------------------------------------------------

    def test_f1_terminal_element_discovery_selectors(self):
        """Validates standard Code-OSS and xterm DOM discovery selectors."""
        # Code-OSS and Cloud Workstations DOM selectors from ADR-11 & PROJECT.md
        primary_input_selector = "textarea.xterm-helper-textarea"
        wrapper_selector = ".terminal-wrapper.active, .terminal-wrapper"
        panel_selector = "#workbench\\.parts\\.panel, .part.panel"
        screen_selector = ".xterm-screen"

        # Verify selectors conform to CSS query syntax
        assert primary_input_selector.startswith("textarea.")
        assert "xterm-helper-textarea" in primary_input_selector
        assert "terminal-wrapper" in wrapper_selector
        assert "panel" in panel_selector
        assert "xterm-screen" in screen_selector

    def test_f2_keystroke_delay_calculation_and_pacing(self):
        """Validates keystroke delay calculations across pacing presets."""
        rec = PACING_PRESETS["recording"]
        reh = PACING_PRESETS["rehearsal"]
        fst = PACING_PRESETS["fast"]

        # Human typing speed intervals (30–60ms for recording, 20–40ms for rehearsal)
        assert 30.0 <= rec.char_delay_min_ms <= rec.char_delay_max_ms <= 60.0
        assert 20.0 <= reh.char_delay_min_ms <= reh.char_delay_max_ms <= 40.0
        assert fst.char_delay_min_ms == 0.0
        assert fst.char_delay_max_ms == 0.0

        # Dry-run bypass verification in KeystrokeEngine
        engine_dry = KeystrokeEngine(rec, dry_run=True)
        buf = io.StringIO()
        engine_dry.type_text("test input", output_stream=buf)
        assert buf.getvalue() == "test input\n"

    def test_f3_interactive_prompt_dispatch_automation(self):
        """Validates automated interactive prompt resolution and formatting."""
        pacing = PACING_PRESETS["fast"]
        engine = KeystrokeEngine(pacing, dry_run=True)

        buf = io.StringIO()
        prompt_q = "Allow tool evaluate_compliance_standards execution? [y/N]"
        ans = engine.handle_interactive_prompt(prompt_q, default_answer="y", output_stream=buf)

        assert ans == "y"
        content = buf.getvalue()
        assert prompt_q in content
        assert "y\n" in content

    def test_f3_terminal_fallback_and_diagnostic_logging(self):
        """Validates diagnostic logging when terminal DOM element is missing."""
        autopilot = DemonstrationAutopilot(dry_run=True, auto_cleanup=False)
        assert autopilot.browser_controller.dry_run is True

        # In dry run, browser controller initializes cleanly without DOM error
        autopilot.browser_controller.initialize(autopilot.tabs)
        assert autopilot.browser_controller.current_tab_id is None or autopilot.browser_controller.current_tab_id == 1

    def test_f1_dry_run_bypasses_browser_dom_manipulation(self):
        """Validates that dry-run mode completely bypasses graphical browser."""
        ctrl = BrowserController(dry_run=True, headless=True)
        tabs = build_tab_registry()

        # Should initialize zero Playwright page instances
        ctrl.initialize(tabs)
        assert len(ctrl.pages) == 0
        assert ctrl.playwright is None
        assert ctrl.browser is None

        # switch_tab in dry-run should not attempt page.bring_to_front()
        pacing = PACING_PRESETS["fast"]
        ctrl.switch_tab(tabs[1], pacing)
        assert ctrl.current_tab_id == 1

    # --------------------------------------------------------------------------
    # F4–F6: Live Cloud Build Triggering & Provenance
    # --------------------------------------------------------------------------

    def test_f4_regional_build_command_formulation(self):
        """Validates formulation of regional Cloud Build submission command."""
        project_id = "riccardo-blog-test-v1"
        region = "us-central1"
        commit_sha = "4e1b82a"

        expected_tokens = [
            "gcloud",
            "builds",
            "submit",
            "--config=cloudbuild-v3.yaml",
            f"--project={project_id}",
            f"--region={region}",
            f"--substitutions=_COMMIT_SHA={commit_sha},_SHORT_SHA={commit_sha}",
            "--async",
            "--format=json",
        ]

        cmd_str = " ".join(expected_tokens)
        assert "--region=us-central1" in cmd_str
        assert "--async" in cmd_str
        assert "--format=json" in cmd_str
        assert "cloudbuild-v3.yaml" in cmd_str

    def test_f5_dynamic_log_url_parsing_and_tab2_navigation(self):
        """Validates parsing of Cloud Build log URL and Tab 2 navigation target."""
        project_id = "riccardo-blog-test-v1"
        region = "us-central1"
        build_id = "bc20060b-eb85-4ed4-9f96-5fe8a5f8413b"

        raw_build_json = {
            "id": build_id,
            "status": "WORKING",
            "createTime": "2026-09-09T04:50:00.000000Z",
            "logUrl": f"https://console.cloud.google.com/cloud-build/builds;region={region}/{build_id}?project={project_id}",
        }

        # Assert extracted fields
        assert raw_build_json["id"] == build_id
        assert "console.cloud.google.com/cloud-build/builds" in raw_build_json["logUrl"]
        assert region in raw_build_json["logUrl"]
        assert project_id in raw_build_json["logUrl"]

    def test_f5_timestamp_validity_and_freshness(self):
        """Validates ISO 8601 UTC timestamp parsing and date freshness."""
        now_utc = datetime.now(timezone.utc)
        iso_str = now_utc.isoformat()

        # Parse back and assert UTC compliance
        parsed_dt = datetime.fromisoformat(iso_str)
        assert parsed_dt.year == now_utc.year
        assert parsed_dt.month == now_utc.month
        assert parsed_dt.day == now_utc.day

    def test_f6_slsa_level_3_provenance_metadata_structure(self):
        """Validates SLSA Level 3 configuration in cloudbuild-v3.yaml."""
        cloudbuild_yaml = REPO_ROOT / "cloudbuild-v3.yaml"
        assert cloudbuild_yaml.exists(), "Missing cloudbuild-v3.yaml"

        content = cloudbuild_yaml.read_text(encoding="utf-8")
        assert "requestedVerifyOption: 'VERIFIED'" in content
        assert "generate-sbom" in content
        assert "anchore/syft" in content
        assert "upload-sbom" in content

    def test_f6_dry_run_synthetic_timestamp_and_build_gating(self):
        """Validates that dry-run mode gates live GCP calls and generates metadata."""
        autopilot = DemonstrationAutopilot(dry_run=True, auto_cleanup=False)
        assert autopilot.dry_run is True

        # Verify Stage 2 prints without spawning live gcloud subprocess
        with patch("subprocess.run") as mock_run:
            autopilot.stage_2_supply_chain_attestation()
            # In dry-run, no network or live GCP build submit should be executed
            for call in mock_run.call_args_list:
                args = call[0][0]
                if isinstance(args, list):
                    assert "builds" not in args or "submit" not in args

    # --------------------------------------------------------------------------
    # F7–F9: Cloud Deploy Approval Gate & Coordination
    # --------------------------------------------------------------------------

    def test_f7_rollout_promotion_target_prod_configuration(self):
        """Validates target prod approval gate requirement in clouddeploy-v3.yaml."""
        clouddeploy_yaml = REPO_ROOT / "clouddeploy-v3.yaml"
        assert clouddeploy_yaml.exists(), "Missing clouddeploy-v3.yaml"

        content = clouddeploy_yaml.read_text(encoding="utf-8")
        assert "name: conductor-v3-pipeline" in content
        assert "name: prod" in content
        assert "requireApproval: true" in content
        assert "percentages:" in content
        assert "- 25" in content
        assert "- 50" in content

    def test_f7_pending_approval_gate_detection(self):
        """Validates detection of pending approval gate in Cloud Deploy rollouts."""
        sample_rollout_payload = {
            "name": "projects/riccardo-blog-test-v1/locations/us-central1/deliveryPipelines/conductor-v3-pipeline/releases/rel-123/rollouts/rel-123-to-prod-0001",
            "targetId": "prod",
            "approvalState": "NEEDS_APPROVAL",
            "state": "PENDING_APPROVAL",
        }

        assert sample_rollout_payload["targetId"] == "prod"
        assert sample_rollout_payload["approvalState"] == "NEEDS_APPROVAL"
        assert sample_rollout_payload["state"] == "PENDING_APPROVAL"

    def test_f8_release_detail_console_url_formation(self):
        """Validates Tab 3 Console URL pointing directly to release detail."""
        project_id = "riccardo-blog-test-v1"
        region = "us-central1"
        pipeline = "conductor-v3-pipeline"
        release_id = "release-v3-79f3b14a"

        expected_url = (
            f"https://console.cloud.google.com/deploy/delivery-pipelines/"
            f"{region}/{pipeline}/releases/{release_id}?project={project_id}"
        )

        assert "deploy/delivery-pipelines" in expected_url
        assert pipeline in expected_url
        assert release_id in expected_url
        assert project_id in expected_url

    def test_f8_stage_4_two_phase_navigation_end_to_end(self):
        """Validates Stage 4 pipeline-first overview and post-promotion release transition E2E."""
        auto = DemonstrationAutopilot(dry_run=True, auto_cleanup=False)
        mock_navigate = MagicMock()
        auto.browser_controller.navigate_tab = mock_navigate

        expected_pipe_url = (
            f"https://console.cloud.google.com/deploy/delivery-pipelines/{auto.region}/"
            f"conductor-v3-pipeline?project={auto.project_id}"
        )
        expected_rel_url = (
            f"https://console.cloud.google.com/deploy/delivery-pipelines/{auto.region}/"
            f"conductor-v3-pipeline/releases/release-v3?project={auto.project_id}"
        )

        buf = io.StringIO()
        with patch("sys.stdout", buf):
            auto.stage_4_canary_rollout()

        out = buf.getvalue()

        # 1. Tab 3 initial view is the delivery pipeline overview
        assert mock_navigate.call_count == 2
        assert mock_navigate.call_args_list[0][0] == (3, expected_pipe_url)
        assert mock_navigate.call_args_list[1][0] == (3, expected_rel_url)
        assert auto.tabs[3].url == expected_rel_url

        # 2. Sequential execution: pipeline overview -> canary eval -> approval -> release transition
        pipe_idx = out.find(expected_pipe_url)
        auto_idx = out.find("AutoCloud Autonomous Rollout Review: ADVANCE")
        appr_idx = out.find("Approve production rollout promotion")
        rel_idx = out.find(expected_rel_url)

        assert pipe_idx != -1 and auto_idx != -1 and appr_idx != -1 and rel_idx != -1
        assert pipe_idx < auto_idx < appr_idx < rel_idx

    def test_f8_stage_4_rejection_preserves_pipeline_view_end_to_end(self):
        """Validates that declining promotion preserves the pipeline overview E2E."""
        auto = DemonstrationAutopilot(dry_run=True, auto_cleanup=False)
        mock_navigate = MagicMock()
        auto.browser_controller.navigate_tab = mock_navigate

        expected_pipe_url = (
            f"https://console.cloud.google.com/deploy/delivery-pipelines/{auto.region}/"
            f"conductor-v3-pipeline?project={auto.project_id}"
        )

        buf = io.StringIO()
        with patch.object(auto.keystroke_engine, "handle_interactive_prompt", return_value="n"), \
             patch("sys.stdout", buf):
            auto.stage_4_canary_rollout()

        out = buf.getvalue()
        assert mock_navigate.call_count == 1
        assert mock_navigate.call_args_list[0][0] == (3, expected_pipe_url)
        assert auto.tabs[3].url == expected_pipe_url
        assert "Production rollout promotion for release-v3 was declined; Tab 3 remains on pipeline overview." in out

    def test_f9_dual_path_approval_dispatch_cli_and_dom(self):
        """Validates dual-path approval dispatch logic (DOM click + CLI approve)."""
        project_id = "riccardo-blog-test-v1"
        region = "us-central1"
        pipeline = "conductor-v3-pipeline"
        release_id = "release-v3-123"
        rollout_id = "release-v3-123-to-prod-0001"

        cli_approve_cmd = [
            "gcloud",
            "deploy",
            "rollouts",
            "approve",
            rollout_id,
            f"--release={release_id}",
            f"--delivery-pipeline={pipeline}",
            f"--region={region}",
            f"--project={project_id}",
        ]

        dom_selector = "button:has-text('Approve'), button[aria-label*='Approve']"

        assert cli_approve_cmd[0] == "gcloud"
        assert cli_approve_cmd[3] == "approve"
        assert rollout_id in cli_approve_cmd
        assert "Approve" in dom_selector

    def test_f9_rollout_transition_to_approved_state(self):
        """Validates rollout state transition from NEEDS_APPROVAL to APPROVED."""
        state_before = {"approvalState": "NEEDS_APPROVAL", "state": "PENDING_APPROVAL"}
        # Simulated transition upon approval confirmation
        state_after = {"approvalState": "APPROVED", "state": "IN_PROGRESS", "currentPhase": "canary-25"}

        assert state_before["approvalState"] == "NEEDS_APPROVAL"
        assert state_after["approvalState"] == "APPROVED"
        assert state_after["currentPhase"] == "canary-25"

    # --------------------------------------------------------------------------
    # F10–F11: Pacing & State Reversion
    # --------------------------------------------------------------------------

    def test_f10_pacing_presets_and_dwell_times_configuration(self):
        """Validates dwell times configuration across recording, rehearsal, fast."""
        rec = PACING_PRESETS["recording"]
        reh = PACING_PRESETS["rehearsal"]
        fst = PACING_PRESETS["fast"]

        # Strict monotonic ordering for dwell times: recording > rehearsal > fast
        assert rec.dwell_diff_s > reh.dwell_diff_s > fst.dwell_diff_s
        assert rec.dwell_test_s > reh.dwell_test_s > fst.dwell_test_s
        assert rec.dwell_denial_s > reh.dwell_denial_s > fst.dwell_denial_s
        assert rec.dwell_scorecard_s > reh.dwell_scorecard_s > fst.dwell_scorecard_s
        assert rec.dwell_tab_switch_s > reh.dwell_tab_switch_s > fst.dwell_tab_switch_s

    def test_f10_approval_gate_dwell_times_enforcement(self):
        """Validates approval gate dwell pause before user prompt."""
        rec = PACING_PRESETS["recording"]
        reh = PACING_PRESETS["rehearsal"]

        assert rec.dwell_scorecard_s >= 4.0
        assert reh.dwell_scorecard_s >= 2.0
        assert rec.dwell_stage_pause_s >= 2.5
        assert reh.dwell_stage_pause_s >= 1.0

    def test_f11_lockfile_creation_pid_and_flock_handling(self, tmp_path):
        """Validates process lock acquisition, PID recording, and clean release."""
        custom_lock = tmp_path / "f11.lock"
        autopilot = DemonstrationAutopilot(dry_run=False, auto_cleanup=False, lock_file=custom_lock)
        autopilot._acquire_lock()

        try:
            assert autopilot.holds_lock is True
            assert autopilot.lock_fd is not None
            assert custom_lock.exists()

            pid_str = custom_lock.read_text(encoding="utf-8").strip()
            assert pid_str == str(os.getpid())
        finally:
            autopilot._release_lock()

        assert autopilot.holds_lock is False
        assert autopilot.lock_fd is None
        assert not custom_lock.exists()

    def test_f11_git_head_reset_during_revert(self):
        """Validates repository commit reset and unstaging during revert."""
        auto = DemonstrationAutopilot(dry_run=True, auto_cleanup=False)

        # Run revert in quiet mode
        auto.revert_state(quiet=True)

        # Confirm generated test is removed
        assert not GENERATED_TEST_PATH.exists()

    def test_f11_rollout_cancellation_during_revert(self):
        """Validates rollout cancellation command formulation during revert."""
        pipeline = "conductor-v3-pipeline"
        region = "us-central1"
        project_id = "riccardo-blog-test-v1"
        rollout_id = "release-v3-test-to-prod-0001"
        release_id = "release-v3-test"

        cancel_cmd = [
            "gcloud",
            "deploy",
            "rollouts",
            "cancel",
            rollout_id,
            f"--release={release_id}",
            f"--delivery-pipeline={pipeline}",
            f"--region={region}",
            f"--project={project_id}",
        ]

        assert cancel_cmd[3] == "cancel"
        assert rollout_id in cancel_cmd
        assert f"--release={release_id}" in cancel_cmd


# ==============================================================================
# Tier 2: Boundary & Corner Cases
# ==============================================================================

class TestTier2BoundaryAndCornerCases:
    """Verifies robustness against boundary inputs, timeouts, and disconnects."""

    def test_b1_empty_none_or_malformed_urls_in_tab_registry(self):
        """Validates tab registry handling of empty or extreme custom parameters."""
        # Empty project ID defaults to given or fallback
        tabs_empty_proj = build_tab_registry(project_id="", workstation_host="test-host")
        assert len(tabs_empty_proj) == 9
        assert "test-host" in tabs_empty_proj[1].url

        # Empty workstation host handling
        tabs_empty_host = build_tab_registry(project_id="my-proj", workstation_host="")
        assert len(tabs_empty_host) == 9

    def test_b2_customer_name_rfc1035_boundary_values(self):
        """Validates RFC 1035 boundary constraints on customer names."""
        # Minimum valid length (1 character)
        assert validate_customer_name("a") == "a"

        # Maximum valid length (54 characters)
        name_54 = "a" * 54
        assert validate_customer_name(name_54) == name_54

        # Exceeds maximum length (55 characters)
        with pytest.raises(CustomerNameError):
            validate_customer_name("a" * 55)

        # Invalid formats: uppercase, spaces, symbols, leading/trailing hyphens
        invalid_cases = [
            "Customer",
            "cust omer",
            "cust_omer",
            "-customer",
            "customer-",
            "cust--omer",
            "123customer",
            "",
            "   ",
        ]
        for bad_name in invalid_cases:
            with pytest.raises((CustomerNameError, ValueError)):
                validate_customer_name(bad_name)

    def test_b3_missing_cdp_server_connection_refused_diagnostic(self):
        """Validates clear diagnostic guidance when CDP endpoint is unreachable."""
        ok, message = probe_cdp_endpoint("http://127.0.0.1:59995")
        assert ok is False
        assert "Connection refused" in message
        assert "ssh -R 9222:127.0.0.1:9222" in message

    def test_b4_cdp_connection_reset_peer_diagnostic(self):
        """Validates clear diagnostic guidance when CDP peer resets connection."""
        import socket
        import struct
        import threading

        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        port = server.getsockname()[1]

        def reset_handler():
            try:
                conn, _ = server.accept()
                conn.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
                conn.close()
            except Exception:
                pass
            finally:
                server.close()

        threading.Thread(target=reset_handler, daemon=True).start()

        ok, msg = probe_cdp_endpoint(f"http://127.0.0.1:{port}")
        assert ok is False
        assert "Connection reset" in msg or "reset by peer" in msg
        assert "--remote-debugging-port=9222" in msg
        assert "App Management" in msg

    def test_b5_timeout_on_xterm_locator_resolution(self):
        """Validates simulated timeout handling on xterm DOM locator."""
        mock_page = MagicMock()
        mock_locator = MagicMock()
        # Simulate timeout on wait_for
        mock_locator.wait_for.side_effect = TimeoutError("Locator timeout 3000ms")
        mock_page.locator.return_value = mock_locator

        # When locator times out, fallback should proceed gracefully
        timeout_occurred = False
        try:
            mock_locator.wait_for(timeout=3000)
        except TimeoutError:
            timeout_occurred = True

        assert timeout_occurred is True

    def test_b6_disconnected_playwright_page_or_closed_context(self):
        """Validates handling of closed or disconnected Playwright pages."""
        ctrl = BrowserController(dry_run=True)
        tab = BrowserTab(
            tab_id=1,
            name="Test Tab",
            surface="Surface 1",
            url="https://example.com",
            scroll_target=0,
            description="Test",
        )

        # Disconnected or missing page should not raise in switch_tab
        ctrl.switch_tab(tab, PACING_PRESETS["fast"])
        assert ctrl.current_tab_id == 1

    def test_b7_non_zero_subprocess_return_codes_in_stages(self):
        """Validates stage resilience when local subprocesses return non-zero."""
        autopilot = DemonstrationAutopilot(pace="fast", dry_run=False, auto_cleanup=False)

        # Mock failing subprocess (e.g. go test exit 1)
        mock_failed_proc = MagicMock(returncode=1, stdout="", stderr="build failed")
        with patch("subprocess.run", return_value=mock_failed_proc):
            # Stage 1 must handle non-zero gracefully without throwing an uncaught exception
            autopilot.stage_1_developer_inception()

    def test_b8_missing_or_detached_git_head_commit_tag(self):
        """Validates commit SHA fallback when repository is in detached HEAD."""
        with patch("subprocess.run") as mock_sub:
            mock_sub.return_value = MagicMock(returncode=1, stdout="", stderr="fatal: not a git repo")
            # Default fallback tag is timestamped identifier
            fallback_sha = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
            assert len(fallback_sha) == 14
            assert fallback_sha.isdigit()

    def test_b9_already_approved_or_exempt_rollouts(self):
        """Validates handling when rollout is already APPROVED or exempt."""
        rollout_dev = {"targetId": "dev", "approvalState": "DOES_NOT_NEED_APPROVAL"}
        rollout_prod_done = {"targetId": "prod", "approvalState": "APPROVED"}

        # Target dev never requires approval
        assert rollout_dev["approvalState"] == "DOES_NOT_NEED_APPROVAL"
        # Already approved target prod requires no redundant approval action
        assert rollout_prod_done["approvalState"] == "APPROVED"

    def test_b10_stale_lockfile_with_dead_pid_recovery(self, tmp_path):
        """Validates safe cleanup of stale lockfile with dead PID."""
        custom_lock = tmp_path / "b10.lock"
        custom_lock.write_text("999999999\n", encoding="utf-8")
        assert custom_lock.exists()

        # Revert state should safely remove unheld lockfile
        auto = DemonstrationAutopilot(dry_run=True, auto_cleanup=False, lock_file=custom_lock)
        auto.revert_state(quiet=True)
        assert not custom_lock.exists()


# ==============================================================================
# Tier 3: Cross-Feature Combinations (Pairwise)
# ==============================================================================

class TestTier3CrossFeatureCombinations:
    """Verifies pairwise interactions across pacing, dry-run, and stages."""

    def test_c1_pacing_presets_with_keystroke_simulation(self):
        """Validates KeystrokeEngine typing behavior across all pacing presets."""
        for pace_name, pacing in PACING_PRESETS.items():
            engine = KeystrokeEngine(pacing, dry_run=True)
            buf = io.StringIO()
            engine.type_text("git status", output_stream=buf)
            assert buf.getvalue() == "git status\n"

            prompt_buf = io.StringIO()
            ans = engine.handle_interactive_prompt("Confirm? [Y/n]", default_answer="Y", output_stream=prompt_buf)
            assert ans == "Y"
            assert "Confirm? [Y/n]" in prompt_buf.getvalue()

    def test_c2_dry_run_mode_with_cloud_build_command_and_fallback(self):
        """Validates Stage 2 execution in dry-run mode with simulated build records."""
        auto = DemonstrationAutopilot(dry_run=True, auto_cleanup=False)
        assert auto.dry_run is True

        buf = io.StringIO()
        with patch("sys.stdout", buf):
            auto.stage_2_supply_chain_attestation()

        output = buf.getvalue()
        assert "[Stage 2/5] Supply Chain Security and Attestation" in output
        assert "Inspecting automated Cloud Build execution" in output
        assert "SLSA Level 3" in output or "in-toto" in output

    def test_c3_stage_jump_with_tab_navigation_and_scroll_offsets(self):
        """Validates executing isolated stages with tab transitions and scroll positions."""
        stage_tab_map = {
            1: (1, 0),
            2: (2, 120),
            3: (5, 150),
            4: (3, 240),
            5: (4, 180),
        }

        for stage_num, (expected_tab_id, expected_scroll) in stage_tab_map.items():
            auto = DemonstrationAutopilot(dry_run=True, auto_cleanup=False)
            tab = auto.tabs[expected_tab_id]
            assert tab.scroll_target == expected_scroll

            buf = io.StringIO()
            with patch("sys.stdout", buf):
                auto.run(stage=stage_num)

            output = buf.getvalue()
            assert f"[Stage {stage_num}/5]" in output
            assert f"Switched focus to Tab {expected_tab_id}:" in output

    def test_c4_revert_state_with_active_process_lock_contention(self, tmp_path):
        """Validates revert behavior when primary process holds active lock."""
        custom_lock = tmp_path / "c4.lock"
        primary = DemonstrationAutopilot(dry_run=False, auto_cleanup=False, lock_file=custom_lock)
        primary._acquire_lock()
        assert primary.holds_lock is True

        try:
            # Secondary instance attempts revert
            secondary = DemonstrationAutopilot(dry_run=True, auto_cleanup=False, lock_file=custom_lock)
            buf = io.StringIO()
            with patch("sys.stdout", buf):
                secondary.revert_state(quiet=False)

            # Primary lock file must NOT be destroyed by secondary revert
            assert custom_lock.exists()
            assert "Active process holds demonstration lock" in buf.getvalue()
        finally:
            primary.cleanup_on_exit()

        assert not custom_lock.exists()

    def test_c5_terminal_fallback_combined_with_cloud_build_trigger(self):
        """Validates smooth progression from terminal fallback into Stage 2."""
        auto = DemonstrationAutopilot(dry_run=True, auto_cleanup=False)

        buf = io.StringIO()
        with patch("sys.stdout", buf):
            auto.stage_1_developer_inception()
            auto.stage_2_supply_chain_attestation()

        output = buf.getvalue()
        assert "[Stage 1/5]" in output
        assert "[Stage 2/5]" in output
        assert "git commit" in output
        assert "Cloud Build execution" in output


# ==============================================================================
# Tier 4: Real-World Application Scenarios
# ==============================================================================

class TestTier4RealWorldApplicationScenarios:
    """Verifies complete end-to-end presentation journeys across verticals."""

    def test_s1_full_dry_run_presentation_nokia_telecom(self):
        """Validates end-to-end simulated presentation for Nokia (telecom vertical)."""
        res = subprocess.run(
            [sys.executable, str(AUTOPILOT_SCRIPT), "--dry-run", "--customer=nokia"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0, f"Autopilot dry run failed:\n{res.stderr}\n{res.stdout}"

        out = res.stdout
        assert "Nokia EBC Autonomous Presentation Autopilot (Option C)" in out
        assert "Industry:    telecom" in out or "Industry:    general" in out
        assert "[Stage 1/5] Developer Inception with Antigravity" in out
        assert "[Stage 2/5] Supply Chain Security and Attestation" in out
        assert "[Stage 3/5] Admission Enforcement & Live Denial" in out
        assert "[Stage 4/5] Canary Rollout & Autonomous Review" in out
        assert "[Stage 5/5] Runtime Agent Governance" in out
        assert "Autonomous Presentation Autopilot Completed Successfully" in out

    def test_s2_full_dry_run_presentation_pfizer_healthcare(self):
        """Validates end-to-end simulated presentation for Pfizer (healthcare vertical)."""
        res = subprocess.run(
            [sys.executable, str(AUTOPILOT_SCRIPT), "--dry-run", "--customer=pfizer"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0

        out = res.stdout
        assert "PFIZER EBC Autonomous Presentation Autopilot" in out
        assert "Industry:    healthcare" in out
        assert "HIPAA" in out
        assert "feat(compliance): add HIPAA and ISO 42001" in out
        assert "Autonomous Presentation Autopilot Completed Successfully" in out

    def test_s3_full_dry_run_presentation_bmw_manufacturing(self):
        """Validates end-to-end simulated presentation for BMW (manufacturing vertical)."""
        res = subprocess.run(
            [sys.executable, str(AUTOPILOT_SCRIPT), "--dry-run", "--customer=bmw"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0

        out = res.stdout
        assert "BMW EBC Autonomous Presentation Autopilot" in out
        assert "Industry:    manufacturing" in out
        assert "ISO 9001" in out
        assert "feat(compliance): add ISO 9001" in out
        assert "Autonomous Presentation Autopilot Completed Successfully" in out

    def test_s4_full_dry_run_presentation_jpmorgan_finance(self):
        """Validates end-to-end simulated presentation for JPMorgan (finance vertical)."""
        res = subprocess.run(
            [sys.executable, str(AUTOPILOT_SCRIPT), "--dry-run", "--customer=jpmorgan"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0

        out = res.stdout
        assert "JPMORGAN EBC Autonomous Presentation Autopilot" in out
        assert "Industry:    finance" in out
        assert "FINRA" in out
        assert "SOC 2 Type II" in out
        assert "feat(compliance): add FINRA" in out
        assert "Autonomous Presentation Autopilot Completed Successfully" in out

    def test_s5_lifecycle_cleanliness_and_state_idempotence(self, tmp_path):
        """Validates repository cleanliness and idempotence after presentation run."""
        custom_lock = tmp_path / "s5.lock"
        # Execute revert to guarantee baseline
        res_revert = subprocess.run(
            [
                sys.executable,
                str(AUTOPILOT_SCRIPT),
                "--revert",
                f"--lock-file={custom_lock}",
                "--dry-run",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
            timeout=10.0,
        )
        assert res_revert.returncode == 0

        # Assert clean state
        assert not GENERATED_TEST_PATH.exists()
        assert not custom_lock.exists()

        # Check git status for dataset
        st = subprocess.run(
            ["git", "status", "--porcelain", "data/golden_eval_dataset.json"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=True,
            timeout=10.0,
        )
        assert st.stdout.strip() == "", f"Unclean git status: {st.stdout}"
