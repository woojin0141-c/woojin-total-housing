"""
우진토탈하우징 통합관리센터 v4.2 — 전 채널 Gemini 통합 글쓰기 스튜디오 엔진.
- 네이버 블로그 풀 초안 (2,400~3,400자, 20~30개 사진 마커, 서명 A/B/C 자동 로테이션, 1단 로컬 유사도·품질 자동 검증 + 최대 1회 자동 리라이팅)
- 페이스북 공식 페이지 글작성 (시공 스토리 / 건자재·쇼룸 / 관공서·팁 + utm_source=facebook + 첫 댓글 + #shorts 차단)
- 인스타 / 유튜브 쇼츠 / 유튜브 롱폼 / 구글 비즈니스 프로필(GBP) / AI 검색(GEO) 통합 글작성 & OSMU 동시 생성
- SQLite `ai_writing_drafts` 초안 보관함 CRUD (외부 플랫폼 무단 자동 발행 금지 원칙 100% 준수)
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional

from pydantic import BaseModel, Field

from core.db import get_conn, write_tx
from core.quality_rules import detect_typos, load_quality_rules, validate_channel_quality
from services.ai_engine_manager import call_multi_ai_structured
from services.author_style_learner import (
    _classify_post_category,
    analyze_ai_smell_and_readability,
    build_dynamic_style_prompt_block,
    compute_woojin_style_match_score,
    format_sns_paragraphs_and_nap,
    humanize_text_local,
    preserve_newlines_clean,
)
from services.gemini_hybrid import (
    _enforce_woojin_post_clean,
    _find_project_by_slug,
    _get_shared_analyzer,
    _load_style_dna_summary,
    generate_geo_brief,
    resolve_gemini_model,
)

KST = timezone(timedelta(hours=9))

WOOJIN_BRAND_SYSTEM_CONTEXT = """당신은 부산·경남·울산 주거·상업·공공 공간 인테리어 전문 기업 '우진토탈하우징 (우진인테리어디자인)'의 수석 건축·자재 콘텐츠 에디터입니다.
[공식 팩트 — 절대 변조 금지]
- 공식 상호: 우진토탈하우징 (우진인테리어디자인)
- 공식 주소: 부산광역시 사상구 강변대로 570, D동 7호 (엄궁동, 부산건축자재판매단지) / 1층 건자재 도소매 매장 · 2층 예약제 인테리어 상담 쇼룸
- 공식 전화·영업시간: 051-311-0141 / 평일 08:30 ~ 18:00, 토요일 08:30 ~ 16:00, 일요일 휴무
- 공식 홈페이지: https://woojin-total-housing.pages.dev/ (셀프 견적기 /estimate, 포트폴리오 /projects, 가이드 /guides)
- 브랜드 톤: 과장·저가 홍보를 배제한 차분하고 신뢰감 있는 건축·설계·자재 전문가 어조

[절대 금지어 — 1회라도 사용 금지]
- 구/반려 표현: 동래점 쇼룸, 해운대 로드숍, 임대료 거품, 아버지, 2세 경영인, 올라운더, 합법, 추진 중, LIVE SLOT
- 상업 금지어: 최저가, 특가, 급매, 파격할인, 이벤트(공식 행사명 제외)
- AI 상투어: 전문가의 손길, 만족도가 높습니다, 결론적으로, 완벽하게 탈바꿈, 인생 인테리어

[7대 브랜드·맞춤법 표준]
팬트리, 힘펠 휴젠뜨, 깜포르테, 실링팬, 아메리칸스탠다드, LX하우시스, 현대L&C"""

BLOG_SIGNATURES = {
    "A": (
        "부산광역시 사상구 강변대로 570, D동 7호(부산건축자재판매단지)에서는 1층 건자재 도소매 매장과 2층 예약제 상담 쇼룸을 함께 운영하고 있습니다.\n"
        "실물 마감재를 직접 비교해 보시고 우리 집 조건에 맞는 공정별 기준을 확인해 보시기 바랍니다.\n"
        "상담 및 방문 실측 예약: 051-311-0141 (평일 08:30 ~ 18:00 / 토요일 08:30 ~ 16:00 / 일요일 휴무)"
    ),
    "B": (
        "현장마다 구조와 배관, 채광 조건이 다르기 때문에 도면과 실물 자재를 함께 보며 우선순위를 정하는 과정이 중요합니다.\n"
        "우진토탈하우징(우진인테리어디자인) 2층 예약제 쇼룸에서 현대리바트·LX하우시스·현대L&C 정품 샘플을 확인하실 수 있습니다.\n"
        "대표전화 051-311-0141 · 부산 사상구 강변대로 570, D동 7호 (평일 08:30~18:00 / 토 08:30~16:00)"
    ),
    "C": (
        "불필요한 공정은 덜어내고 보이지 않는 기초와 마감 디테일에 집중하는 기준으로 시공합니다.\n"
        "부산·경남·울산 주거·상업·공공 공간 상담은 사상구 엄궁동 1층 자재 매장·2층 상담 쇼룸 또는 대표전화(051-311-0141)로 편하게 문의해 주세요.\n"
        "운영시간: 평일 08:30 ~ 18:00 / 토요일 08:30 ~ 16:00 / 일요일 휴무"
    ),
}


# ---------------------------------------------------------------------------
# Structured Pydantic Schemas for Gemini Responses
# ---------------------------------------------------------------------------
class BlogDraftAIResponse(BaseModel):
    title_candidates: List[str] = Field(description="네이버 검색 최적화 제목 3안 (상업어 0건, 핵심 키워드 앞배치, 45자 이내)")
    body: str = Field(description="공백 제외 2,400~3,400자 분량의 블로그 본문 ([사진 삽입 가이드: ...] 마커 20~30곳 포함)")
    tags: List[str] = Field(description="가변 해시태그 7~8개 (# 제외)")


class FacebookDraftAIResponse(BaseModel):
    hook_line: str = Field(description="피드 더 보기 전 첫 2줄 결론 우선 핵심 요약")
    body: str = Field(description="페이스북 가독성에 맞춘 전문가 톤 단락 본문")
    hashtags: List[str] = Field(description="추천 해시태그 3~5개 (# 제외, shorts 금지)")
    first_comment: str = Field(description="링크 도달률 저하 방지용 첫 댓글 안내 문구")


class ChannelDraftAIResponse(BaseModel):
    title_candidates: List[str] = Field(default_factory=list, description="제목 후보 (유튜브 롱폼은 3안, 쇼츠는 1~3안)")
    body: str = Field(description="채널 최적화 본문/설명란/캡션")
    chapters: List[str] = Field(default_factory=list, description="유튜브 롱폼 타임라인 챕터 목록")
    pinned_comment: str = Field(default="", description="고정 댓글 / 첫 댓글 문구")
    hashtags: List[str] = Field(default_factory=list, description="채널 규칙 준수 해시태그 (# 제외)")


# ---------------------------------------------------------------------------
# Helpers: Signature Rotation & Clean Normalization
# ---------------------------------------------------------------------------
def _pick_next_signature(requested: str = "auto") -> str:
    req = (requested or "auto").strip().upper()
    if req in ("A", "B", "C"):
        chosen = req
    else:
        last = ""
        try:
            conn = get_conn()
            try:
                row = conn.execute("SELECT value FROM settings WHERE key = 'last_blog_signature_variant'").fetchone()
                last = str(row["value"]).strip().upper() if row and row["value"] else ""
            finally:
                conn.close()
        except Exception:
            last = ""
        order = ["A", "B", "C"]
        chosen = order[(order.index(last) + 1) % 3] if last in order else "A"

    try:
        with write_tx() as conn:
            conn.execute(
                "INSERT INTO settings(key, value) VALUES('last_blog_signature_variant', ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (chosen,),
            )
    except Exception:
        pass
    return chosen


def _format_blog_mobile_spacing(text: str, *, woojin_exact: bool = True) -> str:
    """Guarantee Naver Blog mobile readability matching Woojin's real 49-post rhythm."""
    t = preserve_newlines_clean(text)
    if not t:
        return ""
    if woojin_exact:
        # Convert robotic markdown `## 1. 제목` -> clean Woojin `│제목`, strip `**bold**` markdown markers
        t = re.sub(r"(?m)^#{1,3}\s*(?:\d+\.\s*)?([^\n]+)$", r"Woojin design Interior\n\n│\1", t)
        t = re.sub(r"\*\*([^*\n]{1,60})\*\*", r"\1", t)
        # Avoid duplicate consecutive dividers
        t = re.sub(r"(?:Woojin design Interior\s*){2,}", "Woojin design Interior\n\n", t, flags=re.IGNORECASE)
    t = re.sub(r"\s*(\[사진\s*삽입\s*가이드[^\]]*\])\s*", r"\n\n\1\n\n", t)
    t = re.sub(r"\s*(Woojin design Interior)\s*", r"\n\n\1\n\n", t, flags=re.IGNORECASE)
    t = re.sub(r"\s*(▶\s*개요:?)\s*", r"\n\n▶개요:\n", t)
    t = re.sub(r"\s*(│[^\n]+)\s*", r"\n\n\1\n\n", t)
    t = re.sub(r"\s*(##\s+[^\n]+)\s*", r"\n\n\1\n\n", t)
    t = re.sub(r"\s*(■\s*\d+\.\s+[^\n■\[]{2,45})", r"\n\n\1\n\n", t)
    blocks = [b.strip() for b in re.split(r"\n{2,}", t) if b.strip()]
    out_blocks: List[str] = []
    max_chunk = 82 if woojin_exact else 105
    for b in blocks:
        if b.startswith(("[사진", "#", "■", "▶", "│", "※", "---", "Woojin", "WOOJIN")) or len(b) <= max_chunk:
            out_blocks.append(b)
            continue
        sents = re.split(r"(?<!\b\d)(?<=[.!?])\s+(?=[가-힣A-Za-z0-9\[\(])", b)
        buf: List[str] = []
        for s in sents:
            s = s.strip()
            if not s:
                continue
            buf.append(s)
            if len(buf) >= (1 if woojin_exact and len(s) >= 42 else 2) or len(" ".join(buf)) >= max_chunk:
                out_blocks.append(" ".join(buf))
                buf = []
        if buf:
            out_blocks.append(" ".join(buf))
    return re.sub(r"\n{3,}", "\n\n", "\n\n".join(out_blocks)).strip()


