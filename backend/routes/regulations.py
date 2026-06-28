import json
import logging
from datetime import datetime, timezone
from typing import Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.db import get_db
from backend.models import DismissRequest
from backend.services import guardrails, lifecycle, scraper

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/regulations", tags=["regulations"])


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


@router.post("/scrape")
def trigger_scrape():
    """Manually trigger a scrape of all configured regulatory sources."""
    try:
        result = scraper.scrape_all()

        # Trigger lifecycle for each newly scraped regulation
        lifecycle_results = []
        for source_name, source_result in result.get("by_source", {}).items():
            for reg_id in source_result.get("ids", []):
                try:
                    lc = lifecycle.run_full_lifecycle(reg_id)
                    lifecycle_results.append(lc)
                except Exception as exc:
                    logger.warning("Lifecycle error for %s: %s", reg_id, exc)

        return {
            "status": "complete",
            "scrape_summary": result,
            "lifecycle_count": len(lifecycle_results),
        }
    except Exception as exc:
        logger.error("Scrape error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/scrape-relevant")
def trigger_scrape_relevant():
    """Scrape Malaysia sources and run lifecycle with parallel AI calls."""
    from concurrent.futures import ThreadPoolExecutor, as_completed

    try:
        result = scraper.scrape_relevant()

        reg_ids = result.get("ids", [])
        lifecycle_results = []

        # Process regulations in parallel (3 at a time to avoid rate limits)
        def process_one(reg_id: str):
            try:
                return lifecycle.run_full_lifecycle(reg_id)
            except Exception as exc:
                logger.warning("Lifecycle error for %s: %s", reg_id, exc)
                return None

        with ThreadPoolExecutor(max_workers=3) as executor:
            futures = {executor.submit(process_one, rid): rid for rid in reg_ids}
            for future in as_completed(futures):
                res = future.result()
                if res:
                    lifecycle_results.append(res)

        return {
            "status": "complete",
            "new_regulations": result["total_new"],
            "lifecycle_count": len(lifecycle_results),
            "regulation_ids": reg_ids,
        }
    except Exception as exc:
        logger.error("Relevant scrape error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/reset")
def reset_regulations():
    """Reset regulations and diffs, then restore the deterministic demo regulation."""
    conn = get_db()
    try:
        from backend.data import seed_demo

        conn.execute("PRAGMA foreign_keys = OFF")
        diffs_deleted = conn.execute("DELETE FROM document_diffs").rowcount
        regs_deleted = conn.execute("DELETE FROM regulations").rowcount
        conn.execute("UPDATE documents SET google_doc_id = NULL, google_doc_url = NULL")
        conn.execute("PRAGMA foreign_keys = ON")
        conn.commit()
        seed_demo.run(conn, force_reset=True)
        return {
            "status": "reset",
            "regulations_deleted": regs_deleted,
            "diffs_deleted": diffs_deleted,
            "demo_reseeded": True,
        }
    finally:
        conn.close()


@router.get("")
def list_regulations(
    source: Optional[str] = Query(None),
    tier: Optional[int] = Query(None),
    impact: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=500),
):
    """List regulations with optional filters."""
    conn = get_db()
    try:
        query = "SELECT * FROM regulations WHERE 1=1"
        params = []

        if source:
            query += " AND source = ?"
            params.append(source)
        if tier is not None:
            query += " AND tier = ?"
            params.append(tier)
        if impact:
            query += " AND impact_level = ?"
            params.append(impact)
        if status:
            query += " AND status = ?"
            params.append(status)

        query += " ORDER BY scraped_at DESC LIMIT ?"
        params.append(limit)

        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


@router.get("/{regulation_id}")
def get_regulation(regulation_id: str):
    """Get a single regulation with its associated diffs."""
    conn = get_db()
    try:
        reg = conn.execute(
            "SELECT * FROM regulations WHERE id = ?", (regulation_id,)
        ).fetchone()

        if not reg:
            raise HTTPException(status_code=404, detail="Regulation not found.")

        reg_dict = dict(reg)

        diffs = conn.execute(
            "SELECT * FROM document_diffs WHERE regulation_id = ? ORDER BY created_at",
            (regulation_id,),
        ).fetchall()

        reg_dict["diffs"] = [dict(d) for d in diffs]
        return reg_dict
    finally:
        conn.close()


@router.post("/{regulation_id}/analyse")
def analyse_regulation(regulation_id: str):
    """Run OpenAI impact assessment for a regulation."""
    conn = get_db()
    try:
        reg = conn.execute(
            "SELECT id FROM regulations WHERE id = ?", (regulation_id,)
        ).fetchone()
        if not reg:
            raise HTTPException(status_code=404, detail="Regulation not found.")
    finally:
        conn.close()

    try:
        result = lifecycle.run_impact_assessment(regulation_id)
        return {
            "status": "assessed",
            "regulation_id": regulation_id,
            "impact_level": result.get("impact_level"),
            "confidence": result.get("confidence"),
            "summary": result.get("impact_summary"),
            "affected_doc_id": result.get("affected_doc_id"),
            "affected_areas": result.get("affected_areas"),
        }
    except RuntimeError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        logger.error("Analysis error: %s", exc)
        raise HTTPException(status_code=422, detail=str(exc))


@router.post("/{regulation_id}/generate-diffs")
def generate_diffs(regulation_id: str):
    """Generate paragraph diffs for a Tier 1 regulation (after impact assessment)."""
    conn = get_db()
    try:
        reg = conn.execute(
            "SELECT tier, confidence FROM regulations WHERE id = ?", (regulation_id,)
        ).fetchone()
        if not reg:
            raise HTTPException(status_code=404, detail="Regulation not found.")

        ok, reason = guardrails.check_tier_allows_diffs(reg["tier"])
        if not ok:
            raise HTTPException(status_code=422, detail=reason)

        ok, reason = guardrails.check_impact_confidence(reg["confidence"])
        if not ok:
            raise HTTPException(status_code=422, detail=reason)
    finally:
        conn.close()

    try:
        diff_ids = lifecycle.run_diff_generation(regulation_id)
        return {
            "status": "diffs_generated",
            "regulation_id": regulation_id,
            "diff_count": len(diff_ids),
            "diff_ids": diff_ids,
        }
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        logger.error("Diff generation error: %s", exc)
        raise HTTPException(status_code=422, detail=str(exc))


@router.post("/{regulation_id}/dismiss")
def dismiss_regulation(regulation_id: str, body: DismissRequest):
    """Mark a regulation as not relevant."""
    conn = get_db()
    try:
        reg = conn.execute(
            "SELECT id FROM regulations WHERE id = ?", (regulation_id,)
        ).fetchone()
        if not reg:
            raise HTTPException(status_code=404, detail="Regulation not found.")

        conn.execute(
            "UPDATE regulations SET status = 'dismissed' WHERE id = ?",
            (regulation_id,),
        )
        conn.commit()

        _write_audit(
            conn, "regulation", regulation_id, "dismissed",
            reason=body.reason,
        )

        return {"status": "dismissed", "regulation_id": regulation_id}
    finally:
        conn.close()
