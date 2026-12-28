import csv
import io
import json
import os
import re
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional, Tuple

import httpx
from dotenv import load_dotenv

from collectors.sns_config import KST, load_sns_config
from core.db import STUDIO_DIR, get_conn, write_tx


class ForbiddenInstagramMetricError(ValueError):
    """Raised when a deprecated/forbidden Instagram Graph API metric is requested."""


class InstagramReauthRequiredError(RuntimeError):
    """Raised when Meta Graph API returns Error 190 / Subcode 460."""


def assert_allowed_ig_metrics(metrics: Iterable[str], config: Optional[dict] = None) -> List[str]:
    """
    Code-level guard blocking all deprecated Instagram Graph API metrics
    (impressions, plays, reel_replays, video_views, profile_views, website_clicks,
     email_contacts, phone_call_clicks, get_directions_clicks,
     carousel_album_engagement, carousel_album_saved) BEFORE any HTTP call.
    """
    cfg = (config or load_sns_config()).get("instagram", {})
    forbidden = {m.strip().lower() for m in cfg.get("forbidden_metrics", [])}
    allowed = {m.strip().lower() for m in cfg.get("allowed_metrics", [])}

    cleaned = [str(m).strip() for m in metrics if str(m).strip()]
    bad_forbidden = [m for m in cleaned if m.lower() in forbidden]
    if bad_forbidden:
        raise ForbiddenInstagramMetricError(
            f"폐지된 Instagram 메트릭 호출 차단: {', '.join(bad_forbidden)} (v26.0+ 허용 화이트리스트만 사용 가능)"
        )
    unknown = [m for m in cleaned if allowed and m.lower() not in allowed]
    if unknown:
        raise ForbiddenInstagramMetricError(
            f"허용 화이트리스트 외 Instagram 메트릭 차단: {', '.join(unknown)}"
        )
    return cleaned


def parse_ig_usage_backoff(headers: Dict[str, str], config: Optional[dict] = None) -> Dict[str, Any]:
    """
    Parse Meta X-App-Usage and X-Business-Use-Case-Usage headers.
    Returns max_pct and recommended backoff_sec when > 75%.
    """
    cfg = (config or load_sns_config()).get("instagram", {})
    threshold = float(cfg.get("usage_backoff_threshold_pct", 75.0))
    lower_headers = {str(k).lower(): v for k, v in (headers or {}).items()}

    max_pct = 0.0
    details: Dict[str, Any] = {}

    app_raw = lower_headers.get("x-app-usage")
    if app_raw:
        try:
            obj = json.loads(app_raw) if isinstance(app_raw, str) else app_raw
            vals = [float(obj.get(k, 0) or 0) for k in ("call_count", "total_cputime", "total_time")]
            max_pct = max(max_pct, max(vals) if vals else 0.0)
            details["x_app_usage"] = obj
        except Exception:
            pass

    buc_raw = lower_headers.get("x-business-use-case-usage")
    if buc_raw:
        try:
            obj = json.loads(buc_raw) if isinstance(buc_raw, str) else buc_raw
            if isinstance(obj, dict):
                for entries in obj.values():
                    if isinstance(entries, list):
                        for entry in entries:
                            vals = [
                                float(entry.get(k, 0) or 0)
                                for k in ("call_count", "total_cputime", "total_time")
                            ]
                            max_pct = max(max_pct, max(vals) if vals else 0.0)
            details["x_business_use_case_usage"] = obj
        except Exception:
            pass

    should_backoff = max_pct > threshold
    backoff_sec = 0.0
    if should_backoff:
        # Graduated backoff: 2s at 76%, up to 20s at 95%+
        backoff_sec = round(min(20.0, 2.0 + (max_pct - threshold) * 0.8), 2)

    return {
        "maxPct": round(max_pct, 1),
        "thresholdPct": threshold,
        "shouldBackoff": should_backoff,
        "backoffSec": backoff_sec,
        "details": details,
    }


def compute_is_finalized(published_at: str, now: Optional[datetime] = None, stabilization_days: int = 3) -> int:
    """
    48-hour Instagram metric delay compensation:
    Only mark is_finalized=1 when content age >= T+3 days (stabilization_days).
    """
    if not published_at:
        return 0
    ref = now or datetime.now(KST)
    if ref.tzinfo is None:
        ref = ref.replace(tzinfo=KST)
    pub_dt = _parse_dt(published_at)
    if not pub_dt:
        return 0
    return 1 if (ref - pub_dt) >= timedelta(days=stabilization_days) else 0


def _parse_dt(raw: str) -> Optional[datetime]:
    s = (raw or "").strip()
    if not s:
        return None
    s_norm = s.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(s_norm)
        return dt if dt.tzinfo else dt.replace(tzinfo=KST)
    except ValueError:
        pass
    m = re.match(r"^(\d{4})[-./](\d{1,2})[-./](\d{1,2})", s)
    if m:
        return datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), tzinfo=KST)
    return None


def normalize_ig_media_item(item: Dict[str, Any], now: Optional[datetime] = None, stabilization_days: int = 3) -> Dict[str, Any]:
    """
    Apply defensive normalizations for Instagram Graph API media payloads:
    1) Missing like_count (hidden likes) -> None (never 0)
    2) Missing media_url (copyrighted audio Reels) -> fallback to permalink / thumbnail_url
    3) T+3 day stabilization flag (is_finalized)
    """
    raw_type = str(item.get("media_product_type") or item.get("media_type") or "FEED").upper()
    if raw_type == "REELS" or item.get("media_product_type") == "REELS":
        ctype = "IG_REELS"
    elif raw_type == "CAROUSEL_ALBUM":
        ctype = "IG_CAROUSEL"
    elif raw_type == "STORY":
        ctype = "IG_STORY"
    else:
        ctype = "IG_FEED"

    # Defensive rule #1: like_count absent => None (hidden likes)
    like_count = None
    if "like_count" in item and item["like_count"] is not None:
        like_count = int(item["like_count"])

    # Defensive rule #3: copyrighted audio Reels missing media_url => permalink / thumbnail_url fallback
    permalink = str(item.get("permalink") or "").strip()
    thumbnail_url = str(item.get("thumbnail_url") or "").strip()
    media_url = str(item.get("media_url") or "").strip() or thumbnail_url or permalink

    caption = str(item.get("caption") or "")
    hashtags = re.findall(r"#([0-9A-Za-z가-힣_]+)", caption)
    timestamp = str(item.get("timestamp") or "")
    pub_date = timestamp[:10] if len(timestamp) >= 10 else ""

    return {
        "content_id": str(item.get("id") or ""),
        "content_type": ctype,
        "caption": caption,
        "permalink": permalink,
        "thumbnail_url": thumbnail_url,
        "media_url": media_url,
        "published_at": pub_date,
        "timestamp": timestamp,
        "hashtags": hashtags,
        "like_count": like_count,
        "comments_count": _to_int(item.get("comments_count")),
        "view_count": _to_int(item.get("view_count")),
        "is_finalized": compute_is_finalized(timestamp or pub_date, now=now, stabilization_days=stabilization_days),
    }


