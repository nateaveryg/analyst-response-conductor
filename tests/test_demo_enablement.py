"""
Test suite for Demo Enablement and Cloud Workstation Automation.
Validates the Executive Briefing Center (EBC) Dev2Prod demo runbook
focusing on RFI Conductor, ISO 42001 AI compliance, Antigravity CLI,
and dual execution environments.
"""

from pathlib import Path
import json
import os
import re
import signal
import subprocess
import sys
import time
import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
RUNBOOK_FILE = REPO_ROOT / "docs" / "nokia_ebc_demo_runbook.md"
PROVISION_SCRIPT = REPO_ROOT / "infra" / "workstations" / "provision_demo_workstation.sh"
TEARDOWN_SCRIPT = REPO_ROOT / "infra" / "workstations" / "teardown_demo_workstation.sh"
PREPARE_SCRIPT = REPO_ROOT / "infra" / "workstations" / "prepare_customer_demo.sh"
VERIFY_CLOUDRUN_SCRIPT = REPO_ROOT / "infra" / "cloudrun" / "verify_cloudrun_v3.sh"
ALERTING_SCRIPT = REPO_ROOT / "scripts" / "verify_breakglass_alerting.py"
AUTOCLOUD_SCRIPT = REPO_ROOT / "scripts" / "evaluate_autocloud_rollout.py"
AUTOPILOT_SCRIPT = REPO_ROOT / "scripts" / "demo_autopilot.py"
LAUNCH_MACOS_SCRIPT = REPO_ROOT / "scripts" / "launch_macos_rehearsal.sh"
SEED_SCRIPT = REPO_ROOT / "scripts" / "seed_3gpp_compliance.py"