def _strip_single_deep_link(body: str, deep_link: str) -> str:
    """Guarantee exactly 1 official homepage deep link in blog body."""
    cleaned = re.sub(r"https?://\S+", "", body).strip()
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return f"{cleaned}\n\n▶ 관련 상세 안내 바로가기: {deep_link}"


def _clean_tags(tags: List[str], *, max_count: int, forbid_shorts: bool = True, rules: Dict[str, Any]) -> List[str]:
    out: List[str] = []
    for t in tags or []:
        s = re.sub(r"\s+", "", str(t or "").strip().lstrip("#"))
        if not s:
            continue
        s, _ = _enforce_woojin_post_clean(s, rules)
        s = re.sub(r"\s+", "", s.lstrip("#"))
        if forbid_shorts and s.lower() == "shorts":
            continue
        if s and s not in out:
            out.append(s)
    return out[:max_count]


def _resolve_project_context(
    project_slug: str = "",
    topic: str = "",
    region: str = "",
    pyeong: str = "",
    field_notes: str = "",
) -> Dict[str, Any]:
    proj = _find_project_by_slug(project_slug) if (project_slug or "").strip() else None
    site_name = (proj.get("siteName") or proj.get("title")) if proj else ""
    resolved_region = (region or "").strip() or (proj.get("location") if proj else "") or "부산 사상구"
    resolved_pyeong = (pyeong or "").strip() or (proj.get("area") if proj else "") or "34평형"
    resolved_topic = (topic or "").strip() or site_name or f"{resolved_region} {resolved_pyeong} 리모델링"
    summary = (proj.get("summary") if proj else "") or (field_notes or "").strip() or f"{resolved_region} {resolved_pyeong} 공간 맞춤 설계 및 정밀 시공 사례"
    deep_link = (
        f"https://woojin-total-housing.pages.dev/projects/{proj['slug']}"
        if proj and proj.get("slug")
        else "https://woojin-total-housing.pages.dev/estimate"
    )
    cover = str((proj or {}).get("coverImage") or "").strip()
    photo_url = (
        f"https://woojin-total-housing.pages.dev{cover}"
        if cover.startswith("/")
        else (cover or "https://woojin-total-housing.pages.dev/images/projects/ulsan-daun2-umirin-34py-interior/cover.webp")
    )
    return {
        "project": proj,
        "slug": (proj.get("slug") if proj else "") or "",
        "siteName": site_name or resolved_topic,
        "region": resolved_region,
        "pyeong": resolved_pyeong,
        "topic": resolved_topic,
        "summary": summary,
        "fieldNotes": (field_notes or "").strip(),
        "deepLink": deep_link,
        "photoUrl": photo_url,
    }


def _build_local_blog_body(ctx: Dict[str, Any], keywords: List[str], photo_count: int, sig_variant: str) -> str:
    """Build a natural, 2,500~2,950-char (no-space) blog draft following Woojin's authentic 49-post blog format."""
    target_markers = max(20, min(30, int(photo_count or 25)))
    region = ctx["region"]
    pyeong = ctx["pyeong"]
    topic = ctx["topic"]
    summary = ctx["summary"]
    notes = ctx["fieldNotes"]
    kw_line = ", ".join(keywords[:5]) if keywords else f"{region} 인테리어, {pyeong} 리모델링, 현대L&C 보닥필름, 현대리바트"

    header_blocks: List[str] = [
        f"{region} {pyeong}",
        f"{topic}",
        "Woojin design Interior",
        f"{region} {topic} 시공 후기",
        "안녕하세요! 우진디자인입니다.",
        f"오늘 소개해 드릴 현장은 {region}에 위치한 {pyeong} '{topic}' 현장입니다.",
        f"{summary}",
        "오래 살아도 질리지 않고 매일 쓰기 편한 집을 만들기 위해 현장 실측부터 자재 선택까지 꼼꼼하게 맞춰 진행했어요.",
        f"특히 이번 현장에서는 {kw_line} 포인트를 중심으로 보이지 않는 기초 공정부터 마감 라인까지 차근차근 정리해 드렸습니다."
        + (f" ({notes})" if notes else ""),
        "어떻게 달라졌는지 공간별로 하나씩 보여드릴게요!",
        "※ 구체적인 시공 금액은 네이버 톡톡 또는\n댓글을 남겨주시면 개별적으로 답변드리겠습니다.",
        f"▶개요:\n주거 유형: 공동주택 (아파트)\n공급 면적: {pyeong}\n시공 지역: {region}\n핵심 공정: {kw_line}",
    ]

    sections = [
        (
            "│현장 실측과 2층 쇼룸 자재 매칭",
            [
                "본격적인 공사에 들어가기 전에 현장에 직접 방문해서 벽체 수직·수평 편차와 배관, 단열 상태부터 하나씩 체크했습니다.",
                "집마다 채광 방향과 기존 벽 상태가 다 다르기 때문에 도면만 보지 않고 현장 조건에 맞게 우선순위를 정하는 게 제일 중요해요.",
                "착공 전에는 사상구 2층 예약제 쇼룸에서 LX하우시스 벽지, 현대L&C 보닥필름, 현대리바트 도어·가구, 600각 포세린 타일을 조명 아래에서 직접 맞춰 보았습니다.",
                "사진으로 볼 때와 실제 조명 아래에서 볼 때 색감이 꽤 다르거든요. 실물 샘플을 나란히 두고 고르니 마감 후 이질감이 확 줄어들었습니다.",
                "양중과 이중 보양 작업까지 꼼꼼히 마친 뒤 깔끔하게 철거와 목공 공정에 들어갔습니다.",
            ],
            ["시공 전 현관 및 거실 전체 구조 실측 컷", "기존 창호·벽체 수평 레벨 점검 사진", "2층 쇼룸 실물 자재 샘플 조합 미팅 컷", "3D 평면 동선 및 수납 배치 시안 이미지", "착공 전 양중·이중 보양 완료 현장 사진"],
        ),
        (
            "│현관 및 중문 · 복도 라인 마감",
            [
                "시공 전 답답해 보이던 현관은 하부 띄움 신발장과 따뜻한 간접조명으로 시야를 먼저 열어드렸습니다.",
                "현관문 안쪽과 문틀, 몰딩 라인은 현대L&C 보닥필름 정품으로 톤을 맞춰 깔끔하게 래핑 마감했어요.",
                "거실과 복도로 이어지는 벽체는 목공 평탄화 작업을 먼저 잡아서 조명 아래에서도 벽면 굴곡이 드러나지 않게 신경 썼습니다.",
                "방문틀은 두꺼운 기존 몰딩을 덜어내고 9mm 문선과 무몰딩 기준으로 정돈해 천장이 훨씬 높아 보이게 비례를 맞췄습니다.",
                "커튼박스와 천장 우물라인에는 T5 간접조명과 2인치 매립등을 넣어 저녁에도 눈부심 없이 은은한 분위기를 살렸습니다.",
            ],
            ["현관 하부 띄움 신발장 및 센서 간접조명 컷", "초슬림 중문 프레임 및 유리 투과 디테일", "복도 벽체 목공 평탄화 작업 진행 사진", "9mm 문선 코너 밀착 마감 클로즈업", "현대L&C 보닥필름 정밀 래핑 마감 컷"],
        ),
        (
            "│거실 & 주방 공간 구성",
            [
                "거실은 가족이 가장 오래 머무는 공간이라 LX하우시스 디아망 회벽 질감 벽지와 따뜻한 톤의 바닥재로 차분하게 중심을 잡았습니다.",
                "천장 중앙에는 실링팬 보강 목공과 단독 배선을 미리 넣어 전선 노출 없이 깔끔하게 설치해 드렸어요.",
                "주방은 요리할 때 동선이 겹치지 않도록 현대리바트 정품 모듈 기준으로 상하부장과 팬트리 수납을 실측에 딱 맞게 설계했습니다.",
                "싱크볼은 물때와 스크래치 관리가 편한 백조씽크 깜포르테 사각 싱크볼에 무광 수전을 조합해 실용성을 챙겼습니다.",
                "주방 벽 타일과 상판이 만나는 틈새는 오염이 끼지 않도록 바이오 항균 실리콘으로 일정한 라인을 유지해 마감했습니다.",
            ],
            ["거실 전체 완공 뷰 및 채광 밸런스 컷", "천장 실링팬 보강 및 매립등 조도 사진", "LX하우시스 벽지·바닥재 질감 클로즈업", "현대리바트 주방 싱크대 및 팬트리 수납 전경", "백조씽크 깜포르테 사각 싱크볼·수전 디테일"],
        ),
        (
            "│욕실 방수·600각 포세린 타일 & 환기",
            [
                "욕실은 보이지 않는 방수와 배수 구배가 오래 쓰는 집의 기본입니다. 철거 후 1·2차 도막방수를 충분히 양생하고 꼼꼼히 확인했습니다.",
                "벽과 바닥은 600각 포세린 타일로 시공해 줄눈을 줄이고 청소하기 편한 호텔식 무드로 마무리했어요.",
                "코너 부분은 45도 졸리컷으로 날렵하게 맞춰 플라스틱 코너비드 없이 깔끔한 선을 살렸습니다.",
                "위생도기는 관리가 수월한 아메리칸스탠다드 치마형 양변기와 세면대를 넣고, 천장에는 힘펠 휴젠뜨 복합환풍기를 연동했습니다.",
                "발코니 외벽 구간은 결로와 곰팡이 걱정을 줄이도록 단열 보강과 세라믹 탄성코트, 창호 기밀 마감까지 함께 챙겨드렸습니다.",
            ],
            ["욕실 1·2차 방수 도포 및 양생 점검 사진", "600각 포세린 타일 졸리컷 코너 마감 컷", "아메리칸스탠다드 도기 및 무광 수전 디테일", "천장 힘펠 휴젠뜨 복합환풍기 및 간접등 컷", "발코니 결로 방지 탄성코트·창호 기밀 마감 사진"],
        ),
        (
            "│안방·작은방 수납 & 입주 전 합동 검수",
            [
                "안방과 작은방에는 자투리 공간 없이 천장까지 딱 맞는 맞춤 붙박이장을 넣어 계절 옷과 이불 수납을 넉넉하게 확보했습니다.",
                "모든 공정이 끝난 뒤에는 입주 청소 전후로 도어 개폐 간섭, 실리콘 라인, 조명 회로, 수압과 배수까지 체크리스트로 하나하나 점검했어요.",
                "인테리어를 준비하실 때는 평당 가격만 보시기보다 1층 건자재 직영 공급 여부와 정품 자재 스펙, 공사 후 A/S까지 함께 확인하시는 게 안전합니다.",
                "사전 실측과 2층 쇼룸 샘플 조합 그대로 현장에 구현되어 고객님께서도 입주 날 정말 만족해하셨던 현장입니다.",
                "시공 문의 및 견적 상담은 아래 네이버 톡톡, 카카오톡 또는 대표전화로 편하게 남겨주시면 순차적으로 자세히 안내해 드리겠습니다!",
            ],
            ["안방 붙박이장·화장대 맞춤 수납 완공 컷", "작은방·아이방 조명 및 벽지 톤 마감 사진", "문선·걸레받이·실리콘 최종 검수 클로즈업", "거실·주방 전체 완공 와이드 앵글 컷", "입주 전 최종 점검 완료 후 현장 마무리 컷"],
        ),
    ]

    marker_idx = 0
    blocks: List[str] = list(header_blocks)
    for sec_title, paras, marker_hints in sections:
        blocks.append("Woojin design Interior")
        blocks.append(sec_title)
        for i, p in enumerate(paras):
            blocks.append(p)
            if marker_idx < target_markers:
                hint = marker_hints[i % len(marker_hints)]
                marker_idx += 1
                blocks.append(f"[사진 삽입 가이드 {marker_idx:02d}: {hint}]")

    while marker_idx < target_markers:
        marker_idx += 1
        blocks.append(f"[사진 삽입 가이드 {marker_idx:02d}: {topic} 마감 디테일 클로즈업 컷]")

    blocks.append("---")
    blocks.append(BLOG_SIGNATURES[sig_variant])
    raw_body = "\n\n".join(blocks)
    return _strip_single_deep_link(raw_body, ctx["deepLink"])


