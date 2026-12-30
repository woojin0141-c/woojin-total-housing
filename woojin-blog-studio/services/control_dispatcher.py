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
    "get_publish_board",
    "sync_channels",
    "run_health_and_bot_check",
    "generate_all_channel_drafts",
    "auto_generate_and_publish",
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
    if any(k in low for k in ("오늘 발행", "발행 현황", "발행 중", "발행중", "예약 현황", "자동발행 현황", "자동 발행 현황")):
        return {"action": "get_publish_board", "params": {}}
    if any(k in low for k in ("발행", "업로드", "게시", "publish")):
        return {"action": "stage_oneclick_publish", "params": {"command": txt}}
    if any(k in low for k in ("상태", "현황", "요약", "status", "브리핑")):
        return {"action": "get_full_status", "params": {}}
    return {"action": "UNSUPPORTED", "params": {}, "reason": "허용된 화이트리스트 액션에 매칭되지 않는 명령입니다."}


def _retry_fix_quality_once(channel: str, title: str, body: str, tags: Optional[List[str]] = None) -> Dict[str, Any]:
    """Run quality gate; if failed, apply 1 automatic typo/hashtag cleanup retry and re-check."""
    from core.quality_rules import apply_typo_fixes, load_quality_rules, validate_channel_quality

    rules = load_quality_rules()
    gate_ch = "blog" if channel in ("naver_blog", "blog") else ("youtube_shorts" if channel == "youtube_shorts" else channel)
    gate = validate_channel_quality(gate_ch, body, title=title, rules=rules)
    if gate.get("passed"):
        return {"passed": True, "retried": False, "title": title, "body": body, "tags": tags or [], "gate": gate}

    # 1 automatic retry: fix known 7 typos + cap Instagram hashtags to <= 5
    fixed_title = apply_typo_fixes(title or "", rules=rules)[0] if title else ""
    fixed_body = apply_typo_fixes(body or "", rules=rules)[0] if body else ""
    fixed_tags = list(tags or [])
    if channel == "instagram":
        hash_tokens = re.findall(r"#[^\s#]+", fixed_body)
        if len(hash_tokens) > 5:
            for extra in hash_tokens[5:]:
                fixed_body = fixed_body.replace(extra, "").strip()
        fixed_tags = fixed_tags[:5]

    gate2 = validate_channel_quality(gate_ch, fixed_body, title=fixed_title, rules=rules)
    return {
        "passed": bool(gate2.get("passed")),
        "retried": True,
        "title": fixed_title,
        "body": fixed_body,
        "tags": fixed_tags,
        "gate": gate2,
    }


def _find_existing_youtube_upload(project_slug: str, *, is_longform: bool) -> Optional[Dict[str, Any]]:
    """
    Inspect `sns_safety_state.json` `uploaded_registry` for an already uploaded/scheduled
    YouTube video matching `project_slug` and format (`is_longform`) so control queue
    commands never misreport an already-scheduled longform as an empty Shorts draft.
    """
    slug_clean = (project_slug or "").strip().lower()
    if not slug_clean:
        return None
    try:
        from services.shorts_bridge import _load_safety_state
        st = _load_safety_state()
    except Exception:
        return None
    for rec in reversed(st.get("uploaded_registry") or []):
        if not isinstance(rec, dict) or rec.get("platform") != "youtube":
            continue
        rec_slug = str(rec.get("slug") or "").strip().lower()
        if rec_slug != slug_clean:
            continue
        rec_lf = bool(rec.get("is_longform")) or ("longform" in str(rec.get("file_name") or "").lower()) or ("16x9" in str(rec.get("file_name") or "").lower())
        if rec_lf != bool(is_longform):
            continue
        vid = str(rec.get("video_id") or "").strip()
        if not vid:
            continue
        return {
            "videoId": vid,
            "url": f"https://www.youtube.com/watch?v={vid}" if rec_lf else f"https://www.youtube.com/shorts/{vid}",
            "studioUrl": f"https://studio.youtube.com/video/{vid}/edit",
            "title": str(rec.get("title") or ""),
            "publishAtUtc": str(rec.get("publish_at_utc") or ""),
            "uploadedAtUtc": str(rec.get("uploaded_at_utc") or ""),
            "isLongform": rec_lf,
        }
    return None