def parse_ig_insights_response(
    payload: Dict[str, Any],
    followers_count: Optional[int] = None,
    config: Optional[dict] = None,
) -> Dict[str, Any]:
    """
    Defensive rule #2:
    When followers < 100 and Graph API returns an empty `data: []` array,
    do NOT coerce missing metrics to 0 — return None and mark sample_insufficient=True.
    """
    cfg = (config or load_sns_config()).get("instagram", {})
    min_followers = int(cfg.get("min_followers_for_insights", 100))
    data_list = payload.get("data") if isinstance(payload, dict) else None

    if not data_list:
        insufficient = followers_count is not None and followers_count < min_followers
        return {
            "metrics": {},
            "sampleInsufficient": insufficient or True,
            "sampleStatus": "표본 부족 (팔로워 100명 미만 또는 인사이트 미제공)" if insufficient else "인사이트 데이터 없음",
        }

    metrics: Dict[str, Optional[float]] = {}
    for entry in data_list:
        name = entry.get("name")
        if not name:
            continue
        val = None
        if "total_value" in entry and isinstance(entry["total_value"], dict):
            tv = entry["total_value"]
            if "value" in tv:
                val = tv["value"]
            elif "breakdowns" in tv:
                val = tv["breakdowns"]
        elif "values" in entry and isinstance(entry["values"], list) and entry["values"]:
            val = entry["values"][-1].get("value")
        metrics[name] = val

    return {
        "metrics": metrics,
        "sampleInsufficient": False,
        "sampleStatus": "OK",
    }


