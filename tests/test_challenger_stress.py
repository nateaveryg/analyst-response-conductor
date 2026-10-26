#!/usr/bin/env python3
"""
Empirical Stress Test Suite for Live Antigravity CLI Default Inception
and Deterministic Seed Fallback Subsystem.

Authored by Challenger 1 (teamwork_preview_challenger)
for verification milestone.
"""

import io
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from scripts.demo_autopilot import (
    BrowserController,
    DemonstrationAutopilot,
    DEFAULT_AGY_TIMEOUT_SECONDS,
)


class TestTimeoutBoundaryHandling:
    """Stress tests for xterm DOM polling and timeout boundary handling."""

    def test_poll_terminal_timeout_boundary_zero_and_negative(self):
        """Validates poll_terminal_for_completion with 0s and negative timeouts."""
        ctrl = BrowserController(dry_run=False)
        mock_page = MagicMock()
        mock_page.evaluate.return_value = "idle bash prompt$"
        ctrl.pages[1] = mock_page

        # Exact 0.0s timeout: should return immediately without hang
        t0 = time.monotonic()
        completed, msg = ctrl.poll_terminal_for_completion(
            tab_id=1,
            timeout_s=0.0,
            poll_interval_s=0.01,
            completion_markers=["SCENARIO-013"],
        )
        elapsed = time.monotonic() - t0
        assert completed is False
        assert "timed out" in msg
        assert elapsed < 0.1

        # Negative timeout: should return immediately
        t0 = time.monotonic()
        completed_neg, msg_neg = ctrl.poll_terminal_for_completion(
            tab_id=1,
            timeout_s=-1.5,
            poll_interval_s=0.01,
            completion_markers=["SCENARIO-013"],
        )
        elapsed_neg = time.monotonic() - t0
        assert completed_neg is False
        assert "timed out" in msg_neg
        assert elapsed_neg < 0.1

    def test_poll_terminal_delayed_marker_success(self):
        """Simulates delayed xterm output where completion marker appears before timeout."""
        ctrl = BrowserController(dry_run=False)
        mock_page = MagicMock()

        # Generator simulating terminal output changing over time
        poll_count = 0

        def evaluate_side_effect(js_code):
            nonlocal poll_count
            poll_count += 1
            if poll_count >= 3:
                return "Antigravity thinking...\nAccept Changes\nCompleted!"
            return "Antigravity thinking...\nProcessing step 1..."

        mock_page.evaluate.side_effect = evaluate_side_effect
        ctrl.pages[1] = mock_page

        t0 = time.monotonic()
        completed, msg = ctrl.poll_terminal_for_completion(
            tab_id=1,
            timeout_s=1.0,
            poll_interval_s=0.02,
            completion_markers=["Accept Changes"],
        )
        elapsed = time.monotonic() - t0

        assert completed is True
        assert "Completion marker detected" in msg
        assert poll_count >= 3
        assert elapsed < 0.5

    def test_poll_terminal_delayed_marker_exceeding_timeout(self):
        """Simulates delayed xterm output where completion marker appears AFTER timeout expires."""
        ctrl = BrowserController(dry_run=False)
        mock_page = MagicMock()

        # Marker will appear at 0.5s, but timeout is 0.1s
        start_time = time.monotonic()

        def evaluate_side_effect(js_code):
            if (time.monotonic() - start_time) > 0.5:
                return "Compliance corpus successfully updated"
            return "Thinking..."

        mock_page.evaluate.side_effect = evaluate_side_effect
        ctrl.pages[1] = mock_page

        t0 = time.monotonic()
        completed, msg = ctrl.poll_terminal_for_completion(
            tab_id=1,
            timeout_s=0.1,
            poll_interval_s=0.02,
            completion_markers=["Compliance corpus successfully updated"],
        )
        elapsed = time.monotonic() - t0

        assert completed is False
        assert "timed out after 0.1s" in msg
        assert 0.08 <= elapsed <= 0.3

    def test_poll_terminal_stuck_xterm_infinite_hang_protection(self):
        """Simulates stuck/frozen xterm terminal and asserts clean timeout termination."""
        ctrl = BrowserController(dry_run=False)
        mock_page = MagicMock()
        # Returns static output indefinitely
        mock_page.evaluate.return_value = "agy: connecting to model..."
        ctrl.pages[1] = mock_page

        timeout = 0.15
        t0 = time.monotonic()
        completed, msg = ctrl.poll_terminal_for_completion(
            tab_id=1,
            timeout_s=timeout,
            poll_interval_s=0.02,
            completion_markers=["Accept Changes", "golden_eval_dataset.json"],
        )
        elapsed = time.monotonic() - t0

        assert completed is False
        assert "timed out" in msg
        assert elapsed >= timeout
        assert elapsed < timeout + 0.15

    def test_poll_terminal_dom_exceptions_resilience(self):
        """Validates that JavaScript execution exceptions do not crash polling loop."""
        ctrl = BrowserController(dry_run=False)
        mock_page = MagicMock()
        # Simulates DOM detached / execution context destroyed error
        mock_page.evaluate.side_effect = RuntimeError("Target closed or frame detached")
        ctrl.pages[1] = mock_page

        completed, msg = ctrl.poll_terminal_for_completion(
            tab_id=1,
            timeout_s=0.05,
            poll_interval_s=0.01,
        )
        assert completed is False
        assert "timed out" in msg

    def test_stage_1_timeout_diagnostics_content(self):
        """Validates exact diagnostic messaging when Stage 1 Antigravity times out."""
        mock_controller = MagicMock()
        mock_controller.dry_run = False
        mock_controller.poll_terminal_for_completion.return_value = (
            False,
            "Antigravity execution timed out after 60.0s.",
        )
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
            out = buf.getvalue()

        # Check required diagnostic assertions
        assert "[Antigravity Timeout Diagnostic]" in out
        assert "Antigravity CLI execution timed out after 60.0s" in out
        assert "Remote LLM inference or VPC NAT latency detected" in out
        assert "Injected Control+c to abort stalled process" in out
        assert "--use-deterministic-seed" in out
        assert "falling back to Option B seed accelerator" in out


