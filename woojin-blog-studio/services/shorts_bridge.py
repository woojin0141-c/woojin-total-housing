"""
Shorts Studio Bridge Service (`shorts-pipeline` -> 우진토탈하우징 통합관리센터 v4.1, port 8766).

Safely wraps `shorts-pipeline/` for unified Control Center operation:
  - Status & environment audit (FFmpeg, YouTube OAuth/Token, Windows Scheduled Task autopilot,
    today's 0/3 KST publishes, PT `videos.insert` remaining bucket, safety circuit breaker).
  - Project & source scanning (`D:\\숏츠`, `_daily_reports`, `shorts-pipeline/output`, plus
    dynamic 39+ homepage projects prioritizing Blog GREEN with 0 YouTube videos).
  - Pre-upload / pre-render Quality Gate preview (`config/woojin_quality_rules.json` SSOT:
    7대 typos auto-fix, legacy `동래점` strip, mandatory UTM conversion block, <=5 hashtags).
  - Non-blocking background job queue for rendering (`daily_shorts_autopilot.py`) and
    safe single-item API upload (`youtube_uploader.py`, official YouTube Data API v3 only).
  - Path-traversal-safe MP4 / cover thumbnail / `upload_info*.txt` media catalog & streaming.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import locale
import os
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.db import REPO_DIR, get_conn, write_tx
from core.quality_rules import apply_typo_fixes, detect_typos, load_quality_rules
from services.project_sync import build_3channel_roi_matrix

KST = dt.timezone(dt.timedelta(hours=9))
PT = dt.timezone(dt.timedelta(hours=-8))

SHORTS_PIPELINE_DIR = Path(REPO_DIR) / "shorts-pipeline"
SHORTS_VENV_PYTHON = SHORTS_PIPELINE_DIR / ".venv" / "Scripts" / "python.exe"
SHORTS_OUTPUT_DIR = SHORTS_PIPELINE_DIR / "output"
SHORTS_PREVIEWS_DIR = SHORTS_PIPELINE_DIR / "preview_clips"
SHORTS_JOBS_DIR = SHORTS_OUTPUT_DIR / "_studio_jobs"
SHORTS_PUBLIC_IMG_DIR = Path(REPO_DIR) / "public" / "images" / "projects"

SHORTS_SOURCE_ROOT = Path(os.getenv("WOOJIN_SHORTS_ROOT", r"D:\숏츠"))
SHORTS_REPORTS_ROOT = Path(
    os.getenv(
        "WOOJIN_REPORTS_ROOT",
        str(SHORTS_SOURCE_ROOT / "_daily_reports")
        if SHORTS_SOURCE_ROOT.exists()
        else str(SHORTS_OUTPUT_DIR / "_daily_reports"),
    )
)
SAFETY_STATE_PATH = Path(
    os.getenv("WOOJIN_SHORTS_SAFETY_STATE", str(SHORTS_REPORTS_ROOT / "sns_safety_state.json"))
)
AUTOPILOT_TASK_NAME = "WoojinDailyShortsAutopilot"
YT_VIDEOS_INSERT_DAILY_CAP = 100
DAILY_PUBLISH_TARGET = 3

# 12 Elite Non-Duplicate Formats Ranked by Proven Views (2026-12-26 Volka/Engineering/SafeHomes/Ssul Upgrade)
SHORTS_FORMATS: List[Dict[str, Any]] = [
    {
        "rank": 1, "id": "formatB_3d_hybrid", "num": "9번 ★업그레이드", "name": "3D 시공 단면 하이브리드 (Volka 기법 통합)",
        "badge": "유튜브+인스타", "igOk": True, "autopilot": False, "duration": "24초 (12초×2)",
        "benchmarkViews": 12700000, "benchmarkLabel": "1,270만회 (3D 단면 1위)", "woojinViews": 0,
        "upgradeNote": "Volka 회전 매립 피스 + 헤라 없는 Z-축 퍼티 와이프 + 5대 무결함 법칙 통합",
        "summary": "Blender 5.3.1 OPTIX 3D 물리 뼈대 + Gemini Omni V2V 초실사 + 물리 ASMR (3대 브랜드 조건 잠금)",
        "bestFor": "하이엔드 기술력 각인 (마이너스 걸레받이·히든도어·커튼박스 LED)",
        "defaultVoice": "gemini:Charon", "defaultEmotion": "luxury_architect", "defaultPace": "standard", "defaultEngine": "blender_omni_hybrid", "defaultSource": "detail3d",
    },
    {
        "rank": 2, "id": "before_after_detail_loop", "num": "6번", "name": "15초 비포애프터 무한루프",
        "badge": "유튜브+인스타", "igOk": True, "autopilot": False, "duration": "15~18초",
        "benchmarkViews": 5880000, "benchmarkLabel": "588만회 (글로벌 루프)", "woojinViews": 633,
        "upgradeNote": "2× SSAA 무흔들림 + AI 비포/애프터 비교",
        "summary": "자막·말 0%! BEFORE→AFTER 초단편 반전 반복으로 완시청률 150%+ 노리는 글로벌 포맷",
        "bestFor": "시공 전/후 극적 대비, 인스타 감성 피드",
        "defaultVoice": "none:bgm", "defaultEmotion": "auto", "defaultPace": "snappy", "defaultEngine": "nano_ai_hybrid", "defaultSource": "site",
    },
    {
        "rank": 3, "id": "volka_15s_3d_asmr", "num": "10번 ★NEW", "name": "Volka형 15초 원테이크 3D ASMR",
        "badge": "유튜브+인스타", "igOk": True, "autopilot": False, "duration": "15~18초",
        "benchmarkViews": 2065947, "benchmarkLabel": "206.6만회 (Volka 실측)", "woojinViews": 0,
        "upgradeNote": "신규 추가 — 무나레이션·자막 0줄 + 물리 SFX → 점등 비트드롭 & 거실 1-Take 줌아웃",
        "summary": "단면 시공 ASMR(피스·메쉬·퍼티·LED) 후 점등 순간 비트드롭과 함께 거실로 원테이크 줌아웃",
        "bestFor": "글로벌 알고리즘 폭발, 인스타·유튜브 하이엔드 라인조명",
        "defaultVoice": "none:bgm", "defaultEmotion": "luxury_architect", "defaultPace": "snappy", "defaultEngine": "blender_omni_hybrid", "defaultSource": "detail3d",
    },
    {
        "rank": 4, "id": "viral_story_letterbox", "num": "3번 ★업그레이드", "name": "썰·업계비밀 초고속 (썰스데이 통합)",
        "badge": "유튜브 전용", "igOk": False, "autopilot": True, "duration": "24~40초",
        "benchmarkViews": 1050000, "benchmarkLabel": "105만회 (썰스데이 11.2만·댓글43)", "woojinViews": 1233,
        "upgradeNote": "썰스데이 통합 — 1.5초/컷 폭풍전환 + 직설 음슴체(~임) + 중앙 검정박스/레터박스 + 댓글 논쟁",
        "summary": "업계 비밀 훅('업자가 자기집엔 안 하는 거') + 1.5초 초고속 컷 전환 + 음슴체/썰 톤",
        "bestFor": "조회수·댓글 논쟁 폭발, 구축 리모델링 현실 썰",
        "defaultVoice": "qwen:ceo_main", "defaultEmotion": "punchy_hook", "defaultPace": "turbo", "defaultEngine": "site_zero_jitter", "defaultSource": "site",
    },
    {
        "rank": 5, "id": "fast_list_tips", "num": "4번", "name": "초고속 꿀템 리스트",
        "badge": "유튜브 전용", "igOk": False, "autopilot": True, "duration": "25~35초",
        "benchmarkViews": 580000, "benchmarkLabel": "58만회 (저장률 최상)", "woojinViews": 1423,
        "upgradeNote": "우리 @인실반 실측 1,423회 (채널 2위) 검증 포맷",
        "summary": "1.2초 빠른 템포 + 파스텔 번호 배지 + 속사포 추천 리스트로 저장률 극대화",
        "bestFor": "욕실/주방 추천 자재 TOP 5, 인테리어 필수 꿀팁",
        "defaultVoice": "gemini:Kore", "defaultEmotion": "bright_vlog", "defaultPace": "turbo", "defaultEngine": "site_zero_jitter", "defaultSource": "site",
    },
    {
        "rank": 6, "id": "insilvan_vlog", "num": "1번", "name": "인실반 브이로그",
        "badge": "유튜브+인스타", "igOk": True, "autopilot": True, "duration": "30~40초",
        "benchmarkViews": 569000, "benchmarkLabel": "56.9만회 (@insil_van 인스타)", "woojinViews": 1426,
        "upgradeNote": "우리 @인실반 유튜브 실측 1,426회 (채널 1위!)",
        "summary": "친근한 손글씨 자막 + 핑거스냅 반전 + @insil_van 오리지널 감성 릴스",
        "bestFor": "인스타 메인 릴스, 구독자 친밀도·팬덤 확장",
        "defaultVoice": "qwen:insil_van_sig", "defaultEmotion": "bright_vlog", "defaultPace": "snappy", "defaultEngine": "site_zero_jitter", "defaultSource": "site",
    },
    {
        "rank": 7, "id": "luxury_hometour", "num": "5번", "name": "무자막 하이엔드 홈투어",
        "badge": "유튜브+인스타", "igOk": True, "autopilot": True, "duration": "24~28초",
        "benchmarkViews": 250000, "benchmarkLabel": "25만회 (프리미엄 홈투어)", "woojinViews": 470,
        "upgradeNote": "2× SSAA 무흔들림 롱테이크 + 로파이 호텔 라운지",
        "summary": "자막·목소리 0% + 느린 호텔 라운지 롱테이크 + 감성 피아노 BGM으로 고급감 극대화",
        "bestFor": "30~50평대 프리미엄 완공작, 쇼룸 TV·고단가 고객 신뢰",
        "defaultVoice": "none:bgm", "defaultEmotion": "luxury_architect", "defaultPace": "slow_luxury", "defaultEngine": "site_zero_jitter", "defaultSource": "site",
    },
    {
        "rank": 8, "id": "hiroom_empathy_story", "num": "8번 ★업그레이드", "name": "소비자 공감·하자경고 + 체크카드 (히로움×세이프홈즈)",
        "badge": "유튜브 최적", "igOk": False, "autopilot": True, "duration": "42~62초",
        "benchmarkViews": 59054, "benchmarkLabel": "5.9만회 (세이프홈즈TV 실측)", "woojinViews": 0,
        "upgradeNote": "세이프홈즈TV 통합 — 상단 2줄 경고 + AI 하자 재연(누수·결로) + BGM 최소 + 엔딩 5줄 체크카드",
        "summary": "히로움 공감 구조 + 세이프홈즈 AI 하자 재연 + 엔딩 5줄 블랙 체크카드로 저장·공유·상담 전환 최강",
        "bestFor": "구축 아파트 실수요자 상담 유입, 블로그 글·하자 경고 영상화",
        "defaultVoice": "gemini:Kore", "defaultEmotion": "empathy_advice", "defaultPace": "standard", "defaultEngine": "nano_ai_hybrid", "defaultSource": "hiroom",
    },
    {
        "rank": 9, "id": "blueprint_3d_loop", "num": "11번 ★NEW", "name": "순수 3D 시공 원리 인포그래픽 + 무한루프",
        "badge": "유튜브+인스타", "igOk": True, "autopilot": False, "duration": "24~28초",
        "benchmarkViews": 7680, "benchmarkLabel": "7,680회 (당일 · Engineering Shortcuts)", "woojinViews": 0,
        "upgradeNote": "신규 추가 — API 비용 0원 순수 Blender 3D + 2D 컬러 지시선/각도기 + 끝말잇기 무한루프",
        "summary": "Omni 왜곡 0% · 비용 0원 순수 Blender 3D에 치수 지시선·각도기·끝말잇기 루프를 결합",
        "bestFor": "9mm 문선·졸리컷 45도·무몰딩 단차 원리 교육 (완시청률 150%+)",
        "defaultVoice": "gemini:Charon", "defaultEmotion": "calm_expert", "defaultPace": "standard", "defaultEngine": "blender_cycles_only", "defaultSource": "detail3d",
    },
    {
        "rank": 10, "id": "material_lookbook", "num": "보너스", "name": "12초 자재 모음 룩북",
        "badge": "유튜브 전용", "igOk": False, "autopilot": True, "duration": "12~14초",
        "benchmarkViews": 1318, "benchmarkLabel": "채널 실측 1,318회 (채널 3위)", "woojinViews": 1318,
        "upgradeNote": "우리 @인실반 실측 1,318회 검증 · 캡처율 최강 초단편",
        "summary": "'캡처 준비!' 1초마다 자재 스펙 카드가 어반 재즈 비트에 맞춰 빠르게 전환되는 초단편",
        "bestFor": "반복 재생·자재 캡처 저장률 확보",
        "defaultVoice": "none:bgm", "defaultEmotion": "auto", "defaultPace": "turbo", "defaultEngine": "site_zero_jitter", "defaultSource": "site",
    },
    {
        "rank": 11, "id": "kinetic_whip_cinema", "num": "7번", "name": "키네틱 휩팬 시네마",
        "badge": "유튜브 전용", "igOk": False, "autopilot": True, "duration": "22~26초",
        "benchmarkViews": 1200, "benchmarkLabel": "신규 고속 영상감 포맷", "woojinViews": 0,
        "upgradeNote": "0초 3컷 플래시 몽타주 + 방향성 모션블러 휩팬 (박스 0%)",
        "summary": "124BPM 스피드램프 모션블러 휩팬 + 0초 3컷 플래시로 사진만으로 역동적인 영상감 구현",
        "bestFor": "젊은 타깃 구축 아파트 올수리 비포/애프터",
        "defaultVoice": "gemini:Kore", "defaultEmotion": "punchy_hook", "defaultPace": "snappy", "defaultEngine": "site_zero_jitter", "defaultSource": "site",
    },
    {
        "rank": 12, "id": "magazine_editorial", "num": "2번", "name": "매거진 쇼룸 브리핑",
        "badge": "유튜브/홈페이지", "igOk": False, "autopilot": False, "duration": "40~55초",
        "benchmarkViews": 900, "benchmarkLabel": "홈페이지·상담 신뢰 특화", "woojinViews": 0,
        "upgradeNote": "건축 스펙 HUD + 샴페인 골드 스플릿 리빌 지원",
        "summary": "차분한 건축 매거진 자막 + 컷별 자재 스펙 필 + 따뜻한 재즈 BGM 브리핑",
        "bestFor": "홈페이지 포트폴리오 임베드, 고객 상담 자재 설명",
        "defaultVoice": "gemini:Charon", "defaultEmotion": "calm_expert", "defaultPace": "standard", "defaultEngine": "site_zero_jitter", "defaultSource": "site",
    },
]

SHORTS_VOICES: List[Dict[str, str]] = [
    {"id": "gemini:Kore", "name": "Gemini 3.8 여성 실장 (Kore · 추천)"},
    {"id": "gemini:Charon", "name": "Gemini 3.8 건축가 남성 (Charon · 3D 표준)"},
    {"id": "qwen:ceo_main", "name": "대표님 실제 목소리 (ceo_main · C-1안)"},
    {"id": "qwen:insil_van_sig", "name": "인실반 시그니처 (insil_van_sig)"},
    {"id": "gemini:Aoede", "name": "Gemini 3.8 친근한 여성 (Aoede)"},
    {"id": "qwen:sister_songseokri", "name": "송석리 직원 목소리 (sister_songseokri)"},
    {"id": "none:bgm", "name": "무음성 (전용 BGM / 물리 ASMR 전용)"},
]

SHORTS_EMOTIONS: List[Dict[str, str]] = [
    {"id": "auto", "name": "🎯 포맷 맞춤 자동 감정"},
    {"id": "calm_expert", "name": "🏛️ 차분·신뢰 전문가 (세이프홈즈·건축가)"},
    {"id": "bright_vlog", "name": "✨ 밝고 통통 브이로그 (인실반)"},
    {"id": "empathy_advice", "name": "💬 현실 조언·소비자 공감 (히로움)"},
    {"id": "punchy_hook", "name": "🔥 강렬·음슴체 업계비밀 훅 (썰스데이)"},
    {"id": "luxury_architect", "name": "🖤 럭셔리·절제 건축가 (3D 하이엔드)"},
    {"id": "warm_family", "name": "🤍 따뜻·안심 상담 톤 (부모님 집)"},
]

SHORTS_PACES: List[Dict[str, str]] = [
    {"id": "slow_luxury", "name": "🐢 느리고 고급스럽게 (0.90×)"},
    {"id": "standard", "name": "⚖️ 표준 안정 템포 (1.00×)"},
    {"id": "snappy", "name": "⚡ 빠르고 경쾌하게 (1.12×)"},
    {"id": "turbo", "name": "🚀 초고속 숏폼 호흡 (1.22×)"},
]

SHORTS_ENGINES: List[Dict[str, str]] = [
    {"id": "blender_omni_hybrid", "name": "Blender 3D + Gemini Omni V2V 초실사 (공식 표준)"},
    {"id": "blender_cycles_only", "name": "Blender 5.3.1 순수 Cycles 3D (비용 0원 · 루프)"},
    {"id": "nano_ai_hybrid", "name": "우리 현장 사진 + 나노바나나 AI 하자/비교 컷"},
    {"id": "site_zero_jitter", "name": "현장 실사 초고화질 무흔들림 (2× SSAA)"},
]

SHORTS_HIROOM_TOPICS: List[Dict[str, str]] = [
    {"id": "old_apt_5_regrets", "title": "[세이프홈즈형 추천] 1000% 후회하는 구축 아파트 인테리어 5가지 (+엔딩 체크카드)"},
    {"id": "contractor_never_do", "title": "[썰스데이형 추천] 인테리어 업자들이 자기 집엔 절대 안 하는 5가지 (음슴체)"},
    {"id": "film_600", "title": "[제작완료] 필름 600만 원 썼는데 문 열면 10년 전 우리 집?!"},
    {"id": "bathroom_regret", "title": "욕실 리모델링 500만 원 쓰고 6개월 만에 후회하는 3가지"},
    {"id": "kitchen_gap", "title": "리바트 주방 넣었는데 냉장고장 틈새·걸레받이 망하는 이유"},
    {"id": "sash_draft", "title": "창호 천만 원 넘게 바꿨는데 겨울에 외풍 들어오는 집 특징"},
]

SHORTS_DETAIL_3D_TOPICS: List[Dict[str, str]] = [
    {"id": "ep03_volka_led", "title": "[Volka형 15초 추천] 무몰딩 천장 매립 라인 LED(PA-38) + 거실 원테이크 줌아웃"},
    {"id": "ep04_9mm_loop", "title": "[순수 3D 루프 추천] 9mm 슬림 문선 + 걸레받이 직각 조인 치수 원리 (비용 0원)"},
    {"id": "ep05_jollycut_niche", "title": "[3D 하이브리드] 욕실 45도 졸리컷 타일 코너 + 방수 매립 샴푸 선반 + 간접등"},
    {"id": "ep06_concealed_faucet", "title": "[3D 하이브리드] 벽체 매립 수전 바디 시공 + 2중 방수 + 600각 포세린 마감"},
    {"id": "ep01_shadowgap", "title": "[EP.01 완료] 매립형 마이너스 걸레받이 + 히든 3000K 간접 LED"},
    {"id": "ep02_hiddendoor", "title": "[EP.02 완료] 히든도어 매립 알루미늄 프레임 + 메쉬테이프 + 3D 경첩"},
]


def _load_live_woojin_views_by_format() -> Dict[str, int]:
    for cand in (
        SHORTS_REPORTS_ROOT / "youtube_stats_history.json",
        Path(r"D:\숏츠\_daily_reports\youtube_stats_history.json"),
        Path(r"G:\내 드라이브\woojinhome\_shorts_handoff\_daily_reports\youtube_stats_history.json"),
    ):
        if cand.exists():
            try:
                hist = json.loads(cand.read_text(encoding="utf-8-sig"))
                if isinstance(hist, dict) and hist:
                    latest = sorted(hist.keys())[-1]
                    best: Dict[str, int] = {}
                    for row in hist.get(latest) or []:
                        fid = str(row.get("format") or "")
                        v = int(row.get("views") or 0)
                        if v > best.get(fid, 0):
                            best[fid] = v
                    return best
            except Exception:
                pass
    return {}


def get_enriched_shorts_formats() -> List[Dict[str, Any]]:
    live = _load_live_woojin_views_by_format()
    items: List[Dict[str, Any]] = []
    for f in SHORTS_FORMATS:
        it = dict(f)
        if f["id"] in live and live[f["id"]] > int(it.get("woojinViews", 0)):
            it["woojinViews"] = live[f["id"]]
        prev_p = SHORTS_PREVIEWS_DIR / f"{f['id']}.mp4"
        it["previewUrl"] = f"/api/shorts/style-preview/{f['id']}" if prev_p.exists() else ""
        items.append(it)
    items.sort(key=lambda x: int(x.get("benchmarkViews", 0)), reverse=True)
    for idx, it in enumerate(items, start=1):
        it["rank"] = idx
    return items


def resolve_safe_style_preview_path(format_id: str) -> Optional[Path]:
    if not format_id or not re.fullmatch(r"[a-zA-Z0-9_-]{2,48}", format_id):
        return None
    target = SHORTS_PREVIEWS_DIR / f"{format_id}.mp4"
    real_root = os.path.realpath(str(SHORTS_PREVIEWS_DIR))
    real_target = os.path.realpath(str(target))
    if not real_target.startswith(real_root + os.sep):
        return None
    p = Path(real_target)
    return p if p.is_file() else None

JOBS_LOCK = threading.Lock()
ACTIVE_SHORTS_JOBS: Dict[str, Dict[str, Any]] = {}
OUTPUTS_LOCK = threading.Lock()
OUTPUT_INDEX: Dict[str, Dict[str, Any]] = {}


def _resolve_shorts_python() -> str:
    if SHORTS_VENV_PYTHON.exists():
        return str(SHORTS_VENV_PYTHON)
    return sys.executable


def _detect_ffmpeg() -> Dict[str, Any]:
    candidates: List[str] = []
    which_ff = shutil.which("ffmpeg")
    if which_ff:
        candidates.append(which_ff)
    # Also check imageio-ffmpeg bundled binary inside shorts-pipeline venv
    if SHORTS_VENV_PYTHON.exists():
        try:
            proc = subprocess.run(
                [str(SHORTS_VENV_PYTHON), "-c", "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())"],
                capture_output=True,
                text=True,
                timeout=4,
                creationflags=0x08000000 if os.name == "nt" else 0,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                candidates.insert(0, proc.stdout.strip().splitlines()[-1].strip())
        except Exception:
            pass
    for c in candidates:
        if c and os.path.exists(c):
            return {"available": True, "path": c}
    return {"available": False, "path": ""}


def _load_safety_state(state_path: Path = SAFETY_STATE_PATH) -> Dict[str, Any]:
    now_pt = dt.datetime.now(PT).strftime("%Y-%m-%d")
    base: Dict[str, Any] = {
        "youtube": {
            "channel_maturity": "stable",
            "status": "active",
            "paused_until_utc": None,
            "pause_reason": "",
            "pt_date": now_pt,
            "pt_videos_insert_count": 0,
            "pt_units_used": 0,
            "upload_timestamps_utc": [],
            "consecutive_zero_feed_impressions": 0,
            "recent_captions": [],
            "recent_hashtag_sets": [],
        },
        "instagram": {
            "status": "active",
            "paused_until_utc": None,
            "pause_reason": "",
            "recovery_until_utc": None,
            "recovery_cap_ratio": 1.0,
            "account_ready": {
                "professional_account": False,
                "two_fa_enabled": False,
                "manual_warmup_days": 0,
            },
            "publish_timestamps_utc": [],
            "recent_captions": [],
            "recent_hashtag_sets": [],
        },
        "cross_platform_slugs": {},
        "audit_log": [],
    }
    if state_path.exists():
        try:
            raw = json.loads(state_path.read_text(encoding="utf-8-sig"))
            if isinstance(raw, dict):
                # Preserve any extra top-level keys created by sns_safety_guard.py
                for k, v in raw.items():
                    if k not in ("youtube", "instagram", "audit_log"):
                        base[k] = v
                if isinstance(raw.get("youtube"), dict):
                    base["youtube"].update(raw["youtube"])
                if isinstance(raw.get("instagram"), dict):
                    base["instagram"].update(raw["instagram"])
                if isinstance(raw.get("audit_log"), list):
                    base["audit_log"] = raw["audit_log"][-100:]
        except Exception:
            pass
    if base["youtube"].get("pt_date") != now_pt:
        base["youtube"]["pt_date"] = now_pt
        base["youtube"]["pt_videos_insert_count"] = 0
        base["youtube"]["pt_units_used"] = 0
    return base


def _save_safety_state(state: Dict[str, Any], state_path: Path = SAFETY_STATE_PATH) -> None:
    try:
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state["audit_log"] = (state.get("audit_log") or [])[-120:]
        state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def _decode_win_console(raw: bytes) -> str:
    if not raw:
        return ""
    for enc in ("utf-8", locale.getpreferredencoding(False) or "cp949", "cp949"):
        try:
            return raw.decode(enc)
        except Exception:
            continue
    return raw.decode("cp949", errors="replace")


def _parse_schtasks_list_output(stdout_text: str, task_name: str = AUTOPILOT_TASK_NAME) -> Dict[str, Any]:
    info = {
        "taskName": task_name,
        "installed": True,
        "status": "미등록",
        "nextRunTime": "",
        "enabled": False,
    }
    for line in stdout_text.splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        kl, val = k.strip().lower(), v.strip()
        if kl in ("status", "상태"):
            info["status"] = val
            info["enabled"] = val.lower() not in ("disabled", "사용 안 함")
        elif kl in ("next run time", "다음 실행 시간"):
            info["nextRunTime"] = val
    return info


def _query_windows_autopilot_task() -> Dict[str, Any]:
    info = {
        "taskName": AUTOPILOT_TASK_NAME,
        "installed": False,
        "status": "미등록",
        "nextRunTime": "",
        "enabled": False,
    }
    if os.name != "nt":
        return info
    try:
        proc = subprocess.run(
            ["schtasks", "/query", "/tn", AUTOPILOT_TASK_NAME, "/fo", "LIST"],
            capture_output=True,
            timeout=4,
            creationflags=0x08000000,
        )
        if proc.returncode != 0:
            return info
        return _parse_schtasks_list_output(_decode_win_console(proc.stdout), AUTOPILOT_TASK_NAME)
    except Exception:
        pass
    return info


def _get_db_autopilot_flag(default_val: bool = True) -> bool:
    conn = get_conn()
    try:
        row = conn.execute("SELECT value FROM settings WHERE key = 'shorts_autopilot_enabled'").fetchone()
        if row and row["value"] in ("0", "1"):
            return row["value"] == "1"
    finally:
        conn.close()
    return default_val


def _count_today_kst_publishes(state: Dict[str, Any]) -> int:
    today_kst = dt.datetime.now(KST).strftime("%Y-%m-%d")
    count = 0
    for ts in state.get("youtube", {}).get("upload_timestamps_utc", []) or []:
        try:
            parsed = dt.datetime.fromisoformat(str(ts).replace("Z", "+00:00")).astimezone(KST)
            if parsed.strftime("%Y-%m-%d") == today_kst:
                count += 1
        except Exception:
            continue
    return count


def get_shorts_status() -> Dict[str, Any]:
    """Comprehensive environment, safety, quota, and autopilot status for Shorts Studio tab."""
    ffmpeg_info = _detect_ffmpeg()
    safety = _load_safety_state()
    yt_st = safety.get("youtube", {})
    ig_st = safety.get("instagram", {})

    client_secrets_exists = (SHORTS_PIPELINE_DIR / "client_secrets.json").exists()
    yt_token_exists = (SHORTS_PIPELINE_DIR / "youtube_token.json").exists()
    autopilot_script_exists = (SHORTS_PIPELINE_DIR / "daily_shorts_autopilot.py").exists()
    uploader_script_exists = (SHORTS_PIPELINE_DIR / "youtube_uploader.py").exists()

    win_task = _query_windows_autopilot_task()
    db_enabled = _get_db_autopilot_flag(default_val=win_task["enabled"] if win_task["installed"] else False)

    today_published = _count_today_kst_publishes(safety)
    pt_inserts_used = int(yt_st.get("pt_videos_insert_count", 0) or 0)
    pt_inserts_remaining = max(0, YT_VIDEOS_INSERT_DAILY_CAP - pt_inserts_used)

    # Recent quality gate & safety audit entries
    audit_entries = []
    for item in reversed((safety.get("audit_log") or [])[-25:]):
        audit_entries.append({
            "timestamp": str(item.get("ts_utc") or item.get("ts") or "")[:19].replace("T", " "),
            "platform": str(item.get("platform") or "youtube"),
            "event": str(item.get("event") or "audit"),
            "detail": str(item.get("detail") or "-"),
        })

    return {
        "ok": True,
        "environment": {
            "shortsPipelineDir": str(SHORTS_PIPELINE_DIR),
            "shortsPython": _resolve_shorts_python(),
            "venvReady": SHORTS_VENV_PYTHON.exists(),
            "ffmpegAvailable": ffmpeg_info["available"],
            "ffmpegPath": ffmpeg_info["path"],
            "autopilotScriptReady": autopilot_script_exists,
            "uploaderScriptReady": uploader_script_exists,
            "youtubeSecretsPresent": client_secrets_exists,
            "youtubeUploadTokenPresent": yt_token_exists,
            "sourceRootPath": str(SHORTS_SOURCE_ROOT),
            "sourceRootExists": SHORTS_SOURCE_ROOT.exists(),
            "reportsRootPath": str(SHORTS_REPORTS_ROOT),
        },
        "autopilot": {
            "enabled": db_enabled,
            "dailyTarget": DAILY_PUBLISH_TARGET,
            "todayPublished": today_published,
            "windowsTask": win_task,
            "scheduleLabel": win_task.get("nextRunTime") or "매일 오전 09:13 (1일 3편 공식 API 예약)",
        },
        "quota": {
            "ptDate": yt_st.get("pt_date", dt.datetime.now(PT).strftime("%Y-%m-%d")),
            "videosInsertUsed": pt_inserts_used,
            "videosInsertCap": YT_VIDEOS_INSERT_DAILY_CAP,
            "videosInsertRemaining": pt_inserts_remaining,
            "ptUnitsUsed": int(yt_st.get("pt_units_used", 0) or 0),
        },
        "safety": {
            "policyVersion": "v2026.12",
            "youtubeStatus": yt_st.get("status", "active"),
            "youtubePauseReason": yt_st.get("pause_reason", ""),
            "instagramStatus": ig_st.get("status", "active"),
            "instagramPauseReason": ig_st.get("pause_reason", ""),
            "auditLog": audit_entries,
        },
        "catalogs": {
            "formats": get_enriched_shorts_formats(),
            "voices": SHORTS_VOICES,
            "emotions": SHORTS_EMOTIONS,
            "paces": SHORTS_PACES,
            "engines": SHORTS_ENGINES,
            "hiroomTopics": SHORTS_HIROOM_TOPICS,
            "detail3dTopics": SHORTS_DETAIL_3D_TOPICS,
        },
    }


def list_shorts_projects() -> Dict[str, Any]:
    """
    Combine homepage 39+ projects (prioritizing Blog GREEN with 0 YouTube videos)
    with local `D:\\숏츠` raw media folders and produced history.
    """
    matrix = build_3channel_roi_matrix(demo_mode=False)
    rows = matrix.get("rows", [])

    produced_slugs = set()
    prod_hist = SHORTS_REPORTS_ROOT / "produced_history.json"
    if prod_hist.exists():
        try:
            ph = json.loads(prod_hist.read_text(encoding="utf-8-sig"))
            if isinstance(ph, list):
                for item in ph:
                    if isinstance(item, dict) and item.get("slug"):
                        produced_slugs.add(item["slug"])
            elif isinstance(ph, dict):
                for item in ph.get("items", []):
                    if isinstance(item, dict) and item.get("slug"):
                        produced_slugs.add(item["slug"])
        except Exception:
            pass

    enriched: List[Dict[str, Any]] = []
    for r in rows:
        slug = r["slug"]
        img_dir = SHORTS_PUBLIC_IMG_DIR / slug
        photo_count = (
            len([p for p in img_dir.iterdir() if p.is_file() and p.suffix.lower() in (".webp", ".jpg", ".jpeg", ".png")])
            if img_dir.exists()
            else 0
        )
        blog_grade = str((r.get("blog") or {}).get("gradeCode") or "")
        yt_count = int((r.get("youtube") or {}).get("videoCount", 0))
        is_priority_recommend = (blog_grade == "GREEN" and yt_count == 0)
        enriched.append({
            "slug": slug,
            "siteName": r["siteName"],
            "title": r["title"],
            "location": r["location"],
            "area": r["area"],
            "completedDate": r["completedDate"],
            "homepageUrl": r.get("homepageUrl", ""),
            "photoCount": photo_count,
            "blogGrade": blog_grade,
            "blogRank": (r.get("blog") or {}).get("blogTabRank", "-"),
            "youtubeVideoCount": yt_count,
            "youtubeViews": int((r.get("youtube") or {}).get("views", 0)),
            "previouslyProducedLocally": slug in produced_slugs,
            "recommendedPriority": is_priority_recommend,
        })

    # Sort: Blog GREEN + YouTube 0 first, then YouTube 0 with >=3 photos, then by recency
    grade_rank = {"GREEN": 0, "YELLOW": 1, "WHITE": 2, "RED": 3, "": 4}
    enriched.sort(
        key=lambda x: (
            0 if x["recommendedPriority"] else 1,
            0 if x["youtubeVideoCount"] == 0 else 1,
            grade_rank.get(x["blogGrade"], 4),
            -x["photoCount"],
            x["siteName"],
        )
    )

    # Scan D:\숏츠 source directory summary (non-recursive raw footage count)
    raw_source_summary = {"root": str(SHORTS_SOURCE_ROOT), "exists": SHORTS_SOURCE_ROOT.exists(), "rawMp4Count": 0, "subfolders": []}
    if SHORTS_SOURCE_ROOT.exists():
        try:
            for entry in sorted(SHORTS_SOURCE_ROOT.iterdir()):
                if entry.is_dir():
                    raw_source_summary["subfolders"].append(entry.name)
                elif entry.suffix.lower() == ".mp4":
                    raw_source_summary["rawMp4Count"] += 1
        except Exception:
            pass

    return {
        "ok": True,
        "totalProjects": len(enriched),
        "recommendedCount": sum(1 for x in enriched if x["recommendedPriority"]),
        "missingYoutubeCount": sum(1 for x in enriched if x["youtubeVideoCount"] == 0),
        "projects": enriched,
        "sourceFolder": raw_source_summary,
    }


def _ensure_youtube_conversion_footer(description: str, rules: Dict[str, Any]) -> str:
    yt_cfg = rules.get("youtube") or {}
    nap = rules.get("nap") or {}
    conv_url = yt_cfg.get("conversionUrl") or "https://woojin-total-housing.pages.dev/?utm_source=youtube&utm_medium=shorts#reservation"
    footer_block = yt_cfg.get("conversionFooterBlock") or (
        "---\n"
        "▶ 무료 견적 · 2층 쇼룸 상담 예약\n"
        "https://woojin-total-housing.pages.dev/?utm_source=youtube&utm_medium=shorts#reservation\n"
        "▶ 대표전화 (부산·경남·울산 시공 & 1층 건자재 도소매): 051-311-0141\n"
        "▶ 위치: 부산 사상구 강변대로 570, D동 7호 (평일 08:30~18:00 / 토 08:30~16:00)\n"
        "---"
    )
    phone = nap.get("phone") or "051-311-0141"
    hours_short = nap.get("hoursShort") or "평일 08:30~18:00 / 토 08:30~16:00"

    raw = (description or "").strip()
    if conv_url in raw and phone in raw and hours_short in raw:
        return raw

    lines = raw.splitlines()
    tail_tags: List[str] = []
    while lines and re.fullmatch(r"(?:\s*#[가-힣a-zA-Z0-9_]+)+\s*", lines[-1]):
        tail_tags.insert(0, lines.pop().strip())
    body = "\n".join(lines).strip()
    parts = [p for p in (body, footer_block, "\n".join(tail_tags).strip()) if p]
    return "\n\n".join(parts)


def preview_shorts_quality_gate(
    *,
    title: str,
    description: str,
    project_slug: str = "",
    record_audit: bool = False,
) -> Dict[str, Any]:
    """
    Apply Woojin Unified Quality Gate (`config/woojin_quality_rules.json`) to a Shorts title & description:
      1) Auto-fix all 7 standard spelling/brand typos
      2) Remove legacy `동래점 쇼룸` / `동래점` phrases
      3) Enforce mandatory conversion block (UTM URL, 051-311-0141, Sasang address & hours)
      4) Enforce <= 5 hashtags (keeping #shorts) without corrupting URL anchors (#reservation)
      5) Warn on missing region/area keywords or commercial clichés
    """
    rules = load_quality_rules()
    yt_cfg = rules.get("youtube") or {}

    raw_title = (title or "").strip()
    raw_desc = (description or "").strip()

    typos_before = detect_typos(f"{raw_title}\n{raw_desc}", rules)
    fixed_title, t_notes = apply_typo_fixes(raw_title, rules)
    fixed_desc, d_notes = apply_typo_fixes(raw_desc, rules)

    legacy_removed: List[str] = []
    for phrase in rules.get("legacyShowroomPhrases", ["동래점 쇼룸", "동래점"]):
        if phrase in fixed_title:
            fixed_title = fixed_title.replace(phrase, "").strip()
            legacy_removed.append(phrase)
        if phrase in fixed_desc:
            fixed_desc = "\n".join(ln for ln in fixed_desc.splitlines() if phrase not in ln).strip()
            legacy_removed.append(phrase)
    legacy_removed = list(dict.fromkeys(legacy_removed))

    # Region / area check BEFORE appending Sasang showroom footer
    core_copy = f"{fixed_title}\n{fixed_desc}"
    region_kws = yt_cfg.get("regionKeywords") or ["부산", "사상", "명지", "해운대", "기장", "울산", "김해", "창원"]
    area_pat = yt_cfg.get("areaPattern") or r"(?:\d+\s*평|욕실|주방|거실|관공서|필름|창호)"

    warnings: List[str] = []
    if not any(rk in core_copy for rk in region_kws):
        warnings.append("지역 키워드 누락 (예: 부산·명지·사상·해운대·기장·울산·김해·창원)")
    if not re.search(area_pat, core_copy):
        warnings.append("평형/공간 키워드 누락 (예: 34평·욕실·주방·거실·관공서·필름)")

    commercial_hits = [w for w in rules.get("commercialCliches", []) if w and w in core_copy]
    if commercial_hits:
        warnings.append(f"홍보 과장어 감지: {', '.join(commercial_hits[:5])}")

    # Extract standalone hashtags (excluding URL anchors like #reservation)
    raw_tags = re.findall(r"(?:(?<=\s)|^)(#[가-힣a-zA-Z0-9_]+)(?=\s|$)", fixed_desc)
    max_tags = int(yt_cfg.get("maxHashtags", 5))
    kept_tags: List[str] = ["#shorts"]
    seen_tags = {"#shorts"}
    for t in raw_tags:
        low = t.lower()
        if low in seen_tags:
            continue
        if len(kept_tags) >= max_tags:
            break
        seen_tags.add(low)
        kept_tags.append(t)
    if len(set(t.lower() for t in raw_tags)) > max_tags:
        warnings.append(f"해시태그 {len(raw_tags)}개 → {max_tags}개 상한으로 자동 정리됨")

    # Strip old standalone tags and re-attach clean footer + <=5 tags
    desc_no_tags = re.sub(r"(?:(?<=\s)|^)(#[가-힣a-zA-Z0-9_]+)(?=\s|$)", "", fixed_desc)
    desc_no_tags = re.sub(r"[ \t]+\n", "\n", desc_no_tags).strip()
    desc_with_footer = _ensure_youtube_conversion_footer(desc_no_tags, rules)
    final_desc = f"{desc_with_footer}\n\n{' '.join(kept_tags)}".strip()
    final_title = fixed_title[:98]

    typo_fixes = list(dict.fromkeys(t_notes + d_notes))
    remaining_typos = detect_typos(f"{final_title}\n{final_desc}", rules)

    verdict = "GREEN" if (not warnings and not remaining_typos) else ("YELLOW" if not remaining_typos else "RED")
    summary = (
        f"slug={project_slug or '-'} typos_fixed={len(typo_fixes)} "
        f"legacy_removed={len(legacy_removed)} warnings={len(warnings)} tags={len(kept_tags)}/{max_tags}"
    )

    if record_audit:
        st = _load_safety_state()
        st.setdefault("audit_log", []).append({
            "ts_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "platform": "youtube",
            "event": "quality_gate_pass",
            "detail": summary,
        })
        _save_safety_state(st)

    return {
        "ok": True,
        "passed": verdict != "RED",
        "verdict": verdict,
        "title": final_title,
        "description": final_desc,
        "hashtags": kept_tags,
        "maxHashtags": max_tags,
        "typosDetectedBefore": typos_before,
        "typoFixes": typo_fixes,
        "legacyRemoved": legacy_removed,
        "warnings": warnings,
        "remainingTypos": remaining_typos,
        "summary": summary,
    }


def _scan_output_directories() -> List[Dict[str, Any]]:
    """Discover generated MP4 videos, cover images, and upload_info*.txt across approved output roots."""
    roots: List[tuple[str, Path]] = []
    if SHORTS_REPORTS_ROOT.exists():
        roots.append(("daily_reports", SHORTS_REPORTS_ROOT))
    if SHORTS_OUTPUT_DIR.exists():
        roots.append(("studio_output", SHORTS_OUTPUT_DIR))

    found: List[Dict[str, Any]] = []
    seen_paths = set()

    for source_tag, root in roots:
        try:
            mp4_files = list(root.rglob("*.mp4"))
        except Exception:
            continue
        for mp4 in mp4_files:
            # Skip temporary intermediate clip folders
            parts_lower = [pt.lower() for pt in mp4.parts]
            if any(skip in parts_lower for skip in ("_studio_jobs", "tmp", "temp", "clips", "raw_clips")):
                continue
            real_mp4 = os.path.realpath(str(mp4))
            if real_mp4 in seen_paths:
                continue
            seen_paths.add(real_mp4)

            parent = mp4.parent
            # Find companion cover image and upload_info*.txt in same folder
            thumbs = sorted(
                [p for p in parent.iterdir() if p.is_file() and p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")],
                key=lambda p: (0 if "cover" in p.name.lower() or "thumb" in p.name.lower() else 1, p.name),
            )
            metas = sorted(
                [p for p in parent.iterdir() if p.is_file() and p.suffix.lower() == ".txt" and ("upload" in p.name.lower() or "meta" in p.name.lower())],
                key=lambda p: p.stat().st_mtime,
                reverse=True,
            )
            thumb_path = str(thumbs[0]) if thumbs else ""
            meta_path = str(metas[0]) if metas else ""
            meta_text = ""
            if meta_path:
                try:
                    meta_text = Path(meta_path).read_text(encoding="utf-8", errors="replace")[:4000]
                except Exception:
                    meta_text = ""

            stat = mp4.stat()
            out_id = hashlib.sha1(real_mp4.encode("utf-8")).hexdigest()[:12]
            item = {
                "outputId": out_id,
                "source": source_tag,
                "folderName": parent.name,
                "fileName": mp4.name,
                "sizeMb": round(stat.st_size / (1024 * 1024), 2),
                "modifiedAt": dt.datetime.fromtimestamp(stat.st_mtime, tz=KST).strftime("%Y-%m-%d %H:%M"),
                "mtimeEpoch": stat.st_mtime,
                "hasThumbnail": bool(thumb_path),
                "hasMeta": bool(meta_path),
                "metaFileName": Path(meta_path).name if meta_path else "",
                "metaPreview": meta_text,
                "videoUrl": f"/api/shorts/media/{out_id}/video",
                "thumbnailUrl": f"/api/shorts/media/{out_id}/thumb" if thumb_path else "",
                "metaUrl": f"/api/shorts/media/{out_id}/meta" if meta_path else "",
                "_mp4Path": real_mp4,
                "_thumbPath": os.path.realpath(thumb_path) if thumb_path else "",
                "_metaPath": os.path.realpath(meta_path) if meta_path else "",
            }
            found.append(item)

    found.sort(key=lambda x: x["mtimeEpoch"], reverse=True)
    with OUTPUTS_LOCK:
        OUTPUT_INDEX.clear()
        for it in found:
            OUTPUT_INDEX[it["outputId"]] = it

    return [
        {k: v for k, v in it.items() if not k.startswith("_") and k != "mtimeEpoch"}
        for it in found[:40]
    ]


def list_shorts_outputs() -> Dict[str, Any]:
    items = _scan_output_directories()
    return {"ok": True, "total": len(items), "items": items}


def resolve_safe_media_path(output_id: str, kind: str) -> Optional[Path]:
    """Resolve an approved output media path by opaque output_id with strict root confinement."""
    if kind not in ("video", "thumb", "meta"):
        return None
    with OUTPUTS_LOCK:
        item = OUTPUT_INDEX.get(output_id)
    if not item:
        _scan_output_directories()
        with OUTPUTS_LOCK:
            item = OUTPUT_INDEX.get(output_id)
    if not item:
        return None

    key = {"video": "_mp4Path", "thumb": "_thumbPath", "meta": "_metaPath"}[kind]
    raw_path = item.get(key) or ""
    if not raw_path:
        return None

    real_target = os.path.realpath(raw_path)
    allowed_roots = [
        os.path.realpath(str(SHORTS_REPORTS_ROOT)),
        os.path.realpath(str(SHORTS_OUTPUT_DIR)),
        os.path.realpath(str(SHORTS_SOURCE_ROOT)),
    ]
    if not any(real_target == r or real_target.startswith(r + os.sep) for r in allowed_roots):
        return None
    p = Path(real_target)
    return p if p.is_file() else None


def _estimate_job_progress(logs: List[str], status: str) -> int:
    if status == "done":
        return 100
    if status == "failed":
        return 100
    if status == "queued":
        return 5
    joined = "\n".join(logs[-25:]).lower()
    if "upload" in joined and ("완료" in joined or "url" in joined):
        return 95
    if "mux" in joined or "합성" in joined or "render" in joined or "ffmpeg" in joined:
        return 70
    if "tts" in joined or "voice" in joined or "음성" in joined or "bgm" in joined:
        return 45
    if "analyze" in joined or "스토리보드" in joined or "선정" in joined:
        return 25
    return min(85, 10 + len(logs) * 3)


def _persist_job(job: Dict[str, Any]) -> None:
    try:
        SHORTS_JOBS_DIR.mkdir(parents=True, exist_ok=True)
        (SHORTS_JOBS_DIR / f"{job['jobId']}.json").write_text(
            json.dumps(job, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except Exception:
        pass


def start_shorts_render_job(
    *,
    project_slug: str = "",
    format_id: str = "insilvan_vlog",
    voice_id: str = "gemini:Kore",
    emotion_id: str = "auto",
    pace_id: str = "standard",
    mode: str = "single",  # "single" | "random_pack"
    count: int = 1,
    custom_title: str = "",
    custom_description: str = "",
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Start a background Shorts render job wrapping `shorts-pipeline/daily_shorts_autopilot.py`."""
    job_id = dt.datetime.now(KST).strftime("shorts_%Y%m%d_%H%M%S_%f")[:25]
    py_exe = _resolve_shorts_python()
    script_path = SHORTS_PIPELINE_DIR / "daily_shorts_autopilot.py"

    # Run quality gate pre-check whenever custom copy is provided
    gate_preview = None
    if custom_title or custom_description:
        gate_preview = preview_shorts_quality_gate(
            title=custom_title,
            description=custom_description,
            project_slug=project_slug,
            record_audit=True,
        )

    if mode == "random_pack":
        eff_count = max(1, min(3, int(count or 3)))
        cmd = [
            py_exe,
            "-u",
            str(script_path),
            "--mode", "full",
            "--count", str(eff_count),
            "--selection-mode", "studio_random",
            "--voice-engine", "auto",
        ]
    else:
        if not project_slug:
            raise ValueError("렌더링할 홈페이지 시공 사례(project_slug)를 선택해 주세요.")
        v_engine, _, v_name = (voice_id or "gemini:Kore").partition(":")
        cmd = [
            py_exe,
            "-u",
            str(script_path),
            "--mode", "full",
            "--count", "1",
            "--format", format_id or "insilvan_vlog",
            "--slug", project_slug,
            "--video-pace", pace_id or "standard",
            "--voice-emotion", emotion_id or "auto",
        ]
        if v_engine == "gemini":
            cmd += ["--voice-engine", "gemini", "--gemini-voice", v_name or "Kore"]
        elif v_engine == "qwen":
            cmd += ["--voice-engine", "qwen", "--voice-profile", v_name or "ceo_main"]
        else:
            cmd += ["--voice-engine", "auto"]

    job: Dict[str, Any] = {
        "jobId": job_id,
        "type": "render",
        "mode": mode,
        "projectSlug": project_slug,
        "formatId": format_id,
        "voiceId": voice_id,
        "paceId": pace_id,
        "status": "done" if dry_run else "running",
        "progressPct": 100 if dry_run else 10,
        "createdAt": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S"),
        "finishedAt": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S") if dry_run else "",
        "command": " ".join(cmd),
        "qualityGate": gate_preview,
        "logs": [
            f"[통합관리센터 v4.1] 숏츠 생성 작업 시작 (slug={project_slug or 'studio_random'}, format={format_id})",
            f"[실행 명령] {' '.join(cmd)}",
        ],
    }

    if dry_run:
        job["logs"].append("[DRY-RUN] 렌더링 명령 검증 완료 (실제 FFmpeg 실행 생략)")
        with JOBS_LOCK:
            ACTIVE_SHORTS_JOBS[job_id] = job
        _persist_job(job)
        return dict(job)

    if not script_path.exists():
        job["status"] = "failed"
        job["progressPct"] = 100
        job["logs"].append(f"[오류] 렌더링 스크립트를 찾을 수 없습니다: {script_path}")
        with JOBS_LOCK:
            ACTIVE_SHORTS_JOBS[job_id] = job
        _persist_job(job)
        return dict(job)

    with JOBS_LOCK:
        ACTIVE_SHORTS_JOBS[job_id] = job
    _persist_job(job)

    def _runner() -> None:
        env = dict(os.environ)
        env["PYTHONUTF8"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        try:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                cwd=str(REPO_DIR),
                env=env,
                creationflags=0x08000000 if os.name == "nt" else 0,
            )
            assert proc.stdout is not None
            for line in proc.stdout:
                with JOBS_LOCK:
                    ACTIVE_SHORTS_JOBS[job_id]["logs"].append(line.rstrip())
                    ACTIVE_SHORTS_JOBS[job_id]["logs"] = ACTIVE_SHORTS_JOBS[job_id]["logs"][-200:]
                    ACTIVE_SHORTS_JOBS[job_id]["progressPct"] = _estimate_job_progress(
                        ACTIVE_SHORTS_JOBS[job_id]["logs"], "running"
                    )
            rc = proc.wait()
            with JOBS_LOCK:
                ACTIVE_SHORTS_JOBS[job_id]["status"] = "done" if rc == 0 else "failed"
                ACTIVE_SHORTS_JOBS[job_id]["progressPct"] = 100
                ACTIVE_SHORTS_JOBS[job_id]["finishedAt"] = dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S")
                ACTIVE_SHORTS_JOBS[job_id]["logs"].append(f"[종료] exit_code={rc}")
                _persist_job(ACTIVE_SHORTS_JOBS[job_id])
            _scan_output_directories()
        except Exception as exc:
            with JOBS_LOCK:
                ACTIVE_SHORTS_JOBS[job_id]["status"] = "failed"
                ACTIVE_SHORTS_JOBS[job_id]["progressPct"] = 100
                ACTIVE_SHORTS_JOBS[job_id]["finishedAt"] = dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S")
                ACTIVE_SHORTS_JOBS[job_id]["logs"].append(f"[예외] {exc}")
                _persist_job(ACTIVE_SHORTS_JOBS[job_id])

    threading.Thread(target=_runner, daemon=True).start()
    return dict(job)


