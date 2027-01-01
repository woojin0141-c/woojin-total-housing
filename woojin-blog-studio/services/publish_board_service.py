"""
Gemini Agent Live Publishing Board & Safe Scheduled Auto-Publisher (v5.1.0)
- Unified real-time view of today's scheduled posts, currently publishing jobs,
  completed publications, platform daily caps/cooldowns, and APScheduler jobs.
- Strictly enforces SNS Automation Safety Rules v2026.12 & AGENTS.md Section 6.B:
  * Official Meta Graph API only for Facebook/Instagram (zero browser RPA).
  * Respects daily caps, 4h+ cooldowns, and 01:00~05:00 KST quiet hours.
  * Naver Blog is permanently manual-copy-only (auto-publish hard-blocked).
"""
from __future__ import annotations

import json
import threading
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from core.db import get_conn, write_tx
from services.oneclick_publisher import (
    _record_publish_audit,
    build_naver_blog_rich_html,
    ensure_publish_audit_table,
    execute_channel_publish,
)

KST = timezone(timedelta(hours=9))

_ACTIVE_LOCK = threading.Lock()
_ACTIVE_PUBLISH_JOBS: Dict[str, Dict[str, Any]] = {}

# Guide slug -> (real completed project slug, optional room filter, live guide URL)
GUIDE_MEDIA_AND_LINK_MAP: Dict[str, Tuple[str, str, str]] = {
    "busan-kitchen-remodeling-livart-sink-guide": (
        "busan-saha-jangrim-wilderheim-28py-remodeling",
        "주방",
        "https://woojin-total-housing.pages.dev/guides/busan-kitchen-remodeling-livart-sink-guide/?utm_source=facebook&utm_medium=post",
    ),
    "busan-occupied-partial-remodeling-guide": (
        "busan-saha-jangrim-wilderheim-24py-reform",
        "",
        "https://woojin-total-housing.pages.dev/guides/busan-occupied-partial-remodeling-guide/?utm_source=facebook&utm_medium=post",
    ),
    "busan-wallpaper-flooring-comparison-2027": (
        "myeongji-elcru-blueocean-47py-remodeling",
        "",
        "https://woojin-total-housing.pages.dev/guides/busan-wallpaper-flooring-comparison-2027/?utm_source=facebook&utm_medium=post",
    ),
    "busan-entrance-middle-door-tile-guide": (
        "daedae-lotte-castle-33py-remodeling",
        "",
        "https://woojin-total-housing.pages.dev/guides/busan-entrance-middle-door-tile-guide/?utm_source=facebook&utm_medium=post",
    ),
    "busan-public-interior-contract": (
        "busan-gangseo-nakdong-art-center-public",
        "",
        "https://woojin-total-housing.pages.dev/guides/busan-public-interior-contract/?utm_source=facebook&utm_medium=post",
    ),
    "busan-minimal-interior-molding": (
        "busan-bukgu-hwamyeong-kolon-45py",
        "",
        "https://woojin-total-housing.pages.dev/guides/busan-minimal-interior-molding/?utm_source=facebook&utm_medium=post",
    ),
}


def _safe_json_loads(raw: Any, default: Any) -> Any:
    if isinstance(raw, (dict, list)):
        return raw
    try:
        return json.loads(raw or "")
    except Exception:
        return default


def _get_limits_map() -> Dict[str, Any]:
    from routers.sns_router import sns_upload_limits

    lim = sns_upload_limits()
    by_plat = {}
    for p in lim.get("platforms") or []:
        by_plat[str(p.get("platform") or "").lower()] = p
    return {"raw": lim, "byPlatform": by_plat}


def get_active_publish_jobs() -> List[Dict[str, Any]]:
    with _ACTIVE_LOCK:
        return [dict(v) for v in _ACTIVE_PUBLISH_JOBS.values()]


