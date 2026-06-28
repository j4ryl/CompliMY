import json
import logging
import threading
from datetime import datetime, timezone
from typing import Optional
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query

from backend.db import get_db


def _sync_sheets_background():
    """Sync Google Sheets in background after any KYC change."""
    def _do_sync():
        try:
            from backend.services.google_sheets_service import sync_kyc_to_sheets
            sync_kyc_to_sheets()
        except Exception:
            pass
    threading.Thread(target=_do_sync, daemon=True).start()
from backend.models import (
    KYCClientCreate,
    KYCClientUpdate,
    ApproveKYCRequest,
    RejectKYCRequest,
)
from backend.services import guardrails, openai_service
from backend.services.opensanctions_service import sanctions_check
from backend.services.websearch_service import search_adverse_media
from backend.services import zoho_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/kyc", tags=["kyc"])


def _write_audit(conn, entity_type, entity_id, action, actor="system",
                 reason="", confidence=1.0, payload=None):
    audit_id = f"AUD-{uuid4().hex[:8].upper()}"
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        """INSERT INTO audit_log (id, ts, entity_type, entity_id, action, actor, reason, confidence, payload)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (audit_id, now, entity_type, entity_id, action, actor,
         reason, confidence,
         json.dumps(payload) if payload is not None else None),
    )
    conn.commit()


@router.get("/zoho-contacts")
def list_zoho_contacts():
    """Fetch contacts from Zoho CRM for pre-filling KYC cases."""
    return zoho_service.get_contacts()


@router.post("/clients")
def create_kyc_client(body: KYCClientCreate):
    """Create a new KYC client case."""
    conn = get_db()
    try:
        client_id = f"KYC-{uuid4().hex[:8].upper()}"
        now = datetime.now(timezone.utc).isoformat()

        conn.execute(
            """INSERT INTO kyc_clients
               (id, account_type, full_name, fund_scheme, nationality, previous_nationality,
                id_number, date_of_birth, place_of_birth, address, country_of_residence,
                source_of_funds, investment_amount, purpose_of_investment, rm_notes,
                status, created_by, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'in_progress', ?, ?)""",
            (
                client_id,
                body.account_type,
                body.full_name,
                body.fund_scheme,
                body.nationality,
                body.previous_nationality,
                body.id_number,
                body.date_of_birth,
                body.place_of_birth,
                body.address,
                body.country_of_residence,
                body.source_of_funds,
                body.investment_amount,
                body.purpose_of_investment,
                body.rm_notes,
                body.created_by,
                now,
            ),
        )
        conn.commit()

        _write_audit(conn, "kyc_client", client_id, "created",
                     actor=body.created_by or "system",
                     payload={"full_name": body.full_name})

        row = conn.execute("SELECT * FROM kyc_clients WHERE id = ?", (client_id,)).fetchone()
        _sync_sheets_background()
        return dict(row)
    finally:
        conn.close()


@router.get("/clients")
def list_kyc_clients(
    status: Optional[str] = Query(None),
    risk_rating: Optional[str] = Query(None),
):
    """List KYC clients with optional filters."""
    conn = get_db()
    try:
        query = "SELECT * FROM kyc_clients WHERE 1=1"
        params = []

        if status:
            query += " AND status = ?"
            params.append(status)
        if risk_rating:
            query += " AND risk_rating = ?"
            params.append(risk_rating)

        query += " ORDER BY created_at DESC"
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


@router.patch("/clients/{client_id}")
def update_kyc_client(client_id: str, body: KYCClientUpdate):
    """Update a KYC client record."""
    conn = get_db()
    try:
        client = conn.execute(
            "SELECT id FROM kyc_clients WHERE id = ?", (client_id,)
        ).fetchone()
        if not client:
            raise HTTPException(status_code=404, detail="KYC client not found.")

        updates = {k: v for k, v in body.model_dump().items() if v is not None}
        if not updates:
            raise HTTPException(status_code=400, detail="No fields to update.")

        set_clause = ", ".join(f"{k} = ?" for k in updates.keys())
        params = list(updates.values()) + [client_id]
        conn.execute(f"UPDATE kyc_clients SET {set_clause} WHERE id = ?", params)
        conn.commit()

        _write_audit(conn, "kyc_client", client_id, "updated", payload=updates)

        row = conn.execute("SELECT * FROM kyc_clients WHERE id = ?", (client_id,)).fetchone()
        _sync_sheets_background()
        return dict(row)
    finally:
        conn.close()


@router.post("/clients/{client_id}/sanctions-check")
def run_sanctions_check(client_id: str):
    """Run OpenSanctions screening for a KYC client."""
    conn = get_db()
    try:
        client = conn.execute(
            "SELECT * FROM kyc_clients WHERE id = ?", (client_id,)
        ).fetchone()
        if not client:
            raise HTTPException(status_code=404, detail="KYC client not found.")

        client = dict(client)

        dob = client.get("date_of_birth")
        if dob and not isinstance(dob, str):
            dob = str(dob)

        result = sanctions_check(
            full_name=client["full_name"],
            id_number=client.get("id_number"),
            date_of_birth=dob,
            nationality=client.get("nationality"),
        )

        result_json = json.dumps(result, default=str)
        conn.execute(
            "UPDATE kyc_clients SET sanctions_result = ? WHERE id = ?",
            (result_json, client_id),
        )
        conn.commit()

        _write_audit(
            conn, "kyc_client", client_id, "sanctions_check_run",
            payload={"configured": result.get("configured")},
        )

        return {"client_id": client_id, "result": result}
    finally:
        conn.close()


@router.post("/clients/{client_id}/adverse-media-check")
def run_adverse_media_check(client_id: str):
    """Run OpenAI web search + AI adverse media check for a KYC client."""
    conn = get_db()
    try:
        client = conn.execute(
            "SELECT * FROM kyc_clients WHERE id = ?", (client_id,)
        ).fetchone()
        if not client:
            raise HTTPException(status_code=404, detail="KYC client not found.")

        client = dict(client)

        # Step 1: OpenAI web search
        websearch_results = search_adverse_media(
            full_name=client["full_name"],
            nationality=client.get("nationality"),
        )

        # Step 2: OpenAI adverse media analysis
        websearch_error = bool(websearch_results.get("message")) and not (
            websearch_results.get("raw_response") or websearch_results.get("results")
        )
        try:
            if websearch_error:
                raise RuntimeError(websearch_results.get("message", "Web search unavailable"))
            ai_result = openai_service.adverse_media_analysis(
                full_name=client["full_name"],
                nationality=client.get("nationality"),
                associated_entities=None,
                search_results=websearch_results,
            )
        except Exception as exc:
            logger.warning("OpenAI adverse media analysis failed: %s", exc)
            ai_result = {
                "adverse_findings": False,
                "severity": "none",
                "findings": [],
                "recommendation": "Web search unavailable — review manually.",
                "confidence": 0.0,
            }

        result = {
            "websearch": websearch_results,
            "ai_analysis": ai_result,
        }
        result_json = json.dumps(result)

        conn.execute(
            "UPDATE kyc_clients SET adverse_media_result = ? WHERE id = ?",
            (result_json, client_id),
        )
        conn.commit()

        _write_audit(
            conn, "kyc_client", client_id, "adverse_media_check_run",
            confidence=ai_result.get("confidence", 0.0),
            payload={"severity": ai_result.get("severity")},
        )

        return {"client_id": client_id, "result": result}
    finally:
        conn.close()


@router.post("/clients/{client_id}/run-all-checks")
def run_all_checks(client_id: str):
    """Run all 3 KYC checks in sequence: sanctions, adverse media, AI summary.
    Returns a combined human-readable result."""
    # Step 1: Sanctions
    sanctions_result = run_sanctions_check(client_id)
    # Step 2: Adverse media
    adverse_result = run_adverse_media_check(client_id)
    # Step 3: AI summary
    ai_result = run_ai_summary(client_id)

    # Build human-readable combined result
    sr = sanctions_result.get("result", {}).get("screening_result", {})
    ar = adverse_result.get("result", {}).get("ai_analysis", {})
    ai = ai_result.get("result", {})

    _sync_sheets_background()
    return {
        "client_id": client_id,
        "sanctions": {
            "status": sr.get("status", "unknown"),
            "summary": sr.get("summary", ""),
            "sanctions_hit": sr.get("sanctions_hit", False),
            "pep_hit": sr.get("pep_hit", False),
            "adverse_media_hit": sr.get("adverse_media_hit", False),
            "risk_score": sr.get("risk_score", 0),
            "matches": sr.get("matches", []),
            "request_id": sanctions_result.get("result", {}).get("request_id", ""),
        },
        "adverse_media": {
            "has_findings": ar.get("adverse_findings", False),
            "severity": ar.get("severity", "none"),
            "recommendation": ar.get("recommendation", ""),
            "findings": [
                {
                    "headline": f.get("headline", ""),
                    "source": f.get("source", ""),
                    "date": f.get("date"),
                    "relevance": f.get("relevance", ""),
                }
                for f in (ar.get("findings") or [])
            ],
        },
        "ai_summary": {
            "risk_rating": ai.get("risk_rating", "unknown"),
            "accredited_investor": ai.get("accredited_investor_eligible", False),
            "edd_required": ai.get("enhanced_due_diligence_required", False),
            "risk_factors": ai.get("risk_factors", []),
            "edd_reasons": ai.get("edd_reasons", []),
            "review_frequency_years": ai.get("review_frequency_years"),
            "summary": ai.get("summary", ""),
            "recommended_action": ai.get("recommended_action", ""),
            "confidence": ai.get("confidence", 0),
        },
    }


@router.post("/clients/{client_id}/ai-summary")
def run_ai_summary(client_id: str):
    """Generate an OpenAI KYC risk summary for a client."""
    conn = get_db()
    try:
        client = conn.execute(
            "SELECT * FROM kyc_clients WHERE id = ?", (client_id,)
        ).fetchone()
        if not client:
            raise HTTPException(status_code=404, detail="KYC client not found.")

        client = dict(client)

        # Prepare client dict (exclude sensitive fields for AI)
        client_for_ai = {
            k: v for k, v in client.items()
            if k not in ("sanctions_result", "adverse_media_result", "ai_risk_summary")
        }

        try:
            result = openai_service.kyc_risk_summary(
                client_json=client_for_ai,
                sanctions_result=client.get("sanctions_result"),
                adverse_media_result=client.get("adverse_media_result"),
            )
        except RuntimeError as exc:
            raise HTTPException(status_code=422, detail=str(exc))

        summary_text = result.get("summary", "")
        confidence = result.get("confidence", 0.0)

        conn.execute(
            """UPDATE kyc_clients
               SET ai_risk_summary = ?, risk_rating = ?, accredited_investor = ?
               WHERE id = ?""",
            (
                json.dumps(result),
                result.get("risk_rating"),
                1 if result.get("accredited_investor_eligible") else 0,
                client_id,
            ),
        )
        conn.commit()

        _write_audit(
            conn, "kyc_client", client_id, "ai_summary_generated",
            actor="openai", confidence=confidence,
            payload={"risk_rating": result.get("risk_rating")},
        )

        return {"client_id": client_id, "result": result}
    finally:
        conn.close()


@router.post("/clients/{client_id}/generate-writeup")
def generate_rm_writeup(client_id: str):
    """Use OpenAI to generate an RM risk writeup based on available client data."""
    conn = get_db()
    try:
        client = conn.execute("SELECT * FROM kyc_clients WHERE id = ?", (client_id,)).fetchone()
        if not client:
            raise HTTPException(status_code=404, detail="KYC client not found.")
        client = dict(client)
    finally:
        conn.close()

    from backend.services.openai_service import _call_openai

    # Build context from all available data
    client_info = {k: v for k, v in client.items()
                   if k not in ("sanctions_result", "adverse_media_result", "ai_risk_summary")
                   and v is not None}

    sanctions_summary = ""
    if client.get("sanctions_result"):
        try:
            sr_data = json.loads(client["sanctions_result"]) if isinstance(client["sanctions_result"], str) else client["sanctions_result"]
            sr = sr_data.get("screening_result", {})
            sanctions_summary = f"OpenSanctions: {sr.get('status', 'unknown')}, PEP: {sr.get('pep_hit', False)}, Sanctions: {sr.get('sanctions_hit', False)}"
        except Exception:
            pass

    adverse_summary = ""
    if client.get("adverse_media_result"):
        try:
            am = json.loads(client["adverse_media_result"]) if isinstance(client["adverse_media_result"], str) else client["adverse_media_result"]
            adverse_summary = am.get("raw_response", "")[:500] if am.get("raw_response") else "No adverse findings"
        except Exception:
            pass

    prompt = f"""You are an experienced Relationship Manager at a Malaysian fund management company.
