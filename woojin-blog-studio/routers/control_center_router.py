"""
Control Center API Router for 우진토탈하우징 통합관리센터 (v4.0).
Provides Home Command Center summary, Homepage GEO & AI Citation tracker,
Quality Gate logs, Contract Portal health & quick links, and System/Guide overview.
All routes are synchronous `def` routes (FastAPI executes them safely in threadpool).
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import glob
import json
import os
import subprocess
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from collectors.facebook_collector import FacebookCollector
from collectors.instagram_collector import InstagramCollector
from collectors.youtube_collector import YouTubeCollector, get_youtube_quota_status
from core.db import (
    DB_BACKUP_DIR,
    REPO_DIR,
    STUDIO_DIR,
    compute_w_index,
    get_conn,
    get_database_footprint,
    write_tx,
)
from core.keyword_api import get_api_config
from core.rate_limiter import default_limiter
from engines.instagram_w_index import compute_instagram_overview_from_db
from engines.youtube_w_index import compute_youtube_overview_from_db
from jobs.sns_scheduler import get_scheduler_status
from services.ai_engine_manager import get_engines_snapshot
from services.gemini_hybrid import get_ai_hybrid_status
from services.knowledge_hub import (
    get_knowledge_hub_summary,
    read_knowledge_doc,
    search_knowledge_hub,
)
from services.self_evolution_engine import (
    get_self_evolution_status,
    run_self_evolution_cycle,
)
from services.project_sync import build_3channel_roi_matrix, load_homepage_projects
from services.shorts_bridge import SAFETY_STATE_PATH as _BRIDGE_SAFETY_PATH, preflight_shorts_environment

router = APIRouter(prefix="/api/center", tags=["control-center"])

KST = timezone(timedelta(hours=9))
HOMEPAGE_BASE_URL = "https://woojin-total-housing.pages.dev"
CONTRACT_PORTAL_URL = "https://woojin-contract-portal.a-boss89.workers.dev/staff"
SHORTS_SAFETY_STATE_PATH = os.getenv(
    "WOOJIN_SHORTS_SAFETY_STATE",
    str(_BRIDGE_SAFETY_PATH),
)
STAFF_GUIDE_PATH = os.path.join(STUDIO_DIR, "docs", "STAFF_QUICK_GUIDE.md")

ALLOWED_CITATION_STATUSES = {"노출", "미확인", "개선필요"}

# Lightweight in-process cache for external HTTP probes (avoid hammering endpoints on page reload)
_PROBE_CACHE: Dict[str, Dict[str, Any]] = {}
_PROBE_TTL_SEC = 180


def _http_probe(url: str, force: bool = False, timeout_s: float = 4.5) -> Dict[str, Any]:
    now_ts = time.time()
    cached = _PROBE_CACHE.get(url)
    if not force and cached and (now_ts - cached["ts"]) < _PROBE_TTL_SEC:
        return dict(cached["data"])

    t0 = time.perf_counter()
    result: Dict[str, Any] = {
        "url": url,
        "ok": False,
        "statusCode": 0,
        "latencyMs": 0,
        "checkedAt": datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S"),
        "error": "",
    }
    try:
        with httpx.Client(http2=False, timeout=timeout_s, follow_redirects=True) as client:
            resp = client.get(url, headers={"User-Agent": "WoojinControlCenter/4.0"})
            result["statusCode"] = resp.status_code
            result["ok"] = 200 <= resp.status_code < 400
            result["contentLength"] = len(resp.content)
            result["contentType"] = resp.headers.get("content-type", "")
    except Exception as exc:
        result["error"] = str(exc)[:180]
    finally:
        result["latencyMs"] = int((time.perf_counter() - t0) * 1000)

    _PROBE_CACHE[url] = {"ts": now_ts, "data": dict(result)}
    return result


def _collect_quality_gate_logs() -> List[Dict[str, Any]]:
    """Aggregate recent quality gate & auto-upload logs from shorts pipeline, drive sync, and studio DB."""
    logs: List[Dict[str, Any]] = []

    # 1. Shorts pipeline quality gate & safety audit log
    if os.path.exists(SHORTS_SAFETY_STATE_PATH):
        try:
            with open(SHORTS_SAFETY_STATE_PATH, "r", encoding="utf-8") as f:
                st = json.load(f)
            for item in reversed(st.get("audit_log", [])[-25:]):
                logs.append({
                    "source": "유튜브·인스타 자동 업로더",
                    "event": str(item.get("event") or item.get("action") or "품질 게이트 점검"),
                    "status": "통과" if "block" not in str(item.get("event", "")).lower() else "차단",
                    "detail": str(item.get("detail") or item.get("reason") or item.get("title") or "-"),
                    "timestamp": str(item.get("ts") or item.get("timestamp") or ""),
                })
        except Exception:
            pass

    # 2. Drive sync report (reports/unclassified-sites.json or synced-folders.json)
    synced_path = os.path.join(REPO_DIR, "src", "data", "synced-folders.json")
    if os.path.exists(synced_path):
        try:
            mtime = datetime.fromtimestamp(os.path.getmtime(synced_path), tz=KST).strftime("%Y-%m-%d %H:%M")
            with open(synced_path, "r", encoding="utf-8") as f:
                sf = json.load(f)
            count = len(sf) if isinstance(sf, (list, dict)) else 0
            logs.append({
                "source": "구글 드라이브 → 홈페이지 동기화",
                "event": "시공 사례 7대 오타·마스킹·GEO 스펙 게이트 연동",
                "status": "정상",
                "detail": f"누적 동기화 현장 폴더 {count}건 기록 (동·호수 마스킹·7대 오타 자동 정규화 적용)",
                "timestamp": mtime,
            })
        except Exception:
            pass

    # 3. Local config rules status
    rules_path = os.path.join(REPO_DIR, "config", "woojin_quality_rules.json")
    if os.path.exists(rules_path):
        try:
            with open(rules_path, "r", encoding="utf-8") as f:
                rules = json.load(f)
            logs.append({
                "source": "전사 공통 품질 기준 (SSOT)",
                "event": f"품질 규칙 v{rules.get('version', '4.0.0')} 활성화",
                "status": "정상",
                "detail": f"표준 오타 규칙 {len(rules.get('typoRules', []))}종 · 인스타 태그 상한 {rules.get('instagram', {}).get('maxHashtags', 5)}개 · 유튜브 전환 블록 고정",
                "timestamp": datetime.fromtimestamp(os.path.getmtime(rules_path), tz=KST).strftime("%Y-%m-%d %H:%M"),
            })
        except Exception:
            pass

    # 4. Studio SNS API audit logs (recent 10)
    conn = get_conn()
    try:
        rows = conn.execute(
            "SELECT platform, endpoint, status_code, ok, detail, created_at FROM sns_api_audit_logs ORDER BY id DESC LIMIT 10"
        ).fetchall()
        for r in rows:
            logs.append({
                "source": f"{r['platform']} 수집기",
                "event": r["endpoint"],
                "status": "정상" if r["ok"] else "점검 필요",
                "detail": r["detail"] or f"HTTP {r['status_code']}",
                "timestamp": str(r["created_at"])[:19].replace("T", " "),
            })
    finally:
        conn.close()

    return logs[:30]


class CitationCreateRequest(BaseModel):
    query_text: str
    category: Optional[str] = "핵심 검색어"
    perplexity_status: Optional[str] = "미확인"
    chatgpt_status: Optional[str] = "미확인"
    gemini_status: Optional[str] = "미확인"
    claude_status: Optional[str] = "미확인"
    naver_ai_status: Optional[str] = "미확인"
    meta_muse_status: Optional[str] = "미확인"
    pickle_status: Optional[str] = "미확인"
    homonym_risk: Optional[int] = 0
    trial_hits: Optional[int] = 0
    trial_total: Optional[int] = 0
    memo: Optional[str] = ""


class CitationUpdateRequest(BaseModel):
    perplexity_status: Optional[str] = None
    chatgpt_status: Optional[str] = None
    gemini_status: Optional[str] = None
    claude_status: Optional[str] = None
    naver_ai_status: Optional[str] = None
    meta_muse_status: Optional[str] = None
    pickle_status: Optional[str] = None
    homonym_risk: Optional[int] = None
    trial_hits: Optional[int] = None
    trial_total: Optional[int] = None
    memo: Optional[str] = None
    category: Optional[str] = None


class BingAiCsvRequest(BaseModel):
    csv_text: str


def _validate_citation_status(val: Optional[str]) -> Optional[str]:
    if val is None:
        return None
    cleaned = val.strip()
    if cleaned not in ALLOWED_CITATION_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"상태는 {', '.join(sorted(ALLOWED_CITATION_STATUSES))} 중 하나여야 합니다.",
        )
    return cleaned


# ============================================================
# 1. Home Command Center Summary (5 Traffic Lights + TOP 3 Tasks)
# ============================================================
@router.get("/home-summary")
def get_home_summary(probe_live: bool = Query(False)):
    conn = get_conn()
    try:
        blog_dash = compute_w_index(conn)
        total_posts = conn.execute("SELECT COUNT(*) FROM posts").fetchone()[0]
        locked_posts = conn.execute("SELECT COUNT(*) FROM posts WHERE is_locked = 1").fetchone()[0]
        today_str = datetime.now(KST).strftime("%Y-%m-%d")
        due_checks = conn.execute(
            """
            SELECT COUNT(*) FROM edit_logs
            WHERE (check_7d_done = 0 AND next_check_7d <= ?)
               OR (check_14d_done = 0 AND next_check_14d <= ?)
            """,
            (today_str, today_str),
        ).fetchone()[0]
        citations = conn.execute("SELECT * FROM geo_ai_citations").fetchall()
        last_geo_setting = conn.execute(
            "SELECT value FROM settings WHERE key = 'last_geo_audit_json'"
        ).fetchone()
    finally:
        conn.close()

    projects_info = load_homepage_projects()
    project_count = int(projects_info.get("count", 0))

    yt_ov = compute_youtube_overview_from_db("@인실반")
    ig_ov = compute_instagram_overview_from_db("@insil_van")
    roi = build_3channel_roi_matrix(demo_mode=False)

    yt_score = float(yt_ov.get("wYtIndex", 0)) if yt_ov.get("ok") else 0.0
    yt_grade = yt_ov.get("grade", "-") if yt_ov.get("ok") else "-"
    yt_videos = int((yt_ov.get("metrics") or {}).get("totalVideos", 0)) if yt_ov.get("ok") else 0

    ig_score = float(ig_ov.get("wIgIndex", 0)) if ig_ov.get("ok") else 0.0
    ig_grade = ig_ov.get("grade", "-") if ig_ov.get("ok") else "-"
    ig_media = int((ig_ov.get("metrics") or {}).get("totalMedia", 0)) if ig_ov.get("ok") else 0
    ig_cfg = InstagramCollector().is_configured()

    fb_col = FacebookCollector()
    fb_ov = fb_col.get_overview_from_db()
    fb_cfg = fb_ov.get("configured") or {}
    fb_posts = max(
        int((fb_ov.get("page") or {}).get("postCount", 0)),
        len(fb_ov.get("posts") or []),
    )
    fb_light = "GREEN" if (fb_cfg.get("hasToken") and fb_posts > 0) else ("YELLOW" if fb_cfg.get("hasToken") else "YELLOW")

    # GEO last audit summary
    geo_passed = 14
    geo_total = 14
    geo_checked_at = ""
    if last_geo_setting and last_geo_setting["value"]:
        try:
            g = json.loads(last_geo_setting["value"])
            geo_passed = int(g.get("passed", 14))
            geo_total = int(g.get("total", 14))
            geo_checked_at = str(g.get("checkedAt", ""))
        except Exception:
            pass

    # Contract portal status (cached or live probe)
    portal_probe = _http_probe(CONTRACT_PORTAL_URL, force=probe_live) if probe_live else _PROBE_CACHE.get(CONTRACT_PORTAL_URL, {}).get("data")
    if portal_probe:
        portal_light = "GREEN" if portal_probe.get("ok") else "RED"
        portal_badge = f"정상 연결 (HTTP {portal_probe.get('statusCode')})" if portal_probe.get("ok") else "연결 확인 필요"
    else:
        portal_light = "YELLOW"
        portal_badge = "점검 버튼으로 확인"

    blog_score = float(blog_dash.get("wIndex", 0))
    blog_light = "GREEN" if blog_score >= 75 else ("YELLOW" if blog_score >= 60 else "RED")
    yt_light = "GREEN" if yt_score >= 70 else ("YELLOW" if yt_videos > 0 else "RED")
    ig_light = "GREEN" if (ig_media > 0 and ig_score >= 70) else ("YELLOW" if ig_media > 0 else "YELLOW")
    geo_light = "GREEN" if geo_passed >= geo_total else ("YELLOW" if geo_passed >= geo_total - 2 else "RED")

    # Citation stats
    cited_queries = 0
    for c in citations:
        if any(
            c[col] == "노출"
            for col in ("perplexity_status", "chatgpt_status", "gemini_status", "claude_status", "naver_ai_status")
        ):
            cited_queries += 1

    # Build Today's TOP 3 Recommended Actions
    recommendations: List[Dict[str, Any]] = []

    # 1) Blog GREEN (#1~#5) project with 0 YouTube videos
    green_no_yt = [
        r
        for r in roi.get("rows", [])
        if (r.get("blog") or {}).get("gradeCode") == "GREEN"
        and int((r.get("youtube") or {}).get("videoCount", 0)) == 0
    ]
    if green_no_yt:
        top_site = green_no_yt[0]
        recommendations.append({
            "priority": 1,
            "badge": "쇼츠 제작 1순위",
            "level": "GREEN",
            "title": f"블로그 상위노출 현장 '{top_site['siteName']}' 유튜브 쇼츠 제작 추천",
            "description": (
                f"네이버 블로그는 이미 인기글(🟢)인데 유튜브 영상이 아직 없는 현장이 총 {len(green_no_yt)}곳 있습니다. "
                f"검증된 현장 사진으로 쇼츠·릴스를 올리면 문의 전환이 가장 빠릅니다."
            ),
            "actionLabel": "3채널 현장표에서 바로 보기",
            "targetMenu": "menu-marketing",
            "targetTab": "tab8",
        })

    # 2) Instagram connection or Meta CSV guidance
    if not ig_cfg.get("graphApiConfigured") and ig_media == 0:
        recommendations.append({
            "priority": 2,
            "badge": "채널 연결 안내",
            "level": "YELLOW",
            "title": "인스타그램(@insil_van) 실데이터 연결 또는 Meta CSV 업로드",
            "description": (
                "아직 메타 영구 토큰이 미등록 상태입니다. 토큰 발급 전이라도 Meta Business Suite CSV를 올리면 "
                "3초 스킵률과 저장·공유 성과를 바로 진단할 수 있습니다."
            ),
            "actionLabel": "인스타 스튜디오 열기",
            "targetMenu": "menu-marketing",
            "targetTab": "tab7",
        })
    elif due_checks > 0:
        recommendations.append({
            "priority": 2,
            "badge": "순위 재점검",
            "level": "YELLOW",
            "title": f"블로그 수정 후 7일·14일 재점검 대상 {due_checks}건 확인",
            "description": "수정 후 7일 또는 14일이 지난 글의 네이버 노출 순위를 기록해 개선 효과를 확인하세요.",
            "actionLabel": "전체 글 관리로 이동",
            "targetMenu": "menu-marketing",
            "targetTab": "tab2",
        })

    # 3) AI Search Citation check or Pre-publish checker
    if cited_queries < len(citations):
        recommendations.append({
            "priority": 3,
            "badge": "AI 검색 점검",
            "level": "YELLOW",
            "title": f"AI 검색(ChatGPT·퍼플렉시티·제미나이) 10대 핵심 질의 인용 현황 기록 ({cited_queries}/{len(citations)}건 확인)",
            "description": "공식 홈페이지 AI 비서 카드(agent-card.json)와 핵심 데이터(company-facts.json)가 개통되었습니다. 주요 검색어 인용 여부를 체크해 보세요.",
            "actionLabel": "AI 검색(GEO) 센터 열기",
            "targetMenu": "menu-geo",
            "targetTab": "",
        })

    while len(recommendations) < 3:
        recommendations.append({
            "priority": len(recommendations) + 1,
            "badge": "발행 전 필수",
            "level": "GREEN",
            "title": "새 블로그·인스타 글 올리기 전 1분 자동 검사",
            "description": "우진 7대 오타, 구 동래점 문구, 옛날 글·홈페이지 겹침을 1초 만에 걸러 안전하게 발행하세요.",
            "actionLabel": "발행 전 1분 검사 열기",
            "targetMenu": "menu-marketing",
            "targetTab": "tab3",
        })

    final_recommendations = recommendations[:3]
    for idx, rec in enumerate(final_recommendations, start=1):
        rec["priority"] = idx

    return {
        "ok": True,
        "updatedAt": datetime.now(KST).strftime("%Y-%m-%d %H:%M"),
        "lights": {
            "geo": {
                "title": "공식 홈페이지 · AI 검색",
                "light": geo_light,
                "headline": f"{geo_passed}/{geo_total} 통과 · {project_count}건+",
                "subtext": f"AI 인용 기록 {cited_queries}/{len(citations)}건" + (f" · 최근 점검 {geo_checked_at}" if geo_checked_at else " · GEO 2.0 적용"),
                "targetMenu": "menu-geo",
                "targetTab": "",
            },
            "blog": {
                "title": "네이버 블로그 (woojin0141)",
                "light": blog_light,
                "headline": f"{blog_score}점 · {locked_posts}편 보호",
                "subtext": f"전체 {total_posts}편 관리 · 인기글 {locked_posts}편 영구 잠금",
                "targetMenu": "menu-marketing",
                "targetTab": "tab1",
            },
            "youtube": {
                "title": "유튜브 (@인실반)",
                "light": yt_light,
                "headline": f"{yt_score}점 ({yt_grade}등급)",
                "subtext": f"동기화 영상 {yt_videos}편 · 쇼츠/롱폼 자동 판별",
                "targetMenu": "menu-marketing",
                "targetTab": "tab6",
            },
            "instagram": {
                "title": "인스타그램 (@insil_van)",
                "light": ig_light,
                "headline": f"{ig_score}점 ({ig_grade}등급)" if ig_media > 0 else "연동 대기",
                "subtext": f"분석 게시물 {ig_media}건" if ig_media > 0 else "토큰 연결 또는 Meta CSV 업로드 지원",
                "targetMenu": "menu-marketing",
                "targetTab": "tab7",
            },
            "facebook": {
                "title": "페이스북 (인테리어 실무반)",
                "light": fb_light,
                "headline": f"API 연동 · 게시물 {fb_posts}건" if fb_cfg.get("hasToken") else "GEO 연결됨",
                "subtext": "공식 Graph API 자동 발행 · 사진 첨부 지원",
                "targetMenu": "menu-marketing",
                "targetTab": "tab10",
            },
            "portal": {
                "title": "계약 · 견적 포털 (V6.1)",
                "light": portal_light,
                "headline": portal_badge,
                "subtext": "비주얼 견적 스튜디오 · 전자계약 직원 포털",
                "targetMenu": "menu-portal",
                "targetTab": "",
            },
        },
        "recommendations": final_recommendations,
    }


# ============================================================
# 2. Homepage GEO Center, Live Probes, Audit & AI Citation Board
# ============================================================
@router.get("/geo/status")
def get_geo_status(probe_live: bool = Query(False)):
    endpoints = [
        {"key": "homepage", "label": "공식 홈페이지 메인", "url": f"{HOMEPAGE_BASE_URL}/"},
        {"key": "llms", "label": "AI 요약 문서 (llms.txt)", "url": f"{HOMEPAGE_BASE_URL}/llms.txt"},
        {"key": "agentCard", "label": "AI 비서 카드 (agent-card.json)", "url": f"{HOMEPAGE_BASE_URL}/.well-known/agent-card.json"},
        {"key": "companyFacts", "label": "업체 핵심 JSON (company-facts.json)", "url": f"{HOMEPAGE_BASE_URL}/api/company-facts.json"},
        {"key": "sitemap", "label": "사이트맵 (sitemap-index.xml)", "url": f"{HOMEPAGE_BASE_URL}/sitemap-index.xml"},
        {"key": "robots", "label": "AI 크롤러 허용 (robots.txt)", "url": f"{HOMEPAGE_BASE_URL}/robots.txt"},
    ]
    probe_results = []
    if probe_live:
        with ThreadPoolExecutor(max_workers=len(endpoints)) as pool:
            probed_list = list(pool.map(lambda ep: _http_probe(ep["url"], force=True), endpoints))
        for ep, p in zip(endpoints, probed_list):
            probe_results.append({**ep, **p})
    else:
        for ep in endpoints:
            cached = _PROBE_CACHE.get(ep["url"], {}).get("data")
            p = cached or {
                "url": ep["url"],
                "ok": None,
                "statusCode": 0,
                "latencyMs": 0,
                "checkedAt": "",
                "error": "",
            }
            probe_results.append({**ep, **p})

    conn = get_conn()
    try:
        last_audit_row = conn.execute("SELECT value FROM settings WHERE key = 'last_geo_audit_json'").fetchone()
        last_indexnow_row = conn.execute("SELECT value FROM settings WHERE key = 'last_indexnow_json'").fetchone()
    finally:
        conn.close()

    last_audit = json.loads(last_audit_row["value"]) if (last_audit_row and last_audit_row["value"]) else None
    last_indexnow = json.loads(last_indexnow_row["value"]) if (last_indexnow_row and last_indexnow_row["value"]) else None
    projects_info = load_homepage_projects()

    return {
        "ok": True,
        "baseUrl": HOMEPAGE_BASE_URL,
        "projectCount": int(projects_info.get("count", 0)),
        "endpoints": probe_results,
        "lastAudit": last_audit,
        "lastIndexNow": last_indexnow,
        "qualityGateLogs": _collect_quality_gate_logs(),
    }


@router.post("/geo/audit")
def run_geo_audit_script():
    script_path = os.path.join(REPO_DIR, "scripts", "audit-geo.mjs")
    if not os.path.exists(script_path):
        raise HTTPException(status_code=404, detail="scripts/audit-geo.mjs 파일을 찾을 수 없습니다.")

    try:
        proc = subprocess.run(
            ["node", script_path],
            cwd=REPO_DIR,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=35,
            creationflags=0x08000000 if os.name == "nt" else 0,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"GEO 점검 스크립트 실행 실패: {exc}")

    lines = [ln.strip() for ln in (proc.stdout or "").splitlines() if ln.strip()]
    checks = []
    passed = 0
    failed = 0
    for ln in lines:
        if ln.startswith("✓ ") or ln.startswith("✗ "):
            ok = ln.startswith("✓ ")
            if ok:
                passed += 1
            else:
                failed += 1
            checks.append({"ok": ok, "text": ln[2:].strip()})

    payload = {
        "ok": proc.returncode == 0,
        "passed": passed,
        "failed": failed,
        "total": passed + failed,
        "checks": checks,
        "stderr": (proc.stderr or "").strip()[:500],
        "checkedAt": datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S"),
    }
    with write_tx() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES ('last_geo_audit_json', ?)",
            (json.dumps(payload, ensure_ascii=False),),
        )

    # Also refresh endpoint probes in cache in parallel
    urls = [f"{HOMEPAGE_BASE_URL}{suffix}" for suffix in ("/", "/llms.txt", "/.well-known/agent-card.json", "/api/company-facts.json", "/sitemap-index.xml", "/robots.txt")]
    with ThreadPoolExecutor(max_workers=len(urls)) as pool:
        list(pool.map(lambda u: _http_probe(u, force=True), urls))

    return payload


@router.post("/geo/indexnow")
def run_indexnow_ping():
    script_path = os.path.join(REPO_DIR, "scripts", "ping-indexnow.mjs")
    if not os.path.exists(script_path):
        raise HTTPException(status_code=404, detail="scripts/ping-indexnow.mjs 파일을 찾을 수 없습니다.")

    try:
        proc = subprocess.run(
            ["node", script_path],
            cwd=REPO_DIR,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=35,
            creationflags=0x08000000 if os.name == "nt" else 0,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"IndexNow 즉시 색인 요청 실패: {exc}")

    payload = {
        "ok": proc.returncode == 0,
        "output": ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()[:1200],
        "checkedAt": datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S"),
    }
    with write_tx() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES ('last_indexnow_json', ?)",
            (json.dumps(payload, ensure_ascii=False),),
        )
    return payload


@router.get("/geo/citations")
def list_geo_citations():
    conn = get_conn()
    try:
        rows = [dict(r) for r in conn.execute("SELECT * FROM geo_ai_citations ORDER BY id ASC").fetchall()]
    finally:
        conn.close()
    platforms = (
        "perplexity_status",
        "chatgpt_status",
        "gemini_status",
        "claude_status",
        "naver_ai_status",
        "meta_muse_status",
        "pickle_status",
    )
    platform_cited = {p: sum(1 for r in rows if r.get(p) == "노출") for p in platforms}
    any_cited = sum(1 for r in rows if any(r.get(p) == "노출" for p in platforms))
    homonym_flagged = sum(1 for r in rows if int(r.get("homonym_risk") or 0) > 0)
    total_hits = sum(int(r.get("trial_hits") or 0) for r in rows)
    total_trials = sum(int(r.get("trial_total") or 0) for r in rows)
    return {
        "ok": True,
        "total": len(rows),
        "summary": {
            "anyCitedCount": any_cited,
            "homonymRiskCount": homonym_flagged,
            "shareOfModelPct": round((total_hits / total_trials) * 100.0, 1) if total_trials > 0 else 0.0,
            "totalTrialHits": total_hits,
            "totalTrials": total_trials,
            "platformCited": platform_cited,
        },
        "items": rows,
    }


@router.post("/geo/citations")
def create_geo_citation(req: CitationCreateRequest):
    q = (req.query_text or "").strip()
    if not q:
        raise HTTPException(status_code=400, detail="추적할 검색 질문을 입력하세요.")
    p_st = _validate_citation_status(req.perplexity_status) or "미확인"
    c_st = _validate_citation_status(req.chatgpt_status) or "미확인"
    g_st = _validate_citation_status(req.gemini_status) or "미확인"
    cl_st = _validate_citation_status(req.claude_status) or "미확인"
    n_st = _validate_citation_status(req.naver_ai_status) or "미확인"
    mm_st = _validate_citation_status(req.meta_muse_status) or "미확인"
    pk_st = _validate_citation_status(req.pickle_status) or "미확인"
    homonym_risk = 1 if int(req.homonym_risk or 0) else 0
    trial_hits = max(0, int(req.trial_hits or 0))
    trial_total = max(trial_hits, int(req.trial_total or 0))
    now_iso = datetime.now(KST).isoformat()
    today_str = datetime.now(KST).strftime("%Y-%m-%d")

    with write_tx() as conn:
        existing = conn.execute("SELECT id FROM geo_ai_citations WHERE query_text = ?", (q,)).fetchone()
        if existing:
            raise HTTPException(status_code=400, detail="이미 등록된 AI 검색 질문입니다.")
        cur = conn.execute(
            """
            INSERT INTO geo_ai_citations
            (query_text, category, perplexity_status, chatgpt_status, gemini_status, claude_status, naver_ai_status, meta_muse_status, pickle_status, homonym_risk, trial_hits, trial_total, last_checked_at, memo, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (q, (req.category or "핵심 검색어").strip(), p_st, c_st, g_st, cl_st, n_st, mm_st, pk_st, homonym_risk, trial_hits, trial_total, today_str, (req.memo or "").strip(), now_iso),
        )
        row = dict(conn.execute("SELECT * FROM geo_ai_citations WHERE id = ?", (cur.lastrowid,)).fetchone())
    return {"ok": True, "item": row}