def get_publish_board_snapshot(db_path: Optional[str] = None, limit: int = 30) -> Dict[str, Any]:
    """Return real-time publish dashboard payload for the Gemini Direct Control Agent."""
    now = datetime.now(KST)
    today_str = now.strftime("%Y-%m-%d")
    lim_bundle = _get_limits_map()
    lim_raw = lim_bundle["raw"]
    by_plat = lim_bundle["byPlatform"]
    active_jobs = get_active_publish_jobs()
    active_keys = {j.get("jobKey") for j in active_jobs}

    ensure_publish_audit_table()
    conn = get_conn(db_path)
    try:
        # 1) AI Writing Drafts (scheduled + recent)
        draft_rows = conn.execute(
            """
            SELECT id, channel, project_slug, topic, title, body, tags_json,
                   first_comment, cta_block, mode, quality_json, meta_json,
                   created_at, updated_at
            FROM ai_writing_drafts
            ORDER BY id DESC
            LIMIT ?
            """,
            (max(1, min(limit, 80)),),
        ).fetchall()

        # 2) Today's completed publish audit logs
        today_logs = [
            dict(r)
            for r in conn.execute(
                """
                SELECT id, channel, project_slug, status, post_id, permalink, detail_json, created_at
                FROM publish_audit_logs
                WHERE substr(created_at, 1, 10) = ?
                ORDER BY id DESC
                LIMIT 30
                """,
                (today_str,),
            ).fetchall()
        ]
        for lg in today_logs:
            lg["detail"] = _safe_json_loads(lg.get("detail_json"), {})
            lg.pop("detail_json", None)

        # 3) Pending 2-step approvals
        pending_approvals: List[Dict[str, Any]] = []
        try:
            pending_approvals = [
                dict(r)
                for r in conn.execute(
                    "SELECT approval_id, action, params_json, status, created_at FROM ai_control_approvals WHERE status = 'PENDING' ORDER BY created_at DESC LIMIT 20"
                ).fetchall()
            ]
        except Exception:
            pending_approvals = []
    finally:
        conn.close()

    today_items: List[Dict[str, Any]] = []
    upcoming_items: List[Dict[str, Any]] = []
    other_items: List[Dict[str, Any]] = []

    for r in draft_rows:
        d = dict(r)
        did = int(d["id"])
        ch = str(d.get("channel") or "blog").lower()
        meta = _safe_json_loads(d.get("meta_json"), {})
        tags = _safe_json_loads(d.get("tags_json"), [])
        quality = _safe_json_loads(d.get("quality_json"), {})
        sched_date = str(meta.get("scheduled_date") or "").strip()
        is_published = bool(meta.get("published"))
        is_publishing = f"draft:{did}" in active_keys
        auto_publish = bool(meta.get("auto_publish")) if ch in ("facebook", "instagram") else False

        plat_key = "naver_blog" if ch == "blog" else ch
        plat_lim = by_plat.get(plat_key) or {}
        if ch == "blog":
            can_publish_now = False
            block_reason = "네이버 블로그는 차단망 보호를 위해 복사 후 직접 발행"
        elif is_publishing:
            can_publish_now = False
            block_reason = "현재 발행 진행 중"
        elif is_published:
            can_publish_now = False
            block_reason = "이미 발행 완료됨"
        elif lim_raw.get("isQuietHours"):
            can_publish_now = False
            block_reason = "새벽 차단 시간대 (01:00~05:00 KST)"
        elif not plat_lim.get("canUploadNow", True):
            can_publish_now = False
            block_reason = str(plat_lim.get("statusText") or plat_lim.get("nextAllowedAt") or "일일 한도/쿨다운 대기")
        else:
            can_publish_now = True
            block_reason = ""

        if is_publishing:
            status = "PUBLISHING"
            status_label = "🔄 발행 중"
        elif is_published:
            status = "PUBLISHED"
            status_label = "✅ 발행 완료"
        elif ch == "blog":
            status = "MANUAL_READY"
            status_label = "📋 복사·수동 발행 대기"
        elif auto_publish:
            status = "SCHEDULED_AUTO"
            status_label = "⏰ 자동 예약 ON"
        else:
            status = "READY"
            status_label = "📝 발행 대기"

        item = {
            "id": did,
            "channel": ch,
            "title": str(d.get("title") or d.get("topic") or f"초안 #{did}"),
            "projectSlug": str(d.get("project_slug") or ""),
            "scheduledDate": sched_date or str(d.get("created_at") or "")[:10],
            "hasSchedule": bool(sched_date),
            "isToday": (sched_date == today_str),
            "rank": meta.get("rank"),
            "status": status,
            "statusLabel": status_label,
            "autoPublish": auto_publish,
            "canToggleAuto": ch in ("facebook", "instagram") and (not is_published),
            "canPublishNow": can_publish_now,
            "isManualCopyOnly": ch == "blog",
            "blockReason": block_reason,
            "postId": str(meta.get("postId") or ""),
            "permalink": str(meta.get("permalink") or ""),
            "publishedAt": str(meta.get("published_at") or ""),
            "photoCount": int(meta.get("photoCount") or 0),
            "qualitySignal": str(quality.get("signal") or "GREEN"),
            "tagsCount": len(tags),
            "updatedAt": str(d.get("updated_at") or ""),
        }
        if item["isToday"]:
            today_items.append(item)
        elif sched_date and sched_date > today_str:
            upcoming_items.append(item)
        else:
            other_items.append(item)

    today_items.sort(key=lambda x: (x.get("rank") or 99, 0 if x["channel"] == "facebook" else 1, -x["id"]))
    upcoming_items.sort(key=lambda x: (x["scheduledDate"], x.get("rank") or 99, 0 if x["channel"] == "facebook" else 1))

    # Scheduler status
    scheduler_jobs: List[Dict[str, Any]] = []
    scheduler_running = False
    try:
        from jobs.sns_scheduler import get_scheduler_status

        st = get_scheduler_status()
        scheduler_running = bool(st.get("running"))
        scheduler_jobs = list(st.get("jobs") or [])
    except Exception:
        pass

    return {
        "ok": True,
        "nowKst": now.strftime("%Y-%m-%d %H:%M:%S KST"),
        "todayKst": today_str,
        "isQuietHours": bool(lim_raw.get("isQuietHours")),
        "platforms": lim_raw.get("platforms") or [],
        "inProgress": active_jobs,
        "pendingApprovals": pending_approvals,
        "todayItems": today_items,
        "upcomingItems": upcoming_items[:12],
        "recentOtherItems": other_items[:8],
        "todayPublished": today_logs,
        "schedulerRunning": scheduler_running,
        "schedulerJobs": scheduler_jobs,
        "counts": {
            "inProgress": len(active_jobs),
            "pendingApprovals": len(pending_approvals),
            "todayTotal": len(today_items),
            "todayRemaining": sum(1 for x in today_items if x["status"] != "PUBLISHED"),
            "todayPublished": len(today_logs),
            "upcomingAuto": sum(1 for x in upcoming_items if x["autoPublish"] and x["status"] != "PUBLISHED"),
        },
    }


