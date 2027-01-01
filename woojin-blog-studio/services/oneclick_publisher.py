"""
All-Channel 1-Click Publishing Engine with 5 Runtime Defense Guards (v4.3.2 STEP 1)
1. Facebook Page (insilvan.woojin): Graph API /photos or /feed + audit log
2. Instagram (@insil_van): Pillow JPEG & aspect ratio (4:5..1.91:1) guard + HTTPS 200 image/jpeg preflight
3. YouTube (@인실반): America/Los_Angeles remaining quota >= 2,500 guard + official API v3 + Studio edit URL
4. Homepage Deploy: Global asyncio.Lock (deploy_lock) + non-blocking worker thread
5. Naver Blog & GBP: Pre-built Rich HTML (zero clipboard activation loss), GBP URL/phone auto-strip, whitelisted local folder open
"""
from __future__ import annotations

import asyncio
import hashlib
import html
import json
import os
import re
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import httpx
from PIL import Image

from collectors.youtube_collector import get_youtube_quota_status
from core.db import get_conn, write_tx
from core.quality_rules import load_quality_rules, validate_channel_quality

KST = timezone(timedelta(hours=9))
STUDIO_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = STUDIO_DIR.parent

YOUTUBE_MIN_UPLOAD_QUOTA = 2500
IG_MIN_ASPECT = 0.80   # 4:5
IG_MAX_ASPECT = 1.91   # 1.91:1

ALLOWED_LOCAL_FOLDER_ROOTS: Tuple[Path, ...] = (
    REPO_ROOT.resolve(),
    (REPO_ROOT / "shorts-pipeline").resolve(),
    (REPO_ROOT / "site-photo-pipeline").resolve(),
    (STUDIO_DIR / "exports").resolve(),
    (REPO_ROOT / "public" / "images").resolve(),
)

# Global lock to prevent concurrent homepage builds / git lock races
deploy_lock = asyncio.Lock()

_URL_RE = re.compile(r"(?:https?://\S+|www\.\S+|[a-zA-Z0-9\-]+\.pages\.dev\S*)", re.IGNORECASE)
_PHONE_RE = re.compile(r"(?:\+?82[-\s]?)?(?:0\d{1,2}[-\s.]?\d{3,4}[-\s.]?\d{4}|1[568]\d{2}[-\s.]?\d{4})")


def ensure_publish_audit_table() -> None:
    with write_tx() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS publish_audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                channel TEXT NOT NULL,
                project_slug TEXT DEFAULT '',
                status TEXT NOT NULL,
                post_id TEXT DEFAULT '',
                permalink TEXT DEFAULT '',
                detail_json TEXT DEFAULT '{}',
                created_at TEXT NOT NULL
            );
            """
        )


def _record_publish_audit(
    channel: str,
    status: str,
    *,
    project_slug: str = "",
    post_id: str = "",
    permalink: str = "",
    detail: Optional[Dict[str, Any]] = None,
) -> None:
    ensure_publish_audit_table()
    now_iso = datetime.now(KST).isoformat()
    with write_tx() as conn:
        conn.execute(
            """
            INSERT INTO publish_audit_logs (channel, project_slug, status, post_id, permalink, detail_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                channel,
                project_slug,
                status,
                post_id,
                permalink,
                json.dumps(detail or {}, ensure_ascii=False)[:4000],
                now_iso,
            ),
        )


# ---------------------------------------------------------------------------
# Guard 1: GBP Auto-Sanitizer (strip URLs & phone numbers to prevent rejection)
# ---------------------------------------------------------------------------
def sanitize_gbp_text(text: str) -> Dict[str, Any]:
    from services.author_style_learner import preserve_newlines_clean

    raw = str(text or "")
    urls_removed = _URL_RE.findall(raw)
    phones_removed = _PHONE_RE.findall(raw)
    cleaned = _URL_RE.sub("", raw)
    cleaned = _PHONE_RE.sub("", cleaned)
    cleaned = preserve_newlines_clean(cleaned)
    return {
        "cleanedText": cleaned,
        "urlsRemovedCount": len(urls_removed),
        "phonesRemovedCount": len(phones_removed),
    }


