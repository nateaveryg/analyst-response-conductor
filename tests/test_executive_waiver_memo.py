import pytest
from app.services.executive_review_agent import ExecutiveReviewAgentService


def test_executive_review_dossier_synthesis():
    dossier = ExecutiveReviewAgentService.generate_governance_dossier(report_name="Gartner MQ CNAP 2026")
    assert dossier["panel_verdict"]["status"] == "APPROVED BY EXECUTIVE REVIEW PANEL"
    assert len(dossier["risk_assessment_matrix"]) > 0
    assert "target_offering" in dossier["deficit_waiver_dossier"]


def test_executive_review_memo_digital_signature():
    # Unattested dossier must clearly indicate pending executive attestation
    pending_dossier = ExecutiveReviewAgentService.generate_governance_dossier(report_name="Gartner MQ CNAP 2026")
    pending_md = ExecutiveReviewAgentService.format_review_memo_markdown(pending_dossier)
    assert "# Phase 6: Executive Review Panel & GA Deficit Attestation Waiver Memo" in pending_md
    assert "[ATTESTATION STATE: PENDING_SIGNER_ATTESTATION]" in pending_md
    assert "Target Remediation Date:" in pending_md
    assert "hmac-sha256:" in pending_md
    assert "8f9a2e1d7c4b0a3f" not in pending_md

    # Signer-attested dossier computes a real HMAC-SHA256 digest bound to the signer identity
    attested_dossier = ExecutiveReviewAgentService.generate_governance_dossier(
        report_name="Gartner MQ CNAP 2026",
        context_data={"attested_by": "vp-governance@google.com"},
    )
    attested_md = ExecutiveReviewAgentService.format_review_memo_markdown(attested_dossier)
    assert "[ATTESTATION STATE: ATTESTED]" in attested_md
    assert "vp-governance@google.com" in attested_md
    assert attested_dossier["attestation"]["digest"] != pending_dossier["attestation"]["digest"]
