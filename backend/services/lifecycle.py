"""
Lifecycle engine — async chain:
  regulation scraped
    → OpenAI impact assessment
    → if high/medium + Tier 1 → generate diffs
    → send Slack alert
"""
import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import uuid4

from backend.db import get_db
from backend.services import openai_service, guardrails, slack_service

logger = logging.getLogger(__name__)


def _write_audit(conn, entity_type: str, entity_id: str, action: str,
                 actor: str = "system", reason: str = "", confidence: float = 1.0,
                 payload: Any = None):
    audit_id = f"AUD-{uuid4().hex[:8].upper()}"
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        """INSERT INTO audit_log (id, ts, entity_type, entity_id, action, actor, reason, confidence, payload)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            audit_id, now, entity_type, entity_id, action, actor,
            reason, confidence,
            json.dumps(payload) if payload is not None else None,
        ),
    )
    conn.commit()


def _fallback_diffs_for_regulation(
    regulation: Dict[str, Any],
    paragraphs: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Create one conservative demo diff when AI diff generation is unavailable."""
    candidates = [p for p in paragraphs if p.get("text") and not p.get("heading_level")]
    if not candidates:
        return []

    text = f"{regulation.get('title', '')} {regulation.get('full_text', '')}".lower()

    def pick_para(keywords: List[str]) -> Dict[str, Any]:
        for para in candidates:
            para_text = para.get("text", "").lower()
            if any(keyword in para_text for keyword in keywords):
                return para
        return candidates[0]

    if any(term in text for term in ["aml", "cft", "sanction", "pep", "money laundering"]):
        para = pick_para(["edd", "screen", "sanction", "pep", "customer due diligence", "high-risk"])
        proposed = (
            "High-risk clients, unresolved sanctions or PEP matches, adverse media and unclear source of wealth "
            "must be escalated to Compliance before onboarding. Senior management approval, screening evidence, "
            "source-of-wealth rationale and the next review date must be recorded before the relationship proceeds."
        )
        reason = "Deterministic fallback: BNM-aligned AML/CFT controls require documented escalation, evidence and senior approval for high-risk relationships."
    elif any(term in text for term in ["pdpa", "personal data", "cross-border", "privacy"]):
        para = pick_para(["personal data", "data", "privacy", "record", "retention"])
        proposed = (
            "KYC data exports, cloud processing, vendor access and cross-border transfers must be reviewed by "
            "Compliance. The review must evidence notice, consent or other lawful basis, purpose limitation, "
            "security safeguards, retention period and deletion controls."
        )
        reason = "Deterministic fallback: PDPA-related updates require visible controls for KYC data handling and cross-border processing."
    elif "fit and proper" in text:
        para = pick_para(["fit", "proper", "representative", "responsible", "attestation", "annual"])
        proposed = (
            "Licensed representatives and responsible persons must complete an annual fit and proper attestation, "
            "with interim updates required after trigger events affecting honesty, integrity, competence, reputation, "
            "financial soundness, outside interests or conflicts."
        )
        reason = "Deterministic fallback: fit and proper updates are operationalised as an annual attestation and trigger-event control."
    elif any(term in text for term in ["labuan", "offshore", "cross-border"]):
        para = pick_para(["product", "fund", "outsourcing", "cross-border", "aml", "delegation"])
        proposed = (
            "Before onboarding Labuan, offshore or cross-border fund structures, Compliance must complete a product "
            "approval checklist covering regulatory scope, delegation, outsourcing, AML/CFT responsibilities, investor "
            "eligibility, records access and escalation ownership."
        )
        reason = "Deterministic fallback: Labuan and offshore structures require a documented cross-border product approval control."
    else:
        para = pick_para(["regulatory", "change", "board", "senior management", "compliance"])
        proposed = (
            "Material regulatory updates must be entered into the regulatory change register, assigned to an owner, "
            "assessed for affected policies and obligations, reported to senior management where material, and closed "
            "only after evidence of implementation is retained."
        )
        reason = "Deterministic fallback: regulatory change updates require ownership, management visibility and implementation evidence."

    return [{
        "paragraph_id": para.get("id"),
        "change_type": "modify",
        "proposed_text": proposed,
        "reason": reason,
        "confidence": 0.78,
    }]


