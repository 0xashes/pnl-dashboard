#!/usr/bin/env bash
# Idempotent setup for the "交易之路" PnL dashboard (FastAPI backend + Vite/React frontend).
# Runs after the repository is checked out. Safe to run repeatedly.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
API_DIR="$ROOT/apps/api"
WEB_DIR="$ROOT/apps/web"

echo "==> Backend: Python virtualenv + dependencies"
cd "$API_DIR"

# The default base image ships CPython without the venv bootstrap module (ensurepip).
# `python3 -m venv --help` still succeeds in that state, so probe ensurepip directly.
if ! python3 -c "import ensurepip" >/dev/null 2>&1; then
  echo "    ensurepip missing, installing the python venv package..."
  PYVER="$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
  sudo apt-get update -qq
  sudo apt-get install -y "python${PYVER}-venv" python3-venv
fi

# Recreate the venv if it is absent or broken (missing pip).
if [ ! -x ".venv/bin/python" ] || ! .venv/bin/python -m pip --version >/dev/null 2>&1; then
  rm -rf .venv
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