class TestInterruptInjectionAndFallback:
    """Stress tests for interrupt injection and fallback execution mechanics."""

    def test_send_interrupt_matrix(self):
        """Tests send_interrupt across dry-run, missing tab, missing page, and exception states."""
        # 1. Dry run returns True
        ctrl_dry = BrowserController(dry_run=True)
        assert ctrl_dry.send_interrupt(tab_id=1) is True

        # 2. Tab id not in pages
        ctrl_live = BrowserController(dry_run=False)
        assert ctrl_live.send_interrupt(tab_id=99) is False

        # 3. Page is None
        ctrl_live.pages[1] = None
        assert ctrl_live.send_interrupt(tab_id=1) is False

        # 4. Normal page with keyboard
        mock_page = MagicMock()
        ctrl_live.pages[1] = mock_page
        assert ctrl_live.send_interrupt(tab_id=1) is True
        mock_page.keyboard.press.assert_called_once_with("Control+c")

        # 5. Page keyboard raises exception
        mock_page.keyboard.press.side_effect = RuntimeError("Browser context crashed")
        assert ctrl_live.send_interrupt(tab_id=1) is False

    def test_fallback_proceeds_when_send_interrupt_fails(self):
        """Validates that fallback seed execution succeeds even if send_interrupt returns False."""
        mock_controller = MagicMock()
        mock_controller.dry_run = False
        mock_controller.poll_terminal_for_completion.return_value = (False, "Timed out")
        mock_controller.focus_terminal.return_value = (True, "Ready")
        # send_interrupt fails (e.g. terminal disconnected)
        mock_controller.send_interrupt.return_value = False

        auto = DemonstrationAutopilot(
            pace="fast",
            dry_run=False,
            auto_cleanup=False,
            agy_timeout_s=30.0,
        )
        auto.browser_controller = mock_controller
        auto.keystroke_engine.browser_controller = mock_controller

        with patch("subprocess.run") as mock_sub:
            mock_sub.return_value = MagicMock(returncode=0, stdout="ok", stderr="")
            auto.stage_1_developer_inception()

        # Verify fallback seed command was typed into terminal
        injected = [
            c[0][0] for c in mock_controller.inject_keystroke_to_terminal.call_args_list if c[0]
        ]
        assert any("seed_3gpp_compliance.py" in cmd for cmd in injected)
        assert auto.created_seed is True

    def test_fallback_subprocess_timeout_graceful_handling(self):
        """Validates that subprocess failure during fallback seed does not crash autopilot."""
        mock_controller = MagicMock()
        mock_controller.dry_run = False
        mock_controller.poll_terminal_for_completion.return_value = (False, "Timed out")
        mock_controller.focus_terminal.return_value = (True, "Ready")

        auto = DemonstrationAutopilot(
            pace="fast",
            dry_run=False,
            auto_cleanup=False,
        )
        auto.browser_controller = mock_controller
        auto.keystroke_engine.browser_controller = mock_controller

        def sub_side_effect(*args, **kwargs):
            cmd = args[0] if args else kwargs.get("args", [])
            if any("seed_3gpp_compliance.py" in str(x) for x in cmd):
                raise subprocess.TimeoutExpired(cmd=cmd, timeout=30.0)
            return MagicMock(returncode=0, stdout="ok", stderr="")

        with patch("subprocess.run", side_effect=sub_side_effect), \
             patch("sys.stdout", new_callable=io.StringIO) as buf:
            # Must not raise unhandled TimeoutExpired
            auto.stage_1_developer_inception()
            out = buf.getvalue()
            assert "Fallback compliance seed execution note" in out