def run_impact_assessment(regulation_id: str) -> Dict[str, Any]:
    """
    Run OpenAI impact assessment for a regulation and persist the result.
    Returns the updated regulation record as a dict.
    """
    conn = get_db()
    try:
        reg = conn.execute(
            "SELECT * FROM regulations WHERE id = ?", (regulation_id,)
        ).fetchone()

        if not reg:
            raise ValueError(f"Regulation {regulation_id} not found.")

        reg = dict(reg)

        try:
            result = openai_service.assess_impact(
                source=reg["source"],
                doc_type=reg["doc_type"],
                tier=reg["tier"],
                title=reg["title"],
                full_text=reg.get("full_text") or reg["title"],
            )
        except Exception as exc:
            logger.warning("OpenAI impact assessment failed (rate limited?): %s — using fallback", exc)
            # Fallback: assign impact based on keywords in title/text
            text_lower = (reg.get("full_text", "") + reg["title"]).lower()
            if any(kw in text_lower for kw in ["aml", "cft", "money laundering", "terrorism", "sanction", "pep"]):
                impact = "high"
            elif any(kw in text_lower for kw in ["risk", "capital", "conduct", "fit and proper", "environmental"]):
                impact = "high"
            elif any(kw in text_lower for kw in ["recommendation", "advisory", "disclosure", "reporting"]):
                impact = "medium"
            else:
                impact = "medium"
            result = {
                "impact_level": impact,
                "summary": f"[Auto-assessed — AI unavailable] {reg['title']}. This regulation applies to Licensed Fund Management Companies and requires compliance review.",
                "affected_doc_id": "DOC-001",
                "affected_areas": ["Compliance Manual"],
                "recommended_action": "Review regulation and update compliance manual.",
                "send_slack_alert": impact in ("high", "medium"),
                "confidence": 0.7,
            }

        now = datetime.now(timezone.utc).isoformat()
        affected_areas = json.dumps(result.get("affected_areas", []))
        affected_doc_id = result.get("affected_doc_id")
        if affected_doc_id:
            doc_exists = conn.execute(
                "SELECT 1 FROM documents WHERE id = ?", (affected_doc_id,)
            ).fetchone()
            if not doc_exists:
                logger.warning(
                    "OpenAI returned unknown affected_doc_id %s for %s; using DOC-001.",
                    affected_doc_id,
                    regulation_id,
                )
                affected_doc_id = "DOC-001"

        conn.execute(
            """UPDATE regulations
               SET impact_level    = ?,
                   impact_summary  = ?,
                   affected_doc_id = ?,
                   affected_areas  = ?,
                   confidence      = ?,
                   status          = 'assessed'
               WHERE id = ?""",
            (
                result.get("impact_level"),
                result.get("summary"),
                affected_doc_id,
                affected_areas,
                result.get("confidence"),
                regulation_id,
            ),
        )
        conn.commit()

        _write_audit(
            conn, "regulation", regulation_id, "impact_assessed",
            actor="openai", confidence=result.get("confidence", 1.0),
            payload=result,
        )

        reg.update({
            "impact_level": result.get("impact_level"),
            "impact_summary": result.get("summary"),
            "affected_doc_id": affected_doc_id,
            "affected_areas": affected_areas,
            "confidence": result.get("confidence"),
            "status": "assessed",
            "_claude_result": result,
        })

        return reg

    finally:
        conn.close()


def run_diff_generation(regulation_id: str) -> List[Dict[str, Any]]:
    """
    Generate paragraph diffs for a Tier 1 regulation.
    Persists diffs and returns the list.
    """
    conn = get_db()
    try:
        reg = conn.execute(
            "SELECT * FROM regulations WHERE id = ?", (regulation_id,)
        ).fetchone()

        if not reg:
            raise ValueError(f"Regulation {regulation_id} not found.")

        reg = dict(reg)

        # Guardrail: tier check
        ok, reason = guardrails.check_tier_allows_diffs(reg["tier"])
        if not ok:
            raise ValueError(reason)

        # Guardrail: confidence check
        ok, reason = guardrails.check_impact_confidence(reg.get("confidence"))
        if not ok:
            raise ValueError(reason)

        # Fetch affected document paragraphs
        affected_doc_id = reg.get("affected_doc_id")
        if not affected_doc_id:
            raise ValueError("No affected_doc_id set — run impact assessment first.")

        paragraphs = conn.execute(
            """SELECT id, doc_id, order_index, heading_level, text
               FROM document_paragraphs
               WHERE doc_id = ? AND is_deleted = 0
               ORDER BY order_index""",
            (affected_doc_id,),
        ).fetchall()

        paragraphs_list = [dict(p) for p in paragraphs]

        try:
            diffs_proposed = openai_service.generate_paragraph_diffs(
                regulation=reg,
                paragraphs=paragraphs_list,
            )
        except Exception as exc:
            logger.warning("OpenAI diff generation failed (rate limited?): %s — using fallback diff", exc)
            diffs_proposed = _fallback_diffs_for_regulation(reg, paragraphs_list)

        if not diffs_proposed:
            logger.info("OpenAI returned no diffs for %s — using fallback diff", regulation_id)
            diffs_proposed = _fallback_diffs_for_regulation(reg, paragraphs_list)

        inserted_diffs = []
        now = datetime.now(timezone.utc).isoformat()

        for diff in diffs_proposed:
            para_id = diff.get("paragraph_id")
            if not para_id:
                continue

            # Guardrail: no duplicate pending diff
            ok, reason = guardrails.check_no_duplicate_diff(conn, regulation_id, para_id)
            if not ok:
                logger.info("Skipping duplicate diff: %s", reason)
                continue

            # Resolve original text
            original_text = None
            if para_id:
                para_row = conn.execute(
                    "SELECT text FROM document_paragraphs WHERE id = ?", (para_id,)
                ).fetchone()
                if para_row:
                    original_text = para_row["text"]

            diff_id = f"DIFF-{uuid4().hex[:8].upper()}"
            conn.execute(
                """INSERT INTO document_diffs
                   (id, regulation_id, doc_id, paragraph_id, change_type,
                    original_text, proposed_text, reason, confidence, status, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?)""",
                (
                    diff_id,
                    regulation_id,
                    affected_doc_id,
                    para_id,
                    diff.get("change_type", "modify"),
                    original_text,
                    diff.get("proposed_text"),
                    diff.get("reason"),
                    diff.get("confidence"),
                    now,
                ),
            )
            conn.commit()

            _write_audit(
                conn, "diff", diff_id, "diff_created",
                actor="openai", confidence=diff.get("confidence", 1.0),
                payload={"regulation_id": regulation_id, "paragraph_id": para_id},
            )

            inserted_diffs.append(diff_id)

        # Update regulation status
        conn.execute(
            "UPDATE regulations SET status = 'diffs_generated' WHERE id = ?",
            (regulation_id,),
        )
        conn.commit()

        return inserted_diffs

    finally:
        conn.close()


