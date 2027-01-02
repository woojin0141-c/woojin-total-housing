"""
FastAPI Router for integrated Shorts Studio (`/api/shorts/*`, v4.1).
All routes are synchronous `def` routes (FastAPI executes them safely in threadpool)
and heavy rendering / uploads run asynchronously in background worker threads.
"""
from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from services.shorts_v6_engine import (
    build_v6_photo_library,
    generate_v6_storyboard,
    resolve_safe_v6_photo_path,
    start_v6_storyboard_render_job,
)

from services.shorts_bridge import (
    DuplicateUploadBlockedError,
    cancel_upload_queue_item,
    check_shorts_duplicate,
    get_shorts_job,
    get_shorts_status,
    get_viewer_reactions_report,
    list_3d_studio_catalog,
    list_shorts_jobs,
    list_shorts_outputs,
    list_shorts_projects,
    list_upload_queues,
    preview_shorts_quality_gate,
    process_pending_upload_queues,
    resolve_safe_media_path,
    resolve_safe_style_preview_path,
    start_3d_physics_render_job,
    start_longform_render_job,
    start_shorts_render_job,
    start_single_upload_job,
    sync_viewer_reactions_and_reflect,
    toggle_autopilot,
)

router = APIRouter(prefix="/api/shorts", tags=["shorts-studio"])


class ShortsPreviewGateRequest(BaseModel):
    title: str
    description: Optional[str] = ""
    project_slug: Optional[str] = ""


class ShortsRenderRequest(BaseModel):
    project_slug: Optional[str] = ""
    format_id: Optional[str] = "insilvan_vlog"
    voice_id: Optional[str] = "gemini:Kore"
    emotion_id: Optional[str] = "auto"
    pace_id: Optional[str] = "standard"
    mode: Optional[str] = "single"  # "single" | "random_pack" | "views_rank_pack"
    platform_target: Optional[str] = "balanced"  # "balanced" | "instagram" | "youtube" | "both" | "all"
    count: int = 1
    auto_upload: bool = False
    custom_title: Optional[str] = ""
    custom_description: Optional[str] = ""
    dry_run: bool = False
    force_duplicate: bool = False


class ShortsDuplicateCheckRequest(BaseModel):
    platform: Optional[str] = "youtube"
    project_slug: Optional[str] = ""
    output_id: Optional[str] = ""
    title: Optional[str] = ""
    description: Optional[str] = ""
    cooldown_days: int = 21


class ShortsQueueCancelRequest(BaseModel):
    platform: Optional[str] = "youtube"
    reason: Optional[str] = "통합관리센터 관리자 수동 취소"


class ShortsReactionSyncRequest(BaseModel):
    tracking_since: Optional[str] = "2026-12-26"
    sync_live_api: bool = True


class LongformRenderRequest(BaseModel):
    query: Optional[str] = "더룸"
    voice_id: Optional[str] = "gemini:Kore"
    target_duration_sec: int = 300
    style: Optional[str] = "videomug"
    speed_factor: float = 1.22
    dry_run: bool = False


class Studio3dRenderRequest(BaseModel):
    template_key: str = "sample1"  # "sample1" | "sample2"
    voice_name: str = "Charon"
    fast_2x: bool = True
    out_name: Optional[str] = ""
    custom_lines: Optional[list[str]] = None
    split_top_label: Optional[str] = ""
    split_bot_label: Optional[str] = ""
    dry_run: bool = False


class ShortsAutopilotToggleRequest(BaseModel):
    enabled: bool


class ShortsUploadRequest(BaseModel):
    output_id: str
    title: Optional[str] = ""
    description: Optional[str] = ""
    slot_index: int = 0
    dry_run: bool = False
    force_duplicate: bool = False


@router.get("/status")
def shorts_status_endpoint():
    return get_shorts_status()


@router.get("/projects")
def shorts_projects_endpoint():
    return list_shorts_projects()


@router.post("/preview-gate")
def shorts_preview_gate_endpoint(req: ShortsPreviewGateRequest):
    return preview_shorts_quality_gate(
        title=req.title,
        description=req.description or "",
        project_slug=req.project_slug or "",
        record_audit=False,
    )


