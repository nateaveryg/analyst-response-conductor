"""
Test suite for Autonomous Demonstration Orchestrator (Option C).
Validates scripts/demo_autopilot.py arguments, tab registry, pacing,
keystroke engine, dry-run sequencing, and state cleanup.
"""

from pathlib import Path
import io
import json
import os
import re
import signal
import subprocess
import sys
import time
from unittest.mock import MagicMock, PropertyMock, call, mock_open, patch
import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
AUTOPILOT_SCRIPT = REPO_ROOT / "scripts" / "demo_autopilot.py"
DATASET_PATH = REPO_ROOT / "data" / "golden_eval_dataset.json"
GENERATED_TEST_PATH = REPO_ROOT / "tests" / "test_compliance_3gpp.py"

# Add repository root to path for direct module imports
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.demo_autopilot import (
    PACING_PRESETS,
    BrowserController,
    BrowserTab,
    DemonstrationAutopilot,
    KeystrokeEngine,
    PacingConfig,
    main,
    build_tab_registry,
    apply_target_environment,
    derive_workstation_host,
    derive_workstation_name,
    format_workstation_startup_guidance,
    format_interactive_prompt,
    format_browser_connection_guidance,
    print_macos_connection_guidance,
    probe_cdp_endpoint,
    probe_cloud_workstation,
    validate_cdp_timeout,
    validate_environment,
    wait_for_cdp_tunnel,
    build_workstation_navigate_cmd,
    WORKSTATION_NAVIGATE_CMD,
    WORKSTATION_REPO_DIR,
    format_antigravity_diff,
    render_antigravity_diff_view,
    ANTIGRAVITY_TOS_MARKERS,
    ensure_antigravity_persistent_agreement,
    TeleprompterCard,
    format_teleprompter_card,
    render_teleprompter_card,
    TELEPROMPTER_CARDS,
    probe_iam_permissions,
    probe_artifact_guard_service,
)
from scripts.seed_3gpp_compliance import (
    seed_compliance,
    show_diff,
    revert_compliance,
)


class TestDemoAutopilot:
    """Verifies Option C presentation autopilot architecture and CLI."""

    def test_script_exists_and_executable(self):
        """Validates that scripts/demo_autopilot.py exists and is executable."""
        assert AUTOPILOT_SCRIPT.exists(), f"Missing {AUTOPILOT_SCRIPT}"
        assert os.access(AUTOPILOT_SCRIPT, os.X_OK), "Script is not executable"

        content = AUTOPILOT_SCRIPT.read_text(encoding="utf-8")
        assert content.startswith("#!/usr/bin/env python3"), "Missing python3 shebang"

    def test_tab_registry_and_three_surfaces(self):
        """Validates 9 browser tabs mapped across presentation surfaces."""
        tabs = build_tab_registry(
            project_id="test-proj-123",
            workstation_host="custom-host.cloudworkstations.dev",
        )
        assert len(tabs) == 9, f"Expected 9 presentation tabs, got {len(tabs)}"

        # Tab 1: Workstation IDE
        assert tabs[1].name == "Cloud Workstations Browser IDE"
        assert "custom-host.cloudworkstations.dev" in tabs[1].url
        assert "Surface 1: Sovereign Developer Cockpit" in tabs[1].surface

        # Tab 2: Cloud Build & Developer Connect
        assert tabs[2].name == "Cloud Build History & Developer Connect"
        assert "test-proj-123" in tabs[2].url
        assert "region=us-central1" in tabs[2].url
        assert "Surface 3: Enterprise Control Plane" in tabs[2].surface

        # Tab 3: Cloud Deploy
        assert tabs[3].name == "Cloud Deploy Delivery Pipelines"
        assert "deploy/delivery-pipelines" in tabs[3].url
        assert "test-proj-123" in tabs[3].url

        # Tab 4: Cloud Run
        assert tabs[4].name == "Cloud Run Services"
        assert "test-proj-123" in tabs[4].url
        assert "conductor-v3-backend-prod" in tabs[4].url

        # Tab 5: Binary Authorization
        assert tabs[5].name == "Binary Authorization Platform Policy"
        assert "security/binary-authorization" in tabs[5].url
        assert "test-proj-123" in tabs[5].url

        # Tab 6: Artifact Registry
        assert tabs[6].name == "Artifact Registry (conductor-repo / conductor-v3)"
        assert "artifacts/docker" in tabs[6].url
        assert "conductor-repo" in tabs[6].url

        # Tab 7: AppHub Application Topology
        assert tabs[7].name == "AppHub Application Topology"
        assert "apphub/applications/details/" in tabs[7].url
        assert "conductor-app" in tabs[7].url
        assert "test-proj-123" in tabs[7].url

        # Tab 8: Developer Connect Insights / Cloud Hub Deployments
        assert tabs[8].name == "Developer Connect Insights / Cloud Hub Deployments"
        assert "cloud-hub/deployments" in tabs[8].url
        assert "test-proj-123" in tabs[8].url

        # Tab 9: Cloud Deploy DORA Metrics Scorecard
        assert tabs[9].name == "Cloud Deploy DORA Metrics Scorecard"
        assert "deploy/delivery-pipelines" in tabs[9].url
        assert "conductor-v3-pipeline" in tabs[9].url
        assert "test-proj-123" in tabs[6].url
        assert "Surface 3: Enterprise Control Plane" in tabs[6].surface

    def test_pacing_presets_and_dwell_times(self):
        """Validates recording, rehearsal, and fast pacing configurations."""
        assert "recording" in PACING_PRESETS
        assert "rehearsal" in PACING_PRESETS
        assert "fast" in PACING_PRESETS

        rec = PACING_PRESETS["recording"]
        reh = PACING_PRESETS["rehearsal"]
        fst = PACING_PRESETS["fast"]

        # Human typing speed intervals (30–60ms)
        assert 30.0 <= rec.char_delay_min_ms <= rec.char_delay_max_ms <= 65.0
        assert fst.char_delay_min_ms == 0.0

        # Dwell time ordering: recording > rehearsal > fast
        assert rec.dwell_diff_s > reh.dwell_diff_s > fst.dwell_diff_s
        assert rec.dwell_test_s > reh.dwell_test_s > fst.dwell_test_s
        assert rec.dwell_denial_s > reh.dwell_denial_s > fst.dwell_denial_s
        assert rec.dwell_scorecard_s > reh.dwell_scorecard_s > fst.dwell_scorecard_s

    def test_keystroke_engine_typing_and_prompt_handling(self):
        """Validates natural keystroke simulation and automated prompt handling."""
        pacing = PACING_PRESETS["fast"]
        engine = KeystrokeEngine(pacing, dry_run=True)

        buf = io.StringIO()
        engine.type_text("echo 'hello'", output_stream=buf)
        assert buf.getvalue().strip() == "echo 'hello'"

        prompt_buf = io.StringIO()
        resp = engine.handle_interactive_prompt("Continue [y/N]?", default_answer="y", output_stream=prompt_buf)
        assert resp == "y"
        assert "Continue [y/N]?" in prompt_buf.getvalue()

    def test_syntax_highlighted_diff_rendering(self):
        """Validates syntax-highlighted git diff generation."""
        autopilot = DemonstrationAutopilot(dry_run=True, auto_cleanup=False)
        sample_diff = "+  added line\n-  removed line"

        # Ensure diff rendering runs without exceptions
        autopilot.render_syntax_highlighted_diff(sample_diff)

    def test_environment_validation_helper(self):
        """Validates that environment validation discovers required repository assets."""
        all_ok, messages = validate_environment()
        assert all_ok is True
        assert len(messages) >= 4

    def test_dry_run_execution_all_stages(self):
        """Validates non-interactive --dry-run completes successfully with 5 stages."""
        res = subprocess.run(
            [sys.executable, str(AUTOPILOT_SCRIPT), "--dry-run"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0, f"Autopilot dry-run failed:\n{res.stderr}\n{res.stdout}"

        output = res.stdout
        assert "Nokia EBC Autonomous Presentation Autopilot (Option C)" in output
        assert "[Stage 1/5] Developer Inception with Antigravity" in output
        assert "[Stage 2/5] Supply Chain Security and Attestation" in output
        assert "[Stage 3/5] Admission Enforcement & Live Denial" in output
        assert "[Stage 4/5] Canary Rollout & Autonomous Review" in output
        assert "[Stage 5/5] Runtime Agent Governance" in output
        assert "Autonomous Presentation Autopilot Completed Successfully" in output

        # Assert key narrative outputs
        assert "data/golden_eval_dataset.json" in output
        assert "tests/test_compliance_3gpp.py" in output
        assert "HTTP 412 Precondition Failed" in output
        assert "AutoCloud Autonomous Rollout Review: ADVANCE" in output
        assert "X-Goog-Spiffe-Id" in output
        assert "Key takeaway:" in output

    def test_dry_run_single_stage_execution(self):
        """Validates executing a single selected demonstration stage via --stage."""
        res = subprocess.run(
            [sys.executable, str(AUTOPILOT_SCRIPT), "--dry-run", "--stage=3"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0
        output = res.stdout
        assert "[Stage 3/5] Admission Enforcement & Live Denial" in output
        assert "[Stage 1/5]" not in output
        assert "[Stage 2/5]" not in output
        assert "[Stage 4/5]" not in output
        assert "[Stage 5/5]" not in output

    def test_cli_argument_rejection_for_invalid_options(self):
        """Validates argument parsing rejects invalid pace and out-of-range stage."""
        # Invalid pace
        res_pace = subprocess.run(
            [sys.executable, str(AUTOPILOT_SCRIPT), "--dry-run", "--pace=ultrafast"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_pace.returncode != 0

        # Invalid stage (out of 1-5 range)
        res_stage = subprocess.run(
            [sys.executable, str(AUTOPILOT_SCRIPT), "--dry-run", "--stage=9"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_stage.returncode != 0

    def test_revert_flag_restores_clean_baseline(self, tmp_path):
        """Validates that --revert restores repository state."""
        custom_lock = tmp_path / "baseline_revert.lock"
        res = subprocess.run(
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
        assert res.returncode == 0
        assert "Baseline state verified" in res.stdout or "Restoring repository" in res.stdout

        # Verify generated test does not exist after revert
        assert not GENERATED_TEST_PATH.exists()

    def test_google_writing_style_in_script_docstrings(self):
        """Validates that script docstrings and comments adhere to Google Writing Style."""
        content = AUTOPILOT_SCRIPT.read_text(encoding="utf-8")

        # Extract docstrings and comments
        docstring_pattern = re.compile(r'"""(.*?)"""', re.DOTALL)
        for match in docstring_pattern.finditer(content):
            doc = match.group(1).strip()
            for line in doc.splitlines():
                l = line.strip()
                if not l:
                    continue
                for sentence in re.split(r"(?<=[.!?])\s+", l):
                    sentence_clean = sentence.strip()
                    if sentence_clean:
                        words = sentence_clean.split()
                        assert len(words) < 20, (
                            f"Docstring sentence exceeds 19 words ({len(words)}): '{sentence_clean}'"
                        )

    def test_tab_transitions_and_scroll_offsets_in_dry_run(self):
        """Validates tab transitions and scroll offsets are displayed in dry-run mode."""
        res = subprocess.run(
            [sys.executable, str(AUTOPILOT_SCRIPT), "--dry-run"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0
        output = res.stdout
        assert "[Tab Transition] Switched focus to Tab 1: Cloud Workstations Browser IDE" in output
        assert "[Tab Transition] Switched focus to Tab 2: Cloud Build History" in output
        assert "[Tab Transition] Switched focus to Tab 6: Artifact Registry" in output
        assert "[Tab Transition] Switched focus to Tab 5: Binary Authorization Platform Policy" in output
        assert "[Tab Transition] Switched focus to Tab 3: Cloud Deploy Delivery Pipelines" in output
        assert "[Tab Transition] Navigated Tab 3 to promoted release overview: release-v3" in output
        assert "[Tab Transition] Switched focus to Tab 4: Cloud Run Services" in output
        assert "conductor-v3-pipeline?project=" in output
        assert "conductor-v3-pipeline/releases/release-v3?project=" in output
        assert "Scroll:  0px" in output
        assert "Scroll:  120px" in output
        assert "Scroll:  100px" in output
        assert "Scroll:  150px" in output
        assert "Scroll:  240px" in output
        assert "Scroll:  180px" in output

    def test_interactive_prompt_handling_in_stages(self):
        """Validates automated interactive prompt resolution in stages 1 and 4."""
        res = subprocess.run(
            [sys.executable, str(AUTOPILOT_SCRIPT), "--dry-run"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0
        output = res.stdout
        assert "Allow tool evaluate_compliance_standards execution? [y/N] y" in output
        assert "Approve production rollout promotion for release-v3? [Y/n] Y" in output

    def test_industry_and_customer_parameter_handling(self):
        """Validates customer auto-detection and explicit industry configuration."""
        # Test customer auto-mapping
        res_pfizer = subprocess.run(
            [sys.executable, str(AUTOPILOT_SCRIPT), "--dry-run", "--customer=pfizer"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_pfizer.returncode == 0
        assert "Industry:    healthcare" in res_pfizer.stdout

        # Test explicit industry flag
        res_manuf = subprocess.run(
            [
                sys.executable,
                str(AUTOPILOT_SCRIPT),
                "--dry-run",
                "--customer=bmw",
                "--industry=manufacturing",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_manuf.returncode == 0
        assert "Industry:    manufacturing" in res_manuf.stdout

        # Test invalid industry flag
        res_invalid = subprocess.run(
            [sys.executable, str(AUTOPILOT_SCRIPT), "--dry-run", "--industry=aerospace"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_invalid.returncode != 0

    def test_process_lock_acquisition_and_release(self, tmp_path):
        """Validates lock file acquisition and clean release."""
        lock_path = tmp_path / "proc.lock"
        autopilot = DemonstrationAutopilot(dry_run=False, auto_cleanup=False, lock_file=lock_path)
        autopilot._acquire_lock()
        assert autopilot.holds_lock is True
        assert autopilot.lock_fd is not None
        assert lock_path.exists()
        autopilot._release_lock()
        assert autopilot.lock_fd is None
        assert not lock_path.exists()

    def test_adr_12_documentation_and_style(self):
        """Validates ADR-12 documentation completeness and Google Writing Style."""
        adr_path = (
            REPO_ROOT
            / "docs"
            / "adr"
            / "ADR-20260909-12-deterministic-presenter-inception-and-fail-safe-demonstration-architecture.md"
        )
        assert adr_path.exists(), f"Missing ADR-12 at {adr_path}"
        content = adr_path.read_text(encoding="utf-8")

        # Verify three-tier inception model coverage
        assert "Option A: Interactive Pairing" in content
        assert "Option B: Deterministic Seed Accelerator" in content
        assert "Option C: Autonomous Presentation Autopilot" in content

        # Verify sentences under 20 words
        in_code = False
        for line in content.splitlines():
            l = line.strip()
            if l.startswith("```"):
                in_code = not in_code
                continue
            if in_code or not l or l.startswith("---") or l.startswith("#"):
                continue
            clean = l
            if clean.startswith("|"):
                cells = [c.strip() for c in clean.split("|")[1:-1]]
                for cell in cells:
                    if cell.startswith(":") or set(cell) <= set("- :"):
                        continue
                    clean_cell = re.sub(r"\*\*([^*]+)\*\*", r"\1", cell)
                    clean_cell = re.sub(r"`([^`]+)`", r"\1", clean_cell)
                    clean_cell = clean_cell.strip('"')
                    clean_cell = re.sub(r"<br\s*/?>", ". ", clean_cell)
                    for s in re.split(r"(?<=[.!?])\s+", clean_cell):
                        if s.strip():
                            words = s.strip().split()
                            assert len(words) < 20, f"ADR-12 table sentence >= 20 words: '{s}'"
                continue
            clean = re.sub(r"^(?:- \[[ x]\]|-|\*|\d+\.)\s+", "", clean)
            clean = re.sub(r"^>\s*", "", clean)
            clean = clean.strip('"')
            clean = re.sub(r"\*\*([^*]+)\*\*", r"\1", clean)
            clean = re.sub(r"`([^`]+)`", r"\1", clean)
            for s in re.split(r"(?<=[.!?])\s+", clean):
                if s.strip():
                    words = s.strip().split()
                    assert len(words) < 20, f"ADR-12 sentence >= 20 words: '{s}'"

    def test_concurrent_instances_do_not_clobber_lock_file(self, tmp_path):
        """Validates that a secondary instance does not remove primary instance lock file."""
        lock_path = tmp_path / "concurrent.lock"
        instance1 = DemonstrationAutopilot(dry_run=False, auto_cleanup=False, lock_file=lock_path)
        instance1._acquire_lock()
        assert instance1.holds_lock is True
        assert lock_path.exists()

        # Launch secondary instance trying to acquire same lock
        instance2 = DemonstrationAutopilot(dry_run=False, auto_cleanup=False, lock_file=lock_path)
        instance2._acquire_lock()
        assert instance2.holds_lock is False
        assert instance2.lock_fd is None

        # Secondary instance shuts down and must not unlink instance 1 lock
        instance2.cleanup_on_exit()
        assert lock_path.exists()

        # Primary instance releases lock cleanly
        instance1.cleanup_on_exit()
        assert not lock_path.exists()

    def test_customer_workstation_host_derivation(self):
        """Validates that customer branding dynamically configures workstation URLs."""
        # Pfizer customer
        auto_pfizer = DemonstrationAutopilot(customer="pfizer", dry_run=True)
        assert "pfizer-ebc-demo" in auto_pfizer.tabs[1].url

        # BMW customer
        auto_bmw = DemonstrationAutopilot(customer="bmw", dry_run=True)
        assert "bmw-ebc-demo" in auto_bmw.tabs[1].url

        # Custom workstation host override
        custom_host = "bespoke.workstation.internal"
        auto_custom = DemonstrationAutopilot(
            customer="bmw",
            workstation_host=custom_host,
            dry_run=True,
        )
        assert custom_host in auto_custom.tabs[1].url

    def test_customer_name_validation_rejection(self):
        """Validates RFC 1035 format enforcement for customer names."""
        invalid_customers = [
            "Pfizer",
            "bmw m3",
            "jpmorgan!",
            "-leading-hyphen",
            "123corp",
        ]
        for name in invalid_customers:
            res = subprocess.run(
                [sys.executable, str(AUTOPILOT_SCRIPT), "--dry-run", f"--customer={name}"],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            assert res.returncode != 0, f"Expected rejection for '{name}'"

    def test_revert_removes_stale_lock_file(self, tmp_path):
        """Validates that --revert removes orphaned lock files from crashes."""
        lock_file = tmp_path / "stale.lock"
        lock_file.write_text("12345\n", encoding="utf-8")
        assert lock_file.exists()

        tmp_lock = Path("/tmp/demo_autopilot.lock")
        tmp_lock.write_text("54321\n", encoding="utf-8")
        assert tmp_lock.exists()

        res = subprocess.run(
            [
                sys.executable,
                str(AUTOPILOT_SCRIPT),
                "--revert",
                f"--lock-file={lock_file}",
                "--dry-run",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
            timeout=10.0,
        )
        assert res.returncode == 0
        assert not lock_file.exists()
        assert not tmp_lock.exists()

    def test_industry_specific_outputs_across_stages(self):
        """Validates industry tailoring across diffs, commits, and runtime queries."""
        # Healthcare vertical for Pfizer
        res_pfizer = subprocess.run(
            [sys.executable, str(AUTOPILOT_SCRIPT), "--dry-run", "--customer=pfizer"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_pfizer.returncode == 0
        pfizer_out = res_pfizer.stdout
        assert "HIPAA" in pfizer_out
        assert "PFIZER EBC Autonomous Presentation Autopilot" in pfizer_out
        assert "feat(compliance): add HIPAA and ISO 42001" in pfizer_out

        # Manufacturing vertical for BMW
        res_bmw = subprocess.run(
            [
                sys.executable,
                str(AUTOPILOT_SCRIPT),
                "--dry-run",
                "--customer=bmw",
                "--industry=manufacturing",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_bmw.returncode == 0
        bmw_out = res_bmw.stdout
        assert "ISO 9001" in bmw_out
        assert "BMW EBC Autonomous Presentation Autopilot" in bmw_out
        assert "feat(compliance): add ISO 9001" in bmw_out

    def test_revert_unstages_git_index_modifications(self):
        """Validates that revert unmasks and unstages git index modifications."""
        # Seed compliance scenario
        subprocess.run(
            [sys.executable, str(REPO_ROOT / "scripts" / "seed_3gpp_compliance.py")],
            cwd=str(REPO_ROOT),
            check=True,
            capture_output=True,
        )
        # Stage modifications into git index
        subprocess.run(
            ["git", "add", "data/golden_eval_dataset.json", "tests/test_compliance_3gpp.py"],
            cwd=str(REPO_ROOT),
            check=True,
            capture_output=True,
        )

        # Verify files are staged in git
        st = subprocess.run(
            ["git", "status", "--porcelain", "data/golden_eval_dataset.json", "tests/test_compliance_3gpp.py"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=True,
        )
        assert "data/golden_eval_dataset.json" in st.stdout

        # Revert state using autopilot in dry-run mode
        auto = DemonstrationAutopilot(dry_run=True, auto_cleanup=False)
        auto.revert_state(quiet=True)

        # Verify files are unstaged and clean
        st_after = subprocess.run(
            ["git", "status", "--porcelain", "data/golden_eval_dataset.json", "tests/test_compliance_3gpp.py"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=True,
        )
        assert st_after.stdout.strip() == "", f"Stale index entries remain: {st_after.stdout}"
        assert not GENERATED_TEST_PATH.exists()

    def test_revert_preserves_active_instance_lock(self, tmp_path):
        """Validates that revert preserves lock file held by active process."""
        lock_file = tmp_path / "active.lock"
        active_instance = DemonstrationAutopilot(dry_run=False, auto_cleanup=False, lock_file=lock_file)
        active_instance._acquire_lock()
        assert active_instance.holds_lock is True
        assert lock_file.exists()

        try:
            # Execute revert from secondary instance
            res = subprocess.run(
                [
                    sys.executable,
                    str(AUTOPILOT_SCRIPT),
                    "--revert",
                    f"--lock-file={lock_file}",
                    "--dry-run",
                ],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=False,
                timeout=10.0,
            )
            assert res.returncode == 0
            # Active lock file must still exist
            assert lock_file.exists()
            assert "Active process holds demonstration lock" in res.stdout
        finally:
            active_instance.cleanup_on_exit()

        # After active instance shuts down, lock file is removed
        assert not lock_file.exists()

    def test_lock_file_contains_process_pid(self, tmp_path):
        """Validates that process lock file records owning PID."""
        lock_file = tmp_path / "pid.lock"
        instance = DemonstrationAutopilot(dry_run=False, auto_cleanup=False, lock_file=lock_file)
        instance._acquire_lock()
        try:
            assert lock_file.exists()
            content = lock_file.read_text(encoding="utf-8").strip()
            assert content == str(os.getpid())
        finally:
            instance.cleanup_on_exit()

    def test_lock_file_configurable_via_constructor(self, tmp_path):
        """Validates lock file configuration via constructor parameter."""
        custom_lock = tmp_path / "constructor.lock"
        auto = DemonstrationAutopilot(dry_run=True, lock_file=custom_lock)
        assert auto.lock_file == custom_lock

    def test_lock_file_configurable_via_env_var(self, tmp_path, monkeypatch):
        """Validates lock file configuration via AUTOPILOT_LOCK_FILE environment variable."""
        env_lock = tmp_path / "env_var.lock"
        monkeypatch.setenv("AUTOPILOT_LOCK_FILE", str(env_lock))
        auto = DemonstrationAutopilot(dry_run=True)
        assert auto.lock_file == env_lock

    def test_lock_file_configurable_via_cli_flag(self, tmp_path):
        """Validates lock file configuration via --lock-file CLI argument."""
        cli_lock = tmp_path / "cli_flag.lock"
        res = subprocess.run(
            [
                sys.executable,
                str(AUTOPILOT_SCRIPT),
                "--dry-run",
                f"--lock-file={cli_lock}",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
            timeout=10.0,
        )
        assert res.returncode == 0

    def test_lock_file_default_fallback(self, monkeypatch):
        """Validates default lock file path when unconfigured."""
        monkeypatch.delenv("AUTOPILOT_LOCK_FILE", raising=False)
        auto = DemonstrationAutopilot(dry_run=True)
        assert auto.lock_file == (REPO_ROOT / ".autopilot.lock")

    def test_keystroke_engine_contract_signature_and_delay_override(self):
        """Validates KeystrokeEngine.type_text signature conforms to PROJECT.md."""
        import inspect
        sig = inspect.signature(KeystrokeEngine.type_text)
        assert "delay_override_ms" in sig.parameters
        param = sig.parameters["delay_override_ms"]
        assert param.default is None

        # Paced delay validation
        engine = KeystrokeEngine(PACING_PRESETS["rehearsal"], dry_run=False)
        buf = io.StringIO()
        t0 = time.time()
        engine.type_text("abcde", delay_override_ms=15.0, output_stream=buf)
        elapsed = time.time() - t0
        assert 0.04 <= elapsed <= 0.30
        assert buf.getvalue() == "abcde\n"

        # Zero delay fast path validation
        fast_buf = io.StringIO()
        t0 = time.time()
        engine.type_text("zero_delay_test", delay_override_ms=0.0, output_stream=fast_buf)
        fast_elapsed = time.time() - t0
        assert fast_elapsed < 0.05
        assert fast_buf.getvalue() == "zero_delay_test\n"

        # Defensive fallback for legacy callers passing stream positionally
        legacy_buf = io.StringIO()
        engine.type_text("legacy_positional", legacy_buf)
        assert legacy_buf.getvalue() == "legacy_positional\n"

    def test_programmatic_validation_rejections(self):
        """Validates that Python API constructor enforces customer and industry rules."""
        # Invalid customer names must raise ValueError
        with pytest.raises(ValueError):
            DemonstrationAutopilot(customer="invalid customer", dry_run=True)

        with pytest.raises(ValueError):
            DemonstrationAutopilot(customer="", dry_run=True)

        # Invalid industry vertical must raise ValueError
        with pytest.raises(ValueError):
            DemonstrationAutopilot(industry="aerospace", dry_run=True)

        # Out-of-bounds stage in run method must raise ValueError
        auto = DemonstrationAutopilot(dry_run=True)
        with pytest.raises(ValueError):
            auto.run(stage=6)

        with pytest.raises(ValueError):
            auto.run(stage=0)

        # Empty CDP endpoint must raise ValueError
        with pytest.raises(ValueError, match="CDP endpoint URL cannot be empty"):
            DemonstrationAutopilot(cdp="", dry_run=True)

        with pytest.raises(ValueError, match="CDP endpoint URL cannot be empty"):
            DemonstrationAutopilot(cdp="   ", dry_run=True)

    def test_cdp_flag_configuration_and_dry_run(self):
        """Validates Chrome DevTools Protocol configuration and dry-run execution."""
        # Validate CLI parser accepts --cdp without argument (defaulting to port 9222)
        res = subprocess.run(
            [sys.executable, str(AUTOPILOT_SCRIPT), "--dry-run", "--cdp"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0
        assert "Autonomous Presentation Autopilot Completed Successfully" in res.stdout

        # Validate CLI parser accepts custom CDP endpoints
        res_custom = subprocess.run(
            [
                sys.executable,
                str(AUTOPILOT_SCRIPT),
                "--dry-run",
                "--cdp=http://127.0.0.1:9333",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_custom.returncode == 0

        # Validate CLI parser accepts custom CDP endpoints without scheme
        res_bare = subprocess.run(
            [
                sys.executable,
                str(AUTOPILOT_SCRIPT),
                "--dry-run",
                "--cdp=127.0.0.1:9333",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_bare.returncode == 0

        # Validate programmatic constructor preserves and normalizes CDP endpoint
        autopilot = DemonstrationAutopilot(dry_run=True, cdp="http://localhost:9222")
        assert autopilot.cdp == "http://localhost:9222"
        assert autopilot.browser_controller.cdp == "http://localhost:9222"

        autopilot_bare = DemonstrationAutopilot(dry_run=True, cdp="localhost:9222")
        assert autopilot_bare.cdp == "http://localhost:9222"
        assert autopilot_bare.browser_controller.cdp == "http://localhost:9222"

    def test_probe_cdp_endpoint_connection_refused(self):
        """Validates diagnostic output when CDP port is refused."""
        ok, msg = probe_cdp_endpoint("http://127.0.0.1:59998")
        assert ok is False
        assert "Connection refused" in msg
        assert "ssh -R 9222:127.0.0.1:9222" in msg

        # Validate bare host:port without scheme
        ok_bare, msg_bare = probe_cdp_endpoint("127.0.0.1:59998")
        assert ok_bare is False
        assert "Connection refused" in msg_bare
        assert "ssh -R 9222:127.0.0.1:9222" in msg_bare

        # Validate empty string probe check
        ok_empty, msg_empty = probe_cdp_endpoint("")
        assert ok_empty is False
        assert "cannot be empty" in msg_empty

    def test_probe_cdp_endpoint_connection_reset(self):
        """Validates diagnostic output when peer resets connection."""
        import socket
        import struct
        import threading

        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        port = server.getsockname()[1]

        def reset_worker():
            try:
                conn, _ = server.accept()
                conn.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
                conn.close()
            except Exception:
                pass
            finally:
                server.close()

        t = threading.Thread(target=reset_worker, daemon=True)
        t.start()

        ok, msg = probe_cdp_endpoint(f"http://127.0.0.1:{port}")
        assert ok is False
        assert "--user-data-dir" in msg
        assert "--remote-debugging-port=9222" in msg
        assert 'open -n -a "Google Chrome"' in msg
        assert "App Management" in msg

    def test_probe_cdp_endpoint_success_mock(self):
        """Validates successful CDP endpoint detection against mock server."""
        from http.server import BaseHTTPRequestHandler, HTTPServer
        import threading

        class MockCDPHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/json/version":
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(b'{"Browser": "Chrome/136.0.7050.0"}')
                else:
                    self.send_response(404)
                    self.end_headers()

            def log_message(self, format, *args):
                pass

        httpd = HTTPServer(("127.0.0.1", 0), MockCDPHandler)
        port = httpd.server_address[1]
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()

        try:
            ok, msg = probe_cdp_endpoint(f"http://127.0.0.1:{port}")
            assert ok is True
            assert "Chrome/136.0.7050.0" in msg
        finally:
            httpd.shutdown()
            httpd.server_close()

    def test_cdp_unreachable_fails_fast_with_nonzero_exit(self):
        """Validates that unreachable CDP fails fast without faking stages."""
        res = subprocess.run(
            [
                sys.executable,
                str(AUTOPILOT_SCRIPT),
                "--cdp=http://127.0.0.1:59997",
                "--stage=1",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 1
        output = res.stderr + res.stdout
        assert "[Autopilot Fatal Error]" in output
        assert "Connection refused" in output
        assert "Autonomous Presentation Autopilot Completed Successfully" not in output

        # Validate empty string CDP fails fast with exit code 1
        res_empty = subprocess.run(
            [
                sys.executable,
                str(AUTOPILOT_SCRIPT),
                "--cdp=",
                "--stage=1",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_empty.returncode == 1
        assert "CDP endpoint URL cannot be empty" in (res_empty.stderr + res_empty.stdout)

    def test_cdp_auto_detection_attaches_when_cdp_omitted(self):
        """Validates that omitting --cdp in live mode auto-detects and attaches to active CDP tunnel on port 9222."""
        with patch("scripts.demo_autopilot.probe_cdp_endpoint", return_value=(True, "CDP endpoint reachable. Target: Chrome/136.0.0.0")) as mock_probe:
            auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)
            assert auto.detect_cdp_tunnel() is True
            assert auto.cdp == "http://127.0.0.1:9222"
            assert auto.browser_controller.cdp == "http://127.0.0.1:9222"
            mock_probe.assert_called_with("http://127.0.0.1:9222")

        # Also verify setup() auto-detects and attaches
        auto2 = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)
        with patch("scripts.demo_autopilot.probe_cdp_endpoint", return_value=(True, "CDP endpoint reachable. Target: Chrome/136.0.0.0")), \
             patch("scripts.demo_autopilot.probe_cloud_workstation", return_value=(True, "Running", {})), \
             patch.object(auto2.browser_controller, "initialize") as mock_init, \
             patch.object(auto2, "_acquire_lock"):
            auto2.setup()
            assert auto2.cdp == "http://127.0.0.1:9222"
            assert auto2.browser_controller.cdp == "http://127.0.0.1:9222"
            mock_init.assert_called_once()

        # Also verify BrowserController.initialize auto-detects active port 9222 when cdp is None
        ctrl = BrowserController(dry_run=False, cdp=None)
        with patch("scripts.demo_autopilot.probe_cdp_endpoint", return_value=(True, "CDP endpoint reachable. Target: Chrome/136.0.0.0")), \
             patch("playwright.sync_api.sync_playwright") as mock_pw:
            mock_chromium = mock_pw.return_value.start.return_value.chromium
            mock_browser = MagicMock()
            mock_browser.contexts = [MagicMock()]
            mock_chromium.connect_over_cdp.return_value = mock_browser
            ctrl.initialize({})
            assert ctrl.cdp == "http://127.0.0.1:9222"
            mock_chromium.connect_over_cdp.assert_called_once_with("http://127.0.0.1:9222")

    def test_explicit_cdp_override_takes_precedence_over_autodetection(self):
        """Validates that explicit --cdp takes precedence over port 9222 auto-detection."""
        with patch("scripts.demo_autopilot.probe_cdp_endpoint") as mock_probe:
            auto = DemonstrationAutopilot(
                cdp="http://127.0.0.1:9333",
                dry_run=False,
                auto_cleanup=False,
            )
            assert auto.cdp == "http://127.0.0.1:9333"
            assert auto.browser_controller.cdp == "http://127.0.0.1:9333"
            # Auto-detection probe on port 9222 must not be called
            mock_probe.assert_not_called()

            auto_bare = DemonstrationAutopilot(
                cdp="localhost:9444",
                dry_run=False,
                auto_cleanup=False,
            )
            assert auto_bare.cdp == "http://localhost:9444"
            assert auto_bare.browser_controller.cdp == "http://localhost:9444"
            mock_probe.assert_not_called()

    def test_absence_of_reachable_browser_in_live_mode_raises_connection_error(self):
        """Validates that absence of any reachable browser in live mode raises ConnectionError with troubleshooting steps."""
        ctrl = BrowserController(dry_run=False, cdp=None)
        with patch("scripts.demo_autopilot.probe_cdp_endpoint", return_value=(False, "Connection refused")), \
             patch("playwright.sync_api.sync_playwright") as mock_pw:
            mock_pw.return_value.start.return_value.chromium.launch.side_effect = RuntimeError("Missing X server or $DISPLAY")
            with pytest.raises(ConnectionError) as exc_info:
                ctrl.initialize({})

            err_msg = str(exc_info.value)
            assert "Unable to connect to a browser for live demonstration." in err_msg
            assert 'open -n -a "Google Chrome" --args --remote-debugging-port=9222' in err_msg
            assert "ssh -N -R 9222:127.0.0.1:9222 averyn-codeassist.c.googlers.com" in err_msg
            assert "--dry-run" in err_msg

        # Also verify DemonstrationAutopilot.setup() raises ConnectionError and releases lock
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)
        with patch("scripts.demo_autopilot.probe_cdp_endpoint", return_value=(False, "Connection refused")), \
             patch("scripts.demo_autopilot.probe_cloud_workstation", return_value=(True, "Running", {})), \
             patch.object(auto.browser_controller, "initialize", side_effect=ConnectionError(err_msg)):
            with pytest.raises(ConnectionError) as auto_exc:
                auto.setup()
            assert "Unable to connect to a browser for live demonstration." in str(auto_exc.value)
            assert auto.holds_lock is False

    def test_explicit_unreachable_cdp_raises_connection_error_with_guidance(self):
        """Validates that explicit unreachable CDP endpoint raises ConnectionError with full actionable guidance."""
        ctrl = BrowserController(dry_run=False, cdp="http://127.0.0.1:59997")
        with pytest.raises(ConnectionError) as exc_info:
            ctrl.initialize({})

        err_msg = str(exc_info.value)
        assert "Unable to connect to a browser for live demonstration." in err_msg
        assert 'open -n -a "Google Chrome" --args --remote-debugging-port=59997' in err_msg
        assert "ssh -N -R 59997:127.0.0.1:59997 averyn-codeassist.c.googlers.com" in err_msg
        assert "--dry-run" in err_msg

        # Also verify DemonstrationAutopilot.setup() with explicit unreachable CDP raises guidance and releases lock
        auto = DemonstrationAutopilot(dry_run=False, cdp="http://127.0.0.1:59997", auto_cleanup=False)
        with pytest.raises(ConnectionError) as auto_exc:
            auto.setup()
        auto_msg = str(auto_exc.value)
        assert "Unable to connect to a browser for live demonstration." in auto_msg
        assert 'open -n -a "Google Chrome" --args --remote-debugging-port=59997' in auto_msg
        assert "ssh -N -R 59997:127.0.0.1:59997 averyn-codeassist.c.googlers.com" in auto_msg
        assert "--dry-run" in auto_msg
        assert auto.holds_lock is False

    def test_cdp_session_failure_raises_connection_error_with_guidance(self):
        """Validates that a failure during CDP session attachment raises ConnectionError with guidance."""
        ctrl = BrowserController(dry_run=False, cdp="http://127.0.0.1:9222")
        with patch("scripts.demo_autopilot.probe_cdp_endpoint", return_value=(True, "OK")), \
             patch("playwright.sync_api.sync_playwright") as mock_pw:
            mock_pw.return_value.start.return_value.chromium.connect_over_cdp.side_effect = RuntimeError("CDP WebSocket disconnect")
            with pytest.raises(ConnectionError) as exc_info:
                ctrl.initialize({})

            err_msg = str(exc_info.value)
            assert "Unable to connect to a browser for live demonstration." in err_msg
            assert 'open -n -a "Google Chrome" --args --remote-debugging-port=9222' in err_msg
            assert "ssh -N -R 9222:127.0.0.1:9222 averyn-codeassist.c.googlers.com" in err_msg
            assert "--dry-run" in err_msg

    def test_format_browser_connection_guidance_custom_port(self):
        """Validates format_browser_connection_guidance reflects custom port numbers."""
        from scripts.demo_autopilot import format_browser_connection_guidance
        guidance = format_browser_connection_guidance(cause="Port busy", port=9333)
        assert "port 9333" in guidance
        assert "--remote-debugging-port=9333" in guidance
        assert "ssh -N -R 9333:127.0.0.1:9333" in guidance
        assert "python3 scripts/demo_autopilot.py --dry-run" in guidance
        assert "Local browser launch failure: Port busy" in guidance

    def test_cdp_url_normalization_various_formats(self):
        """Validates that CDP URL normalization consistently handles bare ports, colon ports, and schemes."""
        from scripts.demo_autopilot import normalize_cdp_url

        cases = {
            "9222": "http://127.0.0.1:9222",
            ":9222": "http://127.0.0.1:9222",
            "127.0.0.1:9222": "http://127.0.0.1:9222",
            "http://127.0.0.1:9222/": "http://127.0.0.1:9222",
            "ws://127.0.0.1:9222": "ws://127.0.0.1:9222",
            "localhost:9222": "http://localhost:9222",
        }
        for inp, exp in cases.items():
            assert normalize_cdp_url(inp) == exp
            ctrl = BrowserController(dry_run=True, cdp=inp)
            assert ctrl.cdp == exp
            auto = DemonstrationAutopilot(dry_run=True, cdp=inp, auto_cleanup=False)
            assert auto.cdp == exp

        with pytest.raises(ValueError, match="CDP endpoint URL cannot be empty"):
            normalize_cdp_url("")
        with pytest.raises(ValueError, match="CDP endpoint URL cannot be empty"):
            normalize_cdp_url("   ")

    def test_autopilot_setup_single_probe_during_auto_detection(self):
        """Validates that DemonstrationAutopilot.setup() probes port 9222 exactly once without redundant probes."""
        probe_calls = []

        def tracking_probe(url):
            probe_calls.append(url)
            return (True, "CDP endpoint reachable. Target: Chrome/136.0.0.0")

        with patch("scripts.demo_autopilot.probe_cdp_endpoint", side_effect=tracking_probe), \
             patch("scripts.demo_autopilot.probe_cloud_workstation", return_value=(True, "OK", {})), \
             patch("playwright.sync_api.sync_playwright") as mock_pw:
            mock_browser = MagicMock()
            mock_browser.contexts = [MagicMock()]
            mock_pw.return_value.start.return_value.chromium.connect_over_cdp.return_value = mock_browser

            auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)
            with patch.object(auto, "_acquire_lock"):
                auto.setup()

            assert len(probe_calls) == 1
            assert probe_calls[0] == "http://127.0.0.1:9222"
            assert auto.cdp == "http://127.0.0.1:9222"
            assert auto.browser_controller.cdp == "http://127.0.0.1:9222"

    def test_main_cli_single_probe_during_auto_detection(self):
        """Validates that running main() with active port 9222 probes exactly once."""
        import scripts.demo_autopilot as da
        probe_calls = []

        def tracking_probe(url):
            probe_calls.append(url)
            return (True, "CDP endpoint reachable. Target: Chrome/136.0.0.0")

        with patch("scripts.demo_autopilot.probe_cdp_endpoint", side_effect=tracking_probe), \
             patch("scripts.demo_autopilot.validate_environment", return_value=(True, [])), \
             patch("scripts.demo_autopilot.probe_cloud_workstation", return_value=(True, "OK", {})), \
             patch("playwright.sync_api.sync_playwright"), \
             patch.object(da.DemonstrationAutopilot, "run"), \
             patch("sys.argv", ["demo_autopilot.py", "--stage=1"]):
            try:
                da.main()
            except SystemExit:
                pass

        assert len(probe_calls) == 1
        assert probe_calls[0] == "http://127.0.0.1:9222"

    def test_autopilot_setup_localhost_fallback_to_127_0_0_1(self):
        """Validates that DemonstrationAutopilot.setup() falls back from localhost to 127.0.0.1."""
        def fallback_probe(url):
            if "localhost" in url:
                return (False, "Connection refused")
            if "127.0.0.1" in url:
                return (True, "CDP endpoint reachable. Target: Chrome/136.0.0.0")
            return (False, "Unknown")

        with patch("scripts.demo_autopilot.probe_cdp_endpoint", side_effect=fallback_probe), \
             patch("scripts.demo_autopilot.probe_cloud_workstation", return_value=(True, "OK", {})), \
             patch("playwright.sync_api.sync_playwright") as mock_pw:
            mock_browser = MagicMock()
            mock_browser.contexts = [MagicMock()]
            mock_pw.return_value.start.return_value.chromium.connect_over_cdp.return_value = mock_browser

            auto = DemonstrationAutopilot(cdp="http://localhost:9222", dry_run=False, auto_cleanup=False)
            with patch.object(auto, "_acquire_lock"):
                auto.setup()

            assert auto.cdp == "http://127.0.0.1:9222"
            assert auto.browser_controller.cdp == "http://127.0.0.1:9222"

    def test_dry_run_mode_bypasses_all_browser_requirements(self):
        """Validates that --dry-run mode completely bypasses browser probing and requirements."""
        with patch("scripts.demo_autopilot.probe_cdp_endpoint") as mock_probe:
            auto = DemonstrationAutopilot(dry_run=True, auto_cleanup=False)
            assert auto.cdp is None
            assert auto.browser_controller.cdp is None
            mock_probe.assert_not_called()

            with patch("scripts.demo_autopilot.ensure_antigravity_persistent_agreement"):
                auto.setup()
            assert auto.browser_controller.browser is None
            assert auto.browser_controller.context is None

        # Subprocess execution in dry-run mode completes with exit code 0
        res = subprocess.run(
            [sys.executable, str(AUTOPILOT_SCRIPT), "--dry-run", "--stage=1"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0
        assert "Autonomous Presentation Autopilot Completed Successfully" in res.stdout

    def test_browser_controller_failed_probe_state_raises_connection_error(self):
        """Validates that a failed probe state correctly raises ConnectionError without attempting connection."""
        ctrl = BrowserController(dry_run=False, cdp="http://127.0.0.1:59999")
        ctrl._cdp_probed = True
        ctrl._cdp_probe_ok = False
        ctrl._cdp_probe_msg = "Connection refused at http://127.0.0.1:59999/json/version."

        with pytest.raises(ConnectionError) as exc_info:
            ctrl.initialize({})

        err_str = str(exc_info.value)
        assert "Unable to connect to a browser for live demonstration." in err_str
        assert "59999" in err_str
        assert "open -n -a" in err_str

    def test_autopilot_setup_single_probe_with_wait_for_cdp(self):
        """Validates that DemonstrationAutopilot.setup() with wait_for_cdp probes exactly once when active."""
        probe_calls = []

        def tracking_probe(url):
            probe_calls.append(url)
            return (True, "CDP endpoint reachable. Target: Chrome/136.0.0.0")

        with patch("scripts.demo_autopilot.probe_cdp_endpoint", side_effect=tracking_probe), \
             patch("scripts.demo_autopilot.probe_cloud_workstation", return_value=(True, "OK", {})), \
             patch("playwright.sync_api.sync_playwright") as mock_pw:
            mock_browser = MagicMock()
            mock_browser.contexts = [MagicMock()]
            mock_pw.return_value.start.return_value.chromium.connect_over_cdp.return_value = mock_browser

            auto = DemonstrationAutopilot(dry_run=False, wait_for_cdp=30, auto_cleanup=False)
            with patch.object(auto, "_acquire_lock"):
                auto.setup()

            assert len(probe_calls) == 1
            assert probe_calls[0] == "http://127.0.0.1:9222"
            assert auto.browser_controller._cdp_probed is True
            assert auto.browser_controller._cdp_probe_ok is True
            assert "Chrome/136.0.0.0" in auto.browser_controller._cdp_probe_msg

    def test_main_cli_single_probe_with_wait_for_cdp(self):
        """Validates that running main() with --wait-for-cdp probes exactly once when tunnel is active."""
        import scripts.demo_autopilot as da
        probe_calls = []

        def tracking_probe(url):
            probe_calls.append(url)
            return (True, "CDP endpoint reachable. Target: Chrome/136.0.0.0")

        with patch("scripts.demo_autopilot.probe_cdp_endpoint", side_effect=tracking_probe), \
             patch("scripts.demo_autopilot.validate_environment", return_value=(True, [])), \
             patch("scripts.demo_autopilot.probe_cloud_workstation", return_value=(True, "OK", {})), \
             patch("playwright.sync_api.sync_playwright"), \
             patch.object(da.DemonstrationAutopilot, "run"), \
             patch("sys.argv", ["demo_autopilot.py", "--stage=1", "--wait-for-cdp=30"]):
            try:
                da.main()
            except SystemExit:
                pass

        assert len(probe_calls) == 1
        assert probe_calls[0] == "http://127.0.0.1:9222"

    def test_probe_message_and_target_preserved_across_initialization(self):
        """Validates that the target browser string is preserved into browser_controller._cdp_probe_msg."""
        with patch("scripts.demo_autopilot.probe_cdp_endpoint", return_value=(True, "CDP endpoint reachable. Target: Chrome/153.0.8010.37")), \
             patch("scripts.demo_autopilot.probe_cloud_workstation", return_value=(True, "OK", {})), \
             patch("playwright.sync_api.sync_playwright") as mock_pw:
            mock_browser = MagicMock()
            mock_browser.contexts = [MagicMock()]
            mock_pw.return_value.start.return_value.chromium.connect_over_cdp.return_value = mock_browser

            auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)
            with patch.object(auto, "_acquire_lock"):
                auto.setup()

            assert auto.browser_controller._cdp_probe_msg == "CDP endpoint reachable. Target: Chrome/153.0.8010.37"

    def test_terminal_discovery_and_focus_mock(self):
        """Validates terminal locator discovery and focus across DOM frames."""
        controller = BrowserController(dry_run=False)

        # Mock page with no terminal
        mock_page = MagicMock()
        mock_loc_empty = MagicMock()
        mock_loc_empty.count.return_value = 0
        mock_page.locator.return_value.first = mock_loc_empty
        mock_page.frames = []
        controller.pages[1] = mock_page

        assert controller.find_terminal_locator(1) is None
        ok, msg = controller.focus_terminal(1)
        assert ok is False
        assert "not found" in msg

        # Mock page with active xterm textarea
        mock_loc_found = MagicMock()
        mock_loc_found.count.return_value = 1
        mock_page.locator.return_value.first = mock_loc_found

        loc = controller.find_terminal_locator(1)
        assert loc is not None
        ok, msg = controller.focus_terminal(1)
        assert ok is True
        mock_loc_found.click.assert_called()
        mock_loc_found.focus.assert_called()

        # Mock page where initial locator click fails and triggers Control+Backquote
        mock_loc_fail = MagicMock()
        mock_loc_fail.count.return_value = 1
        mock_loc_fail.click.side_effect = RuntimeError("Blocked")
        mock_page.locator.return_value.first = mock_loc_fail

        ok_fail, _ = controller.focus_terminal(1)
        assert ok_fail is False
        mock_page.keyboard.press.assert_called_with("Control+Backquote")

    def test_inject_keystroke_to_terminal_mock(self):
        """Validates human-paced keystroke injection and Enter key dispatch."""
        controller = BrowserController(dry_run=False)
        mock_page = MagicMock()
        controller.pages[1] = mock_page

        pacing = PACING_PRESETS["fast"]
        res = controller.inject_keystroke_to_terminal(
            "go test", tab_id=1, press_enter=True, pacing=pacing
        )
        assert res is True
        assert mock_page.keyboard.type.call_count == len("go test")
        mock_page.keyboard.press.assert_called_with("Enter")

    def test_is_terminal_focused_evaluations(self):
        """Validates is_terminal_focused across dry-run, top-level document, and iframe states."""
        controller_dry = BrowserController(dry_run=True)
        assert controller_dry.is_terminal_focused(1) is True

        controller = BrowserController(dry_run=False)
        # Missing tab
        assert controller.is_terminal_focused(99) is False

        mock_page = MagicMock()
        controller.pages[1] = mock_page

        # Top-level active element matches xterm
        mock_page.evaluate.return_value = True
        assert controller.is_terminal_focused(1) is True

        # Top-level is not xterm, but iframe contains xterm
        mock_page.evaluate.return_value = False
        mock_frame = MagicMock()
        mock_frame.evaluate.return_value = True
        mock_page.frames = [mock_frame]
        assert controller.is_terminal_focused(1) is True

        # Neither top-level nor frames contain xterm
        mock_frame.evaluate.return_value = False
        assert controller.is_terminal_focused(1) is False

        # Evaluation exception handled gracefully
        mock_page.evaluate.side_effect = RuntimeError("Context destroyed")
        assert controller.is_terminal_focused(1) is False

    def test_keystroke_engine_focus_recovery_when_editor_steals_focus(self):
        """Validates that KeystrokeEngine dynamically re-focuses terminal when editor steals focus."""
        mock_controller = MagicMock()
        mock_controller.dry_run = False
        mock_controller.focus_terminal.return_value = (True, "Focused")
        # Initially focused
        mock_controller.is_terminal_focused.return_value = True

        engine = KeystrokeEngine(PACING_PRESETS["fast"], dry_run=False, browser_controller=mock_controller)
        # Initial focus call
        assert engine.ensure_terminal_focus() is True
        assert engine._terminal_ready is True
        assert mock_controller.focus_terminal.call_count == 1

        # Subsequent call while still focused does not trigger extra focus_terminal
        assert engine.ensure_terminal_focus() is True
        assert mock_controller.focus_terminal.call_count == 1

        # Editor opens and steals focus: is_terminal_focused returns False
        mock_controller.is_terminal_focused.return_value = False
        assert engine.ensure_terminal_focus() is True
        # Must have re-triggered focus_terminal
        assert mock_controller.focus_terminal.call_count == 2

    def test_keystroke_engine_browser_injection_integration(self):
        """Validates keystroke engine browser injection and fallback diagnostics."""
        mock_controller = MagicMock()
        mock_controller.dry_run = False
        mock_controller.focus_terminal.return_value = (True, "Focused")

        pacing = PACING_PRESETS["fast"]
        engine = KeystrokeEngine(
            pacing, dry_run=False, browser_controller=mock_controller, target_tab_id=1
        )

        buf = io.StringIO()
        engine.type_text("git status", output_stream=buf, inject_browser=True)
        assert "git status" in buf.getvalue()
        mock_controller.focus_terminal.assert_called_with(1)
        assert mock_controller.inject_keystroke_to_terminal.called

        # Test rehearsal pacing sets delay_override_ms=0.0 on per-char injections
        rehearsal_engine = KeystrokeEngine(
            PACING_PRESETS["rehearsal"],
            dry_run=False,
            browser_controller=mock_controller,
            target_tab_id=1,
        )
        rehearsal_buf = io.StringIO()
        rehearsal_engine.type_text("ls", output_stream=rehearsal_buf, inject_browser=True)
        assert "ls" in rehearsal_buf.getvalue()
        _, kwargs = mock_controller.inject_keystroke_to_terminal.call_args
        assert kwargs.get("delay_override_ms") == 0.0

    def test_trigger_or_fetch_live_build_mock_and_dry_run(self):
        """Validates asynchronous Cloud Build triggering and dry-run timestamps."""
        # Dry run returns synthetic build with current UTC timestamp
        auto_dry = DemonstrationAutopilot(dry_run=True)
        build_dry = auto_dry.trigger_or_fetch_live_build()
        assert "id" in build_dry
        assert "createTime" in build_dry
        assert "logUrl" in build_dry
        assert "cloud-build/builds" in build_dry["logUrl"]

        # Live mode with mocked gcloud submit
        auto_live = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)
        mock_proc = MagicMock()
        mock_proc.returncode = 0
        mock_proc.stdout = (
            '{"id": "test-build-uuid", "createTime": "2026-09-09T05:00:00Z", '
            '"logUrl": "https://console.cloud.google.com/cloud-build/test-build-uuid", "status": "QUEUED"}'
        )

        with patch("subprocess.run", return_value=mock_proc):
            build_live = auto_live.trigger_or_fetch_live_build()
            assert build_live["id"] == "test-build-uuid"
            assert build_live["status"] == "QUEUED"
            assert "test-build-uuid" in build_live["logUrl"]

    def test_dynamic_tab2_navigation_in_stage_2(self):
        """Validates dynamic Tab 2 URL update and browser navigation."""
        auto = DemonstrationAutopilot(dry_run=True)
        mock_navigate = MagicMock()
        auto.browser_controller.navigate_tab = mock_navigate

        auto.stage_2_supply_chain_attestation()
        assert "cloud-build/builds" in auto.tabs[2].url
        mock_navigate.assert_called_with(2, auto.tabs[2].url)

    def test_stage_4_pipeline_first_initial_view_and_post_promotion_transition(self):
        """Validates Stage 4 initial delivery pipeline overview and post-promotion release transition."""
        auto = DemonstrationAutopilot(dry_run=True, auto_cleanup=False)
        mock_navigate = MagicMock()
        auto.browser_controller.navigate_tab = mock_navigate

        expected_pipeline_url = (
            f"https://console.cloud.google.com/deploy/delivery-pipelines/{auto.region}/"
            f"conductor-v3-pipeline?project={auto.project_id}"
        )
        expected_release_url = (
            f"https://console.cloud.google.com/deploy/delivery-pipelines/{auto.region}/"
            f"conductor-v3-pipeline/releases/release-v3?project={auto.project_id}"
        )

        with patch("sys.stdout", new_callable=io.StringIO) as buf:
            auto.stage_4_canary_rollout()
            out = buf.getvalue()

        # Verify two-phase browser navigation
        assert mock_navigate.call_count == 2
        assert mock_navigate.call_args_list[0] == call(3, expected_pipeline_url)
        assert mock_navigate.call_args_list[1] == call(3, expected_release_url)
        assert auto.tabs[3].url == expected_release_url

        # Verify output demonstrates both phases in sequence
        assert f"URL:     {expected_pipeline_url}" in out
        assert "[Tab Transition] Switched focus to Tab 3: Cloud Deploy Delivery Pipelines" in out
        assert "AutoCloud Autonomous Rollout Review: ADVANCE" in out
        assert "Approve production rollout promotion for release-v3? [Y/n] Y" in out
        assert "✓ Approved rollout release-v3-to-prod-0001 on target prod via Cloud Deploy." in out
        assert "[Tab Transition] Navigated Tab 3 to promoted release overview: release-v3" in out
        assert f"URL:     {expected_release_url}" in out

        # Verify order of events
        pipe_idx = out.find(expected_pipeline_url)
        auto_idx = out.find("AutoCloud Autonomous Rollout Review: ADVANCE")
        appr_idx = out.find("Approve production rollout promotion")
        rel_idx = out.find(expected_release_url)
        assert pipe_idx != -1 and auto_idx != -1 and appr_idx != -1 and rel_idx != -1
        assert pipe_idx < auto_idx < appr_idx < rel_idx

    def test_stage_4_live_mode_two_phase_navigation_with_resolved_release(self):
        """Validates Stage 4 captures and transitions to live resolved release accurately."""
        auto = DemonstrationAutopilot(pace="fast", dry_run=False, auto_cleanup=False)
        mock_navigate = MagicMock()
        auto.browser_controller.navigate_tab = mock_navigate

        custom_release = "release-v3-prod-live-987"
        expected_pipeline_url = (
            f"https://console.cloud.google.com/deploy/delivery-pipelines/{auto.region}/"
            f"conductor-v3-pipeline?project={auto.project_id}"
        )
        expected_release_url = (
            f"https://console.cloud.google.com/deploy/delivery-pipelines/{auto.region}/"
            f"conductor-v3-pipeline/releases/{custom_release}?project={auto.project_id}"
        )

        mock_rollout_info = {
            "release_id": custom_release,
            "rollout_id": f"{custom_release}-to-prod-0001",
            "target": "prod",
            "approvalState": "NEEDS_APPROVAL",
            "releaseUrl": expected_release_url,
            "rolloutUrl": f"{expected_release_url}/rollouts/{custom_release}-to-prod-0001",
        }

        with patch.object(auto, "trigger_or_fetch_live_rollout", return_value=mock_rollout_info), \
             patch.object(auto, "coordinate_rollout_approval", return_value=True) as mock_approve, \
             patch("time.sleep", return_value=None), \
             patch("sys.stdout", new_callable=io.StringIO) as buf:
            auto.stage_4_canary_rollout()
            out = buf.getvalue()

        assert mock_navigate.call_count == 2
        assert mock_navigate.call_args_list[0] == call(3, expected_pipeline_url)
        assert mock_navigate.call_args_list[1] == call(3, expected_release_url)
        assert auto.tabs[3].url == expected_release_url
        assert auto.active_release_id == custom_release

        mock_approve.assert_called_once_with(custom_release, f"{custom_release}-to-prod-0001")
        assert f"Approve production rollout promotion for {custom_release}? [Y/n]" in out
        assert f"[Tab Transition] Navigated Tab 3 to promoted release overview: {custom_release}" in out
        assert expected_release_url in out

    def test_stage_4_pipeline_remains_visible_during_canary_evaluation(self):
        """Validates that delivery pipeline targets remain visible during canary evaluation."""
        auto = DemonstrationAutopilot(dry_run=True, auto_cleanup=False)
        url_during_autocloud = None

        original_type_text = auto.keystroke_engine.type_text

        def spy_type_text(text: str, *args, **kwargs):
            nonlocal url_during_autocloud
            if "evaluate_autocloud_rollout.py" in text:
                url_during_autocloud = auto.tabs[3].url
            return original_type_text(text, *args, **kwargs)

        auto.keystroke_engine.type_text = spy_type_text

        with patch("sys.stdout", new_callable=io.StringIO):
            auto.stage_4_canary_rollout()

        expected_pipeline_url = (
            f"https://console.cloud.google.com/deploy/delivery-pipelines/{auto.region}/"
            f"conductor-v3-pipeline?project={auto.project_id}"
        )
        assert url_during_autocloud == expected_pipeline_url

    def test_stage_4_promotion_declined_keeps_pipeline_overview(self):
        """Validates that entering 'n' to manual approval prompt keeps Tab 3 on pipeline overview."""
        auto = DemonstrationAutopilot(dry_run=True, auto_cleanup=False)
        mock_navigate = MagicMock()
        auto.browser_controller.navigate_tab = mock_navigate

        expected_pipeline_url = (
            f"https://console.cloud.google.com/deploy/delivery-pipelines/{auto.region}/"
            f"conductor-v3-pipeline?project={auto.project_id}"
        )

        with patch.object(auto.keystroke_engine, "handle_interactive_prompt", return_value="n"), \
             patch("sys.stdout", new_callable=io.StringIO) as buf:
            auto.stage_4_canary_rollout()
            out = buf.getvalue()

        # Tab 3 must only navigate once to pipeline overview, not to release
        assert mock_navigate.call_count == 1
        assert mock_navigate.call_args == call(3, expected_pipeline_url)
        assert auto.tabs[3].url == expected_pipeline_url
        assert "Production rollout promotion for release-v3 was declined; Tab 3 remains on pipeline overview." in out
        assert "Navigated Tab 3 to promoted release overview" not in out

    def test_stage_4_approval_failure_keeps_pipeline_overview(self):
        """Validates that approval failure keeps Tab 3 on pipeline overview without advancing to release."""
        auto = DemonstrationAutopilot(pace="fast", dry_run=False, auto_cleanup=False)
        mock_navigate = MagicMock()
        auto.browser_controller.navigate_tab = mock_navigate

        expected_pipeline_url = (
            f"https://console.cloud.google.com/deploy/delivery-pipelines/{auto.region}/"
            f"conductor-v3-pipeline?project={auto.project_id}"
        )

        mock_rollout_info = {
            "release_id": "release-v3",
            "rollout_id": "release-v3-to-prod-0001",
            "target": "prod",
            "approvalState": "NEEDS_APPROVAL",
        }

        with patch.object(auto, "trigger_or_fetch_live_rollout", return_value=mock_rollout_info), \
             patch.object(auto, "coordinate_rollout_approval", return_value=False) as mock_approve, \
             patch("time.sleep", return_value=None), \
             patch("sys.stdout", new_callable=io.StringIO) as buf:
            auto.stage_4_canary_rollout()
            out = buf.getvalue()

        mock_approve.assert_called_once_with("release-v3", "release-v3-to-prod-0001")
        assert mock_navigate.call_count == 1
        assert mock_navigate.call_args == call(3, expected_pipeline_url)
        assert auto.tabs[3].url == expected_pipeline_url
        assert "Production rollout approval for release-v3 was not completed; Tab 3 remains on pipeline overview." in out
        assert "Navigated Tab 3 to promoted release overview" not in out

    def test_browser_controller_navigate_tab_reconnects_cdp_and_recreates_closed_page(self):
        """Validates navigate_tab handles closed pages and broken CDP sessions."""
        ctrl = BrowserController(dry_run=False, cdp="http://127.0.0.1:9222")
        ctrl.playwright = MagicMock()

        # 1. Closed page re-creation
        mock_closed_page = MagicMock()
        mock_closed_page.is_closed = MagicMock(return_value=True)
        mock_new_page = MagicMock()
        mock_new_page.is_closed = MagicMock(return_value=False)
        mock_new_page.url = "about:blank"
        mock_context = MagicMock()
        mock_context.new_page.return_value = mock_new_page
        ctrl.context = mock_context
        ctrl.pages = {3: mock_closed_page}

        target_url = "https://console.cloud.google.com/deploy/delivery-pipelines/us-central1/conductor-v3-pipeline"
        ctrl.navigate_tab(3, target_url)

        assert ctrl.pages[3] == mock_new_page
        mock_new_page.goto.assert_called_once_with(target_url, timeout=25000, wait_until="domcontentloaded")
        mock_new_page.bring_to_front.assert_called_once()

        # 2. CDP reconnection when browser is disconnected
        mock_browser = MagicMock()
        mock_browser.is_connected = MagicMock(return_value=False)
        ctrl.browser = mock_browser

        mock_reconnected_browser = MagicMock()
        mock_reconnected_context = MagicMock()
        mock_reconnected_page = MagicMock()
        mock_reconnected_page.is_closed = MagicMock(return_value=False)
        mock_reconnected_page.url = "about:blank"
        mock_reconnected_context.new_page.return_value = mock_reconnected_page
        mock_reconnected_browser.contexts = [mock_reconnected_context]
        ctrl.playwright.chromium.connect_over_cdp.return_value = mock_reconnected_browser

        ctrl.navigate_tab(3, target_url)
        ctrl.playwright.chromium.connect_over_cdp.assert_called_with("http://127.0.0.1:9222")
        assert ctrl.browser == mock_reconnected_browser

    def test_revert_state_resets_tab_3_url_and_active_release_id(self):
        """Validates that revert_state restores Tab 3 delivery pipeline URL and cleans up IDs."""
        auto = DemonstrationAutopilot(dry_run=True, auto_cleanup=False)
        auto.active_release_id = "release-v3-promoted-abc"
        auto.active_rollout_id = "release-v3-promoted-abc-to-prod-0001"
        auto.tabs[3].url = (
            f"https://console.cloud.google.com/deploy/delivery-pipelines/{auto.region}/"
            f"conductor-v3-pipeline/releases/{auto.active_release_id}?project={auto.project_id}"
        )

        expected_pipeline_url = (
            f"https://console.cloud.google.com/deploy/delivery-pipelines/{auto.region}/"
            f"conductor-v3-pipeline?project={auto.project_id}"
        )

        auto.revert_state(quiet=True)
        assert auto.tabs[3].url == expected_pipeline_url
        assert auto.active_release_id is None
        assert auto.active_rollout_id is None

    def test_stage_4_honors_preexisting_active_release_id(self):
        """Validates Stage 4 preserves pre-existing active release ID without clobbering."""
        auto = DemonstrationAutopilot(dry_run=True, auto_cleanup=False)
        auto.active_release_id = "release-v3-custom-999"
        mock_navigate = MagicMock()
        auto.browser_controller.navigate_tab = mock_navigate

        expected_pipe_url = (
            f"https://console.cloud.google.com/deploy/delivery-pipelines/{auto.region}/"
            f"conductor-v3-pipeline?project={auto.project_id}"
        )
        expected_rel_url = (
            f"https://console.cloud.google.com/deploy/delivery-pipelines/{auto.region}/"
            f"conductor-v3-pipeline/releases/release-v3-custom-999?project={auto.project_id}"
        )

        with patch("sys.stdout", new_callable=io.StringIO) as buf:
            auto.stage_4_canary_rollout()
            out = buf.getvalue()

        assert auto.active_release_id == "release-v3-custom-999"
        assert auto.tabs[3].url == expected_rel_url
        assert mock_navigate.call_count == 2
        assert mock_navigate.call_args_list[0] == call(3, expected_pipe_url)
        assert mock_navigate.call_args_list[1] == call(3, expected_rel_url)
        assert "Approve production rollout promotion for release-v3-custom-999? [Y/n] Y" in out
        assert "[Tab Transition] Navigated Tab 3 to promoted release overview: release-v3-custom-999" in out

    def test_trigger_or_fetch_live_rollout_dict_envelope_releases(self):
        """Validates release discovery parses dictionary-wrapped releases payloads."""
        auto_live = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)
        mock_list_proc = MagicMock(
            returncode=0,
            stdout='{"releases": [{"name": "projects/p/locations/l/deliveryPipelines/conductor-v3-pipeline/releases/rel-dict-456"}]}',
            stderr="",
        )
        mock_ro_proc = MagicMock(returncode=0, stdout="[]", stderr="")
        mock_prom_proc = MagicMock(
            returncode=0,
            stdout='{"name": "rel-dict-456-to-prod-0001", "approvalState": "NEEDS_APPROVAL"}',
            stderr="",
        )

        with patch("subprocess.run", side_effect=[mock_list_proc, mock_ro_proc, mock_prom_proc]):
            info = auto_live.trigger_or_fetch_live_rollout()
            assert info["release_id"] == "rel-dict-456"
            assert "releases/rel-dict-456" in info["releaseUrl"]

    def test_trigger_or_fetch_live_rollout_subprocess_error_logging(self):
        """Validates release coordination logs explanatory notices on subprocess failures."""
        auto_live = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)
        mock_fail_proc = MagicMock(returncode=1, stdout="", stderr="Permission denied by IAM policy")

        with patch("subprocess.run", return_value=mock_fail_proc), \
             patch("sys.stdout", new_callable=io.StringIO) as buf:
            info = auto_live.trigger_or_fetch_live_rollout()
            out = buf.getvalue()

        assert info["release_id"] == "release-v3"
        assert "[Rollout Notice] Release discovery command failed (exit code 1): Permission denied by IAM policy" in out

    def test_coordinate_rollout_approval_empty_arguments_guard(self):
        """Validates coordinate_rollout_approval rejects empty arguments safely."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)
        with patch("sys.stdout", new_callable=io.StringIO) as buf:
            assert auto.coordinate_rollout_approval("", "") is False
            assert auto.coordinate_rollout_approval("rel-1", "") is False
            assert auto.coordinate_rollout_approval("", "ro-1") is False
            out = buf.getvalue()
        assert "[Approval Notice] Cannot approve rollout: missing release_id or rollout_id." in out

    def test_browser_controller_navigate_tab_checks_connectivity_before_page_creation(self):
        """Validates navigate_tab reconnects disconnected browser before page creation."""
        ctrl = BrowserController(dry_run=False, cdp="http://127.0.0.1:9222")
        ctrl.playwright = MagicMock()

        mock_dead_browser = MagicMock()
        mock_dead_browser.is_connected = MagicMock(return_value=False)
        ctrl.browser = mock_dead_browser

        mock_dead_context = MagicMock()
        mock_dead_context.new_page.side_effect = RuntimeError("Context closed!")
        ctrl.context = mock_dead_context

        mock_closed_page = MagicMock()
        mock_closed_page.is_closed = MagicMock(return_value=True)
        ctrl.pages = {3: mock_closed_page}

        mock_reconnected_browser = MagicMock()
        mock_reconnected_context = MagicMock()
        mock_fresh_page = MagicMock()
        mock_fresh_page.is_closed = MagicMock(return_value=False)
        mock_fresh_page.url = "about:blank"
        mock_reconnected_context.new_page.return_value = mock_fresh_page
        mock_reconnected_browser.contexts = [mock_reconnected_context]
        ctrl.playwright.chromium.connect_over_cdp.return_value = mock_reconnected_browser

        target_url = "https://console.cloud.google.com/deploy/delivery-pipelines/us-central1/conductor-v3-pipeline"
        ctrl.navigate_tab(3, target_url)

        assert ctrl.pages[3] == mock_fresh_page
        mock_fresh_page.goto.assert_called_once_with(target_url, timeout=25000, wait_until="domcontentloaded")

    def test_revert_state_resets_tab_2_and_tab_3_urls_and_browser(self):
        """Validates revert_state restores both dynamic tab URLs and resets live browser."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)
        auto.tabs[2].url = "https://console.cloud.google.com/cloud-build/builds;region=us-central1/custom-build"
        auto.tabs[3].url = "https://console.cloud.google.com/deploy/delivery-pipelines/us-central1/conductor-v3-pipeline/releases/custom-rel"
        auto.active_release_id = "custom-rel"
        auto.active_rollout_id = "custom-rel-to-prod-0001"

        mock_page_2 = MagicMock()
        mock_page_2.url = auto.tabs[2].url
        mock_page_3 = MagicMock()
        mock_page_3.url = auto.tabs[3].url
        auto.browser_controller.pages = {2: mock_page_2, 3: mock_page_3}

        expected_pipe_url = (
            f"https://console.cloud.google.com/deploy/delivery-pipelines/{auto.region}/"
            f"conductor-v3-pipeline?project={auto.project_id}"
        )
        expected_build_url = (
            f"https://console.cloud.google.com/cloud-build/builds?project={auto.project_id}&region={auto.region}"
        )

        with patch("subprocess.run") as mock_sub:
            mock_sub.return_value = MagicMock(returncode=0, stdout="", stderr="")
            auto.revert_state(quiet=True)

        assert auto.tabs[3].url == expected_pipe_url
        assert auto.tabs[2].url == expected_build_url
        assert auto.active_release_id is None
        assert auto.active_rollout_id is None
        mock_page_3.goto.assert_called_with(expected_pipe_url, timeout=25000, wait_until="domcontentloaded")
        mock_page_2.goto.assert_called_with(expected_build_url, timeout=25000, wait_until="domcontentloaded")

    def test_trigger_or_fetch_live_rollout_mock_and_dry_run(self):
        """Validates Cloud Deploy rollout discovery and approval gating."""
        # Dry run returns synthetic release requiring approval
        auto_dry = DemonstrationAutopilot(dry_run=True)
        ro_dry = auto_dry.trigger_or_fetch_live_rollout()
        assert ro_dry["approvalState"] == "NEEDS_APPROVAL"
        assert ro_dry["target"] == "prod"
        assert "deploy/delivery-pipelines" in ro_dry["consoleUrl"]

        # Live mode with mock gcloud deploy promoting release
        auto_live = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)

        def mock_gcloud(cmd, **kwargs):
            m = MagicMock()
            m.returncode = 0
            if "releases" in cmd and "list" in cmd:
                m.stdout = '[{"name": "projects/p/locations/r/deliveryPipelines/pl/releases/rel-test"}]'
            elif "rollouts" in cmd and "list" in cmd:
                m.stdout = "[]"
            elif "releases" in cmd and "promote" in cmd:
                m.stdout = (
                    '{"name": "projects/p/locations/r/deliveryPipelines/pl/releases/rel-test/rollouts/ro-test", '
                    '"approvalState": "NEEDS_APPROVAL"}'
                )
            else:
                m.stdout = "{}"
            return m

        with patch("subprocess.run", side_effect=mock_gcloud):
            ro_live = auto_live.trigger_or_fetch_live_rollout()
            assert ro_live["release_id"] == "rel-test"
            assert ro_live["rollout_id"] == "ro-test"
            assert ro_live["approvalState"] == "NEEDS_APPROVAL"
            assert auto_live.created_rollout is True

            auto_live.revert_state(quiet=True)
            assert auto_live.created_rollout is False

    def test_coordinate_rollout_approval_mock(self):
        """Validates dual-path rollout approval coordination via UI and CLI."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)

        # Mock Tab 3 page with Approve button
        mock_page = MagicMock()
        mock_btn = MagicMock()
        mock_btn.count.return_value = 1
        mock_btn.is_visible.return_value = True
        mock_page.locator.return_value.first = mock_btn
        auto.browser_controller.pages[3] = mock_page

        mock_proc = MagicMock()
        mock_proc.returncode = 0
        mock_proc.stdout = "Approved"

        with patch("subprocess.run", return_value=mock_proc):
            res = auto.coordinate_rollout_approval("rel-123", "ro-123")
            assert res is True
            mock_btn.click.assert_called()

    def test_revert_cancels_pending_rollouts_mock(self):
        """Validates cancellation of pending demonstration rollouts on revert."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)

        commands_run = []

        def mock_gcloud(cmd, **kwargs):
            commands_run.append(list(cmd))
            m = MagicMock()
            m.returncode = 0
            if "releases" in cmd and "list" in cmd:
                m.stdout = '[{"name": "projects/p/locations/r/deliveryPipelines/pl/releases/demo-rel"}]'
            elif "rollouts" in cmd and "list" in cmd:
                m.stdout = (
                    '[{"name": "projects/p/.../releases/demo-rel/rollouts/demo-ro-01", "state": "IN_PROGRESS"}, '
                    '{"name": "projects/p/.../releases/demo-rel/rollouts/demo-ro-02", "state": "SUCCEEDED"}]'
                )
            elif "rollouts" in cmd and "cancel" in cmd:
                m.stdout = "Cancelled"
            else:
                m.stdout = ""
            return m

        with patch("subprocess.run", side_effect=mock_gcloud):
            auto.revert_state(quiet=True)

        cancel_calls = [c for c in commands_run if "cancel" in c]
        assert len(cancel_calls) == 1
        assert "demo-ro-01" in cancel_calls[0]

    def test_wait_for_cdp_cli_argument_parsing(self):
        """Validates --wait-for-cdp flag parsing and default timeout assignment."""
        res_help = subprocess.run(
            [sys.executable, str(AUTOPILOT_SCRIPT), "--help"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_help.returncode == 0
        assert "--wait-for-cdp" in res_help.stdout
        assert "TIMEOUT" in res_help.stdout

        assert validate_cdp_timeout("60") == 60
        assert validate_cdp_timeout("120") == 120
        with pytest.raises(Exception):
            validate_cdp_timeout("0")
        with pytest.raises(Exception):
            validate_cdp_timeout("-10")
        with pytest.raises(Exception):
            validate_cdp_timeout("invalid")

        res_invalid = subprocess.run(
            [sys.executable, str(AUTOPILOT_SCRIPT), "--wait-for-cdp=-5", "--dry-run"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_invalid.returncode != 0

        res_zero = subprocess.run(
            [sys.executable, str(AUTOPILOT_SCRIPT), "--wait-for-cdp=0", "--dry-run"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_zero.returncode != 0

        # Verify argparse default const assignment when flag is passed without a value
        import argparse
        test_parser = argparse.ArgumentParser()
        test_parser.add_argument(
            "--wait-for-cdp",
            nargs="?",
            const=120,
            type=validate_cdp_timeout,
            default=None,
        )
        parsed_flag_only = test_parser.parse_args(["--wait-for-cdp"])
        assert parsed_flag_only.wait_for_cdp == 120
        parsed_custom = test_parser.parse_args(["--wait-for-cdp=45"])
        assert parsed_custom.wait_for_cdp == 45
        parsed_none = test_parser.parse_args([])
        assert parsed_none.wait_for_cdp is None

    def test_print_macos_connection_guidance(self):
        """Validates macOS connection guidance formatting and command recommendations."""
        buf = io.StringIO()
        print_macos_connection_guidance("http://127.0.0.1:9222", output_stream=buf)
        output = buf.getvalue()

        assert "./scripts/launch_macos_rehearsal.sh" in output
        assert 'open -n -a "Google Chrome"' in output
        assert "--remote-debugging-port=9222" in output
        assert '--remote-allow-origins="*"' in output
        assert '--user-data-dir="$HOME/chrome-debug"' in output
        assert "ssh -N -R 9222:127.0.0.1:9222" in output
        assert "averyn-codeassist.c.googlers.com" in output

        buf_custom = io.StringIO()
        print_macos_connection_guidance("http://127.0.0.1:9444", output_stream=buf_custom)
        output_custom = buf_custom.getvalue()
        assert "--port=9444" in output_custom
        assert "--remote-debugging-port=9444" in output_custom

    def test_wait_for_cdp_polling_and_countdown_output(self):
        """Validates periodic polling output and countdown timer progression."""
        buf = io.StringIO()
        poll_count = 0

        def mock_probe(url):
            nonlocal poll_count
            poll_count += 1
            if poll_count >= 2:
                return True, "Mock Chrome/136 connected"
            return False, "Waiting for listener"

        with patch("scripts.demo_autopilot.probe_cdp_endpoint", side_effect=mock_probe):
            ok = wait_for_cdp_tunnel(
                cdp_url="http://127.0.0.1:9222",
                timeout_seconds=5,
                poll_interval=0.05,
                output_stream=buf,
            )
            assert ok is True
            assert poll_count >= 2

        content = buf.getvalue()
        assert "[CDP Polling] Waiting for tunnel connection..." in content
        assert "[CDP Tunnel Connected]" in content
        assert "Mock Chrome/136 connected" in content

    def test_wait_for_cdp_timeout_handling_and_diagnostics(self):
        """Validates timeout expiration, diagnostic output, and failure exit."""
        buf = io.StringIO()

        with patch(
            "scripts.demo_autopilot.probe_cdp_endpoint",
            return_value=(False, "Connection refused"),
        ):
            ok = wait_for_cdp_tunnel(
                cdp_url="http://127.0.0.1:9222",
                timeout_seconds=1,
                poll_interval=0.1,
                output_stream=buf,
            )
            assert ok is False

        content = buf.getvalue()
        assert "[CDP Tunnel Timeout]" in content
        assert "Troubleshooting diagnostics:" in content
        assert "./scripts/launch_macos_rehearsal.sh" in content
        assert "ssh -N -R 9222:127.0.0.1:9222" in content

        res_cli = subprocess.run(
            [
                sys.executable,
                str(AUTOPILOT_SCRIPT),
                "--wait-for-cdp=1",
                "--cdp=http://127.0.0.1:59996",
                "--dry-run",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_cli.returncode == 1
        assert "[CDP Tunnel Timeout]" in (res_cli.stdout + res_cli.stderr)
        assert "Troubleshooting diagnostics:" in (res_cli.stdout + res_cli.stderr)

    def test_wait_for_cdp_successful_connection_handoff(self):
        """Validates simulated active CDP endpoint detection and rehearsal handoff."""
        from http.server import BaseHTTPRequestHandler, HTTPServer
        import threading

        class MockCDPHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/json/version":
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(b'{"Browser": "Chrome/136.0.7050.0"}')
                else:
                    self.send_response(404)
                    self.end_headers()

            def log_message(self, format, *args):
                pass

        httpd = HTTPServer(("127.0.0.1", 0), MockCDPHandler)
        port = httpd.server_address[1]
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()

        try:
            buf = io.StringIO()
            ok = wait_for_cdp_tunnel(
                cdp_url=f"http://127.0.0.1:{port}",
                timeout_seconds=5,
                poll_interval=0.1,
                output_stream=buf,
            )
            assert ok is True
            assert "CDP Tunnel Connected" in buf.getvalue()

            res = subprocess.run(
                [
                    sys.executable,
                    str(AUTOPILOT_SCRIPT),
                    "--wait-for-cdp=5",
                    f"--cdp=http://127.0.0.1:{port}",
                    "--dry-run",
                    "--stage=1",
                ],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            assert res.returncode == 0
            assert "CDP Tunnel Connected" in res.stdout
            assert "[Stage 1/5] Developer Inception with Antigravity" in res.stdout
            assert "Autonomous Presentation Autopilot Completed Successfully" in res.stdout
        finally:
            httpd.shutdown()
            httpd.server_close()

    def test_wait_for_cdp_custom_port_diagnostics(self):
        """Validates diagnostic messages adapt to custom CDP port numbers."""
        buf = io.StringIO()
        with patch(
            "scripts.demo_autopilot.probe_cdp_endpoint",
            return_value=(False, "Connection refused"),
        ):
            ok = wait_for_cdp_tunnel(
                cdp_url="http://127.0.0.1:9555",
                timeout_seconds=1,
                poll_interval=0.1,
                output_stream=buf,
            )
            assert ok is False

        content = buf.getvalue()
        assert "--remote-debugging-port=9555" in content
        assert "ssh -N -R 9555:127.0.0.1:9555" in content
        assert "http://127.0.0.1:9555/json/version" in content

    def test_autopilot_setup_wait_for_cdp_timeout_raises_connection_error(self):
        """Validates that setup() raises ConnectionError when CDP tunnel times out."""
        auto = DemonstrationAutopilot(
            wait_for_cdp=1,
            dry_run=False,
            auto_cleanup=False,
            cdp="http://127.0.0.1:59997",
        )
        with patch("scripts.demo_autopilot.probe_cloud_workstation", return_value=(True, "Running", {})), \
             patch("scripts.demo_autopilot.probe_cdp_endpoint", return_value=(False, "Refused")), \
             patch("scripts.demo_autopilot.wait_for_cdp_tunnel", return_value=False):
            with pytest.raises(ConnectionError, match="CDP tunnel connection timed out"):
                auto.setup()

    def test_autopilot_init_wait_for_cdp_defaults_cdp_url(self):
        """Validates that wait_for_cdp defaults cdp endpoint to port 9222."""
        auto_default = DemonstrationAutopilot(wait_for_cdp=60, dry_run=True)
        assert auto_default.cdp == "http://127.0.0.1:9222"
        assert auto_default.browser_controller.cdp == "http://127.0.0.1:9222"

        auto_custom = DemonstrationAutopilot(
            wait_for_cdp=60,
            cdp="http://127.0.0.1:9333",
            dry_run=True,
        )
        assert auto_custom.cdp == "http://127.0.0.1:9333"
        assert auto_custom.browser_controller.cdp == "http://127.0.0.1:9333"

    def test_main_empty_cdp_flag_defaults_when_wait_for_cdp_active(self):
        """Validates that whitespace cdp flags default to port 9222."""
        res = subprocess.run(
            [
                sys.executable,
                str(AUTOPILOT_SCRIPT),
                "--wait-for-cdp=1",
                "--cdp=",
                "--dry-run",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode in (0, 1)
        output = res.stdout + res.stderr
        assert "Port 9222" in output
        assert "--remote-debugging-port=9222" in output

    def test_autopilot_setup_wait_for_cdp_success_initializes_browser(self):
        """Validates that setup() initializes browser controller when CDP tunnel connects."""
        auto = DemonstrationAutopilot(
            wait_for_cdp=5,
            dry_run=False,
            auto_cleanup=False,
            cdp="http://127.0.0.1:59999",
        )
        with patch("scripts.demo_autopilot.probe_cdp_endpoint", side_effect=[(False, "Refused"), (True, "Ready")]):
            with patch("scripts.demo_autopilot.wait_for_cdp_tunnel", return_value=True) as mock_tunnel:
                with patch.object(auto.browser_controller, "initialize") as mock_init:
                    with patch.object(auto, "_acquire_lock"):
                        with patch("scripts.demo_autopilot.probe_cloud_workstation", return_value=(True, "Running", {})):
                            auto.setup()
                            assert mock_tunnel.called
                            assert mock_init.called

    def test_cloud_workstation_preflight_running_passes(self):
        """Validates that pre-flight check succeeds when Cloud Workstation is running."""
        mock_proc = MagicMock()
        mock_proc.returncode = 0
        mock_proc.stdout = '{"state": "STATE_RUNNING", "host": "nokia-ebc-demo.cloudworkstations.dev"}'

        with patch("subprocess.run", return_value=mock_proc):
            ok, msg, data = probe_cloud_workstation("nokia-ebc-demo")
            assert ok is True
            assert "running" in msg
            assert data["state"] == "STATE_RUNNING"

            all_ok, messages = validate_environment(
                check_workstation=True,
                dry_run=False,
                workstation_name="nokia-ebc-demo",
            )
            assert all_ok is True
            assert any("STATE_RUNNING" in m for m in messages)

    def test_cloud_workstation_preflight_stopped_fails_fast(self):
        """Validates that stopped Cloud Workstation triggers fail-fast error with guidance."""
        mock_proc = MagicMock()
        mock_proc.returncode = 0
        mock_proc.stdout = '{"state": "STATE_STOPPED", "host": "nokia-ebc-demo.cloudworkstations.dev"}'

        with patch("subprocess.run", return_value=mock_proc):
            ok, msg, data = probe_cloud_workstation("nokia-ebc-demo")
            assert ok is False
            assert "non-running" in msg

            all_ok, messages = validate_environment(
                check_workstation=True,
                dry_run=False,
                workstation_name="nokia-ebc-demo",
            )
            assert all_ok is False
            full_msg = "\n".join(messages)
            assert "gcloud workstations start nokia-ebc-demo" in full_msg
            assert "provision_demo_workstation.sh" in full_msg

    def test_cloud_workstation_preflight_unreachable_fails_fast(self):
        """Validates that unreachable Cloud Workstation endpoint triggers fail-fast error."""
        # Both gcloud and HTTP probe fail
        with patch("subprocess.run", side_effect=OSError("gcloud not found")):
            with patch("urllib.request.urlopen", side_effect=OSError("Network unreachable")):
                ok, msg, _ = probe_cloud_workstation("nokia-ebc-demo")
                assert ok is False
                assert "unreachable" in msg

    def test_cloud_workstation_dry_run_skips_network_probe(self):
        """Validates that dry-run mode skips Cloud Workstation network checks."""
        with patch("subprocess.run") as mock_run:
            all_ok, messages = validate_environment(
                check_workstation=True,
                dry_run=True,
                workstation_name="nokia-ebc-demo",
            )
            assert all_ok is True
            assert any("Skipped Cloud Workstation network probe" in m for m in messages)
            # Ensure no workstation command was executed
            for call in mock_run.call_args_list:
                args = call[0][0]
                if isinstance(args, list):
                    assert "workstations" not in args

    def test_cloud_workstation_setup_stopped_raises_connection_error(self):
        """Validates that setup() raises ConnectionError when Cloud Workstation is stopped."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)
        with patch("scripts.demo_autopilot.probe_cloud_workstation", return_value=(False, "Stopped", {})):
            with patch.object(auto, "_acquire_lock"):
                with pytest.raises(ConnectionError, match="gcloud workstations start"):
                    auto.setup()

    def test_rollout_approval_already_approved_state_skips_duplicate_cli(self):
        """Validates already approved rollouts proceed cleanly without duplicate approval calls."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)
        mock_desc = MagicMock()
        mock_desc.returncode = 0
        mock_desc.stdout = '{"approvalState": "APPROVED", "state": "IN_PROGRESS"}'

        with patch("subprocess.run", return_value=mock_desc) as mock_run:
            res = auto.coordinate_rollout_approval("rel-test", "ro-test")
            assert res is True
            # Verify rollouts approve command was never issued
            for call in mock_run.call_args_list:
                args = call[0][0]
                if isinstance(args, list):
                    assert "approve" not in args

    def test_rollout_approval_succeeded_state_skips_duplicate_cli(self):
        """Validates rollouts in SUCCEEDED state proceed cleanly without duplicate approval calls."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)
        mock_desc = MagicMock()
        mock_desc.returncode = 0
        mock_desc.stdout = '{"approvalState": "DOES_NOT_NEED_APPROVAL", "state": "SUCCEEDED"}'

        with patch("subprocess.run", return_value=mock_desc) as mock_run:
            res = auto.coordinate_rollout_approval("rel-test", "ro-test")
            assert res is True
            for call in mock_run.call_args_list:
                args = call[0][0]
                if isinstance(args, list):
                    assert "approve" not in args

    def test_rollout_approval_http_400_precondition_handled_gracefully(self):
        """Validates rollout approval handles HTTP 400 precondition errors gracefully."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)

        def mock_subprocess(cmd, **kwargs):
            m = MagicMock()
            if "describe" in cmd:
                m.returncode = 1
                m.stdout = ""
                m.stderr = "not found"
            elif "approve" in cmd:
                m.returncode = 1
                m.stdout = ""
                m.stderr = "ERROR: (gcloud.deploy.rollouts.approve) HTTP 400: FAILED_PRECONDITION: Rollout is already approved."
            return m

        with patch("subprocess.run", side_effect=mock_subprocess):
            res = auto.coordinate_rollout_approval("rel-test", "ro-test")
            assert res is True

    def test_inter_stage_synchronization_barrier_execution(self):
        """Validates inter-stage synchronization barriers complete before tab transitions."""
        auto = DemonstrationAutopilot(dry_run=True, auto_cleanup=False)
        mock_sync = MagicMock(return_value=True)
        auto.browser_controller.synchronize_completion = mock_sync

        auto.synchronize_stage_barrier(stage=1, tab_id=1)
        mock_sync.assert_called_with(tab_id=1)

    def test_stage_5_presenter_visibility_dwell_configuration(self):
        """Validates Stage 5 presenter visibility dwell configuration."""
        rec = PACING_PRESETS["recording"]
        reh = PACING_PRESETS["rehearsal"]
        fst = PACING_PRESETS["fast"]

        assert rec.dwell_presenter_visibility_s > reh.dwell_presenter_visibility_s > fst.dwell_presenter_visibility_s
        assert rec.dwell_presenter_visibility_s >= 5.0
        assert reh.dwell_presenter_visibility_s >= 2.0
        assert fst.dwell_presenter_visibility_s <= 0.1

    def test_browser_controller_clean_close_and_detach(self):
        """Validates browser controller closes cleanly and detaches without abrupt cutoff."""
        # CDP mode detaches without killing external browser
        cdp_ctrl = BrowserController(dry_run=False, cdp="http://127.0.0.1:9222")
        mock_browser = MagicMock()
        mock_pw = MagicMock()
        cdp_ctrl.browser = mock_browser
        cdp_ctrl.playwright = mock_pw
        cdp_ctrl.close()
        assert not mock_browser.close.called
        assert mock_pw.stop.called

        # Standalone mode closes browser
        local_ctrl = BrowserController(dry_run=False)
        mock_local_b = MagicMock()
        mock_local_pw = MagicMock()
        local_ctrl.browser = mock_local_b
        local_ctrl.playwright = mock_local_pw
        local_ctrl.close()
        assert mock_local_b.close.called
        assert mock_local_pw.stop.called

    def test_switch_tab_scrolls_with_page_evaluate(self):
        """Validates tab switching executes page scroll evaluation without errors."""
        ctrl = BrowserController(dry_run=False)
        mock_page = MagicMock()
        ctrl.pages[2] = mock_page
        tab2 = BrowserTab(
            tab_id=2,
            name="Cloud Build History",
            surface="Surface 3",
            url="https://console.cloud.google.com/cloud-build",
            scroll_target=120,
            description="Test tab",
        )
        ctrl.switch_tab(tab2, PACING_PRESETS["fast"])
        mock_page.bring_to_front.assert_called_once()
        mock_page.evaluate.assert_called_once_with("window.scrollTo(0, 120)")

    def test_workstation_host_url_scheme_stripping(self):
        """Validates URL scheme stripping across workstation host and name derivation."""
        derived_host = derive_workstation_host("nokia", "https://custom.workstations.dev")
        assert derived_host == "custom.workstations.dev"

        derived_name = derive_workstation_name("nokia", "https://custom-name.cluster.cloudworkstations.dev")
        assert derived_name == "custom-name"

        with patch("subprocess.run", side_effect=OSError("gcloud not installed")):
            with patch("urllib.request.urlopen") as mock_urlopen:
                mock_resp = MagicMock()
                mock_resp.__enter__.return_value = mock_resp
                mock_urlopen.return_value = mock_resp
                ok, msg, _ = probe_cloud_workstation(
                    workstation_name="custom-name",
                    workstation_host="https://custom-name.workstations.dev",
                )
                assert ok is True
                called_req = mock_urlopen.call_args[0][0]
                assert called_req.full_url == "https://custom-name.workstations.dev"

    def test_probe_cloud_workstation_fallback_customer_derivation(self):
        """Validates fallback customer host derivation when workstation name lacks standard suffix."""
        with patch("subprocess.run", side_effect=OSError("gcloud not installed")):
            with patch("urllib.request.urlopen") as mock_urlopen:
                mock_resp = MagicMock()
                mock_resp.__enter__.return_value = mock_resp
                mock_urlopen.return_value = mock_resp
                ok, msg, _ = probe_cloud_workstation(workstation_name="pfizer")
                assert ok is True
                called_req = mock_urlopen.call_args[0][0]
                assert "pfizer-ebc-demo" in called_req.full_url
                assert "nokia" not in called_req.full_url

    def test_rollout_approval_lowercase_and_snake_case_state(self):
        """Validates rollout approval handles lowercase status values and alternate field names."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)
        mock_desc = MagicMock()
        mock_desc.returncode = 0
        mock_desc.stdout = '{"approval_state": "approved", "state": "succeeded"}'

        with patch("subprocess.run", return_value=mock_desc) as mock_run:
            res = auto.coordinate_rollout_approval("rel-test", "ro-test")
            assert res is True
            for call in mock_run.call_args_list:
                args = call[0][0]
                if isinstance(args, list):
                    assert "approve" not in args

    def test_intermittent_cdp_evaluation_failure_barrier_resilience(self):
        """Validates stage barrier resilience during simulated CDP communication errors."""
        ctrl = BrowserController(dry_run=False)
        mock_page = MagicMock()
        mock_page.is_closed.return_value = False
        mock_page.evaluate.side_effect = Exception("CDP connection closed")
        ctrl.pages[1] = mock_page

        synced = ctrl.synchronize_completion(tab_id=1)
        assert synced is False

        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)
        auto.browser_controller = ctrl
        barrier_res = auto.synchronize_stage_barrier(stage=1, tab_id=1)
        assert barrier_res is False

    def test_probe_cloud_workstation_running_state_normalization(self):
        """Validates workstation state normalization across case variations and enum prefixes."""
        # Non-prefixed uppercase RUNNING
        mock_proc1 = MagicMock()
        mock_proc1.returncode = 0
        mock_proc1.stdout = '{"state": "RUNNING"}'

        with patch("subprocess.run", return_value=mock_proc1):
            ok, msg, data = probe_cloud_workstation("nokia-ebc-demo")
            assert ok is True
            assert "running" in msg
            assert data["state"] == "RUNNING"

        # Non-prefixed lowercase running
        mock_proc2 = MagicMock()
        mock_proc2.returncode = 0
        mock_proc2.stdout = '{"state": "running"}'

        with patch("subprocess.run", return_value=mock_proc2):
            ok, msg, data = probe_cloud_workstation("nokia-ebc-demo")
            assert ok is True
            assert "running" in msg

    def test_derive_workstation_host_and_name_whitespace_handling(self):
        """Validates whitespace fallback and port stripping in workstation derivation."""
        # Whitespace custom host falls back to customer derivation
        host = derive_workstation_host("pfizer", "   ")
        assert "pfizer-ebc-demo" in host

        # Port numbers stripped from derived workstation resource name
        name_with_port = derive_workstation_name("nokia", "https://custom-ws:8443.cloudworkstations.dev")
        assert name_with_port == "custom-ws"

        name_direct_port = derive_workstation_name("nokia", "custom-ws:8080")
        assert name_direct_port == "custom-ws"

        # Whitespace host in probe falls back to valid customer endpoint
        with patch("subprocess.run", side_effect=OSError("gcloud not installed")):
            with patch("urllib.request.urlopen") as mock_urlopen:
                mock_resp = MagicMock()
                mock_resp.__enter__.return_value = mock_resp
                mock_urlopen.return_value = mock_resp
                ok, msg, _ = probe_cloud_workstation(
                    workstation_name="pfizer-ebc-demo",
                    workstation_host="   ",
                )
                assert ok is True
                called_req = mock_urlopen.call_args[0][0]
                assert "pfizer-ebc-demo" in called_req.full_url
                assert "https://" != called_req.full_url

    def test_rollout_approval_enum_prefixes_handled(self):
        """Validates that enum-prefixed approval states skip duplicate approval commands."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)

        # STATE_SUCCEEDED prefix
        mock_desc1 = MagicMock()
        mock_desc1.returncode = 0
        mock_desc1.stdout = '{"approvalState": "NEEDS_APPROVAL", "state": "STATE_SUCCEEDED"}'

        with patch("subprocess.run", return_value=mock_desc1) as mock_run1:
            res1 = auto.coordinate_rollout_approval("rel-test", "ro-test")
            assert res1 is True
            for call in mock_run1.call_args_list:
                args = call[0][0]
                if isinstance(args, list):
                    assert "approve" not in args

        # APPROVAL_STATE_APPROVED prefix
        mock_desc2 = MagicMock()
        mock_desc2.returncode = 0
        mock_desc2.stdout = '{"approvalState": "APPROVAL_STATE_APPROVED", "state": "PENDING"}'

        with patch("subprocess.run", return_value=mock_desc2) as mock_run2:
            res2 = auto.coordinate_rollout_approval("rel-test", "ro-test")
            assert res2 is True
            for call in mock_run2.call_args_list:
                args = call[0][0]
                if isinstance(args, list):
                    assert "approve" not in args

    def test_trigger_or_fetch_live_rollout_snake_case_target_id(self):
        """Validates that snake_case target IDs match existing prod rollouts."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)

        def fake_run(cmd, **kwargs):
            m = MagicMock()
            m.returncode = 0
            if "releases" in cmd and "list" in cmd:
                m.stdout = '[{"name": "projects/p/locations/r/deliveryPipelines/dp/releases/rel-test"}]'
            elif "rollouts" in cmd and "list" in cmd:
                m.stdout = (
                    '[{"name": "projects/p/locations/r/deliveryPipelines/dp/releases/rel-test/rollouts/ro-existing",'
                    ' "target_id": "prod", "approval_state": "APPROVED"}]'
                )
            elif "promote" in cmd:
                m.stdout = '{"name": "projects/p/locations/r/deliveryPipelines/dp/releases/rel-test/rollouts/ro-promoted"}'
            return m

        with patch("subprocess.run", side_effect=fake_run) as mock_run:
            info = auto.trigger_or_fetch_live_rollout()
            assert info["rollout_id"] == "ro-existing"
            called_cmds = [c[0][0] for c in mock_run.call_args_list]
            assert not any("promote" in cmd for cmd in called_cmds)

    def test_setup_stopped_workstation_releases_lock(self, tmp_path):
        """Validates that setup releases locks when workstation pre-flight checks fail."""
        lock_file = tmp_path / "autopilot.lock"
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False, lock_file=lock_file)

        with patch("scripts.demo_autopilot.probe_cloud_workstation", return_value=(False, "Workstation stopped", {})):
            with pytest.raises(ConnectionError, match="Workstation stopped"):
                auto.setup()

        assert auto.holds_lock is False
        assert auto.lock_fd is None

    def test_cleanup_on_exit_releases_resources_on_revert_failure(self, tmp_path):
        """Validates that process locks and browser resources release when revert fails."""
        lock_file = tmp_path / "autopilot.lock"
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=True, lock_file=lock_file)
        auto._acquire_lock()
        auto.created_git_commit = True

        mock_browser = MagicMock()
        mock_pw = MagicMock()
        auto.browser_controller.browser = mock_browser
        auto.browser_controller.playwright = mock_pw

        with patch.object(auto, "revert_state", side_effect=RuntimeError("Disk failure during revert")):
            try:
                auto.cleanup_on_exit()
            except RuntimeError:
                pass

        assert auto.holds_lock is False
        assert auto.lock_fd is None
        assert mock_browser.close.called

    def test_synchronize_completion_has_animation_frame_race_fallback(self):
        """Validates that completion barriers include fallback timer races."""
        ctrl = BrowserController(dry_run=False)
        mock_page = MagicMock()
        mock_page.is_closed.return_value = False
        ctrl.pages[1] = mock_page

        ctrl.synchronize_completion(tab_id=1)
        mock_page.evaluate.assert_called_once()
        eval_expr = mock_page.evaluate.call_args[0][0]
        assert "setTimeout(resolve, 100)" in eval_expr
        assert "requestAnimationFrame" in eval_expr

    def test_probe_cloud_workstation_handles_none_and_whitespace_names(self):
        """Validates workstation probe handles null, empty, and whitespace names."""
        with patch("subprocess.run", side_effect=OSError("gcloud not installed")):
            with patch("urllib.request.urlopen") as mock_urlopen:
                mock_resp = MagicMock()
                mock_resp.__enter__.return_value = mock_resp
                mock_urlopen.return_value = mock_resp

                ok1, msg1, _ = probe_cloud_workstation(workstation_name=None)
                assert ok1 is True
                assert "nokia-ebc-demo" in msg1

                ok2, msg2, _ = probe_cloud_workstation(workstation_name="   ")
                assert ok2 is True
                assert "nokia-ebc-demo" in msg2

    def test_probe_cloud_workstation_handles_list_payload_and_status_field(self):
        """Validates workstation probe handles list payloads, status keys, and network isolation."""
        # Single-element JSON list payload with state
        mock_proc1 = MagicMock()
        mock_proc1.returncode = 0
        mock_proc1.stdout = '[{"state": "STATE_RUNNING"}]'

        with patch("subprocess.run", return_value=mock_proc1):
            with patch("urllib.request.urlopen", side_effect=Exception("network offline")):
                ok, msg, data = probe_cloud_workstation("nokia-ebc-demo")
                assert ok is True
                assert "running" in msg

        # JSON dictionary with status key instead of state
        mock_proc2 = MagicMock()
        mock_proc2.returncode = 0
        mock_proc2.stdout = '{"status": "RUNNING"}'

        with patch("subprocess.run", return_value=mock_proc2):
            with patch("urllib.request.urlopen", side_effect=Exception("network offline")):
                ok, msg, data = probe_cloud_workstation("nokia-ebc-demo")
                assert ok is True
                assert "running" in msg

    def test_derive_workstation_name_subpaths_stripped(self):
        """Validates workstation name extraction strips URL subpaths, ports, and trailing slashes."""
        assert derive_workstation_name("nokia", "custom-ws/terminal") == "custom-ws"
        assert derive_workstation_name("nokia", "https://custom-ws:8443/ide") == "custom-ws"
        assert derive_workstation_name("nokia", "https://custom-ws.cluster.dev/ide/v2") == "custom-ws"

    def test_format_workstation_startup_guidance_empty_or_none_defaults(self):
        """Validates startup guidance handles null, empty, and whitespace workstation names."""
        guidance1 = format_workstation_startup_guidance(None)
        assert "gcloud workstations start nokia-ebc-demo \\" in guidance1

        guidance2 = format_workstation_startup_guidance("   ")
        assert "gcloud workstations start nokia-ebc-demo \\" in guidance2

    def test_coordinate_rollout_approval_list_response_handled(self):
        """Validates rollout approval pre-check unwraps list payloads without issuing duplicate commands."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)
        mock_desc = MagicMock()
        mock_desc.returncode = 0
        mock_desc.stdout = '[{"approvalState": "APPROVED", "state": "SUCCEEDED"}]'

        with patch("subprocess.run", return_value=mock_desc) as mock_run:
            res = auto.coordinate_rollout_approval("rel-test", "ro-test")
            assert res is True
            for call in mock_run.call_args_list:
                args = call[0][0]
                if isinstance(args, list):
                    assert "approve" not in args

    def test_coordinate_rollout_approval_state_succeeded_error_message(self):
        """Validates rollout approval succeeds when CLI reports rollout is already in state SUCCEEDED."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)
        mock_desc = MagicMock()
        mock_desc.returncode = 1
        mock_desc.stdout = ""

        mock_approve = MagicMock()
        mock_approve.returncode = 1
        mock_approve.stderr = "ERROR: (gcloud.deploy.rollouts.approve) Rollout ro-1 cannot be approved: already in state SUCCEEDED."
        mock_approve.stdout = ""

        with patch("subprocess.run", side_effect=[mock_desc, mock_approve]):
            res = auto.coordinate_rollout_approval("rel-test", "ro-test")
            assert res is True

    def test_trigger_or_fetch_live_rollout_full_target_resource_path(self):
        """Validates rollout discovery matches full target resource paths ending in prod."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)

        def fake_run(cmd, **kwargs):
            m = MagicMock()
            m.returncode = 0
            if "releases" in cmd and "list" in cmd:
                m.stdout = '[{"name": "projects/p/locations/r/deliveryPipelines/dp/releases/rel-test"}]'
            elif "rollouts" in cmd and "list" in cmd:
                m.stdout = (
                    '{"rollouts": [{"name": "projects/p/locations/r/deliveryPipelines/dp/releases/rel-test/rollouts/ro-full-target",'
                    ' "targetId": "projects/p/locations/r/deliveryPipelines/dp/targets/prod",'
                    ' "approvalState": "APPROVED"}]}'
                )
            elif "promote" in cmd:
                m.stdout = '{"name": "projects/p/locations/r/deliveryPipelines/dp/releases/rel-test/rollouts/ro-promoted"}'
            return m

        with patch("subprocess.run", side_effect=fake_run) as mock_run:
            info = auto.trigger_or_fetch_live_rollout()
            assert info["rollout_id"] == "ro-full-target"
            called_cmds = [c[0][0] for c in mock_run.call_args_list]
            assert not any("promote" in cmd for cmd in called_cmds)

    def test_synchronize_completion_supports_boolean_is_closed_attribute(self):
        """Validates completion barriers handle boolean is_closed attributes and methods."""
        ctrl = BrowserController(dry_run=False)

        class MockPageOpen:
            is_closed = False
            def wait_for_load_state(self, *a, **k): pass
            def evaluate(self, *a, **k): pass
            def wait_for_timeout(self, *a, **k): pass

        ctrl.pages[1] = MockPageOpen()
        assert ctrl.synchronize_completion(tab_id=1) is True

        class MockPageClosed:
            is_closed = True

        ctrl.pages[2] = MockPageClosed()
        assert ctrl.synchronize_completion(tab_id=2) is False

    def test_keystroke_engine_type_text_string_delay_override(self):
        """Validates keystroke engine accepts string numeric delay overrides without TypeError."""
        engine = KeystrokeEngine(PACING_PRESETS["fast"], dry_run=False)
        buf1 = io.StringIO()
        engine.type_text("test_str_0", delay_override_ms="0", output_stream=buf1)
        assert buf1.getvalue() == "test_str_0\n"

        buf2 = io.StringIO()
        engine.type_text("test_str_10", delay_override_ms="10", output_stream=buf2)
        assert buf2.getvalue() == "test_str_10\n"

    def test_stage_1_terminal_directory_alignment_before_repository_commands(self):
        """Validates that Stage 1 aligns terminal directory to ~/rficonductorv2 before repo commands."""
        autopilot = DemonstrationAutopilot(dry_run=True, auto_cleanup=False)

        assert autopilot.workstation_repo_dir == "~/rficonductorv2"
        assert "cd ~/rficonductorv2" in autopilot.workstation_navigate_cmd
        assert WORKSTATION_REPO_DIR == "~/rficonductorv2"
        assert "cd ~/rficonductorv2" in WORKSTATION_NAVIGATE_CMD

        buf = io.StringIO()
        with patch("sys.stdout", buf):
            autopilot.stage_1_developer_inception()

        output = buf.getvalue()
        align_pos = output.find("[Workstation Browser IDE Terminal] Aligning workspace directory:")
        cd_pos = output.find("cd ~/rficonductorv2")
        test_pos = output.find("[Workstation Browser IDE Terminal] Starting local test validation:")
        go_pos = output.find("(cd backend && go test")

        assert align_pos != -1, "Missing workspace alignment header in Stage 1"
        assert cd_pos != -1, "Missing cd ~/rficonductorv2 in Stage 1"
        assert test_pos != -1, "Missing local test validation header"
        assert align_pos < cd_pos < test_pos < go_pos, "Directory alignment must execute before local tests"

        # Validate non-dry-run terminal command injection order with mock browser controller
        mock_controller = MagicMock()
        mock_controller.dry_run = False
        mock_controller.focus_terminal.return_value = (True, "Terminal ready")

        live_autopilot = DemonstrationAutopilot(pace="fast", dry_run=False, auto_cleanup=False)
        live_autopilot.browser_controller = mock_controller
        live_autopilot.keystroke_engine.browser_controller = mock_controller

        with patch("subprocess.run") as mock_sub:
            mock_sub.return_value = MagicMock(returncode=0, stdout="ok", stderr="")
            live_autopilot.stage_1_developer_inception()

        injected_calls = [
            c[0][0] for c in mock_controller.inject_keystroke_to_terminal.call_args_list if c[0]
        ]
        assert len(injected_calls) >= 5
        assert "cd ~/rficonductorv2" in injected_calls[0], "First injected command must be directory navigation"
        assert "go test" in injected_calls[1], "Second command must be unit test execution"

    def test_antigravity_pairing_prompt_formatting_with_read_command(self):
        """Validates formatting of Antigravity confirmation prompt into a bash read command."""
        prompt = "Allow tool evaluate_compliance_standards execution? [y/N]"
        formatted = format_interactive_prompt(prompt)
        expected = 'read -r -p "Allow tool evaluate_compliance_standards execution? [y/N] " _resp'
        assert formatted == expected

        # Check prompt with trailing spaces is normalized to a single trailing space
        prompt_spaces = "Allow tool evaluate_compliance_standards execution? [y/N]   "
        assert format_interactive_prompt(prompt_spaces) == expected

        # Check custom variable name support
        formatted_custom = format_interactive_prompt(prompt, variable="_approval")
        assert formatted_custom == 'read -r -p "Allow tool evaluate_compliance_standards execution? [y/N] " _approval'

        # Check escaping of embedded quotes
        prompt_quotes = 'Allow tool "evaluate_compliance_standards" execution? [y/N]'
        assert '\\"' in format_interactive_prompt(prompt_quotes)

        # Engine helper delegation
        engine = KeystrokeEngine(PACING_PRESETS["fast"], dry_run=True)
        assert engine.format_interactive_prompt(prompt) == expected

    def test_antigravity_pairing_prompt_terminal_dispatch_prevents_bare_y(self):
        """Validates that browser terminal prompt dispatch executes read -r -p before response."""
        mock_controller = MagicMock()
        mock_controller.dry_run = False
        mock_controller.focus_terminal.return_value = (True, "Focused")

        engine = KeystrokeEngine(
            PACING_PRESETS["fast"],
            dry_run=False,
            browser_controller=mock_controller,
            target_tab_id=1,
        )

        prompt = "Allow tool evaluate_compliance_standards execution? [y/N]"
        buf = io.StringIO()
        resp = engine.handle_interactive_prompt(prompt, default_answer="y", output_stream=buf, inject_browser=True)

        assert resp == "y"
        # Console output contains human-readable prompt and answer
        assert f"{prompt} y" in buf.getvalue()

        # Terminal injection calls must contain read command FIRST, then 'y'
        injected = [c[0][0] for c in mock_controller.inject_keystroke_to_terminal.call_args_list if c[0]]
        assert len(injected) == 2
        assert injected[0] == 'read -r -p "Allow tool evaluate_compliance_standards execution? [y/N] " _resp'
        assert injected[1] == "y"

        # Verify engine history records both commands cleanly
        assert engine.command_history == [injected[0], injected[1]]
        assert engine.last_prompt_command == injected[0]

    def test_bash_read_prompt_execution_prevents_command_not_found(self):
        """Validates that read -r -p in bash executes cleanly while bare y emits command not found."""
        prompt_cmd = format_interactive_prompt("Allow tool evaluate_compliance_standards execution? [y/N]")

        # 1. read command execution in bash cleanly accepts 'y' input
        bash_read = subprocess.run(
            ["bash", "-c", f'{prompt_cmd} && echo "SUCCESS: $_resp"'],
            input="y\n",
            capture_output=True,
            text=True,
            check=False,
        )
        assert bash_read.returncode == 0
        assert "SUCCESS: y" in bash_read.stdout
        assert "command not found" not in bash_read.stderr

        # 2. Bare 'y' in bash fails with command not found (exit code 127)
        bash_bare_y = subprocess.run(
            ["bash", "-c", "y"],
            capture_output=True,
            text=True,
            check=False,
        )
        assert bash_bare_y.returncode == 127
        assert "y: command not found" in bash_bare_y.stderr

    def test_custom_workstation_repo_dir_configuration_and_property_update(self):
        """Validates custom repo dir resolution, environment variable override, and property setter."""
        assert build_workstation_navigate_cmd(None) == WORKSTATION_NAVIGATE_CMD
        assert build_workstation_navigate_cmd("~/rficonductorv2") == WORKSTATION_NAVIGATE_CMD
        assert build_workstation_navigate_cmd("~/custom-repo") == "cd ~/custom-repo || cd /home/user/custom-repo"
        assert build_workstation_navigate_cmd("/opt/myrepo") == "cd /opt/myrepo"

        # Explicit parameter in init
        ap_param = DemonstrationAutopilot(workstation_repo_dir="/opt/param-repo", dry_run=True, auto_cleanup=False)
        assert ap_param.workstation_repo_dir == "/opt/param-repo"
        assert ap_param.workstation_navigate_cmd == "cd /opt/param-repo"

        # Environment variable override
        with patch.dict(os.environ, {"WORKSTATION_REPO_DIR": "/var/work/rficonductorv2"}):
            ap_env = DemonstrationAutopilot(dry_run=True, auto_cleanup=False)
            assert ap_env.workstation_repo_dir == "/var/work/rficonductorv2"
            assert ap_env.workstation_navigate_cmd == "cd /var/work/rficonductorv2"

        # Property setter update
        ap_prop = DemonstrationAutopilot(dry_run=True, auto_cleanup=False)
        assert ap_prop.workstation_repo_dir == "~/rficonductorv2"
        ap_prop.workstation_repo_dir = "/srv/code/custom"
        assert ap_prop.workstation_repo_dir == "/srv/code/custom"
        assert ap_prop.workstation_navigate_cmd == "cd /srv/code/custom"

        # Explicit custom navigate command preserved on property update
        ap_fixed = DemonstrationAutopilot(
            workstation_navigate_cmd="cd /fixed/path",
            dry_run=True,
            auto_cleanup=False,
        )
        assert ap_fixed.workstation_navigate_cmd == "cd /fixed/path"
        ap_fixed.workstation_repo_dir = "/another/path"
        assert ap_fixed.workstation_navigate_cmd == "cd /fixed/path"

    def test_cli_workstation_repo_dir_flag_parsing(self):
        """Validates that --workstation-repo-dir CLI flag is accepted and aligns Stage 1 output."""
        res = subprocess.run(
            [sys.executable, str(AUTOPILOT_SCRIPT), "--workstation-repo-dir=/opt/custom-ebc", "--dry-run", "--stage=1"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0, f"Expected 0 exit, got {res.returncode}: {res.stderr}"
        assert "[Workstation Browser IDE Terminal] Aligning workspace directory:" in res.stdout
        assert "cd /opt/custom-ebc" in res.stdout

    def test_terminal_readiness_retry_recovers_from_transient_failure(self):
        """Validates that ensure_terminal_ready retries and recovers when terminal element becomes ready."""
        mock_controller = MagicMock()
        mock_controller.dry_run = False
        # First attempt fails due to shell startup latency, second attempt succeeds
        mock_controller.focus_terminal.side_effect = [
            (False, "xterm locator timed out"),
            (True, "Code-OSS terminal focused successfully."),
        ]

        engine = KeystrokeEngine(
            PACING_PRESETS["fast"],
            dry_run=False,
            browser_controller=mock_controller,
            target_tab_id=1,
        )

        # Initial call fails
        ok1 = engine.ensure_terminal_ready(force_retry=True)
        assert ok1 is False
        assert engine._terminal_failed is True

        # Second call retries, succeeds, and clears failure flag
        ok2 = engine.ensure_terminal_ready(force_retry=True)
        assert ok2 is True
        assert engine._terminal_ready is True
        assert engine._terminal_failed is False
        assert mock_controller.focus_terminal.call_count == 2

    def test_format_interactive_prompt_defensive_sanitization(self):
        """Validates defensive handling of None, invalid variable identifiers, and command injection."""
        # 1. None prompt does not raise AttributeError
        res_none = format_interactive_prompt(None)
        assert res_none == 'read -r -p " " _resp'

        # 2. Invalid variable names are sanitized to valid bash identifier _resp
        res_invalid_var = format_interactive_prompt("Prompt? [y/N]", variable="bad-identifier-123!")
        assert res_invalid_var == 'read -r -p "Prompt? [y/N] " _resp'

        # 3. Currency and variable reference escaping prevents bash expansion
        res_expansion = format_interactive_prompt("Allow cost $100 for eval? [y/N]")
        assert "\\$100" in res_expansion
        bash_eval = subprocess.run(
            ["bash", "-c", f'{res_expansion} && echo "RES: $_resp"'],
            input="y\n",
            capture_output=True,
            text=True,
            check=False,
        )
        assert bash_eval.returncode == 0
        assert "RES: y" in bash_eval.stdout

        # 4. Backticks escaping prevents command execution
        res_backticks = format_interactive_prompt("Allow `echo INJECTED` tool? [y/N]")
        assert "\\`echo INJECTED\\`" in res_backticks

    def test_handle_interactive_prompt_command_history_in_dry_run_and_mock(self):
        """Validates that dry-run and mock engines record both read command and answer in command_history."""
        # Dry-run with inject_browser=True
        engine_dry = KeystrokeEngine(PACING_PRESETS["fast"], dry_run=True)
        prompt = "Allow tool evaluate_compliance_standards execution? [y/N]"
        buf = io.StringIO()
        ans = engine_dry.handle_interactive_prompt(prompt, default_answer="y", output_stream=buf, inject_browser=True)
        assert ans == "y"
        expected_read = format_interactive_prompt(prompt)
        assert engine_dry.command_history == [expected_read, "y"]

        # Dry-run with explicit use_read_command=True without inject_browser
        engine_explicit = KeystrokeEngine(PACING_PRESETS["fast"], dry_run=True)
        buf2 = io.StringIO()
        ans2 = engine_explicit.handle_interactive_prompt(
            prompt, default_answer="y", output_stream=buf2, inject_browser=False, use_read_command=True
        )
        assert ans2 == "y"
        assert engine_explicit.command_history == [expected_read, "y"]

    def test_build_workstation_navigate_cmd_extended_coverage(self):
        """Validates path normalization, trailing slashes, HOME prefixes, and injection sanitization."""
        # Trailing slash variants
        assert build_workstation_navigate_cmd("~/rficonductorv2/") == WORKSTATION_NAVIGATE_CMD
        assert build_workstation_navigate_cmd("/home/user/rficonductorv2/") == WORKSTATION_NAVIGATE_CMD
        assert build_workstation_navigate_cmd("$HOME/rficonductorv2") == WORKSTATION_NAVIGATE_CMD
        assert build_workstation_navigate_cmd("$HOME/rficonductorv2/") == WORKSTATION_NAVIGATE_CMD

        # Custom paths with HOME prefix
        assert (
            build_workstation_navigate_cmd("$HOME/custom-repo")
            == "cd $HOME/custom-repo || cd /home/user/custom-repo"
        )

        # Paths with spaces
        assert build_workstation_navigate_cmd("/opt/my custom/repo") == 'cd "/opt/my custom/repo"'
        assert (
            build_workstation_navigate_cmd("~/my custom/repo")
            == 'cd ~/"my custom/repo" || cd "/home/user/my custom/repo"'
        )
        assert (
            build_workstation_navigate_cmd("$HOME/my custom/repo")
            == 'cd "$HOME/my custom/repo" || cd "/home/user/my custom/repo"'
        )

        # Semicolon and control character sanitization to prevent shell injection
        cmd_injected = build_workstation_navigate_cmd("/opt/repo; rm -rf /")
        assert ";" not in cmd_injected
        assert 'cd "/opt/repo rm -rf "' in cmd_injected
        assert build_workstation_navigate_cmd("/opt/repo;whoami") == "cd /opt/repowhoami"

    def test_handle_interactive_prompt_resilient_to_none_and_custom_options(self):
        """Validates that handle_interactive_prompt handles None parameters and custom streams safely."""
        engine = KeystrokeEngine(PACING_PRESETS["fast"], dry_run=True)

        # 1. prompt_question is None does not raise TypeError
        buf_none = io.StringIO()
        ans_none = engine.handle_interactive_prompt(None, output_stream=buf_none)
        assert ans_none == "y"
        assert buf_none.getvalue() == "y\n"

        # 2. default_answer is None defaults to "y" and does not raise TypeError
        buf_ans_none = io.StringIO()
        ans_default = engine.handle_interactive_prompt("Proceed? [y/N]", default_answer=None, output_stream=buf_ans_none)
        assert ans_default == "y"
        assert "Proceed? [y/N] y\n" in buf_ans_none.getvalue()

        # 3. Suppressing output stream with False
        engine_silent = KeystrokeEngine(PACING_PRESETS["fast"], dry_run=True)
        ans_silent = engine_silent.handle_interactive_prompt("Silent? [y/N]", output_stream=False)
        assert ans_silent == "y"
        assert engine_silent.command_history == ["y"]

        # 4. Explicit use_read_command=False bypasses read formatting even when injecting
        mock_ctrl = MagicMock()
        mock_ctrl.dry_run = False
        mock_ctrl.focus_terminal.return_value = (True, "Ready")
        engine_no_read = KeystrokeEngine(
            PACING_PRESETS["fast"],
            dry_run=False,
            browser_controller=mock_ctrl,
            target_tab_id=1,
        )
        buf_no_read = io.StringIO()
        ans_no_read = engine_no_read.handle_interactive_prompt(
            "Skip read? [y/N]",
            default_answer="y",
            output_stream=buf_no_read,
            inject_browser=True,
            use_read_command=False,
        )
        assert ans_no_read == "y"
        injected = [c[0][0] for c in mock_ctrl.inject_keystroke_to_terminal.call_args_list if c[0]]
        assert injected == ["y"]
        assert engine_no_read.command_history == ["y"]

    def test_format_interactive_prompt_multiline_sanitization(self):
        """Validates that multiline prompts are flattened to prevent premature shell newlines."""
        prompt_multiline = "Allow tool\nexecution\r\nstandards? [y/N]"
        formatted = format_interactive_prompt(prompt_multiline)
        assert "\n" not in formatted
        assert "\r" not in formatted
        assert formatted == 'read -r -p "Allow tool execution standards? [y/N] " _resp'

        # Bash execution verification
        bash_proc = subprocess.run(
            ["bash", "-c", f'{formatted} && echo "OK: $_resp"'],
            input="y\n",
            capture_output=True,
            text=True,
            check=False,
        )
        assert bash_proc.returncode == 0
        assert "OK: y" in bash_proc.stdout

    def test_workstation_repo_dir_property_none_and_empty_reset(self):
        """Validates that setting workstation_repo_dir to None or empty string resets to default."""
        autopilot = DemonstrationAutopilot(dry_run=True, auto_cleanup=False)
        autopilot.workstation_repo_dir = "/opt/temporary"
        assert autopilot.workstation_repo_dir == "/opt/temporary"
        assert autopilot.workstation_navigate_cmd == "cd /opt/temporary"

        # None resets to default
        autopilot.workstation_repo_dir = None
        assert autopilot.workstation_repo_dir == "~/rficonductorv2"
        assert autopilot.workstation_navigate_cmd == WORKSTATION_NAVIGATE_CMD

        # Empty string resets to default
        autopilot.workstation_repo_dir = "   "
        assert autopilot.workstation_repo_dir == "~/rficonductorv2"
        assert autopilot.workstation_navigate_cmd == WORKSTATION_NAVIGATE_CMD

    def test_build_workstation_navigate_cmd_command_injection_hardening(self):
        """Validates that shell command chaining, backticks, subshells, and single quotes are sanitized."""
        # Chaining and pipe operators stripped
        assert build_workstation_navigate_cmd("/opt/repo&&whoami") == "cd /opt/repowhoami"
        assert build_workstation_navigate_cmd("/opt/repo|whoami") == "cd /opt/repowhoami"
        assert build_workstation_navigate_cmd("/opt/repo||id") == "cd /opt/repoid"
        assert build_workstation_navigate_cmd("/opt/repo&id") == "cd /opt/repoid"

        # Subshell and backticks stripped
        assert build_workstation_navigate_cmd("/opt/repo$(whoami)") == "cd /opt/repo"
        assert build_workstation_navigate_cmd("/opt/repo`whoami`") == "cd /opt/repowhoami"

        # ${HOME} syntax normalized to default navigation command
        assert build_workstation_navigate_cmd("${HOME}/rficonductorv2") == WORKSTATION_NAVIGATE_CMD
        assert build_workstation_navigate_cmd("${HOME}/rficonductorv2/") == WORKSTATION_NAVIGATE_CMD
        assert (
            build_workstation_navigate_cmd("${HOME}/custom-repo")
            == "cd ${HOME}/custom-repo || cd /home/user/custom-repo"
        )
        assert (
            build_workstation_navigate_cmd("${HOME}/my custom repo")
            == 'cd "${HOME}/my custom repo" || cd "/home/user/my custom repo"'
        )

        # Single and double quoted paths normalized cleanly
        assert build_workstation_navigate_cmd("'/opt/my repo'") == 'cd "/opt/my repo"'
        assert build_workstation_navigate_cmd('"/opt/my repo"') == 'cd "/opt/my repo"'

    def test_keystroke_engine_duck_typed_controller_and_boolean_resilience(self):
        """Validates that KeystrokeEngine handles duck-typed controllers, boolean returns, and exceptions."""
        class DuckReadyBool:
            def ensure_terminal_ready(self, tab_id=1, timeout_ms=3000):
                return True

        class DuckFocusBool:
            def focus_terminal(self, tab_id=1, timeout_ms=3000):
                return True

        class DuckRaisingController:
            def ensure_terminal_ready(self, tab_id=1, timeout_ms=3000):
                raise RuntimeError("CDP connection disconnected unexpectedly")

        # 1. Duck-typed controller with boolean return from ensure_terminal_ready
        engine_ready = KeystrokeEngine(PACING_PRESETS["fast"], dry_run=False, browser_controller=DuckReadyBool())
        assert engine_ready.ensure_terminal_focus() is True
        assert engine_ready._terminal_ready is True

        # 2. Duck-typed controller with boolean return from focus_terminal
        engine_focus = KeystrokeEngine(PACING_PRESETS["fast"], dry_run=False, browser_controller=DuckFocusBool())
        assert engine_focus.ensure_terminal_focus() is True
        assert engine_focus._terminal_ready is True

        # 3. Exception in browser controller handled gracefully without crash
        engine_fail = KeystrokeEngine(PACING_PRESETS["fast"], dry_run=False, browser_controller=DuckRaisingController())
        assert engine_fail.ensure_terminal_focus() is False
        assert engine_fail._terminal_failed is True

    def test_handle_interactive_prompt_newlines_and_whitespace_in_answer(self):
        """Validates that default_answer whitespace and newlines are sanitized to prevent double enters."""
        engine = KeystrokeEngine(PACING_PRESETS["fast"], dry_run=True)
        buf = io.StringIO()
        ans = engine.handle_interactive_prompt(
            "Confirm deployment? [y/N]",
            default_answer="y\r\n",
            output_stream=buf,
        )
        assert ans == "y"
        assert buf.getvalue() == "Confirm deployment? [y/N] y\n"
        assert engine.last_prompt_response == "y"

    def test_terminal_output_hygiene_suppresses_presenter_guidance(self):
        """Validates that seed_compliance suppresses presenter cheat-sheets from terminal output."""
        buf = io.StringIO()
        try:
            with patch("sys.stdout", buf):
                seed_compliance(industry="telecom", show_presenter_guide=False)
            output = buf.getvalue()
            assert "Presenter next steps for live demonstration:" not in output
            assert "1. View visual diff in IDE:" not in output
            assert "git add -A && git commit" not in output

            # Validate optional presenter guide when explicitly requested
            guide_buf = io.StringIO()
            with patch("sys.stdout", guide_buf):
                seed_compliance(industry="telecom", show_presenter_guide=True)
            guide_out = guide_buf.getvalue()
            assert "Presenter next steps for live demonstration:" in guide_out
            assert "1. View visual diff in IDE:" in guide_out
        finally:
            revert_compliance()

    def test_authentic_antigravity_session_indicators_and_lifecycle(self):
        """Validates authentic Antigravity CLI headers, context indexing, and execution metrics."""
        buf = io.StringIO()
        try:
            with patch("sys.stdout", buf):
                seed_compliance(industry="telecom")
            output = buf.getvalue()
            assert "⚡ Antigravity CLI v2.4" in output
            assert "Antigravity Agent: Compliance Inception" in output
            assert "● [Context] Indexing workspace corpus in data/golden_eval_dataset.json..." in output
            assert "● [Analysis] Detected standard: 3GPP Telecom Sovereign AI" in output
            assert "▶ [Tool Request] evaluate_compliance_standards" in output
            assert "standard_id:       3GPP-TS-28.533-SOVEREIGN-AI" in output
            assert "enforcement_level: MANDATORY" in output
            assert "● [Execution] Injected SCENARIO-013 into golden evaluation dataset." in output
            assert "● [Execution] Generated test suite tests/test_compliance_3gpp.py." in output
            assert "⚡ Antigravity inception complete: 2 files updated in 42ms." in output
        finally:
            revert_compliance()

    def test_tool_evaluation_confirmation_in_antigravity_context(self):
        """Validates structured tool evaluation confirmation within Antigravity session."""
        buf = io.StringIO()
        try:
            with patch("sys.stdout", buf):
                seed_compliance(industry="general")
            output = buf.getvalue()
            assert "Allow tool evaluate_compliance_standards execution? [y/N] y" in output
            assert "✔ Tool evaluate_compliance_standards approved." in output
        finally:
            revert_compliance()

    def test_orchestration_logs_isolated_from_browser_terminal(self):
        """Validates that internal orchestration headers never reach browser terminal keystrokes."""
        mock_controller = MagicMock()
        mock_controller.dry_run = False
        mock_controller.focus_terminal.return_value = (True, "Terminal ready")

        autopilot = DemonstrationAutopilot(pace="fast", dry_run=False, auto_cleanup=False)
        autopilot.browser_controller = mock_controller
        autopilot.keystroke_engine.browser_controller = mock_controller

        with patch("subprocess.run") as mock_sub:
            mock_sub.return_value = MagicMock(returncode=0, stdout="ok", stderr="")
            autopilot.stage_1_developer_inception()

        injected_calls = [
            c[0][0] for c in mock_controller.inject_keystroke_to_terminal.call_args_list if c[0]
        ]
        # Verify no orchestration headers leak into injected commands
        for cmd in injected_calls:
            assert "[Stage 1/5]" not in cmd
            assert "Presenter" not in cmd
            assert "Aligning workspace directory" not in cmd
            assert "Starting local test validation" not in cmd
            assert "Executing Option B Inception Accelerator" not in cmd

    def test_antigravity_builtin_diff_view_structure(self):
        """Validates Unicode curved borders, metadata, and token highlights in diff viewer."""
        sample_diff = (
            "--- a/data/golden_eval_dataset.json\n"
            "+++ b/data/golden_eval_dataset.json\n"
            "@@ -477,6 +477,45 @@\n"
            "+    {\n"
            '+      "scenario_id": "SCENARIO-013",\n'
            '+      "name": "3GPP Telecom Sovereign AI and ISO 42001 Compliance",\n'
            '+      "category": "COMPLIANCE",\n'
            '+      "prompt": "Verify RFI Conductor sovereign compliance with 3GPP Release 19...",\n'
            "+    }\n"
        )
        rendered = format_antigravity_diff(
            sample_diff,
            filename="data/golden_eval_dataset.json",
            standard="3GPP Release 19 & ISO 42001",
        )

        assert "╭" in rendered and "╮" in rendered
        assert "╰" in rendered and "╯" in rendered
        assert "│" in rendered and "─" in rendered
        assert "✦ Antigravity Built-in Diff View · data/golden_eval_dataset.json" in rendered
        assert "Status: STAGED" in rendered
        assert "3GPP Release 19 & ISO 42001" in rendered
        assert "SCENARIO-013" in rendered
        assert "✦ Compliance Verification Tokens Identified:" in rendered
        assert "MANDATORY Enforcement · Sovereign Perimeter Boundary Verified" in rendered
        assert "[Enter] Accept Changes" in rendered

    def test_stage_1_dispatches_no_pager_diff_command(self):
        """Validates that Stage 1 keystroke injection avoids terminal pager hangs."""
        mock_controller = MagicMock()
        mock_controller.dry_run = False
        mock_controller.focus_terminal.return_value = (True, "Terminal ready")

        autopilot = DemonstrationAutopilot(pace="fast", dry_run=False, auto_cleanup=False)
        autopilot.browser_controller = mock_controller
        autopilot.keystroke_engine.browser_controller = mock_controller

        with patch("subprocess.run") as mock_sub:
            mock_sub.return_value = MagicMock(returncode=0, stdout="ok", stderr="")
            autopilot.stage_1_developer_inception()

        injected_calls = [
            c[0][0] for c in mock_controller.inject_keystroke_to_terminal.call_args_list if c[0]
        ]
        diff_cmds = [cmd for cmd in injected_calls if "diff" in cmd]
        assert len(diff_cmds) >= 1
        assert "--no-pager" in diff_cmds[0]

    def test_cloud_build_regional_log_url_enforcement(self):
        """Asserts regional matrix parameter is enforced for Cloud Build log URLs."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)
        mock_proc = MagicMock()
        mock_proc.returncode = 0
        mock_proc.stdout = (
            '{"id": "test-uuid-456", "createTime": "2026-09-10T20:00:00Z", '
            '"logUrl": "https://console.cloud.google.com/cloud-build/builds/test-uuid-456?project=riccardo-blog-test-v1", '
            '"status": "QUEUED"}'
        )
        with patch("subprocess.run", return_value=mock_proc):
            info = auto.trigger_or_fetch_live_build()
            assert "builds;region=us-central1/test-uuid-456" in info["logUrl"]
            assert ";region=us-central1/" in info["logUrl"]

    def test_cloud_deploy_dual_release_and_rollout_urls(self):
        """Validates exposure of releaseUrl and rolloutUrl in dry run and live rollout discovery."""
        auto_dry = DemonstrationAutopilot(dry_run=True, auto_cleanup=False)
        info_dry = auto_dry.trigger_or_fetch_live_rollout()
        assert "releaseUrl" in info_dry
        assert "rolloutUrl" in info_dry
        assert "releases/release-v3" in info_dry["releaseUrl"]
        assert "rollouts/release-v3-to-prod-0001" in info_dry["rolloutUrl"]
        assert info_dry["consoleUrl"] == info_dry["releaseUrl"]

        auto_live = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)
        with patch("subprocess.run") as mock_sub:
            mock_sub.return_value = MagicMock(returncode=1, stdout="", stderr="not found")
            info_live = auto_live.trigger_or_fetch_live_rollout(release_id="rel-custom-99")
            assert "releaseUrl" in info_live
            assert "rolloutUrl" in info_live
            assert "releases/rel-custom-99" in info_live["releaseUrl"]
            assert "rollouts/rel-custom-99-to-prod-0001" in info_live["rolloutUrl"]

    def test_dwell_diff_cli_and_pacing_configuration(self):
        """Validates --dwell-diff flag parsing and isolated pacing configuration."""
        auto_custom = DemonstrationAutopilot(pace="rehearsal", dwell_diff=6.5, dry_run=True, auto_cleanup=False)
        assert auto_custom.pacing.dwell_diff_s == 6.5
        # Verify preset was not mutated
        assert PACING_PRESETS["rehearsal"].dwell_diff_s == 2.0

        # Test CLI argument parsing
        res = subprocess.run(
            [sys.executable, str(AUTOPILOT_SCRIPT), "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        assert "--dwell-diff" in res.stdout

    def test_pacing_config_dwell_commit_s(self):
        """Verifies dwell_commit_s pacing defaults across presets and CLI configuration."""
        assert PACING_PRESETS["recording"].dwell_commit_s == 2.0
        assert PACING_PRESETS["rehearsal"].dwell_commit_s == 1.0
        assert PACING_PRESETS["fast"].dwell_commit_s == 0.1

        auto_rec = DemonstrationAutopilot(pace="recording", dry_run=True, auto_cleanup=False)
        assert auto_rec.pacing.dwell_commit_s == 2.0

        auto_reh = DemonstrationAutopilot(pace="rehearsal", dry_run=True, auto_cleanup=False)
        assert auto_reh.pacing.dwell_commit_s == 1.0

        auto_fast = DemonstrationAutopilot(pace="fast", dry_run=True, auto_cleanup=False)
        assert auto_fast.pacing.dwell_commit_s == 0.1

        # Test custom override
        auto_custom = DemonstrationAutopilot(pace="fast", dwell_commit=4.5, dry_run=True, auto_cleanup=False)
        assert auto_custom.pacing.dwell_commit_s == 4.5
        # Verify preset was not mutated
        assert PACING_PRESETS["fast"].dwell_commit_s == 0.1

        # Test negative clamping
        auto_neg = DemonstrationAutopilot(dwell_commit=-1.0, dry_run=True, auto_cleanup=False)
        assert auto_neg.pacing.dwell_commit_s == 0.0

        # Test CLI argument parsing
        res = subprocess.run(
            [sys.executable, str(AUTOPILOT_SCRIPT), "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        assert "--dwell-commit" in res.stdout

    def test_stage_1_developer_inception_enforces_clean_baseline_and_commit_dwell(self):
        """Validates that Stage 1 purges pre-seeded scenarios and enforces commit dwell synchronization."""
        # 1. Test clean baseline enforcement when dataset is contaminated with SCENARIO-013
        auto = DemonstrationAutopilot(dry_run=True, auto_cleanup=False)
        mock_controller = MagicMock()
        mock_controller.dry_run = True
        auto.browser_controller = mock_controller
        auto.keystroke_engine.browser_controller = mock_controller

        fake_contaminated_ds = json.dumps({
            "version": "2.0.0",
            "scenarios": [{"scenario_id": "SCENARIO-013", "standard": "ISO-42001"}]
        })
        orig_open = open

        def custom_open(path, *args, **kwargs):
            if "golden_eval_dataset.json" in str(path):
                return io.StringIO(fake_contaminated_ds)
            return orig_open(path, *args, **kwargs)

        with patch("builtins.open", side_effect=custom_open), \
             patch.object(auto, "revert_state") as mock_revert, \
             patch("sys.stdout", new_callable=io.StringIO):
            auto.stage_1_developer_inception()
            mock_revert.assert_called_once_with(quiet=True, cancel_rollouts=False)

        # 2. Test dwell sync between git add -A and git commit in live execution
        live_auto = DemonstrationAutopilot(pace="rehearsal", dry_run=False, auto_cleanup=False)
        live_controller = MagicMock()
        live_controller.dry_run = False
        live_controller.focus_terminal.return_value = (True, "Terminal ready")
        live_auto.browser_controller = live_controller
        live_auto.keystroke_engine.browser_controller = live_controller

        sleep_calls = []
        typed_calls = []

        def fake_sleep(dur):
            sleep_calls.append(dur)

        orig_type = live_auto.keystroke_engine.type_text

        def fake_type(text, *args, **kwargs):
            typed_calls.append(text)
            orig_type(text, *args, **kwargs)

        live_auto.keystroke_engine.type_text = fake_type

        with patch("time.sleep", side_effect=fake_sleep), \
             patch("os.sync", create=True) as mock_os_sync, \
             patch("subprocess.run") as mock_sub, \
             patch("sys.stdout", new_callable=io.StringIO):
            mock_sub.return_value = MagicMock(returncode=0, stdout="[main a1b2c3d] feat: test", stderr="")
            live_auto.stage_1_developer_inception()

            # Verify dwell_commit_s (1.0 for rehearsal) was applied
            assert live_auto.pacing.dwell_commit_s == 1.0
            assert 1.0 in sleep_calls

            # Verify execution order: git add -A precedes dwell, which precedes git commit
            add_idx = -1
            commit_idx = -1
            for idx, cmd in enumerate(typed_calls):
                if "git add -A" in cmd:
                    add_idx = idx
                elif "git commit" in cmd:
                    commit_idx = idx

            assert add_idx != -1, "git add -A must be typed in browser terminal"
            assert commit_idx != -1, "git commit must be typed in browser terminal"
            assert add_idx < commit_idx, "git add -A must precede git commit"
            assert live_auto.created_git_commit is True
            assert mock_os_sync.called

    def test_trigger_or_fetch_live_build_timeout_raises_runtime_error_without_fallback(self):
        """Validates that live build timeouts and failures raise RuntimeError immediately with zero fallback."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)

        # 1. Test timeout expiration raises RuntimeError and never calls 'gcloud builds list'
        def fake_timeout(cmd, **kwargs):
            if "submit" in cmd:
                raise subprocess.TimeoutExpired(cmd=cmd, timeout=180.0)
            return MagicMock(returncode=0, stdout="a1b2c3d", stderr="")

        with patch("subprocess.run", side_effect=fake_timeout) as mock_sub:
            with pytest.raises(RuntimeError) as exc_info:
                auto.trigger_or_fetch_live_build()
            assert "timed out after 180" in str(exc_info.value)
            for call_args in mock_sub.call_args_list:
                cmd = call_args[0][0]
                assert "list" not in cmd, f"Forbidden fallback to builds list detected: {cmd}"

        # 2. Test non-zero exit code raises RuntimeError and never falls back
        def fake_error(cmd, **kwargs):
            if "submit" in cmd:
                return MagicMock(returncode=1, stdout="", stderr="ERROR: (gcloud.builds.submit) Source upload failed")
            return MagicMock(returncode=0, stdout="a1b2c3d", stderr="")

        with patch("subprocess.run", side_effect=fake_error) as mock_sub:
            with pytest.raises(RuntimeError) as exc_info:
                auto.trigger_or_fetch_live_build()
            assert "Source upload failed" in str(exc_info.value)
            for call_args in mock_sub.call_args_list:
                cmd = call_args[0][0]
                assert "list" not in cmd

        # 3. Test unextractable build ID raises RuntimeError and prevents returning stale 2026-09-08 builds
        def fake_empty(cmd, **kwargs):
            if "submit" in cmd:
                return MagicMock(returncode=0, stdout="{}", stderr="")
            return MagicMock(returncode=0, stdout="a1b2c3d", stderr="")

        with patch("subprocess.run", side_effect=fake_empty) as mock_sub:
            with pytest.raises(RuntimeError) as exc_info:
                auto.trigger_or_fetch_live_build()
            assert "unable to extract build ID" in str(exc_info.value)
            for call_args in mock_sub.call_args_list:
                cmd = call_args[0][0]
                assert "list" not in cmd

    def test_trigger_or_fetch_live_build_parses_stderr_for_active_build_id(self):
        """Validates active build ID and regional logUrl extraction from stderr when stdout is unformatted."""
        auto = DemonstrationAutopilot(
            project_id="riccardo-blog-test-v1",
            region="us-central1",
            dry_run=False,
            auto_cleanup=False,
        )

        expected_uuid = "9e8d7c6b-5a43-210f-edcb-a9876543210f"

        def fake_run(cmd, **kwargs):
            if "submit" in cmd:
                return MagicMock(
                    returncode=0,
                    stdout="Logs are available in Cloud Logging.\n",
                    stderr=(
                        f"Created [https://cloudbuild.googleapis.com/v1/projects/riccardo-blog-test-v1/locations/us-central1/builds/{expected_uuid}].\n"
                        f"Logs are available at [https://console.cloud.google.com/cloud-build/builds;region=us-central1/{expected_uuid}?project=riccardo-blog-test-v1].\n"
                        f"ID: {expected_uuid}\n"
                    ),
                )
            return MagicMock(returncode=0, stdout="a1b2c3d", stderr="")

        with patch("subprocess.run", side_effect=fake_run):
            info = auto.trigger_or_fetch_live_build()
            assert info["id"] == expected_uuid
            assert info["status"] == "QUEUED"
            assert info["duration"] == "PENDING"
            assert info["logUrl"] == (
                f"https://console.cloud.google.com/cloud-build/builds;region=us-central1/{expected_uuid}?project=riccardo-blog-test-v1"
            )

    def test_untrusted_image_uri_configured(self):
        """Verifies self.untrusted_image matches regional Artifact Registry convention."""
        auto_default = DemonstrationAutopilot(dry_run=True, auto_cleanup=False)
        assert auto_default.untrusted_image == (
            "us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/untrusted-demo:latest"
        )

        auto_custom = DemonstrationAutopilot(
            project_id="enterprise-prod-01",
            region="europe-west1",
            dry_run=True,
            auto_cleanup=False,
        )
        assert auto_custom.untrusted_image == (
            "europe-west1-docker.pkg.dev/enterprise-prod-01/conductor-repo/untrusted-demo:latest"
        )

    def test_stage_1_mirrors_binary_authorization_denial(self):
        """Validates that Stage 1 injects pre-deployment admission validation and breakglass checks."""
        mock_controller = MagicMock()
        mock_controller.dry_run = False
        mock_controller.focus_terminal.return_value = (True, "Terminal ready")

        auto = DemonstrationAutopilot(pace="fast", dry_run=False, auto_cleanup=False)
        auto.browser_controller = mock_controller
        auto.keystroke_engine.browser_controller = mock_controller

        buf = io.StringIO()
        with patch("subprocess.run") as mock_sub, patch("sys.stdout", buf):
            mock_sub.return_value = MagicMock(returncode=0, stdout="ALL 5 ALERTING & NOTIFICATION CHECKS PASSED", stderr="")
            auto.stage_1_developer_inception()

        injected_calls = [
            c[0][0] for c in mock_controller.inject_keystroke_to_terminal.call_args_list if c[0]
        ]

        denial_cmds = [cmd for cmd in injected_calls if "gcloud run deploy" in cmd]
        assert len(denial_cmds) >= 1, "Missing gcloud run deploy denial command in Stage 1"
        assert auto.untrusted_image in denial_cmds[0]
        assert "--binary-authorization=default" in denial_cmds[0]
        assert "--dry-run" in denial_cmds[0]

        alert_cmds = [cmd for cmd in injected_calls if "verify_breakglass_alerting.py" in cmd]
        assert len(alert_cmds) >= 1, "Missing breakglass alerting script in Stage 1"

        output = buf.getvalue()
        assert "HTTP 412 Precondition Failed" in output
        assert auto.untrusted_image in output
        assert "ALL 5 ALERTING & NOTIFICATION CHECKS PASSED" in output

    def test_stage_3_targets_untrusted_artifact_registry_image(self):
        """Validates that Stage 3 targets self.untrusted_image and enforces Binary Authorization denial."""
        mock_controller = MagicMock()
        mock_controller.dry_run = False

        auto = DemonstrationAutopilot(pace="fast", dry_run=False, auto_cleanup=False)
        auto.browser_controller = mock_controller
        auto.keystroke_engine.browser_controller = mock_controller

        typed_texts = []
        auto.keystroke_engine.type_text = lambda text, inject_browser=False: typed_texts.append(text)

        buf = io.StringIO()
        with patch("subprocess.run") as mock_sub, patch("sys.stdout", buf):
            mock_sub.return_value = MagicMock(returncode=0, stdout="ALL 5 ALERTING & NOTIFICATION CHECKS PASSED", stderr="")
            auto.stage_3_admission_denial()

        denial_cmds = [t for t in typed_texts if "gcloud run deploy" in t]
        assert len(denial_cmds) >= 1, "Missing gcloud run deploy denial command in Stage 3"
        assert auto.untrusted_image in denial_cmds[0]
        assert "--binary-authorization=default" in denial_cmds[0]
        assert "--dry-run" in denial_cmds[0]
        assert "docker.io/library/nginx:latest" not in denial_cmds[0]

        alert_cmds = [t for t in typed_texts if "verify_breakglass_alerting.py --live" in t]
        assert len(alert_cmds) >= 1, "Missing live breakglass alerting command in Stage 3"

        output = buf.getvalue()
        assert "HTTP 412 Precondition Failed" in output
        assert auto.untrusted_image in output
        assert "docker.io/library/nginx:latest" not in output
        assert "ALL 5 ALERTING & NOTIFICATION CHECKS PASSED" in output

    def test_stage_3_browser_terminal_execution_and_tab_5_transition(self):
        """Validates that Stage 3 targets Tab 1 with inject_browser=True, then transitions to Tab 5 for policy showcase."""
        mock_controller = MagicMock()
        mock_controller.dry_run = False
        mock_controller.focus_terminal.return_value = (True, "Terminal ready")

        auto = DemonstrationAutopilot(pace="fast", dry_run=False, auto_cleanup=False)
        auto.browser_controller = mock_controller
        auto.keystroke_engine.browser_controller = mock_controller

        typed_calls = []
        original_type_text = auto.keystroke_engine.type_text

        def recording_type_text(text: str, inject_browser: bool = False, **kwargs):
            typed_calls.append((text, inject_browser))
            original_type_text(text, inject_browser=inject_browser, **kwargs)

        auto.keystroke_engine.type_text = recording_type_text

        buf = io.StringIO()
        with patch("subprocess.run") as mock_sub, patch("sys.stdout", buf):
            mock_sub.return_value = MagicMock(returncode=0, stdout="ALL 5 ALERTING & NOTIFICATION CHECKS PASSED", stderr="")
            auto.stage_3_admission_denial()

        # 1. Verify denial command was typed with inject_browser=True
        denial_calls = [(t, inj) for (t, inj) in typed_calls if "gcloud run deploy" in t]
        assert len(denial_calls) >= 1, "Missing gcloud run deploy denial command in Stage 3"
        assert denial_calls[0][1] is True, "Stage 3 denial command must be called with inject_browser=True"
        assert auto.untrusted_image in denial_calls[0][0]
        assert "--binary-authorization=default" in denial_calls[0][0]
        assert "--dry-run" in denial_calls[0][0]

        # Verify terminal injection targeted Tab 1
        injected_tab_ids = [
            call.kwargs.get("tab_id")
            for call in mock_controller.inject_keystroke_to_terminal.call_args_list
            if "tab_id" in call.kwargs
        ]
        assert 1 in injected_tab_ids, "Keystrokes must be injected into Tab 1 (Cloud Workstations IDE terminal)"
        assert auto.keystroke_engine.target_tab_id == 1, "KeystrokeEngine target_tab_id must be 1"
        assert mock_controller.focus_terminal.call_count >= 1, "Terminal focus must be established on Tab 1"

        # 2. Verify tab transitions: Tab 1 first, then Tab 5
        switched_tabs = [call[0][0].tab_id for call in mock_controller.switch_tab.call_args_list]
        assert 1 in switched_tabs, "Stage 3 must focus Tab 1"
        assert 5 in switched_tabs, "Stage 3 must transition to Tab 5"
        idx_tab1 = switched_tabs.index(1)
        idx_tab5 = switched_tabs.index(5)
        assert idx_tab1 < idx_tab5, f"Tab 1 must be focused before switching to Tab 5 (indices: {idx_tab1}, {idx_tab5})"

        # 3. Verify policy inspection stdout details
        output = buf.getvalue()
        assert "HTTP 412 Precondition Failed" in output
        assert "conductor-built-by-cloud-build" in output
        assert "REQUIRE_ATTESTATION" in output
        assert "ENFORCED_BLOCK_AND_AUDIT_LOG" in output
        assert "built-by-cloud-build" in output

        # 4. Verify console element interaction on Tab 5
        interact_tab_ids = [
            call[0][0] for call in mock_controller.interact_with_console_element.call_args_list
        ]
        assert 5 in interact_tab_ids, "Must interact with console elements on Tab 5"

        # 5. Verify breakglass alerting verification executed
        alert_calls = [t for (t, _) in typed_calls if "verify_breakglass_alerting.py --live" in t]
        assert len(alert_calls) >= 1, "Missing live breakglass alerting command in Stage 3"
        assert "ALL 5 ALERTING & NOTIFICATION CHECKS PASSED" in output

    def test_stage_3_reestablishes_terminal_readiness_after_prior_stages(self):
        """Validates that Stage 3 forces terminal focus on Tab 1 even when previously marked ready in Stage 1."""
        mock_controller = MagicMock()
        mock_controller.dry_run = False
        mock_controller.focus_terminal.return_value = (True, "Terminal ready")

        auto = DemonstrationAutopilot(pace="fast", dry_run=False, auto_cleanup=False)
        auto.browser_controller = mock_controller
        auto.keystroke_engine.browser_controller = mock_controller

        # Simulate Stage 1 having already executed and set _terminal_ready = True
        auto.keystroke_engine._terminal_ready = True

        buf = io.StringIO()
        with patch("subprocess.run") as mock_sub, patch("sys.stdout", buf):
            mock_sub.return_value = MagicMock(returncode=0, stdout="ALL 5 ALERTING & NOTIFICATION CHECKS PASSED", stderr="")
            auto.stage_3_admission_denial()

        # Terminal focus must still be called because Stage 3 explicitly calls ensure_terminal_ready()
        assert mock_controller.focus_terminal.call_count >= 1, (
            "Stage 3 must re-establish terminal focus on Tab 1 after returning from Stage 2 tabs"
        )
        assert auto.keystroke_engine.target_tab_id == 1

    def test_stage_3_cli_modes_operate_seamlessly(self):
        """Validates that Stage 3 executes seamlessly across --dry-run, --pace, and --teleprompter modes."""
        for pace in ("fast", "rehearsal", "recording"):
            cmd = [
                sys.executable,
                str(AUTOPILOT_SCRIPT),
                "--dry-run",
                f"--pace={pace}",
                "--teleprompter",
                "--stage=3",
            ]
            res = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True, check=False)
            assert res.returncode == 0, f"Stage 3 failed with pace={pace}:\n{res.stderr}\n{res.stdout}"
            assert "[Stage 3/5] Admission Enforcement & Live Denial" in res.stdout
            assert "[Tab Transition] Switched focus to Tab 1: Cloud Workstations Browser IDE" in res.stdout
            assert "[Tab Transition] Switched focus to Tab 5: Binary Authorization Platform Policy" in res.stdout
            assert "HTTP 412 Precondition Failed" in res.stdout
            assert "conductor-built-by-cloud-build" in res.stdout
            assert "REQUIRE_ATTESTATION" in res.stdout
            assert "ENFORCED_BLOCK_AND_AUDIT_LOG" in res.stdout
            assert "verify_breakglass_alerting.py --live" in res.stdout
            assert "RESULT: ALL 5 ALERTING & NOTIFICATION CHECKS PASSED" in res.stdout
            assert "Key takeaway: Unverified container images cannot execute in production." in res.stdout
            assert "✦ TELEPROMPTER · Stage 3: Admission Enforcement & Live Denial" in res.stdout

    def test_dry_run_offline_compatibility_across_stages(self):
        """Validates that offline --dry-run mode executes all stages cleanly without network calls."""
        auto = DemonstrationAutopilot(dry_run=True, pace="fast", auto_cleanup=False)

        with patch("socket.socket.connect", side_effect=AssertionError("Network attempted in dry-run")), \
             patch("sys.stdout", new_callable=io.StringIO) as buf:
            auto.stage_1_developer_inception()
            auto.stage_2_supply_chain_attestation()
            auto.stage_3_admission_denial()
            auto.stage_4_canary_rollout()
            auto.stage_5_runtime_governance()

            out = buf.getvalue()
            assert "[Stage 1/5]" in out
            assert "[Stage 2/5]" in out
            assert "[Stage 3/5]" in out
            assert "[Stage 4/5]" in out
            assert "[Stage 5/5]" in out
            assert "HTTP 412 Precondition Failed" in out
            assert auto.untrusted_image in out

        # Test CLI execution in dry-run mode
        res = subprocess.run(
            [sys.executable, str(AUTOPILOT_SCRIPT), "--dry-run"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0, f"Autopilot --dry-run failed:\n{res.stderr}\n{res.stdout}"
        assert "[Stage 1/5]" in res.stdout
        assert "[Stage 5/5]" in res.stdout
        assert "Autonomous Presentation Autopilot Completed Successfully" in res.stdout

    def test_antigravity_cli_flags_and_default_properties(self):
        """Validates default Antigravity inception configuration and CLI flag parsing."""
        auto = DemonstrationAutopilot(dry_run=True, auto_cleanup=False)
        assert auto.use_deterministic_seed is False
        assert auto.inception_mode == "antigravity"
        assert auto.agy_timeout_s == 60.0

        auto_seed = DemonstrationAutopilot(
            dry_run=True,
            auto_cleanup=False,
            use_deterministic_seed=True,
            inception_mode="seed",
            agy_timeout_s=45.0,
        )
        assert auto_seed.use_deterministic_seed is True
        assert auto_seed.inception_mode == "seed"
        assert auto_seed.agy_timeout_s == 45.0

    def test_cli_argument_parsing_for_antigravity_options(self):
        """Validates that CLI options for seed and Antigravity timeout parse correctly."""
        res_seed = subprocess.run(
            [sys.executable, str(AUTOPILOT_SCRIPT), "--dry-run", "--use-deterministic-seed"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_seed.returncode == 0
        assert "Option B Inception Accelerator (--use-deterministic-seed)" in res_seed.stdout

        res_mode_seed = subprocess.run(
            [sys.executable, str(AUTOPILOT_SCRIPT), "--dry-run", "--inception-mode=seed"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_mode_seed.returncode == 0
        assert "Option B Inception Accelerator (--use-deterministic-seed)" in res_mode_seed.stdout

        res_mode_agy = subprocess.run(
            [sys.executable, str(AUTOPILOT_SCRIPT), "--dry-run", "--inception-mode=antigravity"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_mode_agy.returncode == 0
        assert "Executing Antigravity CLI Inception (Default Mode):" in res_mode_agy.stdout

    def test_stage_1_default_live_antigravity_keystroke_injection(self):
        """Validates Stage 1 injects actual Antigravity CLI command with --dangerously-skip-permissions."""
        mock_controller = MagicMock()
        mock_controller.dry_run = False
        mock_controller.poll_terminal_for_completion.return_value = (True, "Completed")
        mock_controller.focus_terminal.return_value = (True, "Ready")

        auto = DemonstrationAutopilot(pace="fast", dry_run=False, auto_cleanup=False)
        auto.browser_controller = mock_controller
        auto.keystroke_engine.browser_controller = mock_controller

        with patch("subprocess.run") as mock_sub:
            mock_sub.return_value = MagicMock(returncode=0, stdout="ok", stderr="")
            auto.stage_1_developer_inception()

        injected_calls = [
            c[0][0] for c in mock_controller.inject_keystroke_to_terminal.call_args_list if c[0]
        ]
        agy_calls = [
            cmd for cmd in injected_calls
            if "agy -i" in cmd or "agy --prompt-interactive" in cmd or "agy -p" in cmd
        ]
        assert len(agy_calls) == 1
        assert "--dangerously-skip-permissions" in agy_calls[0]
        assert "ISO 42001" in agy_calls[0] or "3GPP" in agy_calls[0]

        exit_calls = [cmd for cmd in injected_calls if cmd.strip() == "/exit"]
        assert len(exit_calls) == 1, "Expected /exit injection to exit Antigravity interactive session"

        mock_controller.poll_terminal_for_completion.assert_called_once_with(
            tab_id=1,
            timeout_s=60.0,
        )

    def test_stage_1_opt_in_deterministic_seed_keystroke_injection(self):
        """Validates Stage 1 injects seed script command when --use-deterministic-seed is enabled."""
        mock_controller = MagicMock()
        mock_controller.dry_run = False
        mock_controller.focus_terminal.return_value = (True, "Ready")

        auto = DemonstrationAutopilot(
            pace="fast",
            dry_run=False,
            auto_cleanup=False,
            use_deterministic_seed=True,
        )
        auto.browser_controller = mock_controller
        auto.keystroke_engine.browser_controller = mock_controller

        with patch("subprocess.run") as mock_sub:
            mock_sub.return_value = MagicMock(returncode=0, stdout="ok", stderr="")
            auto.stage_1_developer_inception()

        injected_calls = [
            c[0][0] for c in mock_controller.inject_keystroke_to_terminal.call_args_list if c[0]
        ]
        seed_calls = [cmd for cmd in injected_calls if "seed_3gpp_compliance.py" in cmd]
        assert len(seed_calls) == 1
        assert not any("agy" in cmd for cmd in injected_calls)

    def test_stage_1_antigravity_timeout_guard_and_fallback(self):
        """Validates 60-second timeout guard triggers interrupt and falls back to seed accelerator."""
        mock_controller = MagicMock()
        mock_controller.dry_run = False
        mock_controller.poll_terminal_for_completion.return_value = (False, "Timeout expired")
        mock_controller.focus_terminal.return_value = (True, "Ready")

        auto = DemonstrationAutopilot(
            pace="fast",
            dry_run=False,
            auto_cleanup=False,
            agy_timeout_s=60.0,
        )
        auto.browser_controller = mock_controller
        auto.keystroke_engine.browser_controller = mock_controller

        with patch("subprocess.run") as mock_sub, \
             patch("sys.stdout", new_callable=io.StringIO) as buf:
            mock_sub.return_value = MagicMock(returncode=0, stdout="ok", stderr="")
            auto.stage_1_developer_inception()

            output = buf.getvalue()
            assert "[Antigravity Timeout Diagnostic]" in output
            assert "timed out after 60.0s" in output
            assert "--use-deterministic-seed" in output
            assert "falling back to Option B seed accelerator" in output

        mock_controller.send_interrupt.assert_called_once_with(tab_id=1)

        injected_calls = [
            c[0][0] for c in mock_controller.inject_keystroke_to_terminal.call_args_list if c[0]
        ]
        assert any("seed_3gpp_compliance.py" in cmd for cmd in injected_calls)

    def test_browser_controller_interrupt_and_dom_polling_methods(self):
        """Validates BrowserController interrupt injection and terminal DOM polling."""
        mock_page = MagicMock()
        controller = BrowserController(dry_run=False)
        controller.pages[1] = mock_page

        success = controller.send_interrupt(tab_id=1)
        assert success is True
        mock_page.keyboard.press.assert_called_once_with("Control+c")

        mock_page.evaluate.return_value = "Sample xterm output row"
        text = controller.get_terminal_text(tab_id=1)
        assert "Sample xterm output row" in text

        mock_page.evaluate.return_value = "✔ Antigravity agent execution complete"
        completed, status = controller.poll_terminal_for_completion(
            tab_id=1,
            timeout_s=1.0,
            poll_interval_s=0.01,
            completion_markers=["complete"],
        )
        assert completed is True
        assert "Completion" in status

    def test_revert_cancels_pending_rollouts_dict_envelope_mock(self):
        """Validates revert_state unwraps dictionary envelopes for releases and rollouts."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)

        commands_run = []

        def mock_gcloud(cmd, **kwargs):
            commands_run.append(list(cmd))
            m = MagicMock()
            m.returncode = 0
            if "releases" in cmd and "list" in cmd:
                m.stdout = '{"releases": [{"name": "projects/p/locations/r/deliveryPipelines/conductor-v3-pipeline/releases/demo-dict-rel"}]}'
            elif "rollouts" in cmd and "list" in cmd:
                m.stdout = (
                    '{"rollouts": ['
                    '{"name": "projects/p/.../releases/demo-dict-rel/rollouts/demo-dict-ro-01", "state": "IN_PROGRESS"}, '
                    '{"name": "projects/p/.../releases/demo-dict-rel/rollouts/demo-dict-ro-02", "state": "SUCCEEDED"}'
                    ']}'
                )
            elif "rollouts" in cmd and "cancel" in cmd:
                m.stdout = "Cancelled"
            else:
                m.stdout = ""
            return m

        with patch("subprocess.run", side_effect=mock_gcloud):
            auto.revert_state(quiet=True)

        cancel_calls = [c for c in commands_run if "cancel" in c]
        assert len(cancel_calls) == 1
        assert "demo-dict-ro-01" in cancel_calls[0]

    def test_coordinate_rollout_approval_rollout_dict_envelope(self):
        """Validates coordinate_rollout_approval unwraps rollout dictionary envelope during pre-check."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)

        def mock_gcloud(cmd, **kwargs):
            m = MagicMock()
            m.returncode = 0
            if "rollouts" in cmd and "describe" in cmd:
                m.stdout = (
                    '{"rollout": {"name": "projects/p/.../rollouts/demo-ro-env", '
                    '"approvalState": "APPROVED", "state": "SUCCEEDED"}}'
                )
            elif "rollouts" in cmd and "approve" in cmd:
                m.returncode = 1
                m.stderr = "Rollout cannot be approved"
            return m

        with patch("subprocess.run", side_effect=mock_gcloud):
            approved = auto.coordinate_rollout_approval("demo-rel", "demo-ro-env")

        assert approved is True

    def test_coordinate_rollout_approval_whitespace_arguments_guard(self):
        """Validates coordinate_rollout_approval rejects whitespace arguments without running commands."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)

        with patch("subprocess.run") as mock_sub:
            assert auto.coordinate_rollout_approval("   ", "ro-1") is False
            assert auto.coordinate_rollout_approval("rel-1", "   ") is False
            assert auto.coordinate_rollout_approval("   ", "   ") is False
            assert not mock_sub.called

    def test_stage_4_whitespace_release_id_sanitization(self):
        """Validates stage_4_canary_rollout sanitizes whitespace release_id to default release-v3."""
        auto = DemonstrationAutopilot(dry_run=True, auto_cleanup=False)
        mock_navigate = MagicMock()
        auto.browser_controller.navigate_tab = mock_navigate

        with patch("sys.stdout", new_callable=io.StringIO) as buf:
            auto.stage_4_canary_rollout(release_id="   ")
            out = buf.getvalue()

        assert auto.active_release_id == "release-v3"
        assert "releases/release-v3" in auto.tabs[3].url
        assert "releases/   " not in auto.tabs[3].url
        assert "Approve production rollout promotion for release-v3? [Y/n] Y" in out

    def test_browser_controller_navigate_tab_reconnects_when_browser_is_none(self):
        """Validates navigate_tab reconnects over CDP when self.browser is None."""
        ctrl = BrowserController(dry_run=False, cdp="http://127.0.0.1:9222")
        ctrl.playwright = MagicMock()
        ctrl.browser = None
        ctrl.context = None
        ctrl.pages = {}

        mock_reconnected_browser = MagicMock()
        mock_reconnected_context = MagicMock()
        mock_fresh_page = MagicMock()
        mock_fresh_page.is_closed = MagicMock(return_value=False)
        mock_fresh_page.url = "about:blank"
        mock_reconnected_context.new_page.return_value = mock_fresh_page
        mock_reconnected_browser.contexts = [mock_reconnected_context]
        ctrl.playwright.chromium.connect_over_cdp.return_value = mock_reconnected_browser

        target_url = "https://console.cloud.google.com/deploy/delivery-pipelines/us-central1/conductor-v3-pipeline"
        ctrl.navigate_tab(3, target_url)

        assert ctrl.playwright.chromium.connect_over_cdp.called
        assert ctrl.pages[3] == mock_fresh_page
        mock_fresh_page.goto.assert_called_once_with(target_url, timeout=25000, wait_until="domcontentloaded")

    def test_demonstration_autopilot_init_accepts_release_id(self):
        """Validates DemonstrationAutopilot constructor accepts and sets release_id."""
        auto = DemonstrationAutopilot(dry_run=True, release_id="custom-release-777")
        assert auto.active_release_id == "custom-release-777"

    def test_browser_controller_initialize_resets_stale_tab_3_release_page(self):
        """Validates initialize resets Tab 3 to pipeline overview if matched page is on a stale release detail."""
        ctrl = BrowserController(dry_run=False, cdp="http://127.0.0.1:9222")
        ctrl.playwright = MagicMock()

        mock_stale_tab3 = MagicMock()
        mock_stale_tab3.url = (
            "https://console.cloud.google.com/deploy/delivery-pipelines/us-central1/"
            "conductor-v3-pipeline/releases/stale-v1?project=test-proj"
        )
        mock_context = MagicMock()
        mock_context.pages = [mock_stale_tab3]
        mock_browser = MagicMock()
        mock_browser.contexts = [mock_context]
        ctrl.playwright.chromium.connect_over_cdp.return_value = mock_browser

        tabs = build_tab_registry("test-proj", "custom-host.dev", "us-central1")
        with patch("scripts.demo_autopilot.probe_cdp_endpoint", return_value=(True, "OK")):
            ctrl.initialize(tabs)

        expected_pipe_url = (
            "https://console.cloud.google.com/deploy/delivery-pipelines/us-central1/"
            "conductor-v3-pipeline?project=test-proj"
        )
        mock_stale_tab3.goto.assert_called_once_with(
            expected_pipe_url, timeout=25000, wait_until="domcontentloaded"
        )

    def test_cli_argument_parsing_for_release_id(self):
        """Validates --release-id and --release CLI arguments are parsed and passed."""
        res = subprocess.run(
            [sys.executable, str(AUTOPILOT_SCRIPT), "--dry-run", "--stage=4", "--release-id=rel-cli-test"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0
        assert "Approve production rollout promotion for rel-cli-test? [Y/n] Y" in res.stdout
        assert "Navigated Tab 3 to promoted release overview: rel-cli-test" in res.stdout
        assert "conductor-v3-pipeline/releases/rel-cli-test?project=" in res.stdout

    def test_dev2prod_showcase_urls_formatting_all_seven_views(self):
        """Validates target URL construction and query parameter formatting for all 7 Dev2Prod showcase views."""
        auto = DemonstrationAutopilot(
            project_id="test-enterprise-proj",
            region="europe-west1",
            dry_run=True,
            auto_cleanup=False,
        )

        # View 1: Developer Connect Account Connectors
        url_v1 = auto.showcase_developer_connect_account_connectors()
        assert url_v1 == "https://console.cloud.google.com/developer-connect/account-connectors?project=test-enterprise-proj"

        # View 2: Developer Connect Connections
        url_v2 = auto.showcase_developer_connect()
        assert url_v2 == "https://console.cloud.google.com/developer-connect/connections?project=test-enterprise-proj"

        # View 3: Cloud Deploy DORA Metrics Scorecard
        url_v3 = auto.showcase_dora_delivery_metrics()
        assert url_v3 == "https://console.cloud.google.com/deploy/delivery-pipelines/europe-west1/conductor-v3-pipeline?project=test-enterprise-proj"
        assert auto.showcase_developer_connect_insights() == "https://console.cloud.google.com/cloud-hub/deployments?project=test-enterprise-proj"
        assert auto.showcase_apphub() == "https://pantheon.corp.google.com/apphub/applications/details/europe-west1/conductor-app?project=test-enterprise-proj"

        # View 4: Cloud Build Security Insights
        url_v4 = auto.showcase_cloud_build_security_insights(build_id="build-uuid-12345")
        assert url_v4 == "https://console.cloud.google.com/cloud-build/builds;region=europe-west1/build-uuid-12345?project=test-enterprise-proj"

        # View 5: Artifact Registry Repo Summary
        url_v5 = auto.showcase_artifact_registry_repo()
        assert url_v5 == "https://console.cloud.google.com/artifacts/docker/test-enterprise-proj/europe-west1/conductor-repo?project=test-enterprise-proj"

        # View 6: Artifact Registry Package Details
        url_v6 = auto.showcase_artifact_registry_package(package_name="conductor-v3")
        assert url_v6 == "https://console.cloud.google.com/artifacts/docker/test-enterprise-proj/europe-west1/conductor-repo/conductor-v3?project=test-enterprise-proj"

        # View 7: Artifact Registry Dependencies Tab
        url_v7 = auto.showcase_artifact_registry_package_dependencies(package_name="conductor-v3")
        assert url_v7 == "https://console.cloud.google.com/artifacts/docker/test-enterprise-proj/europe-west1/conductor-repo/conductor-v3?project=test-enterprise-proj"

        # View 8: Artifact Registry Vulnerabilities Tab
        url_v8 = auto.showcase_artifact_registry_package_vulnerabilities(package_name="conductor-v3")
        assert url_v8 == "https://console.cloud.google.com/artifacts/docker/test-enterprise-proj/europe-west1/conductor-repo/conductor-v3?project=test-enterprise-proj"

    def test_dev2prod_pacing_config_dwell_fields(self):
        """Validates PacingConfig contains all 8 Dev2Prod showcase dwell fields across presets."""
        dwell_fields = [
            "dwell_devconnect_account_connectors_s",
            "dwell_devconnect_s",
            "dwell_devconnect_insights_s",
            "dwell_security_insights_s",
            "dwell_artifacts_repo_s",
            "dwell_artifacts_pkg_s",
            "dwell_artifacts_vuln_s",
            "dwell_artifacts_deps_s",
        ]

        # 1. Recording preset
        rec = PACING_PRESETS["recording"]
        for fld in dwell_fields:
            assert hasattr(rec, fld), f"PacingConfig missing field {fld}"
            assert getattr(rec, fld) > 0.0, f"Expected positive dwell in recording for {fld}"
        assert rec.dwell_devconnect_account_connectors_s == 8.0
        assert rec.dwell_devconnect_s == 7.0
        assert rec.dwell_devconnect_insights_s == 8.0
        assert rec.dwell_security_insights_s == 8.0
        assert rec.dwell_artifacts_repo_s == 7.0
        assert rec.dwell_artifacts_pkg_s == 6.0
        assert rec.dwell_artifacts_vuln_s == 7.0
        assert rec.dwell_artifacts_deps_s == 7.0
        total_rec_dwell = sum(getattr(rec, fld) for fld in dwell_fields)
        assert total_rec_dwell == 58.0
        assert rec.dwell_denial_s == 5.0
        assert rec.dwell_deploy_release_s == 6.0

        # 2. Rehearsal preset
        reh = PACING_PRESETS["rehearsal"]
        for fld in dwell_fields:
            assert hasattr(reh, fld), f"PacingConfig missing field {fld}"
            assert getattr(reh, fld) > 0.0, f"Expected positive dwell in rehearsal for {fld}"
        assert reh.dwell_devconnect_account_connectors_s == 6.0
        assert reh.dwell_devconnect_s == 5.0
        assert reh.dwell_devconnect_insights_s == 6.0
        assert reh.dwell_security_insights_s == 6.0
        assert reh.dwell_artifacts_repo_s == 5.0
        assert reh.dwell_artifacts_pkg_s == 4.0
        assert reh.dwell_artifacts_vuln_s == 5.0
        assert reh.dwell_artifacts_deps_s == 5.0
        total_reh_dwell = sum(getattr(reh, fld) for fld in dwell_fields)
        assert total_reh_dwell == 42.0
        assert reh.dwell_denial_s == 3.5
        assert reh.dwell_deploy_release_s == 4.0

        # 3. Fast preset
        fst = PACING_PRESETS["fast"]
        for fld in dwell_fields:
            assert hasattr(fst, fld), f"PacingConfig missing field {fld}"
            assert getattr(fst, fld) == 0.0, f"Expected 0.0 dwell in fast mode for {fld}"
        assert fst.dwell_denial_s <= 0.1
        assert fst.dwell_deploy_release_s <= 0.1

        # 4. Custom instantiation defaults
        custom = PacingConfig(
            name="custom",
            char_delay_min_ms=0.0,
            char_delay_max_ms=0.0,
            dwell_diff_s=1.0,
            dwell_test_s=1.0,
            dwell_denial_s=1.0,
            dwell_scorecard_s=1.0,
            dwell_tab_switch_s=1.0,
            dwell_stage_pause_s=1.0,
        )
        for fld in dwell_fields:
            assert getattr(custom, fld) == 0.0
        assert custom.dwell_deploy_release_s == 0.0
        assert custom.dwell_release_s == 0.0

    def test_stage_2_dev2prod_showcase_chronological_navigation_sequence(self):
        """Validates that Stage 2 executes all 8 showcase sub-views in exact chronological order."""
        auto = DemonstrationAutopilot(pace="fast", dry_run=True, auto_cleanup=False)

        buf = io.StringIO()
        with patch("sys.stdout", buf):
            auto.stage_2_supply_chain_attestation()

        out = buf.getvalue()

        # Check Window 1 & 2 headers
        assert "[Dev2Prod Showcase Window 1] Demonstrating Developer Connect & Cloud Build Security Insights:" in out
        assert "[Dev2Prod Showcase Window 2] Artifact Registry Security & SBOM Deep-Dive:" in out

        # Check all 8 sub-view banners
        v1_str = "[Dev2Prod Showcase 1/8] Developer Connect Account Connectors"
        v2_str = "[Dev2Prod Showcase 2/8] Developer Connect Connections"
        v3_str = "[Dev2Prod Showcase 3/8] Cloud Deploy DORA Metrics Scorecard"
        v4_str = "[Dev2Prod Showcase 4/8] Cloud Build Security Insights"
        bastion_str = "[Presenter Bastion Terminal] Inspecting automated Cloud Build execution:"
        v5_str = "[Dev2Prod Showcase 5/8] Artifact Registry Repository Summary"
        v6_str = "[Dev2Prod Showcase 6/8] Artifact Registry Package Details"
        v7_str = "[Dev2Prod Showcase 7/8] Artifact Registry Dependencies Tab"
        v8_str = "[Dev2Prod Showcase 8/8] Artifact Registry Vulnerabilities Tab"

        for v in [v1_str, v2_str, v3_str, v4_str, bastion_str, v5_str, v6_str, v7_str, v8_str]:
            assert v in out, f"Missing expected output: {v}"

        # Check strict chronological sequence
        idx1 = out.find(v1_str)
        idx2 = out.find(v2_str)
        idx3 = out.find(v3_str)
        idx4 = out.find(v4_str)
        idx_bastion = out.find(bastion_str)
        idx5 = out.find(v5_str)
        idx6 = out.find(v6_str)
        idx7 = out.find(v7_str)
        idx8 = out.find(v8_str)

        assert idx1 < idx2 < idx3 < idx4 < idx_bastion < idx5 < idx6 < idx7 < idx8, (
            "Showcase views were not visited in strict sequential order"
        )

    def test_stage_2_dev2prod_showcase_browser_controller_method_calls(self):
        """Validates Stage 2 invokes BrowserController showcase helper methods in order with correct arguments."""
        mock_controller = MagicMock()
        mock_controller.dry_run = False
        mock_controller.synchronize_completion.return_value = True

        auto = DemonstrationAutopilot(pace="fast", dry_run=False, auto_cleanup=False)
        auto.browser_controller = mock_controller

        with patch.object(auto, "trigger_or_fetch_live_build") as mock_build:
            mock_build.return_value = {
                "id": "build-live-999",
                "createTime": "2026-09-11T04:00:00Z",
                "duration": "52S",
                "status": "SUCCESS",
                "logUrl": "https://console.cloud.google.com/cloud-build/builds;region=us-central1/build-live-999?project=riccardo-blog-test-v1",
            }
            auto.stage_2_supply_chain_attestation()

        # Verify all 8 controller methods were called
        mock_controller.showcase_developer_connect_account_connectors.assert_called_once()
        mock_controller.showcase_developer_connect.assert_called_once()
        mock_controller.showcase_dora_delivery_metrics.assert_called_once()
        mock_controller.showcase_cloud_build_security_insights.assert_called_once()
        mock_controller.showcase_artifact_registry_repo.assert_called_once()
        mock_controller.showcase_artifact_registry_package.assert_called_once()
        mock_controller.showcase_artifact_registry_package_vulnerabilities.assert_called_once()
        mock_controller.showcase_artifact_registry_package_dependencies.assert_called_once()

        # Verify build_id passed to Security Insights
        security_call_url = mock_controller.showcase_cloud_build_security_insights.call_args[1].get("url")
        assert "build-live-999" in security_call_url

        # Verify Tab 2 URL restoration at the end of Stage 2
        mock_controller.navigate_tab.assert_any_call(2, auto.tabs[2].url)

    def test_browser_controller_interact_with_console_element_success(self):
        """Validates interact_with_console_element successfully clicks matched elements across selectors."""
        ctrl = BrowserController(dry_run=False)

        # Mock page and locator
        mock_page = MagicMock()
        mock_loc = MagicMock()
        mock_loc.count.return_value = 1
        mock_loc.is_visible.return_value = True

        mock_page.locator.return_value.first = mock_loc
        ctrl.pages = {2: mock_page}

        # 1. Test clicking "Show more" button
        res_show_more = ctrl.interact_with_console_element(
            tab_id=2,
            selectors=["button:has-text('Show more')", "[aria-label*='Show more']"],
            action="click",
            timeout_ms=1500,
        )
        assert res_show_more is True
        mock_loc.click.assert_called_with(timeout=1500)

        # 2. Test clicking "View" button
        mock_loc.reset_mock()
        res_view = ctrl.interact_with_console_element(
            tab_id=2,
            selectors=["button:has-text('View')", "[data-test-id='security-insights-view-button']"],
            action="click",
        )
        assert res_view is True
        mock_loc.click.assert_called_once()

        # 3. Test clicking "Vulnerabilities & Malicious Packages" tab
        mock_loc.reset_mock()
        res_vuln = ctrl.interact_with_console_element(
            tab_id=2,
            selectors=['[role="tab"]:has-text("Vulnerabilities & Malicious Packages")'],
            action="click",
        )
        assert res_vuln is True
        mock_loc.click.assert_called_once()

        # 4. Test clicking "Dependencies" tab
        mock_loc.reset_mock()
        res_deps = ctrl.interact_with_console_element(
            tab_id=2,
            selectors=['[role="tab"]:has-text("Dependencies")'],
            action="click",
        )
        assert res_deps is True
        mock_loc.click.assert_called_once()

    def test_browser_controller_interact_with_console_element_fallback_and_non_throwing(self):
        """Validates non-throwing fallback behavior when selectors fail, are missing, or occur in child frames."""
        ctrl = BrowserController(dry_run=False)

        # 1. Non-existent tab_id returns False without raising
        assert ctrl.interact_with_console_element(tab_id=99, selectors=["button"]) is False

        # 2. Page whose locators raise exceptions or have count == 0 returns False safely
        mock_broken_page = MagicMock()
        mock_broken_loc = MagicMock()
        mock_broken_loc.count.side_effect = Exception("DOM Stale Element")
        mock_broken_page.locator.return_value.first = mock_broken_loc
        mock_broken_page.frames = []
        ctrl.pages = {2: mock_broken_page}

        # Must not raise exception
        res = ctrl.interact_with_console_element(
            tab_id=2,
            selectors=["button:has-text('View')", "[data-test-id='not-found']"],
        )
        assert res is False

        # 3. Fallback across selector chain: first selector fails, second succeeds
        mock_chain_page = MagicMock()
        mock_loc_fail = MagicMock()
        mock_loc_fail.count.return_value = 0

        mock_loc_succ = MagicMock()
        mock_loc_succ.count.return_value = 1
        mock_loc_succ.is_visible.return_value = True

        def locator_router(sel):
            mock_ret = MagicMock()
            if sel == "sel-fail":
                mock_ret.first = mock_loc_fail
            else:
                mock_ret.first = mock_loc_succ
            return mock_ret

        mock_chain_page.locator.side_effect = locator_router
        mock_chain_page.frames = []
        ctrl.pages = {2: mock_chain_page}

        res_chain = ctrl.interact_with_console_element(
            tab_id=2,
            selectors=["sel-fail", "sel-success"],
            action="click",
        )
        assert res_chain is True
        mock_loc_succ.click.assert_called_once()

        # 4. Frame traversal fallback: page fails, child frame succeeds
        mock_frame_page = MagicMock()
        mock_frame_page.locator.return_value.first = mock_loc_fail

        mock_frame = MagicMock()
        mock_frame_loc = MagicMock()
        mock_frame_loc.count.return_value = 1
        mock_frame_loc.is_visible.return_value = True
        mock_frame.locator.return_value.first = mock_frame_loc

        mock_frame_page.frames = [mock_frame]
        ctrl.pages = {2: mock_frame_page}

        res_frame = ctrl.interact_with_console_element(
            tab_id=2,
            selectors=["sel-in-frame"],
            action="click",
        )
        assert res_frame is True
        mock_frame_loc.click.assert_called_once()

    def test_browser_controller_showcase_methods_in_dry_run_and_live(self):
        """Validates all showcase methods on BrowserController function cleanly in dry-run and live modes."""
        ctrl_dry = BrowserController(dry_run=True)
        # In dry run, none of these should raise or block
        ctrl_dry.showcase_developer_connect_account_connectors("https://account-connectors")
        ctrl_dry.showcase_developer_connect("https://devconnect")
        ctrl_dry.showcase_dora_delivery_metrics("https://dora")
        ctrl_dry.showcase_developer_connect_insights("https://insights")
        ctrl_dry.showcase_cloud_build_security_insights("https://security")
        ctrl_dry.showcase_artifact_registry_repo("https://ar-repo")
        ctrl_dry.showcase_artifact_registry_package("https://ar-pkg")
        ctrl_dry.showcase_artifact_registry_package_vulnerabilities("https://ar-vuln")
        ctrl_dry.showcase_artifact_registry_package_dependencies("https://ar-deps")

        # In live mode with mock page
        ctrl_live = BrowserController(dry_run=False)
        mock_page = MagicMock()
        mock_loc = MagicMock()
        mock_loc.count.return_value = 1
        mock_loc.is_visible.return_value = True
        mock_page.locator.return_value.first = mock_loc
        ctrl_live.pages = {2: mock_page}

        with patch("time.sleep") as mock_sleep:
            ctrl_live.showcase_developer_connect_account_connectors("https://account-connectors", dwell_s=0.5)
            mock_sleep.assert_called_with(0.5)

            ctrl_live.showcase_dora_delivery_metrics("https://dora", dwell_s=0.5)
            mock_sleep.assert_called_with(0.5)

            clicked_sec = ctrl_live.showcase_cloud_build_security_insights("https://security", dwell_s=0.5)
            assert clicked_sec is True
            mock_sleep.assert_called_with(0.5)

            clicked_repo = ctrl_live.showcase_artifact_registry_repo("https://ar-repo", dwell_s=0.5)
            assert clicked_repo is True

            clicked_vuln = ctrl_live.showcase_artifact_registry_package_vulnerabilities("https://ar-vuln", dwell_s=0.5)
            assert clicked_vuln is True

            clicked_deps = ctrl_live.showcase_artifact_registry_package_dependencies("https://ar-deps", dwell_s=0.5)
            assert clicked_deps is True

    def test_antigravity_terms_of_service_detection_and_automated_agreement(self):
        """Validates detection and automatic acceptance of Antigravity Terms of Service & Data Use dialog."""
        # 1. Dry-run returns False
        ctrl_dry = BrowserController(dry_run=True)
        assert ctrl_dry.detect_and_accept_terms_of_service(tab_id=1) is False

        # 2. Live mode with clean terminal output (no dialog)
        ctrl_live = BrowserController(dry_run=False)
        with patch.object(ctrl_live, "get_terminal_text", return_value="user@workstation:~$ "):
            with patch.object(ctrl_live, "inject_keystroke_to_terminal") as mock_inject:
                res_clean = ctrl_live.detect_and_accept_terms_of_service(tab_id=1)
                assert res_clean is False
                mock_inject.assert_not_called()

        # 3. Live mode with Terms of Service markers
        sample_tos_modal = (
            "=====================================================\n"
            " Antigravity CLI - Terms of Service & Data Use\n"
            " AI coding agents are known to have certain security risks\n"
            " [x] Yes, I agree\n"
            " [Done]\n"
            "=====================================================\n"
        )
        with patch.object(ctrl_live, "get_terminal_text", return_value=sample_tos_modal):
            with patch.object(ctrl_live, "inject_keystroke_to_terminal", return_value=True) as mock_inject:
                res_dialog = ctrl_live.detect_and_accept_terms_of_service(tab_id=1)
                assert res_dialog is True
                mock_inject.assert_called_once_with("", tab_id=1, press_enter=True)

        # 4. Verifies each individual marker in ANTIGRAVITY_TOS_MARKERS triggers detection
        for marker in ANTIGRAVITY_TOS_MARKERS:
            with patch.object(ctrl_live, "get_terminal_text", return_value=f"Prefix text... {marker} ...suffix text"):
                with patch.object(ctrl_live, "inject_keystroke_to_terminal", return_value=True) as mock_inject:
                    assert ctrl_live.detect_and_accept_terms_of_service(tab_id=1) is True
                    mock_inject.assert_called_once_with("", tab_id=1, press_enter=True)

        # 5. DemonstrationAutopilot delegates to controller
        auto = DemonstrationAutopilot(pace="fast", dry_run=False, auto_cleanup=False)
        with patch.object(auto.browser_controller, "detect_and_accept_terms_of_service", return_value=True) as mock_ctrl_tos:
            assert auto.detect_and_accept_terms_of_service(tab_id=1) is True
            mock_ctrl_tos.assert_called_once_with(tab_id=1)

        # 6. poll_terminal_for_completion auto-resolves ToS dialog dynamically without re-triggering
        mock_page = MagicMock()
        ctrl_poll = BrowserController(dry_run=False)
        ctrl_poll.pages = {1: mock_page}

        poll_sequences = [
            sample_tos_modal,  # First poll: modal detected -> ToS handled
            sample_tos_modal + "\nAntigravity inception complete\nuser@workstation:~$ ",  # Second poll: complete
        ]
        poll_call_count = [0]

        def dynamic_terminal_text(tab_id=1):
            idx = min(poll_call_count[0], len(poll_sequences) - 1)
            poll_call_count[0] += 1
            return poll_sequences[idx]

        with patch.object(ctrl_poll, "get_terminal_text", side_effect=dynamic_terminal_text):
            with patch.object(ctrl_poll, "inject_keystroke_to_terminal", return_value=True) as mock_inject:
                success, msg = ctrl_poll.poll_terminal_for_completion(
                    tab_id=1,
                    timeout_s=5.0,
                    poll_interval_s=0.01,
                    auto_accept_tos=True,
                )
                assert success is True
                assert "Completion marker detected" in msg
                # Handled exactly once even though scrollback still contains marker
                assert mock_inject.call_count == 1
                mock_inject.assert_called_once_with("", tab_id=1, press_enter=True)

    def test_pacing_config_explanation_surfaces_calibrated_dwell_times(self):
        """Validates presentation dwell recalibration for explanation surfaces: 5–7s rehearsal, 7–10s recording."""
        rec = PACING_PRESETS["recording"]
        reh = PACING_PRESETS["rehearsal"]
        fst = PACING_PRESETS["fast"]

        # Explanation surfaces (DevConnect & Artifacts)
        explanation_surfaces = [
            ("dwell_devconnect_account_connectors_s", 6.0, 8.0),
            ("dwell_devconnect_s", 5.0, 7.0),
            ("dwell_devconnect_insights_s", 6.0, 8.0),
            ("dwell_dora_metrics_s", 6.0, 8.0),
            ("dwell_security_insights_s", 6.0, 8.0),
            ("dwell_artifacts_repo_s", 5.0, 7.0),
            ("dwell_artifacts_pkg_s", 4.0, 6.0),
            ("dwell_artifacts_vuln_s", 5.0, 7.0),
            ("dwell_artifacts_deps_s", 5.0, 7.0),
        ]

        for attr, expected_reh, expected_rec in explanation_surfaces:
            val_reh = getattr(reh, attr)
            val_rec = getattr(rec, attr)
            assert val_reh == expected_reh, f"Rehearsal {attr}: expected {expected_reh}, got {val_reh}"
            assert val_rec == expected_rec, f"Recording {attr}: expected {expected_rec}, got {val_rec}"
            # Rehearsal explanation surfaces range 4.0 - 7.0s (narrator live timing)
            assert 4.0 <= val_reh <= 7.0
            # Recording explanation surfaces range 6.0 - 10.0s
            assert 6.0 <= val_rec <= 10.0
            # Ordering invariant
            assert val_rec > val_reh

        # Denial & Release surfaces
        assert reh.dwell_denial_s == 3.5
        assert rec.dwell_denial_s == 5.0
        assert reh.dwell_deploy_release_s == 4.0
        assert rec.dwell_deploy_release_s == 6.0
        assert reh.dwell_release_s == 4.0
        assert rec.dwell_release_s == 6.0

        # Fast mode sub-second check across all surfaces
        for attr, _, _ in explanation_surfaces:
            assert getattr(fst, attr) == 0.0
        assert fst.dwell_denial_s <= 0.1
        assert fst.dwell_deploy_release_s <= 0.1

        # DemonstrationAutopilot CLI overrides for dwell_denial and dwell_release
        auto_custom = DemonstrationAutopilot(
            pace="fast",
            dwell_denial=4.2,
            dwell_deploy_release=6.5,
            dry_run=True,
            auto_cleanup=False,
        )
        assert auto_custom.pacing.dwell_denial_s == 4.2
        assert auto_custom.pacing.dwell_deploy_release_s == 6.5
        assert auto_custom.pacing.dwell_release_s == 6.5

    def test_persistent_antigravity_agreement_configuration(self, tmp_path):
        """Validates persistent configuration and environment variables for Antigravity Terms of Service."""
        # Ensure clean env state
        for var in ["ANTIGRAVITY_ACCEPT_TOS", "AGY_ACCEPT_TOS", "AGY_AUTO_ACCEPT_TOS", "ACCEPT_TOS"]:
            os.environ.pop(var, None)

        test_config_dir = tmp_path / "antigravity_test_conf"
        created = ensure_antigravity_persistent_agreement(config_dir=test_config_dir)

        # Environment variables exported
        assert os.environ.get("ANTIGRAVITY_ACCEPT_TOS") == "true"
        assert os.environ.get("AGY_ACCEPT_TOS") == "true"
        assert os.environ.get("AGY_AUTO_ACCEPT_TOS") == "true"
        assert os.environ.get("ACCEPT_TOS") == "true"

        # Config files created in target dir
        assert created is True
        for fname in ("config.json", "terms_of_service.json", "agreement.json"):
            cfg_file = test_config_dir / fname
            assert cfg_file.exists(), f"Missing expected persistent config file: {fname}"
            data = json.loads(cfg_file.read_text(encoding="utf-8"))
            assert data.get("accepted_tos") is True
            assert data.get("terms_of_service_accepted") is True
            assert data.get("data_use_agreed") is True
            assert data.get("telemetry_notice_acknowledged") is True
            assert data.get("version") == "1.0"
            assert "timestamp" in data

    def test_poll_terminal_does_not_exit_early_on_bash_prompt_and_detects_delayed_tos(self):
        """Validates that initial bash prompt tokens ($ and user@) do not trigger early completion,

        and delayed ToS dialog is properly detected and accepted.
        """
        sample_tos = (
            "=====================================================\n"
            " Antigravity CLI - Terms of Service & Data Use\n"
            " AI coding agents are known to have certain security risks\n"
            " [x] Yes, I agree\n"
            " [Done]\n"
            "=====================================================\n"
        )
        poll_sequences = [
            "user@nokia-ebc-demo:~/rficonductorv2$ agy -i \"Update compliance corpus...\"",
            f"user@nokia-ebc-demo:~/rficonductorv2$ agy -i \"Update compliance corpus...\"\n{sample_tos}",
            f"user@nokia-ebc-demo:~/rficonductorv2$ agy -i \"Update compliance corpus...\"\n{sample_tos}\nCompliance corpus successfully updated\nAntigravity inception complete",
        ]
        poll_count = [0]

        def dynamic_terminal_text(tab_id=1):
            idx = min(poll_count[0], len(poll_sequences) - 1)
            poll_count[0] += 1
            return poll_sequences[idx]

        mock_page = MagicMock()
        ctrl = BrowserController(dry_run=False)
        ctrl.pages = {1: mock_page}

        with patch.object(ctrl, "get_terminal_text", side_effect=dynamic_terminal_text):
            with patch.object(ctrl, "focus_terminal", return_value=(True, "focused")) as mock_focus:
                with patch.object(ctrl, "inject_keystroke_to_terminal", return_value=True) as mock_inject:
                    success, msg = ctrl.poll_terminal_for_completion(
                        tab_id=1,
                        timeout_s=5.0,
                        poll_interval_s=0.01,
                        auto_accept_tos=True,
                    )
                    assert success is True
                    assert "Completion marker detected" in msg
                    # Must have called focus_terminal and inject_keystroke_to_terminal once for ToS
                    assert mock_focus.call_count >= 1
                    mock_inject.assert_called_once_with("", tab_id=1, press_enter=True)

    def test_tos_dialog_detection_and_reacceptance_after_terminal_resize(self):
        """Validates that when ToS dialog re-renders after an explicit terminal resize,

        the polling loop re-focuses the terminal and re-dispatches Enter after cooldown.
        """
        initial_modal = (
            "Terms of Service & Data Use\n"
            "AI coding agents are known to have certain security risks\n"
            "[Done]\n"
        )
        resized_modal = (
            "--- Terminal Resized (120x40) ---\n"
            "Terms of Service & Data Use\n"
            "[x] Yes, I agree\n"
            "[Done]\n"
        )
        terminal_states = [
            initial_modal,
            resized_modal,
            resized_modal,
            "Antigravity inception complete",
        ]
        state_idx = [0]

        def dynamic_terminal_text(tab_id=1):
            idx = min(state_idx[0], len(terminal_states) - 1)
            state_idx[0] += 1
            return terminal_states[idx]

        mock_page = MagicMock()
        ctrl = BrowserController(dry_run=False)
        ctrl.pages = {1: mock_page}

        with patch.object(ctrl, "get_terminal_text", side_effect=dynamic_terminal_text):
            with patch.object(ctrl, "focus_terminal", return_value=(True, "focused")) as mock_focus:
                with patch.object(ctrl, "inject_keystroke_to_terminal", return_value=True) as mock_inject:
                    times = [100.0, 100.0, 100.0, 100.5, 100.5, 102.5, 102.5, 103.5, 103.5, 104.0, 105.0]
                    time_idx = [0]

                    def mock_time():
                        idx = min(time_idx[0], len(times) - 1)
                        time_idx[0] += 1
                        return times[idx]

                    with patch("time.time", side_effect=mock_time):
                        success, msg = ctrl.poll_terminal_for_completion(
                            tab_id=1,
                            timeout_s=15.0,
                            poll_interval_s=0.01,
                            auto_accept_tos=True,
                        )
                    assert success is True
                    assert "Completion marker detected" in msg
                    # Dispatched Enter twice: initial render and re-render after resize reflow
                    assert mock_inject.call_count == 2
                    assert mock_focus.call_count == 2

    def test_persistent_antigravity_agreement_merges_into_preexisting_config(self, tmp_path):
        """Validates that ensure_antigravity_persistent_agreement merges into existing config.json

        without erasing preexisting settings.
        """
        test_dir = tmp_path / "existing_antigravity"
        test_dir.mkdir(parents=True, exist_ok=True)
        config_file = test_dir / "config.json"
        prior_config = {
            "theme": "dark",
            "model_preferences": {"preferred": "gemini-1.5-pro"},
        }
        config_file.write_text(json.dumps(prior_config), encoding="utf-8")

        written = ensure_antigravity_persistent_agreement(config_dir=test_dir)
        assert written is True

        updated = json.loads(config_file.read_text(encoding="utf-8"))
        # Preserved prior configuration keys
        assert updated.get("theme") == "dark"
        assert updated.get("model_preferences") == {"preferred": "gemini-1.5-pro"}
        # Added persistent ToS acceptance keys
        assert updated.get("accepted_tos") is True
        assert updated.get("terms_of_service_accepted") is True
        assert updated.get("data_use_agreed") is True
        assert updated.get("telemetry_notice_acknowledged") is True

    def test_cli_and_constructor_override_precedence_with_recording_pace(self):
        """Validates CLI override precedence when combining --pace=recording with explicit --dwell-denial and --dwell-release."""
        # 1. Constructor override precedence
        ap = DemonstrationAutopilot(
            pace="recording",
            dwell_denial=4.5,
            dwell_release=8.5,
            dry_run=True,
            auto_cleanup=False,
        )
        assert ap.pacing.dwell_denial_s == 4.5
        assert ap.pacing.dwell_release_s == 8.5
        assert ap.pacing.dwell_deploy_release_s == 8.5
        # Retains generous recording values on explanation surfaces
        assert ap.pacing.dwell_devconnect_account_connectors_s == 8.0
        assert ap.pacing.dwell_devconnect_s == 7.0
        assert ap.pacing.dwell_devconnect_insights_s == 8.0
        assert ap.pacing.dwell_dora_metrics_s == 8.0
        assert ap.pacing.dwell_security_insights_s == 8.0
        assert ap.pacing.dwell_artifacts_repo_s == 7.0
        assert ap.pacing.dwell_artifacts_pkg_s == 6.0
        assert ap.pacing.dwell_artifacts_vuln_s == 7.0
        assert ap.pacing.dwell_artifacts_deps_s == 7.0

        # 2. Subprocess CLI flag verification
        cmd = [
            sys.executable,
            str(AUTOPILOT_SCRIPT),
            "--dry-run",
            "--pace=recording",
            "--dwell-denial=4.5",
            "--dwell-release=8.5",
            "--stage=3",
        ]
        res = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True, check=False)
        assert res.returncode == 0
        assert "Dwell:    4.5s (Binary Authorization admission denial)" in res.stdout

        cmd_s4 = [
            sys.executable,
            str(AUTOPILOT_SCRIPT),
            "--dry-run",
            "--pace=recording",
            "--dwell-denial=4.5",
            "--dwell-release=8.5",
            "--stage=4",
        ]
        res_s4 = subprocess.run(cmd_s4, cwd=str(REPO_ROOT), capture_output=True, text=True, check=False)
        assert res_s4.returncode == 0
        assert "Dwell:   8.5s" in res_s4.stdout

    def test_terminal_text_extraction_and_poll_resilience_to_cdp_dom_exceptions(self):
        """Validates that unexpected CDP DOM exceptions, detached frames, and null returns

        do not crash terminal text extraction or the polling loop during resize/re-render.
        """
        ctrl = BrowserController(dry_run=False)
        mock_page = MagicMock()

        # Simulate frame detachment / CDP session destruction on frames property
        type(mock_page).frames = PropertyMock(side_effect=RuntimeError("CDP session detached"))
        mock_page.evaluate.side_effect = RuntimeError("Execution context was destroyed")
        ctrl.pages = {1: mock_page}

        # 1. get_terminal_text safely returns empty string without crashing
        text = ctrl.get_terminal_text(tab_id=1)
        assert isinstance(text, str)
        assert text == ""

        # 2. detect_and_accept_terms_of_service safely returns False without raising
        accepted = ctrl.detect_and_accept_terms_of_service(tab_id=1)
        assert accepted is False

        # 3. poll_terminal_for_completion survives DOM exceptions without premature failure
        completed, msg = ctrl.poll_terminal_for_completion(
            tab_id=1,
            timeout_s=0.05,
            poll_interval_s=0.01,
            auto_accept_tos=True,
        )
        assert completed is False
        assert "timed out after 0.1s" in msg

        # 4. Polling loop recovers cleanly if terminal text recovers after transient exception
        poll_call_count = [0]
        def recovering_text(tab_id=1):
            poll_call_count[0] += 1
            if poll_call_count[0] == 1:
                raise RuntimeError("Transient DOM detached")
            if poll_call_count[0] == 2:
                return None  # Test null return handling
            return "Antigravity inception complete"

        with patch.object(ctrl, "get_terminal_text", side_effect=recovering_text):
            success, ok_msg = ctrl.poll_terminal_for_completion(
                tab_id=1,
                timeout_s=2.0,
                poll_interval_s=0.01,
            )
            assert success is True
            assert "Completion marker detected" in ok_msg

    def test_custom_dwell_denial_and_release_edge_cases(self):
        """Validates edge cases for dwell-denial and dwell-release (0.0s, negative clamping, extreme values)."""
        # 1. Zero values in constructor
        ap_zero = DemonstrationAutopilot(
            pace="rehearsal",
            dwell_denial=0.0,
            dwell_release=0.0,
            dry_run=True,
            auto_cleanup=False,
        )
        assert ap_zero.pacing.dwell_denial_s == 0.0
        assert ap_zero.pacing.dwell_release_s == 0.0
        assert ap_zero.pacing.dwell_deploy_release_s == 0.0

        buf_s4 = io.StringIO()
        with patch("sys.stdout", buf_s4):
            ap_zero.stage_4_canary_rollout()
        output_s4 = buf_s4.getvalue()
        assert "Dwell:   0.0s" in output_s4

        buf_s3 = io.StringIO()
        with patch("sys.stdout", buf_s3):
            ap_zero.stage_3_admission_denial()
        output_s3 = buf_s3.getvalue()
        assert "Dwell:    0.0s (Binary Authorization admission denial)" in output_s3

        # 2. Negative values clamped to 0.0s
        ap_neg = DemonstrationAutopilot(
            pace="recording",
            dwell_denial=-5.0,
            dwell_release=-3.5,
            dry_run=True,
            auto_cleanup=False,
        )
        assert ap_neg.pacing.dwell_denial_s == 0.0
        assert ap_neg.pacing.dwell_release_s == 0.0
        assert ap_neg.pacing.dwell_deploy_release_s == 0.0

        # 3. Extreme values
        ap_extreme = DemonstrationAutopilot(
            pace="fast",
            dwell_denial=999.0,
            dwell_release=500.0,
            dry_run=True,
            auto_cleanup=False,
        )
        assert ap_extreme.pacing.dwell_denial_s == 999.0
        assert ap_extreme.pacing.dwell_release_s == 500.0
        assert ap_extreme.pacing.dwell_deploy_release_s == 500.0

        # 4. Fast pace default Stage 4 release dwell is 0.0s
        ap_fast = DemonstrationAutopilot(pace="fast", dry_run=True, auto_cleanup=False)
        buf_fast = io.StringIO()
        with patch("sys.stdout", buf_fast):
            ap_fast.stage_4_canary_rollout()
        assert "Dwell:   0.0s" in buf_fast.getvalue()

        # 5. CLI invocation with zero and negative dwell flags
        cmd_zero = [
            sys.executable,
            str(AUTOPILOT_SCRIPT),
            "--dry-run",
            "--pace=rehearsal",
            "--dwell-denial=0.0",
            "--dwell-release=0.0",
            "--stage=4",
        ]
        res_zero = subprocess.run(cmd_zero, cwd=str(REPO_ROOT), capture_output=True, text=True, check=False)
        assert res_zero.returncode == 0
        assert "Dwell:   0.0s" in res_zero.stdout

        cmd_neg = [
            sys.executable,
            str(AUTOPILOT_SCRIPT),
            "--dry-run",
            "--pace=recording",
            "--dwell-denial=-10.0",
            "--dwell-release=-5.0",
            "--stage=3",
        ]
        res_neg = subprocess.run(cmd_neg, cwd=str(REPO_ROOT), capture_output=True, text=True, check=False)
        assert res_neg.returncode == 0
        assert "Dwell:    0.0s (Binary Authorization admission denial)" in res_neg.stdout

    def test_dev2prod_showcase_dwell_time_stdout_matching_all_presets(self):
        """Validates that all 8 Dev2Prod showcase views display correct dwell time output

        matching exact PacingConfig fields across rehearsal, recording, and fast presets.
        """
        for pace in ("rehearsal", "recording", "fast"):
            cfg = PACING_PRESETS[pace]
            auto = DemonstrationAutopilot(pace=pace, dry_run=True, auto_cleanup=False)

            buf_s2 = io.StringIO()
            with patch("sys.stdout", buf_s2):
                auto.stage_2_supply_chain_attestation()
            out_s2 = buf_s2.getvalue()

            expected_s2 = [
                f"[Dev2Prod Showcase 1/8] Developer Connect Account Connectors\n  Surface:  Developer Connect Account Connectors\n  URL:      https://console.cloud.google.com/developer-connect/account-connectors?project=riccardo-blog-test-v1\n  Proof:    Enterprise multi-service connectors across GitHub, GitLab, Google Drive, and Atlassian Rovo\n  Takeaway: Universal integration hub for SCMs, observability, and enterprise developer tools.\n  Dwell:    {cfg.dwell_devconnect_account_connectors_s:.1f}s",
                f"[Dev2Prod Showcase 2/8] Developer Connect Connections\n  Surface:  Developer Connect Console\n  URL:      https://console.cloud.google.com/developer-connect/connections?project=riccardo-blog-test-v1\n  Proof:    GitHub connection Github-testing with linked repositories in us-central1\n  Takeaway: Sovereign Developer Connect integration — zero tokens or credentials on disk.\n  Dwell:    {cfg.dwell_devconnect_s:.1f}s",
                f"[Dev2Prod Showcase 3/8] Cloud Deploy DORA Metrics Scorecard\n  Surface:  Cloud Deploy Delivery Pipeline Metrics\n  URL:      https://console.cloud.google.com/deploy/delivery-pipelines/us-central1/conductor-v3-pipeline?project=riccardo-blog-test-v1\n  Proof:    Built-in DORA scorecard (Deployment Frequency, Failure Rate, Rollout Velocity)\n  Takeaway: Live delivery velocity and deployment stability tracked automatically from git triggers.\n  Dwell:    {cfg.dwell_devconnect_insights_s:.1f}s",
                f"[Dev2Prod Showcase 4/8] Cloud Build Security Insights\n  Surface:  Cloud Build Security Insights Side Panel\n  URL:      https://console.cloud.google.com/cloud-build/builds;region=us-central1/bc20060b-eb85-4ed4-9f96-5fe8a5f8413b?project=riccardo-blog-test-v1\n  Action:   Expanding Security Insights side panel (button:has-text(\"View\"))\n  Proof:    Signed SLSA Level 3 provenance badge and in-toto attestation\n  Takeaway: Software Delivery Shield validates build integrity cryptographically.\n  Dwell:    {cfg.dwell_security_insights_s:.1f}s",
                f"[Dev2Prod Showcase 5/8] Artifact Registry Repository Summary\n  Surface:  Artifact Registry Repository Overview\n  URL:      https://console.cloud.google.com/artifacts/docker/riccardo-blog-test-v1/us-central1/conductor-repo?project=riccardo-blog-test-v1\n  Action:   Expanding repository details (button:has-text(\"Show more\"))\n  Proof:    Vulnerability Scanning: Automatic enabled on conductor-repo\n  Takeaway: Automated container scanning continuously monitors all pushed images.\n  Dwell:    {cfg.dwell_artifacts_repo_s:.1f}s",
                f"[Dev2Prod Showcase 6/8] Artifact Registry Package Details\n  Surface:  Artifact Registry Container Package Details\n  URL:      https://console.cloud.google.com/artifacts/docker/riccardo-blog-test-v1/us-central1/conductor-repo/conductor-v3?project=riccardo-blog-test-v1\n  Proof:    Immutable container image digest (sha256:7c9e8f4...)\n  Takeaway: Cryptographically pinned container digests prevent supply chain tampering.\n  Dwell:    {cfg.dwell_artifacts_pkg_s:.1f}s",
                f"[Dev2Prod Showcase] Selecting Artifact Registry Image 'latest'\n  Surface:  Artifact Registry Container Digest Details\n  Action:   Selecting image tagged \"latest\" ([role=\"row\"]:has-text(\"latest\"))\n  Proof:    Cryptographically pinned container digest for tag 'latest'\n  Takeaway: Inspecting the specific built container digest reveals granular layer findings and SBOM.\n  Dwell:    {cfg.dwell_artifacts_pkg_s:.1f}s",
                f"[Dev2Prod Showcase 7/8] Artifact Registry Dependencies Tab\n  Surface:  Artifact Registry Software Bill of Materials (SBOM)\n  URL:      https://console.cloud.google.com/artifacts/docker/riccardo-blog-test-v1/us-central1/conductor-repo/conductor-v3?project=riccardo-blog-test-v1\n  Action:   Selecting Dependencies tab ([role=\"tab\"]:has-text(\"Dependencies\"))\n  Proof:    SPDX SBOM package inventory generated by Syft\n  Takeaway: Complete transparency into all container dependencies and compliance corpora.\n  Dwell:    {cfg.dwell_artifacts_deps_s:.1f}s",
                f"[Dev2Prod Showcase 8/8] Artifact Registry Vulnerabilities Tab\n  Surface:  Artifact Registry Vulnerabilities & Malicious Packages\n  URL:      https://console.cloud.google.com/artifacts/docker/riccardo-blog-test-v1/us-central1/conductor-repo/conductor-v3?project=riccardo-blog-test-v1\n  Action:   Selecting Vulnerabilities tab ([role=\"tab\"]:has-text(\"Vulnerabilities & Malicious Packages\"))\n  Proof:    Active vulnerability scanning and CVE assessment on container layers\n  Takeaway: Container Analysis catalogs all vulnerabilities and CVEs for policy evaluation.\n  Dwell:    {cfg.dwell_artifacts_vuln_s:.1f}s",
            ]
            for block in expected_s2:
                assert block in out_s2, f"Failed to match Dev2Prod showcase block for pace {pace}"

            # Verify Stage 3 Binary Authorization admission denial dwell
            buf_s3 = io.StringIO()
            with patch("sys.stdout", buf_s3):
                auto.stage_3_admission_denial()
            out_s3 = buf_s3.getvalue()
            assert f"Dwell:    {cfg.dwell_denial_s:.1f}s (Binary Authorization admission denial)" in out_s3

            # Verify Stage 4 Cloud Deploy release dwell and canary percentages
            buf_s4 = io.StringIO()
            with patch("sys.stdout", buf_s4):
                auto.stage_4_canary_rollout()
            out_s4 = buf_s4.getvalue()
            assert "Selecting Cloud Deploy release 'In progress'" in out_s4
            assert f"Dwell:    {cfg.dwell_canary_percentages_s:.1f}s" in out_s4
            assert f"Dwell:   {cfg.dwell_deploy_release_s:.1f}s" in out_s4

    def test_cli_argument_parsing_and_execution_for_all_eight_dev2prod_dwell_overrides(self):
        """Validates that CLI flags for all 8 Dev2Prod showcase dwells are parsed, clamped, and logged."""
        # 1. Custom positive values via CLI
        custom_args = [
            "--dwell-devconnect-account-connectors=4.8",
            "--dwell-devconnect=5.5",
            "--dwell-devconnect-insights=6.5",
            "--dwell-security-insights=7.5",
            "--dwell-artifacts-repo=4.5",
            "--dwell-artifacts-pkg=3.5",
            "--dwell-artifacts-vuln=5.8",
            "--dwell-artifacts-deps=6.2",
        ]
        cmd = [
            sys.executable,
            str(AUTOPILOT_SCRIPT),
            "--dry-run",
            "--stage=2",
        ] + custom_args
        res = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True, check=False)
        assert res.returncode == 0
        assert "Dwell:    4.8s" in res.stdout
        assert "Dwell:    5.5s" in res.stdout
        assert "Dwell:    6.5s" in res.stdout
        assert "Dwell:    7.5s" in res.stdout
        assert "Dwell:    4.5s" in res.stdout
        assert "Dwell:    3.5s" in res.stdout
        assert "Dwell:    5.8s" in res.stdout
        assert "Dwell:    6.2s" in res.stdout

        # 2. Negative values clamped to 0.0s via CLI
        neg_args = [
            "--dwell-devconnect-account-connectors=-1.0",
            "--dwell-devconnect=-1.0",
            "--dwell-devconnect-insights=-2.0",
            "--dwell-security-insights=-3.0",
            "--dwell-artifacts-repo=-4.0",
            "--dwell-artifacts-pkg=-5.0",
            "--dwell-artifacts-vuln=-6.0",
            "--dwell-artifacts-deps=-7.0",
        ]
        cmd_neg = [
            sys.executable,
            str(AUTOPILOT_SCRIPT),
            "--dry-run",
            "--stage=2",
        ] + neg_args
        res_neg = subprocess.run(cmd_neg, cwd=str(REPO_ROOT), capture_output=True, text=True, check=False)
        assert res_neg.returncode == 0
        # All 8 showcase views plus latest image tag selection should be clamped to 0.0s
        dwell_count = res_neg.stdout.count("Dwell:    0.0s")
        assert dwell_count == 9, f"Expected 9 clamped 0.0s dwells, got {dwell_count}"

    def test_fast_pacing_subsecond_execution_across_showcase_views_and_release(self):
        """Validates that under --pace=fast, execution across all 8 Dev2Prod views, denial, and release

        executes in sub-second time without extraneous sleeps.
        """
        mock_controller = MagicMock()
        mock_controller.dry_run = False
        mock_controller.synchronize_completion.return_value = True

        auto = DemonstrationAutopilot(pace="fast", dry_run=False, auto_cleanup=False)
        auto.browser_controller = mock_controller
        auto.keystroke_engine.browser_controller = mock_controller

        # Stage 2 execution with fast pacing
        with patch.object(auto, "trigger_or_fetch_live_build") as mock_build:
            mock_build.return_value = {
                "id": "build-fast-1",
                "createTime": "2026-09-11T05:00:00Z",
                "duration": "42S",
                "status": "SUCCESS",
                "logUrl": "https://console.cloud.google.com/cloud-build/builds/build-fast-1",
            }
            start_s2 = time.perf_counter()
            with patch("sys.stdout", io.StringIO()):
                auto.stage_2_supply_chain_attestation()
            elapsed_s2 = time.perf_counter() - start_s2
            assert elapsed_s2 < 0.5, f"Stage 2 fast pacing took {elapsed_s2:.3f}s (expected < 0.5s)"

        # Stage 3 admission denial with fast pacing
        start_s3 = time.perf_counter()
        with patch("sys.stdout", io.StringIO()), patch("subprocess.run") as mock_sub:
            mock_sub.return_value = MagicMock(returncode=0, stdout="ALL 5 ALERTING & NOTIFICATION CHECKS PASSED")
            auto.stage_3_admission_denial()
        elapsed_s3 = time.perf_counter() - start_s3
        assert elapsed_s3 < 0.5, f"Stage 3 fast pacing took {elapsed_s3:.3f}s (expected < 0.5s)"

        # Stage 4 canary rollout and release with fast pacing
        with patch.object(auto, "trigger_or_fetch_live_rollout") as mock_rollout, \
             patch.object(auto, "coordinate_rollout_approval", return_value=True):
            mock_rollout.return_value = {
                "release_id": "rel-fast-1",
                "rollout_id": "rel-fast-1-to-prod",
            }
            start_s4 = time.perf_counter()
            with patch("sys.stdout", io.StringIO()), patch("subprocess.run") as mock_sub:
                mock_sub.return_value = MagicMock(returncode=0, stdout="AutoCloud Autonomous Rollout Review: ADVANCE")
                auto.stage_4_canary_rollout()
            elapsed_s4 = time.perf_counter() - start_s4
            assert elapsed_s4 < 0.5, f"Stage 4 fast pacing took {elapsed_s4:.3f}s (expected < 0.5s)"

    def test_terms_of_service_detection_ansi_escape_and_multiline_wrapping_resilience(self):
        """Validates that Terms of Service dialog detection succeeds when terminal text contains

        ANSI color/style escape codes and line breaks from narrow terminal wrapping.
        """
        ctrl = BrowserController(dry_run=False)
        mock_page = MagicMock()
        ctrl.pages = {1: mock_page}

        # Case 1: Terminal with embedded ANSI color sequences
        ansi_tos_text = (
            "\x1b[1;34mTerms\x1b[0m of Service & Data Use\n"
            "AI coding \x1b[33magents\x1b[0m are known to have certain security risks\n"
            "\x1b[32m[x] Yes, I agree\x1b[0m\n"
            "\x1b[7m[Done]\x1b[0m\n"
        )
        with patch.object(ctrl, "get_terminal_text", return_value=ansi_tos_text), \
             patch.object(ctrl, "focus_terminal", return_value=(True, "focused")), \
             patch.object(ctrl, "inject_keystroke_to_terminal", return_value=True) as mock_inject:
            detected = ctrl.detect_and_accept_terms_of_service(tab_id=1)
            assert detected is True
            mock_inject.assert_called_once_with("", tab_id=1, press_enter=True)

        # Case 2: Narrow terminal wrapping words across linebreaks
        wrapped_tos_text = (
            "-------------------------------------------\n"
            "  Terms of\n"
            "  Service & Data Use\n"
            "  AI coding agents are known\n"
            "  to have certain security risks\n"
            "  [x] Yes,\n"
            "  I agree\n"
            "  [Done]\n"
            "-------------------------------------------\n"
        )
        with patch.object(ctrl, "get_terminal_text", return_value=wrapped_tos_text), \
             patch.object(ctrl, "focus_terminal", return_value=(True, "focused")), \
             patch.object(ctrl, "inject_keystroke_to_terminal", return_value=True) as mock_inject:
            detected = ctrl.detect_and_accept_terms_of_service(tab_id=1)
            assert detected is True
            mock_inject.assert_called_once_with("", tab_id=1, press_enter=True)

        # Case 3: Clean terminal output without ToS markers returns False
        clean_text = "user@workstation:~/rficonductorv2$ ls -la\ntotal 32\ndrwxr-xr-x 4 user user 4096 Sep 11 05:00 ."
        with patch.object(ctrl, "get_terminal_text", return_value=clean_text), \
             patch.object(ctrl, "inject_keystroke_to_terminal") as mock_inject:
            detected = ctrl.detect_and_accept_terms_of_service(tab_id=1)
            assert detected is False
            mock_inject.assert_not_called()

    def test_antigravity_persistent_agreement_setup_integration(self, tmp_path):
        """Validates that autopilot.setup() invokes ensure_antigravity_persistent_agreement()."""
        auto = DemonstrationAutopilot(pace="rehearsal", dry_run=True, auto_cleanup=False)
        with patch("scripts.demo_autopilot.ensure_antigravity_persistent_agreement") as mock_ensure:
            auto.setup()
            mock_ensure.assert_called_once()

    def test_run_preflight_check_all_surfaces_passing(self):
        """Validates that run_preflight_check reports success when all 7 surfaces pass."""
        from scripts.demo_autopilot import run_preflight_check

        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.__enter__.return_value = mock_resp

        policy_happy = json.dumps({
            "bindings": [
                {"role": "roles/iam.securityReviewer", "members": ["user:test@example.com"]},
                {"role": "roles/securitycenter.assetsViewer", "members": ["user:test@example.com"]},
            ]
        })
        scc_happy = json.dumps({
            "name": "projects/105792947502/locations/global/securityCenterServices/ARTIFACT_GUARD",
            "effectiveEnablementState": "ENABLED",
        })

        def mock_subprocess_run(cmd, *args, **kwargs):
            if "projects" in cmd and "get-iam-policy" in cmd:
                return MagicMock(returncode=0, stdout=policy_happy)
            if "scc" in cmd and "manage" in cmd and "services" in cmd:
                return MagicMock(returncode=0, stdout=scc_happy)
            return MagicMock(returncode=0, stdout="{}")

        with patch("scripts.demo_autopilot.probe_cloud_workstation", return_value=(True, "running", {"state": "STATE_RUNNING"})), \
             patch("scripts.demo_autopilot.subprocess.run", side_effect=mock_subprocess_run), \
             patch("scripts.demo_autopilot.urllib.request.urlopen", return_value=mock_resp):
            ok, results = run_preflight_check(quiet=True)
            assert ok is True
            assert results["surface_1_workstation"]["status"] == "PASS"
            assert results["surface_2_supply_chain"]["status"] == "PASS"
            assert results["surface_3_binary_authorization"]["status"] == "PASS"
            assert results["surface_4_cloud_deploy"]["status"] == "PASS"
            assert results["surface_5_cloud_run"]["status"] == "PASS"
            assert results["surface_6_apphub_governance"]["status"] == "PASS"
            assert results["surface_7_security_governance"]["status"] == "PASS"
            assert results["iam_permissions"]["status"] == "PASS"
            assert results["artifact_guard"]["status"] == "PASS"

    def test_run_preflight_check_apphub_failure_blocks_readiness(self):
        """Validates that run_preflight_check fails when App Hub or Service Usage permissions are missing."""
        from scripts.demo_autopilot import run_preflight_check

        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.__enter__.return_value = mock_resp

        def mock_subprocess_run(cmd, *args, **kwargs):
            if "apphub" in cmd and "applications" in cmd and "list" in cmd:
                return MagicMock(returncode=1, stdout="")
            return MagicMock(returncode=0, stdout="{}")

        with patch("scripts.demo_autopilot.probe_cloud_workstation", return_value=(True, "running", {"state": "STATE_RUNNING"})), \
             patch("scripts.demo_autopilot.subprocess.run", side_effect=mock_subprocess_run), \
             patch("scripts.demo_autopilot.urllib.request.urlopen", return_value=mock_resp):
            ok, results = run_preflight_check(quiet=True)
            assert ok is False
            assert results["surface_6_apphub_governance"]["status"] == "FAIL"
            assert "guidance" in results["surface_6_apphub_governance"]
            assert "apphub.applications.list" in results["surface_6_apphub_governance"]["guidance"]

    def test_run_preflight_check_serviceusage_failure_blocks_readiness(self):
        """Validates that run_preflight_check fails when Service Usage query fails."""
        from scripts.demo_autopilot import run_preflight_check

        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.__enter__.return_value = mock_resp

        def mock_subprocess_run(cmd, *args, **kwargs):
            if "services" in cmd and "list" in cmd:
                return MagicMock(returncode=1, stdout="")
            return MagicMock(returncode=0, stdout="{}")

        with patch("scripts.demo_autopilot.probe_cloud_workstation", return_value=(True, "running", {"state": "STATE_RUNNING"})), \
             patch("scripts.demo_autopilot.subprocess.run", side_effect=mock_subprocess_run), \
             patch("scripts.demo_autopilot.urllib.request.urlopen", return_value=mock_resp):
            ok, results = run_preflight_check(quiet=True)
            assert ok is False
            assert results["surface_6_apphub_governance"]["status"] == "FAIL"
            assert "guidance" in results["surface_6_apphub_governance"]
            assert "serviceusage.services.list" in results["surface_6_apphub_governance"]["guidance"]

    def test_run_preflight_check_serviceusage_disabled_blocks_readiness(self):
        """Validates that run_preflight_check fails when apphub.googleapis.com is not enabled (empty list)."""
        from scripts.demo_autopilot import run_preflight_check

        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.__enter__.return_value = mock_resp

        def mock_subprocess_run(cmd, *args, **kwargs):
            if "services" in cmd and "list" in cmd:
                return MagicMock(returncode=0, stdout="[]\n")
            return MagicMock(returncode=0, stdout="{}")

        with patch("scripts.demo_autopilot.probe_cloud_workstation", return_value=(True, "running", {"state": "STATE_RUNNING"})), \
             patch("scripts.demo_autopilot.subprocess.run", side_effect=mock_subprocess_run), \
             patch("scripts.demo_autopilot.urllib.request.urlopen", return_value=mock_resp):
            ok, results = run_preflight_check(quiet=True)
            assert ok is False
            assert results["surface_6_apphub_governance"]["status"] == "FAIL"
            assert "guidance" in results["surface_6_apphub_governance"]
            assert "serviceusage.services.list" in results["surface_6_apphub_governance"]["guidance"]

    def test_run_preflight_check_serviceusage_whitespace_empty_list_blocks_readiness(self):
        """Validates that run_preflight_check fails when apphub.googleapis.com returns an empty list formatted with internal whitespace."""
        from scripts.demo_autopilot import run_preflight_check

        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.__enter__.return_value = mock_resp

        def mock_subprocess_run(cmd, *args, **kwargs):
            if "services" in cmd and "list" in cmd:
                return MagicMock(returncode=0, stdout="[\n  \n]\n")
            return MagicMock(returncode=0, stdout="{}")

        with patch("scripts.demo_autopilot.probe_cloud_workstation", return_value=(True, "running", {"state": "STATE_RUNNING"})), \
             patch("scripts.demo_autopilot.subprocess.run", side_effect=mock_subprocess_run), \
             patch("scripts.demo_autopilot.urllib.request.urlopen", return_value=mock_resp):
            ok, results = run_preflight_check(quiet=True)
            assert ok is False
            assert results["surface_6_apphub_governance"]["status"] == "FAIL"
            assert "guidance" in results["surface_6_apphub_governance"]
            assert "serviceusage.services.list" in results["surface_6_apphub_governance"]["guidance"]

    def test_run_preflight_check_workstation_stopped_warns_with_guidance(self):
        """Validates that run_preflight_check treats STATE_STOPPED as a non-fatal WARN with guidance."""
        from scripts.demo_autopilot import run_preflight_check

        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.__enter__.return_value = mock_resp

        policy_happy = json.dumps({
            "bindings": [
                {"role": "roles/iam.securityReviewer", "members": ["user:test@example.com"]},
                {"role": "roles/securitycenter.assetsViewer", "members": ["user:test@example.com"]},
            ]
        })
        scc_happy = json.dumps({
            "name": "projects/105792947502/locations/global/securityCenterServices/ARTIFACT_GUARD",
            "effectiveEnablementState": "ENABLED",
        })

        def mock_subprocess_run(cmd, *args, **kwargs):
            if "projects" in cmd and "get-iam-policy" in cmd:
                return MagicMock(returncode=0, stdout=policy_happy)
            if "scc" in cmd and "manage" in cmd and "services" in cmd:
                return MagicMock(returncode=0, stdout=scc_happy)
            return MagicMock(returncode=0, stdout="{}")

        with patch("scripts.demo_autopilot.probe_cloud_workstation", return_value=(False, "stopped", {"state": "STATE_STOPPED"})), \
             patch("scripts.demo_autopilot.subprocess.run", side_effect=mock_subprocess_run), \
             patch("scripts.demo_autopilot.urllib.request.urlopen", return_value=mock_resp):
            ok, results = run_preflight_check(quiet=True)
            assert ok is True
            assert results["surface_1_workstation"]["status"] == "WARN"
            assert "guidance" in results["surface_1_workstation"]
            assert "gcloud workstations start" in results["surface_1_workstation"]["guidance"]

    def test_run_preflight_check_critical_failure_blocks_readiness(self):
        """Validates that run_preflight_check returns False when a critical cloud surface fails."""
        from scripts.demo_autopilot import run_preflight_check

        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.__enter__.return_value = mock_resp

        # Simulate Cloud Deploy pipeline failure (returncode 1)
        def mock_subprocess_run(cmd, *args, **kwargs):
            if "deploy" in cmd and "delivery-pipelines" in cmd:
                return MagicMock(returncode=1, stdout="")
            return MagicMock(returncode=0, stdout="{}")

        with patch("scripts.demo_autopilot.probe_cloud_workstation", return_value=(True, "running", {"state": "STATE_RUNNING"})), \
             patch("scripts.demo_autopilot.subprocess.run", side_effect=mock_subprocess_run), \
             patch("scripts.demo_autopilot.urllib.request.urlopen", return_value=mock_resp):
            ok, results = run_preflight_check(quiet=True)
            assert ok is False
            assert results["surface_4_cloud_deploy"]["status"] == "FAIL"

    def test_run_preflight_check_developer_connect_failure_blocks_readiness(self):
        """Validates that run_preflight_check fails when Developer Connect Github-testing describe fails."""
        from scripts.demo_autopilot import run_preflight_check

        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.__enter__.return_value = mock_resp

        def mock_subprocess_run(cmd, *args, **kwargs):
            if "developer-connect" in cmd and "connections" in cmd and "describe" in cmd:
                return MagicMock(returncode=1, stdout="")
            return MagicMock(returncode=0, stdout="{}")

        with patch("scripts.demo_autopilot.probe_cloud_workstation", return_value=(True, "running", {"state": "STATE_RUNNING"})), \
             patch("scripts.demo_autopilot.subprocess.run", side_effect=mock_subprocess_run), \
             patch("scripts.demo_autopilot.urllib.request.urlopen", return_value=mock_resp):
            ok, results = run_preflight_check(quiet=True)
            assert ok is False
            assert results["surface_2_supply_chain"]["status"] == "FAIL"
            assert "Developer Connect 'Github-testing' describe failed" in results["surface_2_supply_chain"]["message"]

    def test_run_preflight_check_artifact_registry_failure_blocks_readiness(self):
        """Validates that run_preflight_check fails when Artifact Registry conductor-repo describe fails."""
        from scripts.demo_autopilot import run_preflight_check

        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.__enter__.return_value = mock_resp

        def mock_subprocess_run(cmd, *args, **kwargs):
            if "artifacts" in cmd and "repositories" in cmd and "describe" in cmd:
                return MagicMock(returncode=1, stdout="")
            return MagicMock(returncode=0, stdout="{}")

        with patch("scripts.demo_autopilot.probe_cloud_workstation", return_value=(True, "running", {"state": "STATE_RUNNING"})), \
             patch("scripts.demo_autopilot.subprocess.run", side_effect=mock_subprocess_run), \
             patch("scripts.demo_autopilot.urllib.request.urlopen", return_value=mock_resp):
            ok, results = run_preflight_check(quiet=True)
            assert ok is False
            assert results["surface_2_supply_chain"]["status"] == "FAIL"
            assert "Artifact Registry 'conductor-repo' describe failed" in results["surface_2_supply_chain"]["message"]

    def test_run_preflight_check_developer_connect_empty_stdout_blocks_readiness(self):
        """Validates that run_preflight_check fails when Developer Connect describe returns empty stdout."""
        from scripts.demo_autopilot import run_preflight_check

        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.__enter__.return_value = mock_resp

        def mock_subprocess_run(cmd, *args, **kwargs):
            if "developer-connect" in cmd and "connections" in cmd and "describe" in cmd:
                return MagicMock(returncode=0, stdout="")
            return MagicMock(returncode=0, stdout="{}")

        with patch("scripts.demo_autopilot.probe_cloud_workstation", return_value=(True, "running", {"state": "STATE_RUNNING"})), \
             patch("scripts.demo_autopilot.subprocess.run", side_effect=mock_subprocess_run), \
             patch("scripts.demo_autopilot.urllib.request.urlopen", return_value=mock_resp):
            ok, results = run_preflight_check(quiet=True)
            assert ok is False
            assert results["surface_2_supply_chain"]["status"] == "FAIL"
            assert "Developer Connect 'Github-testing' describe failed" in results["surface_2_supply_chain"]["message"]

    def test_run_preflight_check_artifact_registry_empty_stdout_blocks_readiness(self):
        """Validates that run_preflight_check fails when Artifact Registry describe returns empty stdout."""
        from scripts.demo_autopilot import run_preflight_check

        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.__enter__.return_value = mock_resp

        def mock_subprocess_run(cmd, *args, **kwargs):
            if "artifacts" in cmd and "repositories" in cmd and "describe" in cmd:
                return MagicMock(returncode=0, stdout="")
            return MagicMock(returncode=0, stdout="{}")

        with patch("scripts.demo_autopilot.probe_cloud_workstation", return_value=(True, "running", {"state": "STATE_RUNNING"})), \
             patch("scripts.demo_autopilot.subprocess.run", side_effect=mock_subprocess_run), \
             patch("scripts.demo_autopilot.urllib.request.urlopen", return_value=mock_resp):
            ok, results = run_preflight_check(quiet=True)
            assert ok is False
            assert results["surface_2_supply_chain"]["status"] == "FAIL"
            assert "Artifact Registry 'conductor-repo' describe failed" in results["surface_2_supply_chain"]["message"]

    def test_run_preflight_check_developer_connect_timeout_blocks_readiness(self):
        """Validates that run_preflight_check fails when Developer Connect describe times out."""
        from scripts.demo_autopilot import run_preflight_check

        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.__enter__.return_value = mock_resp

        def mock_subprocess_run(cmd, *args, **kwargs):
            if "developer-connect" in cmd and "connections" in cmd and "describe" in cmd:
                raise subprocess.TimeoutExpired(cmd=cmd, timeout=8.0)
            return MagicMock(returncode=0, stdout="{}")

        with patch("scripts.demo_autopilot.probe_cloud_workstation", return_value=(True, "running", {"state": "STATE_RUNNING"})), \
             patch("scripts.demo_autopilot.subprocess.run", side_effect=mock_subprocess_run), \
             patch("scripts.demo_autopilot.urllib.request.urlopen", return_value=mock_resp):
            ok, results = run_preflight_check(quiet=True)
            assert ok is False
            assert results["surface_2_supply_chain"]["status"] == "FAIL"
            assert "Developer Connect 'Github-testing' describe failed" in results["surface_2_supply_chain"]["message"]

    def test_run_preflight_check_artifact_registry_timeout_blocks_readiness(self):
        """Validates that run_preflight_check fails when Artifact Registry describe times out."""
        from scripts.demo_autopilot import run_preflight_check

        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.__enter__.return_value = mock_resp

        def mock_subprocess_run(cmd, *args, **kwargs):
            if "artifacts" in cmd and "repositories" in cmd and "describe" in cmd:
                raise subprocess.TimeoutExpired(cmd=cmd, timeout=8.0)
            return MagicMock(returncode=0, stdout="{}")

        with patch("scripts.demo_autopilot.probe_cloud_workstation", return_value=(True, "running", {"state": "STATE_RUNNING"})), \
             patch("scripts.demo_autopilot.subprocess.run", side_effect=mock_subprocess_run), \
             patch("scripts.demo_autopilot.urllib.request.urlopen", return_value=mock_resp):
            ok, results = run_preflight_check(quiet=True)
            assert ok is False
            assert results["surface_2_supply_chain"]["status"] == "FAIL"
            assert "Artifact Registry 'conductor-repo' describe failed" in results["surface_2_supply_chain"]["message"]

    def test_preflight_cli_flag_triggers_check(self):
        """Validates that passing --preflight executes run_preflight_check and exits cleanly."""
        res = subprocess.run(
            [sys.executable, "scripts/demo_autopilot.py", "--preflight"],
            capture_output=True,
            text=True,
            timeout=45.0,
        )
        assert res.returncode == 0
        assert "Nokia EBC Dev2Prod Pre-Flight Health Check" in res.stdout
        assert "Surface 1: Cloud Workstations" in res.stdout
        assert "Surface 2: Supply Chain Security" in res.stdout
        assert "Surface 3: Binary Authorization" in res.stdout
        assert "Surface 4: Cloud Deploy Canary Rollout" in res.stdout
        assert "Surface 5: Cloud Run Runtime Governance" in res.stdout
        assert "Surface 6: App Hub & Service Usage Governance" in res.stdout
        assert "Surface 7: Security Command Center & IAM Governance" in res.stdout
        assert "Pre-Flight Summary:" in res.stdout

    def test_teleprompter_cli_argument_parsing(self):
        """Validates that --teleprompter flag is parsed and passed to DemonstrationAutopilot."""
        # Test default is False
        auto_default = DemonstrationAutopilot(dry_run=True, auto_cleanup=False)
        assert auto_default.teleprompter is False

        # Test explicit True
        auto_true = DemonstrationAutopilot(dry_run=True, auto_cleanup=False, teleprompter=True)
        assert auto_true.teleprompter is True

        # Test CLI argument parsing via subprocess --help
        res = subprocess.run(
            [sys.executable, "scripts/demo_autopilot.py", "--help"],
            capture_output=True,
            text=True,
            timeout=10.0,
        )
        assert res.returncode == 0
        assert "--teleprompter" in res.stdout

    def test_teleprompter_card_formatting_structure(self):
        """Validates that format_teleprompter_card produces scannable visual containers."""
        card = TeleprompterCard(
            title="Sample Test View",
            what_to_say="Verbatim talking points for the presenter to say.",
            what_audience_sees="Proof point and visual anchor.",
            key_takeaway="Executive takeaway punchline.",
        )
        rendered = format_teleprompter_card(card, width=86, use_color=True)

        # Box drawing borders
        assert "╭" in rendered and "╮" in rendered
        assert "╰" in rendered and "╯" in rendered
        assert "│" in rendered and "─" in rendered
        assert "├" in rendered and "┤" in rendered

        # Distinct sections
        assert "✦ TELEPROMPTER · Sample Test View" in rendered
        assert "What to say:" in rendered
        assert "What the audience sees:" in rendered
        assert "Key takeaway:" in rendered

        # Content presence
        assert "Verbatim talking points for the presenter to say." in rendered
        assert "Proof point and visual anchor." in rendered
        assert "Executive takeaway punchline." in rendered

        # Test uncolored rendering
        uncolored = format_teleprompter_card(card, width=86, use_color=False)
        assert "\033[" not in uncolored
        assert "What to say:" in uncolored
        assert "What the audience sees:" in uncolored
        assert "Key takeaway:" in uncolored

    def test_teleprompter_card_registry_completeness(self):
        """Validates that TELEPROMPTER_CARDS contains all 5 stages and 8 showcase views."""
        required_stages = ["stage_1", "stage_2", "stage_3", "stage_4", "stage_5"]
        required_showcase = [f"showcase_{i}" for i in range(1, 9)]

        for key in required_stages + required_showcase:
            assert key in TELEPROMPTER_CARDS, f"Missing required card key: {key}"
            card = TELEPROMPTER_CARDS[key]
            assert isinstance(card, TeleprompterCard)
            assert card.title.strip()
            assert card.what_to_say.strip()
            assert card.what_audience_sees.strip()
            assert card.key_takeaway.strip()

        # Check aliases
        assert TELEPROMPTER_CARDS["stage_1_developer_inception"] == TELEPROMPTER_CARDS["stage_1"]
        assert TELEPROMPTER_CARDS["stage_2_supply_chain_attestation"] == TELEPROMPTER_CARDS["stage_2"]
        assert TELEPROMPTER_CARDS["showcase_developer_connect_account_connectors"] == TELEPROMPTER_CARDS["showcase_1"]
        assert TELEPROMPTER_CARDS["showcase_developer_connect"] == TELEPROMPTER_CARDS["showcase_2"]
        assert TELEPROMPTER_CARDS["showcase_dora_delivery_metrics"] == TELEPROMPTER_CARDS["showcase_3"]
        assert TELEPROMPTER_CARDS["showcase_cloud_build_security_insights"] == TELEPROMPTER_CARDS["showcase_4"]
        assert TELEPROMPTER_CARDS["showcase_artifact_registry_repo"] == TELEPROMPTER_CARDS["showcase_5"]
        assert TELEPROMPTER_CARDS["showcase_artifact_registry_package"] == TELEPROMPTER_CARDS["showcase_6"]
        assert TELEPROMPTER_CARDS["showcase_artifact_registry_package_dependencies"] == TELEPROMPTER_CARDS["showcase_7"]
        assert TELEPROMPTER_CARDS["showcase_artifact_registry_package_vulnerabilities"] == TELEPROMPTER_CARDS["showcase_8"]
        assert TELEPROMPTER_CARDS["stage_3_admission_denial"] == TELEPROMPTER_CARDS["stage_3"]
        assert TELEPROMPTER_CARDS["stage_4_canary_rollout"] == TELEPROMPTER_CARDS["stage_4"]
        assert TELEPROMPTER_CARDS["stage_5_runtime_governance"] == TELEPROMPTER_CARDS["stage_5"]

    def test_render_teleprompter_card_stream_output(self):
        """Validates that render_teleprompter_card outputs to specified stream."""
        buf = io.StringIO()
        render_teleprompter_card("stage_1", output_stream=buf)
        out = buf.getvalue()
        assert "✦ TELEPROMPTER · Stage 1: Developer Inception with Antigravity" in out
        assert "What to say:" in out
        assert "What the audience sees:" in out
        assert "Key takeaway:" in out

        # Direct card object
        buf2 = io.StringIO()
        card = TELEPROMPTER_CARDS["stage_2"]
        render_teleprompter_card(card, output_stream=buf2)
        out2 = buf2.getvalue()
        assert "✦ TELEPROMPTER · Stage 2: Supply Chain Security and Attestation" in out2

    def test_teleprompter_dry_run_renders_all_thirteen_cards(self):
        """Validates that running in teleprompter mode renders cards for all 5 stages and 8 views."""
        auto = DemonstrationAutopilot(
            pace="fast",
            dry_run=True,
            auto_cleanup=False,
            teleprompter=True,
        )

        buf = io.StringIO()
        with patch("sys.stdout", buf):
            auto.run()

        out = buf.getvalue()

        # All 5 stage cards
        assert "✦ TELEPROMPTER · Stage 1: Developer Inception with Antigravity" in out
        assert "✦ TELEPROMPTER · Stage 2: Supply Chain Security and Attestation" in out
        assert "✦ TELEPROMPTER · Stage 3: Admission Enforcement & Live Denial" in out
        assert "✦ TELEPROMPTER · Stage 4: Canary Rollout & Autonomous Review" in out
        assert "✦ TELEPROMPTER · Stage 5: Runtime Agent Governance" in out

        # All 8 showcase cards
        assert "✦ TELEPROMPTER · Dev2Prod Showcase 1/8: Developer Connect Account Connectors" in out
        assert "✦ TELEPROMPTER · Dev2Prod Showcase 2/8: Developer Connect Connections" in out
        assert "✦ TELEPROMPTER · Dev2Prod Showcase 3/8: Cloud Deploy DORA Metrics Scorecard" in out
        assert "✦ TELEPROMPTER · Dev2Prod Showcase 4/8: Cloud Build Security Insights" in out
        assert "✦ TELEPROMPTER · Dev2Prod Showcase 5/8: Artifact Registry Repository Summary" in out
        assert "✦ TELEPROMPTER · Dev2Prod Showcase 6/8: Artifact Registry Package Details" in out
        assert "✦ TELEPROMPTER · Dev2Prod Showcase 7/8: Artifact Registry Dependencies Tab" in out
        assert "✦ TELEPROMPTER · Dev2Prod Showcase 8/8: Artifact Registry Vulnerabilities Tab" in out

        # Total card count must be exactly 13
        assert out.count("✦ TELEPROMPTER") == 13
        assert out.count("What to say:") == 13
        assert out.count("What the audience sees:") == 13

    def test_running_without_teleprompter_preserves_standard_logging(self):
        """Validates that running without --teleprompter preserves standard console logging."""
        auto = DemonstrationAutopilot(
            pace="fast",
            dry_run=True,
            auto_cleanup=False,
            teleprompter=False,
        )

        buf = io.StringIO()
        with patch("sys.stdout", buf):
            auto.run()

        out = buf.getvalue()

        # No teleprompter cards or talking points
        assert "✦ TELEPROMPTER" not in out
        assert "What to say:" not in out
        assert "What the audience sees:" not in out

        # Standard banners are present
        assert "[Stage 1/5] Developer Inception with Antigravity" in out
        assert "[Stage 2/5] Supply Chain Security and Attestation" in out
        assert "[Stage 3/5] Admission Enforcement & Live Denial" in out
        assert "[Stage 4/5] Canary Rollout & Autonomous Review" in out
        assert "[Stage 5/5] Runtime Agent Governance" in out
        assert "[Dev2Prod Showcase 1/8] Developer Connect Account Connectors" in out

    def test_teleprompter_with_stage_filters(self):
        """Validates that teleprompter cards respect --stage filtering."""
        # Stage 1 filter: only stage 1 card rendered
        auto1 = DemonstrationAutopilot(pace="fast", dry_run=True, auto_cleanup=False, teleprompter=True)
        buf1 = io.StringIO()
        with patch("sys.stdout", buf1):
            auto1.run(stage=1)
        out1 = buf1.getvalue()
        assert out1.count("✦ TELEPROMPTER") == 1
        assert "✦ TELEPROMPTER · Stage 1: Developer Inception with Antigravity" in out1
        assert "✦ TELEPROMPTER · Stage 2" not in out1

        # Stage 2 filter: stage 2 card + 8 showcase view cards rendered (total 9)
        auto2 = DemonstrationAutopilot(pace="fast", dry_run=True, auto_cleanup=False, teleprompter=True)
        buf2 = io.StringIO()
        with patch("sys.stdout", buf2):
            auto2.run(stage=2)
        out2 = buf2.getvalue()
        assert out2.count("✦ TELEPROMPTER") == 9
        assert "✦ TELEPROMPTER · Stage 2: Supply Chain Security and Attestation" in out2
        assert "✦ TELEPROMPTER · Dev2Prod Showcase 1/8" in out2
        assert "✦ TELEPROMPTER · Dev2Prod Showcase 8/8" in out2
        assert "✦ TELEPROMPTER · Stage 1" not in out2
        assert "✦ TELEPROMPTER · Stage 3" not in out2

        # Stage 3 filter: only stage 3 card rendered
        auto3 = DemonstrationAutopilot(pace="fast", dry_run=True, auto_cleanup=False, teleprompter=True)
        buf3 = io.StringIO()
        with patch("sys.stdout", buf3):
            auto3.run(stage=3)
        out3 = buf3.getvalue()
        assert out3.count("✦ TELEPROMPTER") == 1
        assert "✦ TELEPROMPTER · Stage 3: Admission Enforcement & Live Denial" in out3

    def test_teleprompter_cli_subprocess_execution(self):
        """Validates CLI invocation of python3 scripts/demo_autopilot.py --dry-run --teleprompter."""
        res = subprocess.run(
            [sys.executable, "scripts/demo_autopilot.py", "--dry-run", "--teleprompter"],
            capture_output=True,
            text=True,
            timeout=30.0,
        )
        assert res.returncode == 0
        assert res.stdout.count("✦ TELEPROMPTER") == 13
        assert res.stdout.count("What to say:") == 13
        assert res.stdout.count("What the audience sees:") == 13
        assert "Stage 1: Developer Inception with Antigravity" in res.stdout
        assert "Dev2Prod Showcase 1/8: Developer Connect Account Connectors" in res.stdout
        assert "Dev2Prod Showcase 8/8: Artifact Registry Vulnerabilities Tab" in res.stdout
        assert "Stage 5: Runtime Agent Governance" in res.stdout

    def test_teleprompter_narrow_and_custom_terminal_widths(self):
        """Validates teleprompter card borders remain aligned across narrow and custom widths."""
        card = TELEPROMPTER_CARDS["stage_1"]

        # Test across extreme and standard widths
        for width in [18, 25, 30, 40, 50, 80, 86, 120]:
            rendered = format_teleprompter_card(card, width=width, use_color=False)
            lines = rendered.splitlines()
            expected_width = max(18, width)
            for idx, line in enumerate(lines):
                assert len(line) == expected_width, (
                    f"Line {idx} width mismatch at requested width {width}: "
                    f"expected {expected_width}, got {len(line)} ('{line}')"
                )
            assert lines[0].startswith("╭") and lines[0].endswith("╮")
            assert lines[-1].startswith("╰") and lines[-1].endswith("╯")

    def test_teleprompter_quote_preservation_and_empty_sections(self):
        """Validates internal quotes are preserved and empty section text is handled cleanly."""
        card = TeleprompterCard(
            title="Quote Test",
            what_to_say='The prober emitted "ADVANCE" status.',
            what_audience_sees="",
            key_takeaway="",
        )
        rendered = format_teleprompter_card(card, width=86, use_color=False)
        assert '"ADVANCE"' in rendered
        assert '   "The prober emitted "ADVANCE" status."' in rendered

        # Empty card test
        empty_card = TeleprompterCard(
            title="Empty Test",
            what_to_say="",
            what_audience_sees="",
            key_takeaway="",
        )
        empty_rendered = format_teleprompter_card(empty_card, width=86, use_color=False)
        assert "What to say:" in empty_rendered
        assert "What the audience sees:" in empty_rendered
        assert "Key takeaway:" in empty_rendered
        # Confirm all lines remain equal width
        for line in empty_rendered.splitlines():
            assert len(line) == 86

    def test_teleprompter_none_and_missing_key_resilience(self):
        """Validates format and render functions handle None and missing keys gracefully."""
        # format_teleprompter_card with None returns empty string
        assert format_teleprompter_card(None) == ""

        # render_teleprompter_card with None or unknown key does not raise
        buf = io.StringIO()
        render_teleprompter_card(None, output_stream=buf)
        assert buf.getvalue() == ""

        render_teleprompter_card("unknown_key_xyz", output_stream=buf)
        assert buf.getvalue() == ""

        # DemonstrationAutopilot.render_teleprompter_card handles None cleanly
        auto = DemonstrationAutopilot(pace="fast", dry_run=True, auto_cleanup=False, teleprompter=True)
        buf2 = io.StringIO()
        auto.render_teleprompter_card(None, output_stream=buf2)
        assert buf2.getvalue() == ""

        # Custom width passed to DemonstrationAutopilot.render_teleprompter_card
        buf3 = io.StringIO()
        auto.render_teleprompter_card("stage_1", width=50, output_stream=buf3)
        out3 = buf3.getvalue()
        assert "✦ TELEPROMPTER" in out3
        for line in out3.splitlines():
            clean_line = re.sub(r"\033\[[0-9;]*m", "", line)
            assert len(clean_line) == 50

    def test_teleprompter_card_with_none_and_non_string_fields(self):
        """Validates that TeleprompterCard with None and non-string fields formats safely."""
        card_none = TeleprompterCard(
            title=None,
            what_to_say=None,
            what_audience_sees=None,
            key_takeaway=None,
        )
        rendered_none = format_teleprompter_card(card_none, width=86, use_color=False)
        assert "✦ TELEPROMPTER" in rendered_none
        assert "What to say:" in rendered_none
        assert "What the audience sees:" in rendered_none
        assert "Key takeaway:" in rendered_none
        for line in rendered_none.splitlines():
            assert len(line) == 86

        # Non-string fields (integers, booleans, objects) format safely without AttributeError
        card_types = TeleprompterCard(
            title=123,
            what_to_say=456,
            what_audience_sees=True,
            key_takeaway=789,
        )
        rendered_types = format_teleprompter_card(card_types, width=86, use_color=False)
        assert "✦ TELEPROMPTER · 123" in rendered_types
        assert "456" in rendered_types
        assert "True" in rendered_types
        assert "789" in rendered_types
        for line in rendered_types.splitlines():
            assert len(line) == 86

    def test_teleprompter_quote_preservation_in_non_speech_and_speech(self):
        """Validates quotes are preserved in non-speech sections and speech with multiple quotes."""
        card = TeleprompterCard(
            title="Quote Preservation Test",
            what_to_say='"Option A" or "Option B" should be chosen.',
            what_audience_sees='"Chart A" and "Chart B"',
            key_takeaway='"Zero CVEs" threshold met.',
        )
        rendered = format_teleprompter_card(card, width=86, use_color=False)
        assert '"Option A"' in rendered
        assert '"Option B"' in rendered
        assert '"Chart A" and "Chart B"' in rendered
        assert '"Zero CVEs" threshold met.' in rendered

        # Single outer-quoted speech should strip outer quotes to prevent double-quotes
        enclosed_card = TeleprompterCard(
            title="Enclosed Speech Test",
            what_to_say='"To support 40,000 engineers securely, code inside Cloud Workstations."',
            what_audience_sees="Visual anchor",
            key_takeaway="Takeaway",
        )
        enclosed_rendered = format_teleprompter_card(enclosed_card, width=86, use_color=False)
        assert '""' not in enclosed_rendered
        assert '   "To support 40,000 engineers securely, code inside Cloud Workstations."' in enclosed_rendered

        # Outer-quoted speech with internal quotes should strip outer quotes without duplicating
        nested_quote_card = TeleprompterCard(
            title="Nested Quotes Test",
            what_to_say='"We enforce the "Zero CVE" policy across all images."',
            what_audience_sees='"Proof 1" and "Proof 2"',
            key_takeaway='"Zero CVEs" verified.',
        )
        nested_rendered = format_teleprompter_card(nested_quote_card, width=86, use_color=False)
        assert '""' not in nested_rendered
        assert '   "We enforce the "Zero CVE" policy across all images."' in nested_rendered

        # Smart quotes are stripped and normalized cleanly
        smart_quote_card = TeleprompterCard(
            title="Smart Quotes Test",
            what_to_say='“Smart quotes in spoken narrative.”',
            what_audience_sees="Visual",
            key_takeaway="Takeaway",
        )
        smart_rendered = format_teleprompter_card(smart_quote_card, width=86, use_color=False)
        assert '   "Smart quotes in spoken narrative."' in smart_rendered

    def test_teleprompter_multiline_and_bullet_points(self):
        """Validates explicit line breaks and bullet points are preserved across lines."""
        card = TeleprompterCard(
            title="Multiline Test",
            what_to_say="Paragraph 1.\n\nParagraph 2.",
            what_audience_sees="• Syft SPDX SBOM\n• Signed SLSA Level 3\n• Vulnerability scans",
            key_takeaway="Takeaway line 1\nTakeaway line 2",
        )
        rendered = format_teleprompter_card(card, width=86, use_color=False)
        assert "• Syft SPDX SBOM" in rendered
        assert "• Signed SLSA Level 3" in rendered
        assert "• Vulnerability scans" in rendered
        assert "Paragraph 1." in rendered
        assert "Paragraph 2." in rendered
        for line in rendered.splitlines():
            assert len(line) == 86

    def test_teleprompter_integer_and_string_stage_lookup(self):
        """Validates numeric (int and str) stage keys and aliases resolve correctly."""
        for idx in range(1, 6):
            assert idx in TELEPROMPTER_CARDS
            assert str(idx) in TELEPROMPTER_CARDS
            assert f"stage{idx}" in TELEPROMPTER_CARDS
            assert TELEPROMPTER_CARDS[idx] == TELEPROMPTER_CARDS[f"stage_{idx}"]
            assert TELEPROMPTER_CARDS[str(idx)] == TELEPROMPTER_CARDS[f"stage_{idx}"]

        # Showcase aliases
        for sc in range(1, 9):
            assert f"showcase{sc}" in TELEPROMPTER_CARDS
            assert f"view_{sc}" in TELEPROMPTER_CARDS
            assert f"view{sc}" in TELEPROMPTER_CARDS

        # Integer stage lookup
        buf = io.StringIO()
        render_teleprompter_card(1, output_stream=buf, use_color=False)
        assert "✦ TELEPROMPTER · Stage 1: Developer Inception with Antigravity" in buf.getvalue()

        # String stage lookup
        buf_str = io.StringIO()
        render_teleprompter_card("1", output_stream=buf_str, use_color=False)
        assert "✦ TELEPROMPTER · Stage 1: Developer Inception with Antigravity" in buf_str.getvalue()

        auto = DemonstrationAutopilot(pace="fast", dry_run=True, auto_cleanup=False, teleprompter=True)
        buf2 = io.StringIO()
        auto.render_teleprompter_card(2, output_stream=buf2)
        assert "✦ TELEPROMPTER · Stage 2: Supply Chain Security and Attestation" in buf2.getvalue()

        buf2_str = io.StringIO()
        auto.render_teleprompter_card("2", output_stream=buf2_str)
        assert "✦ TELEPROMPTER · Stage 2: Supply Chain Security and Attestation" in buf2_str.getvalue()

        # Invalid types or out-of-range keys do not crash
        buf3 = io.StringIO()
        render_teleprompter_card(99, output_stream=buf3)
        render_teleprompter_card(object(), output_stream=buf3)
        assert buf3.getvalue() == ""

    def test_teleprompter_width_type_resilience(self):
        """Validates format_teleprompter_card safely handles None, float, string, inf, and invalid values."""
        card = TELEPROMPTER_CARDS["stage_1"]

        # width=None defaults to 86
        out_none = format_teleprompter_card(card, width=None, use_color=False)
        for line in out_none.splitlines():
            assert len(line) == 86

        # float width is converted to int
        out_float = format_teleprompter_card(card, width=50.0, use_color=False)
        for line in out_float.splitlines():
            assert len(line) == 50

        # string numeric width is converted to int
        out_str = format_teleprompter_card(card, width="60", use_color=False)
        for line in out_str.splitlines():
            assert len(line) == 60

        # invalid width string falls back to 86
        out_invalid = format_teleprompter_card(card, width="invalid", use_color=False)
        for line in out_invalid.splitlines():
            assert len(line) == 86

        # float('inf'), float('-inf'), float('nan') fall back to 86
        out_inf = format_teleprompter_card(card, width=float("inf"), use_color=False)
        for line in out_inf.splitlines():
            assert len(line) == 86

        out_neginf = format_teleprompter_card(card, width=float("-inf"), use_color=False)
        for line in out_neginf.splitlines():
            assert len(line) == 86

        out_nan = format_teleprompter_card(card, width=float("nan"), use_color=False)
        for line in out_nan.splitlines():
            assert len(line) == 86

        # non-positive widths fall back to 86
        out_zero = format_teleprompter_card(card, width=0, use_color=False)
        for line in out_zero.splitlines():
            assert len(line) == 86

        out_neg = format_teleprompter_card(card, width=-10, use_color=False)
        for line in out_neg.splitlines():
            assert len(line) == 86

    def test_cleanup_on_exit_preserves_active_and_approved_rollouts(self):
        """Validates that automatic exit cleanup preserves active, approved, and in-flight rollouts."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=True)
        auto.created_rollout = True
        auto.active_rollout_id = "test-rollout-canary-0001"
        auto.active_release_id = "test-rel-001"
        auto.created_seed = True
        auto.created_git_commit = True

        commands_run = []

        def mock_subprocess(cmd, **kwargs):
            commands_run.append(list(cmd) if isinstance(cmd, (list, tuple)) else str(cmd))
            m = MagicMock()
            m.returncode = 0
            if isinstance(cmd, (list, tuple)) and "releases" in cmd and "list" in cmd:
                m.stdout = '[{"name": "projects/p/locations/r/deliveryPipelines/pl/releases/test-rel-001"}]'
            elif isinstance(cmd, (list, tuple)) and "rollouts" in cmd and "list" in cmd:
                m.stdout = (
                    '[{"name": "projects/p/.../releases/test-rel-001/rollouts/test-rollout-canary-0001", "state": "IN_PROGRESS"}, '
                    '{"name": "projects/p/.../releases/test-rel-001/rollouts/test-rollout-prod-0002", "state": "APPROVAL_REJECTED"}]'
                )
            elif isinstance(cmd, (list, tuple)) and "rollouts" in cmd and "cancel" in cmd:
                m.stdout = "Cancelled"
            else:
                m.stdout = ""
            return m

        with patch("subprocess.run", side_effect=mock_subprocess):
            auto.cleanup_on_exit()

        cancel_calls = [c for c in commands_run if isinstance(c, list) and "cancel" in c]
        assert len(cancel_calls) == 0, f"Expected no rollouts cancel calls on exit cleanup, got: {cancel_calls}"
        assert auto.active_rollout_id == "test-rollout-canary-0001"
        assert auto.created_rollout is True
        assert auto.active_release_id == "test-rel-001"

    def test_revert_state_explicit_cancels_pending_rollouts(self):
        """Validates that explicit revert cancels pending demonstration rollouts."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)
        auto.created_rollout = True
        auto.active_rollout_id = "pending-ro-99"
        auto.active_release_id = "pending-rel-99"

        commands_run = []

        def mock_subprocess(cmd, **kwargs):
            commands_run.append(list(cmd) if isinstance(cmd, (list, tuple)) else str(cmd))
            m = MagicMock()
            m.returncode = 0
            if isinstance(cmd, (list, tuple)) and "releases" in cmd and "list" in cmd:
                m.stdout = '[{"name": "projects/p/locations/r/deliveryPipelines/pl/releases/pending-rel-99"}]'
            elif isinstance(cmd, (list, tuple)) and "rollouts" in cmd and "list" in cmd:
                m.stdout = (
                    '[{"name": "projects/p/.../releases/pending-rel-99/rollouts/pending-ro-99", "state": "IN_PROGRESS"}, '
                    '{"name": "projects/p/.../releases/pending-rel-99/rollouts/completed-ro-01", "state": "SUCCEEDED"}]'
                )
            elif isinstance(cmd, (list, tuple)) and "rollouts" in cmd and "cancel" in cmd:
                m.stdout = "Cancelled"
            else:
                m.stdout = ""
            return m

        with patch("subprocess.run", side_effect=mock_subprocess):
            auto.revert_state(quiet=True, cancel_rollouts=True)

        cancel_calls = [c for c in commands_run if isinstance(c, list) and "cancel" in c]
        assert len(cancel_calls) == 1, f"Expected exactly 1 cancel call, got: {cancel_calls}"
        assert "pending-ro-99" in cancel_calls[0]
        assert auto.active_rollout_id is None
        assert auto.created_rollout is False
        assert auto.active_release_id is None

    def test_revert_state_cancel_rollouts_false_preserves_rollouts(self):
        """Validates that revert_state with cancel_rollouts=False preserves rollouts."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)
        auto.created_rollout = True
        auto.active_rollout_id = "preserve-ro-01"
        auto.active_release_id = "preserve-rel-01"

        commands_run = []

        def mock_subprocess(cmd, **kwargs):
            commands_run.append(list(cmd) if isinstance(cmd, (list, tuple)) else str(cmd))
            m = MagicMock()
            m.returncode = 0
            return m

        with patch("subprocess.run", side_effect=mock_subprocess):
            auto.revert_state(quiet=True, cancel_rollouts=False)

        cancel_calls = [c for c in commands_run if isinstance(c, list) and "cancel" in c]
        assert len(cancel_calls) == 0
        assert auto.active_rollout_id == "preserve-ro-01"
        assert auto.created_rollout is True
        assert auto.active_release_id == "preserve-rel-01"

    def test_cli_revert_invokes_revert_state_with_cancel_rollouts(self):
        """Validates that CLI --revert flag invokes revert_state with cancel_rollouts=True."""
        with patch("scripts.demo_autopilot.DemonstrationAutopilot.revert_state") as mock_revert, \
             patch("scripts.demo_autopilot.DemonstrationAutopilot.cleanup_on_exit") as mock_cleanup, \
             patch("sys.argv", ["demo_autopilot.py", "--revert"]):
            main()
            mock_revert.assert_called_once_with(quiet=False, cancel_rollouts=True)
            mock_cleanup.assert_not_called()

    def test_cli_normal_exit_invokes_cleanup_preserving_rollouts(self):
        """Validates that CLI normal demonstration run exits with cleanup preserving rollouts."""
        with patch("scripts.demo_autopilot.DemonstrationAutopilot.setup"), \
             patch("scripts.demo_autopilot.DemonstrationAutopilot.run"), \
             patch("scripts.demo_autopilot.validate_environment", return_value=(True, [])), \
             patch.object(DemonstrationAutopilot, "cleanup_on_exit", autospec=True) as mock_cleanup, \
             patch("sys.argv", ["demo_autopilot.py", "--dry-run"]):
            main()
            mock_cleanup.assert_called_once()

    def test_workflows_dry_run_pace_and_teleprompter_unaffected(self):
        """Validates that --dry-run, --pace, and --teleprompter workflows remain unaffected."""
        for pace in ("recording", "rehearsal", "fast"):
            auto = DemonstrationAutopilot(
                dry_run=True,
                pace=pace,
                teleprompter=True,
                auto_cleanup=True,
            )
            assert auto.dry_run is True
            assert auto.pace_name == pace
            assert auto.teleprompter is True
            assert auto.created_rollout is False

            # Cleanup on dry run should execute cleanly without errors
            auto.cleanup_on_exit()
            assert auto._cleaned_up is True

    def test_stage_1_pre_inception_cleanup_preserves_rollouts(self):
        """Validates that Stage 1 unseeded dataset check preserves active rollouts."""
        auto = DemonstrationAutopilot(dry_run=True, auto_cleanup=False)
        mock_controller = MagicMock()
        mock_controller.dry_run = True
        auto.browser_controller = mock_controller
        auto.keystroke_engine.browser_controller = mock_controller
        auto.active_rollout_id = "stage1-preserved-ro-01"
        auto.active_release_id = "stage1-preserved-rel-01"
        auto.created_rollout = True

        commands_run = []

        def mock_subprocess(cmd, **kwargs):
            commands_run.append(list(cmd) if isinstance(cmd, (list, tuple)) else str(cmd))
            m = MagicMock()
            m.returncode = 0
            m.stdout = ""
            return m

        dirty_dataset = json.dumps({"scenarios": [{"scenario_id": "SCENARIO-013"}]})
        with patch("subprocess.run", side_effect=mock_subprocess), \
             patch("pathlib.Path.exists", return_value=True), \
             patch("builtins.open", mock_open(read_data=dirty_dataset)), \
             patch.object(auto, "revert_state", wraps=auto.revert_state) as spy_revert:
            auto.stage_1_developer_inception()
            spy_revert.assert_called_with(quiet=True, cancel_rollouts=False)

        cancel_calls = [c for c in commands_run if isinstance(c, list) and "cancel" in c]
        assert len(cancel_calls) == 0
        assert auto.active_rollout_id == "stage1-preserved-ro-01"
        assert auto.created_rollout is True

    def test_revert_state_normalizes_enum_and_case_states(self):
        """Validates that rollout state normalization filters completed, aborted, and skipped states."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)

        commands_run = []

        def mock_gcloud(cmd, **kwargs):
            commands_run.append(list(cmd) if isinstance(cmd, (list, tuple)) else str(cmd))
            m = MagicMock()
            m.returncode = 0
            if "releases" in cmd and "list" in cmd:
                m.stdout = '[{"name": "projects/p/locations/r/deliveryPipelines/pl/releases/rel-norm"}]'
            elif "rollouts" in cmd and "list" in cmd:
                m.stdout = json.dumps([
                    {"name": "projects/p/.../releases/rel-norm/rollouts/ro-succeeded-prefix", "state": "STATE_SUCCEEDED"},
                    {"name": "projects/p/.../releases/rel-norm/rollouts/ro-failed-prefix", "state": "STATE_FAILED"},
                    {"name": "projects/p/.../releases/rel-norm/rollouts/ro-cancelled-prefix", "state": "STATE_CANCELLED"},
                    {"name": "projects/p/.../releases/rel-norm/rollouts/ro-rejected-prefix", "state": "STATE_APPROVAL_REJECTED"},
                    {"name": "projects/p/.../releases/rel-norm/rollouts/ro-cancelling", "state": "CANCELLING"},
                    {"name": "projects/p/.../releases/rel-norm/rollouts/ro-aborted", "state": "STATE_ABORTED"},
                    {"name": "projects/p/.../releases/rel-norm/rollouts/ro-skipped", "state": "SKIPPED"},
                    {"name": "projects/p/.../releases/rel-norm/rollouts/ro-succeeded-lower", "state": "succeeded"},
                    {"name": "projects/p/.../releases/rel-norm/rollouts/ro-pending-active", "state": "STATE_IN_PROGRESS"},
                ])
            elif "rollouts" in cmd and "cancel" in cmd:
                m.stdout = "Cancelled"
            else:
                m.stdout = ""
            return m

        with patch("subprocess.run", side_effect=mock_gcloud):
            auto.revert_state(quiet=True, cancel_rollouts=True)

        cancel_calls = [c for c in commands_run if isinstance(c, list) and "cancel" in c]
        assert len(cancel_calls) == 1
        assert "ro-pending-active" in cancel_calls[0]

    def test_revert_state_rollout_cancel_timeout_resilience(self):
        """Validates that a timeout during rollout cancellation does not abort remaining cancels."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)

        commands_run = []

        def mock_gcloud(cmd, **kwargs):
            commands_run.append(list(cmd) if isinstance(cmd, (list, tuple)) else str(cmd))
            m = MagicMock()
            m.returncode = 0
            if "releases" in cmd and "list" in cmd:
                m.stdout = '[{"name": "projects/p/locations/r/deliveryPipelines/pl/releases/rel-timeout"}]'
            elif "rollouts" in cmd and "list" in cmd:
                m.stdout = json.dumps([
                    {"name": "projects/p/.../releases/rel-timeout/rollouts/ro-timeout-1", "state": "IN_PROGRESS"},
                    {"name": "projects/p/.../releases/rel-timeout/rollouts/ro-success-2", "state": "PENDING_APPROVAL"},
                ])
            elif "rollouts" in cmd and "cancel" in cmd:
                if "ro-timeout-1" in cmd:
                    raise subprocess.TimeoutExpired(cmd=cmd, timeout=30.0)
                m.stdout = "Cancelled"
            else:
                m.stdout = ""
            return m

        with patch("subprocess.run", side_effect=mock_gcloud):
            auto.revert_state(quiet=False, cancel_rollouts=True)

        cancel_calls = [c for c in commands_run if isinstance(c, list) and "cancel" in c]
        assert len(cancel_calls) == 2
        assert "ro-timeout-1" in cancel_calls[0]
        assert "ro-success-2" in cancel_calls[1]

    def test_cli_revert_forwards_project_region_customer_and_release_id(self):
        """Validates CLI revert forwards project, region, customer, and release arguments."""
        with patch("scripts.demo_autopilot.DemonstrationAutopilot.__init__", return_value=None) as mock_init, \
             patch("scripts.demo_autopilot.DemonstrationAutopilot.revert_state") as mock_revert, \
             patch("sys.argv", [
                 "demo_autopilot.py",
                 "--revert",
                 "--project-id=test-project-custom",
                 "--region=europe-west1",
                 "--customer=bmw",
                 "--release-id=test-rel-custom-001",
             ]):
            main()
            mock_init.assert_called_once()
            _, kwargs = mock_init.call_args
            assert kwargs.get("project_id") == "test-project-custom"
            assert kwargs.get("region") == "europe-west1"
            assert kwargs.get("customer") == "bmw"
            assert kwargs.get("release_id") == "test-rel-custom-001"
            mock_revert.assert_called_once_with(quiet=False, cancel_rollouts=True)

    def test_revert_state_includes_active_release_id_when_omitted_or_failed_in_list(self):
        """Validates revert_state includes active release even when release list fails."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)
        auto.active_release_id = "rel-target-explicit"

        commands_run = []

        def mock_gcloud(cmd, **kwargs):
            commands_run.append(list(cmd) if isinstance(cmd, (list, tuple)) else str(cmd))
            m = MagicMock()
            if "releases" in cmd and "list" in cmd:
                # Simulate release list failure
                m.returncode = 1
                m.stdout = ""
                m.stderr = "Error listing releases"
            elif "rollouts" in cmd and "list" in cmd:
                m.returncode = 0
                m.stdout = json.dumps([
                    {"name": "projects/p/.../releases/rel-target-explicit/rollouts/ro-explicit-1", "state": "IN_PROGRESS"},
                ])
            elif "rollouts" in cmd and "cancel" in cmd:
                m.returncode = 0
                m.stdout = "Cancelled"
            else:
                m.returncode = 0
                m.stdout = ""
            return m

        with patch("subprocess.run", side_effect=mock_gcloud):
            auto.revert_state(quiet=False, cancel_rollouts=True)

        cancel_calls = [c for c in commands_run if isinstance(c, list) and "cancel" in c]
        assert len(cancel_calls) == 1
        assert "ro-explicit-1" in cancel_calls[0]
        assert "--release=rel-target-explicit" in cancel_calls[0]

    def test_revert_state_fallback_cancels_active_rollout_on_query_failure(self):
        """Validates fallback cancellation of active rollout when rollout list fails."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)
        auto.active_release_id = "rel-fallback"
        auto.active_rollout_id = "ro-fallback-active"

        commands_run = []

        def mock_gcloud(cmd, **kwargs):
            commands_run.append(list(cmd) if isinstance(cmd, (list, tuple)) else str(cmd))
            m = MagicMock()
            if "releases" in cmd and "list" in cmd:
                m.returncode = 0
                m.stdout = json.dumps([{"name": "projects/p/.../releases/rel-fallback"}])
            elif "rollouts" in cmd and "list" in cmd:
                # Rollout list query fails
                m.returncode = 1
                m.stdout = ""
                m.stderr = "Rollout list failed"
            elif "rollouts" in cmd and "cancel" in cmd:
                m.returncode = 0
                m.stdout = "Cancelled"
            else:
                m.returncode = 0
                m.stdout = ""
            return m

        with patch("subprocess.run", side_effect=mock_gcloud):
            auto.revert_state(quiet=False, cancel_rollouts=True)

        cancel_calls = [c for c in commands_run if isinstance(c, list) and "cancel" in c]
        assert len(cancel_calls) == 1
        assert "ro-fallback-active" in cancel_calls[0]
        assert "--release=rel-fallback" in cancel_calls[0]

    def test_revert_state_generic_exception_resilience(self):
        """Validates generic exceptions during rollout cancellation do not abort loop."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)

        commands_run = []

        def mock_gcloud(cmd, **kwargs):
            commands_run.append(list(cmd) if isinstance(cmd, (list, tuple)) else str(cmd))
            m = MagicMock()
            m.returncode = 0
            if "releases" in cmd and "list" in cmd:
                m.stdout = '[{"name": "projects/p/locations/r/deliveryPipelines/pl/releases/rel-err"}]'
            elif "rollouts" in cmd and "list" in cmd:
                m.stdout = json.dumps([
                    {"name": "projects/p/.../releases/rel-err/rollouts/ro-err-1", "state": "IN_PROGRESS"},
                    {"name": "projects/p/.../releases/rel-err/rollouts/ro-err-2", "state": "PENDING_APPROVAL"},
                ])
            elif "rollouts" in cmd and "cancel" in cmd:
                if "ro-err-1" in cmd:
                    raise OSError("Simulated process pipe failure")
                m.stdout = "Cancelled"
            else:
                m.stdout = ""
            return m

        with patch("subprocess.run", side_effect=mock_gcloud):
            auto.revert_state(quiet=False, cancel_rollouts=True)

        cancel_calls = [c for c in commands_run if isinstance(c, list) and "cancel" in c]
        assert len(cancel_calls) == 2
        assert "ro-err-1" in cancel_calls[0]
        assert "ro-err-2" in cancel_calls[1]

    def test_sig_handler_graceful_exit_preserves_active_rollouts(self):
        """Validates termination signal handler preserves active rollouts during exit cleanup."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=True)
        auto.created_rollout = True
        auto.active_rollout_id = "active-canary-sig"
        auto.active_release_id = "active-rel-sig"

        commands_run = []

        def mock_subprocess(cmd, **kwargs):
            commands_run.append(list(cmd) if isinstance(cmd, (list, tuple)) else str(cmd))
            m = MagicMock()
            m.returncode = 0
            m.stdout = ""
            return m

        with patch("subprocess.run", side_effect=mock_subprocess), \
             pytest.raises(SystemExit) as exc_info:
            auto._sig_handler(signal.SIGINT, None)

        assert exc_info.value.code == 128 + signal.SIGINT
        cancel_calls = [c for c in commands_run if isinstance(c, list) and "cancel" in c]
        assert len(cancel_calls) == 0, f"Expected no rollout cancel calls on signal exit, got {cancel_calls}"
        assert auto.active_rollout_id == "active-canary-sig"
        assert auto.created_rollout is True
        assert auto.active_release_id == "active-rel-sig"

    def test_revert_state_handles_malformed_release_json_and_processes_active_release(self):
        """Validates that malformed release JSON does not prevent active release cancellation."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)
        auto.active_release_id = "rel-malformed-test"

        commands_run = []

        def mock_gcloud(cmd, **kwargs):
            commands_run.append(list(cmd) if isinstance(cmd, (list, tuple)) else str(cmd))
            m = MagicMock()
            m.returncode = 0
            if "releases" in cmd and "list" in cmd:
                m.stdout = "WARNING: non-json prefix\n{invalid json"
            elif "rollouts" in cmd and "list" in cmd:
                m.stdout = json.dumps([
                    {"name": "projects/p/.../releases/rel-malformed-test/rollouts/ro-active-1", "state": "IN_PROGRESS"},
                ])
            elif "rollouts" in cmd and "cancel" in cmd:
                m.stdout = "Cancelled"
            else:
                m.stdout = ""
            return m

        with patch("subprocess.run", side_effect=mock_gcloud):
            auto.revert_state(quiet=False, cancel_rollouts=True)

        cancel_calls = [c for c in commands_run if isinstance(c, list) and "cancel" in c]
        assert len(cancel_calls) == 1
        assert "ro-active-1" in cancel_calls[0]
        assert "--release=rel-malformed-test" in cancel_calls[0]

    def test_revert_state_handles_malformed_rollout_json_and_continues_loop(self):
        """Validates that malformed rollout JSON on one release does not abort subsequent releases."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)
        auto.active_release_id = "rel-first"
        auto.active_rollout_id = "ro-fallback-first"

        commands_run = []

        def mock_gcloud(cmd, **kwargs):
            commands_run.append(list(cmd) if isinstance(cmd, (list, tuple)) else str(cmd))
            m = MagicMock()
            m.returncode = 0
            if "releases" in cmd and "list" in cmd:
                m.stdout = json.dumps([
                    {"name": "projects/p/.../releases/rel-first"},
                    {"name": "projects/p/.../releases/rel-second"},
                ])
            elif "rollouts" in cmd and "list" in cmd:
                if "--release=rel-first" in cmd:
                    m.stdout = "{malformed json"
                else:
                    m.stdout = json.dumps([
                        {"name": "projects/p/.../releases/rel-second/rollouts/ro-second-1", "state": "IN_PROGRESS"},
                    ])
            elif "rollouts" in cmd and "cancel" in cmd:
                m.stdout = "Cancelled"
            else:
                m.stdout = ""
            return m

        with patch("subprocess.run", side_effect=mock_gcloud):
            auto.revert_state(quiet=False, cancel_rollouts=True)

        cancel_calls = [c for c in commands_run if isinstance(c, list) and "cancel" in c]
        assert len(cancel_calls) == 2
        assert "ro-fallback-first" in cancel_calls[0]
        assert "ro-second-1" in cancel_calls[1]

    def test_revert_state_normalizes_full_resource_paths_for_releases_and_rollouts(self):
        """Validates that full resource paths are normalized to short identifiers during cancellation."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)
        auto.active_release_id = (
            "projects/my-proj/locations/us-central1/deliveryPipelines/conductor-v3-pipeline/releases/rel-custom-full"
        )
        auto.active_rollout_id = (
            "projects/my-proj/locations/us-central1/deliveryPipelines/conductor-v3-pipeline/releases/rel-custom-full/rollouts/ro-custom-full"
        )

        commands_run = []

        def mock_gcloud(cmd, **kwargs):
            commands_run.append(list(cmd) if isinstance(cmd, (list, tuple)) else str(cmd))
            m = MagicMock()
            m.returncode = 0
            if "releases" in cmd and "list" in cmd:
                m.stdout = "[]"
            elif "rollouts" in cmd and "list" in cmd:
                m.returncode = 1
                m.stdout = ""
                m.stderr = "Query failure"
            elif "rollouts" in cmd and "cancel" in cmd:
                m.stdout = "Cancelled"
            else:
                m.stdout = ""
            return m

        with patch("subprocess.run", side_effect=mock_gcloud):
            auto.revert_state(quiet=False, cancel_rollouts=True)

        cancel_calls = [c for c in commands_run if isinstance(c, list) and "cancel" in c]
        assert len(cancel_calls) == 1
        assert "ro-custom-full" in cancel_calls[0]
        assert "--release=rel-custom-full" in cancel_calls[0]

    def test_cleanup_on_exit_preserves_tab_3_url_and_does_not_navigate_browser(self):
        """Validates that exit cleanup preserves Tab 3 URL and skips browser navigation."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=True)
        auto.created_rollout = True
        auto.active_release_id = "rel-live-active"
        auto.active_rollout_id = "ro-live-canary"
        custom_release_url = (
            f"https://console.cloud.google.com/deploy/delivery-pipelines/{auto.region}/"
            f"conductor-v3-pipeline/releases/rel-live-active?project={auto.project_id}"
        )
        auto.tabs[3].url = custom_release_url

        mock_page_2 = MagicMock()
        mock_page_3 = MagicMock()
        auto.browser_controller.pages = {2: mock_page_2, 3: mock_page_3}

        def mock_subprocess(cmd, **kwargs):
            m = MagicMock()
            m.returncode = 0
            m.stdout = ""
            return m

        with patch("subprocess.run", side_effect=mock_subprocess):
            auto.cleanup_on_exit()

        assert auto.tabs[3].url == custom_release_url
        assert auto.active_release_id == "rel-live-active"
        assert auto.active_rollout_id == "ro-live-canary"
        assert auto.created_rollout is True
        mock_page_3.goto.assert_not_called()
        mock_page_2.goto.assert_not_called()

    def test_revert_state_handles_rollout_dict_with_id_or_rollout_id_keys(self):
        """Validates that rollouts using id or rolloutId keys are correctly extracted."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)

        commands_run = []

        def mock_gcloud(cmd, **kwargs):
            commands_run.append(list(cmd) if isinstance(cmd, (list, tuple)) else str(cmd))
            m = MagicMock()
            m.returncode = 0
            if "releases" in cmd and "list" in cmd:
                m.stdout = json.dumps([{"id": "rel-alt-key"}])
            elif "rollouts" in cmd and "list" in cmd:
                m.stdout = json.dumps([
                    {"rolloutId": "ro-by-rollout-id", "state": "IN_PROGRESS"},
                    {"id": "ro-by-id", "state": "PENDING_APPROVAL"},
                ])
            elif "rollouts" in cmd and "cancel" in cmd:
                m.stdout = "Cancelled"
            else:
                m.stdout = ""
            return m

        with patch("subprocess.run", side_effect=mock_gcloud):
            auto.revert_state(quiet=True, cancel_rollouts=True)

        cancel_calls = [c for c in commands_run if isinstance(c, list) and "cancel" in c]
        assert len(cancel_calls) == 2
        assert "ro-by-rollout-id" in cancel_calls[0]
        assert "ro-by-id" in cancel_calls[1]

    def test_tab_registry_nine_tabs_structure_and_properties(self):
        """Validates that build_tab_registry returns 9 distinct tabs with valid URLs, names, and surfaces."""
        tabs = build_tab_registry(
            project_id="test-enterprise-proj",
            workstation_host="workstation.corp.goog",
            region="us-central1",
        )
        assert len(tabs) == 9
        expected_keys = {1, 2, 3, 4, 5, 6, 7, 8, 9}
        assert set(tabs.keys()) == expected_keys

        # Tab 1
        assert tabs[1].tab_id == 1
        assert tabs[1].name == "Cloud Workstations Browser IDE"
        assert tabs[1].surface == "Surface 1: Sovereign Developer Cockpit"
        assert tabs[1].url == "https://workstation.corp.goog"

        # Tab 2
        assert tabs[2].tab_id == 2
        assert tabs[2].name == "Cloud Build History & Developer Connect"
        assert tabs[2].surface == "Surface 3: Enterprise Control Plane"
        assert "cloud-build/builds" in tabs[2].url
        assert "test-enterprise-proj" in tabs[2].url

        # Tab 3
        assert tabs[3].tab_id == 3
        assert tabs[3].name == "Cloud Deploy Delivery Pipelines"
        assert tabs[3].surface == "Surface 3: Enterprise Control Plane"
        assert "deploy/delivery-pipelines" in tabs[3].url

        # Tab 4
        assert tabs[4].tab_id == 4
        assert tabs[4].name == "Cloud Run Services"
        assert tabs[4].surface == "Surface 3: Enterprise Control Plane"
        assert "run/detail" in tabs[4].url

        # Tab 5
        assert tabs[5].tab_id == 5
        assert tabs[5].name == "Binary Authorization Platform Policy"
        assert tabs[5].surface == "Surface 3: Enterprise Control Plane"
        assert "security/binary-authorization" in tabs[5].url

        # Tab 6
        assert tabs[6].tab_id == 6
        assert tabs[6].name == "Artifact Registry (conductor-repo / conductor-v3)"
        assert tabs[6].surface == "Surface 3: Enterprise Control Plane"
        assert "artifacts/docker/test-enterprise-proj/us-central1/conductor-repo" in tabs[6].url
        assert tabs[6].scroll_target == 100
        assert "Immutable container image repository" in tabs[6].description

        # Tab 7
        assert tabs[7].tab_id == 7
        assert tabs[7].name == "AppHub Application Topology"
        assert tabs[7].surface == "Surface 3: Enterprise Control Plane"
        assert "apphub/applications/details/" in tabs[7].url
        assert "conductor-app" in tabs[7].url
        assert "test-enterprise-proj" in tabs[7].url
        assert "us-central1" in tabs[7].url

        # Tab 8
        assert tabs[8].tab_id == 8
        assert tabs[8].name == "Developer Connect Insights / Cloud Hub Deployments"
        assert tabs[8].surface == "Surface 3: Enterprise Control Plane"
        assert "cloud-hub/deployments" in tabs[8].url
        assert "test-enterprise-proj" in tabs[8].url

        # Tab 9
        assert tabs[9].tab_id == 9
        assert tabs[9].name == "Cloud Deploy DORA Metrics Scorecard"
        assert tabs[9].surface == "Surface 3: Enterprise Control Plane"
        assert "deploy/delivery-pipelines" in tabs[9].url
        assert "conductor-v3-pipeline" in tabs[9].url

    test_tab_registry_six_tabs_structure_and_properties = test_tab_registry_nine_tabs_structure_and_properties

    def test_stage_2_navigates_tab_6_without_overwriting_tab_2(self):
        """Validates that Stage 2 navigates and showcases Tab 6 without overwriting Tab 2 (Cloud Build)."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)
        mock_controller = MagicMock()
        mock_controller.dry_run = False
        auto.browser_controller = mock_controller
        auto.keystroke_engine.browser_controller = mock_controller

        fake_build = {
            "id": "build-s2-test",
            "createTime": "2026-09-12T00:00:00Z",
            "duration": "45S",
            "status": "SUCCESS",
            "logUrl": f"https://console.cloud.google.com/cloud-build/builds/build-s2-test?project={auto.project_id}",
        }

        with patch.object(auto, "trigger_or_fetch_live_build", return_value=fake_build), \
             patch("sys.stdout", io.StringIO()):
            auto.stage_2_supply_chain_attestation()

        # Tab 2 must retain its Cloud Build log URL and NOT be overwritten by Artifact Registry
        assert auto.tabs[2].url == fake_build["logUrl"]
        assert "artifacts/docker" not in auto.tabs[2].url

        # Tab 6 must retain its Artifact Registry URL
        assert "artifacts/docker" in auto.tabs[6].url

        # Verify switch_tab was called for Tab 2 first, and then switched to Tab 6 for Window 2
        switched_tabs = [call[0][0].tab_id for call in mock_controller.switch_tab.call_args_list]
        assert 2 in switched_tabs
        assert 6 in switched_tabs
        assert switched_tabs.index(2) < switched_tabs.index(6)

        # Verify showcase calls for Artifact Registry targeted tab_id=6
        assert mock_controller.showcase_artifact_registry_repo.called
        assert mock_controller.showcase_artifact_registry_repo.call_args.kwargs.get("tab_id") == 6

        assert mock_controller.showcase_artifact_registry_package.called
        assert mock_controller.showcase_artifact_registry_package.call_args.kwargs.get("tab_id") == 6

        assert mock_controller.showcase_artifact_registry_package_dependencies.called
        assert mock_controller.showcase_artifact_registry_package_dependencies.call_args.kwargs.get("tab_id") == 6

        assert mock_controller.showcase_artifact_registry_package_vulnerabilities.called
        assert mock_controller.showcase_artifact_registry_package_vulnerabilities.call_args.kwargs.get("tab_id") == 6

        # Verify R1 sequence: dependencies (SBOM) tab presented before vulnerabilities tab
        all_calls = [name for name, _, _ in mock_controller.mock_calls]
        deps_idx = next(i for i, name in enumerate(all_calls) if "showcase_artifact_registry_package_dependencies" in name)
        vuln_idx = next(i for i, name in enumerate(all_calls) if "showcase_artifact_registry_package_vulnerabilities" in name)
        assert deps_idx < vuln_idx, f"Expected dependencies showcase (idx {deps_idx}) before vulnerabilities (idx {vuln_idx})"

    def test_stage_1_terminal_commands_include_editor_file_opening_and_calibrated_pauses(self):
        """Validates that Stage 1 commands include editor file opening (code ...) and calibrated pauses."""
        # 1. Dry run command history and stdout verification
        auto_dry = DemonstrationAutopilot(dry_run=True, auto_cleanup=False)
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            auto_dry.stage_1_developer_inception()

        out = buf.getvalue()
        assert "code data/golden_eval_dataset.json" in out
        assert "code tests/test_compliance_3gpp.py" in out
        assert "◈ [Antigravity Reasoning Step 1/3]" in out
        assert "◈ [Antigravity Reasoning Step 2/3]" in out
        assert "◈ [Antigravity Reasoning Step 3/3]" in out
        assert "★ [Antigravity Decision Milestone]" in out

        # Check command history
        history = auto_dry.keystroke_engine.command_history
        assert "code data/golden_eval_dataset.json" in history
        assert "code tests/test_compliance_3gpp.py" in history

        code_ds_idx = history.index("code data/golden_eval_dataset.json")
        code_test_idx = history.index("code tests/test_compliance_3gpp.py")
        diff_idx = next(i for i, c in enumerate(history) if "diff" in c)
        assert code_ds_idx < code_test_idx < diff_idx

        # 2. Live execution with pacing verification
        auto_live = DemonstrationAutopilot(pace="rehearsal", dry_run=False, auto_cleanup=False)
        mock_controller = MagicMock()
        mock_controller.dry_run = False
        mock_controller.focus_terminal.return_value = (True, "Terminal ready")
        auto_live.browser_controller = mock_controller
        auto_live.keystroke_engine.browser_controller = mock_controller

        sleeps = []
        with patch("time.sleep", side_effect=lambda s: sleeps.append(s)), \
             patch("subprocess.run") as mock_sub, \
             patch("sys.stdout", io.StringIO()):
            mock_sub.return_value = MagicMock(returncode=0, stdout="ok", stderr="")
            auto_live.stage_1_developer_inception()

        # Dwell pauses must have executed
        assert len(sleeps) > 0
        assert min(1.0, auto_live.pacing.dwell_diff_s * 0.25) in sleeps

        # Terminal focus must be refreshed after code command
        assert mock_controller.focus_terminal.call_count >= 1

    def test_cli_modes_operate_seamlessly_with_six_tab_topology(self):
        """Validates that --dry-run, --pace, and --teleprompter CLI modes operate with 6-tab topology."""
        for extra_flags in [
            [],
            ["--pace=recording"],
            ["--pace=rehearsal"],
            ["--teleprompter"],
            ["--pace=fast", "--teleprompter"],
        ]:
            res = subprocess.run(
                [sys.executable, str(AUTOPILOT_SCRIPT), "--dry-run"] + extra_flags,
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            assert res.returncode == 0, f"Failed with flags: {extra_flags}\nstderr: {res.stderr}"
            assert "[Tab Transition] Switched focus to Tab 1: Cloud Workstations Browser IDE" in res.stdout
            assert "[Tab Transition] Switched focus to Tab 2: Cloud Build History & Developer Connect" in res.stdout
            assert "[Tab Transition] Switched focus to Tab 6: Artifact Registry (conductor-repo / conductor-v3)" in res.stdout
            assert "[Tab Transition] Switched focus to Tab 5: Binary Authorization Platform Policy" in res.stdout
            assert "[Tab Transition] Switched focus to Tab 3: Cloud Deploy Delivery Pipelines" in res.stdout
            assert "[Tab Transition] Switched focus to Tab 4: Cloud Run Services" in res.stdout

    def test_cdp_launch_browser_resets_nested_tab_6_subroute(self):
        """Validates that CDP attach resets Tab 6 when matched page is on a nested sub-route."""
        ctrl = BrowserController(dry_run=False, cdp="http://127.0.0.1:9222")
        mock_pw = MagicMock()
        mock_browser = MagicMock()
        mock_context = MagicMock()
        mock_pw.chromium.connect_over_cdp.return_value = mock_browser
        mock_browser.contexts = [mock_context]
        ctrl.playwright = mock_pw

        # Setup 6 existing pages in CDP session
        page_ws = MagicMock()
        page_ws.url = "https://nokia-ebc-demo.cluster-d5k7c4kx5zhhyx4wywsbmhwqvm.cloudworkstations.dev"

        page_cb = MagicMock()
        page_cb.url = "https://console.cloud.google.com/cloud-build/builds?project=test-p&region=us-central1"

        page_cd = MagicMock()
        page_cd.url = "https://console.cloud.google.com/deploy/delivery-pipelines/us-central1/conductor-v3-pipeline?project=test-p"

        page_cr = MagicMock()
        page_cr.url = "https://console.cloud.google.com/run/detail/us-central1/conductor-v3-backend-prod?project=test-p"

        page_ba = MagicMock()
        page_ba.url = "https://console.cloud.google.com/security/binary-authorization?project=test-p"

        # Tab 6 is on a nested sub-route (package page with vulnerabilities tab)
        page_ar = MagicMock()
        page_ar.url = "https://console.cloud.google.com/artifacts/docker/test-p/us-central1/conductor-repo/conductor-v3;tab=vulnerabilities?project=test-p"

        mock_context.pages = [page_ws, page_cb, page_cd, page_cr, page_ba, page_ar]

        tabs = build_tab_registry(project_id="test-p", region="us-central1")
        with patch("scripts.demo_autopilot.probe_cdp_endpoint", return_value=(True, "CDP ready")):
            ctrl.initialize(tabs)

        assert ctrl.pages[6] == page_ar
        # Tab 6 must be reset to repository overview URL
        page_ar.goto.assert_called_once_with(tabs[6].url, timeout=25000, wait_until="domcontentloaded")

    def test_revert_state_resets_tab_6_url_and_browser(self):
        """Validates that revert_state restores Tab 6 repository URL and resets live browser page."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)
        auto.tabs[6].url = "https://console.cloud.google.com/artifacts/docker/test-p/us-central1/conductor-repo/conductor-v3"

        mock_page_2 = MagicMock()
        mock_page_3 = MagicMock()
        mock_page_6 = MagicMock()
        auto.browser_controller.pages = {2: mock_page_2, 3: mock_page_3, 6: mock_page_6}

        expected_ar_url = (
            f"https://console.cloud.google.com/artifacts/docker/{auto.project_id}/{auto.region}/conductor-repo?project={auto.project_id}"
        )

        with patch("subprocess.run") as mock_sub:
            mock_sub.return_value = MagicMock(returncode=0, stdout="", stderr="")
            auto.revert_state(quiet=True, cancel_rollouts=True)

        assert auto.tabs[6].url == expected_ar_url
        mock_page_6.goto.assert_called_with(expected_ar_url, timeout=25000, wait_until="domcontentloaded")

    def test_stage_2_preserves_tab_6_focus_without_unneeded_tab_2_navigation(self):
        """Validates that Stage 2 does not navigate Tab 2 when Tab 6 is active in pages, preserving Tab 6 focus."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)
        mock_controller = MagicMock()
        mock_controller.dry_run = False
        # Both Tab 2 and Tab 6 are present in pages
        mock_controller.pages = {2: MagicMock(), 6: MagicMock()}
        auto.browser_controller = mock_controller
        auto.keystroke_engine.browser_controller = mock_controller

        fake_build = {
            "id": "build-focus-test",
            "createTime": "2026-09-12T00:00:00Z",
            "duration": "42S",
            "status": "SUCCESS",
            "logUrl": f"https://console.cloud.google.com/cloud-build/builds/build-focus-test?project={auto.project_id}",
        }

        with patch.object(auto, "trigger_or_fetch_live_build", return_value=fake_build), \
             patch("sys.stdout", io.StringIO()):
            auto.stage_2_supply_chain_attestation()

        # In Stage 2 Window 1, Tab 2 was navigated to build log URL once at line 4155
        nav_calls = mock_controller.navigate_tab.call_args_list
        assert len(nav_calls) == 1
        assert nav_calls[0] == ((2, fake_build["logUrl"]),)

        # Tab 2 was NOT re-navigated at the end of Window 2, preserving Tab 6 focus
        assert mock_controller.switch_tab.call_args_list[-1][0][0].tab_id == 6

    def test_stage_2_falls_back_to_tab_2_navigation_when_tab_6_missing(self):
        """Validates that Stage 2 re-navigates Tab 2 when Tab 6 is missing from pages (5-tab fallback mode)."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)
        mock_controller = MagicMock()
        mock_controller.dry_run = False
        # Tab 6 is NOT present in pages (legacy 5-tab session)
        mock_controller.pages = {2: MagicMock()}
        auto.browser_controller = mock_controller
        auto.keystroke_engine.browser_controller = mock_controller

        fake_build = {
            "id": "build-fallback-test",
            "createTime": "2026-09-12T00:00:00Z",
            "duration": "42S",
            "status": "SUCCESS",
            "logUrl": f"https://console.cloud.google.com/cloud-build/builds/build-fallback-test?project={auto.project_id}",
        }

        with patch.object(auto, "trigger_or_fetch_live_build", return_value=fake_build), \
             patch("sys.stdout", io.StringIO()):
            auto.stage_2_supply_chain_attestation()

        # In fallback mode, Tab 2 was navigated initially AND re-navigated at the end to restore build logs
        nav_calls = mock_controller.navigate_tab.call_args_list
        assert len(nav_calls) == 2
        assert nav_calls[0] == ((2, fake_build["logUrl"]),)
        assert nav_calls[1] == ((2, fake_build["logUrl"]),)

    def test_cdp_launch_browser_resets_generic_artifacts_tab_6_page(self):
        """Validates that CDP attach resets Tab 6 when matched page is at generic /artifacts URL."""
        ctrl = BrowserController(dry_run=False, cdp="http://127.0.0.1:9222")
        mock_pw = MagicMock()
        mock_browser = MagicMock()
        mock_context = MagicMock()
        mock_pw.chromium.connect_over_cdp.return_value = mock_browser
        mock_browser.contexts = [mock_context]
        ctrl.playwright = mock_pw

        # Setup 6 existing pages in CDP session
        page_ws = MagicMock()
        page_ws.url = "https://nokia-ebc-demo.cluster-d5k7c4kx5zhhyx4wywsbmhwqvm.cloudworkstations.dev"

        page_cb = MagicMock()
        page_cb.url = "https://console.cloud.google.com/cloud-build/builds?project=test-p&region=us-central1"

        page_cd = MagicMock()
        page_cd.url = "https://console.cloud.google.com/deploy/delivery-pipelines/us-central1/conductor-v3-pipeline?project=test-p"

        page_cr = MagicMock()
        page_cr.url = "https://console.cloud.google.com/run/detail/us-central1/conductor-v3-backend-prod?project=test-p"

        page_ba = MagicMock()
        page_ba.url = "https://console.cloud.google.com/security/binary-authorization?project=test-p"

        # Tab 6 is at top-level artifacts URL without conductor-repo
        page_ar = MagicMock()
        page_ar.url = "https://console.cloud.google.com/artifacts?project=test-p"

        mock_context.pages = [page_ws, page_cb, page_cd, page_cr, page_ba, page_ar]

        tabs = build_tab_registry(project_id="test-p", region="us-central1")
        with patch("scripts.demo_autopilot.probe_cdp_endpoint", return_value=(True, "CDP ready")):
            ctrl.initialize(tabs)

        assert ctrl.pages[6] == page_ar
        # Tab 6 must be reset to conductor-repo overview URL
        page_ar.goto.assert_called_once_with(tabs[6].url, timeout=25000, wait_until="domcontentloaded")

    def test_switch_tab_recreates_closed_or_missing_tab_page(self):
        """Validates that switch_tab re-creates closed or missing tab pages via context.new_page()."""
        ctrl = BrowserController(dry_run=False)
        mock_context = MagicMock()
        mock_new_page = MagicMock()
        mock_context.new_page.return_value = mock_new_page
        ctrl.context = mock_context

        # Existing Tab 6 page is closed
        mock_closed_page = MagicMock()
        mock_closed_page.is_closed.return_value = True
        ctrl.pages[6] = mock_closed_page

        tabs = build_tab_registry(project_id="test-p", region="us-central1")
        pacing = PACING_PRESETS["fast"]

        ctrl.switch_tab(tabs[6], pacing)

        # Must have re-created page 6 and navigated to tab 6 URL
        mock_context.new_page.assert_called_once()
        mock_new_page.goto.assert_called_once_with(tabs[6].url, timeout=25000, wait_until="domcontentloaded")
        mock_new_page.bring_to_front.assert_called_once()
        assert ctrl.pages[6] == mock_new_page

    def test_revert_state_resets_tab_6_even_when_missing_from_pages_dict(self):
        """Validates that revert_state resets Tab 6 even when Tab 6 is missing from pages dict."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)
        mock_controller = MagicMock()
        mock_controller.dry_run = False
        mock_controller.pages = {2: MagicMock(), 3: MagicMock()}
        auto.browser_controller = mock_controller

        with patch("subprocess.run") as mock_sub:
            mock_sub.return_value = MagicMock(returncode=0, stdout="", stderr="")
            auto.revert_state(quiet=True, cancel_rollouts=True)

        # Tab 6 must have been navigated to baseline artifacts repo URL
        expected_ar_url = (
            f"https://console.cloud.google.com/artifacts/docker/{auto.project_id}/{auto.region}/conductor-repo?project={auto.project_id}"
        )
        assert ((6, expected_ar_url),) in mock_controller.navigate_tab.call_args_list

    def test_stage_1_calibrated_pause_before_antigravity_session_exit(self):
        """Validates that Stage 1 executes calibrated dwell pause before /exit when Antigravity completes."""
        auto = DemonstrationAutopilot(pace="rehearsal", dry_run=False, auto_cleanup=False)
        mock_controller = MagicMock()
        mock_controller.dry_run = False
        mock_controller.focus_terminal.return_value = (True, "Terminal ready")
        mock_controller.poll_terminal_for_completion.return_value = (True, "Completion marker detected")
        auto.browser_controller = mock_controller
        auto.keystroke_engine.browser_controller = mock_controller

        sleeps = []
        with patch("time.sleep", side_effect=lambda s: sleeps.append(s)), \
             patch("subprocess.run") as mock_sub, \
             patch("sys.stdout", io.StringIO()):
            mock_sub.return_value = MagicMock(returncode=0, stdout="ok", stderr="")
            auto.stage_1_developer_inception()

        # Dwell pause for diff/interactive readability before /exit must be present
        expected_pause = min(1.0, auto.pacing.dwell_diff_s * 0.25)
        assert expected_pause in sleeps

    def test_stage_1_antigravity_decision_milestone_highlights_in_live_completion(self):
        """Validates that Stage 1 prints Antigravity decision milestone and visual delimiters upon live completion."""
        auto = DemonstrationAutopilot(pace="rehearsal", dry_run=False, auto_cleanup=False)
        mock_controller = MagicMock()
        mock_controller.dry_run = False
        mock_controller.focus_terminal.return_value = (True, "Terminal ready")
        mock_controller.poll_terminal_for_completion.return_value = (True, "Completion marker detected")
        auto.browser_controller = mock_controller
        auto.keystroke_engine.browser_controller = mock_controller

        buf = io.StringIO()
        with patch("time.sleep"), \
             patch("subprocess.run") as mock_sub, \
             patch("sys.stdout", buf):
            mock_sub.return_value = MagicMock(returncode=0, stdout="ok", stderr="")
            auto.stage_1_developer_inception()

        out = buf.getvalue()
        assert "★ [Antigravity Decision Milestone] Compliance Corpus & Evaluation Suite Verified" in out
        assert "✔ Compliance corpus successfully updated with SCENARIO-013." in out
        assert "✔ Generated compliance test registered at tests/test_compliance_3gpp.py." in out
        assert "────────────────────────────────────────────────────────────────────────────────" in out

    def test_browser_controller_showcase_recreates_tab_6_with_context_without_overwriting_tab_2(self):
        """Validates that showcase methods re-create Tab 6 via context.new_page() when context exists, never touching Tab 2."""
        ctrl = BrowserController(dry_run=False)
        mock_context = MagicMock()
        mock_new_page_6 = MagicMock()
        mock_new_page_6.is_closed.return_value = False
        mock_loc = MagicMock()
        mock_loc.count.return_value = 1
        mock_loc.is_visible.return_value = True
        mock_new_page_6.locator.return_value.first = mock_loc
        mock_context.new_page.return_value = mock_new_page_6
        ctrl.context = mock_context

        mock_page_2 = MagicMock()
        mock_page_2.is_closed.return_value = False
        ctrl.pages = {2: mock_page_2}

        # Call showcase_artifact_registry_repo without tab 6 in pages initially
        clicked = ctrl.showcase_artifact_registry_repo("https://ar-repo", dwell_s=0.0)

        # Must have created a new page for Tab 6 in context
        mock_context.new_page.assert_called_once()
        assert ctrl.pages[6] == mock_new_page_6
        mock_new_page_6.goto.assert_called_once_with("https://ar-repo", timeout=25000, wait_until="domcontentloaded")
        # Tab 2 must NOT have been navigated or touched
        mock_page_2.goto.assert_not_called()
        assert clicked is True

    def test_interact_with_console_element_handles_closed_page_gracefully(self):
        """Validates that interact_with_console_element returns False when page is closed without exceptions."""
        ctrl = BrowserController(dry_run=False)
        mock_closed_page = MagicMock()
        mock_closed_page.is_closed.return_value = True
        ctrl.pages = {6: mock_closed_page}

        result = ctrl.interact_with_console_element(6, ["button:has-text('Test')"])
        assert result is False
        mock_closed_page.locator.assert_not_called()

    def test_stage_3_injects_clear_before_denial(self):
        """Validates that Stage 3 clears terminal screen via Control+l prior to untrusted deployment."""
        auto = DemonstrationAutopilot(pace="fast", dry_run=False, auto_cleanup=False)
        mock_controller = MagicMock()
        mock_controller.dry_run = False
        mock_controller.focus_terminal.return_value = (True, "Terminal ready")
        auto.browser_controller = mock_controller
        auto.keystroke_engine.browser_controller = mock_controller

        call_order = []
        original_clear_screen = auto.keystroke_engine.clear_screen
        original_type_text = auto.keystroke_engine.type_text

        def recording_clear_screen(inject_browser: bool = True, **kwargs):
            call_order.append(("clear_screen", inject_browser))
            original_clear_screen(inject_browser=inject_browser, **kwargs)

        def recording_type_text(text: str, inject_browser: bool = False, **kwargs):
            call_order.append((text, inject_browser))
            original_type_text(text, inject_browser=inject_browser, **kwargs)

        auto.keystroke_engine.clear_screen = recording_clear_screen
        auto.keystroke_engine.type_text = recording_type_text

        with patch("subprocess.run") as mock_sub, patch("sys.stdout", io.StringIO()):
            mock_sub.return_value = MagicMock(returncode=0, stdout="ALL 5 ALERTING & NOTIFICATION CHECKS PASSED", stderr="")
            auto.stage_3_admission_denial()

        # Check that clear_screen was called with inject_browser=True
        clear_calls = [c for c in call_order if c[0] == "clear_screen"]
        assert len(clear_calls) >= 1, "Expected clear_screen to be called in Stage 3"
        assert clear_calls[0][1] is True, "Expected clear_screen to be called with inject_browser=True"

        # Check that textual 'clear' was NOT typed
        text_clear_calls = [c for c in call_order if c[0] == "clear"]
        assert len(text_clear_calls) == 0, "Textual 'clear' string should not be typed in Stage 3"

        # Check that clear_terminal_screen was invoked on browser_controller
        mock_controller.clear_terminal_screen.assert_called_with(tab_id=1)

        # Check that clear_screen was called before 'gcloud run deploy'
        clear_idx = next(i for i, (action, _) in enumerate(call_order) if action == "clear_screen")
        denial_idx = next(i for i, (action, _) in enumerate(call_order) if "gcloud run deploy" in action)
        assert clear_idx < denial_idx, f"Expected clear_screen (idx {clear_idx}) before denial (idx {denial_idx})"

    def test_browser_controller_clear_terminal_screen_presses_control_l(self):
        """Validates that BrowserController.clear_terminal_screen focuses terminal and presses Control+l."""
        ctrl = BrowserController(dry_run=False)
        mock_page = MagicMock()
        ctrl.pages[1] = mock_page

        with patch.object(ctrl, "focus_terminal", return_value=(True, "Focused")) as mock_focus:
            result = ctrl.clear_terminal_screen(tab_id=1)
            assert result is True
            mock_focus.assert_called_once_with(tab_id=1)
            mock_page.keyboard.press.assert_called_once_with("Control+l")

        # Test dry-run returns True without calling keyboard
        ctrl_dry = BrowserController(dry_run=True)
        assert ctrl_dry.clear_terminal_screen(tab_id=1) is True

    def test_keystroke_engine_clear_screen(self):
        """Validates that KeystrokeEngine.clear_screen invokes clear_terminal_screen on controller."""
        mock_ctrl = MagicMock()
        engine = KeystrokeEngine(pacing=PACING_PRESETS["fast"], dry_run=False, browser_controller=mock_ctrl, target_tab_id=1)
        with patch.object(engine, "ensure_terminal_focus", return_value=True):
            engine.clear_screen(inject_browser=True)
            mock_ctrl.clear_terminal_screen.assert_called_once_with(tab_id=1)

    def test_stage_5_executes_in_workstation_and_transitions_to_tab_4_and_7(self):
        """Validates Stage 5 focuses Tab 1, injects commands to Workstation, and transitions to Tab 4 and Tab 7."""
        auto = DemonstrationAutopilot(pace="fast", dry_run=False, auto_cleanup=False)
        mock_controller = MagicMock()
        mock_controller.dry_run = False
        mock_controller.focus_terminal.return_value = (True, "Terminal ready")
        auto.browser_controller = mock_controller
        auto.keystroke_engine.browser_controller = mock_controller

        typed_calls = []
        original_type_text = auto.keystroke_engine.type_text

        def recording_type_text(text: str, inject_browser: bool = False, **kwargs):
            typed_calls.append((text, inject_browser))
            original_type_text(text, inject_browser=inject_browser, **kwargs)

        auto.keystroke_engine.type_text = recording_type_text

        buf = io.StringIO()
        with patch("sys.stdout", buf):
            auto.stage_5_runtime_governance()

        out = buf.getvalue()

        # 1. Verify terminal commands were executed with inject_browser=True
        query_calls = [(t, inj) for (t, inj) in typed_calls if "curl" in t and "/query" in t]
        assert len(query_calls) >= 1, "Missing curl /query command in Stage 5"
        assert query_calls[0][1] is True, "curl /query must be called with inject_browser=True"

        health_calls = [(t, inj) for (t, inj) in typed_calls if "curl" in t and "/health" in t]
        assert len(health_calls) >= 1, "Missing curl /health command in Stage 5"
        assert health_calls[0][1] is True, "curl /health must be called with inject_browser=True"

        # Developer Connect connection details command
        devconnect_calls = [
            (t, inj) for (t, inj) in typed_calls
            if "gcloud developer-connect connections describe Github-testing" in t
        ]
        assert len(devconnect_calls) == 1, "Missing gcloud developer-connect connections describe Github-testing in Stage 5"
        assert devconnect_calls[0][1] is True, "Developer Connect describe command must have inject_browser=True"
        assert (
            "format='yaml(name.basename(),installationState.stage,githubConfig.authorizerCredential.username,githubConfig.installationUri)'"
            in devconnect_calls[0][0]
        )

        # Artifact Registry container repository command
        ar_calls = [
            (t, inj) for (t, inj) in typed_calls
            if "gcloud artifacts repositories describe conductor-repo" in t
        ]
        assert len(ar_calls) == 1, "Missing gcloud artifacts repositories describe conductor-repo in Stage 5"
        assert ar_calls[0][1] is True, "Artifact Registry describe command must have inject_browser=True"
        assert "format='yaml(name.basename(),format,mode,description)'" in ar_calls[0][0]

        # Cloud Deploy delivery pipeline command
        deploy_pipe_calls = [
            (t, inj) for (t, inj) in typed_calls
            if "gcloud deploy delivery-pipelines describe conductor-v3-pipeline" in t
        ]
        assert len(deploy_pipe_calls) == 1, "Missing gcloud deploy delivery-pipelines describe conductor-v3-pipeline in Stage 5"
        assert deploy_pipe_calls[0][1] is True, "Cloud Deploy describe command must have inject_browser=True"
        assert "format='yaml(name.basename(),description,serialPipeline.stages[].targetId)'" in deploy_pipe_calls[0][0]

        # App Hub complete services topology command
        apphub_list_calls = [
            (t, inj) for (t, inj) in typed_calls
            if "gcloud apphub applications services list --application=conductor-app" in t
        ]
        assert len(apphub_list_calls) == 1, "Missing gcloud apphub applications services list in Stage 5"
        assert apphub_list_calls[0][1] is True, "App Hub services list command must have inject_browser=True"
        assert (
            "format='table(id:label=SERVICE_ID,displayName:label=DISPLAY_NAME,environmentType:label=ENV,criticalityType:label=CRITICALITY)'"
            in apphub_list_calls[0][0]
        )

        dci_calls = [(t, inj) for (t, inj) in typed_calls if "gcloud developer-connect insights-configs describe" in t]
        assert len(dci_calls) >= 1, "Missing gcloud developer-connect insights-configs command in Stage 5"
        assert dci_calls[0][1] is True, "gcloud developer-connect insights-configs must be called with inject_browser=True"

        dora_calls = [(t, inj) for (t, inj) in typed_calls if "gcloud logging read" in t]
        assert len(dora_calls) >= 1, "Missing gcloud logging read command in Stage 5"
        assert dora_calls[0][1] is True, "gcloud logging read must be called with inject_browser=True"

        # 2. Verify command history order
        history = auto.keystroke_engine.command_history
        assert any("connections describe Github-testing" in c for c in history)
        assert any("repositories describe conductor-repo" in c for c in history)
        assert any("delivery-pipelines describe conductor-v3-pipeline" in c for c in history)
        assert any("applications services list --application=conductor-app" in c for c in history)

        # 3. Verify mock execution output and key takeaway banners
        assert "Github-testing" in out
        assert "nateaveryg" in out
        assert "56330255" in out
        assert "Key takeaway: Sovereign Developer Connect connection binds enterprise GitHub repository without local credentials." in out

        assert "conductor-repo" in out
        assert "DOCKER" in out
        assert "STANDARD_REPOSITORY" in out
        assert "Key takeaway: Artifact Registry enforces centralized, tamper-evident container storage with automated vulnerability scanning." in out

        assert "conductor-v3-pipeline" in out
        assert "targetId: dev" in out
        assert "targetId: staging" in out
        assert "targetId: prod" in out
        assert "Key takeaway: Cloud Deploy orchestrates declarative multi-stage rollouts across dev, staging, and prod targets." in out

        assert "conductor-v3-backend-prod" in out
        assert "conductor-v3-backend-staging" in out
        assert "conductor-v3-backend-dev" in out
        assert "conductor-db" in out
        assert "conductor-cache" in out
        assert "conductor-pipeline" in out
        assert "Key takeaway: App Hub unifies end-to-end service topology and operational ownership across the platform." in out

        # 4. Verify Tab transitions: Tab 1 first, then Tab 4, then Tab 7
        switched_tabs = [call[0][0].tab_id for call in mock_controller.switch_tab.call_args_list]
        assert 1 in switched_tabs, "Stage 5 must focus Tab 1"
        assert 4 in switched_tabs, "Stage 5 must transition to Tab 4"
        assert 7 in switched_tabs, "Stage 5 must transition to Tab 7"
        idx_1 = switched_tabs.index(1)
        idx_4 = switched_tabs.index(4)
        idx_7 = switched_tabs.index(7)
        assert idx_1 < idx_4 < idx_7, f"Expected order Tab 1 -> Tab 4 -> Tab 7, got indices: {idx_1}, {idx_4}, {idx_7}"

    def test_stage_5_teleprompter_card_topology_architecture(self):
        """Validates that Stage 5 teleprompter card articulates the full 4-tier supply-chain-to-runtime topology."""
        card = TELEPROMPTER_CARDS["stage_5"]
        assert "Developer Connect (Github-testing)" in card.what_to_say
        assert "Artifact Registry (conductor-repo)" in card.what_to_say
        assert "Cloud Deploy (conductor-v3-pipeline)" in card.what_to_say
        assert "App Hub (conductor-app)" in card.what_to_say
        assert "unified governance fabric" in card.what_to_say

        assert "Developer Connect" in card.what_audience_sees
        assert "Artifact Registry" in card.what_audience_sees
        assert "Cloud Deploy" in card.what_audience_sees
        assert "App Hub services topology" in card.what_audience_sees

        assert "Developer Connect, Artifact Registry, Cloud Deploy, and App Hub form a unified governance fabric" in card.key_takeaway

    def test_dedicated_tabs_7_8_9_showcase_and_switching(self):
        """Validates that dedicated tabs 7, 8, 9 are switched to and showcased instead of re-navigating Tab 2."""
        auto = DemonstrationAutopilot(pace="fast", dry_run=False, auto_cleanup=False)
        mock_controller = MagicMock()
        mock_controller.dry_run = False
        auto.browser_controller = mock_controller

        # Tab 9: DORA Metrics Scorecard
        with patch("sys.stdout", io.StringIO()):
            auto.showcase_dora_delivery_metrics()
        mock_controller.showcase_dora_delivery_metrics.assert_called_once()
        assert mock_controller.showcase_dora_delivery_metrics.call_args.kwargs.get("tab_id") == 9
        switched_to_9 = any(call[0][0].tab_id == 9 for call in mock_controller.switch_tab.call_args_list)
        assert switched_to_9 is True

        # Focus restoration: after Tab 9 showcase, Cloud Build Security Insights must restore focus to Tab 2
        mock_controller.current_tab_id = 9
        mock_controller.switch_tab.reset_mock()
        with patch("sys.stdout", io.StringIO()):
            auto.showcase_cloud_build_security_insights()
        switched_back_to_2 = any(call[0][0].tab_id == 2 for call in mock_controller.switch_tab.call_args_list)
        assert switched_back_to_2 is True, "Expected focus restoration to Tab 2 for Cloud Build Security Insights"

        # Tab 8: Developer Connect Insights
        with patch("sys.stdout", io.StringIO()):
            auto.showcase_developer_connect_insights()
        mock_controller.showcase_developer_connect_insights.assert_called_once()
        assert mock_controller.showcase_developer_connect_insights.call_args.kwargs.get("tab_id") == 8
        switched_to_8 = any(call[0][0].tab_id == 8 for call in mock_controller.switch_tab.call_args_list)
        assert switched_to_8 is True

        # Tab 7: AppHub Application Topology
        with patch("sys.stdout", io.StringIO()):
            auto.showcase_apphub()
        mock_controller.showcase_apphub.assert_called_once()
        assert mock_controller.showcase_apphub.call_args.kwargs.get("tab_id") == 7
        switched_to_7 = any(call[0][0].tab_id == 7 for call in mock_controller.switch_tab.call_args_list)
        assert switched_to_7 is True

    def test_browser_controller_showcase_methods_tabs_7_8_9(self):
        """Validates BrowserController showcase methods for tabs 7, 8, and 9 in dry-run and live modes."""
        ctrl_dry = BrowserController(dry_run=True)
        ctrl_dry.showcase_apphub("https://apphub")
        ctrl_dry.showcase_developer_connect_insights("https://dci")
        ctrl_dry.showcase_dora_delivery_metrics("https://dora")

        ctrl_live = BrowserController(dry_run=False)
        mock_p7 = MagicMock()
        mock_p8 = MagicMock()
        mock_p9 = MagicMock()
        ctrl_live.pages = {7: mock_p7, 8: mock_p8, 9: mock_p9}

        with patch("time.sleep") as mock_sleep:
            ctrl_live.showcase_apphub("https://apphub-live", dwell_s=0.5, tab_id=7)
            mock_p7.goto.assert_called_once_with("https://apphub-live", timeout=25000, wait_until="domcontentloaded")
            mock_sleep.assert_called_with(0.5)

            ctrl_live.showcase_developer_connect_insights("https://dci-live", dwell_s=0.5, tab_id=8)
            mock_p8.goto.assert_called_once_with("https://dci-live", timeout=25000, wait_until="domcontentloaded")

            ctrl_live.showcase_dora_delivery_metrics("https://dora-live", dwell_s=0.5, tab_id=9)
            mock_p9.goto.assert_called_once_with("https://dora-live", timeout=25000, wait_until="domcontentloaded")

    def test_showcase_dora_delivery_metrics_respects_dwell_dora_metrics(self):
        """Validates that showcase_dora_delivery_metrics logs and uses dwell_dora_metrics_s."""
        auto = DemonstrationAutopilot(pace="rehearsal", dry_run=False, auto_cleanup=False)
        auto.pacing.dwell_dora_metrics_s = 9.5
        auto.pacing.dwell_devconnect_insights_s = 3.0
        mock_controller = MagicMock()
        mock_controller.dry_run = False
        auto.browser_controller = mock_controller

        buf = io.StringIO()
        with patch("sys.stdout", buf):
            auto.showcase_dora_delivery_metrics()

        out = buf.getvalue()
        assert "Dwell:    9.5s" in out
        mock_controller.showcase_dora_delivery_metrics.assert_called_once()
        assert mock_controller.showcase_dora_delivery_metrics.call_args.kwargs.get("dwell_s") == 9.5

    def test_showcase_developer_connect_insights_renders_teleprompter_and_dwell(self):
        """Validates that showcase_developer_connect_insights renders teleprompter card and logs dwell."""
        auto = DemonstrationAutopilot(pace="rehearsal", dry_run=True, teleprompter=True, auto_cleanup=False)
        auto.pacing.dwell_devconnect_insights_s = 7.2

        buf = io.StringIO()
        with patch("sys.stdout", buf):
            auto.showcase_developer_connect_insights()

        out = buf.getvalue()
        assert "Dwell:    7.2s" in out
        assert "TELEPROMPTER · Dev2Prod Showcase 3/8: Cloud Deploy DORA Metrics Scorecard" in out
        assert "Developer Connect Insights and Cloud Deploy track live delivery velocity" in out

    def test_cdp_launch_browser_resets_stale_pages_for_tabs_2_7_8(self):
        """Validates that CDP attach resets Tab 2, Tab 7, and Tab 8 when matched pages are on stale sub-routes."""
        ctrl = BrowserController(dry_run=False, cdp="http://127.0.0.1:9222")
        mock_pw = MagicMock()
        mock_browser = MagicMock()
        mock_context = MagicMock()
        mock_pw.chromium.connect_over_cdp.return_value = mock_browser
        mock_browser.contexts = [mock_context]
        ctrl.playwright = mock_pw

        # Setup pages with stale or wrong sub-routes
        page_ws = MagicMock()
        page_ws.url = "https://nokia-ebc-demo.cluster-d5k7c4kx5zhhyx4wywsbmhwqvm.cloudworkstations.dev"

        # Tab 2 page left on specific build subroute instead of overview
        page_cb_stale = MagicMock()
        page_cb_stale.url = "https://console.cloud.google.com/cloud-build/builds;region=us-central1/12345?project=test-p"

        # Tab 3 page
        page_cd = MagicMock()
        page_cd.url = "https://console.cloud.google.com/deploy/delivery-pipelines/us-central1/conductor-v3-pipeline?project=test-p"

        # Tab 4 page
        page_cr = MagicMock()
        page_cr.url = "https://console.cloud.google.com/run/detail/us-central1/conductor-v3-backend-prod?project=test-p"

        # Tab 5 page
        page_ba = MagicMock()
        page_ba.url = "https://console.cloud.google.com/security/binary-authorization?project=test-p"

        # Tab 6 page
        page_ar = MagicMock()
        page_ar.url = "https://console.cloud.google.com/artifacts/docker/test-p/us-central1/conductor-repo?project=test-p"

        # Tab 7 page on generic apphub instead of conductor-app
        page_ah_generic = MagicMock()
        page_ah_generic.url = "https://console.cloud.google.com/apphub?project=test-p"

        # Tab 8 page on developer-connect connections instead of insights
        page_dci_wrong = MagicMock()
        page_dci_wrong.url = "https://console.cloud.google.com/developer-connect/connections?project=test-p"

        # Tab 9 page on a release subroute
        page_dora_release = MagicMock()
        page_dora_release.url = "https://console.cloud.google.com/deploy/delivery-pipelines/us-central1/conductor-v3-pipeline/releases/release-v3?project=test-p"

        mock_context.pages = [
            page_ws, page_cb_stale, page_cd, page_cr, page_ba,
            page_ar, page_ah_generic, page_dci_wrong, page_dora_release,
        ]

        tabs = build_tab_registry(project_id="test-p", region="us-central1")
        with patch("scripts.demo_autopilot.probe_cdp_endpoint", return_value=(True, "CDP ready")):
            ctrl.initialize(tabs)

        # Tab 2 must be reset to builds overview
        page_cb_stale.goto.assert_called_once_with(tabs[2].url, timeout=25000, wait_until="domcontentloaded")

        # Tab 7 must be reset to conductor-app topology
        page_ah_generic.goto.assert_called_once_with(tabs[7].url, timeout=25000, wait_until="domcontentloaded")

        # Tab 8 must be reset to cloud-hub/deployments
        page_dci_wrong.goto.assert_called_once_with(tabs[8].url, timeout=25000, wait_until="domcontentloaded")

        # Tab 9 must be reset to pipeline overview
        page_dora_release.goto.assert_called_once_with(tabs[9].url, timeout=25000, wait_until="domcontentloaded")

    def test_cdp_launch_browser_resets_rollout_subroutes_and_tabs_4_5(self):
        """Validates that CDP attach resets Tab 3/9 on rollout subroutes and Tabs 4 and 5 on stale pages."""
        ctrl = BrowserController(dry_run=False, cdp="http://127.0.0.1:9222")
        mock_pw = MagicMock()
        mock_browser = MagicMock()
        mock_context = MagicMock()
        mock_pw.chromium.connect_over_cdp.return_value = mock_browser
        mock_browser.contexts = [mock_context]
        ctrl.playwright = mock_pw

        # Setup pages where Tab 3 is on rollouts/, Tab 4 is on /revisions, Tab 5 is on /edit
        page_ws = MagicMock()
        page_ws.url = "https://nokia-ebc-demo.cluster-d5k7c4kx5zhhyx4wywsbmhwqvm.cloudworkstations.dev"

        page_cb = MagicMock()
        page_cb.url = "https://console.cloud.google.com/cloud-build/builds?project=test-p&region=us-central1"

        page_cd_rollout = MagicMock()
        page_cd_rollout.url = "https://console.cloud.google.com/deploy/delivery-pipelines/us-central1/conductor-v3-pipeline/rollouts/release-v3-to-prod-0001?project=test-p"

        page_cr_revisions = MagicMock()
        page_cr_revisions.url = "https://console.cloud.google.com/run/detail/us-central1/conductor-v3-backend-prod/revisions?project=test-p"

        page_ba_edit = MagicMock()
        page_ba_edit.url = "https://console.cloud.google.com/security/binary-authorization/policies/edit?project=test-p"

        page_ar = MagicMock()
        page_ar.url = "https://console.cloud.google.com/artifacts/docker/test-p/us-central1/conductor-repo?project=test-p"

        page_ah = MagicMock()
        page_ah.url = "https://console.cloud.google.com/apphub/applications/details/us-central1/conductor-app?project=test-p"

        page_dci = MagicMock()
        page_dci.url = "https://console.cloud.google.com/cloud-hub/deployments?project=test-p"

        page_dora_targets = MagicMock()
        page_dora_targets.url = "https://console.cloud.google.com/deploy/delivery-pipelines/us-central1/conductor-v3-pipeline/targets?project=test-p"

        mock_context.pages = [
            page_ws, page_cb, page_cd_rollout, page_cr_revisions, page_ba_edit,
            page_ar, page_ah, page_dci, page_dora_targets,
        ]

        tabs = build_tab_registry(project_id="test-p", region="us-central1")
        with patch("scripts.demo_autopilot.probe_cdp_endpoint", return_value=(True, "CDP ready")):
            ctrl.initialize(tabs)

        # Tab 3 must be reset from rollouts/ to canonical pipeline overview
        page_cd_rollout.goto.assert_called_once_with(tabs[3].url, timeout=25000, wait_until="domcontentloaded")

        # Tab 4 must be reset from revisions to canonical Cloud Run service URL
        page_cr_revisions.goto.assert_called_once_with(tabs[4].url, timeout=25000, wait_until="domcontentloaded")

        # Tab 5 must be reset from policy edit to canonical Binary Authorization URL
        page_ba_edit.goto.assert_called_once_with(tabs[5].url, timeout=25000, wait_until="domcontentloaded")

        # Tab 9 must be reset from /targets to canonical pipeline overview
        page_dora_targets.goto.assert_called_once_with(tabs[9].url, timeout=25000, wait_until="domcontentloaded")

    def test_cdp_launch_browser_prioritizes_specific_url_matching(self):
        """Validates that CDP attach prioritizes specific URL keywords before generic fallbacks."""
        ctrl = BrowserController(dry_run=False, cdp="http://127.0.0.1:9222")
        mock_pw = MagicMock()
        mock_browser = MagicMock()
        mock_context = MagicMock()
        mock_pw.chromium.connect_over_cdp.return_value = mock_browser
        mock_browser.contexts = [mock_context]
        ctrl.playwright = mock_pw

        # Setup pages where generic developer-connect connections page appears before insights page
        page_ws = MagicMock()
        page_ws.url = "https://nokia-ebc-demo.cluster-d5k7c4kx5zhhyx4wywsbmhwqvm.cloudworkstations.dev"

        page_cb = MagicMock()
        page_cb.url = "https://console.cloud.google.com/cloud-build/builds?project=test-p&region=us-central1"

        page_cd = MagicMock()
        page_cd.url = "https://console.cloud.google.com/deploy/delivery-pipelines/us-central1/conductor-v3-pipeline?project=test-p"

        page_cr = MagicMock()
        page_cr.url = "https://console.cloud.google.com/run/detail/us-central1/conductor-v3-backend-prod?project=test-p"

        page_ba = MagicMock()
        page_ba.url = "https://console.cloud.google.com/security/binary-authorization?project=test-p"

        page_ar = MagicMock()
        page_ar.url = "https://console.cloud.google.com/artifacts/docker/test-p/us-central1/conductor-repo?project=test-p"

        page_ah = MagicMock()
        page_ah.url = "https://console.cloud.google.com/apphub/applications/details/us-central1/conductor-app?project=test-p"

        # Generic connections page appears FIRST
        page_dc_conn = MagicMock()
        page_dc_conn.url = "https://console.cloud.google.com/developer-connect/connections?project=test-p"

        # Specific insights page appears SECOND
        page_dc_insights = MagicMock()
        page_dc_insights.url = "https://console.cloud.google.com/cloud-hub/deployments?project=test-p"

        page_cd9 = MagicMock()
        page_cd9.url = "https://console.cloud.google.com/deploy/delivery-pipelines/us-central1/conductor-v3-pipeline?project=test-p"

        mock_context.pages = [
            page_ws, page_cb, page_cd, page_cr, page_ba, page_ar, page_ah,
            page_dc_conn, page_dc_insights, page_cd9,
        ]

        tabs = build_tab_registry(project_id="test-p", region="us-central1")
        with patch("scripts.demo_autopilot.probe_cdp_endpoint", return_value=(True, "CDP ready")):
            ctrl.initialize(tabs)

        # Tab 8 should have matched page_dc_insights directly via specific keyword, without reload
        assert ctrl.pages[8] == page_dc_insights
        page_dc_insights.goto.assert_not_called()

    def test_revert_state_resets_all_nine_dedicated_tabs(self):
        """Validates that revert_state restores baseline URLs and live pages for all dedicated tabs (2, 3, 4, 5, 6, 7, 8, 9)."""
        auto = DemonstrationAutopilot(dry_run=False, auto_cleanup=False)
        mock_controller = MagicMock()
        mock_controller.dry_run = False
        mock_pages = {i: MagicMock() for i in range(1, 10)}
        mock_controller.pages = mock_pages
        auto.browser_controller = mock_controller

        with patch("subprocess.run") as mock_sub:
            mock_sub.return_value = MagicMock(returncode=0, stdout="", stderr="")
            auto.revert_state(quiet=True, cancel_rollouts=True)

        nav_calls = mock_controller.navigate_tab.call_args_list
        nav_tabs = [call[0][0] for call in nav_calls]

        for expected_tab in [2, 3, 4, 5, 6, 7, 8, 9]:
            assert expected_tab in nav_tabs, f"Expected tab {expected_tab} to be reset in revert_state"

        # Verify Tab 4 Cloud Run URL
        expected_cr_url = f"https://console.cloud.google.com/run/detail/{auto.region}/conductor-v3-backend-prod?project={auto.project_id}"
        assert auto.tabs[4].url == expected_cr_url
        assert ((4, expected_cr_url),) in nav_calls

        # Verify Tab 5 Binary Authorization URL
        expected_ba_url = f"https://console.cloud.google.com/security/binary-authorization?project={auto.project_id}"
        assert auto.tabs[5].url == expected_ba_url
        assert ((5, expected_ba_url),) in nav_calls

        # Verify Tab 7 App Hub URL
        expected_ah_url = f"https://pantheon.corp.google.com/apphub/applications/details/{auto.region}/conductor-app?project={auto.project_id}"
        assert auto.tabs[7].url == expected_ah_url
        assert ((7, expected_ah_url),) in nav_calls

        # Verify Tab 8 Cloud Hub Deployments URL
        expected_dci_url = f"https://console.cloud.google.com/cloud-hub/deployments?project={auto.project_id}"
        assert auto.tabs[8].url == expected_dci_url
        assert ((8, expected_dci_url),) in nav_calls

    def test_apply_target_environment_method_and_function(self):
        """Validates apply_target_environment method on DemonstrationAutopilot and module function."""
        auto = DemonstrationAutopilot(dry_run=True, project_id="orig-proj", region="us-central1")
        assert "orig-proj" in auto.tabs[7].url
        assert "orig-proj" in auto.tabs[8].url

        # Test DemonstrationAutopilot.apply_target_environment
        new_tabs = auto.apply_target_environment(
            project_id="target-proj-999",
            region="europe-west1",
            workstation_host="new-ws.cloudworkstations.dev",
        )
        assert auto.project_id == "target-proj-999"
        assert auto.region == "europe-west1"
        assert auto.workstation_host == "new-ws.cloudworkstations.dev"
        assert "target-proj-999" in auto.untrusted_image
        assert "europe-west1" in auto.untrusted_image

        # Verify Tab 7 App Hub details canonical URL
        expected_ah = "https://pantheon.corp.google.com/apphub/applications/details/europe-west1/conductor-app?project=target-proj-999"
        assert auto.tabs[7].url == expected_ah
        assert new_tabs[7].url == expected_ah

        # Verify Tab 8 Cloud Hub Deployments canonical URL and name
        expected_ch = "https://console.cloud.google.com/cloud-hub/deployments?project=target-proj-999"
        assert auto.tabs[8].url == expected_ch
        assert new_tabs[8].url == expected_ch
        assert auto.tabs[8].name == "Developer Connect Insights / Cloud Hub Deployments"

        # Test module-level apply_target_environment with dict
        tab_dict = build_tab_registry(project_id="dict-proj", region="asia-northeast1")
        apply_target_environment(
            tab_dict,
            project_id="updated-dict-proj",
            region="us-east4",
        )
        assert "apphub/applications/details/us-east4/conductor-app?project=updated-dict-proj" in tab_dict[7].url
        assert "cloud-hub/deployments?project=updated-dict-proj" in tab_dict[8].url
        assert tab_dict[8].name == "Developer Connect Insights / Cloud Hub Deployments"

        # Test module-level apply_target_environment delegating to autopilot instance
        apply_target_environment(
            auto,
            project_id="final-proj",
            region="us-west1",
        )
        assert auto.project_id == "final-proj"
        assert "apphub/applications/details/us-west1/conductor-app?project=final-proj" in auto.tabs[7].url
        assert "cloud-hub/deployments?project=final-proj" in auto.tabs[8].url

        # Test dictionary preservation: updating only region preserves custom project_id
        dict_custom = build_tab_registry(project_id="custom-corp", region="us-central1")
        apply_target_environment(dict_custom, region="europe-west1")
        assert "apphub/applications/details/europe-west1/conductor-app?project=custom-corp" in dict_custom[7].url
        assert "cloud-hub/deployments?project=custom-corp" in dict_custom[8].url

        # Test dictionary preservation: updating only project_id preserves custom region
        apply_target_environment(dict_custom, project_id="new-corp-id")
        assert "apphub/applications/details/europe-west1/conductor-app?project=new-corp-id" in dict_custom[7].url
        assert "cloud-hub/deployments?project=new-corp-id" in dict_custom[8].url

        # Test dictionary from empty dict initializes all 9 tabs with defaults
        empty_dict = {}
        apply_target_environment(empty_dict)
        assert len(empty_dict) == 9
        assert "apphub/applications/details/" in empty_dict[7].url
        assert "cloud-hub/deployments" in empty_dict[8].url

    def test_cdp_launch_browser_prioritizes_stale_developer_connect_over_unrelated_cloud_hub(self):
        """Validates that Tab 8 discovery prioritizes stale developer-connect over unrelated cloud-hub pages."""
        ctrl = BrowserController(dry_run=False, cdp="http://127.0.0.1:9222")
        mock_pw = MagicMock()
        mock_browser = MagicMock()
        mock_context = MagicMock()
        mock_pw.chromium.connect_over_cdp.return_value = mock_browser
        mock_browser.contexts = [mock_context]
        ctrl.playwright = mock_pw

        # Setup pages where an unrelated cloud-hub page and a stale developer-connect page are present
        page_ws = MagicMock()
        page_ws.url = "https://nokia-ebc-demo.cluster-d5k7c4kx5zhhyx4wywsbmhwqvm.cloudworkstations.dev"

        page_cb = MagicMock()
        page_cb.url = "https://console.cloud.google.com/cloud-build/builds?project=test-p&region=us-central1"

        page_cd = MagicMock()
        page_cd.url = "https://console.cloud.google.com/deploy/delivery-pipelines/us-central1/conductor-v3-pipeline?project=test-p"

        page_cr = MagicMock()
        page_cr.url = "https://console.cloud.google.com/run/detail/us-central1/conductor-v3-backend-prod?project=test-p"

        page_ba = MagicMock()
        page_ba.url = "https://console.cloud.google.com/security/binary-authorization?project=test-p"

        page_ar = MagicMock()
        page_ar.url = "https://console.cloud.google.com/artifacts/docker/test-p/us-central1/conductor-repo?project=test-p"

        page_ah = MagicMock()
        page_ah.url = "https://console.cloud.google.com/apphub/applications/details/us-central1/conductor-app?project=test-p"

        # Unrelated cloud-hub page (e.g. services)
        page_unrelated_ch = MagicMock()
        page_unrelated_ch.url = "https://console.cloud.google.com/cloud-hub/services?project=test-p"

        # Stale Tab 8 page (developer-connect insights)
        page_stale_dci = MagicMock()
        page_stale_dci.url = "https://console.cloud.google.com/developer-connect/insights?project=test-p"

        page_cd9 = MagicMock()
        page_cd9.url = "https://console.cloud.google.com/deploy/delivery-pipelines/us-central1/conductor-v3-pipeline?project=test-p"

        mock_context.pages = [
            page_ws, page_cb, page_cd, page_cr, page_ba, page_ar, page_ah,
            page_unrelated_ch, page_stale_dci, page_cd9,
        ]

        tabs = build_tab_registry(project_id="test-p", region="us-central1")
        with patch("scripts.demo_autopilot.probe_cdp_endpoint", return_value=(True, "CDP ready")):
            ctrl.initialize(tabs)

        # Tab 8 should match page_stale_dci and reset it to cloud-hub/deployments, NOT hijack page_unrelated_ch
        assert ctrl.pages[8] == page_stale_dci
        page_stale_dci.goto.assert_called_once_with(tabs[8].url, timeout=25000, wait_until="domcontentloaded")
        page_unrelated_ch.goto.assert_not_called()

    def test_tab_8_tab_keyword_does_not_hijack_unrelated_cloud_deploy_page(self):
        """Validates that Tab 8 tab_keyword is cloud-hub and does not match unrelated Cloud Deploy pages."""
        ctrl = BrowserController(dry_run=False, cdp="http://127.0.0.1:9222")
        mock_pw = MagicMock()
        mock_browser = MagicMock()
        mock_context = MagicMock()
        mock_pw.chromium.connect_over_cdp.return_value = mock_browser
        mock_browser.contexts = [mock_context]
        ctrl.playwright = mock_pw

        # Setup pages where an unrelated Cloud Deploy page is present, but NO cloud-hub or developer-connect page
        page_ws = MagicMock()
        page_ws.url = "https://nokia-ebc-demo.cluster-d5k7c4kx5zhhyx4wywsbmhwqvm.cloudworkstations.dev"

        page_cb = MagicMock()
        page_cb.url = "https://console.cloud.google.com/cloud-build/builds?project=test-p&region=us-central1"

        page_cd = MagicMock()
        page_cd.url = "https://console.cloud.google.com/deploy/delivery-pipelines/us-central1/conductor-v3-pipeline?project=test-p"

        page_cr = MagicMock()
        page_cr.url = "https://console.cloud.google.com/run/detail/us-central1/conductor-v3-backend-prod?project=test-p"

        page_ba = MagicMock()
        page_ba.url = "https://console.cloud.google.com/security/binary-authorization?project=test-p"

        page_ar = MagicMock()
        page_ar.url = "https://console.cloud.google.com/artifacts/docker/test-p/us-central1/conductor-repo?project=test-p"

        page_ah = MagicMock()
        page_ah.url = "https://console.cloud.google.com/apphub/applications/details/us-central1/conductor-app?project=test-p"

        # Unrelated Cloud Deploy page (not Tab 8)
        page_unrelated_deploy = MagicMock()
        page_unrelated_deploy.url = "https://console.cloud.google.com/deploy/delivery-pipelines/us-central1/other-pipeline?project=test-p"

        page_blank = MagicMock()
        page_blank.url = "about:blank"

        mock_context.pages = [
            page_ws, page_cb, page_cd, page_cr, page_ba, page_ar, page_ah,
            page_unrelated_deploy, page_blank,
        ]

        tabs = build_tab_registry(project_id="test-p", region="us-central1")
        # Only initialize tabs 1-8 for this test
        sub_tabs = {k: v for k, v in tabs.items() if k <= 8}
        with patch("scripts.demo_autopilot.probe_cdp_endpoint", return_value=(True, "CDP ready")):
            ctrl.initialize(sub_tabs)

        # Tab 8 should NOT have matched page_unrelated_deploy
        assert ctrl.pages[8] != page_unrelated_deploy
        page_unrelated_deploy.goto.assert_not_called()

    def test_keystroke_engine_clear_screen_writes_to_output_stream(self):
        """Validates that KeystrokeEngine.clear_screen writes ANSI clear sequence to custom output_stream."""
        engine = KeystrokeEngine(pacing=PACING_PRESETS["fast"], dry_run=False, browser_controller=None, target_tab_id=1)
        stream = io.StringIO()
        engine.clear_screen(inject_browser=False, output_stream=stream)
        output = stream.getvalue()
        assert "\033[H\033[2J" in output

    def test_browser_controller_tab_7_accepts_both_pantheon_and_console_domains(self):
        """Validates that BrowserController Tab 7 accepts both pantheon and console domains without reset."""
        tabs = build_tab_registry(project_id="test-p", region="us-central1")

        # Case 1: Tab 7 on pantheon.corp.google.com
        ctrl_pantheon = BrowserController(dry_run=False, cdp="http://127.0.0.1:9222")
        mock_pw = MagicMock()
        mock_browser = MagicMock()
        mock_ctx = MagicMock()
        mock_pw.chromium.connect_over_cdp.return_value = mock_browser
        mock_browser.contexts = [mock_ctx]
        ctrl_pantheon.playwright = mock_pw

        page_ah_pantheon = MagicMock()
        page_ah_pantheon.url = "https://pantheon.corp.google.com/apphub/applications/details/us-central1/conductor-app?project=test-p"
        mock_ctx.pages = [page_ah_pantheon]

        with patch("scripts.demo_autopilot.probe_cdp_endpoint", return_value=(True, "CDP ready")):
            ctrl_pantheon.initialize({7: tabs[7]})

        assert ctrl_pantheon.pages[7] == page_ah_pantheon
        page_ah_pantheon.goto.assert_not_called()

        # Case 2: Tab 7 on console.cloud.google.com
        ctrl_console = BrowserController(dry_run=False, cdp="http://127.0.0.1:9222")
        ctrl_console.playwright = mock_pw

        page_ah_console = MagicMock()
        page_ah_console.url = "https://console.cloud.google.com/apphub/applications/details/us-central1/conductor-app?project=test-p"
        mock_ctx.pages = [page_ah_console]

        with patch("scripts.demo_autopilot.probe_cdp_endpoint", return_value=(True, "CDP ready")):
            ctrl_console.initialize({7: tabs[7]})

        assert ctrl_console.pages[7] == page_ah_console
        page_ah_console.goto.assert_not_called()

    def test_browser_controller_tab_7_resets_generic_and_external_domains(self):
        """Validates that BrowserController Tab 7 resets generic routes or invalid domains to canonical URL."""
        tabs = build_tab_registry(project_id="test-p", region="us-central1")
        mock_pw = MagicMock()
        mock_browser = MagicMock()
        mock_ctx = MagicMock()
        mock_pw.chromium.connect_over_cdp.return_value = mock_browser
        mock_browser.contexts = [mock_ctx]

        # Case 1: Generic apphub route on pantheon
        ctrl1 = BrowserController(dry_run=False, cdp="http://127.0.0.1:9222")
        ctrl1.playwright = mock_pw
        page_generic_pantheon = MagicMock()
        page_generic_pantheon.url = "https://pantheon.corp.google.com/apphub?project=test-p"
        mock_ctx.pages = [page_generic_pantheon]

        with patch("scripts.demo_autopilot.probe_cdp_endpoint", return_value=(True, "CDP ready")):
            ctrl1.initialize({7: tabs[7]})

        page_generic_pantheon.goto.assert_called_once_with(tabs[7].url, timeout=25000, wait_until="domcontentloaded")

        # Case 2: External domain with conductor-app in path
        ctrl2 = BrowserController(dry_run=False, cdp="http://127.0.0.1:9222")
        ctrl2.playwright = mock_pw
        page_external = MagicMock()
        page_external.url = "https://example.com/apphub/applications/details/us-central1/conductor-app?project=test-p"
        mock_ctx.pages = [page_external]

        with patch("scripts.demo_autopilot.probe_cdp_endpoint", return_value=(True, "CDP ready")):
            ctrl2.initialize({7: tabs[7]})

        page_external.goto.assert_called_once_with(tabs[7].url, timeout=25000, wait_until="domcontentloaded")

        # Case 3: Unrelated application details on console.cloud.google.com
        ctrl3 = BrowserController(dry_run=False, cdp="http://127.0.0.1:9222")
        ctrl3.playwright = mock_pw
        page_other_console = MagicMock()
        page_other_console.url = "https://console.cloud.google.com/apphub/applications/details/us-central1/other-app?project=test-p"
        mock_ctx.pages = [page_other_console]

        with patch("scripts.demo_autopilot.probe_cdp_endpoint", return_value=(True, "CDP ready")):
            ctrl3.initialize({7: tabs[7]})

        page_other_console.goto.assert_called_once_with(tabs[7].url, timeout=25000, wait_until="domcontentloaded")

        # Case 4: Unrelated application details on pantheon.corp.google.com
        ctrl4 = BrowserController(dry_run=False, cdp="http://127.0.0.1:9222")
        ctrl4.playwright = mock_pw
        page_other_pantheon = MagicMock()
        page_other_pantheon.url = "https://pantheon.corp.google.com/apphub/applications/details/us-central1/other-app?project=test-p"
        mock_ctx.pages = [page_other_pantheon]

        with patch("scripts.demo_autopilot.probe_cdp_endpoint", return_value=(True, "CDP ready")):
            ctrl4.initialize({7: tabs[7]})

        page_other_pantheon.goto.assert_called_once_with(tabs[7].url, timeout=25000, wait_until="domcontentloaded")

        # Case 5: Nested service subroute on pantheon
        ctrl5 = BrowserController(dry_run=False, cdp="http://127.0.0.1:9222")
        ctrl5.playwright = mock_pw
        page_nested_pantheon = MagicMock()
        page_nested_pantheon.url = "https://pantheon.corp.google.com/apphub/applications/details/us-central1/conductor-app/services/conductor-db?project=test-p"
        mock_ctx.pages = [page_nested_pantheon]

        with patch("scripts.demo_autopilot.probe_cdp_endpoint", return_value=(True, "CDP ready")):
            ctrl5.initialize({7: tabs[7]})

        page_nested_pantheon.goto.assert_called_once_with(tabs[7].url, timeout=25000, wait_until="domcontentloaded")

        # Case 6: Nested workload subroute on console.cloud.google.com
        ctrl6 = BrowserController(dry_run=False, cdp="http://127.0.0.1:9222")
        ctrl6.playwright = mock_pw
        page_nested_console = MagicMock()
        page_nested_console.url = "https://console.cloud.google.com/apphub/applications/details/us-central1/conductor-app/workloads/conductor-workload?project=test-p"
        mock_ctx.pages = [page_nested_console]

        with patch("scripts.demo_autopilot.probe_cdp_endpoint", return_value=(True, "CDP ready")):
            ctrl6.initialize({7: tabs[7]})

        page_nested_console.goto.assert_called_once_with(tabs[7].url, timeout=25000, wait_until="domcontentloaded")

        # Case 7: Edit subroute on pantheon
        ctrl7 = BrowserController(dry_run=False, cdp="http://127.0.0.1:9222")
        ctrl7.playwright = mock_pw
        page_nested_edit = MagicMock()
        page_nested_edit.url = "https://pantheon.corp.google.com/apphub/applications/details/us-central1/conductor-app/edit?project=test-p"
        mock_ctx.pages = [page_nested_edit]

        with patch("scripts.demo_autopilot.probe_cdp_endpoint", return_value=(True, "CDP ready")):
            ctrl7.initialize({7: tabs[7]})

        page_nested_edit.goto.assert_called_once_with(tabs[7].url, timeout=25000, wait_until="domcontentloaded")


class TestDemoAutopilotPreflight:
    """Validates pre-flight checks for IAM capabilities and Security Command Center service enablement."""

    def test_resourcemanager_folders_get_iam_policy_check(self):
        """Validates pass/fail behavior for resourcemanager.folders.getIamPolicy check."""
        from scripts.demo_autopilot import probe_iam_permissions, run_preflight_check

        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.__enter__.return_value = mock_resp

        # Happy path: roles/iam.securityReviewer granting resourcemanager.folders.getIamPolicy is present
        policy_happy = {
            "bindings": [
                {"role": "roles/iam.securityReviewer", "members": ["user:test@example.com"]},
                {"role": "roles/securitycenter.assetsViewer", "members": ["user:test@example.com"]},
            ]
        }
        with patch("scripts.demo_autopilot.subprocess.run", return_value=MagicMock(returncode=0, stdout=json.dumps(policy_happy))):
            sr_ok, av_ok, details = probe_iam_permissions(project_id="riccardo-blog-test-v1")
            assert sr_ok is True
            assert details["resourcemanager.folders.getIamPolicy"] is True

        # Permission-denied / absent scenario: roles/iam.securityReviewer is missing
        policy_missing_sr = {
            "bindings": [
                {"role": "roles/securitycenter.assetsViewer", "members": ["user:test@example.com"]},
            ]
        }
        with patch("scripts.demo_autopilot.subprocess.run", return_value=MagicMock(returncode=0, stdout=json.dumps(policy_missing_sr))):
            sr_ok, av_ok, details = probe_iam_permissions(project_id="riccardo-blog-test-v1")
            assert sr_ok is False
            assert details["resourcemanager.folders.getIamPolicy"] is False

        # Subprocess execution failure / permission denied on get-iam-policy
        with patch("scripts.demo_autopilot.subprocess.run", return_value=MagicMock(returncode=1, stdout="", stderr="Permission denied")):
            sr_ok, av_ok, details = probe_iam_permissions(project_id="riccardo-blog-test-v1")
            assert sr_ok is False
            assert details["resourcemanager.folders.getIamPolicy"] is False

        # Empty policy scenario: empty JSON object must NOT pass
        with patch("scripts.demo_autopilot.subprocess.run", return_value=MagicMock(returncode=0, stdout="{}")):
            sr_ok, av_ok, details = probe_iam_permissions(project_id="riccardo-blog-test-v1")
            assert sr_ok is False
            assert details["resourcemanager.folders.getIamPolicy"] is False

        # False-positive prevention: roles/editor and roles/owner do NOT grant resourcemanager.folders.getIamPolicy
        policy_editor_owner = {
            "bindings": [
                {"role": "roles/editor", "members": ["user:test@example.com"]},
                {"role": "roles/owner", "members": ["user:test@example.com"]},
            ]
        }
        with patch("scripts.demo_autopilot.subprocess.run", return_value=MagicMock(returncode=0, stdout=json.dumps(policy_editor_owner))):
            sr_ok, av_ok, details = probe_iam_permissions(project_id="riccardo-blog-test-v1")
            assert sr_ok is False
            assert details["resourcemanager.folders.getIamPolicy"] is False

        # Timeout scenario: subprocess timeout on get-iam-policy fails gracefully
        with patch("scripts.demo_autopilot.subprocess.run", side_effect=subprocess.TimeoutExpired(cmd=["gcloud"], timeout=8.0)):
            sr_ok, av_ok, details = probe_iam_permissions(project_id="riccardo-blog-test-v1")
            assert sr_ok is False
            assert details["resourcemanager.folders.getIamPolicy"] is False
            assert "error" in details

        # Invalid JSON scenario: malformed output fails gracefully
        with patch("scripts.demo_autopilot.subprocess.run", return_value=MagicMock(returncode=0, stdout="not valid json")):
            sr_ok, av_ok, details = probe_iam_permissions(project_id="riccardo-blog-test-v1")
            assert sr_ok is False
            assert details["resourcemanager.folders.getIamPolicy"] is False
            assert "error" in details

        # Substring false-positive prevention: role name appearing only in condition description or member email must NOT pass
        policy_substring_condition = {
            "bindings": [
                {
                    "role": "roles/viewer",
                    "members": ["serviceAccount:roles/iam.securityReviewer@example.iam.gserviceaccount.com"],
                    "condition": {
                        "title": "audit_exclusion",
                        "description": "Exempt from roles/iam.securityReviewer requirement",
                        "expression": "request.auth != null",
                    },
                }
            ]
        }
        with patch("scripts.demo_autopilot.subprocess.run", return_value=MagicMock(returncode=0, stdout=json.dumps(policy_substring_condition))):
            sr_ok, av_ok, details = probe_iam_permissions(project_id="riccardo-blog-test-v1")
            assert sr_ok is False
            assert details["resourcemanager.folders.getIamPolicy"] is False

        # Substring false-positive prevention: custom role prefix match must NOT pass
        policy_custom_role = {
            "bindings": [
                {"role": "roles/iam.securityReviewerCustom", "members": ["user:test@example.com"]},
            ]
        }
        with patch("scripts.demo_autopilot.subprocess.run", return_value=MagicMock(returncode=0, stdout=json.dumps(policy_custom_role))):
            sr_ok, av_ok, details = probe_iam_permissions(project_id="riccardo-blog-test-v1")
            assert sr_ok is False
            assert details["resourcemanager.folders.getIamPolicy"] is False

        # Null/None fields scenario: policy containing null bindings, permissions, or roles must parse safely
        policy_null_fields = {
            "bindings": [
                {"role": "roles/iam.securityReviewer", "permissions": None},
            ],
            "roles": None,
            "permissions": None,
        }
        with patch("scripts.demo_autopilot.subprocess.run", return_value=MagicMock(returncode=0, stdout=json.dumps(policy_null_fields))):
            sr_ok, av_ok, details = probe_iam_permissions(project_id="riccardo-blog-test-v1")
            assert sr_ok is True
            assert details["resourcemanager.folders.getIamPolicy"] is True

        # Non-dict JSON scenario: top-level JSON array must fail gracefully with descriptive error
        with patch("scripts.demo_autopilot.subprocess.run", return_value=MagicMock(returncode=0, stdout="[1, 2, 3]")):
            sr_ok, av_ok, details = probe_iam_permissions(project_id="riccardo-blog-test-v1")
            assert sr_ok is False
            assert details["resourcemanager.folders.getIamPolicy"] is False
            assert details["error"] == "IAM policy JSON is not an object"

        # Empty stdout with exit code 0 scenario: must fail gracefully with descriptive error
        with patch("scripts.demo_autopilot.subprocess.run", return_value=MagicMock(returncode=0, stdout="   \n", stderr="")):
            sr_ok, av_ok, details = probe_iam_permissions(project_id="riccardo-blog-test-v1")
            assert sr_ok is False
            assert details["resourcemanager.folders.getIamPolicy"] is False
            assert details["error"] == "Empty IAM policy output"

        # Integration with run_preflight_check: missing resourcemanager.folders.getIamPolicy blocks readiness
        def mock_subprocess_run(cmd, *args, **kwargs):
            if "projects" in cmd and "get-iam-policy" in cmd:
                return MagicMock(returncode=0, stdout=json.dumps(policy_missing_sr))
            if "scc" in cmd and "manage" in cmd and "services" in cmd:
                return MagicMock(returncode=0, stdout=json.dumps({"effectiveEnablementState": "ENABLED"}))
            return MagicMock(returncode=0, stdout="{}")

        with patch("scripts.demo_autopilot.probe_cloud_workstation", return_value=(True, "running", {"state": "STATE_RUNNING"})), \
             patch("scripts.demo_autopilot.subprocess.run", side_effect=mock_subprocess_run), \
             patch("scripts.demo_autopilot.urllib.request.urlopen", return_value=mock_resp):
            ok, results = run_preflight_check(quiet=True)
            assert ok is False
            assert results["surface_7_security_governance"]["status"] == "FAIL"
            assert "resourcemanager.folders.getIamPolicy" in results["surface_7_security_governance"]["guidance"]
            assert results["iam_permissions"]["status"] == "FAIL"
            assert results["iam_permissions"]["resourcemanager_folders_getIamPolicy"] is False

    def test_cloudasset_search_enrichment_resource_owners_check(self):
        """Validates pass/fail behavior for cloudasset.assets.searchEnrichmentResourceOwners check."""
        from scripts.demo_autopilot import probe_iam_permissions, run_preflight_check

        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.__enter__.return_value = mock_resp

        # Happy path: roles/securitycenter.assetsViewer granting cloudasset.assets.searchEnrichmentResourceOwners
        policy_happy = {
            "bindings": [
                {"role": "roles/iam.securityReviewer", "members": ["user:test@example.com"]},
                {"role": "roles/securitycenter.assetsViewer", "members": ["user:test@example.com"]},
            ]
        }
        with patch("scripts.demo_autopilot.subprocess.run", return_value=MagicMock(returncode=0, stdout=json.dumps(policy_happy))):
            sr_ok, av_ok, details = probe_iam_permissions(project_id="riccardo-blog-test-v1")
            assert av_ok is True
            assert details["cloudasset.assets.searchEnrichmentResourceOwners"] is True

        # Permission-denied / absent scenario: roles/securitycenter.assetsViewer is missing
        policy_missing_av = {
            "bindings": [
                {"role": "roles/iam.securityReviewer", "members": ["user:test@example.com"]},
            ]
        }
        with patch("scripts.demo_autopilot.subprocess.run", return_value=MagicMock(returncode=0, stdout=json.dumps(policy_missing_av))):
            sr_ok, av_ok, details = probe_iam_permissions(project_id="riccardo-blog-test-v1")
            assert av_ok is False
            assert details["cloudasset.assets.searchEnrichmentResourceOwners"] is False

        # Empty policy scenario: empty JSON object must NOT pass
        with patch("scripts.demo_autopilot.subprocess.run", return_value=MagicMock(returncode=0, stdout="{}")):
            sr_ok, av_ok, details = probe_iam_permissions(project_id="riccardo-blog-test-v1")
            assert av_ok is False
            assert details["cloudasset.assets.searchEnrichmentResourceOwners"] is False

        # False-positive prevention: roles/editor and roles/owner do NOT grant cloudasset.assets.searchEnrichmentResourceOwners
        policy_editor_owner = {
            "bindings": [
                {"role": "roles/editor", "members": ["user:test@example.com"]},
                {"role": "roles/owner", "members": ["user:test@example.com"]},
            ]
        }
        with patch("scripts.demo_autopilot.subprocess.run", return_value=MagicMock(returncode=0, stdout=json.dumps(policy_editor_owner))):
            sr_ok, av_ok, details = probe_iam_permissions(project_id="riccardo-blog-test-v1")
            assert av_ok is False
            assert details["cloudasset.assets.searchEnrichmentResourceOwners"] is False

        # Timeout scenario: subprocess timeout on get-iam-policy fails gracefully
        with patch("scripts.demo_autopilot.subprocess.run", side_effect=subprocess.TimeoutExpired(cmd=["gcloud"], timeout=8.0)):
            sr_ok, av_ok, details = probe_iam_permissions(project_id="riccardo-blog-test-v1")
            assert av_ok is False
            assert details["cloudasset.assets.searchEnrichmentResourceOwners"] is False
            assert "error" in details

        # Invalid JSON scenario: malformed output fails gracefully
        with patch("scripts.demo_autopilot.subprocess.run", return_value=MagicMock(returncode=0, stdout="not valid json")):
            sr_ok, av_ok, details = probe_iam_permissions(project_id="riccardo-blog-test-v1")
            assert av_ok is False
            assert details["cloudasset.assets.searchEnrichmentResourceOwners"] is False
            assert "error" in details

        # Substring false-positive prevention: role name appearing only in condition description or member email must NOT pass
        policy_substring_condition = {
            "bindings": [
                {
                    "role": "roles/viewer",
                    "members": ["serviceAccount:roles/securitycenter.assetsViewer@example.iam.gserviceaccount.com"],
                    "condition": {
                        "title": "audit_exclusion",
                        "description": "Exempt from roles/securitycenter.assetsViewer and cloudasset.assets.searchEnrichmentResourceOwners requirement",
                        "expression": "request.auth != null",
                    },
                }
            ]
        }
        with patch("scripts.demo_autopilot.subprocess.run", return_value=MagicMock(returncode=0, stdout=json.dumps(policy_substring_condition))):
            sr_ok, av_ok, details = probe_iam_permissions(project_id="riccardo-blog-test-v1")
            assert av_ok is False
            assert details["cloudasset.assets.searchEnrichmentResourceOwners"] is False

        # Substring false-positive prevention: custom role prefix match must NOT pass
        policy_custom_role = {
            "bindings": [
                {"role": "roles/securitycenter.assetsViewerCustom", "members": ["user:test@example.com"]},
            ]
        }
        with patch("scripts.demo_autopilot.subprocess.run", return_value=MagicMock(returncode=0, stdout=json.dumps(policy_custom_role))):
            sr_ok, av_ok, details = probe_iam_permissions(project_id="riccardo-blog-test-v1")
            assert av_ok is False
            assert details["cloudasset.assets.searchEnrichmentResourceOwners"] is False

        # Null/None fields scenario: policy containing null bindings, permissions, or roles must parse safely
        policy_null_fields = {
            "bindings": [
                {"role": "roles/securitycenter.assetsViewer", "permissions": None},
            ],
            "roles": None,
            "permissions": None,
        }
        with patch("scripts.demo_autopilot.subprocess.run", return_value=MagicMock(returncode=0, stdout=json.dumps(policy_null_fields))):
            sr_ok, av_ok, details = probe_iam_permissions(project_id="riccardo-blog-test-v1")
            assert av_ok is True
            assert details["cloudasset.assets.searchEnrichmentResourceOwners"] is True

        # Non-dict JSON scenario: top-level JSON array must fail gracefully with descriptive error
        with patch("scripts.demo_autopilot.subprocess.run", return_value=MagicMock(returncode=0, stdout="[1, 2, 3]")):
            sr_ok, av_ok, details = probe_iam_permissions(project_id="riccardo-blog-test-v1")
            assert av_ok is False
            assert details["cloudasset.assets.searchEnrichmentResourceOwners"] is False
            assert details["error"] == "IAM policy JSON is not an object"

        # Empty stdout with exit code 0 scenario: must fail gracefully with descriptive error
        with patch("scripts.demo_autopilot.subprocess.run", return_value=MagicMock(returncode=0, stdout="   \n", stderr="")):
            sr_ok, av_ok, details = probe_iam_permissions(project_id="riccardo-blog-test-v1")
            assert av_ok is False
            assert details["cloudasset.assets.searchEnrichmentResourceOwners"] is False
            assert details["error"] == "Empty IAM policy output"

        # Integration with run_preflight_check: missing cloudasset.assets.searchEnrichmentResourceOwners blocks readiness
        def mock_subprocess_run(cmd, *args, **kwargs):
            if "projects" in cmd and "get-iam-policy" in cmd:
                return MagicMock(returncode=0, stdout=json.dumps(policy_missing_av))
            if "scc" in cmd and "manage" in cmd and "services" in cmd:
                return MagicMock(returncode=0, stdout=json.dumps({"effectiveEnablementState": "ENABLED"}))
            return MagicMock(returncode=0, stdout="{}")

        with patch("scripts.demo_autopilot.probe_cloud_workstation", return_value=(True, "running", {"state": "STATE_RUNNING"})), \
             patch("scripts.demo_autopilot.subprocess.run", side_effect=mock_subprocess_run), \
             patch("scripts.demo_autopilot.urllib.request.urlopen", return_value=mock_resp):
            ok, results = run_preflight_check(quiet=True)
            assert ok is False
            assert results["surface_7_security_governance"]["status"] == "FAIL"
            assert "cloudasset.assets.searchEnrichmentResourceOwners" in results["surface_7_security_governance"]["guidance"]
            assert results["iam_permissions"]["status"] == "FAIL"
            assert results["iam_permissions"]["cloudasset_assets_searchEnrichmentResourceOwners"] is False

    def test_artifact_guard_service_enablement_check(self):
        """Validates pass/fail behavior for ARTIFACT_GUARD service enablement check."""
        from scripts.demo_autopilot import probe_artifact_guard_service, run_preflight_check

        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.__enter__.return_value = mock_resp

        # Happy path 1: gcloud scc manage services describe returns ENABLED
        scc_happy = {
            "name": "projects/105792947502/locations/global/securityCenterServices/ARTIFACT_GUARD",
            "effectiveEnablementState": "ENABLED",
        }
        with patch("scripts.demo_autopilot.subprocess.run", return_value=MagicMock(returncode=0, stdout=json.dumps(scc_happy))):
            is_enabled, state, details = probe_artifact_guard_service(project_id="riccardo-blog-test-v1")
            assert is_enabled is True
            assert state == "ENABLED"

        # Happy path 2: gcloud scc unsupported / fails, falls back to securitycentermanagement.googleapis.com REST API
        def mock_scc_fallback(cmd, *args, **kwargs):
            if "scc" in cmd and "describe" in cmd:
                return MagicMock(returncode=1, stdout="", stderr="'ARTIFACT_GUARD' is not a valid service name")
            if "auth" in cmd and "print-access-token" in cmd:
                return MagicMock(returncode=0, stdout="mock-oauth2-token\n")
            if "curl" in cmd:
                return MagicMock(returncode=0, stdout=json.dumps(scc_happy))
            return MagicMock(returncode=0, stdout="{}")

        with patch("scripts.demo_autopilot.subprocess.run", side_effect=mock_scc_fallback):
            is_enabled, state, details = probe_artifact_guard_service(project_id="riccardo-blog-test-v1")
            assert is_enabled is True
            assert state == "ENABLED"
            assert details["source"] == "securitycentermanagement.googleapis.com"

        # Failure scenario: ARTIFACT_GUARD is DISABLED
        scc_disabled = {
            "name": "projects/105792947502/locations/global/securityCenterServices/ARTIFACT_GUARD",
            "effectiveEnablementState": "DISABLED",
        }
        with patch("scripts.demo_autopilot.subprocess.run", return_value=MagicMock(returncode=0, stdout=json.dumps(scc_disabled))):
            is_enabled, state, details = probe_artifact_guard_service(project_id="riccardo-blog-test-v1")
            assert is_enabled is False
            assert state == "DISABLED"

        # Failure scenario: empty JSON output from CLI describe must NOT pass
        with patch("scripts.demo_autopilot.subprocess.run", return_value=MagicMock(returncode=0, stdout="{}")):
            is_enabled, state, details = probe_artifact_guard_service(project_id="riccardo-blog-test-v1")
            assert is_enabled is False
            assert state == "UNKNOWN"

        # Failure scenario: explicit permission denied from SCC CLI
        with patch("scripts.demo_autopilot.subprocess.run", return_value=MagicMock(returncode=1, stdout="", stderr="Permission denied for ARTIFACT_GUARD")):
            is_enabled, state, details = probe_artifact_guard_service(project_id="riccardo-blog-test-v1")
            assert is_enabled is False
            assert state == "PERMISSION_DENIED"
            assert "Permission denied" in details["error"]

        # Failure scenario: REST API returns an error response
        api_error_response = {
            "error": {
                "code": 403,
                "message": "The caller does not have permission",
                "status": "PERMISSION_DENIED",
            }
        }
        def mock_scc_api_error(cmd, *args, **kwargs):
            if "scc" in cmd and "describe" in cmd:
                return MagicMock(returncode=1, stdout="", stderr="not found")
            if "auth" in cmd and "print-access-token" in cmd:
                return MagicMock(returncode=0, stdout="mock-oauth2-token\n")
            if "curl" in cmd:
                return MagicMock(returncode=0, stdout=json.dumps(api_error_response))
            return MagicMock(returncode=0, stdout="{}")

        with patch("scripts.demo_autopilot.subprocess.run", side_effect=mock_scc_api_error):
            is_enabled, state, details = probe_artifact_guard_service(project_id="riccardo-blog-test-v1")
            assert is_enabled is False
            assert state == "ERROR"
            assert "caller does not have permission" in details["error"]

        # Timeout scenario: CLI describe times out
        with patch("scripts.demo_autopilot.subprocess.run", side_effect=subprocess.TimeoutExpired(cmd=["gcloud"], timeout=8.0)):
            is_enabled, state, details = probe_artifact_guard_service(project_id="riccardo-blog-test-v1")
            assert is_enabled is False
            assert state == "UNKNOWN"
            assert "error" in details

        # Failure scenario: token acquisition fails
        def mock_token_failure(cmd, *args, **kwargs):
            if "scc" in cmd and "describe" in cmd:
                return MagicMock(returncode=1, stdout="", stderr="'ARTIFACT_GUARD' is not a valid service name")
            if "auth" in cmd and "print-access-token" in cmd:
                return MagicMock(returncode=1, stdout="", stderr="GCP token refresh failed")
            return MagicMock(returncode=0, stdout="{}")

        with patch("scripts.demo_autopilot.subprocess.run", side_effect=mock_token_failure):
            is_enabled, state, details = probe_artifact_guard_service(project_id="riccardo-blog-test-v1")
            assert is_enabled is False
            assert state == "UNKNOWN"
            assert "GCP token refresh failed" in details["error"]

        # Failure scenario: curl execution failure
        def mock_curl_failure(cmd, *args, **kwargs):
            if "scc" in cmd and "describe" in cmd:
                return MagicMock(returncode=1, stdout="", stderr="'ARTIFACT_GUARD' is not a valid service name")
            if "auth" in cmd and "print-access-token" in cmd:
                return MagicMock(returncode=0, stdout="mock-oauth2-token\n")
            if "curl" in cmd:
                return MagicMock(returncode=7, stdout="", stderr="curl: (7) Failed to connect to host")
            return MagicMock(returncode=0, stdout="{}")

        with patch("scripts.demo_autopilot.subprocess.run", side_effect=mock_curl_failure):
            is_enabled, state, details = probe_artifact_guard_service(project_id="riccardo-blog-test-v1")
            assert is_enabled is False
            assert state == "UNKNOWN"
            assert "Failed to connect" in details["error"]

        # Failure scenario: curl returns malformed JSON (e.g. 502 HTML error)
        def mock_curl_bad_json(cmd, *args, **kwargs):
            if "scc" in cmd and "describe" in cmd:
                return MagicMock(returncode=1, stdout="", stderr="'ARTIFACT_GUARD' is not a valid service name")
            if "auth" in cmd and "print-access-token" in cmd:
                return MagicMock(returncode=0, stdout="mock-oauth2-token\n")
            if "curl" in cmd:
                return MagicMock(returncode=0, stdout="<html>502 Bad Gateway</html>", stderr="")
            return MagicMock(returncode=0, stdout="{}")

        with patch("scripts.demo_autopilot.subprocess.run", side_effect=mock_curl_bad_json):
            is_enabled, state, details = probe_artifact_guard_service(project_id="riccardo-blog-test-v1")
            assert is_enabled is False
            assert state == "ERROR"
            assert "Failed to parse Security Command Center response" in details["error"]

        # Failure scenario: curl returns empty stdout with returncode 0
        def mock_curl_empty_stdout(cmd, *args, **kwargs):
            if "scc" in cmd and "describe" in cmd:
                return MagicMock(returncode=1, stdout="", stderr="'ARTIFACT_GUARD' is not a valid service name")
            if "auth" in cmd and "print-access-token" in cmd:
                return MagicMock(returncode=0, stdout="mock-oauth2-token\n")
            if "curl" in cmd:
                return MagicMock(returncode=0, stdout="   \n", stderr="")
            return MagicMock(returncode=0, stdout="{}")

        with patch("scripts.demo_autopilot.subprocess.run", side_effect=mock_curl_empty_stdout):
            is_enabled, state, details = probe_artifact_guard_service(project_id="riccardo-blog-test-v1")
            assert is_enabled is False
            assert state == "UNKNOWN"
            assert details["error"] == "Empty response from Security Command Center REST API"

        # Failure scenario: curl returns non-dict JSON array
        def mock_curl_json_list(cmd, *args, **kwargs):
            if "scc" in cmd and "describe" in cmd:
                return MagicMock(returncode=1, stdout="", stderr="'ARTIFACT_GUARD' is not a valid service name")
            if "auth" in cmd and "print-access-token" in cmd:
                return MagicMock(returncode=0, stdout="mock-oauth2-token\n")
            if "curl" in cmd:
                return MagicMock(returncode=0, stdout="[1, 2, 3]", stderr="")
            return MagicMock(returncode=0, stdout="{}")

        with patch("scripts.demo_autopilot.subprocess.run", side_effect=mock_curl_json_list):
            is_enabled, state, details = probe_artifact_guard_service(project_id="riccardo-blog-test-v1")
            assert is_enabled is False
            assert state == "ERROR"
            assert details["error"] == "Invalid response format from Security Command Center REST API"

        # Failure scenario: REST API returns non-dict error field
        def mock_curl_string_error(cmd, *args, **kwargs):
            if "scc" in cmd and "describe" in cmd:
                return MagicMock(returncode=1, stdout="", stderr="'ARTIFACT_GUARD' is not a valid service name")
            if "auth" in cmd and "print-access-token" in cmd:
                return MagicMock(returncode=0, stdout="mock-oauth2-token\n")
            if "curl" in cmd:
                return MagicMock(returncode=0, stdout=json.dumps({"error": "Direct string error"}), stderr="")
            return MagicMock(returncode=0, stdout="{}")

        with patch("scripts.demo_autopilot.subprocess.run", side_effect=mock_curl_string_error):
            is_enabled, state, details = probe_artifact_guard_service(project_id="riccardo-blog-test-v1")
            assert is_enabled is False
            assert state == "ERROR"
            assert details["error"] == "Direct string error"

        # Integration with run_preflight_check: disabled ARTIFACT_GUARD blocks readiness
        def mock_subprocess_disabled(cmd, *args, **kwargs):
            if "projects" in cmd and "get-iam-policy" in cmd:
                return MagicMock(returncode=0, stdout=json.dumps({"bindings": [{"role": "roles/iam.securityReviewer"}, {"role": "roles/securitycenter.assetsViewer"}]}))
            if "scc" in cmd and "manage" in cmd and "services" in cmd:
                return MagicMock(returncode=0, stdout=json.dumps(scc_disabled))
            return MagicMock(returncode=0, stdout="{}")

        with patch("scripts.demo_autopilot.probe_cloud_workstation", return_value=(True, "running", {"state": "STATE_RUNNING"})), \
             patch("scripts.demo_autopilot.subprocess.run", side_effect=mock_subprocess_disabled), \
             patch("scripts.demo_autopilot.urllib.request.urlopen", return_value=mock_resp):
            ok, results = run_preflight_check(quiet=True)
            assert ok is False
            assert results["surface_7_security_governance"]["status"] == "FAIL"
            assert "ARTIFACT_GUARD not enabled" in results["surface_7_security_governance"]["message"]
            assert results["artifact_guard"]["status"] == "FAIL"
            assert results["artifact_guard"]["effectiveEnablementState"] == "DISABLED"

    def test_run_preflight_check_security_governance_happy_path(self):
        """Validates that run_preflight_check passes Surface 7 when IAM and ARTIFACT_GUARD are active."""
        from scripts.demo_autopilot import run_preflight_check

        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.__enter__.return_value = mock_resp

        policy_happy = {
            "bindings": [
                {"role": "roles/iam.securityReviewer", "members": ["user:test@example.com"]},
                {"role": "roles/securitycenter.assetsViewer", "members": ["user:test@example.com"]},
            ]
        }
        scc_happy = {
            "name": "projects/105792947502/locations/global/securityCenterServices/ARTIFACT_GUARD",
            "effectiveEnablementState": "ENABLED",
        }

        def mock_subprocess_run(cmd, *args, **kwargs):
            if "projects" in cmd and "get-iam-policy" in cmd:
                return MagicMock(returncode=0, stdout=json.dumps(policy_happy))
            if "scc" in cmd and "manage" in cmd and "services" in cmd:
                return MagicMock(returncode=0, stdout=json.dumps(scc_happy))
            return MagicMock(returncode=0, stdout="{}")

        with patch("scripts.demo_autopilot.probe_cloud_workstation", return_value=(True, "running", {"state": "STATE_RUNNING"})), \
             patch("scripts.demo_autopilot.subprocess.run", side_effect=mock_subprocess_run), \
             patch("scripts.demo_autopilot.urllib.request.urlopen", return_value=mock_resp):
            ok, results = run_preflight_check(quiet=True)
            assert ok is True
            assert results["surface_7_security_governance"]["status"] == "PASS"
            assert results["surface_7_security_governance"]["resourcemanager_folders_getIamPolicy"] is True
            assert results["surface_7_security_governance"]["cloudasset_assets_searchEnrichmentResourceOwners"] is True
            assert results["surface_7_security_governance"]["artifact_guard_enabled"] is True
            assert results["iam_permissions"]["status"] == "PASS"
            assert results["artifact_guard"]["status"] == "PASS"

    def test_run_preflight_check_probe_error_propagation(self):
        """Validates that probe error details are propagated into preflight results dictionaries."""
        from scripts.demo_autopilot import run_preflight_check

        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.__enter__.return_value = mock_resp

        def mock_subprocess_error(cmd, *args, **kwargs):
            if "projects" in cmd and "get-iam-policy" in cmd:
                return MagicMock(returncode=1, stdout="", stderr="IAM policy access forbidden")
            if "scc" in cmd and "manage" in cmd and "services" in cmd:
                return MagicMock(returncode=1, stdout="", stderr="'ARTIFACT_GUARD' is not a valid service name")
            if "auth" in cmd and "print-access-token" in cmd:
                return MagicMock(returncode=0, stdout="mock-oauth2-token\n")
            if "curl" in cmd:
                return MagicMock(returncode=0, stdout=json.dumps({"error": {"message": "Service disabled in project"}}))
            return MagicMock(returncode=0, stdout="{}")

        with patch("scripts.demo_autopilot.probe_cloud_workstation", return_value=(True, "running", {"state": "STATE_RUNNING"})), \
             patch("scripts.demo_autopilot.subprocess.run", side_effect=mock_subprocess_error), \
             patch("scripts.demo_autopilot.urllib.request.urlopen", return_value=mock_resp):
            ok, results = run_preflight_check(quiet=True)
            assert ok is False
            assert results["iam_permissions"]["status"] == "FAIL"
            assert "IAM policy access forbidden" in results["iam_permissions"]["error"]
            assert results["artifact_guard"]["status"] == "FAIL"
            assert results["artifact_guard"]["error"] == "Service disabled in project"