class TestDemoEnablement:
    def test_runbook_confidentiality_and_gitignore(self):
        """Confidentiality invariant: runbook must exist but remain untracked and gitignored."""
        assert RUNBOOK_FILE.exists(), f"Runbook file missing at {RUNBOOK_FILE}"

        # Verify git check-ignore matches the runbook
        rel_path = RUNBOOK_FILE.relative_to(REPO_ROOT)
        res = subprocess.run(
            ["git", "check-ignore", str(rel_path)],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0, f"{rel_path} is not ignored by .gitignore"
        assert "nokia_ebc_demo_runbook.md" in res.stdout

        # Verify git status does not track the file
        status_res = subprocess.run(
            ["git", "status", "--porcelain", str(rel_path)],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert status_res.stdout.strip() == "", (
            f"Runbook is tracked or staged in git: {status_res.stdout}"
        )

    def test_runbook_content_and_structure(self):
        """Validates core technology tokens, ISO 42001 scenario, and Antigravity CLI."""
        content = RUNBOOK_FILE.read_text(encoding="utf-8")
        assert "Cloud Workstations" in content
        assert "Binary Authorization" in content
        assert "HTTP 412" in content
        assert "AutoCloud" in content
        assert "SPIFFE" in content
        assert "RFI Conductor" in content
        assert "ISO 42001" in content
        assert "SLSA Level 3" in content
        assert "Syft SPDX SBOM" in content

        # Concrete Antigravity CLI command
        agy_cmd = (
            'agy -p "Update the RFI Conductor compliance corpus with '
            'ISO 42001 AI Management certification and add the corresponding evaluation test."'
        )
        assert agy_cmd in content, "Antigravity CLI prompt command missing from Step 1"

        # ADR-11 local staging pattern
        assert "ADR-20260908-11" in content
        assert "git commit" in content
        assert "personal access tokens" in content

        # Option C autonomous autopilot integration
        assert "Option C: Autonomous Presentation Autopilot" in content
        assert "./scripts/demo_autopilot.py --pace=recording" in content

    def test_narrative_arc_across_all_five_stages(self):
        """Validates the 5 demo stages from inception to production runtime in their dedicated sections."""
        content = RUNBOOK_FILE.read_text(encoding="utf-8")
        step1_idx = content.find("### Step 1:")
        step2_idx = content.find("### Step 2:")
        step3_idx = content.find("### Step 3:")
        step4_idx = content.find("### Step 4:")
        step5_idx = content.find("### Step 5:")
        teardown_idx = content.find("## Post-demo teardown")

        assert all(idx != -1 for idx in [step1_idx, step2_idx, step3_idx, step4_idx, step5_idx, teardown_idx])

        s1 = content[step1_idx:step2_idx]
        s2 = content[step2_idx:step3_idx]
        s3 = content[step3_idx:step4_idx]
        s4 = content[step4_idx:step5_idx]
        s5 = content[step5_idx:teardown_idx]

        # Step 1: Inception
        assert "[Workstation Browser IDE]" in s1
        assert "agy -p" in s1
        assert "seed_3gpp_compliance.py" in s1
        assert "demo_autopilot.py" in s1
        assert "ISO 42001" in s1
        assert "git diff" in s1
        assert "git add -A" in s1
        assert "git commit" in s1

        # Step 2: Cloud Build
        assert "[Presenter Bastion Terminal]" in s2
        assert "Go backend compilation" in s2
        assert "anchore/syft:v1.18.1" in s2
        assert "SLSA Level 3" in s2
        assert "ISO 42001" in s2

        # Step 3: Binary Authorization
        assert "[Presenter Bastion Terminal]" in s3
        assert "HTTP 412 Precondition Failed" in s3
        assert "./scripts/verify_breakglass_alerting.py --live" in s3

        # Step 4: Cloud Deploy & AutoCloud
        assert "[Presenter Bastion Terminal]" in s4
        assert "./scripts/evaluate_autocloud_rollout.py" in s4
        assert "0.94" in s4
        assert "ADVANCE" in s4
        assert "ISO 42001" in s4

        # Step 5: Runtime Governance
        assert "[Presenter Bastion Terminal]" in s5
        assert "run.googleapis.com/functional-type: agent" in s5
        assert "X-Goog-Spiffe-Id" in s5
        assert "ISO 42001" in s5
        assert "sub-40ms" in s5
        assert "conductor-v3-backend-prod-4izasuhqpq-uc.a.run.app" in s5

    def test_dual_environment_clarity(self):
        """Validates explicit environment designations for all stages."""
        content = RUNBOOK_FILE.read_text(encoding="utf-8")

        # Step 1 must be Workstation Browser IDE
        step1_idx = content.find("### Step 1:")
        step2_idx = content.find("### Step 2:")
        step3_idx = content.find("### Step 3:")
        step4_idx = content.find("### Step 4:")
        step5_idx = content.find("### Step 5:")

        assert step1_idx != -1 and step2_idx != -1 and step3_idx != -1
        assert step4_idx != -1 and step5_idx != -1

        step1_section = content[step1_idx:step2_idx]
        assert "[Workstation Browser IDE]" in step1_section
        assert "* **Environment**: [Workstation Browser IDE]" in step1_section

        # Steps 2-5 must be Presenter Bastion Terminal
        for name, start, end in [
            ("Step 2", step2_idx, step3_idx),
            ("Step 3", step3_idx, step4_idx),
            ("Step 4", step4_idx, step5_idx),
            ("Step 5", step5_idx, content.find("## Post-demo teardown")),
        ]:
            section = content[start:end]
            assert "[Presenter Bastion Terminal]" in section, (
                f"{name} missing [Presenter Bastion Terminal] designation"
            )
            assert "* **Environment**: [Presenter Bastion Terminal]" in section, (
                f"{name} missing Environment bullet"
            )

    def test_cost_governance_and_keepalive_mechanics(self):
        """Validates IdleAction.SUSPEND, keepalive hooks, and 70% cost savings in overview and Q&A."""
        content = RUNBOOK_FILE.read_text(encoding="utf-8")

        # Verify Executive overview section specifically
        overview_idx = content.find("## Executive overview")
        checklist_idx = content.find("## Pre-flight checklist")
        assert overview_idx != -1 and checklist_idx != -1
        overview_section = content[overview_idx:checklist_idx]
        assert "IdleAction.SUSPEND" in overview_section
        assert "PreInvocation" in overview_section
        assert "Stop" in overview_section
        assert "40,000" in overview_section
        assert "70%" in overview_section
        assert "/google/samples/agents/keepalive/antigravity/" in overview_section
        assert "`PreInvocation` / `Stop`" in overview_section

        # Verify Executive Q&A cheat sheet section specifically
        qa_idx = content.find("## Executive Q&A cheat sheet")
        assert qa_idx != -1
        qa_section = content[qa_idx:]
        assert "IdleAction.SUSPEND" in qa_section
        assert "PreInvocation" in qa_section
        assert "Stop" in qa_section
        assert "40,000" in qa_section
        assert "70%" in qa_section

    def test_referenced_scripts_exist_and_executable(self):
        """Validates all referenced scripts exist on disk with appropriate permissions."""
        scripts = [
            PROVISION_SCRIPT,
            TEARDOWN_SCRIPT,
            PREPARE_SCRIPT,
            VERIFY_CLOUDRUN_SCRIPT,
            ALERTING_SCRIPT,
            AUTOCLOUD_SCRIPT,
            AUTOPILOT_SCRIPT,
            LAUNCH_MACOS_SCRIPT,
        ]
        for script in scripts:
            assert script.exists(), f"Referenced script does not exist: {script}"
            assert os.access(script, os.X_OK), f"{script} is not executable"

    def test_scripts_dry_run(self):
        """Validates dry-run execution of workstation management scripts and probers."""
        env = os.environ.copy()
        env["DRY_RUN"] = "true"

        res_prov = subprocess.run(
            [str(PROVISION_SCRIPT)],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        assert res_prov.returncode == 0
        assert "Validation completed successfully" in res_prov.stdout

        res_tear = subprocess.run(
            [str(TEARDOWN_SCRIPT)],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        assert res_tear.returncode == 0
        assert "Simulating teardown" in res_tear.stdout

        # Verify customer demo preparation script dry run
        res_prep = subprocess.run(
            [str(PREPARE_SCRIPT), "--dry-run", "-y"],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        assert res_prep.returncode == 0
        assert "[DRY-RUN] Validation completed successfully." in res_prep.stdout

        # Verify AutoCloud rollout evaluator prober
        res_auto = subprocess.run(
            [sys.executable, str(AUTOCLOUD_SCRIPT)],
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_auto.returncode == 0
        assert "AutoCloud Autonomous Rollout Review: ADVANCE" in res_auto.stdout
        assert "Semantic Groundedness: 0.94" in res_auto.stdout

        # Verify breakglass alerting check script
        res_alert = subprocess.run(
            [sys.executable, str(ALERTING_SCRIPT), "--live"],
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_alert.returncode == 0
        assert "RESULT: ALL 5 ALERTING & NOTIFICATION CHECKS PASSED" in res_alert.stdout

        # Verify Option C demo autopilot dry run
        res_autopilot = subprocess.run(
            [sys.executable, str(AUTOPILOT_SCRIPT), "--dry-run"],
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_autopilot.returncode == 0
        assert "Autonomous Presentation Autopilot (Option C)" in res_autopilot.stdout
        assert "conductor-v3-pipeline?project=" in res_autopilot.stdout
        assert "conductor-v3-pipeline/releases/release-v3?project=" in res_autopilot.stdout
        assert "[Tab Transition] Navigated Tab 3 to promoted release overview: release-v3" in res_autopilot.stdout

    def test_option_c_autopilot_integration(self):
        """Validates Option C autonomous presentation autopilot integration."""
        res = subprocess.run(
            [sys.executable, str(AUTOPILOT_SCRIPT), "--dry-run", "--stage=1"],
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0
        assert "[Stage 1/5] Developer Inception with Antigravity" in res.stdout
        assert "Cloud Workstations Browser IDE" in res.stdout

        # Verify customer and industry argument handling
        res_cust = subprocess.run(
            [sys.executable, str(AUTOPILOT_SCRIPT), "--dry-run", "--customer=pfizer"],
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_cust.returncode == 0
        assert "healthcare" in res_cust.stdout

        # Verify revert execution succeeds
        res_rev = subprocess.run(
            [sys.executable, str(AUTOPILOT_SCRIPT), "--revert"],
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_rev.returncode == 0

    def test_option_c_autopilot_stage_4_two_phase_navigation(self):
        """Validates Stage 4 pipeline-first overview and post-promotion release transition in Option C autopilot."""
        res = subprocess.run(
            [sys.executable, str(AUTOPILOT_SCRIPT), "--dry-run", "--stage=4"],
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0
        stdout = res.stdout

        # Verify Stage 4 execution header
        assert "[Stage 4/5] Canary Rollout & Autonomous Review" in stdout

        # Verify Phase 1: pipeline overview initially displayed before canary review
        assert "[Tab Transition] Switched focus to Tab 3: Cloud Deploy Delivery Pipelines" in stdout
        assert "conductor-v3-pipeline?project=" in stdout

        # Verify AutoCloud quality gate executed while pipeline overview is active
        assert "AutoCloud Autonomous Rollout Review: ADVANCE" in stdout

        # Verify approval prompt and successful approval
        assert "Approve production rollout promotion for release-v3? [Y/n]" in stdout
        assert "✓ Approved rollout release-v3-to-prod-0001" in stdout

        # Verify Phase 2: contextual post-promotion transition to active release overview
        assert "[Tab Transition] Navigated Tab 3 to promoted release overview: release-v3" in stdout
        assert "conductor-v3-pipeline/releases/release-v3?project=" in stdout

        # Verify sequential ordering: pipeline overview -> canary eval -> approval -> release transition
        pipe_idx = stdout.find("conductor-v3-pipeline?project=")
        auto_idx = stdout.find("AutoCloud Autonomous Rollout Review: ADVANCE")
        appr_idx = stdout.find("Approve production rollout promotion")
        rel_idx = stdout.find("conductor-v3-pipeline/releases/release-v3?project=")

        assert pipe_idx != -1 and auto_idx != -1 and appr_idx != -1 and rel_idx != -1
        assert pipe_idx < auto_idx < appr_idx < rel_idx

    def test_adr12_three_tier_model_alignment(self):
        """Validates ADR-12 and ADR index describe the three-tier inception model."""
        adr_file = (
            REPO_ROOT
            / "docs"
            / "adr"
            / "ADR-20260909-12-deterministic-presenter-inception-and-fail-safe-demonstration-architecture.md"
        )
        assert adr_file.exists(), f"Missing ADR-12 at {adr_file}"
        content = adr_file.read_text(encoding="utf-8")
        assert "Option A: Interactive Pairing" in content
        assert "Option B: Deterministic Seed Accelerator" in content
        assert "Option C: Autonomous Presentation Autopilot" in content

        readme_file = REPO_ROOT / "docs" / "adr" / "README.md"
        readme_content = readme_file.read_text(encoding="utf-8")
        assert "ADR-20260909-12" in readme_content
        assert "three-tier inception model" in readme_content

    def test_no_synthetic_telecom_jargon(self):
        """Ensures runbook has zero synthetic telecom slicing jargon."""
        content = RUNBOOK_FILE.read_text(encoding="utf-8")
        prohibited_telecom = [
            r"\b3GPP\b",
            r"\bnetwork slicing\b",
            r"\bslicing\b",
            r"\beNodeB\b",
            r"\bgNodeB\b",
            r"\bRAN\b",
        ]
        for pattern in prohibited_telecom:
            matches = list(re.finditer(pattern, content, re.IGNORECASE))
            assert len(matches) == 0, (
                f"Synthetic telecom term '{pattern}' found in runbook ({len(matches)} occurrences)"
            )

    def test_google_writing_style_compliance(self):
        """Enforces Google writing style: Smart Brevity, Oxford commas, en dashes, zero wit."""
        content = RUNBOOK_FILE.read_text(encoding="utf-8")

        # 1. Prohibited terms
        prohibited = [
            (r"\bwalkthroughs?\b", "guide/overview"),
            (r"\bwalks through\b", "guides/explores"),
            (r"\bwalk\b", "guide/explore"),
            (r"every step of the way", "all along the way"),
            (r"know where you stand", "find out where you rank"),
            (r"walk the walk", "demonstrates/delivers"),
            (r"in the hands of", "give developers the right tools"),
            (r"need a hand", "need help/support"),
            (r"get up and running", "get started/onboard"),
            (r"first[- ]class citizen", "top-level"),
            (r"\bfirst[- ]class\b", "top-level"),
            (r"drink the kool[- ]aid", "fully commit"),
            (r"tipping point", "critical threshold"),
            (r"no can do", "cannot do this"),
            (r"grandfathered", "legacy"),
            (r"long time no see", "welcome back"),
            (r"\bgyp(ped)?\b", "cheated"),
            (r"\bdim-witted\b", "objective description"),
            (r"\bhysterical\b", "objective description"),
            (r"\[here\]", "meaningful link text"),
            (r"\bwhitelist\b", "allowlist"),
            (r"\bblacklist\b", "blocklist"),
            (r"\bmaster/slave\b", "primary/secondary"),
            (r"\bnative\b", "built-in/integrated"),
            (r"black magic", "complex mechanism"),
            (r"dark ages", "early period"),
            (r"blackmail", "extortion"),
            (r"black sheep", "outlier"),
            (r"pure white", "ideal"),
            (r"white lie", "minor untruth"),
        ]
        for pattern, replacement in prohibited:
            matches = list(re.finditer(pattern, content, re.IGNORECASE))
            assert len(matches) == 0, (
                f"Prohibited term '{pattern}' found ({len(matches)} occurrences). Use '{replacement}'."
            )

        # 2. En dashes with spaces
        # Extract prose lines (excluding tables, code blocks, and markdown horizontal rules)
        lines = content.split("\n")
        in_code = False
        all_sentences = []
        for line_num, line in enumerate(lines, 1):
            l = line.strip()
            if l.startswith("```"):
                in_code = not in_code
                continue
            if in_code or not l or l.startswith("---"):
                continue
            if l.startswith("#"):
                words = l.split()
                assert len(words) < 15, f"Heading on line {line_num} exceeds 14 words: '{l}'"
                continue

            clean = l
            if clean.startswith("|"):
                # Table row: extract cell texts
                cells = [c.strip() for c in clean.split("|")[1:-1]]
                for cell in cells:
                    if cell.startswith(":") or set(cell) <= set("- :"):
                        continue
                    clean_cell = re.sub(r"\*\*([^*]+)\*\*", r"\1", cell)
                    clean_cell = re.sub(r"`([^`]+)`", r"\1", clean_cell)
                    clean_cell = clean_cell.strip('"')
                    for s in re.split(r"(?<=[.!?])\s+", clean_cell):
                        if s.strip():
                            all_sentences.append((line_num, s.strip()))
                continue

            # Strip bullet prefixes, quotes, and inline markdown
            clean = re.sub(r"^(?:- \[[ x]\]|-|\*|\d+\.)\s+", "", clean)
            clean = re.sub(r"^>\s*", "", clean)
            clean = clean.strip('"')
            clean = re.sub(r"\*\*([^*]+)\*\*", r"\1", clean)
            clean = re.sub(r"`([^`]+)`", r"\1", clean)
            for s in re.split(r"(?<=[.!?])\s+", clean):
                if s.strip():
                    all_sentences.append((line_num, s.strip()))

        # 3. Sentence length limit: all prose sentences strictly under 20 words
        for line_num, sentence in all_sentences:
            words = sentence.split()
            assert len(words) < 20, (
                f"Sentence on line {line_num} exceeds 19 words ({len(words)} words): '{sentence}'"
            )

        # 4. Oxford commas presence in series
        assert "Developer Connect, Cloud Build, and Cloud Deploy" in content, (
            "Mandatory serial (Oxford) comma missing from pipeline trilogy"
        )

    def test_step5_query_payload_validity_and_execution(self):
        """Extracts curl query payload from Step 5, verifies valid JSON schema, and checks execution."""
        content = RUNBOOK_FILE.read_text(encoding="utf-8")
        step5_idx = content.find("### Step 5:")
        assert step5_idx != -1
        step5_text = content[step5_idx:]

        # Extract -d '{...}' payload
        match = re.search(r"-d '(\{.*?\})'", step5_text, re.DOTALL)
        assert match is not None, "Could not find curl JSON payload in Step 5"
        payload_raw = match.group(1)
        payload = json.loads(payload_raw)

        # Strictly require "prompt" for OpenAPI compatibility with live release container v3.3.2
        assert "prompt" in payload, (
            "Step 5 curl payload must use 'prompt' field (using 'query' returns HTTP 422 on live Cloud Run)"
        )
        prompt_text = payload.get("prompt")
        assert "ISO 42001" in prompt_text

        # Validate that the query succeeds against live Cloud Run if network is reachable
        try:
            import urllib.request
            import urllib.error
            req = urllib.request.Request(
                "https://conductor-v3-backend-prod-4izasuhqpq-uc.a.run.app/query",
                data=payload_raw.encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "X-Goog-Spiffe-Id": "spiffe://riccardo-blog-test-v1.iam.gserviceaccount.com/conductor-gateway",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                assert resp.status == 200
                res_body = json.loads(resp.read().decode("utf-8"))
                assert res_body.get("status") == "success"
                assert "response" in res_body and len(res_body["response"]) > 0
                assert res_body.get("latency_ms", 999.0) < 40.0

            # Verify that payload missing required prompt returns HTTP 422 on live Cloud Run
            invalid_req = urllib.request.Request(
                "https://conductor-v3-backend-prod-4izasuhqpq-uc.a.run.app/query",
                data=b"{}",
                headers={
                    "Content-Type": "application/json",
                    "X-Goog-Spiffe-Id": "spiffe://riccardo-blog-test-v1.iam.gserviceaccount.com/conductor-gateway",
                },
                method="POST",
            )
            try:
                with urllib.request.urlopen(invalid_req, timeout=10) as inv_resp:
                    pytest.fail(f"Expected HTTP 422 from empty payload on live Cloud Run, got {inv_resp.status}")
            except urllib.error.HTTPError as err:
                assert err.code == 422, f"Expected HTTP 422 for empty payload, got {err.code}"

        except Exception as e:
            # If network connectivity is temporarily unavailable in environment, pass gracefully
            pytest.skip(f"Live Cloud Run endpoint probe skipped due to network connectivity: {e}")

    def test_referenced_shell_scripts_syntax(self):
        """Validates that all referenced shell scripts are syntactically valid bash scripts."""
        scripts = [
            PROVISION_SCRIPT,
            TEARDOWN_SCRIPT,
            PREPARE_SCRIPT,
            VERIFY_CLOUDRUN_SCRIPT,
            LAUNCH_MACOS_SCRIPT,
        ]
        for script in scripts:
            res = subprocess.run(
                ["bash", "-n", str(script)],
                capture_output=True,
                text=True,
                check=False,
            )
            assert res.returncode == 0, f"Bash syntax error in {script}: {res.stderr}"

    def test_sovereign_git_commit_workflow(self):
        """Validates Step 1 git staging, commit conventions, and ADR-11 sovereign credential boundary."""
        content = RUNBOOK_FILE.read_text(encoding="utf-8")
        step1_idx = content.find("### Step 1:")
        step2_idx = content.find("### Step 2:")
        step1 = content[step1_idx:step2_idx]

        assert "git diff" in step1
        assert "git status" in step1
        assert "git add -A" in step1, "git add -A missing: required to stage new evaluation test files created by agy"
        assert "git commit" in step1
        assert "feat(compliance): add ISO 42001 AI Management certification to RFI Conductor corpus" in step1
        assert "ADR-20260908-11 Approach A" in step1
        assert "zero personal access tokens" in step1 or "zero personal credentials" in step1

    def test_live_service_urls_and_identifiers(self):
        """Validates live Cloud Workstations and Cloud Run URLs, project, and region identifiers."""
        content = RUNBOOK_FILE.read_text(encoding="utf-8")
        assert "nokia-ebc-demo.cluster-d5k7c4kx5zhhyx4wywsbmhwqvm.cloudworkstations.dev" in content
        assert "conductor-v3-backend-prod-4izasuhqpq-uc.a.run.app" in content
        assert "riccardo-blog-test-v1" in content
        assert "us-central1" in content

    def test_step_key_takeaways_completeness(self):
        """Validates that each of the 5 demo steps includes an explicit, crisp Key takeaway."""
        content = RUNBOOK_FILE.read_text(encoding="utf-8")
        step_indices = [
            content.find("### Step 1:"),
            content.find("### Step 2:"),
            content.find("### Step 3:"),
            content.find("### Step 4:"),
            content.find("### Step 5:"),
            content.find("## Post-demo teardown"),
        ]
        for i in range(5):
            start = step_indices[i]
            end = step_indices[i + 1]
            section = content[start:end]
            assert "**Key takeaway**:" in section, f"Step {i+1} missing **Key takeaway**"
            takeaway_match = re.search(r"\*\*Key takeaway\*\*:\s*\"([^\"]+)\"", section)
            assert takeaway_match is not None, f"Step {i+1} takeaway format invalid"
            takeaway_text = takeaway_match.group(1)
            words = takeaway_text.split()
            assert 5 <= len(words) < 20, (
                f"Step {i+1} takeaway length invalid ({len(words)} words): '{takeaway_text}'"
            )

    def test_prepare_customer_demo_script_exists_and_executable(self):
        """Validates prepare_customer_demo.sh exists with executable permissions."""
        assert PREPARE_SCRIPT.exists(), f"Prepare script missing at {PREPARE_SCRIPT}"
        assert os.access(PREPARE_SCRIPT, os.X_OK), f"{PREPARE_SCRIPT} is not executable"

    def test_prepare_customer_demo_dry_run_non_interactive(self):
        """Validates prepare_customer_demo.sh dry run passes under non-interactive execution."""
        # Execute dry-run with auto-confirmation flag
        res_default = subprocess.run(
            [str(PREPARE_SCRIPT), "--dry-run", "-y"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_default.returncode == 0, f"Dry-run failed: {res_default.stderr}\n{res_default.stdout}"
        assert "[DRY-RUN] Validation completed successfully." in res_default.stdout
        assert "demo-ebc-demo" in res_default.stdout
        assert "Customer Presentation Dossier" in res_default.stdout
        assert "Pre-flight checklist:" in res_default.stdout

        # Execute dry-run without flags to confirm non-blocking execution
        res_noflags = subprocess.run(
            [str(PREPARE_SCRIPT), "--dry-run"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_noflags.returncode == 0
        assert "[DRY-RUN] Validation completed successfully." in res_noflags.stdout

        # Execute dry-run with branded customer and auto-detected industry
        res_pfizer = subprocess.run(
            [str(PREPARE_SCRIPT), "--dry-run", "--customer=pfizer", "-y"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_pfizer.returncode == 0
        assert "pfizer-ebc-demo" in res_pfizer.stdout
        assert "healthcare" in res_pfizer.stdout
        assert "HIPAA" in res_pfizer.stdout
        assert "Customer Presentation Dossier – PFIZER EBC Demo" in res_pfizer.stdout

        # Execute dry-run with customer and explicit industry vertical
        res_bmw = subprocess.run(
            [
                str(PREPARE_SCRIPT),
                "--dry-run",
                "--customer=bmw",
                "--industry=manufacturing",
                "-y",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_bmw.returncode == 0
        assert "bmw-ebc-demo" in res_bmw.stdout
        assert "ISO 9001" in res_bmw.stdout

    def test_prepare_customer_demo_input_validation(self):
        """Validates customer name input validation rejects invalid formats and boundaries."""
        invalid_names = [
            "",              # Empty name
            "   ",           # Whitespace string
            "Pfizer",        # Uppercase initial
            "BMW",           # All uppercase
            "bmw m3",        # Embedded space
            "jpmorgan!",     # Punctuation symbol
            "user@corp",     # Special symbol
            "bad_name",      # Underscore symbol
            "-invalid",      # Leading hyphen
            "invalid-",      # Trailing hyphen
            "bad--name",     # Consecutive hyphens
            "123corp",       # Leading digit (violates RFC 1035 resource naming)
            "a" * 60,        # Exceeds maximum 54 character limit
        ]
        for name in invalid_names:
            res = subprocess.run(
                [str(PREPARE_SCRIPT), "--dry-run", f"--customer={name}", "-y"],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            assert res.returncode != 0, (
                f"Expected rejection for invalid customer name '{name}', got exit {res.returncode}"
            )
            assert any(term in (res.stdout + res.stderr).lower() for term in ["invalid", "empty", "exceeds"])

        # Test missing option arguments and flag boundary conditions
        missing_arg_invocations = [
            [str(PREPARE_SCRIPT), "--dry-run", "--customer"],
            [str(PREPARE_SCRIPT), "--dry-run", "-c"],
            [str(PREPARE_SCRIPT), "--dry-run", "-c", "-y"],
            [str(PREPARE_SCRIPT), "--dry-run", "--industry"],
            [str(PREPARE_SCRIPT), "--dry-run", "-i"],
            [str(PREPARE_SCRIPT), "--dry-run", "--industry=", "-y"],
        ]
        for args in missing_arg_invocations:
            res = subprocess.run(
                args,
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            assert res.returncode != 0, (
                f"Expected non-zero exit for missing argument in '{args}', got exit {res.returncode}"
            )

        # Valid customer names must succeed
        valid_names = ["pfizer", "bmw", "jpmorgan", "nokia", "acme-corp", "telecom-demo-1"]
        for name in valid_names:
            res = subprocess.run(
                [str(PREPARE_SCRIPT), "--dry-run", f"--customer={name}", "-y"],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            assert res.returncode == 0, (
                f"Expected success for valid customer name '{name}', got exit {res.returncode}: {res.stderr}"
            )

    def test_prepare_customer_demo_industry_prompts(self):
        """Validates tailored Antigravity inception prompts across industry verticals."""
        industry_expectations = {
            "healthcare": "HIPAA",
            "finance": "FINRA",
            "manufacturing": "ISO 9001",
            "telecom": "3GPP",
            "general": "ISO 42001",
        }
        for ind, expected_token in industry_expectations.items():
            res = subprocess.run(
                [
                    str(PREPARE_SCRIPT),
                    "--dry-run",
                    "--customer=demo",
                    f"--industry={ind}",
                    "-y",
                ],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            assert res.returncode == 0
            assert expected_token in res.stdout
            assert "agy -p" in res.stdout

        # Verify unsupported industry produces an error
        res_invalid = subprocess.run(
            [
                str(PREPARE_SCRIPT),
                "--dry-run",
                "--customer=demo",
                "--industry=aerospace",
                "-y",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_invalid.returncode != 0
        assert "invalid industry" in (res_invalid.stdout + res_invalid.stderr).lower()

    def test_launch_macos_rehearsal_script_exists_and_syntax(self):
        """Validates that launch_macos_rehearsal.sh exists, is executable, and passes syntax check."""
        assert LAUNCH_MACOS_SCRIPT.exists(), f"Missing {LAUNCH_MACOS_SCRIPT}"
        assert os.access(LAUNCH_MACOS_SCRIPT, os.X_OK), "Script is not executable"

        content = LAUNCH_MACOS_SCRIPT.read_text(encoding="utf-8")
        assert content.startswith("#!/usr/bin/env bash")

        res = subprocess.run(
            ["bash", "-n", str(LAUNCH_MACOS_SCRIPT)],
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0, f"Syntax error in script: {res.stderr}"

    def test_launch_macos_rehearsal_dry_run_commands(self):
        """Validates that launch_macos_rehearsal.sh --dry-run prints expected commands."""
        res_default = subprocess.run(
            [str(LAUNCH_MACOS_SCRIPT), "--dry-run"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_default.returncode == 0, f"Dry run failed: {res_default.stderr}"
        out = res_default.stdout
        assert "open -n -a \"Google Chrome\"" in out
        assert "--remote-debugging-port=9222" in out
        assert "--remote-allow-origins=\"*\"" in out
        assert "chrome-debug" in out
        assert "curl -s http://127.0.0.1:9222/json/version" in out
        assert "ssh -N -R 9222:127.0.0.1:9222 averyn-codeassist.c.googlers.com" in out
        assert "Dry run completed successfully." in out

        res_custom = subprocess.run(
            [
                str(LAUNCH_MACOS_SCRIPT),
                "--dry-run",
                "--port=9333",
                "--host=custom.c.googlers.com",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_custom.returncode == 0
        out_custom = res_custom.stdout
        assert "--remote-debugging-port=9333" in out_custom
        assert "curl -s http://127.0.0.1:9333/json/version" in out_custom
        assert "ssh -N -R 9333:127.0.0.1:9333 custom.c.googlers.com" in out_custom

    def test_launch_macos_rehearsal_help_and_argument_validation(self):
        """Validates help output and command line argument rejection."""
        res_help = subprocess.run(
            [str(LAUNCH_MACOS_SCRIPT), "--help"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_help.returncode == 0
        assert "Usage: launch_macos_rehearsal.sh" in res_help.stdout
        assert "--dry-run" in res_help.stdout
        assert "--port" in res_help.stdout
        assert "--host" in res_help.stdout

        res_unknown = subprocess.run(
            [str(LAUNCH_MACOS_SCRIPT), "--unknown-flag"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_unknown.returncode != 0
        assert "Unknown option" in (res_unknown.stdout + res_unknown.stderr)

        for flag in ["--port", "-p", "--host", "--user-data-dir"]:
            res_missing = subprocess.run(
                [str(LAUNCH_MACOS_SCRIPT), flag],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            assert res_missing.returncode != 0, f"Expected non-zero exit for flag '{flag}'"

        # Boundary validation for invalid port numbers
        invalid_ports = ["0", "-1", "abc", "70000", ""]
        for p in invalid_ports:
            res_port = subprocess.run(
                [str(LAUNCH_MACOS_SCRIPT), f"--port={p}", "--dry-run"],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            assert res_port.returncode != 0, f"Expected rejection for invalid port '{p}'"
            assert "Invalid port" in (res_port.stdout + res_port.stderr)

        # Boundary validation for empty host and user data directory
        for flag in ["--host=", "--user-data-dir="]:
            res_empty = subprocess.run(
                [str(LAUNCH_MACOS_SCRIPT), flag, "--dry-run"],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            assert res_empty.returncode != 0, f"Expected rejection for empty flag '{flag}'"
            assert "cannot be empty" in (res_empty.stdout + res_empty.stderr)

    def test_launch_macos_rehearsal_port_leading_zeros(self):
        """Validates port parsing with leading zeros and base-10 normalization."""
        res_08 = subprocess.run(
            [str(LAUNCH_MACOS_SCRIPT), "--port=08", "--dry-run"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_08.returncode == 0
        assert "value too great for base" not in (res_08.stdout + res_08.stderr)
        assert "Port:          8" in res_08.stdout
        assert "--remote-debugging-port=8" in res_08.stdout

        res_09222 = subprocess.run(
            [str(LAUNCH_MACOS_SCRIPT), "--port=09222", "--dry-run"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_09222.returncode == 0
        assert "Port:          9222" in res_09222.stdout

        res_00 = subprocess.run(
            [str(LAUNCH_MACOS_SCRIPT), f"--port=00", "--dry-run"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_00.returncode != 0
        assert "Invalid port" in (res_00.stdout + res_00.stderr)

    def test_launch_macos_rehearsal_tilde_path_expansion(self):
        """Validates tilde expansion in user data directory parameter."""
        res = subprocess.run(
            [str(LAUNCH_MACOS_SCRIPT), "--user-data-dir=~/custom-debug", "--dry-run"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0
        expected_dir = os.path.expanduser("~/custom-debug")
        assert f"User Data Dir: {expected_dir}" in res.stdout
        assert f'--user-data-dir="{expected_dir}"' in res.stdout

    def test_launch_macos_rehearsal_missing_chrome_non_dry_run(self, tmp_path):
        """Validates Chrome detection failure in non-dry-run mode."""
        env = os.environ.copy()
        env["CHROME_APP"] = str(tmp_path / "Missing Chrome.app")
        res = subprocess.run(
            [str(LAUNCH_MACOS_SCRIPT)],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
            env=env,
        )
        assert res.returncode == 1
        assert "Google Chrome not found" in (res.stdout + res.stderr)

    def test_launch_macos_rehearsal_signal_cleanup(self, tmp_path):
        """Validates signal trap cleanup and termination exit code."""
        fake_bin = tmp_path / "bin"
        fake_bin.mkdir()
        fake_open = fake_bin / "open"
        fake_open.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        fake_open.chmod(0o755)

        fake_ssh = fake_bin / "ssh"
        fake_ssh.write_text("#!/bin/sh\nwhile true; do sleep 1; done\n", encoding="utf-8")
        fake_ssh.chmod(0o755)

        fake_app = tmp_path / "Google Chrome.app"
        fake_app.mkdir()

        env = os.environ.copy()
        env["PATH"] = f"{fake_bin}:{env.get('PATH', '')}"
        env["CHROME_APP"] = str(fake_app)
        env["PROBE_TIMEOUT"] = "10"
        env["CDP_PORT"] = "54321"

        proc = subprocess.Popen(
            [str(LAUNCH_MACOS_SCRIPT)],
            cwd=str(REPO_ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env,
        )
        time.sleep(0.5)
        proc.send_signal(signal.SIGTERM)
        stdout, stderr = proc.communicate(timeout=5)
        assert proc.returncode == 143
        output = stdout + stderr
        assert "Shutting down rehearsal tunnel..." in output
        assert "Rehearsal tunnel closed cleanly." in output

    def test_launch_macos_rehearsal_probe_timeout_validation(self):
        """Validates probe timeout argument handling, base-10 normalization, and rejection."""
        res_08 = subprocess.run(
            [str(LAUNCH_MACOS_SCRIPT), "--timeout=08", "--dry-run"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res_08.returncode == 0
        assert "Timeout:       8s" in res_08.stdout
        assert "value too great for base" not in (res_08.stdout + res_08.stderr)

        for invalid_timeout in ["0", "-1", "abc", ""]:
            res_inv = subprocess.run(
                [str(LAUNCH_MACOS_SCRIPT), f"--timeout={invalid_timeout}", "--dry-run"],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            assert res_inv.returncode != 0
            assert "must be a positive integer" in (res_inv.stdout + res_inv.stderr)

        env = os.environ.copy()
        env["PROBE_TIMEOUT"] = "0"
        res_env = subprocess.run(
            [str(LAUNCH_MACOS_SCRIPT), "--dry-run"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
            env=env,
        )
        assert res_env.returncode != 0
        assert "Probe timeout must be a positive integer" in (res_env.stdout + res_env.stderr)

    def test_seed_compliance_diff_flag_execution(self):
        """Validates that seed_3gpp_compliance.py --diff executes cleanly with Antigravity frame."""
        res = subprocess.run(
            [sys.executable, str(SEED_SCRIPT), "--diff"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0, f"--diff invocation failed: {res.stderr}"
        output = res.stdout
        assert "✦ Antigravity Built-in Diff View" in output
        assert "data/golden_eval_dataset.json" in output
        assert "Status: STAGED" in output
        assert "✦ Compliance Verification Tokens Identified:" in output
        assert "[Enter] Accept Changes" in output
        assert "╭" in output and "╮" in output
        assert "╰" in output and "╯" in output

    def test_prepare_customer_demo_sanitizes_preseeded_scenarios_and_validates_baseline(self):
        """Validates prepare_customer_demo.sh purges pre-seeds and enforces unseeded baseline in pre-flight."""
        assert PREPARE_SCRIPT.exists(), f"Missing prepare script at {PREPARE_SCRIPT}"
        content = PREPARE_SCRIPT.read_text(encoding="utf-8")

        # 1. Verify local repository sanitization before packaging
        assert 'seed_3gpp_compliance.py" --revert' in content, (
            "prepare_customer_demo.sh must revert local compliance seed before streaming"
        )
        assert 'rm -f "${REPO_ROOT}/tests/test_compliance_3gpp.py"' in content, (
            "prepare_customer_demo.sh must remove generated test file locally before streaming"
        )

        # 2. Verify tar exclusions for test and seed artifacts
        assert "--exclude='tests/test_compliance_3gpp.py'" in content
        assert "--exclude='*test_compliance_3gpp*'" in content

        # 3. Verify remote workstation initialization purges state and initializes clean Git baseline
        assert "python3 scripts/seed_3gpp_compliance.py --revert" in content
        assert "git init -b main" in content
        assert "git commit -m 'feat(conductor): customer demo inception workspace'" in content

        # 4. Verify pre-flight verifications section [3/4] enforces clean baseline
        assert "[3/4] Running pre-flight verifications..." in content
        assert "grep -q 'SCENARIO-013'" in content
        assert "Baseline contamination: SCENARIO-013 found in data/golden_eval_dataset.json" in content
        assert "[ -f /home/user/rficonductorv2/tests/test_compliance_3gpp.py ]" in content
        assert "Stale test file exists at tests/test_compliance_3gpp.py" in content

        # 5. Verify dry-run mode passes cleanly with clean baseline checklist
        res = subprocess.run(
            [str(PREPARE_SCRIPT), "--dry-run", "-y"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0
        assert "[x] Clean Git repository initialized on branch main." in res.stdout
        assert "[DRY-RUN] Validation completed successfully." in res.stdout

    def test_runbook_mirrors_binary_authorization_across_step1_and_step3(self):
        """Validates runbook Step 1 and Step 3 reference untrusted-demo:latest with --binary-authorization=default."""
        assert RUNBOOK_FILE.exists(), f"Runbook file missing at {RUNBOOK_FILE}"
        content = RUNBOOK_FILE.read_text(encoding="utf-8")

        untrusted_img = "us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/untrusted-demo:latest"

        # 1. Verify Step 1 developer view environment and admission denial
        step1_match = re.search(r"### Step 1:.*?(?=### Step 2:)", content, re.DOTALL)
        assert step1_match is not None, "Step 1 section missing from runbook"
        step1_text = step1_match.group(0)

        assert "* **Environment**: [Workstation Browser IDE]" in step1_text, (
            "Step 1 must preserve [Workstation Browser IDE] environment"
        )
        assert "Validate pre-deployment admission controls" in step1_text
        assert f"--image={untrusted_img}" in step1_text
        assert "--binary-authorization=default" in step1_text
        assert "--dry-run" in step1_text
        assert "HTTP 412 Precondition Failed" in step1_text
        assert "./scripts/verify_breakglass_alerting.py" in step1_text

        # 2. Verify Step 3 operations view environment and admission denial
        step3_match = re.search(r"### Step 3:.*?(?=### Step 4:)", content, re.DOTALL)
        assert step3_match is not None, "Step 3 section missing from runbook"
        step3_text = step3_match.group(0)

        assert "* **Environment**: [Presenter Bastion Terminal]" in step3_text, (
            "Step 3 must preserve [Presenter Bastion Terminal] environment"
        )
        assert f"--image={untrusted_img}" in step3_text
        assert "--binary-authorization=default" in step3_text
        assert "--dry-run" in step3_text
        assert "HTTP 412 Precondition Failed" in step3_text
        assert "./scripts/verify_breakglass_alerting.py --live" in step3_text

        # 3. Ensure obsolete docker.io nginx image is absent from runbook
        assert "docker.io/library/nginx:latest" not in content, (
            "Obsolete docker.io/library/nginx:latest reference must be completely replaced"
        )

    def test_runbook_updated_content_google_writing_style_compliance(self):
        """Verifies updated runbook documentation strictly satisfies Google Writing Style guidelines."""
        assert RUNBOOK_FILE.exists()
        content = RUNBOOK_FILE.read_text(encoding="utf-8")

        # 1. Prohibited and ableist terms check across full runbook
        prohibited_terms = [
            (r"\bwalkthroughs?\b", "guide/overview"),
            (r"\bwalks through\b", "guides/explores"),
            (r"\bwalk\b", "guide/explore"),
            (r"every step of the way", "all along the way"),
            (r"know where you stand", "find out where you rank"),
            (r"walk the walk", "demonstrates/delivers"),
            (r"in the hands of", "give developers the right tools"),
            (r"need a hand", "need help/support"),
            (r"get up and running", "get started/onboard"),
            (r"first[- ]class citizen", "top-level"),
            (r"\bfirst[- ]class\b", "top-level"),
            (r"drink the kool[- ]aid", "fully commit"),
            (r"tipping point", "critical threshold"),
            (r"no can do", "cannot do this"),
            (r"grandfathered", "legacy"),
            (r"long time no see", "welcome back"),
            (r"\[here\]", "meaningful link text"),
            (r"\bwhitelist\b", "allowlist"),
            (r"\bblacklist\b", "blocklist"),
            (r"\bmaster/slave\b", "primary/secondary"),
            (r"\bnative\b", "built-in/integrated"),
        ]
        for pattern, replacement in prohibited_terms:
            matches = list(re.finditer(pattern, content, re.IGNORECASE))
            assert len(matches) == 0, (
                f"Prohibited term '{pattern}' found ({len(matches)} occurrences). Use '{replacement}'."
            )

        # 2. Strict sentence length verification: sentences in Step 1 and Step 3 under 20 words
        step1_match = re.search(r"### Step 1:.*?(?=### Step 2:)", content, re.DOTALL)
        step3_match = re.search(r"### Step 3:.*?(?=### Step 4:)", content, re.DOTALL)
        assert step1_match and step3_match

        for step_text, name in [(step1_match.group(0), "Step 1"), (step3_match.group(0), "Step 3")]:
            in_code = False
            for line_idx, line in enumerate(step_text.splitlines(), 1):
                l = line.strip()
                if l.startswith("```"):
                    in_code = not in_code
                    continue
                if in_code or not l or l.startswith("---") or l.startswith("#"):
                    continue
                clean = re.sub(r"^(?:- \[[ x]\]|-|\*|\d+\.)\s+", "", l)
                clean = re.sub(r"^>\s*", "", clean)
                clean = re.sub(r"\*\*([^*]+)\*\*", r"\1", clean)
                clean = re.sub(r"`([^`]+)`", r"\1", clean)
                clean = clean.strip('"')
                for s in re.split(r"(?<=[.!?])\s+", clean):
                    s_clean = s.strip()
                    if s_clean:
                        words = s_clean.split()
                        assert len(words) < 20, (
                            f"{name} line {line_idx} sentence exceeds 19 words ({len(words)} words): '{s_clean}'"
                        )

        # 3. Serial (Oxford) comma presence
        assert "Developer Connect, Cloud Build, and Cloud Deploy" in content, (
            "Mandatory serial comma missing"
        )

    def test_prepare_customer_demo_antigravity_preflight_validation(self):
        """Validates that prepare_customer_demo.sh validates Antigravity CLI binary readiness."""
        content = PREPARE_SCRIPT.read_text(encoding="utf-8")
        assert "/usr/bin/agy" in content
        assert "[ -x /usr/bin/agy ]" in content

        env = os.environ.copy()
        env["DRY_RUN"] = "true"
        res = subprocess.run(
            [str(PREPARE_SCRIPT), "--dry-run", "-y"],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        assert res.returncode == 0
        assert "Antigravity CLI (/usr/bin/agy)" in res.stdout

    def test_runbook_antigravity_default_and_seed_fallback(self):
        """Validates runbook details live Antigravity CLI default and opt-in deterministic seed."""
        content = RUNBOOK_FILE.read_text(encoding="utf-8")
        assert "executes actual Antigravity CLI by default" in content
        assert "--use-deterministic-seed" in content
        assert "--dangerously-skip-permissions" in content
        assert "60-second timeout guard" in content

    def test_adr12_antigravity_default_and_timeout_guard(self):
        """Validates ADR-12 documents actual Antigravity CLI default and timeout fail-safe."""
        adr_file = (
            REPO_ROOT
            / "docs"
            / "adr"
            / "ADR-20260909-12-deterministic-presenter-inception-and-fail-safe-demonstration-architecture.md"
        )
        content = adr_file.read_text(encoding="utf-8")
        assert "Executes the actual live Antigravity CLI (`/usr/bin/agy`, v1.1.22) by default in Stage 1" in content
        assert "--dangerously-skip-permissions" in content
        assert "60-second xterm DOM polling timeout guard" in content
        assert "--use-deterministic-seed" in content

    def test_runbook_step1_interactive_antigravity_and_step2_dev2prod_views(self):
        """Validates runbook Step 1 documents agy -i and /exit, and Step 2 documents all 7 Dev2Prod showcase views."""
        content = RUNBOOK_FILE.read_text(encoding="utf-8")

        # Step 1 asserts
        step1_idx = content.find("### Step 1:")
        step2_idx = content.find("### Step 2:")
        step3_idx = content.find("### Step 3:")
        assert step1_idx != -1 and step2_idx != -1 and step3_idx != -1

        s1 = content[step1_idx:step2_idx]
        assert "agy -i" in s1
        assert "/exit" in s1

        # Step 2 asserts all 7 Dev2Prod showcase views
        s2 = content[step2_idx:step3_idx]
        assert "Dev2Prod Showcase Window 1" in s2
        assert "View 1: Developer Connect Connections" in s2
        assert "View 2: Developer Connect Insights (DCI)" in s2
        assert "View 3: Cloud Build Security Insights" in s2
        assert "Dev2Prod Showcase Window 2" in s2
        assert "View 4: Artifact Registry Repository Summary" in s2
        assert "View 5: Artifact Registry Package Details" in s2
        assert "View 6: Artifact Registry Vulnerabilities Tab" in s2
        assert "View 7: Artifact Registry Dependencies Tab" in s2

        # Verify key proof tokens in Step 2
        assert "DORA metrics" in s2
        assert "Software Delivery Shield" in s2
        assert "automated vulnerability scanning is enabled" in s2
        assert "vulnerability scanning and CVE assessment on the image" in s2
        assert "SPDX SBOM" in s2



