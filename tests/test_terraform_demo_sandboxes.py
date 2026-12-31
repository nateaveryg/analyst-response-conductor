import subprocess
from pathlib import Path
import pytest


@pytest.fixture
def terraform_dir() -> Path:
    return Path(__file__).parent.parent / "infra" / "terraform" / "demo_sandboxes"


def test_terraform_files_exist_and_readable(terraform_dir: Path) -> None:
    expected_files = [
        "main.tf",
        "variables.tf",
        "outputs.tf",
        "terraform.tfvars.example",
        "test_and_deploy_sandboxes.sh",
    ]
    for filename in expected_files:
        filepath = terraform_dir / filename
        assert filepath.exists(), f"Expected Terraform file [{filename}] missing in {terraform_dir}"
        assert filepath.stat().st_size > 0, f"File [{filename}] should not be empty"


def test_terraform_resource_declarations(terraform_dir: Path) -> None:
    main_tf = (terraform_dir / "main.tf").read_text(encoding="utf-8")
    
    # 1. Verify Core API enablement
    assert "resource \"google_project_service\" \"enabled_apis\"" in main_tf
    for api in ["run.googleapis.com", "container.googleapis.com", "artifactregistry.googleapis.com", "binaryauthorization.googleapis.com", "iam.googleapis.com"]:
        assert api in main_tf

    # 2. Verify Cloud Run concurrency demo service
    assert "resource \"google_cloud_run_v2_service\" \"conductor_demo_service\"" in main_tf
    assert "max_instance_request_concurrency = 80" in main_tf
    assert "gemini-4-hydrogen" in main_tf
    assert "gemini-3.8-flash" not in main_tf

    # 3. Verify GKE Autopilot multi-cluster mesh
    assert "resource \"google_container_cluster\" \"autopilot_mesh_demo\"" in main_tf
    assert "enable_autopilot = true" in main_tf

    # 4. Verify Artifact Registry SLSA Level 3 immutable repo
    assert "resource \"google_artifact_registry_repository\" \"slsa_repo\"" in main_tf
    assert "immutable_tags = true" in main_tf
    assert "provenance" in main_tf and "provenence" not in main_tf

    # 5. Verify Workload Identity Pool
    assert "resource \"google_iam_workload_identity_pool\" \"enterprise_pool\"" in main_tf
    assert "disabled                  = false" in main_tf


def test_terraform_outputs_alignment(terraform_dir: Path) -> None:
    outputs_tf = (terraform_dir / "outputs.tf").read_text(encoding="utf-8")
    expected_outputs = [
        "output \"cloud_run_service_url\"",
        "output \"gke_cluster_endpoint\"",
        "output \"artifact_registry_repository_uri\"",
        "output \"workload_identity_pool_name\"",
        "output \"console_verification_urls\"",
    ]
    for out_def in expected_outputs:
        assert out_def in outputs_tf, f"Missing output [{out_def}] in outputs.tf"
    assert "provenance" in outputs_tf and "provenence" not in outputs_tf

    # Ensure URLs match console origin patterns expected by DemoScriptAgentService
    assert "https://console.cloud.google.com/run?project=" in outputs_tf
    assert "https://console.cloud.google.com/kubernetes?project=" in outputs_tf
    assert "https://console.cloud.google.com/artifacts?project=" in outputs_tf
    assert "https://console.cloud.google.com/monitoring?project=" in outputs_tf


