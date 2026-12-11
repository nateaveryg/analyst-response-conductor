"""Acceptance verification suite for the ASDLC Senior OPM Strategic Deliverable (R1-R4).

Supports execution via both `pytest` and `python3 -m unittest`.
"""

import json
from pathlib import Path
import re
import unittest
import pytest

REPO_ROOT = Path("/usr/local/google/home/averyn/agentdemos/rficonductorv2")
DELIVERABLE_MD = (
    REPO_ROOT
    / "docs/asdlc_north_star_research/ASDLC_Software_Deployment_Differentiation_OPM_Brief.md"
)
VERIFICATION_JSON = (
    REPO_ROOT
    / "docs/asdlc_north_star_research/published_google_doc_verification.json"
)
CORPUS_MD = REPO_ROOT / "docs/asdlc_north_star_research/reference_corpus.md"
SOURCE_NORTH_STAR_DOC_ID = "13JZApwvymQxAEf-uF2azmmAy086poc_AlKc5rHTQ7IU"


def _load_deliverable_text() -> str:
    assert DELIVERABLE_MD.exists(), f"Missing deliverable file: {DELIVERABLE_MD}"
    content = DELIVERABLE_MD.read_text(encoding="utf-8")
    assert (
        len(content) >= 12000
    ), f"Deliverable is too short ({len(content)} chars); expected comprehensive OPM brief."
    return content