Write a professional KYC risk writeup for the compliance team. Cover:
1. Client background and relationship context
2. Source of funds narrative
3. Risk flags observed (or lack thereof)
4. Your onboarding recommendation

Client data: {json.dumps(client_info, default=str)}
Screening: {sanctions_summary}
Adverse media: {adverse_summary}

Write 3-5 paragraphs. Professional tone. Be specific about the client."""

    writeup = _call_openai(prompt, "Generate the RM risk writeup.", max_tokens=1000)
    return {"client_id": client_id, "writeup": writeup}


@router.post("/clients/{client_id}/submit")
def submit_kyc_client(client_id: str):
    """RM submits a KYC case to Compliance for review."""
    conn = get_db()
    try:
        client = conn.execute(
            "SELECT * FROM kyc_clients WHERE id = ?", (client_id,)
        ).fetchone()
        if not client:
            raise HTTPException(status_code=404, detail="KYC client not found.")
        if dict(client)["status"] not in ("in_progress", "rejected"):
            raise HTTPException(status_code=409, detail="Only in_progress or rejected cases can be submitted.")

        now = datetime.now(timezone.utc).isoformat()
        conn.execute(
            "UPDATE kyc_clients SET status = 'submitted', rejection_reason = NULL WHERE id = ?",
            (client_id,),
        )
        conn.commit()
        _write_audit(conn, "kyc_client", client_id, "submitted_to_compliance", actor="relationship-manager")
        row = conn.execute("SELECT * FROM kyc_clients WHERE id = ?", (client_id,)).fetchone()
        _sync_sheets_background()
        return dict(row)
    finally:
        conn.close()


@router.post("/clients/{client_id}/reject")
def reject_kyc_client(client_id: str, body: RejectKYCRequest):
    """Compliance rejects a KYC case with an optional reason returned to the RM."""
    conn = get_db()
    try:
        client = conn.execute(
            "SELECT * FROM kyc_clients WHERE id = ?", (client_id,)
        ).fetchone()
        if not client:
            raise HTTPException(status_code=404, detail="KYC client not found.")

        now = datetime.now(timezone.utc).isoformat()
        conn.execute(
            """UPDATE kyc_clients
               SET status = 'rejected', reviewed_by = ?, reviewed_at = ?, rejection_reason = ?
               WHERE id = ?""",
            (body.reviewed_by, now, body.rejection_reason, client_id),
        )
        conn.commit()
        _write_audit(conn, "kyc_client", client_id, "rejected",
                     actor=body.reviewed_by,
                     reason=body.rejection_reason or "")
        row = conn.execute("SELECT * FROM kyc_clients WHERE id = ?", (client_id,)).fetchone()
        _sync_sheets_background()
        return dict(row)
    finally:
        conn.close()


@router.post("/clients/{client_id}/approve")
def approve_kyc_client(client_id: str, body: ApproveKYCRequest):
    """Approve a KYC client — enforces all guardrails."""
    conn = get_db()
    try:
        client = conn.execute(
            "SELECT * FROM kyc_clients WHERE id = ?", (client_id,)
        ).fetchone()
        if not client:
            raise HTTPException(status_code=404, detail="KYC client not found.")

        client = dict(client)

        # Guardrail: sanctions must be done
        ok, reason = guardrails.check_sanctions_complete(client.get("sanctions_result"))
        if not ok:
            raise HTTPException(status_code=422, detail=reason)

        # Guardrail: adverse media must be done
        ok, reason = guardrails.check_adverse_media_complete(client.get("adverse_media_result"))
        if not ok:
            raise HTTPException(status_code=422, detail=reason)

        # Guardrail: KYC confidence
        ai_summary = client.get("ai_risk_summary")
        confidence = None
        if ai_summary:
            try:
                parsed = json.loads(ai_summary)
                confidence = parsed.get("confidence")
            except (json.JSONDecodeError, AttributeError):
                pass

        ok, reason = guardrails.check_kyc_confidence(confidence)
        if not ok:
            raise HTTPException(status_code=422, detail=reason)

        now = datetime.now(timezone.utc).isoformat()
        conn.execute(
            """UPDATE kyc_clients
               SET status = 'approved', reviewed_by = ?, reviewed_at = ?
               WHERE id = ?""",
            (body.reviewed_by, now, client_id),
        )
        conn.commit()

        _write_audit(
            conn, "kyc_client", client_id, "approved",
            actor=body.reviewed_by,
            confidence=confidence or 0.0,
        )

        row = conn.execute("SELECT * FROM kyc_clients WHERE id = ?", (client_id,)).fetchone()
        _sync_sheets_background()
        return dict(row)
    finally:
        conn.close()
