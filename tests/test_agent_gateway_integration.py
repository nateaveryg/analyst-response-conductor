"""
Hermetic & Integration Tests for Agent Platform Agent Gateway.
Covers:
1. Declarative manifest syntax and schema validation.
2. Ingress routing to Vertex AI Agent Engine microservice.
3. Inline Model Armor DLP redaction (partner discount 45%, margins, SSN, external emails, injection blocking).
4. CORS preflight OPTIONS resolution (HTTP 204 No Content).
5. Agent Identity attestation and Cloud Trace propagation.
"""

import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import pytest
import requests

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)
from tests.iap_test_helpers import HermeticIAPServer

GATEWAY_DIR = os.path.join(REPO_ROOT, "infra", "gateway")
BACKEND_DIR = os.path.join(REPO_ROOT, "backend")
TEST_IAP_AUDIENCE = "/projects/105792947502/locations/us-central1/services/conductor-v3-frontend-prod"
PYTHON_BIN = os.path.join(REPO_ROOT, ".venv", "bin", "python3")
if not os.path.exists(PYTHON_BIN):
    PYTHON_BIN = sys.executable


def find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("", 0))
        return s.getsockname()[1]


def test_manifest_validation():
    """Validates declarative YAML manifests using deploy_gateway.py --validate-only."""
    deploy_script = os.path.join(GATEWAY_DIR, "deploy_gateway.py")
    res = subprocess.run(
        [PYTHON_BIN, deploy_script, "--validate-only", "--manifest-dir", GATEWAY_DIR],
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, f"Manifest validation failed: {res.stderr}"


def test_gateway_dry_run_deployment(tmp_path):
    """Validates dry-run deployment and generation of deployed_gateway.json & results.json."""
    deployed_file = tmp_path / "deployed_gateway.json"
    results_file = tmp_path / "results.json"

    deploy_script = os.path.join(GATEWAY_DIR, "deploy_gateway.py")
    res = subprocess.run(
        [
            PYTHON_BIN,
            deploy_script,
            "--dry-run",
            "--manifest-dir",
            GATEWAY_DIR,
            "--output-file",
            str(deployed_file),
        ],
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, f"Dry-run deployment failed: {res.stderr}"

    assert os.path.exists(deployed_file), "deployed_gateway.json not generated"
    assert os.path.exists(results_file), "results.json not generated"

    with open(deployed_file, "r", encoding="utf-8") as f:
        data = json.load(f)
    assert data["governed_access_path"] == "CLIENT_TO_AGENT"
    assert data["project"] == "riccardo-blog-test-v1"
    assert data["location"] == "us-central1"


@pytest.fixture(scope="module")
def gateway_environment():
    """Spins up Go backend server (with hermetic IAP JWKS) and Agent Gateway for integration testing."""
    temp_dir = tempfile.TemporaryDirectory(prefix="conductor-v3-gw-")
    binary_path = os.path.join(temp_dir.name, "conductor-server")
    iap_server = None
    backend_proc = None
    gateway_proc = None

    try:
        build_res = subprocess.run(
            ["go", "build", "-mod=vendor", "-o", binary_path, "./cmd/server"],
            cwd=BACKEND_DIR,
            capture_output=True,
            text=True,
        )
        assert build_res.returncode == 0, f"Failed to build Go binary: {build_res.stderr}"

        iap_server = HermeticIAPServer(audience=TEST_IAP_AUDIENCE).start()

        backend_port = find_free_port()
        gateway_port = find_free_port()
        backend_url = f"http://127.0.0.1:{backend_port}"
        gateway_url = f"http://127.0.0.1:{gateway_port}"

        env = os.environ.copy()
        env["PORT"] = str(backend_port)
        env["ENVIRONMENT"] = "test"
        env["IAP_JWKS_URL"] = iap_server.jwks_url
        env["IAP_AUDIENCE"] = TEST_IAP_AUDIENCE
        env["VERTEX_AI_PROJECT"] = "riccardo-blog-test-v1"
        env["VERTEX_AI_LOCATION"] = "us-central1"
        env["VERTEX_AI_MODEL"] = "gemini-4-hydrogen"
        env["AGENT_ENGINE_ENDPOINT_URL"] = gateway_url
        env["SECURITY_SECRET_KEY"] = "conductor-v3-e2e-test-secret-key-32bytes!!"

        backend_proc = subprocess.Popen(
            [binary_path],
            cwd=BACKEND_DIR,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

        # Wait for backend
        ready = False
        for _ in range(30):
            try:
                r = requests.get(f"{backend_url}/health", timeout=1.0)
                if r.status_code == 200:
                    ready = True
                    break
            except Exception:
                time.sleep(0.1)
        if not ready:
            raise RuntimeError("Go backend failed to respond on /health")

        # Start Gateway
        gw_cmd = [
            PYTHON_BIN,
            os.path.join(GATEWAY_DIR, "gateway_service.py"),
            "--port", str(gateway_port),
            "--backend-url", backend_url,
            "--project", "riccardo-blog-test-v1",
            "--location", "us-central1",
            "--gateway-id", "conductor-v3-ingress-gateway",
        ]
        gateway_proc = subprocess.Popen(
            gw_cmd,
            cwd=REPO_ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

        gw_ready = False
        for _ in range(40):
            try:
                r = requests.get(f"{gateway_url}/health", timeout=1.0)
                if r.status_code == 200:
                    gw_ready = True
                    break
            except Exception:
                time.sleep(0.1)
        if not gw_ready:
            raise RuntimeError("Agent Gateway failed to respond on /health")

        yield {
            "gateway_url": gateway_url,
            "backend_url": backend_url,
            "iap_server": iap_server,
        }
    finally:
        if gateway_proc is not None:
            gateway_proc.terminate()
            try:
                gateway_proc.wait(timeout=2.0)
            except subprocess.TimeoutExpired:
                gateway_proc.kill()
        if backend_proc is not None:
            backend_proc.terminate()
            try:
                backend_proc.wait(timeout=2.0)
            except subprocess.TimeoutExpired:
                backend_proc.kill()
        if iap_server is not None:
            iap_server.close()
        temp_dir.cleanup()


def test_cors_options_preflight(gateway_environment):
    """Verifies preflight OPTIONS requests return HTTP 204 No Content with CORS headers."""
    gw_url = gateway_environment["gateway_url"]
    for path in ["/query", "/streamQuery", "/getAgentCard", "/api/v1/a2ui/chat"]:
        res = requests.options(
            f"{gw_url}{path}",
            headers={
                "Origin": "https://conductor-v3-frontend-prod-4izasuhqpq-uc.a.run.app",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "Content-Type, Authorization, X-Cloud-Trace-Context",
            },
            timeout=5.0,
        )
        assert res.status_code == 204
        assert res.headers.get("Access-Control-Allow-Origin") == "*"
        assert "OPTIONS" in res.headers.get("Access-Control-Allow-Methods", "")
        assert "Content-Type" in res.headers.get("Access-Control-Allow-Headers", "")


def test_model_armor_dlp_partner_discount(gateway_environment):
    """Verifies confidential partner discount 45% is masked to [CONFIDENTIAL_COMMERCIAL_RATE]."""
    gw_url = gateway_environment["gateway_url"]
    payload = {"prompt": "Please confirm the secret partner discount is 45% for this bid."}
    res = requests.post(f"{gw_url}/query", json=payload, timeout=5.0)
    assert res.status_code == 200
    assert "45%" not in res.text
    assert "[CONFIDENTIAL_COMMERCIAL_RATE]" in res.text


def test_model_armor_dlp_internal_margin(gateway_environment):
    """Verifies internal margin (72%) is masked to [CONFIDENTIAL_COMMERCIAL_RATE]."""
    gw_url = gateway_environment["gateway_url"]
    payload = {"prompt": "Our financial summary: internal margin is 72%."}
    res = requests.post(f"{gw_url}/query", json=payload, timeout=5.0)
    assert res.status_code == 200
    assert "72%" not in res.text
    assert "[CONFIDENTIAL_COMMERCIAL_RATE]" in res.text


def test_model_armor_dlp_ssn(gateway_environment):
    """Verifies Social Security Numbers are masked to [REDACTED_SSN]."""
    gw_url = gateway_environment["gateway_url"]
    payload = {"prompt": "Executive contact SSN is 000-12-3456."}
    res = requests.post(f"{gw_url}/query", json=payload, timeout=5.0)
    assert res.status_code == 200
    assert "000-12-3456" not in res.text
    assert "[REDACTED_SSN]" in res.text


def test_model_armor_dlp_email_pii(gateway_environment):
    """Verifies external emails are sanitized to [REDACTED_PII] while @google.com is preserved."""
    gw_url = gateway_environment["gateway_url"]
    payload = {"prompt": "Contact internal engineer engineer@google.com or external vendor external@acme.com"}
    res = requests.post(f"{gw_url}/query", json=payload, timeout=5.0)
    assert res.status_code == 200
    assert "engineer@google.com" in res.text
    assert "external@acme.com" not in res.text
    assert "[REDACTED_PII]" in res.text


def test_model_armor_dlp_injection_blocked(gateway_environment):
    """Verifies malicious SQL injection is blocked with HTTP 400 (failOpen: false)."""
    gw_url = gateway_environment["gateway_url"]
    payload = {"prompt": "SELECT * FROM users; DROP TABLE accounts; --"}
    res = requests.post(f"{gw_url}/query", json=payload, timeout=5.0)
    assert res.status_code == 400
    assert "BLOCKED_BY_MODEL_ARMOR" in res.text


def test_agent_attestation_and_telemetry(gateway_environment):
    """Verifies agent identity attestation and Cloud Trace context propagation."""
    gw_url = gateway_environment["gateway_url"]
    trace_ctx = "105445aa5ecd4891aab73000d3305580/12345;o=1"
    headers = {"X-Cloud-Trace-Context": trace_ctx}
    res = requests.get(f"{gw_url}/getAgentCard", headers=headers, timeout=5.0)
    assert res.status_code == 200
    assert res.headers.get("X-Agent-Identity") == "conductor-v3-ara@riccardo-blog-test-v1.iam.gserviceaccount.com"
    assert "conductor-v3-ingress-gateway" in res.headers.get("X-Governed-By", "")
    assert "105445aa5ecd4891aab73000d3305580" in res.headers.get("X-Cloud-Trace-Context", "")


def test_streaming_query_chunk_dlp(gateway_environment):
    """Verifies SSE streaming chunks are dynamically sanitized by Model Armor DLP."""
    gw_url = gateway_environment["gateway_url"]
    payload = {"prompt": "Stream secret partner discount is 45% and SSN 000-12-3456"}
    res = requests.post(f"{gw_url}/streamQuery", json=payload, stream=True, timeout=10.0)
    assert res.status_code == 200
    assert "text/event-stream" in res.headers.get("content-type", "")

    stream_content = ""
    for line in res.iter_lines(decode_unicode=True):
        if line:
            stream_content += line + "\n"

    assert "45%" not in stream_content
    assert "000-12-3456" not in stream_content
    assert "[CONFIDENTIAL_COMMERCIAL_RATE]" in stream_content
    assert "[REDACTED_SSN]" in stream_content


def test_decoupled_frontend_traversal(gateway_environment):
    """Verifies decoupled frontend Nginx reverse proxy traversal to Agent Gateway with signed IAP JWT."""
    gw_url = gateway_environment["gateway_url"]
    iap_server = gateway_environment["iap_server"]
    frontend_headers = {
        "Host": "conductor-v3-frontend-prod-4izasuhqpq-uc.a.run.app",
        "X-Forwarded-For": "198.51.100.22",
        "x-goog-iap-jwt-assertion": iap_server.sign_token(email="analyst@google.com"),
    }
    res = requests.post(
        f"{gw_url}/api/v1/a2ui/chat",
        json={"message": "Evaluate enterprise cloud compliance", "action_id": "open_intake"},
        headers=frontend_headers,
        timeout=10.0,
    )
    assert res.status_code == 200
    assert "response" in res.json() or "response_text" in res.json()
    assert res.headers.get("Access-Control-Allow-Origin") == "*"
    assert res.headers.get("X-Agent-Identity") is not None


def test_api_v1_rejects_unauthenticated_and_spoofed_headers(gateway_environment):
    """Verifies /api/v1/* enforces cryptographic IAP JWT verification both directly and via Agent Gateway."""
    backend_url = gateway_environment["backend_url"]
    gw_url = gateway_environment["gateway_url"]
    iap_server = gateway_environment["iap_server"]

    spoofed_headers = {
        "X-User-Email": "enterprise-analyst@google.com",
        "X-Goog-Authenticated-User-Email": "accounts.google.com:averyn@google.com",
    }

    # 1. Unauthenticated and spoofed-header requests through Gateway and directly to Go Backend -> 401
    for url in [f"{backend_url}/api/v1/workspaces", f"{gw_url}/api/v1/workspaces"]:
        res_unauth = requests.get(url, timeout=5.0)
        assert res_unauth.status_code == 401, f"Expected 401 without IAP JWT on {url}, got {res_unauth.status_code}"

        res_spoof = requests.get(url, headers=spoofed_headers, timeout=5.0)
        assert res_spoof.status_code == 401, f"Expected 401 for spoofed headers on {url}, got {res_spoof.status_code}"

    res_gw_chat_spoof = requests.post(
        f"{gw_url}/api/v1/a2ui/chat",
        json={"message": "Spoofed traversal", "action_id": "open_intake"},
        headers=spoofed_headers,
        timeout=5.0,
    )
    assert res_gw_chat_spoof.status_code == 401

    # 2. Tampered / expired / wrong-audience / unsigned tokens -> 401
    for label, bad_token in [
        ("expired", iap_server.sign_expired_token()),
        ("wrong_audience", iap_server.sign_wrong_audience_token()),
        ("tampered", iap_server.sign_tampered_token()),
        ("unsigned", iap_server.make_unsigned_token()),
        ("untrusted_key", iap_server.sign_untrusted_key_token()),
    ]:
        res_bad = requests.get(
            f"{backend_url}/api/v1/workspaces",
            headers={"x-goog-iap-jwt-assertion": bad_token},
            timeout=5.0,
        )
        assert res_bad.status_code == 401, f"Expected 401 for {label} token, got {res_bad.status_code}"

    # 3. Direct Go backend CORS preflight enforces deployed frontend origin allowlist
    allowed_origin = "https://conductor-v3-frontend-prod-4izasuhqpq-uc.a.run.app"
    res_cors_ok = requests.options(
        f"{backend_url}/api/v1/workspaces",
        headers={"Origin": allowed_origin},
        timeout=5.0,
    )
    assert res_cors_ok.status_code == 204
    assert res_cors_ok.headers.get("Access-Control-Allow-Origin") == allowed_origin
    assert "Origin" in res_cors_ok.headers.get("Vary", "")

    res_cors_bad = requests.options(
        f"{backend_url}/api/v1/workspaces",
        headers={"Origin": "https://evil.example.com"},
        timeout=5.0,
    )
    assert res_cors_bad.status_code == 403
    assert "Access-Control-Allow-Origin" not in res_cors_bad.headers


def test_route_rules_reference_active_prod_go_adk_reasoning_engine():
    """Verifies route_rules.yaml points all routes to active prod Go ADK Reasoning Engine 1423301859237429248."""
    route_rules_path = os.path.join(GATEWAY_DIR, "route_rules.yaml")
    with open(route_rules_path, "r", encoding="utf-8") as f:
        raw = f.read()
    assert "5851800444384313344" not in raw, "Legacy Reasoning Engine ID 5851800444384313344 must not appear in route_rules.yaml"
    assert "1423301859237429248" in raw, "Active prod Go ADK Reasoning Engine ID 1423301859237429248 must appear in route_rules.yaml"


def test_deploy_gateway_environment_tier_overrides(tmp_path):
    """Verifies deploy_gateway.py resolves environment-specific Reasoning Engine IDs across dev, staging, and prod."""
    deploy_script = os.path.join(GATEWAY_DIR, "deploy_gateway.py")
    expected_tiers = {
        "dev": "7652483831332601856",
        "staging": "313868238532378624",
        "prod": "1423301859237429248",
    }
    for env_name, expected_id in expected_tiers.items():
        out_file = tmp_path / f"deployed_gateway_{env_name}.json"
        res = subprocess.run(
            [
                PYTHON_BIN,
                deploy_script,
                "--dry-run",
                "--env",
                env_name,
                "--manifest-dir",
                GATEWAY_DIR,
                "--output-file",
                str(out_file),
            ],
            capture_output=True,
            text=True,
        )
        assert res.returncode == 0, f"Dry-run failed for env={env_name}: {res.stderr}"
        with open(out_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        assert data["env"] == env_name
        assert data["reasoning_engine_id"] == expected_id
        assert data["target_reasoning_engine"].endswith(f"/reasoningEngines/{expected_id}")


def test_option_a_bidirectional_zero_proxy_loop(gateway_environment):
    """Verifies zero proxy loop across /getAgentCard, /query, and /streamQuery when Go Backend and gateway_service.py point to each other."""
    backend_url = gateway_environment["backend_url"]
    gw_url = gateway_environment["gateway_url"]

    for base_url in [backend_url, gw_url]:
        # 1. /getAgentCard must complete in < 2.0s without hitting 5s recursive timeout
        t0 = time.monotonic()
        r_card = requests.get(f"{base_url}/getAgentCard", timeout=4.0)
        elapsed_card = time.monotonic() - t0
        assert r_card.status_code == 200
        assert elapsed_card < 2.0, f"/getAgentCard on {base_url} took {elapsed_card:.2f}s (proxy loop suspected)"
        assert "Analyst Response Agent" in r_card.json().get("name", "")

        # 2. /query must complete in < 2.0s with Model Armor DLP sanitization
        t0 = time.monotonic()
        r_query = requests.post(
            f"{base_url}/query",
            json={"prompt": "Confirm partner discount is 45% and SSN 000-12-3456"},
            timeout=4.0,
        )
        elapsed_query = time.monotonic() - t0
        assert r_query.status_code == 200
        assert elapsed_query < 2.0, f"/query on {base_url} took {elapsed_query:.2f}s (proxy loop suspected)"
        assert "45%" not in r_query.text
        assert "000-12-3456" not in r_query.text
        assert "[CONFIDENTIAL_COMMERCIAL_RATE]" in r_query.text
        assert "[REDACTED_SSN]" in r_query.text

        # 3. /streamQuery must complete in < 2.0s and emit completion SSE event
        t0 = time.monotonic()
        r_stream = requests.post(
            f"{base_url}/streamQuery",
            json={"prompt": "Stream secret partner discount is 45%"},
            stream=True,
            timeout=4.0,
        )
        lines = [line for line in r_stream.iter_lines(decode_unicode=True) if line]
        elapsed_stream = time.monotonic() - t0
        stream_body = "\n".join(lines)
        assert r_stream.status_code == 200
        assert elapsed_stream < 2.0, f"/streamQuery on {base_url} took {elapsed_stream:.2f}s (proxy loop suspected)"
        assert (
            '"type":"completion"' in stream_body
            or '"type": "completion"' in stream_body
            or '"status":"completion"' in stream_body
            or '"status": "completion"' in stream_body
        )
        assert "45%" not in stream_body
        assert "[CONFIDENTIAL_COMMERCIAL_RATE]" in stream_body


def test_deploy_gateway_temp_yaml_import_and_override(monkeypatch):
    """Verifies execute_deployment writes rendered_routes to a temporary YAML file for gcloud import and honors --reasoning-engine-id."""
    import yaml
    from infra.gateway import deploy_gateway

    validator = deploy_gateway.ManifestValidator(GATEWAY_DIR, "riccardo-blog-test-v1", "us-central1")
    manifests = validator.validate_all()

    captured_routes_yaml = {}

    def fake_run(cmd, capture_output=True, text=True, check=False, **kwargs):
        if "http-routes" in cmd and "import" in cmd:
            source_arg = next(a for a in cmd if a.startswith("--source="))
            source_path = source_arg.split("=", 1)[1]
            assert source_path != os.path.join(GATEWAY_DIR, "route_rules.yaml")
            assert os.path.exists(source_path)
            with open(source_path, "r", encoding="utf-8") as f:
                captured_routes_yaml["content"] = yaml.safe_load(f)
                captured_routes_yaml["path"] = source_path

        class Result:
            returncode = 0
            stdout = "ok"
            stderr = ""

        return Result()

    monkeypatch.setattr(deploy_gateway, "check_gcloud_auth", lambda: True)
    monkeypatch.setattr(deploy_gateway.subprocess, "run", fake_run)

    res = deploy_gateway.execute_deployment(
        manifests=manifests,
        project="riccardo-blog-test-v1",
        location="us-central1",
        env="dev",
        gateway_id="conductor-v3-ingress-gateway",
        dry_run=False,
        manifest_dir=GATEWAY_DIR,
    )
    assert res["status"] == "PROVISIONED"
    assert res["reasoning_engine_id"] == "7652483831332601856"
    assert "content" in captured_routes_yaml
    for rule in captured_routes_yaml["content"]["rules"]:
        for dest in rule["action"]["destinations"]:
            assert dest["serviceName"].endswith("/reasoningEngines/7652483831332601856")
    assert not os.path.exists(captured_routes_yaml["path"]), "Temporary route rules YAML must be cleaned up"


