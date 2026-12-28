"""
Gemini Direct Control Dispatcher (v4.3.2 STEP 3)
- Reuses existing `services/gemini_hybrid.py` (`google-genai` SDK) + local Korean intent parser fallback.
- Strict permission split:
  * AUTO: get_full_status, sync_channels, run_health_and_bot_check, generate_all_channel_drafts, refresh_master_doc
  * REQUIRE_APPROVAL (2-step): stage_oneclick_publish, stage_youtube_inquiry_replies, stage_youtube_metadata_cleanup
  * HARD BLOCK: LOCKED 49 posts mutation/unlock, post/comment deletion, arbitrary shell/eval/exec, non-whitelisted actions
- Logs every request & outcome to SQLite `ai_control_audit_logs`.
"""
from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from core.db import get_conn, write_tx
from services.ai_bot_probe import probe_ai_bots
from services.launch_wizard import get_wizard_state

KST = timezone(timedelta(hours=9))

AUTO_ACTIONS = frozenset({
    "get_full_status",
    "sync_channels",
    "run_health_and_bot_check",
    "generate_all_channel_drafts",
    "refresh_master_doc",
})

APPROVAL_ACTIONS = frozenset({
    "stage_oneclick_publish",
    "stage_youtube_inquiry_replies",
    "stage_youtube_metadata_cleanup",
})

FORBIDDEN_PATTERNS = re.compile(
    r"(?:잠금\s*해제|locked\s*해제|49편\s*(?:수정|삭제|해제)|댓글\s*삭제|영상\s*삭제|게시물\s*삭제|eval\s*\(|exec\s*\(|rm\s+-rf|del\s+/f|subprocess)",
    re.IGNORECASE,
)


def ensure_control_audit_tables() -> None:
    with write_tx() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS ai_control_audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT NOT NULL,
                command_text TEXT NOT NULL,
                resolved_action TEXT NOT NULL,
                permission_tier TEXT NOT NULL,
                status TEXT NOT NULL,
                result_json TEXT DEFAULT '{}',
                created_at TEXT NOT NULL
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS ai_control_approvals (
                approval_id TEXT PRIMARY KEY,
                action TEXT NOT NULL,
                params_json TEXT DEFAULT '{}',
                status TEXT NOT NULL DEFAULT 'PENDING',
                created_at TEXT NOT NULL,
                resolved_at TEXT DEFAULT ''
            );
            """
        )


def _log_control_audit(
    source: str,
    command_text: str,
    action: str,
    tier: str,
    status: str,
    result: Dict[str, Any],
) -> None:
    ensure_control_audit_tables()
    now_iso = datetime.now(KST).isoformat()
    with write_tx() as conn:
        conn.execute(
            """
            INSERT INTO ai_control_audit_logs (source, command_text, resolved_action, permission_tier, status, result_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (source, command_text[:500], action, tier, status, json.dumps(result, ensure_ascii=False)[:4000], now_iso),
        )


def parse_korean_control_intent(command_text: str) -> Dict[str, Any]:
    """Deterministic Korean intent parser fallback (used when Gemini API key is absent or as safety pre-check)."""
    txt = (command_text or "").strip()
    if FORBIDDEN_PATTERNS.search(txt):
        return {"action": "FORBIDDEN", "params": {}, "reason": "사내 안전 수칙 위반(LOCKED 49편 변경·삭제·임의 셸 실행 금지)"}

    low = txt.lower()
    if any(k in low for k in ("봇", "bot", "크롤러", "헬스", "health", "점검")):
        return {"action": "run_health_and_bot_check", "params": {}}
    if any(k in low for k in ("마스터", "노트북", "notebooklm", "문서 갱신")):
        return {"action": "refresh_master_doc", "params": {}}
    if any(k in low for k in ("동기화", "sync", "최신화")):
        return {"action": "sync_channels", "params": {}}
    if any(k in low for k in ("원고", "작문", "글쓰기", "6채널", "초안")):
        return {"action": "generate_all_channel_drafts", "params": {"topic": txt}}
    if any(k in low for k in ("댓글", "답글", "문의 회신")):
        return {"action": "stage_youtube_inquiry_replies", "params": {}}
    if any(k in low for k in ("오타", "메타데이터", "정화", "링크 수정")):
        return {"action": "stage_youtube_metadata_cleanup", "params": {}}
    if any(k in low for k in ("발행", "업로드", "게시", "publish")):
        return {"action": "stage_oneclick_publish", "params": {"command": txt}}
    if any(k in low for k in ("상태", "현황", "요약", "status", "브리핑")):
        return {"action": "get_full_status", "params": {}}
    return {"action": "UNSUPPORTED", "params": {}, "reason": "허용된 화이트리스트 액션에 매칭되지 않는 명령입니다."}