def run_auto_generate_and_publish(
    *,
    project_slug_or_memo: str = "",
    project_title: str = "",
    channels: Optional[List[str]] = None,
    content_type: str = "",
    engine: str = "auto",
    auto_publish: bool = True,
    enhance_photo: bool = True,
    add_watermark: bool = False,
    field_notes: str = "",
    publish_fn: Optional[Any] = None,
    cooldown_fn: Optional[Any] = None,
    drafts_override: Optional[Dict[str, Dict[str, Any]]] = None,
    youtube_lookup_fn: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    v4.3.3 Full Auto-Pipeline:
    1) Resolve real site photo via `project_media_resolver`
    2) Generate drafts for selected channels + 1-retry quality gate + save to SQLite vault (`savedDraftIds` integers)
    3) If `auto_publish=True`, immediately publish API-supported channels (`facebook`, `instagram`)
       after quality gate + `recovery_1perday` check (already published today -> `SCHEDULED_NEXT_SLOT`)
    4) Preserve `youtube_longform` vs `youtube_shorts` distinction via `content_type` / title hints,
       and detect already-scheduled/uploaded YouTube videos (`ALREADY_SCHEDULED`) instead of leaving `scheduled` empty.
    5) Mark manual channels (`blog`, `gbp`, `geo`) as `READY_FOR_1CLICK` with attached photo paths.
    """
    from services.ai_writing_studio import generate_multi_channel_draft, save_ai_draft
    from services.oneclick_publisher import (
        build_naver_blog_rich_html,
        check_channel_cooldown,
        execute_channel_publish,
    )
    from services.project_media_resolver import resolve_project_media

    target_channels = list(channels or ["instagram", "facebook", "blog", "gbp"])
    ct_hint = (content_type or "").strip().lower()
    is_longform_hint = (
        ct_hint in ("longform", "yt_long", "youtube_longform", "롱폼")
        or "longform" in (project_slug_or_memo or "").lower()
        or "롱폼" in (project_title or "")
    )
    norm_channels = [
        ("youtube_longform" if is_longform_hint else "youtube_shorts") if c == "youtube" else c
        for c in target_channels
    ]

    query = (project_slug_or_memo or project_title or "").strip()
    media = resolve_project_media(query, max_photos=6, run_preflight=False)
    matched_slug = media.get("matchedSlug") or project_slug_or_memo
    topic = (project_title or media.get("matchedTitle") or project_slug_or_memo or "부산 사상구 34평 아파트 리모델링").strip()
    pub_img_url = media.get("public_image_url") or ""
    ig_pub_img_url = media.get("ig_public_image_url") or pub_img_url
    ig_pub_img_urls = media.get("ig_public_image_urls") or ([ig_pub_img_url] if ig_pub_img_url else [])
    local_img_path = media.get("local_image_path") or ""
    local_img_paths = media.get("local_image_paths") or ([local_img_path] if local_img_path else [])

    if drafts_override is not None:
        drafts_map = drafts_override
        used_engine = "override"
    else:
        pack = generate_multi_channel_draft(
            channels=norm_channels,
            engine=engine or "auto",
            project_slug=matched_slug,
            topic=topic,
            field_notes=field_notes or "",
        )
        drafts_map = pack.get("drafts") or pack.get("results") or pack.get("channels") or {}
        used_engine = str(pack.get("used_engine") or engine or "auto")

    saved_draft_ids: Dict[str, int] = {}
    published: Dict[str, Dict[str, Any]] = {}
    ready_for_1click: Dict[str, Dict[str, Any]] = {}
    blocked: Dict[str, Dict[str, Any]] = {}
    scheduled: Dict[str, Dict[str, Any]] = {}
    channels_payload: Dict[str, Dict[str, Any]] = {}

    pub_executor = publish_fn or execute_channel_publish
    cd_checker = cooldown_fn or check_channel_cooldown
    yt_lookup = youtube_lookup_fn or _find_existing_youtube_upload

    for ch_name in norm_channels:
        d_item = drafts_map.get(ch_name) or {}
        raw_title = str(d_item.get("title") or topic)
        raw_body = str(d_item.get("body") or "")
        raw_tags = d_item.get("tags") or []

        q_res = _retry_fix_quality_once(ch_name, raw_title, raw_body, raw_tags)

        # Always save to SQLite vault with attached real photo metadata
        sv = save_ai_draft(
            channel=ch_name,
            project_slug=matched_slug,
            topic=topic,
            title=q_res["title"],
            body=q_res["body"],
            tags=q_res["tags"],
            mode=used_engine,
            quality=q_res["gate"],
            image_url=pub_img_url,
            local_image_path=local_img_path,
        )
        draft_id = int(sv.get("id") or (sv.get("item") or {}).get("id") or 0)
        if draft_id > 0:
            saved_draft_ids[ch_name] = draft_id

        ch_entry: Dict[str, Any] = {
            "draftId": draft_id,
            "title": q_res["title"],
            "body": q_res["body"],
            "tags": q_res["tags"],
            "quality": q_res["gate"],
        }
        if ch_name == "blog":
            ch_entry["richHtml"] = build_naver_blog_rich_html(
                q_res["title"], q_res["body"], q_res["tags"]
            )
        channels_payload[ch_name] = ch_entry

        if not q_res["passed"]:
            blocked[ch_name] = {
                "status": "BLOCKED_QUALITY_GATE",
                "draftId": draft_id,
                "reason": "품질 게이트(7대 오타·금지어·해시태그 상한) 1회 자동 교정 후에도 미통과하여 발행 차단",
                "gate": q_res["gate"],
            }
            continue

        if ch_name in ("facebook", "instagram") and auto_publish:
            cd = cd_checker(ch_name)
            if cd.get("blocked"):
                scheduled[ch_name] = {
                    "status": "SCHEDULED_NEXT_SLOT",
                    "draftId": draft_id,
                    "nextSlotAt": cd.get("nextSlotAt") or "내일 11:00 KST",
                    "reason": cd.get("reason") or "recovery_1perday 일일 1편 상한 준수 — 다음 최적 슬롯 자동 예약",
                }
                continue

            target_img_url = ig_pub_img_url if ch_name == "instagram" else pub_img_url
            pub_res = pub_executor(
                channel=ch_name,
                title=q_res["title"],
                body=q_res["body"],
                image_url=target_img_url,
                image_urls=ig_pub_img_urls if ch_name == "instagram" else None,
                local_image_path=local_img_path,
                local_image_paths=local_img_paths,
                hashtags=q_res["tags"],
                project_slug=matched_slug,
                dry_run=False,
                enhance_photo=enhance_photo,
                add_watermark=add_watermark,
            )
            if pub_res.get("ok"):
                post_id = str(pub_res.get("postId") or pub_res.get("id") or (pub_res.get("result") or {}).get("id") or "")
                permalink = str(
                    pub_res.get("permalink")
                    or (pub_res.get("result") or {}).get("permalink")
                    or (f"https://www.facebook.com/{post_id}" if (ch_name == "facebook" and post_id) else "")
                )
                published[ch_name] = {
                    "status": "PUBLISHED",
                    "draftId": draft_id,
                    "postId": post_id,
                    "permalink": permalink,
                    "imageUrl": pub_img_url,
                    "enhancedApplied": bool(pub_res.get("enhancedApplied", enhance_photo)),
                }
            else:
                blocked[ch_name] = {
                    "status": "PUBLISH_BLOCKED",
                    "draftId": draft_id,
                    "reason": pub_res.get("message") or pub_res.get("reason") or pub_res.get("error") or "API 발행 차단",
                    "detail": pub_res,
                }
        elif ch_name in ("youtube_longform", "youtube_shorts"):
            existing_yt = yt_lookup(matched_slug, is_longform=(ch_name == "youtube_longform"))
            if existing_yt:
                scheduled[ch_name] = {
                    "status": "ALREADY_SCHEDULED",
                    "draftId": draft_id,
                    "videoId": existing_yt["videoId"],
                    "url": existing_yt["url"],
                    "studioUrl": existing_yt["studioUrl"],
                    "publishAtUtc": existing_yt["publishAtUtc"],
                    "contentType": "longform" if existing_yt["isLongform"] else "shorts",
                    "note": "이미 공식 YouTube Data API v3로 비공개 예약/업로드된 영상이 확인되어 중복 업로드를 방지했습니다.",
                }
            else:
                ready_for_1click[ch_name] = {
                    "status": "READY_FOR_1CLICK",
                    "draftId": draft_id,
                    "contentType": "longform" if ch_name == "youtube_longform" else "shorts",
                    "imageUrl": pub_img_url,
                    "localImagePath": local_img_path,
                    "note": "유튜브 영상은 MP4 렌더링·담당자 검수 후 공식 Data API v3 private 예약 초안으로 업로드됩니다.",
                }
        else:
            ready_for_1click[ch_name] = {
                "status": "READY_FOR_1CLICK",
                "draftId": draft_id,
                "imageUrl": pub_img_url,
                "localImagePath": local_img_path,
            }

    return {
        "ok": True,
        "action": "auto_generate_and_publish",
        "projectSlug": matched_slug,
        "topic": topic,
        "usedEngine": used_engine,
        "channels": channels_payload,
        "media": {
            "ok": media.get("ok"),
            "public_image_url": pub_img_url,
            "local_image_path": local_img_path,
            "photoCount": len(media.get("photos") or []),
            "aspect_ok_jpeg_url": media.get("aspect_ok_jpeg_url"),
        },
        "savedDraftIds": saved_draft_ids,
        "published": published,
        "scheduled": scheduled,
        "readyFor1Click": ready_for_1click,
        "blocked": blocked,
    }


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
        elif resolved_action == "get_publish_board":
            from services.publish_board_service import get_publish_board_snapshot

            snap = get_publish_board_snapshot()
            c = snap.get("counts") or {}
            result = {
                "ok": True,
                "action": resolved_action,
                "message": (
                    f"오늘({snap.get('todayKst')}) 발행 현황: 진행 중 {c.get('inProgress', 0)}건 · "
                    f"발행 완료 {c.get('todayPublished', 0)}건 · 오늘 남은 대상 {c.get('todayRemaining', 0)}건 · "
                    f"예약 자동발행 ON {c.get('upcomingAuto', 0)}건"
                ),
                "counts": c,
                "board": snap,
            }
        elif resolved_action == "run_health_and_bot_check":
            probe = probe_ai_bots()
            result = {"ok": True, "action": resolved_action, "botProbe": probe}
        elif resolved_action == "sync_channels":
            result = {"ok": True, "action": resolved_action, "message": "전 채널 상태 동기화 요청이 안전하게 접수되었습니다."}
        elif resolved_action == "generate_all_channel_drafts":
            from services.ai_writing_studio import generate_multi_channel_draft, save_ai_draft
            from services.project_media_resolver import resolve_project_media

            slug = str(resolved_params.get("project_slug") or resolved_params.get("project_slug_or_memo") or "")
            topic = str(resolved_params.get("topic") or resolved_params.get("project_title") or "부산 사상구 34평 아파트 리모델링")
            raw_channels = resolved_params.get("channels") or ["blog", "instagram", "facebook", "youtube_shorts", "gbp", "geo"]
            norm_channels = ["youtube_shorts" if c == "youtube" else c for c in raw_channels]
            media = resolve_project_media(slug or topic, max_photos=3, run_preflight=False)
            pub_img = media.get("public_image_url") or ""
            loc_img = media.get("local_image_path") or ""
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
                            image_url=pub_img,
                            local_image_path=loc_img,
                        )
                        saved_ids[ch_name] = int(sv.get("id") or (sv.get("item") or {}).get("id") or 0)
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
                "media": {"public_image_url": pub_img, "local_image_path": loc_img},
            }
        elif resolved_action == "auto_generate_and_publish":
            result = run_auto_generate_and_publish(
                project_slug_or_memo=str(resolved_params.get("project_slug_or_memo") or resolved_params.get("project_slug") or ""),
                project_title=str(resolved_params.get("project_title") or resolved_params.get("topic") or ""),
                channels=resolved_params.get("channels") if isinstance(resolved_params.get("channels"), list) else None,
                content_type=str(resolved_params.get("content_type") or ""),
                engine=str(resolved_params.get("engine") or "auto"),
                auto_publish=bool(resolved_params.get("auto_publish", True)),
                enhance_photo=bool(resolved_params.get("enhance_photo", True)),
                add_watermark=bool(resolved_params.get("add_watermark", False)),
                field_notes=str(resolved_params.get("field_notes") or ""),
            )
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
