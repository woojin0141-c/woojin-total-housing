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
    style_mode: Optional[str] = "woojin_exact"
    reference_log_no: Optional[str] = ""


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
    style_mode: Optional[str] = "woojin_exact"
    reference_log_no: Optional[str] = ""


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
        style_mode=req.style_mode or "woojin_exact",
        reference_log_no=req.reference_log_no or "",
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
        style_mode=req.style_mode or "woojin_exact",
        reference_log_no=req.reference_log_no or "",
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
    saved = save_ai_draft(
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
    if (req.channel or "").strip().lower() == "blog" and req.body:
        _record_used_blog_photos_from_body(
            body=req.body,
            project_slug=req.project_slug or "",
            draft_id=int(saved.get("id") or 0),
            title=req.title or req.topic or "",
        )
    return saved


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
    custom_prompt: str = ""
    aspect_ratio: str = "4:3"


class AiPhotoRemixRequest(BaseModel):
    local_path: str = ""
    photo_url: str = ""
    image_base64: str = ""
    element_preset: str = "plants_staging"
    custom_instruction: str = ""
    topic: str = ""
    hash_strength: str = "medium"
    fallback_to_hash_only: bool = True


class AiBatchRehashRequest(BaseModel):
    items: List[Dict[str, str]]
    element_preset: str = "hash_only_pro"
    custom_instruction: str = ""
    topic: str = ""
    hash_strength: str = "medium"


@router.get("/style-references")
def ai_style_references_endpoint(limit: int = Query(30, ge=5, le=60)):
    from services.author_style_learner import list_reference_style_posts, load_style_dna_v2

    dna = load_style_dna_v2()
    posts = list_reference_style_posts(limit=limit)
    return {
        "ok": True,
        "version": dna.get("version", ""),
        "generatedAt": dna.get("generatedAt", ""),
        "analyzedPostsCount": dna.get("analyzedPostsCount", 0),
        "metrics": dna.get("metrics", {}),
        "formatSignature": dna.get("formatSignature", {}),
        "topHashtags": (dna.get("topHashtags") or [])[:12],
        "posts": posts,
    }


class AiSelfLearningFeedbackRequest(BaseModel):
    channel: str = "blog"
    project_slug: str = ""
    original_body: str
    edited_body: str


@router.get("/self-learning/status")
def ai_self_learning_status_endpoint(limit: int = Query(8, ge=1, le=30)):
    from services.self_learning_engine import get_self_learning_status
    return get_self_learning_status(limit=limit)


@router.post("/self-learning/run")
def ai_self_learning_run_endpoint():
    from services.self_learning_engine import run_self_learning_cycle
    return run_self_learning_cycle(trigger="manual")


@router.post("/self-learning/feedback")
def ai_self_learning_feedback_endpoint(req: AiSelfLearningFeedbackRequest):
    from services.self_learning_engine import record_user_edit_feedback
    return record_user_edit_feedback(
        channel=req.channel,
        project_slug=req.project_slug,
        original_body=req.original_body,
        edited_body=req.edited_body,
    )


@router.post("/style-relearn")
def ai_style_relearn_endpoint():
    from services.author_style_learner import learn_author_style_from_db

    dna = learn_author_style_from_db()
    return {
        "ok": True,
        "version": dna.get("version", ""),
        "analyzedPostsCount": dna.get("analyzedPostsCount", 0),
        "metrics": dna.get("metrics", {}),
        "formatSignature": dna.get("formatSignature", {}),
        "topHashtags": (dna.get("topHashtags") or [])[:12],
    }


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
        custom_prompt=req.custom_prompt,
        aspect_ratio=req.aspect_ratio,
    )


@router.post("/remix-photo")
def ai_remix_photo_endpoint(req: AiPhotoRemixRequest):
    from services.ai_image_gen import remix_photo_with_ai_elements
    res = remix_photo_with_ai_elements(
        local_path=req.local_path,
        photo_url=req.photo_url,
        image_base64=req.image_base64,
        element_preset=req.element_preset,
        custom_instruction=req.custom_instruction,
        topic=req.topic,
        hash_strength=req.hash_strength,
        fallback_to_hash_only=req.fallback_to_hash_only,
    )
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "사진 보정·해시 변경 실패"))
    return res


