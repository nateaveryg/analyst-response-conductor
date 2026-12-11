"""Comprehensive verification suite for ModelRouter, unified google-genai sub-agents,
pgvector semantic retrieval, cryptographic IAP/attestation hardening, and A2UI 1.0 unification.
"""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException
from httpx import ASGITransport, AsyncClient
from starlette.requests import Request

from app.api.v1.workspaces import get_current_user_email, set_iap_jwt_verifier
from app.core.config import settings
from app.core.genai_client import (
    GenAIResponse,
    MockGenAIProvider,
    VertexGenAIProvider,
    _DecisionScoreBatchSchema,
    _DecisionScoreSchema,
    compute_semantic_unit_vector,
    cosine_similarity,
    reset_genai_provider,
    set_genai_provider,
    should_use_mock_provider,
)
from app.core.model_router import AgentRole, ModelRouter
from app.main import app
from app.schemas.inclusion_schemas import ParsedRfiCriteria
from app.services.a2ui_v1 import (
    A2UI_V1_STANDARD_CATALOG_ID,
    A2UI_V1_VERSION,
    compile_surface_to_v1_messages,
    sanitize_a2ui_url,
    validate_a2ui_v1_message,
)
from app.services.demo_script_agent import DemoScriptAgentService
from app.services.executive_review_agent import ExecutiveReviewAgentService
from app.services.rfi_architect_agent import RfiArchitectAgentService
from app.services.subagents.compliance_audit_agent import ComplianceAuditSubAgent
from app.services.subagents.criteria_extraction_agent import CriteriaExtractionSubAgent
from app.services.subagents.grounded_synthesis_agent import GroundedSynthesisSubAgent
from app.services.subagents.narrative_strategy_agent import NarrativeStrategySubAgent
from app.services.subagents.portfolio_mapping_agent import PortfolioMappingSubAgent
from app.services.subagents.vector_retrieval_agent import VectorRetrievalSubAgent


def test_model_router_standard_vs_long_ga_policy() -> None:
    """Verifies per-agent Gemini 4 tiering and Long-Term GA policy switching."""
    assert ModelRouter.resolve(AgentRole.CRITERIA_EXTRACTION, lifecycle_policy="standard").model_id == "gemini-4-neon"
    assert ModelRouter.resolve(AgentRole.CRITERIA_EXTRACTION, lifecycle_policy="standard").thinking_level == "HIGH"
    assert ModelRouter.resolve(AgentRole.CRITERIA_EXTRACTION, lifecycle_policy="long_ga_only").model_id == "gemini-4-argon"

    assert ModelRouter.resolve(AgentRole.EXECUTIVE_REVIEW, lifecycle_policy="standard").model_id == "gemini-4-carbon"
    assert ModelRouter.resolve(AgentRole.EXECUTIVE_REVIEW, lifecycle_policy="long_ga_only").model_id == "gemini-4-argon"

    assert ModelRouter.resolve(AgentRole.GROUNDED_SYNTHESIS, lifecycle_policy="standard", escalate=False).model_id == "gemini-4-hydrogen"
    assert ModelRouter.resolve(AgentRole.GROUNDED_SYNTHESIS, lifecycle_policy="standard", escalate=True).model_id == "gemini-4-neon"
    assert ModelRouter.resolve(AgentRole.GROUNDED_SYNTHESIS, lifecycle_policy="long_ga_only", escalate=True).model_id == "gemini-4-argon"

    assert ModelRouter.resolve(AgentRole.SME_ROUTING).model_id == "gemini-3.5-flash-lite"
    assert ModelRouter.resolve(AgentRole.VECTOR_RETRIEVAL).model_id == "gemini-embedding-2"
    assert ModelRouter.resolve(AgentRole.TIMELINE_WORKBACK).model_id == "deterministic"


def test_model_router_env_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MODEL_OVERRIDE_NARRATIVE_STRATEGY", "gemini-4-carbon")
    resolved = ModelRouter.resolve(AgentRole.NARRATIVE_STRATEGY)
    assert resolved.model_id == "gemini-4-carbon"
    assert resolved.lifecycle == "override"


