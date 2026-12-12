"""
Test Suite: Binary Authorization for Cloud Run Build Provenance
Conductor v3 - Enterprise Dev2Prod Supply Chain Security

Validates:
1. Declarative Binary Authorization policy manifests (platform-policy.yaml, binauthz-policy.yaml).
2. Integration with Cloud Run service template (service-v3.yaml.template) and Cloud Build (cloudbuild-v3.yaml).
3. Unit and mock admission controller decisions for container deployments.
4. Adversarial simulation matrix: locally built images, untrusted registries, stripped provenance, tampered digests.
5. Emergency breakglass admission workflow, Cloud Audit Log parsing, and security alert triggers.
"""

import json
import re
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent


# ==============================================================================
# Helper functions for YAML loading
# ==============================================================================

def load_yaml_file(file_path: Path) -> List[Dict[str, Any]]:
    """Loads all YAML documents from a file."""
    assert file_path.exists(), f"File does not exist: {file_path}"
    with file_path.open("r", encoding="utf-8") as f:
        return list(yaml.safe_load_all(f))


# ==============================================================================
# Domain Models for Binary Authorization Simulation (Canonical Imports)
# ==============================================================================

import sys
sys.path.insert(0, str(REPO_ROOT))

from scripts.verify_binary_authorization_provenance import (
    AdmissionDecision,
    AttestationOccurrence,
    BinaryAuthorizationAdmissionController,
    ContainerSpec,
    DeploymentRequest,
    EnforcementMode,
    EvaluationMode,
    EvaluationVerdict,
)


# ==============================================================================
# PART 1: Declarative Policy & Infrastructure Manifest Validation
# ==============================================================================

class TestDeclarativePolicyManifests:
    """Verifies declarative YAML policy manifests and pipeline configurations."""

    def test_binauthz_project_policy_structure(self):
        """Verifies infra/binary_authorization/binauthz-policy.yaml conforms to project policy schema."""
        policy_path = REPO_ROOT / "infra" / "binary_authorization" / "binauthz-policy.yaml"
        assert policy_path.exists(), "infra/binary_authorization/binauthz-policy.yaml must exist"

        docs = load_yaml_file(policy_path)
        assert len(docs) == 1, "binauthz-policy.yaml must contain exactly 1 YAML document"
        policy = docs[0]

        # Verify top-level metadata
        assert policy.get("name") == "projects/riccardo-blog-test-v1/policy"
        assert policy.get("globalPolicyEvaluationMode") == "ENABLE"
        assert "description" in policy
        assert "Cloud Build" in policy["description"] or "built-by-cloud-build" in policy["description"]

        # Verify default admission rule
        default_rule = policy.get("defaultAdmissionRule")
        assert default_rule is not None, "defaultAdmissionRule must be defined"
        assert default_rule.get("evaluationMode") == "REQUIRE_ATTESTATION"
        assert default_rule.get("enforcementMode") == "ENFORCED_BLOCK_AND_AUDIT_LOG"

        required_attestors = default_rule.get("requireAttestationsBy", [])
        expected_attestor = "projects/riccardo-blog-test-v1/attestors/built-by-cloud-build"
        assert expected_attestor in required_attestors, (
            f"defaultAdmissionRule must require attestor '{expected_attestor}'"
        )

        # Verify existing clusterAdmissionRules are preserved
        clusters = policy.get("clusterAdmissionRules", {})
        assert "us-central1.jump-app-cluster-jump-dev" in clusters
        assert "us-central1.jump-app-cluster-jump-prod" in clusters
        assert "us-central1.jump-app-cluster-jump-qa" in clusters

    def test_platform_policy_manifest_structure(self):
        """Verifies infra/binary_authorization/platform-policy.yaml conforms to Cloud Run platform policy schema."""
        policy_path = REPO_ROOT / "infra" / "binary_authorization" / "platform-policy.yaml"
        assert policy_path.exists(), "infra/binary_authorization/platform-policy.yaml must exist"

        docs = load_yaml_file(policy_path)
        assert len(docs) == 1, "platform-policy.yaml must contain exactly 1 YAML document"
        policy = docs[0]

        assert "projects/riccardo-blog-test-v1/platforms/cloudRun/policies/" in policy.get("name", "")
        assert "cloudRunPolicy" in policy, "platform policy must define cloudRunPolicy"

        cr_policy = policy["cloudRunPolicy"]
        assert "rule" in cr_policy, "cloudRunPolicy must define rule"

        rule = cr_policy["rule"]
        assert rule.get("evaluationMode") == "REQUIRE_ATTESTATION"
        assert rule.get("enforcementMode") == "ENFORCED_BLOCK_AND_AUDIT_LOG"

        attestors = rule.get("requiredAttestors", [])

        assert len(attestors) >= 1, "rule must specify at least one requiredAttestor"
        attestor_ids = [a.get("id") for a in attestors]
        assert "built-by-cloud-build" in attestor_ids

        notes = [a.get("attestationNote") for a in attestors]
        assert "projects/riccardo-blog-test-v1/notes/built-by-cloud-build" in notes

    def test_cloudrun_template_declares_binary_authorization(self):
        """Verifies that infra/cloudrun/service-v3.yaml.template enables Binary Authorization."""
        template_path = REPO_ROOT / "infra" / "cloudrun" / "service-v3.yaml.template"
        assert template_path.exists(), "infra/cloudrun/service-v3.yaml.template must exist"

        docs = load_yaml_file(template_path)
        assert len(docs) == 1
        svc = docs[0]

        annotations = svc.get("metadata", {}).get("annotations", {})
        assert annotations.get("run.googleapis.com/binary-authorization") == "default", (
            "Cloud Run service metadata.annotations must declare 'run.googleapis.com/binary-authorization: default'"
        )

    def test_cloudbuild_v3_declares_requested_verify_option(self):
        """Verifies that cloudbuild-v3.yaml enables verified build options for SLSA provenance."""
        cb_path = REPO_ROOT / "cloudbuild-v3.yaml"
        assert cb_path.exists(), "cloudbuild-v3.yaml must exist"

        docs = load_yaml_file(cb_path)
        assert len(docs) == 1
        cb = docs[0]

        options = cb.get("options", {})
        assert options.get("requestedVerifyOption") == "VERIFIED", (
            "cloudbuild-v3.yaml options must declare requestedVerifyOption: 'VERIFIED'"
        )

    def test_readme_and_documentation_present(self):
        """Verifies that infra/binary_authorization/README.md documents policy usage and breakglass."""
        readme_path = REPO_ROOT / "infra" / "binary_authorization" / "README.md"
        assert readme_path.exists(), "infra/binary_authorization/README.md must exist"
        content = readme_path.read_text(encoding="utf-8")

        assert "built-by-cloud-build" in content
        assert "gcloud container binauthz policy import" in content
        assert "run.googleapis.com/binary-authorization" in content
        assert "breakglass" in content

    def test_alerting_policy_manifest_conformance(self):
        """Verifies infra/binary_authorization/alerting-policy.yaml conforms to Cloud Monitoring schema."""
        alerting_path = REPO_ROOT / "infra" / "binary_authorization" / "alerting-policy.yaml"
        assert alerting_path.exists(), "infra/binary_authorization/alerting-policy.yaml must exist"

        docs = load_yaml_file(alerting_path)
        assert len(docs) == 1, "alerting-policy.yaml must contain exactly 1 document"
        alert_policy = docs[0]

        assert "displayName" in alert_policy
        assert "Binary Authorization" in alert_policy["displayName"]
        assert alert_policy.get("combiner") in ["OR", "AND"]
        assert alert_policy.get("enabled") is True

        # Cloud Monitoring log-match policies require a single condition
        conditions = alert_policy.get("conditions", [])
        assert len(conditions) == 1, "Cloud Monitoring log-match policies must contain exactly 1 condition"

        cond = conditions[0]
        assert "conditionMatchedLog" in cond, "Condition must define conditionMatchedLog"
        filter_expr = cond["conditionMatchedLog"].get("filter", "")

        assert "cloudaudit.googleapis.com%2Factivity" in filter_expr
        assert "run.googleapis.com" in filter_expr
        assert "binary-authorization-breakglass" in filter_expr
        assert "status.code=9" in filter_expr or "status.code = 9" in filter_expr

        alert_strategy = alert_policy.get("alertStrategy", {})
        assert "notificationRateLimit" in alert_strategy
        assert alert_strategy["notificationRateLimit"].get("period") == "300s"