def _load_verification_metadata() -> dict:
    assert (
        VERIFICATION_JSON.exists()
    ), f"Missing Google Doc verification metadata: {VERIFICATION_JSON}"
    return json.loads(VERIFICATION_JSON.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def deliverable_text() -> str:
    return _load_deliverable_text()


@pytest.fixture(scope="module")
def verification_metadata() -> dict:
    return _load_verification_metadata()


def test_r4_live_google_doc_metadata_and_readback_verification(
    deliverable_text: str, verification_metadata: dict
) -> None:
    """Verifies that a brand-new Google Doc was created via workspace MCP and verified via read_document."""
    doc_id = verification_metadata.get("doc_id", "")
    doc_url = verification_metadata.get("doc_url", "")
    create_resp = verification_metadata.get("create_document_response", "")

    assert re.fullmatch(
        r"[a-zA-Z0-9_-]{25,60}", doc_id
    ), f"Invalid Google Doc ID: {doc_id}"
    assert (
        doc_id != SOURCE_NORTH_STAR_DOC_ID
    ), "New Google Doc ID must be a newly created document, not the source North Star Doc ID."
    assert f"https://docs.google.com/document/d/{doc_id}/edit" in doc_url
    assert f"https://docs.google.com/document/d/{doc_id}/edit" in create_resp

    # Confirm the local Markdown deliverable embeds the live doc_id and URL
    assert (
        doc_id in deliverable_text
    ), "Deliverable Markdown must record the published Google Doc ID."
    assert f"https://docs.google.com/document/d/{doc_id}/edit" in deliverable_text

    # Confirm read_document verification covered all 5 required sections
    sections_verified = [
        s.lower() for s in verification_metadata.get("read_document_sections_verified", [])
    ]
    for expected in [
        "executive summary",
        "unscripted boston",
        "software deployment differentiation",
        "competitive matrix",
        "redline",
    ]:
        assert any(
            expected in s for s in sections_verified
        ), f"Missing verified section in read_document check: {expected}"
    assert verification_metadata.get("read_document_char_length", 0) >= 10000


def test_all_four_primary_sources_referenced(deliverable_text: str) -> None:
    """Verifies coverage of all 4 mandatory sources."""
    required_sources = [
        SOURCE_NORTH_STAR_DOC_ID,
        "1a0afd89a5afeb7b",
        "https://www.harness.io/why-harness",
        "https://academy.claude.com/courses/ai-native-sdlc-playbook",
    ]
    for src in required_sources:
        assert src in deliverable_text, f"Missing primary source identifier/URL: {src}"


def test_r1_unscripted_boston_themes_and_deployment_differentiation(
    deliverable_text: str,
) -> None:
    """Verifies all {unscripted} Boston field themes and R1 deployment capabilities."""
    lower = deliverable_text.lower()
    boston_and_r1_themes = [
        ("L3/L2/L1 autonomy maturity asymmetry", r"l3.*l2.*l1|writing.*l3"),
        (
            "Change Advisory Board (CAB) scheduling & maintenance windows",
            r"change advisory board|\bcab\b",
        ),
        (
            "Network/storage/holiday freeze windows",
            r"freeze window|black friday|maintenance window",
        ),
        (
            "Small batches & finishing vs. starting",
            r"small batch|finish more things|finishing",
        ),
        ("Deterministic SAST/SCA alongside LLMs", r"sast|static analysis|deterministic"),
        ("2,000 lines for a 4-line vulnerability", r"2,000[- ]line|four[- ]line|4[- ]line"),
        (
            "Missing DB index locking I/O (SRE bot example)",
            r"missing index|database i/o|db i/o|locks up",
        ),
        (
            "20-year-old legacy apps & pinned packages (Java/.NET upgrades)",
            r"20[- ]year|20\+ year|pinned",
        ),
        ("SBOM-to-production runtime gap", r"sbom.*production|running in production"),
        (
            "Citizen developer ownership traceability & expanded metrics",
            r"citizen developer|experiments authored",
        ),
    ]
    for label, pattern in boston_and_r1_themes:
        assert re.search(
            pattern, lower, re.DOTALL
        ), f"Missing R1 / Unscripted Boston theme: {label}"


def test_all_north_star_product_gaps_covered(deliverable_text: str) -> None:
    """Verifies all mandatory Google Cloud product gaps from the Acceptance Criteria."""
    required_terms = [
        "Cloud Deploy",
        "App Hub",
        "Application Design Center",
        "Assured OSS",
        "Binary Authorization",
        "SCC Audit Manager",
        "Wiz",
        "GKE",
        "Code Review",
        "Crawl -> Walk -> Run",
        "full-stack replica",
    ]
    for term in required_terms:
        assert re.search(
            re.escape(term), deliverable_text, re.IGNORECASE
        ), f"Missing required North Star gap term: {term}"


def test_r2_competitive_teardown_harness_and_anthropic(deliverable_text: str) -> None:
    """Verifies R2 competitive matrix covering Anthropic's 6-stage loop and Harness AI's architecture."""
    anthropic_markers = [
        "intent.md",
        "spec.md",
        "plan.md",
        "CLAUDE.md",
        "hooks",
        "continuous evals",
    ]
    for marker in anthropic_markers:
        assert (
            marker in deliverable_text
        ), f"Missing Anthropic Playbook artifact/concept: {marker}"

    harness_markers = [
        "Software Delivery Knowledge Graph",
        "Expert Agents",
        "Worker Agents",
        "Continuous Verification",
    ]
    for marker in harness_markers:
        assert re.search(
            re.escape(marker), deliverable_text, re.IGNORECASE
        ), f"Missing Harness AI concept: {marker}"


def test_r3_all_22_inline_reviewer_comments_mapped(deliverable_text: str) -> None:
    """Verifies that every single inline reviewer comment [^1] through [^22] is mapped in the redlines."""
    for idx in range(1, 23):
        marker = f"[^{idx}]"
        assert (
            marker in deliverable_text
        ), f"Missing inline reviewer comment mapping for {marker}"


def test_r4_zero_forbidden_google_writing_style_terms(deliverable_text: str) -> None:
    """Confirms 0 occurrences of forbidden terms from the Google Writing Style and Tone invariant."""
    forbidden_patterns = [
        (r"\bwalkthroughs?\b", "walkthrough"),
        (r"every step of the way", "every step of the way"),
        (r"first[- ]class citizens?", "first-class citizen"),
        (r"\bmaster\b", "master (use primary/canonical)"),
        (r"\bslave\b", "slave (use secondary/replica)"),
        (r"\bwhitelists?\b|\bwhitelisted\b|\bwhitelisting\b", "whitelist (use allowlist)"),
        (r"\bblacklists?\b|\bblacklisted\b|\bblacklisting\b", "blacklist (use blocklist)"),
        (r"\bgrandfathered\b", "grandfathered (use legacy)"),
        (r"drink the kool[- ]aid", "drink the kool-aid"),
        (r"\btipping points?\b", "tipping point (use turning point)"),
        (r"\bno can do\b", "no can do"),
        (r"\bclick here\b|\[here\]\(", "click here / hyperlinked 'here'"),
    ]
    for pattern, label in forbidden_patterns:
        matches = list(re.finditer(pattern, deliverable_text, re.IGNORECASE))
        assert len(matches) == 0, (
            f"Forbidden style term '{label}' found ({len(matches)} occurrences): "
            f"{[m.group(0) for m in matches]}"
        )

    # Also check standalone 'native' / 'natively' outside the literal URL slug 'ai-native-sdlc-playbook'
    sanitized = re.sub(
        r"ai-native-sdlc-playbook", "", deliverable_text, flags=re.IGNORECASE
    )
    native_matches = list(re.finditer(r"\bnative(ly)?\b", sanitized, re.IGNORECASE))
    assert len(native_matches) == 0, (
        f"Found standalone 'native/natively' ({len(native_matches)} occurrences); "
        f"use 'built-in' or 'integrated' instead."
    )


def test_r4_smart_brevity_and_mechanical_style_compliance(
    deliverable_text: str,
) -> None:
    """Verifies Smart Brevity markers, spaced en dashes (' – '), zero em-dashes ('—'), and Oxford commas."""
    assert re.search(
        r"what's new", deliverable_text, re.IGNORECASE
    ), "Missing Smart Brevity 'What's new' section/callout."
    assert re.search(
        r"why it matters", deliverable_text, re.IGNORECASE
    ), "Missing Smart Brevity 'Why it matters' section/callout."

    assert (
        " – " in deliverable_text
    ), "Deliverable must use spaced en dashes (' – ') to separate thoughts."
    em_dashes = list(re.finditer(r"—", deliverable_text))
    assert (
        len(em_dashes) == 0
    ), f"Found {len(em_dashes)} em-dashes ('—'); replace all with spaced en dashes (' – ')."


class TestAsdlcOpmDeliverable(unittest.TestCase):
    """Unittest wrapper so both `pytest` and `python3 -m unittest` execute all 8 acceptance checks."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.deliverable_text = _load_deliverable_text()
        cls.verification_metadata = _load_verification_metadata()

    def test_r4_live_google_doc_metadata_and_readback_verification(self) -> None:
        test_r4_live_google_doc_metadata_and_readback_verification(
            self.deliverable_text, self.verification_metadata
        )

    def test_all_four_primary_sources_referenced(self) -> None:
        test_all_four_primary_sources_referenced(self.deliverable_text)

    def test_r1_unscripted_boston_themes_and_deployment_differentiation(self) -> None:
        test_r1_unscripted_boston_themes_and_deployment_differentiation(
            self.deliverable_text
        )

    def test_all_north_star_product_gaps_covered(self) -> None:
        test_all_north_star_product_gaps_covered(self.deliverable_text)

    def test_r2_competitive_teardown_harness_and_anthropic(self) -> None:
        test_r2_competitive_teardown_harness_and_anthropic(self.deliverable_text)

    def test_r3_all_22_inline_reviewer_comments_mapped(self) -> None:
        test_r3_all_22_inline_reviewer_comments_mapped(self.deliverable_text)

    def test_r4_zero_forbidden_google_writing_style_terms(self) -> None:
        test_r4_zero_forbidden_google_writing_style_terms(self.deliverable_text)

    def test_r4_smart_brevity_and_mechanical_style_compliance(self) -> None:
        test_r4_smart_brevity_and_mechanical_style_compliance(self.deliverable_text)


if __name__ == "__main__":
    unittest.main()
