import json
import logging
from datetime import datetime, timezone
from typing import Optional
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query

from backend.db import get_db
from backend.models import (
    AcceptDiffRequest,
    AcceptEditedDiffRequest,
    RejectDiffRequest,
    UndoDiffRequest,
)
from backend.services import guardrails

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/diffs", tags=["diffs"])


def _rebuild_doc_content(conn, doc_id: str, updated_by: str):
    """Reconstruct documents.content from document_paragraphs and save it."""
    rows = conn.execute(
        """SELECT heading_level, text FROM document_paragraphs
           WHERE doc_id = ? AND is_deleted = 0
           ORDER BY order_index""",
        (doc_id,),
    ).fetchall()
    lines = []
    for row in rows:
        level = row["heading_level"] or 0
        text = row["text"] or ""
        prefix = {1: "# ", 2: "## ", 3: "### "}.get(level, "")
        lines.append(f"{prefix}{text}")
    content = "\n".join(lines)
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        "UPDATE documents SET content = ?, last_updated = ?, updated_by = ? WHERE id = ?",
        (content, now, updated_by, doc_id),
    )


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


@router.get("")
def list_diffs(
    regulation_id: Optional[str] = Query(None),
    doc_id: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
):
    """List document diffs with optional filters."""
    conn = get_db()
    try:
        query = "SELECT * FROM document_diffs WHERE 1=1"
        params = []

        if regulation_id:
            query += " AND regulation_id = ?"
            params.append(regulation_id)
        if doc_id:
            query += " AND doc_id = ?"
            params.append(doc_id)
        if status:
            query += " AND status = ?"
            params.append(status)

        query += " ORDER BY created_at DESC"
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


@router.post("/{diff_id}/accept")
def accept_diff(diff_id: str, body: AcceptDiffRequest):
    """Accept a diff — applies proposed_text to the paragraph."""
    conn = get_db()
    try:
        diff = conn.execute(
            "SELECT * FROM document_diffs WHERE id = ?", (diff_id,)
        ).fetchone()
        if not diff:
            raise HTTPException(status_code=404, detail="Diff not found.")

        diff = dict(diff)
        if diff["status"] != "pending":
            raise HTTPException(
                status_code=409,
                detail=f"Diff is already in status '{diff['status']}'.",
            )

        now = datetime.now(timezone.utc).isoformat()

        # Apply change to paragraph
        para_id = diff.get("paragraph_id")
        change_type = diff.get("change_type", "modify")
        proposed_text = diff.get("proposed_text", "")

        if change_type == "modify" and para_id:
            conn.execute(
                "UPDATE document_paragraphs SET text = ?, last_updated = ?, updated_by = ? WHERE id = ?",
                (proposed_text, now, body.reviewed_by, para_id),
            )
            # Update document version
            doc_id = diff.get("doc_id")
            if doc_id:
                conn.execute(
                    "UPDATE documents SET version = version + 1, last_updated = ?, updated_by = ? WHERE id = ?",
                    (now, body.reviewed_by, doc_id),
                )

        elif change_type == "delete" and para_id:
            conn.execute(
                "UPDATE document_paragraphs SET is_deleted = 1, last_updated = ?, updated_by = ? WHERE id = ?",
                (now, body.reviewed_by, para_id),
            )
            doc_id = diff.get("doc_id")
            if doc_id:
                conn.execute(
                    "UPDATE documents SET version = version + 1, last_updated = ?, updated_by = ? WHERE id = ?",
                    (now, body.reviewed_by, doc_id),
                )

        elif change_type == "insert":
            # Insert a new paragraph after the reference paragraph
            doc_id = diff.get("doc_id")
            if doc_id and proposed_text:
                new_para_id = f"{doc_id}-P-{uuid4().hex[:6].upper()}"

                # Determine order_index
                if para_id:
                    ref_para = conn.execute(
                        "SELECT order_index FROM document_paragraphs WHERE id = ?", (para_id,)
                    ).fetchone()
                    # Find next paragraph
                    next_para = conn.execute(
                        """SELECT order_index FROM document_paragraphs
                           WHERE doc_id = ? AND order_index > ? AND is_deleted = 0
                           ORDER BY order_index LIMIT 1""",
                        (doc_id, ref_para["order_index"] if ref_para else 0),
                    ).fetchone()
                    if ref_para and next_para:
                        new_order = (ref_para["order_index"] + next_para["order_index"]) / 2
                    elif ref_para:
                        new_order = ref_para["order_index"] + 1.0
                    else:
                        new_order = 1.0
                else:
                    new_order = 0.5

                conn.execute(
                    """INSERT INTO document_paragraphs
                       (id, doc_id, order_index, heading_level, text, is_deleted, last_updated, updated_by)
                       VALUES (?, ?, ?, 0, ?, 0, ?, ?)""",
                    (new_para_id, doc_id, new_order, proposed_text, now, body.reviewed_by),
                )
                conn.execute(
                    "UPDATE documents SET version = version + 1, last_updated = ?, updated_by = ? WHERE id = ?",
                    (now, body.reviewed_by, doc_id),
                )

        # Update diff status
        conn.execute(
            """UPDATE document_diffs
               SET status = 'accepted', final_text = ?, reviewed_by = ?, reviewed_at = ?
               WHERE id = ?""",
            (proposed_text, body.reviewed_by, now, diff_id),
        )

        # Rebuild raw document content so the editor reflects the change
        doc_id = diff.get("doc_id")
        if doc_id:
            _rebuild_doc_content(conn, doc_id, body.reviewed_by)

        conn.commit()

        _write_audit(
            conn, "diff", diff_id, "accepted",
            actor=body.reviewed_by,
            confidence=diff.get("confidence", 1.0),
        )

        row = conn.execute("SELECT * FROM document_diffs WHERE id = ?", (diff_id,)).fetchone()
        return dict(row)
    finally:
        conn.close()


