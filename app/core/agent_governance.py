"""Agent Platform Governance & SPIFFE Workload Identity Module.

Conductor v3 - Gemini Enterprise Agent Platform Integration
Enforces Cloud Run Agent functional types, system-managed SPIFFE identity,
manifest admission controls, and caller authorization.
"""

from __future__ import annotations

import base64
import datetime
import hashlib
import hmac
import ipaddress
import json
import os
import re
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
from urllib.parse import urlparse

import yaml


class InvalidFunctionalTypeError(ValueError):
    """Raised when an invalid or unapproved Cloud Run functional-type is encountered."""
    pass


class InvalidIdentityTypeError(ValueError):
    """Raised when an invalid or unapproved Cloud Run identity-type is encountered."""
    pass


class InvalidSPIFFEURIError(ValueError):
    """Raised when a SPIFFE URI does not conform to the SPIFFE standard specification."""
    pass


class FunctionalType(str, Enum):
    """Supported Cloud Run functional types for Gemini Enterprise Agent Platform."""
    AGENT = "agent"
    MCP_SERVER = "mcp-server"


class IdentityType(str, Enum):
    """Supported Cloud Run identity types."""
    AGENT_IDENTITY = "agent-identity"
    SERVICE_ACCOUNT = "service-account"


def validate_functional_type(value: Any) -> FunctionalType:
    """Validate and normalize a Cloud Run functional-type declaration.

    Accepts values like 'agent', 'AGENT', 'mcp-server', 'MCP_SERVER'.
    Rejects generic HTTP containers, web services, or malicious inputs.
    """
    if value is None:
        raise InvalidFunctionalTypeError("Functional type cannot be None")

    val_str = str(value).strip().lower().replace("_", "-")
    if not val_str:
        raise InvalidFunctionalTypeError("Functional type cannot be empty")

    if val_str == "agent":
        return FunctionalType.AGENT
    elif val_str == "mcp-server":
        return FunctionalType.MCP_SERVER
    else:
        raise InvalidFunctionalTypeError(
            f"Invalid functional-type '{value}'. Must be 'agent' or 'mcp-server' "
            f"(received: {value!r})"
        )


def validate_identity_type(value: Any) -> IdentityType:
    """Validate and normalize a Cloud Run identity-type declaration."""
    if value is None:
        raise InvalidIdentityTypeError("Identity type cannot be None")

    val_str = str(value).strip().lower().replace("_", "-")
    if not val_str:
        raise InvalidIdentityTypeError("Identity type cannot be empty")

    if val_str == "agent-identity":
        return IdentityType.AGENT_IDENTITY
    elif val_str == "service-account":
        return IdentityType.SERVICE_ACCOUNT
    else:
        raise InvalidIdentityTypeError(
            f"Invalid identity-type '{value}'. Must be 'agent-identity' or 'service-account'"
        )


@dataclass
class SPIFFEIdentityToken:
    """Decoded and validated SPIFFE Identity Token issued by Cloud Run."""
    spiffe_id: str
    trust_domain: str
    path: str
    issuer: str
    audience: str
    subject: str
    functional_type: FunctionalType
    identity_type: IdentityType
    issued_at: datetime.datetime
    expires_at: datetime.datetime
    roles: List[str] = field(default_factory=list)
    raw_claims: Dict[str, Any] = field(default_factory=dict)

    @property
    def is_expired(self) -> bool:
        now = datetime.datetime.now(datetime.timezone.utc)
        return now >= self.expires_at

    @property
    def has_agent_role(self) -> bool:
        return "roles/run.agent" in self.roles


