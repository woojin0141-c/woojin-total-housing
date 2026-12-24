#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
if [ ! -d ".venv" ]; then
  python3 -m venv .venv
  .venv/bin/pip install -r requirements.txt
fi
(sleep 2 && open "http://localhost:8765" 2>/dev/null || xdg-open "http://localhost:8765" 2>/dev/null || true) &
.venv/bin/python app.py