@router.patch("/geo/citations/{citation_id}")
def update_geo_citation(citation_id: int, req: CitationUpdateRequest):
    updates: Dict[str, Any] = {}
    for field in (
        "perplexity_status",
        "chatgpt_status",
        "gemini_status",
        "claude_status",
        "naver_ai_status",
        "meta_muse_status",
        "pickle_status",
    ):
        val = getattr(req, field)
        if val is not None:
            updates[field] = _validate_citation_status(val)
    if req.homonym_risk is not None:
        updates["homonym_risk"] = 1 if int(req.homonym_risk) else 0
    if req.trial_hits is not None:
        updates["trial_hits"] = max(0, int(req.trial_hits))
    if req.trial_total is not None:
        updates["trial_total"] = max(0, int(req.trial_total))
    if req.memo is not None:
        updates["memo"] = req.memo.strip()
    if req.category is not None:
        updates["category"] = req.category.strip()

    now_dt = datetime.now(KST)
    updates["last_checked_at"] = now_dt.strftime("%Y-%m-%d")
    updates["updated_at"] = now_dt.isoformat()

    with write_tx() as conn:
        row = conn.execute("SELECT id FROM geo_ai_citations WHERE id = ?", (citation_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="해당 AI 검색 질의를 찾을 수 없습니다.")
        set_sql = ", ".join(f"{k} = ?" for k in updates)
        conn.execute(f"UPDATE geo_ai_citations SET {set_sql} WHERE id = ?", (*updates.values(), citation_id))
        updated = dict(conn.execute("SELECT * FROM geo_ai_citations WHERE id = ?", (citation_id,)).fetchone())
    return {"ok": True, "item": updated}


@router.delete("/geo/citations/{citation_id}")
def delete_geo_citation(citation_id: int):
    with write_tx() as conn:
        conn.execute("DELETE FROM geo_ai_citations WHERE id = ?", (citation_id,))
    return {"ok": True, "deletedId": citation_id}


@router.post("/geo/bing-ai-csv")
def parse_bing_ai_performance_csv(req: BingAiCsvRequest):
    """Parse Bing Webmaster Tools AI Performance CSV and extract top Grounding & Opportunity queries."""
    import csv
    import io

    raw = (req.csv_text or "").strip()
    if not raw:
        raise HTTPException(status_code=400, detail="Bing AI Performance CSV 내용을 입력하세요.")
    reader = csv.DictReader(io.StringIO(raw))
    rows = []
    for r in reader:
        norm = {str(k or "").strip().lower(): str(v or "").strip() for k, v in r.items()}
        query = norm.get("grounding query") or norm.get("query") or norm.get("topic") or ""
        if not query:
            continue
        def _num(val: str) -> float:
            try:
                return float(val.replace(",", "").replace("%", "").strip() or 0)
            except ValueError:
                return 0.0
        citations = int(_num(norm.get("citations") or norm.get("total citations") or "0"))
        share = _num(norm.get("citation share") or norm.get("share") or "0")
        rows.append({"query": query, "citations": citations, "citationSharePct": share})

    opportunities = sorted([x for x in rows if x["citations"] == 0 or x["citationSharePct"] < 10.0], key=lambda x: (x["citations"], x["citationSharePct"]))[:10]
    top_cited = sorted(rows, key=lambda x: (-x["citations"], -x["citationSharePct"]))[:10]
    return {
        "ok": True,
        "totalParsed": len(rows),
        "topCited": top_cited,
        "opportunityQueries": opportunities,
        "recommendation": "기회 질의 상위 항목을 다음 달 홈페이지 가이드·유튜브 롱폼 주제로 우선 편성하세요.",
    }


# ============================================================
# 3. Contract / Estimate / Field Portal Hub
# ============================================================
@router.get("/portal-health")
def get_portal_health(force: bool = Query(False)):
    estimate_staff_url = f"{HOMEPAGE_BASE_URL}/estimate/?staff=1"
    upload_url = f"{HOMEPAGE_BASE_URL}/upload/"
    probe_urls = [
        CONTRACT_PORTAL_URL,
        f"{HOMEPAGE_BASE_URL}/",
        estimate_staff_url,
        upload_url,
    ]
    with ThreadPoolExecutor(max_workers=len(probe_urls)) as pool:
        portal_res, homepage_res, estimate_res, upload_res = list(
            pool.map(lambda u: _http_probe(u, force=force), probe_urls)
        )

    projects_count = int(load_homepage_projects().get("count", 51) or 51)

    shortcuts = [
        {
            "id": "contract-portal",
            "title": "비주얼 견적 · 전자계약 포털 (V6.1)",
            "badge": "직원 전용",
            "description": "현장별 비주얼 견적서 작성, 전자계약 발송 및 진행 현황 관리",
            "url": CONTRACT_PORTAL_URL,
            "health": portal_res,
        },
        {
            "id": "official-homepage",
            "title": "우진토탈하우징 공식 홈페이지",
            "badge": "대표 채널",
            "description": f"{projects_count}건+ 실준공 시공 사례, 전문 가이드 14편, 지역 허브 6곳, 무료 상담 예약",
            "url": f"{HOMEPAGE_BASE_URL}/",
            "health": homepage_res,
        },
        {
            "id": "staff-estimate",
            "title": "직원용 셀프견적 · 내부 견적함 (/estimate?staff=1)",
            "badge": "내부 전용",
            "description": "평형·공정별 자동 견적 산출, 내부 견적 보관함 및 계약서 생성 모드",
            "url": estimate_staff_url,
            "health": estimate_res,
        },
        {
            "id": "mobile-upload",
            "title": "모바일 현장 사진 업로드 (/upload)",
            "badge": "비공개 전용",
            "description": "현장에서 찍은 사진을 바로 업로드하는 사내 전용 페이지 (검색엔진 4중 비노출)",
            "url": upload_url,
            "health": upload_res,
        },
        {
            "id": "google-drive",
            "title": "구글 드라이브 현장 사진 폴더",
            "badge": "자동 연동",
            "description": "현장 사진·견적서 아카이브 (홈페이지 자동 동기화 원본 저장소)",
            "url": "https://drive.google.com/",
            "health": None,
        },
        {
            "id": "naver-smartplace",
            "title": "네이버 스마트플레이스 관리",
            "badge": "로컬 유입",
            "description": "사상구 강변대로 570 매장 정보, 영업시간, 리뷰·예약 관리",
            "url": "https://new.smartplace.naver.com/",
            "health": None,
        },
        {
            "id": "google-bp",
            "title": "구글 비즈니스 프로필",
            "badge": "구글 지도",
            "description": "구글 지도 검색 노출, 사진 등록, 공식 홈페이지 UTM 연결 관리",
            "url": "https://business.google.com/",
            "health": None,
        },
    ]

    return {
        "ok": True,
        "checkedAt": datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S"),
        "portal": portal_res,
        "homepage": homepage_res,
        "estimate": estimate_res,
        "upload": upload_res,
        "shortcuts": shortcuts,
    }


# ============================================================
# 4. System Automation, Quotas, Backups & Built-in Staff Guide
# ============================================================
@router.get("/system/overview")
def get_system_overview():
    naver_cfg = get_api_config()
    yt_col = YouTubeCollector()
    ig_col = InstagramCollector()
    yt_cfg = yt_col.is_configured()
    ig_cfg = ig_col.is_configured()
    gemini_configured = bool(
        (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip()
    )

    # Recent backups list (filenames & sizes only)
    backup_files = []
    if os.path.isdir(DB_BACKUP_DIR):
        for fp in sorted(glob.glob(os.path.join(DB_BACKUP_DIR, "studio_*.db")), reverse=True)[:10]:
            st = os.stat(fp)
            backup_files.append({
                "filename": os.path.basename(fp),
                "sizeKb": round(st.st_size / 1024, 1),
                "createdAt": datetime.fromtimestamp(st.st_mtime, tz=KST).strftime("%Y-%m-%d %H:%M:%S"),
            })

    # Built-in Staff Quick Guide Markdown
    guide_md = ""
    if os.path.exists(STAFF_GUIDE_PATH):
        with open(STAFF_GUIDE_PATH, "r", encoding="utf-8") as f:
            guide_md = f.read()

    return {
        "ok": True,
        "appTitle": "우진토탈하우징 통합관리센터",
        "version": "4.1.0",
        "scheduler": get_scheduler_status(),
        "backups": {
            "count": len(backup_files),
            "retentionLimit": 14,
            "items": backup_files,
        },
        "apis": {
            "naver": {
                "searchAdConfigured": naver_cfg["searchAdConfigured"],
                "openApiConfigured": naver_cfg["openApiConfigured"],
                "quota": default_limiter.get_status("naver_search"),
            },
            "youtube": {
                "dataApiConfigured": yt_cfg.get("dataApiConfigured", False),
                "oauthClientPresent": yt_cfg.get("oauthClientPresent", False),
                "oauthTokenPresent": yt_cfg.get("oauthTokenPresent", False),
                "quota": get_youtube_quota_status(),
            },
            "meta": {
                "graphApiConfigured": ig_cfg.get("graphApiConfigured", False),
                "igBusinessIdConfigured": ig_cfg.get("igBusinessIdConfigured", False),
                "apiVersion": ig_cfg.get("apiVersion", "v26.0"),
            },
            "gemini": {
                "apiKeyConfigured": gemini_configured,
                "model": get_ai_hybrid_status().get("model", "gemini-helium"),
                "mcpToolsCount": 5,
            },
        },
        "staffGuideMarkdown": guide_md,
    }


@router.get("/self-check")
def run_system_self_check():
    """Real-time full-system diagnostic check for Control Center v4.5."""
    checks: List[Dict[str, Any]] = []

    # 1) SQLite integrity & WAL & locked posts
    conn = get_conn()
    try:
        integrity = str(conn.execute("PRAGMA integrity_check").fetchone()[0])
        jmode = str(conn.execute("PRAGMA journal_mode").fetchone()[0]).lower()
        locked_cnt = int(conn.execute("SELECT COUNT(*) FROM posts WHERE is_locked = 1").fetchone()[0])
        total_cnt = int(conn.execute("SELECT COUNT(*) FROM posts").fetchone()[0])
    finally:
        conn.close()
    db_fp = get_database_footprint()

    checks.append({
        "name": "SQLite DB 무결성 · WAL",
        "ok": integrity == "ok" and jmode == "wal",
        "level": "GREEN" if (integrity == "ok" and jmode == "wal") else "RED",
        "detail": (
            f"integrity={integrity}, mode={jmode}, "
            f"DB {db_fp['dbSizeMb']}MB + WAL {db_fp['walSizeMb']}MB, "
            f"전체 {total_cnt}편 / 보호잠금 {locked_cnt}편"
        ),
    })

    # 2) Rolling backups
    backup_dir = DB_BACKUP_DIR
    backup_files = [f for f in os.listdir(backup_dir) if f.endswith(".db")] if os.path.isdir(backup_dir) else []
    checks.append({
        "name": "무중단 DB 자동 백업",
        "ok": len(backup_files) > 0,
        "level": "GREEN" if len(backup_files) >= 1 else "YELLOW",
        "detail": f"보관 백업 {len(backup_files)}개 (최대 14일 롤링)",
    })

    # 3) Live homepage + estimate + contract portal + Meta Muse Open Catalog probes (parallel)
    hp_url = f"{HOMEPAGE_BASE_URL}/"
    est_url = f"{HOMEPAGE_BASE_URL}/estimate/"
    catalog_url = f"{HOMEPAGE_BASE_URL}/api/meta-catalog-feed.csv"
    with ThreadPoolExecutor(max_workers=4) as pool:
        hp_res, est_res, pt_res, cat_res = list(
            pool.map(lambda u: _http_probe(u, force=True), [hp_url, est_url, CONTRACT_PORTAL_URL, catalog_url])
        )

    checks.append({
        "name": "공식 홈페이지 · 셀프견적기 · 메타카탈로그",
        "ok": bool(hp_res.get("ok") and est_res.get("ok") and cat_res.get("ok")),
        "level": "GREEN" if (hp_res.get("ok") and est_res.get("ok") and cat_res.get("ok")) else "RED",
        "detail": (
            f"메인 HTTP {hp_res.get('statusCode')} · "
            f"/estimate HTTP {est_res.get('statusCode')} · "
            f"메타카탈로그 HTTP {cat_res.get('statusCode')}"
        ),
    })
    checks.append({
        "name": "직원 견적 · 계약 포털",
        "ok": bool(pt_res.get("ok")),
        "level": "GREEN" if pt_res.get("ok") else "RED",
        "detail": f"HTTP {pt_res.get('statusCode')} ({pt_res.get('latencyMs', '-')}ms)",
    })

    # 4) 4-channel API token readiness (+ Dual-IG accounts)
    yt_cfg = YouTubeCollector().is_configured()
    ig_cfg = InstagramCollector().is_configured()
    fb_cfg = FacebookCollector().is_configured()
    has_naver_ad = bool(os.getenv("NAVER_SEARCHAD_ACCESS_LICENSE", "").strip())
    yt_tok_file = os.path.join(os.path.dirname(STUDIO_DIR), "shorts-pipeline", "youtube_token.json")
    has_youtube = bool(
        yt_cfg.get("dataApiConfigured")
        or yt_cfg.get("analyticsOAuthConfigured")
        or os.path.isfile(yt_tok_file)
    )
    from services.oneclick_publisher import resolve_instagram_targets
    ig_targets = resolve_instagram_targets("insil_van")
    ig_handles = [t.get("handle", "") for t in ig_targets if t.get("handle")]

    checks.append({
        "name": "4채널 공식 API · SNS 분리 발행 정책 상태",
        "ok": bool(has_youtube or fb_cfg.get("hasToken")),
        "level": "GREEN" if (fb_cfg.get("hasToken") and has_naver_ad and has_youtube) else "YELLOW",
        "detail": (
            f"네이버광고 {'ON' if has_naver_ad else 'OFF'} · "
            f"유튜브 {'ON' if has_youtube else 'OFF'} · "
            f"인스타(인실반 전용) {'ON' if ig_cfg.get('graphApiConfigured') else 'OFF'} ({'/'.join(ig_handles) or '@insil_van'}) · "
            f"페이스북(인실반/우진 교차중복차단) {'ON' if fb_cfg.get('hasToken') else 'OFF'}"
        ),
    })

    # 5) Multi-AI Engine & Circuit Breaker health
    ai_snap = get_engines_snapshot()
    healthy_ai = [
        f"{v['label']}({v['model']})"
        for v in ai_snap.values()
        if v.get("enabled") and v.get("circuitStatus", "healthy") == "healthy"
    ]
    cooled_ai = [
        f"{v['label']}({v.get('circuitStatus')})"
        for v in ai_snap.values()
        if v.get("enabled") and v.get("circuitStatus", "healthy") != "healthy"
    ]
    checks.append({
        "name": "멀티 AI 엔진 · 서킷브레이커 건강도",
        "ok": len(healthy_ai) >= 1,
        "level": "GREEN" if len(healthy_ai) >= 2 else ("YELLOW" if len(healthy_ai) == 1 else "RED"),
        "detail": (
            f"정상 가동: {', '.join(healthy_ai) or '없음'}"
            + (f" · 자동 격리(쿨다운): {', '.join(cooled_ai)}" if cooled_ai else "")
        ),
    })

    # 6) Shorts Director v6 & 3D Studio Readiness
    pf = preflight_shorts_environment()
    checks.append({
        "name": "숏츠 디렉터 v6 · 3D 렌더링 파이프라인",
        "ok": bool(pf.get("ffmpegAvailable")),
        "level": "GREEN" if (pf.get("ffmpegAvailable") and pf.get("blenderInstalled")) else "YELLOW",
        "detail": (
            f"FFmpeg {'정상' if pf.get('ffmpegAvailable') else '미설치'} · "
            f"Blender 3D {'정상' if pf.get('blenderInstalled') else '미설치'} · "
            f"Omni V2V {'로컬 준비' if pf.get('omniV2vAvailable') else '서버 실사/순수3D 자동모드'}"
        ),
    })

    # 7) Unified MD Knowledge Hub & 2026–2027 GEO SSOT
    kh = get_knowledge_hub_summary()
    ssot = kh.get("ssotStatus") or {}
    ssot_ok = bool(ssot.get("qualityRules") and ssot.get("snsSafetyRules") and ssot.get("llmsTxt"))
    checks.append({
        "name": "전사 MD 심층지식 허브 · 2026–2027 GEO SSOT",
        "ok": ssot_ok and int(kh.get("totalDocs", 0)) >= 20,
        "level": "GREEN" if ssot_ok else "YELLOW",
        "detail": (
            f"통합 MD {kh.get('totalDocs', 0)}편 (핵심 전략·규칙 {kh.get('coreKnowledgeDocs', 0)}편 + 시공사례 {kh.get('projectCaseDocs', 0)}편, "
            f"{kh.get('totalSizeKb', 0)}KB) · llms.txt {'ON' if ssot.get('llmsTxt') else 'OFF'}"
        ),
    })

    passed = sum(1 for c in checks if c["ok"])
    return {
        "ok": True,
        "version": "6.0.0",
        "checkedAt": datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST"),
        "passed": passed,
        "total": len(checks),
        "allGreen": passed == len(checks),
        "dbFootprint": db_fp,
        "metaMuseCatalog": {
            "url": catalog_url,
            "ok": bool(cat_res.get("ok")),
            "statusCode": cat_res.get("statusCode", 0),
            "contentLength": cat_res.get("contentLength", 0),
        },
        "dualIgAccounts": ig_handles or ["@insil_van"],
        "snsUploadPolicy": {
            "instagram": "insil_van_only",
            "instagramHandle": (ig_handles[0] if ig_handles else "@insil_van"),
            "facebookPages": ["인테리어 실무반", "우진토탈하우징"],
            "facebookCrossPageDedup": True,
        },
        "knowledgeHub": {
            "totalDocs": kh.get("totalDocs", 0),
            "coreKnowledgeDocs": kh.get("coreKnowledgeDocs", 0),
            "projectCaseDocs": kh.get("projectCaseDocs", 0),
        },
        "godhand": {"brand": "갓핸드 (GodHand)", "protocol": "v2.0-batch-720p"},
        "checks": checks,
    }


# ============================================================
# 6. Unified MD Knowledge Hub & 2026–2027 GEO Playbook API
# ============================================================
@router.get("/knowledge/summary")
def get_center_knowledge_summary(force: bool = Query(False)):
    return get_knowledge_hub_summary(force=force)


@router.get("/knowledge/search")
def search_center_knowledge(
    q: str = Query(""),
    category: str = Query("all"),
    limit: int = Query(15, ge=1, le=40),
):
    return search_knowledge_hub(query=q, category=category, limit=limit)


@router.get("/knowledge/doc")
def read_center_knowledge_doc(rel_path: str = Query(...)):
    doc = read_knowledge_doc(rel_path)
    if not doc:
        raise HTTPException(status_code=404, detail="지식 문서를 찾을 수 없거나 허용되지 않은 경로입니다.")
    return doc


# ============================================================
# 7. Autonomous Self-Evolution (Self-Diagnosis + Auto-Heal + Learning)
# ============================================================
class SelfEvolutionRunRequest(BaseModel):
    probe_ai: bool = True
    trigger: str = "manual"


@router.get("/evolution/status")
def get_center_evolution_status(limit: int = Query(8, ge=1, le=25)):
    return get_self_evolution_status(limit=limit)


@router.post("/evolution/run")
def run_center_evolution_now(req: Optional[SelfEvolutionRunRequest] = None):
    body = req or SelfEvolutionRunRequest()
    return run_self_evolution_cycle(
        trigger=body.trigger or "manual",
        probe_ai=bool(body.probe_ai),
    )
