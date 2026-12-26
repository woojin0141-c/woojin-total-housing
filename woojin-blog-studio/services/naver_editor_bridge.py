"""
Woojin Editor Bridge Service (Human-in-the-Loop Naver Blog SmartEditor ONE Assist)
================================================================================
Generates photo-preserving, paragraph-targeted edit patches for unlocked Naver Blog
posts and serves them to the local Chrome Extension (`chrome-extension/`).

3-Layer Non-Negotiable Safety Guardrails:
  1) Hard-block any post with `posts.is_locked = 1` (49+ protected high-rank posts).
  2) Hard-enforce weekly 3-post edit limit & 14-day per-post cooldown (`edit_logs`).
  3) Never auto-publish, never delete posts, never collect credentials/cookies,
     and never wipe/overwrite SmartEditor ONE photo blocks (`.se-image*`).
"""

from __future__ import annotations

import io
import json
import os
import re
import zipfile
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from core.db import STUDIO_DIR, get_conn, write_tx
from core.quality_rules import apply_typo_fixes, detect_typos, load_quality_rules

KST = timezone(timedelta(hours=9))
BRIDGE_VERSION = "1.0.0"
WEEKLY_EDIT_LIMIT = 3
COOLDOWN_DAYS = 14
NAVER_BLOG_ID = "woojin0141"
EXTENSION_DIR = os.path.join(STUDIO_DIR, "chrome-extension")


class BridgeLockedPostError(PermissionError):
    """Raised when attempting to create/serve a patch for a LOCKED post."""


class BridgeSafetyLimitError(ValueError):
    """Raised when weekly 3-post limit or 14-day cooldown blocks editing."""


def build_naver_edit_url(log_no: str, blog_id: str = NAVER_BLOG_ID) -> str:
    clean_no = re.sub(r"[^0-9]", "", str(log_no or ""))
    return f"https://blog.naver.com/PostUpdateForm.naver?blogId={blog_id}&logNo={clean_no}"


def build_naver_post_url(log_no: str, blog_id: str = NAVER_BLOG_ID) -> str:
    clean_no = re.sub(r"[^0-9]", "", str(log_no or ""))
    return f"https://blog.naver.com/{blog_id}/{clean_no}"


