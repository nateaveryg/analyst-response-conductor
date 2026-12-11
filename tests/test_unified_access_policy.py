"""
Test suite for Unified Access Policy (UAP) via IAP and Agent Gateway Egress Filtering.
"""

import os
from pathlib import Path
import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
UAP_MANIFEST = REPO_ROOT / "infra" / "security" / "unified_access_policy.yaml"


class TestUnifiedAccessPolicy:
    def test_uap_manifest_structure(self):
        assert UAP_MANIFEST.exists(), f"{UAP_MANIFEST} does not exist"
        with open(UAP_MANIFEST, "r") as f:
            docs = list(yaml.safe_load_all(f))

        assert len(docs) >= 2, "Expected at least 2 documents in unified_access_policy.yaml"

        access_level = docs[0]
        assert access_level.get("kind") == "AccessLevel"
        cel_expr = access_level.get("spec", {}).get("custom", {}).get("expr", {}).get("expression", "")

        assert "request.auth.claims.iss" in cel_expr
        assert "x-goog-spiffe-id" in cel_expr
        assert "spiffe://riccardo-blog-test-v1.run.app/ns/" in cel_expr
        assert "aiplatform.googleapis.com" in cel_expr
        assert ".run.app" in cel_expr

        egress_filter = docs[1]
        assert egress_filter.get("kind") == "EgressSecurityFilter"
        spec = egress_filter.get("spec", {})
        assert spec.get("enforcementMode") == "ENFORCE"
        assert spec.get("identityValidation", {}).get("requireSpiffeHeader") is True
        assert spec.get("identityValidation", {}).get("requireIapJwtAssertion") is True

        allowed = spec.get("allowedDestinations", [])
        services = [a.get("service") for a in allowed if "service" in a]
        assert "aiplatform.googleapis.com" in services

        denied = spec.get("deniedDestinations", [])
        assert any(d.get("cidr") == "0.0.0.0/0" for d in denied)
