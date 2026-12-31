"""
Closed-Loop Self-Learning Engine for Woojin Blog & SNS Control Center (v5.3).

Learns continuously from two live signals without ever mutating `posts` or auto-publishing:
1. Real Naver Blog performance signal (top-20% vs bottom-20% monthly views in `posts` table:
   winning title patterns, optimal length, image density, and top-performing topics/materials).
2. Human-in-the-loop edit feedback (`self_learning_feedback` table):
   Whenever the owner/staff edits an AI-generated draft and saves/copies it, extracts
   deleted expressions (`avoidPhrases`), added/preferred expressions (`preferredPhrases`),
   and preferred paragraph rhythm, then immediately injects them into future AI prompts.

Every cycle increments a generation counter in `self_learning_runs` and updates
`data/self_learning_memory.json` + `data/style_dna_v2.json`.
"""
from __future__ import annotations

import difflib
import json
import re
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from core.db import DATA_DIR, get_conn, write_tx

KST = timezone(timedelta(hours=9))
DEFAULT_SELF_LEARNING_MEMORY_PATH = Path(DATA_DIR) / "self_learning_memory.json"

_NOISE_LINE_RE = re.compile(r"^(?:!\[|\[사진|https?://|#|---|\s*$)")


def ensure_self_learning_tables(db_path: Optional[str] = None) -> None:
    with write_tx(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS self_learning_feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                channel TEXT NOT NULL DEFAULT 'blog',
                project_slug TEXT DEFAULT '',
                original_body TEXT NOT NULL,
                edited_body TEXT NOT NULL,
                edit_ratio REAL DEFAULT 0.0,
                removed_phrases_json TEXT DEFAULT '[]',
                added_phrases_json TEXT DEFAULT '[]',
                orig_style_score INTEGER DEFAULT 0,
                edited_style_score INTEGER DEFAULT 0,
                orig_avg_para_len REAL DEFAULT 0.0,
                edited_avg_para_len REAL DEFAULT 0.0,
                created_at TEXT NOT NULL
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS self_learning_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                generation INTEGER NOT NULL,
                trigger TEXT NOT NULL DEFAULT 'manual',
                analyzed_posts_count INTEGER DEFAULT 0,
                feedback_count INTEGER DEFAULT 0,
                avoid_count INTEGER DEFAULT 0,
                preferred_count INTEGER DEFAULT 0,
                top_views_avg_chars INTEGER DEFAULT 0,
                top_views_avg_images INTEGER DEFAULT 0,
                summary TEXT DEFAULT '',
                metrics_json TEXT DEFAULT '{}',
                created_at TEXT NOT NULL
            );
            """
        )


def _clean_text_lines_for_diff(text: str) -> List[str]:
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in str(text or "").replace("\r\n", "\n").split("\n")]
    return [ln for ln in lines if ln and not _NOISE_LINE_RE.match(ln)]


def _extract_meaningful_phrases(lines: List[str], limit: int = 8) -> List[str]:
    """Extract compact, reusable Korean/mixed expressions (4~34 chars) from diffed lines."""
    out: List[str] = []
    for ln in lines:
        # Split on sentence punctuation to isolate concise phrases
        parts = re.split(r"[.!?]+", ln)
        for p in parts:
            s = re.sub(r"\s+", " ", p).strip(" ,·-•\"'()[]")
            if 4 <= len(s) <= 34 and not re.search(r"https?://|051-311-0141|\d{4}-\d{2}-\d{2}", s):
                if s not in out:
                    out.append(s)
            if len(out) >= limit:
                return out
    return out


def _avg_para_length(text: str) -> float:
    lines = _clean_text_lines_for_diff(text)
    if not lines:
        return 0.0
    return round(sum(len(x) for x in lines) / len(lines), 1)


def _diff_user_edits(original_body: str, edited_body: str) -> Tuple[float, List[str], List[str]]:
    orig_lines = _clean_text_lines_for_diff(original_body)
    edit_lines = _clean_text_lines_for_diff(edited_body)
    if not orig_lines or not edit_lines:
        return 0.0, [], []

    sm = difflib.SequenceMatcher(None, orig_lines, edit_lines)
    edit_ratio = round(1.0 - sm.ratio(), 4)
    removed_raw: List[str] = []
    added_raw: List[str] = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag in ("delete", "replace"):
            removed_raw.extend(orig_lines[i1:i2])
        if tag in ("insert", "replace"):
            added_raw.extend(edit_lines[j1:j2])

    removed = _extract_meaningful_phrases(removed_raw, limit=8)
    added = _extract_meaningful_phrases(added_raw, limit=8)
    # Exclude identical overlap
    rem_set = set(removed)
    add_set = set(added)
    removed = [x for x in removed if x not in add_set]
    added = [x for x in added if x not in rem_set]
    return edit_ratio, removed, added


def load_self_learning_memory(path: Optional[Path] = None) -> Dict[str, Any]:
    p = path or DEFAULT_SELF_LEARNING_MEMORY_PATH
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def _analyze_performance_winners(db_path: Optional[str] = None) -> Dict[str, Any]:
    """Compare top-20% vs remaining posts by monthly_views_latest (strictly READ-ONLY on posts)."""
    conn = get_conn(db_path)
    try:
        rows = conn.execute(
            """
            SELECT log_no, title, length(replace(COALESCE(body_text,''), ' ', '')) AS chars_ns,
                   COALESCE(image_count, 0) AS imgs, COALESCE(monthly_views_latest, 0) AS views, is_locked
            FROM posts
            WHERE length(COALESCE(body_text, '')) > 200
            ORDER BY COALESCE(monthly_views_latest, 0) DESC, is_locked DESC
            """
        ).fetchall()
    finally:
        conn.close()

    if not rows:
        return {
            "totalPosts": 0,
            "top20Count": 0,
            "topAvgChars": 2600,
            "topAvgImages": 24,
            "winningTitlePatterns": [],
            "winningKeywords": [],
        }

    top_n = max(10, len(rows) // 5)
    top_rows = rows[:top_n]
    top_chars = [int(r["chars_ns"] or 0) for r in top_rows if int(r["chars_ns"] or 0) > 300]
    top_imgs = [int(r["imgs"] or 0) for r in top_rows if int(r["imgs"] or 0) > 0]

    pattern_cnt: Counter[str] = Counter()
    kw_cnt: Counter[str] = Counter()
    track_kws = [
        "구축", "신축", "입주", "욕실", "주방", "거주 중", "리바트", "더룸", "맞춤가구",
        "돌마루", "아르톤", "포세린", "히든도어", "보닥필름", "보닥월", "관공서",
        "24평", "28평", "33평", "34평", "46평", "명지", "사상", "사하", "해운대", "정관",
    ]
    for r in top_rows:
        t = str(r["title"] or "").strip()
        if t.startswith("["):
            pattern_cnt["[단지·평형] 핵심 자재·공법형"] += 1
        elif "|" in t:
            pattern_cnt["지역·단지 | 핵심 공법 분리형"] += 1
        elif "," in t:
            pattern_cnt["고민해결·자재 비교 서술형"] += 1
        else:
            pattern_cnt["직관적 지역·단지·공종형"] += 1
        for k in track_kws:
            if k in t:
                kw_cnt[k] += 1

    return {
        "totalPosts": len(rows),
        "top20Count": len(top_rows),
        "topAvgChars": int(round(sum(top_chars) / max(1, len(top_chars)))) if top_chars else 2600,
        "topAvgImages": int(round(sum(top_imgs) / max(1, len(top_imgs)))) if top_imgs else 24,
        "winningTitlePatterns": [k for k, _ in pattern_cnt.most_common(3)],
        "winningKeywords": [k for k, _ in kw_cnt.most_common(10)],
    }


def _aggregate_feedback_rules(db_path: Optional[str] = None) -> Dict[str, Any]:
    ensure_self_learning_tables(db_path)
    conn = get_conn(db_path)
    try:
        rows = conn.execute(
            """
            SELECT channel, removed_phrases_json, added_phrases_json,
                   orig_style_score, edited_style_score, edited_avg_para_len
            FROM self_learning_feedback
            ORDER BY id DESC
            LIMIT 120
            """
        ).fetchall()
    finally:
        conn.close()

    avoid_c: Counter[str] = Counter()
    pref_c: Counter[str] = Counter()
    para_lens: List[float] = []
    score_deltas: List[int] = []

    for r in rows:
        try:
            for p in json.loads(r["removed_phrases_json"] or "[]"):
                if isinstance(p, str) and p.strip():
                    avoid_c[p.strip()] += 1
        except Exception:
            pass
        try:
            for p in json.loads(r["added_phrases_json"] or "[]"):
                if isinstance(p, str) and p.strip():
                    pref_c[p.strip()] += 1
        except Exception:
            pass
        pl = float(r["edited_avg_para_len"] or 0.0)
        if 12.0 <= pl <= 120.0:
            para_lens.append(pl)
        if int(r["orig_style_score"] or 0) > 0 and int(r["edited_style_score"] or 0) > 0:
            score_deltas.append(int(r["edited_style_score"]) - int(r["orig_style_score"]))

    # Remove contradictions (if user later added something they once deleted)
    avoid_list = [p for p, _ in avoid_c.most_common(15) if pref_c.get(p, 0) < avoid_c[p]][:10]
    pref_list = [p for p, _ in pref_c.most_common(15) if avoid_c.get(p, 0) < pref_c[p]][:10]

    return {
        "feedbackCount": len(rows),
        "avoidPhrases": avoid_list,
        "preferredPhrases": pref_list,
        "preferredAvgParaLen": round(sum(para_lens) / len(para_lens), 1) if para_lens else 0.0,
        "avgStyleScoreGain": round(sum(score_deltas) / len(score_deltas), 1) if score_deltas else 0.0,
    }


def record_user_edit_feedback(
    *,
    channel: str = "blog",
    project_slug: str = "",
    original_body: str = "",
    edited_body: str = "",
    db_path: Optional[str] = None,
    memory_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Capture owner/staff edits to an AI-generated draft and immediately fold learned
    avoid/preferred patterns into `data/self_learning_memory.json`.
    """
    ensure_self_learning_tables(db_path)
    orig = str(original_body or "").strip()
    edit = str(edited_body or "").strip()
    if not orig or not edit:
        return {"ok": True, "recorded": False, "reason": "EMPTY_INPUT"}

    edit_ratio, removed, added = _diff_user_edits(orig, edit)
    if edit_ratio < 0.015 and not removed and not added:
        return {"ok": True, "recorded": False, "reason": "NO_MEANINGFUL_EDIT", "editRatio": edit_ratio}

    from services.author_style_learner import compute_woojin_style_match_score

    orig_sm = compute_woojin_style_match_score(orig) if channel == "blog" else {"score": 0}
    edit_sm = compute_woojin_style_match_score(edit) if channel == "blog" else {"score": 0}
    orig_pl = _avg_para_length(orig)
    edit_pl = _avg_para_length(edit)
    now_iso = datetime.now(KST).isoformat()

    with write_tx(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO self_learning_feedback (
                channel, project_slug, original_body, edited_body, edit_ratio,
                removed_phrases_json, added_phrases_json,
                orig_style_score, edited_style_score,
                orig_avg_para_len, edited_avg_para_len, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                (channel or "blog").strip().lower(),
                (project_slug or "").strip(),
                orig[:12000],
                edit[:12000],
                edit_ratio,
                json.dumps(removed, ensure_ascii=False),
                json.dumps(added, ensure_ascii=False),
                int(orig_sm.get("score", 0)),
                int(edit_sm.get("score", 0)),
                orig_pl,
                edit_pl,
                now_iso,
            ),
        )
        fb_id = int(cur.lastrowid)

    # Immediately refresh memory file so the very next generation benefits
    mem = load_self_learning_memory(memory_path)
    agg = _aggregate_feedback_rules(db_path)
    mem["updatedAt"] = now_iso
    mem["feedback"] = agg
    target = memory_path or DEFAULT_SELF_LEARNING_MEMORY_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(mem, ensure_ascii=False, indent=2), encoding="utf-8")

    return {
        "ok": True,
        "recorded": True,
        "feedbackId": fb_id,
        "editRatio": edit_ratio,
        "removedPhrases": removed,
        "addedPhrases": added,
        "origStyleScore": int(orig_sm.get("score", 0)),
        "editedStyleScore": int(edit_sm.get("score", 0)),
        "totalFeedbackCount": agg["feedbackCount"],
    }


