"""
Gemini API Hybrid AI Assistant for 우진토탈하우징 통합관리센터 (v4.0).

2-Stage Hybrid Architecture:
  Stage 1 (Free, Instant Local):
    Runs local `kiwipiepy` + `config/woojin_quality_rules.json` + `data/style_dna.json`
    + `services/project_sync.py` first. Works 100% without any external API key.
  Stage 2 (On-Demand Gemini API):
    Invoked ONLY when the user explicitly clicks a hybrid AI button AND `GEMINI_API_KEY`
    is configured in `.env`. Uses the official `google-genai` SDK (>= 3.8.0) with the
    Interactions API (`client.interactions.create`, model `gemini-helium`, structured JSON).
"""
from __future__ import annotations

import json
import os
import re
import time
from typing import Any, Callable, Dict, List, Optional

from pydantic import BaseModel, Field

from core.analyzer import BlogStudioAnalyzer, init_kiwi_singleton
from core.db import STYLE_DNA_PATH
from core.quality_rules import apply_typo_fixes, detect_typos, load_quality_rules, validate_channel_quality
from engines.instagram_w_index import check_instagram_caption
from services.ai_engine_manager import (
    call_multi_ai_structured,
    get_default_active_engine,
    get_engines_snapshot,
    ping_ai_engines,
)
from services.project_sync import load_homepage_projects

DEFAULT_GEMINI_MODEL = "gemini-helium"
DEPRECATED_MODEL_PREFIXES = ("gemini-1.5", "gemini-2.0", "gemini-2.5", "gemini-4-argon")
SUPPORTED_AI_CHANNELS = ["blog", "facebook", "instagram", "youtube", "gbp", "geo"]
_LAST_GEMINI_ERROR: str = ""

try:
    from google import genai as _google_genai  # type: ignore
except Exception:  # pragma: no cover - optional runtime dependency fallback
    _google_genai = None


# ---------------------------------------------------------------------------
# Structured Output Schemas (Pydantic v2 -> Interactions API response_format)
# ---------------------------------------------------------------------------
class PolishAIResponse(BaseModel):
    polished_title: str = Field(description="교정된 제목 (인스타의 경우 첫 줄 훅)")
    polished_body: str = Field(description="담당자 말투를 유지하며 오타·AI 상투어·중복 구절만 자연스럽게 교정한 본문")
    change_summary: List[str] = Field(description="핵심 수정 내역 2~5개 (쉬운 한국어)")
    preserved_tone_notes: str = Field(description="유지한 우진 담당자 문체 포인트 1줄")
    recommended_hashtags: List[str] = Field(description="추천 해시태그 목록 (# 제외, 인스타는 최대 5개)")


class HookOptionItem(BaseModel):
    angle: str = Field(description="후킹 전략 라벨 (예: 고민공감형, 자재비교형, 시공반전형)")
    title: str = Field(description="부산·경남 실수요자 타깃 쇼츠/릴스 제목 (40자 이내)")
    hook_3sec: str = Field(description="초반 3초 시선 고정 대본/자막 멘트 (1~2문장)")
    body_outline: List[str] = Field(description="중반 핵심 전개 포인트 3개")
    cta: str = Field(description="상담·쇼룸 전환 멘트 (051-311-0141 / 사상구 쇼룸 / 홈페이지)")


class HooksAIResponse(BaseModel):
    site_summary: str = Field(description="선택 현장 핵심 매력 1줄 요약")
    options: List[HookOptionItem] = Field(description="서로 다른 전략의 후킹 3안")
    conversion_footer: str = Field(description="영상 설명란/캡션 하단 복붙용 공식 전환 블록")
    hashtags: List[str] = Field(description="추천 해시태그 5개 (# 제외)")


class GeoFaqItem(BaseModel):
    question: str = Field(description="고객이 AI 비서에게 실제로 물어볼 질문")
    answer: str = Field(description="수치·자재·우진 실적을 근거로 한 2~3문장 명확한 답변")


class GeoBriefAIResponse(BaseModel):
    answer_first_summary: List[str] = Field(description="AI 검색이 그대로 인용할 수 있는 Answer-First 3줄 핵심 요약")
    fact_bullets: List[str] = Field(description="검증된 스펙·자재·자격·NAP 팩트 항목 4~6개")
    faqs: List[GeoFaqItem] = Field(description="AI 검색 인용 최적화 FAQ 3~4개")
    citation_markdown: str = Field(description="홈페이지·블로그·가이드에 바로 붙여넣을 수 있는 마크다운 팩트 블록")


