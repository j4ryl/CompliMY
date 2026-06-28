#!/bin/bash
# CompliMY CompliMY startup script
set -e

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT_DIR"

# Load environment variables
if [ -f ".env" ]; then
    export $(grep -v '^#' .env | xargs)
fi

# Start FastAPI backend
PYTHON_BIN="python3"
if [ -x ".venv/bin/python" ]; then
    PYTHON_BIN=".venv/bin/python"
fi

$PYTHON_BIN -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --workers 1 &
BACKEND_PID=$!
echo "Backend started (PID $BACKEND_PID)"

echo "CompliMY CompliMY is running"
echo "  API: http://localhost:8000"
echo "  UI:  http://localhost:5173"

wait $BACKEND_PID
