"""
1-Click Local Google Drive OAuth Token Issuer (v4.3.5)
Reuses `woojin-blog-studio/secrets/youtube_client_secret.json` to issue
`woojin-blog-studio/secrets/drive_token.json` with `https://www.googleapis.com/auth/drive` scope
for the autonomous 20-second background Drive command queue worker.
"""
from __future__ import annotations

import sys
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

STUDIO_DIR = Path(__file__).resolve().parent.parent
SECRETS_DIR = STUDIO_DIR / "secrets"
CLIENT_SECRET_PATH = SECRETS_DIR / "youtube_client_secret.json"
TOKEN_PATH = SECRETS_DIR / "drive_token.json"

SCOPES = ["https://www.googleapis.com/auth/drive"]


def ensure_drive_oauth_token(*, open_browser: bool = True) -> Path:
    SECRETS_DIR.mkdir(parents=True, exist_ok=True)
    if not CLIENT_SECRET_PATH.exists():
        raise FileNotFoundError(f"OAuth 클라이언트 시크릿 파일이 없습니다: {CLIENT_SECRET_PATH}")

    creds = None
    if TOKEN_PATH.exists():
        try:
            creds = Credentials.from_authorized_user_file(str(TOKEN_PATH), SCOPES)
        except Exception:
            creds = None

    if creds and creds.valid:
        print(f"DRIVE_TOKEN_ALREADY_VALID: {TOKEN_PATH}")
        return TOKEN_PATH

    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        TOKEN_PATH.write_text(creds.to_json(), encoding="utf-8")
        print(f"DRIVE_TOKEN_REFRESHED: {TOKEN_PATH}")
        return TOKEN_PATH

    flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRET_PATH), SCOPES)
    creds = flow.run_local_server(port=0, open_browser=open_browser)
    TOKEN_PATH.write_text(creds.to_json(), encoding="utf-8")
    print(f"DRIVE_TOKEN_ISSUED: {TOKEN_PATH}")
    return TOKEN_PATH


if __name__ == "__main__":
    ensure_drive_oauth_token(open_browser=True)
