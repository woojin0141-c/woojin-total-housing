"""
Official Naver Smartstore Commerce API Connector (Control Center v5.0).

Official API Reference:
  - Base URL: https://api.commerce.naver.com/external
  - Auth: OAuth 2.0 `client_credentials` with bcrypt + Base64 signature
    (`{client_id}_{13_digit_ms_timestamp}` signed with `client_secret`)
  - Supported APIs: Customer Q&A (`/v1/contents/qnas`), Product/Option stock sync
  - Constraints (2026.12):
    * Requires fixed IPv4 whitelist (max 3 IPs in Commerce API Center)
    * Requires seller re-authentication every 180 days (alert tracked automatically)
    * Purchase Reviews have NO public Commerce API -> handled via Chrome Side Panel HITL
"""
from __future__ import annotations

import base64
import os
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import httpx

KST = timezone(timedelta(hours=9))
COMMERCE_API_BASE = "https://api.commerce.naver.com/external"
TOKEN_TTL_SAFETY_SEC = 300  # refresh 5 minutes before 3-hour expiry

_TOKEN_CACHE: Dict[str, Any] = {
    "access_token": "",
    "expires_at": 0.0,
}


def _get_credentials() -> Dict[str, str]:
    return {
        "clientId": (os.getenv("NAVER_COMMERCE_CLIENT_ID") or "").strip(),
        "clientSecret": (os.getenv("NAVER_COMMERCE_CLIENT_SECRET") or "").strip(),
        "reauthDate": (os.getenv("NAVER_COMMERCE_REAUTH_DATE") or "").strip(),
    }


def compute_commerce_signature(
    client_id: str,
    client_secret: str,
    timestamp_ms: Optional[int] = None,
) -> Dict[str, Any]:
    """
    네이버 커머스 API 공식 OAuth 2.0 전자서명(`client_secret_sign`) 생성.
    `{client_id}_{timestamp_ms}` 문자열을 `client_secret` 솔트로 bcrypt 해싱 후 Base64 인코딩.
    """
    ts = int(timestamp_ms if timestamp_ms is not None else time.time() * 1000)
    if len(str(ts)) != 13:
        raise ValueError("timestamp_ms must be a 13-digit millisecond integer")
    if not client_id or not client_secret:
        raise ValueError("client_id and client_secret are required")

    try:
        import bcrypt  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "bcrypt 패키지가 설치되어 있지 않습니다. `pip install bcrypt` 후 다시 시도하세요."
        ) from exc

    password = f"{client_id}_{ts}".encode("utf-8")
    salt = client_secret.encode("utf-8")
    hashed = bcrypt.hashpw(password, salt)
    sign = base64.b64encode(hashed).decode("utf-8")
    return {"timestamp": ts, "client_secret_sign": sign}


def check_180day_reauth_alert(reauth_date_str: str = "") -> Dict[str, Any]:
    """판매자 180일 재인증 도래 여부를 계산합니다."""
    raw = (reauth_date_str or _get_credentials()["reauthDate"]).strip()
    if not raw:
        return {
            "configured": False,
            "daysRemaining": None,
            "alert": False,
            "message": "재인증 기준일(NAVER_COMMERCE_REAUTH_DATE=YYYY-MM-DD) 미등록",
        }
    try:
        base_dt = datetime.strptime(raw[:10], "%Y-%m-%d").replace(tzinfo=KST)
        due_dt = base_dt + timedelta(days=180)
        days_left = (due_dt - datetime.now(KST)).days
        return {
            "configured": True,
            "lastAuthDate": raw[:10],
            "dueDate": due_dt.strftime("%Y-%m-%d"),
            "daysRemaining": days_left,
            "alert": days_left <= 14,
            "message": (
                f"스마트스토어 180일 판매자 재인증까지 {days_left}일 남았습니다."
                if days_left > 0
                else "스마트스토어 180일 판매자 재인증 기한이 만료되었습니다! 커머스 API 센터에서 재인증하세요."
            ),
        }
    except Exception:
        return {
            "configured": False,
            "daysRemaining": None,
            "alert": False,
            "message": f"날짜 형식 오류({raw}): YYYY-MM-DD 형식으로 입력하세요.",
        }