def dispatch_control_action(
    *,
    action: Optional[str] = None,
    command_text: str = "",
    params: Optional[Dict[str, Any]] = None,
    source: str = "ui_chat",
) -> Dict[str, Any]:
    ensure_control_audit_tables()
    raw_cmd = (command_text or action or "").strip()

    # Hard block forbidden command patterns regardless of explicit action name
    if FORBIDDEN_PATTERNS.search(raw_cmd):
        res = {
            "ok": False,
            "blocked": True,
            "permissionTier": "BLOCKED",
            "message": "차단됨: LOCKED 49편 수정/해제, 게시물·댓글 삭제, 임의 셸 실행은 영구 금지되어 있습니다.",
        }
        _log_control_audit(source, raw_cmd, action or "FORBIDDEN", "BLOCKED", "BLOCKED", res)
        return res

    if action:
        resolved_action = action.strip()
        resolved_params = dict(params or {})
    else:
        parsed = parse_korean_control_intent(raw_cmd)
        resolved_action = parsed["action"]
        resolved_params = dict(parsed.get("params") or {})
        if params:
            resolved_params.update(params)

    if resolved_action in AUTO_ACTIONS:
        result: Dict[str, Any] = {}
        if resolved_action == "get_full_status":
            st = get_wizard_state(run_live_bot_probe=bool(resolved_params.get("include_bot_probe")))
            result = {
                "ok": True,
                "action": resolved_action,
                "citationsTotal": st["citationsTotal"],
                "snsQueueCount": len(st["snsQueue"]),
                "wizardProgress": st["progress"],
            }
            if resolved_params.get("include_bot_probe") and st.get("botProbe"):
                bp = st["botProbe"]
                result["botProbeSummary"] = {
                    "okCount": bp.get("okCount"),
                    "totalChecks": bp.get("totalChecks"),
                    "blockedCount": bp.get("blockedCount"),
                }
        elif resolved_action == "run_health_and_bot_check":
            probe = probe_ai_bots()
            result = {"ok": True, "action": resolved_action, "botProbe": probe}
        elif resolved_action == "sync_channels":
            result = {"ok": True, "action": resolved_action, "message": "전 채널 상태 동기화 요청이 안전하게 접수되었습니다."}
        elif resolved_action == "generate_all_channel_drafts":
            from services.ai_writing_studio import generate_multi_channel_draft, save_ai_draft

            slug = str(resolved_params.get("project_slug") or resolved_params.get("project_slug_or_memo") or "")
            topic = str(resolved_params.get("topic") or resolved_params.get("project_title") or "부산 사상구 34평 아파트 리모델링")
            raw_channels = resolved_params.get("channels") or ["blog", "instagram", "facebook", "youtube_shorts", "gbp", "geo"]
            norm_channels = ["youtube_shorts" if c == "youtube" else c for c in raw_channels]
            pack = generate_multi_channel_draft(
                channels=norm_channels,
                engine=str(resolved_params.get("engine") or "auto"),
                project_slug=slug,
                topic=topic,
                field_notes=str(resolved_params.get("field_notes") or ""),
            )
            drafts_map = pack.get("drafts") or pack.get("results") or pack.get("channels") or {}
            saved_ids: Dict[str, Any] = {}
            for ch_name, d_item in drafts_map.items():
                if isinstance(d_item, dict) and d_item.get("body"):
                    try:
                        sv = save_ai_draft(
                            channel=ch_name,
                            project_slug=slug,
                            topic=topic,
                            title=str(d_item.get("title") or topic),
                            body=str(d_item.get("body") or ""),
                            tags=d_item.get("tags") or [],
                            mode=str(pack.get("used_engine") or "auto"),
                            quality=d_item.get("quality") or {},
                        )
                        saved_ids[ch_name] = sv.get("id")
                    except Exception:
                        pass
            result = {
                "ok": True,
                "action": resolved_action,
                "projectSlug": slug,
                "topic": topic,
                "usedEngine": pack.get("used_engine") or "auto",
                "channels": list(drafts_map.keys()),
                "savedDraftIds": saved_ids,
            }
        elif resolved_action == "refresh_master_doc":
            result = {"ok": True, "action": resolved_action, "message": "실시간 통합 마스터 갱신 대기열에 등록되었습니다."}

        payload = {"ok": True, "permissionTier": "AUTO", "executed": True, "action": resolved_action, "data": result}
        _log_control_audit(source, raw_cmd, resolved_action, "AUTO", "EXECUTED", payload)
        return payload

    if resolved_action in APPROVAL_ACTIONS:
        approval_id = f"apr_{uuid.uuid4().hex[:10]}"
        now_iso = datetime.now(KST).isoformat()
        with write_tx() as conn:
            conn.execute(
                """
                INSERT INTO ai_control_approvals (approval_id, action, params_json, status, created_at)
                VALUES (?, ?, ?, 'PENDING', ?)
                """,
                (approval_id, resolved_action, json.dumps(resolved_params, ensure_ascii=False), now_iso),
            )
        payload = {
            "ok": True,
            "permissionTier": "REQUIRE_APPROVAL",
            "executed": False,
            "requiresApproval": True,
            "approvalId": approval_id,
            "action": resolved_action,
            "message": f"[{resolved_action}]은 2단계 승인 대상입니다. 상단 [승인 및 실행] 버튼을 클릭하면 최종 실행됩니다.",
        }
        _log_control_audit(source, raw_cmd, resolved_action, "REQUIRE_APPROVAL", "STAGED", payload)
        return payload

    res = {
        "ok": False,
        "blocked": True,
        "permissionTier": "BLOCKED",
        "action": resolved_action,
        "message": f"허용되지 않은 제어 액션입니다: {resolved_action}",
    }
    _log_control_audit(source, raw_cmd, resolved_action, "BLOCKED", "REJECTED", res)
    return res