@router.post("/duplicate-check")
def shorts_duplicate_check_endpoint(req: ShortsDuplicateCheckRequest):
    return check_shorts_duplicate(
        platform=req.platform or "youtube",
        project_slug=req.project_slug or "",
        output_id=req.output_id or "",
        title=req.title or "",
        description=req.description or "",
        cooldown_days=req.cooldown_days,
    )


@router.get("/upload-queues")
def shorts_upload_queues_endpoint():
    return list_upload_queues()


@router.post("/queues/{queue_id}/cancel")
def shorts_cancel_queue_endpoint(queue_id: str, req: Optional[ShortsQueueCancelRequest] = None):
    body = req or ShortsQueueCancelRequest()
    try:
        return cancel_upload_queue_item(
            queue_id=queue_id,
            platform=body.platform or "youtube",
            reason=body.reason or "통합관리센터 관리자 수동 취소",
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/render")
def shorts_render_endpoint(req: ShortsRenderRequest):
    try:
        job = start_shorts_render_job(
            project_slug=req.project_slug or "",
            format_id=req.format_id or "insilvan_vlog",
            voice_id=req.voice_id or "gemini:Kore",
            emotion_id=req.emotion_id or "auto",
            pace_id=req.pace_id or "standard",
            mode=req.mode or "single",
            platform_target=req.platform_target or "balanced",
            count=req.count,
            auto_upload=req.auto_upload,
            custom_title=req.custom_title or "",
            custom_description=req.custom_description or "",
            dry_run=req.dry_run,
            force_duplicate=req.force_duplicate,
        )
        return {"ok": True, "job": job}
    except DuplicateUploadBlockedError as exc:
        raise HTTPException(status_code=409, detail={"message": str(exc), "duplicate": exc.duplicate_report})
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/jobs")
def shorts_jobs_list_endpoint():
    return {"ok": True, "items": list_shorts_jobs()}


@router.get("/jobs/{job_id}")
def shorts_job_detail_endpoint(job_id: str):
    job = get_shorts_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="해당 숏츠 작업을 찾을 수 없습니다.")
    return {"ok": True, "job": job}


@router.get("/outputs")
def shorts_outputs_endpoint():
    return list_shorts_outputs()


@router.get("/style-preview/{format_id}")
def shorts_style_preview_endpoint(format_id: str):
    path = resolve_safe_style_preview_path(format_id)
    if not path:
        raise HTTPException(status_code=404, detail="스타일 미리보기 영상을 찾을 수 없습니다.")
    return FileResponse(str(path), media_type="video/mp4", filename=path.name)


@router.get("/media/{output_id}/{kind}")
def shorts_media_stream_endpoint(output_id: str, kind: str):
    path = resolve_safe_media_path(output_id, kind)
    if not path:
        raise HTTPException(status_code=404, detail="미디어 파일을 찾을 수 없습니다.")
    if kind == "video":
        return FileResponse(str(path), media_type="video/mp4", filename=path.name)
    if kind == "thumb":
        ext = path.suffix.lower()
        mtype = "image/png" if ext == ".png" else ("image/webp" if ext == ".webp" else "image/jpeg")
        return FileResponse(str(path), media_type=mtype, filename=path.name)
    text = path.read_text(encoding="utf-8", errors="replace")
    return PlainTextResponse(text, media_type="text/plain; charset=utf-8")


@router.post("/autopilot/toggle")
def shorts_autopilot_toggle_endpoint(req: ShortsAutopilotToggleRequest):
    return toggle_autopilot(enabled=req.enabled)


@router.post("/upload")
def shorts_upload_endpoint(req: ShortsUploadRequest):
    try:
        job = start_single_upload_job(
            output_id=req.output_id,
            title=req.title or "",
            description=req.description or "",
            slot_index=req.slot_index,
            dry_run=req.dry_run,
            force_duplicate=req.force_duplicate,
        )
        return {"ok": True, "job": job}
    except DuplicateUploadBlockedError as exc:
        raise HTTPException(status_code=409, detail={"message": str(exc), "duplicate": exc.duplicate_report})
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/reactions")
def shorts_reactions_report_endpoint(tracking_since: str = "2026-12-26"):
    return get_viewer_reactions_report(tracking_since=tracking_since)


@router.post("/reactions/sync")
def shorts_reactions_sync_endpoint(req: Optional[ShortsReactionSyncRequest] = None):
    body = req or ShortsReactionSyncRequest()
    return sync_viewer_reactions_and_reflect(
        tracking_since=body.tracking_since or "2026-12-26",
        sync_live_api=bool(body.sync_live_api),
    )


