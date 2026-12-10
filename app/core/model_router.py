"""Centralized per-agent Gemini model router for Analyst Response Agent (ARA).

Maps each specialized sub-agent across Phases 1 through 7 to the optimal
December 2026 Gemini model tier, thinking level, lifecycle posture, and
escalation policy. Supports runtime environment overrides and a strict
`long_ga_only` compliance mode (anchoring on `gemini-4-argon` and
`gemini-3.5-flash-lite` for 12-month Long-Term GA and 0-day ZDR).
"""

from __future__ import annotations

import os
from dataclasses import asdict, dataclass
from enum import Enum
from typing import Any

from app.core.config import settings


class AgentRole(str, Enum):
    """Canonical sub-agent identifiers across the 7-phase analyst workflow."""

    RFI_DOCUMENT_PARSER = "rfi_document_parser"
    CRITERIA_EXTRACTION = "criteria_extraction"
    PORTFOLIO_MAPPING = "portfolio_mapping"
    GOVERNANCE_GO_NO_GO = "governance_go_no_go"
    SME_ROUTING = "sme_routing"
    NARRATIVE_STRATEGY = "narrative_strategy"
    CHARTER_SYNTHESIS = "charter_synthesis"
    TIMELINE_WORKBACK = "timeline_workback"
    WORKBOOK_CLASSIFIER = "workbook_classifier"
    VECTOR_RETRIEVAL = "vector_retrieval"
    GROUNDED_SYNTHESIS = "grounded_synthesis"
    COMPLIANCE_AUDIT = "compliance_audit"
    DEMO_SCRIPT_ARCHITECT = "demo_script_architect"
    EXECUTIVE_REVIEW = "executive_review"
    ORCHESTRATOR_CHAT = "orchestrator_chat"


@dataclass(frozen=True)
class ModelRouteSpec:
    """Static routing blueprint for a single sub-agent role."""

    role: AgentRole
    phase: int
    display_name: str
    model_id: str
    long_ga_model_id: str
    tier: str
    thinking_level: str | None
    lifecycle: str
    deferred_tier_eligible: bool = False
    implicit_cache_prefix: bool = False
    escalation_model_id: str | None = None
    escalation_long_ga_model_id: str | None = None
    escalation_thinking_level: str | None = None
    escalation_confidence_threshold: float | None = None
    media_processing: str | None = None
    rationale: str = ""


@dataclass(frozen=True)
class ResolvedModelRoute:
    """Concrete model routing decision resolved at runtime."""

    role: str
    phase: int
    display_name: str
    model_id: str
    tier: str
    thinking_level: str | None
    lifecycle: str
    lifecycle_policy: str
    escalated: bool
    deferred_tier_eligible: bool
    implicit_cache_prefix: bool
    media_processing: str | None
    rationale: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


