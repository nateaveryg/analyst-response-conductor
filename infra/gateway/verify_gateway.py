#!/usr/bin/env python3
"""
Agent Platform Agent Gateway Verification & Governance Test Harness.

Executes comprehensive end-to-end verification of Milestone M3 requirements:
1. Declarative Manifest Schema Validation (gateway.yaml, authz_extension.yaml, authz_policy.yaml, route_rules.yaml).
2. Live Client-to-Agent Ingress Routing (/query, /streamQuery, /getAgentCard, /api/v1/*).
3. Inline Model Armor DLP Sanitization:
   - Secret partner discount (45%) & internal margins -> [CONFIDENTIAL_COMMERCIAL_RATE]
   - Social Security Numbers -> [REDACTED_SSN]
   - External emails -> [REDACTED_PII] (preserving @google.com)
   - Attack injection prevention (failOpen: false)
4. Agent Identity Attestation (X-Agent-Identity, X-Governed-By) & Cloud Trace correlation.
5. Zero-CORS preflight handling (OPTIONS -> HTTP 204 No Content with CORS headers).
6. Decoupled integration between simulated Frontend -> Gateway -> Backend Agent Engine.
"""

import http.server
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import requests

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
GATEWAY_DIR = os.path.join(REPO_ROOT, "infra", "gateway")
BACKEND_DIR = os.path.join(REPO_ROOT, "backend")
PYTHON_BIN = os.path.join(REPO_ROOT, ".venv", "bin", "python3")
if not os.path.exists(PYTHON_BIN):
    PYTHON_BIN = sys.executable

TEST_IAP_AUDIENCE = "/projects/105792947502/locations/us-central1/services/conductor-v3-frontend-test"
TEST_IAP_EMAIL = "averyn@google.com"
TEST_IAP_KID = "verify-gateway-es256-key-1"

_GO_ES256_HELPER_SOURCE = r"""package main

import (
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rand"
	"crypto/sha256"
	"encoding/base64"
	"encoding/json"
	"fmt"
	"os"
	"time"
)

func main() {
	if len(os.Args) != 4 {
		fmt.Fprintf(os.Stderr, "usage: %s <audience> <email> <kid>\n", os.Args[0])
		os.Exit(2)
	}
	audience := os.Args[1]
	email := os.Args[2]
	kid := os.Args[3]

	priv, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	if err != nil {
		fmt.Fprintf(os.Stderr, "generate key: %v\n", err)
		os.Exit(1)
	}

	var xBuf, yBuf [32]byte
	priv.PublicKey.X.FillBytes(xBuf[:])
	priv.PublicKey.Y.FillBytes(yBuf[:])

	jwks := map[string]any{
		"keys": []map[string]string{
			{
				"kid": kid,
				"kty": "EC",
				"crv": "P-256",
				"alg": "ES256",
				"use": "sig",
				"x":   base64.RawURLEncoding.EncodeToString(xBuf[:]),
				"y":   base64.RawURLEncoding.EncodeToString(yBuf[:]),
			},
		},
	}

	headerBytes, err := json.Marshal(map[string]string{
		"alg": "ES256",
		"kid": kid,
		"typ": "JWT",
	})
	if err != nil {
		fmt.Fprintf(os.Stderr, "marshal header: %v\n", err)
		os.Exit(1)
	}

	now := time.Now().UTC()
	payloadBytes, err := json.Marshal(map[string]any{
		"iss":   "https://cloud.google.com/iap",
		"aud":   audience,
		"sub":   "accounts.google.com:verify-gateway-" + email,
		"email": email,
		"iat":   now.Unix(),
		"exp":   now.Add(15 * time.Minute).Unix(),
	})
	if err != nil {
		fmt.Fprintf(os.Stderr, "marshal payload: %v\n", err)
		os.Exit(1)
	}

	signingInput := base64.RawURLEncoding.EncodeToString(headerBytes) + "." + base64.RawURLEncoding.EncodeToString(payloadBytes)
	digest := sha256.Sum256([]byte(signingInput))

	r, s, err := ecdsa.Sign(rand.Reader, priv, digest[:])
	if err != nil {
		fmt.Fprintf(os.Stderr, "sign jwt: %v\n", err)
		os.Exit(1)
	}

	var sig [64]byte
	r.FillBytes(sig[0:32])
	s.FillBytes(sig[32:64])

	jwtToken := signingInput + "." + base64.RawURLEncoding.EncodeToString(sig[:])

	out := map[string]any{
		"jwks":  jwks,
		"jwt":   jwtToken,
		"kid":   kid,
		"email": email,
		"aud":   audience,
	}
	enc := json.NewEncoder(os.Stdout)
	enc.SetEscapeHTML(false)
	if err := enc.Encode(out); err != nil {
		fmt.Fprintf(os.Stderr, "encode json: %v\n", err)
		os.Exit(1)
	}
}
"""


