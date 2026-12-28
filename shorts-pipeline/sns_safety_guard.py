r"""
SNS Automation Safety Guard & Circuit Breaker (v2026.12)
========================================================
Enforces `.agents/rules/sns-upload-safety.md` across ALL YouTube Data API v3
and Instagram Graph API automation pipelines:

1. Official API only (blocks Playwright/Selenium/CDP RPA).
2. Hard caps & spacing:
   - YouTube: new channel 1/day (5/week), stable channel max 3/day, min 3~6h gap,
     notifySubscribers=False if >3/day, PT midnight quota bucket (100 videos.insert/day, 10,000 units/day).
   - Instagram: 1~2/day (hard <5/day), min 4~5h gap, dynamic content_publishing_limit check,
     14~21d warmup + professional + 2FA gate.
   - Cross-platform: min 2~4h offset for same content; never exact :00 (random jitter +-7..23m);
     never local overnight 01:00~05:00 KST.
3. Content / metadata / AI transparency hygiene:
   - YouTube: mandatory privacyStatus='private' + publishAt (6~24h ahead),
     paidProductPlacementDetails.hasPaidProductPlacement=False,
     containsSyntheticMedia=True for realistic AI content, <60s if copyrighted audio.
   - Instagram: <=60s (hard <180s), 3~5 hashtags max (strict <=5), core keywords in first 125 chars,
     caption/hashtag variation vs recent posts, block letterbox / muted / watermarked videos, AI label flag.
   - Preserve C2PA/IPTC metadata; warn/block YMYL AI persona topics (건강·법률·금융·정치).
4. Circuit Breaker & Performance Early Warning:
   - YouTube: 403 quotaExceeded -> PT midnight; 400 uploadLimitExceeded -> 24h;
     403 rateLimitExceeded -> backoff+jitter; 403 channelSuspended/authenticatedUserAccountSuspended/spam lock -> Kill Switch.
   - Instagram: 9/2207042 -> oldest 24h expiry; 4/2207051 -> 48~72h pause + 7~14d 25% gradual recovery;
     25/2207050 -> Kill Switch; 9007/2207027 -> container polling (not a pause).
   - Early warning: YT 48h 0 Shorts feed impressions x2~3 consecutive -> pause;
     IG non-follower reach drop / Account Status warning -> immediate pause.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import random
import re
import sqlite3
import subprocess
import tempfile
from pathlib import Path
from typing import Any

KST = dt.timezone(dt.timedelta(hours=9))
PT = dt.timezone(dt.timedelta(hours=-8))  # Pacific Standard Time (conservative reset boundary)

REPO_ROOT = Path(__file__).resolve().parent.parent
REPORTS_ROOT = Path(os.getenv("WOOJIN_REPORTS_ROOT", r"D:\숏츠\_daily_reports"))
DEFAULT_STATE_PATH = REPORTS_ROOT / "sns_safety_state.json"
DEFAULT_STUDIO_DB_PATH = Path(
    os.getenv("WOOJIN_STUDIO_DB_PATH", str(REPO_ROOT / "woojin-blog-studio" / "data" / "studio.db"))
)
DEFAULT_PROJECTS_MD_DIR = REPO_ROOT / "src" / "content" / "projects"
DEFAULT_YT_QUEUE_PATH = REPORTS_ROOT / "yt_upload_queue.json"
DEFAULT_IG_QUEUE_PATH = REPORTS_ROOT / "ig_publish_queue.json"
DEFAULT_PRODUCED_HISTORY_PATH = REPORTS_ROOT / "produced_history.json"
DEFAULT_YT_STATS_HISTORY_PATH = REPORTS_ROOT / "youtube_stats_history.json"
DEFAULT_SITE_COOLDOWN_DAYS = 21

YT_VIDEOS_INSERT_DAILY_BUCKET = 100
YT_GENERAL_DAILY_UNITS = 10_000
YT_INSERT_UNIT_COST = 100
YT_COMMENT_UNIT_COST = 50

YMYL_AI_BLOCK_KEYWORDS = [
    "처방전", "의사 처방", "항암", "질병 치료", "법률 자문", "소송 승소",
    "변호사 선임", "주식 종목 추천", "코인 급등", "수익 보장", "정치 후보", "선거 투표",
]
WATERMARK_FORBIDDEN_TOKENS = ["tiktok", "틱톡", "capcut", "캡컷", "douyin", "kwai", "watermark"]


class SafetyBlockError(RuntimeError):
    """Raised when an upload/publish attempt violates SNS Automation Safety Rules v2026.12."""


def _now_utc() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def _iso(t: dt.datetime) -> str:
    return t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_iso(s: str | None) -> dt.datetime | None:
    if not s:
        return None
    try:
        return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except Exception:
        return None


def _pt_date_str(now_utc: dt.datetime | None = None) -> str:
    return (now_utc or _now_utc()).astimezone(PT).strftime("%Y-%m-%d")


def _kst_date_str(now_utc: dt.datetime | None = None) -> str:
    return (now_utc or _now_utc()).astimezone(KST).strftime("%Y-%m-%d")


def next_pt_midnight_utc(now_utc: dt.datetime | None = None) -> dt.datetime:
    now_pt = (now_utc or _now_utc()).astimezone(PT)
    nxt = (now_pt + dt.timedelta(days=1)).replace(hour=0, minute=5, second=0, microsecond=0)
    return nxt.astimezone(dt.timezone.utc)


def _default_state() -> dict[str, Any]:
    return {
        "youtube": {
            "channel_maturity": "recovery_1perday",  # "recovery_1perday" (1/day, no shorts on longform day), "new" (1/day, 5/week), or "stable" (max 3/day)
            "status": "active",  # active | paused_until | kill_switch
            "paused_until_utc": None,
            "pause_reason": "",
            "pt_date": _pt_date_str(),
            "pt_videos_insert_count": 0,
            "pt_units_used": 0,
            "upload_timestamps_utc": [],
            "longform_dates_kst": [],
            "consecutive_zero_feed_impressions": 0,
            "recent_captions": [],
            "recent_hashtag_sets": [],
        },
        "instagram": {
            "status": "active",  # active | paused_until | kill_switch
            "paused_until_utc": None,
            "pause_reason": "",
            "recovery_until_utc": None,
            "recovery_cap_ratio": 1.0,
            "account_ready": {
                "professional_account": False,
                "two_fa_enabled": False,
                "manual_warmup_days": 0,
            },
            "publish_timestamps_utc": [],
            "recent_captions": [],
            "recent_hashtag_sets": [],
        },
        "cross_platform_slugs": {},  # slug -> {"youtube_utc": ..., "instagram_utc": ...}
        "uploaded_registry": [],  # [{platform, slug, title, video_id, file_name, video_sha256, uploaded_at_utc, publish_at_utc}]
        "deleted_video_ids": [],  # Video IDs explicitly deleted by admin (ignored by duplicate matcher)
        "audit_log": [],
    }


def load_safety_state(state_path: Path = DEFAULT_STATE_PATH) -> dict[str, Any]:
    base = _default_state()
    if state_path.exists():
        try:
            raw = json.loads(state_path.read_text(encoding="utf-8-sig"))
            for k in ("youtube", "instagram"):
                if isinstance(raw.get(k), dict):
                    base[k].update(raw[k])
            if isinstance(raw.get("cross_platform_slugs"), dict):
                base["cross_platform_slugs"] = raw["cross_platform_slugs"]
            if isinstance(raw.get("uploaded_registry"), list):
                base["uploaded_registry"] = raw["uploaded_registry"][-300:]
            if isinstance(raw.get("deleted_video_ids"), list):
                base["deleted_video_ids"] = list(dict.fromkeys(str(x) for x in raw["deleted_video_ids"] if x))[-200:]
            if isinstance(raw.get("audit_log"), list):
                base["audit_log"] = raw["audit_log"][-100:]
        except Exception:
            pass
    # Reset PT daily YouTube quota bucket automatically when PT calendar date rolls over
    cur_pt = _pt_date_str()
    if base["youtube"].get("pt_date") != cur_pt:
        base["youtube"]["pt_date"] = cur_pt
        base["youtube"]["pt_videos_insert_count"] = 0
        base["youtube"]["pt_units_used"] = 0
    return base


def save_safety_state(state: dict[str, Any], state_path: Path = DEFAULT_STATE_PATH) -> None:
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state["uploaded_registry"] = (state.get("uploaded_registry") or [])[-300:]
    state["deleted_video_ids"] = list(dict.fromkeys(str(x) for x in (state.get("deleted_video_ids") or []) if x))[-200:]
    state["audit_log"] = (state.get("audit_log") or [])[-120:]
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def _append_audit(state: dict[str, Any], platform: str, event: str, detail: str) -> None:
    state.setdefault("audit_log", []).append({
        "ts_utc": _iso(_now_utc()),
        "platform": platform,
        "event": event,
        "detail": detail[:240],
    })


# ---------------------------------------------------------------------------
# 1. Jittered & Overnight-Safe Timing Scheduler (Rule Section 2 & 3)
# ---------------------------------------------------------------------------
def apply_mandatory_jitter(
    base_dt_kst: dt.datetime,
    rng: random.Random | None = None,
) -> dt.datetime:
    """Apply random offset +-7..23 minutes and guarantee minute != 0 and outside 01:00~05:00 KST."""
    r = rng or random.SystemRandom()
    sign = r.choice([-1, 1])
    offset = sign * r.randint(7, 23)
    cand = base_dt_kst + dt.timedelta(minutes=offset)
    if cand.minute == 0:
        cand += dt.timedelta(minutes=r.choice([-11, 11]))
    # Avoid local overnight 01:00 ~ 05:00 KST completely
    if 1 <= cand.hour < 5:
        cand = cand.replace(hour=8, minute=r.randint(11, 47), second=0, microsecond=0)
    return cand.replace(second=0, microsecond=0)


def compute_safe_youtube_publish_at(
    slot_index: int = 0,
    now_kst: dt.datetime | None = None,
    min_delay_hours: float = 6.0,
    max_delay_hours: float = 24.0,
    min_gap_hours: float = 3.5,
    rng: random.Random | None = None,
) -> dt.datetime:
    """
    Compute a YouTube `status.publishAt` timestamp strictly complying with:
    - Minimum 6h ~ max 24h after upload (so copyright & ad-suitability checks pass while private)
    - Minimum 3~6h gap between consecutive uploads (default 3.5h+)
    - Random jitter +-7..23 min, NEVER :00 exact hour
    - NEVER inside local overnight 01:00 ~ 05:00 KST
    """
    now = (now_kst or _now_utc().astimezone(KST))
    if now.tzinfo is None:
        now = now.replace(tzinfo=KST)
    r = rng or random.SystemRandom()
    # Base offset: slot 0 -> +7h, slot 1 -> +11h, slot 2 -> +15h (all inside 6..24h window!)
    base_hours = max(min_delay_hours + 0.6, 7.0 + slot_index * max(min_gap_hours, 4.0))
    if base_hours > max_delay_hours - 1.0:
        base_hours = max_delay_hours - 1.0
    cand = apply_mandatory_jitter(now + dt.timedelta(hours=base_hours), rng=r)

    # Re-check 6h floor after jitter/overnight shift
    min_allowed = now + dt.timedelta(hours=min_delay_hours)
    if cand < min_allowed:
        cand = apply_mandatory_jitter(min_allowed + dt.timedelta(minutes=30), rng=r)
    # Re-check overnight window after shift
    if 1 <= cand.hour < 5:
        cand = cand.replace(hour=8, minute=r.randint(13, 47), second=0, microsecond=0)
    if cand.minute == 0:
        cand += dt.timedelta(minutes=13)
    return cand


def compute_safe_instagram_cross_time(
    youtube_publish_kst: dt.datetime,
    rng: random.Random | None = None,
) -> dt.datetime:
    """Ensure same-asset Instagram publish is offset by +2~4h from YouTube, jittered, and never overnight."""
    r = rng or random.SystemRandom()
    delay_min = r.randint(135, 235)  # 2h 15m ~ 3h 55m
    cand = youtube_publish_kst + dt.timedelta(minutes=delay_min)
    if cand.minute == 0:
        cand += dt.timedelta(minutes=11)
    if 1 <= cand.hour < 5:
        cand = cand.replace(hour=9, minute=r.randint(11, 49), second=0, microsecond=0)
    return cand.replace(second=0, microsecond=0)


# ---------------------------------------------------------------------------
# 2. Pre-Upload Gate Checks (Hard Caps, Spacing, Quota, Circuit Breaker)
# ---------------------------------------------------------------------------
def _assert_not_paused(chan: dict[str, Any], name: str, now_utc: dt.datetime) -> None:
    st = chan.get("status", "active")
    if st == "kill_switch":
        raise SafetyBlockError(f"[{name} 영구 Kill Switch 발동 중] 수동 확인 전 자동 업로드 금지: {chan.get('pause_reason')}")
    if st == "paused_until":
        until = _parse_iso(chan.get("paused_until_utc"))
        if until and now_utc < until:
            raise SafetyBlockError(
                f"[{name} 일시정지 중] 해제 시각(UTC): {chan.get('paused_until_utc')} | 사유: {chan.get('pause_reason')}"
            )
        # Pause expired cleanly
        chan["status"] = "active"
        chan["paused_until_utc"] = None
        chan["pause_reason"] = ""


def precheck_youtube_upload(
    state: dict[str, Any],
    *,
    units_needed: int = YT_INSERT_UNIT_COST,
    now_utc: dt.datetime | None = None,
    allow_over_three_silent: bool = False,
    is_longform: bool = False,
    publish_at_utc: str = "",
) -> dict[str, Any]:
    """
    Validate YouTube circuit breaker, PT quota bucket, daily/weekly cap,
    longform-day Shorts protection (2026-12-28 recovery rule), and 3h min spacing.
    Returns recommended flags: {"notify_subscribers": bool, "daily_count_so_far": int}.
    """
    now = now_utc or _now_utc()
    yt = state["youtube"]
    _assert_not_paused(yt, "YouTube", now)

    # PT daily quota check (videos.insert 100/day bucket + 10,000 general units)
    if yt.get("pt_videos_insert_count", 0) + 1 > YT_VIDEOS_INSERT_DAILY_BUCKET:
        raise SafetyBlockError(f"[YouTube 할당량 보호] 금일(PT) videos.insert 전용 한도({YT_VIDEOS_INSERT_DAILY_BUCKET}회) 도달")
    if yt.get("pt_units_used", 0) + units_needed > YT_GENERAL_DAILY_UNITS:
        raise SafetyBlockError(f"[YouTube 할당량 보호] 금일(PT) 일반 풀 한도({YT_GENERAL_DAILY_UNITS}유닛) 초과 예정")

    # Daily & weekly count + min 3h gap check
    stamps = [t for t in (_parse_iso(s) for s in yt.get("upload_timestamps_utc", [])) if t is not None]
    recent_24h = [t for t in stamps if (now - t) < dt.timedelta(hours=24)]
    recent_7d = [t for t in stamps if (now - t) < dt.timedelta(days=7)]
    maturity = yt.get("channel_maturity", "recovery_1perday")

    # Longform-day Shorts protection: never let Shorts steal notification slots on a Longform publish/upload KST day
    if not is_longform:
        today_kst = _kst_date_str(now)
        target_kst = today_kst
        pub_dt = _parse_iso(publish_at_utc) if publish_at_utc else None
        if pub_dt is not None:
            target_kst = _kst_date_str(pub_dt)
        lf_dates = set(str(x) for x in (yt.get("longform_dates_kst") or []) if x)
        for rec in state.get("uploaded_registry") or []:
            if not isinstance(rec, dict) or rec.get("platform") != "youtube" or not rec.get("is_longform"):
                continue
            for ts_key in ("uploaded_at_utc", "publish_at_utc"):
                t_rec = _parse_iso(rec.get(ts_key))
                if t_rec is not None:
                    lf_dates.add(_kst_date_str(t_rec))
        if today_kst in lf_dates or target_kst in lf_dates:
            raise SafetyBlockError(
                f"[롱폼 발행일 쇼츠 미발행 규칙] 롱폼 발행/업로드 당일({today_kst if today_kst in lf_dates else target_kst})은 "
                "구독자 알림·초기 시드 집중 보호를 위해 쇼츠 업로드를 차단합니다."
            )

    if maturity == "recovery_1perday":
        if len(recent_24h) >= 1 and not allow_over_three_silent:
            raise SafetyBlockError("[YouTube 회생 표준 일일 상한] 하루 최대 1편 발행 엄수 (알림 상한·시청 집중 보호)")
        if len(recent_7d) >= 5 and not allow_over_three_silent:
            raise SafetyBlockError("[YouTube 회생 표준 주간 상한] 주 5편 초과 차단 (롱폼 1편 + 쇼츠 3~4편 리듬 준수)")
    elif maturity == "new":
        if len(recent_24h) >= 1:
            raise SafetyBlockError("[YouTube 신규 채널 상한] 일 1회 초과 차단")
        if len(recent_7d) >= 5:
            raise SafetyBlockError("[YouTube 신규 채널 상한] 주 5회 초과 차단")
    else:
        if len(recent_24h) >= 3 and not allow_over_three_silent:
            raise SafetyBlockError("[YouTube 일일 상한] 24시간 내 3회 상한 도달 (초과 시 notifySubscribers=False 명시 필요)")

    if stamps:
        last_ts = max(stamps)
        gap_h = (now - last_ts).total_seconds() / 3600.0
        if gap_h < 3.0:
            raise SafetyBlockError(f"[YouTube 연속 간격 위반] 직전 업로드 후 {gap_h:.2f}시간 경과 (최소 3시간 필요)")

    notify_subs = len(recent_24h) < 3
    return {"notify_subscribers": notify_subs, "daily_count_so_far": len(recent_24h)}


def record_youtube_upload_success(
    state: dict[str, Any],
    *,
    slug: str,
    caption: str,
    hashtags: list[str],
    units_used: int = YT_INSERT_UNIT_COST,
    now_utc: dt.datetime | None = None,
    video_id: str = "",
    video_sha256: str = "",
    file_name: str = "",
    title: str = "",
    publish_at_utc: str = "",
    is_longform: bool = False,
) -> None:
    now = now_utc or _now_utc()
    yt = state["youtube"]
    yt["pt_videos_insert_count"] = int(yt.get("pt_videos_insert_count", 0)) + 1
    yt["pt_units_used"] = int(yt.get("pt_units_used", 0)) + units_used
    yt.setdefault("upload_timestamps_utc", []).append(_iso(now))
    yt["upload_timestamps_utc"] = yt["upload_timestamps_utc"][-40:]
    if is_longform:
        lf_dates = list(yt.get("longform_dates_kst") or [])
        lf_dates.append(_kst_date_str(now))
        pub_dt = _parse_iso(publish_at_utc) if publish_at_utc else None
        if pub_dt is not None:
            lf_dates.append(_kst_date_str(pub_dt))
        yt["longform_dates_kst"] = list(dict.fromkeys(lf_dates))[-30:]
    yt.setdefault("recent_captions", []).append(caption[:240])
    yt["recent_captions"] = yt["recent_captions"][-10:]
    yt.setdefault("recent_hashtag_sets", []).append(sorted({h.lower() for h in hashtags}))
    yt["recent_hashtag_sets"] = yt["recent_hashtag_sets"][-10:]
    if slug:
        state.setdefault("cross_platform_slugs", {}).setdefault(slug, {})["youtube_utc"] = _iso(now)
    state.setdefault("uploaded_registry", []).append({
        "platform": "youtube",
        "slug": slug or "",
        "title": (title or (caption.splitlines()[0] if caption else ""))[:120],
        "video_id": video_id or "",
        "file_name": file_name or "",
        "video_sha256": video_sha256 or "",
        "uploaded_at_utc": _iso(now),
        "publish_at_utc": publish_at_utc or "",
        "is_longform": bool(is_longform),
    })
    state["uploaded_registry"] = state["uploaded_registry"][-300:]
    _append_audit(
        state,
        "youtube",
        "upload_success",
        f"slug={slug} video_id={video_id or '-'} longform={int(bool(is_longform))} units={units_used}",
    )


def precheck_instagram_publish(
    state: dict[str, Any],
    *,
    slug: str = "",
    live_quota_usage: int | None = None,
    live_quota_total: int | None = None,
    now_utc: dt.datetime | None = None,
) -> dict[str, Any]:
    """
    Validate Instagram circuit breaker, warmup/professional/2FA readiness, dynamic quota,
    1~2/day safe cap (<5 absolute cap, 25% recovery cap), 4~5h min gap, and 2~4h YT cross-gap.
    """
    now = now_utc or _now_utc()
    ig = state["instagram"]
    _assert_not_paused(ig, "Instagram", now)

    # Warmup / Professional / 2FA readiness gate
    ready = ig.get("account_ready") or {}
    if not ready.get("professional_account") or not ready.get("two_fa_enabled") or int(ready.get("manual_warmup_days", 0)) < 14:
        raise SafetyBlockError(
            "[Instagram 계정 준비 미충족] 프로페셔널 계정·2FA 설정 및 최소 14~21일 수동 워밍업 확인 전 자동 발행 차단"
        )

    # Dynamic rolling 24h limit check (from GET /{ig-user-id}/content_publishing_limit)
    if live_quota_usage is None or live_quota_total is None:
        raise SafetyBlockError("[Instagram 동적 한도 미조회] 발행 전 content_publishing_limit API 동적 확인 필수")
    if live_quota_usage >= live_quota_total:
        raise SafetyBlockError(f"[Instagram 롤링 24h 한도 도달] {live_quota_usage}/{live_quota_total}")

    # Recovery cap check (25% gradual recovery for 7~14 days after 2207051)
    daily_cap = 2
    rec_until = _parse_iso(ig.get("recovery_until_utc"))
    if rec_until and now < rec_until:
        ratio = float(ig.get("recovery_cap_ratio", 0.25))
        daily_cap = max(1, int(round(daily_cap * ratio)))
    else:
        ig["recovery_until_utc"] = None
        ig["recovery_cap_ratio"] = 1.0

    stamps = [t for t in (_parse_iso(s) for s in ig.get("publish_timestamps_utc", [])) if t is not None]
    recent_24h = [t for t in stamps if (now - t) < dt.timedelta(hours=24)]
    if len(recent_24h) >= min(daily_cap, 4):  # strict < 5 absolute cap, 1~2 safe cap
        raise SafetyBlockError(f"[Instagram 일일 안전 상한 도달] 최근 24h {len(recent_24h)}건 (허용 {daily_cap}건)")

    if stamps:
        gap_h = (now - max(stamps)).total_seconds() / 3600.0
        if gap_h < 4.0:
            raise SafetyBlockError(f"[Instagram 연속 간격 위반] 직전 발행 후 {gap_h:.2f}시간 경과 (최소 4~5시간 필요)")

    # Cross-platform simultaneous publish block (min 2h gap from YouTube same asset)
    if slug:
        yt_ts = _parse_iso((state.get("cross_platform_slugs", {}).get(slug) or {}).get("youtube_utc"))
        if yt_ts is not None:
            cross_h = abs((now - yt_ts).total_seconds()) / 3600.0
            if cross_h < 2.0:
                raise SafetyBlockError(
                    f"[동일 소재 교차 시차 위반] 유튜브 발행과 {cross_h:.2f}시간 차이 (최소 2~4시간 시차 필수)"
                )

    # Local overnight 01:00 ~ 05:00 KST block
    now_kst = now.astimezone(KST)
    if 1 <= now_kst.hour < 5:
        raise SafetyBlockError(f"[새벽 발행 차단] 현재 한국 시각 {now_kst.strftime('%H:%M')} (01:00~05:00 금지)")

    return {"daily_cap": daily_cap, "recent_24h": len(recent_24h), "remaining_api_quota": live_quota_total - live_quota_usage}


def record_instagram_publish_success(
    state: dict[str, Any],
    *,
    slug: str,
    caption: str,
    hashtags: list[str],
    now_utc: dt.datetime | None = None,
    video_id: str = "",
    video_sha256: str = "",
    file_name: str = "",
) -> None:
    now = now_utc or _now_utc()
    ig = state["instagram"]
    ig.setdefault("publish_timestamps_utc", []).append(_iso(now))
    ig["publish_timestamps_utc"] = ig["publish_timestamps_utc"][-60:]
    ig.setdefault("recent_captions", []).append(caption[:240])
    ig["recent_captions"] = ig["recent_captions"][-10:]
    ig.setdefault("recent_hashtag_sets", []).append(sorted({h.lower() for h in hashtags}))
    ig["recent_hashtag_sets"] = ig["recent_hashtag_sets"][-10:]
    if slug:
        state.setdefault("cross_platform_slugs", {}).setdefault(slug, {})["instagram_utc"] = _iso(now)
    state.setdefault("uploaded_registry", []).append({
        "platform": "instagram",
        "slug": slug or "",
        "title": (caption.splitlines()[0] if caption else "")[:120],
        "video_id": video_id or "",
        "file_name": file_name or "",
        "video_sha256": video_sha256 or "",
        "uploaded_at_utc": _iso(now),
        "publish_at_utc": _iso(now),
    })
    state["uploaded_registry"] = state["uploaded_registry"][-300:]
    _append_audit(state, "instagram", "publish_success", f"slug={slug} media_id={video_id or '-'}")


# ---------------------------------------------------------------------------
# 3. Content, Metadata, AI Disclosure & Media Hygiene Validators (Section 3)
# ---------------------------------------------------------------------------
QUALITY_RULES_PATH = Path(__file__).resolve().parent.parent / "config" / "woojin_quality_rules.json"

YOUTUBE_LONGFORM_CONVERSION_URL = "https://woojin-total-housing.pages.dev/estimate?utm_source=youtube&utm_medium=longform"
YOUTUBE_LONGFORM_FOOTER_BLOCK = (
    "---\n"
    "▶ 1분 셀프 견적 · 2층 쇼룸 무료 상담 예약\n"
    f"{YOUTUBE_LONGFORM_CONVERSION_URL}\n"
    "▶ 대표전화 (부산·경남·울산 시공 & 1층 건자재 도소매): 051-311-0141\n"
    "▶ 위치: 부산 사상구 강변대로 570, D동 7호 (평일 08:30~18:00 / 토 08:30~16:00)\n"
    "---"
)
YOUTUBE_SHORTS_FOOTER_BLOCK = (
    "---\n"
    "▶ 풀버전 견적·시공 상세: 화면 하단 [▶ 관련 동영상] 클릭\n"
    "▶ 1분 셀프 견적·쇼룸 예약: 채널 프로필 첫 번째 링크 (woojin-total-housing.pages.dev)\n"
    "▶ 대표전화 (부산·경남·울산 시공 & 1층 건자재 도소매): 051-311-0141\n"
    "▶ 위치: 부산 사상구 강변대로 570, D동 7호 (평일 08:30~18:00 / 토 08:30~16:00)\n"
    "---"
)
YOUTUBE_CONVERSION_URL = YOUTUBE_LONGFORM_CONVERSION_URL
YOUTUBE_CONVERSION_FOOTER_BLOCK = YOUTUBE_SHORTS_FOOTER_BLOCK

_DEFAULT_QUALITY_RULES: dict[str, Any] = {
    "version": "4.0.0",
    "nap": {
        "phone": "051-311-0141",
        "addressShort": "부산 사상구 강변대로 570, D동 7호",
        "hoursShort": "평일 08:30~18:00 / 토 08:30~16:00",
    },
    "typos": [
        {"wrong": "펜트리장", "right": "팬트리장"},
        {"wrong": "펜트리", "right": "팬트리"},
        {"wrong": "힘펠 휴젠트", "right": "힘펠 휴젠뜨"},
        {"wrong": "휴젠트", "right": "휴젠뜨"},
        {"wrong": "깜뽀르떼", "right": "깜포르테"},
        {"wrong": "캄포르떼", "right": "깜포르테"},
        {"wrong": "깜뽀르테", "right": "깜포르테"},
        {"wrong": "실링펜", "right": "실링팬"},
        {"wrong": "아메리칸스텐다드", "right": "아메리칸스탠다드"},
        {"wrong": "스텐다드", "right": "스탠다드"},
        {"wrong": "LG하우시스", "right": "LX하우시스"},
        {"wrong": "현대엘엔씨", "right": "현대L&C"},
        {"wrong": "명지아파트인테리", "right": "명지아파트인테리어", "matchRegex": r"명지아파트인테리(?!어)"},
        {"wrong": "포쉐린", "right": "포세린"},
        {"wrong": "리모댈링", "right": "리모델링"},
        {"wrong": "보닥필림", "right": "보닥필름"},
    ],
    "legacyShowroomPhrases": ["동래점 쇼룸", "동래점"],
    "youtube": {
        "maxHashtags": 5,
        "conversionUrl": YOUTUBE_CONVERSION_URL,
        "conversionFooterBlock": YOUTUBE_CONVERSION_FOOTER_BLOCK,
        "regionKeywords": [
            "부산", "사상", "강서", "명지", "사하", "해운대", "센텀", "수영", "광안",
            "동래", "부산진", "서면", "전포", "기장", "정관", "일광", "남구",
            "울산", "김해", "창원", "양산", "거제", "경남",
        ],
        "areaPattern": r"(?:\d+(?:\.\d+)?\s*(?:평|py|PY|㎡)|\d+평대|욕실|주방|거실|아이방|학생방|관공서|공공기관|상가|오피스|타운하우스|아파트|필름|창호)",
    },
}


def load_woojin_quality_rules(rules_path: Path = QUALITY_RULES_PATH) -> dict[str, Any]:
    """Load unified Woojin quality gate rules (`config/woojin_quality_rules.json`)."""
    if rules_path.exists():
        try:
            data = json.loads(rules_path.read_text(encoding="utf-8-sig"))
            if isinstance(data, dict):
                merged = dict(_DEFAULT_QUALITY_RULES)
                merged.update(data)
                return merged
        except Exception:
            pass
    return dict(_DEFAULT_QUALITY_RULES)


def normalize_woojin_text(
    text: str,
    *,
    rules: dict[str, Any] | None = None,
    strip_legacy_lines: bool = True,
) -> tuple[str, list[str], list[str]]:
    """
    Apply unified Woojin quality rules to text:
    1) Auto-correct all 7 standard spelling/brand typos
    2) Remove legacy Dongnae showroom mentions (`동래점 쇼룸` / `동래점`)
    Returns: (cleaned_text, typo_fixes, legacy_removed)
    """
    cfg = rules or load_woojin_quality_rules()
    typo_fixes: list[str] = []
    legacy_removed: list[str] = []

    raw = text or ""
    legacy_phrases = cfg.get("legacyShowroomPhrases") or ["동래점 쇼룸", "동래점"]

    if strip_legacy_lines and "\n" in raw:
        kept_lines: list[str] = []
        for ln in raw.splitlines():
            matched_lp = [lp for lp in legacy_phrases if lp in ln]
            if matched_lp:
                legacy_removed.extend(matched_lp)
                continue
            kept_lines.append(ln)
        cleaned = "\n".join(kept_lines)
    else:
        cleaned = raw
        for lp in legacy_phrases:
            if lp in cleaned:
                cleaned = cleaned.replace(lp, "")
                legacy_removed.append(lp)

    for item in cfg.get("typos", []):
        wrong = item.get("wrong", "")
        right = item.get("right", "")
        if not wrong or not right:
            continue
        pat = item.get("matchRegex") or re.escape(wrong)
        updated, cnt = re.subn(pat, right, cleaned)
        if cnt > 0:
            cleaned = updated
            typo_fixes.append(f"{wrong}→{right}")

    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    return cleaned, list(dict.fromkeys(typo_fixes)), list(dict.fromkeys(legacy_removed))


def extract_hashtags(text: str) -> list[str]:
    """Extract standalone hashtags only (never URL anchors like '...#reservation')."""
    return [f"#{m.group(1)}" for m in re.finditer(r"(?<!\S)#([가-힣a-zA-Z0-9_]+)", text or "")]


def ensure_youtube_conversion_footer(
    description: str,
    *,
    rules: dict[str, Any] | None = None,
    is_longform: bool = False,
) -> str:
    """
    Idempotently guarantee the Woojin conversion block for YouTube without duplicating it:
    - Shorts (`is_longform=False`): YouTube disables external URL clicks in Shorts descriptions,
      so guide viewers to the clickable [▶ 관련 동영상] (Related Video -> Longform) & profile link + NAP/phone.
    - Longform (`is_longform=True`): Include clickable `/estimate?utm_source=youtube&utm_medium=longform` URL + NAP/phone.
    """
    cfg = rules or load_woojin_quality_rules()
    yt_cfg = cfg.get("youtube") or {}
    nap_cfg = cfg.get("nap") or {}
    phone = nap_cfg.get("phone") or "051-311-0141"
    hours_short = nap_cfg.get("hoursShort") or "평일 08:30~18:00 / 토 08:30~16:00"

    eff_longform = bool(is_longform or "utm_medium=longform" in (description or ""))
    raw = (description or "").strip()

    if eff_longform:
        conv_url = yt_cfg.get("longformConversionUrl") or YOUTUBE_LONGFORM_CONVERSION_URL
        footer_block = yt_cfg.get("longformConversionFooterBlock") or YOUTUBE_LONGFORM_FOOTER_BLOCK
        has_link = (conv_url in raw) or ("woojin-total-housing.pages.dev/estimate" in raw) or ("utm_medium=longform" in raw)
        if has_link and phone in raw and hours_short in raw:
            return raw
    else:
        footer_block = yt_cfg.get("shortsConversionFooterBlock") or YOUTUBE_SHORTS_FOOTER_BLOCK
        # Strip legacy unclickable long Shorts UTM line so Shorts description stays clean
        raw = re.sub(
            r"https?://woojin-total-housing\.pages\.dev/\?utm_source=youtube&utm_medium=shorts#reservation\s*",
            "",
            raw,
        ).strip()
        if "관련 동영상" in raw and phone in raw and hours_short in raw:
            return raw

    # Insert conversion block cleanly above any trailing standalone hashtag line
    lines = raw.splitlines()
    tail_tags: list[str] = []
    while lines and re.fullmatch(r"(?:\s*#[가-힣a-zA-Z0-9_]+)+\s*", lines[-1]):
        tail_tags.insert(0, lines.pop().strip())
    body = "\n".join(lines).strip()
    parts = [p for p in (body, footer_block, "\n".join(tail_tags).strip()) if p]
    return "\n\n".join(parts)


def run_youtube_quality_gate(
    title: str,
    description: str,
    *,
    state: dict[str, Any] | None = None,
    slug: str = "",
    rules: dict[str, Any] | None = None,
    is_longform: bool = False,
) -> dict[str, Any]:
    """
    Unified Woojin Pre-Upload Quality Gate for YouTube Shorts/Longform:
    1) Auto-fix all 7 standard spelling/brand typos in title & description
    2) Strip legacy `동래점 쇼룸` mentions
    3) Enforce mandatory conversion block (UTM reservation URL, phone 051-311-0141, business hours)
    4) Warn if region or area/space keywords are missing from the core content
    5) Record quality gate pass audit entry into `state['audit_log']` when state is supplied
    """
    cfg = rules or load_woojin_quality_rules()
    yt_cfg = cfg.get("youtube") or {}

    clean_title, title_typos, title_legacy = normalize_woojin_text(
        title, rules=cfg, strip_legacy_lines=False
    )
    clean_desc_pre, desc_typos, desc_legacy = normalize_woojin_text(
        description, rules=cfg, strip_legacy_lines=True
    )

    # Check region/area presence on the actual video copy (before appending the Sassang showroom footer!)
    core_copy = f"{clean_title}\n{clean_desc_pre}"
    region_kws = yt_cfg.get("regionKeywords") or _DEFAULT_QUALITY_RULES["youtube"]["regionKeywords"]
    area_pat = yt_cfg.get("areaPattern") or _DEFAULT_QUALITY_RULES["youtube"]["areaPattern"]

    warnings: list[str] = []
    if not any(rk in core_copy for rk in region_kws):
        warnings.append("지역 키워드 누락 (예: 부산·명지·사상·해운대·기장·울산·김해·창원)")
    if not re.search(area_pat, core_copy):
        warnings.append("평형/공간 키워드 누락 (예: 34평·욕실·주방·거실·관공서·필름)")

    final_desc = ensure_youtube_conversion_footer(clean_desc_pre, rules=cfg, is_longform=is_longform)
    typo_fixes = list(dict.fromkeys(title_typos + desc_typos))
    legacy_removed = list(dict.fromkeys(title_legacy + desc_legacy))

    summary = (
        f"slug={slug or '-'} typos_fixed={len(typo_fixes)} "
        f"legacy_removed={len(legacy_removed)} warnings={len(warnings)}"
    )
    if state is not None:
        _append_audit(state, "youtube", "quality_gate_pass", summary)

    return {
        "ok": True,
        "title": clean_title[:98],
        "description": final_desc,
        "typo_fixes": typo_fixes,
        "legacy_removed": legacy_removed,
        "warnings": warnings,
        "summary": summary,
    }


def enforce_hashtag_hygiene(
    text: str,
    *,
    platform: str = "instagram",
    max_tags: int = 5,
    require_shorts_tag: bool = False,
) -> tuple[str, list[str]]:
    """
    Enforce <= 5 hashtags (3~5 target), deduplicate, and ensure clean caption text
    without exceeding the hard 5-hashtag cap or corrupting URL #fragments (e.g. #reservation).
    """
    seen: set[str] = set()
    kept: list[str] = []
    raw_tags = extract_hashtags(text)
    if require_shorts_tag:
        kept.append("#shorts")
        seen.add("#shorts")
    for t in raw_tags:
        low = t.lower()
        if low in seen:
            continue
        if len(kept) >= max_tags:
            break
        seen.add(low)
        kept.append(t)

    # Strip standalone hashtags only (never URL anchors like ?utm_medium=shorts#reservation)
    body_no_tags = re.sub(r"(?:(?<=\s)|^)(?:#[가-힣a-zA-Z0-9_]+)(?=\s|$)", "", text or "")
    body_no_tags = re.sub(r"[ \t]+\n", "\n", body_no_tags).strip()
    body_no_tags = re.sub(r"\n{3,}", "\n\n", body_no_tags)
    tag_line = " ".join(kept)
    cleaned = f"{body_no_tags}\n\n{tag_line}".strip() if tag_line else body_no_tags
    return cleaned, kept


def check_caption_variation_and_ymyl(
    caption: str,
    hashtags: list[str],
    recent_captions: list[str],
    recent_hashtag_sets: list[list[str]],
    *,
    platform: str = "instagram",
    is_ai_persona: bool = False,
) -> None:
    """Validate 125-char hook, <=5 hashtags, no exact copy-paste repetition, and no YMYL AI persona."""
    if len(hashtags) > 5:
        raise SafetyBlockError(f"[{platform} 해시태그 상한 초과] {len(hashtags)}개 감지 (최대 5개 허용)")

    if platform == "instagram":
        first_125 = re.sub(r"\s+", " ", (caption or "").strip())[:125]
        if len(first_125) < 15:
            raise SafetyBlockError("[Instagram 캡션 위생 위반] 초반 125자 내 핵심 설명·키워드 부족")

    norm_cap = re.sub(r"\s+", " ", (caption or "").strip())[:200]
    for prev in recent_captions[-10:]:
        if norm_cap and norm_cap == re.sub(r"\s+", " ", prev.strip())[:200]:
            raise SafetyBlockError(f"[{platform} 중복 캡션 차단] 직전 게시물과 동일한 캡션 복붙 감지")

    cur_set = set(h.lower() for h in hashtags)
    if len(cur_set) >= 3:
        for prev_list in recent_hashtag_sets[-5:]:
            if set(prev_list) == cur_set:
                raise SafetyBlockError(f"[{platform} 중복 해시태그 차단] 직전 게시물과 100% 동일한 해시태그 조합 감지")

    low_all = (caption or "").lower()
    for wm in WATERMARK_FORBIDDEN_TOKENS:
        if wm in low_all:
            raise SafetyBlockError(f"[{platform} 워터마크/타사 언급 차단] 금지어 감지: {wm}")

    if is_ai_persona:
        for kw in YMYL_AI_BLOCK_KEYWORDS:
            if kw in caption:
                raise SafetyBlockError(f"[YMYL AI 페르소나 차단] 건강·법률·금융·정치 민감 키워드 감지: {kw}")


def inspect_video_media_safety(
    video_path: Path,
    *,
    platform: str = "youtube",
    has_copyrighted_music: bool = False,
    ffmpeg_exe: str | None = None,
) -> dict[str, Any]:
    """
    Pre-upload media verification gate:
    - Checks duration (IG <= 60s preferred / < 180s hard; YT copyrighted music < 60s)
    - Blocks muted / silent videos (checks audio stream & mean_volume > -55 dB)
    - For Instagram: samples middle frame to detect & block black letterbox bars!
    - Checks filename for third-party watermark indicators (TikTok/CapCut).
    """
    if not video_path.exists():
        raise SafetyBlockError(f"영상 파일이 존재하지 않습니다: {video_path}")

    low_name = video_path.name.lower()
    for wm in WATERMARK_FORBIDDEN_TOKENS:
        if wm in low_name:
            raise SafetyBlockError(f"[타사 워터마크 파일 차단] 파일명에 금지 토큰({wm}) 포함")

    if not ffmpeg_exe:
        try:
            from media_utils import get_ffmpeg_exe
            ffmpeg_exe = get_ffmpeg_exe()
        except Exception:
            ffmpeg_exe = "ffmpeg"

    # Probe duration + audio stream + mean volume in 1 FFmpeg pass
    r = subprocess.run(
        [ffmpeg_exe, "-hide_banner", "-i", str(video_path), "-af", "volumedetect", "-vn", "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30,
    )
    stderr = r.stderr
    m_dur = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", stderr)
    dur_sec = (int(m_dur.group(1)) * 3600 + int(m_dur.group(2)) * 60 + float(m_dur.group(3))) if m_dur else 0.0
    has_audio = bool(re.search(r"Stream #\d+:\d+.*Audio:", stderr))
    m_vol = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", stderr)
    mean_db = float(m_vol.group(1)) if m_vol else -99.0

    if not has_audio or mean_db < -55.0:
        raise SafetyBlockError(f"[음소거 영상 차단] 오디오 없음 또는 무음(has_audio={has_audio}, mean_volume={mean_db}dB)")

    if platform == "youtube" and has_copyrighted_music and dur_sec >= 60.0:
        raise SafetyBlockError(f"[저작권 음원 쇼츠 길이 위반] {dur_sec:.1f}초 (저작권 음원 포함 시 60초 미만 필수)")

    letterbox_detected = False
    if platform == "instagram":
        if dur_sec > 60.0:
            raise SafetyBlockError(f"[Instagram 릴스 길이 제한 위반] {dur_sec:.1f}초 (자동화 릴스는 60초 이하 필수)")
        # Sample middle frame to detect black letterbox bars (top 8% & bottom 8% near-pure black)
        try:
            from PIL import Image
            with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tf:
                tmp_jpg = Path(tf.name)
            try:
                seek_t = max(0.5, dur_sec * 0.5)
                subprocess.run(
                    [ffmpeg_exe, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{seek_t:.2f}", "-i", str(video_path), "-vframes", "1", str(tmp_jpg)],
                    check=True, timeout=15,
                )
                with Image.open(tmp_jpg) as im:
                    gray = im.convert("L")
                    w, h = gray.size
                    band = max(8, int(h * 0.08))
                    top_crop = gray.crop((0, 0, w, band))
                    bot_crop = gray.crop((0, h - band, w, h))
                    top_px = list(top_crop.get_flattened_data() if hasattr(top_crop, "get_flattened_data") else top_crop.getdata())
                    bot_px = list(bot_crop.get_flattened_data() if hasattr(bot_crop, "get_flattened_data") else bot_crop.getdata())
                    top_mean = sum(top_px) / max(1, len(top_px))
                    bot_mean = sum(bot_px) / max(1, len(bot_px))
                    if top_mean < 12.0 and bot_mean < 12.0:
                        letterbox_detected = True
            finally:
                tmp_jpg.unlink(missing_ok=True)
        except Exception:
            pass
        if letterbox_detected:
            raise SafetyBlockError("[Instagram 검은 레터박스 차단] 상하단 검은 레터박스 영상은 인스타 추천 노출 저하로 자동 차단됨")

    return {"duration_sec": round(dur_sec, 2), "has_audio": has_audio, "mean_db": mean_db, "letterbox": letterbox_detected}


# ---------------------------------------------------------------------------
# 4. API Error Circuit Breakers & Performance Early Warning (Rule Section 4)
# ---------------------------------------------------------------------------
def handle_youtube_api_error(
    state: dict[str, Any],
    *,
    http_status: int,
    reason: str,
    message: str = "",
    now_utc: dt.datetime | None = None,
) -> dict[str, Any]:
    """Classify YouTube Data API v3 errors and update Circuit Breaker state immediately."""
    now = now_utc or _now_utc()
    yt = state["youtube"]
    r_low = (reason or "").lower()
    m_low = (message or "").lower()

    if any(k in r_low or k in m_low for k in ("channelsuspended", "authenticateduseraccountsuspended", "spam")):
        yt["status"] = "kill_switch"
        yt["paused_until_utc"] = None
        yt["pause_reason"] = f"HTTP {http_status} {reason}: 영구 Kill Switch (수동 확인 전 재개 금지)"
        _append_audit(state, "youtube", "kill_switch", yt["pause_reason"])
        return {"action": "kill_switch", "retryable": False, "reason": yt["pause_reason"]}

    if http_status == 403 and "quotaexceeded" in r_low:
        until = next_pt_midnight_utc(now)
        yt["status"] = "paused_until"
        yt["paused_until_utc"] = _iso(until)
        yt["pause_reason"] = f"403 quotaExceeded -> 다음 PT 자정({_iso(until)})까지 전면 일시정지"
        _append_audit(state, "youtube", "pause_quota", yt["pause_reason"])
        return {"action": "pause_until_pt_midnight", "retryable": False, "paused_until_utc": _iso(until)}

    if http_status == 400 and "uploadlimitexceeded" in r_low:
        until = now + dt.timedelta(hours=24)
        yt["status"] = "paused_until"
        yt["paused_until_utc"] = _iso(until)
        yt["pause_reason"] = f"400 uploadLimitExceeded -> 24시간({_iso(until)}) 일시정지"
        _append_audit(state, "youtube", "pause_24h", yt["pause_reason"])
        return {"action": "pause_24h", "retryable": False, "paused_until_utc": _iso(until)}

    if http_status == 403 and "ratelimitexceeded" in r_low:
        _append_audit(state, "youtube", "rate_limit_backoff", f"403 rateLimitExceeded: {message[:120]}")
        return {"action": "backoff_jitter_reduce_concurrency", "retryable": True}

    _append_audit(state, "youtube", "api_error", f"HTTP {http_status} {reason}: {message[:120]}")
    return {"action": "stop_and_report", "retryable": False}


def handle_instagram_api_error(
    state: dict[str, Any],
    *,
    code: int,
    subcode: int | None = None,
    message: str = "",
    now_utc: dt.datetime | None = None,
) -> dict[str, Any]:
    """Classify Instagram Graph API errors and update Circuit Breaker state immediately."""
    now = now_utc or _now_utc()
    ig = state["instagram"]

    # 9007 / 2207027: Container still processing -> NOT a pause trigger; poll FINISHED!
    if code == 9007 or subcode == 2207027:
        return {"action": "poll_container_finished", "retryable": True, "poll_interval_sec": 60, "max_wait_sec": 300}

    # 25 / 2207050: Account restriction / checkpoint -> Permanent Kill Switch
    if code == 25 or subcode == 2207050:
        ig["status"] = "kill_switch"
        ig["paused_until_utc"] = None
        ig["pause_reason"] = f"code={code}/subcode={subcode} 계정 제한·체크포인트 -> 영구 Kill Switch (앱 직접 로그인 해결 필요)"
        _append_audit(state, "instagram", "kill_switch", ig["pause_reason"])
        return {"action": "kill_switch", "retryable": False, "reason": ig["pause_reason"]}

    # 4 / 2207051: Spam suspicion restriction -> 48~72h hard pause + 7~14d 25% gradual recovery
    if code == 4 or subcode == 2207051:
        pause_until = now + dt.timedelta(hours=60)  # 48~72h midpoint (60h hard pause)
        recovery_until = pause_until + dt.timedelta(days=10)  # 7~14d gradual recovery at 25%
        ig["status"] = "paused_until"
        ig["paused_until_utc"] = _iso(pause_until)
        ig["recovery_until_utc"] = _iso(recovery_until)
        ig["recovery_cap_ratio"] = 0.25
        ig["pause_reason"] = f"code={code}/subcode={subcode} 스팸 의심 제한 -> 60시간 하드 정지 후 10일간 25% 점진 복구"
        _append_audit(state, "instagram", "pause_spam_60h", ig["pause_reason"])
        return {
            "action": "hard_pause_48_72h_then_25pct",
            "retryable": False,
            "paused_until_utc": _iso(pause_until),
            "recovery_until_utc": _iso(recovery_until),
        }

    # 9 / 2207042: Rolling 24h limit exceeded -> pause until oldest publish expires
    if code == 9 or subcode == 2207042:
        stamps = [t for t in (_parse_iso(s) for s in ig.get("publish_timestamps_utc", [])) if t is not None and (now - t) < dt.timedelta(hours=24)]
        until = (min(stamps) + dt.timedelta(hours=24, minutes=10)) if stamps else (now + dt.timedelta(hours=6))
        ig["status"] = "paused_until"
        ig["paused_until_utc"] = _iso(until)
        ig["pause_reason"] = f"code={code}/subcode={subcode} 롤링 24h 한도 초과 -> {_iso(until)}까지 정지"
        _append_audit(state, "instagram", "pause_rolling_limit", ig["pause_reason"])
        return {"action": "pause_until_oldest_expires", "retryable": False, "paused_until_utc": _iso(until)}

    _append_audit(state, "instagram", "api_error", f"code={code}/subcode={subcode}: {message[:120]}")
    return {"action": "stop_and_report", "retryable": False}


def evaluate_youtube_early_warning(
    state: dict[str, Any],
    recent_video_metrics: list[dict[str, Any]],
    now_utc: dt.datetime | None = None,
) -> dict[str, Any]:
    """
    Performance-based early warning (Rule Section 4):
    If 2+ consecutive videos older than 48h have 0 Shorts feed impressions (or 0 engaged views),
    automatically pause YouTube auto-publishing and raise an alert.
    """
    now = now_utc or _now_utc()
    mature = []
    for m in recent_video_metrics:
        pub = _parse_iso(m.get("published_at_utc"))
        if pub and (now - pub) >= dt.timedelta(hours=48):
            mature.append((pub, m))
    mature.sort(key=lambda x: x[0], reverse=True)

    consec_zero = 0
    for _pub, m in mature:
        feed_imp = int(m.get("shorts_feed_impressions", m.get("engaged_views", 0)) or 0)
        if feed_imp <= 0:
            consec_zero += 1
        else:
            break

    yt = state["youtube"]
    yt["consecutive_zero_feed_impressions"] = consec_zero
    if consec_zero >= 2:
        until = now + dt.timedelta(hours=48)
        yt["status"] = "paused_until"
        yt["paused_until_utc"] = _iso(until)
        yt["pause_reason"] = f"[성과 조기 경보] 48시간 경과 쇼츠 피드 노출 0건 {consec_zero}회 연속 -> 자동 발행 일시정지"
        _append_audit(state, "youtube", "early_warning_pause", yt["pause_reason"])
        return {"triggered": True, "consecutive_zero": consec_zero, "reason": yt["pause_reason"]}
    return {"triggered": False, "consecutive_zero": consec_zero}


def trigger_instagram_reach_warning(state: dict[str, Any], reason: str, now_utc: dt.datetime | None = None) -> None:
    """Pause Instagram immediately on non-follower reach drop or Account Status recommendation warning."""
    now = now_utc or _now_utc()
    ig = state["instagram"]
    ig["status"] = "paused_until"
    ig["paused_until_utc"] = _iso(now + dt.timedelta(hours=72))
    ig["pause_reason"] = f"[Instagram 성과/계정 상태 조기 경보] {reason}"
    _append_audit(state, "instagram", "early_warning_pause", ig["pause_reason"])


# ---------------------------------------------------------------------------
# 5. Unified Cross-Source Duplicate Upload Guard (Auto + Manual + Control Center)
# ---------------------------------------------------------------------------
_GENERIC_SITE_STOPWORDS = {
    "부산", "부산광역시", "경남", "경상남도", "울산", "울산광역시", "양산", "김해", "창원", "창원시", "거제",
    "사상", "사상구", "사하", "사하구", "해운대", "해운대구", "기장", "기장군", "동래", "동래구", "북구", "남구",
    "수영", "수영구", "연제", "연제구", "금정", "금정구", "강서", "강서구", "부산진", "부산진구", "진구", "중구", "서구", "동구", "영도", "영도구",
    "성산구", "의창구", "진해구", "울주군", "정관읍", "명지동",
    "아파트", "주택", "빌라", "타운하우스", "오피스텔", "상가", "매장", "사무실", "관공서",
    "인테리어", "리모델링", "시공", "사례", "현장", "부분", "전체", "전면", "구축", "신축", "거주중", "거주", "입주",
    "주방", "욕실", "거실", "현관", "안방", "아이방", "방", "베란다", "창호", "필름", "도배", "장판", "마루", "타일",
    "가구", "맞춤", "맞춤가구", "붙박이장", "책장", "싱크대", "중문", "조명", "수리", "교체", "리폼",
    "우진", "우진토탈하우징", "우진인테리어", "우진인테리어디자인", "우진디자인", "인실반", "인테리어실무반",
    "현대", "리바트", "현대리바트", "더룸", "엘엑스", "보닥", "보닥필름", "브랜드", "정품", "하이엔드", "미니멀",
    "우드", "화이트", "톤", "그레이지", "얼씨그레이지", "실용적인", "모던", "감성", "정석", "완성", "변신",
    "호텔식", "600각", "포세린", "베이지", "매립", "타일선반", "간접조명", "무몰딩", "히든도어", "라인조명",
    "터닝도어", "안전손잡이", "시뮬레이션", "준불연", "보닥월", "회의실", "2개소", "3연동", "단열", "실링팬",
    "팬트리", "드레스룸", "북카페", "서재", "확장", "올수리", "컬러", "포인트", "디테일", "스튜디오", "블랙",
    "올블랙", "노랑", "그레이", "아이보리", "월넛", "오크", "매트", "슬림", "초슬림", "아치형", "루바",
    "템바보드", "실크", "강마루", "원목마루", "데코타일", "디아망", "휴젠뜨", "깜포르테", "아메리칸스탠다드",
    "리바트키친", "더룸", "풀월", "반매립", "무문선", "무걸레받이", "마이너스", "환경개선", "공공기관", "관공서",
    "shorts", "short", "before", "after", "vlog", "reel", "reels",
    "1차", "2차", "3차", "4차", "5차", "1단지", "2단지", "3단지", "4단지",
}

_DISTRICTS = (
    "강서", "명지", "사하", "장림", "사상", "엄궁", "주례", "덕포", "괘법", "모라", "학장",
    "해운대", "좌동", "재송", "우동", "반여", "수영", "광안", "민락", "동래", "명륜", "사직", "온천", "안락",
    "부산진", "서면", "부암", "개금", "당감", "북구", "화명", "덕천", "구포", "만덕",
    "남구", "대연", "용호", "문현", "기장", "정관", "일광", "연제", "거제", "연산", "금정", "구서", "장전", "부곡",
    "울산", "다운", "창원", "성산", "김해", "율하", "장유", "양산", "물금",
)

# Extra site aliases for known complexes whose short/colloquial names appear in YouTube titles/descriptions
_SITE_ALIAS_MAP: dict[str, list[str]] = {
    "busan-saha-jangrim-gqvill-23py-remodeling": ["장림신세대지큐빌", "장림지큐빌", "지큐빌", "장림동 24평", "24년된 부모님", "24년 차 부모님"],
    "busan-sasang-eomgung-daelim-32py-remodeling": ["엄궁대림", "엄궁대림아파트", "엄궁 대림"],
    "changwon-previllage-custom-furniture": ["창원 프리빌리지", "프리빌리지", "프리빌리지 1차", "창원 33평 거실 서재"],
    "gijang-jeonggwan-pastella-bathroom-remodeling": ["정관파스텔라", "정관 파스텔라", "파스텔라", "3층 노랑", "2층 올블랙"],
    "haeundae-jwadong-sk-view-24py-remodeling": ["좌동 sk뷰", "좌동sk뷰", "해운대 좌동 sk"],
    "ulsan-daun2-umirin-34py-interior": ["울산 다운2", "다운2 우미린", "우미린 어반하이츠"],
    "dongnae-myeongryun-ipark-25py-remodeling": ["명륜2차아이파크", "명륜 2차 아이파크", "명륜아이파크"],
}

_PROJECT_CATALOG_CACHE: dict[str, tuple[float, dict[str, dict[str, Any]]]] = {}


def compute_file_sha256(video_path: Path | None) -> str:
    """Compute SHA-256 hex digest of a media file in streaming 1MB chunks."""
    if not video_path:
        return ""
    try:
        p = Path(video_path)
        if not p.is_file():
            return ""
        h = hashlib.sha256()
        with p.open("rb") as f:
            while True:
                chunk = f.read(1024 * 1024)
                if not chunk:
                    break
                h.update(chunk)
        return h.hexdigest()
    except Exception:
        return ""


def _parse_any_date_to_utc(raw: str | None) -> dt.datetime | None:
    if not raw:
        return None
    s = str(raw).strip()
    if not s:
        return None
    parsed = _parse_iso(s)
    if parsed is not None:
        return parsed.astimezone(dt.timezone.utc) if parsed.tzinfo else parsed.replace(tzinfo=KST).astimezone(dt.timezone.utc)
    m = re.search(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?:[ T](\d{1,2}):(\d{2}))?", s)
    if m:
        try:
            y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
            hh = int(m.group(4) or 12)
            mm = int(m.group(5) or 0)
            return dt.datetime(y, mo, d, hh, mm, tzinfo=KST).astimezone(dt.timezone.utc)
        except Exception:
            return None
    return None


def _normalize_title_tokens(text: str) -> set[str]:
    """Extract distinctive Korean/alphanumeric tokens for duplicate title similarity checks."""
    s = (text or "").lower()
    s = re.sub(r"https?://\S+", " ", s)
    s = re.sub(r"#[가-힣a-z0-9_]+", " ", s)
    s = re.sub(r"[^가-힣a-z0-9\s]", " ", s)
    toks = set()
    for raw in s.split():
        t = raw.strip()
        if len(t) < 2 or t in _GENERIC_SITE_STOPWORDS:
            continue
        # Normalize Korean particles at tail for common nouns (e.g., 창호랑 -> 창호, 주방과 -> 주방)
        t_clean = re.sub(r"(?:이랑|랑|으로|로|에서|에게|에는|으로|까지|부터|보다|처럼|만|은|는|이|가|을|를|의|와|과|도)$", "", t)
        cand = t_clean if len(t_clean) >= 2 else t
        if cand not in _GENERIC_SITE_STOPWORDS:
            toks.add(cand)
    return toks


def _extract_project_tokens_from_frontmatter(slug: str, title: str, location: str, area: str) -> dict[str, Any]:
    """Extract high-specificity complex tokens, district tokens, and pyeong for a project."""
    raw_all = f"{title} {location} {area}"
    m_py = re.search(r"(\d+(?:\.\d+)?)\s*평", raw_all)
    pyeong = m_py.group(1) if m_py else ""

    districts = [d for d in _DISTRICTS if d in raw_all]

    # Strong complex/facility tokens: prefer the site-name clause after comma (", <단지/기관명>") when present
    site_clause = title.rsplit(",", 1)[-1].strip() if "," in (title or "") else (title or "")
    title_clean = re.sub(r"[^가-힣a-zA-Z0-9\s]", " ", site_clause)
    strong_tokens: list[str] = []
    for raw in title_clean.split():
        low = raw.lower().strip()
        if len(low) < 2 or low in _GENERIC_SITE_STOPWORDS:
            continue
        if re.fullmatch(r"\d+평형?|\d+㎡|\d+년차?|\d+호|\d+층|\d+개소", low):
            continue
        # Strip trailing 아파트/빌라/타운하우스 to get bare complex root (e.g. 엄궁대림아파트 -> 엄궁대림)
        root = re.sub(r"(?:아파트|빌라|타운하우스|오피스텔|주택)$", "", low)
        if len(root) >= 3 and root not in _GENERIC_SITE_STOPWORDS:
            strong_tokens.append(root)
        elif len(low) >= 3 and low not in _GENERIC_SITE_STOPWORDS:
            strong_tokens.append(low)

    # Also add explicit known aliases
    aliases = [a.lower() for a in _SITE_ALIAS_MAP.get(slug, [])]
    strong_tokens = list(dict.fromkeys(strong_tokens))

    # Extract distinctive slug tokens (length >= 5 non-generic English complex/facility names)
    en_stop = {
        "busan", "ulsan", "changwon", "gimhae", "yangsan", "gijang", "sasang", "saha",
        "haeundae", "dongnae", "bukgu", "namgu", "suyeong", "yeonje", "geumjeong", "gangseo", "busanjin",
        "remodeling", "interior", "bathroom", "kitchen", "living", "custom", "furniture",
        "office", "public", "commercial", "apartment", "house", "villa", "store", "shop", "partial",
        "conference", "room", "floor", "wall", "door", "tile", "film", "wood", "white", "black",
        "modern", "hotel", "minimal", "cafe", "school", "center", "hall", "bank", "clinic", "hospital",
        "studio", "tour", "view", "park", "city", "town", "hill", "river", "ocean", "beach",
        "space", "design", "work", "works", "project", "projects", "home", "homes", "full", "kids",
        "lounge", "bakery", "salon", "academy", "church", "library", "welfare", "building", "window",
    }
    slug_en = [
        part for part in slug.lower().split("-")
        if len(part) >= 5 and part not in en_stop and not re.fullmatch(r"\d+py", part)
    ]

    return {
        "slug": slug,
        "title": title,
        "location": location,
        "area": area,
        "pyeong": pyeong,
        "districts": list(dict.fromkeys(districts)),
        "strong_tokens": strong_tokens,
        "aliases": aliases,
        "slug_en": slug_en,
    }


def _load_project_catalog(projects_dir: Path = DEFAULT_PROJECTS_MD_DIR) -> dict[str, dict[str, Any]]:
    key = str(projects_dir.resolve()) if projects_dir.exists() else str(projects_dir)
    now_ts = dt.datetime.now().timestamp()
    cached = _PROJECT_CATALOG_CACHE.get(key)
    if cached and (now_ts - cached[0]) < 60.0:
        return cached[1]

    catalog: dict[str, dict[str, Any]] = {}
    if projects_dir.exists():
        for md in sorted(projects_dir.glob("*.md")):
            try:
                raw = md.read_text(encoding="utf-8", errors="replace")
                m = re.match(r"^---\s*\n([\s\S]*?)\n---", raw)
                fm = m.group(1) if m else ""
                def _fm_val(field: str) -> str:
                    mf = re.search(rf"^{field}:\s*['\"]?(.+?)['\"]?\s*$", fm, re.MULTILINE)
                    return mf.group(1).strip() if mf else ""
                slug = md.stem
                catalog[slug] = _extract_project_tokens_from_frontmatter(
                    slug=slug,
                    title=_fm_val("title") or slug,
                    location=_fm_val("location"),
                    area=_fm_val("area"),
                )
            except Exception:
                continue
    _PROJECT_CATALOG_CACHE[key] = (now_ts, catalog)
    return catalog


def _match_text_to_project_slug(text: str, catalog: dict[str, dict[str, Any]]) -> str:
    """Match a YouTube/Instagram title+caption to the single best homepage project slug (or '')."""
    if not text or not catalog:
        return ""
    low = text.lower()
    compact = re.sub(r"\s+", "", low)

    best_slug = ""
    best_score = 0.0

    for slug, info in catalog.items():
        # 1) Direct slug mention
        if slug.lower() in low:
            return slug

        score = 0.0
        # 2) Explicit known alias match (highest precision)
        for alias in info.get("aliases", []):
            if alias in low or re.sub(r"\s+", "", alias) in compact:
                score += 10.0

        # 3) Strong Korean complex/facility tokens
        matched_strong: list[str] = []
        for tok in info.get("strong_tokens", []):
            tok_c = re.sub(r"\s+", "", tok)
            if tok in low or (len(tok_c) >= 3 and tok_c in compact):
                matched_strong.append(tok)
        if matched_strong:
            max_len = max(len(t) for t in matched_strong)
            # Require either a distinctive >=4-char complex name OR 2+ strong tokens OR (>=3-char token + district/pyeong)
            dist_hit = any(d in low for d in info.get("districts", []))
            py = info.get("pyeong") or ""
            py_hit = bool(py and re.search(rf"(?<!\d){re.escape(py)}\s*평", low))
            if max_len >= 4:
                score += sum(4.0 if len(t) >= 4 else 2.0 for t in matched_strong)
                if dist_hit:
                    score += 1.5
                if py_hit:
                    score += 1.5
            elif len(matched_strong) >= 2:
                score += 5.0 + (1.5 if dist_hit else 0.0) + (1.5 if py_hit else 0.0)
            elif dist_hit and py_hit:
                score += 5.5

        # 4) Distinctive English slug token (word-boundary match, e.g. gqvill, previllage, pastella, umirin)
        for en in info.get("slug_en", []):
            if re.search(rf"(?<![a-z0-9]){re.escape(en)}(?![a-z0-9])", low):
                score += 6.0

        if score >= 5.0 and score > best_score:
            best_score = score
            best_slug = slug

    return best_slug


def infer_project_slug(
    *,
    slug: str = "",
    video_path: Path | None = None,
    title: str = "",
    description: str = "",
    projects_dir: Path = DEFAULT_PROJECTS_MD_DIR,
) -> str:
    """Infer canonical homepage project slug from explicit slug, file/folder path, or title+description."""
    catalog = _load_project_catalog(projects_dir)
    s_clean = (slug or "").strip()
    if s_clean:
        if s_clean in catalog:
            return s_clean
        # Handle folder-style slug like "<slug>_insilvan_vlog"
        for k in sorted(catalog.keys(), key=len, reverse=True):
            if s_clean == k or s_clean.startswith(k + "_") or s_clean.startswith(k + "-"):
                return k

    if video_path:
        p = Path(video_path)
        haystack = f"{p.parent.name} {p.stem}".lower()
        for k in sorted(catalog.keys(), key=len, reverse=True):
            if k.lower() in haystack:
                return k

    matched = _match_text_to_project_slug(f"{title}\n{description}", catalog)
    if matched:
        return matched
    return s_clean


def record_deleted_video_ids(
    video_ids: list[str],
    *,
    state_path: Path = DEFAULT_STATE_PATH,
) -> None:
    """Record explicitly deleted video IDs so stale local DB snapshots do not trigger false duplicates."""
    st = load_safety_state(state_path)
    cur = list(st.get("deleted_video_ids") or [])
    for vid in video_ids:
        v = str(vid or "").strip()
        if v and v not in cur:
            cur.append(v)
    st["deleted_video_ids"] = cur[-200:]
    # Also prune deleted IDs from uploaded_registry
    del_set = set(st["deleted_video_ids"])
    st["uploaded_registry"] = [
        item for item in (st.get("uploaded_registry") or [])
        if str(item.get("video_id") or "") not in del_set
    ]
    _append_audit(st, "youtube", "deleted_duplicate_cleanup", f"deleted={','.join(video_ids)}")
    save_safety_state(st, state_path)


def _collect_existing_uploads(
    platform: str,
    *,
    state: dict[str, Any] | None = None,
    state_path: Path = DEFAULT_STATE_PATH,
    db_path: Path = DEFAULT_STUDIO_DB_PATH,
    yt_queue_path: Path = DEFAULT_YT_QUEUE_PATH,
    ig_queue_path: Path = DEFAULT_IG_QUEUE_PATH,
    produced_path: Path = DEFAULT_PRODUCED_HISTORY_PATH,
    stats_history_path: Path = DEFAULT_YT_STATS_HISTORY_PATH,
    projects_dir: Path = DEFAULT_PROJECTS_MD_DIR,
    exclude_queue_id: str = "",
) -> list[dict[str, Any]]:
    """Aggregate all live, scheduled, queued, and registered uploads for `platform` across all SSOT sources."""
    plat = (platform or "youtube").strip().lower()
    st = state if state is not None else load_safety_state(state_path)
    deleted_ids = set(str(x) for x in (st.get("deleted_video_ids") or []) if x)
    catalog = _load_project_catalog(projects_dir)

    records: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str]] = set()

    def _add(rec: dict[str, Any]) -> None:
        vid = str(rec.get("video_id") or "").strip()
        if vid and vid in deleted_ids:
            return
        dedup_k = (rec.get("source", ""), vid or rec.get("queue_id") or rec.get("video_path") or rec.get("title", "")[:60])
        if dedup_k in seen_keys:
            return
        seen_keys.add(dedup_k)
        # Auto-infer slug if missing
        if not rec.get("slug"):
            rec["slug"] = infer_project_slug(
                video_path=Path(rec["video_path"]) if rec.get("video_path") else None,
                title=rec.get("title", ""),
                description=rec.get("description", ""),
                projects_dir=projects_dir,
            )
        records.append(rec)

    # 1) Control Center SQLite (`studio.db` -> `sns_contents`) — live channel ground truth!
    if db_path and Path(db_path).exists():
        try:
            con = sqlite3.connect(f"file:{Path(db_path)}?mode=ro", uri=True, timeout=3.0)
            try:
                plat_db = "YOUTUBE" if plat == "youtube" else "INSTAGRAM"
                rows = con.execute(
                    "SELECT content_id, title, caption, permalink, published_at FROM sns_contents WHERE UPPER(platform) = ?",
                    (plat_db,),
                ).fetchall()
                for cid, title, caption, permalink, pub_at in rows:
                    cid_s = str(cid or "").strip()
                    if cid_s in deleted_ids:
                        continue
                    _add({
                        "source": "studio_db",
                        "platform": plat,
                        "video_id": cid_s,
                        "title": str(title or ""),
                        "description": str(caption or ""),
                        "url": str(permalink or (f"https://www.youtube.com/shorts/{cid_s}" if plat == "youtube" and cid_s else "")),
                        "date": str(pub_at or ""),
                        "status": "published",
                        "slug": _match_text_to_project_slug(f"{title or ''}\n{caption or ''}", catalog),
                    })
            finally:
                con.close()
        except Exception:
            pass

    # 2) Safety state `uploaded_registry` (catches brand-new / scheduled-private uploads before DB sync + SHA-256 hashes)
    for item in (st.get("uploaded_registry") or []):
        if not isinstance(item, dict) or (item.get("platform") or "").lower() != plat:
            continue
        vid = str(item.get("video_id") or "").strip()
        if vid and vid in deleted_ids:
            continue
        _add({
            "source": "safety_registry",
            "platform": plat,
            "video_id": vid,
            "slug": str(item.get("slug") or ""),
            "title": str(item.get("title") or ""),
            "file_name": str(item.get("file_name") or ""),
            "video_sha256": str(item.get("video_sha256") or ""),
            "date": str(item.get("uploaded_at_utc") or item.get("publish_at_utc") or ""),
            "url": f"https://www.youtube.com/shorts/{vid}" if (plat == "youtube" and vid) else "",
            "status": "scheduled_or_published",
        })

    # 3) Safety state `cross_platform_slugs` (backward compat for earlier uploads without registry entry)
    ts_key = "youtube_utc" if plat == "youtube" else "instagram_utc"
    for slug_k, info in (st.get("cross_platform_slugs") or {}).items():
        if isinstance(info, dict) and info.get(ts_key):
            # Only add if slug_k looks like a real project slug in catalog (or explicit non-empty)
            if slug_k in catalog:
                _add({
                    "source": "safety_slugs",
                    "platform": plat,
                    "slug": slug_k,
                    "title": catalog[slug_k].get("title", slug_k),
                    "date": str(info.get(ts_key) or ""),
                    "status": "uploaded",
                })

    # 4) Pending / Done Upload Queues (`yt_upload_queue.json` or `ig_publish_queue.json`)
    inactive_queue_ids: set[str] = set()
    q_path = yt_queue_path if plat == "youtube" else ig_queue_path
    if q_path and Path(q_path).exists():
        try:
            q_raw = json.loads(Path(q_path).read_text(encoding="utf-8-sig"))
            q_items = q_raw if isinstance(q_raw, list) else []
            for qit in q_items:
                if not isinstance(qit, dict):
                    continue
                qid = str(qit.get("id") or "")
                q_st = str(qit.get("status") or "").lower()
                if q_st in ("blocked_duplicate", "deleted_duplicate", "cancelled", "failed"):
                    if qid:
                        inactive_queue_ids.add(qid)
                    continue
                if exclude_queue_id and qid == exclude_queue_id:
                    continue
                if q_st not in ("pending", "queued", "done", "published"):
                    continue
                vid = str(qit.get("video_id") or "").strip()
                if vid and vid in deleted_ids:
                    continue
                _add({
                    "source": "yt_queue" if plat == "youtube" else "ig_queue",
                    "platform": plat,
                    "queue_id": qid,
                    "video_id": vid,
                    "slug": str(qit.get("slug") or ""),
                    "title": str(qit.get("title") or qit.get("caption", "")[:80] or ""),
                    "video_path": str(qit.get("video") or qit.get("video_file") or ""),
                    "date": str(qit.get("uploaded_at") or qit.get("scheduled_upload_kst") or qit.get("scheduled_ig_kst") or qit.get("created_at") or ""),
                    "url": str(qit.get("url") or (f"https://www.youtube.com/shorts/{vid}" if plat == "youtube" and vid else "")),
                    "status": q_st,
                })
        except Exception:
            pass

    # 5) YouTube stats history snapshot (`youtube_stats_history.json`)
    if plat == "youtube" and stats_history_path and Path(stats_history_path).exists():
        try:
            sh = json.loads(Path(stats_history_path).read_text(encoding="utf-8-sig"))
            if isinstance(sh, dict):
                # Support both {"2026-12-26": {"videos": [...]}} and {"videos": [...]}
                vids_list: list[dict[str, Any]] = []
                if isinstance(sh.get("videos"), list):
                    vids_list = sh["videos"]
                else:
                    date_keys = sorted(k for k in sh.keys() if re.match(r"^\d{4}-\d{2}-\d{2}$", str(k)))
                    if date_keys:
                        latest = sh.get(date_keys[-1])
                        if isinstance(latest, dict) and isinstance(latest.get("videos"), list):
                            vids_list = latest["videos"]
                for v in vids_list:
                    if not isinstance(v, dict):
                        continue
                    vid = str(v.get("id") or v.get("video_id") or "").strip()
                    if vid and vid in deleted_ids:
                        continue
                    v_title = str(v.get("title") or "")
                    v_desc = str(v.get("description") or "")
                    _add({
                        "source": "stats_history",
                        "platform": "youtube",
                        "video_id": vid,
                        "title": v_title,
                        "description": v_desc,
                        "date": str(v.get("upload_date") or v.get("published_at") or ""),
                        "url": str(v.get("url") or (f"https://www.youtube.com/shorts/{vid}" if vid else "")),
                        "status": "published",
                        "slug": _match_text_to_project_slug(f"{v_title}\n{v_desc}", catalog),
                    })
        except Exception:
            pass

    # 6) Produced history (`produced_history.json`) — ONLY entries that actually have an active upload/queue record
    if produced_path and Path(produced_path).exists():
        try:
            ph = json.loads(Path(produced_path).read_text(encoding="utf-8-sig"))
            p_items = ph if isinstance(ph, list) else (ph.get("items", []) if isinstance(ph, dict) else [])
            for pit in p_items:
                if not isinstance(pit, dict):
                    continue
                up = pit.get("upload") if plat == "youtube" else pit.get("instagram_upload")
                if not isinstance(up, dict):
                    continue
                vid = str(up.get("video_id") or "").strip()
                u_st = str(up.get("status") or "").lower()
                if vid and vid in deleted_ids:
                    continue
                if u_st in ("blocked_duplicate", "deleted_duplicate", "cancelled") or up.get("engine") == "skipped":
                    continue
                if not vid and u_st not in ("queued_3h_spacing", "queued_cross_offset", "done", "published"):
                    continue
                if exclude_queue_id and str(up.get("queue_id") or "") == exclude_queue_id:
                    continue
                if str(up.get("queue_id") or "") in inactive_queue_ids:
                    continue
                _add({
                    "source": "produced_history",
                    "platform": plat,
                    "video_id": vid,
                    "slug": str(pit.get("slug") or ""),
                    "title": str(pit.get("title") or ""),
                    "video_path": str(pit.get("video") or ""),
                    "date": str(up.get("publish_at_utc") or pit.get("date") or ""),
                    "url": str(up.get("url") or ""),
                    "status": u_st or "uploaded",
                })
        except Exception:
            pass

    return records


def check_duplicate_upload(
    *,
    platform: str = "youtube",
    slug: str = "",
    video_path: Path | None = None,
    title: str = "",
    description: str = "",
    cooldown_days: int = DEFAULT_SITE_COOLDOWN_DAYS,
    state: dict[str, Any] | None = None,
    state_path: Path = DEFAULT_STATE_PATH,
    db_path: Path = DEFAULT_STUDIO_DB_PATH,
    yt_queue_path: Path = DEFAULT_YT_QUEUE_PATH,
    ig_queue_path: Path = DEFAULT_IG_QUEUE_PATH,
    produced_path: Path = DEFAULT_PRODUCED_HISTORY_PATH,
    stats_history_path: Path = DEFAULT_YT_STATS_HISTORY_PATH,
    projects_dir: Path = DEFAULT_PROJECTS_MD_DIR,
    now_utc: dt.datetime | None = None,
    exclude_queue_id: str = "",
    existing_records: list[dict[str, Any]] | None = None,
    include_file_hash: bool = True,
) -> dict[str, Any]:
    """
    Unified 4-layer duplicate check for BOTH automatic and manual uploads:
      1) Exact MP4 SHA-256 hash or exact file path match -> permanent block
      2) Same project slug pending in upload queue -> block
      3) Same project slug already uploaded on this platform within `cooldown_days` (default 21d) -> block
         (outside cooldown -> informational warning only)
      4) High title/topic token similarity against live channel/queued items -> block within cooldown
         (>= 0.85 near-identical title -> permanent block)
    """
    plat = (platform or "youtube").strip().lower()
    now = now_utc or _now_utc()
    eff_slug = infer_project_slug(
        slug=slug,
        video_path=video_path,
        title=title,
        description=description,
        projects_dir=projects_dir,
    )
    vid_sha = compute_file_sha256(video_path) if (video_path and include_file_hash) else ""
    vid_real = os.path.realpath(str(video_path)) if (video_path and Path(video_path).exists()) else (str(video_path) if video_path else "")

    records = (
        existing_records
        if existing_records is not None
        else _collect_existing_uploads(
            plat,
            state=state,
            state_path=state_path,
            db_path=db_path,
            yt_queue_path=yt_queue_path,
            ig_queue_path=ig_queue_path,
            produced_path=produced_path,
            stats_history_path=stats_history_path,
            projects_dir=projects_dir,
            exclude_queue_id=exclude_queue_id,
        )
    )

    cur_title_toks = _normalize_title_tokens(title)
    matches: list[dict[str, Any]] = []
    block_reasons: list[str] = []
    warn_reasons: list[str] = []
    seen_match_keys: set[tuple[str, str]] = set()

    for rec in records:
        rec_dt = _parse_any_date_to_utc(rec.get("date"))
        days_ago: float | None = None
        if rec_dt is not None:
            days_ago = round((now - rec_dt).total_seconds() / 86400.0, 1)
        in_cooldown = (days_ago is None) or (days_ago <= float(cooldown_days))
        rec_status = str(rec.get("status") or "")
        is_pending_q = rec_status in ("pending", "queued", "queued_3h_spacing", "queued_cross_offset")
        rec_vid = str(rec.get("video_id") or "")
        rec_title = str(rec.get("title") or "")
        rec_slug = str(rec.get("slug") or "")
        rec_date_disp = str(rec.get("date") or "")[:10] or "날짜미상"

        def _push_match(mtype: str, reason_msg: str, is_block: bool) -> None:
            mk = (mtype, rec_vid or rec.get("queue_id") or rec_title[:40] or rec_slug)
            if mk in seen_match_keys:
                return
            seen_match_keys.add(mk)
            matches.append({
                "matchType": mtype,
                "source": rec.get("source", ""),
                "videoId": rec_vid,
                "title": rec_title,
                "slug": rec_slug,
                "date": rec_date_disp,
                "daysAgo": days_ago,
                "url": rec.get("url", ""),
                "status": rec_status,
                "blocking": is_block,
            })
            if is_block:
                block_reasons.append(reason_msg)
            else:
                warn_reasons.append(reason_msg)

        # Layer 1: Exact file SHA-256 or exact file path match
        if vid_sha and rec.get("video_sha256") and vid_sha == rec.get("video_sha256"):
            _push_match(
                "exact_file_hash",
                f"동일 MP4 파일(SHA-256 일치) 이미 업로드됨: {rec_title[:36]} ({rec_date_disp}, {rec_vid or rec.get('source')})",
                True,
            )
            continue
        if vid_real and rec.get("video_path"):
            rec_real = os.path.realpath(rec["video_path"]) if Path(rec["video_path"]).exists() else rec["video_path"]
            if rec_real == vid_real:
                _push_match(
                    "exact_file_path",
                    f"동일 영상 파일이 이미 {'예약 대기' if is_pending_q else '업로드'} 중: {rec_title[:36]} ({rec_date_disp})",
                    True,
                )
                continue

        # Layer 2 & 3: Same project slug match
        if eff_slug and rec_slug and eff_slug == rec_slug:
            if is_pending_q:
                _push_match(
                    "pending_queue",
                    f"동일 현장({eff_slug}) 영상이 이미 업로드 대기열에 등록됨: {rec_title[:36]}",
                    True,
                )
            elif in_cooldown:
                d_txt = f"{max(0, int(days_ago))}일 전" if days_ago is not None else "최근"
                _push_match(
                    "same_site_cooldown",
                    f"동일 현장({eff_slug})이 {d_txt}({rec_date_disp}) 이미 업로드됨 [{rec_vid or rec.get('source')}]: {rec_title[:36]} (쿨다운 {cooldown_days}일)",
                    True,
                )
            else:
                _push_match(
                    "same_site_older",
                    f"참고: 동일 현장({eff_slug}) 과거 영상 있음 ({rec_date_disp}, {int(days_ago or 0)}일 전 — 쿨다운 {cooldown_days}일 경과)",
                    False,
                )
            continue

        # Layer 4: High title / topic similarity (catches non-slug or re-titled duplicates)
        if cur_title_toks and rec_title:
            rec_toks = _normalize_title_tokens(rec_title)
            if rec_toks:
                inter = cur_title_toks & rec_toks
                union = cur_title_toks | rec_toks
                jaccard = len(inter) / max(1, len(union))
                overlap_min = len(inter) / max(1, min(len(cur_title_toks), len(rec_toks)))
                if jaccard >= 0.82 or (len(inter) >= 4 and overlap_min >= 0.85):
                    _push_match(
                        "high_title_similarity",
                        f"거의 동일한 제목/주제 영상이 이미 존재함 ({rec_date_disp}, {rec_vid or rec.get('source')}): {rec_title[:38]}",
                        True,
                    )
                elif in_cooldown and len(inter) >= 3 and (jaccard >= 0.55 or overlap_min >= 0.75):
                    _push_match(
                        "high_title_similarity",
                        f"최근 {cooldown_days}일 내 유사 주제 영상 존재 ({rec_date_disp}, {rec_vid or rec.get('source')}): {rec_title[:38]}",
                        True,
                    )

    blocked = len(block_reasons) > 0
    severity = "blocked" if blocked else ("warning" if warn_reasons else "clear")
    all_reasons = block_reasons + warn_reasons
    summary_reason = block_reasons[0] if block_reasons else (warn_reasons[0] if warn_reasons else "중복 없음 (업로드 가능)")

    return {
        "ok": True,
        "isDuplicate": blocked,
        "blocked": blocked,
        "severity": severity,
        "platform": plat,
        "inferredSlug": eff_slug,
        "videoSha256": vid_sha,
        "cooldownDays": int(cooldown_days),
        "reason": summary_reason,
        "reasons": all_reasons[:5],
        "matches": matches[:5],
    }


def assert_not_duplicate_upload(
    *,
    platform: str = "youtube",
    slug: str = "",
    video_path: Path | None = None,
    title: str = "",
    description: str = "",
    cooldown_days: int = DEFAULT_SITE_COOLDOWN_DAYS,
    state: dict[str, Any] | None = None,
    state_path: Path = DEFAULT_STATE_PATH,
    db_path: Path = DEFAULT_STUDIO_DB_PATH,
    yt_queue_path: Path = DEFAULT_YT_QUEUE_PATH,
    ig_queue_path: Path = DEFAULT_IG_QUEUE_PATH,
    produced_path: Path = DEFAULT_PRODUCED_HISTORY_PATH,
    stats_history_path: Path = DEFAULT_YT_STATS_HISTORY_PATH,
    projects_dir: Path = DEFAULT_PROJECTS_MD_DIR,
    now_utc: dt.datetime | None = None,
    exclude_queue_id: str = "",
    save_audit_on_block: bool = True,
) -> dict[str, Any]:
    """Run `check_duplicate_upload` and raise `SafetyBlockError` immediately if blocked."""
    res = check_duplicate_upload(
        platform=platform,
        slug=slug,
        video_path=video_path,
        title=title,
        description=description,
        cooldown_days=cooldown_days,
        state=state,
        state_path=state_path,
        db_path=db_path,
        yt_queue_path=yt_queue_path,
        ig_queue_path=ig_queue_path,
        produced_path=produced_path,
        stats_history_path=stats_history_path,
        projects_dir=projects_dir,
        now_utc=now_utc,
        exclude_queue_id=exclude_queue_id,
    )
    if res["blocked"]:
        st = state if state is not None else load_safety_state(state_path)
        _append_audit(st, platform, "duplicate_upload_blocked", f"slug={res['inferredSlug'] or '-'} | {res['reason']}")
        if save_audit_on_block:
            save_safety_state(st, state_path)
        raise SafetyBlockError(f"[{platform} 중복 업로드 차단] {res['reason']}")
    return res


def get_recently_uploaded_slugs(
    *,
    platform: str = "youtube",
    cooldown_days: int = DEFAULT_SITE_COOLDOWN_DAYS,
    state: dict[str, Any] | None = None,
    state_path: Path = DEFAULT_STATE_PATH,
    db_path: Path = DEFAULT_STUDIO_DB_PATH,
    yt_queue_path: Path = DEFAULT_YT_QUEUE_PATH,
    ig_queue_path: Path = DEFAULT_IG_QUEUE_PATH,
    produced_path: Path = DEFAULT_PRODUCED_HISTORY_PATH,
    stats_history_path: Path = DEFAULT_YT_STATS_HISTORY_PATH,
    projects_dir: Path = DEFAULT_PROJECTS_MD_DIR,
    now_utc: dt.datetime | None = None,
) -> dict[str, dict[str, Any]]:
    """Return `{slug: {date, daysAgo, videoId, title, source, status}}` for all sites uploaded/queued within cooldown."""
    now = now_utc or _now_utc()
    records = _collect_existing_uploads(
        platform,
        state=state,
        state_path=state_path,
        db_path=db_path,
        yt_queue_path=yt_queue_path,
        ig_queue_path=ig_queue_path,
        produced_path=produced_path,
        stats_history_path=stats_history_path,
        projects_dir=projects_dir,
    )
    recent: dict[str, dict[str, Any]] = {}
    for rec in records:
        sl = str(rec.get("slug") or "").strip()
        if not sl:
            continue
        rec_dt = _parse_any_date_to_utc(rec.get("date"))
        days_ago = round((now - rec_dt).total_seconds() / 86400.0, 1) if rec_dt is not None else 0.0
        is_pending = str(rec.get("status") or "") in ("pending", "queued", "queued_3h_spacing", "queued_cross_offset")
        if not is_pending and days_ago > float(cooldown_days):
            continue
        prev = recent.get(sl)
        if prev is None or days_ago < prev.get("daysAgo", 9999):
            recent[sl] = {
                "slug": sl,
                "date": str(rec.get("date") or "")[:10],
                "daysAgo": max(0.0, days_ago),
                "videoId": str(rec.get("video_id") or ""),
                "title": str(rec.get("title") or ""),
                "url": str(rec.get("url") or ""),
                "source": str(rec.get("source") or ""),
                "status": str(rec.get("status") or ""),
            }
    return recent
