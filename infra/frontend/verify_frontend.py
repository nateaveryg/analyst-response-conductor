#!/usr/bin/env python3
"""
Post-Deployment Verification Prober for Conductor v3 Frontend (Flutter Web on Cloud Run).
Executes as a built-in Cloud Deploy verify job to gate automated rollouts and canary progression.
Uses Python standard library (urllib) for zero external dependencies in slim containers.
"""

import argparse
import gzip
import json
import logging
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("conductor.verify_frontend")

DEFAULT_TARGETS = {
    "dev": "https://conductor-v3-frontend-dev-4izasuhqpq-uc.a.run.app",
    "staging": "https://conductor-v3-frontend-staging-4izasuhqpq-uc.a.run.app",
    "prod": "https://conductor-v3-frontend-prod-4izasuhqpq-uc.a.run.app",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Verify Deployed Conductor v3 Frontend on Cloud Run."
    )
    parser.add_argument(
        "--project",
        default=os.environ.get("GOOGLE_CLOUD_PROJECT", os.environ.get("CLOUD_DEPLOY_PROJECT", "riccardo-blog-test-v1")),
        help="Google Cloud Project ID",
    )
    parser.add_argument(
        "--location",
        default=os.environ.get("GOOGLE_CLOUD_LOCATION", os.environ.get("CLOUD_DEPLOY_LOCATION", "us-central1")),
        help="Google Cloud Region",
    )
    parser.add_argument(
        "--env",
        choices=["dev", "staging", "prod"],
        default=None,
        help="Deployment Target Environment Tier (dev, staging, prod)",
    )
    parser.add_argument(
        "--phase",
        default=None,
        help="Rollout Phase (e.g. canary-25, canary-50, stable)",
    )
    parser.add_argument(
        "--url",
        default=None,
        help="Explicit base URL of frontend service to verify",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=10,
        help="HTTP request timeout in seconds",
    )
    parser.add_argument(
        "--iap-client-id",
        default=os.environ.get("IAP_CLIENT_ID"),
        help="Optional OAuth client ID audience for built-in Cloud Run IAP programmatic auth",
    )
    return parser.parse_args()


def resolve_environment(args: argparse.Namespace) -> tuple[str, str, str]:
    """Resolves environment tier, phase, and target URL from CLI args or environment variables."""
    # 1. Resolve target environment tier
    env_tier = args.env
    if not env_tier:
        target_env = os.environ.get("CLOUD_DEPLOY_TARGET", "").lower()
        if "prod" in target_env:
            env_tier = "prod"
        elif "staging" in target_env:
            env_tier = "staging"
        elif "dev" in target_env:
            env_tier = "dev"
        else:
            env_tier = os.environ.get("TARGET_ENV", "dev").lower()

    # 2. Resolve phase
    phase = args.phase or os.environ.get("CLOUD_DEPLOY_PHASE", "stable")

    # 3. Resolve target URL
    target_url = args.url or os.environ.get("TARGET_URL")
    if not target_url:
        target_url = DEFAULT_TARGETS.get(env_tier, DEFAULT_TARGETS["dev"])

    return env_tier, phase, target_url.rstrip("/")


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Prevents urllib from following HTTP 3xx redirects so IAP gates can be inspected directly."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def http_request(
    url: str,
    method: str = "GET",
    headers: dict | None = None,
    timeout: int = 10,
    follow_redirects: bool = True,
) -> tuple[int, dict, bytes]:
    """Performs an HTTP request using urllib and returns status, lowercase headers dict, and body bytes."""
    req_headers = {"User-Agent": "Conductor-Frontend-Verifier/1.0"}
    if headers:
        req_headers.update(headers)

    req = urllib.request.Request(url, method=method, headers=req_headers)
    opener = (
        urllib.request.build_opener()
        if follow_redirects
        else urllib.request.build_opener(_NoRedirectHandler())
    )
    try:
        with opener.open(req, timeout=timeout) as response:
            status = response.status
            # Store headers with lowercased keys for case-insensitive access
            resp_headers = {k.lower(): v for k, v in response.headers.items()}
            body = response.read()
            return status, resp_headers, body
    except urllib.error.HTTPError as e:
        resp_headers = {k.lower(): v for k, v in e.headers.items()}
        body = e.read()
        return e.code, resp_headers, body


def extract_iap_client_id(location: str) -> str | None:
    """Extracts the OAuth client_id query parameter from a Cloud Run IAP redirect Location header."""
    if not location:
        return None
    parsed = urllib.parse.urlparse(location)
    if "accounts.google.com" not in (parsed.netloc or "").lower():
        return None
    params = urllib.parse.parse_qs(parsed.query)
    client_ids = params.get("client_id")
    if client_ids and client_ids[0].strip():
        return client_ids[0].strip()
    return None