class RecordingMockProvider(MockGenAIProvider):
    """Records every live provider call so tests prove sub-agents invoke the GenAI adapter."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    async def generate_text(self, role, prompt, **kwargs):
        res = await super().generate_text(role, prompt, **kwargs)
        self.calls.append(("generate_text", f"{res.role}:{res.model_id}"))
        return res

    async def generate_structured(self, role, prompt, response_schema, **kwargs):
        res = await super().generate_structured(role, prompt, response_schema, **kwargs)
        self.calls.append(("generate_structured", f"{res.role}:{res.model_id}"))
        return res

    async def embed_texts(self, texts, **kwargs):
        self.calls.append(("embed_texts", f"count={len(texts)}"))
        return await super().embed_texts(texts, **kwargs)

    async def evaluate_decisions(self, context_text, questions, **kwargs):
        res = await super().evaluate_decisions(context_text, questions, **kwargs)
        self.calls.append(("evaluate_decisions", f"count={len(questions)}"))
        return res


@pytest.mark.asyncio
async def test_all_core_subagents_invoke_genai_provider() -> None:
    """Proves sub-agents execute through ModelRouter + GenAIProvider rather than dead stubs."""
    recorder = RecordingMockProvider()
    set_genai_provider(recorder)
    try:
        # Phase 1B Criteria Extraction -> gemini-4-neon
        crit_res = await CriteriaExtractionSubAgent(genai_provider=recorder).extract_criteria(
            "Target GA cutoff: 2026-11-01. Minimum GAAP revenue $50M with 30% CAGR and 500 enterprise customers."
        )
        assert crit_res.status == "success"
        assert any("criteria_extraction:gemini-4-neon" in call[1] for call in recorder.calls)

        # Phase 2B Narrative Strategy -> gemini-4-neon (including custom non-CNAP/DevSecOps report!)
        strat = await NarrativeStrategySubAgent.generate_narrative_strategy_async(
            report_name="IDC MarketScape: Enterprise AI Agents 2027",
            genai_provider=recorder,
        )
        assert strat["firm"] == "IDC"
        assert strat["model_routing"]["model_id"] == "gemini-4-neon"
        assert any("narrative_strategy:gemini-4-neon" in call[1] for call in recorder.calls)

        # Phase 4B Vector Retrieval (gemini-embedding-2) + Grounded Synthesis auto-escalation -> gemini-4-neon
        vec_agent = VectorRetrievalSubAgent(genai_provider=recorder)
        vec_res = await vec_agent.execute_retrieval("How does enterprise IAM OIDC federation work?")
        assert vec_res.matched_chunks[0]["embedding_model"] == "gemini-embedding-2"
        assert "IAM" in vec_res.matched_chunks[0]["product_tag"]

        synth_agent = GroundedSynthesisSubAgent(genai_provider=recorder)
        await synth_agent.execute_synthesis(
            section_identifier="Q_LOW",
            question_text="Explain quantum satellite routing.",
            retrieved_chunks=[{"source_rfi_title": "Weak Match", "original_answer_text": "Partial match", "similarity_score": 0.42}],
        )
        assert synth_agent.last_escalated is True
        assert synth_agent.last_model_used == "gemini-4-neon"

        # Phase 4B Compliance Audit -> Decisions API + Neon escalation on flagged text
        audit_agent = ComplianceAuditSubAgent(genai_provider=recorder)
        flagged = await audit_agent.execute_audit("Capability is currently in public preview.")
        assert flagged.is_compliant is False
        assert audit_agent.last_model_used == "gemini-4-neon"

        # Phase 5 Demo Architect + Agentic Video QA
        demo_qa = await DemoScriptAgentService.audit_demo_video_async(
            "gs://analyst-demos/cnap_2026_final.mp4", expected_duration_cap_minutes=45, genai_provider=recorder
        )
        assert demo_qa["media_processing"] == "AGENTIC"
        assert demo_qa["model_id"] == "gemini-4-neon"

        # Phase 6 Executive Review -> gemini-4-carbon + real HMAC attestation digest (not static fake hash)
        dossier = await ExecutiveReviewAgentService.generate_governance_dossier_async(
            report_name="Gartner CNAP 2026",
            context_data={"attested_by": "vp-approver@google.com"},
            genai_provider=recorder,
        )
        assert dossier["model_routing"]["model_id"] == "gemini-4-carbon"
        assert dossier["attestation"]["state"] == "ATTESTED"
        assert dossier["attestation"]["digest"].startswith("hmac-sha256:")
        assert "8f9a2e1d7c4b0a3f" not in dossier["attestation"]["digest"]
    finally:
        reset_genai_provider()


@pytest.mark.asyncio
async def test_portfolio_mapping_honestly_flags_unmet_capabilities() -> None:
    """Ensures PortfolioMappingSubAgent does not falsely mark unrelated capabilities as Met."""
    mock_db = AsyncMock()
    mock_res = MagicMock()
    mock_res.scalars.return_value.all.return_value = []
    mock_db.execute.return_value = mock_res

    parsed = ParsedRfiCriteria(
        mandatory_features=[
            "Continuous integration via built-in build automation",
            "Zebra underwater origami pastry baking",
        ]
    )
    result = await PortfolioMappingSubAgent.map_portfolio(parsed, mock_db)
    statuses = {a["feature_description"]: a["status"] for a in result.capability_attributions}
    assert statuses["Continuous integration via built-in build automation"] == "Met"
    assert statuses["Zebra underwater origami pastry baking"] == "Unmet"
    assert result.mandatory_features_met_count == 1
    assert result.portfolio_ga_coverage_percentage == 50.0


def test_semantic_unit_vector_clustering_geometry() -> None:
    """Verifies offline 768-d semantic embeddings cluster related enterprise cloud concepts."""
    v_iam_q = compute_semantic_unit_vector("Enterprise IAM authentication via OIDC and SAML federation")
    v_iam_a = compute_semantic_unit_vector("Workload Identity Federation OIDC SAML authentication secrets")
    v_db = compute_semantic_unit_vector("Cloud SQL AlloyDB PostgreSQL lakehouse storage cache")
    assert len(v_iam_q) == 768
    assert cosine_similarity(v_iam_q, v_iam_a) > cosine_similarity(v_iam_q, v_db) + 0.30


def test_iap_jwt_strict_verification_hardening(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verifies production mode requires cryptographically verified IAP JWTs and blocks spoofed headers."""
    dummy_req = Request({"type": "http", "headers": []})
    monkeypatch.setattr(settings, "IAP_ENFORCE_VERIFICATION", True)

    # 1. Missing IAP JWT with spoofed X-User-Email MUST be rejected with 401
    with pytest.raises(HTTPException) as exc_info:
        get_current_user_email(
            request=dummy_req,
            x_goog_authenticated_user_email=None,
            x_user_email="spoofed-admin@google.com",
            x_goog_iap_jwt_assertion=None,
        )
    assert exc_info.value.status_code == 401

    # 2. Invalid/tampered JWT MUST be rejected with 401
    def failing_verifier(token: str, aud: str | None) -> dict:
        raise ValueError("Invalid JWT signature")

    set_iap_jwt_verifier(failing_verifier)
    try:
        with pytest.raises(HTTPException) as exc_bad:
            get_current_user_email(
                request=dummy_req,
                x_goog_authenticated_user_email=None,
                x_user_email=None,
                x_goog_iap_jwt_assertion="eyJ.tampered.sig",
            )
        assert exc_bad.value.status_code == 401

        # 3. Verified IAP JWT succeeds and returns verified email claim
        set_iap_jwt_verifier(lambda token, aud: {"email": "verified-lead@google.com", "aud": aud})
        resolved = get_current_user_email(
            request=dummy_req,
            x_goog_authenticated_user_email=None,
            x_user_email="spoofed@google.com",
            x_goog_iap_jwt_assertion="valid.signed.jwt",
        )
        assert resolved == "verified-lead@google.com"
    finally:
        set_iap_jwt_verifier(None)