@router.post("/batch-rehash-photos")
def ai_batch_rehash_photos_endpoint(req: AiBatchRehashRequest):
    from services.ai_image_gen import batch_rehash_photos
    res = batch_rehash_photos(
        items=req.items,
        element_preset=req.element_preset,
        custom_instruction=req.custom_instruction,
        topic=req.topic,
        hash_strength=req.hash_strength,
    )
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail="일괄 사진 해시 변경에 실패했습니다.")
    return res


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
    exclude_used: bool = True


class MarkPhotosUsedRequest(BaseModel):
    urls: Optional[List[str]] = None
    project_slug: str = ""
    draft_id: int = 0
    title: str = ""


def _ensure_blog_used_photos_table() -> None:
    from core.db import write_tx

    with write_tx() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS blog_used_photos (
                photo_url TEXT PRIMARY KEY,
                project_slug TEXT DEFAULT '',
                draft_id INTEGER DEFAULT 0,
                title TEXT DEFAULT '',
                used_at TEXT NOT NULL
            );
            """
        )


def _load_used_blog_photo_urls() -> set:
    import re as _re
    from core.db import get_conn

    _ensure_blog_used_photos_table()
    used = set()
    conn = get_conn()
    try:
        for r in conn.execute("SELECT photo_url FROM blog_used_photos").fetchall():
            if r["photo_url"]:
                used.add(str(r["photo_url"]).strip())
        for r in conn.execute("SELECT body FROM ai_writing_drafts WHERE channel = 'blog'").fetchall():
            body = str(r["body"] or "")
            for m in _re.findall(r"!\[[^\]]*\]\(([^)\s]+)\)", body):
                used.add(m.strip())
    except Exception:
        pass
    finally:
        conn.close()
    return used


def _record_used_blog_photos(urls: List[str], project_slug: str = "", draft_id: int = 0, title: str = "") -> int:
    from datetime import datetime, timedelta, timezone
    from core.db import write_tx

    clean_urls = [str(u).strip() for u in (urls or []) if str(u).strip().startswith("http")]
    if not clean_urls:
        return 0
    _ensure_blog_used_photos_table()
    now_iso = datetime.now(timezone(timedelta(hours=9))).isoformat()
    with write_tx() as conn:
        for u in clean_urls:
            conn.execute(
                """
                INSERT OR IGNORE INTO blog_used_photos (photo_url, project_slug, draft_id, title, used_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (u, project_slug or "", int(draft_id or 0), title or "", now_iso),
            )
    return len(clean_urls)


def _record_used_blog_photos_from_body(body: str, project_slug: str = "", draft_id: int = 0, title: str = "") -> int:
    import re as _re

    urls = _re.findall(r"!\[[^\]]*\]\(([^)\s]+)\)", str(body or ""))
    return _record_used_blog_photos(urls, project_slug=project_slug, draft_id=draft_id, title=title)