def _log_ig_audit(
    endpoint: str,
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
            VALUES ('INSTAGRAM', ?, 'graph_api', 1, ?, ?, ?, ?, ?)
            """,
            (endpoint, status_code, 1 if ok else 0, error_code, detail[:500], datetime.now(KST).isoformat()),
        )


def mark_account_reauth_required(handle: str, db_path: Optional[str] = None) -> None:
    now_iso = datetime.now(KST).isoformat()
    with write_tx(db_path) as conn:
        conn.execute(
            "UPDATE sns_accounts SET token_status='REAUTH_REQUIRED', updated_at=? WHERE platform='INSTAGRAM' AND handle=?",
            (now_iso, handle),
        )


class InstagramCollector:
    """
    Facebook Login / Unified Login (`graph.facebook.com/{version}`) Instagram Graph API collector
    with Business Discovery support and all 8 defensive rules.
    """

    def __init__(
        self,
        access_token: Optional[str] = None,
        ig_user_id: Optional[str] = None,
        db_path: Optional[str] = None,
        config: Optional[dict] = None,
        http_client: Optional[httpx.Client] = None,
        sleep_fn=None,
    ):
        load_dotenv(os.path.join(STUDIO_DIR, ".env"), override=False)
        self.access_token = (
            access_token
            if access_token is not None
            else (os.getenv("META_GRAPH_ACCESS_TOKEN") or os.getenv("IG_ACCESS_TOKEN") or "")
        ).strip()
        self.ig_user_id = (
            ig_user_id
            if ig_user_id is not None
            else (os.getenv("META_IG_BUSINESS_ID") or os.getenv("IG_USER_ID") or "")
        ).strip()
        self.db_path = db_path
        self.config = config or load_sns_config()
        self._http_client = http_client
        self._sleep = sleep_fn or time.sleep

    def publish_image_post(
        self,
        image_url: str,
        caption: str,
        *,
        poll_timeout_s: int = 30,
        poll_interval_s: float = 2.0,
    ) -> Dict[str, Any]:
        """
        Official Instagram Graph API v26.0 single-image publish flow:
        1) POST /{ig_user_id}/media -> creation_id
        2) Poll GET /{creation_id}?fields=status_code up to 30s until FINISHED
        3) POST /{ig_user_id}/media_publish -> post_id (+ optional permalink lookup)
        """
        if not self.access_token or not self.ig_user_id:
            return {
                "ok": False,
                "needsToken": True,
                "error": "META_GRAPH_ACCESS_TOKEN 또는 META_IG_BUSINESS_ID가 설정되지 않았습니다.",
            }

        base = "https://graph.facebook.com/v26.0"
        own_client = self._http_client is None
        client = self._http_client or httpx.Client(http1=True, http2=False, timeout=20.0)
        try:
            # 1) Create media container
            r1 = client.post(
                f"{base}/{self.ig_user_id}/media",
                data={
                    "image_url": image_url,
                    "caption": caption,
                    "access_token": self.access_token,
                },
            )
            b1 = r1.json() if r1.content else {}
            if r1.status_code != 200 or "id" not in b1:
                _log_ig_audit("media_create", r1.status_code, False, str((b1.get("error") or {}).get("code", "")), str(b1)[:300], db_path=self.db_path)
                return {"ok": False, "stage": "media_create", "statusCode": r1.status_code, "error": b1.get("error") or b1}

            creation_id = str(b1["id"])

            # 2) Poll container status until FINISHED (max poll_timeout_s)
            deadline = time.monotonic() + max(1, int(poll_timeout_s))
            status_code_val = "IN_PROGRESS"
            while time.monotonic() < deadline:
                rs = client.get(
                    f"{base}/{creation_id}",
                    params={"fields": "status_code", "access_token": self.access_token},
                )
                bs = rs.json() if rs.content else {}
                status_code_val = str(bs.get("status_code") or "").upper()
                if status_code_val == "FINISHED":
                    break
                if status_code_val in ("ERROR", "EXPIRED"):
                    _log_ig_audit("media_status", rs.status_code, False, status_code_val, str(bs)[:300], db_path=self.db_path)
                    return {"ok": False, "stage": "media_status", "creationId": creation_id, "statusCodeVal": status_code_val, "error": bs}
                self._sleep(poll_interval_s)

            if status_code_val != "FINISHED":
                return {"ok": False, "stage": "media_status_timeout", "creationId": creation_id, "statusCodeVal": status_code_val, "error": "컨테이너 처리 시간(30초) 초과"}

            # 3) Publish container
            r2 = client.post(
                f"{base}/{self.ig_user_id}/media_publish",
                data={"creation_id": creation_id, "access_token": self.access_token},
            )
            b2 = r2.json() if r2.content else {}
            if r2.status_code != 200 or "id" not in b2:
                _log_ig_audit("media_publish", r2.status_code, False, str((b2.get("error") or {}).get("code", "")), str(b2)[:300], db_path=self.db_path)
                return {"ok": False, "stage": "media_publish", "creationId": creation_id, "statusCode": r2.status_code, "error": b2.get("error") or b2}

            post_id = str(b2["id"])
            permalink = ""
            try:
                rp = client.get(
                    f"{base}/{post_id}",
                    params={"fields": "permalink", "access_token": self.access_token},
                )
                if rp.status_code == 200:
                    permalink = str((rp.json() or {}).get("permalink") or "")
            except Exception:
                pass

            _log_ig_audit("media_publish", 200, True, "", f"post_id={post_id}", db_path=self.db_path)
            return {
                "ok": True,
                "id": post_id,
                "postId": post_id,
                "creationId": creation_id,
                "permalink": permalink,
            }
        except Exception as exc:
            return {"ok": False, "error": str(exc)}
        finally:
            if own_client:
                client.close()

    def publish_carousel_post(
        self,
        image_urls: List[str],
        caption: str,
        *,
        poll_timeout_s: int = 45,
        poll_interval_s: float = 2.0,
    ) -> Dict[str, Any]:
        """
        Official Instagram Graph API v26.0 Multi-Photo Carousel (2~6 photos):
        1) POST /{ig_user_id}/media (is_carousel_item=true) for each photo
        2) POST /{ig_user_id}/media (media_type=CAROUSEL, children=id1,id2,...)
        3) Poll GET /{carousel_id}?fields=status_code until FINISHED
        4) POST /{ig_user_id}/media_publish -> postId & permalink
        """
        clean_urls = [str(u).strip() for u in (image_urls or []) if str(u).strip()][:6]
        if len(clean_urls) == 1:
            return self.publish_image_post(clean_urls[0], caption, poll_timeout_s=poll_timeout_s, poll_interval_s=poll_interval_s)
        if len(clean_urls) < 2:
            return {"ok": False, "error": "캐러셀 발행을 위해 최소 2장의 공개 HTTPS JPEG URL이 필요합니다."}
        if not self.access_token or not self.ig_user_id:
            return {"ok": False, "needsToken": True, "error": "META_GRAPH_ACCESS_TOKEN 또는 META_IG_BUSINESS_ID가 설정되지 않았습니다."}

        base = "https://graph.facebook.com/v26.0"
        own_client = self._http_client is None
        client = self._http_client or httpx.Client(http1=True, http2=False, timeout=25.0)
        try:
            child_ids: List[str] = []
            for idx, url in enumerate(clean_urls):
                rc = client.post(
                    f"{base}/{self.ig_user_id}/media",
                    data={
                        "image_url": url,
                        "is_carousel_item": "true",
                        "access_token": self.access_token,
                    },
                )
                bc = rc.json() if rc.content else {}
                if rc.status_code != 200 or "id" not in bc:
                    return {"ok": False, "stage": f"carousel_child_{idx}", "statusCode": rc.status_code, "error": bc.get("error") or bc}
                child_ids.append(str(bc["id"]))

            # Create parent CAROUSEL container
            rp_parent = client.post(
                f"{base}/{self.ig_user_id}/media",
                data={
                    "media_type": "CAROUSEL",
                    "children": ",".join(child_ids),
                    "caption": caption,
                    "access_token": self.access_token,
                },
            )
            bp = rp_parent.json() if rp_parent.content else {}
            if rp_parent.status_code != 200 or "id" not in bp:
                return {"ok": False, "stage": "carousel_parent", "statusCode": rp_parent.status_code, "error": bp.get("error") or bp}
            carousel_id = str(bp["id"])

            # Poll until FINISHED
            deadline = time.monotonic() + max(1, int(poll_timeout_s))
            status_val = "IN_PROGRESS"
            while time.monotonic() < deadline:
                rs = client.get(
                    f"{base}/{carousel_id}",
                    params={"fields": "status_code", "access_token": self.access_token},
                )
                bs = rs.json() if rs.content else {}
                status_val = str(bs.get("status_code") or "").upper()
                if status_val == "FINISHED":
                    break
                if status_val in ("ERROR", "EXPIRED"):
                    return {"ok": False, "stage": "carousel_status", "carouselId": carousel_id, "statusCodeVal": status_val, "error": bs}
                self._sleep(poll_interval_s)

            if status_val != "FINISHED":
                return {"ok": False, "stage": "carousel_timeout", "carouselId": carousel_id, "error": "캐러셀 컨테이너 처리 시간 초과"}

            rpub = client.post(
                f"{base}/{self.ig_user_id}/media_publish",
                data={"creation_id": carousel_id, "access_token": self.access_token},
            )
            bpub = rpub.json() if rpub.content else {}
            if rpub.status_code != 200 or "id" not in bpub:
                return {"ok": False, "stage": "carousel_publish", "statusCode": rpub.status_code, "error": bpub.get("error") or bpub}

            post_id = str(bpub["id"])
            permalink = ""
            try:
                rl = client.get(f"{base}/{post_id}", params={"fields": "permalink", "access_token": self.access_token})
                if rl.status_code == 200:
                    permalink = str((rl.json() or {}).get("permalink") or "")
            except Exception:
                pass

            _log_ig_audit("carousel_publish", 200, True, "", f"post_id={post_id} photos={len(child_ids)}", db_path=self.db_path)
            return {
                "ok": True,
                "id": post_id,
                "postId": post_id,
                "carouselId": carousel_id,
                "photoCount": len(child_ids),
                "permalink": permalink,
            }
        except Exception as exc:
            return {"ok": False, "error": str(exc)}
        finally:
            if own_client:
                client.close()

    @property
    def api_version(self) -> str:
        return self.config.get("instagram", {}).get("graph_api_version", "v26.0")

    def publish_image_post(
        self,
        image_url: str,
        caption: str,
        *,
        poll_timeout_s: int = 30,
        poll_interval_s: float = 2.0,
    ) -> Dict[str, Any]:
        """
        Official Instagram Graph API v26.0 single-image publish flow:
        1) POST /{ig_user_id}/media -> creation_id
        2) Poll GET /{creation_id}?fields=status_code up to 30s until FINISHED
        3) POST /{ig_user_id}/media_publish -> post_id (+ optional permalink lookup)
        """
        if not self.access_token or not self.ig_user_id:
            return {
                "ok": False,
                "needsToken": True,
                "error": "META_GRAPH_ACCESS_TOKEN 또는 META_IG_BUSINESS_ID가 설정되지 않았습니다.",
            }

        base = "https://graph.facebook.com/v26.0"
        own_client = self._http_client is None
        client = self._http_client or httpx.Client(http1=True, http2=False, timeout=20.0)
        try:
            # 1) Create media container
            r1 = client.post(
                f"{base}/{self.ig_user_id}/media",
                data={
                    "image_url": image_url,
                    "caption": caption,
                    "access_token": self.access_token,
                },
            )
            b1 = r1.json() if r1.content else {}
            if r1.status_code != 200 or "id" not in b1:
                _log_ig_audit("media_create", r1.status_code, False, str((b1.get("error") or {}).get("code", "")), str(b1)[:300], db_path=self.db_path)
                return {"ok": False, "stage": "media_create", "statusCode": r1.status_code, "error": b1.get("error") or b1}

            creation_id = str(b1["id"])

            # 2) Poll container status until FINISHED (max poll_timeout_s)
            deadline = time.monotonic() + max(1, int(poll_timeout_s))
            status_code_val = "IN_PROGRESS"
            while time.monotonic() < deadline:
                rs = client.get(
                    f"{base}/{creation_id}",
                    params={"fields": "status_code", "access_token": self.access_token},
                )
                bs = rs.json() if rs.content else {}
                status_code_val = str(bs.get("status_code") or "").upper()
                if status_code_val == "FINISHED":
                    break
                if status_code_val in ("ERROR", "EXPIRED"):
                    _log_ig_audit("media_status", rs.status_code, False, status_code_val, str(bs)[:300], db_path=self.db_path)
                    return {"ok": False, "stage": "media_status", "creationId": creation_id, "statusCodeVal": status_code_val, "error": bs}
                self._sleep(poll_interval_s)

            if status_code_val != "FINISHED":
                return {"ok": False, "stage": "media_status_timeout", "creationId": creation_id, "statusCodeVal": status_code_val, "error": "컨테이너 처리 시간(30초) 초과"}

            # 3) Publish container
            r2 = client.post(
                f"{base}/{self.ig_user_id}/media_publish",
                data={"creation_id": creation_id, "access_token": self.access_token},
            )
            b2 = r2.json() if r2.content else {}
            if r2.status_code != 200 or "id" not in b2:
                _log_ig_audit("media_publish", r2.status_code, False, str((b2.get("error") or {}).get("code", "")), str(b2)[:300], db_path=self.db_path)
                return {"ok": False, "stage": "media_publish", "creationId": creation_id, "statusCode": r2.status_code, "error": b2.get("error") or b2}

            post_id = str(b2["id"])
            permalink = ""
            try:
                rp = client.get(
                    f"{base}/{post_id}",
                    params={"fields": "permalink", "access_token": self.access_token},
                )
                if rp.status_code == 200:
                    permalink = str((rp.json() or {}).get("permalink") or "")
            except Exception:
                pass

            _log_ig_audit("media_publish", 200, True, "", f"post_id={post_id}", db_path=self.db_path)
            return {
                "ok": True,
                "id": post_id,
                "postId": post_id,
                "creationId": creation_id,
                "permalink": permalink,
            }
        except Exception as exc:
            return {"ok": False, "error": str(exc)}
        finally:
            if own_client:
                client.close()

    def publish_carousel_post(
        self,
        image_urls: List[str],
        caption: str,
        *,
        poll_timeout_s: int = 45,
        poll_interval_s: float = 2.0,
    ) -> Dict[str, Any]:
        """
        Official Instagram Graph API v26.0 Multi-Photo Carousel (2~6 photos):
        1) POST /{ig_user_id}/media (is_carousel_item=true) for each photo
        2) POST /{ig_user_id}/media (media_type=CAROUSEL, children=id1,id2,...)
        3) Poll GET /{carousel_id}?fields=status_code until FINISHED
        4) POST /{ig_user_id}/media_publish -> postId & permalink
        """
        clean_urls = [str(u).strip() for u in (image_urls or []) if str(u).strip()][:6]
        if len(clean_urls) == 1:
            return self.publish_image_post(clean_urls[0], caption, poll_timeout_s=poll_timeout_s, poll_interval_s=poll_interval_s)
        if len(clean_urls) < 2:
            return {"ok": False, "error": "캐러셀 발행을 위해 최소 2장의 공개 HTTPS JPEG URL이 필요합니다."}
        if not self.access_token or not self.ig_user_id:
            return {"ok": False, "needsToken": True, "error": "META_GRAPH_ACCESS_TOKEN 또는 META_IG_BUSINESS_ID가 설정되지 않았습니다."}

        base = "https://graph.facebook.com/v26.0"
        own_client = self._http_client is None
        client = self._http_client or httpx.Client(http1=True, http2=False, timeout=25.0)
        try:
            child_ids: List[str] = []
            for idx, url in enumerate(clean_urls):
                rc = client.post(
                    f"{base}/{self.ig_user_id}/media",
                    data={
                        "image_url": url,
                        "is_carousel_item": "true",
                        "access_token": self.access_token,
                    },
                )
                bc = rc.json() if rc.content else {}
                if rc.status_code != 200 or "id" not in bc:
                    return {"ok": False, "stage": f"carousel_child_{idx}", "statusCode": rc.status_code, "error": bc.get("error") or bc}
                child_ids.append(str(bc["id"]))

            # Create parent CAROUSEL container
            rp_parent = client.post(
                f"{base}/{self.ig_user_id}/media",
                data={
                    "media_type": "CAROUSEL",
                    "children": ",".join(child_ids),
                    "caption": caption,
                    "access_token": self.access_token,
                },
            )
            bp = rp_parent.json() if rp_parent.content else {}
            if rp_parent.status_code != 200 or "id" not in bp:
                return {"ok": False, "stage": "carousel_parent", "statusCode": rp_parent.status_code, "error": bp.get("error") or bp}
            carousel_id = str(bp["id"])

            # Poll until FINISHED
            deadline = time.monotonic() + max(1, int(poll_timeout_s))
            status_val = "IN_PROGRESS"
            while time.monotonic() < deadline:
                rs = client.get(
                    f"{base}/{carousel_id}",
                    params={"fields": "status_code", "access_token": self.access_token},
                )
                bs = rs.json() if rs.content else {}
                status_val = str(bs.get("status_code") or "").upper()
                if status_val == "FINISHED":
                    break
                if status_val in ("ERROR", "EXPIRED"):
                    return {"ok": False, "stage": "carousel_status", "carouselId": carousel_id, "statusCodeVal": status_val, "error": bs}
                self._sleep(poll_interval_s)

            if status_val != "FINISHED":
                return {"ok": False, "stage": "carousel_timeout", "carouselId": carousel_id, "error": "캐러셀 컨테이너 처리 시간 초과"}

            rpub = client.post(
                f"{base}/{self.ig_user_id}/media_publish",
                data={"creation_id": carousel_id, "access_token": self.access_token},
            )
            bpub = rpub.json() if rpub.content else {}
            if rpub.status_code != 200 or "id" not in bpub:
                return {"ok": False, "stage": "carousel_publish", "statusCode": rpub.status_code, "error": bpub.get("error") or bpub}

            post_id = str(bpub["id"])
            permalink = ""
            try:
                rl = client.get(f"{base}/{post_id}", params={"fields": "permalink", "access_token": self.access_token})
                if rl.status_code == 200:
                    permalink = str((rl.json() or {}).get("permalink") or "")
            except Exception:
                pass

            _log_ig_audit("carousel_publish", 200, True, "", f"post_id={post_id} photos={len(child_ids)}", db_path=self.db_path)
            return {
                "ok": True,
                "id": post_id,
                "postId": post_id,
                "carouselId": carousel_id,
                "photoCount": len(child_ids),
                "permalink": permalink,
            }
        except Exception as exc:
            return {"ok": False, "error": str(exc)}
        finally:
            if own_client:
                client.close()

    @property
    def base_url(self) -> str:
        root = self.config.get("instagram", {}).get("graph_base_url", "https://graph.facebook.com").rstrip("/")
        return f"{root}/{self.api_version}"

    def is_configured(self) -> Dict[str, Any]:
        return {
            "graphApiConfigured": bool(self.access_token and self.ig_user_id),
            "graphApiVersion": self.api_version,
        }

    def _graph_get(
        self,
        path: str,
        params: Optional[dict] = None,
        account_handle: str = "@insil_van",
    ) -> Tuple[dict, Dict[str, Any]]:
        url = f"{self.base_url}/{path.lstrip('/')}"
        req_params = dict(params or {})
        req_params["access_token"] = self.access_token

        client = self._http_client or httpx.Client(http1=True, http2=False, follow_redirects=True, timeout=15.0)
        close_after = self._http_client is None
        try:
            resp = client.get(url, params=req_params)
            usage = parse_ig_usage_backoff(dict(resp.headers), self.config)
            data = resp.json() if resp.content else {}

            if resp.status_code != 200 or (isinstance(data, dict) and "error" in data):
                err = (data.get("error") or {}) if isinstance(data, dict) else {}
                err_code = err.get("code")
                subcode = err.get("error_subcode")
                msg = str(err.get("message", resp.text[:300]))
                _log_ig_audit(path, resp.status_code, False, f"{err_code}/{subcode}", msg, self.db_path)

                # Defensive rule #5: Error 190 / Subcode 460 -> REAUTH_REQUIRED
                if int(err_code or 0) == 190 and (int(subcode or 0) == 460 or subcode is None):
                    mark_account_reauth_required(account_handle, self.db_path)
                    raise InstagramReauthRequiredError(
                        f"Instagram 토큰 재인증 필요 (Error {err_code}/Subcode {subcode}): {msg}"
                    )
                raise RuntimeError(f"Instagram Graph API 오류 ({path}, HTTP {resp.status_code}): {msg}")

            _log_ig_audit(path, resp.status_code, True, "", f"usage={usage['maxPct']}%", self.db_path)
            # Defensive rule #6: Auto backoff when X-App-Usage / X-Business-Use-Case-Usage > 75%
            if usage["shouldBackoff"] and usage["backoffSec"] > 0:
                self._sleep(usage["backoffSec"])
            return data, usage
        finally:
            if close_after:
                client.close()

    def build_insights_params(
        self,
        metrics: Iterable[str],
        period: str = "day",
        metric_type: Optional[str] = None,
        breakdown: Optional[str] = None,
    ) -> dict:
        """
        Validate allowed metrics & enforce defensive rule #4:
        `breakdown` is strictly permitted only with `metric_type='total_value'`.
        """
        safe_metrics = assert_allowed_ig_metrics(metrics, self.config)
        params: Dict[str, Any] = {"metric": ",".join(safe_metrics), "period": period}
        if breakdown:
            if metric_type and metric_type != "total_value":
                raise ValueError("Instagram Graph API에서 breakdown 조회는 metric_type='total_value' 전용입니다.")
            params["metric_type"] = "total_value"
            params["breakdown"] = breakdown
        elif metric_type:
            params["metric_type"] = metric_type
        return params

    def fetch_media_insights(
        self,
        media_id: str,
        metrics: Iterable[str],
        followers_count: Optional[int] = None,
        breakdown: Optional[str] = None,
        account_handle: str = "@insil_van",
    ) -> Dict[str, Any]:
        params = self.build_insights_params(
            metrics=metrics,
            period="lifetime",
            metric_type="total_value" if breakdown else None,
            breakdown=breakdown,
        )
        data, usage = self._graph_get(f"{media_id}/insights", params=params, account_handle=account_handle)
        parsed = parse_ig_insights_response(data, followers_count=followers_count, config=self.config)
        parsed["usage"] = usage
        return parsed

    def fetch_account_insights(
        self,
        metrics: Iterable[str],
        followers_count: Optional[int] = None,
        period: str = "day",
        breakdown: Optional[str] = None,
        account_handle: str = "@insil_van",
    ) -> Dict[str, Any]:
        params = self.build_insights_params(
            metrics=metrics,
            period=period,
            metric_type="total_value",
            breakdown=breakdown,
        )
        data, usage = self._graph_get(f"{self.ig_user_id}/insights", params=params, account_handle=account_handle)
        parsed = parse_ig_insights_response(data, followers_count=followers_count, config=self.config)
        parsed["usage"] = usage
        return parsed

    def fetch_business_discovery(self, target_username: str, limit: int = 25) -> Dict[str, Any]:
        """
        Competitor public profile & media lookup via Business Discovery API
        (includes Reels `view_count`).
        """
        uname = target_username.strip().lstrip("@")
        fields = (
            f"business_discovery.username({uname}){{"
            f"id,username,name,followers_count,follows_count,media_count,"
            f"media.limit({int(limit)}){{id,caption,media_type,media_product_type,permalink,thumbnail_url,media_url,timestamp,like_count,comments_count,view_count}}"
            f"}}"
        )
        data, usage = self._graph_get(self.ig_user_id, params={"fields": fields})
        bd = data.get("business_discovery") or {}
        media_items = [
            normalize_ig_media_item(m, stabilization_days=int(self.config.get("instagram", {}).get("stabilization_days", 3)))
            for m in ((bd.get("media") or {}).get("data") or [])
        ]
        return {
            "ok": True,
            "handle": f"@{bd.get('username', uname)}",
            "externalId": bd.get("id", ""),
            "displayName": bd.get("name", uname),
            "followersCount": _to_int(bd.get("followers_count")),
            "followingCount": _to_int(bd.get("follows_count")),
            "mediaCount": _to_int(bd.get("media_count")) or len(media_items),
            "media": media_items,
            "usage": usage,
        }

    def sync_own_account(self, handle: str = "@insil_van", limit: int = 30) -> Dict[str, Any]:
        if not self.access_token or not self.ig_user_id:
            return {
                "ok": False,
                "mode": "unconfigured",
                "message": "IG_ACCESS_TOKEN 또는 IG_USER_ID가 .env에 설정되지 않았습니다. Meta Business Suite CSV 업로드(/api/sns/ig/import-csv)를 사용하거나 토큰을 등록하세요.",
                "handle": handle,
            }

        profile, _ = self._graph_get(
            self.ig_user_id,
            params={"fields": "id,username,name,followers_count,follows_count,media_count"},
            account_handle=handle,
        )
        followers = _to_int(profile.get("followers_count"))
        following = _to_int(profile.get("follows_count"))
        media_cnt = _to_int(profile.get("media_count")) or 0

        media_resp, _ = self._graph_get(
            f"{self.ig_user_id}/media",
            params={
                "fields": "id,caption,media_type,media_product_type,permalink,thumbnail_url,media_url,timestamp,like_count,comments_count",
                "limit": int(limit),
            },
            account_handle=handle,
        )
        raw_media = media_resp.get("data") or []
        stab_days = int(self.config.get("instagram", {}).get("stabilization_days", 3))
        now_kst = datetime.now(KST)
        now_iso = now_kst.isoformat()

        # Account-level conversion metrics (strictly allowed whitelist; degrade gracefully if insights scope not granted yet)
        skip_insights = os.getenv("META_SKIP_INSIGHTS", "0").strip().lower() in ("1", "true", "yes", "on")
        insights_warning = ""
        if skip_insights:
            insights_warning = "META_SKIP_INSIGHTS=1 (instagram_manage_insights 권한 추가 전 임시 스킵)"
            acct_insights = {"ok": False, "skipped": True, "metrics": {}, "warning": insights_warning}
        else:
            try:
                acct_insights = self.fetch_account_insights(
                    metrics=["reach", "accounts_engaged", "profile_links_taps", "follows_and_unfollows"],
                    followers_count=followers,
                    account_handle=handle,
                )
            except InstagramReauthRequiredError:
                raise
            except Exception as exc:
                insights_warning = str(exc)[:220]
                acct_insights = {"ok": False, "metrics": {}, "warning": insights_warning}

        with write_tx(self.db_path) as conn:
            acc = conn.execute(
                "SELECT id FROM sns_accounts WHERE platform='INSTAGRAM' AND handle=?",
                (handle,),
            ).fetchone()
            if acc:
                account_id = acc["id"]
                conn.execute(
                    "UPDATE sns_accounts SET external_id=?, display_name=?, token_status='OK', updated_at=? WHERE id=?",
                    (self.ig_user_id, profile.get("name") or handle, now_iso, account_id),
                )
            else:
                cur = conn.execute(
                    """
                    INSERT INTO sns_accounts
                    (platform, handle, external_id, display_name, is_own, is_active, token_status, created_at, updated_at)
                    VALUES ('INSTAGRAM', ?, ?, ?, 1, 1, 'OK', ?, ?)
                    """,
                    (handle, self.ig_user_id, profile.get("name") or handle, now_iso, now_iso),
                )
                account_id = cur.lastrowid

            total_views = 0
            synced = 0
            for raw in raw_media:
                norm = normalize_ig_media_item(raw, now=now_kst, stabilization_days=stab_days)
                if norm["content_type"] == "IG_REELS":
                    m_list = [
                        "views",
                        "reach",
                        "saved",
                        "shares",
                        "reposts",
                        "reels_skip_rate",
                        "ig_reels_avg_watch_time",
                        "ig_reels_video_view_total_time",
                    ]
                else:
                    m_list = ["views", "reach", "saved", "shares", "reposts"]

                mvals: Dict[str, Any] = {}
                if not skip_insights and not ("(#10)" in insights_warning or "permission" in insights_warning.lower()):
                    try:
                        ins = self.fetch_media_insights(
                            norm["content_id"],
                            metrics=m_list,
                            followers_count=followers,
                            account_handle=handle,
                        )
                        mvals = ins.get("metrics") or {}
                    except Exception:
                        mvals = {}

                conn.execute(
                    """
                    INSERT INTO sns_contents
                    (account_id, platform, content_id, content_type, title, caption, permalink,
                     thumbnail_url, media_url, published_at, cohort, hashtags_json, is_finalized, updated_at)
                    VALUES (?, 'INSTAGRAM', ?, ?, ?, ?, ?, ?, ?, ?, 'N/A', ?, ?, ?)
                    ON CONFLICT(platform, content_id) DO UPDATE SET
                        content_type=excluded.content_type,
                        caption=excluded.caption,
                        permalink=excluded.permalink,
                        thumbnail_url=excluded.thumbnail_url,
                        media_url=excluded.media_url,
                        hashtags_json=excluded.hashtags_json,
                        is_finalized=excluded.is_finalized,
                        updated_at=excluded.updated_at
                    """,
                    (
                        account_id,
                        norm["content_id"],
                        norm["content_type"],
                        norm["caption"].splitlines()[0][:80] if norm["caption"] else norm["content_id"],
                        norm["caption"],
                        norm["permalink"],
                        norm["thumbnail_url"],
                        norm["media_url"],
                        norm["published_at"],
                        json.dumps(norm["hashtags"], ensure_ascii=False),
                        norm["is_finalized"],
                        now_iso,
                    ),
                )
                cpk = conn.execute(
                    "SELECT id FROM sns_contents WHERE platform='INSTAGRAM' AND content_id=?",
                    (norm["content_id"],),
                ).fetchone()["id"]

                views_v = _to_int(mvals.get("views")) or norm.get("view_count")
                reach_v = _to_int(mvals.get("reach"))
                avg_wt_ms = _to_float(mvals.get("ig_reels_avg_watch_time"))
                tot_wt_ms = _to_float(mvals.get("ig_reels_video_view_total_time"))

                conn.execute(
                    """
                    INSERT INTO sns_content_metrics
                    (content_pk, captured_at, views, reach, likes, comments, saved, shares, reposts,
                     avg_watch_time_sec, video_view_total_time_sec, reels_skip_rate, is_finalized, raw_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        cpk,
                        now_iso,
                        views_v,
                        reach_v,
                        norm["like_count"],  # stays None if hidden!
                        norm["comments_count"],
                        _to_int(mvals.get("saved")),
                        _to_int(mvals.get("shares")),
                        _to_int(mvals.get("reposts")),
                        round(avg_wt_ms / 1000.0, 2) if avg_wt_ms and avg_wt_ms > 100 else avg_wt_ms,
                        round(tot_wt_ms / 1000.0, 2) if tot_wt_ms and tot_wt_ms > 100 else tot_wt_ms,
                        _to_float(mvals.get("reels_skip_rate")),
                        norm["is_finalized"],
                        json.dumps({"media": raw, "insights": mvals}, ensure_ascii=False),
                    ),
                )
                total_views += int(views_v or 0)
                synced += 1

            conn.execute(
                """
                INSERT INTO sns_account_snapshots
                (account_id, snapshot_date, followers_count, following_count, media_count, total_views, raw_metrics_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(account_id, snapshot_date) DO UPDATE SET
                    followers_count=excluded.followers_count,
                    following_count=excluded.following_count,
                    media_count=excluded.media_count,
                    total_views=excluded.total_views,
                    raw_metrics_json=excluded.raw_metrics_json
                """,
                (
                    account_id,
                    now_kst.strftime("%Y-%m-%d"),
                    followers,
                    following,
                    media_cnt,
                    total_views,
                    json.dumps(acct_insights, ensure_ascii=False),
                    now_iso,
                ),
            )

        return {
            "ok": True,
            "mode": "api",
            "apiVersion": self.api_version,
            "handle": handle,
            "followers": followers,
            "syncedMedia": synced,
            "sampleInsufficient": acct_insights.get("sampleInsufficient", False),
            "insightsSkipped": skip_insights,
            "insightsWarning": insights_warning,
        }

    def snapshot_active_stories(self, handle: str = "@insil_van") -> Dict[str, Any]:
        """6-hour Story snapshot job before 24-hour story expiration."""
        if not self.access_token or not self.ig_user_id:
            return {"ok": False, "skipped": True, "reason": "IG credentials not configured"}

        stories_resp, _ = self._graph_get(
            f"{self.ig_user_id}/stories",
            params={"fields": "id,caption,media_type,permalink,thumbnail_url,media_url,timestamp"},
            account_handle=handle,
        )
        stories = stories_resp.get("data") or []
        now_iso = datetime.now(KST).isoformat()
        captured = 0

        with write_tx(self.db_path) as conn:
            acc = conn.execute(
                "SELECT id FROM sns_accounts WHERE platform='INSTAGRAM' AND handle=?",
                (handle,),
            ).fetchone()
            if not acc:
                return {"ok": False, "reason": "Account not found"}
            account_id = acc["id"]

            for st in stories:
                st["media_product_type"] = "STORY"
                norm = normalize_ig_media_item(st)
                try:
                    ins = self.fetch_media_insights(
                        norm["content_id"],
                        metrics=["views", "reach", "shares", "link_clicks"],
                        account_handle=handle,
                    )
                    mvals = ins.get("metrics") or {}
                except Exception:
                    mvals = {}

                conn.execute(
                    """
                    INSERT INTO sns_contents
                    (account_id, platform, content_id, content_type, title, caption, permalink,
                     thumbnail_url, media_url, published_at, cohort, hashtags_json, is_finalized, updated_at)
                    VALUES (?, 'INSTAGRAM', ?, 'IG_STORY', ?, ?, ?, ?, ?, ?, 'N/A', '[]', 0, ?)
                    ON CONFLICT(platform, content_id) DO UPDATE SET updated_at=excluded.updated_at
                    """,
                    (
                        account_id,
                        norm["content_id"],
                        (norm["caption"] or "Instagram Story")[:80],
                        norm["caption"],
                        norm["permalink"],
                        norm["thumbnail_url"],
                        norm["media_url"],
                        norm["published_at"],
                        now_iso,
                    ),
                )
                cpk = conn.execute(
                    "SELECT id FROM sns_contents WHERE platform='INSTAGRAM' AND content_id=?",
                    (norm["content_id"],),
                ).fetchone()["id"]
                conn.execute(
                    """
                    INSERT INTO sns_content_metrics
                    (content_pk, captured_at, views, reach, shares, link_clicks, is_finalized, raw_json)
                    VALUES (?, ?, ?, ?, ?, ?, 0, ?)
                    """,
                    (
                        cpk,
                        now_iso,
                        _to_int(mvals.get("views")),
                        _to_int(mvals.get("reach")),
                        _to_int(mvals.get("shares")),
                        _to_int(mvals.get("link_clicks")),
                        json.dumps(mvals, ensure_ascii=False),
                    ),
                )
                captured += 1

        return {"ok": True, "capturedStories": captured, "capturedAt": now_iso}


