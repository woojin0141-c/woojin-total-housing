r"""
우진토탈하우징(@인실반) 원클릭 숏츠 제작 스튜디오 (Web GUI + 자동 실행 런처)
=============================================================================
실행 방법:
  shorts-pipeline\쇼츠_스튜디오_실행.bat
  또는:
  shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\shorts_studio_app.py

기능:
  1. 소재/포맷 선택 (1~9번 + 자재 룩북 = 총 10종, 채널 적합도 자동 안내)
  2. 목소리 선택 (Gemini 3.8 Kore/Charon/Aoede/Fenrir, 대표님 ceo_main, 인실반 시그니처, 무음/ASMR)
  3. 콘텐츠 소스 선택 (실제 39개 우진 현장 포트폴리오 / 히로움 블로그 공감 주제·URL / 3D 시공 단면 주제)
  4. 영상 엔진 선택 (Blender+Omni 하이브리드 / 순수 Cycles 3D / 현장+나노바나나 AI / 현장 실사 무흔들림)
  5. 원클릭 [안티 요청문 복사] + [로컬 자동 생산 즉시 실행] + [실시간 진행 로그 확인]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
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
PROJECTS_MD_DIR = REPO_ROOT / "src" / "content" / "projects"
PUBLIC_IMG_DIR = REPO_ROOT / "public" / "images" / "projects"
JOBS_DIR = HERE / "output" / "_studio_jobs"
JOBS_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Catalog Data (Live-scanned Projects + 10 Official Formats + Voices + Engines)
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
        "default_engine": "blender_omni_hybrid",
        "default_source": "detail3d",
        "autopilot_supported": False,
        "summary": "Blender 5.3.1 OPTIX 3D 물리 뼈대 + Gemini Omni V2V 초실사 + 물리 ASMR (3대 조건 잠금)",
        "best_for": "하이엔드 시공 기술력 각인 (마이너스 걸레받이·히든도어·커튼박스)",
    },
    {
        "num": "보너스",
        "id": "material_lookbook",
        "name": "12초 자재 모음 룩북",
        "badge": "유튜브 전용",
        "ig_ok": False,
        "duration": "12~14초",
        "default_voice": "none:bgm",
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

ENGINES_CATALOG: list[dict[str, str]] = [
    {"id": "blender_omni_hybrid", "name": "Blender 3D 물리 뼈대 + Gemini Omni V2V 초실사 (공식 표준)", "cost": "약 ₩2~4천/편 · 최고 퀄리티"},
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


# ---------------------------------------------------------------------------
# Background Job Runner (Executes daily_shorts_autopilot.py cleanly)
# ---------------------------------------------------------------------------
JOBS_LOCK = threading.Lock()
ACTIVE_JOBS: dict[str, dict[str, Any]] = {}


def start_production_job(payload: dict[str, Any]) -> dict[str, Any]:
    job_id = dt.datetime.now().strftime("job_%Y%m%d_%H%M%S")
    job_file = JOBS_DIR / f"{job_id}.json"
    fmt_id = payload.get("format_id", "hiroom_empathy_story")
    voice_spec = payload.get("voice_id", "gemini:Kore")
    source_mode = payload.get("source_mode", "site")
    site_slug = payload.get("site_slug", "")
    upload_mode = payload.get("upload_mode", "preview_only")
    prompt_text = payload.get("prompt_text", "")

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
            "※ 3D 신규 단면·히로움 블로그 신규 크롤링/AI 비교 컷·2번/6번 전용 빌드는 "
            "오른쪽 [요청문 복사] 버튼을 눌러 안티그래비티 채팅에 붙여넣으시면 바로 심층 제작이 시작됩니다!"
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
    ]
    if v_engine == "gemini":
        cmd += ["--voice-engine", "gemini", "--gemini-voice", v_name or "Kore"]
    elif v_engine == "qwen":
        cmd += ["--voice-engine", "qwen", "--voice-profile", v_name or "ceo_main"]
    else:
        cmd += ["--voice-engine", "auto"]
    if upload_mode in ("youtube_only", "youtube_and_instagram"):
        cmd += ["--auto-upload", "--upload-engine", "api"]

    job_record["command"] = " ".join(cmd)
    job_record["status"] = "running"
    job_record["logs"].append(f"[자동 생산 시작] {' '.join(cmd)}")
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
<title>우진토탈하우징 숏츠 제작 스튜디오</title>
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
    --text: #f3f4f6;
    --muted: #9aa3b2;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; font-family: "Malgun Gothic", "Pretendard", system-ui, sans-serif;
    background: var(--bg); color: var(--text); line-height: 1.5;
  }
  header {
    padding: 20px 28px; border-bottom: 1px solid var(--border);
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
  .tabs { display: flex; gap: 8px; }
  .tab-btn {
    border: 1px solid var(--border); background: var(--card); color: var(--text);
    padding: 8px 16px; border-radius: 10px; cursor: pointer; font-weight: 700; font-size: 13px;
  }
  .tab-btn.active { background: var(--accent); color: #111; border-color: var(--accent); }

  main { max-width: 1420px; margin: 0 auto; padding: 22px 24px 48px; }
  .grid-main { display: grid; grid-template-columns: 1.45fr 1fr; gap: 22px; align-items: start; }
  @media (max-width: 1020px) { .grid-main { grid-template-columns: 1fr; } }

  .section {
    background: var(--panel); border: 1px solid var(--border); border-radius: 16px;
    padding: 18px 20px; margin-bottom: 18px;
  }
  .section-head {
    display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px;
  }
  .step-num {
    display: inline-flex; align-items: center; justify-content: center;
    width: 26px; height: 26px; border-radius: 8px; background: var(--accent); color: #111;
    font-weight: 800; font-size: 13px; margin-right: 8px;
  }
  .section h2 { margin: 0; font-size: 16px; display: flex; align-items: center; }

  .card-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(235px, 1fr)); gap: 10px; }
  .card {
    background: var(--card); border: 1.5px solid var(--border); border-radius: 12px;
    padding: 12px 14px; cursor: pointer; transition: .15s ease;
  }
  .card:hover { background: var(--card-hover); border-color: #465066; }
  .card.selected { border-color: var(--accent); background: rgba(229,147,72,.11); box-shadow: 0 0 0 1px var(--accent); }
  .card-top { display: flex; justify-content: space-between; align-items: center; gap: 6px; margin-bottom: 5px; }
  .card-title { font-weight: 800; font-size: 14px; }
  .card-desc { font-size: 12px; color: var(--muted); }

  .source-tabs { display: flex; gap: 8px; margin-bottom: 12px; flex-wrap: wrap; }
  .src-tab {
    padding: 7px 14px; border-radius: 10px; border: 1px solid var(--border);
    background: var(--card); color: var(--muted); cursor: pointer; font-weight: 700; font-size: 13px;
  }
  .src-tab.active { background: #293142; color: var(--text); border-color: var(--blue); }

  select, input[type="text"], textarea {
    width: 100%; background: #101319; color: var(--text); border: 1px solid var(--border);
    border-radius: 10px; padding: 10px 12px; font-size: 13px; font-family: inherit;
  }
  select:focus, input:focus, textarea:focus { outline: none; border-color: var(--accent); }
  label { display: block; font-size: 12px; color: var(--muted); margin: 10px 0 5px; font-weight: 700; }

  .sticky-panel { position: sticky; top: 18px; }
  .prompt-box {
    background: #0c0e13; border: 1px solid var(--border); border-radius: 12px;
    padding: 14px; font-family: Consolas, "Malgun Gothic", monospace; font-size: 13px;
    white-space: pre-wrap; color: #f6e7d8; min-height: 220px; line-height: 1.6;
  }
  .btn-row { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 14px; }
  .btn {
    border: none; border-radius: 11px; padding: 12px 14px; font-weight: 800; font-size: 14px;
    cursor: pointer; transition: .15s;
  }
  .btn-primary { background: var(--accent); color: #111; }
  .btn-primary:hover { filter: brightness(1.08); }
  .btn-run { background: var(--green); color: #0b1610; }
  .btn-run:hover { filter: brightness(1.06); }
  .btn-sub { background: var(--card); color: var(--text); border: 1px solid var(--border); }

  .log-box {
    margin-top: 14px; background: #0a0c10; border: 1px solid var(--border); border-radius: 10px;
    padding: 10px 12px; font-family: Consolas, monospace; font-size: 12px; color: #a7f3d0;
    max-height: 210px; overflow-y: auto; white-space: pre-wrap; display: none;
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
      소재 선택 → 목소리 선택 → 현장/히로움/3D 선택 → 영상 방식 선택 → 원클릭 요청·자동 생산
    </div>
  </div>
  <div class="tabs">
    <button class="tab-btn active" onclick="switchView('builder', this)">🎛️ 숏츠 맞춤 제작기</button>
    <button class="tab-btn" onclick="switchView('matrix', this)">📊 전체 10대 포맷 한눈에 표</button>
  </div>
</header>

<main>
  <!-- VIEW 1: BUILDER -->
  <div id="view-builder" class="grid-main">
    <div>
      <!-- STEP 1: FORMAT -->
      <div class="section">
        <div class="section-head">
          <h2><span class="step-num">1</span> 소재 · 포맷 스타일 선택 (10종)</h2>
          <span class="pill">클릭 시 추천 목소리·엔진 자동 세팅</span>
        </div>
        <div id="format-grid" class="card-grid"></div>
      </div>

      <!-- STEP 2: VOICE -->
      <div class="section">
        <div class="section-head">
          <h2><span class="step-num">2</span> 목소리 · 내레이션 선택</h2>
          <span class="pill blue">원패스 화자 고정 지원</span>
        </div>
        <div id="voice-grid" class="card-grid"></div>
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
        <input type="text" id="extra-note" placeholder="예: 현대리바트 정품 AS 강조, 25초 이내로 빠르게, 인스타 감성으로..." oninput="updatePrompt()">
      </div>

      <!-- STEP 4: ENGINE & UPLOAD -->
      <div class="section">
        <div class="section-head">
          <h2><span class="step-num">4</span> 영상 렌더링 방식 & 업로드 채널 선택</h2>
        </div>
        <div id="engine-grid" class="card-grid"></div>
        <label style="margin-top:14px;">발행 방식</label>
        <div class="source-tabs" style="margin-bottom:0;">
          <button class="src-tab active" data-up="preview_only" onclick="setUploadMode('preview_only')">👀 영상 먼저 확인 후 업로드</button>
          <button class="src-tab" data-up="youtube_only" onclick="setUploadMode('youtube_only')">▶️ 유튜브 공식 API 비공개 예약 (6~24h 지터)</button>
          <button class="src-tab" data-up="youtube_and_instagram" onclick="setUploadMode('youtube_and_instagram')">🚀 유튜브 공식 API + 인스타 시차 예약 (+2~4h)</button>
        </div>
      </div>
    </div>

    <!-- RIGHT STICKY PREVIEW & RUNNER -->
    <div class="sticky-panel">
      <div class="section">
        <div class="section-head">
          <h2>⚡ 내 선택 요약 & 원클릭 실행</h2>
          <span id="channel-badge" class="pill green">유튜브 + 인스타</span>
        </div>
        <div id="prompt-preview" class="prompt-box"></div>
        <div class="btn-row">
          <button class="btn btn-primary" onclick="copyPrompt()">📋 안티 요청문 복사</button>
          <button class="btn btn-run" onclick="runNow()">🚀 바로 자동 생산 실행</button>
        </div>
        <div style="font-size:12px;color:var(--muted);margin-top:10px;">
          • <b>[안티 요청문 복사]</b>: 복사 후 안티그래비티 채팅창에 붙여넣으면 3D·히로움 AI 컷 포함 모든 포맷을 즉시 제작합니다.<br>
          • <b>[바로 자동 생산 실행]</b>: 현장 실사 기반 자동화 포맷(1·3·4·5·7·8번·룩북)을 이 PC에서 즉시 렌더링합니다.
        </div>
        <div id="job-log" class="log-box"></div>
      </div>
    </div>
  </div>

  <!-- VIEW 2: MATRIX TABLE -->
  <div id="view-matrix" class="section hidden">
    <div class="section-head">
      <h2>📊 우진토탈하우징 생산 가능 숏츠 10대 방식 총정리 표</h2>
      <span class="pill">행 클릭 시 해당 포맷으로 바로 선택됨</span>
    </div>
    <div style="overflow-x:auto;">
      <table>
        <thead>
          <tr>
            <th>번호</th><th>포맷명</th><th>배포 채널</th><th>길이</th><th>기본 목소리</th><th>영상 엔진</th><th>핵심 특징 & 추천 용도</th>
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
const STATE = {
  format_id: 'formatB_3d_hybrid',
  voice_id: 'gemini:Charon',
  source_mode: 'detail3d',
  site_slug: '',
  hiroom_id: 'bathroom_regret',
  detail3d_id: 'ep03_curtainbox_led',
  engine_id: 'blender_omni_hybrid',
  upload_mode: 'preview_only',
};
let pollTimer = null;

async function init() {
  const res = await fetch('/api/catalog');
  DATA = await res.json();
  if (DATA.projects.length) STATE.site_slug = DATA.projects[0].slug;
  document.getElementById('site-count').textContent = DATA.projects.length;
  renderAll();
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
  // Formats
  const fg = document.getElementById('format-grid');
  fg.innerHTML = DATA.formats.map(f => `
    <div class="card ${STATE.format_id === f.id ? 'selected' : ''}" onclick="selectFormat('${f.id}')">
      <div class="card-top">
        <span class="card-title">${f.num} ${f.name}</span>
        <span class="pill ${f.ig_ok ? 'green' : 'blue'}" style="font-size:11px;">${f.badge}</span>
      </div>
      <div class="card-desc">${f.summary}</div>
    </div>
  `).join('');

  // Voices
  const vg = document.getElementById('voice-grid');
  vg.innerHTML = DATA.voices.map(v => `
    <div class="card ${STATE.voice_id === v.id ? 'selected' : ''}" onclick="STATE.voice_id='${v.id}';renderAll();">
      <div class="card-top"><span class="card-title">${v.name}</span></div>
      <div class="card-desc">${v.tag}</div>
    </div>
  `).join('');

  // Engines
  const eg = document.getElementById('engine-grid');
  eg.innerHTML = DATA.engines.map(e => `
    <div class="card ${STATE.engine_id === e.id ? 'selected' : ''}" onclick="STATE.engine_id='${e.id}';renderAll();">
      <div class="card-top"><span class="card-title">${e.name}</span></div>
      <div class="card-desc">${e.cost}</div>
    </div>
  `).join('');

  // Hiroom & 3D dropdowns
  const hs = document.getElementById('hiroom-select');
  hs.innerHTML = DATA.hiroom_topics.map(h => `<option value="${h.id}" ${h.id===STATE.hiroom_id?'selected':''}>${h.title} — ${h.angle}</option>`).join('');
  const ds = document.getElementById('detail3d-select');
  ds.innerHTML = DATA.detail3d_topics.map(d => `<option value="${d.id}" ${d.id===STATE.detail3d_id?'selected':''}>${d.title} (${d.status})</option>`).join('');

  // Matrix table
  const mb = document.getElementById('matrix-body');
  mb.innerHTML = DATA.formats.map(f => {
    const v = DATA.voices.find(x => x.id === f.default_voice);
    const e = DATA.engines.find(x => x.id === f.default_engine);
    return `<tr style="cursor:pointer" onclick="selectFormat('${f.id}');switchView('builder', document.querySelector('.tab-btn'));">
      <td><b>${f.num}</b></td>
      <td><b>${f.name}</b><br><span style="color:var(--muted);font-size:11px;">${f.id}</span></td>
      <td><span class="pill ${f.ig_ok ? 'green' : 'blue'}">${f.badge}</span></td>
      <td>${f.duration}</td>
      <td>${v ? v.name : f.default_voice}</td>
      <td>${e ? e.name : f.default_engine}</td>
      <td>${f.summary}<br><span style="color:var(--accent);font-size:12px;">추천: ${f.best_for}</span></td>
    </tr>`;
  }).join('');

  renderSourceTabs();
  renderSites();
}

function buildPromptText() {
  const f = DATA.formats.find(x => x.id === STATE.format_id) || DATA.formats[0];
  const v = DATA.voices.find(x => x.id === STATE.voice_id) || DATA.voices[0];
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
    preview_only: '영상 먼저 제작·미리보기 확인 후 업로드',
    youtube_only: '제작 후 유튜브 쇼츠(@인실반) 즉시 공개 + 고정댓글 등록',
    youtube_and_instagram: '제작 후 유튜브 쇼츠 + 인스타그램 릴스(@insil_van) 동시 업로드',
  };

  const badge = document.getElementById('channel-badge');
  badge.textContent = f.badge;
  badge.className = 'pill ' + (f.ig_ok ? 'green' : 'blue');

  const lines = [
    `[우진토탈하우징 숏츠 제작 요청]`,
    `1. 포맷/소재: ${f.num} ${f.name} (${f.id})`,
    `2. 목소리: ${v.name}`,
    `3. 콘텐츠 소스: ${srcDesc}`,
    `4. 영상 방식: ${e.name}`,
    `5. 업로드 방식: ${upMap[STATE.upload_mode]}`,
  ];
  if (f.id === 'formatB_3d_hybrid') {
    lines.push(`6. 필수 준수: 3대 브랜드 조건 잠금 + 3D_HYBRID_RENDER_MASTER_GUIDE 5대 무결함 법칙 적용`);
  }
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
    showToast('자동 생산이 시작되었습니다!');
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
        return  # Keep terminal clean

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
                "engines": ENGINES_CATALOG,
                "hiroom_topics": HIROOM_TOPICS,
                "detail3d_topics": DETAIL_3D_TOPICS,
                "projects": scan_projects(),
            })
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
    parser = argparse.ArgumentParser(description="우진토탈하우징 원클릭 숏츠 제작 스튜디오 웹 GUI")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    url = f"http://127.0.0.1:{args.port}/"
    server = ThreadingHTTPServer(("127.0.0.1", args.port), StudioHandler)
    print(f"=== 우진토탈하우징 숏츠 제작 스튜디오 실행 중: {url} ===", flush=True)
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