def init_editor_bridge_schema(db_path: Optional[str] = None) -> None:
    with write_tx(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS editor_patches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                log_no TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'READY',
                orig_title TEXT NOT NULL DEFAULT '',
                new_title TEXT NOT NULL DEFAULT '',
                replacements_json TEXT NOT NULL DEFAULT '[]',
                remove_lines_json TEXT NOT NULL DEFAULT '[]',
                cta_rotation TEXT NOT NULL DEFAULT 'A',
                new_cta_block TEXT NOT NULL DEFAULT '',
                deep_link_url TEXT NOT NULL DEFAULT '',
                deep_link_label TEXT NOT NULL DEFAULT '',
                new_tags_json TEXT NOT NULL DEFAULT '[]',
                edit_summary TEXT NOT NULL DEFAULT '',
                naver_edit_url TEXT NOT NULL DEFAULT '',
                applied_report_json TEXT NOT NULL DEFAULT '{}',
                created_by TEXT NOT NULL DEFAULT '통합관리센터',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                applied_at TEXT NOT NULL DEFAULT '',
                published_at TEXT NOT NULL DEFAULT ''
            )
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_editor_patches_log_status
                ON editor_patches (log_no, status)
            """
        )


def _weekly_and_cooldown_state(conn, log_no: str = "") -> Dict[str, Any]:
    now = datetime.now(KST)
    today_str = now.strftime("%Y-%m-%d")
    monday = (now - timedelta(days=now.weekday())).strftime("%Y-%m-%d")

    weekly_used = conn.execute(
        "SELECT COUNT(*) FROM edit_logs WHERE substr(edited_at, 1, 10) >= ?",
        (monday,),
    ).fetchone()[0]

    cooldown_lock_until = ""
    if log_no:
        row = conn.execute(
            "SELECT lock_until_14d FROM edit_logs WHERE log_no = ? AND lock_until_14d >= ? ORDER BY id DESC LIMIT 1",
            (log_no, today_str),
        ).fetchone()
        if row:
            cooldown_lock_until = row["lock_until_14d"]

    return {
        "now": now,
        "today": today_str,
        "weekStart": monday,
        "weeklyLimit": WEEKLY_EDIT_LIMIT,
        "weeklyUsed": int(weekly_used),
        "weeklyRemaining": max(0, WEEKLY_EDIT_LIMIT - int(weekly_used)),
        "cooldownLockUntil": cooldown_lock_until,
    }


def _assert_post_editable(conn, log_no: str) -> Dict[str, Any]:
    """Enforce 3-layer safety gate before creating/serving/publishing a patch."""
    post = conn.execute("SELECT * FROM posts WHERE log_no = ?", (log_no,)).fetchone()
    if not post:
        raise LookupError(f"글번호 {log_no} 게시글을 찾을 수 없습니다.")
    if int(post["is_locked"] or 0) == 1:
        reason = post["lock_reason"] or "검색 상위·조회수 TOP30 영구 보호 글"
        raise BridgeLockedPostError(
            f"🔒 영구 보호 잠금(LOCKED) 게시글({log_no})은 수정 패치를 생성하거나 적용할 수 없습니다. 사유: {reason}"
        )

    cd = _weekly_and_cooldown_state(conn, log_no=log_no)
    if cd["cooldownLockUntil"]:
        raise BridgeSafetyLimitError(
            f"⏳ 14일 재수정 금지 쿨다운 중인 글입니다 (해제일: {cd['cooldownLockUntil']})."
        )
    if cd["weeklyUsed"] >= WEEKLY_EDIT_LIMIT:
        raise BridgeSafetyLimitError(
            f"🛑 금주 안전 수정 한도(주 {WEEKLY_EDIT_LIMIT}편)에 도달했습니다 ({cd['weeklyUsed']}/{WEEKLY_EDIT_LIMIT} 사용). 다음 주 월요일 이후에 진행하세요."
        )
    return dict(post)


def _clean_title(raw_title: str, rules: Dict[str, Any]) -> Tuple[str, List[str]]:
    title = (raw_title or "").strip()
    fixed, notes = apply_typo_fixes(title, rules)
    if "  " in fixed:
        fixed = re.sub(r"\s{2,}", " ", fixed).strip()
        notes.append("제목 내 연속 공백 정리")
    return fixed, list(dict.fromkeys(notes))


def _build_targeted_replacements(
    orig_body: str,
    custom_body: Optional[str],
    rules: Dict[str, Any],
) -> Tuple[List[Dict[str, str]], List[str], List[str]]:
    """
    Build exact photo-safe text replacements and legacy line removals.
    NEVER instructs the editor to wipe the whole body or remove image blocks.
    """
    src_body = orig_body or ""
    replacements: List[Dict[str, str]] = []
    seen_find = set()
    summary_notes: List[str] = []

    # 1) Standard 7+ Woojin brand/spelling typos detected in original body
    for hit in detect_typos(src_body, rules):
        wrong = hit["wrong"]
        right = hit["right"]
        if wrong and right and wrong != right and wrong not in seen_find:
            seen_find.add(wrong)
            replacements.append(
                {
                    "find": wrong,
                    "replace": right,
                    "reason": f"오타 교정 ({hit.get('group') or '표준'})",
                }
            )
            summary_notes.append(f"오타 {wrong}→{right}")

    if "인테리 " in src_body and "인테리 " not in seen_find:
        seen_find.add("인테리 ")
        replacements.append(
            {"find": "인테리 ", "replace": "인테리어 ", "reason": "오타 교정"}
        )
        summary_notes.append("오타 인테리→인테리어")

    # 2) Legacy Dongnae showroom & banned copy-paste lines to remove cleanly
    banned_legacy = list(
        dict.fromkeys(
            (rules.get("bannedLegacyPhrases") or [])
            + (rules.get("legacyShowroomPhrases") or [])
        )
    )
    remove_lines: List[str] = []
    seen_remove = set()
    scan_text = f"{src_body}\n{custom_body or ''}"
    for line in scan_text.splitlines():
        s_line = line.strip()
        if not s_line:
            continue
        matched_phrase = next((p for p in banned_legacy if p and p in s_line), None)
        if matched_phrase:
            if s_line not in seen_remove:
                seen_remove.add(s_line)
                remove_lines.append(s_line)
                summary_notes.append(f"구 문구 제거({matched_phrase})")

    # Always include core legacy showroom triggers so live SmartEditor DOM catches them even if DB snapshot differs
    for phrase in rules.get("legacyShowroomPhrases") or ["동래점 쇼룸", "동래점"]:
        if phrase in scan_text and phrase not in seen_remove:
            seen_remove.add(phrase)
            remove_lines.append(phrase)

    # 3) If user edited specific lines in Tab 3 (same line structure), capture line-level diffs
    if custom_body and custom_body.strip():
        orig_lines = [ln.strip() for ln in src_body.splitlines() if ln.strip()]
        new_lines = [ln.strip() for ln in custom_body.splitlines() if ln.strip()]
        if orig_lines and len(orig_lines) == len(new_lines):
            for o_ln, n_ln in zip(orig_lines, new_lines):
                if o_ln != n_ln and len(o_ln) >= 6 and o_ln not in seen_find:
                    # Skip lines that are pure hashtag lines (handled by tags box)
                    if o_ln.startswith("#") and n_ln.startswith("#"):
                        continue
                    seen_find.add(o_ln)
                    replacements.append(
                        {"find": o_ln, "replace": n_ln, "reason": "사용자 수정 문단 반영"}
                    )
                    summary_notes.append("지정 문단 문구 수정")

    return replacements, remove_lines, list(dict.fromkeys(summary_notes))


def _serialize_patch(row) -> Dict[str, Any]:
    d = dict(row)
    return {
        "id": d["id"],
        "logNo": d["log_no"],
        "status": d["status"],
        "origTitle": d["orig_title"],
        "newTitle": d["new_title"],
        "titleChanged": (d["orig_title"] or "").strip() != (d["new_title"] or "").strip(),
        "replacements": json.loads(d["replacements_json"] or "[]"),
        "removeLines": json.loads(d["remove_lines_json"] or "[]"),
        "ctaRotation": d["cta_rotation"],
        "newCtaBlock": d["new_cta_block"],
        "deepLinkUrl": d["deep_link_url"],
        "deepLinkLabel": d["deep_link_label"],
        "newTags": json.loads(d["new_tags_json"] or "[]"),
        "editSummary": d["edit_summary"],
        "naverEditUrl": d["naver_edit_url"] or build_naver_edit_url(d["log_no"]),
        "naverPostUrl": build_naver_post_url(d["log_no"]),
        "appliedReport": json.loads(d["applied_report_json"] or "{}"),
        "createdBy": d["created_by"],
        "createdAt": d["created_at"],
        "updatedAt": d["updated_at"],
        "appliedAt": d["applied_at"],
        "publishedAt": d["published_at"],
        "safetyPolicy": {
            "preserveAllPhotos": True,
            "humanMustClickPublish": True,
            "autoPublishForbidden": True,
        },
    }


def get_bridge_status(db_path: Optional[str] = None) -> Dict[str, Any]:
    init_editor_bridge_schema(db_path)
    conn = get_conn(db_path)
    try:
        cd = _weekly_and_cooldown_state(conn)
        ready_cnt = conn.execute(
            "SELECT COUNT(*) FROM editor_patches WHERE status IN ('READY', 'APPLIED')"
        ).fetchone()[0]
        pub_cnt = conn.execute(
            "SELECT COUNT(*) FROM editor_patches WHERE status = 'PUBLISHED'"
        ).fetchone()[0]
        locked_cnt = conn.execute(
            "SELECT COUNT(*) FROM posts WHERE is_locked = 1"
        ).fetchone()[0]
    finally:
        conn.close()

    return {
        "ok": True,
        "bridgeVersion": BRIDGE_VERSION,
        "extensionAvailable": os.path.isdir(EXTENSION_DIR),
        "extensionDir": EXTENSION_DIR,
        "weeklyLimit": cd["weeklyLimit"],
        "weeklyUsed": cd["weeklyUsed"],
        "weeklyRemaining": cd["weeklyRemaining"],
        "weekStart": cd["weekStart"],
        "lockedPostsCount": int(locked_cnt),
        "pendingPatchesCount": int(ready_cnt),
        "publishedPatchesCount": int(pub_cnt),
        "guardrails": {
            "lockedPostsBlocked": True,
            "weeklyCapEnforced": True,
            "cooldown14dEnforced": True,
            "photosPreserved": True,
            "humanFinalPublishRequired": True,
        },
    }


def list_editor_patches(
    status: Optional[str] = None,
    limit: int = 30,
    db_path: Optional[str] = None,
) -> List[Dict[str, Any]]:
    init_editor_bridge_schema(db_path)
    conn = get_conn(db_path)
    try:
        if status and status != "ALL":
            rows = conn.execute(
                "SELECT * FROM editor_patches WHERE status = ? ORDER BY updated_at DESC LIMIT ?",
                (status.upper(), max(1, min(int(limit), 100))),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM editor_patches ORDER BY CASE status WHEN 'READY' THEN 1 WHEN 'APPLIED' THEN 2 WHEN 'PUBLISHED' THEN 3 ELSE 4 END, updated_at DESC LIMIT ?",
                (max(1, min(int(limit), 100)),),
            ).fetchall()
        return [_serialize_patch(r) for r in rows]
    finally:
        conn.close()


def create_or_update_patch(
    log_no: str,
    analyzer: Any,
    custom_title: Optional[str] = None,
    custom_body: Optional[str] = None,
    custom_cta_rotation: Optional[str] = None,
    custom_tags: Optional[List[str]] = None,
    custom_replacements: Optional[List[Dict[str, str]]] = None,
    edit_summary: Optional[str] = None,
    created_by: str = "통합관리센터",
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    init_editor_bridge_schema(db_path)
    clean_log_no = re.sub(r"[^0-9]", "", str(log_no or ""))
    if not clean_log_no:
        raise ValueError("유효한 네이버 블로그 글번호(숫자)를 입력해 주세요.")

    rules = load_quality_rules()

    # Validate post & safety guardrails first (read)
    conn = get_conn(db_path)
    try:
        post = _assert_post_editable(conn, clean_log_no)
    finally:
        conn.close()

    orig_title = (post.get("title") or "").strip()
    orig_body = post.get("body_text") or ""
    target_kw = (post.get("target_keyword") or "").strip()
    img_cnt = int(post.get("image_count") or 25)

    candidate_title = (custom_title or "").strip() or orig_title
    new_title, title_notes = _clean_title(candidate_title, rules)

    replacements, remove_lines, body_notes = _build_targeted_replacements(
        orig_body=orig_body,
        custom_body=custom_body,
        rules=rules,
    )
    if custom_replacements:
        existing_finds = {r["find"] for r in replacements}
        for item in custom_replacements:
            f_txt = str(item.get("find") or "").strip()
            r_txt = str(item.get("replace") or "").strip()
            if f_txt and r_txt and f_txt != r_txt and f_txt not in existing_finds:
                existing_finds.add(f_txt)
                replacements.append(
                    {
                        "find": f_txt,
                        "replace": r_txt,
                        "reason": str(item.get("reason") or "사용자 지정 치환"),
                    }
                )

    # Compute A/B/C CTA rotation & 3+3+2 tags via BlogStudioAnalyzer
    analysis = analyzer.analyze_draft(
        title=new_title,
        body=(custom_body or orig_body),
        image_count=img_cnt,
        target_keyword=target_kw,
        editing_log_no=clean_log_no,
        cta_rotation=custom_cta_rotation,
    )
    cta_info = analysis.get("ctaSuggestion") or {}
    cta_rot = str(cta_info.get("rotationId") or "A")
    cta_body = (cta_info.get("ctaBody") or "").strip()
    deep_link = cta_info.get("deepLink") or {}
    deep_url = str(deep_link.get("url") or "https://woojin-total-housing.pages.dev/projects/")
    deep_label = str(deep_link.get("label") or "우진토탈하우징 공식 시공 사례")

    new_cta_block = f"{cta_body}\n\n▶ {deep_label}: {deep_url}".strip()

    raw_tags = custom_tags if custom_tags else ((cta_info.get("tags332") or {}).get("allTags") or [])
    cleaned_tags: List[str] = []
    for t in raw_tags:
        t_clean = re.sub(r"^#+", "", str(t or "").strip())
        t_clean = re.sub(r"\s+", "", t_clean)
        if t_clean and t_clean != "명지아파트인테리" and t_clean not in cleaned_tags:
            cleaned_tags.append(t_clean)
        if len(cleaned_tags) >= 8:
            break

    auto_notes = list(dict.fromkeys(title_notes + body_notes))
    if orig_title != new_title and not title_notes:
        auto_notes.insert(0, "제목 최적화")
    auto_notes.append(f"하단 {cta_rot}형 CTA·딥링크")
    auto_notes.append(f"3+3+2 태그 {len(cleaned_tags)}개")
    final_summary = (edit_summary or "").strip() or " / ".join(auto_notes[:6])

    now_iso = datetime.now(KST).isoformat()
    edit_url = build_naver_edit_url(clean_log_no)

    with write_tx(db_path) as wconn:
        # Re-check safety inside atomic transaction
        _assert_post_editable(wconn, clean_log_no)

        existing = wconn.execute(
            "SELECT id FROM editor_patches WHERE log_no = ? AND status IN ('READY', 'APPLIED') ORDER BY id DESC LIMIT 1",
            (clean_log_no,),
        ).fetchone()

        if existing:
            patch_id = existing["id"]
            wconn.execute(
                """
                UPDATE editor_patches
                SET status = 'READY',
                    orig_title = ?,
                    new_title = ?,
                    replacements_json = ?,
                    remove_lines_json = ?,
                    cta_rotation = ?,
                    new_cta_block = ?,
                    deep_link_url = ?,
                    deep_link_label = ?,
                    new_tags_json = ?,
                    edit_summary = ?,
                    naver_edit_url = ?,
                    created_by = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                (
                    orig_title,
                    new_title,
                    json.dumps(replacements, ensure_ascii=False),
                    json.dumps(remove_lines, ensure_ascii=False),
                    cta_rot,
                    new_cta_block,
                    deep_url,
                    deep_label,
                    json.dumps(cleaned_tags, ensure_ascii=False),
                    final_summary,
                    edit_url,
                    (created_by or "통합관리센터").strip()[:40],
                    now_iso,
                    patch_id,
                ),
            )
        else:
            cur = wconn.execute(
                """
                INSERT INTO editor_patches (
                    log_no, status, orig_title, new_title,
                    replacements_json, remove_lines_json,
                    cta_rotation, new_cta_block, deep_link_url, deep_link_label,
                    new_tags_json, edit_summary, naver_edit_url,
                    created_by, created_at, updated_at
                )
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    clean_log_no,
                    "READY",
                    orig_title,
                    new_title,
                    json.dumps(replacements, ensure_ascii=False),
                    json.dumps(remove_lines, ensure_ascii=False),
                    cta_rot,
                    new_cta_block,
                    deep_url,
                    deep_label,
                    json.dumps(cleaned_tags, ensure_ascii=False),
                    final_summary,
                    edit_url,
                    (created_by or "통합관리센터").strip()[:40],
                    now_iso,
                    now_iso,
                ),
            )
            patch_id = cur.lastrowid

        row = wconn.execute("SELECT * FROM editor_patches WHERE id = ?", (patch_id,)).fetchone()
        cd = _weekly_and_cooldown_state(wconn, log_no=clean_log_no)

    return {
        "ok": True,
        "patch": _serialize_patch(row),
        "weeklyRemaining": cd["weeklyRemaining"],
        "weeklyUsed": cd["weeklyUsed"],
        "weeklyLimit": cd["weeklyLimit"],
    }


def get_active_patch_for_logno(log_no: str, db_path: Optional[str] = None) -> Dict[str, Any]:
    """
    Called by the Chrome Extension when the user opens a Naver Blog edit page.
    Always re-checks `is_locked`, weekly cap, and 14-day cooldown before returning a patch.
    """
    init_editor_bridge_schema(db_path)
    clean_log_no = re.sub(r"[^0-9]", "", str(log_no or ""))
    if not clean_log_no:
        return {"ok": True, "hasPatch": False, "reason": "유효한 글번호가 아닙니다."}

    conn = get_conn(db_path)
    try:
        post = conn.execute(
            "SELECT log_no, title, is_locked, lock_reason FROM posts WHERE log_no = ?",
            (clean_log_no,),
        ).fetchone()
        if post and int(post["is_locked"] or 0) == 1:
            return {
                "ok": False,
                "blocked": True,
                "hasPatch": False,
                "reason": f"🔒 영구 보호 인기글(LOCKED): {post['lock_reason'] or '수정 금지'}",
            }

        cd = _weekly_and_cooldown_state(conn, log_no=clean_log_no)
        if cd["cooldownLockUntil"]:
            return {
                "ok": False,
                "blocked": True,
                "hasPatch": False,
                "reason": f"⏳ 14일 재수정 금지 쿨다운 중 (해제일: {cd['cooldownLockUntil']})",
            }
        if cd["weeklyUsed"] >= WEEKLY_EDIT_LIMIT:
            return {
                "ok": False,
                "blocked": True,
                "hasPatch": False,
                "reason": f"🛑 금주 안전 수정 한도({cd['weeklyUsed']}/{WEEKLY_EDIT_LIMIT}편) 도달",
            }

        row = conn.execute(
            "SELECT * FROM editor_patches WHERE log_no = ? AND status IN ('READY', 'APPLIED') ORDER BY updated_at DESC LIMIT 1",
            (clean_log_no,),
        ).fetchone()
        if not row:
            return {
                "ok": True,
                "blocked": False,
                "hasPatch": False,
                "weeklyRemaining": cd["weeklyRemaining"],
                "reason": "대기 중인 수정 패치가 없습니다. 통합관리센터에서 [크롬 수정패치]를 먼저 생성하세요.",
            }
        return {
            "ok": True,
            "blocked": False,
            "hasPatch": True,
            "weeklyRemaining": cd["weeklyRemaining"],
            "patch": _serialize_patch(row),
        }
    finally:
        conn.close()


def mark_patch_applied(
    patch_id: int,
    report: Optional[Dict[str, Any]] = None,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    init_editor_bridge_schema(db_path)
    now_iso = datetime.now(KST).isoformat()
    with write_tx(db_path) as conn:
        row = conn.execute("SELECT * FROM editor_patches WHERE id = ?", (patch_id,)).fetchone()
        if not row:
            raise LookupError("수정 패치를 찾을 수 없습니다.")
        if row["status"] == "PUBLISHED":
            return {"ok": True, "patch": _serialize_patch(row), "alreadyPublished": True}
        conn.execute(
            """
            UPDATE editor_patches
            SET status = 'APPLIED',
                applied_report_json = ?,
                applied_at = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (json.dumps(report or {}, ensure_ascii=False), now_iso, now_iso, patch_id),
        )
        updated = conn.execute("SELECT * FROM editor_patches WHERE id = ?", (patch_id,)).fetchone()
    return {"ok": True, "patch": _serialize_patch(updated)}


