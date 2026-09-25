#!/usr/bin/env bash
# Idempotent setup for the "交易之路" PnL dashboard (FastAPI backend + Vite/React frontend).
# Runs after the repository is checked out. Safe to run repeatedly.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
API_DIR="$ROOT/apps/api"
WEB_DIR="$ROOT/apps/web"

echo "==> Backend: Python virtualenv + dependencies"
cd "$API_DIR"
# The default image ships CPython but not the venv module; install it once if missing.
if ! python3 -m venv --help >/dev/null 2>&1; then
  echo "    python3 venv module missing, installing python3-venv..."
  sudo apt-get update -qq
  sudo apt-get install -y python3-venv
fi
if [ ! -x ".venv/bin/python" ]; then
  python3 -m venv .venv
fi
# shellcheck disable=SC1091
. .venv/bin/activate
python -m pip install --upgrade pip -q
pip install -r requirements.txt
deactivate

echo "==> Frontend: npm dependencies"
cd "$WEB_DIR"
if [ -f package-lock.json ]; then
  npm ci
else
  npm install
fi

echo "==> Install complete."