def get_shorts_job(job_id: str) -> Optional[Dict[str, Any]]:
    with JOBS_LOCK:
        if job_id in ACTIVE_SHORTS_JOBS:
            return dict(ACTIVE_SHORTS_JOBS[job_id])
    jf = SHORTS_JOBS_DIR / f"{job_id}.json"
    if jf.exists():
        try:
            return json.loads(jf.read_text(encoding="utf-8"))
        except Exception:
            return None
    return None


def list_shorts_jobs(limit: int = 15) -> List[Dict[str, Any]]:
    with JOBS_LOCK:
        items = [dict(v) for v in ACTIVE_SHORTS_JOBS.values()]
    items.sort(key=lambda x: x.get("createdAt", ""), reverse=True)
    return items[:limit]


def toggle_autopilot(enabled: bool) -> Dict[str, Any]:
    """Toggle 1-day 3-video autopilot flag in SQLite and sync Windows Scheduled Task safely."""
    with write_tx() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES ('shorts_autopilot_enabled', ?)",
            ("1" if enabled else "0",),
        )

    schtasks_note = "Windows 작업 스케줄러 연동 생략(비윈도우 환경)"
    if os.name == "nt":
        win_task = _query_windows_autopilot_task()
        if win_task["installed"]:
            flag = "/ENABLE" if enabled else "/DISABLE"
            try:
                proc = subprocess.run(
                    ["schtasks", "/Change", "/TN", AUTOPILOT_TASK_NAME, flag],
                    capture_output=True,
                    timeout=5,
                    creationflags=0x08000000,
                )
                if proc.returncode == 0:
                    schtasks_note = f"Windows 예약 작업({AUTOPILOT_TASK_NAME}) {'활성화' if enabled else '일시정지'} 반영 완료"
                else:
                    err_txt = _decode_win_console(proc.stderr or proc.stdout).strip()[:120]
                    schtasks_note = f"통합관리센터 설정 저장됨 (Windows 예약 작업 권한 안내: {err_txt})"
            except Exception as exc:
                schtasks_note = f"통합관리센터 설정 저장됨 (예약 작업 조회 예외: {exc})"
        else:
            schtasks_note = "통합관리센터 설정 저장됨 (Windows 예약 작업 미등록 상태)"

    st = _load_safety_state()
    st.setdefault("audit_log", []).append({
        "ts_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "platform": "youtube",
        "event": "autopilot_toggle",
        "detail": f"enabled={enabled} | {schtasks_note}",
    })
    _save_safety_state(st)

    return {
        "ok": True,
        "enabled": bool(enabled),
        "message": schtasks_note,
        "status": get_shorts_status()["autopilot"],
    }


