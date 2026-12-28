"""
FastAPI Router for v4.3.2 All-Channel 1-Click Publisher (`/api/publish/*`)
and Gemini Direct Control 3-Way Bridge (`/api/control/*`).
"""
from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from collectors.youtube_collector import get_youtube_quota_status
from services.ai_writing_studio import generate_multi_channel_draft
from services.control_dispatcher import (
    approve_staged_action,
    dispatch_control_action,
    list_recent_control_logs,
)
from services.drive_command_bridge import (
    QUEUE_DOC_NAME,
    process_command_queue_once,
)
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

    cooldowns = {ch: check_channel_cooldown(ch) for ch in channels}
    return {
        "ok": True,
        "engine": req.engine or "auto",
        "projectSlug": req.project_slug,
        "localFolder": req.local_folder,
        "channels": items,
        "cooldowns": cooldowns,
        "youtubeQuota": check_youtube_upload_quota_guard(),
    }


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
    return {
        "ok": True,
        "docTitle": QUEUE_DOC_NAME,
        "pollIntervalSec": 20,
        "mergeOnWrite": True,
        "smartQuoteNormalization": True,
    }


@router.post("/api/control/drive-queue/poll")
def api_drive_queue_poll():
    return {
        "ok": True,
        "docTitle": QUEUE_DOC_NAME,
        "message": "Drive 제어명령 큐 폴러가 준비되었습니다(스마트 따옴표 정규화 · Merge-on-Write 활성).",
    }
