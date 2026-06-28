"""Weekly briefing - Monday 9am MYT."""
import json
import logging
import os
from datetime import date, timedelta

logger = logging.getLogger(__name__)

WEEKLY_REVIEW_CHANNEL = os.getenv("SLACK_WEEKLY_REVIEW_CHANNEL_ID", "")


def post_weekly_briefing(client):
    """Post the weekly compliance & deal briefing."""
    if not WEEKLY_REVIEW_CHANNEL:
        logger.warning("SLACK_WEEKLY_REVIEW_CHANNEL_ID not set")
        return

    try:
        from mimi.db import list_deals, get_pipeline_summary
        from backend.db import get_db

        summary = get_pipeline_summary()
        today = date.today()
        week_ago = (today - timedelta(days=7)).isoformat()

        # Recent deals
        deals = list_deals(limit=50)
        new_this_week = [d for d in deals if d.get("created_at", "")[:10] >= week_ago]

        # Compliance data
        conn = get_db()
        overdue = conn.execute(
            "SELECT COUNT(*) FROM obligations WHERE next_deadline < ? AND status != 'compliant'",
            (today.isoformat(),)
        ).fetchone()[0]

        upcoming = conn.execute(
            "SELECT title, next_deadline FROM obligations WHERE next_deadline >= ? AND next_deadline <= ? AND status != 'compliant' ORDER BY next_deadline LIMIT 5",
            (today.isoformat(), (today + timedelta(days=7)).isoformat())
        ).fetchall()

        high_risk_kyc = conn.execute(
            "SELECT COUNT(*) FROM kyc_clients WHERE risk_rating = 'high'"
        ).fetchone()[0]
        conn.close()

        # Build blocks
        upcoming_lines = "\n".join(f"  {dict(r)['title'][:50]} — due {dict(r)['next_deadline']}" for r in upcoming) or "  None this week"
        new_deal_lines = "\n".join(f"  `{d['id']}` {d['company_name']} ({d.get('kyc_risk', '?')} risk)" for d in new_this_week[:5]) or "  No new leads"

        blocks = [
            {
                "type": "header",
                "text": {"type": "plain_text", "text": f":clipboard: Weekly Compliance & Deal Briefing — {today.strftime('%d %b %Y')}"},
            },
            {
                "type": "section",
                "fields": [
                    {"type": "mrkdwn", "text": f"*Total Deals*\n{summary['total_deals']}"},
                    {"type": "mrkdwn", "text": f"*New This Week*\n{len(new_this_week)}"},
                    {"type": "mrkdwn", "text": f"*Overdue Obligations*\n{'*' + str(overdue) + '*' if overdue else '0'} :{'red_circle' if overdue else 'large_green_circle'}:"},
                    {"type": "mrkdwn", "text": f"*High Risk KYC*\n{high_risk_kyc}"},
                ],
            },
            {
                "type": "section",
                "text": {"type": "mrkdwn", "text": f"*New Leads*\n{new_deal_lines}"},
            },
            {
                "type": "section",
                "text": {"type": "mrkdwn", "text": f"*Upcoming Obligations*\n{upcoming_lines}"},
            },
            {
                "type": "context",
                "elements": [
                    {"type": "mrkdwn", "text": "Prepared by Mimi for CompliMY | _Auto-generated briefing_"},
                ],
            },
        ]

        client.chat_postMessage(
            channel=WEEKLY_REVIEW_CHANNEL,
            blocks=blocks,
            text="Weekly Compliance & Deal Briefing",
        )
        logger.info("Weekly briefing posted to %s", WEEKLY_REVIEW_CHANNEL)

    except Exception as exc:
        logger.error("Weekly briefing failed: %s", exc)
