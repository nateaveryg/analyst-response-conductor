#!/usr/bin/env python3
"""
Unit and Integration Tests for Conductor v3 Frontend Cloud Deploy Pipeline & Automations.
Validates:
1. Declarative Automations schema (infra/frontend/automations.yaml)
   - Auto-promotion from dev to staging via promoteReleaseRule
   - Auto-advancement of canary phases on prod via advanceRolloutRule
   - Strict absence of automated staging-to-prod promotion (manual gate enforcement)
2. Delivery Pipeline & Targets (clouddeploy-frontend.yaml)
   - Built-in verification (verify: true) across standard and canary stages
   - Canary traffic shaping (25% -> 50% -> 100% stable)
   - Mandatory manual approval gate on prod (requireApproval: true)
   - Execution configs specifying VERIFY usage and dedicated service account
3. Skaffold verification block (skaffold-frontend.yaml)
4. Frontend verification prober logic (infra/frontend/verify_frontend.py)
"""

import os
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock
import yaml

REPO_ROOT = Path(__file__).parent.parent
AUTOMATIONS_FILE = REPO_ROOT / "infra" / "frontend" / "automations.yaml"
CLOUDDEPLOY_FILE = REPO_ROOT / "clouddeploy-frontend.yaml"
SKAFFOLD_FILE = REPO_ROOT / "skaffold-frontend.yaml"
VERIFY_SCRIPT = REPO_ROOT / "infra" / "frontend" / "verify_frontend.py"


def load_yaml_documents(filepath: Path) -> list[dict]:
    assert filepath.exists(), f"File {filepath} does not exist"
    with open(filepath, "r", encoding="utf-8") as f:
        return list(yaml.safe_load_all(f))


