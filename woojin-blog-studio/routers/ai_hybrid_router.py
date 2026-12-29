"""
FastAPI Router for Multi-AI Engine Manager (Gemini · Claude · GPT) & Unified Writing Studio (`/api/ai/*`).
All routes are synchronous `def` routes so FastAPI executes them safely in threadpool
without blocking the asyncio event loop (AGENTS.md Section 6.C).
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Body, HTTPException, Query
from pydantic import BaseModel

from services.ai_engine_manager import ping_ai_engines
from services.ai_writing_studio import (
    delete_ai_draft,
    generate_blog_draft,
    generate_channel_draft,
    generate_facebook_draft,
    generate_multi_channel_draft,
    get_ai_draft,
    list_ai_drafts,
    save_ai_draft,
)
from services.gemini_hybrid import (
    generate_geo_brief,
    generate_hooks_for_project,
    get_ai_hybrid_status,
    polish_content,
)

router = APIRouter(prefix="/api/ai", tags=["ai-hybrid"])


class AiTestConnectionRequest(BaseModel):
    engine: Optional[str] = "all"  # all | gemini | claude | openai


class AiPolishRequest(BaseModel):
    channel: str = "blog"  # "blog" | "instagram" | "facebook" | "youtube" | "gbp"
    engine: Optional[str] = "auto"
    title: Optional[str] = ""
    body: str
    target_keyword: Optional[str] = ""
    image_count: int = 25
    editing_log_no: Optional[str] = ""


class AiHooksRequest(BaseModel):
    project_slug: str
    platform: Optional[str] = "both"
    engine: Optional[str] = "auto"


class AiGeoBriefRequest(BaseModel):
    project_slug: Optional[str] = ""
    topic: Optional[str] = ""
    raw_facts: Optional[str] = ""
    engine: Optional[str] = "auto"


class AiBlogDraftRequest(BaseModel):
    engine: Optional[str] = "auto"
    project_slug: Optional[str] = ""
    topic: Optional[str] = ""
    region: Optional[str] = ""
    pyeong: Optional[str] = ""
    main_keywords: Optional[List[str]] = None
    field_notes: Optional[str] = ""
    photo_count: int = 25
    signature_variant: Optional[str] = "auto"


class AiFacebookDraftRequest(BaseModel):
    engine: Optional[str] = "auto"
    project_slug: Optional[str] = ""
    post_type: Optional[str] = "case_story"
    topic: Optional[str] = ""
    field_notes: Optional[str] = ""
    cta_target: Optional[str] = "estimate"


class AiChannelDraftRequest(BaseModel):
    channel: str = "instagram"
    engine: Optional[str] = "auto"
    project_slug: Optional[str] = ""
    topic: Optional[str] = ""
    field_notes: Optional[str] = ""


class AiMultiChannelDraftRequest(BaseModel):
    channels: List[str] = ["blog", "facebook", "instagram", "youtube_shorts"]
    engine: Optional[str] = "auto"
    project_slug: Optional[str] = ""
    topic: Optional[str] = ""
    region: Optional[str] = ""
    pyeong: Optional[str] = ""
    main_keywords: Optional[List[str]] = None
    field_notes: Optional[str] = ""
    photo_count: int = 25
    signature_variant: Optional[str] = "auto"
    facebook_post_type: Optional[str] = "case_story"


class AiDraftSaveRequest(BaseModel):
    channel: str = "blog"
    project_slug: Optional[str] = ""
    topic: Optional[str] = ""
    title: Optional[str] = ""
    body: str
    tags: Optional[List[str]] = None
    first_comment: Optional[str] = ""
    cta_block: Optional[str] = ""
    mode: Optional[str] = "local_fallback"
    quality: Optional[Dict[str, Any]] = None
    meta: Optional[Dict[str, Any]] = None


@router.get("/status")
def ai_status_endpoint():
    return get_ai_hybrid_status()


@router.get("/engines")
def ai_engines_endpoint():
    st = get_ai_hybrid_status()
    return {
        "ok": True,
        "default_engine": st["default_engine"],
        "enabled_engines": st["enabled_engines"],
        "engines": st["engines"],
    }


@router.post("/test-connection")
def ai_test_connection_endpoint(req: Optional[AiTestConnectionRequest] = Body(default=None)):
    eng = (req.engine if req else "all") or "all"
    return ping_ai_engines(engine=eng)


@router.post("/blog-draft")
def ai_blog_draft_endpoint(req: AiBlogDraftRequest):
    return generate_blog_draft(
        engine=req.engine or "auto",
        project_slug=req.project_slug or "",
        topic=req.topic or "",
        region=req.region or "",
        pyeong=req.pyeong or "",
        main_keywords=req.main_keywords,
        field_notes=req.field_notes or "",
        photo_count=req.photo_count,
        signature_variant=req.signature_variant or "auto",
    )


@router.post("/facebook-draft")
def ai_facebook_draft_endpoint(req: AiFacebookDraftRequest):
    return generate_facebook_draft(
        engine=req.engine or "auto",
        project_slug=req.project_slug or "",
        post_type=req.post_type or "case_story",
        topic=req.topic or "",
        field_notes=req.field_notes or "",
        cta_target=req.cta_target or "estimate",
    )


@router.post("/channel-draft")
def ai_channel_draft_endpoint(req: AiChannelDraftRequest):
    try:
        return generate_channel_draft(
            channel=req.channel,
            engine=req.engine or "auto",
            project_slug=req.project_slug or "",
            topic=req.topic or "",
            field_notes=req.field_notes or "",
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/multi-channel-draft")
def ai_multi_channel_draft_endpoint(req: AiMultiChannelDraftRequest):
    return generate_multi_channel_draft(
        channels=req.channels,
        engine=req.engine or "auto",
        project_slug=req.project_slug or "",
        topic=req.topic or "",
        region=req.region or "",
        pyeong=req.pyeong or "",
        main_keywords=req.main_keywords,
        field_notes=req.field_notes or "",
        photo_count=req.photo_count,
        signature_variant=req.signature_variant or "auto",
        facebook_post_type=req.facebook_post_type or "case_story",
    )


@router.post("/polish")
def ai_polish_endpoint(req: AiPolishRequest):
    if not (req.body or "").strip():
        raise HTTPException(status_code=400, detail="다듬을 본문 또는 캡션을 입력해 주세요.")
    return polish_content(
        channel=req.channel or "blog",
        engine=req.engine or "auto",
        title=req.title or "",
        body=req.body,
        target_keyword=req.target_keyword or "",
        image_count=req.image_count,
        editing_log_no=req.editing_log_no or "",
    )


@router.post("/hooks")
def ai_hooks_endpoint(req: AiHooksRequest):
    if not (req.project_slug or "").strip():
        raise HTTPException(status_code=400, detail="쇼츠·릴스 기획을 생성할 홈페이지 현장을 선택해 주세요.")
    try:
        return generate_hooks_for_project(
            project_slug=req.project_slug,
            platform=req.platform or "both",
            engine=req.engine or "auto",
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/geo-brief")
def ai_geo_brief_endpoint(req: AiGeoBriefRequest):
    try:
        return generate_geo_brief(
            project_slug=req.project_slug or "",
            topic=req.topic or "",
            raw_facts=req.raw_facts or "",
            engine=req.engine or "auto",
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/drafts")
def ai_list_drafts_endpoint(
    channel: str = Query(""),
    q: str = Query(""),
    limit: int = Query(30, ge=1, le=100),
):
    return list_ai_drafts(channel=channel, q=q, limit=limit)


@router.post("/drafts")
def ai_save_draft_endpoint(req: AiDraftSaveRequest):
    if not (req.body or "").strip():
        raise HTTPException(status_code=400, detail="저장할 초안 본문이 비어 있습니다.")
    return save_ai_draft(
        channel=req.channel,
        project_slug=req.project_slug or "",
        topic=req.topic or "",
        title=req.title or "",
        body=req.body,
        tags=req.tags,
        first_comment=req.first_comment or "",
        cta_block=req.cta_block or "",
        mode=req.mode or "local_fallback",
        quality=req.quality,
        meta=req.meta,
    )


@router.get("/drafts/{draft_id}")
def ai_get_draft_endpoint(draft_id: int):
    found = get_ai_draft(draft_id)
    if not found:
        raise HTTPException(status_code=404, detail="해당 초안을 찾을 수 없습니다.")
    return found


@router.delete("/drafts/{draft_id}")
def ai_delete_draft_endpoint(draft_id: int):
    res = delete_ai_draft(draft_id)
    if not res.get("deleted"):
        raise HTTPException(status_code=404, detail="삭제할 초안을 찾을 수 없습니다.")
    return res


class AiImageGenRequest(BaseModel):
    topic: str
    region: str = ""
    pyeong: str = ""
    style: str = "interior_concept"
    count: int = 2
    field_notes: str = ""


@router.post("/generate-images")
def ai_generate_images_endpoint(req: AiImageGenRequest):
    from services.ai_image_gen import generate_free_topic_images
    return generate_free_topic_images(
        topic=req.topic,
        region=req.region,
        pyeong=req.pyeong,
        style=req.style,
        count=req.count,
        field_notes=req.field_notes,
    )


@router.get("/generated-image/{filename}")
def ai_get_generated_image_endpoint(filename: str):
    from fastapi.responses import FileResponse
    from services.ai_image_gen import resolve_safe_ai_image_path
    path = resolve_safe_ai_image_path(filename)
    if not path:
        raise HTTPException(status_code=404, detail="생성된 이미지를 찾을 수 없습니다.")
    return FileResponse(path, media_type="image/webp", filename=path.name)