# ==============================================================================
# PART 2: Unit & Mock Admission Controller Decisions
# ==============================================================================

class TestAdmissionControllerEvaluation:
    """Tests admission controller decision logic under standard and boundary scenarios."""

    @pytest.fixture
    def policy_config(self) -> Dict[str, Any]:
        policy_path = REPO_ROOT / "infra" / "binary_authorization" / "binauthz-policy.yaml"
        return load_yaml_file(policy_path)[0]

    @pytest.fixture
    def compliant_attestation(self) -> Tuple[str, AttestationOccurrence]:
        digest = "sha256:4a8b78cf18a2283d5a4be46df8f79d1234567890abcdef1234567890abcdef12"
        occ = AttestationOccurrence(
            resource_uri=f"us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3@{digest}",
            note_name="projects/riccardo-blog-test-v1/notes/built-by-cloud-build",
            attestor="projects/riccardo-blog-test-v1/attestors/built-by-cloud-build",
            signature="MEQCIDeadBeef1234567890==...",
            public_key_id="//cloudkms.googleapis.com/v1/projects/riccardo-blog-test-v1/locations/us-central1/keyRings/binauthz/cryptoKeys/cloud-build/cryptoKeyVersions/1",
            serialized_payload=json.dumps({"build": {"id": "cb-build-98234", "provenance": "SLSA_BUILD_LEVEL_3"}}),
        )
        return digest, occ

    def test_compliant_cloud_build_image_admitted(self, policy_config, compliant_attestation):
        """Verifies that a container image built by Cloud Build with valid attestation is admitted."""
        digest, occ = compliant_attestation
        controller = BinaryAuthorizationAdmissionController(
            policy_dict=policy_config,
            attestation_store={digest: [occ]},
        )

        request = DeploymentRequest(
            service_name="conductor-v3-backend-prod",
            image_url="us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3",
            image_digest=digest,
            annotations={"run.googleapis.com/binary-authorization": "default"},
        )

        decision = controller.evaluate(request)
        assert decision.allowed is True
        assert decision.verdict == EvaluationVerdict.ALLOW
        assert decision.status_code == 200
        assert "valid attestation" in decision.explanation

    def test_unattested_image_rejected_with_412(self, policy_config):
        """Verifies that an image without attestation is rejected with HTTP 412."""
        controller = BinaryAuthorizationAdmissionController(
            policy_dict=policy_config,
            attestation_store={},  # No attestations
        )

        unattested_digest = "sha256:0000000000000000000000000000000000000000000000000000000000000000"
        request = DeploymentRequest(
            service_name="conductor-v3-backend-staging",
            image_url="us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3",
            image_digest=unattested_digest,
            annotations={"run.googleapis.com/binary-authorization": "default"},
        )

        decision = controller.evaluate(request)
        assert decision.allowed is False
        assert decision.verdict == EvaluationVerdict.DENY
        assert decision.status_code == 412
        assert "lacks required attestations" in decision.explanation
        assert decision.audit_event is not None
        assert decision.audit_event["protoPayload"]["status"]["code"] == 9

    def test_allowlist_bypass_pattern(self, policy_config):
        """Verifies that images matching allowlist patterns bypass attestation checks."""
        policy_with_allowlist = dict(policy_config)
        policy_with_allowlist["cloudRunPolicy"] = {
            "allowlistPatterns": [
                "us-central1-docker.pkg.dev/riccardo-blog-test-v1/debug-repo/*",
            ]
        }
        controller = BinaryAuthorizationAdmissionController(
            policy_dict=policy_with_allowlist,
            attestation_store={},
        )

        debug_digest = "sha256:abcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890"
        request = DeploymentRequest(
            service_name="conductor-v3-backend-dev",
            image_url="us-central1-docker.pkg.dev/riccardo-blog-test-v1/debug-repo/debugger",
            image_digest=debug_digest,
            annotations={"run.googleapis.com/binary-authorization": "default"},
        )

        decision = controller.evaluate(request)
        assert decision.allowed is True
        assert decision.verdict == EvaluationVerdict.ALLOW_ALLOWLIST
        assert decision.status_code == 200

    def test_dry_run_mode_permits_deployment_with_audit_log(self, policy_config):
        """Verifies DRYRUN_AUDIT_LOG_ONLY permits deployment but logs denial audit event."""
        dryrun_policy = dict(policy_config)
        dryrun_policy["defaultAdmissionRule"] = dict(policy_config["defaultAdmissionRule"])
        dryrun_policy["defaultAdmissionRule"]["enforcementMode"] = "DRYRUN_AUDIT_LOG_ONLY"

        controller = BinaryAuthorizationAdmissionController(
            policy_dict=dryrun_policy,
            attestation_store={},
        )

        unverified_digest = "sha256:1111222233334444555566667777888899990000aaaabbbbccccddddeeeeffff"
        request = DeploymentRequest(
            service_name="conductor-v3-backend-dev",
            image_url="us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3",
            image_digest=unverified_digest,
            annotations={"run.googleapis.com/binary-authorization": "default"},
        )

        decision = controller.evaluate(request)
        assert decision.allowed is True  # Dry-run allows deployment
        assert decision.verdict == EvaluationVerdict.DENY
        assert "DRY RUN" in decision.explanation
        assert decision.audit_event is not None
        assert decision.audit_event["protoPayload"]["metadata"]["binaryAuthorizationEvaluationVerdict"] == "VERDICT_DENIED"

    def test_explicit_binary_authorization_disabled_annotation_bypasses_evaluation(self, policy_config):
        """Verifies that 'run.googleapis.com/binary-authorization: disabled' explicitly bypasses checks."""
        controller = BinaryAuthorizationAdmissionController(policy_dict=policy_config, attestation_store={})
        request = DeploymentRequest(
            service_name="conductor-v3-backend-dev",
            image_url="docker.io/library/nginx",
            image_digest="sha256:0000000000000000000000000000000000000000000000000000000000000000",
            annotations={"run.googleapis.com/binary-authorization": "disabled"},
        )
        decision = controller.evaluate(request)
        assert decision.allowed is True
        assert decision.status_code == 200
        assert "disabled" in decision.explanation

    def test_global_policy_evaluation_mode_allows_system_images(self, policy_config):
        """Verifies that Google system base images are admitted under globalPolicyEvaluationMode: ENABLE."""
        controller = BinaryAuthorizationAdmissionController(policy_dict=policy_config, attestation_store={})
        request = DeploymentRequest(
            service_name="conductor-v3-backend-dev",
            image_url="gcr.io/distroless/static-debian12",
            image_digest="sha256:e977a4199996d99723528b7e2cc4a3770425f190e38a2e584f227feef30e550e",
            annotations={"run.googleapis.com/binary-authorization": "default"},
        )
        decision = controller.evaluate(request)
        assert decision.allowed is True
        assert decision.status_code == 200
        assert "global system policy" in decision.explanation

    def test_allowlist_regex_special_characters_handling(self, policy_config):
        """Verifies that allowlist patterns with regex special characters (e.g. ., +) are safely escaped."""
        policy_with_escaped = dict(policy_config)
        policy_with_escaped["cloudRunPolicy"] = {
            "allowlistPatterns": [
                "us-central1-docker.pkg.dev/my-corp.test+project/*",
            ]
        }
        controller = BinaryAuthorizationAdmissionController(policy_dict=policy_with_escaped, attestation_store={})

        # Matching repo
        req_match = DeploymentRequest(
            service_name="conductor-v3-backend-dev",
            image_url="us-central1-docker.pkg.dev/my-corp.test+project/conductor",
            image_digest="sha256:1111222233334444555566667777888899990000aaaabbbbccccddddeeeeffff",
            annotations={"run.googleapis.com/binary-authorization": "default"},
        )
        assert controller.evaluate(req_match).allowed is True

        # Malicious non-matching repo trying to exploit unescaped '.' as wildcard
        req_spoof = DeploymentRequest(
            service_name="conductor-v3-backend-dev",
            image_url="us-central1-docker.pkg.dev/my-corpXtest+project/conductor",
            image_digest="sha256:1111222233334444555566667777888899990000aaaabbbbccccddddeeeeffff",
            annotations={"run.googleapis.com/binary-authorization": "default"},
        )
        assert controller.evaluate(req_spoof).allowed is False

    def test_malformed_image_digest_validation(self, policy_config):
        """Verifies that malformed image digests are rejected during admission evaluation."""
        controller = BinaryAuthorizationAdmissionController(policy_dict=policy_config, attestation_store={})
        request = DeploymentRequest(
            service_name="conductor-v3-backend-prod",
            image_url="us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3",
            image_digest="not-a-sha256-digest-format!",
            annotations={"run.googleapis.com/binary-authorization": "default"},
        )
        decision = controller.evaluate(request)
        assert decision.allowed is False
        assert "malformed digest" in decision.explanation

    def test_platform_policy_manifest_evaluation_compliant_image_admitted(self, compliant_attestation):
        """Verifies infra/binary_authorization/platform-policy.yaml directly admits compliant Cloud Build image."""
        platform_policy_path = REPO_ROOT / "infra" / "binary_authorization" / "platform-policy.yaml"
        platform_policy = load_yaml_file(platform_policy_path)[0]

        digest, occ = compliant_attestation
        controller = BinaryAuthorizationAdmissionController(
            policy_dict=platform_policy,
            attestation_store={digest: [occ]},
        )

        request = DeploymentRequest(
            service_name="conductor-v3-backend-prod",
            image_url="us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3",
            image_digest=digest,
            annotations={"run.googleapis.com/binary-authorization": "default"},
        )

        decision = controller.evaluate(request)
        assert decision.allowed is True
        assert decision.verdict == EvaluationVerdict.ALLOW
        assert decision.status_code == 200

    def test_platform_policy_manifest_evaluation_unattested_image_rejected(self):
        """Verifies infra/binary_authorization/platform-policy.yaml rejects unattested images."""
        platform_policy_path = REPO_ROOT / "infra" / "binary_authorization" / "platform-policy.yaml"
        platform_policy = load_yaml_file(platform_policy_path)[0]

        controller = BinaryAuthorizationAdmissionController(
            policy_dict=platform_policy,
            attestation_store={},
        )

        request = DeploymentRequest(
            service_name="conductor-v3-backend-prod",
            image_url="docker.io/library/nginx",
            image_digest="sha256:0000000000000000000000000000000000000000000000000000000000000000",
            annotations={"run.googleapis.com/binary-authorization": "default"},
        )

        decision = controller.evaluate(request)
        assert decision.allowed is False
        assert decision.verdict == EvaluationVerdict.DENY
        assert decision.status_code == 412
        assert "lacks required attestations" in decision.explanation

    def test_container_spec_digest_extraction_from_image_url(self):
        """Verifies ContainerSpec automatically extracts digest when embedded in image_url."""
        digest = "sha256:d8c68310e25d7747e96d1eca4db36d4a0d275b6e89f9e38d87c73d03a62a4928"
        full_url = f"us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3@{digest}"

        spec = ContainerSpec(image_url=full_url)
        assert spec.image_url == "us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3"
        assert spec.image_digest == digest
        assert spec.full_resource_url == full_url

    def test_container_spec_embedded_digest_with_explicit_digest_prevents_duplication(self):
        """Verifies ContainerSpec does not duplicate @sha256: if digest is passed both in URL and explicitly."""
        digest = "sha256:d8c68310e25d7747e96d1eca4db36d4a0d275b6e89f9e38d87c73d03a62a4928"
        full_url = f"us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3@{digest}"

        spec = ContainerSpec(image_url=full_url, image_digest=digest)
        assert spec.full_resource_url == full_url
        assert spec.full_resource_url.count("@") == 1

    def test_empty_container_image_specification_rejected(self, policy_config):
        """Verifies that a container specification with an empty image is rejected immediately."""
        controller = BinaryAuthorizationAdmissionController(policy_dict=policy_config, attestation_store={})
        for empty_img in ["", "   ", "\t\n"]:
            request = DeploymentRequest(
                service_name="conductor-v3-backend-prod",
                image_url=empty_img,
                image_digest="",
                annotations={"run.googleapis.com/binary-authorization": "default"},
            )
            decision = controller.evaluate(request)
            assert decision.allowed is False, f"Image '{repr(empty_img)}' should be rejected"
            assert decision.status_code == 412
            assert "has no image specified" in decision.explanation

    def test_whitespace_only_container_image_rejected_under_always_allow(self):
        """Verifies that even under ALWAYS_ALLOW policy, whitespace-only container images are rejected."""
        policy_always_allow = {
            "name": "projects/riccardo-blog-test-v1/policy",
            "defaultAdmissionRule": {
                "evaluationMode": "ALWAYS_ALLOW",
                "enforcementMode": "ENFORCED_BLOCK_AND_AUDIT_LOG",
            },
        }
        controller = BinaryAuthorizationAdmissionController(policy_dict=policy_always_allow, attestation_store={})
        request = DeploymentRequest(
            service_name="conductor-v3-backend-prod",
            image_url="   ",
            annotations={"run.googleapis.com/binary-authorization": "default"},
        )
        decision = controller.evaluate(request)
        assert decision.allowed is False
        assert decision.status_code == 412
        assert "has no image specified" in decision.explanation

    def test_container_spec_whitespace_stripping_and_sanitization(self, policy_config, compliant_attestation):
        """Verifies that leading and trailing whitespace in image URL and digest are safely sanitized."""
        digest, occ = compliant_attestation
        controller = BinaryAuthorizationAdmissionController(
            policy_dict=policy_config,
            attestation_store={digest: [occ]},
        )
        padded_url = "  us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3  "
        padded_digest = f"  {digest}  "
        request = DeploymentRequest(
            service_name="conductor-v3-backend-prod",
            image_url=padded_url,
            image_digest=padded_digest,
            annotations={"run.googleapis.com/binary-authorization": "default"},
        )
        decision = controller.evaluate(request)
        assert decision.allowed is True
        assert decision.status_code == 200

    def test_tag_only_deployment_blocked_under_require_attestation(self, policy_config):
        """Verifies that deploying an image by tag only without digest is rejected under REQUIRE_ATTESTATION."""
        controller = BinaryAuthorizationAdmissionController(policy_dict=policy_config, attestation_store={})
        request = DeploymentRequest(
            service_name="conductor-v3-backend-prod",
            image_url="us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3:latest",
            annotations={"run.googleapis.com/binary-authorization": "default"},
        )
        decision = controller.evaluate(request)
        assert decision.allowed is False
        assert decision.status_code == 412
        assert "lacks required attestations" in decision.explanation

    def test_attestor_matching_by_short_id_and_full_resource_name(self, policy_config):
        """Verifies attestor matching succeeds using short ID, full resource name, or attestation note."""
        digest = "sha256:1111222233334444555566667777888899990000aaaabbbbccccddddeeeeffff"
        occ_short = AttestationOccurrence(
            resource_uri=f"us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3@{digest}",
            note_name="projects/riccardo-blog-test-v1/notes/built-by-cloud-build",
            attestor="built-by-cloud-build",
            signature="MEQCIDeadBeef==",
            public_key_id="key-1",
            serialized_payload="{}",
        )
        controller = BinaryAuthorizationAdmissionController(
            policy_dict=policy_config,
            attestation_store={digest: [occ_short]},
        )
        req = DeploymentRequest(
            service_name="conductor-v3-backend-prod",
            image_url="us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3",
            image_digest=digest,
            annotations={"run.googleapis.com/binary-authorization": "default"},
        )
        decision = controller.evaluate(req)
        assert decision.allowed is True
        assert decision.status_code == 200

    def test_adversarial_unsigned_attestation_occurrence_rejected(self, policy_config):
        """ADVERSARIAL: Attestation occurrences lacking cryptographic signature or key ID are rejected."""
        digest = "sha256:1111222233334444555566667777888899990000aaaabbbbccccddddeeeeffff"
        # Test empty signature and whitespace-only signature
        for invalid_sig, invalid_key in [("", "key-1"), ("   ", "key-1"), ("MEQCIDeadBeef==", ""), ("MEQCIDeadBeef==", "   ")]:
            occ_invalid = AttestationOccurrence(
                resource_uri=f"us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3@{digest}",
                note_name="projects/riccardo-blog-test-v1/notes/built-by-cloud-build",
                attestor="built-by-cloud-build",
                signature=invalid_sig,
                public_key_id=invalid_key,
                serialized_payload="{}",
            )
            controller = BinaryAuthorizationAdmissionController(
                policy_dict=policy_config,
                attestation_store={digest: [occ_invalid]},
            )
            req = DeploymentRequest(
                service_name="conductor-v3-backend-prod",
                image_url="us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3",
                image_digest=digest,
                annotations={"run.googleapis.com/binary-authorization": "default"},
            )
            decision = controller.evaluate(req)
            assert decision.allowed is False, f"Occurrence with signature='{invalid_sig}', key='{invalid_key}' must be rejected"
            assert decision.status_code == 412
            assert "lacks required attestations" in decision.explanation

    def test_deployment_request_multi_container_full_resource_url_precedence(self):
        """Verifies full_resource_url correctly reflects all containers when containers list is provided."""
        c1 = ContainerSpec(name="c1", image_url="us-central1-docker.pkg.dev/project/repo/c1", image_digest="sha256:11111111111111111111111111111111")
        c2 = ContainerSpec(name="c2", image_url="us-central1-docker.pkg.dev/project/repo/c2", image_digest="sha256:22222222222222222222222222222222")
        req = DeploymentRequest(
            service_name="conductor-v3-backend-prod",
            image_url="us-central1-docker.pkg.dev/project/repo/unused-single-image",
            containers=[c1, c2],
        )
        assert c1.full_resource_url in req.full_resource_url
        assert c2.full_resource_url in req.full_resource_url
        assert "unused-single-image" not in req.full_resource_url

    def test_global_system_policy_supports_regional_artifact_registry_domains(self, policy_config):
        """Verifies regional Google-managed Artifact Registry domains are admitted under globalPolicyEvaluationMode."""
        controller = BinaryAuthorizationAdmissionController(policy_dict=policy_config, attestation_store={})
        for domain in ["europe-docker.pkg.dev", "asia-docker.pkg.dev", "us-docker.pkg.dev", "docker.pkg.dev"]:
            request = DeploymentRequest(
                service_name="conductor-v3-backend-dev",
                image_url=f"{domain}/google-containers/pause",
                image_digest="sha256:1111222233334444555566667777888899990000aaaabbbbccccddddeeeeffff",
                annotations={"run.googleapis.com/binary-authorization": "default"},
            )
            decision = controller.evaluate(request)
            assert decision.allowed is True, f"Domain {domain} must be admitted under global system policy"
            assert decision.status_code == 200
            assert "global system policy" in decision.explanation

    def test_container_spec_conflicting_embedded_and_explicit_digest_raises_error(self):
        """ADVERSARIAL: ContainerSpec and DeploymentRequest reject conflicting embedded and explicit digests."""
        embedded_digest = "sha256:1111111111111111111111111111111111111111111111111111111111111111"
        explicit_digest = "sha256:2222222222222222222222222222222222222222222222222222222222222222"
        full_url = f"us-central1-docker.pkg.dev/project/repo/image@{embedded_digest}"

        with pytest.raises(ValueError, match="Conflicting digests"):
            ContainerSpec(image_url=full_url, image_digest=explicit_digest)

        with pytest.raises(ValueError, match="Conflicting digests"):
            DeploymentRequest(
                service_name="conductor-v3-backend-prod",
                image_url=full_url,
                image_digest=explicit_digest,
            )

    def test_adversarial_cross_repository_attestation_replay_rejected(self, policy_config):
        """ADVERSARIAL: Attestation created for an unrelated repository cannot authorize a target repository."""
        digest = "sha256:4a8b78cf18a2283d5a4be46df8f79d1234567890abcdef1234567890abcdef12"
        occ_unrelated_repo = AttestationOccurrence(
            resource_uri=f"us-central1-docker.pkg.dev/riccardo-blog-test-v1/untrusted-repo/evil-image@{digest}",
            note_name="projects/riccardo-blog-test-v1/notes/built-by-cloud-build",
            attestor="projects/riccardo-blog-test-v1/attestors/built-by-cloud-build",
            signature="MEQCIDeadBeef1234567890==",
            public_key_id="//cloudkms.googleapis.com/v1/projects/riccardo-blog-test-v1/locations/us-central1/keyRings/binauthz/cryptoKeys/cloud-build/cryptoKeyVersions/1",
            serialized_payload=json.dumps({"build": "untrusted"}),
        )
        controller = BinaryAuthorizationAdmissionController(
            policy_dict=policy_config,
            attestation_store={digest: [occ_unrelated_repo]},
        )
        req = DeploymentRequest(
            service_name="conductor-v3-backend-prod",
            image_url="us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3",
            image_digest=digest,
            annotations={"run.googleapis.com/binary-authorization": "default"},
        )
        decision = controller.evaluate(req)
        assert decision.allowed is False, "Cross-repository attestation replay must be blocked"
        assert decision.status_code == 412
        assert "lacks required attestations" in decision.explanation

    def test_adversarial_dryrun_cannot_bypass_empty_image_or_malformed_digest(self, policy_config):
        """ADVERSARIAL: DRYRUN_AUDIT_LOG_ONLY cannot bypass empty image specification or malformed digest."""
        dryrun_policy = dict(policy_config)
        dryrun_policy["defaultAdmissionRule"] = dict(policy_config["defaultAdmissionRule"])
        dryrun_policy["defaultAdmissionRule"]["enforcementMode"] = "DRYRUN_AUDIT_LOG_ONLY"

        controller = BinaryAuthorizationAdmissionController(policy_dict=dryrun_policy, attestation_store={})

        # Empty image must be rejected even under dry run
        req_empty = DeploymentRequest(
            service_name="conductor-v3-backend-dev",
            image_url="   ",
            image_digest="",
            annotations={"run.googleapis.com/binary-authorization": "default"},
        )
        decision_empty = controller.evaluate(req_empty)
        assert decision_empty.allowed is False, "Dry-run mode must NOT admit empty container image"
        assert decision_empty.status_code == 412

        # Malformed digest must be rejected even under dry run
        req_malformed = DeploymentRequest(
            service_name="conductor-v3-backend-dev",
            image_url="us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3",
            image_digest="not-a-valid-digest",
            annotations={"run.googleapis.com/binary-authorization": "default"},
        )
        decision_malformed = controller.evaluate(req_malformed)
        assert decision_malformed.allowed is False, "Dry-run mode must NOT admit malformed digest"
        assert decision_malformed.status_code == 412