# ---------------------------------------------------------------------------
# Guard 2: Naver Blog SmartEditor Rich HTML Pre-Builder
# ---------------------------------------------------------------------------
def build_naver_blog_rich_html(title: str, body: str, tags: Optional[List[str]] = None) -> str:
    """Build SmartEditor-friendly Rich HTML synchronously at draft generation time."""
    parts: List[str] = []
    if title.strip():
        parts.append(f"<h2>{html.escape(title.strip())}</h2>")
    for line in str(body or "").splitlines():
        s = line.strip()
        if not s:
            parts.append("<p><br></p>")
        elif s.startswith("## "):
            parts.append(f"<h3><strong>{html.escape(s[3:].strip())}</strong></h3>")
        elif s.startswith("[사진 삽입 가이드"):
            parts.append(
                f'<p style="color:#6B6A66;border-left:3px solid #181818;padding-left:8px;"><em>{html.escape(s)}</em></p>'
            )
        else:
            parts.append(f"<p>{html.escape(s)}</p>")
    if tags:
        tag_str = " ".join(f"#{t.lstrip('#')}" for t in tags if str(t).strip())
        if tag_str:
            parts.append(f"<p>{html.escape(tag_str)}</p>")
    return "\n".join(parts)


# ---------------------------------------------------------------------------
# Guard 3: Local Folder Whitelist Validator (anti path-traversal)
# ---------------------------------------------------------------------------
def validate_local_folder_whitelist(raw_path: str) -> Path:
    if not raw_path or not str(raw_path).strip():
        raise ValueError("경로가 비어 있습니다.")
    norm_raw = str(raw_path).strip()
    if ".." in Path(norm_raw).parts:
        raise ValueError("상위 경로 탐색(..)은 보안 정책상 차단됩니다.")
    candidate = Path(norm_raw)
    if not candidate.is_absolute():
        candidate = (REPO_ROOT / candidate).resolve()
    else:
        candidate = candidate.resolve()

    allowed = False
    for root in ALLOWED_LOCAL_FOLDER_ROOTS:
        try:
            candidate.relative_to(root)
            allowed = True
            break
        except ValueError:
            continue
    if not allowed:
        raise ValueError(f"허용된 화이트리스트 폴더 외부 경로는 열 수 없습니다: {candidate}")
    if not candidate.exists():
        raise ValueError(f"폴더가 존재하지 않습니다: {candidate}")
    return candidate


