import json
import logging
import os
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from apscheduler.schedulers.background import BackgroundScheduler

from collectors.instagram_collector import InstagramCollector
from collectors.sns_config import KST, load_sns_config
from collectors.youtube_collector import YouTubeCollector
from core.db import get_conn, write_tx
from engines.instagram_w_index import compute_instagram_overview_from_db
from engines.youtube_w_index import compute_youtube_overview_from_db

logger = logging.getLogger("woojin-blog-studio.scheduler")

_scheduler: Optional[BackgroundScheduler] = None


def job_snapshot_active_stories(db_path: Optional[str] = None) -> Dict[str, Any]:
    """Every 6 hours: capture active Instagram Stories before 24h expiry."""
    try:
        collector = InstagramCollector(db_path=db_path)
        res = collector.snapshot_active_stories()
        logger.info("[SNS Scheduler] story snapshot result: %s", res)
        return res
    except Exception as exc:
        logger.warning("[SNS Scheduler] story snapshot failed: %s", exc)
        return {"ok": False, "error": str(exc)}


def job_weekly_channel_snapshot(db_path: Optional[str] = None) -> Dict[str, Any]:
    """Weekly job: sync configured own channels & persist W-YT / W-IG snapshot scores."""
    now_kst = datetime.now(KST)
    snap_date = now_kst.strftime("%Y-%m-%d")
    now_iso = now_kst.isoformat()
    summary: Dict[str, Any] = {"snapshotDate": snap_date, "youtube": {}, "instagram": {}}

    try:
        yt_collector = YouTubeCollector(db_path=db_path)
        if yt_collector.is_configured()["dataApiConfigured"]:
            summary["youtube"]["sync"] = yt_collector.sync_account("@인실반")
        yt_ov = compute_youtube_overview_from_db("@인실반", db_path=db_path)
        if yt_ov.get("ok"):
            acc = yt_ov["account"]
            with write_tx(db_path) as conn:
                conn.execute(
                    """
                    INSERT INTO sns_account_snapshots
                    (account_id, snapshot_date, followers_count, media_count, w_index, grade, sub_scores_json, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(account_id, snapshot_date) DO UPDATE SET
                        w_index=excluded.w_index,
                        grade=excluded.grade,
                        sub_scores_json=excluded.sub_scores_json
                    """,
                    (
                        acc["id"],
                        snap_date,
                        acc["subscribers"],
                        yt_ov["metrics"]["totalVideos"],
                        yt_ov["wYtIndex"],
                        yt_ov["grade"],
                        json.dumps(yt_ov["subScores"], ensure_ascii=False),
                        now_iso,
                    ),
                )
            summary["youtube"]["wYtIndex"] = yt_ov["wYtIndex"]
    except Exception as exc:
        summary["youtube"]["error"] = str(exc)

    try:
        ig_collector = InstagramCollector(db_path=db_path)
        if ig_collector.is_configured()["graphApiConfigured"]:
            summary["instagram"]["sync"] = ig_collector.sync_own_account("@insil_van")
        ig_ov = compute_instagram_overview_from_db("@insil_van", db_path=db_path)
        if ig_ov.get("ok"):
            acc = ig_ov["account"]
            with write_tx(db_path) as conn:
                conn.execute(
                    """
                    INSERT INTO sns_account_snapshots
                    (account_id, snapshot_date, followers_count, media_count, w_index, grade, sub_scores_json, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(account_id, snapshot_date) DO UPDATE SET
                        w_index=excluded.w_index,
                        grade=excluded.grade,
                        sub_scores_json=excluded.sub_scores_json
                    """,
                    (
                        acc["id"],
                        snap_date,
                        acc["followers"],
                        ig_ov["metrics"]["totalMedia"],
                        ig_ov["wIgIndex"],
                        ig_ov["grade"],
                        json.dumps(ig_ov["subScores"], ensure_ascii=False),
                        now_iso,
                    ),
                )
            summary["instagram"]["wIgIndex"] = ig_ov["wIgIndex"]
    except Exception as exc:
        summary["instagram"]["error"] = str(exc)

    return summary


