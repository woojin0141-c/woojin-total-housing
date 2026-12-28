"""
Official Daangn (당근) Ad OpenAPI Connector (Control Center v5.0).

2026.12 Operational Architecture:
  - Daangn PC Web Chat (`chat.daangn.com`) officially shut down on 2026-12-28 00:00.
  - Chat inquiries are captured passively via MacroDroid / Phone Link mobile push
    notifications -> `POST /api/inbox/mobile-alert` (zero RPA, zero private API).
  - Official Daangn Ad OpenAPI is used strictly for ad campaign reporting & status,
    protected by a hard 60 requests/minute sliding-window rate limiter.
"""
from __future__ import annotations

import os
import threading
import time
from collections import deque
from typing import Any, Deque, Dict, Optional

import httpx

DAANGN_AD_API_BASE = (os.getenv("DAANGN_AD_API_BASE") or "https://openapi.daangn.com").rstrip("/")
MAX_REQ_PER_MIN = 60


class DaangnRateLimiter:
    """Thread-safe sliding window guard enforcing <= 60 requests per 60 seconds."""

    def __init__(self, max_calls: int = MAX_REQ_PER_MIN, window_sec: float = 60.0):
        self.max_calls = int(max_calls)
        self.window_sec = float(window_sec)
        self._timestamps: Deque[float] = deque()
        self._lock = threading.Lock()

    def allow(self, now: Optional[float] = None) -> bool:
        t = time.monotonic() if now is None else float(now)
        with self._lock:
            while self._timestamps and (t - self._timestamps[0]) >= self.window_sec:
                self._timestamps.popleft()
            if len(self._timestamps) >= self.max_calls:
                return False
            self._timestamps.append(t)
            return True

    def remaining(self, now: Optional[float] = None) -> int:
        t = time.monotonic() if now is None else float(now)
        with self._lock:
            while self._timestamps and (t - self._timestamps[0]) >= self.window_sec:
                self._timestamps.popleft()
            return max(0, self.max_calls - len(self._timestamps))


_RATE_LIMITER = DaangnRateLimiter()


def get_daangn_status() -> Dict[str, Any]:
    api_key = (os.getenv("DAANGN_AD_API_KEY") or "").strip()
    account_id = (os.getenv("DAANGN_AD_ACCOUNT_ID") or "").strip()
    configured = bool(api_key and account_id)
    return {
        "ok": True,
        "platform": "daangn",
        "configured": configured,
        "rateLimitPerMin": MAX_REQ_PER_MIN,
        "rateLimitRemaining": _RATE_LIMITER.remaining(),
        "chatPolicyNotice": (
            "당근 PC 웹채팅(chat.daangn.com)은 2026-12-28 종료되었습니다. "
            "채팅 문의는 모바일 앱 + MacroDroid 알림 웹훅(/api/inbox/mobile-alert)으로 수신하고, "
            "광고 성과만 공식 당근 광고 OpenAPI로 연동합니다."
        ),
        "missingEnvKeys": [
            k
            for k, v in (
                ("DAANGN_AD_API_KEY", api_key),
                ("DAANGN_AD_ACCOUNT_ID", account_id),
            )
            if not v
        ],
    }


def fetch_daangn_campaign_summary() -> Dict[str, Any]:
    api_key = (os.getenv("DAANGN_AD_API_KEY") or "").strip()
    account_id = (os.getenv("DAANGN_AD_ACCOUNT_ID") or "").strip()
    if not api_key or not account_id:
        return {
            "ok": False,
            "needsConfig": True,
            "detail": ".env에 DAANGN_AD_API_KEY 및 DAANGN_AD_ACCOUNT_ID가 설정되지 않았습니다.",
            "campaigns": [],
        }

    if not _RATE_LIMITER.allow():
        return {
            "ok": False,
            "rateLimited": True,
            "detail": "당근 광고 OpenAPI 분당 호출 한도(60회/분)에 도달해 자동 차단되었습니다.",
            "campaigns": [],
        }

    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.get(
                f"{DAANGN_AD_API_BASE}/v1/ad-accounts/{account_id}/campaigns",
                headers={"Authorization": f"Bearer {api_key}", "Accept": "application/json"},
            )
        if resp.status_code != 200:
            return {"ok": False, "statusCode": resp.status_code, "detail": resp.text[:300], "campaigns": []}
        data = resp.json()
        return {
            "ok": True,
            "campaigns": data.get("campaigns") or data.get("data") or [],
            "rateLimitRemaining": _RATE_LIMITER.remaining(),
        }
    except Exception as exc:
        return {"ok": False, "detail": f"당근 광고 OpenAPI 조회 실패: {exc}", "campaigns": []}
