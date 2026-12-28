"""
Google Drive Command Queue Bridge (v4.3.2 STEP 3-3C)
- Polls `우진_제어명령_큐` Google Doc (via `gdrive` CLI or injected read/write callbacks).
- Extracts fenced ```json ... ``` blocks embedded in Google Docs prose, strips smart quotes
  (`“”‘’`) and invisible/control chars (`\u00a0`, `\u200b`, `\ufeff`, `\uec02`, `\uec03`).
- Merge-on-Write (Lost Update prevention): always re-reads latest document before writing back
  so newly appended PENDING commands are never lost, and preserves document header prose.
- `cmd_id` idempotency guard prevents duplicate execution.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from core.db import get_conn, write_tx
from services.control_dispatcher import dispatch_control_action

KST = timezone(timedelta(hours=9))
STUDIO_DIR = Path(__file__).resolve().parent.parent
DRIVE_TOKEN_PATH = STUDIO_DIR / "secrets" / "drive_token.json"
DRIVE_SCOPES = ["https://www.googleapis.com/auth/drive"]
QUEUE_DOC_NAME = "우진_제어명령_큐"
DEFAULT_QUEUE_DOC_ID = os.getenv("WOOJIN_DRIVE_QUEUE_DOC_ID", "13m66ME6Ss9TOTSNeKP2dA_QPuds40PnULgC38_AdvCc")

_FENCED_JSON_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)\s*```", re.IGNORECASE)


def ensure_drive_cmd_table() -> None:
    with write_tx() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS drive_executed_commands (
                cmd_id TEXT PRIMARY KEY,
                action TEXT NOT NULL,
                status TEXT NOT NULL,
                executed_at TEXT NOT NULL
            );
            """
        )


def _extract_json_span(cleaned: str) -> Optional[Tuple[int, int]]:
    """Find the (start, end) character span of the first JSON array/object containing commands."""
    dec = json.JSONDecoder()
    for idx, ch in enumerate(cleaned):
        if ch not in "[{":
            continue
        try:
            obj, end_idx = dec.raw_decode(cleaned, idx)
            if isinstance(obj, list) or (isinstance(obj, dict) and "commands" in obj):
                return (idx, end_idx)
        except json.JSONDecodeError:
            continue
    return None


def normalize_google_docs_json(raw_text: str) -> str:
    """Normalize Google Docs smart quotes, control chars, and extract fenced or embedded JSON block."""
    s = str(raw_text or "")
    replacements = {
        "\u201c": '"',  # “
        "\u201d": '"',  # ”
        "\u2018": "'",  # ‘
        "\u2019": "'",  # ’
        "\u00a0": " ",  # NBSP
        "\u200b": "",   # ZWSP
        "\ufeff": "",   # BOM
        "\uec02": "",   # Google Docs code block end marker
        "\uec03": "",   # Google Docs code block start marker
    }
    for k, v in replacements.items():
        s = s.replace(k, v)

    m = _FENCED_JSON_RE.search(s)
    if m:
        return m.group(1).strip()

    span = _extract_json_span(s)
    if span is not None:
        return s[span[0] : span[1]].strip()

    s = re.sub(r"^```(?:json)?\s*|\s*```$", "", s.strip(), flags=re.IGNORECASE)
    return s.strip()


def _split_prose_and_json_block(raw_text: str) -> Tuple[str, str, bool]:
    """Return (prefix_prose, suffix_prose, has_prose_wrapper) so prose outside JSON is preserved."""
    cleaned = str(raw_text or "").replace("\uec02", "").replace("\uec03", "").replace("\ufeff", "")
    m = _FENCED_JSON_RE.search(cleaned)
    if m:
        return (cleaned[: m.start()].rstrip(), cleaned[m.end() :].lstrip(), True)
    span = _extract_json_span(cleaned)
    if span is not None and span[0] > 0:
        return (cleaned[: span[0]].rstrip(), cleaned[span[1] :].lstrip(), True)
    return ("", "", False)


def parse_command_queue_text(raw_text: str) -> List[Dict[str, Any]]:
    normalized = normalize_google_docs_json(raw_text)
    if not normalized:
        return []
    data = json.loads(normalized)
    if isinstance(data, dict) and isinstance(data.get("commands"), list):
        return [c for c in data["commands"] if isinstance(c, dict)]
    if isinstance(data, list):
        return [c for c in data if isinstance(c, dict)]
    raise ValueError("명령 큐 JSON은 배열 또는 {commands: [...]} 형식이어야 합니다.")