def run_self_learning_cycle(
    *,
    trigger: str = "manual",
    db_path: Optional[str] = None,
    dna_path: Optional[Path] = None,
    memory_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Execute a full closed-loop self-learning generation:
    1) Re-learn 49-post Woojin style DNA (`style_dna_v2.json`).
    2) Extract performance-winning blog patterns (top 20% views).
    3) Aggregate user edit feedback rules (avoid vs preferred phrases & paragraph length).
    4) Persist `data/self_learning_memory.json` and log Generation #N in `self_learning_runs`.
    """
    from services.author_style_learner import learn_author_style_from_db

    ensure_self_learning_tables(db_path)
    dna = learn_author_style_from_db(db_path=db_path, out_path=dna_path)
    perf = _analyze_performance_winners(db_path=db_path)
    fb = _aggregate_feedback_rules(db_path=db_path)
    now_iso = datetime.now(KST).isoformat()

    with write_tx(db_path) as conn:
        row = conn.execute("SELECT COALESCE(MAX(generation), 0) AS g FROM self_learning_runs").fetchone()
        next_gen = int(row["g"] or 0) + 1
        summary = (
            f"세대 #{next_gen} 학습 완료 — 인기글 {dna.get('analyzedPostsCount', 0)}편 DNA 갱신 · "
            f"조회 상위20% 최적 {perf['topAvgChars']}자/{perf['topAvgImages']}장 · "
            f"사용자 수정 피드백 {fb['feedbackCount']}건(피할표현 {len(fb['avoidPhrases'])} · 선호표현 {len(fb['preferredPhrases'])})"
        )
        metrics_payload = {
            "dnaVersion": dna.get("version", ""),
            "formatSignature": dna.get("formatSignature", {}),
            "performance": perf,
            "feedback": fb,
        }
        conn.execute(
            """
            INSERT INTO self_learning_runs (
                generation, trigger, analyzed_posts_count, feedback_count,
                avoid_count, preferred_count, top_views_avg_chars, top_views_avg_images,
                summary, metrics_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                next_gen,
                (trigger or "manual").strip()[:32],
                int(dna.get("analyzedPostsCount", 0)),
                int(fb["feedbackCount"]),
                len(fb["avoidPhrases"]),
                len(fb["preferredPhrases"]),
                int(perf["topAvgChars"]),
                int(perf["topAvgImages"]),
                summary,
                json.dumps(metrics_payload, ensure_ascii=False),
                now_iso,
            ),
        )

    memory = {
        "generation": next_gen,
        "updatedAt": now_iso,
        "trigger": trigger,
        "dnaVersion": dna.get("version", ""),
        "analyzedPostsCount": int(dna.get("analyzedPostsCount", 0)),
        "performance": perf,
        "feedback": fb,
        "summary": summary,
    }
    target = memory_path or DEFAULT_SELF_LEARNING_MEMORY_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(memory, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, **memory}