def job_check_token_expiry(db_path: Optional[str] = None, now: Optional[datetime] = None) -> Dict[str, Any]:
    """
    Check all sns_accounts.token_expires_at and mark token_status='EXPIRING_SOON'
    when within `token_expiry_warn_days` (default 10 days) or 'REAUTH_REQUIRED' if already expired.
    """
    cfg = load_sns_config().get("scheduler", {})
    warn_days = int(cfg.get("token_expiry_warn_days", 10))
    ref = now or datetime.now(KST)
    if ref.tzinfo is None:
        ref = ref.replace(tzinfo=KST)
    warn_cutoff = ref + timedelta(days=warn_days)
    now_iso = ref.isoformat()

    flagged: List[Dict[str, Any]] = []
    with write_tx(db_path) as conn:
        rows = conn.execute(
            "SELECT id, platform, handle, token_status, token_expires_at FROM sns_accounts WHERE token_expires_at != ''"
        ).fetchall()
        for r in rows:
            exp_raw = str(r["token_expires_at"] or "").strip()
            if not exp_raw:
                continue
            try:
                exp_dt = datetime.fromisoformat(exp_raw.replace("Z", "+00:00"))
                if exp_dt.tzinfo is None:
                    exp_dt = exp_dt.replace(tzinfo=KST)
            except ValueError:
                continue

            new_status = None
            if exp_dt <= ref:
                new_status = "REAUTH_REQUIRED"
            elif exp_dt <= warn_cutoff and r["token_status"] != "REAUTH_REQUIRED":
                new_status = "EXPIRING_SOON"

            if new_status and new_status != r["token_status"]:
                conn.execute(
                    "UPDATE sns_accounts SET token_status=?, updated_at=? WHERE id=?",
                    (new_status, now_iso, r["id"]),
                )
                flagged.append({
                    "id": r["id"],
                    "platform": r["platform"],
                    "handle": r["handle"],
                    "newStatus": new_status,
                    "expiresAt": exp_raw,
                })

    return {"ok": True, "warnDays": warn_days, "flaggedCount": len(flagged), "flagged": flagged}


def job_shorts_viewer_reaction_sync(db_path: Optional[str] = None) -> Dict[str, Any]:
    """Every 3 hours (:17): collect live @인실반 viewer reactions & reflect into Shorts format rankings."""
    try:
        from services.shorts_bridge import sync_viewer_reactions_and_reflect
        res = sync_viewer_reactions_and_reflect(db_path=db_path, sync_live_api=True)
        logger.info("[SNS Scheduler] shorts viewer reaction sync: ok=%s tracked=%s", res.get("ok"), res.get("trackedCount"))
        return res
    except Exception as exc:
        logger.warning("[SNS Scheduler] shorts viewer reaction sync failed: %s", exc)
        return {"ok": False, "error": str(exc)}


def job_shorts_upload_queue_processor() -> Dict[str, Any]:
    """Every 20 min (:07/:27/:47): dispatch due 3h-spaced YouTube & +2~4h Instagram API uploads."""
    try:
        from services.shorts_bridge import process_pending_upload_queues
        res = process_pending_upload_queues()
        logger.info("[SNS Scheduler] upload queue processor: %s", res.get("summary", ""))
        return res
    except Exception as exc:
        logger.warning("[SNS Scheduler] upload queue processor failed: %s", exc)
        return {"ok": False, "error": str(exc)}


def job_shorts_daily_views_autopilot(db_path: Optional[str] = None) -> Dict[str, Any]:
    """Daily at 09:17 KST: guarded autopilot (default OFF; when manually enabled, max 1/day and skipped on longform publish days)."""
    try:
        from services.shorts_bridge import _load_safety_state, get_shorts_status, start_shorts_render_job
        st = get_shorts_status()
        ap = st.get("autopilot") or {}
        if not ap.get("enabled"):
            return {"ok": True, "skipped": True, "reason": "autopilot_disabled"}
        if (st.get("safety") or {}).get("youtubeStatus") != "active":
            return {"ok": True, "skipped": True, "reason": "youtube_circuit_breaker_paused"}
        # Longform-day Shorts protection (2026-12-28 recovery standard)
        today_kst = datetime.now(KST).strftime("%Y-%m-%d")
        safety_state = _load_safety_state()
        lf_dates = set(str(x) for x in ((safety_state.get("youtube") or {}).get("longform_dates_kst") or []))
        if today_kst in lf_dates:
            return {"ok": True, "skipped": True, "reason": f"longform_publish_day_protected ({today_kst})"}
        daily_cap = min(1, max(1, int(ap.get("dailyTarget") or 1)))
        already = max(int(ap.get("todayPublished") or 0), int(ap.get("todayGenerated") or 0))
        if already >= daily_cap:
            return {"ok": True, "skipped": True, "reason": f"daily_target_reached ({already}/{daily_cap})"}
        job = start_shorts_render_job(
            mode="views_rank_pack",
            platform_target="all",
            count=1,
            auto_upload=False,  # 2026-12-28 recovery standard: human review before publish
        )
        logger.info("[SNS Scheduler] daily shorts draft started: job=%s count=1", job.get("jobId"))
        return {"ok": True, "started": True, "jobId": job.get("jobId"), "count": 1}
    except Exception as exc:
        logger.warning("[SNS Scheduler] daily views autopilot failed: %s", exc)
        return {"ok": False, "error": str(exc)}


