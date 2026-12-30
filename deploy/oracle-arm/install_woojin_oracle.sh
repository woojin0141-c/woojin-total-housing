#!/usr/bin/env bash
# ==============================================================================
# Woojin Total Housing Control Center (v5.0) — Oracle Cloud ARM64 1-Line Installer
# Target OS: Ubuntu 22.04 / 24.04 LTS (aarch64 / Ampere A1 Always Free)
# Usage:
#   curl -fsSL https://raw.githubusercontent.com/woojin0141-c/woojin-total-housing/main/deploy/oracle-arm/install_woojin_oracle.sh | bash
# ==============================================================================
set -euo pipefail

REPO_URL="${WOOJIN_REPO_URL:-https://github.com/woojin0141-c/woojin-total-housing.git}"
INSTALL_DIR="${WOOJIN_INSTALL_DIR:-$HOME/woojin-total-housing}"
STUDIO_DIR="$INSTALL_DIR/woojin-blog-studio"
SERVICE_NAME="woojin-control-center"
RUN_USER="${USER:-ubuntu}"

echo "======================================================================"
echo " [우진토탈하우징] Oracle Cloud ARM64 24시간 무중단 통합관리센터 설치"
echo "======================================================================"
echo " - Arch: $(uname -m)"
echo " - User: $RUN_USER"
echo " - Dir : $INSTALL_DIR"

echo "[1/6] 시스템 필수 패키지 설치 (python3, venv, ffmpeg, Pillow/bcrypt 빌드 도구)..."
# 2GB RAM VPS(AWS Lightsail 등) OOM 방지용 2GB 스왑 자동 구성
TOTAL_MEM_MB=$(awk '/MemTotal/ {print int($2/1024)}' /proc/meminfo)
if [ "${TOTAL_MEM_MB:-4096}" -lt 3500 ] && [ ! -f /swapfile ]; then
  echo " - 저메모리 서버(${TOTAL_MEM_MB}MB) 감지: 2GB 스왑(/swapfile) 자동 생성..."
  sudo fallocate -l 2G /swapfile || sudo dd if=/dev/zero of=/swapfile bs=1M count=2048
  sudo chmod 600 /swapfile
  sudo mkswap /swapfile
  sudo swapon /swapfile
  grep -q '/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null
fi
sudo apt-get update -y
sudo apt-get install -y \
  git curl unzip jq ca-certificates \
  python3 python3-venv python3-pip python3-dev \
  build-essential libffi-dev libssl-dev libjpeg-dev zlib1g-dev \
  ffmpeg sqlite3

echo "[2/6] GitHub 저장소 클론 / 최신 동기화..."
if [ -d "$INSTALL_DIR/.git" ]; then
  git -C "$INSTALL_DIR" fetch origin
  git -C "$INSTALL_DIR" pull --ff-only origin main
else
  git clone "$REPO_URL" "$INSTALL_DIR"
fi

echo "[3/6] Python 가상환경(.venv) 생성 및 의존성 설치..."
cd "$STUDIO_DIR"
if [ ! -d ".venv" ]; then
  python3 -m venv .venv
fi
.venv/bin/pip install --upgrade pip wheel
.venv/bin/pip install -r requirements.txt
.venv/bin/pip install pillow google-api-python-client google-auth-oauthlib google-auth-httplib2

echo "[4/6] 필수 런타임 디렉터리 및 보안 권한(chmod 600) 준비..."
mkdir -p "$STUDIO_DIR/data" "$STUDIO_DIR/secrets" "$STUDIO_DIR/backups/db" "$STUDIO_DIR/cache" "$STUDIO_DIR/exports"
chmod 700 "$STUDIO_DIR/secrets"
if [ -f "$STUDIO_DIR/.env" ]; then
  chmod 600 "$STUDIO_DIR/.env"
fi

echo "[5/6] systemd 24시간 자동 재기동 서비스 등록 (--workers 1, SQLite WAL 안전)..."
SERVICE_FILE="/etc/systemd/system/${SERVICE_NAME}.service"
sudo tee "$SERVICE_FILE" > /dev/null <<EOF
[Unit]
Description=Woojin Total Housing Control Center v5.0 (FastAPI Single-Worker)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=${RUN_USER}
WorkingDirectory=${STUDIO_DIR}
Environment="PYTHONUNBUFFERED=1"
Environment="STUDIO_ENV=production"
ExecStart=${STUDIO_DIR}/.venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port 8766 --workers 1
Restart=always
RestartSec=5
MemoryMax=4G
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable "${SERVICE_NAME}"

echo "[6/6] Cloudflare Tunnel (cloudflared ARM64) 설치 확인..."
if ! command -v cloudflared >/dev/null 2>&1; then
  ARCH="$(uname -m)"
  if [ "$ARCH" = "aarch64" ] || [ "$ARCH" = "arm64" ]; then
    CF_URL="https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-arm64.deb"
  else
    CF_URL="https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64.deb"
  fi
  curl -fsSL "$CF_URL" -o /tmp/cloudflared.deb
  sudo dpkg -i /tmp/cloudflared.deb
  rm -f /tmp/cloudflared.deb
fi

# Daily Google Drive DB Backup cron (every day 03:30 KST / 18:30 UTC)
CRON_LINE="30 18 * * * cd ${STUDIO_DIR} && ${STUDIO_DIR}/.venv/bin/python -c 'from services.drive_media_and_backup import backup_studio_db_to_drive; print(backup_studio_db_to_drive())' >> ${STUDIO_DIR}/backups/drive_backup.log 2>&1"
(crontab -l 2>/dev/null | grep -v "backup_studio_db_to_drive" || true; echo "$CRON_LINE") | crontab -

echo "======================================================================"
echo " 설치 완료!"
echo " 다음 단계:"
echo "  1) 로컬 PC에서 .env, secrets/, data/studio.db 를 scp로 전송"
echo "  2) sudo systemctl restart ${SERVICE_NAME}"
echo "  3) curl http://127.0.0.1:8766/health 확인"
echo "  4) sudo cloudflared service install <CLOUDFLARE_TUNNEL_TOKEN>"
echo "======================================================================"
