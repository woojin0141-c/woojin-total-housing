"""
우진토탈하우징 통합관리센터 v6.1 — 자율 자가진단 · 자가복구 · 자가진화 엔진 (Self-Evolution Engine).

4단계 무중단 폐루프 (Rule #1 준수: 외부 무단 발행 0건 · 인기글 49편 영구 보호 · @insil_van 단독 정책):
  1) 전수 자가진단 (Diagnostics): DB/WAL · 백업 · AI 엔진 서킷 · 숏츠 v6/3D · MD 지식허브 · SNS 분리정책
  2) 무중단 자가복구 (Auto-Heal): SQLite PRAGMA optimize · 24h 백업 자동 보강 · MD 지식허브 재인덱싱 ·
     만료 AI 키(401) 서킷 격리 · 14일 초과 임시 작업파일 정리
  3) 크로스채널 자가학습 (Closed-Loop Learning): 블로그 인기글 DNA + 조회 상위 20% + 3채널 ROI 갭 분석
  4) 자가진화 과제 도출 (Evolution Backlog): 우선순위별 즉시 실행 처방 생성 및 SQLite 세대 원장 기록
"""
from __future__ import annotations

import glob
import json
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.db import (
    DATA_DIR,
    DB_BACKUP_DIR,
    backup_database,
    get_conn,
    get_database_footprint,
    optimize_database,
    write_tx,
)
from services.ai_engine_manager import get_engines_snapshot, ping_ai_engines
from services.knowledge_hub import get_knowledge_hub_summary
from services.project_sync import build_3channel_roi_matrix
from services.self_learning_engine import run_self_learning_cycle
from services.shorts_bridge import SHORTS_JOBS_DIR, preflight_shorts_environment

KST = timezone(timedelta(hours=9))
EVOLUTION_STATE_PATH = Path(DATA_DIR) / "self_evolution_state.json"