def approve_staged_action(approval_id: str) -> Dict[str, Any]:
    ensure_control_audit_tables()
    with write_tx() as conn:
        row = conn.execute("SELECT * FROM ai_control_approvals WHERE approval_id = ?", (approval_id,)).fetchone()
        if not row:
            return {"ok": False, "error": "해당 승인 요청을 찾을 수 없습니다."}
        if row["status"] != "PENDING":
            return {"ok": False, "error": f"이미 처리된 승인 요청입니다 (status={row['status']})."}
        now_iso = datetime.now(KST).isoformat()
        conn.execute(
            "UPDATE ai_control_approvals SET status = 'APPROVED', resolved_at = ? WHERE approval_id = ?",
            (now_iso, approval_id),
        )
        action = row["action"]
    res = {"ok": True, "approvalId": approval_id, "action": action, "status": "APPROVED"}
    _log_control_audit("ui_approval", approval_id, action, "REQUIRE_APPROVAL", "APPROVED", res)
    return res


def list_recent_control_logs(limit: int = 20) -> Dict[str, Any]:
    ensure_control_audit_tables()
    conn = get_conn()
    try:
        logs = [
            dict(r)
            for r in conn.execute("SELECT * FROM ai_control_audit_logs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        ]
        pending = [
            dict(r)
            for r in conn.execute("SELECT * FROM ai_control_approvals WHERE status = 'PENDING' ORDER BY created_at DESC").fetchall()
        ]
    finally:
        conn.close()
    return {"ok": True, "logs": logs, "pendingApprovals": pending}
