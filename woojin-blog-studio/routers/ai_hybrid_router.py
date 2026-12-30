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


class AiDrivePhotoMatchRequest(BaseModel):
    topic: str = ""
    region: str = ""
    pyeong: str = ""
    project_slug: str = ""
    field_notes: str = ""
    max_photos: int = 6


# Strict category allowlists so e.g. a "신축아파트" post NEVER gets a "구축아파트" photo
_STRICT_INTENT_SLUGS: Dict[str, List[str]] = {
    "new_apt": [
        "ulsan-daun2-umirin-34py-interior",
        "myeongji-hobanjium-34py-remodeling",
        "busan-namgu-daeyeon-hillstate-prugio-remodeling",
    ],
    "bathroom": [
        "busan-gangseo-myeongji-daebang-34py-bathroom",
        "busan-gangseo-myeongji-qeendem-bathroom-remodeling",
        "busan-haeundae-centum-sk-bathroom-remodeling",
        "gijang-jeonggwan-pastella-bathroom-remodeling",
    ],
    "kids_room": [
        "gimhae-samgye-gusan-ipark-kids-room",
        "busan-gimhae-livart-theroom-study",
        "busan-saha-hadan-garaktown-kids-room",
        "busan-yeonje-thesharp-parkcity-34py-kids-room",
        "busan-gijang-jeonggwan-haemoro-39py-kids-rooms",
    ],
    "public": [
        "busan-gangseo-nakdong-art-center-public",
        "busan-nfqs-conference-room-public",
        "busan-kr-office-conference-lecture-public",
        "busan-moca-public-counter-film",
    ],
}

_INTENT_ROOM_FILTER: Dict[str, str] = {
    "bathroom": "욕실",
    "kitchen": "주방",
    "kids_room": "작은방",
}


@router.post("/match-drive-photos")
def ai_match_drive_photos_endpoint(req: AiDrivePhotoMatchRequest):
    """Match Google-Drive-uploaded real site photos with STRICT title-intent constraints (no old-apt photos for new-apt titles!)."""
    from services.ai_image_gen import classify_topic_intent
    from services.project_media_resolver import resolve_project_media

    max_p = max(1, min(int(req.max_photos or 6), 12))
    intent = classify_topic_intent(req.topic, req.region, req.pyeong, req.field_notes)

    # 1) If user explicitly picked a project_slug, honor it first
    explicit_slug = (req.project_slug or "").strip()
    if explicit_slug:
        res = resolve_project_media(explicit_slug, max_photos=max_p, run_preflight=False)
    elif intent in _STRICT_INTENT_SLUGS:
        # 2) STRICT INTENT LOCK: never fall back to unrelated 구축아파트 when title is 신축/욕실/아이방/관공서!
        allowed = _STRICT_INTENT_SLUGS[intent]
        # Prefer a regional match inside the allowed pool (e.g., 남구/대연 -> daeyeon-hillstate-prugio or umirin)
        combined = f"{req.topic} {req.region} {req.pyeong}".lower()
        chosen_slug = allowed[0]
        if intent == "new_apt":
            if any(k in combined for k in ("명지", "강서", "에코델타")):
                chosen_slug = "myeongji-hobanjium-34py-remodeling"
            elif any(k in combined for k in ("대연", "남구")):
                chosen_slug = "ulsan-daun2-umirin-34py-interior"
            else:
                chosen_slug = "ulsan-daun2-umirin-34py-interior"
        elif intent == "bathroom":
            if any(k in combined for k in ("해운대", "센텀")):
                chosen_slug = "busan-haeundae-centum-sk-bathroom-remodeling"
            elif any(k in combined for k in ("기장", "정관")):
                chosen_slug = "gijang-jeonggwan-pastella-bathroom-remodeling"
            elif any(k in combined for k in ("퀸덤",)):
                chosen_slug = "busan-gangseo-myeongji-qeendem-bathroom-remodeling"
        res = resolve_project_media(chosen_slug, max_photos=max_p, run_preflight=False)
    else:
        query = " ".join(
            x.strip()
            for x in (req.topic, req.region, req.pyeong)
            if x and x.strip()
        )
        res = resolve_project_media(query, max_photos=max_p, run_preflight=False)

    photos = res.get("photos") or []
    # Apply room filter for single-room specialty topics (bathroom / kitchen / kids_room)
    target_room = _INTENT_ROOM_FILTER.get(intent)
    if target_room and not explicit_slug:
        room_matched = [p for p in photos if str(p.get("room") or "") == target_room]
        if room_matched:
            photos = room_matched

    matched_title = res.get("matchedTitle") or req.topic or "우진토탈하우징 실사"
    matched_slug = res.get("matchedSlug") or ""

    images = []
    for idx, ph in enumerate(photos, start=1):
        room = str(ph.get("room") or "시공")
        alt = str(ph.get("alt") or f"{matched_title} {room} 실사").strip()
        pub_url = str(ph.get("public_image_url") or ph.get("public_url") or "").strip()
        if not pub_url:
            continue
        label = f"{room} 실사 ({matched_title})"
        caption = f"※ 우진토탈하우징 실제 시공 사진 ({alt})"
        images.append(
            {
                "index": idx,
                "label": label,
                "room": room,
                "caption": caption,
                "url": pub_url,
                "localPath": str(ph.get("local_image_path") or ph.get("local_path") or ""),
                "placementMarker": f"[구글드라이브 실사 {idx}: {label}]",
                "source": "google_drive_synced",
            }
        )

    intent_names = {
        "new_apt": "신축 입주 아파트 전용 제약 적용",
        "bathroom": "욕실 리모델링 전용 제약 적용",
        "kitchen": "주방 리모델링 전용 제약 적용",
        "kids_room": "아이방·더룸 전용 제약 적용",
        "public": "관공서·공공시설 전용 제약 적용",
        "old_remodel": "구축 올수리·창호 전용 제약 적용",
        "general": "연관 현장 자동 매칭",
    }

    return {
        "ok": True,
        "intent": intent,
        "intentLabel": intent_names.get(intent, "연관 현장 자동 매칭"),
        "matchedSlug": matched_slug,
        "matchedTitle": matched_title,
        "count": len(images),
        "images": images,
        "notice": (
            f"[{intent_names.get(intent, '매칭')}] 구글드라이브 실사 {len(images)}장 ({matched_title})"
            if images
            else "제목 조건에 부합하는 구글드라이브 실사 사진이 없습니다."
        ),
    }