# ---------------------------------------------------------------------------
# 1. Naver Blog Full Draft (`POST /api/ai/blog-draft`)
# ---------------------------------------------------------------------------
def generate_blog_draft(
    *,
    engine: str = "auto",
    project_slug: str = "",
    topic: str = "",
    region: str = "",
    pyeong: str = "",
    main_keywords: Optional[List[str]] = None,
    field_notes: str = "",
    photo_count: int = 25,
    signature_variant: str = "auto",
    style_mode: str = "woojin_exact",
    reference_log_no: str = "",
    analyzer: Any = None,
    client_factory: Optional[Callable[[str], Any]] = None,
    http_post: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    rules = load_quality_rules()
    ctx = _resolve_project_context(project_slug, topic, region, pyeong, field_notes)
    sig_variant = _pick_next_signature(signature_variant)
    kw_list = [str(k).strip() for k in (main_keywords or []) if str(k).strip()]
    if not kw_list:
        kw_list = [f"{ctx['region']} 인테리어", f"{ctx['pyeong']} 리모델링", "우진토탈하우징"]

    eff_style_mode = (style_mode or "woojin_exact").strip()
    is_exact = eff_style_mode != "report_standard"
    style_dna = _load_style_dna_summary()
    post_cat = _classify_post_category(ctx["topic"], f"{ctx['summary']} {ctx['fieldNotes']}")
    dynamic_style_block = build_dynamic_style_prompt_block(
        category=post_cat,
        style_mode=eff_style_mode,
        channel="blog",
        reference_log_no=reference_log_no or "",
    )
    target_markers = max(20, min(30, int(photo_count or 25)))
    kh_context = ""
    try:
        from services.knowledge_hub import build_ai_context_injection
        kh_context = build_ai_context_injection(f"{ctx.get('siteName', '')} {ctx.get('topic', '')}", channel="blog", max_chars=700)
    except Exception:
        kh_context = ""

    system_instruction = (
        f"{WOOJIN_BRAND_SYSTEM_CONTEXT}\n\n"
        + (f"{kh_context}\n\n" if kh_context else "")
        + f"{dynamic_style_block}\n\n"
        "[네이버 블로그 풀 초안 작성 규칙 — 우진 인기글 49편 실제 양식 100% 복제 + 모바일 가독성]\n"
        "1) title_candidates: 네이버 검색 최적화 제목 3안 (우진 인기글 패턴: `[단지 평형 인테리어] 핵심 자재·공법` 또는 `지역 단지 평형 | 핵심 포인트`, 상업어 0건, 45자 이내).\n"
        f"2) body: 공백 제외 2,400~3,400자 분량. 절대 딱딱한 보고서(`## 1.`, `## 2.`, `**굵게**`, AI 상투어)로 쓰지 말고 위 [필수 5단 우진 블로그 실제 양식]을 정확히 따르세요:\n"
        "   - 상단 4줄 헤더(`Woojin design Interior` 포함) → `안녕하세요! 우진디자인입니다.` → 고객 고민·현장 스토리 → `※ 구체적인 시공 금액은 네이버 톡톡 또는\\n댓글을 남겨주시면 개별적으로 답변드리겠습니다.` → `▶개요:` 스펙 박스\n"
        f"   - 본문 4~6개 공간 섹션마다 `Woojin design Interior` + `│공간명` 소제목을 넣고, 1문장~1.5문장(35~75자)마다 빈 줄(\\n\\n)로 끊어 실제 네이버 모바일 블로그 호흡을 그대로 재현하세요.\n"
        f"   - `[사진 삽입 가이드 01: ...]` 마커 {target_markers}곳을 각 설명 흐름 사이에 자연스럽게 독립 줄로 배치하세요.\n"
        "3) 본문에는 외부 URL과 구 '동래점 쇼룸'을 절대 넣지 마세요(시스템이 하단 사상구 서명과 공식 홈페이지 딥링크 1개를 정확히 붙입니다).\n"
        "4) tags: 가변 해시태그 7~8개 (# 제외, 7대 오타 0건).\n"
        "5) 샘플의 기존 현장 사실·문장은 절대 복붙하지 말고, 양식·호흡·어투·구분선 패턴만 똑같이 모방해 새 현장 내용으로 창작하세요."
    )

    def _run_gemini_once(extra_feedback: str = ""):
        prompt_payload = {
            "task": "네이버 블로그 풀 초안 생성",
            "context": {
                "siteName": ctx["siteName"],
                "region": ctx["region"],
                "pyeong": ctx["pyeong"],
                "topic": ctx["topic"],
                "summary": ctx["summary"],
                "fieldNotes": ctx["fieldNotes"],
                "mainKeywords": kw_list,
                "photoCount": target_markers,
            },
            "styleDna": style_dna,
            "rewriteFeedback": extra_feedback,
        }
        return call_multi_ai_structured(
            task="blog_draft",
            system_instruction=system_instruction,
            prompt_text=json.dumps(prompt_payload, ensure_ascii=False, indent=2),
            schema_cls=BlogDraftAIResponse,
            requested_engine=engine,
            gemini_client_factory=client_factory,
            http_post=http_post,
        )

    az = analyzer or _get_shared_analyzer()
    parsed, routing = _run_gemini_once()
    model_name = routing["used_model"] if parsed is not None else resolve_gemini_model()
    err = routing["fallback_reason"]
    mode = "gemini_live" if parsed is not None else "local_fallback"
    rewrite_attempted = False

    def _finalize_blog(p_obj: Optional[BlogDraftAIResponse]):
        if p_obj is not None:
            titles = [_enforce_woojin_post_clean(t, rules)[0][:45] for t in (p_obj.title_candidates or []) if t.strip()][:3]
            if len(titles) < 3:
                titles += [
                    f"{ctx['region']} {ctx['pyeong']} {ctx['topic']} 시공 후기"[:45],
                    f"{ctx['topic']} 자재 스펙과 마감 포인트 정리"[:45],
                    f"[{ctx['region']}] {ctx['pyeong']} 실측 설계 리모델링 사례"[:45],
                ]
                titles = titles[:3]
            raw_body, _ = _enforce_woojin_post_clean(p_obj.body, rules)
            # Remove AI textbook clichés deterministically before spacing
            raw_body = humanize_text_local(raw_body, channel="blog")
            raw_body = _format_blog_mobile_spacing(raw_body, woojin_exact=is_exact)
            # Ensure signature + exact 1 deep link
            body_clean = _strip_single_deep_link(f"{raw_body}\n\n---\n{BLOG_SIGNATURES[sig_variant]}", ctx["deepLink"])
            tags = _clean_tags(p_obj.tags, max_count=8, forbid_shorts=True, rules=rules)
            if len(tags) < 7:
                defaults = ["부산인테리어", "우진토탈하우징", "사상구인테리어", "부산리모델링", "현대리바트", "보닥필름", "LX하우시스", "아파트인테리어"]
                tags = _clean_tags(tags + defaults, max_count=8, forbid_shorts=True, rules=rules)
        else:
            titles = [
                f"[{ctx['topic']} 인테리어] {ctx['region']} {ctx['pyeong']} 시공 후기"[:45],
                f"{ctx['region']} {ctx['pyeong']} {ctx['topic']} | 자재 스펙과 마감 정리"[:45],
                f"{ctx['pyeong']} {ctx['topic']} 실측·3D 설계 리모델링 후기"[:45],
            ]
            body_clean, _ = _enforce_woojin_post_clean(
                _build_local_blog_body(ctx, kw_list, target_markers, sig_variant),
                rules,
            )
            tags = _clean_tags(
                [ctx["region"].replace(" ", ""), "부산인테리어", "우진토탈하우징", "사상구인테리어", "부산리모델링", "현대리바트", "보닥필름", "LX하우시스"],
                max_count=8,
                forbid_shorts=True,
                rules=rules,
            )

        stage1 = az.analyze_draft(
            title=titles[0],
            body=body_clean,
            image_count=target_markers,
            target_keyword=kw_list[0] if kw_list else "",
        )
        gate = validate_channel_quality("blog", body_clean, title=titles[0], rules=rules)
        style_match = compute_woojin_style_match_score(body_clean)
        chars_no_space = len(re.sub(r"\s+", "", body_clean))
        sim = stage1.get("similarity") or {}
        quality_report = {
            "overallScore": stage1.get("overallScore", 0),
            "verdictCode": stage1.get("verdictCode", "WARN"),
            "signal": "GREEN" if (gate["passed"] and float(sim.get("maxInternalPct", 0)) < 35 and float(sim.get("maxHomepagePct", 0)) < 20) else "YELLOW",
            "charCountNoSpace": chars_no_space,
            "photoMarkersCount": len(re.findall(r"\[사진 삽입 가이드", body_clean)),
            "maxInternalSimPct": float(sim.get("maxInternalPct", 0)),
            "maxHomepageSimPct": float(sim.get("maxHomepagePct", 0)),
            "typos": gate["typos"],
            "bannedDefensive": gate["bannedDefensive"],
            "bannedCommercial": gate["bannedCommercial"],
            "aiSlop": gate["aiSlop"],
            "penalties": stage1.get("penalties", []),
            "passed": gate["passed"],
            "styleMatch": style_match,
        }
        return titles, body_clean, tags, quality_report

    titles, body_clean, tags, quality_report = _finalize_blog(parsed)

    # Max 1 automatic rewrite in live mode when similarity, banned terms, OR Woojin blog style match fail
    sm = quality_report.get("styleMatch") or {}
    if mode == "gemini_live" and (
        quality_report["maxInternalSimPct"] >= 35.0
        or quality_report["maxHomepageSimPct"] >= 20.0
        or not quality_report["passed"]
        or (is_exact and int(sm.get("score", 100)) < 68)
    ):
        rewrite_attempted = True
        missing_style = ", ".join(sm.get("missing") or [])
        feedback = (
            f"1차 생성 원고 검증 결과 재작성 필요: 내부 유사도 {quality_report['maxInternalSimPct']}%(기준 <35%), "
            f"홈페이지 유사도 {quality_report['maxHomepageSimPct']}%(기준 <20%), "
            f"금지어/오타={quality_report['bannedDefensive'] + quality_report['bannedCommercial']}, "
            f"우진 블로그 양식 일치점수={sm.get('score', 0)}/100 (누락 항목: {missing_style or '없음'}). "
            "누락된 우진 블로그 양식(상단 Woojin design Interior 헤더, 안녕하세요! 우진디자인입니다., ※ 구체적인 시공 금액 안내, ▶개요:, 짧은 1~2문장 모바일 줄바꿈, │소제목)을 모두 반영해 자연스러운 현장 실무자 말투로 다시 작성하세요."
        )
        parsed2, routing2 = _run_gemini_once(extra_feedback=feedback)
        if parsed2 is not None:
            routing = routing2
            model_name = routing2["used_model"]
            titles, body_clean, tags, quality_report = _finalize_blog(parsed2)

    return {
        "ok": True,
        "mode": mode,
        "model": model_name,
        **routing,
        "channel": "blog",
        "project_slug": ctx["slug"],
        "signature_variant": sig_variant,
        "style_mode": eff_style_mode,
        "reference_log_no": reference_log_no or "",
        "rewrite_attempted": rewrite_attempted,
        "title_candidates": titles,
        "body": body_clean,
        "tags": tags,
        "photo_url": ctx["photoUrl"],
        "deep_link": ctx["deepLink"],
        "quality_report": quality_report,
        "error": "" if mode == "gemini_live" else err,
    }


# ---------------------------------------------------------------------------
# 2. Facebook Official Page Draft (`POST /api/ai/facebook-draft`)
# ---------------------------------------------------------------------------
def generate_facebook_draft(
    *,
    engine: str = "auto",
    project_slug: str = "",
    post_type: str = "case_story",
    topic: str = "",
    field_notes: str = "",
    cta_target: str = "estimate",
    style_mode: str = "woojin_top49",
    client_factory: Optional[Callable[[str], Any]] = None,
    http_post: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    rules = load_quality_rules()
    ctx = _resolve_project_context(project_slug, topic, "", "", field_notes)
    ptype = (post_type or "case_story").strip().lower()
    if ptype not in ("case_story", "material_showroom", "public_tip"):
        ptype = "case_story"
    ctarg = (cta_target or "estimate").strip().lower()
    if ctarg == "project" and ctx["slug"]:
        target_url = f"https://woojin-total-housing.pages.dev/projects/{ctx['slug']}?utm_source=facebook&utm_medium=post"
    elif ctarg == "reservation":
        target_url = "https://woojin-total-housing.pages.dev/?utm_source=facebook&utm_medium=post#reservation"
    else:
        target_url = "https://woojin-total-housing.pages.dev/estimate?utm_source=facebook&utm_medium=post"

    cta_block = (
        f"▶ 상세 확인 · 1분 셀프 견적: {target_url}\n"
        "▶ 대표전화: 051-311-0141 (평일 08:30 ~ 18:00 / 토요일 08:30 ~ 16:00 / 일요일 휴무)\n"
        "▶ 1층 건자재 도소매 · 2층 예약제 쇼룸: 부산광역시 사상구 강변대로 570, D동 7호"
    )

    system_instruction = (
        f"{WOOJIN_BRAND_SYSTEM_CONTEXT}\n\n"
        "[페이스북 공식 페이지 글작성 규칙]\n"
        "1) hook_line: 피드 '더 보기' 전 첫 2줄 결론 우선 핵심 요약.\n"
        "2) body: 페이스북 가독성에 맞춘 3~4단락 전문가 톤(지역·평형·핵심 자재·A/S·1층/2층 안내 반영). URL은 cta_block에 별도 붙으므로 본문에 타 채널 UTM을 넣지 마세요.\n"
        "3) hashtags: 3~5개 (# 제외, #shorts 절대 금지).\n"
        "4) first_comment: 링크 도달률 저하 방지용 첫 댓글 안내 문구."
    )
    prompt_text = json.dumps(
        {
            "task": "페이스북 공식 페이지 게시물 생성",
            "postType": ptype,
            "context": {
                "siteName": ctx["siteName"],
                "region": ctx["region"],
                "pyeong": ctx["pyeong"],
                "topic": ctx["topic"],
                "summary": ctx["summary"],
                "fieldNotes": ctx["fieldNotes"],
            },
            "ctaTargetUrl": target_url,
        },
        ensure_ascii=False,
        indent=2,
    )
    cat_key = _classify_post_category(ctx["topic"], f"{ctx['summary']} {ctx['fieldNotes']}")
    style_dna_block = build_dynamic_style_prompt_block(category=cat_key, style_mode=style_mode, channel="facebook")
    parsed, routing = call_multi_ai_structured(
        task="facebook_draft",
        system_instruction=f"{system_instruction}\n\n{style_dna_block}",
        prompt_text=prompt_text,
        schema_cls=FacebookDraftAIResponse,
        requested_engine=engine,
        gemini_client_factory=client_factory,
        http_post=http_post,
    )
    model_name = routing["used_model"] if parsed is not None else resolve_gemini_model()
    err = routing["fallback_reason"]
    mode = "gemini_live" if parsed is not None else "local_fallback"

    if parsed is not None:
        hook_line, _ = _enforce_woojin_post_clean(parsed.hook_line, rules)
        body_core, _ = _enforce_woojin_post_clean(parsed.body, rules)
        first_comment, _ = _enforce_woojin_post_clean(parsed.first_comment, rules)
        tags = _clean_tags(parsed.hashtags, max_count=5, forbid_shorts=True, rules=rules)
        if len(tags) < 3:
            tags = _clean_tags(tags + ["부산인테리어", "우진토탈하우징", "사상구인테리어", "부산리모델링"], max_count=5, forbid_shorts=True, rules=rules)
    else:
        if ptype == "material_showroom":
            hook_line = f"{ctx['topic']} — 사진만 보고 자재를 고르기 전에, 사상구 2층 쇼룸에서 실물부터 확인하세요.\n1층 건자재 도소매 매장 직영 공급과 2층 1:1 설계 미팅으로 마감 기준을 맞춥니다."
            body_core = (
                f"{hook_line}\n\n"
                "현대L&C 보닥필름 경남 총판 재고부터 현대리바트 주방·바스(본사 직영 최대 3년 A/S), LX하우시스 디아망·에디톤까지 한 공간에서 직접 비교할 수 있습니다.\n\n"
                f"현장 조건({ctx['region']} · {ctx['pyeong']})에 맞춰 불필요한 교체는 줄이고 단열·방수·라인 마감에 집중합니다."
                + (f"\n\n[현장 포인트] {ctx['fieldNotes']}" if ctx["fieldNotes"] else "")
            )
        elif ptype == "public_tip":
            hook_line = f"{ctx['topic']} — 관공서·공공기관·상업 공간 마감 시 반드시 확인해야 할 핵심 기준.\n준불연 현대보닥월과 방염 보닥필름, 여성기업확인서 기반 수의계약 절차를 깔끔하게 정리했습니다."
            body_core = (
                f"{hook_line}\n\n"
                "낙동아트센터·한국선급·국립수산물품질관리원 준공 실적을 바탕으로 방염·준불연 성적서 구비부터 공정 일정 준수까지 체계적으로 대응합니다.\n\n"
                "부산 사상구 강변대로 570, D동 7호 1층 자재 직영 인프라와 2층 예약제 상담 쇼룸에서 도면 검토 및 견적 협의를 지원합니다."
                + (f"\n\n[참고 메모] {ctx['fieldNotes']}" if ctx["fieldNotes"] else "")
            )
        else:
            hook_line = f"[{ctx['region']} {ctx['pyeong']}] {ctx['topic']} 실준공 핵심 마감 정리.\n보이지 않는 기초 방수·단열부터 9mm 문선·현대L&C 보닥필름·현대리바트 가구까지 일관된 기준으로 완성했습니다."
            body_core = (
                f"{hook_line}\n\n"
                f"{ctx['summary']}\n\n"
                "부산 사상구 엄궁동 1층 건자재 도소매 · 2층 예약제 상담 쇼룸에서 실물 샘플을 비교하며 공정별 투명한 견적으로 진행합니다. 현대리바트 주요 품목은 본사 직영 시공(최대 3년 A/S)으로 안심하고 사용하실 수 있습니다."
                + (f"\n\n[현장 메모] {ctx['fieldNotes']}" if ctx["fieldNotes"] else "")
            )
        body_core, _ = _enforce_woojin_post_clean(body_core, rules)
        hook_line, _ = _enforce_woojin_post_clean(hook_line, rules)
        tags = _clean_tags(["부산인테리어", "우진토탈하우징", "사상구인테리어", "부산리모델링", "현대리바트"], max_count=5, forbid_shorts=True, rules=rules)
        first_comment = f"시공 사례 상세 사진과 1분 셀프 견적은 여기에서 바로 확인하실 수 있습니다 👉 {target_url} (문의: 051-311-0141)"

    # Strip any accidental youtube/instagram UTM or #shorts (preserving \n\n!)
    body_core = body_core.replace("utm_source=youtube", "utm_source=facebook").replace("utm_source=instagram", "utm_source=facebook")
    body_core = re.sub(r"#shorts\b", "", body_core, flags=re.IGNORECASE)
    body_core = preserve_newlines_clean(body_core)

    # AI-Smell & readability gate -> automatic 1-pass Humanizer if needed
    ai_smell = analyze_ai_smell_and_readability(body_core, channel="facebook")
    humanized = False
    if ai_smell["needsHumanizer"]:
        body_core = humanize_text_local(body_core, channel="facebook")
        ai_smell = analyze_ai_smell_and_readability(body_core, channel="facebook")
        humanized = True
    else:
        body_core = format_sns_paragraphs_and_nap(body_core, channel="facebook")

    tag_line = " ".join(f"#{t}" for t in tags)
    full_copy = f"{body_core}\n\n{cta_block}\n\n{tag_line}"
    quality_report = validate_channel_quality("facebook", full_copy, title=hook_line, rules=rules)

    return {
        "ok": True,
        "mode": mode,
        "model": model_name,
        **routing,
        "channel": "facebook",
        "post_type": ptype,
        "project_slug": ctx["slug"],
        "hook_line": hook_line,
        "body": body_core,
        "cta_block": cta_block,
        "hashtags": tags,
        "first_comment": first_comment,
        "full_copy": full_copy,
        "photo_url": ctx["photoUrl"],
        "quality_report": quality_report,
        "aiSmell": ai_smell,
        "humanized": humanized,
        "error": "" if mode == "gemini_live" else err,
    }


# ---------------------------------------------------------------------------
# 3. Unified Channel Draft (`POST /api/ai/channel-draft`)
#    instagram | youtube_shorts | youtube_longform | gbp
# ---------------------------------------------------------------------------
def generate_channel_draft(
    *,
    channel: str,
    engine: str = "auto",
    project_slug: str = "",
    topic: str = "",
    field_notes: str = "",
    client_factory: Optional[Callable[[str], Any]] = None,
    http_post: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    ch = (channel or "instagram").strip().lower()
    if ch not in ("instagram", "youtube_shorts", "youtube_longform", "gbp"):
        raise ValueError(f"지원하지 않는 채널입니다: {ch} (instagram | youtube_shorts | youtube_longform | gbp)")

    rules = load_quality_rules()
    ctx = _resolve_project_context(project_slug, topic, "", "", field_notes)

    channel_rules_prompt = {
        "instagram": (
            "인스타그램 정보·쇼츠 릴스(리올 스타일 + 메타 뮤즈 소셜 인덱스 최적화) 캡션 작성 — 7대 원칙 필수 준수. "
            "1) 광고 명함 푸터 금지: 본문에 주소(강변대로 570)·전화번호(051-311-0141)·클릭 불가 URL(http/https)을 넣지 마세요. 연락처·1층 종합 자재 쇼룸 안내는 반드시 pinned_comment(첫 댓글)에만 짧게 배치하세요. "
            "2) 첫 줄 (저장/문제제기) 훅 & 짧은 호흡: 첫 1~2줄에 '(저장해두세요)' 또는 '부산 OO평 구축, 이거 모르면 후회합니다' 식의 강렬한 정보형 훅을 배치하고, 문제 제기 → 실무 해결책 순서로 1~2문장마다 빈 줄(\\n\\n)을 두세요. "
            "3) 표준 스펙 블록 포함: 본문 중하단에 'apt / 지역·단지 · area / 평형 · type / 시공 범위 · materials / 핵심 자재(영림·한솔·동화·디아망·보닥 등)' 4줄 스펙 블록을 깔끔히 정리하세요. "
            "4) 황금 키워드 12종 우선 주입(사실 범위 내): 현장에 실제 쓰인 자재·디테일에 맞춰 검색량이 높고 경쟁이 낮은 표준 키워드를 우선 사용하세요 — 영림필름·영림도어·영림몰딩·한솔홈데코·한솔필름·한솔마루·한솔스토리보드·동화마루(나투스진)·디아망벽지·실링팬·융스위치·마그네틱조명·마이너스몰딩(무몰딩 대신 병기)·9mm문선·포세린타일·유럽미장·보닥필름. "
            "5) 어조 100% 통일 & 1인칭 실무 경험 우선: 존댓말과 반말을 섞지 말고, 협찬/전단지 문구 대신 부산 사상구 1층 자재 쇼룸·2층 직영 시공팀의 1인칭 실무 톤(~해요/~습니다)으로 작성하세요. "
            "6) 메타 뮤즈 제1원천(저장) + 키워드 댓글 DM 리드마그넷 CTA: 본문 끝에 '댓글에 \\'단가표\\' 또는 \\'품번\\' 남겨주시면 실물 조합·단가 체크리스트를 DM으로 보내드려요' + '저장해 두고 미팅 때 꺼내 보세요' + '프로필 상단 링크(1분 셀프 견적)' 안내를 자연스럽게 배치하세요. "
            "7) 해시태그 3~5개 정밀 매칭 + 제품 태그 대상 명시: 현장 지역·황금 자재 브랜드와 100% 일치하는 태그만 3~5개 작성하세요(#shorts 절대 금지). 1층 종합 건자재(영림필름·영림도어·한솔필름·한솔마루·동화마루·보닥필름·디아망벽지·휴젠뜨·아덱스) 포함 시 인스타그램 제품 태그 부착 대상임을 염두에 두고 정품 품목명을 본문에 정확히 명시하세요."
        ),
        "youtube_shorts": (
            "유튜브 1인칭 실촬영 쇼츠(인스타 릴스 겸용) 제목 3안(50자 이내), 설명란, 고정댓글 작성. "
            "메타 뮤즈·소셜 AI 인덱스가 초반 음성 대본(트랜스크립트)을 색인하므로 초반 5초 내레이션에 지역·단지/평형·핵심 자재·예산 범위를 자연스럽게 포함하세요. "
            "유튜브 정책상 쇼츠 설명란 외부 URL은 클릭 불가하므로, 본문과 고정댓글에 '아래 ▶ 관련 동영상(롱폼 풀버전)에서 전체 견적표와 상세 링크를 확인하세요' 안내를 반드시 포함하고 "
            "대표전화 051-311-0141과 공식 NAP(부산 사상구 강변대로 570 D동 7호)를 깔끔히 기재하세요. 총 해시태그(제목+본문 합산) 5개 이하."
        ),
        "youtube_longform": (
            "유튜브 검색형 롱폼(10~20분 AEO 기준) 제목 3안(50자 내외, 지역+평형+핵심고민 맨 앞 20자), 질문형 타임라인 챕터 5개(00:00 시작), 설명란, 고정댓글 작성. "
            "설명란 최상단 2줄에 클릭 가능한 https://woojin-total-housing.pages.dev/estimate?utm_source=youtube&utm_medium=longform 링크와 대표전화 051-311-0141을 고정 배치하세요."
        ),
        "gbp": "구글 비즈니스 프로필(GBP) 소식 글 작성. Answer-First 중립 팩트 구조. 절대 규칙: 본문에 전화번호(051-311-0141 등)와 URL(http/https)을 단 1자도 직접 기재하지 마세요(CTA 버튼으로 대체).",
    }[ch]

    cat_key = _classify_post_category(ctx["topic"], f"{ctx['summary']} {ctx['fieldNotes']}")
    style_block = build_dynamic_style_prompt_block(category=cat_key, style_mode="woojin_top49", channel=ch) if ch in ("instagram", "gbp") else ""
    parsed, routing = call_multi_ai_structured(
        task=ch,
        system_instruction=f"{WOOJIN_BRAND_SYSTEM_CONTEXT}\n\n[채널 규칙: {ch}]\n{channel_rules_prompt}" + (f"\n\n{style_block}" if style_block else ""),
        prompt_text=json.dumps(
            {
                "channel": ch,
                "siteName": ctx["siteName"],
                "region": ctx["region"],
                "pyeong": ctx["pyeong"],
                "topic": ctx["topic"],
                "summary": ctx["summary"],
                "fieldNotes": ctx["fieldNotes"],
            },
            ensure_ascii=False,
            indent=2,
        ),
        schema_cls=ChannelDraftAIResponse,
        requested_engine=engine,
        gemini_client_factory=client_factory,
        http_post=http_post,
    )
    model_name = routing["used_model"] if parsed is not None else resolve_gemini_model()
    mode = "gemini_live" if parsed is not None else "local_fallback"

    if ch == "instagram":
        def _derive_ig_tags() -> List[str]:
            text_src = f"{ctx['region']} {ctx['siteName']} {ctx['topic']} {ctx['summary']}"
            derived: List[str] = []
            region_map = [
                ("명지", "명지인테리어"), ("해운대", "해운대인테리어"), ("사하구", "사하구인테리어"),
                ("사상구", "사상구인테리어"), ("동래구", "동래구인테리어"), ("부산진구", "서면인테리어"),
                ("수영구", "수영구인테리어"), ("기장", "기장인테리어"), ("김해", "김해인테리어"),
                ("창원", "창원인테리어"), ("울산", "울산인테리어"), ("양산", "양산인테리어"),
            ]
            for kw, tag in region_map:
                if kw in text_src and tag not in derived:
                    derived.append(tag)
                    break
            material_map = [
                ("실링팬", "실링팬"), ("영림도어", "영림도어"), ("영림필름", "영림필름"),
                ("영림몰딩", "영림몰딩"), ("한솔홈데코", "한솔홈데코"), ("한솔필름", "한솔필름"),
                ("한솔마루", "한솔마루"), ("한솔스토리보드", "한솔스토리보드"), ("동화마루", "동화마루"),
                ("나투스진", "동화자연마루"), ("디아망", "디아망벽지"), ("융스위치", "융스위치"),
                ("마그네틱", "마그네틱조명"), ("마이너스몰딩", "마이너스몰딩"), ("9mm", "9mm문선"),
                ("포세린", "포세린타일"), ("유럽미장", "유럽미장"), ("보닥", "보닥필름"),
            ]
            for kw, tag in material_map:
                if kw in text_src and tag not in derived:
                    derived.append(tag)
                    if len(derived) >= 3:
                        break
            room_map = [
                ("욕실", "욕실인테리어"), ("주방", "주방인테리어"), ("거실", "거실인테리어"),
                ("안방", "안방인테리어"), ("아이방", "아이방인테리어"), ("드레스룸", "드레스룸인테리어"),
                ("현관", "현관인테리어"), ("맞춤가구", "맞춤가구"), ("필름", "인테리어필름"),
            ]
            for kw, tag in room_map:
                if kw in text_src and tag not in derived:
                    derived.append(tag)
                    break
            for base in ("부산인테리어", "부산아파트리모델링", "우진토탈하우징"):
                if base not in derived:
                    derived.append(base)
            return derived[:5]

        if parsed is not None:
            body, _ = _enforce_woojin_post_clean(parsed.body, rules)
            tags = _clean_tags(parsed.hashtags, max_count=5, forbid_shorts=True, rules=rules) or _derive_ig_tags()
            pinned, _ = _enforce_woojin_post_clean(parsed.pinned_comment, rules)
        else:
            hook = f"(저장해두세요) {ctx['region']} {ctx['pyeong']} {ctx['topic']}, 이거 놓치면 공사 후 꼭 후회합니다!"
            notes_line = f"\n\n✔️ 현장 실무 체크: {ctx['fieldNotes']}" if ctx["fieldNotes"] else ""
            body = (
                f"{hook}\n\n"
                f"견적서 총액만 보고 결정하셨다가 마감선·자재 조합에서 아쉬워하시는 분들이 많아요.\n"
                f"이번 현장은 1층 건축자재 쇼룸 실물 비교를 거쳐 아래 스펙으로 완성했습니다.{notes_line}\n\n"
                f"현장 정보\n"
                f"apt / {ctx['region']} {ctx['siteName']}\n"
                f"area / {ctx['pyeong']}\n"
                f"materials / {ctx['summary']}\n\n"
                "댓글에 '단가표' 또는 '품번'이라고 남겨주시면\n"
                "이 현장 자재 조합·예산 체크리스트를 DM으로 바로 보내드릴게요!\n\n"
                "리모델링 준비 중이시라면 저장해 두고, 1분 셀프 견적은 프로필 상단 링크에서 확인해 보세요."
            )
            tags = _clean_tags(_derive_ig_tags(), max_count=5, forbid_shorts=True, rules=rules)
            pinned = (
                "📌 1층 종합 건축자재 쇼룸(영림·한솔·동화·보닥·디아망) · 2층 인테리어 스튜디오 (부산 사상구 강변대로 570, D동 7호)\n"
                "📞 무료 실측·자재 문의: 051-311-0141 | 1분 셀프 견적은 프로필 상단 링크에서 바로 확인해 보세요."
            )
        body = re.sub(r"#shorts\b", "", body, flags=re.IGNORECASE)
        body = re.sub(r"(?:\s+#[^\s#]+)+$", "", body)
        # Instagram 7대 원칙: 본문 내 클릭 불가 URL 및 전단지형 주소/전화 푸터 제거 (연락처는 첫 댓글에만)
        body = re.sub(r"https?://\S+", "", body)
        body_lines = [
            ln for ln in body.splitlines()
            if not any(k in ln for k in ("051-311-0141", "강변대로 570", "부산건축자재판매단지", "평일 08:30"))
        ]
        body = preserve_newlines_clean("\n".join(body_lines))
        ig_smell = analyze_ai_smell_and_readability(body, channel="instagram")
        if ig_smell["needsHumanizer"]:
            body = humanize_text_local(body, channel="instagram")
            ig_smell = analyze_ai_smell_and_readability(body, channel="instagram")
        else:
            body = format_sns_paragraphs_and_nap(body, channel="instagram")
        if "프로필" not in body:
            body = f"{body}\n\n더 많은 시공 사례와 1분 셀프 견적은 프로필 상단 링크에서 확인해 보세요."
        if not pinned:
            pinned = (
                "📌 1층 종합 건축자재 쇼룸(영림·한솔·동화·보닥·디아망) · 2층 인테리어 스튜디오 (부산 사상구 강변대로 570, D동 7호)\n"
                "📞 무료 실측·자재 문의: 051-311-0141 | 프로필 상단 링크에서 1분 셀프 견적을 확인해 보세요."
            )
        tags = tags[:5]
        full_copy = f"{body}\n\n" + " ".join(f"#{t}" for t in tags)
        quality = validate_channel_quality("instagram", full_copy, rules=rules)
        return {
            "ok": True,
            "mode": mode,
            "model": model_name,
            **routing,
            "channel": "instagram",
            "title_candidates": [],
            "body": body,
            "hashtags": tags,
            "pinned_comment": pinned,
            "full_copy": full_copy,
            "quality_report": quality,
            "aiSmell": ig_smell,
        }

    if ch == "youtube_shorts":
        yt_shorts_url = "https://woojin-total-housing.pages.dev/?utm_source=youtube&utm_medium=shorts#reservation"
        if parsed is not None:
            titles = [_enforce_woojin_post_clean(t, rules)[0] for t in (parsed.title_candidates or []) if t.strip()][:3]
            body, _ = _enforce_woojin_post_clean(parsed.body, rules)
            pinned, _ = _enforce_woojin_post_clean(parsed.pinned_comment, rules)
            tags = _clean_tags(parsed.hashtags, max_count=5, forbid_shorts=False, rules=rules)
        else:
            titles = [
                f"{ctx['region']} {ctx['pyeong']} {ctx['topic']} 실물 마감 포인트 #shorts",
                f"{ctx['topic']}, 자재와 시공 라인만 바꿔도 달라지는 공간 #shorts",
                f"부산 {ctx['pyeong']} 인테리어 전 꼭 볼 마감 디테일 #shorts",
            ]
            body = (
                f"{ctx['region']} {ctx['pyeong']} '{ctx['topic']}' 실준공 마감 디테일입니다.\n"
                f"{ctx['summary']}\n"
                "※ 세부 공정별 견적표와 1분 셀프 견적 링크는 아래 ▶ [관련 동영상] 롱폼 풀버전 설명란에서 바로 클릭하실 수 있습니다."
            )
            pinned = (
                "▶ 전체 견적표 & 1분 셀프 견적 클릭 링크는 아래 [관련 동영상(풀버전)] 설명란 또는 채널 프로필 상단 링크를 확인해 주세요! "
                "| 무료 실측·2층 쇼룸 상담 051-311-0141"
            )
            tags = ["shorts", "부산인테리어", "우진토탈하우징", "부산리모델링", "현대리바트"]
        if yt_shorts_url not in body:
            body = (
                f"{body}\n\n---\n"
                f"▶ 1분 셀프 견적·쇼룸 상담 예약: {yt_shorts_url}\n"
                "▶ 대표전화: 051-311-0141 | 부산 사상구 강변대로 570, D동 7호 (평일 08:30~18:00 / 토 08:30~16:00)\n---"
            )
        # Strip inline hashtags from body & count hashtags in title so total (title + body) stays <= 5
        title0 = titles[0] if titles else ""
        title_tags = re.findall(r"#[^\s#]+", title0)
        body_no_tags = re.sub(r"(?:\s+#[^\s#]+)+$", "", body.strip()).strip()
        seen_lower = {t.lstrip("#").lower() for t in title_tags}
        body_tags: List[str] = []
        for t in tags:
            tl = t.lower()
            if tl not in seen_lower and (len(title_tags) + len(body_tags)) < 5:
                seen_lower.add(tl)
                body_tags.append(t)
        full_copy = f"{body_no_tags}\n\n" + " ".join(f"#{t}" for t in body_tags) if body_tags else body_no_tags
        quality = validate_channel_quality("youtube_shorts", full_copy, title=title0, rules=rules)
        return {
            "ok": True,
            "mode": mode,
            "model": model_name,
            **routing,
            "channel": "youtube_shorts",
            "title_candidates": titles,
            "body": body,
            "hashtags": tags,
            "pinned_comment": pinned,
            "full_copy": full_copy,
            "quality_report": quality,
        }

    if ch == "youtube_longform":
        yt_lf_url = "https://woojin-total-housing.pages.dev/estimate?utm_source=youtube&utm_medium=longform"
        if parsed is not None:
            titles = [_enforce_woojin_post_clean(t, rules)[0] for t in (parsed.title_candidates or []) if t.strip()][:3]
            body, _ = _enforce_woojin_post_clean(parsed.body, rules)
            chapters = [_enforce_woojin_post_clean(c, rules)[0] for c in (parsed.chapters or []) if c.strip()]
            pinned, _ = _enforce_woojin_post_clean(parsed.pinned_comment, rules)
            tags = _clean_tags(parsed.hashtags, max_count=5, forbid_shorts=True, rules=rules)
        else:
            titles = [
                f"{ctx['region']} {ctx['pyeong']} {ctx['topic']} 자재·공정 전체 공개",
                f"{ctx['topic']} 실측부터 마감까지, 실패 없는 시공 기준 5가지",
                f"[{ctx['region']} 실준공] {ctx['pyeong']} 리모델링 공정별 핵심 정리",
            ]
            chapters = [
                "00:00 오프닝 및 현장 조건 요약",
                "00:35 현관·복도 목공 평탄화 & 보닥필름",
                "01:45 거실·주방 리바트·깜포르테 디테일",
                "03:00 욕실 방수·600각 포세린·휴젠뜨",
                "04:10 최종 공정 정리 및 2층 쇼룸 안내",
            ]
            body = f"{ctx['region']} {ctx['pyeong']} '{ctx['topic']}' 풀버전 시공 리뷰입니다.\n{ctx['summary']}"
            pinned = f"▶ 1분 셀프 견적 확인: {yt_lf_url} | 대표전화 051-311-0141"
            tags = ["부산인테리어", "우진토탈하우징", "부산리모델링", "사상구인테리어", "현대리바트"]
        if yt_lf_url not in body:
            ch_txt = "\n".join(chapters)
            body = (
                f"▶ 1분 셀프 견적 · 2층 쇼룸 무료 상담 예약: {yt_lf_url}\n"
                f"▶ 대표전화: 051-311-0141 | 부산 사상구 강변대로 570, D동 7호 (평일 08:30~18:00 / 토 08:30~16:00)\n\n"
                f"{body}\n\n[타임라인]\n{ch_txt}"
            )
        full_copy = f"{body}\n\n" + " ".join(f"#{t}" for t in tags[:5])
        quality = validate_channel_quality("youtube_longform", full_copy, title=titles[0] if titles else "", rules=rules)
        return {
            "ok": True,
            "mode": mode,
            "model": model_name,
            **routing,
            "channel": "youtube_longform",
            "title_candidates": titles,
            "chapters": chapters,
            "body": body,
            "hashtags": tags[:5],
            "pinned_comment": pinned,
            "full_copy": full_copy,
            "quality_report": quality,
        }

    # GBP (Google Business Profile) — strictly zero phone numbers & zero URLs in body
    if parsed is not None:
        body, _ = _enforce_woojin_post_clean(parsed.body, rules)
    else:
        body = (
            f"우진토탈하우징(우진인테리어디자인)은 {ctx['region']} {ctx['pyeong']} '{ctx['topic']}' 현장을 정품 자재와 전담 시공 기준으로 완성했습니다.\n\n"
            f"{ctx['summary']}\n\n"
            "부산 사상구 엄궁동 1층 건자재 도소매 매장과 2층 예약제 인테리어 상담 쇼룸에서 현대리바트·LX하우시스·현대L&C 실물 자재를 직접 비교하며 1:1 도면 상담을 받아보실 수 있습니다.\n"
            "하단 버튼을 통해 1분 셀프 견적 또는 상담 예약을 이용해 주세요."
        )
    # Hard-strip any accidental phone number or URL from GBP body
    body = re.sub(r"https?://\S+", "", body)
    body = re.sub(r"0\d{1,2}-\d{3,4}-\d{4}", "", body)
    body = re.sub(r"\n{3,}", "\n\n", body).strip()
    quality = validate_channel_quality("gbp", body, rules=rules)
    return {
        "ok": True,
        "mode": mode,
        "model": model_name,
        **routing,
        "channel": "gbp",
        "title_candidates": [],
        "body": body,
        "cta_button_label": "자세히 알아보기 (홈페이지 셀프 견적 연결)",
        "hashtags": [],
        "pinned_comment": "",
        "full_copy": body,
        "quality_report": quality,
    }


# ---------------------------------------------------------------------------
# 4. Multi-Channel OSMU Draft (`POST /api/ai/multi-channel-draft`)
# ---------------------------------------------------------------------------
def generate_multi_channel_draft(
    *,
    channels: List[str],
    engine: str = "auto",
    project_slug: str = "",
    topic: str = "",
    region: str = "",
    pyeong: str = "",
    main_keywords: Optional[List[str]] = None,
    field_notes: str = "",
    photo_count: int = 25,
    signature_variant: str = "auto",
    facebook_post_type: str = "case_story",
    style_mode: str = "woojin_exact",
    reference_log_no: str = "",
    client_factory: Optional[Callable[[str], Any]] = None,
    http_post: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    req_channels = [str(c).strip().lower() for c in (channels or []) if str(c).strip()]
    if not req_channels:
        req_channels = ["blog", "facebook", "instagram", "youtube_shorts"]

    results: Dict[str, Any] = {}
    signals: Dict[str, str] = {}

    for ch in req_channels:
        if ch == "blog":
            r = generate_blog_draft(
                engine=engine,
                project_slug=project_slug,
                topic=topic,
                region=region,
                pyeong=pyeong,
                main_keywords=main_keywords,
                field_notes=field_notes,
                photo_count=photo_count,
                signature_variant=signature_variant,
                style_mode=style_mode,
                reference_log_no=reference_log_no,
                client_factory=client_factory,
                http_post=http_post,
            )
            results["blog"] = r
            signals["blog"] = (r.get("quality_report") or {}).get("signal", "GREEN")
        elif ch == "facebook":
            r = generate_facebook_draft(
                engine=engine,
                project_slug=project_slug,
                post_type=facebook_post_type,
                topic=topic,
                field_notes=field_notes,
                client_factory=client_factory,
                http_post=http_post,
            )
            results["facebook"] = r
            signals["facebook"] = (r.get("quality_report") or {}).get("signal", "GREEN")
        elif ch in ("instagram", "youtube_shorts", "youtube_longform", "gbp"):
            r = generate_channel_draft(
                channel=ch,
                engine=engine,
                project_slug=project_slug,
                topic=topic,
                field_notes=field_notes,
                client_factory=client_factory,
                http_post=http_post,
            )
            results[ch] = r
            signals[ch] = (r.get("quality_report") or {}).get("signal", "GREEN")
        elif ch == "geo":
            r = generate_geo_brief(
                project_slug=project_slug,
                topic=topic or f"{region} {pyeong} 리모델링",
                raw_facts=field_notes,
                engine=engine,
                client_factory=client_factory,
            )
            results["geo"] = r
            signals["geo"] = "GREEN" if r.get("ok") else "YELLOW"

    first_res = next(iter(results.values()), {})
    return {
        "ok": True,
        "requested_engine": engine,
        "used_engine": first_res.get("used_engine", "local_fallback"),
        "used_model": first_res.get("used_model", resolve_gemini_model()),
        "fallback_reason": first_res.get("fallback_reason", ""),
        "model": first_res.get("used_model", resolve_gemini_model()),
        "channelsGenerated": list(results.keys()),
        "signals": signals,
        "drafts": results,
    }


# ---------------------------------------------------------------------------
# 5. SQLite `ai_writing_drafts` CRUD (Local Vault — Never Auto-Publishes)
# ---------------------------------------------------------------------------
def _ensure_draft_media_columns(conn: Any) -> None:
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(ai_writing_drafts)").fetchall()}
    if "image_url" not in cols:
        conn.execute("ALTER TABLE ai_writing_drafts ADD COLUMN image_url TEXT DEFAULT ''")
    if "local_image_path" not in cols:
        conn.execute("ALTER TABLE ai_writing_drafts ADD COLUMN local_image_path TEXT DEFAULT ''")


def save_ai_draft(
    *,
    channel: str,
    title: str,
    body: str,
    project_slug: str = "",
    topic: str = "",
    tags: Optional[List[str]] = None,
    first_comment: str = "",
    cta_block: str = "",
    mode: str = "local_fallback",
    quality: Optional[Dict[str, Any]] = None,
    meta: Optional[Dict[str, Any]] = None,
    image_url: str = "",
    local_image_path: str = "",
) -> Dict[str, Any]:
    now_iso = datetime.now(KST).isoformat()
    with write_tx() as conn:
        _ensure_draft_media_columns(conn)
        cur = conn.execute(
            """
            INSERT INTO ai_writing_drafts
              (channel, project_slug, topic, title, body, tags_json, first_comment, cta_block, mode, quality_json, meta_json, image_url, local_image_path, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                (channel or "blog").strip().lower(),
                (project_slug or "").strip(),
                (topic or "").strip(),
                (title or "").strip(),
                body or "",
                json.dumps(tags or [], ensure_ascii=False),
                first_comment or "",
                cta_block or "",
                mode or "local_fallback",
                json.dumps(quality or {}, ensure_ascii=False),
                json.dumps(meta or {}, ensure_ascii=False),
                (image_url or "").strip(),
                (local_image_path or "").strip(),
                now_iso,
                now_iso,
            ),
        )
        draft_id = int(cur.lastrowid)
    fetched = get_ai_draft(draft_id)
    if fetched:
        fetched["id"] = draft_id
        return fetched
    return {"ok": True, "id": draft_id}


def update_ai_draft_media(draft_id: int, *, image_url: str = "", local_image_path: str = "") -> Dict[str, Any]:
    now_iso = datetime.now(KST).isoformat()
    with write_tx() as conn:
        _ensure_draft_media_columns(conn)
        cur = conn.execute(
            "UPDATE ai_writing_drafts SET image_url = ?, local_image_path = ?, updated_at = ? WHERE id = ?",
            ((image_url or "").strip(), (local_image_path or "").strip(), now_iso, int(draft_id)),
        )
        updated = cur.rowcount > 0
    if not updated:
        return {"ok": False, "id": int(draft_id), "error": "초안을 찾을 수 없습니다."}
    fetched = get_ai_draft(int(draft_id)) or {"ok": True}
    fetched["id"] = int(draft_id)
    return fetched


def _row_to_draft_dict(row: Any) -> Dict[str, Any]:
    d = dict(row)
    for jcol, out_key, default in (
        ("tags_json", "tags", []),
        ("quality_json", "quality", {}),
        ("meta_json", "meta", {}),
    ):
        try:
            d[out_key] = json.loads(d.pop(jcol) or "null") or default
        except Exception:
            d[out_key] = default
    return d


def list_ai_drafts(channel: str = "", q: str = "", limit: int = 30) -> Dict[str, Any]:
    with write_tx() as conn:
        _ensure_draft_media_columns(conn)
    conn = get_conn()
    try:
        sql = "SELECT * FROM ai_writing_drafts WHERE 1=1"
        params: List[Any] = []
        if (channel or "").strip():
            sql += " AND channel = ?"
            params.append(channel.strip().lower())
        if (q or "").strip():
            like = f"%{q.strip()}%"
            sql += " AND (title LIKE ? OR body LIKE ? OR topic LIKE ? OR project_slug LIKE ?)"
            params.extend([like, like, like, like])
        sql += " ORDER BY updated_at DESC, id DESC LIMIT ?"
        params.append(max(1, min(int(limit or 30), 100)))
        rows = conn.execute(sql, params).fetchall()
    finally:
        conn.close()
    items = [_row_to_draft_dict(r) for r in rows]
    return {"ok": True, "count": len(items), "items": items}


def get_ai_draft(draft_id: int) -> Optional[Dict[str, Any]]:
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM ai_writing_drafts WHERE id = ?", (int(draft_id),)).fetchone()
    finally:
        conn.close()
    if not row:
        return None
    return {"ok": True, "item": _row_to_draft_dict(row)}


def delete_ai_draft(draft_id: int) -> Dict[str, Any]:
    with write_tx() as conn:
        cur = conn.execute("DELETE FROM ai_writing_drafts WHERE id = ?", (int(draft_id),))
        deleted = cur.rowcount > 0
    return {"ok": deleted, "id": int(draft_id), "deleted": deleted}
