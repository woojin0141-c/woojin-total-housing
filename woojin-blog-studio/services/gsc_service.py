"""
Google Search Console API Service (STEP 4-1)
- Uses official `webmasters/v3` sitemap submission & URL Inspection API when OAuth scope is present.
- Gracefully degrades to manual 1-click wizard cards when OAuth scope or verified property is missing.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import httpx

KST = timezone(timedelta(hours=9))
STUDIO_DIR = Path(__file__).resolve().parent.parent
GSC_SCOPE = "https://www.googleapis.com/auth/webmasters"
DEFAULT_SITE_URL = "https://woojin-total-housing.pages.dev/"
DEFAULT_SITEMAP_URL = "https://woojin-total-housing.pages.dev/sitemap-index.xml"


def _load_gsc_token() -> Tuple[Optional[str], str]:
    candidates = [
        STUDIO_DIR / "secrets" / "gsc_token.json",
        STUDIO_DIR / "secrets" / "youtube_analytics_token.json",
        STUDIO_DIR.parent / "shorts-pipeline" / "youtube_token.json",
    ]
    for path in candidates:
        if not path.exists():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            scopes = data.get("scopes") or []
            if GSC_SCOPE not in scopes and "https://www.googleapis.com/auth/webmasters.readonly" not in scopes:
                continue
            token = str(data.get("token") or data.get("access_token") or "").strip()
            if token:
                return token, str(path)
        except Exception:
            continue
    return None, ""


def get_gsc_status() -> Dict[str, Any]:
    token, path = _load_gsc_token()
    return {
        "ok": True,
        "connected": bool(token),
        "tokenPath": path,
        "requiredScope": GSC_SCOPE,
        "siteUrl": DEFAULT_SITE_URL,
        "sitemapUrl": DEFAULT_SITEMAP_URL,
        "fallbackMode": not bool(token),
        "message": (
            "Google Search Console OAuth 연결됨"
            if token
            else "GSC OAuth 스코프(webmasters) 미연동 — STEP 5 원클릭 색인 카드로 즉시 수동 제출 가능"
        ),
    }


def submit_sitemap_to_gsc(
    site_url: str = DEFAULT_SITE_URL,
    sitemap_url: str = DEFAULT_SITEMAP_URL,
) -> Dict[str, Any]:
    token, _ = _load_gsc_token()
    if not token:
        return {
            "ok": False,
            "fallback": True,
            "reason": "GSC_OAUTH_SCOPE_MISSING",
            "message": "GSC OAuth 토큰(webmasters 스코프)이 없어 수동 원클릭 카드로 전환합니다.",
            "manualUrl": "https://search.google.com/search-console/sitemaps",
        }
    from urllib.parse import quote

    endpoint = (
        f"https://www.googleapis.com/webmasters/v3/sites/{quote(site_url, safe='')}"
        f"/sitemaps/{quote(sitemap_url, safe='')}"
    )
    try:
        with httpx.Client(http1=True, http2=False, timeout=15.0) as client:
            resp = client.put(endpoint, headers={"Authorization": f"Bearer {token}"})
        if resp.status_code in (200, 204):
            return {
                "ok": True,
                "submittedAt": datetime.now(KST).isoformat(),
                "siteUrl": site_url,
                "sitemapUrl": sitemap_url,
                "httpStatus": resp.status_code,
            }
        return {
            "ok": False,
            "fallback": True,
            "httpStatus": resp.status_code,
            "detail": resp.text[:300],
            "manualUrl": "https://search.google.com/search-console/sitemaps",
        }
    except Exception as exc:
        return {
            "ok": False,
            "fallback": True,
            "detail": str(exc)[:220],
            "manualUrl": "https://search.google.com/search-console/sitemaps",
        }
