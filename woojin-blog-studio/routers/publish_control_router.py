"""
FastAPI Router for v4.3.2 All-Channel 1-Click Publisher (`/api/publish/*`)
and Gemini Direct Control 3-Way Bridge (`/api/control/*`).
"""
from __future__ import annotations

import base64
import io
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import httpx
from dotenv import load_dotenv
from fastapi import APIRouter, HTTPException
from PIL import Image
from pydantic import BaseModel

from collectors.youtube_collector import get_youtube_quota_status
from core.db import STUDIO_DIR, write_tx
from services.ai_writing_studio import (
    generate_multi_channel_draft,
    get_ai_draft,
    list_ai_drafts,
    save_ai_draft,
    update_ai_draft_media,
)
from services.author_style_learner import (
    add_style_benchmark,
    delete_style_benchmark,
    learn_author_style_from_db,
    list_style_benchmarks,
    load_style_dna_v2,
)
from services.control_dispatcher import (
    approve_staged_action,
    dispatch_control_action,
    list_recent_control_logs,
    run_auto_generate_and_publish,
)
from services.project_media_resolver import resolve_project_media
from services.drive_command_bridge import (
    DEFAULT_QUEUE_DOC_ID,
    QUEUE_DOC_NAME,
    get_drive_bridge_status,
    poll_google_drive_queue_once,
)
from services.photo_enhancer import enhance_interior_photo
from services.oneclick_publisher import (
    build_naver_blog_rich_html,
    check_channel_cooldown,
    check_youtube_upload_quota_guard,
    execute_channel_publish,
    run_homepage_deploy_safe,
    sanitize_gbp_text,
    validate_local_folder_whitelist,
)

router = APIRouter(tags=["publish-control-v432"])


class PublishExecuteRequest(BaseModel):
    channel: str
    title: str = ""
    body: str = ""
    image_url: str = ""
    local_image_path: str = ""
    hashtags: Optional[List[str]] = None
    project_slug: str = ""
    dry_run: bool = False
    enhance_photo: bool = True
    add_watermark: bool = False


class OpenLocalFolderRequest(BaseModel):
    folder_path: str


class BatchDraftsRequest(BaseModel):
    engine: str = "auto"
    project_slug: str = ""
    topic: str = ""
    region: str = ""
    pyeong: str = ""
    field_notes: str = ""
    local_folder: str = ""
    auto_publish: bool = False


class AutoGeneratePublishRequest(BaseModel):
    project_slug_or_memo: str = ""
    project_title: str = ""
    channels: Optional[List[str]] = None
    engine: str = "auto"
    auto_publish: bool = True
    enhance_photo: bool = True
    add_watermark: bool = False
    field_notes: str = ""


class RoomSeriesRequest(BaseModel):
    project_slug_or_title: str
    channels: Optional[List[str]] = None
    rooms: Optional[List[str]] = None
    max_per_room: int = 6
    min_per_room: int = 2
    enhance_photo: bool = True
    add_watermark: bool = False
    start_date: Optional[str] = None
    dry_run: bool = False


class DraftMediaUpdateRequest(BaseModel):
    image_url: str = ""
    local_image_path: str = ""


class MetaTokenRefreshRequest(BaseModel):
    user_access_token: str
    app_id: Optional[str] = None
    app_secret: Optional[str] = None


def _upsert_env_values(env_path: Path, updates: Dict[str, str]) -> None:
    lines = env_path.read_text(encoding="utf-8").splitlines() if env_path.exists() else []
    seen = set()
    out_lines: List[str] = []
    for ln in lines:
        if "=" in ln and not ln.lstrip().startswith("#"):
            k = ln.split("=", 1)[0].strip()
            if k in updates:
                out_lines.append(f"{k}={updates[k]}")
                seen.add(k)
                continue
        out_lines.append(ln)
    for k, v in updates.items():
        if k not in seen and v:
            out_lines.append(f"{k}={v}")
    env_path.write_text("\n".join(out_lines) + "\n", encoding="utf-8")


