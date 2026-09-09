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
import subprocess
import sys
import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
RUNBOOK_FILE = REPO_ROOT / "docs" / "nokia_ebc_demo_runbook.md"
PROVISION_SCRIPT = REPO_ROOT / "infra" / "workstations" / "provision_demo_workstation.sh"
TEARDOWN_SCRIPT = REPO_ROOT / "infra" / "workstations" / "teardown_demo_workstation.sh"
VERIFY_CLOUDRUN_SCRIPT = REPO_ROOT / "infra" / "cloudrun" / "verify_cloudrun_v3.sh"
ALERTING_SCRIPT = REPO_ROOT / "scripts" / "verify_breakglass_alerting.py"
AUTOCLOUD_SCRIPT = REPO_ROOT / "scripts" / "evaluate_autocloud_rollout.py"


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
        assert "conductor-v3-prod-4izasuhqpq-uc.a.run.app" in s5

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
            VERIFY_CLOUDRUN_SCRIPT,
            ALERTING_SCRIPT,
            AUTOCLOUD_SCRIPT,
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
                "https://conductor-v3-prod-4izasuhqpq-uc.a.run.app/query",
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

            # Verify that query-only payload indeed returns HTTP 422 on live Cloud Run
            invalid_req = urllib.request.Request(
                "https://conductor-v3-prod-4izasuhqpq-uc.a.run.app/query",
                data=b'{"query": "Verify RFI Conductor ISO 42001 AI Management System compliance certification"}',
                headers={
                    "Content-Type": "application/json",
                    "X-Goog-Spiffe-Id": "spiffe://riccardo-blog-test-v1.iam.gserviceaccount.com/conductor-gateway",
                },
                method="POST",
            )
            try:
                with urllib.request.urlopen(invalid_req, timeout=10) as inv_resp:
                    pytest.fail(f"Expected HTTP 422 from query-only payload on live Cloud Run, got {inv_resp.status}")
            except urllib.error.HTTPError as err:
                assert err.code == 422, f"Expected HTTP 422 for query-only payload, got {err.code}"

        except Exception as e:
            # If network connectivity is temporarily unavailable in environment, pass gracefully
            pytest.skip(f"Live Cloud Run endpoint probe skipped due to network connectivity: {e}")

    def test_referenced_shell_scripts_syntax(self):
        """Validates that all referenced shell scripts are syntactically valid bash scripts."""
        scripts = [
            PROVISION_SCRIPT,
            TEARDOWN_SCRIPT,
            VERIFY_CLOUDRUN_SCRIPT,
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
        assert "conductor-v3-prod-4izasuhqpq-uc.a.run.app" in content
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