def test_a2ui_v1_compiler_and_security_validator() -> None:
    """Validates A2UI 1.0 message generation, schema rules, and URL sanitization."""
    raw_legacy = """<a2ui-json>
    {
        "surfaceId": "phase2_card",
        "components": [
            {"id": "h1", "component": {"Text": {"text": {"literalString": "Strategy"}, "usageHint": "h2"}}},
            {"id": "t1", "component": {"Table": {"headers": ["Col"], "rows": [["Val"]]}}},
            {"id": "b1", "component": {"Button": {"label": "Run", "action": {"eventId": "assign_tasks", "exportUrl": "https://cloud.google.com"}}}}
        ]
    }
    </a2ui-json>"""

    messages = compile_surface_to_v1_messages(
        raw_legacy,
        context_data={"report_name": "Gartner CNAP 2026", "__proto__": {"evil": True}},
        phase=2,
    )
    assert len(messages) == 3
    assert messages[0]["version"] == A2UI_V1_VERSION
    assert messages[0]["createSurface"]["catalogId"] == A2UI_V1_STANDARD_CATALOG_ID
    assert messages[1]["updateComponents"]["components"][0]["id"] == "root"
    assert messages[1]["updateComponents"]["components"][0]["component"] == "Column"
    assert "__proto__" not in messages[2]["updateDataModel"]["value"]

    for msg in messages:
        ok, err = validate_a2ui_v1_message(msg)
        assert ok is True, f"Unexpected validation failure: {err}"

    # Verify dangerous URLs and invalid root Surface are rejected
    assert sanitize_a2ui_url("javascript:alert(1)") is None
    assert sanitize_a2ui_url("data:text/html,evil") is None
    assert sanitize_a2ui_url("https://cloud.google.com/vertex-ai") == "https://cloud.google.com/vertex-ai"

    bad_root_ok, _ = validate_a2ui_v1_message(
        {"version": "1.0", "updateComponents": {"surfaceId": "s1", "components": [{"id": "root", "component": "Surface"}]}}
    )
    assert bad_root_ok is False


