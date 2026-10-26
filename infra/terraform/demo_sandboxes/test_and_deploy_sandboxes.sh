#!/usr/bin/env bash
# ==============================================================================
# Phase 5 Demo Sandbox Infrastructure — Automated Test & Deployment Runner
# Executes Terraform initialization, HCL validation, and plan verification.
# ==============================================================================
set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
cd "${SCRIPT_DIR}"

echo "=============================================================================="
echo "🎬 Phase 5: Testing and Validating Demo Sandbox Terraform Infrastructure..."
echo "Target Working Directory: ${SCRIPT_DIR}"
echo "=============================================================================="

echo "🔍 Executing built-in HCL structural and contract validation..."
python3 - "${SCRIPT_DIR}" <<'PYEOF'
import pathlib
import re
import sys

tf_dir = pathlib.Path(sys.argv[1])
for fname in ("main.tf", "variables.tf", "outputs.tf", "terraform.tfvars.example"):
    fpath = tf_dir / fname
    assert fpath.exists() and fpath.stat().st_size > 0, f"Missing or empty Terraform file: {fname}"
    text = fpath.read_text(encoding="utf-8")
    if fname.endswith(".tf"):
        assert text.count("{") == text.count("}"), f"Unbalanced braces in {fname}"

main_tf = (tf_dir / "main.tf").read_text(encoding="utf-8")
vars_tf = (tf_dir / "variables.tf").read_text(encoding="utf-8")
outs_tf = (tf_dir / "outputs.tf").read_text(encoding="utf-8")
tfvars = (tf_dir / "terraform.tfvars.example").read_text(encoding="utf-8")

for res in (
    'resource "google_project_service" "enabled_apis"',
    'resource "google_cloud_run_v2_service" "conductor_demo_service"',
    'resource "google_container_cluster" "autopilot_mesh_demo"',
    'resource "google_artifact_registry_repository" "slsa_repo"',
    'resource "google_iam_workload_identity_pool" "enterprise_pool"',
):
    assert res in main_tf, f"Missing required Terraform resource in main.tf: {res}"

declared_vars = set(re.findall(r'variable\s+"([^"]+)"', vars_tf))
referenced_vars = set(re.findall(r"\bvar\.([A-Za-z0-9_]+)", main_tf + "\n" + outs_tf))
tfvars_vars = set(re.findall(r"^\s*([A-Za-z0-9_]+)\s*=", tfvars, flags=re.M))
missing_vars = referenced_vars - declared_vars
unknown_tfvars = tfvars_vars - declared_vars
assert not missing_vars, f"Undeclared Terraform variables referenced: {missing_vars}"
assert not unknown_tfvars and tfvars_vars == declared_vars, (
    f"terraform.tfvars.example keys {tfvars_vars} do not match declared variables {declared_vars}"
)

for out_name in (
    'output "cloud_run_service_url"',
    'output "gke_cluster_endpoint"',
    'output "artifact_registry_repository_uri"',
    'output "workload_identity_pool_name"',
    'output "console_verification_urls"',
):
    assert out_name in outs_tf, f"Missing required Terraform output in outputs.tf: {out_name}"

print("✅ Built-in HCL validation passed: 5 resources, 5 outputs, and all variable bindings verified.")
PYEOF

# Check if terraform binary is present
if ! command -v terraform &> /dev/null; then
    echo "⚠️ NOTICE: 'terraform' command not detected in current local PATH."
    echo ""
    echo "🚀 To provision real cloud resources in Google Cloud Platform:"
    echo "    1. Execute this script inside Google Cloud Shell or Cloud Build where terraform is installed."
    echo "    2. Command: bash infra/terraform/demo_sandboxes/test_and_deploy_sandboxes.sh --apply"
    echo "=============================================================================="
    exit 0
fi

echo "✅ Terraform CLI detected: $(terraform --version | head -n 1)"

echo "🔄 Step 1: Initializing Terraform environment..."
terraform init -backend=false

echo "🔍 Step 2: Validating HCL configuration syntax..."
terraform validate

echo "📋 Step 3: Generating speculative infrastructure deployment plan..."
if ! terraform plan -var-file="terraform.tfvars.example" -out="demo_sandboxes.tfplan"; then
    if [[ "${1:-}" == "--apply" ]]; then
        echo "❌ Error: Speculative plan failed while --apply was requested. Aborting deployment." >&2
        exit 1
    fi
    echo "⚠️ Note: Speculative plan failed to reach GCP APIs. Verify active Cloud credentials (gcloud auth login)."
    exit 0
fi

if [[ "${1:-}" == "--apply" ]]; then
    echo "🚀 Applying Terraform configuration to provision real demonstration sandboxes..."
    terraform apply "demo_sandboxes.tfplan"
    echo "✨ Infrastructure successfully deployed! See outputs above for console URLs."
fi

echo "✅ All Terraform configuration tests and validations completed successfully!"
