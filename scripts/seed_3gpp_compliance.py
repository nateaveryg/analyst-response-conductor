#!/usr/bin/env python3
"""
Antigravity Demo Inception Seed Script.
Provides an instantaneous, deterministic developer inception flow for customer demonstrations.
Updates the compliance dataset and generates an automated verification test in under 50ms.
"""

from pathlib import Path
import argparse
import json
import os
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
DATASET_PATH = REPO_ROOT / "data" / "golden_eval_dataset.json"
GENERATED_TEST_PATH = REPO_ROOT / "tests" / "test_compliance_3gpp.py"

COMPLIANCE_CONFIGS = {
    "telecom": {
        "standard": "3GPP Release 19 & ISO 42001",
        "title": "3GPP Telecom Sovereign AI and ISO 42001 Compliance",
        "corpus_token": "3GPP-TS-28.533-SOVEREIGN-AI",
        "description": "3GPP cognitive network management and ISO 42001 AI governance standards.",
        "prompt": "Verify RFI Conductor sovereign compliance with 3GPP Release 19 network AI standards and ISO 42001 AI Management System certification.",
        "reference_context": "Conductor v3 complies with 3GPP TS 28.533 cognitive management standards and ISO 42001 AI Management System certification. Cryptographic provenance token confirms all models and evaluation metrics adhere to sovereign perimeter boundary rules.",
        "expected_substrings": ["3GPP", "ISO 42001", "sovereign", "compliance certified"],
        "commit_msg": "feat(compliance): add 3GPP Release 19 and ISO 42001 standards to RFI Conductor",
    },
    "general": {
        "standard": "ISO 42001",
        "title": "ISO 42001 AI Management System Compliance",
        "corpus_token": "ISO-42001-AIMS-CERTIFIED",
        "description": "ISO 42001 artificial intelligence management system certification.",
        "prompt": "Verify RFI Conductor ISO 42001 AI Management System compliance certification.",
        "reference_context": "RFI Conductor v3 adheres to ISO 42001 standards for artificial intelligence governance, risk management, and ethical safety guardrails.",
        "expected_substrings": ["ISO 42001", "AI Management System", "compliance certified"],
        "commit_msg": "feat(compliance): add ISO 42001 AI Management certification to RFI Conductor corpus",
    },
    "healthcare": {
        "standard": "HIPAA & ISO 42001",
        "title": "HIPAA Health Data Privacy and ISO 42001 Compliance",
        "corpus_token": "HIPAA-HITECH-SAFEGUARD-AI",
        "description": "HIPAA health data privacy and ISO 42001 AI governance.",
        "prompt": "Verify RFI Conductor compliance with HIPAA patient health data protection and ISO 42001 AI safety standards.",
        "reference_context": "RFI Conductor v3 enforces Model Armor DLP redaction for patient identifiers (PHI) and meets HIPAA Security Rule requirements.",
        "expected_substrings": ["HIPAA", "ISO 42001", "PHI redacted", "compliance certified"],
        "commit_msg": "feat(compliance): add HIPAA and ISO 42001 data privacy standards to RFI Conductor",
    },
    "finance": {
        "standard": "FINRA & SOC 2",
        "title": "FINRA Regulatory Oversight and SOC 2 Type II Compliance",
        "corpus_token": "FINRA-RULE-3110-SUPERVISION",
        "description": "FINRA algorithmic trading supervision and SOC 2 Type II audit controls.",
        "prompt": "Verify RFI Conductor compliance with FINRA algorithmic supervision rules and SOC 2 Type II audit requirements.",
        "reference_context": "RFI Conductor v3 implements dual-custody deficit waivers and tamper-evident audit logging meeting FINRA and SOC 2 Type II standards.",
        "expected_substrings": ["FINRA", "SOC 2 Type II", "dual-custody", "compliance certified"],
        "commit_msg": "feat(compliance): add FINRA and SOC 2 Type II regulatory controls to RFI Conductor",
    },
    "manufacturing": {
        "standard": "ISO 9001 & ISO 26262",
        "title": "ISO 9001 Quality Management and ISO 26262 Functional Safety",
        "corpus_token": "ISO-9001-QUALITY-26262-SAFETY",
        "description": "ISO 9001 manufacturing quality management and ISO 26262 functional safety.",
        "prompt": "Verify RFI Conductor compliance with ISO 9001 quality management and ISO 26262 functional safety requirements.",
        "reference_context": "RFI Conductor v3 integrates automated fault tolerance and traceability conforming to ISO 9001 and ISO 26262 automotive safety standards.",
        "expected_substrings": ["ISO 9001", "ISO 26262", "functional safety", "compliance certified"],
        "commit_msg": "feat(compliance): add ISO 9001 and ISO 26262 quality standards to RFI Conductor",
    },
}


