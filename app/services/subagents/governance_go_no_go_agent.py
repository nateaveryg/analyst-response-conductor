import datetime
import logging
from app.core.genai_client import GenAIProvider, get_genai_provider
from app.core.model_router import AgentRole, ModelRouter
from app.core.observability import tracer
from app.schemas.inclusion_schemas import ParsedRfiCriteria
from app.schemas.phase1_agent_schemas import GoNoGoDecisionTaskResult, PortfolioMappingTaskResult

logger = logging.getLogger("conductor.services.subagents.governance_go_no_go")


class GovernanceGoNoGoSubAgent:
    """
    Sub-Agent 4: Executive Decision & Deficit Gap Engine.
    Hybrid design: executes exact financial, customer, and GA cutoff arithmetic
    deterministically in Python, then delegates executive risk/waiver rationale
    synthesis to ModelRouter frontier Pro tier (gemini-4-neon, thinking=HIGH).
    """

    AGENT_ROLE: AgentRole = AgentRole.GOVERNANCE_GO_NO_GO
    DEFAULT_MODEL: str = ModelRouter.resolve(AgentRole.GOVERNANCE_GO_NO_GO).model_id

    @classmethod
    async def evaluate_decision(
        cls,
        parsed_criteria: ParsedRfiCriteria,
        mapping_result: PortfolioMappingTaskResult,
        *,
        genai_provider: GenAIProvider | None = None,
        lifecycle_policy: str | None = None,
    ) -> GoNoGoDecisionTaskResult:
        """Runs deterministic boundary audit and synthesizes strategic Go/No-Go rationale."""
        with tracer.start_as_current_span("GovernanceGoNoGoSubAgent.evaluate_decision") as span:
            route = ModelRouter.resolve(cls.AGENT_ROLE, lifecycle_policy=lifecycle_policy)
            span.set_attribute("ai.model", route.model_id)
            logger.info(
                "GovernanceGoNoGoSubAgent running deterministic audit + %s synthesis...",
                route.model_id,
            )

            # 1. Deterministic Financial Compliance Check (never delegate exact math to an LLM)
            total_revenue = sum(float(p.get("revenue", 0.0) or 0.0) for p in mapping_result.matched_products)
            min_revenue_req = float(parsed_criteria.min_revenue_usd or 0.0)
            financial_met = not (min_revenue_req > 0 and total_revenue < min_revenue_req)

            # 2. Deterministic GA Cutoff & Preview Waiver Detection
            ga_cutoff_met = True
            deficit_waivers: list[str] = []
            cutoff_dt: datetime.date | None = None

            if parsed_criteria.target_ga_cutoff_date:
                if isinstance(parsed_criteria.target_ga_cutoff_date, datetime.date):
                    cutoff_dt = parsed_criteria.target_ga_cutoff_date
                else:
                    try:
                        cutoff_dt = datetime.datetime.strptime(
                            str(parsed_criteria.target_ga_cutoff_date)[:10], "%Y-%m-%d"
                        ).date()
                    except ValueError:
                        cutoff_dt = None

            # Inspect matched products for preview/pre-GA offerings
            for prod in mapping_result.matched_products:
                pname = str(prod.get("name", ""))
                pstatus = str(prod.get("status", "")).lower()
                if "preview" in pname.lower() or "pre-ga" in pname.lower() or "preview" in pstatus:
                    deficit_waivers.append(f"{pname} (Public Preview – Deficit Attestation Waiver Required)")

            # Flag retroactive cutoff alignment waivers when the analyst cutoff precedes today
            if cutoff_dt and cutoff_dt < datetime.date.today() and not deficit_waivers:
                deficit_waivers.append(
                    f"Retroactive GA Cutoff Attestation ({cutoff_dt.isoformat()}) – Verify preview roadmap modules are isolated to Stage 2 Innovation Demo"
                )

            # 3. Deterministic Strategic Recommendation
            recommendation = "Proceed_With_Participation"
            risk_level = "Low"
            if not financial_met:
                recommendation = "Conditional_Participation"
                risk_level = "Medium"
            elif mapping_result.portfolio_ga_coverage_percentage < 70.0:
                recommendation = "Do_Not_Participate"
                risk_level = "High"
            elif deficit_waivers:
                risk_level = "Low-Medium"

            # 4. Frontier Pro Synthesis of Executive Risk & Waiver Justification
            provider = genai_provider or get_genai_provider()
            prompt = (
                f"Synthesize a concise executive Go/No-Go justification.\n"
                f"Recommendation: {recommendation} (Risk: {risk_level})\n"
                f"GA Coverage: {mapping_result.portfolio_ga_coverage_percentage}% across {len(mapping_result.matched_products)} SKUs\n"
                f"Total Portfolio Revenue: ${total_revenue:,.0f} vs Floor: ${min_revenue_req:,.0f} (Met={financial_met})\n"
                f"Waivers Required: {deficit_waivers}"
            )
            try:
                res = await provider.generate_text(
                    cls.AGENT_ROLE,
                    prompt,
                    system_instruction=(
                        "You are an executive analyst relations advisor. Be direct, grounded, "
                        "and precise about financial thresholds, GA cutoffs, and waiver actions."
                    ),
                    temperature=0.1,
                    lifecycle_policy=lifecycle_policy,
                    metadata={
                        "coverage_pct": mapping_result.portfolio_ga_coverage_percentage,
                        "sku_count": len(mapping_result.matched_products),
                        "financial_met": financial_met,
                        "total_revenue": total_revenue,
                        "min_revenue": min_revenue_req,
                    },
                )
                justification = res.text
            except Exception as exc:
                logger.warning("GovernanceGoNoGoSubAgent LLM rationale failed (%s); using deterministic summary.", exc)
                justification = (
                    f"Portfolio coverage is {mapping_result.portfolio_ga_coverage_percentage}% across "
                    f"{len(mapping_result.matched_products)} SKUs. Recommendation: {recommendation}."
                )

            return GoNoGoDecisionTaskResult(
                recommendation=recommendation,
                risk_level=risk_level,
                justification_summary=justification,
                financial_thresholds_met=financial_met,
                ga_cutoff_met=ga_cutoff_met,
                deficit_waivers_required=deficit_waivers,
                status="success",
            )