def merge_command_queue_state(
    latest_doc_items: List[Dict[str, Any]],
    executed_updates: Dict[str, Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Merge-on-Write: preserve all newly added PENDING commands in `latest_doc_items`
    while applying status updates only to commands we just processed.
    """
    merged: List[Dict[str, Any]] = []
    for item in latest_doc_items:
        cid = str(item.get("cmd_id") or "").strip()
        if cid and cid in executed_updates:
            updated = dict(item)
            updated.update(executed_updates[cid])
            merged.append(updated)
        else:
            merged.append(dict(item))
    return merged


def process_command_queue_once(
    read_doc_fn: Callable[[], str],
    write_doc_fn: Callable[[str], None],
) -> Dict[str, Any]:
    """
    Execute pending commands once with `cmd_id` idempotency + Merge-on-Write lost-update guard.
    """
    ensure_drive_cmd_table()
    initial_raw = read_doc_fn()
    initial_items = parse_command_queue_text(initial_raw)
    conn = get_conn()
    try:
        already_done = {r["cmd_id"] for r in conn.execute("SELECT cmd_id FROM drive_executed_commands").fetchall()}
    finally:
        conn.close()

    updates: Dict[str, Dict[str, Any]] = {}
    executed_ids: List[str] = []
    skipped_ids: List[str] = []
    execution_details: List[Dict[str, Any]] = []

    for item in initial_items:
        cid = str(item.get("cmd_id") or "").strip()
        status = str(item.get("status") or "PENDING").strip().upper()
        if not cid or status != "PENDING":
            continue
        if cid in already_done:
            skipped_ids.append(cid)
            updates[cid] = {"status": "SKIPPED_DUPLICATE", "executed_at": datetime.now(KST).isoformat()}
            continue

        res = dispatch_control_action(
            action=item.get("action"),
            command_text=str(item.get("command") or item.get("action") or ""),
            params=item.get("params") if isinstance(item.get("params"), dict) else None,
            source="drive_queue",
        )
        new_status = (
            "WAITING_APPROVAL"
            if res.get("requiresApproval")
            else ("COMPLETED" if res.get("ok") else "BLOCKED")
        )
        now_iso = datetime.now(KST).isoformat()
        with write_tx() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO drive_executed_commands (cmd_id, action, status, executed_at) VALUES (?, ?, ?, ?)",
                (cid, str(res.get("action") or item.get("action") or ""), new_status, now_iso),
            )
        executed_ids.append(cid)
        summary = res.get("data") if isinstance(res.get("data"), dict) else {"message": res.get("message", "OK")}
        updates[cid] = {
            "status": new_status,
            "executed_at": now_iso,
            "result": summary,
        }
        execution_details.append({"cmd_id": cid, "action": item.get("action"), "status": new_status, "result": summary})

    if updates:
        # Re-read right before writing so any concurrently added PENDING commands are preserved
        latest_raw = read_doc_fn()
        latest_items = parse_command_queue_text(latest_raw)
        merged = merge_command_queue_state(latest_items, updates)
        prefix, suffix, had_fence = _split_prose_and_json_block(latest_raw)
        if had_fence:
            json_str = json.dumps(merged, ensure_ascii=False, indent=2)
            out_doc = f"{prefix}\n\n```json\n{json_str}\n```"
            if suffix:
                out_doc += f"\n\n{suffix}"
        else:
            out_doc = json.dumps({"queue": QUEUE_DOC_NAME, "commands": merged}, ensure_ascii=False, indent=2)
        write_doc_fn(out_doc)

    return {
        "ok": True,
        "executedIds": executed_ids,
        "skippedDuplicateIds": skipped_ids,
        "updatedCount": len(updates),
        "details": execution_details,
    }


def _get_drive_api_service():
    """Build authenticated Google Drive v3 client from local `secrets/drive_token.json` if present."""
    if not DRIVE_TOKEN_PATH.exists():
        return None
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    creds = Credentials.from_authorized_user_file(str(DRIVE_TOKEN_PATH), DRIVE_SCOPES)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        DRIVE_TOKEN_PATH.write_text(creds.to_json(), encoding="utf-8")
    if not creds.valid:
        return None
    return build("drive", "v3", credentials=creds, cache_discovery=False)


def _gdrive_read_doc_text(doc_id: str) -> str:
    svc = _get_drive_api_service()
    if svc is not None:
        raw_bytes = svc.files().export_media(fileId=doc_id, mimeType="text/plain").execute()
        return raw_bytes.decode("utf-8") if isinstance(raw_bytes, (bytes, bytearray)) else str(raw_bytes)

    with tempfile.TemporaryDirectory() as td:
        out_file = Path(td) / "queue.txt"
        proc = subprocess.run(
            ["gdrive", "readonly", "export", doc_id, str(out_file), "--format", "txt"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=30,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"gdrive export 실패: {(proc.stderr or proc.stdout).strip()[:300]}")
        return out_file.read_text(encoding="utf-8")


def _gdrive_write_doc_text(doc_id: str, new_text: str) -> None:
    svc = _get_drive_api_service()
    if svc is not None:
        from googleapiclient.http import MediaInMemoryUpload

        media = MediaInMemoryUpload(new_text.encode("utf-8"), mimetype="text/markdown", resumable=False)
        svc.files().update(fileId=doc_id, media_body=media).execute()
        return

    with tempfile.TemporaryDirectory() as td:
        in_file = Path(td) / "queue_updated.md"
        in_file.write_text(new_text, encoding="utf-8")
        proc = subprocess.run(
            ["gdrive", "mutate", "update", doc_id, str(in_file)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=30,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"gdrive update 실패: {(proc.stderr or proc.stdout).strip()[:300]}")


def poll_google_drive_queue_once(doc_id: Optional[str] = None) -> Dict[str, Any]:
    target_id = (doc_id or DEFAULT_QUEUE_DOC_ID or "").strip()
    _BRIDGE_STATE["lastPollAt"] = datetime.now(KST).isoformat()
    if not target_id:
        _BRIDGE_STATE["lastError"] = "우진_제어명령_큐 문서 ID가 설정되지 않았습니다."
        return {"ok": False, "error": _BRIDGE_STATE["lastError"]}
    try:
        res = process_command_queue_once(
            read_doc_fn=lambda: _gdrive_read_doc_text(target_id),
            write_doc_fn=lambda txt: _gdrive_write_doc_text(target_id, txt),
        )
        res["docId"] = target_id
        res["docName"] = QUEUE_DOC_NAME
        res["authMode"] = "oauth_token" if DRIVE_TOKEN_PATH.exists() else "gdrive_cli"
        _BRIDGE_STATE["lastError"] = None
        _BRIDGE_STATE["lastResult"] = {"executedCount": len(res.get("executedIds") or [])}
        return res
    except Exception as exc:
        _BRIDGE_STATE["lastError"] = str(exc)[:300]
        return {"ok": False, "docId": target_id, "error": str(exc)}


# ---------------------------------------------------------------------------
# Background 20-Second Polling Worker (v4.3.5)
# ---------------------------------------------------------------------------
_BRIDGE_STOP_EVENT = threading.Event()
_BRIDGE_THREAD: Optional[threading.Thread] = None
_BRIDGE_STATE: Dict[str, Any] = {
    "active": False,
    "pollIntervalSec": 20,
    "docId": DEFAULT_QUEUE_DOC_ID,
    "docName": QUEUE_DOC_NAME,
    "lastPollAt": "",
    "lastError": None,
    "lastResult": None,
}


def _drive_bridge_loop() -> None:
    while not _BRIDGE_STOP_EVENT.is_set():
        try:
            poll_google_drive_queue_once()
        except Exception as exc:
            _BRIDGE_STATE["lastError"] = str(exc)[:300]
        _BRIDGE_STOP_EVENT.wait(timeout=int(_BRIDGE_STATE.get("pollIntervalSec") or 20))


def start_drive_bridge_worker(poll_interval_sec: int = 20) -> None:
    global _BRIDGE_THREAD
    if _BRIDGE_THREAD is not None and _BRIDGE_THREAD.is_alive():
        _BRIDGE_STATE["active"] = True
        return
    _BRIDGE_STOP_EVENT.clear()
    _BRIDGE_STATE["pollIntervalSec"] = max(10, int(poll_interval_sec))
    _BRIDGE_STATE["active"] = True
    _BRIDGE_THREAD = threading.Thread(target=_drive_bridge_loop, name="woojin-drive-bridge", daemon=True)
    _BRIDGE_THREAD.start()


def stop_drive_bridge_worker() -> None:
    global _BRIDGE_THREAD
    _BRIDGE_STOP_EVENT.set()
    _BRIDGE_STATE["active"] = False
    if _BRIDGE_THREAD is not None and _BRIDGE_THREAD.is_alive():
        _BRIDGE_THREAD.join(timeout=2.0)
    _BRIDGE_THREAD = None


def get_drive_bridge_status() -> Dict[str, Any]:
    return {
        "driveBridgeActive": bool(_BRIDGE_STATE.get("active")),
        "authMode": "oauth_token" if DRIVE_TOKEN_PATH.exists() else "gdrive_cli",
        "oauthTokenReady": DRIVE_TOKEN_PATH.exists(),
        "pollIntervalSec": int(_BRIDGE_STATE.get("pollIntervalSec") or 20),
        "docId": _BRIDGE_STATE.get("docId") or DEFAULT_QUEUE_DOC_ID,
        "docName": _BRIDGE_STATE.get("docName") or QUEUE_DOC_NAME,
        "lastPollAt": _BRIDGE_STATE.get("lastPollAt") or "",
        "lastError": _BRIDGE_STATE.get("lastError"),
    }
