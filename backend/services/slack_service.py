"""
Slack integration service — send alerts and handle inbound messages.
"""
import hashlib
import hmac
import json
import logging
import os
import time
from typing import Any, Dict, List, Optional
from uuid import uuid4
from datetime import datetime, timezone

import httpx

logger = logging.getLogger(__name__)


def _get_webhook_url() -> Optional[str]:
    return os.getenv("SLACK_WEBHOOK_URL")


def _get_bot_token() -> Optional[str]:
    return os.getenv("SLACK_BOT_TOKEN")


def _get_signing_secret() -> Optional[str]:
    return os.getenv("SLACK_SIGNING_SECRET")


def _slack_trim(text: str, limit: int) -> str:
    """Trim Slack text cleanly without leaving a half sentence when possible."""
    cleaned = " ".join((text or "").split())
    if len(cleaned) <= limit:
        return cleaned
    clipped = cleaned[:limit].rsplit(" ", 1)[0].rstrip(".,;:")
    return f"{clipped}..."


def slack_config_status() -> Dict[str, Any]:
    """Return non-secret Slack configuration status for setup diagnostics."""
    def missing(primary: str, legacy: Optional[str] = None) -> bool:
        return not os.getenv(primary) and not (legacy and os.getenv(legacy))

    compliance_missing = [
        name for name in (
            "SLACK_BOT_TOKEN",
            "SLACK_SIGNING_SECRET",
            "SLACK_WEBHOOK_URL",
            "SLACK_COMPLIANCE_ALERTS_CHANNEL_ID",
        )
        if missing(name)
    ]
    deal_intake_env = (
        ("SLACK_DEAL_INTAKE_BOT_TOKEN", None),
        ("SLACK_DEAL_INTAKE_APP_TOKEN", None),
        ("SLACK_BD_PIPELINE_CHANNEL_ID", None),
        ("SLACK_WEEKLY_REVIEW_CHANNEL_ID", None),
    )
    deal_intake_missing = [name for name, legacy in deal_intake_env if missing(name, legacy)]
    return {
        "slack_enabled": os.getenv("SLACK_ENABLED", "false").lower() == "true",
        "compliance_bot_ready": not compliance_missing,
        "bd_bot_ready": not deal_intake_missing,
        "compliance_missing": compliance_missing,
        "bd_missing": deal_intake_missing,
        "events_path": "/api/slack/events",
        "test_alert_path": "/api/slack/test-alert",
    }


def verify_slack_signature(body: bytes, timestamp: str, signature: str) -> bool:
    """Verify Slack request signature."""
    secret = _get_signing_secret()
    if not secret:
        if os.getenv("SLACK_DEV_SKIP_SIGNATURE", "false").lower() == "true":
            logger.warning("SLACK_DEV_SKIP_SIGNATURE=true — skipping signature verification.")
            return True
        logger.warning("SLACK_SIGNING_SECRET not configured — rejecting Slack request.")
        return False

    # Reject old timestamps (> 5 minutes)
    try:
        if abs(time.time() - float(timestamp)) > 300:
            logger.warning("Slack signature: timestamp too old (%s)", timestamp)
            return False
    except (ValueError, TypeError):
        logger.warning("Slack signature: invalid timestamp (%s)", timestamp)
        return False

    sig_basestring = f"v0:{timestamp}:{body.decode('utf-8')}".encode("utf-8")
    expected = "v0=" + hmac.new(
        secret.encode("utf-8"), sig_basestring, hashlib.sha256
    ).hexdigest()
    valid = hmac.compare_digest(expected, signature)
    if not valid:
        logger.warning("Slack signature mismatch. Expected: %s..., Got: %s...", expected[:20], signature[:20])
    return valid