def mark_patch_published(
    patch_id: int,
    before_rank: str = "",
    summary_override: str = "",
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Called AFTER the human reviews changes in SmartEditor ONE and manually clicks Naver [발행].
    Atomically marks patch PUBLISHED, logs the edit in `edit_logs` (+7d/+14d cooldown),
    and advances the A/B/C CTA rotation.
    """
    init_editor_bridge_schema(db_path)
    now = datetime.now(KST)
    now_iso = now.isoformat()
    d7 = (now + timedelta(days=7)).strftime("%Y-%m-%d")
    d14 = (now + timedelta(days=COOLDOWN_DAYS)).strftime("%Y-%m-%d")
    order = ["A", "B", "C"]

    with write_tx(db_path) as conn:
        row = conn.execute("SELECT * FROM editor_patches WHERE id = ?", (patch_id,)).fetchone()
        if not row:
            raise LookupError("수정 패치를 찾을 수 없습니다.")
        if row["status"] == "PUBLISHED":
            return {"ok": True, "alreadyPublished": True, "patch": _serialize_patch(row)}

        log_no = row["log_no"]
        _assert_post_editable(conn, log_no)

        summary = (summary_override or row["edit_summary"] or "크롬 확장 보조 수정 완료").strip()
        conn.execute(
            """
            INSERT INTO edit_logs (
                log_no, edited_at, edit_summary,
                next_check_7d, next_check_14d, lock_until_14d, before_rank
            )
            VALUES (?,?,?,?,?,?,?)
            """,
            (log_no, now_iso, summary, d7, d14, d14, (before_rank or "").strip()),
        )

        conn.execute(
            """
            UPDATE editor_patches
            SET status = 'PUBLISHED',
                edit_summary = ?,
                published_at = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (summary, now_iso, now_iso, patch_id),
        )

        # Advance CTA rotation A -> B -> C -> A
        rot_row = conn.execute("SELECT value FROM settings WHERE key='next_cta_rotation'").fetchone()
        cur_rot = (rot_row["value"] if rot_row else row["cta_rotation"] or "A").strip()
        nxt_rot = order[(order.index(cur_rot) + 1) % 3] if cur_rot in order else "B"
        conn.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES ('next_cta_rotation', ?)",
            (nxt_rot,),
        )

        updated = conn.execute("SELECT * FROM editor_patches WHERE id = ?", (patch_id,)).fetchone()

    return {
        "ok": True,
        "patch": _serialize_patch(updated),
        "cooldown": {
            "logNo": log_no,
            "nextCheck7d": d7,
            "nextCheck14d": d14,
            "lockUntil14d": d14,
        },
        "nextCtaRotation": nxt_rot,
    }