def get_self_learning_status(
    *,
    limit: int = 8,
    db_path: Optional[str] = None,
    memory_path: Optional[Path] = None,
) -> Dict[str, Any]:
    ensure_self_learning_tables(db_path)
    mem = load_self_learning_memory(memory_path)
    conn = get_conn(db_path)
    try:
        runs = [
            dict(r)
            for r in conn.execute(
                "SELECT id, generation, trigger, analyzed_posts_count, feedback_count, avoid_count, preferred_count, top_views_avg_chars, top_views_avg_images, summary, created_at FROM self_learning_runs ORDER BY id DESC LIMIT ?",
                (max(1, min(int(limit or 8), 30)),),
            ).fetchall()
        ]
        fb_cnt = conn.execute("SELECT COUNT(*) FROM self_learning_feedback").fetchone()[0]
    finally:
        conn.close()

    return {
        "ok": True,
        "generation": int(mem.get("generation") or (runs[0]["generation"] if runs else 0)),
        "updatedAt": mem.get("updatedAt") or (runs[0]["created_at"] if runs else ""),
        "summary": mem.get("summary") or (runs[0]["summary"] if runs else "아직 자기학습을 실행하지 않았습니다."),
        "feedbackCount": int(fb_cnt),
        "performance": mem.get("performance") or {},
        "feedback": mem.get("feedback") or {"avoidPhrases": [], "preferredPhrases": [], "feedbackCount": int(fb_cnt)},
        "recentRuns": runs,
    }