@router.post("/{diff_id}/accept-edited")
def accept_edited_diff(diff_id: str, body: AcceptEditedDiffRequest):
    """Accept a diff with edited final text."""
    conn = get_db()
    try:
        diff = conn.execute(
            "SELECT * FROM document_diffs WHERE id = ?", (diff_id,)
        ).fetchone()
        if not diff:
            raise HTTPException(status_code=404, detail="Diff not found.")

        diff = dict(diff)
        if diff["status"] != "pending":
            raise HTTPException(
                status_code=409,
                detail=f"Diff is already in status '{diff['status']}'.",
            )

        now = datetime.now(timezone.utc).isoformat()
        para_id = diff.get("paragraph_id")

        # Apply edited text to paragraph
        if para_id:
            conn.execute(
                "UPDATE document_paragraphs SET text = ?, last_updated = ?, updated_by = ? WHERE id = ?",
                (body.final_text, now, body.reviewed_by, para_id),
            )
            doc_id = diff.get("doc_id")
            if doc_id:
                conn.execute(
                    "UPDATE documents SET version = version + 1, last_updated = ?, updated_by = ? WHERE id = ?",
                    (now, body.reviewed_by, doc_id),
                )

        conn.execute(
            """UPDATE document_diffs
               SET status = 'accepted_edited', final_text = ?, reviewed_by = ?, reviewed_at = ?
               WHERE id = ?""",
            (body.final_text, body.reviewed_by, now, diff_id),
        )

        # Rebuild raw document content so the editor reflects the change
        doc_id = diff.get("doc_id")
        if doc_id:
            _rebuild_doc_content(conn, doc_id, body.reviewed_by)

        conn.commit()

        _write_audit(
            conn, "diff", diff_id, "accepted_edited",
            actor=body.reviewed_by,
            confidence=diff.get("confidence", 1.0),
        )

        row = conn.execute("SELECT * FROM document_diffs WHERE id = ?", (diff_id,)).fetchone()
        return dict(row)
    finally:
        conn.close()


@router.post("/{diff_id}/reject")
def reject_diff(diff_id: str, body: RejectDiffRequest):
    """Reject a diff."""
    conn = get_db()
    try:
        diff = conn.execute(
            "SELECT * FROM document_diffs WHERE id = ?", (diff_id,)
        ).fetchone()
        if not diff:
            raise HTTPException(status_code=404, detail="Diff not found.")

        diff = dict(diff)
        if diff["status"] != "pending":
            raise HTTPException(
                status_code=409,
                detail=f"Diff is already in status '{diff['status']}'.",
            )

        now = datetime.now(timezone.utc).isoformat()

        conn.execute(
            """UPDATE document_diffs
               SET status = 'rejected', reviewed_by = ?, reviewed_at = ?
               WHERE id = ?""",
            (body.reviewed_by, now, diff_id),
        )
        conn.commit()

        _write_audit(
            conn, "diff", diff_id, "rejected",
            actor=body.reviewed_by,
            reason=body.reason,
            confidence=diff.get("confidence", 1.0),
        )

        row = conn.execute("SELECT * FROM document_diffs WHERE id = ?", (diff_id,)).fetchone()
        return dict(row)
    finally:
        conn.close()


@router.post("/{diff_id}/undo")
def undo_diff(diff_id: str, body: UndoDiffRequest):
    """Undo an accepted diff — restores original paragraph text and sets status back to pending."""
    conn = get_db()
    try:
        diff = conn.execute(
            "SELECT * FROM document_diffs WHERE id = ?", (diff_id,)
        ).fetchone()
        if not diff:
            raise HTTPException(status_code=404, detail="Diff not found.")

        diff = dict(diff)
        if diff["status"] not in ("accepted", "accepted_edited", "rejected"):
            raise HTTPException(
                status_code=409,
                detail=f"Only accepted or rejected diffs can be undone (current status: '{diff['status']}').",
            )

        now = datetime.now(timezone.utc).isoformat()
        para_id = diff.get("paragraph_id")
        original_text = diff.get("original_text", "")

        # Restore original paragraph text only if the diff was accepted (rejected never changed anything)
        if diff["status"] in ("accepted", "accepted_edited") and para_id and original_text is not None:
            conn.execute(
                "UPDATE document_paragraphs SET text = ?, last_updated = ?, updated_by = ? WHERE id = ?",
                (original_text, now, body.reviewed_by, para_id),
            )
            doc_id = diff.get("doc_id")
            if doc_id:
                _rebuild_doc_content(conn, doc_id, body.reviewed_by)
                conn.execute(
                    "UPDATE documents SET version = version + 1 WHERE id = ?",
                    (doc_id,),
                )

        # Reset diff back to pending
        conn.execute(
            """UPDATE document_diffs
               SET status = 'pending', final_text = NULL, reviewed_by = NULL, reviewed_at = NULL
               WHERE id = ?""",
            (diff_id,),
        )
        conn.commit()

        _write_audit(
            conn, "diff", diff_id, "undone",
            actor=body.reviewed_by,
            confidence=diff.get("confidence", 1.0),
        )

        row = conn.execute("SELECT * FROM document_diffs WHERE id = ?", (diff_id,)).fetchone()
        return dict(row)
    finally:
        conn.close()