def send_regulation_alert(
    regulation_id: str,
    title: str,
    source: str,
    document_title: str,
    impact_summary: str,
    recommended_action: str,
    raw_url: str = "",
    pdf_url: str = "",
) -> bool:
    """
    Send a Slack Block Kit alert for a high/medium impact regulation.
    Includes Review button and optional Open Source / Open PDF buttons.
    Returns True if sent successfully.
    """
    webhook_url = _get_webhook_url()
    if not webhook_url:
        logger.warning("SLACK_WEBHOOK_URL not configured — alert not sent.")
        return False

    base_url = os.getenv("APP_BASE_URL", "http://localhost:3000")

    title_text = _slack_trim(title, 110)
    summary_text = _slack_trim(impact_summary, 700) or "Review this update in CompliMY."
    action_text = _slack_trim(recommended_action, 240) or "Review in CompliMY and record the compliance decision."
    source_text = _slack_trim(source, 80)
    document_text = _slack_trim(document_title, 90)

    # Build action buttons
    buttons = [
        {
            "type": "button",
            "text": {"type": "plain_text", "text": "Review in CompliMY"},
            "url": f"{base_url}/regulations?highlight={regulation_id}",
            "style": "primary",
        },
    ]
    if raw_url:
        buttons.append({
            "type": "button",
            "text": {"type": "plain_text", "text": "Source"},
            "url": raw_url,
        })
    if pdf_url:
        buttons.append({
            "type": "button",
            "text": {"type": "plain_text", "text": "PDF"},
            "url": pdf_url,
        })

    payload = {
        "blocks": [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": f"High-impact regulatory update",
                },
            },
            {
                "type": "context",
                "elements": [
                    {"type": "mrkdwn", "text": f":rotating_light: *{source_text}* -> {document_text}"},
                ],
            },
            {
                "type": "section",
                "text": {"type": "mrkdwn", "text": f"*{title_text}*\n{summary_text}"},
            },
            {
                "type": "section",
                "text": {"type": "mrkdwn", "text": f"*Next step:* {action_text}"},
            },
            {
                "type": "actions",
                "elements": buttons,
            },
        ]
    }

    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.post(webhook_url, json=payload)
            resp.raise_for_status()
            return True
    except Exception as exc:
        logger.error("Failed to send Slack alert: %s", exc)
        return False


def post_message_to_thread(
    channel_id: str,
    thread_ts: str,
    text: str,
) -> Optional[Dict[str, Any]]:
    """Post a reply to a Slack thread."""
    token = _get_bot_token()
    if not token:
        logger.warning("SLACK_BOT_TOKEN not configured — cannot post reply.")
        return None

    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.post(
                "https://slack.com/api/chat.postMessage",
                headers={"Authorization": f"Bearer {token}"},
                json={
                    "channel": channel_id,
                    "thread_ts": thread_ts,
                    "text": text,
                },
            )
            data = resp.json()
            if not data.get("ok"):
                logger.error("Slack API error: %s", data.get("error"))
                return None
            return data
    except Exception as exc:
        logger.error("Failed to post Slack message: %s", exc)
        return None


def send_voice_alert(channel: str, text: str) -> bool:
    """
    Generate voice alert using OpenAI TTS and upload to Slack.

    Args:
        channel: Slack channel ID to post to
        text: Alert text to convert to speech (2-3 sentences)

    Returns:
        True if uploaded successfully
    """
    token = _get_bot_token()
    if not token:
        logger.warning("SLACK_BOT_TOKEN not configured — cannot send voice alert.")
        return False

    try:
        from backend.services.voice_service import generate_voice_alert
        import tempfile

        # Generate voice audio
        audio_bytes = generate_voice_alert(text)
        if not audio_bytes:
            logger.warning("Voice generation failed — no audio bytes returned.")
            return False

        # Save to temp file
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as temp_file:
            temp_file.write(audio_bytes)
            temp_path = temp_file.name

        # Upload to Slack
        with httpx.Client(timeout=30.0) as client:
            with open(temp_path, "rb") as audio_file:
                resp = client.post(
                    "https://slack.com/api/files.upload",
                    headers={"Authorization": f"Bearer {token}"},
                    files={"file": ("alert.mp3", audio_file, "audio/mpeg")},
                    data={
                        "channels": channel,
                        "title": "Voice Alert",
                        "initial_comment": text,
                    },
                )

                data = resp.json()
                if not data.get("ok"):
                    logger.error("Slack file upload error: %s", data.get("error"))
                    return False

        # Clean up temp file
        import os as _os
        try:
            _os.unlink(temp_path)
        except Exception:
            pass

        logger.info("Voice alert uploaded to Slack channel: %s", channel)
        return True

    except Exception as exc:
        logger.error("Failed to send voice alert: %s", exc)
        return False


def store_slack_message(
    conn,
    thread_id: str,
    channel_id: str,
    text: str,
    direction: str,
    user_slack_id: Optional[str] = None,
    ts: Optional[str] = None,
    linked_entity_type: Optional[str] = None,
    linked_entity_id: Optional[str] = None,
) -> str:
    """Store a Slack message in the DB. Returns the message id."""
    msg_id = f"MSG-{uuid4().hex[:8].upper()}"
    now = datetime.now(timezone.utc).isoformat()

    conn.execute(
        """INSERT INTO slack_messages
           (id, thread_id, channel_id, user_slack_id, text, direction,
            linked_entity_type, linked_entity_id, ts, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            msg_id, thread_id, channel_id, user_slack_id,
            text, direction, linked_entity_type, linked_entity_id, ts, now,
        ),
    )
    conn.commit()
    return msg_id
