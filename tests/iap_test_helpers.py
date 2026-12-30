"""Hermetic ECDSA P-256 JWKS server and ES256 Cloud IAP JWT signer for tests.

Provides a reusable, thread-safe localhost HTTP JWKS server and JWT helper
backed by `cryptography` so Python E2E, gateway, and fuzz tests can exercise
real cryptographic `x-goog-iap-jwt-assertion` verification against the Go
backend without external network calls or live Google IAP dependencies.
"""

from __future__ import annotations

import base64
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, utils

DEFAULT_IAP_ISSUER = "https://cloud.google.com/iap"
DEFAULT_IAP_AUDIENCE = (
    "/projects/105792947502/locations/us-central1/services/conductor-v3-frontend-dev"
)
DEFAULT_IAP_EMAIL = "averyn@google.com"
DEFAULT_IAP_SUB = "accounts.google.com:100000000000000000001"


def b64url_encode(data: bytes) -> str:
    """Encodes bytes using unpadded URL-safe Base64 (RFC 7515)."""
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def ec_public_key_to_jwk(
    public_key: ec.EllipticCurvePublicKey,
    kid: str,
    alg: str = "ES256",
) -> dict[str, str]:
    """Serializes an ECDSA P-256 public key into an RFC 7517 JWK mapping."""
    numbers = public_key.public_numbers()
    return {
        "kty": "EC",
        "crv": "P-256",
        "use": "sig",
        "alg": alg,
        "kid": kid,
        "x": b64url_encode(numbers.x.to_bytes(32, byteorder="big")),
        "y": b64url_encode(numbers.y.to_bytes(32, byteorder="big")),
    }


def sign_es256_jwt(
    private_key: ec.EllipticCurvePrivateKey,
    header: dict[str, Any],
    payload: dict[str, Any],
) -> str:
    """Signs a JWT with ES256 (ECDSA P-256 + SHA-256, 64-byte IEEE P1363 r||s)."""
    header_seg = b64url_encode(
        json.dumps(header, separators=(",", ":"), sort_keys=True).encode("utf-8")
    )
    payload_seg = b64url_encode(
        json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    )
    signing_input = f"{header_seg}.{payload_seg}".encode("ascii")
    der_sig = private_key.sign(signing_input, ec.ECDSA(hashes.SHA256()))
    r, s = utils.decode_dss_signature(der_sig)
    raw_sig = r.to_bytes(32, byteorder="big") + s.to_bytes(32, byteorder="big")
    return f"{header_seg}.{payload_seg}.{b64url_encode(raw_sig)}"


