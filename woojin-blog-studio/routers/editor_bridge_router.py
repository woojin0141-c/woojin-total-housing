"""
FastAPI Router for Woojin Editor Bridge (Chrome Extension Human-in-the-Loop Naver Blog Assist).
All endpoints use synchronous `def` handlers so FastAPI runs SQLite/analyzer calls off the event loop.
"""

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field

from services.naver_editor_bridge import (
    BridgeLockedPostError,
    BridgeSafetyLimitError,
    build_extension_zip_bytes,
    cancel_patch,
    create_or_update_patch,
    get_active_patch_for_logno,
    get_bridge_status,
    list_editor_patches,
    mark_patch_applied,
    mark_patch_published,
)

router = APIRouter(prefix="/api/editor-bridge", tags=["EditorBridge"])


class PatchReplacementItem(BaseModel):
    find: str = Field(..., min_length=1, max_length=2000)
    replace: str = Field(..., max_length=2000)
    reason: Optional[str] = Field("사용자 지정 치환", max_length=200)


class CreatePatchRequest(BaseModel):
    log_no: str = Field(..., min_length=1, max_length=32)
    custom_title: Optional[str] = Field(None, max_length=300)
    custom_body: Optional[str] = Field(None, max_length=100_000)
    custom_cta_rotation: Optional[str] = Field(None, max_length=4)
    custom_tags: Optional[List[str]] = Field(None, max_length=20)
    custom_replacements: Optional[List[PatchReplacementItem]] = Field(None, max_length=50)
    edit_summary: Optional[str] = Field(None, max_length=500)
    created_by: Optional[str] = Field("통합관리센터", max_length=40)


class MarkAppliedRequest(BaseModel):
    report: Dict[str, Any] = Field(default_factory=dict)


class MarkPublishedRequest(BaseModel):
    before_rank: Optional[str] = Field("", max_length=100)
    summary_override: Optional[str] = Field("", max_length=500)


def _get_app_analyzer():
    import app as main_app

    return main_app._get_analyzer()


@router.get("/status")
def editor_bridge_status():
    return get_bridge_status()


@router.get("/patches")
def editor_bridge_list_patches(
    status: Optional[str] = Query(None),
    limit: int = Query(30, ge=1, le=100),
):
    items = list_editor_patches(status=status, limit=limit)
    return {"ok": True, "total": len(items), "items": items}


@router.post("/patches")
def editor_bridge_create_patch(req: CreatePatchRequest):
    try:
        az = _get_app_analyzer()
        return create_or_update_patch(
            log_no=req.log_no,
            analyzer=az,
            custom_title=req.custom_title,
            custom_body=req.custom_body,
            custom_cta_rotation=req.custom_cta_rotation,
            custom_tags=req.custom_tags,
            custom_replacements=[r.model_dump() for r in req.custom_replacements] if req.custom_replacements else None,
            edit_summary=req.edit_summary,
            created_by=req.created_by or "통합관리센터",
        )
    except BridgeLockedPostError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except BridgeSafetyLimitError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/patches/by-logno/{log_no}")
def editor_bridge_get_by_logno(log_no: str):
    return get_active_patch_for_logno(log_no)


@router.post("/patches/{patch_id}/mark-applied")
def editor_bridge_mark_applied(patch_id: int, req: MarkAppliedRequest = MarkAppliedRequest()):
    try:
        return mark_patch_applied(patch_id, report=req.report)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/patches/{patch_id}/mark-published")
def editor_bridge_mark_published(patch_id: int, req: MarkPublishedRequest = MarkPublishedRequest()):
    try:
        return mark_patch_published(
            patch_id,
            before_rank=req.before_rank or "",
            summary_override=req.summary_override or "",
        )
    except BridgeLockedPostError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except BridgeSafetyLimitError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.delete("/patches/{patch_id}")
def editor_bridge_cancel_patch(patch_id: int):
    try:
        return cancel_patch(patch_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/download-zip")
def editor_bridge_download_zip():
    try:
        data = build_extension_zip_bytes()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return Response(
        content=data,
        media_type="application/zip",
        headers={"Content-Disposition": "attachment; filename=woojin-editor-bridge-chrome-ext.zip"},
    )
