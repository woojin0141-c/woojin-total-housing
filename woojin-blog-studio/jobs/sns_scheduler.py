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
    return sched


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