def job_youtube_low_exposure_daily_optimizer(db_path: Optional[str] = None) -> Dict[str, Any]:
    """Daily at 15:23 KST: safely optimize up to 5 lowest-exposure YouTube videos via official videos.update."""
    try:
        from services.sns_low_exposure_optimizer import run_scheduled_youtube_low_exposure_batch
        res = run_scheduled_youtube_low_exposure_batch(batch_size=5, daily_cap=10, db_path=db_path)
        logger.info("[SNS Scheduler] yt low-exposure optimizer: %s", res)
        return res
    except Exception as exc:
        logger.warning("[SNS Scheduler] yt low-exposure optimizer failed: %s", exc)
        return {"ok": False, "error": str(exc)}


def job_meta_token_healthcheck(db_path: Optional[str] = None) -> Dict[str, Any]:
    """Daily at 08:43 KST: verify never-expiring Meta Page Access Token health via GET /me."""
    import httpx
    token = (os.getenv("META_FB_PAGE_ACCESS_TOKEN") or "").strip()
    if not token:
        return {"ok": False, "status": "MISSING_TOKEN"}
    try:
        r = httpx.get(
            "https://graph.facebook.com/v22.0/me",
            params={"fields": "id,name", "access_token": token},
            timeout=10.0,
        )
        data = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
        if r.status_code == 200 and data.get("id"):
            logger.info("[SNS Scheduler] Meta permanent token healthy: %s", data.get("name"))
            return {"ok": True, "status": "HEALTHY", "pageName": data.get("name")}
        err = (data.get("error") or {}).get("message") or f"HTTP {r.status_code}"
        logger.warning("[SNS Scheduler] Meta token healthcheck failed: %s", err)
        return {"ok": False, "status": "REAUTH_REQUIRED", "error": err}
    except Exception as exc:
        logger.warning("[SNS Scheduler] Meta token healthcheck exception: %s", exc)
        return {"ok": False, "status": "ERROR", "error": str(exc)}


def job_facebook_daily_premium_draft(db_path: Optional[str] = None) -> Dict[str, Any]:
    """
    Daily at 10:19 KST (jittered, non-:00): pick the newest unpublished high-end project,
    generate a GREEN-verified Facebook draft into ai_writing_drafts, and optionally
    auto-publish via official Meta Graph API ONLY when META_FB_AUTO_PUBLISH=true.
    """
    try:
        from services.project_sync import load_homepage_projects
        from routers.ai_hybrid_router import FacebookDraftRequest, api_ai_facebook_draft

        projects = (load_homepage_projects() or {}).get("projects") or []
        # Prioritize recent (2025/2026+) large/high-end projects, deprioritize older ones
        def _rank(p: Dict[str, Any]):
            date_s = str(p.get("completedDate") or "2020-01")
            area_s = str(p.get("area") or "")
            is_large = any(k in area_s for k in ("40평", "44평", "45평", "46평", "47평", "48평", "50평", "60평", "74평"))
            return (1 if date_s >= "2025" else 0, 1 if is_large else 0, date_s)

        with get_conn(db_path) as conn:
            used_slugs = {
                str(r["project_slug"])
                for r in conn.execute(
                    "SELECT DISTINCT project_slug FROM ai_writing_drafts WHERE channel='facebook' AND project_slug != ''"
                ).fetchall()
            }

        candidates = [p for p in sorted(projects, key=_rank, reverse=True) if p.get("slug") not in used_slugs]
        if not candidates:
            return {"ok": True, "skipped": True, "reason": "all_projects_drafted"}
        pick = candidates[0]
        req = FacebookDraftRequest(
            project_slug=pick["slug"],
            post_type="case_story",
            topic=f"{pick.get('title') or pick['slug']} 하이엔드 시공사례",
            cta_target="project",
        )
        res = api_ai_facebook_draft(req)
        logger.info("[SNS Scheduler] FB daily premium draft prepared: slug=%s ok=%s", pick["slug"], res.get("ok"))
        return {"ok": True, "slug": pick["slug"], "draftId": res.get("draftId"), "autoPublished": False}
    except Exception as exc:
        logger.warning("[SNS Scheduler] FB daily premium draft failed: %s", exc)
        return {"ok": False, "error": str(exc)}


