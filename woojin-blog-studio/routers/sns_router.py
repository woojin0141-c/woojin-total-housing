from datetime import datetime
from typing import Any, Dict, List, Optional

import anyio
from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel

from collectors.facebook_collector import FacebookCollector
from collectors.instagram_collector import (
    InstagramCollector,
    import_meta_business_csv,
)
from collectors.sns_config import KST, load_sns_config
from collectors.youtube_collector import (
    YouTubeCollector,
    get_youtube_quota_status,
    import_youtube_studio_csv,
)
from core.db import compute_w_index, get_conn, write_tx
from core.security import validate_csv_upload
from engines.comment_intent_kiwi import classify_inquiry_comments
from engines.instagram_w_index import (
    check_instagram_caption,
    compute_instagram_overview_from_db,
)
from engines.youtube_w_index import compute_youtube_overview_from_db
from jobs.sns_scheduler import get_scheduler_status, job_check_token_expiry
from services.project_sync import (
    build_3channel_roi_matrix,
    build_demo_sns_payload,
    export_notebooklm_markdown,
    export_weekly_roi_excel,
    load_homepage_projects,
    save_manual_content_mapping,
)
from services.sns_low_exposure_optimizer import (
    apply_youtube_metadata_updates,
    list_low_exposure_posts,
    mark_instagram_post_optimized,
)

router = APIRouter(prefix="/api/sns", tags=["sns"])

MAX_CSV_BYTES = 10 * 1024 * 1024  # 10MB guard


class YouTubeSyncRequest(BaseModel):
    handle: Optional[str] = "@인실반"
    max_videos: int = 50


class InstagramSyncRequest(BaseModel):
    handle: Optional[str] = "@insil_van"
    limit: int = 30


class InstagramCaptionCheckRequest(BaseModel):
    caption: str
    content_type: Optional[str] = "IG_REELS"
    comments: Optional[List[str]] = None


class CompetitorCreateRequest(BaseModel):
    platform: str  # YOUTUBE | INSTAGRAM
    handle: str
    display_name: Optional[str] = ""
    external_id: Optional[str] = ""


class CompetitorUpdateRequest(BaseModel):
    display_name: Optional[str] = None
    external_id: Optional[str] = None
    is_active: Optional[bool] = None


class ContentProjectMapRequest(BaseModel):
    platform: str  # YOUTUBE | INSTAGRAM
    content_id: str
    project_slug: str


class CommentIntentRequest(BaseModel):
    comments: List[str]


class YouTubeMetadataOptimizeRequest(BaseModel):
    video_ids: List[str]
    custom_overrides: Optional[Dict[str, Dict[str, Any]]] = None
    dry_run: bool = False


class InstagramMarkOptimizedRequest(BaseModel):
    content_id: str
    note: Optional[str] = ""


@router.get("/status")
def sns_status():
    cfg = load_sns_config()
    yt_col = YouTubeCollector(config=cfg)
    ig_col = InstagramCollector(config=cfg)
    # Refresh any token expiry flags read-safe
    job_check_token_expiry()

    conn = get_conn()
    try:
        accounts = [
            dict(r)
            for r in conn.execute(
                "SELECT id, platform, handle, display_name, external_id, is_own, is_active, token_status, token_expires_at, updated_at FROM sns_accounts ORDER BY is_own DESC, platform ASC, id ASC"
            ).fetchall()
        ]
        recent_audits = [
            dict(r)
            for r in conn.execute(
                "SELECT platform, endpoint, quota_bucket, quota_cost, status_code, ok, error_code, created_at FROM sns_api_audit_logs ORDER BY id DESC LIMIT 15"
            ).fetchall()
        ]
    finally:
        conn.close()

    return {
        "ok": True,
        "configVersion": cfg.get("version", "2.0"),
        "youtube": {
            **yt_col.is_configured(),
            "quota": get_youtube_quota_status(config=cfg),
            "cohortCutoffDate": cfg["youtube"]["cohort_cutoff_date"],
            "shortsMaxDurationSec": cfg["youtube"]["shorts_max_duration_sec"],
            "forbiddenEndpoints": cfg["youtube"]["forbidden_endpoints"],
        },
        "instagram": {
            **ig_col.is_configured(),
            "maxHashtags": cfg["instagram"]["max_hashtags"],
            "skipRateThresholds": cfg["instagram"]["skip_rate_thresholds"],
            "forbiddenMetricsCount": len(cfg["instagram"]["forbidden_metrics"]),
        },
        "facebook": FacebookCollector().is_configured(),
        "accounts": accounts,
        "scheduler": get_scheduler_status(),
        "recentAuditLogs": recent_audits,
    }