@pytest.mark.asyncio
async def test_unified_a2ui_v1_a2a_and_model_router_endpoints() -> None:
    """Verifies unified Python endpoints serving Web, Flutter, and Go BFF over A2UI 1.0 + A2A."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        # 1. Model router endpoint (standard + long_ga_only)
        mr_std = await client.get("/api/v1/model-router")
        assert mr_std.status_code == 200
        assert mr_std.json()["phases"]["6"]["primary_model"] == "gemini-4-carbon"

        mr_lga = await client.get("/api/v1/model-router?policy=long_ga_only")
        assert mr_lga.status_code == 200
        assert mr_lga.json()["phases"]["6"]["primary_model"] == "gemini-4-argon"

        # 2. A2UI 1.0 standard catalog endpoint
        cat = await client.get("/api/v1/a2ui/v1/catalog")
        assert cat.status_code == 200
        assert cat.json()["version"] == "1.0"
        assert "Table" in cat.json()["components"]

        # 3. Native A2UI 1.0 userAction call
        action_res = await client.post(
            "/api/v1/a2ui/v1/action",
            json={
                "version": "1.0",
                "userAction": {
                    "name": "invoke_narrative_strategy",
                    "surfaceId": "phase2_card",
                    "sourceComponentId": "btn_narrative",
                    "context": {"report_name": "Gartner CNAP 2026"},
                },
            },
        )
        assert action_res.status_code == 200
        body = action_res.json()
        assert body["protocol_version"] == "1.0"
        assert len(body["a2ui_v1_messages"]) >= 2
        assert body["model_routing"]["primary_model"] == "gemini-4-neon"

        # 4. Unified A2A JSON-RPC endpoint
        a2a_res = await client.post(
            "/api/v1/a2a",
            json={
                "jsonrpc": "2.0",
                "id": "req-42",
                "method": "tasks/send",
                "params": {"action_id": "open_intake", "message": "Open intake", "context_data": {"report_name": "Gartner CNAP 2026"}},
            },
        )
        assert a2a_res.status_code == 200
        a2a_body = a2a_res.json()
        assert a2a_body["result"]["protocol_version"] == "1.0"
        assert len(a2a_body["result"]["a2ui_v1_messages"]) >= 2

        # 5. Agent card advertises A2UI/1.0 and modelRouter
        card_res = await client.get("/.well-known/agent.json")
        assert card_res.status_code == 200
        assert card_res.json()["a2uiVersion"] == "1.0"
        assert "A2UI/1.0" in card_res.json()["supportedProtocols"]


@pytest.mark.asyncio
async def test_a2a_endpoint_enforces_iap_auth_and_blocks_spoofing(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verifies POST /api/v1/a2a enforces IAP JWT verification in strict mode and ignores spoofed user_email."""
    monkeypatch.setattr(settings, "IAP_ENFORCE_VERIFICATION", True)
    set_iap_jwt_verifier(None)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        # Unauthenticated A2A call with spoofed params.user_email MUST be rejected with 401
        res_unauth = await client.post(
            "/api/v1/a2a",
            json={
                "jsonrpc": "2.0",
                "id": "spoof-1",
                "method": "tasks/send",
                "params": {"action_id": "open_intake", "user_email": "spoofed-vp@google.com"},
            },
        )
        assert res_unauth.status_code == 401

        # Verified IAP JWT succeeds even when request body attempts to spoof a different user_email
        set_iap_jwt_verifier(lambda token, aud: {"email": "verified-caller@google.com", "aud": aud})
        try:
            res_auth = await client.post(
                "/api/v1/a2a",
                headers={"x-goog-iap-jwt-assertion": "valid.signed.jwt"},
                json={
                    "jsonrpc": "2.0",
                    "id": "auth-1",
                    "method": "tasks/send",
                    "params": {"action_id": "open_intake", "user_email": "spoofed-vp@google.com"},
                },
            )
            assert res_auth.status_code == 200
            assert res_auth.json()["result"]["protocol_version"] == "1.0"
        finally:
            set_iap_jwt_verifier(None)


