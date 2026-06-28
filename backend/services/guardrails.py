"""
Pure Python guardrails — no AI calls.
All functions return (ok: bool, reason: str).
"""
import json
from typing import Optional, Tuple


def check_impact_confidence(confidence: Optional[float]) -> Tuple[bool, str]:
    """Impact confidence must be >= 0.65 before diffs can be generated."""
    if confidence is None:
        return False, "Impact assessment has not been run yet (confidence is null)."
    if confidence < 0.65:
        return False, f"Impact confidence {confidence:.2f} is below the required 0.65 threshold."
    return True, ""


def check_diff_confidence(confidence: Optional[float]) -> Tuple[bool, str]:
    """Individual diff confidence should be >= 0.75 (warning level for UI)."""
    if confidence is None:
        return False, "Diff confidence is null."
    if confidence < 0.75:
        return False, f"Diff confidence {confidence:.2f} is below the recommended 0.75 threshold."
    return True, ""


def check_kyc_confidence(confidence: Optional[float]) -> Tuple[bool, str]:
    """KYC AI summary confidence must be >= 0.80 before approval."""
    if confidence is None:
        return False, "KYC AI summary has not been run or returned no confidence score."
    if confidence < 0.80:
        return False, f"KYC confidence {confidence:.2f} is below the required 0.80 threshold."
    return True, ""


def check_sanctions_complete(sanctions_result: Optional[str]) -> Tuple[bool, str]:
    """Sanctions check must have been run before KYC approval."""
    if not sanctions_result:
        return False, "Sanctions check must be completed before approving this client."
    return True, ""


def check_adverse_media_complete(adverse_media_result: Optional[str]) -> Tuple[bool, str]:
    """Adverse media check must have been run before KYC approval."""
    if not adverse_media_result:
        return False, "Adverse media check must be completed before approving this client."
    return True, ""


def check_content_hash_unique(conn, content_hash: str) -> Tuple[bool, str]:
    """content_hash must be unique in the regulations table."""
    row = conn.execute(
        "SELECT id FROM regulations WHERE content_hash = ?", (content_hash,)
    ).fetchone()
    if row:
        return False, f"Regulation with content_hash already exists (id={row['id']}). Skipping duplicate."
    return True, ""


def check_no_duplicate_diff(conn, regulation_id: str, paragraph_id: str) -> Tuple[bool, str]:
    """No pending diff should already exist for the same regulation+paragraph."""
    row = conn.execute(
        "SELECT id FROM document_diffs WHERE regulation_id = ? AND paragraph_id = ? AND status = 'pending'",
        (regulation_id, paragraph_id),
    ).fetchone()
    if row:
        return False, f"A pending diff already exists for regulation {regulation_id} / paragraph {paragraph_id}."
    return True, ""


def check_slack_not_sent(slack_sent: int) -> Tuple[bool, str]:
    """Slack alert should only be sent once per regulation."""
    if slack_sent:
        return False, "Slack alert has already been sent for this regulation."
    return True, ""


def check_tier_allows_diffs(tier: int) -> Tuple[bool, str]:
    """Tier 2 regulations (intelligence/signals) must never trigger diffs."""
    if tier == 2:
        return False, "Tier 2 regulations (intelligence signals) cannot generate document diffs."
    return True, ""