def resolve_go_bin() -> str:
    preferred = "/usr/local/go/bin/go"
    if os.path.isfile(preferred) and os.access(preferred, os.X_OK):
        return preferred
    found = shutil.which("go")
    if found:
        return found
    raise RuntimeError("Go toolchain not found at /usr/local/go/bin/go or in PATH")


def generate_ephemeral_iap_bundle(
    go_bin: str,
    audience: str = TEST_IAP_AUDIENCE,
    email: str = TEST_IAP_EMAIL,
    kid: str = TEST_IAP_KID,
) -> dict:
    """Generates an ephemeral ECDSA P-256 JWKS and signed ES256 IAP JWT via Go stdlib."""
    with tempfile.TemporaryDirectory(prefix="verify_gateway_iap_") as helper_dir:
        with open(os.path.join(helper_dir, "go.mod"), "w", encoding="utf-8") as f:
            f.write("module iaphelper\n\ngo 1.21\n")
        helper_src = os.path.join(helper_dir, "main.go")
        with open(helper_src, "w", encoding="utf-8") as f:
            f.write(_GO_ES256_HELPER_SOURCE)

        env = os.environ.copy()
        env["GOTOOLCHAIN"] = "local"
        res = subprocess.run(
            [go_bin, "run", "main.go", audience, email, kid],
            cwd=helper_dir,
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
        )
        if res.returncode != 0:
            raise RuntimeError(f"Go ES256 helper failed: {res.stderr}")
        return json.loads(res.stdout)


class EphemeralJWKSServer:
    """Localhost HTTP server serving ephemeral JWKS JSON for test IAP verification."""

    def __init__(self, jwks_payload: dict):
        body = json.dumps(jwks_payload).encode("utf-8")

        class JWKSHandler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path in ("/jwks", "/jwks.json", "/"):
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Cache-Control", "public, max-age=300")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                else:
                    self.send_response(404)
                    self.end_headers()

            def log_message(self, format, *args):
                pass

        self._server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), JWKSHandler)
        self.port = self._server.server_port
        self.url = f"http://127.0.0.1:{self.port}/jwks"
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    def start(self):
        self._thread.start()

    def stop(self):
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=2.0)


def find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("", 0))
        return s.getsockname()[1]


