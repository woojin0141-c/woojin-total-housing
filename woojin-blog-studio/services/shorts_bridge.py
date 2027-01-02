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
SHORTS_VENV_PYTHON = (
    SHORTS_PIPELINE_DIR / ".venv" / "Scripts" / "python.exe"
    if os.name == "nt"
    else SHORTS_PIPELINE_DIR / ".venv" / "bin" / "python"
)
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
SHORTS_LONGFORM_ROOT = Path(
    os.getenv(
        "WOOJIN_LONGFORM_ROOT",
        str(SHORTS_SOURCE_ROOT / "_longform")
        if SHORTS_SOURCE_ROOT.exists()
        else str(SHORTS_OUTPUT_DIR / "_longform"),
    )
)
SAFETY_STATE_PATH = Path(
    os.getenv("WOOJIN_SHORTS_SAFETY_STATE", str(SHORTS_REPORTS_ROOT / "sns_safety_state.json"))
)
PRODUCED_HISTORY_PATH = SHORTS_REPORTS_ROOT / "produced_history.json"
YT_STATS_HISTORY_PATH = SHORTS_REPORTS_ROOT / "youtube_stats_history.json"
YT_UPLOAD_QUEUE_PATH = SHORTS_REPORTS_ROOT / "yt_upload_queue.json"
IG_PUBLISH_QUEUE_PATH = SHORTS_REPORTS_ROOT / "ig_publish_queue.json"
VIEWER_REACTIONS_LEDGER_PATH = SHORTS_REPORTS_ROOT / "viewer_reactions_ledger.json"
DRIVE_REPORTS_MIRROR_DIR = Path(r"G:\내 드라이브\woojinhome\_shorts_handoff\_daily_reports")
DEFAULT_TRACKING_SINCE = "2026-12-26"
AUTOPILOT_TASK_NAME = "WoojinDailyShortsAutopilot"
YT_VIDEOS_INSERT_DAILY_CAP = 100
DAILY_PUBLISH_TARGET = 1
DEFAULT_DUPLICATE_COOLDOWN_DAYS = 21


