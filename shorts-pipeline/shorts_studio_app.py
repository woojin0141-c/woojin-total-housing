r"""
우진토탈하우징(@인실반) 통합 숏츠 제작 스튜디오 (조회수 순 12대 포맷 · 2.8초 실시간 영상 미리보기 · SNS 안전 규칙 v2026.12)
=============================================================================================================================
실행 방법:
  shorts-pipeline\쇼츠_스튜디오_실행.bat
  또는:
  shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\shorts_studio_app.py

주요 업그레이드 (2026-12-26):
  1. 4대 신규 벤치마크(Volka 206만뷰, Engineering Shortcuts, 세이프홈즈TV 5.9만뷰, 썰스데이 11.2만뷰) 분석 반영:
     - 중복 포맷 3종 업그레이드 통합 (3번 썰×썰스데이 / 8번 히로움×세이프홈즈 / 9번 3D×Volka 피스·퍼티)
     - 신규 독립 3D 포맷 2종 추가 (10번 Volka 15초 무언어 3D ASMR / 11번 순수 3D 인포그래픽 무한루프)
     -> 중복 0% 초정예 12대 포맷 완성!
  2. 조회수 분석 및 조회수 높은 순 자동 정렬 (벤치마크 조회수 순 ↔ 우리 @인실반 실측 조회수 순 토글!)
  3. 모든 포맷 카드 & 비교표에 2.8초 실시간 루프 미리보기 영상(<video autoplay muted loop>) + 크게 보기 모달 탑재!
  4. 목소리 감정 7종 + 영상 속도 4종 + SNS 안전 운영 규칙 (v2026.12) 실시간 가드 대시보드 완비!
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
PREVIEWS_DIR = HERE / "preview_clips"
JOBS_DIR = HERE / "output" / "_studio_jobs"
JOBS_DIR.mkdir(parents=True, exist_ok=True)
STATS_HIST_CANDIDATES = [
    Path(r"D:\숏츠\_daily_reports\youtube_stats_history.json"),
    Path(r"G:\내 드라이브\woojinhome\_shorts_handoff\_daily_reports\youtube_stats_history.json"),
]

# ---------------------------------------------------------------------------
# 12 Elite Non-Duplicate Formats (Ranked by Proven Benchmark Views + 3-Way Platform Fit!)
#   - "instagram" (📸 인스타 적합 · 3종)
#   - "youtube"   (📺 유튜브 적합 · 4종)
#   - "both"      (🔥 유튜브+인스타 모두 적합 · 5종)
# ---------------------------------------------------------------------------
FORMATS_CATALOG: list[dict[str, Any]] = [
    {
        "rank": 1,
        "num": "15번 ★표준",
        "id": "blender3d_real_100x",
        "name": "Blender 3D 강체 단면 → 실물 100% 일치 (정상속도 1.00×)",
        "platform_fit": "both",
        "platform_label": "🔥 유튜브+인스타 모두 적합",
        "platform_reason": "Blender 5.3.1 강체 3D(피스·메쉬·퍼티)→Omni V2V→무흔들림 실물 100% 일치 · 정상속도 1.00× 확정 표준",
        "badge": "🔥 둘 다 적합",
        "ig_ok": True,
        "benchmark_views": 13500000,
        "benchmark_label": "1,350만회 (우진 3D 표준 1위)",
        "woojin_views": 1823,
        "upgrade_note": "2026-12-29 대표님 확정 표준 — Blender 5.3.1 강체 3D + Omni V2V + 0.000px 서브픽셀 실물 일치 + 정상속도 1.00×",
        "duration": "24초 (1.00×)",
        "default_voice": "gemini:Charon",
        "default_emotion": "luxury_architect",
        "default_pace": "standard",
        "default_engine": "blender_omni_hybrid",
        "default_source": "detail3d",
        "autopilot_supported": False,
        "summary": "Blender 5.3.1 OPTIX 강체 3D(720° 나사 체결·메쉬·퍼티) → Omni 1080p V2V → 동일 현장 실물 무흔들림 결합 (Charon 1.00×)",
        "best_for": "매립 블랙 라인조명(화명코오롱)·무문선 히든도어(학장 무학)·조적욕조 3D 하이브리드 대표작",
    },
    {
        "rank": 2,
        "num": "9번 ★업그레이드",
        "id": "formatB_3d_hybrid",
        "name": "3D 시공 단면 하이브리드 (Volka 기법 통합)",
        "platform_fit": "both",
        "platform_label": "🔥 유튜브+인스타 모두 적합",
        "platform_reason": "3D 물리 단면+초실사 반전으로 유튜브 검색·인스타 리워치 양쪽 모두 1위",
        "badge": "🔥 둘 다 적합",
        "ig_ok": True,
        "benchmark_views": 12700000,
        "benchmark_label": "1,270만회 (3D 단면 1위)",
        "woojin_views": 0,
        "upgrade_note": "Volka 회전 매립 피스 + 헤라 없는 Z-축 퍼티 와이프 + 5대 무결함 법칙 업그레이드",
        "duration": "24초 (12초×2)",
        "default_voice": "gemini:Charon",
        "default_emotion": "luxury_architect",
        "default_pace": "standard",
        "default_engine": "blender_omni_hybrid",
        "default_source": "detail3d",
        "autopilot_supported": False,
        "summary": "Blender 5.3.1 OPTIX 3D 물리 뼈대 + Gemini Omni V2V 초실사 + 물리 ASMR (3대 브랜드 조건 잠금)",
        "best_for": "하이엔드 기술력 각인 (마이너스 걸레받이·히든도어·커튼박스 LED)",
    },
    {
        "rank": 2,
        "num": "6번",
        "id": "before_after_detail_loop",
        "name": "15초 비포애프터 무한루프",
        "platform_fit": "instagram",
        "platform_label": "📸 인스타 적합",
        "platform_reason": "자막·말 0% 초단편 전후 반전 반복 — 인스타 릴스 감성 피드·리워치 최강",
        "badge": "📸 인스타 적합",
        "ig_ok": True,
        "benchmark_views": 5880000,
        "benchmark_label": "588만회 (글로벌 루프)",
        "woojin_views": 633,
        "upgrade_note": "고화질 2× SSAA 무흔들림 + AI 비포/애프터 비교",
        "duration": "15~18초",
        "default_voice": "none:bgm",
        "default_emotion": "auto",
        "default_pace": "snappy",
        "default_engine": "nano_ai_hybrid",
        "default_source": "site",
        "autopilot_supported": False,
        "summary": "자막·말 0%! BEFORE→AFTER 초단편 반전 반복으로 완시청률 150%+ 노리는 글로벌 포맷",
        "best_for": "시공 전/후 극적 대비, 인스타 감성 피드",
    },
    {
        "rank": 3,
        "num": "10번 ★NEW",
        "id": "volka_15s_3d_asmr",
        "name": "Volka형 15초 원테이크 3D ASMR",
        "platform_fit": "both",
        "platform_label": "🔥 유튜브+인스타 모두 적합",
        "platform_reason": "무언어 물리 ASMR+점등 비트드롭 — 언어 장벽 없이 유튜브·인스타 동시 폭발",
        "badge": "🔥 둘 다 적합",
        "ig_ok": True,
        "benchmark_views": 2065947,
        "benchmark_label": "206.6만회 (Volka 실측)",
        "woojin_views": 0,
        "upgrade_note": "신규 추가 — 무나레이션·자막 0줄 + 물리 SFX → 점등 비트드롭 & 초고급 거실 원테이크 줌아웃",
        "duration": "15~18초",
        "default_voice": "none:bgm",
        "default_emotion": "luxury_architect",
        "default_pace": "snappy",
        "default_engine": "blender_omni_hybrid",
        "default_source": "detail3d",
        "autopilot_supported": False,
        "summary": "단면 시공 ASMR(피스·메쉬·퍼티·LED) 후 점등 순간 비트드롭과 함께 펜트하우스 거실로 1-Take 줌아웃",
        "best_for": "언어 장벽 없는 글로벌 알고리즘 폭발, 인스타·유튜브 하이엔드 라인조명",
    },
    {
        "rank": 4,
        "num": "3번 ★업그레이드",
        "id": "viral_story_letterbox",
        "name": "썰·업계비밀 초고속 쇼츠 (썰스데이 통합)",
        "platform_fit": "youtube",
        "platform_label": "📺 유튜브 적합",
        "platform_reason": "레터박스·음슴체·댓글 논쟁 특화(인스타 레터박스 제한 회피, 유튜브 쇼츠 전용)",
        "badge": "📺 유튜브 적합",
        "ig_ok": False,
        "benchmark_views": 1050000,
        "benchmark_label": "105만회 (썰스데이 11.2만·댓글43)",
        "woojin_views": 1233,
        "upgrade_note": "썰스데이 기법 통합 — 1.5초/컷 폭풍전환 + 직설 음슴체(~임) + 중앙 검정박스/레터박스 + 댓글 논쟁 유도",
        "duration": "24~40초",
        "default_voice": "qwen:ceo_main",
        "default_emotion": "punchy_hook",
        "default_pace": "turbo",
        "default_engine": "site_zero_jitter",
        "default_source": "site",
        "autopilot_supported": True,
        "summary": "업계 비밀 훅('업자가 자기집엔 안 하는 거') + 1.5초 초고속 컷 전환 + 음슴체/썰 톤으로 댓글 폭발",
        "best_for": "조회수·댓글 논쟁 폭발, 구축 리모델링 현실 썰",
    },
    {
        "rank": 5,
        "num": "4번",
        "id": "fast_list_tips",
        "name": "초고속 꿀템 리스트",
        "platform_fit": "youtube",
        "platform_label": "📺 유튜브 적합",
        "platform_reason": "속사포 정보 리스트·번호 배지 — 유튜브 쇼츠 검색·저장률 특화(우리 채널 2위)",
        "badge": "📺 유튜브 적합",
        "ig_ok": False,
        "benchmark_views": 580000,
        "benchmark_label": "58만회 (저장률 최상)",
        "woojin_views": 1423,
        "upgrade_note": "우리 @인실반 실측 1,423회(채널 2위) 검증 포맷",
        "duration": "25~35초",
        "default_voice": "gemini:Kore",
        "default_emotion": "bright_vlog",
        "default_pace": "turbo",
        "default_engine": "site_zero_jitter",
        "default_source": "site",
        "autopilot_supported": True,
        "summary": "1.2초 빠른 템포 + 파스텔 번호 배지 + 속사포 추천 리스트로 저장률 극대화",
        "best_for": "욕실/주방 추천 자재 TOP 5, 인테리어 필수 꿀팁",
    },
    {
        "rank": 6,
        "num": "1번",
        "id": "insilvan_vlog",
        "name": "인실반 브이로그",
        "platform_fit": "instagram",
        "platform_label": "📸 인스타 적합",
        "platform_reason": "@insil_van 56.9만회 검증 손글씨·감성 브이로그 — 인스타 메인 릴스·팬덤 특화",
        "badge": "📸 인스타 적합",
        "ig_ok": True,
        "benchmark_views": 569000,
        "benchmark_label": "56.9만회 (@insil_van 인스타)",
        "woojin_views": 1426,
        "upgrade_note": "우리 @인실반 유튜브 실측 1,426회(채널 1위!)",
        "duration": "30~40초",
        "default_voice": "qwen:insil_van_sig",
        "default_emotion": "bright_vlog",
        "default_pace": "snappy",
        "default_engine": "site_zero_jitter",
        "default_source": "site",
        "autopilot_supported": True,
        "summary": "친근한 손글씨 자막 + 핑거스냅 반전 + @insil_van 오리지널 감성 릴스",
        "best_for": "인스타 메인 릴스, 구독자 친밀도·팬덤 확장",
    },
    {
        "rank": 7,
        "num": "5번",
        "id": "luxury_hometour",
        "name": "무자막 하이엔드 홈투어",
        "platform_fit": "instagram",
        "platform_label": "📸 인스타 적합",
        "platform_reason": "자막·말 0% 호텔 라운지 롱테이크 — 인스타 감성 피드·저장·DM 문의 특화",
        "badge": "📸 인스타 적합",
        "ig_ok": True,
        "benchmark_views": 250000,
        "benchmark_label": "25만회 (프리미엄 홈투어)",
        "woojin_views": 470,
        "upgrade_note": "2× SSAA 무흔들림 롱테이크 + 로파이 호텔 라운지",
        "duration": "24~28초",
        "default_voice": "none:bgm",
        "default_emotion": "luxury_architect",
        "default_pace": "slow_luxury",
        "default_engine": "site_zero_jitter",
        "default_source": "site",
        "autopilot_supported": True,
        "summary": "자막·목소리 0% + 느린 호텔 라운지 롱테이크 + 감성 피아노 BGM으로 고급감만 극대화",
        "best_for": "30~50평대 프리미엄 완공작, 쇼룸 TV·고단가 고객 신뢰",
    },
    {
        "rank": 8,
        "num": "8번 ★업그레이드",
        "id": "hiroom_empathy_story",
        "name": "소비자 공감·하자경고 + 체크카드 (히로움 × 세이프홈즈)",
        "platform_fit": "youtube",
        "platform_label": "📺 유튜브 적합",
        "platform_reason": "42~62초 심층 하자 경고·체크카드 — 유튜브 쇼츠 정보 검색·실수요 상담 전환 최강",
        "badge": "📺 유튜브 적합",
        "ig_ok": False,
        "benchmark_views": 59054,
        "benchmark_label": "5.9만회 (세이프홈즈TV 실측)",
        "woojin_views": 0,
        "upgrade_note": "세이프홈즈TV 기법 통합 — 상단 2줄 경고 + AI 현실 하자 재연(누수·역류·결로) + BGM 최소 + 엔딩 5줄 블랙 체크카드",
        "duration": "42~62초",
        "default_voice": "gemini:Kore",
        "default_emotion": "empathy_advice",
        "default_pace": "standard",
        "default_engine": "nano_ai_hybrid",
        "default_source": "hiroom",
        "autopilot_supported": True,
        "summary": "히로움 공감 구조 + 세이프홈즈 AI 하자 재연 + 엔딩 5줄 블랙 체크카드로 저장·친구공유·상담 전환 최강",
        "best_for": "구축 아파트 실수요자 상담 유입, 블로그 글·하자 경고 영상화",
    },
    {
        "rank": 9,
        "num": "11번 ★NEW",
        "id": "blueprint_3d_loop",
        "name": "순수 3D 시공 원리 인포그래픽 + 무한루프",
        "platform_fit": "both",
        "platform_label": "🔥 유튜브+인스타 모두 적합",
        "platform_reason": "치수 지시선·3D 도면+끝말잇기 루프 — 유튜브 완시청률·인스타 저장 모두 강점",
        "badge": "🔥 둘 다 적합",
        "ig_ok": True,
        "benchmark_views": 7680,
        "benchmark_label": "7,680회 (당일 · Engineering Shortcuts)",
        "woojin_views": 0,
        "upgrade_note": "신규 추가 — API 비용 0원 순수 Blender 3D + 2D 컬러 지시선/반투명 각도기 + 끝말잇기 무한루프 대본",
        "duration": "24~28초",
        "default_voice": "gemini:Charon",
        "default_emotion": "calm_expert",
        "default_pace": "standard",
        "default_engine": "blender_cycles_only",
        "default_source": "detail3d",
        "autopilot_supported": False,
        "summary": "Omni 왜곡 0% · 비용 0원 순수 Blender 3D에 치수 지시선·각도기·끝말잇기 루프를 결합한 교육형 3D",
        "best_for": "9mm 문선·졸리컷 45도·무몰딩 단차 원리 대량 생산 (완시청률 150%+)",
    },
    {
        "rank": 10,
        "num": "보너스",
        "id": "material_lookbook",
        "name": "12초 자재 모음 룩북",
        "platform_fit": "both",
        "platform_label": "🔥 유튜브+인스타 모두 적합",
        "platform_reason": "12초 무음성 어반 재즈 비트+자재 캡처 카드 — 유튜브 3위(1,318회)+인스타 저장 동시 최적",
        "badge": "🔥 둘 다 적합",
        "ig_ok": True,
        "benchmark_views": 1318,
        "benchmark_label": "채널 실측 1,318회 (채널 3위)",
        "woojin_views": 1318,
        "upgrade_note": "우리 @인실반 실측 1,318회 검증 · 캡처율 최강 초단편",
        "duration": "12~14초",
        "default_voice": "none:bgm",
        "default_emotion": "auto",
        "default_pace": "turbo",
        "default_engine": "site_zero_jitter",
        "default_source": "site",
        "autopilot_supported": True,
        "summary": "'캡처 준비!' 1초마다 자재 스펙 카드가 어반 재즈 비트에 맞춰 빠르게 전환되는 초단편",
        "best_for": "반복 재생·자재 캡처 저장률 확보",
    },
    {
        "rank": 11,
        "num": "7번",
        "id": "kinetic_whip_cinema",
        "name": "키네틱 휩팬 시네마",
        "platform_fit": "both",
        "platform_label": "🔥 유튜브+인스타 모두 적합",
        "platform_reason": "124BPM 스피드램프 모션블러(레터박스 0%) — 유튜브 쇼츠·인스타 릴스 모두 역동적 소화",
        "badge": "🔥 둘 다 적합",
        "ig_ok": True,
        "benchmark_views": 1200,
        "benchmark_label": "신규 고속 영상감 포맷",
        "woojin_views": 0,
        "upgrade_note": "0초 3컷 플래시 몽타주 + 방향성 모션블러 휩팬 (박스 0%)",
        "duration": "22~26초",
        "default_voice": "gemini:Kore",
        "default_emotion": "punchy_hook",
        "default_pace": "snappy",
        "default_engine": "site_zero_jitter",
        "default_source": "site",
        "autopilot_supported": True,
        "summary": "124BPM 스피드램프 모션블러 휩팬 + 0초 3컷 플래시로 사진만으로 역동적인 영상감 구현",
        "best_for": "젊은 타깃 구축 아파트 올수리 비포/애프터",
    },
    {
        "rank": 12,
        "num": "2번",
        "id": "magazine_editorial",
        "name": "매거진 쇼룸 브리핑",
        "platform_fit": "youtube",
        "platform_label": "📺 유튜브 적합",
        "platform_reason": "40~55초 차분한 건축 스펙 HUD 해설 — 유튜브 쇼츠·홈페이지 상담 신뢰 특화",
        "badge": "📺 유튜브 적합",
        "ig_ok": False,
        "benchmark_views": 900,
        "benchmark_label": "홈페이지·상담 신뢰 특화",
        "woojin_views": 0,
        "upgrade_note": "건축 스펙 HUD + 샴페인 골드 스플릿 리빌 지원",
        "duration": "40~55초",
        "default_voice": "gemini:Charon",
        "default_emotion": "calm_expert",
        "default_pace": "standard",
        "default_engine": "site_zero_jitter",
        "default_source": "site",
        "autopilot_supported": False,
        "summary": "차분한 건축 매거진 자막 + 컷별 자재 스펙 필 + 따뜻한 재즈 BGM 브리핑",
        "best_for": "홈페이지 포트폴리오 임베드, 고객 상담 자재 설명",
    },
    {
        "rank": 13,
        "num": "12번 ★NEW",
        "id": "luxury_detail_macro_16s",
        "name": "16초 하이엔드 디테일 매크로 루프 (987만뷰)",
        "platform_fit": "both",
        "platform_label": "🔥 유튜브+인스타 모두 적합",
        "platform_reason": "무음성·최소자막 16초 초압축 디테일 컷 — 유튜브·인스타 완시청률 150%+ 동시 폭발",
        "badge": "🔥 둘 다 적합",
        "ig_ok": True,
        "benchmark_views": 9871433,
        "benchmark_label": "987만회 (Creating Homes MX)",
        "woojin_views": 0,
        "upgrade_note": "2026-12-29 벤치마크 학습 — 9mm 문선·무몰딩·히든도어·라인조명 4~5컷 초근접 루프",
        "duration": "15~18초",
        "default_voice": "none:bgm",
        "default_emotion": "luxury_architect",
        "default_pace": "snappy",
        "default_engine": "site_zero_jitter",
        "default_source": "site",
        "autopilot_supported": True,
        "summary": "말·긴 자막 없이 하이엔드 마감 디테일 4~5컷을 16초 리듬으로 압축해 반복 재생을 유도",
        "best_for": "고급 현장(명지 엘크루·정관·안락 등) 하이엔드 마감력 각인",
    },
    {
        "rank": 14,
        "num": "13번 ★NEW",
        "id": "regret_top2_hook",
        "name": "구축 안 하고 후회한 인테리어 TOP 2 (902만뷰)",
        "platform_fit": "youtube",
        "platform_label": "📺 유튜브 적합",
        "platform_reason": "손실회피 훅+실거주 후회 2가지+댓글 논쟁 — 유튜브 쇼츠 알고리즘·상담 전환 최강",
        "badge": "📺 유튜브 적합",
        "ig_ok": False,
        "benchmark_views": 9023839,
        "benchmark_label": "902만회·댓글 1,840개 (요즘살림)",
        "woojin_views": 0,
        "upgrade_note": "2026-12-29 벤치마크 학습 — 0~2초 손실회피 훅 + 실거주 불편 2가지 해결 + 관련 롱폼 연결",
        "duration": "48~58초",
        "default_voice": "gemini:Kore",
        "default_emotion": "empathy_advice",
        "default_pace": "snappy",
        "default_engine": "site_zero_jitter",
        "default_source": "site",
        "autopilot_supported": True,
        "summary": "'구축아파트 안 하고 후회한 인테리어 2가지' 구조로 이탈을 막고 댓글 경험담·견적 문의를 유도",
        "best_for": "구축 아파트 실수요자 유입, 창호·단열·주방·욕실 핵심 공정 홍보",
    },
    {
        "rank": 15,
        "num": "14번 ★NEW",
        "id": "pro_trade_step_breakdown",
        "name": "현장 실무자 공정 순서·치수 해부 (목공·필름·타일)",
        "platform_fit": "youtube",
        "platform_label": "📺 유튜브 적합",
        "platform_reason": "1인칭 공정 Step 1→4 + 설명란 실무 치수 노트 — 유튜브 검색·저장·전문가 신뢰 특화",
        "badge": "📺 유튜브 적합",
        "ig_ok": False,
        "benchmark_views": 44532,
        "benchmark_label": "4.4만회 (인테리어목수 마리오)",
        "woojin_views": 0,
        "upgrade_note": "2026-12-29 벤치마크 학습 — 공정 순서 단계별 해부 + 설명란 '빠진 실무 치수/노하우' 텍스트 정리",
        "duration": "50~59초",
        "default_voice": "qwen:ceo_main",
        "default_emotion": "calm_expert",
        "default_pace": "standard",
        "default_engine": "site_zero_jitter",
        "default_source": "site",
        "autopilot_supported": True,
        "summary": "현장 실무자가 목공·보닥필름·창호·타일 시공 순서와 핵심 원리를 1분 안에 명쾌하게 해부",
        "best_for": "30년 건자재·시공 전문성 각인, 설명란 저장·구독 전환",
    },
    {
        "rank": 16,
        "num": "15번 ★NEW",
        "id": "physics_ab_3d_loop",
        "name": "3D 하자·물리 원리 A/B 실험 루프 (45.8만뷰 · BuildPedia형)",
        "platform_fit": "both",
        "platform_label": "🔥 유튜브+인스타 모두 적합",
        "platform_reason": "API 비용 0원 순수 Blender 3D + 단일 변수 A/B 실험 + 상하 2분할 비교 + 이중 무한루프 — 유튜브·인스타 완시청률 150%+ 폭발",
        "badge": "🔥 둘 다 적합",
        "ig_ok": True,
        "benchmark_views": 457966,
        "benchmark_label": "45.8만회 (구독자 238명 · 4일 만에 1,924배)",
        "woojin_views": 0,
        "upgrade_note": "2026-12-29 BuildPedia(9Xmz2DzAxqk) 심층 학습 — 고대비 시안 유체·냉기 시각화 + 1.9초 상하 분할 동시 비교 + 프레임·문장 이중 무한루프 + 1단어 골드 자막 + BGM 0% 물리 SFX",
        "duration": "24~27초",
        "default_voice": "gemini:Charon",
        "default_emotion": "calm_expert",
        "default_pace": "standard",
        "default_engine": "blender_cycles_only",
        "default_source": "detail3d",
        "autopilot_supported": False,
        "summary": "보이지 않는 물·냉기·냄새·응력을 형광 3D로 시각화하고, 작은 시공 디테일 1개 차이를 상하 분할 비교·이중 루프로 증명",
        "best_for": "싱크대 물끊기 홈·모서리 열교 단열·샤시 배수홀·욕실 트랩 등 비용 0원 고조회수 3D 시리즈",
    },
]

VOICES_CATALOG: list[dict[str, str]] = [
    {"id": "gemini:Kore", "name": "Gemini 3.8 여성 실장 (Kore · B안)", "tag": "추천 · 또렷·공감형", "engine": "gemini", "voice": "Kore"},
    {"id": "gemini:Charon", "name": "Gemini 3.8 건축가 남성 (Charon · 3D 표준)", "tag": "추천 · 신뢰·3D 전문", "engine": "gemini", "voice": "Charon"},
    {"id": "qwen:ceo_main", "name": "대표님 실제 목소리 (ceo_main · C-1안)", "tag": "로컬 GPU · 진정성 100%", "engine": "qwen", "voice": "ceo_main"},
    {"id": "qwen:insil_van_sig", "name": "인실반 시그니처 (insil_van_sig)", "tag": "1번 브이로그 오리지널", "engine": "qwen", "voice": "insil_van_sig"},
    {"id": "gemini:Aoede", "name": "Gemini 3.8 친근한 여성 (Aoede)", "tag": "부드러운 브이로그", "engine": "gemini", "voice": "Aoede"},
    {"id": "qwen:sister_songseokri", "name": "송석리 직원 목소리 (sister_songseokri)", "tag": "로컬 GPU · 밝은 여성", "engine": "qwen", "voice": "sister_songseokri"},
    {"id": "none:bgm", "name": "무음성 (전용 BGM / 물리 ASMR 전용)", "tag": "5·6·10번·룩북용", "engine": "none", "voice": ""},
]

EMOTIONS_CATALOG: list[dict[str, str]] = [
    {"id": "auto", "name": "🎯 포맷 맞춤 자동 감정", "desc": "선택한 스타일의 기본 최적 감정 톤 자동 적용"},
    {"id": "calm_expert", "name": "🏛️ 차분·신뢰 전문가", "desc": "세이프홈즈·건축가 스타일의 묵직하고 또렷한 팩트 톤"},
    {"id": "bright_vlog", "name": "✨ 밝고 통통 브이로그", "desc": "활기차고 친근하게 말을 거는 인실반 감성"},
    {"id": "empathy_advice", "name": "💬 현실 조언·소비자 공감", "desc": "후회 포인트에 공감하며 실전 체크리스트를 전하는 히로움 톤"},
    {"id": "punchy_hook", "name": "🔥 강렬·음슴체 업계비밀 훅", "desc": "썰스데이 스타일의 직설·반전·숫자 임팩트 강조"},
    {"id": "luxury_architect", "name": "🖤 럭셔리·절제 건축가", "desc": "과장 없이 묵직하고 세련된 하이엔드 3D 해설 톤"},
    {"id": "warm_family", "name": "🤍 따뜻·안심 상담 톤", "desc": "부모님 집·가족 리모델링에 어울리는 다정한 신뢰감"},
]

PACES_CATALOG: list[dict[str, str]] = [
    {"id": "slow_luxury", "name": "🐢 느리고 고급스럽게 (0.90×)", "desc": "여유로운 롱테이크·프리미엄 공간 감상·차분한 3D"},
    {"id": "standard", "name": "⚖️ 표준 안정 템포 (1.00×)", "desc": "가장 듣기 편한 균형 잡힌 기본 쇼츠 호흡"},
    {"id": "snappy", "name": "⚡ 빠르고 경쾌하게 (1.12×)", "desc": "시청 이탈률을 줄이는 속도감 있는 쇼츠·릴스 호흡"},
    {"id": "turbo", "name": "🚀 초고속 숏폼 호흡 (1.22×)", "desc": "썰스데이 1.5초/컷·꿀템 리스트·속사포 전개"},
]

ENGINES_CATALOG: list[dict[str, str]] = [
    {"id": "blender_omni_hybrid", "name": "Blender 3D 물리 뼈대 + Gemini Omni V2V 초실사 (공식 표준)", "cost": "최고 퀄리티 · Volka 피스/퍼티 + 5대 무결함 법칙"},
    {"id": "blender_cycles_only", "name": "Blender 5.3.1 순수 Cycles OPTIX 3D (인포그래픽 루프)", "cost": "API 비용 0원 · Engineering Shortcuts 스타일"},
    {"id": "nano_ai_hybrid", "name": "우리 현장 사진 + 나노바나나 AI 하자/비교 컷 하이브리드", "cost": "세이프홈즈·히로움·썰스데이·비포애프터 최적"},
    {"id": "site_zero_jitter", "name": "현장 실사 초고화질 무흔들림 (2× SSAA Bicubic + -bf 0)", "cost": "비용 0원 · 2분 고속 자동생산"},
]

HIROOM_TOPICS: list[dict[str, str]] = [
    {"id": "old_apt_5_regrets", "title": "[세이프홈즈형 추천] 1000% 후회하는 구축 아파트 인테리어 5가지 (+체크카드)", "angle": "덧창 vs 통샷시 · 홈파기 난방 · 주방 배수 역류 · 욕실 철거 누수 · 차가운 타일"},
    {"id": "contractor_never_do", "title": "[썰스데이형 추천] 인테리어 업자들이 자기 집엔 절대 안 하는 5가지", "angle": "조적 세면대/욕조 · 무몰딩 관리 · 올블랙 · 대면형 배관 이동 · 실링팬 소음"},
    {"id": "film_600", "title": "[제작완료] 필름 600만 원 썼는데 문 열면 10년 전 우리 집?!", "angle": "필름 견적 시 문틀 안쪽·샷시 외부·하지 작업 누락 함정 3가지"},
    {"id": "bathroom_regret", "title": "욕실 리모델링 500만 원 쓰고 6개월 만에 후회하는 3가지", "angle": "구배(물고임)·줄눈 오염·젠다이 실리콘 곰팡이 사전 체크법"},
    {"id": "kitchen_gap", "title": "리바트 주방 넣었는데 냉장고장 틈새·걸레받이 망하는 이유", "angle": "가전 실측 오차·도어 간섭·AS 정품 보증 확인 체크리스트"},
    {"id": "sash_draft", "title": "창호 천만 원 넘게 바꿨는데 겨울에 외풍 들어오는 집 특징", "angle": "우레탄폼 충진·실리콘 외부 코킹·터닝도어 기밀 가스켓 체크"},
]

DETAIL_3D_TOPICS: list[dict[str, str]] = [
    {"id": "ep03_volka_led", "title": "[Volka형 15초 추천] 무몰딩 천장 매립 라인 LED(PA-38) + 원테이크 거실 줌아웃", "status": "신규 제작 추천 1위"},
    {"id": "ep04_9mm_loop", "title": "[순수 3D 루프 추천] 9mm 슬림 문선 + 걸레받이 직각 조인 치수 원리 (비용 0원)", "status": "신규 제작 가능"},
    {"id": "ep05_jollycut_niche", "title": "[3D 하이브리드] 욕실 45도 졸리컷 타일 코너 + 방수 매립 샴푸 선반 + 간접등", "status": "신규 제작 가능"},
    {"id": "ep06_concealed_faucet", "title": "[3D 하이브리드] 벽체 매립 수전 바디 시공 + 2중 방수 + 600각 포세린 마감", "status": "신규 제작 가능"},
    {"id": "ep01_shadowgap", "title": "[EP.01 완료] 매립형 마이너스 걸레받이 + 히든 3000K 간접 LED", "status": "업로드 완료"},
    {"id": "ep02_hiddendoor", "title": "[EP.02 완료] 히든도어 매립 알루미늄 프레임 + 메쉬테이프 + 3D 경첩", "status": "업로드 완료"},
]


def _load_live_woojin_max_views() -> dict[str, int]:
    """Read latest @인실반 max views per format from youtube_stats_history.json."""
    for p in STATS_HIST_CANDIDATES:
        if p.exists():
            try:
                hist = json.loads(p.read_text(encoding="utf-8"))
                latest = sorted(hist.keys())[-1]
                best: dict[str, int] = {}
                for row in hist[latest]:
                    f = row.get("format") or ""
                    v = int(row.get("views") or 0)
                    if v > best.get(f, 0):
                        best[f] = v
                return best
            except Exception:
                pass
    return {}


def get_formats_with_live_data() -> list[dict[str, Any]]:
    live = _load_live_woojin_max_views()
    enriched: list[dict[str, Any]] = []
    for f in FORMATS_CATALOG:
        item = dict(f)
        if f["id"] in live and live[f["id"]] > item.get("woojin_views", 0):
            item["woojin_views"] = live[f["id"]]
        prev_file = PREVIEWS_DIR / f"{f['id']}.mp4"
        item["preview_url"] = f"/previews/{f['id']}.mp4" if prev_file.exists() else ""
        enriched.append(item)
    enriched.sort(key=lambda x: x["benchmark_views"], reverse=True)
    for idx, item in enumerate(enriched, start=1):
        item["rank"] = idx
    return enriched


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


JOBS_LOCK = threading.Lock()
ACTIVE_JOBS: dict[str, dict[str, Any]] = {}


def preview_random_pack(count: int = 3, rng: random.Random | None = None) -> list[dict[str, Any]]:
    """
    숏츠 제작 스튜디오 랜덤 3편 조합 미리보기:
    - 자동 생산 가능 포맷 중 서로 다른 3개 포맷 랜덤 선택
    - 실제 포트폴리오 현장 중 서로 다른 3개 현장 랜덤 선택
      (최근 21일 내 업로드·대기 중인 현장은 가능한 한 제외 — 중복 업로드 방지)
    """
    r = rng or random.SystemRandom()
    auto_fmts = [f for f in FORMATS_CATALOG if f.get("autopilot_supported")]
    all_projects = scan_projects()
    projects = [p for p in all_projects if p.get("photo_count", 0) >= 3] or all_projects
    try:
        from sns_safety_guard import get_recently_uploaded_slugs
        recent = set(get_recently_uploaded_slugs(platform="youtube").keys())
        fresh = [p for p in projects if p["slug"] not in recent]
        if len(fresh) >= count:
            projects = fresh
    except Exception:
        pass
    n = max(1, min(count, len(auto_fmts), len(projects)))
    picked_fmts = r.sample(auto_fmts, n)
    picked_projs = r.sample(projects, n)
    voice_by_id = {v["id"]: v for v in VOICES_CATALOG}
    em_by_id = {e["id"]: e for e in EMOTIONS_CATALOG}
    pc_by_id = {p["id"]: p for p in PACES_CATALOG}
    pack: list[dict[str, Any]] = []
    for idx, (f, p) in enumerate(zip(picked_fmts, picked_projs), 1):
        v = voice_by_id.get(f.get("default_voice", ""), VOICES_CATALOG[0])
        em = em_by_id.get(f.get("default_emotion", "auto"), EMOTIONS_CATALOG[0])
        pc = pc_by_id.get(f.get("default_pace", "standard"), PACES_CATALOG[0])
        pack.append({
            "slot": idx,
            "format_id": f["id"],
            "format_num": f.get("num", ""),
            "format_name": f.get("name", f["id"]),
            "badge": f.get("badge", ""),
            "site_slug": p["slug"],
            "site_title": p["title"],
            "site_location": p.get("location") or "부산",
            "site_area": p.get("area") or "",
            "voice_name": v.get("name", ""),
            "emotion_name": em.get("name", ""),
            "pace_name": pc.get("name", ""),
        })
    return pack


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
            "※ 3D 신규 단면(9·10·11번) · 세이프홈즈/썰스데이 AI 재연 컷 · 2번/6번 전용 빌드는\n"
            "오른쪽 [📋 안티 요청문 복사] 버튼을 눌러 채팅창에 붙여넣으시면\n"
            "선택한 속도·감정 + SNS 안전 규칙(v2026.12) 그대로 즉시 제작됩니다!"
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
    if upload_mode in ("youtube_safe_schedule", "youtube_then_ig_staggered") and site_slug:
        try:
            from sns_safety_guard import check_duplicate_upload
            dup_chk = check_duplicate_upload(platform="youtube", slug=site_slug)
            if dup_chk.get("blocked"):
                job_record["status"] = "blocked_duplicate"
                job_record["logs"].append(f"[중복 업로드 차단] {dup_chk['reason']}")
                job_file.write_text(json.dumps(job_record, ensure_ascii=False, indent=2), encoding="utf-8")
                with JOBS_LOCK:
                    ACTIVE_JOBS[job_id] = job_record
                return job_record
        except Exception:
            pass

    if upload_mode in ("youtube_safe_schedule", "youtube_then_ig_staggered"):
        cmd += ["--auto-upload", "--upload-engine", "api"]

    job_record["command"] = " ".join(cmd)
    job_record["status"] = "running"
    job_record["logs"].append(f"[SNS 안전 규칙 v2026.12 준수 자동 생산 시작]\n{' '.join(cmd)}")
    with JOBS_LOCK:
        ACTIVE_JOBS[job_id] = job_record

    def _worker() -> None:
        try:
            proc = subprocess.Popen(
                cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace", cwd=str(REPO_ROOT),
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


STUDIO_HTML = r"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>우진토탈하우징 통합 숏츠 관리센터 (조회수 순 · 2초 영상 미리보기)</title>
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
    --gold: #facc15;
    --red: #f87171;
    --text: #f3f4f6;
    --muted: #9aa3b2;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; font-family: "Malgun Gothic", "Pretendard", system-ui, sans-serif;
    background: var(--bg); color: var(--text); line-height: 1.48;
  }
  header {
    padding: 16px 24px; border-bottom: 1px solid var(--border);
    background: linear-gradient(135deg, #161922 0%, #1d1a17 100%);
    display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 12px;
  }
  header h1 { margin: 0; font-size: 19px; letter-spacing: -.3px; }
  header h1 span { color: var(--accent); }
  .pill {
    display: inline-block; padding: 3px 9px; border-radius: 999px;
    font-size: 11px; font-weight: 800; background: var(--accent-soft); color: var(--accent);
  }
  .pill.green { background: rgba(62,207,142,.15); color: var(--green); }
  .pill.blue { background: rgba(88,166,255,.15); color: var(--blue); }
  .pill.gold { background: rgba(250,204,21,.16); color: var(--gold); }
  .pill.red { background: rgba(248,113,113,.16); color: var(--red); }
  .pill.ig { background: rgba(244,114,182,.18); color: #f472b6; }
  .pill.yt { background: rgba(248,113,113,.18); color: #fca5a5; }
  .pill.both { background: rgba(62,207,142,.18); color: var(--green); }
  .tabs { display: flex; gap: 8px; flex-wrap: wrap; }
  .tab-btn {
    border: 1px solid var(--border); background: var(--card); color: var(--text);
    padding: 8px 15px; border-radius: 10px; cursor: pointer; font-weight: 700; font-size: 13px;
  }
  .tab-btn.active { background: var(--accent); color: #111; border-color: var(--accent); }

  main { max-width: 1500px; margin: 0 auto; padding: 18px 22px 48px; }
  .grid-main { display: grid; grid-template-columns: 1.55fr 1fr; gap: 20px; align-items: start; }
  @media (max-width: 1060px) { .grid-main { grid-template-columns: 1fr; } }

  .section {
    background: var(--panel); border: 1px solid var(--border); border-radius: 16px;
    padding: 16px 18px; margin-bottom: 16px;
  }
  .section-head {
    display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 8px; margin-bottom: 12px;
  }
  .step-num {
    display: inline-flex; align-items: center; justify-content: center;
    width: 26px; height: 26px; border-radius: 8px; background: var(--accent); color: #111;
    font-weight: 800; font-size: 13px; margin-right: 8px;
  }
  .section h2 { margin: 0; font-size: 15.5px; display: flex; align-items: center; }
  .subhead { font-size: 13px; font-weight: 800; color: var(--accent); margin: 15px 0 8px; }

  /* Format Video Preview Cards */
  .fmt-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(310px, 1fr)); gap: 11px; }
  .fmt-card {
    display: flex; gap: 12px; align-items: stretch;
    background: var(--card); border: 1.5px solid var(--border); border-radius: 13px;
    padding: 10px; cursor: pointer; transition: .15s ease;
  }
  .fmt-card:hover { background: var(--card-hover); border-color: #4b556b; }
  .fmt-card.selected { border-color: var(--accent); background: rgba(229,147,72,.11); box-shadow: 0 0 0 1px var(--accent); }
  .vid-wrap {
    position: relative; width: 74px; min-width: 74px; height: 132px;
    border-radius: 9px; overflow: hidden; background: #0a0c10; border: 1px solid #2f3646;
  }
  .vid-wrap video { width: 100%; height: 100%; object-fit: cover; display: block; }
  .vid-zoom-btn {
    position: absolute; bottom: 4px; right: 4px; background: rgba(0,0,0,.72); color: #fff;
    border: 1px solid rgba(255,255,255,.22); border-radius: 6px; padding: 2px 5px;
    font-size: 10px; font-weight: 700; cursor: pointer;
  }
  .vid-zoom-btn:hover { background: var(--accent); color: #111; }
  .fmt-body { flex: 1; min-width: 0; display: flex; flex-direction: column; justify-content: space-between; }
  .fmt-badges { display: flex; flex-wrap: wrap; gap: 4px; align-items: center; margin-bottom: 4px; }
  .fmt-title { font-weight: 800; font-size: 13.5px; margin-bottom: 3px; }
  .fmt-views { font-size: 11.5px; color: var(--gold); font-weight: 700; margin-bottom: 4px; }
  .fmt-desc { font-size: 11.4px; color: var(--muted); display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
  .fmt-up { font-size: 10.8px; color: var(--green); margin-top: 4px; }

  .card-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 9px; }
  .card-grid.compact { grid-template-columns: repeat(auto-fill, minmax(190px, 1fr)); }
  .card {
    background: var(--card); border: 1.5px solid var(--border); border-radius: 11px;
    padding: 10px 12px; cursor: pointer; transition: .15s ease;
  }
  .card:hover { background: var(--card-hover); border-color: #465066; }
  .card.selected { border-color: var(--accent); background: rgba(229,147,72,.12); box-shadow: 0 0 0 1px var(--accent); }
  .card-title { font-weight: 800; font-size: 13px; margin-bottom: 3px; }
  .card-desc { font-size: 11.5px; color: var(--muted); }

  .source-tabs { display: flex; gap: 7px; margin-bottom: 11px; flex-wrap: wrap; }
  .src-tab {
    padding: 6px 12px; border-radius: 9px; border: 1px solid var(--border);
    background: var(--card); color: var(--muted); cursor: pointer; font-weight: 700; font-size: 12px;
  }
  .src-tab.active { background: #293142; color: var(--text); border-color: var(--blue); }

  select, input[type="text"] {
    width: 100%; background: #101319; color: var(--text); border: 1px solid var(--border);
    border-radius: 10px; padding: 9px 11px; font-size: 13px; font-family: inherit;
  }
  select:focus, input:focus { outline: none; border-color: var(--accent); }
  label { display: block; font-size: 12px; color: var(--muted); margin: 9px 0 4px; font-weight: 700; }

  .sticky-panel { position: sticky; top: 14px; }
  .selected-preview-box {
    display: flex; gap: 12px; align-items: center; background: #12151c;
    border: 1px solid var(--border); border-radius: 12px; padding: 10px; margin-bottom: 12px;
  }
  .selected-preview-box video { width: 84px; height: 150px; border-radius: 9px; object-fit: cover; background: #000; }
  .prompt-box {
    background: #0c0e13; border: 1px solid var(--border); border-radius: 11px;
    padding: 12px; font-family: Consolas, "Malgun Gothic", monospace; font-size: 12.2px;
    white-space: pre-wrap; color: #f6e7d8; min-height: 200px; line-height: 1.55;
  }
  .btn-row { display: grid; grid-template-columns: 1fr 1fr; gap: 9px; margin-top: 11px; }
  .btn { border: none; border-radius: 10px; padding: 11px 13px; font-weight: 800; font-size: 13.5px; cursor: pointer; }
  .btn-primary { background: var(--accent); color: #111; }
  .btn-run { background: var(--green); color: #0b1610; }

  .safety-card {
    background: #12171e; border: 1px solid #263447; border-radius: 13px;
    padding: 12px 14px; margin-bottom: 12px; font-size: 12px;
  }
  .safety-row { display: flex; justify-content: space-between; align-items: center; padding: 3.5px 0; border-bottom: 1px dashed #232b38; }
  .safety-row:last-child { border-bottom: none; }
  .safety-k { color: var(--muted); }
  .safety-v { font-weight: 700; color: var(--text); text-align: right; }

  .log-box {
    margin-top: 11px; background: #0a0c10; border: 1px solid var(--border); border-radius: 10px;
    padding: 10px 12px; font-family: Consolas, monospace; font-size: 12px; color: #a7f3d0;
    max-height: 190px; overflow-y: auto; white-space: pre-wrap; display: none;
  }

  table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
  th, td { border-bottom: 1px solid var(--border); padding: 9px 8px; text-align: left; vertical-align: middle; }
  th { color: var(--accent); background: #13161d; position: sticky; top: 0; z-index: 2; }
  tr:hover td { background: rgba(255,255,255,.025); }
  .tbl-vid { width: 54px; height: 96px; border-radius: 7px; object-fit: cover; background: #000; display: block; border: 1px solid #2e3545; }

  /* Preview Lightbox Modal */
  .modal-bg {
    position: fixed; inset: 0; background: rgba(0,0,0,.78); display: flex;
    align-items: center; justify-content: center; z-index: 999; padding: 18px;
  }
  .modal-box {
    background: var(--panel); border: 1px solid var(--border); border-radius: 18px;
    padding: 18px; max-width: 560px; width: 100%; display: flex; gap: 18px; align-items: center;
  }
  .modal-box video { width: 225px; height: 400px; border-radius: 12px; object-fit: cover; background: #000; flex-shrink: 0; }
  .hidden { display: none !important; }
  .toast {
    position: fixed; bottom: 24px; right: 24px; background: var(--green); color: #091610;
    padding: 11px 18px; border-radius: 12px; font-weight: 800; font-size: 13px;
    box-shadow: 0 8px 24px rgba(0,0,0,.45); opacity: 0; pointer-events: none; transition: .2s; z-index: 1000;
  }
  .toast.show { opacity: 1; }
</style>
</head>
<body>
<header>
  <div>
    <h1>🎬 우진토탈하우징 <span>통합 숏츠 관리센터</span></h1>
    <div style="font-size:12px;color:var(--muted);margin-top:2px;">
      조회수 높은 순 12대 포맷 · 2.8초 실시간 영상 미리보기 · 속도/감정 제어 · 🛡️ SNS 안전 운영 규칙(v2026.12)
    </div>
  </div>
  <div class="tabs">
    <button class="tab-btn active" onclick="switchView('builder', this)">🎛️ 숏츠 맞춤 제작기</button>
    <button class="tab-btn" onclick="switchView('matrix', this)">📊 조회수 순 12대 포맷 표</button>
  </div>
</header>

<main>
  <div id="view-builder" class="grid-main">
    <div>
      <!-- STEP 1: VIEW-RANKED VIDEO PREVIEW CARDS -->
      <div class="section">
        <div class="section-head">
          <h2><span class="step-num">1</span> 소재 · 포맷 선택 (12종 · 3대 채널 분류 · 2.8초 영상 미리보기)</h2>
          <div class="source-tabs" style="margin:0;">
            <button class="src-tab active" id="sort-bench" onclick="setSort('benchmark')">🔥 벤치마크 조회수 순</button>
            <button class="src-tab" id="sort-woojin" onclick="setSort('woojin')">📈 우리 @인실반 조회수 순</button>
          </div>
        </div>
        <div class="source-tabs" style="margin-bottom:10px;">
          <button class="src-tab active" data-pfit="all" onclick="setPlatformFilter('all')">전체 (12)</button>
          <button class="src-tab" data-pfit="instagram" onclick="setPlatformFilter('instagram')">📸 인스타 적합 (3)</button>
          <button class="src-tab" data-pfit="youtube" onclick="setPlatformFilter('youtube')">📺 유튜브 적합 (4)</button>
          <button class="src-tab" data-pfit="both" onclick="setPlatformFilter('both')">🔥 둘 다 적합 (5)</button>
        </div>
        <div id="format-grid" class="fmt-grid"></div>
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
          <h2><span class="step-num">3</span> 콘텐츠 소스 선택 (현장 / 히로움·세이프홈즈 / 3D 시공 단면)</h2>
        </div>
        <div class="source-tabs">
          <button class="src-tab active" data-src="site" onclick="setSourceMode('site')">🏠 우리 시공 현장 (<span id="site-count">0</span>개)</button>
          <button class="src-tab" data-src="hiroom" onclick="setSourceMode('hiroom')">📝 소비자 공감·하자경고·썰 주제</button>
          <button class="src-tab" data-src="detail3d" onclick="setSourceMode('detail3d')">📐 3D 시공 단면 디테일</button>
        </div>

        <div id="src-site">
          <label>현장 검색</label>
          <input type="text" id="site-search" placeholder="예: 명지, 정관, 울산, 사하, 욕실, 34평..." oninput="renderSites()">
          <label>시공 현장 선택</label>
          <select id="site-select" size="5" onchange="updatePrompt()"></select>
        </div>

        <div id="src-hiroom" class="hidden">
          <label>고조회수 공감·하자경고·업계비밀 주제 선택</label>
          <select id="hiroom-select" onchange="updatePrompt()"></select>
          <label>또는 블로그 URL / 직접 입력 주제 (선택)</label>
          <input type="text" id="hiroom-custom" placeholder="예: https://m.blog.naver.com/hellojvv/... 또는 '욕실 줄눈 vs 에폭시 후회 비교'" oninput="updatePrompt()">
        </div>

        <div id="src-detail3d" class="hidden">
          <label>3D 시공 단면 주제 선택 (Volka·Engineering Shortcuts·5대 법칙 적용)</label>
          <select id="detail3d-select" onchange="updatePrompt()"></select>
          <label>또는 신규 3D 시공 단면 직접 입력 (선택)</label>
          <input type="text" id="detail3d-custom" placeholder="예: 시스템 에어컨 무몰딩 단내림 + 간접 등박스 3D 단면" oninput="updatePrompt()">
        </div>

        <label>추가 요청사항 / 강조 포인트 (선택)</label>
        <input type="text" id="extra-note" placeholder="예: 엔딩 5줄 체크카드 추가, 현대리바트 AS 강조, 음슴체로..." oninput="updatePrompt()">
      </div>

      <!-- STEP 4: ENGINE + PACE + SAFE UPLOAD -->
      <div class="section">
        <div class="section-head">
          <h2><span class="step-num">4</span> 영상 방식 · 영상 속도 · 안전 업로드 선택</h2>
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
        <div class="section-head" style="margin-bottom:6px;">
          <strong style="font-size:13px;">🛡️ SNS 안전 운영 규칙 (v2026.12) 실시간 가드</strong>
          <span id="safety-badge" class="pill green">정상 가동</span>
        </div>
        <div class="safety-row"><span class="safety-k">업로드 경로</span><span class="safety-v" style="color:var(--green);">공식 API 전용 (브라우저 RPA 차단)</span></div>
        <div class="safety-row"><span class="safety-k">유튜브 다음 안전 예약</span><span id="sf-yt-next" class="safety-v">-</span></div>
        <div class="safety-row"><span class="safety-k">인스타 교차 시차 (+2~4h)</span><span id="sf-ig-next" class="safety-v">-</span></div>
        <div class="safety-row"><span class="safety-k">인스타 해시태그·AI 고지</span><span class="safety-v">최대 5개 엄격 제한 · AI 라벨 ON</span></div>
      </div>

      <div class="section">
        <div class="section-head">
          <h2>⚡ 선택 포맷 미리보기 &amp; 원클릭 실행</h2>
          <span id="channel-badge" class="pill green">유튜브 + 인스타</span>
        </div>
        <div id="selected-preview-box" class="selected-preview-box">
          <video id="sel-video" autoplay muted loop playsinline></video>
          <div style="flex:1;min-width:0;">
            <div id="sel-rank" class="pill gold" style="margin-bottom:5px;">🏆 1위</div>
            <div id="sel-title" style="font-weight:800;font-size:14px;margin-bottom:4px;"></div>
            <div id="sel-views" style="font-size:12px;color:var(--gold);font-weight:700;margin-bottom:4px;"></div>
            <div id="sel-upgrade" style="font-size:11.5px;color:var(--green);"></div>
          </div>
        </div>
        <div id="prompt-preview" class="prompt-box"></div>
        <div class="btn-row">
          <button class="btn btn-primary" onclick="copyPrompt()">📋 안티 요청문 복사</button>
          <button class="btn btn-run" onclick="runNow()">🚀 바로 자동 생산 실행</button>
        </div>
        <div id="job-log" class="log-box"></div>
      </div>
    </div>
  </div>

  <!-- VIEW 2: MATRIX TABLE WITH LIVE 2.8s VIDEO PREVIEWS -->
  <div id="view-matrix" class="section hidden">
    <div class="section-head">
      <h2>📊 우진토탈하우징 12대 숏츠 포맷 (조회수 순 · 2.8초 실시간 미리보기)</h2>
      <span class="pill">행 클릭 시 해당 포맷 즉시 선택</span>
    </div>
    <div style="overflow-x:auto;">
      <table>
        <thead>
          <tr>
            <th>순위</th><th>2초 미리보기</th><th>포맷명</th><th>조회수 분석</th><th>채널</th><th>길이·속도</th><th>업그레이드 포인트 &amp; 추천 용도</th>
          </tr>
        </thead>
        <tbody id="matrix-body"></tbody>
      </table>
    </div>
  </div>
</main>

<!-- PREVIEW MODAL -->
<div id="modal-bg" class="modal-bg hidden" onclick="closeModal(event)">
  <div class="modal-box" onclick="event.stopPropagation()">
    <video id="modal-video" autoplay muted loop playsinline controls></video>
    <div style="flex:1;">
      <div id="modal-rank" class="pill gold" style="margin-bottom:8px;"></div>
      <h3 id="modal-title" style="margin:0 0 8px;font-size:17px;"></h3>
      <div id="modal-views" style="color:var(--gold);font-weight:700;font-size:13px;margin-bottom:8px;"></div>
      <p id="modal-desc" style="font-size:13px;color:var(--muted);margin:0 0 10px;"></p>
      <div id="modal-up" style="font-size:12.5px;color:var(--green);margin-bottom:14px;"></div>
      <div class="btn-row">
        <button class="btn btn-primary" onclick="chooseModalFormat()">이 스타일 선택</button>
        <button class="btn" style="background:var(--card);color:var(--text);" onclick="closeModal()">닫기</button>
      </div>
    </div>
  </div>
</div>

<div id="toast" class="toast">복사되었습니다!</div>

<script>
let DATA = null;
let SAFETY = null;
let SORT_MODE = 'benchmark';
let PLATFORM_FILTER = 'all';
let MODAL_FMT_ID = null;
const STATE = {
  format_id: 'formatB_3d_hybrid',
  voice_id: 'gemini:Charon',
  emotion_id: 'luxury_architect',
  pace_id: 'standard',
  source_mode: 'detail3d',
  site_slug: '',
  hiroom_id: 'old_apt_5_regrets',
  detail3d_id: 'ep03_volka_led',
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
}

function getSortedFormats() {
  let arr = [...DATA.formats];
  if (PLATFORM_FILTER !== 'all') {
    arr = arr.filter(x => x.platform_fit === PLATFORM_FILTER);
  }
  if (SORT_MODE === 'woojin') {
    arr.sort((a, b) => (b.woojin_views - a.woojin_views) || (b.benchmark_views - a.benchmark_views));
  } else {
    arr.sort((a, b) => b.benchmark_views - a.benchmark_views);
  }
  return arr;
}

function setPlatformFilter(pf) {
  PLATFORM_FILTER = pf || 'all';
  document.querySelectorAll('[data-pfit]').forEach(b => b.classList.toggle('active', b.dataset.pfit === PLATFORM_FILTER));
  renderFormatsAndMatrix();
}

function platformPillCls(fit) {
  if (fit === 'instagram') return 'ig';
  if (fit === 'youtube') return 'yt';
  return 'both';
}

function setSort(mode) {
  SORT_MODE = mode;
  document.getElementById('sort-bench').classList.toggle('active', mode === 'benchmark');
  document.getElementById('sort-woojin').classList.toggle('active', mode === 'woojin');
  renderFormatsAndMatrix();
}

function rankMedal(idx) {
  if (idx === 1) return '🏆 1위';
  if (idx === 2) return '🥈 2위';
  if (idx === 3) return '🥉 3위';
  return `${idx}위`;
}

function renderSafety() {
  if (!SAFETY) return;
  const yt = SAFETY.youtube, ig = SAFETY.instagram;
  const badge = document.getElementById('safety-badge');
  const blocked = yt.status !== 'active' || ig.status !== 'active';
  badge.textContent = blocked ? `주의 (${yt.status}/${ig.status})` : '정상 가동 (v2026.12)';
  badge.className = 'pill ' + (blocked ? 'red' : 'green');
  document.getElementById('sf-yt-next').textContent = yt.next_safe_publish_kst;
  document.getElementById('sf-ig-next').textContent = ig.next_cross_publish_kst;
}

function showToast(msg) {
  const el = document.getElementById('toast');
  el.textContent = msg; el.classList.add('show');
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

function openModal(id, ev) {
  if (ev) ev.stopPropagation();
  const f = DATA.formats.find(x => x.id === id);
  if (!f) return;
  MODAL_FMT_ID = id;
  document.getElementById('modal-video').src = f.preview_url;
  document.getElementById('modal-rank').textContent = `${rankMedal(f.rank)} · ${f.num}`;
  document.getElementById('modal-title').textContent = f.name;
  document.getElementById('modal-views').textContent = `벤치마크 ${f.benchmark_label}` + (f.woojin_views ? ` · @인실반 ${f.woojin_views.toLocaleString()}회` : '');
  document.getElementById('modal-desc').textContent = f.summary;
  document.getElementById('modal-up').textContent = `✨ ${f.upgrade_note}`;
  document.getElementById('modal-bg').classList.remove('hidden');
}

function closeModal() { document.getElementById('modal-bg').classList.add('hidden'); }
function chooseModalFormat() { if (MODAL_FMT_ID) selectFormat(MODAL_FMT_ID); closeModal(); }

function setSourceMode(mode) { STATE.source_mode = mode; renderSourceTabs(); updatePrompt(); }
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
    STATE.site_slug = list[0].slug; sel.value = STATE.site_slug;
  }
  updatePrompt();
}

function renderFormatsAndMatrix() {
  const sorted = getSortedFormats();
  document.getElementById('format-grid').innerHTML = sorted.map((f, i) => `
    <div class="fmt-card ${STATE.format_id === f.id ? 'selected' : ''}" onclick="selectFormat('${f.id}')">
      <div class="vid-wrap">
        <video src="${f.preview_url}" autoplay muted loop playsinline preload="metadata"></video>
        <button class="vid-zoom-btn" onclick="openModal('${f.id}', event)">🔍</button>
      </div>
      <div class="fmt-body">
        <div>
          <div class="fmt-badges">
            <span class="pill gold">${rankMedal(i+1)}</span>
            <span class="pill">${f.num}</span>
            <span class="pill ${platformPillCls(f.platform_fit)}">${f.badge}</span>
          </div>
          <div class="fmt-title">${f.name}</div>
          <div class="fmt-views">🔥 ${f.benchmark_label}${f.woojin_views ? ` · 우리 ${f.woojin_views.toLocaleString()}회` : ''}</div>
          <div class="fmt-desc">${f.platform_reason || f.summary}</div>
        </div>
        <div class="fmt-up">✨ ${f.upgrade_note}</div>
      </div>
    </div>
  `).join('');

  document.getElementById('matrix-body').innerHTML = sorted.map((f, i) => {
    const pc = DATA.paces.find(x => x.id === f.default_pace);
    return `<tr style="cursor:pointer" onclick="selectFormat('${f.id}');switchView('builder', document.querySelector('.tab-btn'));">
      <td><span class="pill gold">${rankMedal(i+1)}</span><br><span style="font-size:11px;color:var(--muted);">${f.num}</span></td>
      <td><video class="tbl-vid" src="${f.preview_url}" autoplay muted loop playsinline onclick="openModal('${f.id}', event)"></video></td>
      <td><b>${f.name}</b><br><span style="color:var(--muted);font-size:11px;">${f.id}</span></td>
      <td><b style="color:var(--gold);">${f.benchmark_label}</b>${f.woojin_views ? `<br><span style="color:var(--green);font-size:11.5px;">@인실반 ${f.woojin_views.toLocaleString()}회</span>` : ''}</td>
      <td><span class="pill ${platformPillCls(f.platform_fit)}">${f.badge}</span><div style="font-size:10.5px;color:var(--muted);margin-top:3px;">${f.platform_reason || ''}</div></td>
      <td>${f.duration}<br><span style="color:var(--muted);font-size:11px;">${pc ? pc.name : ''}</span></td>
      <td><span style="color:var(--green);font-size:11.8px;">✨ ${f.upgrade_note}</span><br>${f.summary}<br><span style="color:var(--accent);font-size:11.5px;">추천: ${f.best_for}</span></td>
    </tr>`;
  }).join('');
}

function renderAll() {
  renderFormatsAndMatrix();

  document.getElementById('voice-grid').innerHTML = DATA.voices.map(v => `
    <div class="card ${STATE.voice_id === v.id ? 'selected' : ''}" onclick="STATE.voice_id='${v.id}';renderAll();">
      <div class="card-title">${v.name}</div>
      <div class="card-desc">${v.tag}</div>
    </div>
  `).join('');

  document.getElementById('emotion-grid').innerHTML = DATA.emotions.map(em => `
    <div class="card ${STATE.emotion_id === em.id ? 'selected' : ''}" onclick="STATE.emotion_id='${em.id}';renderAll();">
      <div class="card-title">${em.name}</div>
      <div class="card-desc">${em.desc}</div>
    </div>
  `).join('');

  document.getElementById('engine-grid').innerHTML = DATA.engines.map(e => `
    <div class="card ${STATE.engine_id === e.id ? 'selected' : ''}" onclick="STATE.engine_id='${e.id}';renderAll();">
      <div class="card-title">${e.name}</div>
      <div class="card-desc">${e.cost}</div>
    </div>
  `).join('');

  document.getElementById('pace-grid').innerHTML = DATA.paces.map(pc => `
    <div class="card ${STATE.pace_id === pc.id ? 'selected' : ''}" onclick="STATE.pace_id='${pc.id}';renderAll();">
      <div class="card-title">${pc.name}</div>
      <div class="card-desc">${pc.desc}</div>
    </div>
  `).join('');

  document.getElementById('hiroom-select').innerHTML = DATA.hiroom_topics.map(h =>
    `<option value="${h.id}" ${h.id===STATE.hiroom_id?'selected':''}>${h.title} — ${h.angle}</option>`
  ).join('');
  document.getElementById('detail3d-select').innerHTML = DATA.detail3d_topics.map(d =>
    `<option value="${d.id}" ${d.id===STATE.detail3d_id?'selected':''}>${d.title} (${d.status})</option>`
  ).join('');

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

  // Update live selected preview box
  const sv = document.getElementById('sel-video');
  if (sv.getAttribute('src') !== f.preview_url) sv.setAttribute('src', f.preview_url);
  document.getElementById('sel-rank').textContent = `${rankMedal(f.rank)} · ${f.num}`;
  document.getElementById('sel-title').textContent = f.name;
  document.getElementById('sel-views').textContent = `🔥 ${f.benchmark_label}` + (f.woojin_views ? ` · 우리 ${f.woojin_views.toLocaleString()}회` : '');
  document.getElementById('sel-upgrade').textContent = `✨ ${f.upgrade_note}`;

  let srcDesc = '';
  if (STATE.source_mode === 'site') {
    srcDesc = proj ? `우리 시공 현장 — ${proj.title} (${proj.slug}, 사진 ${proj.photo_count}장)` : selSite;
  } else if (STATE.source_mode === 'hiroom') {
    srcDesc = hCustom ? `공감·하자경고·썰 주제(직접입력) — ${hCustom}` : `${hObj.title} (${hObj.angle})`;
  } else {
    srcDesc = dCustom ? `3D 시공 단면(직접입력) — ${dCustom}` : `3D 시공 단면 — ${dObj.title}`;
  }

  const upMap = {
    preview_only: '영상 먼저 제작·미리보기 확인 후 안전 업로드 진행',
    youtube_safe_schedule: '공식 YouTube Data API v3 비공개 검수 예약 (6~24시간 뒤 · ±7~23분 지터 · 새벽 차단 · AI 고지)',
    youtube_then_ig_staggered: '유튜브 공식 API 예약 → 인스타 Graph API +2~4시간 교차 시차 발행 (해시태그 ≤5개)',
  };

  const badge = document.getElementById('channel-badge');
  badge.textContent = f.platform_label || f.badge;
  badge.className = 'pill ' + platformPillCls(f.platform_fit);

  const lines = [
    `[우진토탈하우징 숏츠 제작 요청]`,
    `1. 포맷/소재: ${rankMedal(f.rank)} ${f.num} ${f.name} (${f.id})`,
    `2. 채널 적합도: ${f.platform_label || f.badge} — ${f.platform_reason || ''}`,
    `3. 목소리: ${v.name}`,
    `4. 목소리 감정/말투: ${em.name} (${em.id})`,
    `5. 영상 속도/호흡: ${pc.name} (${pc.id})`,
    `6. 콘텐츠 소스: ${srcDesc}`,
    `7. 영상 방식: ${e.name}`,
    `8. 안전 업로드(v2026.12): ${upMap[STATE.upload_mode]}`,
    `🛡️ 안전 운영 규칙: SNS Automation Safety Rules v2026.12 적용 (공식 API 전용 · RPA 금지 · AI 고지 · Circuit Breaker)`,
  ];
  if (extra) lines.push(`※ 추가 요청: ${extra}`);
  return lines.join('\n');
}

function updatePrompt() {
  if (!DATA) return;
  document.getElementById('prompt-preview').textContent = buildPromptText();
}

async function copyPrompt() {
  const txt = buildPromptText();
  try { await navigator.clipboard.writeText(txt); showToast('안티 요청문이 클립보드에 복사되었습니다!'); }
  catch {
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

    def _serve_video(self, path: Path) -> None:
        if not path.exists() or not path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        total = path.stat().st_size
        rng = self.headers.get("Range")
        start, end = 0, total - 1
        status = HTTPStatus.OK
        if rng and rng.startswith("bytes="):
            parts = rng.replace("bytes=", "").split("-")
            if parts[0]:
                start = int(parts[0])
            if len(parts) > 1 and parts[1]:
                end = min(total - 1, int(parts[1]))
            status = HTTPStatus.PARTIAL_CONTENT
        length = end - start + 1
        self.send_response(status)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "public, max-age=3600")
        if status == HTTPStatus.PARTIAL_CONTENT:
            self.send_header("Content-Range", f"bytes {start}-{end}/{total}")
        self.send_header("Content-Length", str(length))
        self.end_headers()
        with path.open("rb") as f:
            f.seek(start)
            self.wfile.write(f.read(length))

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            raw = STUDIO_HTML.encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
        elif path.startswith("/previews/") and path.endswith(".mp4"):
            fname = Path(path).name
            self._serve_video(PREVIEWS_DIR / fname)
        elif path == "/api/catalog":
            self._send_json({
                "formats": get_formats_with_live_data(),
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
        else:
            self.send_error(HTTPStatus.NOT_FOUND)


def main() -> None:
    parser = argparse.ArgumentParser(description="우진토탈하우징 통합 숏츠 관리센터 (조회수 순 12대 포맷 · 2.8초 영상 미리보기)")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    url = f"http://127.0.0.1:{args.port}/"
    server = ThreadingHTTPServer(("127.0.0.1", args.port), StudioHandler)
    print(f"=== 우진토탈하우징 통합 숏츠 관리센터 실행 중: {url} ===", flush=True)
    if not args.no_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n관리센터 서버를 종료합니다.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