def cancel_patch(patch_id: int, db_path: Optional[str] = None) -> Dict[str, Any]:
    init_editor_bridge_schema(db_path)
    now_iso = datetime.now(KST).isoformat()
    with write_tx(db_path) as conn:
        row = conn.execute("SELECT id, status FROM editor_patches WHERE id = ?", (patch_id,)).fetchone()
        if not row:
            raise LookupError("수정 패치를 찾을 수 없습니다.")
        if row["status"] == "PUBLISHED":
            raise ValueError("이미 발행 기록이 완료된 패치는 취소할 수 없습니다.")
        conn.execute(
            "UPDATE editor_patches SET status = 'CANCELLED', updated_at = ? WHERE id = ?",
            (now_iso, patch_id),
        )
    return {"ok": True, "cancelledId": patch_id}


def build_extension_zip_bytes(extension_dir: str = EXTENSION_DIR) -> bytes:
    """Package chrome-extension/ folder as a clean ZIP for 1-click install on staff PCs."""
    if not os.path.isdir(extension_dir):
        raise FileNotFoundError("chrome-extension 폴더가 아직 준비되지 않았습니다.")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for root, _, files in os.walk(extension_dir):
            for fname in sorted(files):
                if fname.startswith(".") or fname.endswith(".pyc"):
                    continue
                full_path = os.path.join(root, fname)
                rel_path = os.path.relpath(full_path, extension_dir).replace("\\", "/")
                zf.write(full_path, arcname=f"woojin-editor-bridge/{rel_path}")
    return buf.getvalue()
