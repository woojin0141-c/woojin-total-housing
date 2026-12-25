import csv
import io
import json
import os
import re
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

import httpx

from collectors.sns_config import KST, get_pacific_date_str, load_sns_config
from core.db import get_conn, write_tx

YOUTUBE_DATA_BASE = "https://www.googleapis.com/youtube/v3"
YOUTUBE_ANALYTICS_BASE = "https://youtubeanalytics.googleapis.com/v2/reports"
YOUTUBE_REPORTING_BASE = "https://youtubereporting.googleapis.com/v1"


class ForbiddenYouTubeEndpointError(ValueError):
    """Raised when a forbidden YouTube endpoint (e.g. search.list) is attempted."""


class YouTubeQuotaExceededError(RuntimeError):
    """Raised when a YouTube daily quota bucket (America/Los_Angeles) is exhausted."""


def assert_allowed_youtube_endpoint(endpoint: str, config: Optional[dict] = None) -> None:
    cfg = (config or load_sns_config()).get("youtube", {})
    forbidden = {e.lower() for e in cfg.get("forbidden_endpoints", ["search.list"])}
    ep_clean = (endpoint or "").strip().lower()
    for bad in forbidden:
        if ep_clean == bad or ep_clean.endswith("/search") or bad in ep_clean:
            raise ForbiddenYouTubeEndpointError(
                f"금지된 YouTube API 엔드포인트 호출 차단: '{endpoint}' (search.list는 쿼터 100 소모로 영구 금지)"
            )


