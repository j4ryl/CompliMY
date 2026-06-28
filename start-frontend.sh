#!/bin/bash
set -e

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT_DIR/frontend"

echo "Starting CompliMY frontend..."

# Check if .env exists
if [ ! -f ".env" ]; then
    echo "Error: frontend/.env not found. Run ./setup.sh first."
    exit 1
fi

# Check if node_modules exists
if [ ! -d "node_modules" ]; then
    echo "Error: dependencies not installed. Run ./setup.sh first."
    exit 1
fi

echo "Vite: http://localhost:5173"
npm run dev -- --host 0.0.0.0 --port 5173