# ---------------------------------------------------------------------------
# Configuration & Client Helpers
# ---------------------------------------------------------------------------
def get_gemini_api_key() -> str:
    return (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip()


def resolve_gemini_model() -> str:
    raw = (os.getenv("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL).strip()
    low = raw.lower()
    if not raw or any(low.startswith(pref) for pref in DEPRECATED_MODEL_PREFIXES):
        return DEFAULT_GEMINI_MODEL
    return raw


def get_ai_hybrid_status() -> Dict[str, Any]:
    api_key = get_gemini_api_key()
    kiwi_inst, morph_engine = init_kiwi_singleton()
    rules = load_quality_rules()
    engines = get_engines_snapshot()
    enabled_engines = [k for k, v in engines.items() if v.get("enabled")]
    default_engine = get_default_active_engine("multi_channel")
    configured = bool(enabled_engines)
    return {
        "ok": True,
        "configured": configured,
        "mode": "gemini_live" if configured else "local_fallback",
        "default_engine": default_engine,
        "enabled_engines": enabled_engines,
        "engines": engines,
        "last_error": _LAST_GEMINI_ERROR,
        "supported_channels": list(SUPPORTED_AI_CHANNELS),
        "geminiConfigured": bool(api_key),
        "sdkAvailable": _google_genai is not None,
        "model": resolve_gemini_model(),
        "localEngineReady": True,
        "morphEngine": morph_engine if kiwi_inst is not None else "regex-fallback",
        "qualityRulesVersion": rules.get("version", "4.1.0"),
        "hybridReady": configured,
        "setupHint": (
            f"활성 AI 엔진({', '.join(enabled_engines)})이 연결되어 있습니다. 버튼 클릭 시에만 API를 호출합니다."
            if configured
            else "외부 AI API 키가 미설정 상태입니다. 기본 로컬 검사(100% 무료)와 로컬 자동 보정은 정상 작동하며, .env에 GEMINI_API_KEY / ANTHROPIC_API_KEY / OPENAI_API_KEY를 추가하면 멀티 AI 엔진이 자동 활성화됩니다."
        ),
    }


def test_gemini_connection(
    client_factory: Optional[Callable[[str], Any]] = None,
) -> Dict[str, Any]:
    """Minimal-token live ping to verify Gemini API connectivity and latency."""
    global _LAST_GEMINI_ERROR
    api_key = get_gemini_api_key()
    model_name = resolve_gemini_model()
    if not api_key:
        _LAST_GEMINI_ERROR = "GEMINI_API_KEY_NOT_CONFIGURED"
        return {
            "ok": False,
            "configured": False,
            "mode": "local_fallback",
            "model": model_name,
            "latency_ms": 0,
            "reply": "",
            "error": "GEMINI_API_KEY가 .env에 설정되지 않았습니다.",
        }
    t0 = time.perf_counter()
    factory = client_factory or _default_client_factory
    try:
        client = factory(api_key)
        interaction = client.interactions.create(
            model=model_name,
            input="Reply with OK only.",
            store=False,
        )
        latency_ms = int(round((time.perf_counter() - t0) * 1000))
        reply = (getattr(interaction, "output_text", None) or "").strip()[:60]
        _LAST_GEMINI_ERROR = ""
        return {
            "ok": True,
            "configured": True,
            "mode": "gemini_live",
            "model": model_name,
            "latency_ms": latency_ms,
            "reply": reply or "OK",
            "error": "",
        }
    except Exception as exc:
        latency_ms = int(round((time.perf_counter() - t0) * 1000))
        err = str(exc)[:260]
        _LAST_GEMINI_ERROR = err
        return {
            "ok": False,
            "configured": True,
            "mode": "local_fallback",
            "model": model_name,
            "latency_ms": latency_ms,
            "reply": "",
            "error": err,
        }


def _load_style_dna_summary() -> Dict[str, Any]:
    if not os.path.exists(STYLE_DNA_PATH):
        return {}
    try:
        with open(STYLE_DNA_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        return {
            "endingRatiosPct": data.get("endingRatiosPct", {}),
            "introPattern": (data.get("introFormula") or {}).get("pattern", ""),
            "closingPattern": (data.get("closingFormula") or {}).get("pattern", ""),
            "titlePattern": (data.get("titleFormula") or {}).get("pattern", ""),
            "topFieldVocab": [x.get("word") for x in (data.get("fieldVocabularyTop25") or [])[:15]],
            "aiSlopPhrases": data.get("aiSlopPhrases", []),
        }
    except Exception:
        return {}


def _default_client_factory(api_key: str) -> Any:
    if _google_genai is None:
        raise RuntimeError("google-genai SDK가 설치되지 않았습니다. `pip install -U google-genai`를 실행하세요.")
    return _google_genai.Client(api_key=api_key)


def _call_gemini_structured(
    *,
    system_instruction: str,
    prompt_text: str,
    schema_cls: type[BaseModel],
    client_factory: Optional[Callable[[str], Any]] = None,
) -> tuple[Optional[BaseModel], str, str]:
    """
    Execute a single stateless Gemini Interactions API call returning structured JSON.
    Returns: (parsed_model_or_None, model_name, error_message)
    """
    api_key = get_gemini_api_key()
    model_name = resolve_gemini_model()
    if not api_key:
        return None, model_name, "GEMINI_API_KEY_NOT_CONFIGURED"

    factory = client_factory or _default_client_factory
    try:
        client = factory(api_key)
        interaction = client.interactions.create(
            model=model_name,
            system_instruction=system_instruction,
            input=prompt_text,
            store=False,
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema": schema_cls.model_json_schema(),
            },
        )
        raw_text = (getattr(interaction, "output_text", None) or "").strip()
        if not raw_text:
            return None, model_name, "Gemini 응답 텍스트가 비어 있습니다."
        # Strip accidental markdown code fences if a mock or response wraps JSON
        if raw_text.startswith("```"):
            raw_text = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_text, flags=re.DOTALL).strip()
        parsed = schema_cls.model_validate_json(raw_text)
        global _LAST_GEMINI_ERROR
        _LAST_GEMINI_ERROR = ""
        return parsed, model_name, ""
    except Exception as exc:
        err_msg = str(exc)[:300]
        _LAST_GEMINI_ERROR = err_msg
        return None, model_name, err_msg


def _enforce_woojin_post_clean(text: str, rules: Dict[str, Any]) -> tuple[str, List[str]]:
    """Guarantee Gemini output never re-introduces 7대 typos, banned defensive/commercial phrases, or AI slop."""
    cleaned, notes = apply_typo_fixes(text or "", rules)
    for phrase in rules.get("legacyShowroomPhrases", ["동래점 쇼룸", "동래점"]):
        if phrase in cleaned:
            cleaned = cleaned.replace(phrase, "사상구 강변대로 570 쇼룸")
            notes.append(f"구 표현 교정: {phrase} → 사상구 강변대로 570 쇼룸")

    banned_replacements = {
        "해운대 로드숍": "부산 사상구 2층 예약제 쇼룸",
        "임대료 거품": "투명한 공정 기준",
        "2세 경영인": "두 세대를 이어온 실무진",
        "아버지": "오랜 현장 기반",
        "올라운더": "전 공정 책임 시공",
        "합법 계약": "표준 계약",
        "합법": "표준",
        "추진 중": "대응",
        "LIVE SLOT": "상담 일정",
        "최저가": "투명한 기준가",
        "파격할인": "공정 최적화",
        "특가": "표준 스펙",
        "급매": "빠른 일정",
        "전문가의 손길": "전담 시공팀의 정밀 마감",
        "만족도가 높습니다": "실사용 편의성이 높습니다",
        "결론적으로": "정리하면",
        "완벽하게 탈바꿈": "깔끔하게 재구성",
        "인생 인테리어": "오래 머물고 싶은 공간",
    }
    for bad, repl in banned_replacements.items():
        if bad in cleaned:
            cleaned = cleaned.replace(bad, repl)
            notes.append(f"금지어/상투어 자동 치환: {bad} → {repl}")
    return cleaned, list(dict.fromkeys(notes))


# ---------------------------------------------------------------------------
# Feature 1: Blog / Instagram Smart Polish (`POST /api/ai/polish`)
# ---------------------------------------------------------------------------
def _local_polish_fallback(
    *,
    channel: str,
    title: str,
    body: str,
    local_stage1: Dict[str, Any],
    rules: Dict[str, Any],
) -> Dict[str, Any]:
    fixed_title, t_notes = _enforce_woojin_post_clean(title, rules)
    fixed_body, b_notes = _enforce_woojin_post_clean(body, rules)
    notes = list(dict.fromkeys(t_notes + b_notes))

    # Strip obvious AI slop & legacy banners in fallback mode without altering facts
    style_dna = _load_style_dna_summary()
    slop_removed: List[str] = []
    for phrase in style_dna.get("aiSlopPhrases", []):
        if phrase and phrase in fixed_body:
            slop_removed.append(phrase)
    if slop_removed:
        notes.append(f"AI 상투어 검토 필요({len(slop_removed)}건): {', '.join(slop_removed[:4])}")

    # Enforce Instagram 5-tag limit in local fallback preview
    rec_tags: List[str] = []
    if channel == "instagram":
        rec_tags = list((local_stage1.get("recommendedHashtags") or [])[:5])
        if local_stage1.get("hashtagCount", 0) > 5:
            notes.append("해시태그 5개 상한에 맞춰 핵심 5태그 추천을 정리했습니다.")
    else:
        cta_sug = local_stage1.get("ctaSuggestion") or {}
        rec_tags = [t.lstrip("#") for t in (cta_sug.get("recommendedHashtags") or [])[:8]]
        if not notes:
            notes.append("로컬 1차 검사 결과 오타·구 표현 위반이 없어 원문 문체를 그대로 유지했습니다.")

    return {
        "polishedTitle": fixed_title,
        "polishedBody": fixed_body,
        "changeSummary": notes or ["로컬 규칙 기반 오타·표기 자동 점검을 완료했습니다."],
        "preservedToneNotes": "로컬 자동 보정 모드: 담당자 원문 어미와 문단 호흡을 100% 보존했습니다.",
        "recommendedHashtags": rec_tags,
    }


_ANALYZER_SINGLETON: Optional[BlogStudioAnalyzer] = None


def _get_shared_analyzer() -> BlogStudioAnalyzer:
    global _ANALYZER_SINGLETON
    if _ANALYZER_SINGLETON is None:
        kiwi_inst, _ = init_kiwi_singleton()
        _ANALYZER_SINGLETON = BlogStudioAnalyzer(kiwi_instance=kiwi_inst, load_on_init=True)
    return _ANALYZER_SINGLETON


def polish_content(
    *,
    channel: str,
    title: str = "",
    body: str = "",
    target_keyword: str = "",
    image_count: int = 25,
    editing_log_no: str = "",
    engine: str = "auto",
    analyzer: Optional[BlogStudioAnalyzer] = None,
    client_factory: Optional[Callable[[str], Any]] = None,
) -> Dict[str, Any]:
    ch = (channel or "blog").strip().lower()
    if ch not in ("blog", "instagram", "facebook", "youtube", "gbp"):
        ch = "blog"

    rules = load_quality_rules()
    nap = rules.get("nap", {})
    style_dna = _load_style_dna_summary()

    # Stage 1: Free, instant local diagnosis
    if ch == "instagram":
        local_stage1 = check_instagram_caption(caption=body, content_type="IG_REELS")
        local_summary = {
            "channel": "instagram",
            "score": local_stage1.get("score", 0),
            "verdictCode": local_stage1.get("verdictCode", "WARN"),
            "hashtagCount": local_stage1.get("hashtagCount", 0),
            "maxHashtags": local_stage1.get("maxHashtags", 5),
            "warnings": local_stage1.get("warnings", []),
            "typosDetected": detect_typos(f"{title}\n{body}", rules),
        }
    elif ch in ("facebook", "youtube", "gbp"):
        gate_ch = "youtube_shorts" if ch == "youtube" else ch
        gate = validate_channel_quality(gate_ch, body, title=title, rules=rules)
        local_stage1 = gate
        local_summary = {
            "channel": ch,
            "score": 95 if gate["signal"] == "GREEN" else (78 if gate["passed"] else 50),
            "verdictCode": "PASS" if gate["passed"] else "WARN",
            "hashtagCount": gate.get("hashtagCount", 0),
            "warnings": gate.get("blockers", []) + gate.get("warnings", []),
            "typosDetected": gate.get("typos", []),
        }
    else:
        az = analyzer or _get_shared_analyzer()
        local_stage1 = az.analyze_draft(
            title=title,
            body=body,
            image_count=image_count,
            target_keyword=target_keyword,
            editing_log_no=editing_log_no,
        )
        local_summary = {
            "channel": "blog",
            "score": local_stage1.get("overallScore", 0),
            "verdictCode": local_stage1.get("verdictCode", "WARN"),
            "penalties": local_stage1.get("penalties", []),
            "aiSlopHits": (local_stage1.get("styleDna") or {}).get("aiSlopHits", []),
            "maxInternalSimPct": (local_stage1.get("similarity") or {}).get("maxInternalPct", 0),
            "maxHomepageSimPct": (local_stage1.get("similarity") or {}).get("maxHomepagePct", 0),
            "typosDetected": detect_typos(f"{title}\n{body}", rules),
        }

    # Stage 2: On-demand Gemini call (only if configured)
    system_instruction = (
        "당신은 부산·경남·울산 인테리어·건자재 전문 기업 '우진토탈하우징(우진인테리어디자인)'의 전담 에디터입니다.\n"
        "절대 규칙:\n"
        "1) 원문에 없는 시공 사실·금액·자재를 절대 지어내지 마세요.\n"
        "2) 담당자 문체 DNA(간결한 현장 보고체, 명사형+합니다체 조화, 따뜻한 실무 톤)를 유지하세요.\n"
        "3) 우진 7대 표준 표기를 반드시 지키세요: 팬트리/팬트리장, 힘펠 휴젠뜨, 깜포르테, 실링팬, 아메리칸스탠다드, LX하우시스, 현대L&C.\n"
        "4) 구 '동래점 쇼룸'은 절대 금지하며 공식 위치는 '부산광역시 사상구 강변대로 570, D동 7호 (1층 매장·2층 쇼룸)', 전화 '051-311-0141', 영업시간 '평일 08:30 ~ 18:00 / 토요일 08:30 ~ 16:00 / 일요일 휴무'입니다.\n"
        "5) AI 상투어('전문가의 손길', '결론적으로', '만족도가 높습니다', '완벽한 조화', '품격을 높여줍니다')와 과장 홍보어('최저가', '초특가', '1등', '강력추천')를 제거하고 담백한 실무 문장으로 바꾸세요.\n"
        "6) 인스타그램 채널인 경우 해시태그는 반드시 5개 이하로 제한하세요."
    )
    prompt_text = json.dumps(
        {
            "task": "원문 문체 DNA를 유지하면서 로컬 1차 진단에서 적발된 오타·AI 상투어·중복·상업어만 자연스럽게 다듬어 주세요.",
            "channel": ch,
            "targetKeyword": target_keyword,
            "originalTitle": title,
            "originalBody": body,
            "stage1LocalDiagnosis": local_summary,
            "staffStyleDna": style_dna,
            "officialNap": nap,
        },
        ensure_ascii=False,
        indent=2,
    )

    parsed, routing = call_multi_ai_structured(
        task="polish_long" if ch == "blog" else ch,
        system_instruction=system_instruction,
        prompt_text=prompt_text,
        schema_cls=PolishAIResponse,
        requested_engine=engine,
        gemini_client_factory=client_factory,
    )
    model_name = routing["used_model"] if parsed is not None else resolve_gemini_model()
    err = routing["fallback_reason"]

    if parsed is not None:
        clean_title, post_notes_t = _enforce_woojin_post_clean(parsed.polished_title, rules)
        clean_body, post_notes_b = _enforce_woojin_post_clean(parsed.polished_body, rules)
        tags = [t.strip().lstrip("#") for t in parsed.recommended_hashtags if t and t.strip()]
        if ch == "instagram":
            tags = tags[:5]
        return {
            "ok": True,
            "mode": "gemini_hybrid",
            "aiUsed": True,
            "model": model_name,
            **routing,
            "channel": ch,
            "stage1Local": local_summary,
            "result": {
                "polishedTitle": clean_title,
                "polishedBody": clean_body,
                "changeSummary": list(dict.fromkeys(list(parsed.change_summary) + post_notes_t + post_notes_b)),
                "preservedToneNotes": parsed.preserved_tone_notes,
                "recommendedHashtags": tags,
            },
            "remainingTypos": detect_typos(f"{clean_title}\n{clean_body}", rules),
            "notice": f"{routing['used_engine'].upper()} 하이브리드({model_name}) 교정 제안 완료 — 원문 확인 후 직접 적용하세요.",
        }

    # Graceful local fallback when no AI key is set or call fails
    fallback = _local_polish_fallback(
        channel=ch,
        title=title,
        body=body,
        local_stage1=local_stage1,
        rules=rules,
    )
    is_missing_key = "활성화된 외부 AI API 키 없음" in err or err == "GEMINI_API_KEY_NOT_CONFIGURED"
    return {
        "ok": True,
        "mode": "local_fallback",
        "aiUsed": False,
        "model": model_name,
        **routing,
        "channel": ch,
        "stage1Local": local_summary,
        "result": fallback,
        "remainingTypos": detect_typos(f"{fallback['polishedTitle']}\n{fallback['polishedBody']}", rules),
        "notice": (
            "외부 AI API 키가 설정되지 않아 로컬 1차 자동 교정본을 표시했습니다. (.env에 API 키 추가 시 멀티 AI 교정이 자동 활성화됩니다.)"
            if is_missing_key
            else f"외부 AI 일시 호출 실패({err})로 로컬 1차 자동 교정본을 안전하게 반환했습니다."
        ),
    }


# ---------------------------------------------------------------------------
# Feature 2: Shorts / Reels Hooking Titles & 3-Second Scripts (`POST /api/ai/hooks`)
# ---------------------------------------------------------------------------
def _find_project_by_slug(project_slug: str) -> Optional[Dict[str, Any]]:
    data = load_homepage_projects()
    slug_clean = (project_slug or "").strip()
    for p in data.get("projects", []):
        if p.get("slug") == slug_clean:
            return p
    return None


def _local_hooks_fallback(project: Dict[str, Any], rules: Dict[str, Any]) -> Dict[str, Any]:
    nap = rules.get("nap", {})
    yt_cfg = rules.get("youtube", {})
    site = project.get("siteName") or project.get("title") or "부산·경남 시공 현장"
    loc = project.get("location") or "부산·경남"
    area = project.get("area") or ""
    summary = project.get("summary") or f"{loc} {site} 실제 준공 사례"
    cta_line = f"무료 방문 실측·2층 쇼룸 상담 051-311-0141 (사상구 강변대로 570)"
    footer = yt_cfg.get("conversionFooterBlock") or (
        f"---\n▶ 무료 견적 · 2층 쇼룸 상담 예약\n"
        f"{nap.get('siteUrl', 'https://woojin-total-housing.pages.dev')}/?utm_source=youtube&utm_medium=shorts#reservation\n"
        f"▶ 대표전화: {nap.get('phone', '051-311-0141')}\n"
        f"▶ 위치: {nap.get('addressShort', '부산 사상구 강변대로 570, D동 7호')} ({nap.get('hoursShort', '평일 08:30~18:00 / 토 08:30~16:00')})\n---"
    )
    area_tag = f" {area.split('(')[0].strip()}" if area else ""
    options = [
        {
            "angle": "고민 해결형",
            "title": f"{site}{area_tag}, 시공 전후 확 달라진 핵심 포인트"[:40],
            "hook_3sec": f"{loc} {site} 리모델링, 딱 이 공정 하나로 집 분위기가 완전히 달라졌습니다.",
            "body_outline": [
                "0~3초: 시공 전(Before) 불편했던 구조·마감 클로즈업",
                f"4~18초: {summary[:70]}",
                "19~28초: 시공 완료(After) 디테일 컷 + 사상구 2층 쇼룸 안내",
            ],
            "cta": cta_line,
        },
        {
            "angle": "자재·마감 디테일형",
            "title": f"{loc.split()[0]} {site} 실제 마감 자재 스펙 공개"[:40],
            "hook_3sec": f"사진으로만 보던 마감, {site} 현장에서 실제로 어떤 자재를 썼는지 바로 보여드립니다.",
            "body_outline": [
                "0~3초: 완성 공간 풀샷 + 자재 질감 클로즈업",
                "4~18초: 도배·필름·가구·욕실 마감 디테일 3포인트 비교",
                "19~28초: 1층 건자재 매장·2층 쇼룸 실물 확인 방법 안내",
            ],
            "cta": cta_line,
        },
        {
            "angle": "실수요자 체크리스트형",
            "title": f"{site} 인테리어 전 꼭 확인해야 할 3가지"[:40],
            "hook_3sec": f"{loc} 인테리어 준비 중이시라면, {site} 현장 기준 딱 3가지만 먼저 체크하세요.",
            "body_outline": [
                "0~3초: 시공 전 체크포인트 질문 자막으로 이탈 방지",
                "4~18초: 현장 동선·수납·단열/방수 핵심 공정 설명",
                "19~28초: 홈페이지 실사례 링크 + 무료 실측 문의 유도",
            ],
            "cta": cta_line,
        },
    ]
    base_tags = ["부산인테리어", "우진토탈하우징", "인실반", loc.split()[0] + "인테리어", "아파트리모델링"]
    return {
        "siteSummary": f"{site} ({loc} · {area or '실준공 사례'}) — {summary[:90]}",
        "options": options,
        "conversionFooter": footer,
        "hashtags": list(dict.fromkeys([t.replace(" ", "") for t in base_tags]))[:5],
    }


def generate_hooks_for_project(
    *,
    project_slug: str,
    platform: str = "both",
    engine: str = "auto",
    client_factory: Optional[Callable[[str], Any]] = None,
) -> Dict[str, Any]:
    rules = load_quality_rules()
    nap = rules.get("nap", {})
    yt_cfg = rules.get("youtube", {})
    project = _find_project_by_slug(project_slug)
    if not project:
        raise ValueError(f"홈페이지 시공 사례에서 '{project_slug}' 현장을 찾을 수 없습니다.")

    # Stage 1 local structured context
    stage1_context = {
        "slug": project.get("slug"),
        "siteName": project.get("siteName"),
        "title": project.get("title"),
        "location": project.get("location"),
        "area": project.get("area"),
        "category": project.get("category"),
        "completedDate": project.get("completedDate"),
        "summary": project.get("summary"),
        "homepageUrl": project.get("homepageUrl"),
        "platform": platform,
    }

    system_instruction = (
        "당신은 부산·경남·울산 인테리어 시공 전문 기업 '우진토탈하우징(@인실반 / @woojin_totalhousing)'의 숏폼 콘텐츠 기획 디렉터입니다.\n"
        "규칙:\n"
        "1) 전달된 실제 시공 사례 사실만 근거로 작성하고, 없는 가격·자재·면적을 지어내지 마세요.\n"
        "2) 부산·경남·울산 실수요자가 3초 안에 멈추도록 구체적인 공간·고민·자재 포인트를 제시하세요.\n"
        "3) 우진 7대 표준 표기(팬트리, 힘펠 휴젠뜨, 깜포르테, 실링팬, 아메리칸스탠다드, LX하우시스, 현대L&C)를 반드시 준수하고 구 '동래점'은 절대 쓰지 마세요.\n"
        "4) 해시태그는 반드시 5개 이내로 작성하고, 전환 CTA에는 051-311-0141 · 사상구 강변대로 570 쇼룸 · 공식 홈페이지 링크를 포함하세요."
    )
    prompt_text = json.dumps(
        {
            "task": "이 실제 시공 사례로 유튜브 쇼츠/인스타 릴스 후킹 제목 3안 + 초반 3초 대본 + 중반 전개 + 전환 CTA를 생성해 주세요.",
            "project": stage1_context,
            "officialNap": nap,
            "requiredYoutubeFooter": yt_cfg.get("conversionFooterBlock", ""),
        },
        ensure_ascii=False,
        indent=2,
    )

    parsed, routing = call_multi_ai_structured(
        task="hooks",
        system_instruction=system_instruction,
        prompt_text=prompt_text,
        schema_cls=HooksAIResponse,
        requested_engine=engine,
        gemini_client_factory=client_factory,
    )
    model_name = routing["used_model"] if parsed is not None else resolve_gemini_model()
    err = routing["fallback_reason"]

    if parsed is not None:
        cleaned_opts = []
        for opt in parsed.options[:3]:
            c_title, _ = _enforce_woojin_post_clean(opt.title, rules)
            c_hook, _ = _enforce_woojin_post_clean(opt.hook_3sec, rules)
            c_cta, _ = _enforce_woojin_post_clean(opt.cta, rules)
            c_outline = [_enforce_woojin_post_clean(x, rules)[0] for x in opt.body_outline]
            cleaned_opts.append({
                "angle": opt.angle,
                "title": c_title,
                "hook_3sec": c_hook,
                "body_outline": c_outline,
                "cta": c_cta,
            })
        c_footer, _ = _enforce_woojin_post_clean(parsed.conversion_footer, rules)
        tags = [t.strip().lstrip("#") for t in parsed.hashtags if t and t.strip()][:5]
        return {
            "ok": True,
            "mode": "gemini_hybrid",
            "aiUsed": True,
            "model": model_name,
            **routing,
            "project": stage1_context,
            "result": {
                "siteSummary": _enforce_woojin_post_clean(parsed.site_summary, rules)[0],
                "options": cleaned_opts,
                "conversionFooter": c_footer,
                "hashtags": tags,
            },
            "notice": f"{routing['used_engine'].upper()} 하이브리드({model_name}) 쇼츠·릴스 3안 생성 완료.",
        }

    fallback = _local_hooks_fallback(project, rules)
    is_missing_key = "활성화된 외부 AI API 키 없음" in err or err == "GEMINI_API_KEY_NOT_CONFIGURED"
    return {
        "ok": True,
        "mode": "local_fallback",
        "aiUsed": False,
        "model": model_name,
        **routing,
        "project": stage1_context,
        "result": fallback,
        "notice": (
            "외부 AI API 키 미설정 상태여서 현장 데이터 기반 로컬 3안 템플릿을 생성했습니다."
            if is_missing_key
            else f"외부 AI 일시 호출 실패({err})로 로컬 3안 템플릿을 반환했습니다."
        ),
    }


# ---------------------------------------------------------------------------
# Feature 3: AI Search (GEO) Answer-First 3-Line Summary & FAQ (`POST /api/ai/geo-brief`)
# ---------------------------------------------------------------------------
def _local_geo_brief_fallback(
    *,
    topic: str,
    project: Optional[Dict[str, Any]],
    raw_facts: str,
    rules: Dict[str, Any],
) -> Dict[str, Any]:
    nap = rules.get("nap", {})
    title_label = (project.get("siteName") if project else "") or topic or "부산·경남 인테리어 시공"
    loc = (project.get("location") if project else "") or "부산·경남·울산"
    area = (project.get("area") if project else "") or "주거·상업·관공서 맞춤"
    summary_src = (project.get("summary") if project else "") or raw_facts.strip() or f"{loc} 지역 맞춤 설계·직영 시공 사례입니다."
    summary_clean, _ = _enforce_woojin_post_clean(summary_src, rules)

    lines = [
        f"우진토탈하우징(우진인테리어디자인)은 {loc} 지역 '{title_label}'({area}) 맞춤 설계·직영 시공을 수행합니다.",
        f"핵심 특징: {summary_clean[:110]}",
        f"부산 사상구 강변대로 570, D동 7호(1층 현대L&C 보닥필름 경남 총판 매장 · 2층 인테리어 쇼룸)에서 실물 자재 상담 및 방문 실측(051-311-0141)이 가능합니다.",
    ]
    fact_bullets = [
        f"시공 업체: {nap.get('companyName', '우진토탈하우징')} ({nap.get('subName', '우진인테리어디자인')})",
        f"대상 현장/주제: {title_label} ({loc} · {area})",
        f"공식 위치: {nap.get('addressFull', '부산광역시 사상구 강변대로 570, D동 7호 (엄궁동, 부산건축자재판매단지)')}",
        f"대표전화 / 영업시간: {nap.get('phone', '051-311-0141')} · {nap.get('hoursSummary', '평일 08:30 ~ 18:00 / 토요일 08:30 ~ 16:00 / 일요일 휴무')}",
        "핵심 자격: 중소벤처기업부 여성기업확인서(공공기관 수의계약 대응) · 현대L&C 보닥필름 경남 총판",
    ]
    faqs = [
        {
            "question": f"{title_label} 상담과 방문 실측은 어떻게 진행되나요?",
            "answer": f"대표전화({nap.get('phone', '051-311-0141')}) 또는 공식 홈페이지({nap.get('siteUrl', 'https://woojin-total-housing.pages.dev')})에서 예약하시면 현장 방문 실측 후 공정별 상세 견적을 안내해 드립니다.",
        },
        {
            "question": "시공에 쓰이는 보닥필름·타일·마루 자재를 미리 눈으로 볼 수 있나요?",
            "answer": f"네, {nap.get('addressShort', '부산 사상구 강변대로 570, D동 7호')} 1층 건자재 도소매 매장과 2층 상담 쇼룸에서 현대L&C 보닥필름·현대리바트·LX하우시스 실물 샘플을 직접 비교할 수 있습니다.",
        },
        {
            "question": "부산 외 경남·울산 지역이나 부분 시공도 가능한가요?",
            "answer": "부산 전 지역은 물론 창원·김해·양산·울산까지 직영 시공하며, 전체 올수리뿐 아니라 욕실·주방·인테리어 필름·맞춤가구 부분 시공도 현장 조건에 맞춰 진행합니다.",
        },
    ]
    md = (
        f"## 핵심 요약 (Answer-First)\n"
        + "\n".join(f"- {ln}" for ln in lines)
        + "\n\n## 검증 팩트 (GEO Fact Block)\n"
        + "\n".join(f"- {fb}" for fb in fact_bullets)
        + "\n\n## 자주 묻는 질문 (FAQ)\n"
        + "\n".join(f"**Q. {f['question']}**\nA. {f['answer']}\n" for f in faqs)
    )
    return {
        "answerFirstSummary": lines,
        "factBullets": fact_bullets,
        "faqs": faqs,
        "citationMarkdown": md,
    }


def generate_geo_brief(
    *,
    project_slug: str = "",
    topic: str = "",
    raw_facts: str = "",
    engine: str = "auto",
    client_factory: Optional[Callable[[str], Any]] = None,
) -> Dict[str, Any]:
    rules = load_quality_rules()
    nap = rules.get("nap", {})
    project = _find_project_by_slug(project_slug) if (project_slug or "").strip() else None

    if not project and not (topic or "").strip() and not (raw_facts or "").strip():
        raise ValueError("현장(project_slug) 또는 주제(topic)를 1개 이상 입력해 주세요.")

    stage1_facts = {
        "topic": (topic or "").strip(),
        "project": {
            "slug": project.get("slug"),
            "siteName": project.get("siteName"),
            "location": project.get("location"),
            "area": project.get("area"),
            "category": project.get("category"),
            "summary": project.get("summary"),
            "homepageUrl": project.get("homepageUrl"),
        } if project else None,
        "rawFacts": _enforce_woojin_post_clean(raw_facts or "", rules)[0],
        "officialNap": nap,
    }

    system_instruction = (
        "당신은 AI 검색 최적화(GEO 2.0) 전문 아키텍트입니다. Perplexity, ChatGPT Search, Gemini, Claude, 네이버 AI 브리핑이 "
        "그대로 인용(Citation)할 수 있는 정확하고 간결한 Answer-First 3줄 요약과 FAQ를 작성하세요.\n"
        "절대 규칙:\n"
        "1) 전달된 공식 NAP 및 현장 사실만 사용하고 없는 가격·인증·수치를 지어내지 마세요.\n"
        "2) 우진 7대 표준 표기(팬트리, 힘펠 휴젠뜨, 깜포르테, 실링팬, 아메리칸스탠다드, LX하우시스, 현대L&C)를 지키고 구 '동래점'은 절대 쓰지 마세요.\n"
        "3) 홍보성 수식어를 배제하고 팩트 중심의 완결된 한국어 문장으로 작성하세요."
    )
    prompt_text = json.dumps(
        {
            "task": "AI 검색 엔진 인용용 Answer-First 3줄 요약, 검증 팩트 목록, FAQ 3~4개, 마크다운 블록을 생성해 주세요.",
            "input": stage1_facts,
        },
        ensure_ascii=False,
        indent=2,
    )

    parsed, routing = call_multi_ai_structured(
        task="geo_brief",
        system_instruction=system_instruction,
        prompt_text=prompt_text,
        schema_cls=GeoBriefAIResponse,
        requested_engine=engine,
        gemini_client_factory=client_factory,
    )
    model_name = routing["used_model"] if parsed is not None else resolve_gemini_model()
    err = routing["fallback_reason"]

    if parsed is not None:
        c_lines = [_enforce_woojin_post_clean(x, rules)[0] for x in parsed.answer_first_summary[:3]]
        c_bullets = [_enforce_woojin_post_clean(x, rules)[0] for x in parsed.fact_bullets]
        c_faqs = [
            {
                "question": _enforce_woojin_post_clean(f.question, rules)[0],
                "answer": _enforce_woojin_post_clean(f.answer, rules)[0],
            }
            for f in parsed.faqs
        ]
        c_md, _ = _enforce_woojin_post_clean(parsed.citation_markdown, rules)
        return {
            "ok": True,
            "mode": "gemini_hybrid",
            "aiUsed": True,
            "model": model_name,
            **routing,
            "stage1Facts": stage1_facts,
            "result": {
                "answerFirstSummary": c_lines,
                "factBullets": c_bullets,
                "faqs": c_faqs,
                "citationMarkdown": c_md,
            },
            "notice": f"{routing['used_engine'].upper()} 하이브리드({model_name}) AI 검색 인용 팩트 블록 생성 완료.",
        }

    fallback = _local_geo_brief_fallback(
        topic=topic,
        project=project,
        raw_facts=raw_facts,
        rules=rules,
    )
    is_missing_key = "활성화된 외부 AI API 키 없음" in err or err == "GEMINI_API_KEY_NOT_CONFIGURED"
    return {
        "ok": True,
        "mode": "local_fallback",
        "aiUsed": False,
        "model": model_name,
        **routing,
        "stage1Facts": stage1_facts,
        "result": fallback,
        "notice": (
            "외부 AI API 키 미설정 상태여서 공식 NAP·현장 스펙 기반 로컬 Answer-First 팩트 블록을 생성했습니다."
            if is_missing_key
            else f"외부 AI 일시 호출 실패({err})로 로컬 Answer-First 팩트 블록을 반환했습니다."
        ),
    }