def create_sns_scheduler(db_path: Optional[str] = None) -> BackgroundScheduler:
    cfg = load_sns_config().get("scheduler", {})
    story_hours = int(cfg.get("story_snapshot_hours", 6))
    weekly_dow = str(cfg.get("weekly_snapshot_day_of_week", "mon"))
    weekly_hour = int(cfg.get("weekly_snapshot_hour", 8))
    weekly_minute = int(cfg.get("weekly_snapshot_minute", 37))
    if weekly_minute == 0:
        # SNS Safety Rules v2026.12: avoid exact :00 hour triggers
        weekly_minute = 37

    sched = BackgroundScheduler(timezone="Asia/Seoul")
    sched.add_job(
        job_snapshot_active_stories,
        trigger="interval",
        hours=story_hours,
        kwargs={"db_path": db_path},
        id="ig_story_6h_snapshot",
        name="Instagram Active Story 6h Snapshot",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    sched.add_job(
        job_weekly_channel_snapshot,
        trigger="cron",
        day_of_week=weekly_dow,
        hour=weekly_hour,
        minute=weekly_minute,
        kwargs={"db_path": db_path},
        id="sns_weekly_channel_snapshot",
        name="Weekly YouTube & Instagram Channel Snapshot",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    sched.add_job(
        job_check_token_expiry,
        trigger="interval",
        hours=12,
        kwargs={"db_path": db_path},
        id="sns_token_expiry_check",
        name="SNS Token 10-Day Expiry Warning Check",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    sched.add_job(
        job_shorts_viewer_reaction_sync,
        trigger="cron",
        hour="*/3",
        minute=17,
        kwargs={"db_path": db_path},
        id="shorts_viewer_reaction_sync",
        name="3-Hour Shorts Viewer Reaction Sync & Ranking Reflection",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    sched.add_job(
        job_shorts_upload_queue_processor,
        trigger="cron",
        minute="7,27,47",
        id="shorts_upload_queue_processor",
        name="20-Min Official API 3h-Spaced Upload Queue Processor",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    sched.add_job(
        job_shorts_daily_views_autopilot,
        trigger="cron",
        hour=9,
        minute=17,
        kwargs={"db_path": db_path},
        id="shorts_daily_views_autopilot",
        name="Daily 09:17 KST Views-Ranked 3-Shorts Autopilot",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    sched.add_job(
        job_youtube_low_exposure_daily_optimizer,
        trigger="cron",
        hour=15,
        minute=23,
        kwargs={"db_path": db_path},
        id="yt_low_exposure_daily_optimizer",
        name="Daily 15:23 KST YouTube Low-Exposure Metadata Optimizer (Max 5/day)",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    sched.add_job(
        job_meta_token_healthcheck,
        trigger="cron",
        hour=8,
        minute=43,
        kwargs={"db_path": db_path},
        id="meta_permanent_token_healthcheck",
        name="Daily 08:43 KST Meta Permanent Page Token Healthcheck",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    sched.add_job(
        job_facebook_daily_premium_draft,
        trigger="cron",
        hour=10,
        minute=19,
        kwargs={"db_path": db_path},
        id="fb_daily_premium_draft",
        name="Daily 10:19 KST Facebook Newest High-End Project Draft Prep",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    sched.add_job(
        job_facebook_scheduled_auto_publisher,
        trigger="cron",
        hour="10,14,17",
        minute=13,
        kwargs={"db_path": db_path},
        id="fb_scheduled_drafts_publisher",
        name="Daytime (10:13/14:13/17:13 KST) Facebook Scheduled Auto-Publisher",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    sched.add_job(
        job_mirror_reports_to_drive,
        trigger="interval",
        minutes=10,
        id="drive_reports_auto_mirror",
        name="10-Min Daily Reports & Safety State Google Drive Mirror (Gemini Always-Fresh)",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    sched.add_job(
        job_daily_self_learning_cycle,
        trigger="cron",
        hour=3,
        minute=30,
        kwargs={"db_path": db_path},
        id="daily_self_learning_cycle",
        name="Daily Closed-Loop Self-Learning Style & Feedback Cycle (03:30 KST)",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    sched.add_job(
        job_autonomous_self_evolution_cycle,
        trigger="cron",
        hour="*/6",
        minute=41,
        kwargs={"db_path": db_path},
        id="autonomous_self_evolution_6h",
        name="6-Hour Autonomous Self-Diagnosis, Auto-Heal & Evolution Cycle (:41 KST)",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    return sched


def job_autonomous_self_evolution_cycle(db_path: Optional[str] = None) -> Dict[str, Any]:
    """Every 6 hours (:41 KST): run full 4-stage self-diagnosis, auto-heal, learning & evolution cycle."""
    try:
        from services.self_evolution_engine import run_self_evolution_cycle

        res = run_self_evolution_cycle(trigger="scheduled_6h", probe_ai=True, db_path=db_path)
        logger.info("[SNS Scheduler] autonomous self-evolution cycle: %s", res.get("summary", ""))
        return res
    except Exception as exc:
        logger.warning("[SNS Scheduler] autonomous self-evolution cycle failed: %s", exc)
        return {"ok": False, "error": str(exc)}


def job_daily_self_learning_cycle(db_path: Optional[str] = None) -> Dict[str, Any]:
    """Daily 03:30 KST: re-learn blog style DNA, top-20% performance patterns, and user edit feedback."""
    try:
        from services.self_learning_engine import run_self_learning_cycle

        res = run_self_learning_cycle(trigger="scheduled", db_path=db_path)
        logger.info("[SNS Scheduler] daily self-learning cycle: %s", res.get("summary", ""))
        return res
    except Exception as exc:
        logger.warning("[SNS Scheduler] daily self-learning cycle failed: %s", exc)
        return {"ok": False, "error": str(exc)}


def job_mirror_reports_to_drive() -> Dict[str, Any]:
    """Mirror local _daily_reports JSON snapshots to Google Drive every 10 min so Gemini always sees fresh state."""
    import shutil
    from pathlib import Path
    from services.shorts_bridge import DRIVE_REPORTS_MIRROR_DIR, SHORTS_REPORTS_ROOT

    copied = []
    try:
        if not SHORTS_REPORTS_ROOT.exists() or not DRIVE_REPORTS_MIRROR_DIR.exists():
            return {"ok": True, "skipped": True, "copied": []}
        targets = (
            "ig_publish_queue.json",
            "yt_upload_queue.json",
            "sns_safety_state.json",
            "viewer_reactions_ledger.json",
            "produced_history.json",
        )
        for fn in targets:
            src = SHORTS_REPORTS_ROOT / fn
            dst = DRIVE_REPORTS_MIRROR_DIR / fn
            if not src.is_file():
                continue
            if (not dst.is_file()) or (src.stat().st_mtime > dst.stat().st_mtime + 1.0) or (src.stat().st_size != dst.stat().st_size):
                shutil.copy2(src, dst)
                copied.append(fn)
        if copied:
            logger.info("[SNS Scheduler] Drive auto-mirror synced: %s", copied)
        return {"ok": True, "copied": copied}
    except Exception as exc:
        logger.warning("[SNS Scheduler] Drive auto-mirror failed: %s", exc)
        return {"ok": False, "error": str(exc)}


def job_facebook_scheduled_auto_publisher(db_path: Optional[str] = None) -> Dict[str, Any]:
    """Publish at most 1 due Facebook draft marked auto_publish=True via official Graph API."""
    try:
        from services.publish_board_service import run_scheduled_fb_auto_publish_tick

        res = run_scheduled_fb_auto_publish_tick(db_path=db_path)
        logger.info("[SNS Scheduler] fb scheduled auto-publisher tick: %s", res)
        return res
    except Exception as exc:
        logger.warning("[SNS Scheduler] fb scheduled auto-publisher failed: %s", exc)
        return {"ok": False, "error": str(exc)}


def start_sns_scheduler(db_path: Optional[str] = None) -> Optional[BackgroundScheduler]:
    global _scheduler
    if os.getenv("STUDIO_DISABLE_SCHEDULER", "").strip().lower() in ("1", "true", "yes"):
        return None
    if _scheduler is not None and _scheduler.running:
        return _scheduler
    _scheduler = create_sns_scheduler(db_path=db_path)
    _scheduler.start()
    return _scheduler


def stop_sns_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        try:
            if _scheduler.running:
                _scheduler.shutdown(wait=False)
        except Exception:
            pass
        _scheduler = None


def get_scheduler_status() -> Dict[str, Any]:
    if _scheduler is None:
        return {"running": False, "jobs": []}
    jobs = []
    for j in _scheduler.get_jobs():
        jobs.append({
            "id": j.id,
            "name": j.name,
            "nextRunTime": j.next_run_time.isoformat() if j.next_run_time else None,
            "maxInstances": j.max_instances,
            "coalesce": j.coalesce,
        })
    return {"running": bool(_scheduler.running), "jobs": jobs}