MODEL_ROUTES: dict[AgentRole, ModelRouteSpec] = {
    AgentRole.RFI_DOCUMENT_PARSER: ModelRouteSpec(
        role=AgentRole.RFI_DOCUMENT_PARSER,
        phase=1,
        display_name="RFI Document Parser Sub-Agent",
        model_id="gemini-4-hydrogen",
        long_ga_model_id="gemini-3.5-flash-lite",
        tier="workhorse",
        thinking_level="LOW",
        lifecycle="short_ga",
        implicit_cache_prefix=True,
        rationale="Fast multimodal parsing over dense PDF welcome packets and embedded tables.",
    ),
    AgentRole.CRITERIA_EXTRACTION: ModelRouteSpec(
        role=AgentRole.CRITERIA_EXTRACTION,
        phase=1,
        display_name="Criteria Extraction Sub-Agent",
        model_id="gemini-4-neon",
        long_ga_model_id="gemini-4-argon",
        tier="frontier_pro",
        thinking_level="HIGH",
        lifecycle="short_ga",
        implicit_cache_prefix=True,
        rationale="High-stakes extraction of GA cutoffs, revenue floors, and exclusion footnotes.",
    ),
    AgentRole.PORTFOLIO_MAPPING: ModelRouteSpec(
        role=AgentRole.PORTFOLIO_MAPPING,
        phase=1,
        display_name="Portfolio Mapping Sub-Agent",
        model_id="gemini-4-neon",
        long_ga_model_id="gemini-4-argon",
        tier="frontier_pro",
        thinking_level="MEDIUM",
        lifecycle="short_ga",
        implicit_cache_prefix=True,
        rationale="Semantic multi-SKU capability attribution across umbrella GA Google Cloud offerings.",
    ),
    AgentRole.GOVERNANCE_GO_NO_GO: ModelRouteSpec(
        role=AgentRole.GOVERNANCE_GO_NO_GO,
        phase=1,
        display_name="Governance Go/No-Go Sub-Agent",
        model_id="gemini-4-neon",
        long_ga_model_id="gemini-4-argon",
        tier="frontier_pro",
        thinking_level="HIGH",
        lifecycle="short_ga",
        rationale="Pairs deterministic threshold math with frontier risk and waiver trade-off synthesis.",
    ),
    AgentRole.SME_ROUTING: ModelRouteSpec(
        role=AgentRole.SME_ROUTING,
        phase=2,
        display_name="SME Routing Engine",
        model_id="gemini-3.5-flash-lite",
        long_ga_model_id="gemini-3.5-flash-lite",
        tier="fast",
        thinking_level="MINIMAL",
        lifecycle="long_ga",
        escalation_model_id="gemini-decision-1",
        escalation_long_ga_model_id="gemini-3.5-flash-lite",
        rationale="Sub-second closed-set routing across 100-300 RFI questions with calibrated confidence.",
    ),
    AgentRole.NARRATIVE_STRATEGY: ModelRouteSpec(
        role=AgentRole.NARRATIVE_STRATEGY,
        phase=2,
        display_name="AR Narrative Strategy Sub-Agent",
        model_id="gemini-4-neon",
        long_ga_model_id="gemini-4-argon",
        tier="frontier_pro",
        thinking_level="HIGH",
        lifecycle="short_ga",
        implicit_cache_prefix=True,
        rationale="High-judgment competitive positioning, caution rebuttals, and Leader framing.",
    ),
    AgentRole.CHARTER_SYNTHESIS: ModelRouteSpec(
        role=AgentRole.CHARTER_SYNTHESIS,
        phase=3,
        display_name="Kickoff Charter Synthesis Sub-Agent",
        model_id="gemini-4-hydrogen",
        long_ga_model_id="gemini-3.5-flash-lite",
        tier="workhorse",
        thinking_level="MEDIUM",
        lifecycle="short_ga",
        rationale="Crisp executive kickoff charters and alignment summaries built from Phase 1-2 outputs.",
    ),
    AgentRole.TIMELINE_WORKBACK: ModelRouteSpec(
        role=AgentRole.TIMELINE_WORKBACK,
        phase=3,
        display_name="Timeline Workback Engine",
        model_id="deterministic",
        long_ga_model_id="deterministic",
        tier="deterministic",
        thinking_level=None,
        lifecycle="deterministic",
        escalation_model_id="gemini-3.5-flash-lite",
        escalation_long_ga_model_id="gemini-3.5-flash-lite",
        escalation_thinking_level="MINIMAL",
        rationale="Exact backward calendar arithmetic in code; optional Flash-Lite for email blackout parsing.",
    ),
    AgentRole.WORKBOOK_CLASSIFIER: ModelRouteSpec(
        role=AgentRole.WORKBOOK_CLASSIFIER,
        phase=4,
        display_name="Multi-Tab Workbook Classifier",
        model_id="gemini-3.5-flash-lite",
        long_ga_model_id="gemini-3.5-flash-lite",
        tier="fast",
        thinking_level="MINIMAL",
        lifecycle="long_ga",
        rationale="Low-cost structural detection of instruction tabs, question columns, and scoring weights.",
    ),
    AgentRole.VECTOR_RETRIEVAL: ModelRouteSpec(
        role=AgentRole.VECTOR_RETRIEVAL,
        phase=4,
        display_name="Vector Retrieval Sub-Agent",
        model_id="gemini-embedding-2",
        long_ga_model_id="gemini-embedding-2",
        tier="embedding",
        thinking_level=None,
        lifecycle="long_ga",
        rationale="Multimodal Matryoshka 768-d embeddings over historical RFI Q&As, PDFs, and slides.",
    ),
    AgentRole.GROUNDED_SYNTHESIS: ModelRouteSpec(
        role=AgentRole.GROUNDED_SYNTHESIS,
        phase=4,
        display_name="Grounded Synthesis Sub-Agent",
        model_id="gemini-4-hydrogen",
        long_ga_model_id="gemini-3.5-flash-lite",
        tier="workhorse",
        thinking_level="MEDIUM",
        lifecycle="short_ga",
        deferred_tier_eligible=True,
        implicit_cache_prefix=True,
        escalation_model_id="gemini-4-neon",
        escalation_long_ga_model_id="gemini-4-argon",
        escalation_thinking_level="HIGH",
        escalation_confidence_threshold=0.85,
        rationale="Bulk drafting on Hydrogen (95% cache + Deferred Tier); auto-escalates low-confidence or high-weight items to Neon.",
    ),
    AgentRole.COMPLIANCE_AUDIT: ModelRouteSpec(
        role=AgentRole.COMPLIANCE_AUDIT,
        phase=4,
        display_name="Compliance Audit Sub-Agent",
        model_id="gemini-decision-1",
        long_ga_model_id="gemini-3.5-flash-lite",
        tier="decisions",
        thinking_level=None,
        lifecycle="preview",
        escalation_model_id="gemini-4-neon",
        escalation_long_ga_model_id="gemini-4-argon",
        escalation_thinking_level="HIGH",
        escalation_confidence_threshold=0.90,
        rationale="Fast single-pass Decisions API compliance sweep followed by Neon semantic verification on flagged drafts.",
    ),
    AgentRole.DEMO_SCRIPT_ARCHITECT: ModelRouteSpec(
        role=AgentRole.DEMO_SCRIPT_ARCHITECT,
        phase=5,
        display_name="AI Demo Script Architect Sub-Agent",
        model_id="gemini-4-neon",
        long_ga_model_id="gemini-4-argon",
        tier="frontier_pro",
        thinking_level="HIGH",
        lifecycle="short_ga",
        implicit_cache_prefix=True,
        media_processing="AGENTIC",
        rationale="Nuanced storyboard psychology plus Agentic Video Processing QA over recorded demo videos.",
    ),
    AgentRole.EXECUTIVE_REVIEW: ModelRouteSpec(
        role=AgentRole.EXECUTIVE_REVIEW,
        phase=6,
        display_name="VP/GM Executive Governance Sub-Agent",
        model_id="gemini-4-carbon",
        long_ga_model_id="gemini-4-argon",
        tier="peak_audit",
        thinking_level="HIGH",
        lifecycle="short_ga",
        implicit_cache_prefix=True,
        rationale="Peak cross-document red-team honesty (Carbon) or 12-month Long-GA/0-day ZDR compliance (Argon).",
    ),
    AgentRole.ORCHESTRATOR_CHAT: ModelRouteSpec(
        role=AgentRole.ORCHESTRATOR_CHAT,
        phase=7,
        display_name="Conductor Conversational Orchestrator",
        model_id="gemini-4-hydrogen",
        long_ga_model_id="gemini-3.5-flash-lite",
        tier="workhorse",
        thinking_level="LOW",
        lifecycle="short_ga",
        implicit_cache_prefix=True,
        rationale="Responsive interactive portal chat, publication packaging, and cross-phase coordination.",
    ),
}