def toggle_draft_auto_publish(
    draft_id: int,
    *,
    enabled: Optional[bool] = None,
    scheduled_date: Optional[str] = None,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    conn = get_conn(db_path)
    try:
        row = conn.execute(
            "SELECT id, channel, title, meta_json FROM ai_writing_drafts WHERE id = ?",
            (int(draft_id),),
        ).fetchone()
    finally:
        conn.close()

    if not row:
        return {"ok": False, "error": f"초안 #{draft_id}을 찾을 수 없습니다."}

    ch = str(row["channel"] or "").lower()
    if ch == "blog":
        return {
            "ok": False,
            "blocked": True,
            "error": "네이버 블로그는 차단망·안전 규칙상 자동 발행이 영구 금지되어 있습니다. 복사 후 직접 발행해 주세요.",
        }

    meta = _safe_json_loads(row["meta_json"], {})
    new_val = (not bool(meta.get("auto_publish"))) if enabled is None else bool(enabled)
    meta["auto_publish"] = new_val
    if scheduled_date:
        meta["scheduled_date"] = scheduled_date.strip()

    now_iso = datetime.now(KST).isoformat()
    with write_tx(db_path) as conn:
        conn.execute(
            "UPDATE ai_writing_drafts SET meta_json = ?, updated_at = ? WHERE id = ?",
            (json.dumps(meta, ensure_ascii=False), now_iso, int(draft_id)),
        )

    return {
        "ok": True,
        "id": int(draft_id),
        "channel": ch,
        "autoPublish": new_val,
        "scheduledDate": str(meta.get("scheduled_date") or ""),
    }


def publish_draft_from_board(
    draft_id: int,
    *,
    dry_run: bool = False,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Execute safe official-API publish (FB/IG) or manual copy payload (Blog) for a saved draft."""
    conn = get_conn(db_path)
    try:
        row = conn.execute("SELECT * FROM ai_writing_drafts WHERE id = ?", (int(draft_id),)).fetchone()
    finally:
        conn.close()

    if not row:
        return {"ok": False, "error": f"초안 #{draft_id}을 찾을 수 없습니다."}

    d = dict(row)
    ch = str(d.get("channel") or "blog").lower()
    title = str(d.get("title") or "")
    body = str(d.get("body") or "")
    tags = _safe_json_loads(d.get("tags_json"), [])
    meta = _safe_json_loads(d.get("meta_json"), {})
    proj_slug = str(d.get("project_slug") or "").strip()

    # Naver Blog: strictly manual copy only (never auto-publish)
    if ch == "blog":
        clean_title = title.split("] ", 1)[-1] if title.startswith("[") and "] " in title else title
        rich_html = build_naver_blog_rich_html(clean_title, body, tags=tags)
        tag_str = " ".join(f"#{str(t).lstrip('#')}" for t in tags[:8])
        plain_text = f"{clean_title}\n\n{body}" + (f"\n\n{tag_str}" if tag_str else "")
        return {
            "ok": True,
            "manualOnly": True,
            "channel": "blog",
            "id": int(draft_id),
            "title": clean_title,
            "richHtml": rich_html,
            "plainText": plain_text,
            "writeUrl": "https://blog.naver.com/woojin0141?Redirect=Write",
            "message": "네이버 블로그 원고를 스마트에디터 서식으로 준비했습니다. 붙여넣기 후 사진을 첨부해 직접 [발행]해 주세요.",
        }

    if ch not in ("facebook", "instagram"):
        return {"ok": False, "blocked": True, "reason": f"지원하지 않는 자동 발행 채널입니다: {ch}"}

    if meta.get("published") and not dry_run:
        return {
            "ok": False,
            "blocked": True,
            "reason": f"이미 발행 완료된 게시물입니다 ({meta.get('postId') or meta.get('permalink')}).",
            "permalink": str(meta.get("permalink") or ""),
        }

    # Check live platform daily cap / cooldown / quiet hours
    lim_bundle = _get_limits_map()
    lim_raw = lim_bundle["raw"]
    plat_lim = lim_bundle["byPlatform"].get(ch) or {}
    if not dry_run:
        if lim_raw.get("isQuietHours"):
            return {"ok": False, "blocked": True, "reason": "새벽 안전 차단 시간대(01:00~05:00 KST)에는 자동 발행할 수 없습니다."}
        if not plat_lim.get("canUploadNow", True):
            return {
                "ok": False,
                "blocked": True,
                "reason": str(plat_lim.get("statusText") or plat_lim.get("nextAllowedAt") or "일일 발행 한도 또는 연속 쿨다운 대기 중입니다."),
            }

    job_key = f"draft:{draft_id}"
    with _ACTIVE_LOCK:
        if job_key in _ACTIVE_PUBLISH_JOBS:
            return {"ok": False, "blocked": True, "reason": "이미 이 게시물이 발행 진행 중입니다."}
        _ACTIVE_PUBLISH_JOBS[job_key] = {
            "jobKey": job_key,
            "id": int(draft_id),
            "channel": ch,
            "title": title,
            "status": "PUBLISHING",
            "stage": "실물 사진 매칭 · 보정 및 공식 API 전송 중",
            "startedAt": datetime.now(KST).strftime("%H:%M:%S KST"),
        }

    try:
        mapped_slug, mapped_room, guide_link = GUIDE_MEDIA_AND_LINK_MAP.get(proj_slug, (proj_slug, "", ""))
        hashtags_line = " ".join(f"#{str(t).lstrip('#')}" for t in tags[:5])

        if ch == "facebook":
            from services.oneclick_publisher import (
                check_facebook_cross_page_duplicate,
                resolve_facebook_page_target,
            )

            fb_target = resolve_facebook_page_target(meta.get("fb_page") or "insilvan")
            cta_part = f"▶ 상세 가이드·비용표 보기:\n{guide_link}" if guide_link else str(d.get("cta_block") or "")
            message = "\n\n".join(p.strip() for p in (body, cta_part, hashtags_line) if p and p.strip())
            dup = check_facebook_cross_page_duplicate(
                fb_page=fb_target["key"],
                project_slug=mapped_slug or proj_slug,
                body=message,
                title=title,
            )
            if dup["blocked"]:
                _record_publish_audit(
                    "facebook",
                    "BLOCKED_FB_CROSS_PAGE_DUPLICATE",
                    project_slug=mapped_slug or proj_slug,
                    detail={"draftId": int(draft_id), "fbPageKey": fb_target["key"], "fbPageName": fb_target["name"], **dup},
                )
                return {"ok": False, "blocked": True, "channel": "facebook", **dup}

            if dry_run:
                return {
                    "ok": True,
                    "dryRun": True,
                    "channel": "facebook",
                    "fbPageKey": fb_target["key"],
                    "fbPageName": fb_target["name"],
                    "id": int(draft_id),
                    "mappedProjectSlug": mapped_slug,
                    "mappedRoom": mapped_room,
                    "messagePreview": message[:400],
                }

            from collectors.facebook_collector import FacebookCollector
            from services.photo_enhancer import enhance_interior_photo
            from services.project_media_resolver import resolve_project_media

            col = FacebookCollector(page_key=fb_target["key"])
            final_paths: List[str] = []
            if mapped_slug:
                media = resolve_project_media(
                    mapped_slug,
                    channel="facebook",
                    max_photos=5,
                    room=mapped_room or None,
                )
                for lp in list(media.get("local_image_paths") or [])[:5]:
                    ei = enhance_interior_photo(lp, channel="facebook", add_watermark=False)
                    final_paths.append(ei["enhancedPath"] if (ei.get("ok") and ei.get("enhancedPath")) else lp)

            if len(final_paths) >= 2:
                res = col.publish_multi_local_photos(message=message, file_paths=final_paths)
            elif len(final_paths) == 1:
                res = col.publish_local_photo(message=message, file_path=final_paths[0])
            else:
                res = col.publish_post(message=message, link=guide_link or "")

            if res and res.get("ok"):
                post_id = str(res.get("postId") or res.get("id") or "")
                permalink = str(res.get("permalink") or res.get("pageUrl") or f"https://www.facebook.com/{post_id}")
                photo_cnt = int(res.get("photoCount") or len(final_paths) or 0)
                now_iso = datetime.now(KST).isoformat()
                _record_publish_audit(
                    "facebook",
                    "PUBLISHED",
                    project_slug=mapped_slug or proj_slug,
                    post_id=post_id,
                    permalink=permalink,
                    detail={
                        "draftId": int(draft_id),
                        "fbPageKey": fb_target["key"],
                        "fbPageName": fb_target["name"],
                        "contentFingerprint": dup.get("contentFingerprint", ""),
                        "titleNorm": " ".join(str(title or "").split()).lower(),
                        "photoCount": photo_cnt,
                        "source": "gemini_agent_board",
                    },
                )
                meta.update({
                    "published": True,
                    "fb_page": fb_target["key"],
                    "postId": post_id,
                    "permalink": permalink,
                    "photoCount": photo_cnt,
                    "published_at": now_iso,
                })
                with write_tx(db_path) as conn:
                    conn.execute(
                        "UPDATE ai_writing_drafts SET meta_json = ?, updated_at = ? WHERE id = ?",
                        (json.dumps(meta, ensure_ascii=False), now_iso, int(draft_id)),
                    )
                return {
                    "ok": True,
                    "channel": "facebook",
                    "fbPageKey": fb_target["key"],
                    "fbPageName": fb_target["name"],
                    "id": int(draft_id),
                    "postId": post_id,
                    "permalink": permalink,
                    "photoCount": photo_cnt,
                    "message": f"페이스북 [{fb_target['name']}] 공식 API 발행 완료 (사진 {photo_cnt}장 첨부)",
                }
            return {"ok": False, "channel": "facebook", "error": str((res or {}).get("error") or "페이스북 발행 실패")}

        # Instagram official API publish (인실반 @insil_van 전용)
        res_ig = execute_channel_publish(
            channel="instagram",
            title=title,
            body=body,
            hashtags=tags[:5],
            project_slug=mapped_slug or proj_slug,
            ig_account="insil_van",
            enhance_photo=True,
            dry_run=dry_run,
        )
        if res_ig and res_ig.get("ok") and not dry_run:
            now_iso = datetime.now(KST).isoformat()
            meta.update({
                "published": True,
                "postId": str(res_ig.get("postId") or res_ig.get("mediaId") or ""),
                "permalink": str(res_ig.get("permalink") or ""),
                "published_at": now_iso,
            })
            with write_tx(db_path) as conn:
                conn.execute(
                    "UPDATE ai_writing_drafts SET meta_json = ?, updated_at = ? WHERE id = ?",
                    (json.dumps(meta, ensure_ascii=False), now_iso, int(draft_id)),
                )
        return res_ig or {"ok": False, "error": "인스타그램 발행 실패"}
    finally:
        with _ACTIVE_LOCK:
            _ACTIVE_PUBLISH_JOBS.pop(job_key, None)


def run_scheduled_fb_auto_publish_tick(db_path: Optional[str] = None) -> Dict[str, Any]:
    """
    Safe scheduler tick: publishes at most 1 due Facebook draft with `auto_publish=True`
    when within daily cap (<2/day), outside quiet hours, and 4h+ cooldown cleared.
    """
    snap = get_publish_board_snapshot(db_path=db_path)
    if snap.get("isQuietHours"):
        return {"ok": True, "skipped": True, "reason": "quiet_hours"}

    today_str = snap["todayKst"]
    fb_lim = next((p for p in (snap.get("platforms") or []) if p.get("platform") == "facebook"), {})
    if not fb_lim.get("canUploadNow"):
        return {"ok": True, "skipped": True, "reason": fb_lim.get("statusText") or "cooldown_or_cap"}

    candidates = [
        it
        for it in (snap.get("todayItems") or []) + (snap.get("recentOtherItems") or [])
        if it.get("channel") == "facebook"
        and it.get("autoPublish")
        and it.get("status") not in ("PUBLISHED", "PUBLISHING")
        and str(it.get("scheduledDate") or "") <= today_str
    ]
    if not candidates:
        return {"ok": True, "skipped": True, "reason": "no_due_auto_fb_drafts"}

    candidates.sort(key=lambda x: (x["scheduledDate"], x.get("rank") or 99, x["id"]))
    target = candidates[0]
    return publish_draft_from_board(int(target["id"]), dry_run=False, db_path=db_path)