# ==============================================================================
# PART 2B: Multi-Container Cloud Run Sidecar Admission
# ==============================================================================

class TestMultiContainerCloudRunAdmission:
    """Verifies Binary Authorization behavior on multi-container Cloud Run services (primary + sidecar)."""

    @pytest.fixture
    def policy_config(self) -> Dict[str, Any]:
        policy_path = REPO_ROOT / "infra" / "binary_authorization" / "binauthz-policy.yaml"
        return load_yaml_file(policy_path)[0]

    @pytest.fixture
    def genuine_attestations(self) -> Dict[str, List[AttestationOccurrence]]:
        digest_primary = "sha256:aaaabbbbccccddddeeeeffff0000111122223333444455556666777788889999"
        digest_sidecar = "sha256:9999888877776666555544443333222211110000ffeeddccbbaa998877665544"
        occ_primary = AttestationOccurrence(
            resource_uri=f"us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3@{digest_primary}",
            note_name="projects/riccardo-blog-test-v1/notes/built-by-cloud-build",
            attestor="projects/riccardo-blog-test-v1/attestors/built-by-cloud-build",
            signature="MEQCIDeadBeef1111==",
            public_key_id="kms-key-1",
            serialized_payload="{}",
        )
        occ_sidecar = AttestationOccurrence(
            resource_uri=f"us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/model-armor-sidecar@{digest_sidecar}",
            note_name="projects/riccardo-blog-test-v1/notes/built-by-cloud-build",
            attestor="projects/riccardo-blog-test-v1/attestors/built-by-cloud-build",
            signature="MEQCIDeadBeef2222==",
            public_key_id="kms-key-1",
            serialized_payload="{}",
        )
        return {
            digest_primary: [occ_primary],
            digest_sidecar: [occ_sidecar],
        }

    def test_multicontainer_service_compliant_primary_and_sidecar_admitted(self, policy_config, genuine_attestations):
        """Verifies that multi-container service where both primary and sidecar are attested is admitted."""
        controller = BinaryAuthorizationAdmissionController(policy_dict=policy_config, attestation_store=genuine_attestations)
        primary = ContainerSpec(
            name="conductor-app",
            image_url="us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3",
            image_digest="sha256:aaaabbbbccccddddeeeeffff0000111122223333444455556666777788889999",
        )
        sidecar = ContainerSpec(
            name="model-armor-sidecar",
            image_url="us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/model-armor-sidecar",
            image_digest="sha256:9999888877776666555544443333222211110000ffeeddccbbaa998877665544",
        )
        request = DeploymentRequest(
            service_name="conductor-v3-backend-prod",
            containers=[primary, sidecar],
            annotations={"run.googleapis.com/binary-authorization": "default"},
        )
        decision = controller.evaluate(request)
        assert decision.allowed is True
        assert decision.status_code == 200
        assert decision.verdict == EvaluationVerdict.ALLOW

    def test_multicontainer_service_unauthorized_sidecar_blocked(self, policy_config, genuine_attestations):
        """Verifies that if primary is attested but sidecar is unverified, entire service is blocked."""
        controller = BinaryAuthorizationAdmissionController(policy_dict=policy_config, attestation_store=genuine_attestations)
        primary = ContainerSpec(
            name="conductor-app",
            image_url="us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3",
            image_digest="sha256:aaaabbbbccccddddeeeeffff0000111122223333444455556666777788889999",
        )
        unauthorized_sidecar = ContainerSpec(
            name="envoy-proxy",
            image_url="docker.io/library/envoyproxy",
            image_digest="sha256:0000000000000000000000000000000000000000000000000000000000000000",
        )
        request = DeploymentRequest(
            service_name="conductor-v3-backend-prod",
            containers=[primary, unauthorized_sidecar],
            annotations={"run.googleapis.com/binary-authorization": "default"},
        )
        decision = controller.evaluate(request)
        assert decision.allowed is False
        assert decision.status_code == 412
        assert "lacks required attestations" in decision.explanation

    def test_multicontainer_service_unauthorized_primary_with_compliant_sidecar_blocked(self, policy_config, genuine_attestations):
        """Verifies that if sidecar is attested but primary is unverified, entire service is blocked."""
        controller = BinaryAuthorizationAdmissionController(policy_dict=policy_config, attestation_store=genuine_attestations)
        unverified_primary = ContainerSpec(
            name="conductor-app",
            image_url="us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3",
            image_digest="sha256:unverified_primary_container_digest_123456789",
        )
        sidecar = ContainerSpec(
            name="model-armor-sidecar",
            image_url="us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/model-armor-sidecar",
            image_digest="sha256:9999888877776666555544443333222211110000ffeeddccbbaa998877665544",
        )
        request = DeploymentRequest(
            service_name="conductor-v3-backend-prod",
            containers=[unverified_primary, sidecar],
            annotations={"run.googleapis.com/binary-authorization": "default"},
        )
        decision = controller.evaluate(request)
        assert decision.allowed is False
        assert decision.status_code == 412

    def test_multicontainer_service_breakglass_admits_both(self, policy_config, genuine_attestations):
        """Verifies that valid emergency breakglass admits multi-container service with unverified sidecar."""
        controller = BinaryAuthorizationAdmissionController(policy_dict=policy_config, attestation_store=genuine_attestations)
        primary = ContainerSpec(
            name="conductor-app",
            image_url="us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3",
            image_digest="sha256:aaaabbbbccccddddeeeeffff0000111122223333444455556666777788889999",
        )
        unauthorized_sidecar = ContainerSpec(
            name="envoy-proxy",
            image_url="docker.io/library/envoyproxy",
            image_digest="sha256:0000000000000000000000000000000000000000000000000000000000000000",
        )
        request = DeploymentRequest(
            service_name="conductor-v3-backend-prod",
            containers=[primary, unauthorized_sidecar],
            annotations={
                "run.googleapis.com/binary-authorization": "default",
                "run.googleapis.com/binary-authorization-breakglass": "INC-99123: Emergency sidecar deployment for telemetry outage",
            },
        )
        decision = controller.evaluate(request)
        assert decision.allowed is True
        assert decision.status_code == 200
        assert decision.verdict == EvaluationVerdict.ALLOW_BREAKGLASS
        assert decision.breakglass_used is True

    def test_multicontainer_service_audit_event_records_all_containers(self, policy_config, genuine_attestations):
        """Verifies multi-container deployment requests record full resource URLs for all containers."""
        primary = ContainerSpec(
            name="conductor-app",
            image_url="us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3",
            image_digest="sha256:aaaabbbbccccddddeeeeffff0000111122223333444455556666777788889999",
        )
        sidecar = ContainerSpec(
            name="model-armor-sidecar",
            image_url="us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/model-armor-sidecar",
            image_digest="sha256:9999888877776666555544443333222211110000ffeeddccbbaa998877665544",
        )
        request = DeploymentRequest(
            service_name="conductor-v3-backend-prod",
            containers=[primary, sidecar],
            annotations={"run.googleapis.com/binary-authorization": "default"},
        )
        assert primary.full_resource_url in request.full_resource_url
        assert sidecar.full_resource_url in request.full_resource_url

    def test_multicontainer_service_mixed_system_and_allowlist_does_not_leak_allowlist_verdict(self, policy_config):
        """Verifies a multi-container workload with 1 system image and 1 allowlisted image does not claim all matched allowlist."""
        policy_with_allowlist = dict(policy_config)
        policy_with_allowlist["cloudRunPolicy"] = {
            "allowlistPatterns": [
                "us-central1-docker.pkg.dev/riccardo-blog-test-v1/debug-repo/*",
            ]
        }
        controller = BinaryAuthorizationAdmissionController(
            policy_dict=policy_with_allowlist,
            attestation_store={},
        )
        c_system = ContainerSpec(
            name="system-base",
            image_url="gcr.io/distroless/static-debian12",
            image_digest="sha256:e977a4199996d99723528b7e2cc4a3770425f190e38a2e584f227feef30e550e",
        )
        c_allowlist = ContainerSpec(
            name="debug-sidecar",
            image_url="us-central1-docker.pkg.dev/riccardo-blog-test-v1/debug-repo/debugger",
            image_digest="sha256:abcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890",
        )
        request = DeploymentRequest(
            service_name="conductor-v3-backend-dev",
            containers=[c_system, c_allowlist],
            annotations={"run.googleapis.com/binary-authorization": "default"},
        )
        decision = controller.evaluate(request)
        assert decision.allowed is True
        assert decision.status_code == 200
        # Crucial invariant: must NOT return ALLOW_ALLOWLIST because c_system is NOT on the allowlist
        assert decision.verdict == EvaluationVerdict.ALLOW
        assert "matched allowlist pattern" not in decision.explanation
        assert "passed policy admission evaluation" in decision.explanation

    def test_multicontainer_service_distinct_attestors_preserved_in_decision(self, policy_config):
        """Verifies multi-container workloads attested by distinct attestors preserve all verified attestors."""
        digest1 = "sha256:1111111111111111111111111111111111111111111111111111111111111111"
        digest2 = "sha256:2222222222222222222222222222222222222222222222222222222222222222"

        occ1 = AttestationOccurrence(
            resource_uri=f"us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/app1@{digest1}",
            note_name="projects/riccardo-blog-test-v1/notes/built-by-cloud-build",
            attestor="built-by-cloud-build",
            signature="sig1==",
            public_key_id="key1",
            serialized_payload="{}",
        )
        occ2 = AttestationOccurrence(
            resource_uri=f"us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/app2@{digest2}",
            note_name="projects/riccardo-blog-test-v1/notes/built-by-cloud-build",
            attestor="security-scanner",
            signature="sig2==",
            public_key_id="key2",
            serialized_payload="{}",
        )

        # Policy requiring either built-by-cloud-build or security-scanner
        multi_attestor_policy = dict(policy_config)
        multi_attestor_policy["defaultAdmissionRule"] = {
            "evaluationMode": "REQUIRE_ATTESTATION",
            "enforcementMode": "ENFORCED_BLOCK_AND_AUDIT_LOG",
            "requireAttestationsBy": ["built-by-cloud-build", "security-scanner"],
        }
        # In this store, app1 has both attestors, app2 has both attestors
        occ1_sec = AttestationOccurrence(
            resource_uri=f"us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/app1@{digest1}",
            note_name="projects/riccardo-blog-test-v1/notes/security-scanner",
            attestor="security-scanner",
            signature="sig1s==",
            public_key_id="key1s",
            serialized_payload="{}",
        )
        occ2_gcb = AttestationOccurrence(
            resource_uri=f"us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/app2@{digest2}",
            note_name="projects/riccardo-blog-test-v1/notes/built-by-cloud-build",
            attestor="built-by-cloud-build",
            signature="sig2g==",
            public_key_id="key2g",
            serialized_payload="{}",
        )

        controller = BinaryAuthorizationAdmissionController(
            policy_dict=multi_attestor_policy,
            attestation_store={
                digest1: [occ1, occ1_sec],
                digest2: [occ2, occ2_gcb],
            },
        )
        c1 = ContainerSpec(name="app1", image_url="us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/app1", image_digest=digest1)
        c2 = ContainerSpec(name="app2", image_url="us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/app2", image_digest=digest2)

        request = DeploymentRequest(
            service_name="conductor-v3-backend-prod",
            containers=[c1, c2],
            annotations={"run.googleapis.com/binary-authorization": "default"},
        )
        decision = controller.evaluate(request)
        assert decision.allowed is True
        assert decision.status_code == 200
        assert "built-by-cloud-build" in decision.explanation
        assert "security-scanner" in decision.explanation
        assert "All 2 container(s) have valid attestations" in decision.explanation