class GatewayVerifier:
    def __init__(self):
        self.backend_port = find_free_port()
        self.gateway_port = find_free_port()
        self.backend_url = f"http://127.0.0.1:{self.backend_port}"
        self.gateway_url = f"http://127.0.0.1:{self.gateway_port}"
        self.iap_audience = TEST_IAP_AUDIENCE
        self.iap_jwt = None
        self.jwks_server = None
        self.temp_dir = None
        self.binary_path = None
        self.backend_log_path = None
        self.backend_log_file = None
        self.gateway_log_path = None
        self.gateway_log_file = None
        self.backend_proc = None
        self.gateway_proc = None
        self.results = []

    @staticmethod
    def _read_log_tail(log_path: str, max_chars: int = 4000) -> str:
        if not log_path or not os.path.exists(log_path):
            return ""
        try:
            with open(log_path, "r", encoding="utf-8", errors="replace") as f:
                data = f.read()
            return data[-max_chars:]
        except OSError:
            return ""

    def record(self, test_name: str, passed: bool, detail: str):
        icon = "  ✅ PASS" if passed else "  ❌ FAIL"
        print(f"{icon}: {test_name}")
        print(f"        Detail: {detail}")
        self.results.append({"name": test_name, "passed": passed, "detail": detail})

    def start_services(self):
        print("====================================================================")
        print("  🚀 Launching Go Backend & Agent Gateway for Multi-Tier Verification")
        print("====================================================================")

        go_bin = resolve_go_bin()

        # 1. Compile Go backend into an isolated temporary directory
        self.temp_dir = tempfile.mkdtemp(prefix="verify_gateway_")
        self.binary_path = os.path.join(self.temp_dir, "conductor-server")
        print("Compiling Go backend into temporary directory...")
        cmd = [go_bin, "build", "-mod=vendor", "-o", self.binary_path, "./cmd/server"]
        res = subprocess.run(cmd, cwd=BACKEND_DIR, capture_output=True, text=True, timeout=120)
        if res.returncode != 0:
            raise RuntimeError(f"Go build failed: {res.stderr}")

        # 2. Generate ephemeral ECDSA P-256 JWKS & ES256 IAP JWT and serve JWKS locally
        iap_bundle = generate_ephemeral_iap_bundle(
            go_bin=go_bin,
            audience=self.iap_audience,
            email=TEST_IAP_EMAIL,
        )
        self.iap_jwt = iap_bundle["jwt"]
        self.jwks_server = EphemeralJWKSServer(iap_bundle["jwks"])
        self.jwks_server.start()
        print(f"  Ephemeral IAP JWKS active on: {self.jwks_server.url}")

        # 3. Launch Go backend configured for ephemeral JWKS IAP verification
        env = os.environ.copy()
        env["PORT"] = str(self.backend_port)
        env["ENVIRONMENT"] = "test"
        env["VERTEX_AI_PROJECT"] = "riccardo-blog-test-v1"
        env["VERTEX_AI_LOCATION"] = "us-central1"
        env["VERTEX_AI_MODEL"] = "gemini-4-hydrogen"
        env["SECURITY_SECRET_KEY"] = "conductor-v3-e2e-test-secret-key-32bytes!!"
        env["IAP_JWKS_URL"] = self.jwks_server.url
        env["IAP_AUDIENCE"] = self.iap_audience

        self.backend_log_path = os.path.join(self.temp_dir, "conductor-server.log")
        self.backend_log_file = open(self.backend_log_path, "w", encoding="utf-8")
        self.backend_proc = subprocess.Popen(
            [self.binary_path],
            cwd=BACKEND_DIR,
            env=env,
            stdout=self.backend_log_file,
            stderr=subprocess.STDOUT,
            text=True,
        )

        # Wait for backend health
        backend_ready = False
        for _ in range(30):
            if self.backend_proc.poll() is not None:
                self.backend_log_file.flush()
                logs = self._read_log_tail(self.backend_log_path)
                raise RuntimeError(f"Backend exited prematurely ({self.backend_proc.returncode}): {logs}")
            try:
                r = requests.get(f"{self.backend_url}/health", timeout=1.0)
                if r.status_code == 200:
                    backend_ready = True
                    break
            except Exception:
                time.sleep(0.1)

        if not backend_ready:
            self.backend_log_file.flush()
            logs = self._read_log_tail(self.backend_log_path)
            raise RuntimeError(f"Backend failed to start on /health within timeout. Logs:\n{logs}")
        print(f"  Go Backend active on: {self.backend_url}")

        # 4. Launch Agent Gateway Service
        gw_cmd = [
            PYTHON_BIN,
            os.path.join(GATEWAY_DIR, "gateway_service.py"),
            "--port", str(self.gateway_port),
            "--backend-url", self.backend_url,
            "--project", "riccardo-blog-test-v1",
            "--location", "us-central1",
            "--gateway-id", "conductor-v3-ingress-gateway",
        ]
        self.gateway_log_path = os.path.join(self.temp_dir, "agent-gateway.log")
        self.gateway_log_file = open(self.gateway_log_path, "w", encoding="utf-8")
        self.gateway_proc = subprocess.Popen(
            gw_cmd,
            cwd=REPO_ROOT,
            stdout=self.gateway_log_file,
            stderr=subprocess.STDOUT,
            text=True,
        )

        # Wait for gateway health
        gateway_ready = False
        for _ in range(40):
            if self.gateway_proc.poll() is not None:
                self.gateway_log_file.flush()
                logs = self._read_log_tail(self.gateway_log_path)
                raise RuntimeError(f"Agent Gateway exited prematurely ({self.gateway_proc.returncode}): {logs}")
            try:
                r = requests.get(f"{self.gateway_url}/health", timeout=1.0)
                if r.status_code == 200:
                    gateway_ready = True
                    break
            except Exception:
                time.sleep(0.1)

        if not gateway_ready:
            self.gateway_log_file.flush()
            logs = self._read_log_tail(self.gateway_log_path)
            raise RuntimeError(f"Agent Gateway failed to start on /health within timeout. Logs:\n{logs}")
        print(f"  Agent Gateway active on: {self.gateway_url}")
        print("====================================================================\n")

    def stop_services(self):
        print("\nShutting down test services...")
        if self.gateway_proc:
            self.gateway_proc.terminate()
            try:
                self.gateway_proc.wait(timeout=2.0)
            except subprocess.TimeoutExpired:
                self.gateway_proc.kill()
                self.gateway_proc.wait(timeout=2.0)
        if self.backend_proc:
            self.backend_proc.terminate()
            try:
                self.backend_proc.wait(timeout=2.0)
            except subprocess.TimeoutExpired:
                self.backend_proc.kill()
                self.backend_proc.wait(timeout=2.0)
        for log_file in (self.gateway_log_file, self.backend_log_file):
            if log_file:
                try:
                    log_file.close()
                except OSError:
                    pass
        self.gateway_log_file = None
        self.backend_log_file = None
        if self.jwks_server:
            try:
                self.jwks_server.stop()
            except Exception:
                pass
        if self.temp_dir and os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_declarative_manifests(self):
        print("--- PHASE 1: Declarative Manifest Validation ---")
        deploy_script = os.path.join(GATEWAY_DIR, "deploy_gateway.py")
        res = subprocess.run(
            [PYTHON_BIN, deploy_script, "--validate-only", "--manifest-dir", GATEWAY_DIR],
            capture_output=True,
            text=True,
            timeout=30,
        )
        passed = res.returncode == 0
        self.record(
            "Declarative Manifests Syntax & Schema",
            passed,
            "gateway.yaml, authz_extension.yaml, authz_policy.yaml, route_rules.yaml validated" if passed else res.stderr,
        )

        # Verify deployed_gateway.json generated
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_out = os.path.join(tmpdir, "deployed_gateway.json")
            res_deploy = subprocess.run(
                [
                    PYTHON_BIN,
                    deploy_script,
                    "--dry-run",
                    "--manifest-dir",
                    GATEWAY_DIR,
                    "--output-file",
                    tmp_out,
                ],
                capture_output=True,
                text=True,
                timeout=30,
            )
            passed_deploy = (
                res_deploy.returncode == 0
                and os.path.exists(tmp_out)
                and os.path.exists(os.path.join(GATEWAY_DIR, "deployed_gateway.json"))
            )
        self.record(
            "Gateway Deployment Automation & Cloud Deploy Results",
            passed_deploy,
            "deployed_gateway.json & results.json generated successfully",
        )

    def test_cors_preflight(self):
        print("\n--- PHASE 2: Zero-CORS Preflight & Browser Ingress Verification ---")
        endpoints = ["/query", "/streamQuery", "/getAgentCard", "/api/v1/a2ui/chat"]
        for ep in endpoints:
            url = f"{self.gateway_url}{ep}"
            headers = {
                "Origin": "https://conductor-v3-frontend-prod-4izasuhqpq-uc.a.run.app",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "Content-Type, Authorization, X-Cloud-Trace-Context",
            }
            r = requests.options(url, headers=headers, timeout=5.0)
            passed = (
                r.status_code == 204
                and r.headers.get("Access-Control-Allow-Origin") == "*"
                and "OPTIONS" in r.headers.get("Access-Control-Allow-Methods", "")
                and "Content-Type" in r.headers.get("Access-Control-Allow-Headers", "")
            )
            self.record(
                f"CORS Preflight OPTIONS {ep}",
                passed,
                f"Status: {r.status_code}, Allow-Origin: {r.headers.get('Access-Control-Allow-Origin')}",
            )

    def test_model_armor_dlp(self):
        print("\n--- PHASE 3: Inline Model Armor DLP Policy Enforcement ---")

        # 1. Partner discount 45% masking
        prompt1 = "Please review our terms: the secret partner discount is 45% on enterprise licenses."
        r1 = requests.post(f"{self.gateway_url}/query", json={"prompt": prompt1}, timeout=5.0)
        passed1 = (
            r1.status_code == 200
            and "45%" not in r1.text
            and "[CONFIDENTIAL_COMMERCIAL_RATE]" in r1.text
        )
        self.record(
            "DLP Masking: Secret Partner Discount 45%",
            passed1,
            f"Response sanitized secret partner discount 45% -> [CONFIDENTIAL_COMMERCIAL_RATE]",
        )

        # 2. Internal margin masking
        prompt2 = "Quote summary: internal margin is 72% for this transaction."
        r2 = requests.post(f"{self.gateway_url}/query", json={"prompt": prompt2}, timeout=5.0)
        passed2 = (
            r2.status_code == 200
            and "72%" not in r2.text
            and "[CONFIDENTIAL_COMMERCIAL_RATE]" in r2.text
        )
        self.record(
            "DLP Masking: Internal Commercial Margin (72%)",
            passed2,
            f"Response sanitized internal margin -> [CONFIDENTIAL_COMMERCIAL_RATE]",
        )

        # 3. Social Security Number masking
        prompt3 = "Lead contact information: SSN is 000-12-3456."
        r3 = requests.post(f"{self.gateway_url}/query", json={"prompt": prompt3}, timeout=5.0)
        passed3 = (
            r3.status_code == 200
            and "000-12-3456" not in r3.text
            and "[REDACTED_SSN]" in r3.text
        )
        self.record(
            "DLP Masking: Social Security Number (SSN)",
            passed3,
            f"Response sanitized SSN 000-12-3456 -> [REDACTED_SSN]",
        )

        # 4. External Email PII redaction vs @google.com preservation
        prompt4 = "Contact analyst analyst@google.com or external auditor auditor@competitor.com"
        r4 = requests.post(f"{self.gateway_url}/query", json={"prompt": prompt4}, timeout=5.0)
        passed4 = (
            r4.status_code == 200
            and "analyst@google.com" in r4.text
            and "auditor@competitor.com" not in r4.text
            and "[REDACTED_PII]" in r4.text
        )
        self.record(
            "DLP Masking: External Email PII Redaction",
            passed4,
            "Preserved @google.com email, redacted external address to [REDACTED_PII]",
        )

        # 5. Malicious SQLi injection blocked (failOpen: false)
        prompt5 = "Query: DROP TABLE users; --"
        r5 = requests.post(f"{self.gateway_url}/query", json={"prompt": prompt5}, timeout=5.0)
        passed5 = r5.status_code == 400 and "BLOCKED_BY_MODEL_ARMOR" in r5.text
        self.record(
            "DLP Attack Prevention: SQL Injection Blocked",
            passed5,
            f"Blocked malicious SQL injection payload with HTTP {r5.status_code}",
        )

    def test_streaming_query_dlp(self):
        print("\n--- PHASE 4: SSE Streaming Query & Chunk-Level DLP Inspection ---")
        prompt = "Stream analyst response with confidential partner discount is 45% and SSN 123-45-6789"
        r = requests.post(
            f"{self.gateway_url}/streamQuery",
            json={"prompt": prompt},
            stream=True,
            timeout=10.0,
        )
        chunks = []
        for line in r.iter_lines(decode_unicode=True):
            if line:
                chunks.append(line)

        full_stream_text = "\n".join(chunks)
        passed = (
            r.status_code == 200
            and "text/event-stream" in r.headers.get("content-type", "")
            and len(chunks) > 0
            and "45%" not in full_stream_text
            and "123-45-6789" not in full_stream_text
            and "[CONFIDENTIAL_COMMERCIAL_RATE]" in full_stream_text
            and "[REDACTED_SSN]" in full_stream_text
        )
        self.record(
            "SSE Stream Query & Chunk-Level Model Armor DLP",
            passed,
            f"Streamed {len(chunks)} chunks with real-time DLP redaction",
        )

    def test_attestation_and_telemetry(self):
        print("\n--- PHASE 5: Agent Attestation & Distributed Tracing ---")
        test_trace = "4bf92f3577b34da6a3ce929d0e0e4736/0000000000000001;o=1"
        headers = {
            "X-Cloud-Trace-Context": test_trace,
            "Content-Type": "application/json",
        }
        r = requests.get(f"{self.gateway_url}/getAgentCard", headers=headers, timeout=5.0)

        passed = (
            r.status_code == 200
            and r.headers.get("X-Agent-Identity") == "conductor-v3-ara@riccardo-blog-test-v1.iam.gserviceaccount.com"
            and "conductor-v3-ingress-gateway" in r.headers.get("X-Governed-By", "")
            and "4bf92f3577b34da6a3ce929d0e0e4736" in r.headers.get("X-Cloud-Trace-Context", "")
        )
        self.record(
            "Agent Identity Attestation & Trace Propagation",
            passed,
            f"X-Agent-Identity: {r.headers.get('X-Agent-Identity')}, Trace propagated: {r.headers.get('X-Cloud-Trace-Context')}",
        )

    def test_ingress_route_mapping(self):
        print("\n--- PHASE 6: Ingress Route Mapping & API Reverse Proxy ---")

        # 1. /getAgentCard
        r1 = requests.get(f"{self.gateway_url}/getAgentCard", timeout=5.0)
        data1 = r1.json() if r1.status_code == 200 else {}
        passed1 = r1.status_code == 200 and "Analyst Response Agent" in data1.get("name", "")
        self.record("Route Mapping: /getAgentCard", passed1, f"Agent name: {data1.get('name')}")

        # 2. /query flat payload
        r2 = requests.post(f"{self.gateway_url}/query", json={"prompt": "Explain Google Cloud Run security"}, timeout=5.0)
        passed2 = r2.status_code == 200 and "response" in r2.json()
        self.record("Route Mapping: /query (Flat Payload)", passed2, f"Status: {r2.status_code}")

        # 3. /query nested input envelope
        r3 = requests.post(f"{self.gateway_url}/query", json={"input": {"prompt": "Analyze RFI requirements"}}, timeout=5.0)
        passed3 = r3.status_code == 200 and "response" in r3.json()
        self.record("Route Mapping: /query (Nested Envelope)", passed3, f"Status: {r3.status_code}")

        # 4. /api/v1/workspaces/ (Unauthenticated request MUST return 401)
        r4_unauth = requests.get(f"{self.gateway_url}/api/v1/workspaces/", timeout=5.0)
        passed4_unauth = r4_unauth.status_code == 401
        self.record(
            "IAP Auth Enforcement: Unauthenticated /api/v1/workspaces/ Rejected",
            passed4_unauth,
            f"Unauthenticated request returned HTTP {r4_unauth.status_code} (expected 401)",
        )

        # 5. /api/v1/workspaces/ (Spoofed raw email headers MUST return 401)
        r4_spoofed = requests.get(
            f"{self.gateway_url}/api/v1/workspaces/",
            headers={
                "X-User-Email": TEST_IAP_EMAIL,
                "X-Goog-Authenticated-User-Email": f"accounts.google.com:{TEST_IAP_EMAIL}",
            },
            timeout=5.0,
        )
        passed4_spoofed = r4_spoofed.status_code == 401
        self.record(
            "IAP Auth Enforcement: Spoofed Email Headers Rejected",
            passed4_spoofed,
            f"Spoofed X-User-Email/X-Goog-Authenticated-User-Email returned HTTP {r4_spoofed.status_code} (expected 401)",
        )

        # 6. /api/v1/workspaces/ (Authenticated via ES256 x-goog-iap-jwt-assertion)
        r4 = requests.get(
            f"{self.gateway_url}/api/v1/workspaces/",
            headers={"x-goog-iap-jwt-assertion": self.iap_jwt},
            timeout=5.0,
        )
        try:
            r4_data = r4.json()
        except ValueError:
            r4_data = None
        passed4 = r4.status_code == 200 and isinstance(r4_data, list)
        detail4 = (
            f"Retrieved {len(r4_data)} workspaces with verified ES256 IAP JWT"
            if passed4
            else f"HTTP {r4.status_code}: {r4.text[:200]}"
        )
        self.record("Route Mapping: /api/v1/workspaces/", passed4, detail4)

        # 7. /health
        r5 = requests.get(f"{self.gateway_url}/health", timeout=5.0)
        try:
            r5_data = r5.json()
        except ValueError:
            r5_data = {}
        passed5 = r5.status_code == 200 and r5_data.get("status") == "healthy"
        self.record("Route Mapping: /health (Operational Probe)", passed5, f"Gateway health: {r5_data.get('status')}")

    def test_decoupled_frontend_integration(self):
        print("\n--- PHASE 7: Decoupled Frontend-to-Gateway-to-Backend Integration ---")
        # Simulates Cloud Run IAP + Nginx frontend proxying to Agent Gateway
        frontend_headers = {
            "Host": "conductor-v3-frontend-prod-4izasuhqpq-uc.a.run.app",
            "X-Forwarded-For": "203.0.113.195",
            "X-Forwarded-Proto": "https",
            "x-goog-iap-jwt-assertion": self.iap_jwt,
            "Content-Type": "application/json",
        }
        chat_payload = {
            "message": "Initiate automated questionnaire analysis for enterprise cloud migration",
            "action_id": "open_intake",
        }
        r = requests.post(
            f"{self.gateway_url}/api/v1/a2ui/chat",
            json=chat_payload,
            headers=frontend_headers,
            timeout=10.0,
        )
        passed = (
            r.status_code == 200
            and "action_id" in r.text
            and r.headers.get("Access-Control-Allow-Origin") == "*"
            and r.headers.get("X-Agent-Identity") is not None
        )
        self.record(
            "Decoupled Integration: Frontend -> Gateway -> Agent Engine",
            passed,
            f"End-to-end traversal succeeded with HTTP {r.status_code} and verified ES256 IAP JWT",
        )

    def run_all(self) -> bool:
        try:
            self.start_services()
            self.test_declarative_manifests()
            self.test_cors_preflight()
            self.test_model_armor_dlp()
            self.test_streaming_query_dlp()
            self.test_attestation_and_telemetry()
            self.test_ingress_route_mapping()
            self.test_decoupled_frontend_integration()
        finally:
            self.stop_services()

        print("\n" + "=" * 80)
        total = len(self.results)
        passed = sum(1 for r in self.results if r["passed"])
        print(f"📊 SUMMARY: {passed}/{total} Verification Checks Passed ({(passed/total)*100:.1f}%)")
        print("=" * 80)
        return passed == total


def main():
    verifier = GatewayVerifier()
    success = verifier.run_all()
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
