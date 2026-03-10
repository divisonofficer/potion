#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"

if [ ! -d "$ROOT_DIR/backend/.venv" ]; then
  python -m venv "$ROOT_DIR/backend/.venv"
  source "$ROOT_DIR/backend/.venv/bin/activate"
  pip install -r "$ROOT_DIR/backend/requirements.txt"
else
  source "$ROOT_DIR/backend/.venv/bin/activate"
fi

if [ ! -d "$ROOT_DIR/frontend/node_modules" ]; then
  (cd "$ROOT_DIR/frontend" && npm install)
fi

# Run backend in background, frontend in foreground.
(cd "$ROOT_DIR/backend" && uvicorn app.main:app --reload --host 0.0.0.0 --port 8100) &
BACK_PID=$!

cleanup() {
  kill "$BACK_PID" 2>/dev/null || true
}
trap cleanup EXIT

cd "$ROOT_DIR/frontend"
VITE_API_BASE="http://localhost:8100" npm run dev -- --host 0.0.0.0 --port 5183