def build_self_learning_prompt_block(memory_path: Optional[Path] = None) -> str:
    """Return concise self-learned rules to inject directly into LLM prompts."""
    mem = load_self_learning_memory(memory_path)
    if not mem:
        return ""
    perf = mem.get("performance") or {}
    fb = mem.get("feedback") or {}
    lines: List[str] = []
    gen = mem.get("generation") or 0
    if perf.get("topAvgChars") or perf.get("winningTitlePatterns"):
        lines.append(f"[자기학습 세대 #{gen} — 실제 블로그 조회수 상위 20% 성과 인사이트]")
        if perf.get("topAvgChars"):
            lines.append(f"- 조회수 상위 20% 평균 분량: 약 {perf['topAvgChars']}자 · 평균 사진 {perf.get('topAvgImages', 24)}장.")
        if perf.get("winningTitlePatterns"):
            lines.append(f"- 상위 조회수 제목 구조: {', '.join(perf['winningTitlePatterns'][:2])}.")
        if perf.get("winningKeywords"):
            lines.append(f"- 반응 좋은 핵심 주제어: {', '.join(perf['winningKeywords'][:8])}.")
    avoid = fb.get("avoidPhrases") or []
    pref = fb.get("preferredPhrases") or []
    if avoid or pref or fb.get("preferredAvgParaLen"):
        lines.append("[대표님·담당자 최근 수정 피드백 자기학습 규칙 — 반드시 반영]")
        if avoid:
            lines.append(f"- 사용자가 직접 삭제한 비선호 표현(사용 금지): {', '.join(avoid[:8])}")
        if pref:
            lines.append(f"- 사용자가 직접 추가·선호한 표현(적극 활용): {', '.join(pref[:8])}")
        if fb.get("preferredAvgParaLen"):
            lines.append(f"- 사용자가 선호하는 평균 문단 길이: 약 {fb['preferredAvgParaLen']}자")
    return "\n".join(lines)
