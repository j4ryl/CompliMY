"""
Mimi, the CompliMY Slack deal-intake assistant.
Separate Slack app flow from the compliance notification path.
Uses separate Slack credentials so deal intake can be demoed independently.
Run: python mimi/bot.py
"""
import os
import sys
import logging

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)

from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler

from mimi.db import init_deals_table
from mimi.handlers.pipeline import register_pipeline_handler
from mimi.handlers.commands import register_command_handlers
from mimi.handlers.queries import register_query_handler
from mimi.handlers.briefing import post_weekly_briefing

# Deal-intake bot uses its own Slack tokens.
BOT_TOKEN = os.getenv("SLACK_DEAL_INTAKE_BOT_TOKEN")
APP_TOKEN = os.getenv("SLACK_DEAL_INTAKE_APP_TOKEN")

if not BOT_TOKEN or not APP_TOKEN:
    print("ERROR: Set SLACK_DEAL_INTAKE_BOT_TOKEN and SLACK_DEAL_INTAKE_APP_TOKEN in .env")
    sys.exit(1)

app = App(token=BOT_TOKEN)

# Register command and query handlers first
register_command_handlers(app)
register_query_handler(app)

# Message handler — catches all channel messages and routes to pipeline
from mimi.handlers.pipeline import _process_lead

BD_PIPELINE_CHANNEL = os.getenv("SLACK_BD_PIPELINE_CHANNEL_ID", "")
COMPLIANCE_ALERTS_CHANNEL = os.getenv("SLACK_COMPLIANCE_ALERTS_CHANNEL_ID", "")
WEEKLY_REVIEW_CHANNEL = os.getenv("SLACK_WEEKLY_REVIEW_CHANNEL_ID", "")
GREETING_COMMANDS = {"hi", "hello", "hey", "help", "mimi"}
GREETING_CHANNELS = {
    c for c in (BD_PIPELINE_CHANNEL, COMPLIANCE_ALERTS_CHANNEL, WEEKLY_REVIEW_CHANNEL) if c
}


def _greeting_text(channel: str) -> str:
    if channel == COMPLIANCE_ALERTS_CHANNEL:
        return (
            "Hi, I'm Mimi. This channel is for compliance alerts. "
            "I post high-impact regulatory updates, KYC risk alerts, and links back to CompliMY for review."
        )
    if channel == WEEKLY_REVIEW_CHANNEL:
        return (
            "Hi, I'm Mimi. This channel is for weekly compliance and deal-review briefings. "
            "Ask `@Mimi pipeline status` if you want a quick summary."
        )
    return (
        "Hi, I'm Mimi. Send me a lead like: "
        "`New lead: Rimba Capital Sdn Bhd. Contact: Aisha Rahman. Sector: fintech. "
        "Interested in MYR 2.5m growth financing. Malaysian resident. Please run KYC.`"
    )

@app.event("message")
def handle_all_messages(event, say, client, logger):
    # Ignore bot messages
    if event.get("bot_id") or event.get("subtype"):
        return
    channel = event.get("channel", "")
    text = event.get("text", "")
    ts = event.get("ts", "")
    clean_text = text.strip().lower()
    if clean_text in GREETING_COMMANDS and (not GREETING_CHANNELS or channel in GREETING_CHANNELS):
        say(text=_greeting_text(channel), thread_ts=ts)
        return
    # Only process lead intake messages in the deal intake channel
    if BD_PIPELINE_CHANNEL and channel != BD_PIPELINE_CHANNEL:
        return
    if len(text) < 10:
        return
    logger.info("Processing lead in deal intake channel: %s", text[:60])
    import threading
    threading.Thread(target=_process_lead, args=(text, channel, ts, say, client), daemon=True).start()

# Scheduler for weekly briefing (Monday 9am MYT = 1am UTC)
try:
    from apscheduler.schedulers.background import BackgroundScheduler
    scheduler = BackgroundScheduler()
    scheduler.add_job(
        lambda: post_weekly_briefing(app.client),
        'cron', day_of_week='mon', hour=1, minute=0,
    )
    scheduler.start()
    logger.info("Weekly briefing scheduler started (Monday 9am MYT)")
except Exception as exc:
    logger.warning("Scheduler not started: %s", exc)

if __name__ == "__main__":
    init_deals_table()
    logger.info("Mimi, the CompliMY Slack deal-intake assistant, is starting...")
    handler = SocketModeHandler(app, APP_TOKEN)
    handler.start()
