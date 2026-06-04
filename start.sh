#!/usr/bin/env bash
# One-shot launcher for macOS / Linux.
# Usage: chmod +x start.sh && ./start.sh
set -euo pipefail
cd "$(dirname "$0")"

echo "=========================================="
echo "   MediAssist - setup & launch"
echo "=========================================="

# Pick a python
PYCMD=""
for c in python3.12 python3.11 python3.13 python3 python; do
  if command -v "$c" >/dev/null 2>&1; then PYCMD="$c"; break; fi
done
if [ -z "$PYCMD" ]; then
  echo "[ERROR] Python not found. Install Python 3.12 from https://www.python.org/downloads/"
  exit 1
fi
echo "[setup] Using $($PYCMD --version)"

# Self-heal broken venv
if [ -x ".venv/bin/python" ]; then
  if ! .venv/bin/python --version >/dev/null 2>&1; then
    echo "[setup] Broken .venv detected, recreating..."
    rm -rf .venv
  fi
fi

# Create venv
if [ ! -x ".venv/bin/python" ]; then
  echo "[setup] Creating virtual environment..."
  "$PYCMD" -m venv .venv
fi

PY=".venv/bin/python"
echo "[setup] Installing dependencies..."
"$PY" -m pip install --upgrade pip
"$PY" -m pip install -r backend/requirements.txt

echo "[run] Starting MediAssist on http://127.0.0.1:8000/ ..."
"$PY" run.py --open
