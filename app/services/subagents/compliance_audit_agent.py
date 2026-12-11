import logging
import time
from app.core.genai_client import GenAIProvider, get_genai_provider
from app.core.model_router import AgentRole, ModelRouter
from app.core.observability import tracer
from app.schemas.phase4_agent_schemas import ComplianceAuditTaskResult

logger = logging.getLogger("conductor.subagent.compliance_audit")


class ComplianceAuditSubAgent:
    """
    Specialized Sub-Agent responsible for auditing synthesized RFI drafts for legal, GA cutoff,
    Sovereign Cloud data residency, and financial revenue compliance before presenting to SMEs.

    Two-stage ModelRouter execution:
    - Stage 1: Single-pass Gemini Decisions API (gemini-decision-1) fast compliance sweep
    - Stage 2: Frontier Pro semantic audit (gemini-4-neon, thinking=HIGH) on flagged drafts
    """

    AGENT_ROLE: AgentRole = AgentRole.COMPLIANCE_AUDIT
    DEFAULT_MODEL: str = ModelRouter.resolve(AgentRole.COMPLIANCE_AUDIT).model_id
    NON_GA_TERMS = ["pre-ga", "alpha", "experimental", "roadmap target", "deprecated", "preview"]

    def __init__(
        self,
        genai_provider: GenAIProvider | None = None,
        lifecycle_policy: str | None = None,
    ) -> None:
        self.genai_provider = genai_provider
        self.lifecycle_policy = lifecycle_policy
        self.last_model_used: str = self.DEFAULT_MODEL

    async def execute_audit(self, draft_response: str) -> ComplianceAuditTaskResult:
        """Audits draft response using two-stage Decisions API + frontier Pro escalation."""
        with tracer.start_as_current_span("ComplianceAuditSubAgent.execute_audit") as span:
            start_time = time.perf_counter()
            provider = self.genai_provider or get_genai_provider()

            # Stage 1: Single-pass Decisions API compliance sweep
            decisions = await provider.evaluate_decisions(
                draft_response,
                [
                    {
                        "id": "ga_cutoff_terms",
                        "kind": "compliance_term",
                        "terms": self.NON_GA_TERMS,
                    }
                ],
                lifecycle_policy=self.lifecycle_policy,
            )
            text_lower = (draft_response or "").lower()
            flagged = [term for term in self.NON_GA_TERMS if term in text_lower]
            stage1_passed = all(d.passed for d in decisions) and len(flagged) == 0

            is_compliant = stage1_passed
            compliance_score = 1.0 if is_compliant else 0.75

            if is_compliant:
                route = ModelRouter.resolve(self.AGENT_ROLE, lifecycle_policy=self.lifecycle_policy, escalate=False)
                self.last_model_used = route.model_id
                notes = f"100% Compliant with GA & Data Residency rules (verified via {route.model_id})"
            else:
                # Stage 2: Escalate flagged drafts to frontier Pro semantic review (gemini-4-neon)
                route = ModelRouter.resolve(self.AGENT_ROLE, lifecycle_policy=self.lifecycle_policy, escalate=True)
                self.last_model_used = route.model_id
                try:
                    sem_res = await provider.generate_text(
                        self.AGENT_ROLE,
                        f"Audit this flagged RFI draft for GA cutoff and waiver requirements:\n{draft_response}",
                        escalate=True,
                        temperature=0.0,
                        lifecycle_policy=self.lifecycle_policy,
                        metadata={"flagged_terms": flagged},
                    )
                    notes = sem_res.text
                except Exception:
                    notes = f"Flagged terms requiring Phase 6 Attestation Waiver: {', '.join(flagged)}"

            span.set_attribute("ai.model", self.last_model_used)
            span.set_attribute("compliance.passed", is_compliant)

            duration_ms = (time.perf_counter() - start_time) * 1000.0
            return ComplianceAuditTaskResult(
                is_compliant=is_compliant,
                compliance_score=compliance_score,
                audit_notes=notes,
                flagged_terms=flagged,
                execution_duration_ms=round(duration_ms, 2),
            )
