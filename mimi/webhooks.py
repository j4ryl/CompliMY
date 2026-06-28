"""Webhook endpoints for cross-team integration."""
import json
import logging
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional

from mimi.db import insert_deal, get_pipeline_summary
from backend.db import get_db

logger = logging.getLogger(__name__)

router = APIRouter(tags=["mimi"])


class NewLeadRequest(BaseModel):
    company_name: str
    person_name: str = ""
    nationality: str = ""
    deal_size: str = ""
    posted_by: str = "api"


@router.post("/new-lead")
def create_lead(body: NewLeadRequest):
    """Cross-team endpoint: create a new deal and run KYC."""
    from backend.services.opensanctions_service import sanctions_check

    deal = insert_deal({
        "company_name": body.company_name,
        "contact_person": body.person_name,
        "notes": f"Via API by {body.posted_by}. Nationality: {body.nationality}. Size: {body.deal_size}",
    })

    # Quick KYC
    contact = body.person_name or body.company_name
    sanctions = sanctions_check(full_name=contact, nationality=body.nationality or None)
    sr = sanctions.get("screening_result", {})
    risk = "high" if sr.get("sanctions_hit") or sr.get("pep_hit") else "low"

    from mimi.db import update_deal
    update_deal(deal["id"], {"kyc_status": "screened", "kyc_risk": risk})

    return {
        "deal_id": deal["id"],
        "kyc_id": None,
        "risk": risk,
        "cleared": risk == "low",
        "summary": sr.get("summary", ""),
    }


@router.get("/compliance-status/{name}")
def get_compliance_status(name: str):
    """Cross-team endpoint: check KYC status for a person."""
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT id, full_name, status, risk_rating FROM kyc_clients WHERE full_name LIKE ? LIMIT 1",
            (f"%{name}%",),
        ).fetchone()

        if not row:
            return {"found": False, "name": name, "message": "No KYC record found"}

        r = dict(row)
        return {
            "found": True,
            "kyc_id": r["id"],
            "name": r["full_name"],
            "risk_rating": r.get("risk_rating", "unknown"),
            "status": r["status"],
            "cleared_for_deal": r["status"] == "approved",
        }
    finally:
        conn.close()


@router.get("/pipeline-summary")
def pipeline_summary():
    """Cross-team endpoint: deal pipeline overview."""
    return get_pipeline_summary()


@router.post("/trigger-briefing")
def trigger_briefing():
    """Manually trigger the weekly briefing post to the configured review channel."""
    import os
    from slack_sdk import WebClient
    from mimi.handlers.briefing import post_weekly_briefing

    token = os.getenv("SLACK_DEAL_INTAKE_BOT_TOKEN")
    if not token:
        raise HTTPException(status_code=500, detail="SLACK_DEAL_INTAKE_BOT_TOKEN not set")

    client = WebClient(token=token)
    post_weekly_briefing(client)
    return {"status": "posted", "channel": os.getenv("SLACK_WEEKLY_REVIEW_CHANNEL_ID")}