# --- Meta Business Suite CSV Fallback Parser ---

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


def parse_meta_business_csv(raw_bytes: bytes, config: Optional[dict] = None) -> List[Dict[str, Any]]:
    """
    Parse Meta Business Suite Instagram CSV export (Korean or English headers).
    Preserves hidden likes as None and computes T+3 day stabilization flag.
    """
    text = None
    for enc in ("utf-8-sig", "utf-8", "cp949", "euc-kr"):
        try:
            text = raw_bytes.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise ValueError("Meta Business Suite CSV 인코딩을 해석할 수 없습니다 (UTF-8 또는 CP949 필요).")

    cfg = config or load_sns_config()
    stab_days = int(cfg.get("instagram", {}).get("stabilization_days", 3))
    reader = csv.DictReader(io.StringIO(text))
    records: List[Dict[str, Any]] = []

    for idx, row in enumerate(reader, 1):
        cid = _pick_col(row, ["게시물 ID", "Post ID", "content_id", "ID"])
        caption = _pick_col(row, ["설명", "Description", "캡션", "Caption"])
        permalink = _pick_col(row, ["고유 링크", "Permalink", "URL", "permalink"])
        if not cid and not caption and not permalink:
            continue
        if not cid:
            cid = f"csv_ig_{idx}"

        ptype_raw = _pick_col(row, ["게시물 유형", "Post type", "유형", "Type", "content_type"]).upper()
        if "REEL" in ptype_raw or "릴스" in ptype_raw:
            ctype = "IG_REELS"
        elif "CAROUSEL" in ptype_raw or "슬라이드" in ptype_raw or "캐러셀" in ptype_raw:
            ctype = "IG_CAROUSEL"
        elif "STORY" in ptype_raw or "스토리" in ptype_raw:
            ctype = "IG_STORY"
        else:
            ctype = "IG_FEED"

        pub_raw = _pick_col(row, ["게시 시간", "Publish time", "게시일", "Date", "published_at"])
        pub_dt = _parse_dt(pub_raw)
        pub_date = pub_dt.strftime("%Y-%m-%d") if pub_dt else ""
        hashtags = re.findall(r"#([0-9A-Za-z가-힣_]+)", caption)

        records.append({
            "content_id": cid,
            "content_type": ctype,
            "title": caption.splitlines()[0][:80] if caption else cid,
            "caption": caption,
            "permalink": permalink,
            "published_at": pub_date,
            "hashtags": hashtags,
            "views": _to_int(_pick_col(row, ["조회수", "Views", "views"])),
            "reach": _to_int(_pick_col(row, ["도달", "Reach", "reach"])),
            "likes": _to_int(_pick_col(row, ["좋아요", "Likes", "likes"])),
            "comments": _to_int(_pick_col(row, ["댓글", "Comments", "comments"])),
            "saved": _to_int(_pick_col(row, ["저장", "Saves", "saved"])),
            "shares": _to_int(_pick_col(row, ["공유", "Shares", "shares"])),
            "reposts": _to_int(_pick_col(row, ["리포스트", "Reposts", "reposts"])),
            "reels_skip_rate": _to_float(_pick_col(row, ["스킵률", "Skip rate", "reels_skip_rate"])),
            "avg_watch_time_sec": _to_float(_pick_col(row, ["평균 시청 시간", "Average watch time", "avg_watch_time_sec"])),
            "profile_links_taps": _to_int(_pick_col(row, ["프로필 링크 탭", "Profile links taps", "profile_links_taps"])),
            "follows_gained": _to_int(_pick_col(row, ["팔로우", "Follows", "follows_gained"])),
            "link_clicks": _to_int(_pick_col(row, ["링크 클릭", "Link clicks", "link_clicks"])),
            "is_finalized": compute_is_finalized(pub_raw or pub_date, stabilization_days=stab_days),
        })
    return records