@router.get("/yt/overview")
def youtube_overview(handle: str = Query("@인실반")):
    res = compute_youtube_overview_from_db(handle=handle)
    if not res.get("ok"):
        raise HTTPException(status_code=404, detail=res.get("message", "YouTube 계정을 찾을 수 없습니다."))
    return res


@router.post("/yt/sync")
def youtube_sync(req: YouTubeSyncRequest = YouTubeSyncRequest()):
    collector = YouTubeCollector()
    return collector.sync_account(handle=req.handle or "@인실반", max_videos=req.max_videos)


@router.post("/yt/ensure-reporting-jobs")
def youtube_ensure_reporting_jobs():
    collector = YouTubeCollector()
    return collector.ensure_reporting_jobs()


@router.post("/yt/import-csv")
async def youtube_import_csv(
    file: UploadFile = File(...),
    handle: str = Form("@인실반"),
    followers_count: Optional[int] = Form(None),
):
    raw = await file.read()
    ok, reason = validate_csv_upload(file.filename or "upload.csv", raw, max_bytes=MAX_CSV_BYTES)
    if not ok:
        raise HTTPException(status_code=400, detail=reason)
    try:
        res = await anyio.to_thread.run_sync(import_youtube_studio_csv, raw, handle, followers_count)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    overview = await anyio.to_thread.run_sync(compute_youtube_overview_from_db, handle)
    return {**res, "overview": overview}


@router.get("/ig/overview")
def instagram_overview(handle: str = Query("@insil_van")):
    res = compute_instagram_overview_from_db(handle=handle)
    if not res.get("ok"):
        raise HTTPException(status_code=404, detail=res.get("message", "Instagram 계정을 찾을 수 없습니다."))
    return res


@router.post("/ig/sync")
def instagram_sync(req: InstagramSyncRequest = InstagramSyncRequest()):
    collector = InstagramCollector()
    return collector.sync_own_account(handle=req.handle or "@insil_van", limit=req.limit)


@router.post("/ig/import-csv")
async def instagram_import_csv(
    file: UploadFile = File(...),
    handle: str = Form("@insil_van"),
    followers_count: Optional[int] = Form(None),
):
    raw = await file.read()
    ok, reason = validate_csv_upload(file.filename or "upload.csv", raw, max_bytes=MAX_CSV_BYTES)
    if not ok:
        raise HTTPException(status_code=400, detail=reason)
    try:
        res = await anyio.to_thread.run_sync(import_meta_business_csv, raw, handle, followers_count)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    overview = await anyio.to_thread.run_sync(compute_instagram_overview_from_db, handle)
    return {**res, "overview": overview}


@router.post("/ig/check-caption")
def instagram_check_caption(req: InstagramCaptionCheckRequest):
    result = check_instagram_caption(
        caption=req.caption,
        content_type=req.content_type or "IG_REELS",
    )
    if req.comments is not None:
        result["commentIntent"] = classify_inquiry_comments(req.comments)
    return result


# --- Competitors CRUD ---
@router.get("/competitors")
def list_competitors(platform: Optional[str] = Query(None)):
    conn = get_conn()
    try:
        sql = "SELECT * FROM sns_accounts WHERE is_own = 0"
        params: List[Any] = []
        if platform and platform.upper() in ("YOUTUBE", "INSTAGRAM"):
            sql += " AND platform = ?"
            params.append(platform.upper())
        sql += " ORDER BY platform ASC, id DESC"
        rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()
    return {"ok": True, "total": len(rows), "items": rows}