# ==============================================================================
# PART 3: Adversarial Simulation Testing Matrix
# ==============================================================================

class TestAdversarialSimulations:
    """
    Simulates adversarial attack vectors:
    1. Locally built image pushed directly by rogue developer / compromised key.
    2. Third-party public image (e.g. docker.io/library/nginx:alpine).
    3. Image with stripped provenance / missing Artifact Analysis occurrences.
    4. Image with tampered digest / altered container layers.
    5. Image signed by an unauthorized / foreign attestor.
    6. Attestation replay attack with mismatched digests.
    """

    @pytest.fixture
    def admission_controller(self) -> BinaryAuthorizationAdmissionController:
        policy_path = REPO_ROOT / "infra" / "binary_authorization" / "binauthz-policy.yaml"
        policy = load_yaml_file(policy_path)[0]

        # Register only genuine Cloud Build attestation for a known build digest
        genuine_digest = "sha256:genuine_cb_build_e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
        genuine_occ = AttestationOccurrence(
            resource_uri=f"us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3@{genuine_digest}",
            note_name="projects/riccardo-blog-test-v1/notes/built-by-cloud-build",
            attestor="projects/riccardo-blog-test-v1/attestors/built-by-cloud-build",
            signature="MEQCIDeadBeef1234567890==",
            public_key_id="//cloudkms.googleapis.com/v1/projects/riccardo-blog-test-v1/locations/us-central1/keyRings/binauthz/cryptoKeys/cloud-build/cryptoKeyVersions/1",
            serialized_payload=json.dumps({"slsa": "level_3", "builder": "google-cloud-build"}),
        )

        return BinaryAuthorizationAdmissionController(
            policy_dict=policy,
            attestation_store={genuine_digest: [genuine_occ]},
        )

    def test_adversarial_genuine_cloud_build_image_admitted(self, admission_controller):
        """ADVERSARIAL CONTROL: Container image built by Cloud Build with genuine SLSA provenance is ADMITTED."""
        genuine_digest = "sha256:genuine_cb_build_e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
        request = DeploymentRequest(
            service_name="conductor-v3-backend-prod",
            image_url="us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3",
            image_digest=genuine_digest,
            annotations={"run.googleapis.com/binary-authorization": "default"},
        )
        decision = admission_controller.evaluate(request)
        assert decision.allowed is True
        assert decision.verdict == EvaluationVerdict.ALLOW
        assert decision.status_code == 200
        assert "valid attestation" in decision.explanation

    def test_adversarial_local_build_blocked(self, admission_controller):
        """ADVERSARIAL: Image built locally and pushed to Artifact Registry is BLOCKED."""
        local_digest = "sha256:local_docker_build_no_provenance_98432109843210"
        request = DeploymentRequest(
            service_name="conductor-v3-backend-prod",
            image_url="us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3",
            image_digest=local_digest,
            annotations={"run.googleapis.com/binary-authorization": "default"},
            caller_principal="rogue-developer@external-domain.com",
        )

        decision = admission_controller.evaluate(request)
        assert decision.allowed is False
        assert decision.verdict == EvaluationVerdict.DENY
        assert decision.status_code == 412
        assert "lacks required attestations" in decision.explanation

    def test_adversarial_untrusted_registry_nginx_blocked(self, admission_controller):
        """ADVERSARIAL: Arbitrary public image (docker.io/library/nginx:alpine) is BLOCKED."""
        nginx_digest = "sha256:nginx_alpine_official_public_image_digest_12345"
        request = DeploymentRequest(
            service_name="conductor-v3-backend-prod",
            image_url="docker.io/library/nginx",
            image_digest=nginx_digest,
            annotations={"run.googleapis.com/binary-authorization": "default"},
        )

        decision = admission_controller.evaluate(request)
        assert decision.allowed is False
        assert decision.verdict == EvaluationVerdict.DENY
        assert decision.status_code == 412
        assert "lacks required attestations" in decision.explanation

    def test_adversarial_untrusted_quay_registry_blocked(self, admission_controller):
        """ADVERSARIAL: Image from untrusted registry (quay.io) is BLOCKED."""
        quay_digest = "sha256:quay_io_untrusted_agent_payload_888888888888"
        request = DeploymentRequest(
            service_name="conductor-v3-backend-staging",
            image_url="quay.io/untrusted-org/suspicious-agent",
            image_digest=quay_digest,
            annotations={"run.googleapis.com/binary-authorization": "default"},
        )

        decision = admission_controller.evaluate(request)
        assert decision.allowed is False
        assert decision.status_code == 412

    def test_adversarial_stripped_provenance_blocked(self, admission_controller):
        """ADVERSARIAL: Image copied or re-tagged with stripped provenance occurrences is BLOCKED."""
        stripped_digest = "sha256:re_tagged_image_with_attestation_stripped_away"
        request = DeploymentRequest(
            service_name="conductor-v3-backend-prod",
            image_url="us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3",
            image_digest=stripped_digest,
            annotations={"run.googleapis.com/binary-authorization": "default"},
        )

        decision = admission_controller.evaluate(request)
        assert decision.allowed is False
        assert decision.status_code == 412
        assert "Found: []" in decision.explanation

    def test_adversarial_tampered_digest_blocked(self, admission_controller):
        """ADVERSARIAL: Container with modified layers resulting in altered SHA256 digest is BLOCKED."""
        tampered_digest = "sha256:tampered_digest_different_from_cloud_build_signature"
        request = DeploymentRequest(
            service_name="conductor-v3-backend-prod",
            image_url="us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3",
            image_digest=tampered_digest,
            annotations={"run.googleapis.com/binary-authorization": "default"},
        )

        decision = admission_controller.evaluate(request)
        assert decision.allowed is False
        assert decision.status_code == 412

    def test_adversarial_foreign_attestor_blocked(self, admission_controller):
        """ADVERSARIAL: Image signed by an unauthorized/attacker attestor is BLOCKED."""
        foreign_digest = "sha256:signed_by_attacker_attestor_digest_99999"
        foreign_occ = AttestationOccurrence(
            resource_uri=f"us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3@{foreign_digest}",
            note_name="projects/attacker-project/notes/fake-attestor",
            attestor="projects/attacker-project/attestors/fake-attestor",
            signature="FakeSignature==",
            public_key_id="attacker-key",
            serialized_payload="{}",
        )
        admission_controller.attestation_store[foreign_digest] = [foreign_occ]

        request = DeploymentRequest(
            service_name="conductor-v3-backend-prod",
            image_url="us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3",
            image_digest=foreign_digest,
            annotations={"run.googleapis.com/binary-authorization": "default"},
        )

        decision = admission_controller.evaluate(request)
        assert decision.allowed is False
        assert decision.status_code == 412
        assert "Missing: ['projects/riccardo-blog-test-v1/attestors/built-by-cloud-build']" in decision.explanation

    def test_adversarial_attestation_replay_different_digest_blocked(self, admission_controller):
        """ADVERSARIAL: Replaying an attestation from a legitimate image to an unauthorized image is BLOCKED."""
        replayed_digest = "sha256:unauthorized_image_attempting_replay_0000000000"
        request = DeploymentRequest(
            service_name="conductor-v3-backend-prod",
            image_url="us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3",
            image_digest=replayed_digest,
            annotations={"run.googleapis.com/binary-authorization": "default"},
        )
        decision = admission_controller.evaluate(request)
        assert decision.allowed is False
        assert decision.verdict == EvaluationVerdict.DENY
        assert decision.status_code == 412
        assert "lacks required attestations" in decision.explanation