def import_meta_business_csv(
    raw_bytes: bytes,
    handle: str = "@insil_van",
    followers_count: Optional[int] = None,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    cfg = load_sns_config()
    records = parse_meta_business_csv(raw_bytes, cfg)
    now_kst = datetime.now(KST)
    now_iso = now_kst.isoformat()

    with write_tx(db_path) as conn:
        acc = conn.execute(
            "SELECT id FROM sns_accounts WHERE platform='INSTAGRAM' AND handle=?",
            (handle,),
        ).fetchone()
        if acc:
            account_id = acc["id"]
        else:
            cur = conn.execute(
                """
                INSERT INTO sns_accounts
                (platform, handle, display_name, is_own, is_active, token_status, created_at, updated_at)
                VALUES ('INSTAGRAM', ?, ?, 0, 1, 'UNCONFIGURED', ?, ?)
                """,
                (handle, handle, now_iso, now_iso),
            )
            account_id = cur.lastrowid

        total_views = 0
        for rec in records:
            conn.execute(
                """
                INSERT INTO sns_contents
                (account_id, platform, content_id, content_type, title, caption, permalink,
                 published_at, cohort, hashtags_json, is_finalized, extra_json, updated_at)
                VALUES (?, 'INSTAGRAM', ?, ?, ?, ?, ?, ?, 'N/A', ?, ?, '{"source":"meta_business_csv"}', ?)
                ON CONFLICT(platform, content_id) DO UPDATE SET
                    content_type=excluded.content_type,
                    title=excluded.title,
                    caption=excluded.caption,
                    permalink=excluded.permalink,
                    published_at=excluded.published_at,
                    hashtags_json=excluded.hashtags_json,
                    is_finalized=excluded.is_finalized,
                    updated_at=excluded.updated_at
                """,
                (
                    account_id,
                    rec["content_id"],
                    rec["content_type"],
                    rec["title"],
                    rec["caption"],
                    rec["permalink"],
                    rec["published_at"],
                    json.dumps(rec["hashtags"], ensure_ascii=False),
                    rec["is_finalized"],
                    now_iso,
                ),
            )
            cpk = conn.execute(
                "SELECT id FROM sns_contents WHERE platform='INSTAGRAM' AND content_id=?",
                (rec["content_id"],),
            ).fetchone()["id"]
            conn.execute(
                """
                INSERT INTO sns_content_metrics
                (content_pk, captured_at, views, reach, likes, comments, saved, shares, reposts,
                 avg_watch_time_sec, reels_skip_rate, profile_links_taps, follows_gained, link_clicks,
                 is_finalized, raw_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    cpk,
                    now_iso,
                    rec["views"],
                    rec["reach"],
                    rec["likes"],
                    rec["comments"],
                    rec["saved"],
                    rec["shares"],
                    rec["reposts"],
                    rec["avg_watch_time_sec"],
                    rec["reels_skip_rate"],
                    rec["profile_links_taps"],
                    rec["follows_gained"],
                    rec["link_clicks"],
                    rec["is_finalized"],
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
        "source": "meta_business_csv",
        "handle": handle,
        "importedCount": len(records),
        "finalizedCount": sum(1 for r in records if r["is_finalized"] == 1),
    }