def parse_iso8601_duration(duration_str: str) -> int:
    """Parse ISO-8601 duration (PT1M35S, PT2H3M4S) or HH:MM:SS / MM:SS / seconds."""
    if duration_str is None:
        return 0
    s = str(duration_str).strip()
    if not s:
        return 0
    if s.isdigit():
        return int(s)
    m_iso = re.match(r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$", s, re.IGNORECASE)
    if m_iso:
        h = int(m_iso.group(1) or 0)
        m = int(m_iso.group(2) or 0)
        sec = int(m_iso.group(3) or 0)
        return h * 3600 + m * 60 + sec
    if ":" in s:
        parts = [p.strip() for p in s.split(":")]
        if all(p.isdigit() for p in parts):
            nums = [int(p) for p in parts]
            if len(nums) == 2:
                return nums[0] * 60 + nums[1]
            if len(nums) == 3:
                return nums[0] * 3600 + nums[1] * 60 + nums[2]
    try:
        return int(float(s))
    except ValueError:
        return 0


def classify_youtube_cohort(published_at: str, config: Optional[dict] = None) -> str:
    """Split videos into PRE_20260824 vs POST_20260824 cohorts based on cutoff date."""
    cfg = (config or load_sns_config()).get("youtube", {})
    cutoff = cfg.get("cohort_cutoff_date", "2026-08-24")
    cohorts = cfg.get("cohorts", {"pre": "PRE_20260824", "post": "POST_20260824"})
    norm = _normalize_date_str(published_at)
    if not norm:
        return cohorts["post"]
    return cohorts["pre"] if norm < cutoff else cohorts["post"]


def _normalize_date_str(raw: str) -> str:
    s = (raw or "").strip()
    if not s:
        return ""
    m = re.match(r"^(\d{4})[-./](\d{1,2})[-./](\d{1,2})", s)
    if m:
        return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    m_kr = re.match(r"^(\d{4})\.\s*(\d{1,2})\.\s*(\d{1,2})", s)
    if m_kr:
        return f"{int(m_kr.group(1)):04d}-{int(m_kr.group(2)):02d}-{int(m_kr.group(3)):02d}"
    for fmt in ("%b %d, %Y", "%B %d, %Y", "%Y-%m-%dT%H:%M:%SZ"):
        try:
            return datetime.strptime(s, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return s[:10] if len(s) >= 10 else ""


def derive_shorts_playlist_id(channel_id: str) -> str:
    """Convert YouTube channel ID (UCxxxx) into UUSH Shorts playlist ID."""
    cid = (channel_id or "").strip()
    if cid.startswith("UC") and len(cid) > 2:
        return "UUSH" + cid[2:]
    return ""


def derive_uploads_playlist_id(channel_id: str) -> str:
    """Convert YouTube channel ID (UCxxxx) into UU Uploads playlist ID."""
    cid = (channel_id or "").strip()
    if cid.startswith("UC") and len(cid) > 2:
        return "UU" + cid[2:]
    return ""


def classify_youtube_content_type(
    video_id: str,
    duration_sec: int,
    uush_video_ids: Optional[Iterable[str]] = None,
    head_checker: Optional[Callable[[str], int]] = None,
    config: Optional[dict] = None,
    allow_network_head: bool = True,
) -> Tuple[str, str]:
    """
    3-minute Shorts dual classification:
    1) duration > 180s -> YT_LONG immediately
    2) duration <= 180s -> check UUSH playlist membership first
    3) fallback -> HEAD https://www.youtube.com/shorts/{video_id}
       (HTTP 200 -> YT_SHORTS, HTTP 303/redirect -> YT_LONG)
    Returns (content_type, classification_source).
    """
    cfg = (config or load_sns_config()).get("youtube", {})
    max_shorts = int(cfg.get("shorts_max_duration_sec", 180))
    dur = int(duration_sec or 0)

    if dur > max_shorts:
        return "YT_LONG", "duration_gt_180"

    if uush_video_ids is not None:
        uush_set = set(uush_video_ids)
        if video_id in uush_set:
            return "YT_SHORTS", "uush_playlist"

    if head_checker is not None:
        status = int(head_checker(video_id))
        if status == 200:
            return "YT_SHORTS", "head_200"
        if status in (301, 302, 303, 307, 308):
            return "YT_LONG", f"head_{status}"
        return ("YT_SHORTS" if dur <= 60 else "YT_LONG"), f"head_other_{status}"

    if allow_network_head and video_id:
        try:
            url = f"https://www.youtube.com/shorts/{video_id}"
            with httpx.Client(http1=True, http2=False, follow_redirects=False, timeout=8.0) as client:
                resp = client.head(url, headers={"User-Agent": "Mozilla/5.0"})
            if resp.status_code == 200:
                return "YT_SHORTS", "head_200"
            if resp.status_code in (301, 302, 303, 307, 308):
                return "YT_LONG", f"head_{resp.status_code}"
        except Exception:
            pass

    # Safe deterministic fallback when offline (e.g. CSV without explicit type)
    if uush_video_ids is not None:
        # UUSH was checked and video was not in it, and HEAD was disabled/failed
        return "YT_LONG", "uush_miss_offline"
    return ("YT_SHORTS" if dur <= max_shorts else "YT_LONG"), "duration_fallback"


def consume_youtube_quota(
    bucket: str = "daily_default",
    cost: int = 1,
    db_path: Optional[str] = None,
    config: Optional[dict] = None,
    now_utc: Optional[datetime] = None,
) -> Dict[str, Any]:
    """
    Atomically track YouTube API daily quotas reset on America/Los_Angeles midnight.
    Separate buckets: daily_default (10,000), batch_get_stats (10,000), videos_insert (100).
    """
    cfg = (config or load_sns_config()).get("youtube", {})
    quotas = cfg.get("daily_quotas", {"daily_default": 10000, "batch_get_stats": 10000, "videos_insert": 100})
    limit = int(quotas.get(bucket, 10000))
    pt_day = get_pacific_date_str(now_utc)
    service = f"youtube_{bucket}"
    bucket_key = f"pt_day:{pt_day}"
    now_iso = datetime.now(KST).isoformat()

    with write_tx(db_path) as conn:
        row = conn.execute(
            "SELECT count FROM api_quota_ledger WHERE service=? AND bucket_key=?",
            (service, bucket_key),
        ).fetchone()
        used = int(row["count"]) if row else 0
        if used + cost > limit:
            raise YouTubeQuotaExceededError(
                f"YouTube '{bucket}' 일일 쿼터 초과 ({used}/{limit}, 리셋 기준: America/Los_Angeles {pt_day})"
            )
        conn.execute(
            """
            INSERT INTO api_quota_ledger (service, bucket_key, count, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(service, bucket_key) DO UPDATE SET
                count = count + excluded.count,
                updated_at = excluded.updated_at
            """,
            (service, bucket_key, cost, now_iso),
        )
    return {
        "bucket": bucket,
        "pacificDate": pt_day,
        "used": used + cost,
        "limit": limit,
        "remaining": max(0, limit - (used + cost)),
    }


def get_youtube_quota_status(db_path: Optional[str] = None, config: Optional[dict] = None) -> Dict[str, Any]:
    cfg = (config or load_sns_config()).get("youtube", {})
    quotas = cfg.get("daily_quotas", {"daily_default": 10000, "batch_get_stats": 10000, "videos_insert": 100})
    pt_day = get_pacific_date_str()
    bucket_key = f"pt_day:{pt_day}"

    out = {"timezone": cfg.get("quota_reset_timezone", "America/Los_Angeles"), "pacificDate": pt_day, "buckets": {}}
    conn = get_conn(db_path)
    try:
        for bucket, limit in quotas.items():
            service = f"youtube_{bucket}"
            row = conn.execute(
                "SELECT count FROM api_quota_ledger WHERE service=? AND bucket_key=?",
                (service, bucket_key),
            ).fetchone()
            used = int(row["count"]) if row else 0
            out["buckets"][bucket] = {
                "used": used,
                "limit": int(limit),
                "remaining": max(0, int(limit) - used),
            }
    finally:
        conn.close()
    return out


def _log_audit(
    endpoint: str,
    quota_bucket: str,
    quota_cost: int,
    status_code: int,
    ok: bool,
    error_code: str = "",
    detail: str = "",
    db_path: Optional[str] = None,
) -> None:
    with write_tx(db_path) as conn:
        conn.execute(
            """
            INSERT INTO sns_api_audit_logs
            (platform, endpoint, quota_bucket, quota_cost, status_code, ok, error_code, detail, created_at)
            VALUES ('YOUTUBE', ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (endpoint, quota_bucket, quota_cost, status_code, 1 if ok else 0, error_code, detail[:500], datetime.now(KST).isoformat()),
        )


def parse_reporting_reach_csv(csv_text: str) -> Dict[str, Dict[str, float]]:
    """
    Parse YouTube Reporting API `channel_reach_basic_a1` CSV report.
    Returns {video_id: {"impressions": float, "ctr_pct": float}}.
    """
    reader = csv.DictReader(io.StringIO(csv_text.strip()))
    agg: Dict[str, Dict[str, float]] = {}
    for row in reader:
        vid = (row.get("video_id") or row.get("videoId") or "").strip()
        if not vid:
            continue
        imps = _to_float(row.get("video_thumbnail_impressions") or row.get("impressions") or 0) or 0.0
        ctr_raw = _to_float(row.get("video_thumbnail_impressions_ctr") or row.get("ctr") or 0) or 0.0
        # Reporting API returns CTR as ratio (e.g. 0.052) or percentage (5.2)
        ctr_pct = ctr_raw * 100.0 if 0 < ctr_raw <= 1.0 else ctr_raw
        cur = agg.setdefault(vid, {"impressions": 0.0, "weighted_ctr_sum": 0.0})
        cur["impressions"] += imps
        cur["weighted_ctr_sum"] += imps * ctr_pct

    result: Dict[str, Dict[str, float]] = {}
    for vid, vals in agg.items():
        imps = vals["impressions"]
        ctr = (vals["weighted_ctr_sum"] / imps) if imps > 0 else 0.0
        result[vid] = {"impressions": round(imps, 1), "ctr_pct": round(ctr, 2)}
    return result


class YouTubeCollector:
    """
    YouTube Data API v3 + Analytics API + Reporting API collector with strict
    `search.list` blocking, separate PST quota buckets, and 3-min Shorts dual classification.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        oauth_token: Optional[str] = None,
        db_path: Optional[str] = None,
        config: Optional[dict] = None,
        http_client: Optional[httpx.Client] = None,
    ):
        self.api_key = (api_key if api_key is not None else os.getenv("YOUTUBE_API_KEY", "")).strip()
        self.oauth_token = (oauth_token if oauth_token is not None else os.getenv("YOUTUBE_OAUTH_TOKEN", "")).strip()
        self.oauth_client_secret_path = (os.getenv("YOUTUBE_OAUTH_CLIENT_SECRET_PATH") or "").strip()
        self.db_path = db_path
        self.config = config or load_sns_config()
        self._http_client = http_client

    def is_configured(self) -> Dict[str, bool]:
        return {
            "dataApiConfigured": bool(self.api_key),
            "analyticsOAuthConfigured": bool(
                self.oauth_token or (self.oauth_client_secret_path and os.path.exists(self.oauth_client_secret_path))
            ),
        }

    def _get(
        self,
        endpoint_name: str,
        url: str,
        params: dict,
        headers: Optional[dict] = None,
        quota_bucket: str = "daily_default",
        quota_cost: int = 1,
    ) -> dict:
        assert_allowed_youtube_endpoint(endpoint_name, self.config)
        assert_allowed_youtube_endpoint(url, self.config)
        consume_youtube_quota(bucket=quota_bucket, cost=quota_cost, db_path=self.db_path, config=self.config)

        client = self._http_client or httpx.Client(http1=True, http2=False, follow_redirects=True, timeout=15.0)
        close_after = self._http_client is None
        try:
            resp = client.get(url, params=params, headers=headers or {})
            ok = resp.status_code == 200
            data = resp.json() if resp.content else {}
            err_code = ""
            detail = ""
            if not ok:
                err_obj = data.get("error", {}) if isinstance(data, dict) else {}
                err_code = str(err_obj.get("code", resp.status_code))
                detail = str(err_obj.get("message", resp.text[:300]))
            _log_audit(endpoint_name, quota_bucket, quota_cost, resp.status_code, ok, err_code, detail, self.db_path)
            if not ok:
                raise RuntimeError(f"YouTube API 오류 ({endpoint_name}, HTTP {resp.status_code}): {detail}")
            return data
        finally:
            if close_after:
                client.close()

    def fetch_channel_by_handle(self, handle: str) -> Optional[dict]:
        """Priority #1: channels.list(forHandle=...) (1 quota unit)."""
        if not self.api_key:
            return None
        clean_handle = handle.strip()
        if not clean_handle.startswith("@"):
            clean_handle = "@" + clean_handle
        data = self._get(
            "channels.list(forHandle)",
            f"{YOUTUBE_DATA_BASE}/channels",
            params={
                "part": "snippet,statistics,contentDetails",
                "forHandle": clean_handle,
                "key": self.api_key,
            },
            quota_bucket="daily_default",
            quota_cost=1,
        )
        items = data.get("items") or []
        return items[0] if items else None

    def fetch_playlist_video_ids(self, playlist_id: str, max_items: int = 50) -> List[str]:
        """Priority #2: playlistItems.list (1 quota unit per page)."""
        if not self.api_key or not playlist_id:
            return []
        video_ids: List[str] = []
        page_token = None
        while len(video_ids) < max_items:
            params = {
                "part": "contentDetails",
                "playlistId": playlist_id,
                "maxResults": min(50, max_items - len(video_ids)),
                "key": self.api_key,
            }
            if page_token:
                params["pageToken"] = page_token
            data = self._get(
                "playlistItems.list",
                f"{YOUTUBE_DATA_BASE}/playlistItems",
                params=params,
                quota_bucket="daily_default",
                quota_cost=1,
            )
            for item in data.get("items") or []:
                vid = (item.get("contentDetails") or {}).get("videoId")
                if vid:
                    video_ids.append(vid)
            page_token = data.get("nextPageToken")
            if not page_token:
                break
        return video_ids

    def fetch_videos_batch_stats(self, video_ids: List[str]) -> Dict[str, dict]:
        """Priority #3: videos.batchGetStats (separate 10,000 daily quota bucket)."""
        if not self.api_key or not video_ids:
            return {}
        stats_map: Dict[str, dict] = {}
        for i in range(0, len(video_ids), 50):
            chunk = video_ids[i : i + 50]
            try:
                data = self._get(
                    "videos.batchGetStats",
                    f"{YOUTUBE_DATA_BASE}/videos",
                    params={
                        "part": "statistics",
                        "id": ",".join(chunk),
                        "key": self.api_key,
                    },
                    quota_bucket="batch_get_stats",
                    quota_cost=1,
                )
                for item in data.get("items") or []:
                    stats_map[item["id"]] = item.get("statistics") or {}
            except Exception:
                # Fallback silently to videos.list metadata call
                break
        return stats_map

    def fetch_videos_details(self, video_ids: List[str]) -> List[dict]:
        """Priority #4: videos.list (snippet, contentDetails, statistics)."""
        if not self.api_key or not video_ids:
            return []
        items: List[dict] = []
        for i in range(0, len(video_ids), 50):
            chunk = video_ids[i : i + 50]
            data = self._get(
                "videos.list",
                f"{YOUTUBE_DATA_BASE}/videos",
                params={
                    "part": "snippet,contentDetails,statistics",
                    "id": ",".join(chunk),
                    "key": self.api_key,
                },
                quota_bucket="daily_default",
                quota_cost=1,
            )
            items.extend(data.get("items") or [])
        return items

    def fetch_analytics_video_metrics(self, start_date: str, end_date: str) -> Dict[str, dict]:
        """
        YouTube Analytics API: engagedViews, views, averageViewPercentage, subscribersGained.
        Requires OAuth2 bearer token.
        """
        if not self.oauth_token:
            return {}
        data = self._get(
            "youtubeAnalytics.reports.query",
            YOUTUBE_ANALYTICS_BASE,
            params={
                "ids": "channel==MINE",
                "startDate": start_date,
                "endDate": end_date,
                "dimensions": "video",
                "metrics": "engagedViews,views,averageViewPercentage,subscribersGained",
                "maxResults": 200,
                "sort": "-views",
            },
            headers={"Authorization": f"Bearer {self.oauth_token}"},
            quota_bucket="daily_default",
            quota_cost=1,
        )
        headers = [h.get("name") for h in data.get("columnHeaders") or []]
        out: Dict[str, dict] = {}
        for row in data.get("rows") or []:
            rec = dict(zip(headers, row))
            vid = str(rec.get("video") or "")
            if vid:
                out[vid] = {
                    "engaged_views": _to_int(rec.get("engagedViews")),
                    "views": _to_int(rec.get("views")),
                    "avg_view_pct": _to_float(rec.get("averageViewPercentage")),
                    "follows_gained": _to_int(rec.get("subscribersGained")),
                }
        return out

    def fetch_reporting_ctr_metrics(self, report_type_id: str = "channel_reach_basic_a1") -> Dict[str, Dict[str, float]]:
        """
        YouTube Reporting API connector for `channel_reach_basic_a1` (impressions & CTR).
        Lists reporting jobs -> grabs latest report downloadUrl -> parses CSV.
        """
        if not self.oauth_token:
            return {}
        headers = {"Authorization": f"Bearer {self.oauth_token}"}
        jobs_data = self._get(
            "youtubeReporting.jobs.list",
            f"{YOUTUBE_REPORTING_BASE}/jobs",
            params={},
            headers=headers,
            quota_bucket="daily_default",
            quota_cost=1,
        )
        target_job = None
        for job in jobs_data.get("jobs") or []:
            if job.get("reportTypeId") == report_type_id:
                target_job = job.get("id")
                break
        if not target_job:
            return {}
        reports_data = self._get(
            "youtubeReporting.jobs.reports.list",
            f"{YOUTUBE_REPORTING_BASE}/jobs/{target_job}/reports",
            params={},
            headers=headers,
            quota_bucket="daily_default",
            quota_cost=1,
        )
        reports = reports_data.get("reports") or []
        if not reports:
            return {}
        latest = sorted(reports, key=lambda r: r.get("createTime", ""), reverse=True)[0]
        dl_url = latest.get("downloadUrl")
        if not dl_url:
            return {}
        client = self._http_client or httpx.Client(http1=True, http2=False, follow_redirects=True, timeout=20.0)
        close_after = self._http_client is None
        try:
            resp = client.get(dl_url, headers=headers)
            if resp.status_code == 200:
                return parse_reporting_reach_csv(resp.text)
            return {}
        finally:
            if close_after:
                client.close()

    def sync_account(self, handle: str = "@인실반", max_videos: int = 50) -> Dict[str, Any]:
        """Full sync for a YouTube channel (own or competitor). Uses API if configured."""
        if not self.api_key:
            return {
                "ok": False,
                "mode": "unconfigured",
                "message": "YOUTUBE_API_KEY가 .env에 설정되지 않았습니다. YouTube Studio CSV 업로드(/api/sns/yt/import-csv)를 사용하거나 API 키를 등록하세요.",
                "handle": handle,
            }

        ch = self.fetch_channel_by_handle(handle)
        if not ch:
            return {"ok": False, "message": f"YouTube 채널({handle})을 찾을 수 없습니다."}

        channel_id = ch["id"]
        snippet = ch.get("snippet") or {}
        stats = ch.get("statistics") or {}
        uploads_pid = ((ch.get("contentDetails") or {}).get("relatedPlaylists") or {}).get("uploads") or derive_uploads_playlist_id(channel_id)
        uush_pid = derive_shorts_playlist_id(channel_id)

        video_ids = self.fetch_playlist_video_ids(uploads_pid, max_items=max_videos)
        try:
            uush_ids = set(self.fetch_playlist_video_ids(uush_pid, max_items=max_videos)) if uush_pid else set()
        except Exception:
            uush_ids = set()

        batch_stats = self.fetch_videos_batch_stats(video_ids)
        videos = self.fetch_videos_details(video_ids)

        analytics_map: Dict[str, dict] = {}
        ctr_map: Dict[str, dict] = {}
        now_kst = datetime.now(KST)
        if self.oauth_token:
            try:
                start_d = (now_kst.replace(day=1)).strftime("%Y-%m-%d")
                analytics_map = self.fetch_analytics_video_metrics("2025-01-01", now_kst.strftime("%Y-%m-%d"))
            except Exception:
                analytics_map = {}
            try:
                ctr_map = self.fetch_reporting_ctr_metrics("channel_reach_basic_a1")
            except Exception:
                ctr_map = {}

        now_iso = now_kst.isoformat()
        subs = _to_int(stats.get("subscriberCount"))
        total_views = _to_int(stats.get("viewCount")) or 0
        video_cnt = _to_int(stats.get("videoCount")) or len(videos)

        with write_tx(self.db_path) as conn:
            acc = conn.execute(
                "SELECT id, is_own FROM sns_accounts WHERE platform='YOUTUBE' AND handle=?",
                (handle,),
            ).fetchone()
            if acc:
                account_id = acc["id"]
                conn.execute(
                    """
                    UPDATE sns_accounts
                    SET external_id=?, display_name=?, token_status=?, updated_at=?
                    WHERE id=?
                    """,
                    (channel_id, snippet.get("title") or handle, "OK", now_iso, account_id),
                )
            else:
                cur = conn.execute(
                    """
                    INSERT INTO sns_accounts
                    (platform, handle, external_id, display_name, is_own, is_active, token_status, created_at, updated_at)
                    VALUES ('YOUTUBE', ?, ?, ?, 0, 1, 'OK', ?, ?)
                    """,
                    (handle, channel_id, snippet.get("title") or handle, now_iso, now_iso),
                )
                account_id = cur.lastrowid

            # Cache existing classifications so we don't repeat HEAD calls unnecessarily
            existing_types = {
                r["content_id"]: r["content_type"]
                for r in conn.execute(
                    "SELECT content_id, content_type FROM sns_contents WHERE platform='YOUTUBE' AND account_id=?",
                    (account_id,),
                ).fetchall()
            }

            synced_count = 0
            for v in videos:
                vid = v["id"]
                v_snip = v.get("snippet") or {}
                v_cd = v.get("contentDetails") or {}
                v_st = batch_stats.get(vid) or v.get("statistics") or {}
                dur_sec = parse_iso8601_duration(v_cd.get("duration", "0"))
                pub_at = _normalize_date_str(v_snip.get("publishedAt", ""))
                cohort = classify_youtube_cohort(pub_at, self.config)

                if vid in existing_types and dur_sec <= 180:
                    ctype, csrc = existing_types[vid], "db_cache"
                else:
                    ctype, csrc = classify_youtube_content_type(
                        vid, dur_sec, uush_video_ids=uush_ids, config=self.config
                    )

                desc = v_snip.get("description") or ""
                tags = re.findall(r"#([0-9A-Za-z가-힣_]+)", desc)
                thumb = ((v_snip.get("thumbnails") or {}).get("high") or {}).get("url") or ""
                permalink = f"https://www.youtube.com/shorts/{vid}" if ctype == "YT_SHORTS" else f"https://www.youtube.com/watch?v={vid}"

                conn.execute(
                    """
                    INSERT INTO sns_contents
                    (account_id, platform, content_id, content_type, title, caption, permalink, thumbnail_url,
                     media_url, duration_sec, published_at, cohort, hashtags_json, is_finalized, extra_json, updated_at)
                    VALUES (?, 'YOUTUBE', ?, ?, ?, ?, ?, ?, '', ?, ?, ?, ?, 1, ?, ?)
                    ON CONFLICT(platform, content_id) DO UPDATE SET
                        content_type=excluded.content_type,
                        title=excluded.title,
                        caption=excluded.caption,
                        permalink=excluded.permalink,
                        thumbnail_url=excluded.thumbnail_url,
                        duration_sec=excluded.duration_sec,
                        published_at=excluded.published_at,
                        cohort=excluded.cohort,
                        hashtags_json=excluded.hashtags_json,
                        extra_json=excluded.extra_json,
                        updated_at=excluded.updated_at
                    """,
                    (
                        account_id,
                        vid,
                        ctype,
                        v_snip.get("title") or "",
                        desc,
                        permalink,
                        thumb,
                        dur_sec,
                        pub_at,
                        cohort,
                        json.dumps(tags, ensure_ascii=False),
                        json.dumps({"shorts_classification_source": csrc}, ensure_ascii=False),
                        now_iso,
                    ),
                )
                cpk = conn.execute(
                    "SELECT id FROM sns_contents WHERE platform='YOUTUBE' AND content_id=?",
                    (vid,),
                ).fetchone()["id"]

                an = analytics_map.get(vid, {})
                ctr_info = ctr_map.get(vid, {})
                views_val = an.get("views") if an.get("views") is not None else _to_int(v_st.get("viewCount"))
                likes_val = _to_int(v_st.get("likeCount"))  # None if hidden
                comments_val = _to_int(v_st.get("commentCount"))

                conn.execute(
                    """
                    INSERT INTO sns_content_metrics
                    (content_pk, captured_at, views, engaged_views, likes, comments, avg_view_pct,
                     ctr_pct, follows_gained, is_finalized, raw_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
                    """,
                    (
                        cpk,
                        now_iso,
                        views_val,
                        an.get("engaged_views"),
                        likes_val,
                        comments_val,
                        an.get("avg_view_pct"),
                        ctr_info.get("ctr_pct"),
                        an.get("follows_gained"),
                        json.dumps({"stats": v_st, "analytics": an, "reporting": ctr_info}, ensure_ascii=False),
                    ),
                )
                synced_count += 1

            # Upsert daily account snapshot
            conn.execute(
                """
                INSERT INTO sns_account_snapshots
                (account_id, snapshot_date, followers_count, media_count, total_views, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(account_id, snapshot_date) DO UPDATE SET
                    followers_count=excluded.followers_count,
                    media_count=excluded.media_count,
                    total_views=excluded.total_views
                """,
                (account_id, now_kst.strftime("%Y-%m-%d"), subs, video_cnt, total_views, now_iso),
            )

        return {
            "ok": True,
            "mode": "api",
            "handle": handle,
            "channelId": channel_id,
            "subscribers": subs,
            "syncedVideos": synced_count,
            "analyticsConnected": bool(self.oauth_token),
        }


# --- YouTube Studio CSV Fallback Parser ---

def _to_int(val: Any) -> Optional[int]:
    if val is None:
        return None
    s = str(val).strip().replace(",", "").replace("%", "")
    if not s or s in ("-", "--", "N/A", "null", "None"):
        return None
    try:
        return int(float(s))
    except ValueError:
        return None


def _to_float(val: Any) -> Optional[float]:
    if val is None:
        return None
    s = str(val).strip().replace(",", "").replace("%", "")
    if not s or s in ("-", "--", "N/A", "null", "None"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _pick_col(row: dict, candidates: Iterable[str]) -> str:
    lower_map = {str(k).strip().lower(): v for k, v in row.items() if k is not None}
    for cand in candidates:
        c_low = cand.lower()
        if c_low in lower_map and str(lower_map[c_low]).strip() != "":
            return str(lower_map[c_low]).strip()
    for cand in candidates:
        c_low = cand.lower()
        for k, v in lower_map.items():
            if c_low in k and str(v).strip() != "":
                return str(v).strip()
    return ""


def parse_youtube_studio_csv(raw_bytes: bytes, config: Optional[dict] = None) -> List[Dict[str, Any]]:
    """
    Parse YouTube Studio Table data CSV (Korean or English headers).
    Automatically skips the '합계' / 'Total' summary row.
    """
    text = None
    for enc in ("utf-8-sig", "utf-8", "cp949", "euc-kr"):
        try:
            text = raw_bytes.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise ValueError("YouTube Studio CSV 인코딩을 해석할 수 없습니다 (UTF-8 또는 CP949 필요).")

    reader = csv.DictReader(io.StringIO(text))
    records: List[Dict[str, Any]] = []
    cfg = config or load_sns_config()
    max_shorts = int(cfg.get("youtube", {}).get("shorts_max_duration_sec", 180))

    for idx, row in enumerate(reader, 1):
        vid = _pick_col(row, ["콘텐츠", "Content", "Video ID", "동영상 ID", "video_id"])
        title = _pick_col(row, ["동영상 제목", "Video title", "제목", "Title"])
        if vid.lower() in ("합계", "total") or title.lower() in ("합계", "total"):
            continue
        if not vid and not title:
            continue
        if not vid:
            vid = f"csv_yt_{idx}"

        pub_raw = _pick_col(row, ["동영상 게시 시간", "Video publish time", "게시일", "Published", "published_at"])
        pub_date = _normalize_date_str(pub_raw)
        dur_raw = _pick_col(row, ["길이", "Duration", "동영상 길이", "duration_sec"])
        dur_sec = parse_iso8601_duration(dur_raw)
        type_raw = _pick_col(row, ["유형", "Type", "content_type"]).upper()

        if "SHORTS" in type_raw or "쇼츠" in type_raw:
            ctype = "YT_SHORTS"
        elif "LONG" in type_raw or "일반" in type_raw or "동영상" in type_raw:
            ctype = "YT_LONG"
        else:
            ctype = "YT_SHORTS" if (0 < dur_sec <= max_shorts) else "YT_LONG"

        views = _to_int(_pick_col(row, ["조회수", "Views", "views"]))
        engaged_views = _to_int(_pick_col(row, ["참여 조회수", "Engaged views", "engaged_views", "유효 조회수"]))
        ctr_pct = _to_float(_pick_col(row, ["노출 클릭률 (%)", "Impressions click-through rate (%)", "클릭률", "ctr_pct", "CTR"]))
        avg_view_pct = _to_float(_pick_col(row, ["평균 시청 비율 (%)", "Average percentage viewed (%)", "평균 재생률", "avg_view_pct", "VTR"]))
        avg_watch_raw = _pick_col(row, ["평균 시청 시간", "Average view duration", "avg_watch_time_sec"])
        avg_watch_sec = float(parse_iso8601_duration(avg_watch_raw)) if avg_watch_raw else None
        likes = _to_int(_pick_col(row, ["좋아요", "Likes", "likes"]))
        comments = _to_int(_pick_col(row, ["댓글 추가", "Comments added", "댓글", "Comments", "comments"]))
        subs_gained = _to_int(_pick_col(row, ["구독자", "Subscribers", "follows_gained"]))
        desc = _pick_col(row, ["설명", "Description", "caption"])

        records.append({
            "content_id": vid,
            "content_type": ctype,
            "title": title,
            "caption": desc,
            "duration_sec": dur_sec,
            "published_at": pub_date,
            "cohort": classify_youtube_cohort(pub_date, cfg),
            "views": views,
            "engaged_views": engaged_views,
            "ctr_pct": ctr_pct,
            "avg_view_pct": avg_view_pct,
            "avg_watch_time_sec": avg_watch_sec,
            "likes": likes,
            "comments": comments,
            "follows_gained": subs_gained,
        })
    return records


def import_youtube_studio_csv(
    raw_bytes: bytes,
    handle: str = "@인실반",
    followers_count: Optional[int] = None,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    cfg = load_sns_config()
    records = parse_youtube_studio_csv(raw_bytes, cfg)
    now_kst = datetime.now(KST)
    now_iso = now_kst.isoformat()

    with write_tx(db_path) as conn:
        acc = conn.execute(
            "SELECT id FROM sns_accounts WHERE platform='YOUTUBE' AND handle=?",
            (handle,),
        ).fetchone()
        if acc:
            account_id = acc["id"]
        else:
            cur = conn.execute(
                """
                INSERT INTO sns_accounts
                (platform, handle, display_name, is_own, is_active, token_status, created_at, updated_at)
                VALUES ('YOUTUBE', ?, ?, 0, 1, 'UNCONFIGURED', ?, ?)
                """,
                (handle, handle, now_iso, now_iso),
            )
            account_id = cur.lastrowid

        total_views = 0
        for rec in records:
            vid = rec["content_id"]
            ctype = rec["content_type"]
            permalink = f"https://www.youtube.com/shorts/{vid}" if ctype == "YT_SHORTS" else f"https://www.youtube.com/watch?v={vid}"
            tags = re.findall(r"#([0-9A-Za-z가-힣_]+)", f"{rec['title']} {rec['caption']}")
            conn.execute(
                """
                INSERT INTO sns_contents
                (account_id, platform, content_id, content_type, title, caption, permalink,
                 duration_sec, published_at, cohort, hashtags_json, is_finalized, extra_json, updated_at)
                VALUES (?, 'YOUTUBE', ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, '{"source":"youtube_studio_csv"}', ?)
                ON CONFLICT(platform, content_id) DO UPDATE SET
                    content_type=excluded.content_type,
                    title=excluded.title,
                    caption=CASE WHEN excluded.caption != '' THEN excluded.caption ELSE sns_contents.caption END,
                    duration_sec=excluded.duration_sec,
                    published_at=excluded.published_at,
                    cohort=excluded.cohort,
                    hashtags_json=excluded.hashtags_json,
                    updated_at=excluded.updated_at
                """,
                (
                    account_id,
                    vid,
                    ctype,
                    rec["title"],
                    rec["caption"],
                    permalink,
                    rec["duration_sec"],
                    rec["published_at"],
                    rec["cohort"],
                    json.dumps(tags, ensure_ascii=False),
                    now_iso,
                ),
            )
            cpk = conn.execute(
                "SELECT id FROM sns_contents WHERE platform='YOUTUBE' AND content_id=?",
                (vid,),
            ).fetchone()["id"]
            conn.execute(
                """
                INSERT INTO sns_content_metrics
                (content_pk, captured_at, views, engaged_views, likes, comments, avg_view_pct,
                 avg_watch_time_sec, ctr_pct, follows_gained, is_finalized, raw_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (
                    cpk,
                    now_iso,
                    rec["views"],
                    rec["engaged_views"],
                    rec["likes"],
                    rec["comments"],
                    rec["avg_view_pct"],
                    rec["avg_watch_time_sec"],
                    rec["ctr_pct"],
                    rec["follows_gained"],
                    json.dumps(rec, ensure_ascii=False),
                ),
            )
            total_views += int(rec["views"] or 0)

        if followers_count is not None or records:
            conn.execute(
                """
                INSERT INTO sns_account_snapshots
                (account_id, snapshot_date, followers_count, media_count, total_views, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(account_id, snapshot_date) DO UPDATE SET
                    followers_count=COALESCE(excluded.followers_count, sns_account_snapshots.followers_count),
                    media_count=excluded.media_count,
                    total_views=excluded.total_views
                """,
                (account_id, now_kst.strftime("%Y-%m-%d"), followers_count, len(records), total_views, now_iso),
            )

    return {
        "ok": True,
        "source": "youtube_studio_csv",
        "handle": handle,
        "importedCount": len(records),
        "preCohortCount": sum(1 for r in records if r["cohort"] == "PRE_20260824"),
        "postCohortCount": sum(1 for r in records if r["cohort"] == "POST_20260824"),
    }