class TestCliFlagCombinations:
    """Stress tests for CLI flag parsing, dispatch routing, and argument validation."""

    def test_cli_antigravity_default_execution(self):
        """Asserts default inception mode runs actual Antigravity CLI command string."""
        cmd = [sys.executable, "scripts/demo_autopilot.py", "--dry-run", "--stage=1"]
        res = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True, check=False)
        assert res.returncode == 0
        assert "Executing Antigravity CLI Inception (Default Mode)" in res.stdout
        assert "agy -i" in res.stdout or "--prompt-interactive" in res.stdout or "agy -p" in res.stdout
        assert "--dangerously-skip-permissions" in res.stdout
        assert "Antigravity Agent Session Initialized (v1.1.22)" in res.stdout
        assert "/exit" in res.stdout

    def test_cli_use_deterministic_seed_flag(self):
        """Asserts --use-deterministic-seed routes to seed accelerator."""
        cmd = [
            sys.executable,
            "scripts/demo_autopilot.py",
            "--dry-run",
            "--stage=1",
            "--use-deterministic-seed",
        ]
        res = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True, check=False)
        assert res.returncode == 0
        assert "Executing Option B Inception Accelerator (--use-deterministic-seed)" in res.stdout
        assert "seed_3gpp_compliance.py" in res.stdout
        assert "Antigravity Agent Session Initialized" not in res.stdout

    def test_cli_inception_mode_seed(self):
        """Asserts --inception-mode=seed routes to seed accelerator."""
        cmd = [
            sys.executable,
            "scripts/demo_autopilot.py",
            "--dry-run",
            "--stage=1",
            "--inception-mode=seed",
        ]
        res = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True, check=False)
        assert res.returncode == 0
        assert "Executing Option B Inception Accelerator (--use-deterministic-seed)" in res.stdout
        assert "seed_3gpp_compliance.py" in res.stdout

    def test_cli_inception_mode_antigravity(self):
        """Asserts --inception-mode=antigravity routes to Antigravity CLI."""
        cmd = [
            sys.executable,
            "scripts/demo_autopilot.py",
            "--dry-run",
            "--stage=1",
            "--inception-mode=antigravity",
        ]
        res = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True, check=False)
        assert res.returncode == 0
        assert "Executing Antigravity CLI Inception (Default Mode)" in res.stdout

    def test_cli_conflict_resolution_seed_priority(self):
        """Asserts --use-deterministic-seed overrides --inception-mode=antigravity."""
        cmd = [
            sys.executable,
            "scripts/demo_autopilot.py",
            "--dry-run",
            "--stage=1",
            "--use-deterministic-seed",
            "--inception-mode=antigravity",
        ]
        res = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True, check=False)
        assert res.returncode == 0
        assert "Executing Option B Inception Accelerator (--use-deterministic-seed)" in res.stdout
        assert "seed_3gpp_compliance.py" in res.stdout

    @pytest.mark.parametrize(
        "invalid_args,expected_pattern",
        [
            (["--inception-mode=invalid_choice"], "invalid choice"),
            (["--stage=0"], "invalid choice"),
            (["--stage=6"], "invalid choice"),
            (["--stage=-1"], "invalid choice"),
            (["--customer=INVALID_UPPER"], "invalid"),
            (["--customer=has--double--hyphen"], "invalid"),
            (["--nonexistent-unknown-flag"], "unrecognized arguments"),
        ],
    )
    def test_cli_invalid_arguments_rejection(self, invalid_args, expected_pattern):
        """Asserts invalid CLI argument combinations exit with code 2."""
        cmd = [sys.executable, "scripts/demo_autopilot.py"] + invalid_args
        res = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True, check=False)
        assert res.returncode == 2
        combined = (res.stderr + res.stdout).lower()
        assert expected_pattern.lower() in combined


