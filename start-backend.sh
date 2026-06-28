#!/bin/bash
set -e

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT_DIR"

echo "Starting CompliMY backend..."

if [ ! -f ".env" ]; then
    echo "Error: .env not found. Run ./setup.sh first."
    exit 1
fi

if [ ! -x ".venv/bin/python" ]; then
    echo "Error: .venv not found. Run ./setup.sh first."
    exit 1
fi

echo "FastAPI: http://localhost:8000"
.venv/bin/python -m uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