def test_production_defaults_disable_mocks_and_guard_attestation_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verifies production mode never silently enables mocks or signs attestations with the default key."""
    monkeypatch.delenv("GENAI_MOCK_MODE", raising=False)
    monkeypatch.setattr(settings, "GENAI_MOCK_MODE", None)
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    assert should_use_mock_provider() is False

    monkeypatch.setattr(settings, "SECURITY_SECRET_KEY", "super-secret-local-key-change-in-prod")
    with pytest.raises(RuntimeError, match="SECURITY_SECRET_KEY"):
        ExecutiveReviewAgentService.compute_attestation_digest(
            signer_identity="vp@google.com",
            report_scope="Gartner CNAP 2026",
            timestamp="2026-12-10 17:00 UTC",
            payload={"risk_assessment_matrix": [], "deficit_waiver_dossier": {}},
        )

    # With a real key, mutating any risk matrix finding must invalidate the HMAC digest
    monkeypatch.setattr(settings, "SECURITY_SECRET_KEY", "prod-secret-manager-key-32-bytes!!")
    payload_a = {
        "risk_assessment_matrix": [{"checkpoint": "Pricing", "outcome": "VERIFIED & APPROVED"}],
        "deficit_waiver_dossier": {"target_offering": "Cloud Run", "waiver_rationale": "Standard GA"},
    }
    payload_b = {
        "risk_assessment_matrix": [{"checkpoint": "Pricing", "outcome": "REJECTED"}],
        "deficit_waiver_dossier": {"target_offering": "Cloud Run", "waiver_rationale": "Standard GA"},
    }
    digest_a = ExecutiveReviewAgentService.compute_attestation_digest(
        signer_identity="vp@google.com", report_scope="Gartner CNAP 2026", timestamp="2026-12-10 17:00 UTC", payload=payload_a
    )
    digest_b = ExecutiveReviewAgentService.compute_attestation_digest(
        signer_identity="vp@google.com", report_scope="Gartner CNAP 2026", timestamp="2026-12-10 17:00 UTC", payload=payload_b
    )
    assert digest_a != digest_b


@pytest.mark.asyncio
async def test_vertex_provider_evaluate_decisions_uses_live_structured_generation(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensures VertexGenAIProvider.evaluate_decisions invokes generate_structured rather than MockGenAIProvider."""
    provider = VertexGenAIProvider(project="test-proj", location="global")
    captured: list[str] = []

    async def fake_generate_structured(role, prompt, response_schema, **kwargs):
        captured.append(str(kwargs.get("explicit_model_override")))
        batch = _DecisionScoreBatchSchema(
            decisions=[
                _DecisionScoreSchema(
                    question_id="q_live",
                    label="COMPLIANT",
                    probability=0.98,
                    passed=True,
                    rationale="Verified via structured Vertex classifier.",
                )
            ]
        )
        return GenAIResponse(
            text=batch.model_dump_json(),
            parsed=batch,
            model_id=str(kwargs.get("explicit_model_override")),
            role=str(role),
            provider="vertex_genai",
        )

    monkeypatch.setattr(provider, "generate_structured", fake_generate_structured)
    scores = await provider.evaluate_decisions(
        "Standard GA Cloud Run offering.",
        [{"id": "q_live", "kind": "compliance_term", "terms": ["preview"]}],
    )
    assert len(scores) == 1
    assert scores[0].question_id == "q_live"
    assert scores[0].passed is True
    assert scores[0].model_id == "gemini-3.5-flash-lite"
    assert captured == ["gemini-3.5-flash-lite"]