def maybe_send_slack_alert(regulation_id: str) -> bool:
    """
    Send a Slack alert for this regulation if impact is high/medium
    and the alert has not already been sent.
    """
    conn = get_db()
    try:
        reg = conn.execute(
            "SELECT * FROM regulations WHERE id = ?", (regulation_id,)
        ).fetchone()
        if not reg:
            return False

        reg = dict(reg)

        ok, reason = guardrails.check_slack_not_sent(reg.get("slack_sent", 0))
        if not ok:
            logger.info("Slack alert already sent for %s", regulation_id)
            return False

        if reg.get("impact_level") not in ("high", "medium"):
            return False

        # Resolve affected document title
        doc_title = "Unknown document"
        if reg.get("affected_doc_id"):
            doc_row = conn.execute(
                "SELECT title FROM documents WHERE id = ?", (reg["affected_doc_id"],)
            ).fetchone()
            if doc_row:
                doc_title = doc_row["title"]

        if doc_title != "Unknown document":
            recommended_action = (
                f"Review {doc_title} in CompliMY, validate any proposed policy diffs, "
                "and record the compliance decision."
            )
        else:
            recommended_action = "Review this update in CompliMY and record the compliance decision."

        sent = slack_service.send_regulation_alert(
            regulation_id=regulation_id,
            title=reg["title"],
            source=reg["source"],
            document_title=doc_title,
            impact_summary=reg.get("impact_summary", ""),
            recommended_action=recommended_action,
            raw_url=reg.get("raw_url", ""),
            pdf_url=reg.get("pdf_url", ""),
        )

        # Send voice alert for high-impact regulations
        if sent and reg.get("impact_level") == "high":
            voice_text = f"High impact regulation alert. {reg['title']}. {reg.get('impact_summary', '')[:200]}"
            try:
                channel_id = os.getenv("SLACK_COMPLIANCE_ALERTS_CHANNEL_ID", "")
                if channel_id:
                    slack_service.send_voice_alert(channel_id, voice_text)
            except Exception as exc:
                logger.warning("Voice alert failed: %s", exc)

        if sent:
            conn.execute(
                "UPDATE regulations SET slack_sent = 1 WHERE id = ?",
                (regulation_id,),
            )
            conn.commit()
            _write_audit(
                conn, "regulation", regulation_id, "slack_alert_sent",
                actor="system",
            )

        return sent

    finally:
        conn.close()


def run_full_lifecycle(regulation_id: str) -> Dict[str, Any]:
    """
    Full lifecycle chain for a newly scraped regulation:
    1. Impact assessment
    2. If high/medium + Tier 1: generate diffs
    3. Send Slack alert
    """
    result = {"regulation_id": regulation_id, "steps": []}

    try:
        reg = run_impact_assessment(regulation_id)
        result["steps"].append("impact_assessed")
        result["impact_level"] = reg.get("impact_level")
        result["confidence"] = reg.get("confidence")

        if (
            reg.get("impact_level") in ("high", "medium")
            and reg.get("tier") == 1
            and (reg.get("confidence") or 0) >= 0.65
        ):
            try:
                diff_ids = run_diff_generation(regulation_id)
                result["steps"].append("diffs_generated")
                result["diff_count"] = len(diff_ids)
            except Exception as exc:
                logger.warning("Diff generation skipped for %s: %s", regulation_id, exc)
                result["diff_warning"] = str(exc)

        try:
            sent = maybe_send_slack_alert(regulation_id)
            if sent:
                result["steps"].append("slack_sent")
        except Exception as exc:
            logger.warning("Slack alert failed for %s: %s", regulation_id, exc)
            result["slack_warning"] = str(exc)

    except Exception as exc:
        logger.error("Lifecycle failed for %s: %s", regulation_id, exc)
        result["error"] = str(exc)

    return result
