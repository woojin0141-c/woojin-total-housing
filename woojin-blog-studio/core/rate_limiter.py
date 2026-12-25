import json
import os
import random
import time
from datetime import datetime, timezone, timedelta
from typing import Any, Optional

import httpx

from core.db import STUDIO_DIR, get_conn, write_tx

KST = timezone(timedelta(hours=9))
API_LIMITS_PATH = os.path.join(STUDIO_DIR, "config", "api_limits.json")

DEFAULT_API_LIMITS = {
    "naver_search": {
        "display_max": 100,
        "start_max": 1000,
        "qps_max": 8,
        "daily_limit": 25000,
        "cache_ttl_hours": 24,
        "backoff_base_seconds": 0.5,
        "max_retries": 3,
    },
    "naver_searchad": {
        "qps_max": 5,
        "daily_limit": 10000,
        "cache_ttl_hours": 24,
        "backoff_base_seconds": 0.8,
        "max_retries": 3,
    },
}


class QuotaExceededError(RuntimeError):
    pass


def load_api_limits() -> dict:
    if os.path.exists(API_LIMITS_PATH):
        try:
            with open(API_LIMITS_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                merged = dict(DEFAULT_API_LIMITS)
                merged.update(data)
                return merged
        except Exception:
            pass
    return dict(DEFAULT_API_LIMITS)


def clamp_naver_search_params(display: int = 1, start: int = 1) -> tuple[int, int]:
    limits = load_api_limits().get("naver_search", DEFAULT_API_LIMITS["naver_search"])
    d_max = int(limits.get("display_max", 100))
    s_max = int(limits.get("start_max", 1000))
    return max(1, min(int(display or 1), d_max)), max(1, min(int(start or 1), s_max))


class SQLiteNaverRateLimiter:
    """
    Atomic per-second (QPS) and daily quota limiter backed by SQLite WAL + BEGIN IMMEDIATE,
    plus 24-hour SQLite response caching and HTTP 429 exponential backoff.
    """

    def __init__(self, db_path: Optional[str] = None, limits: Optional[dict] = None):
        self.db_path = db_path
        self._override_limits = limits

    def _service_cfg(self, service: str) -> dict:
        all_limits = self._override_limits or load_api_limits()
        return all_limits.get(service, DEFAULT_API_LIMITS.get(service, DEFAULT_API_LIMITS["naver_search"]))

    def acquire(self, service: str = "naver_search", cost: int = 1, wait_on_qps: bool = True, max_wait_s: float = 3.0) -> dict:
        cfg = self._service_cfg(service)
        qps_max = int(cfg.get("qps_max", 8))
        daily_limit = int(cfg.get("daily_limit", 25000))
        deadline = time.monotonic() + max_wait_s

        while True:
            now_dt = datetime.now(KST)
            now_sec = int(time.time())
            day_key = f"day:{now_dt.strftime('%Y-%m-%d')}"
            sec_key = f"sec:{now_sec}"
            now_iso = now_dt.isoformat()

            with write_tx(self.db_path) as conn:
                day_row = conn.execute(
                    "SELECT count FROM api_quota_ledger WHERE service=? AND bucket_key=?",
                    (service, day_key),
                ).fetchone()
                sec_row = conn.execute(
                    "SELECT count FROM api_quota_ledger WHERE service=? AND bucket_key=?",
                    (service, sec_key),
                ).fetchone()

                cur_day = int(day_row["count"]) if day_row else 0
                cur_sec = int(sec_row["count"]) if sec_row else 0

                if cur_day + cost > daily_limit:
                    raise QuotaExceededError(
                        f"{service} 일일 API 한도 초과 ({cur_day}/{daily_limit}). 내일 다시 시도하거나 캐시를 사용하세요."
                    )

                if cur_sec + cost <= qps_max:
                    conn.execute(
                        """
                        INSERT INTO api_quota_ledger (service, bucket_key, count, updated_at)
                        VALUES (?, ?, ?, ?)
                        ON CONFLICT(service, bucket_key) DO UPDATE SET
                            count = count + excluded.count,
                            updated_at = excluded.updated_at
                        """,
                        (service, day_key, cost, now_iso),
                    )
                    conn.execute(
                        """
                        INSERT INTO api_quota_ledger (service, bucket_key, count, updated_at)
                        VALUES (?, ?, ?, ?)
                        ON CONFLICT(service, bucket_key) DO UPDATE SET
                            count = count + excluded.count,
                            updated_at = excluded.updated_at
                        """,
                        (service, sec_key, cost, now_iso),
                    )
                    # Prune stale second-buckets older than 10s opportunistically
                    cutoff_key = f"sec:{now_sec - 10}"
                    conn.execute(
                        "DELETE FROM api_quota_ledger WHERE service=? AND bucket_key LIKE 'sec:%' AND bucket_key < ?",
                        (service, cutoff_key),
                    )
                    return {
                        "service": service,
                        "secCount": cur_sec + cost,
                        "qpsMax": qps_max,
                        "dayCount": cur_day + cost,
                        "dailyLimit": daily_limit,
                    }

            if not wait_on_qps or time.monotonic() >= deadline:
                raise QuotaExceededError(
                    f"{service} 초당 요청 한도 초과 ({qps_max} QPS). 잠시 후 재시도하세요."
                )
            time.sleep(0.15)

    def get_status(self, service: str = "naver_search") -> dict:
        cfg = self._service_cfg(service)
        day_key = f"day:{datetime.now(KST).strftime('%Y-%m-%d')}"
        conn = get_conn(self.db_path)
        try:
            row = conn.execute(
                "SELECT count FROM api_quota_ledger WHERE service=? AND bucket_key=?",
                (service, day_key),
            ).fetchone()
            used = int(row["count"]) if row else 0
        finally:
            conn.close()
        daily_limit = int(cfg.get("daily_limit", 25000))
        return {
            "service": service,
            "dailyUsed": used,
            "dailyLimit": daily_limit,
            "dailyRemaining": max(0, daily_limit - used),
            "qpsMax": int(cfg.get("qps_max", 8)),
            "cacheTtlHours": int(cfg.get("cache_ttl_hours", 24)),
        }

    def get_cache(self, cache_key: str) -> Optional[Any]:
        now_ts = int(time.time())
        conn = get_conn(self.db_path)
        try:
            row = conn.execute(
                "SELECT payload_json, expires_at FROM api_cache WHERE cache_key=?",
                (cache_key,),
            ).fetchone()
            if not row:
                return None
            if int(row["expires_at"]) <= now_ts:
                return None
            return json.loads(row["payload_json"])
        finally:
            conn.close()

    def set_cache(self, cache_key: str, payload: Any, service: str = "naver_search", ttl_hours: Optional[int] = None):
        cfg = self._service_cfg(service)
        hours = int(ttl_hours if ttl_hours is not None else cfg.get("cache_ttl_hours", 24))
        now_ts = int(time.time())
        exp_ts = now_ts + hours * 3600
        now_iso = datetime.now(KST).isoformat()
        with write_tx(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO api_cache (cache_key, service, payload_json, created_at, expires_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(cache_key) DO UPDATE SET
                    payload_json = excluded.payload_json,
                    created_at = excluded.created_at,
                    expires_at = excluded.expires_at
                """,
                (cache_key, service, json.dumps(payload, ensure_ascii=False), now_iso, exp_ts),
            )
            # Clean expired cache rows opportunistically
            conn.execute("DELETE FROM api_cache WHERE expires_at <= ?", (now_ts,))

    def request_with_backoff(
        self,
        method: str,
        url: str,
        headers: Optional[dict] = None,
        service: str = "naver_search",
        timeout: float = 15.0,
    ) -> httpx.Response:
        cfg = self._service_cfg(service)
        base = float(cfg.get("backoff_base_seconds", 0.5))
        max_retries = int(cfg.get("max_retries", 3))

        last_exc = None
        with httpx.Client(http1=True, http2=False, follow_redirects=True, timeout=timeout) as client:
            for attempt in range(max_retries + 1):
                self.acquire(service=service, cost=1, wait_on_qps=True)
                try:
                    resp = client.request(method, url, headers=headers)
                    if resp.status_code == 429 or resp.status_code >= 500:
                        if attempt < max_retries:
                            retry_after = resp.headers.get("Retry-After")
                            if retry_after and retry_after.isdigit():
                                delay = min(float(retry_after), 10.0)
                            else:
                                delay = base * (2 ** attempt) + random.uniform(0.05, 0.25)
                            time.sleep(delay)
                            continue
                    return resp
                except (httpx.TimeoutException, httpx.TransportError) as e:
                    last_exc = e
                    if attempt < max_retries:
                        time.sleep(base * (2 ** attempt) + random.uniform(0.05, 0.2))
                        continue
                    raise
        if last_exc:
            raise last_exc
        raise RuntimeError("Unexpected retry loop termination")


default_limiter = SQLiteNaverRateLimiter()