class HermeticIAPServer:
    """Thread-safe localhost JWKS HTTP server and Cloud IAP ES256 JWT signer.

    Use as a context manager (`with HermeticIAPServer(...) as iap:`) or call
    `start()` and `close()` explicitly so the server socket and daemon thread
    always clean up cleanly across pytest runs.
    """

    def __init__(
        self,
        audience: str = DEFAULT_IAP_AUDIENCE,
        issuer: str = DEFAULT_IAP_ISSUER,
        kid: str = "test-iap-es256-key-1",
        cache_max_age: int = 300,
    ) -> None:
        self.audience = audience
        self.issuer = issuer
        self.kid = kid
        self.cache_max_age = cache_max_age

        self._lock = threading.RLock()
        self._private_key = ec.generate_private_key(ec.SECP256R1())
        self._untrusted_key = ec.generate_private_key(ec.SECP256R1())
        self._keys: dict[str, ec.EllipticCurvePrivateKey] = {
            self.kid: self._private_key
        }
        self._request_count = 0
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def port(self) -> int:
        if self._server is None:
            raise RuntimeError("HermeticIAPServer has not been started")
        return int(self._server.server_address[1])

    @property
    def jwks_url(self) -> str:
        return f"http://127.0.0.1:{self.port}/jwks"

    @property
    def request_count(self) -> int:
        with self._lock:
            return self._request_count

    def jwks_payload(self) -> dict[str, Any]:
        with self._lock:
            return {
                "keys": [
                    ec_public_key_to_jwk(key.public_key(), kid=key_id)
                    for key_id, key in self._keys.items()
                ]
            }

    def add_key(self, kid: str) -> ec.EllipticCurvePrivateKey:
        """Adds an additional P-256 signing key to the served JWKS."""
        key = ec.generate_private_key(ec.SECP256R1())
        with self._lock:
            self._keys[kid] = key
        return key

    def start(self) -> HermeticIAPServer:
        """Starts the localhost JWKS HTTP server on an ephemeral port."""
        if self._server is not None:
            return self

        parent = self

        class _JWKSHandler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802
                if self.path not in ("/jwks", "/"):
                    self.send_response(404)
                    self.end_headers()
                    return
                with parent._lock:
                    parent._request_count += 1
                    body = json.dumps(parent.jwks_payload()).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header(
                    "Cache-Control", f"public, max-age={parent.cache_max_age}"
                )
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                # Silence stderr request logs during pytest runs.
                return

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), _JWKSHandler)
        self._server.daemon_threads = True
        self._thread = threading.Thread(
            target=self._server.serve_forever,
            name="hermetic-iap-jwks-server",
            daemon=True,
        )
        self._thread.start()
        return self

    def close(self) -> None:
        """Shuts down the JWKS HTTP server and joins its thread."""
        server = self._server
        thread = self._thread
        self._server = None
        self._thread = None
        if server is not None:
            try:
                server.shutdown()
            finally:
                server.server_close()
        if thread is not None and thread.is_alive():
            thread.join(timeout=5.0)

    def __enter__(self) -> HermeticIAPServer:
        return self.start()

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    def sign_token(
        self,
        email: str | None = DEFAULT_IAP_EMAIL,
        *,
        sub: str = DEFAULT_IAP_SUB,
        iss: str | None = None,
        aud: str | None = None,
        iat: int | None = None,
        exp: int | None = None,
        nbf: int | None = None,
        kid: str | None = None,
        alg: str = "ES256",
        extra_claims: dict[str, Any] | None = None,
        private_key: ec.EllipticCurvePrivateKey | None = None,
    ) -> str:
        """Signs an ES256 Cloud IAP JWT assertion."""
        now = int(time.time())
        token_iat = now if iat is None else iat
        token_exp = (token_iat + 600) if exp is None else exp
        token_kid = self.kid if kid is None else kid

        header: dict[str, Any] = {"alg": alg, "typ": "JWT", "kid": token_kid}
        payload: dict[str, Any] = {
            "iss": self.issuer if iss is None else iss,
            "aud": self.audience if aud is None else aud,
            "sub": sub,
            "iat": token_iat,
            "exp": token_exp,
        }
        if email is not None:
            payload["email"] = email
        if nbf is not None:
            payload["nbf"] = nbf
        if extra_claims:
            payload.update(extra_claims)

        signing_key = private_key
        if signing_key is None:
            with self._lock:
                signing_key = self._keys.get(token_kid, self._private_key)
        return sign_es256_jwt(signing_key, header, payload)

    def auth_headers(
        self,
        email: str = DEFAULT_IAP_EMAIL,
        **kwargs: Any,
    ) -> dict[str, str]:
        """Returns HTTP headers containing a valid `x-goog-iap-jwt-assertion`."""
        return {"x-goog-iap-jwt-assertion": self.sign_token(email=email, **kwargs)}

    def sign_expired_token(
        self,
        email: str = DEFAULT_IAP_EMAIL,
        expired_seconds_ago: int = 300,
    ) -> str:
        """Signs an expired IAP JWT outside the 30-second clock skew window."""
        now = int(time.time())
        exp = now - expired_seconds_ago
        return self.sign_token(email=email, iat=exp - 600, exp=exp)

    def sign_future_nbf_token(
        self,
        email: str = DEFAULT_IAP_EMAIL,
        nbf_seconds_ahead: int = 300,
    ) -> str:
        """Signs an IAP JWT whose `nbf` claim is in the future."""
        now = int(time.time())
        return self.sign_token(
            email=email,
            iat=now,
            exp=now + 900,
            nbf=now + nbf_seconds_ahead,
        )

    def sign_wrong_audience_token(
        self,
        email: str = DEFAULT_IAP_EMAIL,
        aud: str = "/projects/999999999999/locations/us-central1/services/other-service",
    ) -> str:
        """Signs an IAP JWT targeting the wrong audience."""
        return self.sign_token(email=email, aud=aud)

    def sign_wrong_issuer_token(
        self,
        email: str = DEFAULT_IAP_EMAIL,
        iss: str = "https://evil.example.com",
    ) -> str:
        """Signs an IAP JWT with an untrusted issuer."""
        return self.sign_token(email=email, iss=iss)

    def sign_untrusted_key_token(
        self,
        email: str = DEFAULT_IAP_EMAIL,
        kid: str | None = None,
    ) -> str:
        """Signs an IAP JWT with an ECDSA P-256 key not published in the JWKS."""
        return self.sign_token(
            email=email,
            kid=self.kid if kid is None else kid,
            private_key=self._untrusted_key,
        )

    def sign_tampered_token(
        self,
        email: str = DEFAULT_IAP_EMAIL,
        tampered_email: str = "admin-spoofed@google.com",
    ) -> str:
        """Signs a valid token then mutates the payload without re-signing."""
        valid = self.sign_token(email=email)
        header_seg, payload_seg, sig_seg = valid.split(".")
        padded = payload_seg + "=" * ((4 - len(payload_seg) % 4) % 4)
        claims = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))
        claims["email"] = tampered_email
        mutated_payload = b64url_encode(
            json.dumps(claims, separators=(",", ":"), sort_keys=True).encode("utf-8")
        )
        return f"{header_seg}.{mutated_payload}.{sig_seg}"

    def make_unsigned_token(
        self,
        email: str = DEFAULT_IAP_EMAIL,
        alg: str = "none",
    ) -> str:
        """Constructs an unsigned JWT (`alg: none` with empty signature)."""
        now = int(time.time())
        header = {"alg": alg, "typ": "JWT", "kid": self.kid}
        payload = {
            "iss": self.issuer,
            "aud": self.audience,
            "sub": DEFAULT_IAP_SUB,
            "email": email,
            "iat": now,
            "exp": now + 600,
        }
        header_seg = b64url_encode(
            json.dumps(header, separators=(",", ":"), sort_keys=True).encode("utf-8")
        )
        payload_seg = b64url_encode(
            json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
        )
        return f"{header_seg}.{payload_seg}."