@router.post("/queues/process")
def shorts_process_queues_endpoint():
    return process_pending_upload_queues()


@router.get("/3d-studio")
def shorts_3d_studio_endpoint():
    return list_3d_studio_catalog()


@router.post("/3d-studio/render")
def shorts_3d_studio_render_endpoint(req: Studio3dRenderRequest):
    try:
        job = start_3d_physics_render_job(
            template_key=req.template_key,
            voice_name=req.voice_name,
            fast_2x=req.fast_2x,
            out_name=req.out_name or "",
            custom_lines=req.custom_lines,
            split_top_label=req.split_top_label or "",
            split_bot_label=req.split_bot_label or "",
            dry_run=req.dry_run,
        )
        return {"ok": True, "job": job}
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/longform/render")
def shorts_longform_render_endpoint(req: LongformRenderRequest):
    job = start_longform_render_job(
        query=req.query or "더룸",
        voice_id=req.voice_id or "gemini:Kore",
        target_duration_sec=req.target_duration_sec,
        style=req.style or "videomug",
        speed_factor=req.speed_factor,
        dry_run=req.dry_run,
    )
    return {"ok": True, "job": job}


# ==================== SHORTS DIRECTOR STUDIO v6.0 ROUTES ====================
class ShortsV6StoryboardRequest(BaseModel):
    mode: str = "site"  # "site" | "free_topic"
    project_slug: Optional[str] = ""
    custom_topic: Optional[str] = ""
    format_id: Optional[str] = "insilvan_vlog"
    voice_id: Optional[str] = "gemini:Kore"
    pace_id: Optional[str] = "standard"
    cut_count: int = 6


class ShortsV6RenderRequest(BaseModel):
    mode: Optional[str] = "site"
    slug: Optional[str] = ""
    formatId: Optional[str] = "insilvan_vlog"
    voiceId: Optional[str] = "gemini:Kore"
    paceId: Optional[str] = "standard"
    title: Optional[str] = ""
    subtitle: Optional[str] = ""
    description: Optional[str] = ""
    cuts: list[dict[str, Any]] = []
    dry_run: bool = False


@router.get("/v6/sites")
def shorts_v6_sites_endpoint():
    lib = build_v6_photo_library()
    return {"ok": True, "siteCount": lib["siteCount"], "photoCount": lib["photoCount"], "sites": lib["sites"]}


@router.get("/v6/photo-library")
def shorts_v6_photo_library_endpoint(q: str = "", room: str = "", slug: str = "", limit: int = 80):
    lib = build_v6_photo_library()
    photos = lib["allPhotos"]
    if slug:
        photos = [p for p in photos if p["slug"] == slug]
    if room and room != "all":
        photos = [p for p in photos if p["roomTag"] == room]
    if q:
        ql = q.strip().lower()
        photos = [p for p in photos if ql in f"{p['siteName']} {p['roomTag']} {p['alt']} {p['section']}".lower()]
    return {"ok": True, "total": len(photos), "items": photos[: max(1, min(150, limit))]}


@router.get("/v6/photo/{slug}/{filename}")
def shorts_v6_photo_endpoint(slug: str, filename: str):
    p = resolve_safe_v6_photo_path(slug, filename)
    if not p:
        raise HTTPException(status_code=404, detail="사진을 찾을 수 없습니다.")
    ext = p.suffix.lower()
    mtype = "image/webp" if ext == ".webp" else ("image/png" if ext == ".png" else "image/jpeg")
    return FileResponse(str(p), media_type=mtype, filename=p.name)


@router.post("/v6/storyboard")
def shorts_v6_storyboard_endpoint(req: ShortsV6StoryboardRequest):
    try:
        return generate_v6_storyboard(
            mode=req.mode or "site",
            project_slug=req.project_slug or "",
            custom_topic=req.custom_topic or "",
            format_id=req.format_id or "insilvan_vlog",
            voice_id=req.voice_id or "gemini:Kore",
            pace_id=req.pace_id or "standard",
            cut_count=req.cut_count,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/v6/render")
def shorts_v6_render_endpoint(req: ShortsV6RenderRequest):
    try:
        job = start_v6_storyboard_render_job(req.model_dump(), dry_run=req.dry_run)
        return {"ok": True, "job": job}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