def start_single_upload_job(
    *,
    output_id: str,
    title: str = "",
    description: str = "",
    slot_index: int = 0,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """
    Safe single-video upload via official YouTube Data API v3 (`youtube_uploader.py`).
    MANDATORY: Runs unified Woojin Quality Gate + Circuit Breaker pre-check BEFORE launching.
    """
    video_path = resolve_safe_media_path(output_id, "video")
    if not video_path:
        raise FileNotFoundError(f"업로드할 MP4 결과물을 찾을 수 없습니다: {output_id}")

    meta_path = resolve_safe_media_path(output_id, "meta")
    if (not title or not description) and meta_path:
        raw_meta = meta_path.read_text(encoding="utf-8", errors="replace")
        if not title:
            m_t = re.search(r"\[제목[^\]]*\]\s*\n([^\n]+)", raw_meta)
            title = m_t.group(1).strip() if m_t else video_path.stem
        if not description:
            m_d = re.search(r"\[설명란[^\]]*\]\s*\n([\s\S]+?)(?:\n\[|$)", raw_meta)
            description = m_d.group(1).strip() if m_d else ""

    title = title or f"부산 우진토탈하우징 {video_path.stem} 시공 쇼츠"

    # 1) Mandatory Circuit Breaker check
    safety = _load_safety_state()
    yt_status = safety.get("youtube", {}).get("status", "active")
    if yt_status == "kill_switch":
        raise RuntimeError(f"YouTube 안전 차단기(Kill Switch) 작동 중: {safety['youtube'].get('pause_reason', '')}")

    # 2) Mandatory Quality Gate check
    gate = preview_shorts_quality_gate(
        title=title,
        description=description,
        project_slug=video_path.parent.name,
        record_audit=True,
    )
    if not gate["passed"]:
        raise ValueError(f"공통 품질 게이트 미통과: {gate['warnings']}")

    py_exe = _resolve_shorts_python()
    uploader_script = SHORTS_PIPELINE_DIR / "youtube_uploader.py"
    tags_csv = ",".join(t.lstrip("#") for t in gate["hashtags"])
    cmd = [
        py_exe,
        "-u",
        str(uploader_script),
        "--video", str(video_path),
        "--title", gate["title"],
        "--description", gate["description"],
        "--tags", tags_csv,
        "--slot-index", str(max(0, min(2, int(slot_index or 0)))),
    ]

    job_id = dt.datetime.now(KST).strftime("upload_%Y%m%d_%H%M%S_%f")[:25]
    job: Dict[str, Any] = {
        "jobId": job_id,
        "type": "upload",
        "outputId": output_id,
        "fileName": video_path.name,
        "status": "done" if dry_run else "running",
        "progressPct": 100 if dry_run else 15,
        "createdAt": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S"),
        "finishedAt": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S") if dry_run else "",
        "qualityGate": gate,
        "logs": [
            f"[품질 게이트 통과] {gate['summary']}",
            f"[공식 YouTube Data API v3 비공개 6~24h 예약 업로드] {video_path.name}",
        ],
    }

    if dry_run:
        job["logs"].append("[DRY-RUN] 품질 게이트 및 업로드 파라미터 검증 완료 (실제 유튜브 전송 생략)")
        with JOBS_LOCK:
            ACTIVE_SHORTS_JOBS[job_id] = job
        _persist_job(job)
        return dict(job)

    with JOBS_LOCK:
        ACTIVE_SHORTS_JOBS[job_id] = job
    _persist_job(job)

    def _upload_runner() -> None:
        env = dict(os.environ)
        env["PYTHONUTF8"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        try:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                cwd=str(REPO_DIR),
                env=env,
                creationflags=0x08000000 if os.name == "nt" else 0,
            )
            assert proc.stdout is not None
            for line in proc.stdout:
                with JOBS_LOCK:
                    ACTIVE_SHORTS_JOBS[job_id]["logs"].append(line.rstrip())
                    ACTIVE_SHORTS_JOBS[job_id]["logs"] = ACTIVE_SHORTS_JOBS[job_id]["logs"][-160:]
                    ACTIVE_SHORTS_JOBS[job_id]["progressPct"] = 70
            rc = proc.wait()
            with JOBS_LOCK:
                ACTIVE_SHORTS_JOBS[job_id]["status"] = "done" if rc == 0 else "failed"
                ACTIVE_SHORTS_JOBS[job_id]["progressPct"] = 100
                ACTIVE_SHORTS_JOBS[job_id]["finishedAt"] = dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S")
                ACTIVE_SHORTS_JOBS[job_id]["logs"].append(f"[업로드 종료] exit_code={rc}")
                _persist_job(ACTIVE_SHORTS_JOBS[job_id])
        except Exception as exc:
            with JOBS_LOCK:
                ACTIVE_SHORTS_JOBS[job_id]["status"] = "failed"
                ACTIVE_SHORTS_JOBS[job_id]["progressPct"] = 100
                ACTIVE_SHORTS_JOBS[job_id]["logs"].append(f"[업로드 예외] {exc}")
                _persist_job(ACTIVE_SHORTS_JOBS[job_id])

    threading.Thread(target=_upload_runner, daemon=True).start()
    return dict(job)