class ModelRouter:
    """Resolves per-agent model selection, thinking levels, and escalation paths."""

    @classmethod
    def get_lifecycle_policy(cls, policy_override: str | None = None) -> str:
        raw = (policy_override or os.environ.get("MODEL_LIFECYCLE_POLICY") or settings.MODEL_LIFECYCLE_POLICY or "standard").strip().lower()
        return "long_ga_only" if raw in {"long_ga_only", "long_ga", "regulated"} else "standard"

    @classmethod
    def resolve(
        cls,
        role: AgentRole | str,
        *,
        lifecycle_policy: str | None = None,
        escalate: bool = False,
        explicit_model_override: str | None = None,
    ) -> ResolvedModelRoute:
        role_enum = role if isinstance(role, AgentRole) else AgentRole(role)
        spec = MODEL_ROUTES[role_enum]
        policy = cls.get_lifecycle_policy(lifecycle_policy)

        env_key = f"MODEL_OVERRIDE_{role_enum.value.upper()}"
        env_override = os.environ.get(env_key, "").strip() or None

        if explicit_model_override:
            chosen_model = explicit_model_override
            chosen_thinking = spec.escalation_thinking_level if escalate else spec.thinking_level
            chosen_lifecycle = "override"
        elif env_override:
            chosen_model = env_override
            chosen_thinking = spec.escalation_thinking_level if escalate else spec.thinking_level
            chosen_lifecycle = "override"
        elif escalate and spec.escalation_model_id:
            if policy == "long_ga_only":
                chosen_model = spec.escalation_long_ga_model_id or spec.long_ga_model_id
                chosen_lifecycle = "long_ga"
            else:
                chosen_model = spec.escalation_model_id
                chosen_lifecycle = "short_ga" if chosen_model.startswith("gemini-4-") else "preview"
            chosen_thinking = spec.escalation_thinking_level or spec.thinking_level
        else:
            if policy == "long_ga_only":
                chosen_model = spec.long_ga_model_id
                chosen_lifecycle = "deterministic" if chosen_model == "deterministic" else "long_ga"
            else:
                chosen_model = spec.model_id
                chosen_lifecycle = spec.lifecycle
            chosen_thinking = spec.thinking_level

        return ResolvedModelRoute(
            role=role_enum.value,
            phase=spec.phase,
            display_name=spec.display_name,
            model_id=chosen_model,
            tier=spec.tier if not escalate else "frontier_pro",
            thinking_level=chosen_thinking,
            lifecycle=chosen_lifecycle,
            lifecycle_policy=policy,
            escalated=escalate,
            deferred_tier_eligible=spec.deferred_tier_eligible,
            implicit_cache_prefix=spec.implicit_cache_prefix,
            media_processing=spec.media_processing,
            rationale=spec.rationale,
        )

    @classmethod
    def list_all_routes(cls, lifecycle_policy: str | None = None) -> list[dict[str, Any]]:
        return [
            cls.resolve(role, lifecycle_policy=lifecycle_policy).to_dict()
            for role in AgentRole
        ]

    @classmethod
    def get_phase_summary(cls, phase: int, lifecycle_policy: str | None = None) -> dict[str, Any]:
        clamped = max(1, min(7, int(phase)))
        routes = [
            cls.resolve(role, lifecycle_policy=lifecycle_policy)
            for role, spec in MODEL_ROUTES.items()
            if spec.phase == clamped
        ]
        primary = routes[0] if routes else cls.resolve(AgentRole.ORCHESTRATOR_CHAT, lifecycle_policy=lifecycle_policy)
        # Prefer the highest-capability frontier/workhorse model as the headline badge for the phase
        priority_order = {"peak_audit": 0, "frontier_pro": 1, "workhorse": 2, "decisions": 3, "fast": 4, "embedding": 5, "deterministic": 6}
        ranked = sorted(routes, key=lambda r: priority_order.get(r.tier, 9))
        headline = ranked[0] if ranked else primary
        return {
            "phase": clamped,
            "lifecycle_policy": cls.get_lifecycle_policy(lifecycle_policy),
            "primary_model": headline.model_id,
            "primary_tier": headline.tier,
            "primary_thinking_level": headline.thinking_level,
            "routes": [r.to_dict() for r in routes],
        }
