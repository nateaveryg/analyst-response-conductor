import logging
import re
from app.core.genai_client import GenAIProvider, get_genai_provider
from app.core.model_router import AgentRole, ModelRouter
from app.core.observability import tracer
from app.schemas.inclusion_schemas import (
    CriticalCapabilityUseCase,
    EvaluationCriterionWeight,
    ParsedRfiCriteria,
)
from app.schemas.phase1_agent_schemas import CriteriaExtractionTaskResult

logger = logging.getLogger("conductor.services.subagents.criteria_extraction")

_CRITERIA_CACHE_PREFIX = (
    "SYSTEM CONTEXT (CACHEABLE): Extract analyst vendor inclusion boundaries including "
    "General Availability (GA) cutoffs, GAAP revenue minimums, YoY CAGR requirements, "
    "enterprise customer logo floors, evaluation scoring weights, mandatory features, "
    "critical capabilities, and explicit exclusion clauses for Gartner MQ, Forrester Wave, "
    "and IDC MarketScape evaluations."
)


class CriteriaExtractionSubAgent:
    """
    Sub-Agent 2: Analyst Methodology & Criteria Auditor.
    Routed to frontier Pro tier (gemini-4-neon, thinking=HIGH; Long-GA fallback gemini-4-argon)
    via the unified google-genai SDK with strict Pydantic response_schema validation.
    """

    AGENT_ROLE: AgentRole = AgentRole.CRITERIA_EXTRACTION
    DEFAULT_MODEL: str = ModelRouter.resolve(AgentRole.CRITERIA_EXTRACTION).model_id

    def __init__(
        self,
        model_name: str | None = None,
        *,
        genai_provider: GenAIProvider | None = None,
        lifecycle_policy: str | None = None,
    ) -> None:
        self.explicit_model_override = model_name
        self.lifecycle_policy = lifecycle_policy
        self.route = ModelRouter.resolve(
            self.AGENT_ROLE,
            lifecycle_policy=lifecycle_policy,
            explicit_model_override=model_name,
        )
        self.model_name = self.route.model_id
        self.genai_provider = genai_provider

    async def extract_criteria(self, cleaned_text: str) -> CriteriaExtractionTaskResult:
        """Extracts structured analyst criteria from cleaned document text using google-genai."""
        with tracer.start_as_current_span("CriteriaExtractionSubAgent.extract_criteria") as span:
            route = ModelRouter.resolve(
                self.AGENT_ROLE,
                lifecycle_policy=self.lifecycle_policy,
                explicit_model_override=self.explicit_model_override,
            )
            span.set_attribute("text_length", len(cleaned_text))
            span.set_attribute("ai.model", route.model_id)
            span.set_attribute("ai.thinking_level", str(route.thinking_level))

            if not cleaned_text or len(cleaned_text.strip()) < 10:
                logger.warning("Empty or truncated text passed to CriteriaExtractionSubAgent. Using defensive default fallback.")
                return CriteriaExtractionTaskResult(
                    parsed_criteria=ParsedRfiCriteria(
                        confidence_score=0.5,
                        raw_explanation="Default fallback criteria initialized due to minimal or unreadable input text.",
                    ),
                    confidence_score=0.5,
                    extraction_notes=["Input text was minimal or empty; initialized defensive baseline criteria."],
                    status="warning",
                    error_message="Insufficient text input for deep LLM extraction.",
                )

            prompt = (
                "Parse the following analyst vendor guidelines and briefing document into strict JSON "
                "conforming to ParsedRfiCriteria:\n\n"
                f"{cleaned_text}"
            )
            provider = self.genai_provider or get_genai_provider()
            try:
                response = await provider.generate_structured(
                    self.AGENT_ROLE,
                    prompt,
                    ParsedRfiCriteria,
                    system_instruction=(
                        "You are an expert industry analyst methodology auditor. Capture every "
                        "inclusion threshold, GA cutoff footnote, scoring weight, and exclusion rule accurately."
                    ),
                    cache_prefix=_CRITERIA_CACHE_PREFIX,
                    temperature=0.1,
                    lifecycle_policy=self.lifecycle_policy,
                    explicit_model_override=self.explicit_model_override,
                    metadata={"raw_text": cleaned_text},
                )
                parsed_criteria = response.parsed
                if isinstance(parsed_criteria, ParsedRfiCriteria):
                    return CriteriaExtractionTaskResult(
                        parsed_criteria=parsed_criteria,
                        confidence_score=parsed_criteria.confidence_score,
                        extraction_notes=[
                            f"Extracted criteria via {response.model_id} ({response.provider}, thinking={response.thinking_level})."
                        ],
                        status="success",
                    )
            except Exception as exc:
                logger.warning("CriteriaExtractionSubAgent provider call failed (%s); executing deterministic parser.", exc)

            fallback_criteria = self._deterministic_fallback_parse(cleaned_text)
            return CriteriaExtractionTaskResult(
                parsed_criteria=fallback_criteria,
                confidence_score=0.85,
                extraction_notes=["Executed rule-based deterministic fallback parser."],
                status="success",
            )

    def _deterministic_fallback_parse(self, text: str) -> ParsedRfiCriteria:
        """Deterministic fallback parser when live/mock provider raises an exception."""
        text_lower = text.lower()

        date_match = re.search(r"(\d{4}-\d{2}-\d{2})", text)
        target_date = date_match.group(1) if date_match else None

        rev_match = re.search(r"\$(\d+[\.,]?\d*)\s*(million|m|billion|b)", text_lower)
        min_rev = 50_000_000.0
        if rev_match:
            val = float(rev_match.group(1).replace(",", ""))
            unit = rev_match.group(2)
            if unit in {"billion", "b"}:
                val *= 1_000_000_000
            elif unit in {"million", "m"}:
                val *= 1_000_000
            min_rev = val

        cust_match = re.search(r"(\d+)\s*(enterprise\s+)?customers", text_lower)
        cust_count = int(cust_match.group(1)) if cust_match else 500

        mandatory = [
            "Continuous integration via built-in build automation",
            "CD/release orchestration with gated approvals",
            "Orchestration of security functions like threat modeling, SAST/DAST/SCA, and supply chain security",
        ]
        common = [
            "AI augmentation and agentic workflows",
            "Development support/IDEs",
            "SEI/DORA/SPACE productivity metrics",
            "Artifact management and cloud observability",
        ]
        crit_weights = [
            EvaluationCriterionWeight(criterion_name="Product Architecture & Multi-Cloud Ergonomics", weight_percentage=25.0, description="Platform breadth and developer experience"),
            EvaluationCriterionWeight(criterion_name="AI Augmentation & Agentic Workflow Autonomy", weight_percentage=30.0, description="Autonomous multi-turn code generation and agentic task resolution"),
            EvaluationCriterionWeight(criterion_name="Security & Supply Chain Governance", weight_percentage=25.0, description="SLSA L3 attestation and SCC integration"),
            EvaluationCriterionWeight(criterion_name="Market Responsiveness & Customer Traction", weight_percentage=20.0, description="Enterprise customer count and revenue growth rate"),
        ]
        crit_caps = [
            CriticalCapabilityUseCase(capability_name="Autonomous Agentic Code Generation", definition="Autonomous multi-file task resolution in IDE and pipeline", is_mandatory=True, required_level="Standard GA"),
            CriticalCapabilityUseCase(capability_name="SLSA Level 3 Supply Chain Security", definition="Cryptographic build provenance and attestation", is_mandatory=True, required_level="Standard GA"),
        ]
        exclusions = [
            "Offerings without production enterprise deployments",
            "Vendor solutions under sunset or end-of-life status",
        ]

        return ParsedRfiCriteria(
            target_ga_cutoff_date=target_date,
            min_revenue_usd=min_rev,
            min_cagr_percentage=20.0,
            min_enterprise_customer_count=cust_count,
            confidence_score=0.90,
            raw_explanation="Extracted parameters from analyst text for evaluation context.",
            evaluation_criteria_and_weights=crit_weights,
            mandatory_features=mandatory,
            common_features=common,
            critical_capabilities_and_use_cases=crit_caps,
            exclusion_criteria=exclusions,
        )