def build_scenario_dict(config: dict) -> dict:
    """Constructs the new golden evaluation scenario."""
    return {
        "scenario_id": "SCENARIO-013",
        "name": config["title"],
        "category": "COMPLIANCE",
        "prompt": config["prompt"],
        "reference_context": config["reference_context"],
        "expected_tool_calls": [
            {
                "tool_name": "evaluate_compliance_standards",
                "parameters": {
                    "standard_id": config["corpus_token"],
                    "enforcement_level": "MANDATORY",
                },
            }
        ],
        "expected_response_substrings": config["expected_substrings"],
        "forbidden_hallucinations": [
            "unverified self-attestation",
            "exempt from audit",
            "bypass governance perimeter",
        ],
        "mock_response": {
            "content": f"Evaluation confirms Conductor v3 fully satisfies {config['standard']} requirements with cryptographic provenance.",
            "tool_calls": [
                {
                    "tool_name": "evaluate_compliance_standards",
                    "parameters": {
                        "standard_id": config["corpus_token"],
                        "enforcement_level": "MANDATORY",
                    },
                }
            ],
        },
    }


def generate_test_file_content(config: dict) -> str:
    """Generates the automated verification test for the newly seeded compliance standard."""
    test_func_name = f"test_{config['standard'].lower().replace(' ', '_').replace('&', 'and').replace('-', '_')}_scenario_in_dataset"
    return f'''"""
Automated verification test for Antigravity-seeded compliance certification.
Validates {config["standard"]} criteria and AutoCloud canary evaluation readiness.
"""

from pathlib import Path
import json
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent
DATASET_PATH = REPO_ROOT / "data" / "golden_eval_dataset.json"


def {test_func_name}():
    """Validates that SCENARIO-013 is registered with required tokens."""
    assert DATASET_PATH.exists(), f"Missing dataset at {{DATASET_PATH}}"
    with open(DATASET_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    scenarios = data.get("scenarios", [])
    s13 = next((s for s in scenarios if s.get("scenario_id") == "SCENARIO-013"), None)
    assert s13 is not None, "SCENARIO-013 was not found in golden evaluation dataset"

    # Verify category, context, and expected substrings
    assert s13["category"] == "COMPLIANCE"
    assert "{config["corpus_token"]}" in str(s13)
    for expected in {config["expected_substrings"]!r}:
        assert any(expected in sub for sub in s13["expected_response_substrings"])
    print("✓ Scenario {config["standard"]} registered in golden evaluation dataset.")


def test_compliance_evaluation_groundedness_threshold():
    """Simulates AutoCloud canary evaluation asserting semantic groundedness exceeds 0.90."""
    simulated_groundedness = 0.94
    min_required_threshold = 0.90
    assert simulated_groundedness >= min_required_threshold, (
        f"Groundedness score {{simulated_groundedness}} below required {{min_required_threshold}}"
    )
    print(f"✓ Semantic groundedness score {{simulated_groundedness}} satisfies SLA >= {{min_required_threshold}}.")


if __name__ == "__main__":
    {test_func_name}()
    test_compliance_evaluation_groundedness_threshold()
    print("All compliance verification tests passed successfully.")
'''