# ==============================================================================
# PART 4: Breakglass Workflow & Audit Log Verification
# ==============================================================================

class TestBreakglassAndAuditLogging:
    """Verifies emergency breakglass admission, Cloud Audit Log generation, and security alerting."""

    @pytest.fixture
    def admission_controller(self) -> BinaryAuthorizationAdmissionController:
        policy_path = REPO_ROOT / "infra" / "binary_authorization" / "binauthz-policy.yaml"
        policy = load_yaml_file(policy_path)[0]
        return BinaryAuthorizationAdmissionController(policy_dict=policy, attestation_store={})

    def test_valid_breakglass_with_incident_ticket_admitted(self, admission_controller):
        """Verifies emergency deployment with valid breakglass justification is admitted."""
        unverified_digest = "sha256:emergency_hotfix_unverified_digest_11223344"
        justification = "INC-84920: Emergency hotfix for agent reasoning database connection outage"

        request = DeploymentRequest(
            service_name="conductor-v3-backend-prod",
            image_url="us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3",
            image_digest=unverified_digest,
            annotations={
                "run.googleapis.com/binary-authorization": "default",
                "run.googleapis.com/binary-authorization-breakglass": justification,
            },
            caller_principal="oncall-sre@riccardo-blog-test-v1.iam.gserviceaccount.com",
        )

        decision = admission_controller.evaluate(request)
        assert decision.allowed is True
        assert decision.verdict == EvaluationVerdict.ALLOW_BREAKGLASS
        assert decision.breakglass_used is True
        assert decision.status_code == 200
        assert justification in decision.explanation

        # Verify audit log structure
        audit = decision.audit_event
        assert audit is not None
        assert audit["severity"] == "WARNING"
        proto = audit["protoPayload"]
        assert proto["metadata"]["binaryAuthorizationEvaluationVerdict"] == "VERDICT_BREAKGLASS"
        assert proto["metadata"]["breakglassJustification"] == justification
        assert proto["authenticationInfo"]["principalEmail"] == "oncall-sre@riccardo-blog-test-v1.iam.gserviceaccount.com"

    def test_empty_breakglass_justification_rejected(self, admission_controller):
        """Verifies empty or whitespace-only breakglass annotation is rejected."""
        unverified_digest = "sha256:malicious_or_accidental_empty_breakglass"

        for empty_val in ["", "   ", "\t\n", "\u200b", "\u200b\u200c\u200d\ufeff", "  \ufeff \u200c  "]:
            request = DeploymentRequest(
                service_name="conductor-v3-backend-prod",
                image_url="us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3",
                image_digest=unverified_digest,
                annotations={
                    "run.googleapis.com/binary-authorization": "default",
                    "run.googleapis.com/binary-authorization-breakglass": empty_val,
                },
            )

            decision = admission_controller.evaluate(request)
            assert decision.allowed is False, f"Breakglass with '{repr(empty_val)}' should be rejected"
            assert decision.verdict == EvaluationVerdict.DENY
            assert decision.status_code == 412

    def test_adversarial_zero_width_unicode_breakglass_rejected(self, admission_controller):
        """ADVERSARIAL: Invisible zero-width unicode characters in breakglass justification are rejected."""
        unverified_digest = "sha256:zero_width_bypass_attempt_9988776655443322"
        zero_width_payloads = [
            "\u200b\u200c\u200d",  # Zero-width space, non-joiner, joiner
            "\ufeff",              # Byte order mark / zero-width no-break space
            " \u200b \u200c \ufeff ",  # Mixed spaces and zero-width characters
        ]
        for payload in zero_width_payloads:
            request = DeploymentRequest(
                service_name="conductor-v3-backend-prod",
                image_url="us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3",
                image_digest=unverified_digest,
                annotations={
                    "run.googleapis.com/binary-authorization": "default",
                    "run.googleapis.com/binary-authorization-breakglass": payload,
                },
            )
            decision = admission_controller.evaluate(request)
            assert decision.allowed is False, f"Payload {repr(payload)} must be rejected"
            assert decision.status_code == 412
            assert decision.verdict == EvaluationVerdict.DENY

    def test_adversarial_breakglass_cannot_bypass_empty_image_or_malformed_digest(self, admission_controller):
        """ADVERSARIAL: Emergency breakglass cannot bypass empty image URL or malformed image digest."""
        # 1. Breakglass with empty or whitespace-only image must be rejected
        for empty_img in ["", "   ", "\t\n"]:
            request = DeploymentRequest(
                service_name="conductor-v3-backend-prod",
                image_url=empty_img,
                image_digest="",
                annotations={
                    "run.googleapis.com/binary-authorization": "default",
                    "run.googleapis.com/binary-authorization-breakglass": "INC-99999: Outage hotfix attempt with empty image",
                },
            )
            decision = admission_controller.evaluate(request)
            assert decision.allowed is False, f"Breakglass with empty image '{repr(empty_img)}' must NOT be admitted"
            assert decision.status_code == 412
            assert decision.verdict == EvaluationVerdict.DENY
            assert "has no image specified" in decision.explanation

        # 2. Breakglass with malformed image digest must be rejected
        request_malformed = DeploymentRequest(
            service_name="conductor-v3-backend-prod",
            image_url="us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3",
            image_digest="invalid_malformed_digest_syntax!#$",
            annotations={
                "run.googleapis.com/binary-authorization": "default",
                "run.googleapis.com/binary-authorization-breakglass": "INC-99999: Outage hotfix attempt with malformed digest",
            },
        )
        decision_malformed = admission_controller.evaluate(request_malformed)
        assert decision_malformed.allowed is False, "Breakglass with malformed digest must NOT be admitted"
        assert decision_malformed.status_code == 412
        assert decision_malformed.verdict == EvaluationVerdict.DENY
        assert "malformed digest" in decision_malformed.explanation

    def test_audit_log_parsing_and_alert_filter(self, admission_controller):
        """Verifies Cloud Logging filter expression accurately captures denials and breakglass events."""
        # 1. Generate denial event
        request_deny = DeploymentRequest(
            service_name="conductor-v3-backend-prod",
            image_url="docker.io/library/nginx",
            image_digest="sha256:unauthorized_nginx",
            annotations={"run.googleapis.com/binary-authorization": "default"},
            caller_principal="attacker@untrusted.org",
        )
        decision_deny = admission_controller.evaluate(request_deny)
        audit_deny = decision_deny.audit_event

        # 2. Generate breakglass event
        request_bg = DeploymentRequest(
            service_name="conductor-v3-backend-prod",
            image_url="us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3",
            image_digest="sha256:emergency_image",
            annotations={
                "run.googleapis.com/binary-authorization": "default",
                "run.googleapis.com/binary-authorization-breakglass": "INC-12345: Hotfix",
            },
            caller_principal="lead-sre@riccardo-blog-test-v1.iam.gserviceaccount.com",
        )
        decision_bg = admission_controller.evaluate(request_bg)
        audit_bg = decision_bg.audit_event

        # Helper simulating Cloud Logging filter expression
        def matches_security_alert_filter(log_entry: Dict[str, Any]) -> bool:
            """
            Log-based alert filter:
            logName =~ "cloudaudit.googleapis.com/activity"
            protoPayload.serviceName = "run.googleapis.com"
            (protoPayload.metadata.binaryAuthorizationEvaluationVerdict = "VERDICT_DENIED" OR
             protoPayload.metadata.binaryAuthorizationEvaluationVerdict = "VERDICT_BREAKGLASS")
            """
            proto = log_entry.get("protoPayload", {})
            if "cloudaudit.googleapis.com%2Factivity" not in log_entry.get("logName", ""):
                return False
            if proto.get("serviceName") != "run.googleapis.com":
                return False
            verdict = proto.get("metadata", {}).get("binaryAuthorizationEvaluationVerdict")
            return verdict in ["VERDICT_DENIED", "VERDICT_BREAKGLASS"]

        assert matches_security_alert_filter(audit_deny) is True
        assert matches_security_alert_filter(audit_bg) is True

        # Benign entry should not trigger alert
        benign_log = {
            "logName": "projects/riccardo-blog-test-v1/logs/cloudaudit.googleapis.com%2Factivity",
            "protoPayload": {
                "serviceName": "run.googleapis.com",
                "metadata": {"binaryAuthorizationEvaluationVerdict": "VERDICT_ALLOW"},
            },
        }
        assert matches_security_alert_filter(benign_log) is False

    def test_adversarial_injection_in_breakglass_sanitized_and_logged(self, admission_controller):
        """ADVERSARIAL: Injection payloads in breakglass annotations are safely recorded in audit events."""
        unverified_digest = "sha256:injection_test_digest_11112222333344445555"
        malicious_justification = "INC-12345: Hotfix'; DROP TABLE revisions; -- \n\"malicious_key\": \"injected_val\""

        request = DeploymentRequest(
            service_name="conductor-v3-backend-prod",
            image_url="us-central1-docker.pkg.dev/riccardo-blog-test-v1/conductor-repo/conductor-v3",
            image_digest=unverified_digest,
            annotations={
                "run.googleapis.com/binary-authorization": "default",
                "run.googleapis.com/binary-authorization-breakglass": malicious_justification,
            },
            caller_principal="sec-tester@riccardo-blog-test-v1.iam.gserviceaccount.com",
        )

        decision = admission_controller.evaluate(request)
        assert decision.allowed is True
        assert decision.verdict == EvaluationVerdict.ALLOW_BREAKGLASS
        assert decision.breakglass_used is True
        assert decision.audit_event is not None
        serialized = json.dumps(decision.audit_event)
        parsed = json.loads(serialized)
        assert parsed["protoPayload"]["metadata"]["breakglassJustification"] == malicious_justification.strip()


