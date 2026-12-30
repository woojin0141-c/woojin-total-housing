"""
Google Drive Online SQLite DB Backup & Field Photo Folder Bridge (Option A: 24/7 Cloud Architecture).
- Reuses existing `secrets/drive_token.json` OAuth credentials.
- Creates a clean online SQLite backup via `core.db.backup_database()` and uploads it to
  Google Drive folder `우진_DB_자동백업` (keeping latest 7 backups in Drive).
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from core.db import STUDIO_DIR, backup_database

KST = timezone(timedelta(hours=9))
DRIVE_TOKEN_PATH = Path(STUDIO_DIR) / "secrets" / "drive_token.json"
BACKUP_FOLDER_NAME = "우진_DB_자동백업"
PHOTOS_FOLDER_NAME = "우진_현장사진"


def _get_drive_service():
    if not DRIVE_TOKEN_PATH.exists():
        return None, "secrets/drive_token.json 파일이 없습니다."
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build

        creds = Credentials.from_authorized_user_file(str(DRIVE_TOKEN_PATH))
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
            DRIVE_TOKEN_PATH.write_text(creds.to_json(), encoding="utf-8")
        service = build("drive", "v3", credentials=creds, cache_discovery=False)
        return service, ""
    except Exception as exc:
        return None, f"Drive 인증 로드 실패: {exc}"


def _ensure_drive_folder(service, folder_name: str) -> str:
    q = f"name = '{folder_name}' and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
    res = service.files().list(q=q, fields="files(id, name)", pageSize=5).execute()
    files = res.get("files") or []
    if files:
        return files[0]["id"]
    meta = {"name": folder_name, "mimeType": "application/vnd.google-apps.folder"}
    created = service.files().create(body=meta, fields="id").execute()
    return created["id"]


def backup_studio_db_to_drive(keep_remote: int = 7, db_path: Optional[str] = None) -> Dict[str, Any]:
    """Create online SQLite snapshot and upload to Google Drive (`우진_DB_자동백업`)."""
    local_res = backup_database(db_path=db_path)
    if not local_res.get("ok"):
        return {"ok": False, "detail": "로컬 SQLite 온라인 백업 실패", "local": local_res}

    service, err = _get_drive_service()
    if service is None:
        return {"ok": False, "detail": err, "localBackupPath": local_res.get("path")}

    try:
        from googleapiclient.http import MediaFileUpload

        folder_id = _ensure_drive_folder(service, BACKUP_FOLDER_NAME)
        src_path = Path(local_res["path"])
        media = MediaFileUpload(str(src_path), mimetype="application/x-sqlite3", resumable=False)
        uploaded = (
            service.files()
            .create(
                body={"name": src_path.name, "parents": [folder_id]},
                media_body=media,
                fields="id, name, size",
            )
            .execute()
        )

        # Rotate remote backups beyond `keep_remote`
        listing = (
            service.files()
            .list(
                q=f"'{folder_id}' in parents and trashed = false",
                orderBy="createdTime desc",
                fields="files(id, name)",
                pageSize=50,
            )
            .execute()
            .get("files")
            or []
        )
        pruned = 0
        for stale in listing[keep_remote:]:
            try:
                service.files().delete(fileId=stale["id"]).execute()
                pruned += 1
            except Exception:
                pass

        return {
            "ok": True,
            "uploadedFileId": uploaded.get("id"),
            "fileName": uploaded.get("name"),
            "folderName": BACKUP_FOLDER_NAME,
            "prunedRemote": pruned,
            "backedUpAt": datetime.now(KST).isoformat(),
        }
    except Exception as exc:
        return {"ok": False, "detail": f"Google Drive 백업 업로드 실패: {exc}", "localBackupPath": local_res.get("path")}