def exchange_and_persist_meta_tokens(
    user_access_token: str,
    *,
    app_id: str = "",
    app_secret: str = "",
    http_client: Optional[httpx.Client] = None,
    env_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    1-Click Meta Permanent Page Token Refresher (v4.3.6):
    1) Exchange short-lived User Token -> 60-day Long-Lived User Token (`fb_exchange_token`)
    2) Query `/me/accounts` -> extract never-expiring Page Access Token & IG Business Account ID
    3) Verify `GET /me` with the Page Token
    4) Persist to `.env`, `os.environ`, and SQLite `sns_accounts`.
    """
    target_env = env_path or (Path(STUDIO_DIR) / ".env")
    load_dotenv(str(target_env), override=False)

    aid = (app_id or os.getenv("META_APP_ID") or "").strip()
    asec = (app_secret or os.getenv("META_APP_SECRET") or "").strip()
    tok = (user_access_token or "").strip()
    if not tok:
        return {"ok": False, "error": "새 Meta User Access Token을 입력해 주세요."}
    if not aid or not asec:
        return {"ok": False, "error": ".env에 META_APP_ID 및 META_APP_SECRET을 먼저 설정해 주세요."}

    base = "https://graph.facebook.com/v26.0"
    own_client = http_client is None
    client = http_client or httpx.Client(http1=True, http2=False, timeout=20.0)
    try:
        # 1) Long-lived User Token
        r1 = client.get(
            f"{base}/oauth/access_token",
            params={
                "grant_type": "fb_exchange_token",
                "client_id": aid,
                "client_secret": asec,
                "fb_exchange_token": tok,
            },
        )
        b1 = r1.json() if r1.content else {}
        if r1.status_code != 200 or "access_token" not in b1:
            return {"ok": False, "stage": "fb_exchange_token", "error": b1.get("error") or b1}
        long_user_token = str(b1["access_token"]).strip()

        # 2) Never-expiring Page Access Token via /me/accounts
        r2 = client.get(
            f"{base}/me/accounts",
            params={
                "fields": "id,name,access_token,instagram_business_account",
                "access_token": long_user_token,
            },
        )
        b2 = r2.json() if r2.content else {}
        pages = b2.get("data") if isinstance(b2, dict) else None
        if r2.status_code != 200 or not pages:
            return {"ok": False, "stage": "me_accounts", "error": b2.get("error") or "연동된 Facebook 페이지를 찾지 못했습니다."}

        target_page = pages[0]
        for p in pages:
            pname = str(p.get("name") or "")
            plink = str(p.get("link") or "")
            if "실무반" in pname or "insilvan" in plink.lower():
                target_page = p
                break

        page_id = str(target_page.get("id") or "").strip()
        page_name = str(target_page.get("name") or "인테리어 실무반").strip()
        page_token = str(target_page.get("access_token") or "").strip()
        ig_biz_id = str(((target_page.get("instagram_business_account") or {}).get("id")) or os.getenv("META_IG_BUSINESS_ID") or "").strip()
        if not page_token:
            return {"ok": False, "stage": "page_token", "error": "페이지 액세스 토큰을 추출하지 못했습니다."}

        # 3) Verify token via GET /me
        r3 = client.get(f"{base}/me", params={"fields": "id,name", "access_token": page_token})
        b3 = r3.json() if r3.content else {}
        if r3.status_code != 200 or "id" not in b3:
            return {"ok": False, "stage": "verify_me", "error": b3.get("error") or b3}

        # 4) Persist to .env, os.environ, and SQLite sns_accounts
        env_updates = {
            "META_APP_ID": aid,
            "META_APP_SECRET": asec,
            "META_GRAPH_ACCESS_TOKEN": long_user_token,
            "META_FB_PAGE_ACCESS_TOKEN": page_token,
            "META_FB_PAGE_ID": page_id,
        }
        if ig_biz_id:
            env_updates["META_IG_BUSINESS_ID"] = ig_biz_id
        _upsert_env_values(target_env, env_updates)
        for k, v in env_updates.items():
            os.environ[k] = v

        now_iso = datetime.now(timezone(timedelta(hours=9))).isoformat()
        with write_tx() as conn:
            conn.execute(
                "UPDATE sns_accounts SET token_status = 'OK', updated_at = ? WHERE platform IN ('INSTAGRAM', 'FACEBOOK')",
                (now_iso,),
            )
            fb_row = conn.execute("SELECT id FROM sns_accounts WHERE platform = 'FACEBOOK' AND is_own = 1 LIMIT 1").fetchone()
            if fb_row:
                conn.execute(
                    "UPDATE sns_accounts SET external_id = ?, display_name = ?, token_status = 'OK', updated_at = ? WHERE id = ?",
                    (page_id, page_name, now_iso, fb_row["id"]),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO sns_accounts (platform, handle, external_id, display_name, is_own, is_active, token_status, created_at, updated_at)
                    VALUES ('FACEBOOK', 'insilvan.woojin', ?, ?, 1, 1, 'OK', ?, ?)
                    """,
                    (page_id, page_name, now_iso, now_iso),
                )

        return {
            "ok": True,
            "verified": True,
            "pageId": page_id,
            "pageName": page_name,
            "igBusinessId": ig_biz_id,
            "meVerifiedName": str(b3.get("name") or page_name),
            "message": f"🟢 영구 페이지 토큰({page_name}) 갱신 및 검증 완료! (.env + DB 반영됨)",
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
    finally:
        if own_client:
            client.close()


class StyleBenchmarkCreateRequest(BaseModel):
    title: str = "외부 상위권 참고글"
    channel: str = "blog"
    raw_text: str
    note: str = ""


@router.get("/api/style/dna")
def api_style_get_dna():
    dna = load_style_dna_v2()
    return {"ok": bool(dna), "dna": dna}


@router.post("/api/style/learn")
def api_style_learn_from_db():
    dna = learn_author_style_from_db()
    return {"ok": True, "dna": dna}


@router.get("/api/style/benchmarks")
def api_style_list_benchmarks(channel: str = ""):
    return list_style_benchmarks(channel=channel)


@router.post("/api/style/benchmarks")
def api_style_add_benchmark(req: StyleBenchmarkCreateRequest):
    if not (req.raw_text or "").strip():
        raise HTTPException(status_code=400, detail="참고글 본문을 입력해 주세요.")
    return add_style_benchmark(title=req.title, channel=req.channel, raw_text=req.raw_text, note=req.note)


@router.delete("/api/style/benchmarks/{benchmark_id}")
def api_style_delete_benchmark(benchmark_id: int):
    return delete_style_benchmark(benchmark_id)


@router.post("/api/sns/meta/refresh-long-lived-token")
def api_refresh_meta_long_lived_token(req: MetaTokenRefreshRequest):
    return exchange_and_persist_meta_tokens(
        req.user_access_token,
        app_id=req.app_id or "",
        app_secret=req.app_secret or "",
    )


class ControlChatRequest(BaseModel):
    command: str
    action: Optional[str] = None
    params: Optional[Dict[str, Any]] = None
    source: str = "ui_chat"


@router.get("/api/publish/cooldowns")
def api_publish_cooldowns():
    channels = ["blog", "instagram", "facebook", "youtube_shorts", "youtube_longform", "gbp", "geo"]
    cooldowns = {ch: check_channel_cooldown(ch) for ch in channels}
    yt_quota = check_youtube_upload_quota_guard()
    return {"ok": True, "cooldowns": cooldowns, "youtubeQuota": yt_quota}


@router.post("/api/publish/batch-drafts")
def api_publish_batch_drafts(req: BatchDraftsRequest):
    channels = ["blog", "instagram", "facebook", "youtube_shorts", "gbp", "geo"]
    res = generate_multi_channel_draft(
        channels=channels,
        engine=req.engine or "auto",
        project_slug=req.project_slug or "",
        topic=req.topic or "",
        region=req.region or "",
        pyeong=req.pyeong or "",
        field_notes=req.field_notes or "",
    )
    items: Dict[str, Any] = res.get("drafts") or res.get("results") or res.get("channels") or {}

    # Pre-build Naver Blog Rich HTML for synchronous clipboard copy (no User Activation loss)
    if "blog" in items and isinstance(items["blog"], dict):
        b = items["blog"]
        b["richHtml"] = build_naver_blog_rich_html(
            str(b.get("title") or req.topic or "우진토탈하우징 시공 사례"),
            str(b.get("body") or ""),
            b.get("tags") or [],
        )
        b["blogWriteUrl"] = "https://blog.naver.com/GoBlogWrite.naver?blogId=woojin0141"

    # Pre-sanitize GBP body (auto-strip URLs & phone numbers)
    if "gbp" in items and isinstance(items["gbp"], dict):
        g = items["gbp"]
        sanitized = sanitize_gbp_text(str(g.get("body") or ""))
        g["body"] = sanitized["cleanedText"]
        g["gbpSanitization"] = sanitized

    # Pre-resolve project real photos
    media = resolve_project_media(req.project_slug or req.topic or "", max_photos=3, run_preflight=False)
    pub_img = media.get("public_image_url") or ""
    loc_img = media.get("local_image_path") or ""

    saved_ids: Dict[str, int] = {}
    for ch_name, d_item in items.items():
        if isinstance(d_item, dict) and d_item.get("body"):
            d_item["imageUrl"] = pub_img
            d_item["localImagePath"] = loc_img
            try:
                sv = save_ai_draft(
                    channel=ch_name,
                    project_slug=req.project_slug or media.get("matchedSlug") or "",
                    topic=req.topic or media.get("matchedTitle") or "",
                    title=str(d_item.get("title") or req.topic or ""),
                    body=str(d_item.get("body") or ""),
                    tags=d_item.get("tags") or [],
                    mode=str(res.get("used_engine") or req.engine or "auto"),
                    quality=d_item.get("quality") or {},
                    image_url=pub_img,
                    local_image_path=loc_img,
                )
                saved_ids[ch_name] = int(sv.get("id") or (sv.get("item") or {}).get("id") or 0)
            except Exception:
                pass

    cooldowns = {ch: check_channel_cooldown(ch) for ch in channels}
    return {
        "ok": True,
        "engine": req.engine or "auto",
        "projectSlug": req.project_slug or media.get("matchedSlug") or "",
        "localFolder": req.local_folder,
        "media": media,
        "savedDraftIds": saved_ids,
        "channels": items,
        "cooldowns": cooldowns,
        "youtubeQuota": check_youtube_upload_quota_guard(),
    }


@router.get("/api/publish/resolve-media")
def api_publish_resolve_media(query: str = "", max_photos: int = 6, room: str = "", preflight: bool = False):
    return resolve_project_media(query, max_photos=max_photos, room=room or None, run_preflight=preflight)


@router.get("/api/publish/resolve-media-by-room")
def api_publish_resolve_media_by_room(
    query: str = "",
    channel: str = "facebook",
    max_per_room: int = 6,
    min_per_room: int = 1,
):
    from services.project_media_resolver import resolve_project_media_by_room

    return resolve_project_media_by_room(
        query,
        channel=channel,
        max_per_room=max_per_room,
        min_per_room=min_per_room,
    )


@router.post("/api/publish/room-series")
def api_publish_room_series(req: RoomSeriesRequest):
    from services.room_series_publisher import schedule_room_series_publish

    return schedule_room_series_publish(
        project_slug_or_title=req.project_slug_or_title,
        channels=req.channels,
        rooms=req.rooms,
        max_per_room=req.max_per_room,
        min_per_room=req.min_per_room,
        enhance_photo=req.enhance_photo,
        add_watermark=req.add_watermark,
        start_date=req.start_date,
        dry_run=req.dry_run,
    )


@router.post("/api/publish/auto-generate-and-publish")
def api_publish_auto_generate_and_publish(req: AutoGeneratePublishRequest):
    return run_auto_generate_and_publish(
        project_slug_or_memo=req.project_slug_or_memo,
        project_title=req.project_title,
        channels=req.channels,
        engine=req.engine,
        auto_publish=req.auto_publish,
        enhance_photo=req.enhance_photo,
        add_watermark=req.add_watermark,
        field_notes=req.field_notes,
    )


def _img_to_preview_data_url(path: Path, max_side: int = 720) -> str:
    with Image.open(path) as im:
        rgb = im.convert("RGB")
        w, h = rgb.size
        if max(w, h) > max_side:
            sc = max_side / float(max(w, h))
            rgb = rgb.resize((max(1, int(w * sc)), max(1, int(h * sc))), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        rgb.save(buf, format="JPEG", quality=85)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return f"data:image/jpeg;base64,{b64}"


@router.get("/api/publish/enhance-preview")
def api_publish_enhance_preview(local_path: str, channel: str = "facebook", add_watermark: bool = False):
    try:
        resolved = validate_local_folder_whitelist(local_path)
    except ValueError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    enh = enhance_interior_photo(resolved, channel=channel, add_watermark=add_watermark)
    if not enh.get("ok"):
        raise HTTPException(status_code=400, detail=enh.get("error", "사진 보정 실패"))
    return {
        "ok": True,
        "originalDataUrl": _img_to_preview_data_url(resolved),
        "enhancedDataUrl": _img_to_preview_data_url(Path(enh["enhancedPath"])),
        "meta": enh,
    }


@router.put("/api/publish/drafts/{draft_id}/media")
def api_update_draft_media(draft_id: int, req: DraftMediaUpdateRequest):
    res = update_ai_draft_media(draft_id, image_url=req.image_url, local_image_path=req.local_image_path)
    if not res.get("ok"):
        raise HTTPException(status_code=404, detail=res.get("error", "초안을 찾을 수 없습니다."))
    return res


@router.get("/api/publish/drafts")
def api_publish_list_drafts(channel: str = "", limit: int = 20):
    return list_ai_drafts(channel=channel, limit=limit)


@router.post("/api/publish/drafts/{draft_id}/publish-now")
def api_publish_draft_now(draft_id: int, dry_run: bool = False):
    fetched = get_ai_draft(draft_id)
    if not fetched or not fetched.get("item"):
        raise HTTPException(status_code=404, detail="초안을 찾을 수 없습니다.")
    item = fetched["item"]
    ch = str(item.get("channel") or "")
    proj_slug = str(item.get("project_slug") or "")
    local_paths = []
    if item.get("local_image_path"):
        local_paths.append(str(item["local_image_path"]))
    if proj_slug and ch.lower() in ("facebook", "instagram"):
        media = resolve_project_media(proj_slug, channel=ch, max_photos=6)
        resolved_locals = [str(p.get("local_image_path") or "") for p in (media.get("photos") or []) if p.get("local_image_path")]
        if len(resolved_locals) >= 2:
            local_paths = resolved_locals[:6]
    return execute_channel_publish(
        channel=ch,
        title=str(item.get("title") or ""),
        body=str(item.get("body") or ""),
        image_url=str(item.get("image_url") or ""),
        local_image_path=str(item.get("local_image_path") or ""),
        local_image_paths=local_paths,
        hashtags=item.get("tags") or [],
        project_slug=proj_slug,
        enhance_photo=True,
        dry_run=dry_run,
    )


@router.post("/api/publish/execute")
def api_publish_execute(req: PublishExecuteRequest):
    return execute_channel_publish(
        channel=req.channel,
        title=req.title,
        body=req.body,
        image_url=req.image_url,
        local_image_path=req.local_image_path,
        hashtags=req.hashtags,
        project_slug=req.project_slug,
        dry_run=req.dry_run,
        enhance_photo=req.enhance_photo,
        add_watermark=req.add_watermark,
    )


@router.post("/api/publish/homepage-deploy")
async def api_publish_homepage_deploy():
    return await run_homepage_deploy_safe()


@router.post("/api/publish/open-local-folder")
def api_publish_open_local_folder(req: OpenLocalFolderRequest):
    try:
        resolved_path = validate_local_folder_whitelist(req.folder_path)
    except ValueError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    resolved = str(resolved_path)
    opened = False
    if os.name == "nt" and hasattr(os, "startfile"):
        try:
            os.startfile(resolved)
            opened = True
        except Exception as exc:
            return {"ok": False, "path": resolved, "error": str(exc)}
    return {"ok": True, "path": resolved, "opened": opened}


@router.post("/api/control/chat")
def api_control_chat(req: ControlChatRequest):
    return dispatch_control_action(
        command_text=req.command,
        source=req.source or "ui_chat",
        action=req.action,
        params=req.params,
    )


@router.post("/api/control/approve/{approval_id}")
def api_control_approve(approval_id: str):
    res = approve_staged_action(approval_id)
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "승인 처리 실패"))
    return res


@router.get("/api/control/logs")
def api_control_logs(limit: int = 20):
    return list_recent_control_logs(limit=max(1, min(limit, 100)))


@router.get("/api/control/drive-queue/status")
def api_drive_queue_status():
    st = get_drive_bridge_status()
    return {
        "ok": True,
        "docTitle": QUEUE_DOC_NAME,
        "docId": DEFAULT_QUEUE_DOC_ID,
        "mergeOnWrite": True,
        "smartQuoteNormalization": True,
        **st,
    }


@router.post("/api/control/drive-queue/poll")
def api_drive_queue_poll(doc_id: Optional[str] = None):
    return poll_google_drive_queue_once(doc_id=doc_id)