class SPIFFEValidator:
    """Validator and parser for SPIFFE IDs and Cloud Run SPIFFE Identity JWTs."""

    # SPIFFE URI RFC Regex
    SPIFFE_URI_PATTERN = re.compile(
        r"^spiffe://([a-zA-Z0-9.\-_]+)(/[a-zA-Z0-9.\-_/]+)$"
    )

    VALID_ISSUERS = {
        "https://run.googleapis.com",
        "https://accounts.google.com",
        "https://cloud.google.com/run",
    }

    @classmethod
    def parse_spiffe_uri(cls, uri: str) -> Tuple[str, str]:
        """Validate and parse a SPIFFE ID into (trust_domain, path).

        Example:
            'spiffe://riccardo-blog-test-v1.run.app/agent/conductor-v3'
            -> ('riccardo-blog-test-v1.run.app', '/agent/conductor-v3')
        """
        if not uri or not isinstance(uri, str):
            raise InvalidSPIFFEURIError("SPIFFE URI cannot be empty")

        uri = uri.strip()
        if not uri.startswith("spiffe://"):
            raise InvalidSPIFFEURIError(
                f"Invalid SPIFFE URI scheme: '{uri}'. Must begin with 'spiffe://'"
            )

        remainder = uri[len("spiffe://"):]
        if not remainder:
            raise InvalidSPIFFEURIError("SPIFFE URI must include a trust domain and path")

        slash_idx = remainder.find("/")
        if slash_idx == -1:
            raise InvalidSPIFFEURIError(
                f"SPIFFE URI '{uri}' is missing path component. Must be 'spiffe://<trust-domain>/<path>'"
            )

        trust_domain_raw = remainder[:slash_idx]
        path = remainder[slash_idx:]

        if not trust_domain_raw:
            raise InvalidSPIFFEURIError("Trust domain cannot be empty")

        # Validate trust domain (IPv6 in brackets, IPv4, or DNS name, with optional port)
        td_check = trust_domain_raw
        if td_check.startswith("["):
            bracket_end = td_check.find("]")
            if bracket_end == -1:
                raise InvalidSPIFFEURIError(f"Malformed IPv6 trust domain in SPIFFE URI: '{trust_domain_raw}'")
            ipv6_addr = td_check[1:bracket_end]
            port_part = td_check[bracket_end + 1:]
            if port_part:
                if not port_part.startswith(":") or not port_part[1:].isdigit() or not (1 <= int(port_part[1:]) <= 65535):
                    raise InvalidSPIFFEURIError(f"Invalid port in IPv6 trust domain: '{trust_domain_raw}'")
            try:
                ipaddress.IPv6Address(ipv6_addr)
            except ValueError:
                raise InvalidSPIFFEURIError(f"Invalid IPv6 address in trust domain: '{ipv6_addr}'")
        else:
            if ":" in td_check:
                host_part, port_part = td_check.rsplit(":", 1)
                if not port_part.isdigit() or not (1 <= int(port_part) <= 65535):
                    raise InvalidSPIFFEURIError(f"Invalid port in trust domain: '{trust_domain_raw}'")
            else:
                host_part = td_check

            if not host_part or host_part.startswith(".") or host_part.endswith("."):
                raise InvalidSPIFFEURIError(f"Invalid trust domain in SPIFFE URI: '{trust_domain_raw}'")

            try:
                host_ascii = host_part.encode("idna").decode("ascii")
            except Exception:
                raise InvalidSPIFFEURIError(f"Invalid domain encoding in trust domain: '{trust_domain_raw}'")

            if not re.match(r"^[a-zA-Z0-9.\-_]+$", host_ascii):
                raise InvalidSPIFFEURIError(f"Invalid characters in trust domain: '{trust_domain_raw}'")

        # Validate path
        if not path or path == "/":
            raise InvalidSPIFFEURIError(f"Invalid path in SPIFFE URI: '{path}'")

        if path.endswith("/"):
            raise InvalidSPIFFEURIError(f"Trailing slash forbidden in SPIFFE URI path: '{path}'")

        if "//" in path:
            raise InvalidSPIFFEURIError(f"Empty segment '//' forbidden in SPIFFE URI path: '{path}'")

        segments = path.split("/")[1:]
        for seg in segments:
            if seg in (".", ".."):
                raise InvalidSPIFFEURIError(f"Dot segment '{seg}' forbidden in SPIFFE URI path: '{path}'")
            if not re.match(r"^[a-zA-Z0-9.\-_~%:@!$&'()*+,;=]+$", seg):
                raise InvalidSPIFFEURIError(f"Illegal character in SPIFFE path segment: '{seg}'")

        return trust_domain_raw, path

    @classmethod
    def create_mock_jwt(
        cls,
        spiffe_id: str,
        audience: str,
        issuer: str = "https://run.googleapis.com",
        expires_in_seconds: int = 3600,
        functional_type: str = "agent",
        identity_type: str = "agent-identity",
        roles: Optional[List[str]] = None,
        signing_key: str = "test-spiffe-secret-key-conductor-v3",
        tamper_signature: bool = False,
        expired: bool = False,
        alg: str = "HS256",
        nbf_offset_seconds: Optional[int] = None,
    ) -> str:
        """Helper to construct a mock signed SPIFFE JWT token for verification testing."""
        now = datetime.datetime.now(datetime.timezone.utc)
        if expired:
            exp_time = now - datetime.timedelta(seconds=60)
            iat_time = now - datetime.timedelta(seconds=expires_in_seconds + 60)
        else:
            exp_time = now + datetime.timedelta(seconds=expires_in_seconds)
            iat_time = now

        header = {"alg": alg, "typ": "JWT"}
        payload: Dict[str, Any] = {
            "iss": issuer,
            "sub": spiffe_id,
            "aud": audience,
            "iat": int(iat_time.timestamp()),
            "exp": int(exp_time.timestamp()),
            "spiffe_id": spiffe_id,
            "functional_type": functional_type,
            "identity_type": identity_type,
            "roles": roles or ["roles/run.agent"],
        }
        if nbf_offset_seconds is not None:
            nbf_time = now + datetime.timedelta(seconds=nbf_offset_seconds)
            payload["nbf"] = int(nbf_time.timestamp())

        def _b64url_encode(data_bytes: bytes) -> str:
            return base64.urlsafe_b64encode(data_bytes).rstrip(b"=").decode("ascii")

        header_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
        payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
        signing_input = f"{header_b64}.{payload_b64}".encode("ascii")

        if alg.lower() == "none":
            sig_b64 = ""
        elif alg == "RS256" and isinstance(signing_key, str) and ("-----BEGIN" in signing_key):
            from cryptography.hazmat.primitives import hashes
            from cryptography.hazmat.primitives.asymmetric import padding
            from cryptography.hazmat.primitives.serialization import load_pem_private_key
            priv_key = load_pem_private_key(signing_key.encode("utf-8"), password=None)
            sig_bytes = priv_key.sign(signing_input, padding.PKCS1v15(), hashes.SHA256())
            sig_b64 = _b64url_encode(sig_bytes)
        else:
            sig = hmac.new(signing_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
            sig_b64 = _b64url_encode(sig)

        if tamper_signature:
            sig_b64 = (sig_b64[:-4] if len(sig_b64) >= 4 else "") + "FAIL"

        return f"{header_b64}.{payload_b64}.{sig_b64}"

    @classmethod
    def validate_token(
        cls,
        raw_token: str,
        expected_audience: Optional[str] = None,
        expected_trust_domain: Optional[str] = None,
        verification_key: str = "test-spiffe-secret-key-conductor-v3",
        current_time: Optional[datetime.datetime] = None,
    ) -> Tuple[bool, Optional[SPIFFEIdentityToken], Optional[str]]:
        """Validate a SPIFFE identity JWT token.

        Returns:
            (is_valid, token_object, error_message)
        """
        if not raw_token or not isinstance(raw_token, str):
            return False, None, "Token is empty or missing"

        parts = raw_token.strip().split(".")
        if len(parts) != 3:
            return False, None, f"Malformed JWT format; expected 3 segments, got {len(parts)}"

        header_b64, payload_b64, sig_b64 = parts

        def _b64url_decode(s: str) -> bytes:
            padding = 4 - (len(s) % 4)
            if padding != 4:
                s += "=" * padding
            return base64.urlsafe_b64decode(s.encode("ascii"))

        # 1. Decode and validate header
        try:
            header_bytes = _b64url_decode(header_b64)
            header = json.loads(header_bytes.decode("utf-8"))
        except Exception as exc:
            return False, None, f"Failed to deserialize token header: {exc}"

        if not isinstance(header, dict):
            return False, None, "Token header must be a JSON object"

        alg = str(header.get("alg", "")).strip()
        if not alg or alg.lower() == "none" or alg not in ("HS256", "RS256", "ES256"):
            return False, None, f"Unsupported or insecure JWT algorithm: '{alg}'"

        # 2. Verify cryptographic signature if verification key provided
        if verification_key:
            signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
            try:
                sig_bytes = _b64url_decode(sig_b64)
            except Exception as sig_err:
                return False, None, f"Malformed token signature encoding: {sig_err}"

            if alg == "HS256":
                if isinstance(verification_key, str) and ("-----BEGIN" in verification_key):
                    return False, None, "Algorithm confusion detected: token declares HS256 but verification key is asymmetric PEM"
                key_bytes = verification_key.encode("utf-8") if isinstance(verification_key, str) else verification_key
                expected_sig = hmac.new(key_bytes, signing_input, hashlib.sha256).digest()
                if not hmac.compare_digest(sig_bytes, expected_sig):
                    return False, None, "Cryptographic signature verification failed"
            elif alg in ("RS256", "ES256"):
                if not (isinstance(verification_key, str) and ("-----BEGIN" in verification_key)):
                    return False, None, f"Algorithm confusion detected: token declares '{alg}' but verification key is symmetric secret"
                try:
                    from cryptography.hazmat.primitives import hashes
                    from cryptography.hazmat.primitives.asymmetric import padding, ec, rsa
                    from cryptography.hazmat.primitives.serialization import load_pem_public_key

                    pub_key = load_pem_public_key(verification_key.encode("utf-8"))
                    if alg == "RS256":
                        if not isinstance(pub_key, rsa.RSAPublicKey):
                            return False, None, "RS256 requires RSA public key"
                        pub_key.verify(sig_bytes, signing_input, padding.PKCS1v15(), hashes.SHA256())
                    elif alg == "ES256":
                        if not isinstance(pub_key, ec.EllipticCurvePublicKey):
                            return False, None, "ES256 requires EC public key"
                        pub_key.verify(sig_bytes, signing_input, ec.ECDSA(hashes.SHA256()))
                except Exception as asym_err:
                    return False, None, f"Cryptographic signature verification failed: {asym_err}"

        # 3. Decode payload
        try:
            payload_bytes = _b64url_decode(payload_b64)
            claims = json.loads(payload_bytes.decode("utf-8"))
        except Exception as exc:
            return False, None, f"Failed to deserialize token claims: {exc}"

        if not isinstance(claims, dict):
            return False, None, "Claims payload must be a JSON object"

        # 4. Check expiration and not-before
        now = current_time or datetime.datetime.now(datetime.timezone.utc)
        exp_ts = claims.get("exp")
        if exp_ts is None:
            return False, None, "Token missing required 'exp' claim"
        try:
            exp_dt = datetime.datetime.fromtimestamp(float(exp_ts), tz=datetime.timezone.utc)
        except Exception:
            return False, None, f"Invalid 'exp' timestamp in claims: {exp_ts}"

        if now >= exp_dt:
            return False, None, f"SPIFFE token expired at {exp_dt.isoformat()}"

        nbf_ts = claims.get("nbf")
        if nbf_ts is not None:
            try:
                nbf_dt = datetime.datetime.fromtimestamp(float(nbf_ts), tz=datetime.timezone.utc)
                if now < nbf_dt:
                    return False, None, f"SPIFFE token is not yet valid until {nbf_dt.isoformat()}"
            except Exception:
                return False, None, f"Invalid 'nbf' timestamp in claims: {nbf_ts}"

        # 5. Check issuer
        iss = str(claims.get("iss", "")).strip()
        if not iss:
            return False, None, "Token missing required 'iss' claim"
        if not iss.startswith("https://"):
            return False, None, f"Insecure token issuer scheme: '{iss}'. Must begin with 'https://'"
        if iss not in cls.VALID_ISSUERS and not iss.endswith(".google.com") and not iss.endswith(".googleapis.com"):
            return False, None, f"Untrusted token issuer: '{iss}'"

        # 5. Check SPIFFE ID
        spiffe_id = claims.get("spiffe_id") or claims.get("sub")
        if not spiffe_id:
            return False, None, "Token missing SPIFFE ID ('spiffe_id' or 'sub')"

        try:
            trust_domain, path = cls.parse_spiffe_uri(spiffe_id)
        except InvalidSPIFFEURIError as uri_err:
            return False, None, f"Invalid SPIFFE ID claim: {uri_err}"

        # 6. Check trust domain (case-insensitive per SPIFFE specification)
        if expected_trust_domain and trust_domain.lower() != expected_trust_domain.lower():
            return False, None, (
                f"Trust domain mismatch: expected '{expected_trust_domain}', got '{trust_domain}'"
            )

        # 7. Check audience
        aud = claims.get("aud")
        if not aud:
            return False, None, "Token missing required 'aud' claim"
        if expected_audience and aud != expected_audience:
            return False, None, (
                f"Audience mismatch: expected '{expected_audience}', got '{aud}'"
            )

        # 8. Check functional type and identity type
        try:
            f_type = validate_functional_type(claims.get("functional_type", "agent"))
        except InvalidFunctionalTypeError as f_err:
            return False, None, f"Invalid functional_type in token: {f_err}"

        try:
            i_type = validate_identity_type(claims.get("identity_type", "agent-identity"))
        except InvalidIdentityTypeError as i_err:
            return False, None, f"Invalid identity_type in token: {i_err}"

        iat_ts = claims.get("iat", exp_ts - 3600)
        iat_dt = datetime.datetime.fromtimestamp(float(iat_ts), tz=datetime.timezone.utc)

        token_obj = SPIFFEIdentityToken(
            spiffe_id=spiffe_id,
            trust_domain=trust_domain,
            path=path,
            issuer=iss,
            audience=aud,
            subject=claims.get("sub", spiffe_id),
            functional_type=f_type,
            identity_type=i_type,
            issued_at=iat_dt,
            expires_at=exp_dt,
            roles=claims.get("roles", ["roles/run.agent"]),
            raw_claims=claims,
        )

        return True, token_obj, None


class AgentPlatformAdmissionController:
    """Admission controller validating Cloud Run Agent declarative manifests and requests."""

    REQUIRED_METADATA_LABELS = {
        "functional-type": "agent",
    }

    REQUIRED_METADATA_ANNOTATIONS = {
        "run.googleapis.com/functional-type": "agent",
        "run.googleapis.com/identity-type": "agent-identity",
        "run.googleapis.com/identity-certificate-enabled": "true",
    }

    REQUIRED_TEMPLATE_ANNOTATIONS = {
        "run.googleapis.com/functional-type": "agent",
        "run.googleapis.com/identity-type": "agent-identity",
        "run.googleapis.com/identity-certificate-enabled": "true",
    }

    @classmethod
    def validate_service_manifest(
        cls, manifest: Dict[str, Any]
    ) -> Tuple[bool, List[str]]:
        """Validate that a Cloud Run Service manifest complies with Agent Platform rules."""
        errors: List[str] = []
        if not isinstance(manifest, dict):
            return False, ["Manifest must be a dictionary object"]

        api_version = manifest.get("apiVersion")
        if api_version != "serving.knative.dev/v1":
            errors.append(f"Expected apiVersion 'serving.knative.dev/v1', got '{api_version}'")

        kind = manifest.get("kind")
        if kind != "Service":
            errors.append(f"Expected kind 'Service', got '{kind}'")

        # 1. Check Service metadata
        metadata = manifest.get("metadata", {})
        labels = metadata.get("labels", {})
        annotations = metadata.get("annotations", {})

        for k, v in cls.REQUIRED_METADATA_LABELS.items():
            if labels.get(k) != v:
                errors.append(f"Service metadata.labels['{k}'] must be '{v}', found: '{labels.get(k)}'")

        has_service_ft = (
            annotations.get("run.googleapis.com/functional-type") == "agent"
            or annotations.get("apphub.cloud.google.com/functional-type") == "agent"
        )
        if not has_service_ft:
            errors.append(
                "Service metadata must declare functional-type 'agent' via "
                "'run.googleapis.com/functional-type' or 'apphub.cloud.google.com/functional-type'"
            )

        # 2. Check Revision template metadata
        template = manifest.get("spec", {}).get("template", {})
        tpl_metadata = template.get("metadata", {})
        tpl_labels = tpl_metadata.get("labels", {})
        tpl_annotations = tpl_metadata.get("annotations", {})

        if tpl_labels.get("functional-type") != "agent":
            errors.append(
                f"spec.template.metadata.labels['functional-type'] must be 'agent', "
                f"found: '{tpl_labels.get('functional-type')}'"
            )

        is_live_service = "status" in manifest or "selfLink" in metadata

        tpl_ft = tpl_annotations.get("run.googleapis.com/functional-type")
        if not is_live_service:
            if tpl_ft != "agent":
                errors.append(
                    f"spec.template.metadata.annotations['run.googleapis.com/functional-type'] must be 'agent', "
                    f"found: '{tpl_ft}'"
                )
        else:
            if tpl_ft is not None and tpl_ft != "agent":
                errors.append(
                    f"spec.template.metadata.annotations['run.googleapis.com/functional-type'] must be 'agent', "
                    f"found: '{tpl_ft}'"
                )

        if tpl_annotations.get("run.googleapis.com/identity-type") != "agent-identity":
            errors.append(
                f"spec.template.metadata.annotations['run.googleapis.com/identity-type'] must be 'agent-identity', "
                f"found: '{tpl_annotations.get('run.googleapis.com/identity-type')}'"
            )

        if str(tpl_annotations.get("run.googleapis.com/identity-certificate-enabled", "")).lower() != "true":
            errors.append(
                f"spec.template.metadata.annotations['run.googleapis.com/identity-certificate-enabled'] must be 'true', "
                f"found: '{tpl_annotations.get('run.googleapis.com/identity-certificate-enabled')}'"
            )

        return len(errors) == 0, errors

    @classmethod
    def authorize_caller(
        cls,
        auth_header: Optional[str],
        expected_audience: Optional[str] = None,
        expected_trust_domain: Optional[str] = None,
        signing_key: str = "test-spiffe-secret-key-conductor-v3",
    ) -> Tuple[bool, Optional[SPIFFEIdentityToken], int, str]:
        """Authorize an incoming caller using SPIFFE Identity Bearer Token.

        Returns:
            (is_authorized, token_obj, http_status, message)
        """
        if not auth_header:
            return False, None, 401, "Caller is unauthenticated: missing Authorization header"

        parts = auth_header.strip().split()
        if len(parts) != 2 or parts[0].lower() != "bearer":
            return False, None, 401, "Caller is unauthenticated: invalid header format, expected 'Bearer <token>'"

        raw_token = parts[1]
        valid, token_obj, err_msg = SPIFFEValidator.validate_token(
            raw_token=raw_token,
            expected_audience=expected_audience,
            expected_trust_domain=expected_trust_domain,
            verification_key=signing_key,
        )

        if not valid or token_obj is None:
            if "expired" in (err_msg or "").lower():
                return False, None, 401, f"Authentication failed: {err_msg}"
            return False, None, 403, f"Authorization rejected: {err_msg}"

        if not token_obj.has_agent_role:
            return False, token_obj, 403, "Forbidden: caller lacks 'roles/run.agent' role"

        return True, token_obj, 200, "Caller authorized with system-managed SPIFFE identity"


def compile_manifest_template(
    template_content: str, deploy_parameters: Dict[str, Any]
) -> str:
    """Compile a parameterized Cloud Run manifest template using deployParameters.

    Substitutes each line with `# from-param: ${VAR_NAME}` by replacing the key's value.
    """
    lines = template_content.splitlines()
    compiled_lines: List[str] = []

    # Directive regex: matches `# from-param: ${param_name}`
    directive_regex = re.compile(
        r"^(?P<indent>\s*)(?P<key>[a-zA-Z0-9_.\-]+):\s*(?P<val>[^#\n]*?)?\s*#\s*from-param:\s*\$\{(?P<var>[^}]+)\}\s*$"
    )

    for line in lines:
        match = directive_regex.match(line)
        if match:
            indent = match.group("indent")
            key = match.group("key")
            var_name = match.group("var")

            if var_name not in deploy_parameters:
                raise KeyError(f"Missing required deployment parameter: '{var_name}'")

            new_val = str(deploy_parameters[var_name])
            old_val_raw = (match.group("val") or "").strip()

            if old_val_raw.startswith('"') and old_val_raw.endswith('"'):
                replacement_str = f'{indent}{key}: "{new_val}"'
            elif old_val_raw.startswith("'") and old_val_raw.endswith("'"):
                replacement_str = f"{indent}{key}: '{new_val}'"
            else:
                if " " in new_val or ":" in new_val or new_val.isdigit():
                    replacement_str = f'{indent}{key}: "{new_val}"'
                else:
                    replacement_str = f"{indent}{key}: {new_val}"

            compiled_lines.append(replacement_str)
        else:
            compiled_lines.append(line)

    return "\n".join(compiled_lines) + "\n"