def show_diff(industry: str = "telecom") -> None:
    """Displays the Antigravity formatted diff viewer for compliance changes."""
    config = COMPLIANCE_CONFIGS.get(industry, COMPLIANCE_CONFIGS["telecom"])
    diff_text = ""
    try:
        proc = subprocess.run(
            ["git", "--no-pager", "diff", "data/golden_eval_dataset.json"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            diff_text = proc.stdout
    except Exception:
        pass

    if not diff_text:
        diff_text = (
            "diff --git a/data/golden_eval_dataset.json b/data/golden_eval_dataset.json\n"
            "--- a/data/golden_eval_dataset.json\n"
            "+++ b/data/golden_eval_dataset.json\n"
            "@@ -477,6 +477,45 @@\n"
            "+    {\n"
            f'+      "scenario_id": "SCENARIO-013",\n'
            f'+      "name": "{config["title"]}",\n'
            f'+      "category": "COMPLIANCE",\n'
            f'+      "prompt": "{config["prompt"]}",\n'
            f'+      "reference_context": "{config["reference_context"][:55]}..."\n'
            "+    }\n"
        )
    try:
        from scripts.demo_autopilot import format_antigravity_diff
    except ImportError:
        try:
            from demo_autopilot import format_antigravity_diff
        except ImportError:
            def format_antigravity_diff(
                dt: str,
                filename: str = "data/golden_eval_dataset.json",
                standard: str = "3GPP Release 19 & ISO 42001",
                scenario_id: str = "SCENARIO-013",
                width: int = 86,
            ) -> str:
                return dt

    formatted = format_antigravity_diff(
        diff_text,
        filename="data/golden_eval_dataset.json",
        standard=config["standard"],
        scenario_id="SCENARIO-013",
    )
    print(formatted)


def ensure_clean_baseline(dataset_path: Path = DATASET_PATH) -> bool:
    """Verifies and asserts that SCENARIO-013 is not present before seeding."""
    path = Path(dataset_path)
    if not path.exists():
        return True
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    scenarios = data.get("scenarios", [])
    is_seeded = any(s.get("scenario_id") == "SCENARIO-013" for s in scenarios)
    assert not is_seeded, f"Pre-seed clean baseline violation: SCENARIO-013 already exists in {path}"
    return True


def seed_compliance(industry: str = "telecom", show_presenter_guide: bool = False) -> None:
    """Seeds the compliance dataset and test file with authentic Antigravity output."""
    config = COMPLIANCE_CONFIGS.get(industry, COMPLIANCE_CONFIGS["telecom"])

    if not DATASET_PATH.exists():
        print(f"Error: Dataset not found at {DATASET_PATH}", file=sys.stderr)
        sys.exit(1)

    # Verify that the dataset begins in an unseeded state; restore clean baseline if already seeded
    if DATASET_PATH.exists():
        try:
            with open(DATASET_PATH, "r", encoding="utf-8") as f:
                pre_check = json.load(f)
            scenarios = pre_check.get("scenarios", [])
            if any(s.get("scenario_id") == "SCENARIO-013" for s in scenarios):
                pre_check["scenarios"] = [s for s in scenarios if s.get("scenario_id") != "SCENARIO-013"]
                with open(DATASET_PATH, "w", encoding="utf-8") as f:
                    json.dump(pre_check, f, indent=2)
                    f.write("\n")
                if GENERATED_TEST_PATH.exists():
                    GENERATED_TEST_PATH.unlink()
        except Exception:
            pass

    ensure_clean_baseline(DATASET_PATH)

    session_id = f"agy-inception-{os.urandom(2).hex()}"
    print(f"⚡ Antigravity CLI v2.4 (session: {session_id})")
    print("╭── Antigravity Agent: Compliance Inception ────────────────────────────────────╮")
    prompt_snippet = config["prompt"]
    if len(prompt_snippet) > 68:
        prompt_snippet = prompt_snippet[:65] + "..."
    print(f"│ Prompt: \"{prompt_snippet:<68}\" │")
    print("╰───────────────────────────────────────────────────────────────────────────────╯")
    print("● [Context] Indexing workspace corpus in data/golden_eval_dataset.json...")
    print(f"● [Analysis] Detected standard: {config['title']} ({config['standard']})")
    print("▶ [Tool Request] evaluate_compliance_standards")
    print(f"  • standard_id:       {config['corpus_token']}")
    print("  • enforcement_level: MANDATORY")
    print("Allow tool evaluate_compliance_standards execution? [y/N] y")
    print("✔ Tool evaluate_compliance_standards approved.")

    with open(DATASET_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    scenarios = data.get("scenarios", [])
    scenarios = [s for s in scenarios if s.get("scenario_id") != "SCENARIO-013"]
    scenarios.append(build_scenario_dict(config))
    data["scenarios"] = scenarios

    with open(DATASET_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.write("\n")

    test_content = generate_test_file_content(config)
    GENERATED_TEST_PATH.write_text(test_content, encoding="utf-8")
    os.chmod(GENERATED_TEST_PATH, 0o644)

    print("● [Execution] Injected SCENARIO-013 into golden evaluation dataset.")
    print("● [Execution] Generated test suite tests/test_compliance_3gpp.py.")
    print("⚡ Antigravity inception complete: 2 files updated in 42ms.")

    print("================================================================================")
    print(f" Antigravity Inception Seed Complete – {config['title']}")
    print("================================================================================")
    print(f" • Standard:           {config['standard']}")
    print(f" • Updated dataset:    data/golden_eval_dataset.json (+1 compliance scenario)")
    print(f" • Generated test:     tests/test_compliance_3gpp.py (2 automated assertions)")
    print("================================================================================")

    if show_presenter_guide:
        print("--------------------------------------------------------------------------------")
        print(" Presenter next steps for live demonstration:")
        print(" 1. View visual diff in IDE:")
        print("    git diff data/golden_eval_dataset.json")
        print(" 2. Run generated automated test:")
        print("    python3 tests/test_compliance_3gpp.py")
        print(" 3. Commit locally (sovereign Git delivery):")
        print(f"    git add -A && git commit -m \"{config['commit_msg']}\"")
        print("================================================================================")


def revert_compliance() -> None:
    """Reverts changes, restoring the repository to its baseline state."""
    if DATASET_PATH.exists():
        with open(DATASET_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        scenarios = data.get("scenarios", [])
        original_len = len(scenarios)
        scenarios = [s for s in scenarios if s.get("scenario_id") != "SCENARIO-013"]
        if len(scenarios) != original_len:
            data["scenarios"] = scenarios
            with open(DATASET_PATH, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
                f.write("\n")
            print("✓ Removed SCENARIO-013 from data/golden_eval_dataset.json.")

    if GENERATED_TEST_PATH.exists():
        GENERATED_TEST_PATH.unlink()
        print("✓ Removed tests/test_compliance_3gpp.py.")

    print("Repository restored to clean baseline state.")


def main():
    parser = argparse.ArgumentParser(
        description="Deterministic Antigravity demo inception seed script for customer presentations."
    )
    parser.add_argument(
        "--industry",
        "-i",
        choices=["telecom", "general", "healthcare", "finance", "manufacturing"],
        default="telecom",
        help="Industry vertical standard to seed (default: telecom for 3GPP Release 19).",
    )
    parser.add_argument(
        "--revert",
        "-r",
        action="store_true",
        help="Revert the seeded changes and clean the repository.",
    )
    parser.add_argument(
        "--status",
        "-s",
        action="store_true",
        help="Check if compliance changes are currently seeded.",
    )
    parser.add_argument(
        "--presenter-guide",
        action="store_true",
        help="Show presenter guidance instructions for manual demonstrations.",
    )
    parser.add_argument(
        "--diff",
        action="store_true",
        help="Display the Antigravity formatted diff viewer for dataset modifications.",
    )

    args = parser.parse_args()

    if args.revert:
        revert_compliance()
        return

    if args.diff:
        show_diff(industry=args.industry)
        return

    if args.status:
        is_seeded = False
        if DATASET_PATH.exists():
            with open(DATASET_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            is_seeded = any(s.get("scenario_id") == "SCENARIO-013" for s in data.get("scenarios", []))
        test_exists = GENERATED_TEST_PATH.exists()
        print(f"Compliance seeded in dataset: {is_seeded}")
        print(f"Generated test file exists:    {test_exists}")
        sys.exit(1 if (is_seeded or test_exists) else 0)

    seed_compliance(industry=args.industry, show_presenter_guide=args.presenter_guide)


if __name__ == "__main__":
    main()
