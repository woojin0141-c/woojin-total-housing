r"""
우진토탈하우징(@인실반) 원클릭 숏츠 제작 스튜디오 (Web GUI + SNS Safety Rules v2026.12 준수)
================================================================================================
실행 방법:
  shorts-pipeline\쇼츠_스튜디오_실행.bat
  또는:
  shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\shorts_studio_app.py

기능:
  1. 소재/포맷 선택 (1~9번 + 자재 룩북 = 총 10종, 채널 적합도 자동 안내)
  2. 목소리 + 목소리 감정/말투 선택 (Gemini 3.8 Kore/Charon/Aoede, 대표님 ceo_main, 인실반 시그니처 + 7대 감정 톤)
  3. 콘텐츠 소스 선택 (실제 39개 우진 현장 포트폴리오 / 히로움 블로그 공감 주제·URL / 3D 시공 단면 주제)
  4. 영상 엔진 + 영상 속도/호흡 템포(0.90x~1.22x) + 안전 업로드 방식 선택
  5. SNS Automation Safety Rules (v2026.12) 실시간 상태 카드 (공식 API 전용 · 비공개 6~24h 예약 · ±7~23분 지터 ·
     새벽 01~05시 차단 · 인스타 +2~4h 교차 시차 · 해시태그 ≤5개 · Circuit Breaker 실시간 표시)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import random
import re
import subprocess
import sys
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from sns_safety_guard import (
    DEFAULT_STATE_PATH,
    KST,
    YT_VIDEOS_INSERT_DAILY_BUCKET,
    compute_safe_instagram_cross_time,
    compute_safe_youtube_publish_at,
    load_safety_state,
)

PROJECTS_MD_DIR = REPO_ROOT / "src" / "content" / "projects"
PUBLIC_IMG_DIR = REPO_ROOT / "public" / "images" / "projects"
JOBS_DIR = HERE / "output" / "_studio_jobs"
JOBS_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Catalog Data (10 Formats + Voices + Emotions + Paces + Engines + Topics)
# ---------------------------------------------------------------------------
FORMATS_CATALOG: list[dict[str, Any]] = [
    {
        "num": "1번",
        "id": "insilvan_vlog",
        "name": "인실반 브이로그",
        "badge": "유튜브 + 인스타",
        "ig_ok": True,
        "duration": "30~40초",
        "default_voice": "qwen:insil_van_sig",
        "default_emotion": "bright_vlog",
        "default_pace": "snappy",
        "default_engine": "site_zero_jitter",
        "default_source": "site",
        "autopilot_supported": True,
        "summary": "친근한 손글씨 자막 + 핑거스냅 반전 + @insil_van 오리지널 감성 릴스",
        "best_for": "인스타 메인 릴스, 구독자 친밀도 상승",
    },
    {
        "num": "2번",
        "id": "magazine_editorial",
        "name": "매거진 쇼룸 브리핑",
        "badge": "유튜브 / 홈페이지",
        "ig_ok": False,
        "duration": "40~55초",
        "default_voice": "gemini:Charon",
        "default_emotion": "calm_expert",
        "default_pace": "standard",
        "default_engine": "site_zero_jitter",
        "default_source": "site",
        "autopilot_supported": False,
        "summary": "차분한 건축 매거진 자막 + 컷별 자재 스펙 필 + 따뜻한 재즈 BGM",
        "best_for": "홈페이지 임베드, 고객 상담 자재 설명",
    },
    {
        "num": "3번",
        "id": "viral_story_letterbox",
        "name": "썰·레터박스 쇼츠",
        "badge": "유튜브 전용",
        "ig_ok": False,
        "duration": "22~30초",
        "default_voice": "qwen:ceo_main",
        "default_emotion": "punchy_hook",
        "default_pace": "snappy",
        "default_engine": "site_zero_jitter",
        "default_source": "site",
        "autopilot_supported": True,
        "summary": "상하 블랙 여백 + 상단 대형 2줄 헤드라인 + 댓글 토론 유도형 105만 벤치마크",
        "best_for": "조회수·댓글 폭발, 구축 리모델링 현실 썰",
    },
    {
        "num": "4번",
        "id": "fast_list_tips",
        "name": "초고속 꿀템 리스트",
        "badge": "유튜브 전용",
        "ig_ok": False,
        "duration": "25~35초",
        "default_voice": "gemini:Kore",
        "default_emotion": "bright_vlog",
        "default_pace": "turbo",
        "default_engine": "site_zero_jitter",
        "default_source": "site",
        "autopilot_supported": True,
        "summary": "1.2초 빠른 템포 + 파스텔 번호 배지 + 저장률 폭발 체크리스트",
        "best_for": "욕실/주방 추천 자재 TOP 5, 인테리어 꿀팁",
    },
    {
        "num": "5번",
        "id": "luxury_hometour",
        "name": "무자막 하이엔드 홈투어",
        "badge": "유튜브 + 인스타",
        "ig_ok": True,
        "duration": "24~28초",
        "default_voice": "none:bgm",
        "default_emotion": "luxury_architect",
        "default_pace": "slow_luxury",
        "default_engine": "site_zero_jitter",
        "default_source": "site",
        "autopilot_supported": True,
        "summary": "자막·목소리 0% + 느린 호텔 라운지 롱테이크 + 감성 피아노 BGM",
        "best_for": "30~50평대 프리미엄 완공작, 고급 브랜드 신뢰",
    },
    {
        "num": "6번",
        "id": "before_after_detail_loop",
        "name": "15초 비포애프터 루프",
        "badge": "유튜브 + 인스타",
        "ig_ok": True,
        "duration": "15~18초",
        "default_voice": "none:bgm",
        "default_emotion": "auto",
        "default_pace": "snappy",
        "default_engine": "nano_ai_hybrid",
        "default_source": "site",
        "autopilot_supported": False,
        "summary": "무음성 BEFORE→AFTER 초단편 반전 반복 (완시청률 150%+ 글로벌 포맷)",
        "best_for": "시공 전/후 극적 대비, 인스타 감성 피드",
    },
    {
        "num": "7번",
        "id": "kinetic_whip_cinema",
        "name": "키네틱 휩팬 시네마",
        "badge": "유튜브 전용",
        "ig_ok": False,
        "duration": "22~26초",
        "default_voice": "gemini:Kore",
        "default_emotion": "punchy_hook",
        "default_pace": "snappy",
        "default_engine": "site_zero_jitter",
        "default_source": "site",
        "autopilot_supported": True,
        "summary": "124BPM 스피드램프 모션블러 휩팬 + 0초 3컷 플래시 몽타주 (박스 0%)",
        "best_for": "사진만으로 역동적인 영상감 구현",
    },
    {
        "num": "8번 ★NEW",
        "id": "hiroom_empathy_story",
        "name": "히로움형 소비자 공감 스토리",
        "badge": "유튜브 최적화",
        "ig_ok": False,
        "duration": "32~45초",
        "default_voice": "gemini:Kore",
        "default_emotion": "empathy_advice",
        "default_pace": "standard",
        "default_engine": "nano_ai_hybrid",
        "default_source": "hiroom",
        "autopilot_supported": True,
        "summary": "히로움 집 구조 — 소비자 후회·문제 제기 → 충격 반전 → 3단계 체크리스트 → 해법",
        "best_for": "고객 공감·저장·구독 전환, 블로그 글 영상화",
    },
    {
        "num": "9번 ★표준",
        "id": "formatB_3d_hybrid",
        "name": "3D 시공 단면 하이브리드",
        "badge": "유튜브 + 인스타",
        "ig_ok": True,
        "duration": "24초 (12초×2)",
        "default_voice": "gemini:Charon",
        "default_emotion": "luxury_architect",
        "default_pace": "standard",
        "default_engine": "blender_omni_hybrid",
        "default_source": "detail3d",
        "autopilot_supported": False,
        "summary": "Blender 5.3.1 OPTIX 3D 물리 뼈대 + Gemini Omni V2V 초실사 + 물리 ASMR (3대 조건 잠금)",
        "best_for": "하이엔드 시공 기술력 각인 (마이너스 걸레받이·히든도어·커튼박스)",
    },
    {
        "num": "10번 ★NEW",
        "id": "volka_15s_3d_asmr",
        "name": "Volka형 15초 원테이크 3D ASMR",
        "badge": "유튜브 + 인스타",
        "ig_ok": True,
        "duration": "15~18초",
        "default_voice": "none:bgm",
        "default_emotion": "luxury_architect",
        "default_pace": "snappy",
        "default_engine": "blender_omni_hybrid",
        "default_source": "detail3d",
        "autopilot_supported": False,
        "summary": "206만뷰 벤치마크 — 무나레이션·자막 0줄 + 물리 시공 SFX → 점등 순간 비트드롭 & 초고급 거실 원테이크 줌아웃",
        "best_for": "글로벌 알고리즘 폭발, 인스타·유튜브 하이엔드 라인조명/히든디테일",
    },
    {
        "num": "11번 ★NEW",
        "id": "blueprint_3d_loop",
        "name": "3D 시공 원리 인포그래픽 + 무한루프",
        "badge": "유튜브 + 인스타",
        "ig_ok": True,
        "duration": "24~28초",
        "default_voice": "gemini:Charon",
        "default_emotion": "calm_expert",
        "default_pace": "standard",
        "default_engine": "blender_cycles_only",
        "default_source": "detail3d",
        "autopilot_supported": False,
        "summary": "Engineering Shortcuts 벤치마크 — 순수 Blender 3D(비용 0원) + 2D 컬러 지시선/각도기 + 끝말잇기 무한루프 대본",
        "best_for": "렌더 왜곡 0% 시공 원리 교육(9mm 문선·졸리컷·리턴마감), 완시청률 150%+",
    },
    {
        "num": "12번 ★NEW",
        "id": "safehomes_checklist_60s",
        "name": "세이프홈즈형 60초 하자경고 + 체크카드",
        "badge": "유튜브 최적화",
        "ig_ok": False,
        "duration": "55~65초",
        "default_voice": "qwen:ceo_main",
        "default_emotion": "calm_expert",
        "default_pace": "standard",
        "default_engine": "nano_ai_hybrid",
        "default_source": "hiroom",
        "autopilot_supported": False,
        "summary": "세이프홈즈TV 벤치마크 — 상단 대형 2줄 고정 + AI 하자 현실재연(누수·결로) + BGM 최소 팩트 브리핑 + 엔딩 5줄 체크카드",
        "best_for": "구축 리모델링 실수요자 저장·친구 공유·상담 문의 전환 최강",
    },
    {
        "num": "13번 ★NEW",
        "id": "ssul_fast_insider",
        "name": "썰스데이형 40초 초고속 음슴체 업계비밀",
        "badge": "유튜브 전용",
        "ig_ok": False,
        "duration": "35~42초",
        "default_voice": "gemini:Charon",
        "default_emotion": "punchy_hook",
        "default_pace": "turbo",
        "default_engine": "nano_ai_hybrid",
        "default_source": "hiroom",
        "autopilot_supported": False,
        "summary": "썰스데이 11만뷰 벤치마크 — 1.4초/컷 폭풍 전환 + 중앙 검정박스 3~7자 초단문 + 직설 음슴체(~임) + 찬반 댓글전 유도",
        "best_for": "유튜브 쇼츠 조회수·댓글 폭발('업자가 자기집엔 안 하는 거' 시리즈)",
    },
    {
        "num": "보너스",
        "id": "material_lookbook",
        "name": "12초 자재 모음 룩북",
        "badge": "유튜브 전용",
        "ig_ok": False,
        "duration": "12~14초",
        "default_voice": "none:bgm",
        "default_emotion": "auto",
        "default_pace": "turbo",
        "default_engine": "site_zero_jitter",
        "default_source": "site",
        "autopilot_supported": True,
        "summary": "캡처 준비! 1초마다 자재 스펙 카드가 어반 재즈 비트에 맞춰 빠르게 전환",
        "best_for": "초단편 반복 재생, 자재 캡처 저장률 확보",
    },
]

VOICES_CATALOG: list[dict[str, str]] = [
    {"id": "gemini:Kore", "name": "Gemini 3.8 여성 실장 (Kore · B안)", "tag": "추천 · 또렷·공감형", "engine": "gemini", "voice": "Kore"},
    {"id": "gemini:Charon", "name": "Gemini 3.8 건축가 남성 (Charon · 3D 표준)", "tag": "추천 · 신뢰·3D 전문", "engine": "gemini", "voice": "Charon"},
    {"id": "qwen:ceo_main", "name": "대표님 실제 목소리 (ceo_main · C-1안)", "tag": "로컬 GPU · 진정성 100%", "engine": "qwen", "voice": "ceo_main"},
    {"id": "qwen:insil_van_sig", "name": "인실반 시그니처 (insil_van_sig)", "tag": "1번 브이로그 오리지널", "engine": "qwen", "voice": "insil_van_sig"},
    {"id": "gemini:Aoede", "name": "Gemini 3.8 친근한 여성 (Aoede)", "tag": "부드러운 브이로그", "engine": "gemini", "voice": "Aoede"},
    {"id": "qwen:sister_songseokri", "name": "송석리 직원 목소리 (sister_songseokri)", "tag": "로컬 GPU · 밝은 여성", "engine": "qwen", "voice": "sister_songseokri"},
    {"id": "none:bgm", "name": "무음성 (전용 BGM / 물리 ASMR 전용)", "tag": "5·6번·룩북용", "engine": "none", "voice": ""},
]

EMOTIONS_CATALOG: list[dict[str, str]] = [
    {"id": "auto", "name": "🎯 포맷 맞춤 자동 감정", "desc": "선택한 스타일의 기본 최적 감정 톤 자동 적용"},
    {"id": "calm_expert", "name": "🏛️ 차분·신뢰 전문가", "desc": "또렷한 발음과 안정적인 전문가 브리핑 톤"},
    {"id": "bright_vlog", "name": "✨ 밝고 통통 브이로그", "desc": "활기차고 친근하게 말을 거는 인실반 감성"},
    {"id": "empathy_advice", "name": "💬 현실 조언·소비자 공감", "desc": "후회 포인트에 공감하며 실전 해법을 전하는 히로움 톤"},
    {"id": "punchy_hook", "name": "🔥 강렬·호기심 훅 (썰)", "desc": "숫자·반전 포인트를 힘 있게 강조해 이탈 방지"},
    {"id": "luxury_architect", "name": "🖤 럭셔리·절제 건축가", "desc": "과장 없이 묵직하고 세련된 하이엔드 3D 해설 톤"},
    {"id": "warm_family", "name": "🤍 따뜻·안심 상담 톤", "desc": "부모님 집·가족 리모델링에 어울리는 다정한 신뢰감"},
]

PACES_CATALOG: list[dict[str, str]] = [
    {"id": "slow_luxury", "name": "🐢 느리고 고급스럽게 (0.90×)", "desc": "여유로운 롱테이크·프리미엄 공간 감상·차분한 3D"},
    {"id": "standard", "name": "⚖️ 표준 안정 템포 (1.00×)", "desc": "가장 듣기 편한 균형 잡힌 기본 쇼츠 호흡"},
    {"id": "snappy", "name": "⚡ 빠르고 경쾌하게 (1.12×)", "desc": "시청 이탈률을 줄이는 속도감 있는 쇼츠·릴스 호흡"},
    {"id": "turbo", "name": "🚀 초고속 숏폼 호흡 (1.22×)", "desc": "속사포 리스트·체크리스트·짧은 반전 극대화"},
]

ENGINES_CATALOG: list[dict[str, str]] = [
    {"id": "blender_omni_hybrid", "name": "Blender 3D 물리 뼈대 + Gemini Omni V2V 초실사 (공식 표준)", "cost": "최고 퀄리티 · 5대 무결함 법칙 적용"},
    {"id": "blender_cycles_only", "name": "Blender 5.3.1 순수 Cycles OPTIX 3D (로컬 GPU)", "cost": "API 비용 0원 · 수학적 정밀"},
    {"id": "nano_ai_hybrid", "name": "우리 현장 사진 + 나노바나나 AI 비교 컷 하이브리드", "cost": "히로움형·비포애프터 최적"},
    {"id": "site_zero_jitter", "name": "현장 실사 초고화질 무흔들림 (2× SSAA Bicubic + -bf 0)", "cost": "비용 0원 · 2분 고속 자동생산"},
]

HIROOM_TOPICS: list[dict[str, str]] = [
    {"id": "film_600", "title": "[제작완료] 필름 600만 원 썼는데 문 열면 10년 전 우리 집?!", "angle": "필름 견적 시 문틀 안쪽·샷시 외부·하지 작업 누락 함정 3가지"},
    {"id": "bathroom_regret", "title": "욕실 리모델링 500만 원 쓰고 6개월 만에 후회하는 3가지", "angle": "구배(물고임)·줄눈 오염·젠다이 실리콘 곰팡이 사전 체크법"},
    {"id": "kitchen_gap", "title": "리바트 주방 넣었는데 냉장고장 틈새·걸레받이 망하는 이유", "angle": "가전 실측 오차·도어 간섭·AS 정품 보증 확인 체크리스트"},
    {"id": "sash_draft", "title": "창호 천만 원 넘게 바꿨는데 겨울에 외풍 들어오는 집 특징", "angle": "우레탄폼 충진·실리콘 외부 코킹·터닝도어 기밀 가스켓 체크"},
    {"id": "molding_crack", "title": "무몰딩 인테리어 예쁘다고 했다가 1년 만에 크랙 터지는 이유", "angle": "석고 2P·메쉬테이프·올퍼티 생략 시 벌어지는 하자 비교"},
    {"id": "floor_creak", "title": "강마루 새로 깔았는데 걸을 때마다 삐걱거리는 진짜 원인", "angle": "바닥 샌딩·수평몰탈 미시공 및 걸레받이 실리콘 벌어짐"},
]

DETAIL_3D_TOPICS: list[dict[str, str]] = [
    {"id": "ep01_shadowgap", "title": "[EP.01 완료] 매립형 마이너스 걸레받이 + 히든 3000K 간접 LED", "status": "업로드 완료"},
    {"id": "ep02_hiddendoor", "title": "[EP.02 완료] 히든도어 매립 알루미늄 프레임 + 메쉬테이프 + 3D 경첩", "status": "업로드 완료"},
    {"id": "ep03_curtainbox_led", "title": "[EP.03 추천] 무몰딩 천장 커튼박스 매립 라인 LED + 알루미늄 방열 채널", "status": "신규 제작 가능"},
    {"id": "ep04_9mm_jamb", "title": "[EP.04 추천] 9mm 슬림 문선 + 무걸레받이 직각 조인 디테일 단면", "status": "신규 제작 가능"},
    {"id": "ep05_jollycut_niche", "title": "[EP.05 추천] 욕실 45도 졸리컷 타일 코너 + 방수 매립 샴푸 선반 + 간접등", "status": "신규 제작 가능"},
    {"id": "ep06_concealed_faucet", "title": "[EP.06 추천] 벽체 매립 수전 바디 시공 + 2중 방수 + 600각 포세린 마감", "status": "신규 제작 가능"},
]


def scan_projects() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    if not PROJECTS_MD_DIR.exists():
        return items
    for md in sorted(PROJECTS_MD_DIR.glob("*.md")):
        txt = md.read_text(encoding="utf-8", errors="replace")
        m = re.match(r"^---\s*\n(.*?)\n---", txt, re.S)
        fm = m.group(1) if m else ""

        def _val(key: str) -> str:
            mm = re.search(rf"^{key}:\s*['\"]?(.+?)['\"]?\s*$", fm, re.M)
            return mm.group(1).strip() if mm else ""

        slug = md.stem
        img_dir = PUBLIC_IMG_DIR / slug
        n_imgs = len([p for p in img_dir.iterdir() if p.suffix.lower() in (".webp", ".jpg", ".png")]) if img_dir.exists() else 0
        items.append({
            "slug": slug,
            "title": _val("title") or slug,
            "location": _val("location"),
            "area": _val("area"),
            "completedDate": _val("completedDate"),
            "photo_count": n_imgs,
        })
    items.sort(key=lambda x: (x["completedDate"], x["photo_count"]), reverse=True)
    return items


def build_safety_snapshot() -> dict[str, Any]:
    """Live SNS Automation Safety Rules v2026.12 status from canonical sns_safety_guard."""
    st = load_safety_state(DEFAULT_STATE_PATH)
    now_kst = dt.datetime.now(KST)
    yt_next = compute_safe_youtube_publish_at(slot_index=0, now_kst=now_kst)
    ig_next = compute_safe_instagram_cross_time(yt_next)
    yt = st.get("youtube", {})
    ig = st.get("instagram", {})
    ready = ig.get("account_ready") or {}
    ig_ready_ok = bool(ready.get("professional_account") and ready.get("two_fa_enabled") and int(ready.get("manual_warmup_days", 0)) >= 14)
    return {
        "version": "v2026.12",
        "policy_mode": "공식 API 전용 (YouTube Data API v3 · Instagram Graph API) / 브라우저 RPA 영구 차단",
        "youtube": {
            "status": yt.get("status", "active"),
            "pause_reason": yt.get("pause_reason", ""),
            "maturity": yt.get("channel_maturity", "stable"),
            "pt_inserts": int(yt.get("pt_videos_insert_count", 0)),
            "pt_insert_cap": YT_VIDEOS_INSERT_DAILY_BUCKET,
            "pt_units": int(yt.get("pt_units_used", 0)),
            "next_safe_publish_kst": yt_next.strftime("%Y-%m-%d %H:%M KST"),
        },
        "instagram": {
            "status": ig.get("status", "active"),
            "pause_reason": ig.get("pause_reason", ""),
            "account_ready_ok": ig_ready_ok,
            "warmup_days": int(ready.get("manual_warmup_days", 0)),
            "next_cross_publish_kst": ig_next.strftime("%Y-%m-%d %H:%M KST"),
            "max_hashtags": 5,
        },
    }


# ---------------------------------------------------------------------------
# Background Job Runner (100% SNS Automation Safety Rules v2026.12 Compliant!)
# ---------------------------------------------------------------------------
JOBS_LOCK = threading.Lock()
ACTIVE_JOBS: dict[str, dict[str, Any]] = {}


def preview_random_pack(count: int = 3, rng: random.Random | None = None) -> list[dict[str, Any]]:
    """
    숏츠 제작 스튜디오 랜덤 3편 조합 미리보기:
    - 스튜디오 자동 생산 가능 7대 포맷 중 서로 다른 3개 포맷 랜덤 선택
    - 실제 포트폴리오 현장 중 서로 다른 3개 현장 랜덤 선택
    """
    r = rng or random.SystemRandom()
    auto_fmts = [f for f in FORMATS_CATALOG if f.get("autopilot_supported")]
    projects = [p for p in scan_projects() if p.get("photo_count", 0) >= 3] or scan_projects()
    n = max(1, min(count, len(auto_fmts), len(projects)))
    picked_fmts = r.sample(auto_fmts, n)
    picked_projs = r.sample(projects, n)
    voice_by_id = {v["id"]: v for v in VOICES_CATALOG}
    em_by_id = {e["id"]: e for e in EMOTIONS_CATALOG}
    pc_by_id = {p["id"]: p for p in PACES_CATALOG}
    pack: list[dict[str, Any]] = []
    for idx, (f, p) in enumerate(zip(picked_fmts, picked_projs), 1):
        v = voice_by_id.get(f["default_voice"], VOICES_CATALOG[0])
        em = em_by_id.get(f.get("default_emotion", "auto"), EMOTIONS_CATALOG[0])
        pc = pc_by_id.get(f.get("default_pace", "standard"), PACES_CATALOG[1])
        pack.append({
            "slot": idx,
            "format_id": f["id"],
            "format_num": f["num"],
            "format_name": f["name"],
            "badge": f["badge"],
            "site_slug": p["slug"],
            "site_title": p["title"],
            "site_location": p.get("location") or "부산",
            "site_area": p.get("area") or "",
            "voice_name": v["name"],
            "emotion_name": em["name"],
            "pace_name": pc["name"],
        })
    return pack


def start_random_batch_job(payload: dict[str, Any]) -> dict[str, Any]:
    """
    숏츠 제작 스튜디오에서 서로 다른 3개 현장 × 3개 포맷 랜덤 3편 일괄 자동 생산 실행.
    제1 최우선 규칙: SNS Automation Safety Rules v2026.12 (공식 API 전용 · RPA 영구 금지) 강제 적용.
    """
    job_id = dt.datetime.now().strftime("batch_%Y%m%d_%H%M%S")
    job_file = JOBS_DIR / f"{job_id}.json"
    count = max(1, min(3, int(payload.get("count", 3))))
    upload_mode = payload.get("upload_mode", "preview_only")

    cmd = [
        sys.executable,
        str(HERE / "daily_shorts_autopilot.py"),
        "--mode", "full",
        "--count", str(count),
        "--selection-mode", "studio_random",
        "--voice-engine", "auto",
    ]
    if upload_mode in ("youtube_safe_schedule", "youtube_then_ig_staggered"):
        cmd += ["--auto-upload", "--upload-engine", "api"]

    job_record: dict[str, Any] = {
        "job_id": job_id,
        "created_at": dt.datetime.now().isoformat(timespec="seconds"),
        "status": "running",
        "payload": payload,
        "command": " ".join(cmd),
        "logs": [
            "[#1 최우선 규칙] SNS Automation Safety Rules v2026.12 준수",
            f"[스튜디오 랜덤 {count}편 자동 생산 시작 (서로 다른 {count}개 현장 × {count}개 포맷)]",
            " ".join(cmd),
        ],
    }
    job_file.write_text(json.dumps(job_record, ensure_ascii=False, indent=2), encoding="utf-8")
    with JOBS_LOCK:
        ACTIVE_JOBS[job_id] = job_record

    def _worker() -> None:
        try:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                cwd=str(REPO_ROOT),
            )
            assert proc.stdout is not None
            for line in proc.stdout:
                with JOBS_LOCK:
                    ACTIVE_JOBS[job_id]["logs"].append(line.rstrip())
                    ACTIVE_JOBS[job_id]["logs"] = ACTIVE_JOBS[job_id]["logs"][-160:]
            rc = proc.wait()
            with JOBS_LOCK:
                ACTIVE_JOBS[job_id]["status"] = "done" if rc == 0 else "failed"
                ACTIVE_JOBS[job_id]["logs"].append(f"[랜덤 {count}편 생산 완료] exit_code={rc}")
                job_file.write_text(json.dumps(ACTIVE_JOBS[job_id], ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception as e:
            with JOBS_LOCK:
                ACTIVE_JOBS[job_id]["status"] = "failed"
                ACTIVE_JOBS[job_id]["logs"].append(f"[오류] {e}")

    threading.Thread(target=_worker, daemon=True).start()
    return job_record


def start_production_job(payload: dict[str, Any]) -> dict[str, Any]:
    job_id = dt.datetime.now().strftime("job_%Y%m%d_%H%M%S")
    job_file = JOBS_DIR / f"{job_id}.json"
    fmt_id = payload.get("format_id", "hiroom_empathy_story")
    voice_spec = payload.get("voice_id", "gemini:Kore")
    voice_emotion = payload.get("emotion_id", "auto")
    video_pace = payload.get("pace_id", "standard")
    source_mode = payload.get("source_mode", "site")
    site_slug = payload.get("site_slug", "")
    upload_mode = payload.get("upload_mode", "preview_only")

    job_record: dict[str, Any] = {
        "job_id": job_id,
        "created_at": dt.datetime.now().isoformat(timespec="seconds"),
        "status": "queued",
        "payload": payload,
        "logs": [],
        "command": "",
    }
    job_file.write_text(json.dumps(job_record, ensure_ascii=False, indent=2), encoding="utf-8")

    fmt_info = next((f for f in FORMATS_CATALOG if f["id"] == fmt_id), None)
    can_auto_run = bool(fmt_info and fmt_info.get("autopilot_supported") and source_mode == "site" and site_slug)

    if not can_auto_run:
        job_record["status"] = "ticket_saved"
        job_record["logs"].append(
            f"[작업 티켓 저장 완료] {job_file}\n"
            "※ 3D 신규 단면·히로움 블로그 신규 크롤링/AI 비교 컷·2번/6번 전용 빌드는\n"
            "오른쪽 [📋 안티 요청문 복사] 버튼을 눌러 채팅창에 붙여넣으시면\n"
            "SNS 안전 운영 규칙(v2026.12) + 속도/감정 설정 그대로 즉시 제작됩니다!"
        )
        job_file.write_text(json.dumps(job_record, ensure_ascii=False, indent=2), encoding="utf-8")
        with JOBS_LOCK:
            ACTIVE_JOBS[job_id] = job_record
        return job_record

    v_engine, _, v_name = voice_spec.partition(":")
    cmd = [
        sys.executable,
        str(HERE / "daily_shorts_autopilot.py"),
        "--mode", "full",
        "--count", "1",
        "--format", fmt_id,
        "--slug", site_slug,
        "--video-pace", video_pace,
        "--voice-emotion", voice_emotion,
    ]
    if v_engine == "gemini":
        cmd += ["--voice-engine", "gemini", "--gemini-voice", v_name or "Kore"]
    elif v_engine == "qwen":
        cmd += ["--voice-engine", "qwen", "--voice-profile", v_name or "ceo_main"]
    else:
        cmd += ["--voice-engine", "auto"]
    if upload_mode in ("youtube_safe_schedule", "youtube_then_ig_staggered"):
        # Strictly Official API ONLY (Rule v2026.12 Section 1: zero RPA!)
        cmd += ["--auto-upload", "--upload-engine", "api"]

    job_record["command"] = " ".join(cmd)
    job_record["status"] = "running"
    job_record["logs"].append(f"[SNS 안전 규칙 v2026.12 준수 자동 생산 시작]\n{' '.join(cmd)}")
    with JOBS_LOCK:
        ACTIVE_JOBS[job_id] = job_record

    def _worker() -> None:
        try:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                cwd=str(REPO_ROOT),
            )
            assert proc.stdout is not None
            for line in proc.stdout:
                with JOBS_LOCK:
                    ACTIVE_JOBS[job_id]["logs"].append(line.rstrip())
                    ACTIVE_JOBS[job_id]["logs"] = ACTIVE_JOBS[job_id]["logs"][-120:]
            rc = proc.wait()
            with JOBS_LOCK:
                ACTIVE_JOBS[job_id]["status"] = "done" if rc == 0 else "failed"
                ACTIVE_JOBS[job_id]["logs"].append(f"[완료] exit_code={rc}")
                job_file.write_text(json.dumps(ACTIVE_JOBS[job_id], ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception as e:
            with JOBS_LOCK:
                ACTIVE_JOBS[job_id]["status"] = "failed"
                ACTIVE_JOBS[job_id]["logs"].append(f"[오류] {e}")

    threading.Thread(target=_worker, daemon=True).start()
    return job_record


# ---------------------------------------------------------------------------
# Self-Contained Luxury Dark/Warm Studio Web UI (Zero External CDNs)
# ---------------------------------------------------------------------------
STUDIO_HTML = r"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>우진토탈하우징 숏츠 제작 스튜디오 (v2026.12 안전 운영 적용)</title>
<style>
  :root {
    --bg: #0f1115;
    --panel: #171a21;
    --card: #1e222c;
    --card-hover: #252a36;
    --border: #2c3240;
    --accent: #e59348;
    --accent-soft: rgba(229,147,72,.16);
    --green: #3ecf8e;
    --blue: #58a6ff;
    --red: #f87171;
    --text: #f3f4f6;
    --muted: #9aa3b2;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; font-family: "Malgun Gothic", "Pretendard", system-ui, sans-serif;
    background: var(--bg); color: var(--text); line-height: 1.5;
  }
  header {
    padding: 18px 26px; border-bottom: 1px solid var(--border);
    background: linear-gradient(135deg, #161922 0%, #1d1a17 100%);
    display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 12px;
  }
  header h1 { margin: 0; font-size: 20px; letter-spacing: -.3px; }
  header h1 span { color: var(--accent); }
  .pill {
    display: inline-block; padding: 4px 10px; border-radius: 999px;
    font-size: 12px; font-weight: 700; background: var(--accent-soft); color: var(--accent);
  }
  .pill.green { background: rgba(62,207,142,.15); color: var(--green); }
  .pill.blue { background: rgba(88,166,255,.15); color: var(--blue); }
  .pill.red { background: rgba(248,113,113,.16); color: var(--red); }
  .tabs { display: flex; gap: 8px; }
  .tab-btn {
    border: 1px solid var(--border); background: var(--card); color: var(--text);
    padding: 8px 16px; border-radius: 10px; cursor: pointer; font-weight: 700; font-size: 13px;
  }
  .tab-btn.active { background: var(--accent); color: #111; border-color: var(--accent); }

  main { max-width: 1460px; margin: 0 auto; padding: 20px 24px 48px; }
  .grid-main { display: grid; grid-template-columns: 1.48fr 1fr; gap: 22px; align-items: start; }
  @media (max-width: 1020px) { .grid-main { grid-template-columns: 1fr; } }

  .section {
    background: var(--panel); border: 1px solid var(--border); border-radius: 16px;
    padding: 18px 20px; margin-bottom: 18px;
  }
  .section-head {
    display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 8px; margin-bottom: 13px;
  }
  .step-num {
    display: inline-flex; align-items: center; justify-content: center;
    width: 26px; height: 26px; border-radius: 8px; background: var(--accent); color: #111;
    font-weight: 800; font-size: 13px; margin-right: 8px;
  }
  .section h2 { margin: 0; font-size: 16px; display: flex; align-items: center; }
  .subhead { font-size: 13px; font-weight: 800; color: var(--accent); margin: 16px 0 9px; }

  .card-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(225px, 1fr)); gap: 9px; }
  .card-grid.compact { grid-template-columns: repeat(auto-fill, minmax(195px, 1fr)); }
  .card {
    background: var(--card); border: 1.5px solid var(--border); border-radius: 12px;
    padding: 11px 13px; cursor: pointer; transition: .15s ease;
  }
  .card:hover { background: var(--card-hover); border-color: #465066; }
  .card.selected { border-color: var(--accent); background: rgba(229,147,72,.12); box-shadow: 0 0 0 1px var(--accent); }
  .card-top { display: flex; justify-content: space-between; align-items: center; gap: 6px; margin-bottom: 4px; }
  .card-title { font-weight: 800; font-size: 13.5px; }
  .card-desc { font-size: 11.8px; color: var(--muted); }

  .source-tabs { display: flex; gap: 8px; margin-bottom: 12px; flex-wrap: wrap; }
  .src-tab {
    padding: 7px 13px; border-radius: 10px; border: 1px solid var(--border);
    background: var(--card); color: var(--muted); cursor: pointer; font-weight: 700; font-size: 12.5px;
  }
  .src-tab.active { background: #293142; color: var(--text); border-color: var(--blue); }

  select, input[type="text"] {
    width: 100%; background: #101319; color: var(--text); border: 1px solid var(--border);
    border-radius: 10px; padding: 10px 12px; font-size: 13px; font-family: inherit;
  }
  select:focus, input:focus { outline: none; border-color: var(--accent); }
  label { display: block; font-size: 12px; color: var(--muted); margin: 10px 0 5px; font-weight: 700; }

  .sticky-panel { position: sticky; top: 16px; }
  .prompt-box {
    background: #0c0e13; border: 1px solid var(--border); border-radius: 12px;
    padding: 13px; font-family: Consolas, "Malgun Gothic", monospace; font-size: 12.6px;
    white-space: pre-wrap; color: #f6e7d8; min-height: 230px; line-height: 1.58;
  }
  .btn-row { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 12px; }
  .btn {
    border: none; border-radius: 11px; padding: 12px 14px; font-weight: 800; font-size: 14px;
    cursor: pointer; transition: .15s;
  }
  .btn-primary { background: var(--accent); color: #111; }
  .btn-primary:hover { filter: brightness(1.08); }
  .btn-run { background: var(--green); color: #0b1610; }
  .btn-run:hover { filter: brightness(1.06); }

  .safety-card {
    background: #12171e; border: 1px solid #263447; border-radius: 14px;
    padding: 14px 16px; margin-bottom: 14px; font-size: 12.5px;
  }
  .safety-row { display: flex; justify-content: space-between; align-items: center; padding: 4px 0; border-bottom: 1px dashed #232b38; }
  .safety-row:last-child { border-bottom: none; }
  .safety-k { color: var(--muted); }
  .safety-v { font-weight: 700; color: var(--text); text-align: right; }

  .log-box {
    margin-top: 12px; background: #0a0c10; border: 1px solid var(--border); border-radius: 10px;
    padding: 10px 12px; font-family: Consolas, monospace; font-size: 12px; color: #a7f3d0;
    max-height: 200px; overflow-y: auto; white-space: pre-wrap; display: none;
  }

  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  th, td { border-bottom: 1px solid var(--border); padding: 11px 10px; text-align: left; vertical-align: top; }
  th { color: var(--accent); background: #13161d; position: sticky; top: 0; }
  tr:hover td { background: rgba(255,255,255,.02); }
  .hidden { display: none !important; }
  .toast {
    position: fixed; bottom: 24px; right: 24px; background: var(--green); color: #091610;
    padding: 11px 18px; border-radius: 12px; font-weight: 800; font-size: 13px;
    box-shadow: 0 8px 24px rgba(0,0,0,.45); opacity: 0; pointer-events: none; transition: .2s;
  }
  .toast.show { opacity: 1; }
</style>
</head>
<body>
<header>
  <div>
    <h1>🎬 우진토탈하우징 <span>숏츠 제작 스튜디오</span></h1>
    <div style="font-size:12px;color:var(--muted);margin-top:2px;">
      소재 → 목소리·감정 → 현장/히로움/3D → 영상 속도·방식 → 🛡️ SNS 안전 운영 규칙(v2026.12) 자동 적용
    </div>
  </div>
  <div class="tabs">
    <button class="tab-btn active" onclick="switchView('builder', this)">🎛️ 숏츠 맞춤 제작기</button>
    <button class="tab-btn" onclick="switchView('matrix', this)">📊 전체 14대 포맷 표</button>
  </div>
</header>

<main>
  <div id="view-builder" class="grid-main">
    <div>
      <!-- STEP 1: FORMAT -->
      <div class="section">
        <div class="section-head">
          <h2><span class="step-num">1</span> 소재 · 포맷 스타일 선택 (14종)</h2>
          <span class="pill">클릭 시 추천 목소리·감정·속도 자동 세팅</span>
        </div>
        <div id="format-grid" class="card-grid"></div>
      </div>

      <!-- STEP 2: VOICE + EMOTION -->
      <div class="section">
        <div class="section-head">
          <h2><span class="step-num">2</span> 목소리 &amp; 감정 · 말투 선택</h2>
          <span class="pill blue">원패스 화자 고정 · 감정 프롬프트 연동</span>
        </div>
        <div id="voice-grid" class="card-grid"></div>
        <div class="subhead">🎭 목소리 감정 · 말투 톤 선택</div>
        <div id="emotion-grid" class="card-grid compact"></div>
      </div>

      <!-- STEP 3: SOURCE -->
      <div class="section">
        <div class="section-head">
          <h2><span class="step-num">3</span> 콘텐츠 소스 선택 (현장 / 히로움 블로그 / 3D 시공 단면)</h2>
        </div>
        <div class="source-tabs">
          <button class="src-tab active" data-src="site" onclick="setSourceMode('site')">🏠 우리 시공 현장 (<span id="site-count">0</span>개)</button>
          <button class="src-tab" data-src="hiroom" onclick="setSourceMode('hiroom')">📝 히로움 집 블로그 · 공감 주제</button>
          <button class="src-tab" data-src="detail3d" onclick="setSourceMode('detail3d')">📐 3D 시공 단면 디테일</button>
        </div>

        <div id="src-site">
          <label>현장 검색</label>
          <input type="text" id="site-search" placeholder="예: 명지, 정관, 울산, 사하, 욕실, 34평..." oninput="renderSites()">
          <label>시공 현장 선택</label>
          <select id="site-select" size="6" onchange="updatePrompt()"></select>
        </div>

        <div id="src-hiroom" class="hidden">
          <label>히로움형 소비자 공감 추천 주제 선택</label>
          <select id="hiroom-select" onchange="updatePrompt()"></select>
          <label>또는 히로움 블로그 특정 글 URL / 직접 입력 주제 (선택)</label>
          <input type="text" id="hiroom-custom" placeholder="예: https://m.blog.naver.com/hellojvv/... 또는 '욕실 줄눈 vs 에폭시 후회 비교'" oninput="updatePrompt()">
        </div>

        <div id="src-detail3d" class="hidden">
          <label>3D 시공 단면 주제 선택 (5대 무결함 렌더링 법칙 자동 적용)</label>
          <select id="detail3d-select" onchange="updatePrompt()"></select>
          <label>또는 신규 3D 시공 단면 직접 입력 (선택)</label>
          <input type="text" id="detail3d-custom" placeholder="예: 시스템 에어컨 무몰딩 단내림 + 간접 등박스 3D 단면" oninput="updatePrompt()">
        </div>

        <label>추가 요청사항 / 강조 포인트 (선택)</label>
        <input type="text" id="extra-note" placeholder="예: 현대리바트 정품 AS 강조, 자막 크게, 3D 피스 체결 디테일 강화..." oninput="updatePrompt()">
      </div>

      <!-- STEP 4: VIDEO ENGINE + PACE + SAFE UPLOAD -->
      <div class="section">
        <div class="section-head">
          <h2><span class="step-num">4</span> 영상 렌더링 방식 · 영상 속도 · 안전 업로드 선택</h2>
        </div>
        <div id="engine-grid" class="card-grid"></div>
        <div class="subhead">⏱️ 영상 속도 · 편집 호흡 템포 선택</div>
        <div id="pace-grid" class="card-grid compact"></div>
        <div class="subhead">🛡️ 업로드 방식 (SNS 안전 운영 규칙 v2026.12 강제 준수)</div>
        <div class="source-tabs" style="margin-bottom:0;">
          <button class="src-tab active" data-up="preview_only" onclick="setUploadMode('preview_only')">👀 영상 먼저 확인 후 업로드</button>
          <button class="src-tab" data-up="youtube_safe_schedule" onclick="setUploadMode('youtube_safe_schedule')">🛡️ 유튜브 공식 API 비공개 검수 예약 (6~24h 지터)</button>
          <button class="src-tab" data-up="youtube_then_ig_staggered" onclick="setUploadMode('youtube_then_ig_staggered')">🛡️ 유튜브 예약 → 인스타 +2~4h 교차 시차 발행</button>
        </div>
      </div>
    </div>

    <!-- RIGHT STICKY PREVIEW & SAFETY GUARD -->
    <div class="sticky-panel">
      <div class="safety-card">
        <div class="section-head" style="margin-bottom:8px;">
          <strong style="font-size:13.5px;">🛡️ [제1 최우선 규칙] SNS 안전 운영 규칙 (v2026.12)</strong>
          <span id="safety-badge" class="pill green">정상 가동</span>
        </div>
        <div class="safety-row"><span class="safety-k">업로드 경로</span><span class="safety-v" style="color:var(--green);">공식 API 전용 (브라우저 RPA 차단)</span></div>
        <div class="safety-row"><span class="safety-k">유튜브 다음 안전 예약</span><span id="sf-yt-next" class="safety-v">계산 중...</span></div>
        <div class="safety-row"><span class="safety-k">유튜브 일일 버킷(PT)</span><span id="sf-yt-quota" class="safety-v">-</span></div>
        <div class="safety-row"><span class="safety-k">인스타 교차 시차 (+2~4h)</span><span id="sf-ig-next" class="safety-v">계산 중...</span></div>
        <div class="safety-row"><span class="safety-k">인스타 해시태그·AI 고지</span><span class="safety-v">최대 5개 엄격 제한 · AI 라벨 ON</span></div>
        <div class="safety-row"><span class="safety-k">인스타 워밍업·2FA 게이트</span><span id="sf-ig-ready" class="safety-v">-</span></div>
      </div>

      <div class="section" style="border-color:#3a2f1d;background:#1a1815;">
        <div class="section-head" style="margin-bottom:10px;">
          <h2>🎲 오늘의 랜덤 3편 자동 생성</h2>
          <span class="pill">서로 다른 3현장 × 3포맷</span>
        </div>
        <div id="random-pack-list" style="font-size:12px;color:var(--muted);line-height:1.65;margin-bottom:10px;">랜덤 조합 불러오는 중...</div>
        <div class="btn-row" style="margin-top:6px;">
          <button class="btn" style="background:#262933;color:var(--text);border:1px solid var(--border);" onclick="loadRandomPack()">🔀 3편 다시 뽑기</button>
          <button class="btn btn-run" onclick="runRandomBatch()">🚀 랜덤 3편 자동 생산</button>
        </div>
      </div>

      <div class="section">
        <div class="section-head">
          <h2>⚡ 내 선택 요약 &amp; 원클릭 실행</h2>
          <span id="channel-badge" class="pill green">유튜브 + 인스타</span>
        </div>
        <div id="prompt-preview" class="prompt-box"></div>
        <div class="btn-row">
          <button class="btn btn-primary" onclick="copyPrompt()">📋 안티 요청문 복사</button>
          <button class="btn btn-run" onclick="runNow()">🚀 바로 자동 생산 실행</button>
        </div>
        <div style="font-size:11.8px;color:var(--muted);margin-top:10px;">
          • <b>[안티 요청문 복사]</b>: 복사 후 채팅창에 붙여넣으면 <b>선택한 속도·감정 + 안전 규칙 v2026.12</b> 그대로 제작합니다.<br>
          • <b>[바로 자동 생산 실행]</b>: 현장 실사 포맷을 선택한 속도·감정으로 즉시 렌더링하며, 자동 업로드 시 공식 API 비공개 검수 예약만 수행합니다.
        </div>
        <div id="job-log" class="log-box"></div>
      </div>
    </div>
  </div>

  <!-- VIEW 2: MATRIX TABLE -->
  <div id="view-matrix" class="section hidden">
    <div class="section-head">
      <h2>📊 우진토탈하우징 생산 가능 숏츠 14대 방식 총정리 표</h2>
      <span class="pill">행 클릭 시 해당 포맷으로 바로 선택됨</span>
    </div>
    <div style="overflow-x:auto;">
      <table>
        <thead>
          <tr>
            <th>번호</th><th>포맷명</th><th>배포 채널</th><th>길이</th><th>기본 목소리·감정</th><th>기본 속도·엔진</th><th>핵심 특징 &amp; 추천 용도</th>
          </tr>
        </thead>
        <tbody id="matrix-body"></tbody>
      </table>
    </div>
  </div>
</main>

<div id="toast" class="toast">복사되었습니다!</div>

<script>
let DATA = null;
let SAFETY = null;
const STATE = {
  format_id: 'formatB_3d_hybrid',
  voice_id: 'gemini:Charon',
  emotion_id: 'luxury_architect',
  pace_id: 'standard',
  source_mode: 'detail3d',
  site_slug: '',
  hiroom_id: 'bathroom_regret',
  detail3d_id: 'ep03_curtainbox_led',
  engine_id: 'blender_omni_hybrid',
  upload_mode: 'preview_only',
};
let pollTimer = null;

async function init() {
  const [catRes, sfRes] = await Promise.all([fetch('/api/catalog'), fetch('/api/safety')]);
  DATA = await catRes.json();
  SAFETY = await sfRes.json();
  if (DATA.projects.length) STATE.site_slug = DATA.projects[0].slug;
  document.getElementById('site-count').textContent = DATA.projects.length;
  renderSafety();
  renderAll();
  loadRandomPack();
}

async function loadRandomPack() {
  const res = await fetch('/api/random-pack');
  const pack = await res.json();
  document.getElementById('random-pack-list').innerHTML = pack.map(s =>
    `<div style="padding:5px 0;border-bottom:1px dashed #2e2a22;">` +
    `<b style="color:var(--accent);">#${s.slot} ${s.format_num} ${s.format_name}</b> ` +
    `<span class="pill blue" style="font-size:10px;padding:1px 6px;">${s.badge}</span><br>` +
    `🏠 ${s.site_title} <span style="color:#8b93a7;">(${s.voice_name} · ${s.pace_name})</span></div>`
  ).join('');
}

async function runRandomBatch() {
  const logBox = document.getElementById('job-log');
  logBox.style.display = 'block';
  logBox.textContent = '랜덤 3편 자동 생산(서로 다른 3개 현장 × 3개 포맷) 요청 중...';
  const res = await fetch('/api/run-random-batch', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({count: 3, upload_mode: STATE.upload_mode}),
  });
  const job = await res.json();
  logBox.textContent = job.logs.join('\n');
  showToast('스튜디오 랜덤 3편 자동 생산이 시작되었습니다!');
  if (pollTimer) clearInterval(pollTimer);
  pollTimer = setInterval(async () => {
    const jr = await fetch('/api/job/' + job.job_id);
    const jd = await jr.json();
    logBox.textContent = jd.logs.join('\n');
    logBox.scrollTop = logBox.scrollHeight;
    if (jd.status !== 'running') {
      clearInterval(pollTimer);
      showToast(jd.status === 'done' ? '랜덤 3편 자동 생산 완료!' : '실행 종료 — 로그 확인');
    }
  }, 2000);
}

function renderSafety() {
  if (!SAFETY) return;
  const yt = SAFETY.youtube;
  const ig = SAFETY.instagram;
  const badge = document.getElementById('safety-badge');
  const blocked = yt.status !== 'active' || ig.status !== 'active';
  badge.textContent = blocked ? `주의 (${yt.status}/${ig.status})` : '정상 가동 (v2026.12)';
  badge.className = 'pill ' + (blocked ? 'red' : 'green');
  document.getElementById('sf-yt-next').textContent = yt.next_safe_publish_kst;
  document.getElementById('sf-yt-quota').textContent = `${yt.pt_inserts} / ${yt.pt_insert_cap}회 (${yt.pt_units}u)`;
  document.getElementById('sf-ig-next').textContent = ig.next_cross_publish_kst;
  document.getElementById('sf-ig-ready').textContent = ig.account_ready_ok
    ? `충족 (${ig.warmup_days}일 워밍업)`
    : `사전 확인 필요 (현재 ${ig.warmup_days}일/14일)`;
}

function showToast(msg) {
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.classList.add('show');
  setTimeout(() => el.classList.remove('show'), 2200);
}

function switchView(v, btn) {
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  document.getElementById('view-builder').classList.toggle('hidden', v !== 'builder');
  document.getElementById('view-matrix').classList.toggle('hidden', v !== 'matrix');
}

function selectFormat(id) {
  const f = DATA.formats.find(x => x.id === id);
  if (!f) return;
  STATE.format_id = f.id;
  STATE.voice_id = f.default_voice;
  STATE.emotion_id = f.default_emotion || 'auto';
  STATE.pace_id = f.default_pace || 'standard';
  STATE.engine_id = f.default_engine;
  STATE.source_mode = f.default_source;
  renderAll();
}

function setSourceMode(mode) {
  STATE.source_mode = mode;
  renderSourceTabs();
  updatePrompt();
}

function setUploadMode(mode) {
  STATE.upload_mode = mode;
  document.querySelectorAll('[data-up]').forEach(b => b.classList.toggle('active', b.dataset.up === mode));
  updatePrompt();
}

function renderSourceTabs() {
  document.querySelectorAll('[data-src]').forEach(b => b.classList.toggle('active', b.dataset.src === STATE.source_mode));
  document.getElementById('src-site').classList.toggle('hidden', STATE.source_mode !== 'site');
  document.getElementById('src-hiroom').classList.toggle('hidden', STATE.source_mode !== 'hiroom');
  document.getElementById('src-detail3d').classList.toggle('hidden', STATE.source_mode !== 'detail3d');
}

function renderSites() {
  const q = (document.getElementById('site-search').value || '').trim().toLowerCase();
  const sel = document.getElementById('site-select');
  sel.innerHTML = '';
  const list = DATA.projects.filter(p => !q || (p.title + p.location + p.area + p.slug).toLowerCase().includes(q));
  list.forEach(p => {
    const opt = document.createElement('option');
    opt.value = p.slug;
    opt.textContent = `[${p.location || '부산'} ${p.area || ''}] ${p.title} (사진 ${p.photo_count}장)`;
    if (p.slug === STATE.site_slug) opt.selected = true;
    sel.appendChild(opt);
  });
  if (list.length && !list.some(p => p.slug === STATE.site_slug)) {
    STATE.site_slug = list[0].slug;
    sel.value = STATE.site_slug;
  }
  updatePrompt();
}

function renderAll() {
  document.getElementById('format-grid').innerHTML = DATA.formats.map(f => `
    <div class="card ${STATE.format_id === f.id ? 'selected' : ''}" onclick="selectFormat('${f.id}')">
      <div class="card-top">
        <span class="card-title">${f.num} ${f.name}</span>
        <span class="pill ${f.ig_ok ? 'green' : 'blue'}" style="font-size:11px;">${f.badge}</span>
      </div>
      <div class="card-desc">${f.summary}</div>
    </div>
  `).join('');

  document.getElementById('voice-grid').innerHTML = DATA.voices.map(v => `
    <div class="card ${STATE.voice_id === v.id ? 'selected' : ''}" onclick="STATE.voice_id='${v.id}';renderAll();">
      <div class="card-top"><span class="card-title">${v.name}</span></div>
      <div class="card-desc">${v.tag}</div>
    </div>
  `).join('');

  document.getElementById('emotion-grid').innerHTML = DATA.emotions.map(em => `
    <div class="card ${STATE.emotion_id === em.id ? 'selected' : ''}" onclick="STATE.emotion_id='${em.id}';renderAll();">
      <div class="card-top"><span class="card-title">${em.name}</span></div>
      <div class="card-desc">${em.desc}</div>
    </div>
  `).join('');

  document.getElementById('engine-grid').innerHTML = DATA.engines.map(e => `
    <div class="card ${STATE.engine_id === e.id ? 'selected' : ''}" onclick="STATE.engine_id='${e.id}';renderAll();">
      <div class="card-top"><span class="card-title">${e.name}</span></div>
      <div class="card-desc">${e.cost}</div>
    </div>
  `).join('');

  document.getElementById('pace-grid').innerHTML = DATA.paces.map(pc => `
    <div class="card ${STATE.pace_id === pc.id ? 'selected' : ''}" onclick="STATE.pace_id='${pc.id}';renderAll();">
      <div class="card-top"><span class="card-title">${pc.name}</span></div>
      <div class="card-desc">${pc.desc}</div>
    </div>
  `).join('');

  document.getElementById('hiroom-select').innerHTML = DATA.hiroom_topics.map(h =>
    `<option value="${h.id}" ${h.id===STATE.hiroom_id?'selected':''}>${h.title} — ${h.angle}</option>`
  ).join('');
  document.getElementById('detail3d-select').innerHTML = DATA.detail3d_topics.map(d =>
    `<option value="${d.id}" ${d.id===STATE.detail3d_id?'selected':''}>${d.title} (${d.status})</option>`
  ).join('');

  document.getElementById('matrix-body').innerHTML = DATA.formats.map(f => {
    const v = DATA.voices.find(x => x.id === f.default_voice);
    const em = DATA.emotions.find(x => x.id === f.default_emotion);
    const pc = DATA.paces.find(x => x.id === f.default_pace);
    const e = DATA.engines.find(x => x.id === f.default_engine);
    return `<tr style="cursor:pointer" onclick="selectFormat('${f.id}');switchView('builder', document.querySelector('.tab-btn'));">
      <td><b>${f.num}</b></td>
      <td><b>${f.name}</b><br><span style="color:var(--muted);font-size:11px;">${f.id}</span></td>
      <td><span class="pill ${f.ig_ok ? 'green' : 'blue'}">${f.badge}</span></td>
      <td>${f.duration}</td>
      <td>${v ? v.name : f.default_voice}<br><span style="color:var(--muted);font-size:11px;">${em ? em.name : ''}</span></td>
      <td>${pc ? pc.name : ''}<br><span style="color:var(--muted);font-size:11px;">${e ? e.name : ''}</span></td>
      <td>${f.summary}<br><span style="color:var(--accent);font-size:12px;">추천: ${f.best_for}</span></td>
    </tr>`;
  }).join('');

  renderSourceTabs();
  renderSites();
}

function buildPromptText() {
  const f = DATA.formats.find(x => x.id === STATE.format_id) || DATA.formats[0];
  const v = DATA.voices.find(x => x.id === STATE.voice_id) || DATA.voices[0];
  const em = DATA.emotions.find(x => x.id === STATE.emotion_id) || DATA.emotions[0];
  const pc = DATA.paces.find(x => x.id === STATE.pace_id) || DATA.paces[1];
  const e = DATA.engines.find(x => x.id === STATE.engine_id) || DATA.engines[0];
  const selSite = document.getElementById('site-select').value || STATE.site_slug;
  STATE.site_slug = selSite;
  const proj = DATA.projects.find(p => p.slug === selSite);

  const hSel = document.getElementById('hiroom-select').value;
  STATE.hiroom_id = hSel;
  const hObj = DATA.hiroom_topics.find(x => x.id === hSel);
  const hCustom = (document.getElementById('hiroom-custom').value || '').trim();

  const dSel = document.getElementById('detail3d-select').value;
  STATE.detail3d_id = dSel;
  const dObj = DATA.detail3d_topics.find(x => x.id === dSel);
  const dCustom = (document.getElementById('detail3d-custom').value || '').trim();
  const extra = (document.getElementById('extra-note').value || '').trim();

  let srcDesc = '';
  if (STATE.source_mode === 'site') {
    srcDesc = proj ? `우리 시공 현장 — ${proj.title} (${proj.slug}, 사진 ${proj.photo_count}장)` : selSite;
  } else if (STATE.source_mode === 'hiroom') {
    srcDesc = hCustom ? `히로움형 공감 주제(직접입력) — ${hCustom}` : `히로움형 공감 주제 — ${hObj.title} (${hObj.angle})`;
  } else {
    srcDesc = dCustom ? `3D 시공 단면(직접입력) — ${dCustom}` : `3D 시공 단면 — ${dObj.title}`;
  }

  const upMap = {
    preview_only: '영상 먼저 제작·미리보기 확인 후 안전 업로드 진행',
    youtube_safe_schedule: `공식 YouTube Data API v3 비공개 검수 예약 (6~24시간 뒤 · ±7~23분 지터 · 새벽 차단 · AI 고지)`,
    youtube_then_ig_staggered: `유튜브 공식 API 예약 → 인스타 Graph API +2~4시간 교차 시차 발행 (해시태그 ≤5개 · 1·5·6·9번 전용)`,
  };

  const badge = document.getElementById('channel-badge');
  badge.textContent = f.badge;
  badge.className = 'pill ' + (f.ig_ok ? 'green' : 'blue');

  const lines = [
    `[우진토탈하우징 숏츠 제작 요청]`,
    `1. 포맷/소재: ${f.num} ${f.name} (${f.id})`,
    `2. 목소리: ${v.name}`,
    `3. 목소리 감정/말투: ${em.name} (${em.id})`,
    `4. 영상 속도/호흡: ${pc.name} (${pc.id})`,
    `5. 콘텐츠 소스: ${srcDesc}`,
    `6. 영상 방식: ${e.name}`,
    `7. 안전 업로드(v2026.12): ${upMap[STATE.upload_mode]}`,
  ];
  if (f.id === 'formatB_3d_hybrid') {
    lines.push(`8. 3D 필수 준수: 3대 브랜드 조건 잠금 + 3D_HYBRID_RENDER_MASTER_GUIDE 5대 무결함 법칙 적용`);
  }
  lines.push(`🛡️ 안전 운영 규칙: SNS Automation Safety Rules v2026.12 적용 (공식 API 전용 · RPA 금지 · AI 고지 · Circuit Breaker)`);
  if (extra) lines.push(`※ 추가 요청: ${extra}`);
  return lines.join('\n');
}

function updatePrompt() {
  if (!DATA) return;
  document.getElementById('prompt-preview').textContent = buildPromptText();
}

async function copyPrompt() {
  const txt = buildPromptText();
  try {
    await navigator.clipboard.writeText(txt);
    showToast('안티 요청문이 클립보드에 복사되었습니다!');
  } catch {
    const ta = document.createElement('textarea');
    ta.value = txt; document.body.appendChild(ta); ta.select();
    document.execCommand('copy'); document.body.removeChild(ta);
    showToast('안티 요청문이 복사되었습니다!');
  }
}

async function runNow() {
  const logBox = document.getElementById('job-log');
  logBox.style.display = 'block';
  logBox.textContent = '실행 요청 전송 중...';
  const payload = {
    ...STATE,
    prompt_text: buildPromptText(),
    hiroom_custom: document.getElementById('hiroom-custom').value,
    detail3d_custom: document.getElementById('detail3d-custom').value,
    extra_note: document.getElementById('extra-note').value,
  };
  const res = await fetch('/api/run', {
    method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload),
  });
  const job = await res.json();
  logBox.textContent = job.logs.join('\n');
  if (job.status === 'running') {
    showToast('SNS 안전 규칙 준수 자동 생산이 시작되었습니다!');
    if (pollTimer) clearInterval(pollTimer);
    pollTimer = setInterval(async () => {
      const jr = await fetch('/api/job/' + job.job_id);
      const jd = await jr.json();
      logBox.textContent = jd.logs.join('\n');
      logBox.scrollTop = logBox.scrollHeight;
      if (jd.status !== 'running') {
        clearInterval(pollTimer);
        showToast(jd.status === 'done' ? '영상 자동 생산 완료!' : '실행 종료 — 로그 확인');
      }
    }, 2000);
  } else {
    showToast('작업 티켓 저장 완료! 요청문을 복사해 안티에게 붙여넣어 주세요.');
  }
}

init();
</script>
</body>
</html>
"""


class StudioHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        return

    def _send_json(self, obj: Any, status: int = 200) -> None:
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            raw = STUDIO_HTML.encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
        elif path == "/api/catalog":
            self._send_json({
                "formats": FORMATS_CATALOG,
                "voices": VOICES_CATALOG,
                "emotions": EMOTIONS_CATALOG,
                "paces": PACES_CATALOG,
                "engines": ENGINES_CATALOG,
                "hiroom_topics": HIROOM_TOPICS,
                "detail3d_topics": DETAIL_3D_TOPICS,
                "projects": scan_projects(),
            })
        elif path == "/api/safety":
            self._send_json(build_safety_snapshot())
        elif path == "/api/random-pack":
            self._send_json(preview_random_pack(count=3))
        elif path.startswith("/api/job/"):
            jid = path.split("/")[-1]
            with JOBS_LOCK:
                job = ACTIVE_JOBS.get(jid)
            if not job:
                self._send_json({"error": "job not found"}, status=404)
            else:
                self._send_json(job)
        else:
            self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        if path == "/api/run":
            n = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(n).decode("utf-8", errors="replace")
            payload = json.loads(body) if body else {}
            job = start_production_job(payload)
            self._send_json(job)
        elif path == "/api/run-random-batch":
            n = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(n).decode("utf-8", errors="replace")
            payload = json.loads(body) if body else {}
            job = start_random_batch_job(payload)
            self._send_json(job)
        else:
            self.send_error(HTTPStatus.NOT_FOUND)


def main() -> None:
    parser = argparse.ArgumentParser(description="우진토탈하우징 원클릭 숏츠 제작 스튜디오 웹 GUI (v2026.12 안전 운영)")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    url = f"http://127.0.0.1:{args.port}/"
    server = ThreadingHTTPServer(("127.0.0.1", args.port), StudioHandler)
    print(f"=== 우진토탈하우징 숏츠 제작 스튜디오 (SNS 안전 규칙 v2026.12 적용) 실행 중: {url} ===", flush=True)
    if not args.no_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n스튜디오 서버를 종료합니다.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
