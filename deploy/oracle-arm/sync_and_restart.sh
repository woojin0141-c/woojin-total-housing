#!/usr/bin/env bash
# Safe zero-breakage sync & restart script for Oracle Cloud ARM64 server
set -euo pipefail

INSTALL_DIR="${WOOJIN_INSTALL_DIR:-$HOME/woojin-total-housing}"
STUDIO_DIR="$INSTALL_DIR/woojin-blog-studio"
SERVICE_NAME="woojin-control-center"

echo "[1/3] Pulling latest origin/main..."
git -C "$INSTALL_DIR" fetch origin
git -C "$INSTALL_DIR" pull --ff-only origin main

echo "[2/3] Running fast connectivity & safety smoke tests..."
cd "$STUDIO_DIR"
.venv/bin/python -m pytest tests/test_system_connectivity_audit.py tests/test_oracle_cloud_a_plan.py -q

echo "[3/3] Restarting ${SERVICE_NAME} & verifying /health..."
sudo systemctl restart "${SERVICE_NAME}"
for i in $(seq 1 15); do
  if curl -fsS http://127.0.0.1:8766/health; then
    echo ""
    echo "[OK] Sync & restart complete (${i}s)."
    exit 0
  fi
  sleep 1
done
echo "[ERR] Health check timed out after 15s" >&2
exit 1
