"""
FastAPI Router for integrated Shorts Studio (`/api/shorts/*`, v4.1).
All routes are synchronous `def` routes (FastAPI executes them safely in threadpool)
and heavy rendering / uploads run asynchronously in background worker threads.
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from services.shorts_bridge import (
    get_shorts_job,
    get_shorts_status,
    list_shorts_jobs,
    list_shorts_outputs,
    list_shorts_projects,
    preview_shorts_quality_gate,
    resolve_safe_media_path,
    resolve_safe_style_preview_path,
    start_shorts_render_job,
    start_single_upload_job,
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
    mode: Optional[str] = "single"  # "single" | "random_pack"
    count: int = 1
    custom_title: Optional[str] = ""
    custom_description: Optional[str] = ""
    dry_run: bool = False


class ShortsAutopilotToggleRequest(BaseModel):
    enabled: bool


class ShortsUploadRequest(BaseModel):
    output_id: str
    title: Optional[str] = ""
    description: Optional[str] = ""
    slot_index: int = 0
    dry_run: bool = False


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
            count=req.count,
            custom_title=req.custom_title or "",
            custom_description=req.custom_description or "",
            dry_run=req.dry_run,
        )
        return {"ok": True, "job": job}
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
        )
        return {"ok": True, "job": job}
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))