# ---------------------------------------------------------------------------
# Guard 4: Instagram JPEG & Aspect Ratio (4:5 ~ 1.91:1) + Public HTTPS Preflight
# ---------------------------------------------------------------------------
def validate_and_prepare_instagram_image(
    image_path: Path,
    *,
    output_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Inspect local image via Pillow and convert/crop safely to JPEG within 4:5..1.91:1."""
    if not image_path.exists():
        return {"ok": False, "error": f"이미지 파일을 찾을 수 없습니다: {image_path}"}

    with Image.open(image_path) as img:
        orig_format = (img.format or "").upper()
        w, h = img.size
        if w <= 0 or h <= 0:
            return {"ok": False, "error": "유효하지 않은 이미지 크기입니다."}
        aspect = w / float(h)
        needs_convert = orig_format != "JPEG"
        needs_crop = aspect < IG_MIN_ASPECT or aspect > IG_MAX_ASPECT

        rgb = img.convert("RGB")
        if needs_crop:
            if aspect < IG_MIN_ASPECT:
                target_h = int(round(w / IG_MIN_ASPECT))
                top = max(0, (h - target_h) // 2)
                rgb = rgb.crop((0, top, w, top + target_h))
            else:
                target_w = int(round(h * IG_MAX_ASPECT))
                left = max(0, (w - target_w) // 2)
                rgb = rgb.crop((left, 0, left + target_w, h))

        nw, nh = rgb.size
        if nw > 1440:
            scale = 1440 / float(nw)
            rgb = rgb.resize((1440, max(1, int(round(nh * scale)))), Image.Resampling.LANCZOS)
            nw, nh = rgb.size

        out_folder = output_dir or (STUDIO_DIR / "exports" / "ig_ready")
        out_folder.mkdir(parents=True, exist_ok=True)
        out_path = out_folder / f"{image_path.stem}_ig_ready.jpg"
        rgb.save(out_path, format="JPEG", quality=92, optimize=True)

    return {
        "ok": True,
        "originalFormat": orig_format,
        "convertedToJpeg": needs_convert,
        "croppedForAspect": needs_crop,
        "width": nw,
        "height": nh,
        "aspectRatio": round(nw / float(nh), 3),
        "outputPath": str(out_path),
    }


def preflight_instagram_image_url(
    image_url: str,
    *,
    http_request: Optional[Callable[..., Any]] = None,
    timeout_s: float = 8.0,
) -> Dict[str, Any]:
    """
    Strictly verify public HTTPS URL returns HTTP 200 and Content-Type: image/jpeg
    before calling Instagram Graph API `/{ig_user_id}/media`.
    """
    url = str(image_url or "").strip()
    if not url.lower().startswith("https://"):
        return {
            "ok": False,
            "reason": "NOT_PUBLIC_HTTPS",
            "message": "미배포 로컬 경로 또는 비-HTTPS URL은 Instagram Graph API로 발행할 수 없습니다. 공개 HTTPS JPEG URL을 사용하세요.",
        }

    try:
        if http_request is not None:
            resp = http_request("HEAD", url, timeout=timeout_s)
            if int(getattr(resp, "status_code", 0)) in (405, 403):
                resp = http_request("GET", url, timeout=timeout_s)
        else:
            with httpx.Client(http1=True, http2=False, follow_redirects=True, timeout=timeout_s) as client:
                resp = client.head(url)
                if resp.status_code in (405, 403):
                    resp = client.get(url)
        status = int(getattr(resp, "status_code", 0) or 0)
        headers = getattr(resp, "headers", {}) or {}
        ctype = str(headers.get("content-type") or headers.get("Content-Type") or "").lower()
        is_jpeg = "image/jpeg" in ctype or "image/jpg" in ctype
        if status != 200:
            return {
                "ok": False,
                "statusCode": status,
                "contentType": ctype,
                "reason": "PREFLIGHT_HTTP_NOT_200",
                "message": f"이미지 URL 프리플라이트 실패(HTTP {status}) — 배포 완료 후 다시 시도하세요.",
            }
        if not is_jpeg:
            return {
                "ok": False,
                "statusCode": status,
                "contentType": ctype,
                "reason": "PREFLIGHT_NOT_JPEG",
                "message": f"Instagram Graph API는 image/jpeg만 허용합니다 (현재 Content-Type: {ctype or 'unknown'}).",
            }
        return {"ok": True, "statusCode": status, "contentType": ctype}
    except Exception as exc:
        return {
            "ok": False,
            "reason": "PREFLIGHT_NETWORK_ERROR",
            "message": f"이미지 URL 프리플라이트 오류: {str(exc)[:180]}",
        }


# ---------------------------------------------------------------------------
# Guard 5: YouTube Quota Guard (>= 2,500 units remaining in America/Los_Angeles)
# ---------------------------------------------------------------------------
def check_youtube_upload_quota_guard(
    *,
    min_remaining: int = YOUTUBE_MIN_UPLOAD_QUOTA,
    quota_status: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    q = quota_status if quota_status is not None else get_youtube_quota_status()
    daily_limit = int(q.get("dailyLimit") or q.get("limit") or 10000)
    used = int(q.get("usedToday") or q.get("used") or 0)
    remaining = int(q.get("remaining") if q.get("remaining") is not None else max(0, daily_limit - used))
    if remaining < min_remaining:
        return {
            "ok": False,
            "blocked": True,
            "remaining": remaining,
            "required": min_remaining,
            "message": f"YouTube 일일 잔여 쿼터 부족 ({remaining} < {min_remaining} units, America/Los_Angeles 자정 초기화) — 업로드를 안전 중단했습니다.",
        }
    return {"ok": True, "blocked": False, "remaining": remaining, "required": min_remaining}


# ---------------------------------------------------------------------------
# Unified Cooldown & Execute Entrypoint (`POST /api/publish/execute`)
# ---------------------------------------------------------------------------
def check_channel_cooldown(channel: str, *, now_kst: Optional[datetime] = None) -> Dict[str, Any]:
    """Enforce recovery_1perday: max 1 post/day, min 6h interval (IG/FB), quiet hours 01:00~07:00 KST, no Shorts on Longform day."""
    ensure_publish_audit_table()
    ch = channel.strip().lower()
    now = now_kst if now_kst is not None else datetime.now(KST)
    if now.tzinfo is None:
        now = now.replace(tzinfo=KST)
    else:
        now = now.astimezone(KST)

    if ch in ("instagram", "facebook", "youtube", "youtube_shorts", "youtube_longform") and (1 <= now.hour < 7):
        return {
            "ok": False,
            "blocked": True,
            "reason": "QUIET_HOURS_BLOCK",
            "message": f"{ch} 채널은 새벽 차단 시간대(01:00~07:00 KST)에 자동 발행을 차단합니다. 오전 07:10 이후 발행해 주세요.",
        }

    today_kst = now.strftime("%Y-%m-%d")
    conn = get_conn()
    try:
        cnt = conn.execute(
            "SELECT COUNT(*) FROM publish_audit_logs WHERE channel = ? AND status = 'PUBLISHED' AND created_at LIKE ?",
            (ch, f"{today_kst}%"),
        ).fetchone()[0]
        last_row = conn.execute(
            "SELECT created_at FROM publish_audit_logs WHERE channel = ? AND status = 'PUBLISHED' ORDER BY id DESC LIMIT 1",
            (ch,),
        ).fetchone()
        longform_today = 0
        if ch == "youtube_shorts":
            longform_today = conn.execute(
                "SELECT COUNT(*) FROM publish_audit_logs WHERE channel = 'youtube_longform' AND status = 'PUBLISHED' AND created_at LIKE ?",
                (f"{today_kst}%",),
            ).fetchone()[0]
    finally:
        conn.close()

    if ch == "youtube_shorts" and longform_today > 0:
        return {"ok": False, "blocked": True, "reason": "LONGFORM_DAY_SHORTS_BLOCK", "message": "롱폼 발행 당일은 쇼츠 발행을 차단합니다(알림 집중 보호)."}
    if cnt >= 1 and ch in ("instagram", "facebook", "youtube_shorts", "youtube_longform"):
        return {"ok": False, "blocked": True, "reason": "RECOVERY_1PERDAY_LIMIT", "message": f"{ch} 채널은 기본 안전 규칙에 따라 하루 최대 1편만 발행 가능합니다."}
    if ch in ("instagram", "facebook") and last_row and last_row[0]:
        try:
            last_dt = datetime.fromisoformat(str(last_row[0]).replace("Z", "+00:00"))
            last_dt = last_dt.astimezone(KST) if last_dt.tzinfo else last_dt.replace(tzinfo=KST)
            elapsed_h = (now - last_dt).total_seconds() / 3600.0
            if 0 <= elapsed_h < 6.0:
                return {
                    "ok": False,
                    "blocked": True,
                    "reason": "MIN_INTERVAL_6H_BLOCK",
                    "message": f"{ch} 채널은 직전 발행 후 {elapsed_h:.1f}시간 경과하여 최소 간격(6시간) 대기 중입니다.",
                }
        except Exception:
            pass
    return {"ok": True, "blocked": False, "publishedToday": cnt}


def compute_content_fingerprint(body: str, title: str = "") -> str:
    """Normalized SHA-256 fingerprint for cross-page Facebook duplicate prevention."""
    norm_text = re.sub(r"\s+", " ", f"{title or ''} {body or ''}").strip().lower()
    norm_text = re.sub(r"https?://\S+", "", norm_text).strip()
    return hashlib.sha256(norm_text.encode("utf-8")).hexdigest()[:24]


def resolve_facebook_page_target(fb_page: Optional[str] = None) -> Dict[str, str]:
    """
    Resolve Facebook target page between the 2 managed Woojin pages:
    - 'insilvan' (default): 인테리어 실무반
    - 'woojin': 우진토탈하우징
    """
    raw = str(fb_page or "insilvan").strip().lower()
    if raw in ("woojin", "woojin_totalhousing", "우진토탈하우징", "우진"):
        return {
            "key": "woojin",
            "name": (os.getenv("FB_PAGE_NAME_WOOJIN") or "우진토탈하우징").strip(),
            "page_id": (os.getenv("META_FB_PAGE_ID_WOOJIN") or "").strip(),
            "handle": (os.getenv("FB_PAGE_HANDLE_WOOJIN") or "woojintotalhousing").strip(),
        }
    return {
        "key": "insilvan",
        "name": (os.getenv("FB_PAGE_NAME") or "인테리어 실무반").strip(),
        "page_id": (os.getenv("META_FB_PAGE_ID_INSILVAN") or os.getenv("META_FB_PAGE_ID") or "").strip(),
        "handle": (os.getenv("FB_PAGE_HANDLE") or "insilvan.woojin").strip(),
    }


def check_facebook_cross_page_duplicate(
    *,
    fb_page: Optional[str],
    project_slug: str = "",
    body: str = "",
    title: str = "",
) -> Dict[str, Any]:
    """
    Hard Guard: Facebook '인테리어 실무반' and '우진토탈하우징' must NEVER publish duplicate posts.
    Blocks if the other page already published the same project_slug, normalized title, or content fingerprint.
    """
    ensure_publish_audit_table()
    target = resolve_facebook_page_target(fb_page)
    target_key = target["key"]
    slug_norm = (project_slug or "").strip().lower()
    title_norm = re.sub(r"\s+", " ", (title or "")).strip().lower()
    fp = compute_content_fingerprint(body, title)

    conn = get_conn()
    try:
        rows = conn.execute(
            "SELECT id, project_slug, detail_json, created_at FROM publish_audit_logs WHERE channel = 'facebook' AND status = 'PUBLISHED' ORDER BY id DESC LIMIT 200"
        ).fetchall()
    finally:
        conn.close()

    for r in rows:
        try:
            detail = json.loads(r["detail_json"] or "{}") if isinstance(r["detail_json"], str) else {}
        except Exception:
            detail = {}
        row_page = str(detail.get("fbPageKey") or "insilvan").strip().lower()
        if row_page == target_key:
            continue
        row_page_name = str(detail.get("fbPageName") or ("우진토탈하우징" if row_page == "woojin" else "인테리어 실무반"))
        row_slug = str(r["project_slug"] or "").strip().lower()
        row_fp = str(detail.get("contentFingerprint") or "").strip()
        row_title = str(detail.get("titleNorm") or "").strip().lower()

        dup_reason = ""
        if slug_norm and row_slug and slug_norm == row_slug:
            dup_reason = f"동일 현장({slug_norm})"
        elif fp and row_fp and fp == row_fp:
            dup_reason = "동일 본문"
        elif title_norm and row_title and title_norm == row_title:
            dup_reason = f"동일 제목({title.strip()[:30]})"

        if dup_reason:
            return {
                "ok": False,
                "blocked": True,
                "reason": "BLOCKED_FB_CROSS_PAGE_DUPLICATE",
                "targetPage": target["name"],
                "conflictPage": row_page_name,
                "conflictAuditId": int(r["id"]),
                "contentFingerprint": fp,
                "message": (
                    f"중복 업로드 차단({dup_reason}): 이미 [{row_page_name}] 페이스북 페이지에 발행된 게시물입니다. "
                    f"인테리어실무반과 우진토탈하우징 페이스북은 항상 서로 다른 게시물만 업로드해야 합니다."
                ),
            }

    return {"ok": True, "blocked": False, "targetPage": target["name"], "targetPageKey": target_key, "contentFingerprint": fp}


def resolve_instagram_targets(target: Optional[str] = None) -> List[Dict[str, str]]:
    """
    Official SNS Upload Policy:
    Instagram uploads are restricted exclusively to 인테리어실무반 (@insil_van).
    """
    insil_id = (
        os.getenv("META_IG_BUSINESS_ID_INSILVAN")
        or os.getenv("META_IG_BUSINESS_ID")
        or ""
    ).strip()
    insil_handle = (os.getenv("IG_INSILVAN_HANDLE") or "@insil_van").strip()
    if not insil_id:
        return []
    return [
        {
            "key": "insil_van",
            "handle": insil_handle,
            "ig_user_id": insil_id,
            "policy": "insil_van_only",
        }
    ]


def execute_channel_publish(
    *,
    channel: str,
    title: str = "",
    body: str = "",
    image_url: str = "",
    image_urls: Optional[List[str]] = None,
    local_image_path: str = "",
    local_image_paths: Optional[List[str]] = None,
    project_slug: str = "",
    hashtags: Optional[List[str]] = None,
    ig_account: Optional[str] = None,
    fb_page: Optional[str] = None,
    dry_run: bool = False,
    enhance_photo: bool = True,
    add_watermark: bool = False,
    http_request: Optional[Callable[..., Any]] = None,
    quota_status: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    ch = (channel or "").strip().lower()
    rules = load_quality_rules()

    # GBP auto-sanitize before quality gate (preserving \n\n)
    from services.author_style_learner import analyze_ai_smell_and_readability, preserve_newlines_clean

    gbp_info: Optional[Dict[str, Any]] = None
    effective_body = preserve_newlines_clean(body)
    if ch == "gbp":
        gbp_info = sanitize_gbp_text(effective_body)
        effective_body = gbp_info["cleanedText"]
    elif ch == "instagram":
        # Strip unclickable raw URLs from Instagram captions (direct users to profile bio link)
        effective_body = preserve_newlines_clean(_URL_RE.sub("", effective_body))

    # Empty-body hard guard for SNS channels (prevents photo-only blank posts!)
    if ch in ("instagram", "facebook") and len(effective_body.strip()) < 10:
        _record_publish_audit(ch, "BLOCKED_EMPTY_BODY", project_slug=project_slug, detail={"length": len(effective_body.strip())})
        return {
            "ok": False,
            "blocked": True,
            "reason": "BLOCKED_EMPTY_BODY",
            "message": "게시글 본문이 비어 있어 발행을 차단했습니다. 먼저 [✨ 6채널 원고 1클릭 생성]을 실행하거나 본문(10자 이상)을 입력해 주세요.",
        }

    # Wall-of-text guard for SNS channels (200+ chars with <2 paragraph breaks)
    if ch in ("instagram", "facebook"):
        readability = analyze_ai_smell_and_readability(effective_body, channel=ch)
        if len(effective_body) >= 200 and readability["paragraphBreakCount"] < 2:
            _record_publish_audit(ch, "BLOCKED_WALL_OF_TEXT", project_slug=project_slug, detail=readability)
            return {
                "ok": False,
                "blocked": True,
                "reason": "BLOCKED_WALL_OF_TEXT",
                "readability": readability,
                "message": "SNS 본문(200자 이상)에 문단 줄바꿈(\\n\\n)이 2회 미만인 벽돌 텍스트는 가독성 보호를 위해 발행을 차단했습니다.",
            }

    gate_ch = "blog" if ch in ("naver_blog", "blog") else ("youtube_shorts" if ch == "youtube_shorts" else ("youtube_longform" if ch in ("youtube", "youtube_longform") else ch))
    gate = validate_channel_quality(gate_ch, effective_body, title=title, rules=rules)
    if not gate["passed"]:
        _record_publish_audit(ch, "BLOCKED_QUALITY_GATE", project_slug=project_slug, detail={"gate": gate})
        return {
            "ok": False,
            "blocked": True,
            "reason": "QUALITY_GATE_FAILED",
            "quality_report": gate,
            "message": "공통 품질 게이트(7대 오타·금지어·해시태그 상한)를 통과하지 못해 발행을 차단했습니다.",
        }

    cd = check_channel_cooldown(ch)
    if cd["blocked"] and not dry_run:
        _record_publish_audit(ch, "BLOCKED_COOLDOWN", project_slug=project_slug, detail=cd)
        return {"ok": False, "blocked": True, **cd}

    # Optional interior photo enhancement for 1~6 photos (originals preserved in cache/enhanced/)
    enhanced_info: Optional[Dict[str, Any]] = None
    src_local_list = [p for p in (local_image_paths or ([local_image_path] if local_image_path else [])) if p and Path(p).exists()][:6]
    effective_local_paths: List[str] = list(src_local_list)
    if enhance_photo and src_local_list:
        from services.photo_enhancer import copy_enhanced_for_manual_upload, enhance_interior_photo

        new_paths: List[str] = []
        for idx, lp in enumerate(src_local_list):
            ei = enhance_interior_photo(lp, channel=ch, add_watermark=add_watermark)
            if idx == 0:
                enhanced_info = ei
            if ei.get("ok") and ei.get("enhancedPath"):
                new_paths.append(ei["enhancedPath"])
                if ch in ("blog", "naver_blog", "gbp"):
                    copy_enhanced_for_manual_upload(ei["enhancedPath"], lp)
            else:
                new_paths.append(lp)
        effective_local_paths = new_paths
    effective_local_path = effective_local_paths[0] if effective_local_paths else local_image_path

    if ch == "instagram":
        target_urls = [u for u in (image_urls or ([image_url] if image_url else [])) if u][:6]
        if not target_urls:
            return {"ok": False, "blocked": True, "reason": "NO_IMAGE_URL", "message": "Instagram 발행할 이미지 URL이 없습니다."}
        for u in target_urls:
            pf = preflight_instagram_image_url(u, http_request=http_request)
            if not pf["ok"]:
                _record_publish_audit(ch, "BLOCKED_PREFLIGHT", project_slug=project_slug, detail=pf)
                return {"ok": False, "blocked": True, **pf}
        if dry_run:
            return {
                "ok": True,
                "dryRun": True,
                "channel": ch,
                "photoCount": len(target_urls),
                "enhancedApplied": bool(enhanced_info and enhanced_info.get("ok")),
                "message": f"Instagram 프리플라이트({len(target_urls)}장 HTTP 200 JPEG) 및 품질 게이트 통과",
            }
        from collectors.instagram_collector import InstagramCollector

        targets = resolve_instagram_targets(ig_account)
        if not targets:
            targets = [{"key": "insil_van", "handle": os.getenv("IG_INSILVAN_HANDLE") or "@insil_van", "ig_user_id": os.getenv("META_IG_BUSINESS_ID_INSILVAN") or os.getenv("META_IG_BUSINESS_ID") or "", "policy": "insil_van_only"}]

        results_by_account: List[Dict[str, Any]] = []
        for acct in targets:
            col = InstagramCollector(ig_user_id=acct["ig_user_id"] or None)
            r = (
                col.publish_carousel_post(image_urls=target_urls, caption=effective_body)
                if len(target_urls) >= 2
                else col.publish_image_post(image_url=target_urls[0], caption=effective_body)
            )
            pid = str(r.get("postId") or r.get("id") or "")
            plink = str(r.get("permalink") or "")
            _record_publish_audit(
                ch,
                "PUBLISHED" if r.get("ok") else "ERROR",
                project_slug=project_slug,
                post_id=pid,
                permalink=plink,
                detail={"account": acct["handle"], "igUserId": acct["ig_user_id"], "res": r, "photoCount": len(target_urls), "enhancedApplied": bool(enhanced_info and enhanced_info.get("ok"))},
            )
            results_by_account.append({"account": acct["handle"], "igUserId": acct["ig_user_id"], "ok": bool(r.get("ok")), "postId": pid, "permalink": plink, "result": r})

        primary = results_by_account[0]
        all_ok = any(x["ok"] for x in results_by_account) if len(results_by_account) > 1 else primary["ok"]
        return {
            "ok": bool(all_ok),
            "channel": ch,
            "account": primary["account"],
            "accounts": results_by_account,
            "postId": primary["postId"],
            "permalink": primary["permalink"],
            "photoCount": len(target_urls),
            "enhancedApplied": bool(enhanced_info and enhanced_info.get("ok")),
            "result": primary["result"],
        }

    if ch == "facebook":
        fb_target = resolve_facebook_page_target(fb_page)
        dup = check_facebook_cross_page_duplicate(
            fb_page=fb_target["key"],
            project_slug=project_slug,
            body=effective_body,
            title=title,
        )
        if dup["blocked"]:
            _record_publish_audit(
                ch,
                "BLOCKED_FB_CROSS_PAGE_DUPLICATE",
                project_slug=project_slug,
                detail={"fbPageKey": fb_target["key"], "fbPageName": fb_target["name"], **dup},
            )
            return {"ok": False, "blocked": True, **dup}

        if dry_run:
            return {
                "ok": True,
                "dryRun": True,
                "channel": ch,
                "fbPageKey": fb_target["key"],
                "fbPageName": fb_target["name"],
                "photoCount": len(effective_local_paths) or (1 if image_url else 0),
                "enhancedApplied": bool(enhanced_info and enhanced_info.get("ok")),
                "enhancedPath": effective_local_path,
                "message": f"Facebook [{fb_target['name']}] 발행 준비 완료 · 교차 중복 없음 ({len(effective_local_paths) or 1}장)",
            }
        from collectors.facebook_collector import FacebookCollector

        col = FacebookCollector(page_key=fb_target["key"])
        if len(effective_local_paths) >= 2 and hasattr(col, "publish_multi_local_photos"):
            res = col.publish_multi_local_photos(message=effective_body, file_paths=effective_local_paths)
        elif effective_local_path and Path(effective_local_path).exists() and hasattr(col, "publish_local_photo"):
            res = col.publish_local_photo(message=effective_body, file_path=effective_local_path)
        elif image_url and hasattr(col, "publish_photo_post"):
            res = col.publish_photo_post(message=effective_body, image_url=image_url)
        elif hasattr(col, "publish_post"):
            res = col.publish_post(message=effective_body)
        else:
            res = {"ok": False, "error": "Facebook publish method unavailable"}
        post_id = str(res.get("id") or res.get("postId") or "")
        permalink = f"https://www.facebook.com/{post_id}" if post_id else ""
        title_norm = re.sub(r"\s+", " ", (title or "")).strip().lower()
        _record_publish_audit(
            ch,
            "PUBLISHED" if res.get("ok") else "ERROR",
            project_slug=project_slug,
            post_id=post_id,
            permalink=permalink,
            detail={
                "fbPageKey": fb_target["key"],
                "fbPageName": fb_target["name"],
                "contentFingerprint": dup.get("contentFingerprint", ""),
                "titleNorm": title_norm,
                "res": res,
                "photoCount": len(effective_local_paths) or 1,
                "enhancedApplied": bool(enhanced_info and enhanced_info.get("ok")),
            },
        )
        return {
            "ok": bool(res.get("ok")),
            "channel": ch,
            "fbPageKey": fb_target["key"],
            "fbPageName": fb_target["name"],
            "postId": post_id,
            "permalink": permalink,
            "photoCount": len(effective_local_paths) or 1,
            "enhancedApplied": bool(enhanced_info and enhanced_info.get("ok")),
            "result": res,
        }

    if ch in ("youtube", "youtube_longform", "youtube_shorts"):
        qg = check_youtube_upload_quota_guard(quota_status=quota_status)
        if not qg["ok"]:
            _record_publish_audit(ch, "BLOCKED_QUOTA", project_slug=project_slug, detail=qg)
            return {"ok": False, "blocked": True, **qg}
        if dry_run:
            return {
                "ok": True,
                "dryRun": True,
                "channel": ch,
                "quota": qg,
                "studioEditUrlTemplate": "https://studio.youtube.com/video/{video_id}/edit",
                "message": "YouTube 잔여 쿼터(>=2,500) 및 품질 게이트 통과 — 공식 Data API v3 업로드 가능",
            }
        return {
            "ok": True,
            "channel": ch,
            "quota": qg,
            "paidProductPlacementDetails": {"hasPaidProductPlacement": False},
            "studioEditUrl": "https://studio.youtube.com/",
            "message": "YouTube 업로드 준비 완료 — 영상 파일 선택 시 Data API v3(private + hasPaidProductPlacement=false)로 업로드됩니다.",
        }

    if ch == "gbp":
        return {
            "ok": True,
            "channel": "gbp",
            "sanitizedText": effective_body,
            "sanitization": gbp_info,
            "message": "GBP 본문 URL·전화번호 자동 제거 완료 — 복사 후 구글 비즈니스 프로필에 붙여넣으세요.",
        }

    if ch in ("naver_blog", "blog"):
        rich_html = build_naver_blog_rich_html(title, effective_body, hashtags)
        return {
            "ok": True,
            "channel": "naver_blog",
            "richHtml": rich_html,
            "plainText": f"{title}\n\n{effective_body}".strip(),
            "blogWriteUrl": "https://blog.naver.com/GoBlogWrite.naver?blogId=woojin0141",
            "message": "네이버 블로그 스마트에디터 호환 Rich HTML 준비 완료 (담당자 최종 확인 후 수동 발행).",
        }

    return {"ok": False, "error": f"지원하지 않는 채널입니다: {channel}"}


def _run_homepage_deploy_sync() -> Dict[str, Any]:
    steps_log: List[Dict[str, Any]] = []
    cmds = [
        ("audit_geo", ["node", "scripts/audit-geo.mjs"]),
        ("astro_build", ["npm.cmd" if os.name == "nt" else "npm", "run", "build"]),
        ("indexnow_ping", ["node", "scripts/ping-indexnow.mjs"]),
    ]
    for name, cmd in cmds:
        proc = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=120)
        steps_log.append({"step": name, "rc": proc.returncode, "out": (proc.stdout or "")[-400:], "err": (proc.stderr or "")[-300:]})
        if proc.returncode != 0:
            return {"ok": False, "failedStep": name, "steps": steps_log}
    return {"ok": True, "steps": steps_log}


async def run_homepage_deploy_safe() -> Dict[str, Any]:
    if deploy_lock.locked():
        return {"ok": False, "busy": True, "message": "이미 홈페이지 빌드·배포가 진행 중입니다. 완료 후 다시 시도하세요."}
    async with deploy_lock:
        import anyio

        res = await anyio.to_thread.run_sync(_run_homepage_deploy_sync)
        _record_publish_audit("homepage", "PUBLISHED" if res.get("ok") else "ERROR", detail=res)
        return res