class TestFrontendPipelineAndAutomations(unittest.TestCase):
    """Verifies declarative Cloud Deploy configuration and automated promotion rules."""

    def test_01_automations_yaml_declarative_schema_and_rules(self):
        """Validates infra/frontend/automations.yaml syntax, rules, and selectors."""
        self.assertTrue(AUTOMATIONS_FILE.exists(), f"Missing {AUTOMATIONS_FILE}")
        automations = load_yaml_documents(AUTOMATIONS_FILE)

        self.assertEqual(len(automations), 2, "Expected exactly 2 Automation resources in automations.yaml")

        auto_map = {}
        for auto in automations:
            self.assertEqual(auto.get("apiVersion"), "deploy.cloud.google.com/v1")
            self.assertEqual(auto.get("kind"), "Automation")
            name = auto["metadata"]["name"]
            auto_map[name] = auto

            # Service account binding check
            sa = auto.get("serviceAccount", "")
            self.assertIn("105792947502-compute@developer.gserviceaccount.com", sa)

        # 1. Dev-to-Staging Auto-Promotion Rule
        dev_auto_name = "conductor-v3-frontend-pipeline/auto-promote-dev-to-staging"
        self.assertIn(dev_auto_name, auto_map)
        dev_auto = auto_map[dev_auto_name]
        dev_targets = [t["id"] for t in dev_auto.get("selector", {}).get("targets", [])]
        self.assertEqual(dev_targets, ["fe-dev"], "Dev automation must select namespaced target 'fe-dev'")

        dev_rules = dev_auto.get("rules", [])
        self.assertEqual(len(dev_rules), 1)
        promote_rule = dev_rules[0].get("promoteReleaseRule")
        self.assertIsNotNone(promote_rule, "Dev automation must declare promoteReleaseRule")
        self.assertEqual(promote_rule.get("destinationTargetId"), "fe-staging")
        self.assertIn(promote_rule.get("wait"), ["0m", "0s", "0"])

        # 2. Prod Canary Auto-Advancement Rule
        canary_auto_name = "conductor-v3-frontend-pipeline/auto-advance-canary"
        self.assertIn(canary_auto_name, auto_map)
        canary_auto = auto_map[canary_auto_name]
        prod_targets = [t["id"] for t in canary_auto.get("selector", {}).get("targets", [])]
        self.assertEqual(prod_targets, ["fe-prod"], "Canary automation must select namespaced target 'fe-prod'")

        canary_rules = canary_auto.get("rules", [])
        self.assertEqual(len(canary_rules), 1)
        advance_rule = canary_rules[0].get("advanceRolloutRule")
        self.assertIsNotNone(advance_rule, "Prod automation must declare advanceRolloutRule")
        self.assertEqual(advance_rule.get("sourcePhases"), ["canary-25", "canary-50"])
        self.assertIn(advance_rule.get("wait"), ["0m", "0s", "0"])

        # 3. Verify Absence of Automated Promotion from Staging to Prod
        staging_auto = next(
            (a for a in automations if "auto-promote-staging-to-prod" in a["metadata"]["name"]),
            None,
        )
        self.assertIsNone(
            staging_auto,
            "Automated promotion from staging to prod must NOT exist; manual approval required.",
        )

    def test_02_clouddeploy_frontend_pipeline_verification_and_canary(self):
        """Validates clouddeploy-frontend.yaml pipeline stages, verify configs, and targets."""
        self.assertTrue(CLOUDDEPLOY_FILE.exists(), f"Missing {CLOUDDEPLOY_FILE}")
        docs = load_yaml_documents(CLOUDDEPLOY_FILE)

        pipeline = next((d for d in docs if d.get("kind") == "DeliveryPipeline"), None)
        self.assertIsNotNone(pipeline, "DeliveryPipeline not found")
        self.assertEqual(pipeline["metadata"]["name"], "conductor-v3-frontend-pipeline")

        stages = pipeline["serialPipeline"]["stages"]
        stage_map = {s["targetId"]: s for s in stages}
        self.assertEqual(list(stage_map.keys()), ["fe-dev", "fe-staging", "fe-prod"])

        # Dev and Staging built-in verification
        self.assertTrue(
            stage_map["fe-dev"].get("strategy", {}).get("standard", {}).get("verify"),
            "Dev stage must enable standard verify: true",
        )
        self.assertTrue(
            stage_map["fe-staging"].get("strategy", {}).get("standard", {}).get("verify"),
            "Staging stage must enable standard verify: true",
        )

        # Prod Canary strategy and verification
        prod_strategy = stage_map["fe-prod"].get("strategy", {}).get("canary", {})
        self.assertIsNotNone(prod_strategy, "Prod stage must declare canary strategy")
        self.assertTrue(
            prod_strategy.get("runtimeConfig", {}).get("cloudRun", {}).get("automaticTrafficControl"),
            "Canary must enable automaticTrafficControl for Cloud Run",
        )
        canary_deploy = prod_strategy.get("canaryDeployment", {})
        self.assertEqual(canary_deploy.get("percentages"), [25, 50])
        self.assertTrue(canary_deploy.get("verify"), "Canary deployment must enable verify: true")

        # Target definitions
        targets = {d["metadata"]["name"]: d for d in docs if d.get("kind") == "Target"}
        self.assertIn("fe-dev", targets)
        self.assertIn("fe-staging", targets)
        self.assertIn("fe-prod", targets)

        # Manual approval gate on prod
        self.assertTrue(
            targets["fe-prod"].get("requireApproval"),
            "Prod target must enforce requireApproval: true",
        )

        # ExecutionConfigs with VERIFY usage
        for target_name, target_doc in targets.items():
            exec_configs = target_doc.get("executionConfigs", [])
            self.assertGreaterEqual(len(exec_configs), 1, f"Target {target_name} missing executionConfigs")
            usages = exec_configs[0].get("usages", [])
            self.assertIn("VERIFY", usages, f"Target {target_name} executionConfigs must include VERIFY")
            self.assertIn("RENDER", usages)
            self.assertIn("DEPLOY", usages)

    def test_03_skaffold_frontend_verify_block(self):
        """Validates skaffold-frontend.yaml contains a top-level verify block."""
        self.assertTrue(SKAFFOLD_FILE.exists(), f"Missing {SKAFFOLD_FILE}")
        docs = load_yaml_documents(SKAFFOLD_FILE)
        sk = docs[0]

        verify_list = sk.get("verify", [])
        self.assertGreaterEqual(len(verify_list), 1, "skaffold-frontend.yaml must declare verify list")

        verify_item = verify_list[0]
        self.assertEqual(verify_item.get("name"), "verify-frontend")
        container = verify_item.get("container", {})
        command_str = " ".join(container.get("command", []))
        self.assertIn("verify_frontend.py", command_str)

    def test_04_verify_frontend_script_cli_and_resolution(self):
        """Validates verify_frontend.py argument parsing and environment resolution."""
        self.assertTrue(VERIFY_SCRIPT.exists(), f"Missing {VERIFY_SCRIPT}")
        self.assertTrue(os.access(VERIFY_SCRIPT, os.X_OK), "verify_frontend.py must be executable")

        import importlib.util
        spec = importlib.util.spec_from_file_location("verify_frontend", str(VERIFY_SCRIPT))
        vf_mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(vf_mod)

        # Test CLI environment resolution
        mock_args = MagicMock()
        mock_args.env = "staging"
        mock_args.phase = "canary-25"
        mock_args.url = None

        env, phase, url = vf_mod.resolve_environment(mock_args)
        self.assertEqual(env, "staging")
        self.assertEqual(phase, "canary-25")
        self.assertIn("staging", url)

        # Test environment variable resolution
        mock_args_none = MagicMock()
        mock_args_none.env = None
        mock_args_none.phase = None
        mock_args_none.url = None

        with patch.dict(os.environ, {"CLOUD_DEPLOY_TARGET": "fe-prod", "CLOUD_DEPLOY_PHASE": "canary-50"}):
            env, phase, url = vf_mod.resolve_environment(mock_args_none)
            self.assertEqual(env, "prod")
            self.assertEqual(phase, "canary-50")
            self.assertIn("prod", url)

    def test_05_fe_be_dockerfile_and_trigger_decoupling(self):
        """Validates that Frontend and Backend Dockerfiles and CI triggers are independently decoupled."""
        dockerfile_v3 = (REPO_ROOT / "Dockerfile.v3").read_text(encoding="utf-8")
        dockerfile_fe = (REPO_ROOT / "Dockerfile.frontend").read_text(encoding="utf-8")

        # Backend Dockerfile.v3 must not compile or bundle Flutter web assets
        self.assertNotIn("flutter-builder", dockerfile_v3)
        self.assertNotIn("flutter build web", dockerfile_v3)
        self.assertNotIn("/app/web", dockerfile_v3)

        # Frontend Dockerfile.frontend must compile Flutter 3.50.2 / Dart 3.14.2 web assets and serve via Nginx Alpine
        self.assertIn("FROM debian:bookworm-slim AS flutter-builder", dockerfile_fe)
        self.assertIn("ARG FLUTTER_VERSION=3.50.2", dockerfile_fe)
        self.assertIn("DART_VERSION=3.14.2", dockerfile_fe)
        self.assertIn("sha256sum -c -", dockerfile_fe)
        self.assertNotIn("ghcr.io/cirruslabs/flutter", dockerfile_fe)
        self.assertIn("flutter build web --wasm --release", dockerfile_fe)
        self.assertIn("COPY --from=flutter-builder /app/build/web/ /usr/share/nginx/html/", dockerfile_fe)
        self.assertIn("FROM nginx:1.30-alpine-slim", dockerfile_fe)
        self.assertIn("apk upgrade --no-cache", dockerfile_fe)
        self.assertNotIn("nginx:1.27-alpine-slim", dockerfile_fe)

        # Frontend CI Trigger must exist and isolate frontend changes
        fe_trigger_path = REPO_ROOT / "infra" / "triggers" / "conductor-v3-frontend-ci-trigger.yaml"
        self.assertTrue(fe_trigger_path.exists(), "Missing conductor-v3-frontend-ci-trigger.yaml")
        fe_trigger = load_yaml_documents(fe_trigger_path)[0]
        self.assertEqual(fe_trigger.get("name"), "conductor-v3-frontend-ci-trigger")
        self.assertEqual(fe_trigger.get("filename"), "cloudbuild-frontend.yaml")
        self.assertIn("frontend/**", fe_trigger.get("includedFiles", []))
        self.assertNotIn("backend/**", fe_trigger.get("includedFiles", []))

    def test_06_disjoint_targets_nginx_coop_coep_and_assets(self):
        """Prevents Cloud Deploy target collisions and enforces Skwasm COOP/COEP headers, PWA icons, and Gemini 4 model."""
        be_targets = {
            d["metadata"]["name"]
            for d in load_yaml_documents(REPO_ROOT / "clouddeploy-v3.yaml")
            if d.get("kind") == "Target"
        }
        fe_targets = {
            d["metadata"]["name"]
            for d in load_yaml_documents(CLOUDDEPLOY_FILE)
            if d.get("kind") == "Target"
        }
        ae_targets = {
            d["metadata"]["name"]
            for d in load_yaml_documents(REPO_ROOT / "clouddeploy-agent-engine.yaml")
            if d.get("kind") == "Target"
        }
        self.assertEqual(be_targets & fe_targets, set(), f"Backend and Frontend targets collide: {be_targets & fe_targets}")
        self.assertEqual(be_targets & ae_targets, set(), f"Backend and Agent Engine targets collide: {be_targets & ae_targets}")
        self.assertEqual(fe_targets & ae_targets, set(), f"Frontend and Agent Engine targets collide: {fe_targets & ae_targets}")

        # Verify Nginx repeats COOP/COEP headers inside location blocks that define add_header
        nginx_conf = (REPO_ROOT / "infra" / "frontend" / "nginx.conf.template").read_text(encoding="utf-8")
        self.assertGreaterEqual(
            nginx_conf.count('Cross-Origin-Opener-Policy "same-origin" always;'),
            6,
            "COOP header must be repeated in static location blocks to avoid Nginx add_header inheritance drop",
        )
        self.assertGreaterEqual(
            nginx_conf.count('Cross-Origin-Embedder-Policy "credentialless" always;'),
            6,
            "COEP header must be repeated in static location blocks to avoid Nginx add_header inheritance drop",
        )

        # Verify favicon and PWA icons exist and are not excluded by .gcloudignore
        for rel in [
            "frontend/web/favicon.ico",
            "frontend/web/favicon.png",
            "frontend/web/manifest.json",
            "frontend/web/icons/Icon-192.png",
            "frontend/web/icons/Icon-512.png",
        ]:
            asset = REPO_ROOT / rel
            self.assertTrue(asset.exists() and asset.stat().st_size > 0, f"Missing or empty frontend web asset: {rel}")
        gcloudignore = (REPO_ROOT / ".gcloudignore").read_text(encoding="utf-8")
        self.assertIn("!frontend/web/*.png", gcloudignore)
        self.assertIn("!frontend/web/icons/*.png", gcloudignore)

        # Verify backend Cloud Run template targets Gemini 4 Hydrogen
        svc_tpl = (REPO_ROOT / "infra" / "cloudrun" / "service-v3.yaml.template").read_text(encoding="utf-8")
        self.assertIn('value: "gemini-4-hydrogen"', svc_tpl)

    def test_07_zero_trust_oidc_backend_rename_wiring(self):
        """Verifies frontend Nginx injects OIDC X-Serverless-Authorization and targets conductor-v3-backend-*."""
        oidc_script = REPO_ROOT / "infra" / "frontend" / "40-refresh-oidc-token.sh"
        self.assertTrue(oidc_script.exists(), "Missing 40-refresh-oidc-token.sh")
        script_text = oidc_script.read_text(encoding="utf-8")
        self.assertIn("X-Serverless-Authorization", script_text)
        self.assertIn("metadata.google.internal", script_text)
        self.assertIn("Metadata-Flavor: Google", script_text)

        nginx_conf = (REPO_ROOT / "infra" / "frontend" / "nginx.conf.template").read_text(encoding="utf-8")
        self.assertIn("include /tmp/backend_auth.inc;", nginx_conf)
        self.assertIn("proxy_set_header X-Conductor-IAP-JWT $http_x_goog_iap_jwt_assertion;", nginx_conf)

        dockerfile_fe = (REPO_ROOT / "Dockerfile.frontend").read_text(encoding="utf-8")
        self.assertIn("40-refresh-oidc-token.sh", dockerfile_fe)
        self.assertIn("https://conductor-v3-backend-prod-4izasuhqpq-uc.a.run.app", dockerfile_fe)

        for env_name in ("dev", "staging", "prod"):
            svc = load_yaml_documents(REPO_ROOT / "infra" / "cloudrun" / f"service-frontend-{env_name}.yaml")[0]
            envs = {
                e["name"]: e.get("value")
                for e in svc["spec"]["template"]["spec"]["containers"][0].get("env", [])
            }
            self.assertEqual(
                envs.get("AGENT_GATEWAY_URL"),
                f"https://conductor-v3-backend-{env_name}-4izasuhqpq-uc.a.run.app",
                f"Frontend {env_name} must point AGENT_GATEWAY_URL to conductor-v3-backend-{env_name}",
            )

    def test_08_verify_frontend_iap_oidc_discovery_and_bearer_auth(self):
        """Verifies verify_frontend.py detects Cloud Run IAP 302 redirects and sends OIDC bearer tokens."""
        import importlib.util

        spec = importlib.util.spec_from_file_location("verify_frontend_iap", str(VERIFY_SCRIPT))
        vf_mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(vf_mod)

        iap_location = (
            "https://accounts.google.com/o/oauth2/v2/auth?"
            "client_id=105792947502-example.apps.googleusercontent.com&response_type=code&scope=openid+email"
        )
        self.assertEqual(
            vf_mod.extract_iap_client_id(iap_location),
            "105792947502-example.apps.googleusercontent.com",
        )
        self.assertIsNone(vf_mod.extract_iap_client_id("https://evil.example.com/auth?client_id=spoof"))

        expected_html = (
            b"<html><head>"
            b"<title>The Conductor v3 - Analyst Response Agent (ARA) - A2UI Executive Portal</title>"
            b"</head></html>"
        )
        seen_auth_headers: list[str | None] = []

        def fake_http_request(url, method="GET", headers=None, timeout=10, follow_redirects=True):
            if not follow_redirects:
                return 302, {"location": iap_location}, b""
            seen_auth_headers.append((headers or {}).get("Authorization"))
            if url.endswith("/health"):
                return 200, {"content-type": "text/plain"}, b"healthy"
            if url.endswith("/main.dart.wasm"):
                return 200, {"content-type": "application/wasm"}, b""
            if url.endswith("/main.dart.js"):
                return 200, {"content-type": "application/javascript"}, b""
            return 200, {"content-type": "text/html"}, expected_html

        with (
            patch.object(vf_mod, "http_request", side_effect=fake_http_request),
            patch.object(
                vf_mod,
                "fetch_iap_id_token",
                return_value=("mock-iap-oidc-jwt", "iamcredentials:generateIdToken"),
            ) as mock_tok,
        ):
            ok = vf_mod.run_verification("dev", "stable", "https://conductor-v3-frontend-dev-4izasuhqpq-uc.a.run.app")

        self.assertTrue(ok)
        mock_tok.assert_called_once_with("105792947502-example.apps.googleusercontent.com", timeout=10)
        self.assertEqual(len(seen_auth_headers), 6)
        self.assertTrue(all(h == "Bearer mock-iap-oidc-jwt" for h in seen_auth_headers))

        # Ensure skaffold-frontend.yaml embeds the exact current verify_frontend.py bytes
        import base64
        import re

        skaffold_text = SKAFFOLD_FILE.read_text(encoding="utf-8")
        m = re.search(
            r"VERIFY_FRONTEND_B64_EOF'\s*\|\s*tr -d '\[:space:\]'\s*\|\s*base64 -d > \./infra/frontend/verify_frontend\.py\n(.*?)\n\s*VERIFY_FRONTEND_B64_EOF",
            skaffold_text,
            re.DOTALL,
        )
        self.assertIsNotNone(m, "skaffold-frontend.yaml must embed VERIFY_FRONTEND_B64_EOF payload")
        decoded = base64.b64decode("".join(m.group(1).split()))
        self.assertEqual(decoded, VERIFY_SCRIPT.read_bytes(), "Embedded skaffold verify_frontend.py drifted")


if __name__ == "__main__":
    unittest.main()