def ensure_self_evolution_table(db_path: Optional[str] = None) -> None:
    with write_tx(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS self_evolution_cycles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                cycle_no INTEGER NOT NULL,
                trigger TEXT NOT NULL DEFAULT 'manual',
                evolution_score INTEGER NOT NULL DEFAULT 0,
                healed_count INTEGER NOT NULL DEFAULT 0,
                learning_generation INTEGER NOT NULL DEFAULT 0,
                md_docs_indexed INTEGER NOT NULL DEFAULT 0,
                summary TEXT DEFAULT '',
                payload_json TEXT DEFAULT '{}',
                created_at TEXT NOT NULL
            );
            """
        )


def _auto_heal_db_and_backups(db_path: Optional[str] = None) -> List[str]:
    healed: List[str] = []
    try:
        optimize_database(db_path)
        healed.append("SQLite PRAGMA optimize 실행 완료")
    except Exception:
        pass

    # Create a rolling backup automatically if none exists within last 24h (skip during pytest)
    if not os.getenv("PYTEST_CURRENT_TEST"):
        try:
            need_backup = True
            if os.path.isdir(DB_BACKUP_DIR):
                backups = sorted(glob.glob(os.path.join(DB_BACKUP_DIR, "studio_*.db")), reverse=True)
                if backups and (time.time() - os.path.getmtime(backups[0])) < 86400:
                    need_backup = False
            if need_backup:
                b_info = backup_database(db_path)
                if b_info.get("ok"):
                    healed.append(f"24시간 무중단 DB 자동 백업 생성 ({b_info.get('filename', 'studio.db')})")
        except Exception:
            pass
    return healed


def _auto_heal_stale_temp_jobs(max_age_days: int = 14) -> List[str]:
    healed: List[str] = []
    if os.getenv("PYTEST_CURRENT_TEST") or not SHORTS_JOBS_DIR.is_dir():
        return healed
    cutoff = time.time() - (max_age_days * 86400)
    removed = 0
    for p in SHORTS_JOBS_DIR.glob("*_custom.json"):
        try:
            if p.is_file() and p.stat().st_mtime < cutoff:
                p.unlink(missing_ok=True)
                removed += 1
        except Exception:
            continue
    if removed > 0:
        healed.append(f"14일 경과 임시 작업 설정 파일 {removed}건 자동 정리")
    return healed


def run_self_evolution_cycle(
    *,
    trigger: str = "manual",
    probe_ai: bool = False,
    db_path: Optional[str] = None,
    state_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Execute a complete 4-stage Self-Diagnosis -> Auto-Heal -> Self-Learning -> Evolution cycle."""
    ensure_self_evolution_table(db_path)
    now_kst = datetime.now(KST)
    now_iso = now_kst.isoformat()
    now_label = now_kst.strftime("%Y-%m-%d %H:%M:%S KST")

    healed_actions: List[str] = []
    evolution_actions: List[Dict[str, Any]] = []

    # ------------------------------------------------------------------
    # Stage 1 & 2: Diagnostics + Zero-Destructive Auto-Heal
    # ------------------------------------------------------------------
    healed_actions.extend(_auto_heal_db_and_backups(db_path))
    healed_actions.extend(_auto_heal_stale_temp_jobs(14))

    conn = get_conn(db_path)
    try:
        integrity = str(conn.execute("PRAGMA integrity_check").fetchone()[0])
        locked_cnt = int(conn.execute("SELECT COUNT(*) FROM posts WHERE is_locked = 1").fetchone()[0])
        total_posts = int(conn.execute("SELECT COUNT(*) FROM posts").fetchone()[0])
    finally:
        conn.close()
    db_fp = get_database_footprint(db_path)

    # Refresh Unified MD Knowledge Hub
    kh = get_knowledge_hub_summary(force=True)
    healed_actions.append(
        f"전사 MD 심층지식 허브 최신화 ({kh.get('totalDocs', 0)}편 · 핵심 {kh.get('coreKnowledgeDocs', 0)} + 시공사례 {kh.get('projectCaseDocs', 0)})"
    )

    # Optional live AI engine calibration (automatically trips 401/429 circuit breaker!)
    ai_ping_summary: Dict[str, Any] = {}
    if probe_ai and not os.getenv("PYTEST_CURRENT_TEST"):
        try:
            ai_ping_summary = ping_ai_engines("all")
            for eng, info in (ai_ping_summary.get("results") or {}).items():
                if info.get("enabled") and not info.get("ok"):
                    healed_actions.append(f"AI 엔진 [{eng}] 이상 감지 → 서킷브레이커 자동 격리 ({str(info.get('error', ''))[:60]})")
        except Exception:
            pass

    ai_snap = get_engines_snapshot()
    healthy_ai = [k for k, v in ai_snap.items() if v.get("enabled") and v.get("circuitStatus", "healthy") == "healthy"]
    cooled_ai = [k for k, v in ai_snap.items() if v.get("enabled") and v.get("circuitStatus", "healthy") != "healthy"]

    if cooled_ai:
        evolution_actions.append({
            "priority": "MEDIUM",
            "category": "AI 엔진 복구",
            "title": f"서킷브레이커 격리 엔진 확인 ({', '.join(cooled_ai)})",
            "detail": "만료/한도초과 API 키가 자동 격리되어 서비스 지연을 0ms로 차단 중입니다. 정상 엔진(Gemini/Claude)으로 무중단 가동 중이며 필요 시 .env 키만 교체하세요.",
            "targetMenu": "menu-system",
            "targetTab": "",
        })

    # Shorts & 3D v6 readiness
    pf = preflight_shorts_environment()

    # ------------------------------------------------------------------
    # Stage 3: Cross-Channel Closed-Loop Self-Learning
    # ------------------------------------------------------------------
    learn_res: Dict[str, Any] = {"generation": 0, "summary": ""}
    try:
        learn_res = run_self_learning_cycle(trigger=f"evolution_{trigger}", db_path=db_path)
        healed_actions.append(f"블로그 스타일·성과 자기학습 세대 #{learn_res.get('generation', 0)} 갱신")
    except Exception as exc:
        learn_res = {"generation": 0, "summary": f"자기학습 스킵: {str(exc)[:100]}"}

    # 3-Channel ROI content gap discovery
    roi_gaps: List[Dict[str, Any]] = []
    try:
        roi = build_3channel_roi_matrix(demo_mode=False)
        for row in roi.get("rows", []):
            blog_g = (row.get("blog") or {}).get("gradeCode")
            yt_cnt = int((row.get("youtube") or {}).get("videoCount", 0))
            ig_cnt = int((row.get("instagram") or {}).get("mediaCount", 0))
            if blog_g == "GREEN" and yt_cnt == 0:
                roi_gaps.append({
                    "slug": row["slug"],
                    "siteName": row["siteName"],
                    "gap": "블로그 🟢 인기글 · 유튜브 쇼츠 0편",
                })
            elif yt_cnt == 0 and ig_cnt == 0 and len(roi_gaps) < 6:
                roi_gaps.append({
                    "slug": row["slug"],
                    "siteName": row["siteName"],
                    "gap": "유튜브·인스타 미확장 현장",
                })
    except Exception:
        roi_gaps = []

    if roi_gaps:
        top3_names = ", ".join(g["siteName"] for g in roi_gaps[:3])
        evolution_actions.append({
            "priority": "HIGH",
            "category": "고전환 숏츠 확장",
            "title": f"블로그 검증 완료 · 영상 미제작 현장 {len(roi_gaps)}곳 발견",
            "detail": f"우선 추천 현장: {top3_names} — 숏츠 디렉터 v6에서 3초 스토리보드 기획 후 1분 20초 고속 제작 가능합니다.",
            "targetMenu": "menu-marketing",
            "targetTab": "tab9",
        })

    ssot = kh.get("ssotStatus") or {}
    if not ssot.get("llmsTxt"):
        evolution_actions.append({
            "priority": "MEDIUM",
            "category": "GEO AI 검색",
            "title": "llms.txt AI 검색 파일 점검 필요",
            "detail": "공식 홈페이지의 llms.txt 및 JSON-LD 일치 여부를 확인하세요.",
            "targetMenu": "menu-geo",
            "targetTab": "",
        })

    if not evolution_actions:
        evolution_actions.append({
            "priority": "INFO",
            "category": "최적 상태 유지",
            "title": "전 채널 · AI 엔진 · 지식 허브 모두 최적 가동 중",
            "detail": "다음 6시간 주기 자가진화 사이클에서 실시간 성과 및 오류를 계속 감시합니다.",
            "targetMenu": "menu-home",
            "targetTab": "",
        })

    # ------------------------------------------------------------------
    # Stage 4: Compute Evolution Score (0..100) & Persist Cycle Ledger
    # ------------------------------------------------------------------
    score = 0
    if integrity == "ok":
        score += 20
    if locked_cnt >= 1 or total_posts >= 10:
        score += 10
    if len(healthy_ai) >= 2:
        score += 20
    elif len(healthy_ai) == 1:
        score += 14
    if pf.get("ffmpegAvailable"):
        score += 15
    if pf.get("blenderInstalled"):
        score += 10
    if int(kh.get("totalDocs", 0)) >= 50 and ssot.get("qualityRules") and ssot.get("snsSafetyRules"):
        score += 15
    if ssot.get("llmsTxt"):
        score += 10
    score = min(100, score)

    with write_tx(db_path) as conn:
        row = conn.execute("SELECT COALESCE(MAX(cycle_no), 0) AS c FROM self_evolution_cycles").fetchone()
        next_cycle = int(row["c"] or 0) + 1
        summary = (
            f"자가진화 #{next_cycle} 완료 ({score}점/100) — "
            f"자동복구·최적화 {len(healed_actions)}건 · MD 지식 {kh.get('totalDocs', 0)}편 · "
            f"정상 AI {len(healthy_ai)}개 · 자기학습 세대 #{learn_res.get('generation', 0)} · "
            f"추천 진화과제 {len(evolution_actions)}건"
        )
        payload = {
            "cycleNo": next_cycle,
            "checkedAt": now_label,
            "evolutionScore": score,
            "dbIntegrity": integrity,
            "dbSizeMb": db_fp.get("dbSizeMb", 0),
            "lockedPosts": locked_cnt,
            "healthyAiEngines": healthy_ai,
            "cooledAiEngines": cooled_ai,
            "ffmpegAvailable": bool(pf.get("ffmpegAvailable")),
            "blenderInstalled": bool(pf.get("blenderInstalled")),
            "knowledgeDocs": int(kh.get("totalDocs", 0)),
            "learningGeneration": int(learn_res.get("generation", 0)),
            "healedActions": healed_actions,
            "evolutionActions": evolution_actions,
            "topRoiGaps": roi_gaps[:5],
        }
        conn.execute(
            """
            INSERT INTO self_evolution_cycles (
                cycle_no, trigger, evolution_score, healed_count,
                learning_generation, md_docs_indexed, summary, payload_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                next_cycle,
                (trigger or "manual")[:32],
                score,
                len(healed_actions),
                int(learn_res.get("generation", 0)),
                int(kh.get("totalDocs", 0)),
                summary,
                json.dumps(payload, ensure_ascii=False),
                now_iso,
            ),
        )

    out_state = {
        "ok": True,
        "cycleNo": next_cycle,
        "trigger": trigger,
        "updatedAt": now_label,
        "evolutionScore": score,
        "summary": summary,
        **payload,
    }
    target_p = state_path or EVOLUTION_STATE_PATH
    if not os.getenv("PYTEST_CURRENT_TEST") or state_path is not None:
        try:
            target_p.parent.mkdir(parents=True, exist_ok=True)
            target_p.write_text(json.dumps(out_state, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass
    return out_state


def get_self_evolution_status(
    *,
    limit: int = 8,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    ensure_self_evolution_table(db_path)
    conn = get_conn(db_path)
    try:
        rows = conn.execute(
            """
            SELECT cycle_no, trigger, evolution_score, healed_count,
                   learning_generation, md_docs_indexed, summary, payload_json, created_at
            FROM self_evolution_cycles
            ORDER BY id DESC
            LIMIT ?
            """,
            (max(1, min(int(limit or 8), 25)),),
        ).fetchall()
    finally:
        conn.close()

    history: List[Dict[str, Any]] = []
    latest_payload: Dict[str, Any] = {}
    for idx, r in enumerate(rows):
        p = {}
        try:
            p = json.loads(r["payload_json"] or "{}")
        except Exception:
            p = {}
        if idx == 0:
            latest_payload = p
        history.append({
            "cycleNo": int(r["cycle_no"]),
            "trigger": r["trigger"],
            "evolutionScore": int(r["evolution_score"]),
            "healedCount": int(r["healed_count"]),
            "learningGeneration": int(r["learning_generation"]),
            "mdDocsIndexed": int(r["md_docs_indexed"]),
            "summary": r["summary"],
            "createdAt": str(r["created_at"])[:19].replace("T", " "),
        })

    if not history:
        return {
            "ok": True,
            "cycleNo": 0,
            "evolutionScore": 0,
            "summary": "아직 자율 자가개발 사이클이 실행되지 않았습니다. [🚀 지금 자가개발 1사이클 실행]을 눌러 시작하세요.",
            "healedActions": [],
            "evolutionActions": [],
            "topRoiGaps": [],
            "history": [],
        }

    top = history[0]
    return {
        "ok": True,
        "cycleNo": top["cycleNo"],
        "evolutionScore": top["evolutionScore"],
        "updatedAt": latest_payload.get("checkedAt") or top["createdAt"],
        "summary": top["summary"],
        "healthyAiEngines": latest_payload.get("healthyAiEngines", []),
        "cooledAiEngines": latest_payload.get("cooledAiEngines", []),
        "knowledgeDocs": latest_payload.get("knowledgeDocs", top["mdDocsIndexed"]),
        "learningGeneration": top["learningGeneration"],
        "healedActions": latest_payload.get("healedActions", []),
        "evolutionActions": latest_payload.get("evolutionActions", []),
        "topRoiGaps": latest_payload.get("topRoiGaps", []),
        "history": history,
    }
