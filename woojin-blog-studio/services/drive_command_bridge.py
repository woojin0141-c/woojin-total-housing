"""
Google Drive Command Queue Bridge (v4.3.2 STEP 3-3C)
- Polls `우진_제어명령_큐` Google Doc every 20s (when enabled).
- Smart-quote (`“”‘’`) & invisible whitespace (`\u00a0`, `\u200b`, `\ufeff`) normalization before JSON parsing.
- Merge-on-Write (Lost Update prevention): always re-reads latest document before writing back so newly appended PENDING commands are never lost.
- `cmd_id` idempotency guard prevents duplicate execution.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional

from core.db import get_conn, write_tx
from services.control_dispatcher import dispatch_control_action

KST = timezone(timedelta(hours=9))
QUEUE_DOC_NAME = "우진_제어명령_큐"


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


def normalize_google_docs_json(raw_text: str) -> str:
    """Normalize Google Docs smart quotes and special spaces so JSON parses cleanly."""
    s = str(raw_text or "")
    replacements = {
        "\u201c": '"',  # “
        "\u201d": '"',  # ”
        "\u2018": "'",  # ‘
        "\u2019": "'",  # ’
        "\u00a0": " ",  # NBSP
        "\u200b": "",   # ZWSP
        "\ufeff": "",   # BOM
    }
    for k, v in replacements.items():
        s = s.replace(k, v)
    # Strip markdown code fences if present
    s = re.sub(r"^```(?:json)?\s*|\s*```$", "", s.strip(), flags=re.IGNORECASE)
    return s.strip()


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
    seen_ids = set()
    for item in latest_doc_items:
        cid = str(item.get("cmd_id") or "").strip()
        if cid and cid in executed_updates:
            updated = dict(item)
            updated.update(executed_updates[cid])
            merged.append(updated)
            seen_ids.add(cid)
        else:
            merged.append(dict(item))
            if cid:
                seen_ids.add(cid)
    return merged


def process_command_queue_once(
    read_doc_fn: Callable[[], str],
    write_doc_fn: Callable[[str], None],
) -> Dict[str, Any]:
    """
    Execute pending commands once with `cmd_id` idempotency + Merge-on-Write lost-update guard.
    """
    ensure_drive_cmd_table()
    initial_items = parse_command_queue_text(read_doc_fn())
    conn = get_conn()
    try:
        already_done = {r["cmd_id"] for r in conn.execute("SELECT cmd_id FROM drive_executed_commands").fetchall()}
    finally:
        conn.close()

    updates: Dict[str, Dict[str, Any]] = {}
    executed_ids: List[str] = []
    skipped_ids: List[str] = []

    for item in initial_items:
        cid = str(item.get("cmd_id") or "").strip()
        status = str(item.get("status") or "PENDING").strip().upper()
        if not cid or status != "PENDING":
            continue
        if cid in already_done:
            skipped_ids.append(cid)
            updates[cid] = {"status": "SKIPPED_DUPLICATE", "updated_at": datetime.now(KST).isoformat()}
            continue

        res = dispatch_control_action(
            action=item.get("action"),
            command_text=str(item.get("command") or ""),
            params=item.get("params") if isinstance(item.get("params"), dict) else None,
            source="drive_queue",
        )
        new_status = (
            "AWAITING_APPROVAL"
            if res.get("requiresApproval")
            else ("DONE" if res.get("ok") else "BLOCKED")
        )
        now_iso = datetime.now(KST).isoformat()
        with write_tx() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO drive_executed_commands (cmd_id, action, status, executed_at) VALUES (?, ?, ?, ?)",
                (cid, str(res.get("action") or item.get("action") or ""), new_status, now_iso),
            )
        executed_ids.append(cid)
        updates[cid] = {
            "status": new_status,
            "result_summary": str(res.get("message") or res.get("permissionTier") or "OK")[:200],
            "updated_at": now_iso,
        }

    if updates:
        # Re-read right before writing so any concurrently added PENDING commands are preserved
        latest_items = parse_command_queue_text(read_doc_fn())
        merged = merge_command_queue_state(latest_items, updates)
        write_doc_fn(json.dumps({"queue": QUEUE_DOC_NAME, "commands": merged}, ensure_ascii=False, indent=2))

    return {
        "ok": True,
        "executedIds": executed_ids,
        "skippedDuplicateIds": skipped_ids,
        "updatedCount": len(updates),
    }