@router.post("/competitors")
def create_competitor(req: CompetitorCreateRequest):
    plat = (req.platform or "").strip().upper()
    if plat not in ("YOUTUBE", "INSTAGRAM"):
        raise HTTPException(status_code=400, detail="platform은 'YOUTUBE' 또는 'INSTAGRAM'만 허용됩니다.")
    handle = (req.handle or "").strip()
    if not handle:
        raise HTTPException(status_code=400, detail="handle을 입력하세요.")
    if not handle.startswith("@"):
        handle = "@" + handle
    now_iso = datetime.now(KST).isoformat()

    with write_tx() as conn:
        existing = conn.execute(
            "SELECT id, is_own FROM sns_accounts WHERE platform=? AND handle=?",
            (plat, handle),
        ).fetchone()
        if existing:
            raise HTTPException(status_code=409, detail=f"이미 등록된 계정입니다: {plat} {handle}")
        cur = conn.execute(
            """
            INSERT INTO sns_accounts
            (platform, handle, external_id, display_name, is_own, is_active, token_status, created_at, updated_at)
            VALUES (?, ?, ?, ?, 0, 1, 'OK', ?, ?)
            """,
            (plat, handle, (req.external_id or "").strip(), (req.display_name or handle).strip(), now_iso, now_iso),
        )
        new_id = cur.lastrowid
        row = dict(conn.execute("SELECT * FROM sns_accounts WHERE id=?", (new_id,)).fetchone())
    return {"ok": True, "item": row}