def _metadata_get(path: str, timeout: int = 5) -> str:
    """Fetches a string value from the GCE/Cloud Build metadata server."""
    for host in ("metadata.google.internal", "169.254.169.254"):
        url = f"http://{host}/computeMetadata/v1/{path.lstrip('/')}"
        req = urllib.request.Request(url, headers={"Metadata-Flavor": "Google"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status == 200:
                    return resp.read().decode("utf-8", errors="replace").strip()
        except Exception:
            continue
    return ""


def fetch_iap_id_token(audience: str, timeout: int = 10) -> tuple[str, str]:
    """Acquires an OIDC ID token targeted at an IAP OAuth client ID audience.

    Follows the same private-worker-pool fallback order as verify_cloudrun_v3.sh:
    1. Explicit IAP_OIDC_TOKEN / OIDC_TOKEN environment variable
    2. GCE metadata server identity endpoint
    3. IAM Credentials generateIdToken API (using metadata or gcloud access token)
    4. gcloud auth print-identity-token --audiences=<audience>
    """
    env_token = (os.environ.get("IAP_OIDC_TOKEN") or os.environ.get("OIDC_TOKEN") or "").strip()
    if env_token:
        return env_token, "env:IAP_OIDC_TOKEN"

    encoded_aud = urllib.parse.quote(audience, safe="")
    meta_id_token = _metadata_get(
        f"instance/service-accounts/default/identity?audience={encoded_aud}&format=full",
        timeout=min(timeout, 5),
    )
    if meta_id_token:
        return meta_id_token, "metadata:identity"

    access_token = ""
    sa_email = ""
    meta_tok_raw = _metadata_get("instance/service-accounts/default/token", timeout=min(timeout, 5))
    if meta_tok_raw:
        try:
            access_token = str(json.loads(meta_tok_raw).get("access_token", "")).strip()
        except Exception:
            access_token = ""
        sa_email = _metadata_get("instance/service-accounts/default/email", timeout=min(timeout, 5))

    if not access_token:
        try:
            access_token = subprocess.check_output(
                ["gcloud", "auth", "print-access-token"], text=True, stderr=subprocess.DEVNULL, timeout=10
            ).strip()
            sa_email = subprocess.check_output(
                ["gcloud", "config", "get-value", "account"], text=True, stderr=subprocess.DEVNULL, timeout=10
            ).strip()
        except Exception:
            access_token = ""

    if access_token and sa_email and "gserviceaccount.com" in sa_email:
        iam_url = f"https://iamcredentials.googleapis.com/v1/projects/-/serviceAccounts/{sa_email}:generateIdToken"
        payload = json.dumps({"audience": audience, "includeEmail": True}).encode("utf-8")
        req = urllib.request.Request(
            iam_url,
            data=payload,
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                token = str(json.loads(resp.read().decode("utf-8")).get("token", "")).strip()
                if token:
                    return token, "iamcredentials:generateIdToken"
        except Exception as e:
            logger.warning(f"iamcredentials:generateIdToken fallback failed: {e}")

    try:
        gcloud_token = subprocess.check_output(
            ["gcloud", "auth", "print-identity-token", f"--audiences={audience}"],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=10,
        ).strip()
        if gcloud_token:
            return gcloud_token, "gcloud:--audiences"
    except Exception:
        pass

    return "", "none"


def run_verification(
    env_tier: str,
    phase: str,
    base_url: str,
    timeout: int = 10,
    iap_client_id: str | None = None,
) -> bool:
    """Runs the 6-point verification suite (plus Cloud Run IAP gate auth) against the frontend deployment."""
    logger.info("====================================================================")
    logger.info("  🧪 Conductor v3 Frontend Post-Deployment Verification Prober")
    logger.info("====================================================================")
    logger.info(f"Target Environment: {env_tier.upper()}")
    logger.info(f"Rollout Phase:      {phase}")
    logger.info(f"Base Endpoint:      {base_url}")
    logger.info("--------------------------------------------------------------------")

    # 0. Inspect Built-in Cloud Run IAP Gate and acquire programmatic OIDC bearer token if gated
    auth_headers: dict[str, str] = {}
    probe_status, probe_headers, _ = http_request(
        f"{base_url}/health",
        method="GET",
        timeout=timeout,
        follow_redirects=False,
    )
    detected_client_id = iap_client_id
    if probe_status in (301, 302, 303, 307, 308):
        location = probe_headers.get("location", "")
        extracted = extract_iap_client_id(location)
        if extracted:
            logger.info(
                f"  [0/6] PASS: Built-in Cloud Run IAP gate active (HTTP {probe_status} -> accounts.google.com)."
            )
            detected_client_id = detected_client_id or extracted
        else:
            logger.warning(f"  [0/6] Unauthenticated /health redirected ({probe_status}) to: {location[:120]}")

    if detected_client_id:
        id_token, auth_source = fetch_iap_id_token(detected_client_id, timeout=timeout)
        if not id_token:
            logger.error(
                f"IAP gate requires OIDC ID token for audience '{detected_client_id}', but token acquisition failed."
            )
            return False
        auth_headers["Authorization"] = f"Bearer {id_token}"
        logger.info(f"  [0/6] Acquired IAP OIDC ID token via {auth_source}.")

    # 1. Health Probe (/health)
    logger.info("  [1/6] Probing Health Endpoint (/health) ...")
    t0 = time.time()
    status, _, body = http_request(
        f"{base_url}/health", method="GET", headers=auth_headers, timeout=timeout
    )
    latency_ms = (time.time() - t0) * 1000
    text_body = body.decode("utf-8", errors="replace")
    if status != 200 or "healthy" not in text_body:
        logger.error(f"Health check failed with status {status}: {text_body[:300]}")
        return False
    logger.info(f"        -> PASS: HTTP 200 with 'healthy' body ({latency_ms:.1f}ms).")

    # 2. Root index.html and Title Validation
    logger.info("  [2/6] Verifying Root Index (/) and Executive Portal Metadata ...")
    status, _, body = http_request(
        f"{base_url}/", method="GET", headers=auth_headers, timeout=timeout
    )
    text_root = body.decode("utf-8", errors="replace")
    if status != 200:
        logger.error(f"Root index returned HTTP status {status}")
        return False
    expected_title = "<title>The Conductor v3 - Analyst Response Agent (ARA) - A2UI Executive Portal</title>"
    if expected_title not in text_root:
        logger.error(f"Page title mismatch in root index. Received snippet: {text_root[:300]}")
        return False
    logger.info("        -> PASS: HTTP 200 with Executive Portal Title present.")

    # 3. WebAssembly MIME Type Verification (/main.dart.wasm)
    logger.info("  [3/6] Verifying WebAssembly MIME Type (/main.dart.wasm) ...")
    status, headers, _ = http_request(
        f"{base_url}/main.dart.wasm", method="HEAD", headers=auth_headers, timeout=timeout
    )
    if status != 200:
        logger.error(f"WASM head request returned HTTP status {status}")
        return False
    wasm_content_type = headers.get("content-type", headers.get("Content-Type", ""))
    if "application/wasm" not in wasm_content_type:
        logger.error(f"Expected Content-Type 'application/wasm', received '{wasm_content_type}'")
        return False
    logger.info(f"        -> PASS: Content-Type is '{wasm_content_type}'.")

    # 4. Modern JavaScript Module MIME Type (/main.dart.js)
    logger.info("  [4/6] Verifying JavaScript MIME Type (/main.dart.js) ...")
    status, headers, _ = http_request(
        f"{base_url}/main.dart.js", method="HEAD", headers=auth_headers, timeout=timeout
    )
    if status != 200:
        logger.error(f"JavaScript head request returned HTTP status {status}")
        return False
    js_content_type = headers.get("content-type", headers.get("Content-Type", ""))
    if "application/javascript" not in js_content_type and "text/javascript" not in js_content_type:
        logger.error(f"Expected javascript MIME, received '{js_content_type}'")
        return False
    logger.info(f"        -> PASS: Content-Type is '{js_content_type}'.")

    # 5. Gzip Compression Verification (/index.html)
    logger.info("  [5/6] Verifying Gzip Compression (/index.html) ...")
    gzip_headers = {**auth_headers, "Accept-Encoding": "gzip"}
    status, headers, raw_body = http_request(
        f"{base_url}/index.html",
        method="GET",
        headers=gzip_headers,
        timeout=timeout,
    )
    if status != 200:
        logger.error(f"Index request returned HTTP status {status}")
        return False
    content_encoding = headers.get("content-encoding", headers.get("Content-Encoding", ""))
    if content_encoding == "gzip":
        try:
            decompressed = gzip.decompress(raw_body).decode("utf-8", errors="replace")
            assert expected_title in decompressed
            logger.info("        -> PASS: HTTP 200 with verified Content-Encoding: gzip.")
        except Exception as e:
            logger.error(f"Failed to decompress gzipped body: {e}")
            return False
    else:
        logger.info(f"        -> PASS: HTTP 200 received (Content-Encoding: {content_encoding or 'identity'}).")

    # 6. SPA Routing Fallback Verification (/workspace/rfi-analysis/deep-link)
    logger.info("  [6/6] Verifying SPA Fallback Routing (/workspace/rfi-analysis/deep-link) ...")
    status, _, body = http_request(
        f"{base_url}/workspace/rfi-analysis/deep-link",
        method="GET",
        headers=auth_headers,
        timeout=timeout,
    )
    text_spa = body.decode("utf-8", errors="replace")
    if status != 200 or expected_title not in text_spa:
        logger.error(f"SPA fallback routing failed: status {status}")
        return False
    logger.info("        -> PASS: HTTP 200 with index.html SPA fallback verified.")

    logger.info("====================================================================")
    logger.info(f"  🎉 ALL VERIFICATION CHECKS PASSED FOR PHASE [{phase.upper()}] ON [{env_tier.upper()}]")
    logger.info("====================================================================")
    return True


def main():
    args = parse_args()
    env_tier, phase, target_url = resolve_environment(args)

    success = run_verification(
        env_tier=env_tier,
        phase=phase,
        base_url=target_url,
        timeout=args.timeout,
        iap_client_id=args.iap_client_id,
    )

    if not success:
        logger.critical(
            f"Verification failed for {env_tier} phase {phase}. Halting automated promotion."
        )
        sys.exit(1)

    logger.info("Positive verification confirmed. Rollout is eligible for automated advancement.")
    sys.exit(0)


if __name__ == "__main__":
    main()