@router.post("/mark-photos-used")
def ai_mark_photos_used_endpoint(req: MarkPhotosUsedRequest):
    count = _record_used_blog_photos(
        urls=req.urls,
        project_slug=req.project_slug,
        draft_id=req.draft_id,
        title=req.title,
    )
    return {"ok": True, "recorded": count}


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
    """Match Google-Drive-uploaded real site photos with STRICT title-intent constraints AND unused-photo deduplication."""
    from services.ai_image_gen import classify_topic_intent
    from services.project_media_resolver import resolve_project_media

    max_p = max(1, min(int(req.max_photos or 6), 12))
    intent = classify_topic_intent(req.topic, req.region, req.pyeong, req.field_notes)
    used_urls = _load_used_blog_photo_urls() if req.exclude_used else set()

    explicit_slug = (req.project_slug or "").strip()
    candidate_slugs: List[str] = []
    if explicit_slug:
        candidate_slugs = [explicit_slug]
    elif intent in _STRICT_INTENT_SLUGS:
        allowed = list(_STRICT_INTENT_SLUGS[intent])
        combined = f"{req.topic} {req.region} {req.pyeong}".lower()
        preferred = allowed[0]
        if intent == "new_apt" and any(k in combined for k in ("명지", "강서", "에코델타")):
            preferred = "myeongji-hobanjium-34py-remodeling"
        elif intent == "bathroom":
            if any(k in combined for k in ("해운대", "센텀")):
                preferred = "busan-haeundae-centum-sk-bathroom-remodeling"
            elif any(k in combined for k in ("기장", "정관")):
                preferred = "gijang-jeonggwan-pastella-bathroom-remodeling"
            elif "퀸덤" in combined:
                preferred = "busan-gangseo-myeongji-qeendem-bathroom-remodeling"
        candidate_slugs = [preferred] + [s for s in allowed if s != preferred]

    images: List[Dict[str, Any]] = []
    excluded_used_count = 0
    matched_title = req.topic or "우진토탈하우징 실사"
    matched_slug = ""
    target_room = _INTENT_ROOM_FILTER.get(intent)

    def _collect_from_res(res_obj: Dict[str, Any]) -> None:
        nonlocal excluded_used_count, matched_title, matched_slug
        ph_list = res_obj.get("photos") or []
        if target_room and not explicit_slug:
            room_matched = [p for p in ph_list if str(p.get("room") or "") == target_room]
            if room_matched:
                ph_list = room_matched
        m_title = res_obj.get("matchedTitle") or matched_title
        m_slug = res_obj.get("matchedSlug") or ""
        if not matched_slug and m_slug:
            matched_slug = m_slug
            matched_title = m_title
        for ph in ph_list:
            if len(images) >= max_p:
                break
            pub_url = str(ph.get("public_image_url") or ph.get("public_url") or "").strip()
            if not pub_url:
                continue
            if req.exclude_used and pub_url in used_urls:
                excluded_used_count += 1
                continue
            if any(x["url"] == pub_url for x in images):
                continue
            room = str(ph.get("room") or "시공")
            alt = str(ph.get("alt") or f"{m_title} {room} 실사").strip()
            idx = len(images) + 1
            label = f"{room} 실사 ({m_title})"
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
                    "unused": True,
                }
            )

    if candidate_slugs:
        for sl in candidate_slugs:
            if len(images) >= max_p:
                break
            res = resolve_project_media(sl, max_photos=12, run_preflight=False)
            _collect_from_res(res)
    else:
        query = " ".join(x.strip() for x in (req.topic, req.region, req.pyeong) if x and x.strip())
        res = resolve_project_media(query, max_photos=12, run_preflight=False)
        _collect_from_res(res)

    intent_names = {
        "new_apt": "신축 입주 아파트 전용 제약 적용",
        "bathroom": "욕실 리모델링 전용 제약 적용",
        "kitchen": "주방 리모델링 전용 제약 적용",
        "kids_room": "아이방·더룸 전용 제약 적용",
        "public": "관공서·공공시설 전용 제약 적용",
        "old_remodel": "구축 올수리·창호 전용 제약 적용",
        "general": "연관 현장 자동 매칭",
    }
    dedup_note = f" · 기존 사용 사진 {excluded_used_count}장 자동 제외" if excluded_used_count > 0 else " · 100% 미사용 원본 컷"

    return {
        "ok": True,
        "intent": intent,
        "intentLabel": intent_names.get(intent, "연관 현장 자동 매칭"),
        "matchedSlug": matched_slug,
        "matchedTitle": matched_title,
        "unusedOnly": bool(req.exclude_used),
        "excludedUsedCount": excluded_used_count,
        "count": len(images),
        "images": images,
        "notice": (
            f"[{intent_names.get(intent, '매칭')}] 미사용 구글드라이브 실사 {len(images)}장 ({matched_title}{dedup_note})"
            if images
            else "조건에 맞는 미사용 구글드라이브 실사 사진이 모두 소진되었습니다. 새 현장 컷 또는 시공 기준표 이미지 카드를 활용해 주세요."
        ),
    }