@router.patch("/competitors/{competitor_id}")
def update_competitor(competitor_id: int, req: CompetitorUpdateRequest):
    with write_tx() as conn:
        row = conn.execute("SELECT * FROM sns_accounts WHERE id=?", (competitor_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="경쟁사 계정을 찾을 수 없습니다.")
        if row["is_own"]:
            raise HTTPException(status_code=400, detail="자사 계정은 경쟁사 API로 수정할 수 없습니다.")
        updates: Dict[str, Any] = {}
        if req.display_name is not None:
            updates["display_name"] = req.display_name.strip()
        if req.external_id is not None:
            updates["external_id"] = req.external_id.strip()
        if req.is_active is not None:
            updates["is_active"] = 1 if req.is_active else 0
        if updates:
            updates["updated_at"] = datetime.now(KST).isoformat()
            set_sql = ", ".join(f"{k}=?" for k in updates)
            conn.execute(f"UPDATE sns_accounts SET {set_sql} WHERE id=?", (*updates.values(), competitor_id))
        updated = dict(conn.execute("SELECT * FROM sns_accounts WHERE id=?", (competitor_id,)).fetchone())
    return {"ok": True, "item": updated}


@router.delete("/competitors/{competitor_id}")
def delete_competitor(competitor_id: int):
    with write_tx() as conn:
        row = conn.execute("SELECT id, is_own FROM sns_accounts WHERE id=?", (competitor_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="경쟁사 계정을 찾을 수 없습니다.")
        if row["is_own"]:
            raise HTTPException(status_code=400, detail="자사 계정은 삭제할 수 없습니다.")
        conn.execute("DELETE FROM sns_accounts WHERE id=?", (competitor_id,))
    return {"ok": True, "deletedId": competitor_id}


@router.get("/cross-channel")
def cross_channel_overview():
    conn = get_conn()
    try:
        blog_dash = compute_w_index(conn)
        competitors_cnt = conn.execute("SELECT COUNT(*) FROM sns_accounts WHERE is_own = 0 AND is_active = 1").fetchone()[0]
    finally:
        conn.close()

    yt_ov = compute_youtube_overview_from_db("@인실반")
    ig_ov = compute_instagram_overview_from_db("@insil_van")

    blog_score = float(blog_dash.get("wIndex", 0.0))
    yt_score = float(yt_ov.get("wYtIndex", 0.0)) if yt_ov.get("ok") else 0.0
    ig_score = float(ig_ov.get("wIgIndex", 0.0)) if ig_ov.get("ok") else 0.0

    # Composite omnichannel score (Blog 45% + YouTube 30% + Instagram 25% when SNS data exists)
    active_weights = [(blog_score, 0.45)]
    if yt_ov.get("ok") and yt_ov["metrics"]["totalVideos"] > 0:
        active_weights.append((yt_score, 0.30))
    if ig_ov.get("ok") and ig_ov["metrics"]["totalMedia"] > 0:
        active_weights.append((ig_score, 0.25))

    w_sum = sum(w for _, w in active_weights)
    composite_index = round(sum(s * w for s, w in active_weights) / w_sum, 1) if w_sum > 0 else 0.0

    alerts: List[Dict[str, str]] = []
    if ig_ov.get("ok"):
        if ig_ov["account"]["tokenStatus"] in ("REAUTH_REQUIRED", "EXPIRING_SOON"):
            alerts.append({"channel": "INSTAGRAM", "level": "HIGH", "message": f"Instagram 토큰 상태: {ig_ov['account']['tokenStatus']}"})
        if ig_ov["metrics"]["hashtagExceededCount"] > 0:
            alerts.append({"channel": "INSTAGRAM", "level": "MEDIUM", "message": f"해시태그 5개 초과 게시물 {ig_ov['metrics']['hashtagExceededCount']}건 감지"})
        if ig_ov["metrics"]["skipRateWarnings"]:
            alerts.append({"channel": "INSTAGRAM", "level": "HIGH", "message": f"릴스 스킵률 65% 이상 경고 {len(ig_ov['metrics']['skipRateWarnings'])}건"})
    if yt_ov.get("ok") and yt_ov["seoAudit"]["typoCount"] > 0:
        alerts.append({"channel": "YOUTUBE", "level": "MEDIUM", "message": f"YouTube 제목/설명 오타 {yt_ov['seoAudit']['typoCount']}건 감지"})

    return {
        "ok": True,
        "compositeIndex": composite_index,
        "activeCompetitorsCount": competitors_cnt,
        "channels": {
            "naverBlog": {
                "handle": "woojin0141",
                "wIndex": blog_score,
                "totalPosts": blog_dash["breakdown"]["totalPosts"],
                "lockedCount": blog_dash["breakdown"]["lockedCount"],
                "subScores": blog_dash["subScores"],
            },
            "youtube": {
                "handle": "@인실반",
                "wYtIndex": yt_score,
                "grade": yt_ov.get("grade", "D") if yt_ov.get("ok") else "N/A",
                "totalVideos": yt_ov["metrics"]["totalVideos"] if yt_ov.get("ok") else 0,
                "subscriberTier": yt_ov.get("subscriberTier", "NANO") if yt_ov.get("ok") else "NANO",
                "tokenStatus": yt_ov["account"]["tokenStatus"] if yt_ov.get("ok") else "UNCONFIGURED",
            },
            "instagram": {
                "handle": "@insil_van",
                "wIgIndex": ig_score,
                "grade": ig_ov.get("grade", "D") if ig_ov.get("ok") else "N/A",
                "totalMedia": ig_ov["metrics"]["totalMedia"] if ig_ov.get("ok") else 0,
                "sampleInsufficient": ig_ov.get("sampleInsufficient", False) if ig_ov.get("ok") else False,
                "tokenStatus": ig_ov["account"]["tokenStatus"] if ig_ov.get("ok") else "UNCONFIGURED",
            },
        },
        "alerts": alerts,
    }


# --- Dynamic Homepage Projects, Content Mapping, 3-Channel ROI & Exporters ---
@router.get("/projects")
def list_homepage_projects():
    return load_homepage_projects()


@router.post("/content-mapping")
def map_content_to_project(req: ContentProjectMapRequest):
    plat = (req.platform or "").strip().upper()
    if plat not in ("YOUTUBE", "INSTAGRAM"):
        raise HTTPException(status_code=400, detail="platform은 'YOUTUBE' 또는 'INSTAGRAM'만 허용됩니다.")
    if not (req.content_id or "").strip():
        raise HTTPException(status_code=400, detail="content_id를 입력하세요.")
    return save_manual_content_mapping(plat, req.content_id, req.project_slug or "")


@router.post("/comments/classify")
def classify_comments_endpoint(req: CommentIntentRequest):
    return {"ok": True, **classify_inquiry_comments(req.comments)}


@router.get("/demo-preview")
def sns_demo_preview():
    proj_res = load_homepage_projects()
    demo = build_demo_sns_payload(proj_res["projects"])
    return {
        "ok": True,
        "projectCount": proj_res["count"],
        "projectSource": proj_res["source"],
        **demo,
    }


@router.get("/roi-matrix")
def get_roi_matrix(demo: bool = Query(False)):
    return build_3channel_roi_matrix(demo_mode=demo)


@router.get("/export/weekly-excel")
def download_weekly_roi_excel(demo: bool = Query(False)):
    matrix = build_3channel_roi_matrix(demo_mode=demo)
    xlsx_bytes = export_weekly_roi_excel(matrix)
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=woojin_3channel_weekly_report.xlsx"},
    )


@router.get("/export/notebooklm-md")
def download_notebooklm_markdown(demo: bool = Query(False)):
    matrix = build_3channel_roi_matrix(demo_mode=demo)
    md_text = export_notebooklm_markdown(matrix)
    return Response(
        content=md_text.encode("utf-8"),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=woojin_3channel_notebooklm_backup.md"},
    )


# --- Low-Exposure YouTube & Instagram Optimizer (Official API / Policy Safe) ---
@router.get("/low-exposure")
def get_low_exposure_candidates(
    platform: str = Query("YOUTUBE"),
    limit: int = Query(25, ge=1, le=50),
    include_optimized: bool = Query(False),
):
    try:
        return list_low_exposure_posts(
            platform=platform,
            limit=limit,
            include_optimized=include_optimized,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/yt/optimize-metadata")
def optimize_youtube_metadata_endpoint(req: YouTubeMetadataOptimizeRequest):
    res = apply_youtube_metadata_updates(
        video_ids=req.video_ids,
        custom_overrides=req.custom_overrides,
        dry_run=req.dry_run,
    )
    if not res.get("ok") and not res.get("results"):
        raise HTTPException(status_code=400, detail=res.get("error", "YouTube 메타데이터 개선 실패"))
    return res


@router.post("/ig/mark-optimized")
def mark_instagram_optimized_endpoint(req: InstagramMarkOptimizedRequest):
    res = mark_instagram_post_optimized(req.content_id, req.note or "")
    if not res.get("ok"):
        raise HTTPException(status_code=404, detail=res.get("error", "처리 실패"))
    return res


class FacebookPostDraftRequest(BaseModel):
    message: str
    link: Optional[str] = None
    photo_url: Optional[str] = None
    project_slug: Optional[str] = None
    room: Optional[str] = None
    enhance_photo: bool = True
    max_photos: int = 6


class FacebookSyncRequest(BaseModel):
    limit: int = 20


class FacebookGenerateDraftRequest(BaseModel):
    theme: str = "case"
    project_slug: Optional[str] = None
    custom_memo: Optional[str] = ""


@router.get("/fb/status")
def facebook_status():
    return FacebookCollector().get_overview_from_db()


@router.get("/fb/recommendations")
def facebook_recommendations(limit: int = Query(5, ge=1, le=10)):
    return FacebookCollector().suggest_posts(limit=limit)


@router.get("/upload-limits")
def sns_upload_limits():
    """Real-time per-platform daily upload remaining count & cooldown/quiet-hours status (KST)."""
    import json
    from datetime import timedelta
    from pathlib import Path

    now = datetime.now(KST)
    today_str = now.strftime("%Y-%m-%d")
    is_quiet = 1 <= now.hour < 7
    quiet_until = now.replace(hour=7, minute=10, second=0, microsecond=0).strftime("%H:%M KST")

    # Load shorts-pipeline/sns_safety_state.json if available
    state_path = Path(__file__).resolve().parent.parent.parent / "shorts-pipeline" / "sns_safety_state.json"
    safety_state: Dict[str, Any] = {}
    if state_path.exists():
        try:
            safety_state = json.loads(state_path.read_text(encoding="utf-8"))
        except Exception:
            safety_state = {}

    def _parse_iso(ts: Optional[str]) -> Optional[datetime]:
        if not ts:
            return None
        try:
            d = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
            return d.astimezone(KST) if d.tzinfo else d.replace(tzinfo=KST)
        except Exception:
            return None

    def _calc_platform(
        key: str,
        label: str,
        daily_limit: int,
        min_hours: float,
        timestamps: List[str],
        extra_note: str,
        paused_until: Optional[str] = None,
    ) -> Dict[str, Any]:
        parsed = [d for d in (_parse_iso(t) for t in timestamps) if d is not None]
        today_used = sum(1 for d in parsed if d.strftime("%Y-%m-%d") == today_str)
        remaining = max(0, daily_limit - today_used)
        last_dt = max(parsed) if parsed else None

        next_dt = now
        reason = "지금 바로 업로드 가능"
        if paused_until:
            p_dt = _parse_iso(paused_until)
            if p_dt and p_dt > next_dt:
                next_dt = p_dt
                reason = f"안전 일시정지 해제 후 ({p_dt.strftime('%m-%d %H:%M KST')})"
        if last_dt is not None:
            cd_dt = last_dt + timedelta(hours=min_hours)
            if cd_dt > next_dt:
                next_dt = cd_dt
                reason = f"최소 간격 {min_hours:g}시간 대기 ({cd_dt.strftime('%H:%M KST')} 이후)"
        if remaining <= 0:
            tmr = (now + timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
            next_dt = max(next_dt, tmr)
            reason = "오늘 일일 상한 도달 (내일 09:00 KST 초기화)"
        elif is_quiet:
            q_dt = now.replace(hour=7, minute=10, second=0, microsecond=0)
            next_dt = max(next_dt, q_dt)
            reason = f"새벽 차단(01:00~07:00 KST) — {quiet_until} 이후 가능"

        can_now = (remaining > 0) and (not is_quiet) and (next_dt <= now)
        return {
            "platform": key,
            "label": label,
            "todayUsed": today_used,
            "dailyLimit": daily_limit,
            "remaining": remaining,
            "minIntervalHours": min_hours,
            "canUploadNow": can_now,
            "nextAllowedAt": "지금 가능" if can_now else next_dt.strftime("%Y-%m-%d %H:%M KST"),
            "statusText": reason,
            "note": extra_note,
        }

    yt_st = safety_state.get("youtube") or {}
    ig_st = safety_state.get("instagram") or {}
    yt_ts = [str(x) for x in (yt_st.get("upload_timestamps") or [])]
    ig_ts = [str(x) for x in (ig_st.get("publish_timestamps") or [])]

    # Facebook today count from DB cache + real-time publish_audit_logs
    fb_overview = FacebookCollector().get_overview_from_db()
    fb_ts = [str(p.get("published_at") or "") for p in (fb_overview.get("posts") or []) if p.get("published_at")]

    try:
        from core.db import get_conn
        with get_conn() as conn:
            audit_rows = conn.execute(
                "SELECT channel, created_at FROM publish_audit_logs WHERE status = 'PUBLISHED' AND created_at LIKE ?",
                (f"{today_str}%",),
            ).fetchall()
            for r in audit_rows:
                ch = str(r["channel"] or "").lower()
                ts = str(r["created_at"] or "")
                if not ts:
                    continue
                if ch == "facebook" and ts not in fb_ts:
                    fb_ts.append(ts)
                elif ch == "instagram" and ts not in ig_ts:
                    ig_ts.append(ts)
                elif ch.startswith("youtube") and ts not in yt_ts:
                    yt_ts.append(ts)
    except Exception:
        pass

    platforms = [
        _calc_platform(
            key="youtube",
            label="유튜브 (@인실반)",
            daily_limit=1,
            min_hours=4.0,
            timestamps=yt_ts,
            extra_note="회생 편성 1일 최대 1편 · 롱폼 발행일 쇼츠 자동 차단",
            paused_until=yt_st.get("paused_until"),
        ),
        _calc_platform(
            key="instagram",
            label="인스타그램 (@insil_van)",
            daily_limit=1,
            min_hours=6.0,
            timestamps=ig_ts,
            extra_note="피드+릴스 합산 1일 최대 1편 · 최소 간격 6시간+ · 권장 19:30~21:30 KST",
            paused_until=ig_st.get("paused_until"),
        ),
        _calc_platform(
            key="facebook",
            label="페이스북 (인테리어 실무반)",
            daily_limit=1,
            min_hours=6.0,
            timestamps=fb_ts,
            extra_note="공식 Meta Graph API · 1일 최대 1편 · 최소 간격 6시간+ · 권장 10:00~11:30 / 20:00~21:00 KST",
        ),
        _calc_platform(
            key="naver_blog",
            label="네이버 블로그 (woojin0141)",
            daily_limit=2,
            min_hours=3.0,
            timestamps=[],
            extra_note="신규 발행 일 1~2편 권장 · 기존 글 수정 주 3편/14일 쿨다운",
        ),
    ]

    return {
        "ok": True,
        "nowKst": now.strftime("%Y-%m-%d %H:%M:%S KST"),
        "isQuietHours": is_quiet,
        "quietHoursWindow": "01:00 ~ 07:00 KST",
        "platforms": platforms,
    }


@router.post("/fb/generate-draft")
def facebook_generate_draft(req: FacebookGenerateDraftRequest):
    return FacebookCollector().generate_draft(
        theme=req.theme,
        project_slug=req.project_slug,
        custom_memo=req.custom_memo,
    )


@router.post("/fb/sync")
def facebook_sync(req: FacebookSyncRequest = FacebookSyncRequest()):
    try:
        return FacebookCollector().sync_page(limit=req.limit)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/fb/check-post")
def facebook_check_post(req: FacebookPostDraftRequest):
    return FacebookCollector().check_post_draft(req.message)


@router.post("/fb/publish")
def facebook_publish_post(req: FacebookPostDraftRequest):
    try:
        col = FacebookCollector()
        slug = (req.project_slug or "").strip()
        if not slug:
            import re as _re
            for candidate in (req.link or "", req.photo_url or "", req.message or ""):
                m = _re.search(r"/(?:projects|images/projects)/([a-z0-9\-]+)", candidate)
                if m:
                    slug = m.group(1)
                    break

        res = None
        used_enhanced_count = 0
        if slug:
            from services.photo_enhancer import enhance_interior_photo
            from services.project_media_resolver import resolve_project_media

            media = resolve_project_media(
                slug,
                channel="facebook",
                max_photos=max(2, min(int(req.max_photos or 6), 6)),
                room=(req.room or "").strip() or None,
            )
            raw_paths = list(media.get("local_image_paths") or [])[:6]
            if raw_paths:
                final_paths = []
                for lp in raw_paths:
                    if req.enhance_photo:
                        ei = enhance_interior_photo(lp, channel="facebook", add_watermark=False)
                        final_paths.append(ei["enhancedPath"] if (ei.get("ok") and ei.get("enhancedPath")) else lp)
                    else:
                        final_paths.append(lp)
                used_enhanced_count = len(final_paths)
                if len(final_paths) >= 2:
                    res = col.publish_multi_local_photos(message=req.message, file_paths=final_paths)
                else:
                    res = col.publish_local_photo(message=req.message, file_path=final_paths[0])

        if res is None:
            res = col.publish_post(
                message=req.message,
                link=req.link,
                photo_url=req.photo_url,
            )
        if res and res.get("ok"):
            try:
                from services.oneclick_publisher import _record_publish_audit
                _record_publish_audit(
                    "facebook",
                    "PUBLISHED",
                    project_slug=slug,
                    post_id=str(res.get("postId") or res.get("id") or ""),
                    permalink=str(res.get("permalink") or res.get("pageUrl") or ""),
                    detail={
                        "photoAttached": bool(res.get("photoAttached") or used_enhanced_count > 0),
                        "photoCount": int(res.get("photoCount") or used_enhanced_count or 1),
                        "enhanced": bool(req.enhance_photo and used_enhanced_count > 0),
                        "room": (req.room or "").strip(),
                    },
                )
            except Exception:
                pass
        return res
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@router.get("/blog/recommendations")
def blog_recommendations(limit: int = Query(5, ge=1, le=10)):
    return FacebookCollector().suggest_blog_posts(limit=limit)


@router.post("/blog/generate-draft")
def blog_generate_draft(req: FacebookGenerateDraftRequest):
    return FacebookCollector().generate_blog_draft(
        theme=req.theme,
        custom_memo=req.custom_memo,
    )