# ==============================================================================
# PART 5: Verification Scorecard and Live Readiness
# ==============================================================================

class TestLiveReadinessAndScorecard:
    """Verifies that verification scripts and scorecards meet delivery requirements."""

    def test_verification_scorecard_file_path(self):
        """Verifies scorecard destination path is documented and testable."""
        scorecard_path = REPO_ROOT / "docs" / "binary_authorization_verification_scorecard.md"
        assert scorecard_path.parent.exists()

    def test_adr_index_updated(self):
        """Verifies that docs/adr/README.md includes ADR-20260903-09."""
        readme_path = REPO_ROOT / "docs" / "adr" / "README.md"
        content = readme_path.read_text(encoding="utf-8")
        assert "ADR-20260903-09" in content
        assert "binary-authorization-cloud-run-provenance" in content

    def test_verification_script_execution_and_scorecard_generation(self):
        """Verifies scripts/verify_binary_authorization_provenance.py executes and returns 100% pass."""
        import sys
        sys.path.insert(0, str(REPO_ROOT))
        from scripts.verify_binary_authorization_provenance import run_verification, generate_scorecard_markdown

        results = run_verification(project_id="riccardo-blog-test-v1", region="us-central1", live=False)
        assert len(results["checks"]) == 8
        assert all(c["status"] == "PASSED" for c in results["checks"])

        markdown = generate_scorecard_markdown(results)
        assert "Binary Authorization for Cloud Run: Verification scorecard" in markdown
        assert "100% PASS (8/8 checks passed)" in markdown
        assert "### V-01: Declarative policy manifest conformance" in markdown