class TestPreFlightCheckScriptStress:
    """Stress tests for prepare_customer_demo.sh pre-flight binary check."""

    def test_dry_run_preflight_checklist(self):
        """Validates that prepare_customer_demo.sh --dry-run prints pre-flight items."""
        script_path = REPO_ROOT / "infra" / "workstations" / "prepare_customer_demo.sh"
        cmd = [str(script_path), "--dry-run", "--customer=nokia", "--industry=telecom"]
        res = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True, check=False)
        assert res.returncode == 0
        assert "[x] Antigravity CLI (/usr/bin/agy) verified and executable." in res.stdout
        assert "Validation completed successfully." in res.stdout

    def test_preflight_missing_binary_rejection_simulation(self, tmp_path):
        """Simulates missing /usr/bin/agy binary condition via a mock gcloud interceptor."""
        # Create a mock gcloud wrapper in a temporary directory
        mock_bin_dir = tmp_path / "bin"
        mock_bin_dir.mkdir()
        mock_gcloud = mock_bin_dir / "gcloud"
        mock_gcloud.write_text(
            """#!/bin/bash
# Drain stdin if piped (e.g. tar stream in Step 2) to prevent SIGPIPE
if ! [ -t 0 ]; then
  cat > /dev/null
fi

ARGS="$*"
if [[ "$ARGS" =~ "workstations ssh" ]] && [[ "$ARGS" =~ "agy" ]]; then
  echo "MISSING"
  exit 0
elif [[ "$ARGS" =~ "workstations list" ]]; then
  echo ""
  exit 0
elif [[ "$ARGS" =~ "workstations describe" ]]; then
  echo 'STATE_RUNNING'
  exit 0
else
  exit 0
fi
"""
        )
        mock_gcloud.chmod(0o755)

        script_path = REPO_ROOT / "infra" / "workstations" / "prepare_customer_demo.sh"

        # Run prepare_customer_demo.sh with mock gcloud prepended to PATH
        custom_env = os.environ.copy()
        custom_env["PATH"] = f"{mock_bin_dir}:{custom_env.get('PATH', '')}"
        custom_env["PROJECT_ID"] = "mock-project"
        custom_env["REGION"] = "us-central1"
        custom_env["CLUSTER_NAME"] = "mock-cluster"
        custom_env["CONFIG_NAME"] = "mock-config"

        # Run non-dry-run mode up to Step 3 pre-flight check
        cmd = [
            str(script_path),
            "--customer=nokia",
            "--industry=telecom",
            "--non-interactive",
        ]
        res = subprocess.run(
            cmd,
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            env=custom_env,
            check=False,
            timeout=15.0,
        )

        assert res.returncode == 1
        assert "Error: Antigravity CLI binary /usr/bin/agy is missing or not executable on workstation" in res.stderr

    def test_preflight_ssh_timeout_or_error_rejection(self, tmp_path):
        """Simulates gcloud workstations ssh returning error code on preflight check."""
        mock_bin_dir = tmp_path / "bin"
        mock_bin_dir.mkdir()
        mock_gcloud = mock_bin_dir / "gcloud"
        mock_gcloud.write_text(
            """#!/bin/bash
if ! [ -t 0 ]; then
  cat > /dev/null
fi

ARGS="$*"
if [[ "$ARGS" =~ "workstations ssh" ]] && [[ "$ARGS" =~ "agy" ]]; then
  echo "SSH Connection refused: port 22 unreachable" >&2
  exit 255
elif [[ "$ARGS" =~ "workstations list" ]]; then
  echo ""
  exit 0
elif [[ "$ARGS" =~ "workstations describe" ]]; then
  echo 'STATE_RUNNING'
  exit 0
else
  exit 0
fi
"""
        )
        mock_gcloud.chmod(0o755)

        script_path = REPO_ROOT / "infra" / "workstations" / "prepare_customer_demo.sh"

        custom_env = os.environ.copy()
        custom_env["PATH"] = f"{mock_bin_dir}:{custom_env.get('PATH', '')}"

        cmd = [
            str(script_path),
            "--customer=nokia",
            "--industry=telecom",
            "--non-interactive",
        ]
        res = subprocess.run(
            cmd,
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            env=custom_env,
            check=False,
            timeout=15.0,
        )

        assert res.returncode == 1
        assert "Error: Antigravity CLI binary /usr/bin/agy is missing or not executable on workstation" in res.stderr

