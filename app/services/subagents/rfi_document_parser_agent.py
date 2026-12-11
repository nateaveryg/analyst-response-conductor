import logging
from app.core.genai_client import GenAIProvider, get_genai_provider
from app.core.model_router import AgentRole, ModelRouter
from app.core.observability import tracer
from app.schemas.phase1_agent_schemas import DocumentParsingTaskResult

logger = logging.getLogger("conductor.services.subagents.rfi_document_parser")


class RfiDocumentParserSubAgent:
    """
    Sub-Agent 1: Specialized Multi-Format Document Ingestion & Structural Parser.
    Extracts raw text blocks, table elements, multi-tab layout hints, and report title metadata.
    Routed via ModelRouter (gemini-4-hydrogen, thinking=LOW) through the unified google-genai adapter.
    """

    AGENT_ROLE: AgentRole = AgentRole.RFI_DOCUMENT_PARSER
    DEFAULT_MODEL: str = ModelRouter.resolve(AgentRole.RFI_DOCUMENT_PARSER).model_id

    @classmethod
    async def parse_document(
        cls,
        raw_input: str,
        *,
        genai_provider: GenAIProvider | None = None,
        lifecycle_policy: str | None = None,
    ) -> DocumentParsingTaskResult:
        """Parses unstructured text, document URLs, or raw briefing packets into structured layout blocks."""
        with tracer.start_as_current_span("RfiDocumentParserSubAgent.parse_document") as span:
            route = ModelRouter.resolve(cls.AGENT_ROLE, lifecycle_policy=lifecycle_policy)
            span.set_attribute("ai.model", route.model_id)
            span.set_attribute("ai.thinking_level", str(route.thinking_level))
            logger.info(
                "RfiDocumentParserSubAgent processing document intake via %s (thinking=%s)...",
                route.model_id,
                route.thinking_level,
            )

            if not raw_input or not raw_input.strip():
                return DocumentParsingTaskResult(
                    parsed_layout_blocks=[],
                    extracted_tables=[],
                    raw_text_cleaned="",
                    detected_report_title=None,
                    is_multi_tab_spreadsheet=False,
                    status="warning",
                    error_message="Empty input document provided. Defaulting to defensive fallback mode.",
                )

            provider = genai_provider or get_genai_provider()
            prompt = (
                "Extract structural layout blocks, delimited tables, report title metadata, "
                "and spreadsheet indicators from the following analyst welcome packet text:\n\n"
                f"{raw_input.strip()}"
            )
            try:
                res = await provider.generate_structured(
                    cls.AGENT_ROLE,
                    prompt,
                    DocumentParsingTaskResult,
                    system_instruction=(
                        "You are a precision document structure parser for industry analyst "
                        "welcome packets, PDFs, and multi-tab questionnaires."
                    ),
                    temperature=0.0,
                    lifecycle_policy=lifecycle_policy,
                    metadata={"raw_text": raw_input},
                )
                if isinstance(res.parsed, DocumentParsingTaskResult):
                    return res.parsed
            except Exception as exc:
                logger.warning("RfiDocumentParserSubAgent structured parse error (%s); running fallback.", exc)

            return cls._deterministic_parse(raw_input)

    @staticmethod
    def _deterministic_parse(raw_input: str) -> DocumentParsingTaskResult:
        cleaned_text = raw_input.strip()
        lines = [line.strip() for line in cleaned_text.split("\n") if line.strip()]

        detected_title = None
        for line in lines[:5]:
            if any(
                kw in line.lower()
                for kw in ["gartner", "forrester", "idc", "magic quadrant", "wave", "marketscape", "devsecops", "cnap"]
            ):
                detected_title = line
                break

        layout_blocks = [line for line in lines if len(line) > 10]
        extracted_tables = []
        table_rows = [line for line in lines if "|" in line or "\t" in line]
        if table_rows:
            extracted_tables.append({"type": "delimited_table", "rows": table_rows})

        is_spreadsheet = any(
            kw in cleaned_text.lower()
            for kw in ["sheet", "tab", "worksheet", "csv", "xlsx", "google.com/spreadsheets"]
        )
        has_meaningful_content = any(
            kw in cleaned_text.lower()
            for kw in [
                "ga", "revenue", "cagr", "customer", "criteria", "feature",
                "capability", "inclusion", "exclusion", "gartner", "forrester",
                "idc", "devsecops", "cnap",
            ]
        )

        status = "success"
        err_msg = None
        if not has_meaningful_content and len(cleaned_text) < 50:
            status = "warning"
            err_msg = "Unrecognized document format or insufficient analyst criteria context detected."

        return DocumentParsingTaskResult(
            parsed_layout_blocks=layout_blocks,
            extracted_tables=extracted_tables,
            raw_text_cleaned=cleaned_text,
            detected_report_title=detected_title,
            is_multi_tab_spreadsheet=is_spreadsheet,
            status=status,
            error_message=err_msg,
        )
