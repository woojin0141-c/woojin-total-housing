"""
FastAPI Router for Gemini Hybrid AI Assistant (`/api/ai/*`).
All routes are synchronous `def` routes so FastAPI executes them safely in threadpool
without blocking the asyncio event loop (AGENTS.md Section 6.C).
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from services.gemini_hybrid import (
    generate_geo_brief,
    generate_hooks_for_project,
    get_ai_hybrid_status,
    polish_content,
)

router = APIRouter(prefix="/api/ai", tags=["ai-hybrid"])


class AiPolishRequest(BaseModel):
    channel: str = "blog"  # "blog" | "instagram"
    title: Optional[str] = ""
    body: str
    target_keyword: Optional[str] = ""
    image_count: int = 25
    editing_log_no: Optional[str] = ""


class AiHooksRequest(BaseModel):
    project_slug: str
    platform: Optional[str] = "both"  # "both" | "youtube" | "instagram"


class AiGeoBriefRequest(BaseModel):
    project_slug: Optional[str] = ""
    topic: Optional[str] = ""
    raw_facts: Optional[str] = ""


@router.get("/status")
def ai_status_endpoint():
    return get_ai_hybrid_status()


@router.post("/polish")
def ai_polish_endpoint(req: AiPolishRequest):
    if not (req.body or "").strip():
        raise HTTPException(status_code=400, detail="다듬을 본문 또는 캡션을 입력해 주세요.")
    return polish_content(
        channel=req.channel or "blog",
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
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
