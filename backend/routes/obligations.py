import json
import logging
from datetime import datetime, timezone, date
from typing import Optional
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query

from backend.db import get_db
from backend.models import (
    ObligationCreate,
    ObligationUpdate,
    CompleteObligationRequest,
    SnoozeObligationRequest,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["obligations"])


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


@router.get("/obligations")
def list_obligations(
    jurisdiction: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    days_ahead: Optional[int] = Query(None),
):
    """List obligations with optional filters."""
    conn = get_db()
    try:
        query = "SELECT * FROM obligations WHERE 1=1"
        params = []

        if jurisdiction:
            query += " AND jurisdiction = ?"
            params.append(jurisdiction)
        if status:
            query += " AND status = ?"
            params.append(status)
        if days_ahead is not None:
            cutoff = date.today()
            from datetime import timedelta
            cutoff_str = (cutoff + timedelta(days=days_ahead)).isoformat()
            today_str = cutoff.isoformat()
            query += " AND next_deadline <= ? AND next_deadline >= ?"
            params.extend([cutoff_str, today_str])

        query += " ORDER BY next_deadline ASC"

        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


@router.post("/obligations")
def create_obligation(body: ObligationCreate):
    """Create a new obligation."""
    conn = get_db()
    try:
        ob_id = f"OBL-{uuid4().hex[:8].upper()}"
        now = datetime.now(timezone.utc).isoformat()

        conn.execute(
            """INSERT INTO obligations
               (id, title, type, jurisdiction, frequency, next_deadline, owner,
                status, regulation_id, form_reference, notes, priority, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                ob_id, body.title, body.type, body.jurisdiction,
                body.frequency, body.next_deadline, body.owner,
                body.status or "pending", body.regulation_id,
                body.form_reference, body.notes, body.priority or 5, now,
            ),
        )
        conn.commit()

        _write_audit(conn, "obligation", ob_id, "created", payload=body.model_dump())

        row = conn.execute("SELECT * FROM obligations WHERE id = ?", (ob_id,)).fetchone()
        return dict(row)
    finally:
        conn.close()


@router.patch("/obligations/{obligation_id}")
def update_obligation(obligation_id: str, body: ObligationUpdate):
    """Update an obligation."""
    conn = get_db()
    try:
        ob = conn.execute(
            "SELECT id FROM obligations WHERE id = ?", (obligation_id,)
        ).fetchone()
        if not ob:
            raise HTTPException(status_code=404, detail="Obligation not found.")

        updates = {k: v for k, v in body.model_dump().items() if v is not None}
        if not updates:
            raise HTTPException(status_code=400, detail="No fields to update.")

        set_clause = ", ".join(f"{k} = ?" for k in updates.keys())
        params = list(updates.values()) + [obligation_id]
        conn.execute(f"UPDATE obligations SET {set_clause} WHERE id = ?", params)
        conn.commit()

        _write_audit(conn, "obligation", obligation_id, "updated", payload=updates)

        row = conn.execute("SELECT * FROM obligations WHERE id = ?", (obligation_id,)).fetchone()
        return dict(row)
    finally:
        conn.close()


@router.post("/obligations/{obligation_id}/complete")
def complete_obligation(obligation_id: str, body: CompleteObligationRequest):
    """Mark an obligation as complete."""
    conn = get_db()
    try:
        ob = conn.execute(
            "SELECT id FROM obligations WHERE id = ?", (obligation_id,)
        ).fetchone()
        if not ob:
            raise HTTPException(status_code=404, detail="Obligation not found.")

        now = datetime.now(timezone.utc).isoformat()
        conn.execute(
            """UPDATE obligations
               SET status = 'compliant', completed_at = ?
               WHERE id = ?""",
            (now, obligation_id),
        )
        conn.commit()

        _write_audit(
            conn, "obligation", obligation_id, "completed",
            actor=body.completed_by,
        )

        row = conn.execute("SELECT * FROM obligations WHERE id = ?", (obligation_id,)).fetchone()
        return dict(row)
    finally:
        conn.close()


@router.post("/obligations/{obligation_id}/snooze")
def snooze_obligation(obligation_id: str, body: SnoozeObligationRequest):
    """Snooze an obligation (priority=9)."""
    conn = get_db()
    try:
        ob = conn.execute(
            "SELECT id FROM obligations WHERE id = ?", (obligation_id,)
        ).fetchone()
        if not ob:
            raise HTTPException(status_code=404, detail="Obligation not found.")

        conn.execute(
            "UPDATE obligations SET priority = 9, snoozed_reason = ? WHERE id = ?",
            (body.reason, obligation_id),
        )
        conn.commit()

        _write_audit(
            conn, "obligation", obligation_id, "snoozed",
            reason=body.reason,
        )

        row = conn.execute("SELECT * FROM obligations WHERE id = ?", (obligation_id,)).fetchone()
        return dict(row)
    finally:
        conn.close()


@router.get("/compliance/score")
def compliance_score():
    """
    Calculate compliance score.
    Score = (compliant_count / total_non_snoozed) * 100
    Breakdown by jurisdiction and by type.
    """
    conn = get_db()
    try:
        all_obs = conn.execute(
            "SELECT * FROM obligations WHERE priority != 9"
        ).fetchall()
        all_obs = [dict(r) for r in all_obs]

        total = len(all_obs)
        if total == 0:
            return {"score": 100.0, "breakdown": {"by_jurisdiction": {}, "by_type": {}}}

        compliant = [o for o in all_obs if o["status"] == "compliant"]
        score = round(len(compliant) / total * 100, 1)

        # Breakdown by jurisdiction
        by_jurisdiction = {}
        for ob in all_obs:
            jur = ob.get("jurisdiction") or "UNKNOWN"
            if jur not in by_jurisdiction:
                by_jurisdiction[jur] = {"total": 0, "compliant": 0, "overdue": 0, "pending": 0}
            by_jurisdiction[jur]["total"] += 1
            st = ob.get("status", "pending")
            if st == "compliant":
                by_jurisdiction[jur]["compliant"] += 1
            elif st == "overdue":
                by_jurisdiction[jur]["overdue"] += 1
            else:
                by_jurisdiction[jur]["pending"] += 1

        # Breakdown by type
        by_type = {}
        for ob in all_obs:
            t = ob.get("type") or "UNKNOWN"
            if t not in by_type:
                by_type[t] = {"total": 0, "compliant": 0, "overdue": 0, "pending": 0}
            by_type[t]["total"] += 1
            st = ob.get("status", "pending")
            if st == "compliant":
                by_type[t]["compliant"] += 1
            elif st == "overdue":
                by_type[t]["overdue"] += 1
            else:
                by_type[t]["pending"] += 1

        return {
            "score": score,
            "total": total,
            "compliant": len(compliant),
            "overdue": len([o for o in all_obs if o["status"] == "overdue"]),
            "pending": len([o for o in all_obs if o["status"] == "pending"]),
            "breakdown": {
                "by_jurisdiction": by_jurisdiction,
                "by_type": by_type,
            },
        }
    finally:
        conn.close()


@router.get("/compliance/status")
def compliance_status(
    fund: Optional[str] = Query(None),
    entity: Optional[str] = Query(None),
):
    """
    Get compliance status overview.
    """
    conn = get_db()
    try:
        query = "SELECT * FROM obligations WHERE 1=1"
        params = []

        if entity:
            query += " AND jurisdiction = ?"
            params.append(entity)

        rows = conn.execute(query, params).fetchall()
        obligations = [dict(r) for r in rows]

        today = date.today().isoformat()
        overdue = [o for o in obligations if o.get("next_deadline") and o["next_deadline"] < today
                   and o["status"] not in ("compliant",) and o.get("priority") != 9]
        upcoming = [o for o in obligations if o.get("next_deadline") and o["next_deadline"] >= today
                    and o["status"] not in ("compliant",) and o.get("priority") != 9]

        return {
            "fund": fund,
            "entity": entity,
            "total_obligations": len(obligations),
            "overdue": len(overdue),
            "upcoming": len(upcoming),
            "overdue_items": overdue[:10],
            "upcoming_items": upcoming[:10],
        }
    finally:
        conn.close()
