"""
Cloudflare R2 Zero-Dependency S3 SigV4 Media Uploader (Option A: 24/7 Cloud Architecture).
- Uses only Python stdlib (`hashlib`, `hmac`, `datetime`) + `httpx` (zero `boto3` bloat, 100% ARM64 safe).
- Uploads enhanced Instagram JPEG photos to Cloudflare R2 (10GB free, $0 egress) in ~0.3s,
  eliminating Git bloat and Cloudflare Pages build latency.
- Gracefully reports `configured=False` when R2 env keys are absent so local/Pages fallback continues untouched.
"""
from __future__ import annotations

import hashlib
import hmac
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Optional

import httpx


def get_r2_config() -> Dict[str, str]:
    return {
        "accountId": (os.getenv("R2_ACCOUNT_ID") or "").strip(),
        "accessKeyId": (os.getenv("R2_ACCESS_KEY_ID") or "").strip(),
        "secretAccessKey": (os.getenv("R2_SECRET_ACCESS_KEY") or "").strip(),
        "bucket": (os.getenv("R2_BUCKET_NAME") or "woojin-media").strip(),
        "publicBaseUrl": (os.getenv("R2_PUBLIC_BASE_URL") or "").strip().rstrip("/"),
    }


def get_r2_status() -> Dict[str, Any]:
    cfg = get_r2_config()
    configured = all(
        bool(cfg[k]) for k in ("accountId", "accessKeyId", "secretAccessKey", "bucket", "publicBaseUrl")
    )
    missing = [
        env_name
        for cfg_k, env_name in (
            ("accountId", "R2_ACCOUNT_ID"),
            ("accessKeyId", "R2_ACCESS_KEY_ID"),
            ("secretAccessKey", "R2_SECRET_ACCESS_KEY"),
            ("publicBaseUrl", "R2_PUBLIC_BASE_URL"),
        )
        if not cfg[cfg_k]
    ]
    return {
        "ok": True,
        "configured": configured,
        "bucket": cfg["bucket"],
        "publicBaseUrl": cfg["publicBaseUrl"],
        "missingEnvKeys": missing,
    }


def _sign(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()


def build_s3_sigv4_headers(
    *,
    method: str,
    host: str,
    canonical_uri: str,
    payload: bytes,
    content_type: str,
    access_key_id: str,
    secret_access_key: str,
    region: str = "auto",
    service: str = "s3",
    now_utc: Optional[datetime] = None,
) -> Dict[str, str]:
    """Build AWS Signature Version 4 headers compatible with Cloudflare R2."""
    dt = now_utc or datetime.now(timezone.utc)
    amz_date = dt.strftime("%Y%m%dT%H%M%SZ")
    date_stamp = dt.strftime("%Y%m%d")
    payload_hash = hashlib.sha256(payload).hexdigest()

    canonical_headers = (
        f"content-type:{content_type}\n"
        f"host:{host}\n"
        f"x-amz-content-sha256:{payload_hash}\n"
        f"x-amz-date:{amz_date}\n"
    )
    signed_headers = "content-type;host;x-amz-content-sha256;x-amz-date"
    canonical_request = "\n".join([
        method.upper(),
        canonical_uri,
        "",
        canonical_headers,
        signed_headers,
        payload_hash,
    ])

    credential_scope = f"{date_stamp}/{region}/{service}/aws4_request"
    string_to_sign = "\n".join([
        "AWS4-HMAC-SHA256",
        amz_date,
        credential_scope,
        hashlib.sha256(canonical_request.encode("utf-8")).hexdigest(),
    ])

    k_date = _sign(("AWS4" + secret_access_key).encode("utf-8"), date_stamp)
    k_region = _sign(k_date, region)
    k_service = _sign(k_region, service)
    k_signing = _sign(k_service, "aws4_request")
    signature = hmac.new(k_signing, string_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()

    auth_header = (
        f"AWS4-HMAC-SHA256 Credential={access_key_id}/{credential_scope}, "
        f"SignedHeaders={signed_headers}, Signature={signature}"
    )
    return {
        "Content-Type": content_type,
        "Host": host,
        "x-amz-content-sha256": payload_hash,
        "x-amz-date": amz_date,
        "Authorization": auth_header,
    }


def upload_jpeg_to_r2(
    local_path: str,
    object_key: str,
    *,
    http_put: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """Upload a local JPEG file to Cloudflare R2 and return its public HTTPS URL."""
    cfg = get_r2_config()
    st = get_r2_status()
    if not st["configured"]:
        return {
            "ok": False,
            "configured": False,
            "detail": f"Cloudflare R2 환경변수 미설정: {', '.join(st['missingEnvKeys'])}",
        }

    src = Path(local_path)
    if not src.is_file():
        return {"ok": False, "detail": f"업로드할 로컬 파일을 찾을 수 없습니다: {local_path}"}

    payload = src.read_bytes()
    clean_key = object_key.lstrip("/")
    host = f"{cfg['accountId']}.r2.cloudflarestorage.com"
    canonical_uri = f"/{cfg['bucket']}/{clean_key}"
    url = f"https://{host}{canonical_uri}"
    headers = build_s3_sigv4_headers(
        method="PUT",
        host=host,
        canonical_uri=canonical_uri,
        payload=payload,
        content_type="image/jpeg",
        access_key_id=cfg["accessKeyId"],
        secret_access_key=cfg["secretAccessKey"],
    )

    try:
        if http_put is not None:
            resp = http_put(url, headers=headers, content=payload, timeout=15.0)
        else:
            with httpx.Client(timeout=15.0) as client:
                resp = client.put(url, headers=headers, content=payload)
        code = int(getattr(resp, "status_code", 0) or 0)
        if code in (200, 201):
            return {
                "ok": True,
                "statusCode": code,
                "objectKey": clean_key,
                "publicUrl": f"{cfg['publicBaseUrl']}/{clean_key}",
                "bytes": len(payload),
            }
        return {"ok": False, "statusCode": code, "detail": str(getattr(resp, "text", ""))[:200]}
    except Exception as exc:
        return {"ok": False, "detail": f"R2 업로드 오류: {exc}"}
