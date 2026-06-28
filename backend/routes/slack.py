import json
import logging
import os
import threading
from datetime import date, datetime, timedelta, timezone
from typing import Optional
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request, Response

from backend.db import get_db
from backend.services import openai_service
from backend.services.slack_service import (
    store_slack_message,
    post_message_to_thread,
    send_regulation_alert,
    slack_config_status,
    verify_slack_signature,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/slack", tags=["slack"])

# Track processed event IDs to prevent duplicate replies from Slack retries
_processed_events: set = set()
_MAX_PROCESSED = 1000


def _require_demo_api_key(request: Request):
    expected = os.getenv("SECRET_KEY", "changeme-dev-key")
    provided = request.headers.get("X-API-Key") or request.query_params.get("api_key")
    if provided != expected:
        raise HTTPException(status_code=401, detail="Invalid or missing X-API-Key.")


@router.get("/setup")
def slack_setup_status():
    """Return non-secret Slack setup status for the POC checklist."""
    return slack_config_status()


@router.post("/test-alert")
async def slack_test_alert(request: Request):
    """Send a deterministic Malaysia POC alert to Slack if webhook config is present."""
    _require_demo_api_key(request)
    status = slack_config_status()
    if not status["compliance_bot_ready"]:
        return {
            "sent": False,
            "message": "Mimi's Slack compliance alert flow is not fully configured.",
            "setup": status,
        }

    sent = send_regulation_alert(
        regulation_id="REG-DEMO0001",
        title="Malaysia CMSL Compliance Update - AML/CFT, Regulatory Change and PDPA Controls",
        source="SC Malaysia / BNM",
        document_title="Malaysia Compliance Manual",
        impact_summary=(
            "POC test alert: high-impact Malaysia compliance update detected. "
            "Review proposed AML/CFT, STR decision and PDPA KYC data handling changes in CompliMY."
        ),
        recommended_action="Open CompliMY, review pending document diffs, and record approval in the audit trail.",
        raw_url="https://www.sc.com.my/regulation/guidelines",
    )
    return {"sent": sent, "setup": status}


@router.post("/events")
async def slack_events(request: Request):
    """Handle Slack event webhook (messages, challenge).
    Returns 200 immediately and processes in background to avoid Slack 3s timeout."""
    body_bytes = await request.body()

    # Signature verification
    timestamp = request.headers.get("X-Slack-Request-Timestamp", "")
    signature = request.headers.get("X-Slack-Signature", "")

    if not verify_slack_signature(body_bytes, timestamp, signature):
        raise HTTPException(status_code=403, detail="Invalid Slack signature.")

    try:
        payload = json.loads(body_bytes)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid JSON payload.")

    # Handle URL verification challenge
    if payload.get("type") == "url_verification":
        return {"challenge": payload.get("challenge")}

    event = payload.get("event", {})
    event_type = event.get("type")

    if event_type == "message":
        # Ignore bot messages (prevent loops)
        if event.get("bot_id") or event.get("subtype") == "bot_message":
            return Response(status_code=200)

        # Deduplicate — Slack retries if we don't respond in 3s
        event_id = event.get("client_msg_id") or event.get("ts", "")
        if event_id in _processed_events:
            return Response(status_code=200)
        _processed_events.add(event_id)
        if len(_processed_events) > _MAX_PROCESSED:
            _processed_events.clear()

        text = event.get("text", "")
        user_id = event.get("user")
        channel_id = event.get("channel", "")
        ts = event.get("ts", "")
        thread_ts = event.get("thread_ts", ts)

        # Return 200 immediately, process in background
        # This prevents Slack from retrying (3s timeout)
        threading.Thread(
            target=_process_slack_message,
            args=(text, user_id, channel_id, ts, thread_ts),
            daemon=True,
        ).start()

    return Response(status_code=200)


def _process_slack_message(text: str, user_id: str, channel_id: str, ts: str, thread_ts: str):
    """Process a Slack message in background thread."""
    try:
        conn = get_db()
        try:
            # Store inbound message
            store_slack_message(
                conn=conn,
                thread_id=thread_ts,
                channel_id=channel_id,
                text=text,
                direction="inbound",
                user_slack_id=user_id,
                ts=ts,
            )

            # Fetch thread history
            thread_rows = conn.execute(
                """SELECT text, direction, user_slack_id, created_at
                   FROM slack_messages
                   WHERE thread_id = ? ORDER BY created_at""",
                (thread_ts,),
            ).fetchall()
            thread_history = [dict(r) for r in thread_rows]

            # Fetch compliance context
            today = date.today().isoformat()
            overdue_rows = conn.execute(
                """SELECT id, title, next_deadline, jurisdiction, status
                   FROM obligations
                   WHERE next_deadline < ? AND status != 'compliant' AND priority != 9
                   ORDER BY next_deadline LIMIT 10""",
                (today,),
            ).fetchall()
            overdue = [dict(r) for r in overdue_rows]

            cutoff = (date.today() + timedelta(days=14)).isoformat()
            upcoming_rows = conn.execute(
                """SELECT id, title, next_deadline, jurisdiction, status
                   FROM obligations
                   WHERE next_deadline >= ? AND next_deadline <= ? AND status != 'compliant'
                   ORDER BY next_deadline LIMIT 10""",
                (today, cutoff),
            ).fetchall()
            upcoming = [dict(r) for r in upcoming_rows]

            recent_regs = conn.execute(
                """SELECT id, source, title, impact_level, impact_summary
                   FROM regulations
                   WHERE impact_level IN ('high', 'medium')
                   ORDER BY scraped_at DESC LIMIT 5""",
            ).fetchall()
            recent_regs_list = [dict(r) for r in recent_regs]

            # Compliance score
            all_obs = conn.execute(
                "SELECT status FROM obligations WHERE priority != 9"
            ).fetchall()
            total = len(all_obs)
            compliant_count = sum(1 for r in all_obs if r["status"] == "compliant")
            score = round(compliant_count / total * 100, 1) if total > 0 else 100.0

        finally:
            conn.close()

        # Generate OpenAI response
        try:
            reply_text = openai_service.slack_chatbot_response(
                thread_history=thread_history,
                overdue_obligations=overdue,
                upcoming_obligations=upcoming,
                recent_regulations=recent_regs_list,
                compliance_score=score,
                latest_message=text,
            )
        except Exception as exc:
            logger.error("OpenAI Slack response failed: %s", exc)
            reply_text = (
                "Mimi cannot process your request right now. "
                "Please contact the compliance team directly."
            )

        # Post reply
        sent = post_message_to_thread(
            channel_id=channel_id,
            thread_ts=thread_ts,
            text=reply_text,
        )

        if sent:
            conn = get_db()
            try:
                store_slack_message(
                    conn=conn,
                    thread_id=thread_ts,
                    channel_id=channel_id,
                    text=reply_text,
                    direction="outbound",
                )
            finally:
                conn.close()

    except Exception as exc:
        logger.error("Slack background processing error: %s", exc)


@router.get("/threads/{thread_id}")
def get_thread_history(thread_id: str):
    """Get Slack thread message history."""
    conn = get_db()
    try:
        rows = conn.execute(
            """SELECT * FROM slack_messages
               WHERE thread_id = ?
               ORDER BY created_at""",
            (thread_id,),
        ).fetchall()

        if not rows:
            raise HTTPException(status_code=404, detail="Thread not found.")

        return [dict(r) for r in rows]
    finally:
        conn.close()