class DuplicateUploadBlockedError(RuntimeError):
    """Raised when an auto or manual upload is blocked by the unified duplicate upload guard."""

    def __init__(self, message: str, duplicate_report: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(message)
        self.duplicate_report = duplicate_report or {}


def _get_safety_guard_module():
    """Import SSOT `shorts-pipeline/sns_safety_guard.py` safely."""
    sp_str = str(SHORTS_PIPELINE_DIR)
    if sp_str not in sys.path:
        sys.path.insert(0, sp_str)
    import sns_safety_guard as guard_mod
    return guard_mod


def _extract_meta_title_desc(meta_text: str) -> tuple[str, str]:
    raw = meta_text or ""
    t = ""
    d = ""
    m_t = re.search(r"\[제목[^\]]*\]\s*\n([^\n]+)", raw)
    if m_t:
        t = m_t.group(1).strip()
    m_d = re.search(r"\[설명란[^\]]*\]\s*\n([\s\S]+?)(?:\n\[|$)", raw)
    if m_d:
        d = m_d.group(1).strip()
    return t, d


def check_shorts_duplicate(
    *,
    platform: str = "youtube",
    project_slug: str = "",
    output_id: str = "",
    title: str = "",
    description: str = "",
    cooldown_days: int = DEFAULT_DUPLICATE_COOLDOWN_DAYS,
    include_file_hash: bool = True,
) -> Dict[str, Any]:
    """Run unified 4-layer duplicate check (Studio DB + Upload Queues + Safety Registry + File SHA-256)."""
    guard = _get_safety_guard_module()
    video_path: Optional[Path] = None
    eff_title = (title or "").strip()
    eff_desc = (description or "").strip()

    if output_id:
        video_path = resolve_safe_media_path(output_id, "video")
        meta_path = resolve_safe_media_path(output_id, "meta")
        if meta_path and (not eff_title or not eff_desc):
            mt, md = _extract_meta_title_desc(meta_path.read_text(encoding="utf-8", errors="replace"))
            eff_title = eff_title or mt
            eff_desc = eff_desc or md

    db_path = Path(REPO_DIR) / "woojin-blog-studio" / "data" / "studio.db"
    return guard.check_duplicate_upload(
        platform=platform or "youtube",
        slug=project_slug or "",
        video_path=video_path,
        title=eff_title,
        description=eff_desc,
        cooldown_days=max(1, int(cooldown_days or DEFAULT_DUPLICATE_COOLDOWN_DAYS)),
        state_path=SAFETY_STATE_PATH,
        db_path=db_path,
        yt_queue_path=YT_UPLOAD_QUEUE_PATH,
        ig_queue_path=IG_PUBLISH_QUEUE_PATH,
        produced_path=PRODUCED_HISTORY_PATH,
        stats_history_path=YT_STATS_HISTORY_PATH,
        projects_dir=Path(REPO_DIR) / "src" / "content" / "projects",
        include_file_hash=include_file_hash,
    )


def list_upload_queues() -> Dict[str, Any]:
    """Return YouTube & Instagram upload queues with live duplicate status for Control Center visibility."""
    yt_items = _load_json_safe(YT_UPLOAD_QUEUE_PATH, [])
    ig_items = _load_json_safe(IG_PUBLISH_QUEUE_PATH, [])
    if not isinstance(yt_items, list):
        yt_items = []
    if not isinstance(ig_items, list):
        ig_items = []

    def _norm_items(raw_list: List[Dict[str, Any]], plat: str) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for idx, it in enumerate(reversed(raw_list[-30:])):
            if not isinstance(it, dict):
                continue
            st = str(it.get("status") or "pending")
            out.append({
                "id": str(it.get("id") or f"{plat}_{idx}"),
                "platform": plat,
                "slug": str(it.get("slug") or ""),
                "format": str(it.get("format") or ""),
                "title": str(it.get("title") or (it.get("caption") or "").splitlines()[0] if it.get("caption") else it.get("slug") or ""),
                "status": st,
                "videoId": str(it.get("video_id") or ""),
                "url": str(it.get("url") or ""),
                "scheduledUploadKst": str(it.get("scheduled_upload_kst") or it.get("scheduled_ig_kst") or ""),
                "publishAtKst": str(it.get("publish_at_kst") or ""),
                "blockReason": str(it.get("block_reason") or it.get("error") or it.get("last_check_note") or ""),
                "createdAt": str(it.get("created_at") or ""),
            })
        return out

    yt_norm = _norm_items(yt_items, "youtube")
    ig_norm = _norm_items(ig_items, "instagram")
    combined = yt_norm + ig_norm
    return {
        "ok": True,
        "summary": {
            "total": len(combined),
            "pending": sum(1 for x in combined if x["status"] in ("pending", "queued")),
            "blockedDuplicate": sum(1 for x in combined if x["status"] == "blocked_duplicate"),
            "deletedDuplicate": sum(1 for x in combined if x["status"] == "deleted_duplicate"),
            "done": sum(1 for x in combined if x["status"] in ("done", "published")),
            "cancelled": sum(1 for x in combined if x["status"] == "cancelled"),
        },
        "youtube": yt_norm,
        "instagram": ig_norm,
        "items": combined,
    }


def cancel_upload_queue_item(
    *,
    queue_id: str,
    platform: str = "youtube",
    reason: str = "통합관리센터 관리자 수동 취소",
) -> Dict[str, Any]:
    """Cancel a pending YouTube/Instagram upload queue item cleanly and mirror to Google Drive."""
    plat = (platform or "youtube").strip().lower()
    q_path = YT_UPLOAD_QUEUE_PATH if plat == "youtube" else IG_PUBLISH_QUEUE_PATH
    items = _load_json_safe(q_path, [])
    if not isinstance(items, list):
        raise FileNotFoundError(f"업로드 대기열이 비어 있습니다: {q_path}")

    found = None
    now_iso = dt.datetime.now(KST).isoformat()
    for it in items:
        if isinstance(it, dict) and str(it.get("id") or "") == queue_id:
            found = it
            break
    if not found:
        raise FileNotFoundError(f"대기열 항목을 찾을 수 없습니다: {queue_id}")

    if str(found.get("status") or "") not in ("pending", "queued"):
        raise ValueError(f"이미 처리된 항목입니다 (현재 상태: {found.get('status')}).")

    found["status"] = "cancelled"
    found["block_reason"] = reason
    found["blocked_at"] = now_iso
    q_path.parent.mkdir(parents=True, exist_ok=True)
    q_path.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")

    # Mirror to Google Drive if available
    try:
        if DRIVE_REPORTS_MIRROR_DIR.exists():
            shutil.copy2(q_path, DRIVE_REPORTS_MIRROR_DIR / q_path.name)
    except Exception:
        pass

    st = _load_safety_state()
    st.setdefault("audit_log", []).append({
        "ts_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "platform": plat,
        "event": "queue_cancelled_manual",
        "detail": f"id={queue_id} slug={found.get('slug', '')} | {reason}",
    })
    _save_safety_state(st)
    return {"ok": True, "queueId": queue_id, "platform": plat, "status": "cancelled", "reason": reason}

# 12 Elite Non-Duplicate Formats Ranked by Proven Views (2026-12-26 Volka/Engineering/SafeHomes/Ssul Upgrade)
# 3-Way Platform Classification (`platformFit`):
#   - "instagram" (📸 인스타 적합 · 3종): 감성·비주얼·무자막·브이로그·무한루프 등 릴스 저장/공유 특화
#   - "youtube"   (📺 유튜브 적합 · 4종): 썰·경고·리스트·스펙 브리핑 등 쇼츠 검색/댓글/상담 전환 특화
#   - "both"      (🔥 둘 다 적합 · 5종): 3D 단면·물리 ASMR·12초 자재룩북·휩팬 등 양 플랫폼 동시 폭발
PLATFORM_FIT_META: Dict[str, Dict[str, str]] = {
    "instagram": {"label": "📸 인스타 적합", "shortBadge": "📸 인스타 적합", "cssClass": "badge-IG"},
    "youtube": {"label": "📺 유튜브 적합", "shortBadge": "📺 유튜브 적합", "cssClass": "badge-YT"},
    "both": {"label": "🔥 유튜브+인스타 모두 적합", "shortBadge": "🔥 둘 다 적합", "cssClass": "badge-BOTH"},
}

SHORTS_FORMATS: List[Dict[str, Any]] = [
    {
        "rank": 1, "id": "blender3d_real_100x", "num": "15번 ★표준", "name": "Blender 3D 강체 단면 → 실물 100% 일치 (정상속도 1.00×)",
        "platformFit": "both", "platformLabel": "🔥 유튜브+인스타 모두 적합",
        "platformReason": "Blender 5.3.1 강체 3D(피스·메쉬·퍼티)→Omni V2V→무흔들림 실물 100% 일치 · 정상속도 1.00× 확정 표준",
        "badge": "🔥 둘 다 적합", "igOk": True, "autopilot": False, "duration": "24초 (1.00×)",
        "benchmarkViews": 13500000, "benchmarkLabel": "1,350만회 (우진 3D 표준 1위)", "woojinViews": 1823,
        "upgradeNote": "2026-12-29 대표님 확정 표준 — Blender 5.3.1 강체 3D + Omni V2V + 0.000px 서브픽셀 실물 일치 + 정상속도 1.00× (사전검토 후 업로드)",
        "summary": "Blender 5.3.1 OPTIX 강체 3D(720° 나사 체결·메쉬·퍼티) → Omni 1080p V2V → 동일 현장 실물 무흔들림 결합 (Charon 1.00×)",
        "bestFor": "매립 블랙 라인조명(화명코오롱)·무문선 히든도어(학장 무학)·조적욕조 3D 하이브리드 대표작",
        "defaultVoice": "gemini:Charon", "defaultEmotion": "luxury_architect", "defaultPace": "standard", "defaultEngine": "blender_omni_hybrid", "defaultSource": "detail3d",
    },
    {
        "rank": 2, "id": "formatB_3d_hybrid", "num": "9번 ★업그레이드", "name": "3D 시공 단면 하이브리드 (Volka 기법 통합)",
        "platformFit": "both", "platformLabel": "🔥 유튜브+인스타 모두 적합",
        "platformReason": "3D 물리 단면+초실사 반전으로 유튜브 검색·인스타 리워치 양쪽 모두 1위",
        "badge": "🔥 둘 다 적합", "igOk": True, "autopilot": False, "duration": "24초 (12초×2)",
        "benchmarkViews": 12700000, "benchmarkLabel": "1,270만회 (3D 단면 1위)", "woojinViews": 0,
        "upgradeNote": "Volka 회전 매립 피스 + 헤라 없는 Z-축 퍼티 와이프 + 5대 무결함 법칙 통합",
        "summary": "Blender 5.3.1 OPTIX 3D 물리 뼈대 + Gemini Omni V2V 초실사 + 물리 ASMR (3대 브랜드 조건 잠금)",
        "bestFor": "하이엔드 기술력 각인 (마이너스 걸레받이·히든도어·커튼박스 LED)",
        "defaultVoice": "gemini:Charon", "defaultEmotion": "luxury_architect", "defaultPace": "standard", "defaultEngine": "blender_omni_hybrid", "defaultSource": "detail3d",
    },
    {
        "rank": 2, "id": "before_after_detail_loop", "num": "6번", "name": "15초 비포애프터 무한루프",
        "platformFit": "instagram", "platformLabel": "📸 인스타 적합",
        "platformReason": "자막·말 0% 초단편 전후 반전 반복 — 인스타 릴스 감성 피드·리워치 최강",
        "badge": "📸 인스타 적합", "igOk": True, "autopilot": False, "duration": "15~18초",
        "benchmarkViews": 5880000, "benchmarkLabel": "588만회 (글로벌 루프)", "woojinViews": 633,
        "upgradeNote": "2× SSAA 무흔들림 + AI 비포/애프터 비교",
        "summary": "자막·말 0%! BEFORE→AFTER 초단편 반전 반복으로 완시청률 150%+ 노리는 글로벌 포맷",
        "bestFor": "시공 전/후 극적 대비, 인스타 감성 피드",
        "defaultVoice": "none:bgm", "defaultEmotion": "auto", "defaultPace": "snappy", "defaultEngine": "nano_ai_hybrid", "defaultSource": "site",
    },
    {
        "rank": 3, "id": "volka_15s_3d_asmr", "num": "10번 ★NEW", "name": "Volka형 15초 원테이크 3D ASMR",
        "platformFit": "both", "platformLabel": "🔥 유튜브+인스타 모두 적합",
        "platformReason": "무언어 물리 ASMR+점등 비트드롭 — 언어 장벽 없이 유튜브·인스타 동시 폭발",
        "badge": "🔥 둘 다 적합", "igOk": True, "autopilot": False, "duration": "15~18초",
        "benchmarkViews": 2065947, "benchmarkLabel": "206.6만회 (Volka 실측)", "woojinViews": 0,
        "upgradeNote": "신규 추가 — 무나레이션·자막 0줄 + 물리 SFX → 점등 비트드롭 & 거실 1-Take 줌아웃",
        "summary": "단면 시공 ASMR(피스·메쉬·퍼티·LED) 후 점등 순간 비트드롭과 함께 거실로 원테이크 줌아웃",
        "bestFor": "글로벌 알고리즘 폭발, 인스타·유튜브 하이엔드 라인조명",
        "defaultVoice": "none:bgm", "defaultEmotion": "luxury_architect", "defaultPace": "snappy", "defaultEngine": "blender_omni_hybrid", "defaultSource": "detail3d",
    },
    {
        "rank": 4, "id": "viral_story_letterbox", "num": "3번 ★업그레이드", "name": "썰·업계비밀 초고속 (썰스데이 통합)",
        "platformFit": "youtube", "platformLabel": "📺 유튜브 적합",
        "platformReason": "레터박스·음슴체·댓글 논쟁 특화(인스타 레터박스 제한 회피, 유튜브 쇼츠 전용)",
        "badge": "📺 유튜브 적합", "igOk": False, "autopilot": True, "duration": "24~40초",
        "benchmarkViews": 1050000, "benchmarkLabel": "105만회 (썰스데이 11.2만·댓글43)", "woojinViews": 1233,
        "upgradeNote": "썰스데이 통합 — 1.5초/컷 폭풍전환 + 직설 음슴체(~임) + 중앙 검정박스/레터박스 + 댓글 논쟁",
        "summary": "업계 비밀 훅('업자가 자기집엔 안 하는 거') + 1.5초 초고속 컷 전환 + 음슴체/썰 톤",
        "bestFor": "조회수·댓글 논쟁 폭발, 구축 리모델링 현실 썰",
        "defaultVoice": "qwen:ceo_main", "defaultEmotion": "punchy_hook", "defaultPace": "turbo", "defaultEngine": "site_zero_jitter", "defaultSource": "site",
    },
    {
        "rank": 5, "id": "fast_list_tips", "num": "4번", "name": "초고속 꿀템 리스트",
        "platformFit": "youtube", "platformLabel": "📺 유튜브 적합",
        "platformReason": "속사포 정보 리스트·번호 배지 — 유튜브 쇼츠 검색·저장률 특화(우리 채널 2위)",
        "badge": "📺 유튜브 적합", "igOk": False, "autopilot": True, "duration": "25~35초",
        "benchmarkViews": 580000, "benchmarkLabel": "58만회 (저장률 최상)", "woojinViews": 1423,
        "upgradeNote": "우리 @인실반 실측 1,423회 (채널 2위) 검증 포맷",
        "summary": "1.2초 빠른 템포 + 파스텔 번호 배지 + 속사포 추천 리스트로 저장률 극대화",
        "bestFor": "욕실/주방 추천 자재 TOP 5, 인테리어 필수 꿀팁",
        "defaultVoice": "gemini:Kore", "defaultEmotion": "bright_vlog", "defaultPace": "turbo", "defaultEngine": "site_zero_jitter", "defaultSource": "site",
    },
    {
        "rank": 6, "id": "insilvan_vlog", "num": "1번", "name": "인실반 브이로그",
        "platformFit": "instagram", "platformLabel": "📸 인스타 적합",
        "platformReason": "@insil_van 56.9만회 검증 손글씨·감성 브이로그 — 인스타 메인 릴스·팬덤 특화",
        "badge": "📸 인스타 적합", "igOk": True, "autopilot": True, "duration": "30~40초",
        "benchmarkViews": 569000, "benchmarkLabel": "56.9만회 (@insil_van 인스타)", "woojinViews": 1426,
        "upgradeNote": "우리 @인실반 유튜브 실측 1,426회 (채널 1위!)",
        "summary": "친근한 손글씨 자막 + 핑거스냅 반전 + @insil_van 오리지널 감성 릴스",
        "bestFor": "인스타 메인 릴스, 구독자 친밀도·팬덤 확장",
        "defaultVoice": "qwen:insil_van_sig", "defaultEmotion": "bright_vlog", "defaultPace": "snappy", "defaultEngine": "site_zero_jitter", "defaultSource": "site",
    },
    {
        "rank": 7, "id": "luxury_hometour", "num": "5번", "name": "무자막 하이엔드 홈투어",
        "platformFit": "instagram", "platformLabel": "📸 인스타 적합",
        "platformReason": "자막·말 0% 호텔 라운지 롱테이크 — 인스타 감성 피드·저장·DM 문의 특화",
        "badge": "📸 인스타 적합", "igOk": True, "autopilot": True, "duration": "24~28초",
        "benchmarkViews": 250000, "benchmarkLabel": "25만회 (프리미엄 홈투어)", "woojinViews": 470,
        "upgradeNote": "2× SSAA 무흔들림 롱테이크 + 로파이 호텔 라운지",
        "summary": "자막·목소리 0% + 느린 호텔 라운지 롱테이크 + 감성 피아노 BGM으로 고급감 극대화",
        "bestFor": "30~50평대 프리미엄 완공작, 쇼룸 TV·고단가 고객 신뢰",
        "defaultVoice": "none:bgm", "defaultEmotion": "luxury_architect", "defaultPace": "slow_luxury", "defaultEngine": "site_zero_jitter", "defaultSource": "site",
    },
    {
        "rank": 8, "id": "hiroom_empathy_story", "num": "8번 ★업그레이드", "name": "소비자 공감·하자경고 + 체크카드 (히로움×세이프홈즈)",
        "platformFit": "youtube", "platformLabel": "📺 유튜브 적합",
        "platformReason": "42~62초 심층 하자 경고·체크카드 — 유튜브 쇼츠 정보 검색·실수요 상담 전환 최강",
        "badge": "📺 유튜브 적합", "igOk": False, "autopilot": True, "duration": "42~62초",
        "benchmarkViews": 59054, "benchmarkLabel": "5.9만회 (세이프홈즈TV 실측)", "woojinViews": 0,
        "upgradeNote": "세이프홈즈TV 통합 — 상단 2줄 경고 + AI 하자 재연(누수·결로) + BGM 최소 + 엔딩 5줄 체크카드",
        "summary": "히로움 공감 구조 + 세이프홈즈 AI 하자 재연 + 엔딩 5줄 블랙 체크카드로 저장·공유·상담 전환 최강",
        "bestFor": "구축 아파트 실수요자 상담 유입, 블로그 글·하자 경고 영상화",
        "defaultVoice": "gemini:Kore", "defaultEmotion": "empathy_advice", "defaultPace": "standard", "defaultEngine": "nano_ai_hybrid", "defaultSource": "hiroom",
    },
    {
        "rank": 9, "id": "blueprint_3d_loop", "num": "11번 ★NEW", "name": "순수 3D 시공 원리 인포그래픽 + 무한루프",
        "platformFit": "both", "platformLabel": "🔥 유튜브+인스타 모두 적합",
        "platformReason": "치수 지시선·3D 도면+끝말잇기 루프 — 유튜브 완시청률·인스타 저장 모두 강점",
        "badge": "🔥 둘 다 적합", "igOk": True, "autopilot": False, "duration": "24~28초",
        "benchmarkViews": 7680, "benchmarkLabel": "7,680회 (당일 · Engineering Shortcuts)", "woojinViews": 0,
        "upgradeNote": "신규 추가 — API 비용 0원 순수 Blender 3D + 2D 컬러 지시선/각도기 + 끝말잇기 무한루프",
        "summary": "Omni 왜곡 0% · 비용 0원 순수 Blender 3D에 치수 지시선·각도기·끝말잇기 루프를 결합",
        "bestFor": "9mm 문선·졸리컷 45도·무몰딩 단차 원리 교육 (완시청률 150%+)",
        "defaultVoice": "gemini:Charon", "defaultEmotion": "calm_expert", "defaultPace": "standard", "defaultEngine": "blender_cycles_only", "defaultSource": "detail3d",
    },
    {
        "rank": 10, "id": "material_lookbook", "num": "보너스", "name": "12초 자재 모음 룩북",
        "platformFit": "both", "platformLabel": "🔥 유튜브+인스타 모두 적합",
        "platformReason": "12초 무음성 어반 재즈 비트+자재 캡처 카드 — 유튜브 3위(1,318회)+인스타 저장 동시 최적",
        "badge": "🔥 둘 다 적합", "igOk": True, "autopilot": True, "duration": "12~14초",
        "benchmarkViews": 1318, "benchmarkLabel": "채널 실측 1,318회 (채널 3위)", "woojinViews": 1318,
        "upgradeNote": "우리 @인실반 실측 1,318회 검증 · 캡처율 최강 초단편",
        "summary": "'캡처 준비!' 1초마다 자재 스펙 카드가 어반 재즈 비트에 맞춰 빠르게 전환되는 초단편",
        "bestFor": "반복 재생·자재 캡처 저장률 확보",
        "defaultVoice": "none:bgm", "defaultEmotion": "auto", "defaultPace": "turbo", "defaultEngine": "site_zero_jitter", "defaultSource": "site",
    },
    {
        "rank": 11, "id": "kinetic_whip_cinema", "num": "7번", "name": "키네틱 휩팬 시네마",
        "platformFit": "both", "platformLabel": "🔥 유튜브+인스타 모두 적합",
        "platformReason": "124BPM 스피드램프 모션블러(레터박스 0%) — 유튜브 쇼츠·인스타 릴스 모두 역동적 소화",
        "badge": "🔥 둘 다 적합", "igOk": True, "autopilot": True, "duration": "22~26초",
        "benchmarkViews": 1200, "benchmarkLabel": "신규 고속 영상감 포맷", "woojinViews": 0,
        "upgradeNote": "0초 3컷 플래시 몽타주 + 방향성 모션블러 휩팬 (박스 0%)",
        "summary": "124BPM 스피드램프 모션블러 휩팬 + 0초 3컷 플래시로 사진만으로 역동적인 영상감 구현",
        "bestFor": "젊은 타깃 구축 아파트 올수리 비포/애프터",
        "defaultVoice": "gemini:Kore", "defaultEmotion": "punchy_hook", "defaultPace": "snappy", "defaultEngine": "site_zero_jitter", "defaultSource": "site",
    },
    {
        "rank": 12, "id": "magazine_editorial", "num": "2번", "name": "매거진 쇼룸 브리핑",
        "platformFit": "youtube", "platformLabel": "📺 유튜브 적합",
        "platformReason": "40~55초 차분한 건축 스펙 HUD 해설 — 유튜브 쇼츠·홈페이지 상담 신뢰 특화",
        "badge": "📺 유튜브 적합", "igOk": False, "autopilot": False, "duration": "40~55초",
        "benchmarkViews": 900, "benchmarkLabel": "홈페이지·상담 신뢰 특화", "woojinViews": 0,
        "upgradeNote": "건축 스펙 HUD + 샴페인 골드 스플릿 리빌 지원",
        "summary": "차분한 건축 매거진 자막 + 컷별 자재 스펙 필 + 따뜻한 재즈 BGM 브리핑",
        "bestFor": "홈페이지 포트폴리오 임베드, 고객 상담 자재 설명",
        "defaultVoice": "gemini:Charon", "defaultEmotion": "calm_expert", "defaultPace": "standard", "defaultEngine": "site_zero_jitter", "defaultSource": "site",
    },
    {
        "rank": 13, "id": "luxury_detail_macro_16s", "num": "12번 ★NEW", "name": "16초 하이엔드 디테일 매크로 루프 (987만뷰)",
        "platformFit": "both", "platformLabel": "🔥 유튜브+인스타 모두 적합",
        "platformReason": "무음성·최소자막 16초 초압축 디테일 컷 — 유튜브·인스타 완시청률 150%+ 동시 폭발",
        "badge": "🔥 둘 다 적합", "igOk": True, "autopilot": True, "duration": "15~18초",
        "benchmarkViews": 9871433, "benchmarkLabel": "987만회 (Creating Homes MX)", "woojinViews": 0,
        "upgradeNote": "2026-12-29 벤치마크 학습 — 9mm 문선·무몰딩·히든도어·라인조명 4~5컷 초근접 루프",
        "summary": "말·긴 자막 없이 하이엔드 마감 디테일 4~5컷을 16초 리듬으로 압축해 반복 재생을 유도",
        "bestFor": "고급 현장(명지 엘크루·정관·안락 등) 하이엔드 마감력 각인",
        "defaultVoice": "none:bgm", "defaultEmotion": "luxury_architect", "defaultPace": "snappy", "defaultEngine": "site_zero_jitter", "defaultSource": "site",
    },
    {
        "rank": 14, "id": "regret_top2_hook", "num": "13번 ★NEW", "name": "구축 안 하고 후회한 인테리어 TOP 2 (902만뷰)",
        "platformFit": "youtube", "platformLabel": "📺 유튜브 적합",
        "platformReason": "손실회피 훅+실거주 후회 2가지+댓글 논쟁 — 유튜브 쇼츠 알고리즘·상담 전환 최강",
        "badge": "📺 유튜브 적합", "igOk": False, "autopilot": True, "duration": "48~58초",
        "benchmarkViews": 9023839, "benchmarkLabel": "902만회·댓글 1,840개 (요즘살림)", "woojinViews": 0,
        "upgradeNote": "2026-12-29 벤치마크 학습 — 0~2초 손실회피 훅 + 실거주 불편 2가지 해결 + 관련 롱폼 연결",
        "summary": "'구축아파트 안 하고 후회한 인테리어 2가지' 구조로 이탈을 막고 댓글 경험담·견적 문의를 유도",
        "bestFor": "구축 아파트 실수요자 유입, 창호·단열·주방·욕실 핵심 공정 홍보",
        "defaultVoice": "gemini:Kore", "defaultEmotion": "empathy_advice", "defaultPace": "snappy", "defaultEngine": "site_zero_jitter", "defaultSource": "site",
    },
    {
        "rank": 15, "id": "pro_trade_step_breakdown", "num": "14번 ★NEW", "name": "현장 실무자 공정 순서·치수 해부 (목공·필름·타일)",
        "platformFit": "youtube", "platformLabel": "📺 유튜브 적합",
        "platformReason": "1인칭 공정 Step 1→4 + 설명란 실무 치수 노트 — 유튜브 검색·저장·전문가 신뢰 특화",
        "badge": "📺 유튜브 적합", "igOk": False, "autopilot": True, "duration": "50~59초",
        "benchmarkViews": 44532, "benchmarkLabel": "4.4만회 (인테리어목수 마리오)", "woojinViews": 0,
        "upgradeNote": "2026-12-29 벤치마크 학습 — 공정 순서 단계별 해부 + 설명란 '빠진 실무 치수/노하우' 텍스트 정리",
        "summary": "현장 실무자가 목공·보닥필름·창호·타일 시공 순서와 핵심 원리를 1분 안에 명쾌하게 해부",
        "bestFor": "30년 건자재·시공 전문성 각인, 설명란 저장·구독 전환",
        "defaultVoice": "qwen:ceo_main", "defaultEmotion": "calm_expert", "defaultPace": "standard", "defaultEngine": "site_zero_jitter", "defaultSource": "site",
    },
    {
        "rank": 16, "id": "physics_ab_3d_loop", "num": "15번 ★NEW", "name": "3D 하자·물리 원리 A/B 실험 루프 (45.8만뷰 · BuildPedia형)",
        "platformFit": "both", "platformLabel": "🔥 유튜브+인스타 모두 적합",
        "platformReason": "API 비용 0원 순수 Blender 3D + 단일 변수 A/B 실험 + 상하 2분할 비교 + 이중 무한루프 — 유튜브·인스타 완시청률 150%+ 폭발",
        "badge": "🔥 둘 다 적합", "igOk": True, "autopilot": False, "duration": "24~27초",
        "benchmarkViews": 457966, "benchmarkLabel": "45.8만회 (구독자 238명 · 4일 1,924배)", "woojinViews": 0,
        "upgradeNote": "2026-12-29 BuildPedia(9Xmz2DzAxqk) 심층 학습 — 고대비 유체·냉기 시각화 + 1.9초 상하 2분할 동시 비교 + 이중 무한루프 + 1단어 골드 자막 + BGM 0% 물리 SFX",
        "summary": "보이지 않는 물·냉기·냄새·응력을 형광 3D로 시각화하고, 작은 시공 디테일 1개 차이를 상하 분할 비교·이중 루프로 증명",
        "bestFor": "싱크대 물끊기 홈·모서리 열교 단열·샤시 배수홀·욕실 트랩 등 비용 0원 고조회수 3D 시리즈",
        "defaultVoice": "gemini:Charon", "defaultEmotion": "calm_expert", "defaultPace": "standard", "defaultEngine": "blender_cycles_only", "defaultSource": "detail3d",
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
    {"id": "ep03_pa38_hwamyeong", "title": "[★표준 1.00× 저장완료] 화명코오롱 45평 매립 블랙 라인조명 (Blender 3D + 실물 일치)"},
    {"id": "ep04_hiddendoor_hakjang", "title": "[★표준 1.00× 저장완료] 학장 무학 32평 무문선 히든도어 (Blender 3D + 실물 일치)"},
    {"id": "ep03_volka_led", "title": "[Volka형 15초 추천] 무몰딩 천장 매립 라인 LED(PA-38) + 거실 원테이크 줌아웃"},
    {"id": "ep04_9mm_loop", "title": "[순수 3D 루프 추천] 9mm 슬림 문선 + 걸레받이 직각 조인 치수 원리 (비용 0원)"},
    {"id": "ep05_jollycut_niche", "title": "[3D 하이브리드] 욕실 45도 졸리컷 타일 코너 + 방수 매립 샴푸 선반 + 간접등"},
    {"id": "ep06_concealed_faucet", "title": "[3D 하이브리드] 벽체 매립 수전 바디 시공 + 2중 방수 + 600각 포세린 마감"},
    {"id": "ep01_shadowgap", "title": "[EP.01 완료] 매립형 마이너스 걸레받이 + 히든 3000K 간접 LED"},
    {"id": "ep02_hiddendoor", "title": "[EP.02 완료] 히든도어 매립 알루미늄 프레임 + 메쉬테이프 + 3D 경첩"},
]


def _classify_video_format_id(title: str, description: str = "", duration_sec: float = 0.0) -> str:
    txt = f"{title} {description}".lower()
    if "벽 속" in txt or "히든도어" in txt or "마이너스 걸레받이" in txt or "3d" in txt:
        return "formatB_3d_hybrid"
    if "후회" in txt or "체크리스트" in txt or "문 열면" in txt or "호구" in txt or "절대" in txt:
        return "hiroom_empathy_story"
    if "자재 모음" in txt or "캡처" in txt or (0 < duration_sec <= 16.0):
        return "material_lookbook"
    if "꾸몄더니" in txt or "어느 쪽" in txt or "썰" in txt or "건설사 옵션" in txt:
        return "viral_story_letterbox"
    if "top" in txt or "꿀템" in txt or "가지" in txt:
        return "fast_list_tips"
    if "홈투어" in txt or "home tour" in txt:
        return "luxury_hometour"
    if "휩팬" in txt or "키네틱" in txt:
        return "kinetic_whip_cinema"
    return "insilvan_vlog"


def _load_json_safe(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return default


def _load_live_format_stats_map() -> Dict[str, Dict[str, Any]]:
    """Aggregate live @인실반 views/likes/comments/score per format from ledger + stats history."""
    merged: Dict[str, Dict[str, Any]] = {}

    # 1) Viewer reactions ledger (richest, updated by sync_viewer_reactions_and_reflect)
    for cand in (
        VIEWER_REACTIONS_LEDGER_PATH,
        Path(r"D:\숏츠\_daily_reports\viewer_reactions_ledger.json"),
        DRIVE_REPORTS_MIRROR_DIR / "viewer_reactions_ledger.json",
    ):
        led = _load_json_safe(cand, None)
        if isinstance(led, dict) and isinstance(led.get("formatPerformance"), list):
            for row in led["formatPerformance"]:
                fid = str(row.get("format") or "")
                if not fid:
                    continue
                merged[fid] = {
                    "maxViews": int(row.get("maxViews") or 0),
                    "avgViews": float(row.get("avgViews") or 0.0),
                    "totalViews": int(row.get("totalViews") or 0),
                    "viewsDelta": int(row.get("viewsDelta") or 0),
                    "likes": int(row.get("likes") or 0),
                    "comments": int(row.get("comments") or 0),
                    "inquiryComments": int(row.get("inquiryComments") or 0),
                    "engagementScore": float(row.get("engagementScore") or 0.0),
                    "videoCount": int(row.get("videoCount") or 0),
                    "liveViewsRank": int(row.get("liveViewsRank") or 0),
                }
            if merged:
                return merged

    # 2) Fallback: youtube_stats_history.json
    for cand in (
        YT_STATS_HISTORY_PATH,
        Path(r"D:\숏츠\_daily_reports\youtube_stats_history.json"),
        DRIVE_REPORTS_MIRROR_DIR / "youtube_stats_history.json",
    ):
        hist = _load_json_safe(cand, None)
        if isinstance(hist, dict) and hist:
            latest = sorted(hist.keys())[-1]
            buckets: Dict[str, List[Dict[str, Any]]] = {}
            for row in hist.get(latest) or []:
                fid = str(row.get("format") or "")
                if fid:
                    buckets.setdefault(fid, []).append(row)
            for fid, items in buckets.items():
                views_list = [int(x.get("views") or 0) for x in items]
                merged[fid] = {
                    "maxViews": max(views_list) if views_list else 0,
                    "avgViews": round(sum(views_list) / len(views_list), 1) if views_list else 0.0,
                    "totalViews": sum(views_list),
                    "viewsDelta": sum(int(x.get("views_delta") or 0) for x in items),
                    "likes": sum(int(x.get("likes") or 0) for x in items),
                    "comments": sum(int(x.get("comments") or 0) for x in items),
                    "inquiryComments": sum(int(x.get("inquiry_comments") or 0) for x in items),
                    "engagementScore": round(sum(float(x.get("score") or 0.0) for x in items) / len(items), 1),
                    "videoCount": len(items),
                    "liveViewsRank": 0,
                }
            if merged:
                return merged
    return merged


def _load_live_woojin_views_by_format() -> Dict[str, int]:
    stats = _load_live_format_stats_map()
    return {k: int(v.get("maxViews") or 0) for k, v in stats.items()}


def get_enriched_shorts_formats() -> List[Dict[str, Any]]:
    live_map = _load_live_format_stats_map()
    pf = preflight_shorts_environment()
    omni_ok = bool(pf.get("omniV2vAvailable"))
    bl_ok = bool(pf.get("blenderInstalled"))
    items: List[Dict[str, Any]] = []
    for f in SHORTS_FORMATS:
        it = dict(f)
        lm = live_map.get(f["id"]) or {}
        if int(lm.get("maxViews") or 0) > int(it.get("woojinViews", 0)):
            it["woojinViews"] = int(lm["maxViews"])
        it["woojinAvgViews"] = float(lm.get("avgViews") or it.get("woojinViews", 0))
        it["woojinTotalViews"] = int(lm.get("totalViews") or it.get("woojinViews", 0))
        it["woojinViewsDelta"] = int(lm.get("viewsDelta") or 0)
        it["woojinLikes"] = int(lm.get("likes") or 0)
        it["woojinComments"] = int(lm.get("comments") or 0)
        it["woojinInquiryComments"] = int(lm.get("inquiryComments") or 0)
        it["woojinScore"] = float(lm.get("engagementScore") or 0.0)
        it["woojinVideoCount"] = int(lm.get("videoCount") or 0)
        it["liveViewsRank"] = int(lm.get("liveViewsRank") or 0)
        prev_p = SHORTS_PREVIEWS_DIR / f"{f['id']}.mp4"
        it["previewUrl"] = f"/api/shorts/style-preview/{f['id']}" if prev_p.exists() else ""

        fid = f["id"]
        if fid == "physics_ab_3d_loop":
            it["serverReady"] = bl_ok
            it["compatBadge"] = "🧊 3D 즉시 가능" if bl_ok else "⚠️ Blender 필요"
            it["compatNote"] = "토큰 0원 순수 Blender 3D 물리 루프 (서버·PC 모두 가능)" if bl_ok else "Blender 설치 필요"
        elif fid in ("blender3d_real_100x", "formatB_3d_hybrid", "volka_15s_3d_asmr"):
            if bl_ok and omni_ok:
                it["serverReady"] = True
                it["compatBadge"] = "⚡ 3D+Omni 가능"
                it["compatNote"] = "Blender + Gemini Omni V2V 환경 준비됨 (전용 프리셋 현장 지원)"
            else:
                it["serverReady"] = False
                it["compatBadge"] = "🔄 실사 자동전환"
                it["compatNote"] = "현재 서버에 Omni V2V 미설치 → 선택 시 현장 실사 숏츠로 자동 전환됩니다"
        elif fid == "blueprint_3d_loop":
            it["serverReady"] = bl_ok
            it["compatBadge"] = "🧊 순수 3D" if bl_ok else "🔄 실사 자동전환"
            it["compatNote"] = "순수 Blender 3D 도면 루프" if bl_ok else "Blender 미설치 시 실사 숏츠로 전환"
        else:
            it["serverReady"] = True
            it["compatBadge"] = "⚡ 즉시 제작"
            it["compatNote"] = "현재 환경에서 선택한 현장 사진으로 바로 렌더링됩니다"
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


def _resolve_blender_exe() -> Optional[Path]:
    for env_key in ("BLENDER_EXE", "BLENDER_BIN"):
        val = (os.environ.get(env_key) or "").strip()
        if val and Path(val).is_file():
            return Path(val)
    found = shutil.which("blender")
    if found and Path(found).is_file():
        return Path(found)
    cands: List[Path] = []
    if os.name == "nt":
        pf = Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")) / "Blender Foundation"
        if pf.is_dir():
            for d in sorted(pf.glob("Blender*"), reverse=True):
                cands.append(d / "blender.exe")
        la = os.environ.get("LOCALAPPDATA", "")
        if la:
            cands.append(Path(la) / "Programs" / "Blender" / "blender-5.3.1-windows-x64" / "blender.exe")
    else:
        cands.extend([Path("/usr/bin/blender"), Path("/usr/local/bin/blender"), Path("/snap/bin/blender"), Path("/opt/blender/blender")])
    for c in cands:
        if c.is_file():
            return c
    return None


OMNI_GEN_PY = Path.home() / ".gemini" / "config" / "plugins" / "gemini-api" / "skills" / "gemini-omni-flash-api" / "scripts" / "video" / "generate_video.py"
SUPPORTED_3D_HYBRID_PRESETS = {
    "ep03_pa38_hwamyeong": ("hwamyeong", "pa38", "kolon-45py", "화명"),
    "ep04_hiddendoor_hakjang": ("hakjang", "muhak", "hiddendoor", "히든도어"),
}


def _match_3d_hybrid_preset(project_slug: str) -> Optional[str]:
    s = (project_slug or "").strip().lower()
    if not s:
        return None
    for preset_key, keywords in SUPPORTED_3D_HYBRID_PRESETS.items():
        if any(k in s for k in keywords):
            return preset_key
    return None


def preflight_shorts_environment() -> Dict[str, Any]:
    """Quick pre-flight capability check so UI/API never spawns a doomed render job."""
    blender_exe = _resolve_blender_exe()
    ff = _detect_ffmpeg()
    return {
        "blenderInstalled": bool(blender_exe and blender_exe.is_file()),
        "blenderPath": str(blender_exe) if blender_exe else "",
        "omniV2vAvailable": OMNI_GEN_PY.is_file(),
        "ffmpegAvailable": bool(ff.get("available")),
        "ffmpegPath": str(ff.get("path") or ""),
        "supported3dPresets": list(SUPPORTED_3D_HYBRID_PRESETS.keys()),
    }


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


def _get_db_autopilot_flag(default_val: bool = False) -> bool:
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
    today_kst_str = dt.datetime.now(KST).strftime("%Y-%m-%d")
    produced_items = _load_json_safe(PRODUCED_HISTORY_PATH, [])
    if not isinstance(produced_items, list):
        produced_items = []
    today_generated = sum(1 for p in produced_items if isinstance(p, dict) and str(p.get("date") or "") == today_kst_str)
    yt_queue_items = _load_json_safe(YT_UPLOAD_QUEUE_PATH, [])
    ig_queue_items = _load_json_safe(IG_PUBLISH_QUEUE_PATH, [])
    yt_queue_pending = sum(1 for x in yt_queue_items if isinstance(x, dict) and x.get("status") in ("pending", "queued"))
    ig_queue_pending = sum(1 for x in ig_queue_items if isinstance(x, dict) and x.get("status") in ("pending", "queued"))
    yt_queue_blocked_dup = sum(1 for x in yt_queue_items if isinstance(x, dict) and x.get("status") == "blocked_duplicate")
    ig_queue_blocked_dup = sum(1 for x in ig_queue_items if isinstance(x, dict) and x.get("status") == "blocked_duplicate")
    recent_yt_slugs: Dict[str, Any] = {}
    try:
        guard = _get_safety_guard_module()
        recent_yt_slugs = guard.get_recently_uploaded_slugs(
            platform="youtube",
            cooldown_days=DEFAULT_DUPLICATE_COOLDOWN_DAYS,
            state=safety,
            state_path=SAFETY_STATE_PATH,
            db_path=Path(REPO_DIR) / "woojin-blog-studio" / "data" / "studio.db",
            yt_queue_path=YT_UPLOAD_QUEUE_PATH,
            ig_queue_path=IG_PUBLISH_QUEUE_PATH,
            produced_path=PRODUCED_HISTORY_PATH,
            stats_history_path=YT_STATS_HISTORY_PATH,
            projects_dir=Path(REPO_DIR) / "src" / "content" / "projects",
        )
    except Exception:
        recent_yt_slugs = {}
    ledger_meta = _load_json_safe(VIEWER_REACTIONS_LEDGER_PATH, {})
    last_reaction_sync = str(ledger_meta.get("syncedAt") or "") if isinstance(ledger_meta, dict) else ""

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

    preflight_info = preflight_shorts_environment()
    return {
        "ok": True,
        "environment": {
            "shortsPipelineDir": str(SHORTS_PIPELINE_DIR),
            "shortsPython": _resolve_shorts_python(),
            "venvReady": SHORTS_VENV_PYTHON.exists(),
            "ffmpegAvailable": ffmpeg_info["available"],
            "ffmpegPath": ffmpeg_info["path"],
            "blenderInstalled": preflight_info["blenderInstalled"],
            "blenderPath": preflight_info["blenderPath"],
            "omniV2vAvailable": preflight_info["omniV2vAvailable"],
            "supported3dPresets": preflight_info["supported3dPresets"],
            "isLinuxServer": os.name != "nt",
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
            "selectionMode": "ranking",
            "dailyTarget": DAILY_PUBLISH_TARGET,
            "todayPublished": today_published,
            "todayGenerated": today_generated,
            "ytQueuePending": yt_queue_pending,
            "igQueuePending": ig_queue_pending,
            "lastReactionSyncAt": last_reaction_sync,
            "trackingSince": DEFAULT_TRACKING_SINCE,
            "windowsTask": win_task,
            "scheduleLabel": "수동 검수 모드 (오토파일럿 중단 · 하루 최대 1편 · 롱폼 발행일 쇼츠 미발행)",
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
        "duplicateGuard": {
            "enabled": True,
            "cooldownDays": DEFAULT_DUPLICATE_COOLDOWN_DAYS,
            "coversAutoAndManual": True,
            "pendingQueueCount": yt_queue_pending + ig_queue_pending,
            "blockedQueueCount": yt_queue_blocked_dup + ig_queue_blocked_dup,
            "recentYoutubeSitesCount": len(recent_yt_slugs),
            "recentYoutubeSlugs": sorted(recent_yt_slugs.keys()),
        },
        "catalogs": {
            "formats": (enriched_formats := get_enriched_shorts_formats()),
            "platformSummary": {
                "all": len(enriched_formats),
                "instagram": sum(1 for x in enriched_formats if x.get("platformFit") == "instagram"),
                "youtube": sum(1 for x in enriched_formats if x.get("platformFit") == "youtube"),
                "both": sum(1 for x in enriched_formats if x.get("platformFit") == "both"),
                "autopilotCounts": {
                    "instagram": sum(1 for x in enriched_formats if x.get("autopilot") and x.get("platformFit") == "instagram"),
                    "youtube": sum(1 for x in enriched_formats if x.get("autopilot") and x.get("platformFit") == "youtube"),
                    "both": sum(1 for x in enriched_formats if x.get("autopilot") and x.get("platformFit") == "both"),
                },
                "defaultDailyMix": "balanced (📸 인스타 적합 1편 + 📺 유튜브 적합 1편 + 🔥 모두 적합 1편)",
            },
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

    recent_yt_map: Dict[str, Any] = {}
    try:
        guard = _get_safety_guard_module()
        recent_yt_map = guard.get_recently_uploaded_slugs(
            platform="youtube",
            cooldown_days=DEFAULT_DUPLICATE_COOLDOWN_DAYS,
            state_path=SAFETY_STATE_PATH,
            db_path=Path(REPO_DIR) / "woojin-blog-studio" / "data" / "studio.db",
            yt_queue_path=YT_UPLOAD_QUEUE_PATH,
            ig_queue_path=IG_PUBLISH_QUEUE_PATH,
            produced_path=PRODUCED_HISTORY_PATH,
            stats_history_path=YT_STATS_HISTORY_PATH,
            projects_dir=Path(REPO_DIR) / "src" / "content" / "projects",
        )
    except Exception:
        recent_yt_map = {}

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
        cooldown_info = recent_yt_map.get(slug)
        cooldown_blocked = bool(cooldown_info)
        is_priority_recommend = (blog_grade == "GREEN" and yt_count == 0 and not cooldown_blocked)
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
            "cooldownBlocked": cooldown_blocked,
            "cooldownInfo": cooldown_info,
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


def _ensure_youtube_conversion_footer(
    description: str,
    rules: Dict[str, Any],
    *,
    is_longform: bool = False,
) -> str:
    yt_cfg = rules.get("youtube") or {}
    nap = rules.get("nap") or {}
    phone = nap.get("phone") or "051-311-0141"
    hours_short = nap.get("hoursShort") or "평일 08:30~18:00 / 토 08:30~16:00"
    eff_longform = bool(is_longform or "utm_medium=longform" in (description or ""))
    raw = (description or "").strip()

    if eff_longform:
        conv_url = yt_cfg.get("longformConversionUrl") or "https://woojin-total-housing.pages.dev/estimate?utm_source=youtube&utm_medium=longform"
        footer_block = yt_cfg.get("longformConversionFooterBlock") or (
            "---\n"
            "▶ 1분 셀프 견적 · 2층 쇼룸 무료 상담 예약\n"
            f"{conv_url}\n"
            "▶ 대표전화 (부산·경남·울산 시공 & 1층 건자재 도소매): 051-311-0141\n"
            "▶ 위치: 부산 사상구 강변대로 570, D동 7호 (평일 08:30~18:00 / 토 08:30~16:00)\n"
            "---"
        )
        has_link = (conv_url in raw) or ("woojin-total-housing.pages.dev/estimate" in raw) or ("utm_medium=longform" in raw)
        if has_link and phone in raw and hours_short in raw:
            return raw
    else:
        footer_block = yt_cfg.get("shortsConversionFooterBlock") or (
            "---\n"
            "▶ 풀버전 견적·시공 상세: 화면 하단 [▶ 관련 동영상] 클릭\n"
            "▶ 1분 셀프 견적·쇼룸 예약: 채널 프로필 첫 번째 링크 (woojin-total-housing.pages.dev)\n"
            "▶ 대표전화 (부산·경남·울산 시공 & 1층 건자재 도소매): 051-311-0141\n"
            "▶ 위치: 부산 사상구 강변대로 570, D동 7호 (평일 08:30~18:00 / 토 08:30~16:00)\n"
            "---"
        )
        raw = re.sub(
            r"https?://woojin-total-housing\.pages\.dev/\?utm_source=youtube&utm_medium=shorts#reservation\s*",
            "",
            raw,
        ).strip()
        if "관련 동영상" in raw and phone in raw and hours_short in raw:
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
    is_longform: bool = False,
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
    eff_longform = bool(is_longform or "utm_medium=longform" in fixed_desc)
    kept_tags: List[str] = [] if eff_longform else ["#shorts"]
    seen_tags = set() if eff_longform else {"#shorts"}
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
    desc_with_footer = _ensure_youtube_conversion_footer(desc_no_tags, rules, is_longform=eff_longform)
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
    if SHORTS_LONGFORM_ROOT.exists():
        roots.append(("longform_16x9", SHORTS_LONGFORM_ROOT))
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
            # Skip temporary intermediate clip folders (relative to scan root so Windows Temp paths work in tests)
            try:
                rel_parts = mp4.relative_to(root).parts
            except ValueError:
                rel_parts = mp4.parts
            parts_lower = [pt.lower() for pt in rel_parts]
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

    # Fast batch duplicate evaluation across top 40 output cards (single DB read, no per-card SHA-256)
    top_items = found[:40]
    try:
        guard = _get_safety_guard_module()
        db_path = Path(REPO_DIR) / "woojin-blog-studio" / "data" / "studio.db"
        proj_dir = Path(REPO_DIR) / "src" / "content" / "projects"
        existing_yt = guard._collect_existing_uploads(
            "youtube",
            state_path=SAFETY_STATE_PATH,
            db_path=db_path,
            yt_queue_path=YT_UPLOAD_QUEUE_PATH,
            ig_queue_path=IG_PUBLISH_QUEUE_PATH,
            produced_path=PRODUCED_HISTORY_PATH,
            stats_history_path=YT_STATS_HISTORY_PATH,
            projects_dir=proj_dir,
        )
        for it in top_items:
            mt, md = _extract_meta_title_desc(it.get("metaPreview", ""))
            dup = guard.check_duplicate_upload(
                platform="youtube",
                video_path=Path(it["_mp4Path"]),
                title=mt or it["folderName"],
                description=md,
                cooldown_days=DEFAULT_DUPLICATE_COOLDOWN_DAYS,
                projects_dir=proj_dir,
                existing_records=existing_yt,
                include_file_hash=False,
            )
            it["inferredSlug"] = dup.get("inferredSlug", "")
            it["duplicateCheck"] = {
                "isDuplicate": bool(dup.get("blocked")),
                "blocked": bool(dup.get("blocked")),
                "severity": dup.get("severity", "clear"),
                "reason": dup.get("reason", ""),
                "matches": dup.get("matches", [])[:2],
            }
    except Exception:
        for it in top_items:
            it.setdefault("inferredSlug", "")
            it.setdefault("duplicateCheck", {"isDuplicate": False, "blocked": False, "severity": "clear", "reason": "", "matches": []})

    return [
        {k: v for k, v in it.items() if not k.startswith("_") and k != "mtimeEpoch"}
        for it in top_items
    ]


def list_shorts_outputs() -> Dict[str, Any]:
    items = _scan_output_directories()
    return {"ok": True, "total": len(items), "items": items}


STUDIO_3D_FORMAT_IDS = (
    "physics_ab_3d_loop",
    "formatB_3d_hybrid",
    "volka_15s_3d_asmr",
    "blueprint_3d_loop",
)

STUDIO_3D_TOPIC_PRESETS: List[Dict[str, str]] = [
    {
        "id": "sink_drip_groove",
        "title": "싱크대 상판 물이 하부장 문짝으로 기어 들어가는 진짜 이유 (물끊기 홈 1개 차이)",
        "formatId": "physics_ab_3d_loop",
        "tag": "물리 A/B 루프 · 1순위",
        "desc": "인조대리석 상판 하부 3mm 물끊기 홈 유무에 따른 물방울 U턴 vs 수직 낙하 상하 분할 비교",
    },
    {
        "id": "corner_thermal_bridge",
        "title": "단열재 붙였는데 아파트 모서리만 곰팡이 피는 진짜 이유 (열교 꺾임 단열)",
        "formatId": "physics_ab_3d_loop",
        "tag": "물리 A/B 루프 · 2순위",
        "desc": "외벽 코너 열교 냉기 침투·결로 vs 30cm 꺾임 단열 연속 시공 상하 분할 비교",
    },
    {
        "id": "sash_drain_hole",
        "title": "비 오는 날 샤시 창틀 안으로 물이 넘치는 진짜 이유 (하부 배수홀 원리)",
        "formatId": "physics_ab_3d_loop",
        "tag": "물리 A/B 루프",
        "desc": "창호 레일 빗물 수위 상승 vs 외부 배수홀 수압 배출 3D 유체 단면 실험",
    },
    {
        "id": "bathroom_trap_odor",
        "title": "청소해도 욕실 하수구 냄새가 올라오는 진짜 이유 (봉수 트랩 단면)",
        "formatId": "physics_ab_3d_loop",
        "tag": "물리 A/B 루프",
        "desc": "직결관 악취 역류(형광 연기) vs 정상 봉수 트랩 완벽 차단 상하 분할 비교",
    },
    {
        "id": "hiddendoor_mesh_putty",
        "title": "히든도어 무문선 매립 프레임 + 유리섬유 메쉬 퍼티 + 3D 히든 경첩",
        "formatId": "formatB_3d_hybrid",
        "tag": "하이브리드 3D+Omni",
        "desc": "Blender 3D 물리 뼈대 + Omni V2V 초실사 하이엔드 시공 시연",
    },
    {
        "id": "volka_curtainbox_led",
        "title": "무몰딩 천장 매립 라인조명 15초 원테이크 3D ASMR + 점등 비트드롭",
        "formatId": "volka_15s_3d_asmr",
        "tag": "Volka 15초 ASMR",
        "desc": "무언어·무자막 물리 시공음 후 점등 비트드롭과 함께 거실 원테이크 줌아웃",
    },
    {
        "id": "slim_9mm_jamb_blueprint",
        "title": "9mm 슬림 문선이 구축 아파트에서 왜 5배 넓어 보일까 (치수 지시선 3D)",
        "formatId": "blueprint_3d_loop",
        "tag": "순수 3D 도면 루프",
        "desc": "일반 60mm 문선 vs 9mm 슬림 문선 치수 지시선·각도기 비교 무한루프",
    },
]


def _classify_3d_format(file_name: str, folder_name: str) -> str:
    low = f"{folder_name}/{file_name}".lower()
    if any(k in low for k in ("physics", "drip", "thermal", "buildpedia", "ab_3d")):
        return "physics_ab_3d_loop"
    if "volka" in low:
        return "volka_15s_3d_asmr"
    if "blueprint" in low:
        return "blueprint_3d_loop"
    return "formatB_3d_hybrid"


def list_3d_studio_catalog() -> Dict[str, Any]:
    """Return dedicated 3D Video Studio catalog: 4 3D formats, rendered 3D MP4 videos, presets, and rules."""
    all_outputs = _scan_output_directories()
    videos_3d: List[Dict[str, Any]] = []
    seen_paths: set[str] = set()

    # 1) Include matching 3D items already indexed by _scan_output_directories
    keywords_3d = ("3d", "formatb", "volka", "hiddendoor", "shadowgap", "physics", "drip", "thermal", "blueprint")
    scratch_tokens = ("/_work/", "\\_work\\", "raw_true3d", "stitched_3d", "blender_spine_", "hybrid_omni_12s_part")
    seen_names: set[str] = set()
    for it in all_outputs:
        raw_path = (it.get("_mp4Path") or "")
        fname = (it.get("fileName") or "").strip()
        low = f"{fname} {it.get('title', '')} {raw_path} {it.get('relPath', '')}".lower().replace("\\", "/")
        if any(st in low for st in scratch_tokens):
            continue
        if any(k in low for k in keywords_3d):
            if fname.lower() in seen_names:
                continue
            fmt_id = _classify_3d_format(fname, Path(raw_path).parent.name if raw_path else "")
            videos_3d.append({
                "outputId": it.get("outputId"),
                "fileName": fname,
                "title": it.get("title") or fname,
                "formatId": fmt_id,
                "sizeMb": it.get("sizeMb", 0),
                "modifiedAt": it.get("modifiedAt", ""),
                "videoUrl": f"/api/shorts/media/{it.get('outputId')}/video",
                "thumbUrl": f"/api/shorts/media/{it.get('outputId')}/thumb" if it.get("hasThumb") else "",
                "hasMeta": bool(it.get("hasMeta")),
                "relPath": it.get("relPath", ""),
            })
            seen_names.add(fname.lower())
            if raw_path:
                seen_paths.add(os.path.realpath(raw_path))

    # 2) Also directly scan shorts-pipeline/output for nested 3D MP4s (e.g. physics_ab_3d_samples/*)
    if SHORTS_OUTPUT_DIR.exists():
        for mp4 in sorted(SHORTS_OUTPUT_DIR.rglob("*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True):
            real_p = os.path.realpath(str(mp4))
            if real_p in seen_paths or mp4.name.lower() in seen_names:
                continue
            rel_posix = mp4.relative_to(SHORTS_OUTPUT_DIR).as_posix()
            low = f"/{rel_posix.lower()}"
            if any(st in low for st in scratch_tokens):
                continue
            if not any(k in low for k in keywords_3d):
                continue
            oid = hashlib.sha1(real_p.encode("utf-8")).hexdigest()[:16]
            stat = mp4.stat()
            with OUTPUTS_LOCK:
                OUTPUT_INDEX[oid] = {
                    "outputId": oid,
                    "_mp4Path": real_p,
                    "_thumbPath": "",
                    "_metaPath": "",
                }
            fmt_id = _classify_3d_format(mp4.name, mp4.parent.name)
            videos_3d.append({
                "outputId": oid,
                "fileName": mp4.name,
                "title": mp4.stem.replace("_", " "),
                "formatId": fmt_id,
                "sizeMb": round(stat.st_size / (1024 * 1024), 2),
                "modifiedAt": dt.datetime.fromtimestamp(stat.st_mtime, KST).strftime("%Y-%m-%d %H:%M"),
                "videoUrl": f"/api/shorts/media/{oid}/video",
                "thumbUrl": "",
                "hasMeta": False,
                "relPath": rel_posix,
            })
            seen_paths.add(real_p)
            seen_names.add(mp4.name.lower())

    videos_3d.sort(key=lambda x: x.get("modifiedAt", ""), reverse=True)

    formats_3d = [
        {
            **f,
            "previewUrl": f"/api/shorts/style-preview/{f['id']}",
            "hasPreview": (SHORTS_PREVIEWS_DIR / f"{f['id']}.mp4").is_file(),
            "costLabel": "API 비용 0원 (순수 Blender)" if f.get("defaultEngine") == "blender_cycles_only" else "Blender + Gemini Omni V2V",
        }
        for f in SHORTS_FORMATS
        if f["id"] in STUDIO_3D_FORMAT_IDS
    ]
    formats_3d.sort(key=lambda x: x.get("benchmarkViews", 0), reverse=True)

    preflight = preflight_shorts_environment()

    return {
        "ok": True,
        "blenderInstalled": preflight["blenderInstalled"],
        "blenderPath": preflight["blenderPath"],
        "omniV2vAvailable": preflight["omniV2vAvailable"],
        "supported3dPresets": preflight["supported3dPresets"],
        "formats": formats_3d,
        "videos": videos_3d,
        "videoCount": len(videos_3d),
        "topicPresets": STUDIO_3D_TOPIC_PRESETS,
        "brandRules": [
            "① 3D 물리 뼈대 100% Blender 렌더링 (진짜 회전 피스·연속 단면·유체/열기 고대비 시각화)",
            "② 15번 BuildPedia형: 단일 변수 A/B 재실험 + 1.9초 상하 2분할 비교 + 프레임·문장 이중 무한루프",
            "③ 1단어 팝업 골드강조 자막 + BGM 0% 물리 SFX (또는 Format B 무박스 손글씨·투명 로고·상호 비공개)",
        ],
    }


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
        os.path.realpath(str(SHORTS_LONGFORM_ROOT)),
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


VALID_PLATFORM_TARGETS = ("balanced", "instagram", "youtube", "both", "all")


def start_shorts_render_job(
    *,
    project_slug: str = "",
    format_id: str = "insilvan_vlog",
    voice_id: str = "gemini:Kore",
    emotion_id: str = "auto",
    pace_id: str = "standard",
    mode: str = "single",  # "single" | "random_pack" | "views_rank_pack"
    platform_target: str = "balanced",  # "balanced" | "instagram" | "youtube" | "both" | "all"
    count: int = 1,
    auto_upload: bool = False,
    custom_title: str = "",
    custom_description: str = "",
    dry_run: bool = False,
    force_duplicate: bool = False,
) -> Dict[str, Any]:
    """Start a background Shorts render job wrapping `shorts-pipeline/daily_shorts_autopilot.py`."""
    pt = (platform_target or "balanced").strip().lower()
    if pt not in VALID_PLATFORM_TARGETS:
        raise ValueError(f"지원하지 않는 플랫폼 편성 기준입니다: {platform_target}")

    # Unified duplicate upload pre-check when auto_upload=True on a specific site
    if auto_upload and mode == "single" and project_slug and not force_duplicate:
        dup = check_shorts_duplicate(
            platform="youtube",
            project_slug=project_slug,
            title=custom_title,
            description=custom_description,
            include_file_hash=False,
        )
        if dup.get("blocked"):
            st = _load_safety_state()
            st.setdefault("audit_log", []).append({
                "ts_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "platform": "youtube",
                "event": "render_autoupload_duplicate_blocked",
                "detail": f"slug={project_slug} | {dup.get('reason', '')}"[:240],
            })
            _save_safety_state(st)
            raise DuplicateUploadBlockedError(
                f"[자동 업로드 중복 차단] {dup['reason']}",
                duplicate_report=dup,
            )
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

    routed_from = ""
    route_reason = ""
    auto_selected_project = False
    effective_format_id = format_id or "insilvan_vlog"

    # Auto-pick the #1 recommended non-cooldown project when single mode omits project_slug
    if mode not in ("random_pack", "views_rank_pack") and not project_slug and effective_format_id != "physics_ab_3d_loop":
        try:
            proj_catalog = list_shorts_projects().get("projects") or []
            cand = next((p for p in proj_catalog if not p.get("cooldownBlocked") and int(p.get("photoCount") or 0) > 0), None)
            if not cand and proj_catalog:
                cand = proj_catalog[0]
            if cand and cand.get("slug"):
                project_slug = str(cand["slug"])
                auto_selected_project = True
        except Exception:
            pass

    if mode in ("random_pack", "views_rank_pack"):
        eff_count = max(1, min(3, int(count or 3)))
        sel_mode = "ranking" if mode == "views_rank_pack" else "studio_random"
        cmd = [
            py_exe,
            "-u",
            str(script_path),
            "--mode", "full",
            "--count", str(eff_count),
            "--selection-mode", sel_mode,
            "--platform-target", pt,
            "--voice-engine", "auto",
        ]
        if auto_upload:
            cmd.append("--auto-upload")
    elif effective_format_id == "physics_ab_3d_loop":
        preflight = preflight_shorts_environment()
        if preflight["blenderInstalled"]:
            _, _, v_name = (voice_id or "gemini:Charon").partition(":")
            return start_3d_physics_render_job(
                template_key="sample1",
                voice_name=v_name if v_name in ("Charon", "Kore", "Aoede") else "Charon",
                fast_2x=True,
                dry_run=dry_run,
            )
        if not project_slug:
            raise ValueError("렌더링할 홈페이지 시공 사례(project_slug)를 선택해 주세요.")
        routed_from = "physics_ab_3d_loop"
        effective_format_id = "insilvan_vlog"
        route_reason = "Blender 미설치 → 선택한 현장의 실제 사진 숏츠(insilvan_vlog)로 자동 전환"
        v_engine, _, v_name = (voice_id or "gemini:Kore").partition(":")
        cmd = [
            py_exe,
            "-u",
            str(script_path),
            "--mode", "full",
            "--count", "1",
            "--format", effective_format_id,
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
        if auto_upload:
            cmd.append("--auto-upload")
    elif effective_format_id in ("blender3d_real_100x", "formatB_3d_hybrid", "volka_15s_3d_asmr"):
        # Pre-flight check: require BOTH matching 3D preset (for blender3d_real_100x) AND local Omni V2V environment.
        # Otherwise, cleanly auto-route to the selected project's real-photo Shorts renderer
        # instead of silently rendering the wrong site or crashing mid-job!
        preflight = preflight_shorts_environment()
        matched_preset = _match_3d_hybrid_preset(project_slug)
        can_run_hybrid = bool(
            effective_format_id == "blender3d_real_100x"
            and preflight["omniV2vAvailable"]
            and preflight["blenderInstalled"]
            and matched_preset
        )
        if not can_run_hybrid:
            if not project_slug:
                raise ValueError("렌더링할 홈페이지 시공 사례(project_slug)를 선택해 주세요.")
            routed_from = effective_format_id
            effective_format_id = "insilvan_vlog"
            reasons: List[str] = []
            if routed_from == "blender3d_real_100x" and not matched_preset:
                reasons.append(f"선택 현장({project_slug}) 전용 3D 프리셋 없음")
            if not preflight["omniV2vAvailable"]:
                reasons.append("현재 서버에 Gemini Omni V2V 미설치")
            if not preflight["blenderInstalled"]:
                reasons.append("Blender 미설치")
            if not reasons:
                reasons.append("서버 빠른 실사 렌더링 우선 적용")
            route_reason = f"{' · '.join(reasons)} → 선택한 현장의 실제 사진 숏츠({effective_format_id})로 자동 전환"
            v_engine, _, v_name = (voice_id or "gemini:Kore").partition(":")
            cmd = [
                py_exe,
                "-u",
                str(script_path),
                "--mode", "full",
                "--count", "1",
                "--format", effective_format_id,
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
            if auto_upload:
                cmd.append("--auto-upload")
        else:
            # 2026-12-29 Golden Standard: Blender rigid 3D + Omni 1080p V2V + 0.000px real-site 1.00x
            script_path = SHORTS_PIPELINE_DIR / "run_blender3d_omni_hybrid.py"
            v_engine, _, v_name = (voice_id or "gemini:Charon").partition(":")
            cmd = [
                py_exe,
                "-u",
                str(script_path),
                "--preset", matched_preset,
                "--slug", project_slug,
                "--video-pace", pace_id or "standard",
                "--voice-emotion", emotion_id or "luxury_architect",
                "--voice-engine", v_engine or "gemini",
                "--gemini-voice", v_name or "Charon",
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
            "--format", effective_format_id,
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
        if auto_upload:
            cmd.append("--auto-upload")

    job: Dict[str, Any] = {
        "jobId": job_id,
        "type": "render",
        "mode": mode,
        "autoUpload": bool(auto_upload),
        "platformTarget": pt,
        "projectSlug": project_slug,
        "autoSelectedProject": auto_selected_project,
        "formatId": effective_format_id,
        "requestedFormatId": format_id,
        "routedFrom": routed_from,
        "routeReason": route_reason,
        "voiceId": voice_id,
        "paceId": pace_id,
        "status": "done" if dry_run else "running",
        "progressPct": 100 if dry_run else 10,
        "createdAt": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S"),
        "finishedAt": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S") if dry_run else "",
        "command": " ".join(cmd),
        "qualityGate": gate_preview,
        "logs": [
            f"[통합관리센터 v5.1] 숏츠 생성 작업 시작 (mode={mode}, auto_upload={bool(auto_upload)}, slug={project_slug or mode}, format={effective_format_id}, platform_target={pt})",
            *([f"[자동 현장 선택] 미지정 요청 → 추천 1순위 현장({project_slug}) 자동 선택"] if auto_selected_project else []),
            *([f"[자동 라우팅] {route_reason}"] if route_reason else []),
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


def start_3d_physics_render_job(
    *,
    template_key: str = "sample1",
    voice_name: str = "Charon",
    fast_2x: bool = True,
    out_name: str = "",
    custom_lines: Optional[List[str]] = None,
    split_top_label: str = "",
    split_bot_label: str = "",
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Launch Zero-Token local Blender 3D BuildPedia A/B loop render in a background thread."""
    tpl = (template_key or "sample1").strip().lower()
    if tpl not in ("sample1", "sample2"):
        raise ValueError("지원하지 않는 3D 물리 템플릿입니다. (sample1 | sample2)")
    voice = (voice_name or "Charon").strip()
    if voice not in ("Charon", "Kore", "Aoede"):
        voice = "Charon"

    builder = SHORTS_PIPELINE_DIR / "render3d" / "build_physics_ab_3d_loop.py"
    if not builder.is_file():
        raise FileNotFoundError(f"3D 빌더 스크립트를 찾을 수 없습니다: {builder}")

    py_exe = str(SHORTS_VENV_PYTHON) if SHORTS_VENV_PYTHON.is_file() else sys.executable
    now_str = dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S")
    job_id = f"3d_{dt.datetime.now(KST).strftime('%Y%m%d_%H%M%S')}_{hashlib.sha1(f'{tpl}:{now_str}:{out_name}'.encode()).hexdigest()[:6]}"

    safe_out = re.sub(r"[^0-9A-Za-z가-힣_\-]", "_", (out_name or "").strip()).strip("_")[:60]
    cmd = [py_exe, str(builder), "--sample", tpl, "--voice", voice]
    if not fast_2x:
        cmd.append("--full-1080p")
    if safe_out:
        cmd += ["--out-name", f"{safe_out}.mp4"]

    cleaned_lines = [str(x).strip() for x in (custom_lines or []) if str(x).strip()]
    if len(cleaned_lines) == 7 or (split_top_label.strip() and split_bot_label.strip()):
        SHORTS_JOBS_DIR.mkdir(parents=True, exist_ok=True)
        cfg_path = SHORTS_JOBS_DIR / f"{job_id}_custom.json"
        payload: Dict[str, Any] = {}
        if len(cleaned_lines) == 7:
            payload["lines"] = cleaned_lines
        if split_top_label.strip() and split_bot_label.strip():
            payload["split_top_label"] = split_top_label.strip()
            payload["split_bot_label"] = split_bot_label.strip()
        cfg_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        cmd += ["--custom-lines-json", str(cfg_path)]

    job: Dict[str, Any] = {
        "jobId": job_id,
        "kind": "3d_physics_render",
        "templateKey": tpl,
        "fast2x": bool(fast_2x),
        "voice": voice,
        "outName": safe_out or f"default_{tpl}",
        "status": "done" if dry_run else "queued",
        "progressPct": 100 if dry_run else 5,
        "createdAt": now_str,
        "finishedAt": now_str if dry_run else "",
        "cmdPreview": " ".join(cmd),
        "logs": [f"[토큰 0원 로컬 3D] 준비 완료 ({'5배 고속 2x' if fast_2x else '네이티브 1080p'} · {tpl})"],
    }
    if dry_run:
        job["logs"].append("[DRY-RUN] 실제 Blender 렌더링은 실행하지 않았습니다.")

    with JOBS_LOCK:
        ACTIVE_SHORTS_JOBS[job_id] = job
        _persist_job(job)

    if dry_run:
        return dict(job)

    def _runner() -> None:
        with JOBS_LOCK:
            ACTIVE_SHORTS_JOBS[job_id]["status"] = "running"
            ACTIVE_SHORTS_JOBS[job_id]["progressPct"] = 12
        env = os.environ.copy()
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
                txt = line.rstrip()
                with JOBS_LOCK:
                    ACTIVE_SHORTS_JOBS[job_id]["logs"].append(txt)
                    ACTIVE_SHORTS_JOBS[job_id]["logs"] = ACTIVE_SHORTS_JOBS[job_id]["logs"][-200:]
                    low = txt.lower()
                    if "[done]" in low:
                        ACTIVE_SHORTS_JOBS[job_id]["progressPct"] = 96
                    elif "mux_final" in low:
                        ACTIVE_SHORTS_JOBS[job_id]["progressPct"] = 85
                    elif "mix_audio" in low or "shot6_vstack" in low:
                        ACTIVE_SHORTS_JOBS[job_id]["progressPct"] = 72
                    elif "blender_render" in low:
                        ACTIVE_SHORTS_JOBS[job_id]["progressPct"] = 30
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
    force_duplicate: bool = False,
) -> Dict[str, Any]:
    """
    Safe single-video upload via official YouTube Data API v3 (`youtube_uploader.py`).
    MANDATORY: Runs Circuit Breaker + Unified Duplicate Guard + Quality Gate BEFORE launching.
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

    # 1.5) Mandatory Unified Duplicate Upload Guard (Manual + Auto SSOT)
    dup_check = check_shorts_duplicate(
        platform="youtube",
        output_id=output_id,
        title=title,
        description=description,
        include_file_hash=True,
    )
    inferred_slug = str(dup_check.get("inferredSlug") or "")
    if dup_check.get("blocked") and not force_duplicate:
        safety.setdefault("audit_log", []).append({
            "ts_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "platform": "youtube",
            "event": "manual_upload_duplicate_blocked",
            "detail": f"output={video_path.name} slug={inferred_slug or '-'} | {dup_check.get('reason', '')}"[:240],
        })
        _save_safety_state(safety)
        raise DuplicateUploadBlockedError(
            f"[수동 업로드 중복 차단] {dup_check['reason']}",
            duplicate_report=dup_check,
        )

    # 2) Mandatory Quality Gate check
    is_longform = bool(
        "_longform" in str(video_path).lower()
        or "16x9" in video_path.name.lower()
        or "longform" in video_path.name.lower()
    )
    gate = preview_shorts_quality_gate(
        title=title,
        description=description,
        project_slug=inferred_slug or video_path.parent.name,
        record_audit=True,
        is_longform=is_longform,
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
    if is_longform:
        cmd.append("--longform")
    thumb_path = resolve_safe_media_path(output_id, "thumb")
    if thumb_path and thumb_path.exists():
        cmd += ["--thumbnail", str(thumb_path)]
    if inferred_slug:
        cmd += ["--slug", inferred_slug]
    if force_duplicate:
        cmd.append("--allow-duplicate")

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


# ============================================================================
# Viewer Reaction Collection, Tracking (from 2026-12-26) & Live Ranking Feedback
# ============================================================================
def _extract_yt_video_id(url_or_id: str) -> str:
    s = (url_or_id or "").strip()
    if not s:
        return ""
    m = re.search(r"(?:shorts/|watch\?v=|youtu\.be/)([A-Za-z0-9_-]{8,15})", s)
    if m:
        return m.group(1)
    if re.fullmatch(r"[A-Za-z0-9_-]{8,15}", s):
        return s
    return ""


def _read_latest_youtube_shorts_from_db(db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Read @인실반 YouTube Shorts + latest metrics snapshot from SQLite."""
    conn = get_conn(db_path)
    try:
        rows = conn.execute(
            """
            SELECT c.content_id, c.title, c.caption, c.permalink, c.duration_sec, c.published_at,
                   m.views, m.engaged_views, m.likes, m.comments, m.inquiry_comment_count, m.captured_at
            FROM sns_contents c
            LEFT JOIN sns_content_metrics m
              ON m.id = (
                SELECT m2.id FROM sns_content_metrics m2
                WHERE m2.content_pk = c.id
                ORDER BY m2.captured_at DESC, m2.id DESC
                LIMIT 1
              )
            WHERE c.platform = 'YOUTUBE' AND c.content_type = 'YT_SHORTS'
            ORDER BY c.published_at DESC, c.id DESC
            """
        ).fetchall()
        out: List[Dict[str, Any]] = []
        for r in rows:
            out.append({
                "id": str(r["content_id"] or ""),
                "url": str(r["permalink"] or f"https://www.youtube.com/shorts/{r['content_id']}"),
                "title": str(r["title"] or ""),
                "caption": str(r["caption"] or ""),
                "duration_sec": float(r["duration_sec"] or 0.0),
                "published_at": str(r["published_at"] or ""),
                "views": int(r["views"] or 0),
                "engaged_views": int(r["engaged_views"]) if r["engaged_views"] is not None else None,
                "likes": int(r["likes"] or 0),
                "comments": int(r["comments"] or 0),
                "inquiry_comments": int(r["inquiry_comment_count"] or 0),
                "captured_at": str(r["captured_at"] or ""),
            })
        return out
    finally:
        conn.close()


def _compute_reaction_score(views: int, likes: int, comments: int, inquiry_comments: int, published_at: str, today_kst: dt.date) -> float:
    age_days = 1.0
    m = re.match(r"^(\d{4})[-/]?(\d{2})[-/]?(\d{2})", (published_at or "").strip())
    if m:
        try:
            d_pub = dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            age_days = max(0.5, float((today_kst - d_pub).days) or 0.5)
        except Exception:
            pass
    return round((views / age_days) + likes * 12.0 + comments * 35.0 + inquiry_comments * 60.0, 1)


def sync_viewer_reactions_and_reflect(
    *,
    db_path: Optional[str] = None,
    tracking_since: str = DEFAULT_TRACKING_SINCE,
    sync_live_api: bool = True,
    reports_root: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Collect live @인실반 YouTube viewer reactions (views, views_delta, likes, comments,
    inquiry comments excluding own channel), match every Short generated from `tracking_since`
    onward, persist updated per-format views ranking into `youtube_stats_history.json`,
    `viewer_reactions_ledger.json`, and SQLite `settings`, so both Control Center UI and
    next-day views-ranked generation immediately reflect real viewer reactions.
    """
    now_kst = dt.datetime.now(KST)
    today_str = now_kst.strftime("%Y-%m-%d")
    now_iso = now_kst.isoformat()
    rep_root = reports_root or SHORTS_REPORTS_ROOT
    rep_root.mkdir(parents=True, exist_ok=True)
    hist_path = rep_root / "youtube_stats_history.json"
    prod_path = rep_root / "produced_history.json"
    ytq_path = rep_root / "yt_upload_queue.json"
    igq_path = rep_root / "ig_publish_queue.json"
    ledger_path = rep_root / "viewer_reactions_ledger.json"

    live_sync_result: Dict[str, Any] = {"attempted": False, "ok": False, "source": "cache"}
    if sync_live_api:
        try:
            from collectors.youtube_collector import YouTubeCollector
            yt_col = YouTubeCollector(db_path=db_path)
            if yt_col.is_configured().get("dataApiConfigured"):
                live_sync_result = yt_col.sync_account("@인실반")
                live_sync_result["attempted"] = True
                live_sync_result["source"] = "youtube_data_api_v3"
        except Exception as exc:
            live_sync_result = {"attempted": True, "ok": False, "source": "fallback", "error": str(exc)[:200]}

    # 1) Load latest Shorts metrics from SQLite (plus fallback from youtube_stats_history.json if DB empty)
    db_videos = _read_latest_youtube_shorts_from_db(db_path=db_path)
    prev_hist = _load_json_safe(hist_path, {})
    if not isinstance(prev_hist, dict):
        prev_hist = {}
    prev_dates = sorted(k for k in prev_hist.keys() if k < today_str)
    prev_map: Dict[str, Dict[str, Any]] = {}
    if prev_dates:
        for row in prev_hist.get(prev_dates[-1]) or []:
            if isinstance(row, dict) and row.get("id"):
                prev_map[str(row["id"])] = row

    # Map known video_id -> explicit format from produced_history.json & yt_upload_queue.json
    produced_raw = _load_json_safe(prod_path, [])
    produced: List[Dict[str, Any]] = produced_raw if isinstance(produced_raw, list) else []
    yt_queue = _load_json_safe(ytq_path, [])
    if not isinstance(yt_queue, list):
        yt_queue = []
    ig_queue = _load_json_safe(igq_path, [])
    if not isinstance(ig_queue, list):
        ig_queue = []

    vid_format_override: Dict[str, str] = {}
    for p in produced:
        up = p.get("upload") or {}
        vid = _extract_yt_video_id(str(up.get("video_id") or up.get("url") or ""))
        if vid and p.get("format"):
            vid_format_override[vid] = str(p["format"])
    for q in yt_queue:
        vid = _extract_yt_video_id(str(q.get("video_id") or q.get("url") or ""))
        if vid and q.get("format"):
            vid_format_override[vid] = str(q["format"])

    # Normalize channel video snapshots
    channel_videos: List[Dict[str, Any]] = []
    if db_videos:
        for v in db_videos:
            vid = v["id"]
            old = prev_map.get(vid) or {}
            views = int(v["views"] or 0)
            likes = int(v["likes"] or 0)
            comments = int(v["comments"] or 0)
            inq = int(v["inquiry_comments"] or 0)
            views_delta = max(0, views - int(old.get("views") or 0)) if old else 0
            likes_delta = max(0, likes - int(old.get("likes") or 0)) if old else 0
            fmt = vid_format_override.get(vid) or _classify_video_format_id(v["title"], v["caption"], v["duration_sec"])
            score = _compute_reaction_score(views, likes, comments, inq, v["published_at"], now_kst.date())
            up_date = re.sub(r"[^0-9]", "", (v["published_at"] or "")[:10])
            channel_videos.append({
                "id": vid,
                "url": v["url"],
                "title": v["title"],
                "upload_date": up_date,
                "duration_sec": v["duration_sec"],
                "views": views,
                "likes": likes,
                "comments": comments,
                "inquiry_comments": inq,
                "format": fmt,
                "score": score,
                "views_delta": views_delta,
                "likes_delta": likes_delta,
            })
    elif prev_hist:
        latest_k = sorted(prev_hist.keys())[-1]
        for row in prev_hist.get(latest_k) or []:
            if isinstance(row, dict):
                channel_videos.append(dict(row))

    if channel_videos:
        prev_hist[today_str] = channel_videos
        hist_path.write_text(json.dumps(prev_hist, ensure_ascii=False, indent=2), encoding="utf-8")

    # 2) Build per-format live viewer reaction performance table (sorted by views descending!)
    fmt_name_map = {f["id"]: f["name"] for f in SHORTS_FORMATS}
    fmt_fit_map = {f["id"]: f.get("platformFit", "youtube") for f in SHORTS_FORMATS}
    fmt_bench_map = {f["id"]: int(f.get("benchmarkViews") or 0) for f in SHORTS_FORMATS}

    by_fmt: Dict[str, List[Dict[str, Any]]] = {}
    for cv in channel_videos:
        by_fmt.setdefault(str(cv.get("format") or "insilvan_vlog"), []).append(cv)

    format_perf: List[Dict[str, Any]] = []
    for fid, items in by_fmt.items():
        v_list = [int(x.get("views") or 0) for x in items]
        top_v = max(items, key=lambda x: int(x.get("views") or 0))
        format_perf.append({
            "format": fid,
            "formatName": fmt_name_map.get(fid, fid),
            "platformFit": fmt_fit_map.get(fid, "youtube"),
            "videoCount": len(items),
            "maxViews": max(v_list) if v_list else 0,
            "avgViews": round(sum(v_list) / len(v_list), 1) if v_list else 0.0,
            "totalViews": sum(v_list),
            "viewsDelta": sum(int(x.get("views_delta") or 0) for x in items),
            "likes": sum(int(x.get("likes") or 0) for x in items),
            "comments": sum(int(x.get("comments") or 0) for x in items),
            "inquiryComments": sum(int(x.get("inquiry_comments") or 0) for x in items),
            "engagementScore": round(sum(float(x.get("score") or 0.0) for x in items) / len(items), 1),
            "benchmarkViews": fmt_bench_map.get(fid, 0),
            "topVideoTitle": str(top_v.get("title") or ""),
            "topVideoUrl": str(top_v.get("url") or ""),
        })
    format_perf.sort(key=lambda x: (x["maxViews"], x["avgViews"], x["engagementScore"], x["benchmarkViews"]), reverse=True)
    for r_idx, fp in enumerate(format_perf, start=1):
        fp["liveViewsRank"] = r_idx

    # 3) Match videos generated from `tracking_since` (2026-12-26~) onward with live metrics
    by_vid = {str(cv["id"]): cv for cv in channel_videos if cv.get("id")}
    ytq_by_video = {str(q.get("video") or ""): q for q in yt_queue if isinstance(q, dict)}
    tracked_videos: List[Dict[str, Any]] = []
    for item in produced:
        if not isinstance(item, dict):
            continue
        p_date = str(item.get("date") or "")
        if tracking_since and p_date and p_date < tracking_since:
            continue
        up = item.get("upload") or {}
        q_match = ytq_by_video.get(str(item.get("video") or "")) or {}
        vid = _extract_yt_video_id(str(up.get("video_id") or up.get("url") or q_match.get("video_id") or q_match.get("url") or ""))
        live = by_vid.get(vid) if vid else None
        if not live and item.get("title"):
            norm_t = re.sub(r"\s+", "", str(item.get("title") or "")).lower()[:16]
            if norm_t:
                live = next(
                    (cv for cv in channel_videos if norm_t in re.sub(r"\s+", "", str(cv.get("title") or "")).lower()),
                    None,
                )

        if vid and up.get("url"):
            up_status = "scheduled_private"
            up_label = f"비공개 예약 ({str(up.get('publish_at_kst') or up.get('visibility') or '')[:16]})"
        elif q_match.get("status") == "done" and q_match.get("url"):
            up_status = "scheduled_private"
            up_label = f"비공개 예약 ({str(q_match.get('publish_at_kst') or '')[:16]})"
        elif up.get("status") == "queued_3h_spacing" or q_match.get("status") == "pending":
            sched_up = str(q_match.get("scheduled_upload_kst") or up.get("scheduled_upload_kst") or "")[:16].replace("T", " ")
            up_status = "queued_3h_spacing"
            up_label = f"3h 간격 API 대기 ({sched_up} KST)"
        elif up.get("error"):
            up_status = "upload_skipped"
            up_label = f"업로드 보류 ({str(up.get('error'))[:40]})"
        else:
            up_status = "local_only"
            up_label = "로컬 생성 완료"

        ig_up = item.get("instagram_upload") or {}
        tracked_videos.append({
            "date": p_date or today_str,
            "slug": str(item.get("slug") or ""),
            "title": str(item.get("title") or ""),
            "format": str(item.get("format") or ""),
            "formatName": fmt_name_map.get(str(item.get("format") or ""), str(item.get("format") or "")),
            "viewsRank": int(item.get("views_rank") or 0),
            "voiceLabel": str(item.get("voice_label") or ""),
            "durationSec": float(item.get("duration_sec") or 0.0),
            "uploadStatus": up_status,
            "uploadLabel": up_label,
            "youtubeVideoId": vid or (str(live["id"]) if live else ""),
            "youtubeUrl": str(up.get("url") or q_match.get("url") or (live["url"] if live else "")),
            "publishAtKst": str(up.get("publish_at_kst") or q_match.get("publish_at_kst") or ""),
            "scheduledUploadKst": str(q_match.get("scheduled_upload_kst") or up.get("scheduled_upload_kst") or ""),
            "instagramStatus": str(ig_up.get("status") or ("queued" if ig_up.get("scheduled_ig_kst") else "-")),
            "instagramScheduledKst": str(ig_up.get("scheduled_ig_kst") or ""),
            "views": int(live["views"]) if live else 0,
            "viewsDelta": int(live.get("views_delta") or 0) if live else 0,
            "likes": int(live["likes"]) if live else 0,
            "comments": int(live["comments"]) if live else 0,
            "inquiryComments": int(live.get("inquiry_comments") or 0) if live else 0,
            "engagementScore": float(live.get("score") or 0.0) if live else 0.0,
            "reactionState": "live_collected" if live else ("awaiting_publish" if up_status in ("scheduled_private", "queued_3h_spacing") else "pending_upload"),
        })

    tracked_videos.sort(key=lambda x: (x["date"], -x["viewsRank"] if x["viewsRank"] else 0, x["views"]), reverse=True)

    ledger = {
        "ok": True,
        "syncedAt": now_iso,
        "today": today_str,
        "trackingSince": tracking_since,
        "liveApiSync": live_sync_result,
        "channelShortsCount": len(channel_videos),
        "totalChannelShortsViews": sum(int(x.get("views") or 0) for x in channel_videos),
        "trackedCount": len(tracked_videos),
        "trackedVideos": tracked_videos,
        "formatPerformance": format_perf,
        "nextDayRecommendedFormats": [fp["format"] for fp in format_perf[:3]],
        "ytUploadQueue": yt_queue[-20:],
        "igPublishQueue": ig_queue[-20:],
    }

    ledger_path.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")
    if DRIVE_REPORTS_MIRROR_DIR.exists() and DRIVE_REPORTS_MIRROR_DIR.resolve() != rep_root.resolve():
        try:
            shutil.copy2(ledger_path, DRIVE_REPORTS_MIRROR_DIR / ledger_path.name)
            if hist_path.exists():
                shutil.copy2(hist_path, DRIVE_REPORTS_MIRROR_DIR / hist_path.name)
        except Exception:
            pass

    # Persist lightweight summary into SQLite settings atomically via write_tx
    compact_summary = {
        "syncedAt": now_iso,
        "trackingSince": tracking_since,
        "trackedCount": len(tracked_videos),
        "channelShortsCount": len(channel_videos),
        "topFormats": format_perf[:5],
    }
    with write_tx(db_path) as conn:
        conn.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES ('shorts_last_reaction_sync_at', ?)",
            (now_iso,),
        )
        conn.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES ('shorts_reactions_summary_json', ?)",
            (json.dumps(compact_summary, ensure_ascii=False),),
        )

    return ledger


def get_viewer_reactions_report(
    *,
    db_path: Optional[str] = None,
    tracking_since: str = DEFAULT_TRACKING_SINCE,
    reports_root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Return latest viewer reaction tracker & live format ranking (fast local read, auto-builds from DB if absent)."""
    rep_root = reports_root or SHORTS_REPORTS_ROOT
    ledger_path = rep_root / "viewer_reactions_ledger.json"
    existing = _load_json_safe(ledger_path, None)
    if isinstance(existing, dict) and existing.get("ok") and existing.get("trackingSince") == tracking_since:
        # Always refresh queue counts & produced list swiftly without hitting external API
        return sync_viewer_reactions_and_reflect(
            db_path=db_path,
            tracking_since=tracking_since,
            sync_live_api=False,
            reports_root=rep_root,
        )
    return sync_viewer_reactions_and_reflect(
        db_path=db_path,
        tracking_since=tracking_since,
        sync_live_api=False,
        reports_root=rep_root,
    )


def process_pending_upload_queues() -> Dict[str, Any]:
    """Dispatch due YouTube (3h spacing) and Instagram (+2~4h cross-offset) official API upload queues."""
    py_exe = _resolve_shorts_python()
    script_path = SHORTS_PIPELINE_DIR / "daily_shorts_autopilot.py"
    if not script_path.exists():
        return {"ok": False, "error": f"스크립트 없음: {script_path}", "summary": "script_missing"}
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    proc = subprocess.run(
        [py_exe, "-u", str(script_path), "--mode", "analyze", "--process-yt-queue", "--process-ig-queue"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        cwd=str(REPO_DIR),
        env=env,
        timeout=180,
        creationflags=0x08000000 if os.name == "nt" else 0,
    )
    out_lines = [ln.strip() for ln in (proc.stdout or "").splitlines() if ln.strip()]
    err_lines = [ln.strip() for ln in (proc.stderr or "").splitlines() if ln.strip()]
    return {
        "ok": proc.returncode == 0,
        "exitCode": proc.returncode,
        "summary": out_lines[-1] if out_lines else (err_lines[-1] if err_lines else "processed"),
        "logs": (out_lines + err_lines)[-30:],
    }


def start_longform_render_job(
    *,
    query: str = "더룸",
    voice_id: str = "gemini:Kore",
    target_duration_sec: int = 300,
    style: str = "videomug",
    speed_factor: float = 1.22,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Start a background 16:9 5-minute Longform render job fusing Control Center SQLite blog posts + Google Drive."""
    q = (query or "더룸").strip()[:40]
    dur = max(120, min(600, int(target_duration_sec or 300)))
    st_mode = (style or "videomug").strip().lower()
    spd = max(0.85, min(1.35, float(speed_factor or 1.22)))
    _, _, v_name = (voice_id or "gemini:Kore").partition(":")
    voice_name = v_name if v_name in ("Kore", "Charon", "Aoede") else "Kore"

    py_exe = _resolve_shorts_python()
    if st_mode in ("ebs", "ebs_broadcast", "golden"):
        script_path = SHORTS_PIPELINE_DIR / "build_longform_v5_ebs.py"
        cmd = [
            py_exe,
            "-u",
            str(script_path),
        ]
    elif st_mode == "videomug":
        script_path = SHORTS_PIPELINE_DIR / "build_longform_videomug.py"
        cmd = [
            py_exe,
            "-u",
            str(script_path),
            "--query", q,
            "--voice", voice_name,
            "--speed", f"{spd:.2f}",
        ]
    else:
        script_path = SHORTS_PIPELINE_DIR / "build_longform_video.py"
        cmd = [
            py_exe,
            "-u",
            str(script_path),
            "--query", q,
            "--voice", voice_name,
            "--target-duration", str(dur),
        ]
    job_id = dt.datetime.now(KST).strftime("longform_%Y%m%d_%H%M%S_%f")[:27]
    job: Dict[str, Any] = {
        "jobId": job_id,
        "type": "longform",
        "mode": "longform_16x9",
        "style": st_mode,
        "speedFactor": spd,
        "query": q,
        "voiceId": f"gemini:{voice_name}",
        "targetDurationSec": dur,
        "status": "done" if dry_run else "running",
        "progressPct": 100 if dry_run else 8,
        "createdAt": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S"),
        "finishedAt": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S") if dry_run else "",
        "command": " ".join(cmd),
        "logs": [
            f"[통합관리센터 v4.1] 16:9 5분 롱폼 영상 생성 시작 (스타일={st_mode}, 속도={spd:.2f}x, 주제={q}, 음성=Gemini 3.8 {voice_name})",
            f"[실행 명령] {' '.join(cmd)}",
        ],
    }

    if dry_run:
        job["logs"].append("[DRY-RUN] 5분 롱폼 생성 명령 검증 완료 (실제 FFmpeg 실행 생략)")
        with JOBS_LOCK:
            ACTIVE_SHORTS_JOBS[job_id] = job
        _persist_job(job)
        return dict(job)

    if not script_path.exists():
        job["status"] = "failed"
        job["progressPct"] = 100
        job["logs"].append(f"[오류] 롱폼 생성 스크립트를 찾을 수 없습니다: {script_path}")
        with JOBS_LOCK:
            ACTIVE_SHORTS_JOBS[job_id] = job
        _persist_job(job)
        return dict(job)

    with JOBS_LOCK:
        ACTIVE_SHORTS_JOBS[job_id] = job
    _persist_job(job)

    def _lf_runner() -> None:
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
                    ACTIVE_SHORTS_JOBS[job_id]["logs"] = ACTIVE_SHORTS_JOBS[job_id]["logs"][-220:]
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

    threading.Thread(target=_lf_runner, daemon=True).start()
    return dict(job)
