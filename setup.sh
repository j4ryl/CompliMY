#!/bin/bash
set -e

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT_DIR"

echo "CompliMY POC setup"
echo "========================"
echo ""

if [ ! -f "README.md" ]; then
    echo "Error: run this script from the CompliMY project root."
    exit 1
fi

echo "Step 1/5: Creating env files"
if [ ! -f ".env" ]; then
    cp .env.example .env
    echo "  Created .env from .env.example"
else
    echo "  .env already exists"
fi

if [ ! -f "frontend/.env" ]; then
    cp frontend/.env.example frontend/.env
    echo "  Created frontend/.env"
else
    echo "  frontend/.env already exists"
fi
echo ""

echo "Step 2/5: Creating Python virtualenv"
if [ ! -d ".venv" ]; then
    python3 -m venv .venv
    echo "  Created .venv"
else
    echo "  .venv already exists"
fi
echo ""

echo "Step 3/5: Installing backend dependencies"
.venv/bin/pip install -r requirements.txt
echo ""

echo "Step 4/5: Installing frontend dependencies"
(cd frontend && npm install)
echo ""

echo "Step 5/5: Initializing database and checking config"
.venv/bin/python - <<'PYTHON_SCRIPT'
from dotenv import load_dotenv
load_dotenv(".env", override=False)

from backend.db import get_db, init_db
from backend.data import seed_documents, seed_obligations, seed_demo
from backend.services.slack_service import slack_config_status

init_db()
conn = get_db()
try:
    seed_documents.run(conn)
    seed_obligations.run(conn)
    seed_demo.run(conn)
    obs = conn.execute("SELECT COUNT(*) FROM obligations").fetchone()[0]
    regs = conn.execute("SELECT COUNT(*) FROM regulations").fetchone()[0]
    diffs = conn.execute("SELECT COUNT(*) FROM document_diffs").fetchone()[0]
finally:
    conn.close()

print(f"  Database ready: {obs} obligations, {regs} regulations, {diffs} diffs")
print(f"  Slack setup: {slack_config_status()}")
PYTHON_SCRIPT

echo ""
echo "Setup complete."
echo ""
echo "Required before real AI/Slack demo:"
echo "  1. Add OPENAI_API_KEY to .env."
echo "  2. Add Slack values to .env and set SLACK_ENABLED=true."
echo "  3. Restart backend and Slack bot after editing .env."
echo ""
echo "Run:"
echo "  ./start-backend.sh"
echo "  ./start-frontend.sh"
echo "  ./start-slack.sh   # after Slack tokens are in .env"