def get_smartstore_status() -> Dict[str, Any]:
    creds = _get_credentials()
    configured = bool(creds["clientId"] and creds["clientSecret"])
    reauth = check_180day_reauth_alert(creds["reauthDate"])
    try:
        import bcrypt  # type: ignore  # noqa: F401
        bcrypt_ready = True
    except ImportError:
        bcrypt_ready = False

    return {
        "ok": True,
        "platform": "naver_smartstore",
        "configured": configured,
        "bcryptReady": bcrypt_ready,
        "tokenCached": bool(_TOKEN_CACHE["access_token"] and time.time() < _TOKEN_CACHE["expires_at"]),
        "reauth180Day": reauth,
        "capabilities": {
            "customerQnA": "공식 API 지원 (/v1/contents/qnas)",
            "optionStock": "공식 API 지원 (보닥필름 m단위·롤 재고 연동)",
            "purchaseReviews": "공식 API 미제공 — 크롬 사이드 패널 HITL 보조 사용",
            "fixedIpRequirement": "커머스 API 센터에 사무실 고정 IPv4(최대 3개) 등록 필수",
        },
        "missingEnvKeys": [
            k
            for k, v in (
                ("NAVER_COMMERCE_CLIENT_ID", creds["clientId"]),
                ("NAVER_COMMERCE_CLIENT_SECRET", creds["clientSecret"]),
            )
            if not v
        ],
    }


def fetch_access_token(force_refresh: bool = False) -> Dict[str, Any]:
    now = time.time()
    if not force_refresh and _TOKEN_CACHE["access_token"] and now < (_TOKEN_CACHE["expires_at"] - TOKEN_TTL_SAFETY_SEC):
        return {"ok": True, "accessToken": _TOKEN_CACHE["access_token"], "cached": True}

    creds = _get_credentials()
    if not creds["clientId"] or not creds["clientSecret"]:
        return {
            "ok": False,
            "needsConfig": True,
            "detail": ".env에 NAVER_COMMERCE_CLIENT_ID 및 NAVER_COMMERCE_CLIENT_SECRET이 설정되지 않았습니다.",
        }

    sig = compute_commerce_signature(creds["clientId"], creds["clientSecret"])
    payload = {
        "client_id": creds["clientId"],
        "timestamp": str(sig["timestamp"]),
        "client_secret_sign": sig["client_secret_sign"],
        "grant_type": "client_credentials",
        "type": "SELF",
    }
    try:
        with httpx.Client(timeout=12.0) as client:
            resp = client.post(f"{COMMERCE_API_BASE}/v1/oauth2/token", data=payload)
        if resp.status_code != 200:
            return {"ok": False, "statusCode": resp.status_code, "detail": resp.text[:300]}
        data = resp.json()
        tok = str(data.get("access_token") or "")
        ttl = int(data.get("expires_in") or 10800)
        _TOKEN_CACHE["access_token"] = tok
        _TOKEN_CACHE["expires_at"] = now + ttl
        return {"ok": True, "accessToken": tok, "expiresIn": ttl, "cached": False}
    except Exception as exc:
        return {"ok": False, "detail": f"스마트스토어 토큰 요청 실패: {exc}"}


def fetch_customer_qnas(days: int = 7, answered: Optional[bool] = False) -> Dict[str, Any]:
    """공식 `/v1/contents/qnas` API로 미답변 고객 문의를 조회합니다."""
    tok_res = fetch_access_token()
    if not tok_res.get("ok"):
        return {**tok_res, "items": []}

    end_dt = datetime.now(KST)
    start_dt = end_dt - timedelta(days=max(1, min(int(days), 30)))
    params: Dict[str, Any] = {
        "fromDate": start_dt.strftime("%Y-%m-%dT00:00:00.000+09:00"),
        "toDate": end_dt.strftime("%Y-%m-%dT23:59:59.999+09:00"),
        "page": 1,
        "size": 50,
    }
    if answered is not None:
        params["answered"] = "true" if answered else "false"

    try:
        with httpx.Client(timeout=12.0) as client:
            resp = client.get(
                f"{COMMERCE_API_BASE}/v1/contents/qnas",
                params=params,
                headers={"Authorization": f"Bearer {tok_res['accessToken']}"},
            )
        if resp.status_code != 200:
            return {"ok": False, "statusCode": resp.status_code, "detail": resp.text[:300], "items": []}
        body = resp.json()
        contents = body.get("contents") or []
        return {"ok": True, "count": len(contents), "items": contents}
    except Exception as exc:
        return {"ok": False, "detail": f"스마트스토어 Q&A 조회 실패: {exc}", "items": []}
