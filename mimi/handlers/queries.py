"""Handle Mimi @mentions — natural-language deal intake queries powered by OpenAI."""
import json
import logging
import os

logger = logging.getLogger(__name__)

BOT_USER_ID = os.getenv("SLACK_DEAL_INTAKE_BOT_USER_ID", "")


def register_query_handler(app):

    @app.event("app_mention")
    def handle_mention(event, say, client):
        text = event.get("text", "")
        # Strip the bot mention
        text = text.replace(f"<@{BOT_USER_ID}>", "").strip()
        if not text:
            say(text="Mimi here. Ask me about deals, pipeline status, KYC, or compliance.", thread_ts=event.get("ts"))
            return

        try:
            from backend.services.openai_service import _call_openai
            from mimi.db import list_deals, get_pipeline_summary
            from backend.db import get_db

            # Gather context
            deals = list_deals(limit=20)
            summary = get_pipeline_summary()

            conn = get_db()
            kyc_rows = conn.execute(
                "SELECT id, full_name, status, risk_rating FROM kyc_clients ORDER BY created_at DESC LIMIT 10"
            ).fetchall()
            kyc_data = [dict(r) for r in kyc_rows]

            obligations = conn.execute(
                "SELECT title, next_deadline, status FROM obligations WHERE status != 'compliant' ORDER BY next_deadline LIMIT 10"
            ).fetchall()
            obligations_data = [dict(r) for r in obligations]
            conn.close()

            context_prompt = f"""You are Mimi, the CompliMY compliance and deal-intelligence assistant on Slack.
Be concise, practical, and friendly without being cute about risk decisions.

Current deal pipeline ({summary['total_deals']} deals):
{json.dumps(deals[:10], indent=2, default=str)}

Pipeline Summary: {json.dumps(summary.get('by_stage', {}), default=str)}

KYC Cases: {json.dumps(kyc_data, default=str)}

Upcoming Obligations: {json.dumps(obligations_data, default=str)}

Answer the user's question concisely using this data.
Use Slack markdown (*bold*, _italic_, `code`).
Keep response under 200 words."""

            response = _call_openai(context_prompt, text, max_tokens=500)
            say(text=response, thread_ts=event.get("ts"))

        except Exception as exc:
            logger.error("Query handler error: %s", exc)
            say(text=f"Sorry, I encountered an error: {exc}", thread_ts=event.get("ts"))
