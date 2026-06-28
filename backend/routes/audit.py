from typing import Optional

from fastapi import APIRouter, Query

from backend.db import get_db

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("")
def get_audit_log(
    entity_type: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=1000),
):
    """Retrieve audit log entries."""
    conn = get_db()
    try:
        query = "SELECT * FROM audit_log WHERE 1=1"
        params = []

        if entity_type:
            query += " AND entity_type = ?"
            params.append(entity_type)

        query += " ORDER BY ts DESC LIMIT ?"
        params.append(limit)

        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()