def test_shell_script_syntax_and_execution(terraform_dir: Path, tmp_path: Path) -> None:
    import os

    script_path = terraform_dir / "test_and_deploy_sandboxes.sh"
    # 1. Verify fallback execution runs built-in HCL validation and returns 0
    result = subprocess.run(["bash", str(script_path)], capture_output=True, text=True, check=False)
    assert result.returncode == 0, f"Script execution failed with error: {result.stderr}"
    assert "Phase 5: Testing and Validating Demo Sandbox Terraform Infrastructure" in result.stdout
    assert "Built-in HCL validation passed: 5 resources, 5 outputs, and all variable bindings verified." in result.stdout

    # 2. Verify full Terraform CLI path (init -> validate -> plan -> apply) with a stubbed terraform binary
    tf_log = tmp_path / "terraform_calls.log"
    fake_tf = tmp_path / "terraform"
    fake_tf.write_text(
        "#!/usr/bin/env bash\n"
        f'echo "$*" >> "{tf_log}"\n'
        'if [[ "${1:-}" == "--version" ]]; then\n'
        '  echo "Terraform v1.6.0"\n'
        'fi\n'
        'if [[ "${1:-}" == "plan" && "${MOCK_PLAN_FAIL:-false}" == "true" ]]; then\n'
        '  exit 1\n'
        'fi\n'
        'exit 0\n',
        encoding="utf-8",
    )
    fake_tf.chmod(0o755)
    env_tf = {**os.environ, "PATH": f"{tmp_path}:{os.environ.get('PATH', '')}"}
    res_apply = subprocess.run(
        ["bash", str(script_path), "--apply"],
        env=env_tf,
        capture_output=True,
        text=True,
        check=False,
    )
    assert res_apply.returncode == 0, f"Terraform CLI flow failed: {res_apply.stderr}\n{res_apply.stdout}"
    assert "Built-in HCL validation passed: 5 resources, 5 outputs, and all variable bindings verified." in res_apply.stdout
    tf_calls = tf_log.read_text(encoding="utf-8")
    assert "init -backend=false" in tf_calls
    assert "validate" in tf_calls
    assert "plan -var-file=terraform.tfvars.example -out=demo_sandboxes.tfplan" in tf_calls
    assert "apply demo_sandboxes.tfplan" in tf_calls

    # 3. Verify --apply exits non-zero when terraform plan fails, while speculative mode exits 0
    env_plan_fail = {**env_tf, "MOCK_PLAN_FAIL": "true"}
    res_apply_fail = subprocess.run(
        ["bash", str(script_path), "--apply"],
        env=env_plan_fail,
        capture_output=True,
        text=True,
        check=False,
    )
    assert res_apply_fail.returncode == 1, "Expected exit code 1 when terraform plan fails under --apply"
    res_spec_fail = subprocess.run(
        ["bash", str(script_path)],
        env=env_plan_fail,
        capture_output=True,
        text=True,
        check=False,
    )
    assert res_spec_fail.returncode == 0, "Expected exit code 0 when speculative terraform plan fails without --apply"


def test_one_pager_documents_dual_layer_sandboxes(terraform_dir: Path, tmp_path: Path) -> None:
    import json
    import sys

    repo_root = terraform_dir.parent.parent.parent
    one_pager = repo_root / "docs" / "DEV2PROD_PIPELINE_ONE_PAGER.md"
    assert one_pager.exists(), "docs/DEV2PROD_PIPELINE_ONE_PAGER.md must exist"
    text = one_pager.read_text(encoding="utf-8")

    # Layer 1: Ephemeral Full-Stack Demo & Replica Sandboxes
    assert "infra/terraform/demo_sandboxes/" in text
    assert "google_cloud_run_v2_service" in text
    assert "test_and_deploy_sandboxes.sh" in text

    # Layer 2: In-Pipeline Canary Evaluation Sandbox
    assert "SANDBOX_MODE" in text
    assert "--sandbox" in text
    assert "evaluate_production_agent.py" in text
    assert "golden_eval_dataset.json" in text

    # Execute Layer 2 in-pipeline canary evaluation sandbox across canary-25 and canary-50
    eval_script = repo_root / "scripts" / "evaluate_production_agent.py"
    for phase in ("canary-25", "canary-50"):
        scorecard_path = tmp_path / f"scorecard_{phase}.json"
        res = subprocess.run(
            [
                sys.executable,
                str(eval_script),
                "--sandbox",
                "--mock",
                "--phase",
                phase,
                "--output",
                str(scorecard_path),
                "--no-publish-evaluation-run",
            ],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0, f"Layer 2 sandbox eval failed for {phase}: {res.stderr}\n{res.stdout}"
        assert "Sandbox Mode:        True" in res.stdout
        assert scorecard_path.exists()
        scorecard = json.loads(scorecard_path.read_text(encoding="utf-8"))
        assert scorecard.get("metadata", {}).get("canary_phase") == phase
        summary = scorecard.get("summary", {})
        assert summary.get("quality_gate_passed") is True
        assert summary.get("average_groundedness", 0.0) >= 0.80
        assert summary.get("average_hallucination_rate", 1.0) <= 0.05
        assert summary.get("average_tool_call_accuracy", 0.0) >= 0.90

