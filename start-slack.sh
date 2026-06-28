#!/bin/bash
set -e

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT_DIR"

echo "Starting Mimi, the CompliMY Slack deal-intake assistant..."

if [ ! -f ".env" ]; then
    echo "Error: .env not found. Run ./setup.sh first."
    exit 1
fi

if [ ! -x ".venv/bin/python" ]; then
    echo "Error: .venv not found. Run ./setup.sh first."
    exit 1
fi

has_env() {
    grep -Eq "^$1=.+$" .env
}

has_bot_token=false
has_app_token=false

if has_env "SLACK_DEAL_INTAKE_BOT_TOKEN"; then
    has_bot_token=true
fi

if has_env "SLACK_DEAL_INTAKE_APP_TOKEN"; then
    has_app_token=true
fi

if [ "$has_bot_token" != "true" ] || [ "$has_app_token" != "true" ]; then
    echo "Error: Slack bot tokens are not configured in .env."
    echo "Needed: SLACK_DEAL_INTAKE_BOT_TOKEN and SLACK_DEAL_INTAKE_APP_TOKEN."
    echo "See SLACK_SETUP.md."
    exit 1
fi

.venv/bin/python mimi/bot.py
