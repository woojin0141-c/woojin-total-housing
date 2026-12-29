r"""
Author Style Learner (49 GREEN Locked Posts), External Benchmark Extractor,
Line-Break Preserver, and AI-Smell Humanizer (v4.3.7).

Safety Guarantees:
- Strictly READ-ONLY on `posts` table (never mutates/unlocks the 49 LOCKED posts).
- Preserves `\n\n` paragraph breaks everywhere (zero `re.sub(r"\s+", " ", ...)` flattening).
- Extracts ONLY structural DNA from external benchmarks (strips brand/proper nouns/phones/URLs).
"""
from __future__ import annotations

import json
import os
import re
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.db import DATA_DIR, get_conn, write_tx

KST = timezone(timedelta(hours=9))
DEFAULT_STYLE_DNA_V2_PATH = Path(DATA_DIR) / "style_dna_v2.json"

# 30 Banned AI Textbook / Translation Cliché Patterns
AI_SMELL_CLICHES: List[str] = [
    "좌우합니다",
    "극대화",
    "재탄생",
    "뿐만 아니라",
    "유지관리 부담을 줄일 수",
    "완성도를 높",
    "체계적인 A/S 관리 기준",
    "체계적인 A/S 기준",
    "결론적으로",
    "전문가의 손길",
    "인생 인테리어",
    "공간에 품격을 더",
    "조화를 이루며",
    "를 통해",
    "하는 것이 중요합니다",
    "에 최적화",
    "시각적인 선을 최소화",
    "주거 환경을 완성",
    "라이프스타일에 맞춰",
    "세심하게 고려해",
    "일상에서 쓰임새가",
    "탁월한 선택",
    "완벽한 조화",
    "차별화된 가치",
    "프리미엄 공간",
    "새로운 차원",
    "혁신적인 솔루션",
    "기대 이상의 만족",
    "단순한 공간을 넘어",
    "효율적인 동선 설계",
]

# Natural field practitioner replacements for local Humanizer pass
_LOCAL_HUMANIZE_REPLACEMENTS: List[tuple[str, str]] = [
    ("좌우합니다", "결정해요"),
    ("극대화했습니다", "확 살려드렸어요"),
    ("극대화", "충분히 살려"),
    ("재탄생시켰습니다", "깔끔하게 바꿔드렸어요"),
    ("재탄생", "새롭게 바뀐 모습"),
    ("뿐만 아니라", "여기에"),
    ("유지관리 부담을 줄일 수", "평소 청소와 관리가 훨씬 편해질 수"),
    ("완성도를 높였습니다", "마감을 꼼꼼하게 챙겼어요"),
    ("완성도를 높", "마감을 꼼꼼히 챙"),
    ("체계적인 A/S 관리 기준을 운영하고 있습니다", "공사 후에도 불편한 부분이 생기면 끝까지 책임지고 봐드리고 있어요"),
    ("체계적인 A/S 기준을 운영하고 있습니다", "공사 후에도 불편한 부분이 생기면 끝까지 책임지고 봐드리고 있어요"),
    ("체계적인 A/S 관리 기준", "공사 후 꼼꼼한 A/S"),
    ("체계적인 A/S 기준", "공사 후 꼼꼼한 A/S"),
    ("결론적으로", "정리해 보면"),
    ("전문가의 손길", "현장 경험 많은 시공팀의 마감"),
    ("인생 인테리어", "오래 살아도 질리지 않는 집"),
    ("공간에 품격을 더", "집 분위기를 한결 고급스럽게"),
    ("조화를 이루며", "자연스럽게 어우러져서"),
    ("시각적인 선을 최소화해", "군더더기 선을 깔끔하게 정리해서"),
    ("시각적인 선을 최소화", "군더더기 선을 깔끔하게 정리"),
    ("주거 환경을 완성했습니다", "편안하게 지내실 수 있는 집으로 마무리했어요"),
    ("주거 환경을 완성", "편안한 집으로 마무리"),
    ("라이프스타일에 맞춰", "가족 생활 패턴에 맞게"),
    ("세심하게 고려해", "현장에서 꼼꼼히 따져보고"),
    ("일상에서 쓰임새가 분명한 구조로", "매일 쓰기 편한 구조로"),
    ("일상에서 쓰임새가", "매일 쓰기 편하게"),
    ("탁월한 선택", "만족도가 높은 선택"),
    ("완벽한 조화", "자연스러운 어울림"),
    ("차별화된 가치", "눈에 보이는 마감 차이"),
    ("프리미엄 공간", "깔끔하고 오래가는 공간"),
    ("새로운 차원", "확 달라진 분위기"),
    ("혁신적인 솔루션", "실용적인 해결 방법"),
    ("기대 이상의 만족", "실제로 살아보시면 더 편한 만족감"),
    ("단순한 공간을 넘어", "보기만 예쁜 게 아니라"),
    ("효율적인 동선 설계", "움직이기 편한 동선"),
    ("하는 것이 중요합니다", "챙기는 게 제일 중요해요"),
    ("에 최적화", "에 딱 맞게"),
    ("를 통해 ", "으로 "),
]

_COLLOQUIAL_END_RE = re.compile(r"(?:해요|어요|아요|거든요|죠|네요|예요|이에요|가요|나요|세요|드려요|볼게요|있어요|없어요|같아요)[.!?]?$")
_FORMAL_END_RE = re.compile(r"(?:합니다|습니다|입니다|됩니다|드립니다|있습니다|없습니다|겠습니다)[.!?]?$")

_FIELD_EXPR_CANDIDATES = [
    "현장 실측", "덧방 시공", "전체 철거", "1등급 창호", "이중창", "무몰딩", "9mm 문선",
    "히든도어", "600각 포세린", "졸리컷", "힘펠 휴젠뜨", "현대리바트", "현대L&C",
    "보닥필름", "디아망", "실링팬", "간접조명", "라인조명", "팬트리", "붙박이장",
    "탄성코트", "방수 공사", "배관 교체", "단열 작업", "실리콘 마감", "사상구 쇼룸",
    "1층 자재 매장", "2층 쇼룸", "구축 아파트", "신축 입주", "거주 중 시공", "더룸솔루션",
]


def preserve_newlines_clean(text: str) -> str:
    """Clean horizontal whitespace per line while 100% preserving paragraph breaks (`\\n\\n`)."""
    raw = str(text or "").replace("\r\n", "\n").replace("\r", "\n")
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in raw.split("\n")]
    joined = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", joined).strip()


def _split_sentences(text: str) -> List[str]:
    cleaned = preserve_newlines_clean(text)
    if not cleaned:
        return []
    parts = re.split(r"(?<=[.!?])\s+|\n+", cleaned)
    return [p.strip() for p in parts if len(p.strip()) >= 6]


def _classify_post_category(title: str, body: str) -> str:
    hay = f"{title} {body[:400]}".lower()
    if any(k in hay for k in ("관공서", "수의계약", "보닥필름", "자재", "도소매", "방염", "준불연", "아트센터", "한국선급", "품질관리원")):
        return "public_material"
    if any(k in hay for k in ("아이방", "자녀방", "더룸", "공부방", "학생방", "서재")):
        return "kids_room"
    if any(k in hay for k in ("신축", "입주", "무옵션", "리오몬트", "에코델타", "디아이엘", "다운2")):
        return "new_movein"
    if any(k in hay for k in ("욕실", "화장실", "부분", "주방만", "싱크대", "도배", "장판", "거주 중")):
        return "bathroom_partial"
    return "all_remodeling"


def _excerpt_body(body: str, min_chars: int = 400, max_chars: int = 580) -> str:
    cleaned = preserve_newlines_clean(body)
    if len(cleaned) <= max_chars:
        return cleaned
    # Prefer cutting cleanly at paragraph boundary near max_chars
    paras = [p.strip() for p in cleaned.split("\n\n") if p.strip()]
    acc: List[str] = []
    total = 0
    for p in paras:
        if total + len(p) > max_chars and total >= min_chars:
            break
        acc.append(p)
        total += len(p) + 2
        if total >= max_chars:
            break
    out = "\n\n".join(acc)
    return out[:max_chars].rstrip()


def _extract_true_paragraphs(body_text: str, paragraphs_json: str) -> List[str]:
    """Use `paragraphs_json` when available (preserves real Naver SmartEditor paragraph cadence)."""
    if paragraphs_json:
        try:
            raw_list = json.loads(paragraphs_json)
            if isinstance(raw_list, list):
                cleaned = [re.sub(r"[ \t]+", " ", str(p or "")).strip() for p in raw_list]
                cleaned = [p for p in cleaned if p]
                if len(cleaned) >= 3:
                    return cleaned
        except Exception:
            pass
    body = preserve_newlines_clean(body_text)
    return [p.strip() for p in re.split(r"\n{2,}|\n", body) if p.strip()]


def _extract_space_order(paras: List[str]) -> List[str]:
    spaces = ["현관", "거실", "주방", "욕실", "안방", "작은방", "베란다", "드레스룸"]
    found: List[str] = []
    for p in paras:
        if len(p) > 45:
            continue
        for sp in spaces:
            if sp in p and sp not in found:
                found.append(sp)
    return found


def learn_author_style_from_db(
    *,
    db_path: Optional[str] = None,
    out_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Deeply analyze Woojin's Naver Blog posts (`paragraphs_json` + `body_text` + `title` + `hashtags_json`)
    prioritizing the 49 locked GREEN posts while learning rich vocabulary & space-flow patterns across all posts.
    Writes `data/style_dna_v2.json` with fine-grained author DNA + 5-category Few-Shot pool.
    """
    conn = get_conn(db_path)
    try:
        cols = {r[1] for r in conn.execute("PRAGMA table_info(posts)").fetchall()}
        has_pjson = "paragraphs_json" in cols
        has_hjson = "hashtags_json" in cols
        sel_p = "paragraphs_json" if has_pjson else "'' AS paragraphs_json"
        sel_h = "hashtags_json" if has_hjson else "'' AS hashtags_json"
        rows = conn.execute(
            f"""
            SELECT log_no, title, body_text, {sel_p}, {sel_h}, is_locked, grade, monthly_views_latest, kw_blog_tab_rank
            FROM posts
            WHERE length(COALESCE(body_text, '')) > 200
            ORDER BY is_locked DESC, COALESCE(monthly_views_latest, 0) DESC, log_no DESC
            """
        ).fetchall()
    finally:
        conn.close()

    locked_rows = [r for r in rows if int(r["is_locked"] or 0) == 1]
    sample_rows = locked_rows if len(locked_rows) >= 10 else rows[:49]

    sent_lengths: List[int] = []
    para_lengths: List[int] = []
    para_counts_per_post: List[int] = []
    para_sent_counts: List[int] = []
    short_punch_cnt = 0
    total_para_cnt = 0
    question_hook_cnt = 0
    exclam_cnt = 0
    colloquial_cnt = 0
    formal_cnt = 0
    openings: List[str] = []
    greeting_formulas: List[str] = []
    transitions: List[str] = []
    closings: List[str] = []
    title_patterns: List[str] = []
    space_sequences: Counter[str] = Counter()
    expr_counter: Counter[str] = Counter()
    hashtag_counter: Counter[str] = Counter()

    few_shot_pool: Dict[str, List[Dict[str, Any]]] = {
        "all_remodeling": [],
        "bathroom_partial": [],
        "new_movein": [],
        "kids_room": [],
        "public_material": [],
    }

    for r in sample_rows:
        title = str(r["title"] or "").strip()
        body = preserve_newlines_clean(str(r["body_text"] or ""))
        paras = _extract_true_paragraphs(body, str(r["paragraphs_json"] or ""))
        if not paras:
            continue

        # Title structure pattern
        if title.startswith("["):
            title_patterns.append("[지역/단지] 핵심공법·자재 요약형")
        elif "|" in title:
            title_patterns.append("단지·평형 | 핵심공법 분리형")
        elif "," in title:
            title_patterns.append("평형·구조, 고민해결 자재 후기형")
        else:
            title_patterns.append("직관적 지역·단지·공종 서술형")

        para_counts_per_post.append(len(paras))
        total_para_cnt += len(paras)

        # Space progression flow
        seq = _extract_space_order(paras)
        if len(seq) >= 2:
            space_sequences[" → ".join(seq[:6])] += 1

        # Hashtags frequency
        try:
            htags = json.loads(str(r["hashtags_json"] or "[]"))
            if isinstance(htags, list):
                for ht in htags:
                    hclean = str(ht).strip().lstrip("#")
                    if hclean:
                        hashtag_counter[hclean] += 1
        except Exception:
            pass

        for idx, p in enumerate(paras):
            plen = len(p)
            para_lengths.append(plen)
            if plen <= 45:
                short_punch_cnt += 1
            if idx < 10 and ("?" in p or p.endswith("나요") or p.endswith("까요")):
                question_hook_cnt += 1
            if "!" in p:
                exclam_cnt += 1
            if idx < 8 and any(g in p for g in ("안녕하세요", "반갑습니다", "소개해 드릴 현장은")):
                greeting_formulas.append(p[:70])

            psents = _split_sentences(p)
            if psents:
                para_sent_counts.append(len(psents))
            for s in psents:
                sent_lengths.append(len(s))
                if _COLLOQUIAL_END_RE.search(s):
                    colloquial_cnt += 1
                elif _FORMAL_END_RE.search(s):
                    formal_cnt += 1

        # Opening & closing excerpts
        for p in paras[:6]:
            if len(p) >= 12 and "Woojin" not in p:
                openings.append(p[:70])
                break
        for p in reversed(paras[-6:]):
            if len(p) >= 12 and "http" not in p:
                closings.append(p[:80])
                break

        for p in paras[2:-2]:
            if 5 <= len(p) <= 36 and any(k in p for k in ("거실", "주방", "욕실", "현관", "안방", "작은방", "베란다", "창호", "필름", "가구", "조명")):
                transitions.append(p)

        for expr in _FIELD_EXPR_CANDIDATES:
            c = body.count(expr)
            if c > 0:
                expr_counter[expr] += c

        cat = _classify_post_category(title, body)
        if len(few_shot_pool[cat]) < 3:
            # Build clean paragraph-separated excerpt from real paragraphs_json
            real_joined = "\n\n".join(paras[:18])
            few_shot_pool[cat].append(
                {
                    "log_no": str(r["log_no"]),
                    "title": title,
                    "views": int(r["monthly_views_latest"] or 0),
                    "is_locked": bool(r["is_locked"]),
                    "excerpt": _excerpt_body(real_joined, min_chars=420, max_chars=620),
                }
            )

    # Secondary corpus-wide vocabulary & category backfill across ALL 286 posts
    corpus_expr_counter: Counter[str] = Counter(expr_counter)
    for r in rows[len(sample_rows) :]:
        title = str(r["title"] or "").strip()
        body = preserve_newlines_clean(str(r["body_text"] or ""))
        for expr in _FIELD_EXPR_CANDIDATES:
            c = body.count(expr)
            if c > 0:
                corpus_expr_counter[expr] += c
        cat = _classify_post_category(title, body)
        if len(few_shot_pool[cat]) < 2 and len(body) > 250:
            paras = _extract_true_paragraphs(body, str(r["paragraphs_json"] or ""))
            few_shot_pool[cat].append(
                {
                    "log_no": str(r["log_no"]),
                    "title": title,
                    "views": int(r["monthly_views_latest"] or 0),
                    "is_locked": bool(r["is_locked"]),
                    "excerpt": _excerpt_body("\n\n".join(paras[:18]), min_chars=400, max_chars=600),
                }
            )

    total_endings = max(1, colloquial_cnt + formal_cnt)
    dna: Dict[str, Any] = {
        "version": "v3-deep",
        "generatedAt": datetime.now(KST).isoformat(),
        "analyzedPostsCount": len(sample_rows),
        "totalCorpusPostsCount": len(rows),
        "lockedGreenPostsCount": len(locked_rows),
        "metrics": {
            "avgSentenceLength": round(sum(sent_lengths) / max(1, len(sent_lengths)), 1),
            "avgCharsPerParagraph": round(sum(para_lengths) / max(1, len(para_lengths)), 1),
            "avgParagraphsPerPost": round(sum(para_counts_per_post) / max(1, len(para_counts_per_post)), 1),
            "avgSentencesPerParagraph": round(sum(para_sent_counts) / max(1, len(para_sent_counts)), 2),
            "shortPunchLinePct": round(100.0 * short_punch_cnt / max(1, total_para_cnt), 1),
            "questionHookPct": round(100.0 * question_hook_cnt / max(1, len(sample_rows)), 1),
            "colloquialEndingPct": round(100.0 * colloquial_cnt / total_endings, 1),
            "formalEndingPct": round(100.0 * formal_cnt / total_endings, 1),
            "dominantTone": "구어체(~해요/~어요)" if colloquial_cnt >= formal_cnt else "정중·친근 실무체(~합니다/~습니다 + ~죠/~거든요 혼합)",
        },
        "titlePatterns": [k for k, _ in Counter(title_patterns).most_common(4)],
        "greetingFormulas": [k for k, _ in Counter(greeting_formulas).most_common(6)],
        "spaceProgressionFlows": [k for k, _ in space_sequences.most_common(5)],
        "topOpeningPatterns": [k for k, _ in Counter(openings).most_common(6)],
        "topTransitionPhrases": [k for k, _ in Counter(transitions).most_common(12)],
        "topFieldExpressions": [k for k, _ in corpus_expr_counter.most_common(20)],
        "topHashtags": [k for k, _ in hashtag_counter.most_common(15)],
        "closingPatterns": [k for k, _ in Counter(closings).most_common(6)],
        "fewShotPool": few_shot_pool,
    }

    target_path = out_path or DEFAULT_STYLE_DNA_V2_PATH
    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_text(json.dumps(dna, ensure_ascii=False, indent=2), encoding="utf-8")
    return dna


def load_style_dna_v2(path: Optional[Path] = None) -> Dict[str, Any]:
    p = path or DEFAULT_STYLE_DNA_V2_PATH
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


# ---------------------------------------------------------------------------
# External Top-Rank Benchmark Learner (`style_benchmarks` SQLite Table)
# ---------------------------------------------------------------------------
def ensure_style_benchmarks_table(db_path: Optional[str] = None) -> None:
    with write_tx(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS style_benchmarks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                channel TEXT NOT NULL DEFAULT 'blog',
                note TEXT DEFAULT '',
                structure_dna_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )


def extract_benchmark_structure_dna(raw_text: str, channel: str = "blog") -> Dict[str, Any]:
    """
    Extract ONLY reusable structural DNA (hook type, subheading rhythm, line-break cadence,
    emotional arc, skeleton) — NEVER stores competitor brand names, phone numbers, or raw copy.
    """
    cleaned = preserve_newlines_clean(raw_text)
    # Strip URLs & phone numbers before analysis
    cleaned = re.sub(r"https?://\S+|0\d{1,2}[-\s.]?\d{3,4}[-\s.]?\d{4}", "", cleaned)
    paras = [p.strip() for p in cleaned.split("\n\n") if p.strip()]
    sents = _split_sentences(cleaned)
    avg_len = round(sum(len(s) for s in sents) / max(1, len(sents)), 1)

    first = paras[0] if paras else ""
    if "?" in first or first.endswith("까요") or first.endswith("나요"):
        hook_type = "질문형 공감 훅 (독자 고민 직접 호출)"
    elif re.search(r"\d+(?:평|만원|년|일|시간)", first):
        hook_type = "구체적 수치·예산·연식 선제시 훅"
    else:
        hook_type = "현장 스토리·문제제기 도입 훅"

    subheadings = [p for p in paras if len(p) <= 34 and "\n" not in p]
    if len(subheadings) >= 3:
        subheading_rhythm = f"짧은 소제목 {len(subheadings)}단 리듬 (공간/공정별 전환)"
    elif len(paras) >= 4:
        subheading_rhythm = f"2~3문장 호흡 × {len(paras)}문단 빠른 스크롤 리듬"
    else:
        subheading_rhythm = "짧은 핵심 요약형 리듬"

    col_c = sum(1 for s in sents if _COLLOQUIAL_END_RE.search(s))
    frm_c = sum(1 for s in sents if _FORMAL_END_RE.search(s))
    tone_rhythm = "친근한 구어체(~해요/~거든요)" if col_c >= frm_c else "차분한 설명체(~합니다/~습니다)"

    skeleton = [
        f"1단계(도입): {hook_type}",
        f"2단계(전개): {subheading_rhythm}",
        f"3단계(어조): {tone_rhythm} · 평균 문장 {avg_len}자",
        "4단계(마무리): 현장 실무 팁 + 부담 없는 상담 안내",
    ]
    return {
        "channel": channel,
        "hookType": hook_type,
        "subheadingRhythm": subheading_rhythm,
        "toneRhythm": tone_rhythm,
        "paragraphCount": len(paras),
        "avgSentenceLen": avg_len,
        "avgLineBreakGap": round(len(cleaned) / max(1, len(paras)), 1),
        "skeletonOutline": skeleton,
    }


def add_style_benchmark(
    *,
    title: str,
    channel: str,
    raw_text: str,
    note: str = "",
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    ensure_style_benchmarks_table(db_path)
    dna = extract_benchmark_structure_dna(raw_text, channel=channel or "blog")
    now_iso = datetime.now(KST).isoformat()
    with write_tx(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO style_benchmarks (title, channel, note, structure_dna_json, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                (title or "외부 상위권 참고글").strip()[:120],
                (channel or "blog").strip().lower(),
                (note or "").strip()[:300],
                json.dumps(dna, ensure_ascii=False),
                now_iso,
            ),
        )
        bid = int(cur.lastrowid)
    return {"ok": True, "id": bid, "title": title, "channel": channel, "structureDna": dna}


def list_style_benchmarks(channel: str = "", db_path: Optional[str] = None) -> Dict[str, Any]:
    ensure_style_benchmarks_table(db_path)
    conn = get_conn(db_path)
    try:
        if channel:
            rows = conn.execute(
                "SELECT * FROM style_benchmarks WHERE channel = ? ORDER BY id DESC LIMIT 30",
                (channel.strip().lower(),),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM style_benchmarks ORDER BY id DESC LIMIT 30").fetchall()
    finally:
        conn.close()
    items = []
    for r in rows:
        d = dict(r)
        try:
            d["structureDna"] = json.loads(d.pop("structure_dna_json") or "{}")
        except Exception:
            d["structureDna"] = {}
        items.append(d)
    return {"ok": True, "count": len(items), "items": items}


def delete_style_benchmark(benchmark_id: int, db_path: Optional[str] = None) -> Dict[str, Any]:
    ensure_style_benchmarks_table(db_path)
    with write_tx(db_path) as conn:
        cur = conn.execute("DELETE FROM style_benchmarks WHERE id = ?", (int(benchmark_id),))
        ok = cur.rowcount > 0
    return {"ok": ok, "id": int(benchmark_id), "deleted": ok}


# ---------------------------------------------------------------------------
# AI-Smell Detector, Wall-of-Text Gate, Paragraph/NAP Formatter & Humanizer
# ---------------------------------------------------------------------------
def analyze_ai_smell_and_readability(text: str, channel: str = "facebook") -> Dict[str, Any]:
    cleaned = preserve_newlines_clean(text)
    cliches_found = [c for c in AI_SMELL_CLICHES if c in cleaned]
    sents = _split_sentences(cleaned)
    avg_sent_len = round(sum(len(s) for s in sents) / max(1, len(sents)), 1) if sents else 0.0
    para_breaks = cleaned.count("\n\n")
    paras = [p.strip() for p in cleaned.split("\n\n") if p.strip()]
    max_para_len = max((len(p) for p in paras), default=0)

    is_sns = (channel or "").strip().lower() in ("facebook", "instagram", "gbp")
    is_wall_of_text = is_sns and len(cleaned) >= 200 and (para_breaks < 2 or max_para_len > 150)

    score = min(100, len(cliches_found) * 22 + (20 if avg_sent_len > 75 else 0) + (25 if is_wall_of_text else 0))
    if score <= 15:
        badge = "🟢 자연스러움"
    elif score <= 40:
        badge = "🟡 약간 AI 느낌"
    else:
        badge = "🔴 AI 티 수정 필요"

    needs_humanizer = len(cliches_found) >= 2 or avg_sent_len > 75 or is_wall_of_text
    return {
        "aiSmellScore": score,
        "badge": badge,
        "clichesFound": cliches_found,
        "clicheCount": len(cliches_found),
        "avgSentenceLength": avg_sent_len,
        "paragraphBreakCount": para_breaks,
        "maxParagraphLength": max_para_len,
        "isWallOfText": is_wall_of_text,
        "needsHumanizer": needs_humanizer,
    }


def format_sns_paragraphs_and_nap(text: str, channel: str = "facebook") -> str:
    """
    Guarantee readable SNS paragraph cadence:
    - Never flatten existing `\\n\\n`.
    - Split any paragraph > 145 chars cleanly at Korean sentence boundaries so no wall-of-text occurs.
    - Separate official NAP block below a `—` divider with 1 item per line.
    """
    cleaned = preserve_newlines_clean(text)
    if not cleaned:
        return ""

    # Separate trailing hashtag line if present
    tag_line = ""
    lines = cleaned.split("\n")
    if lines and re.match(r"^(?:#[^\s#]+\s*)+$", lines[-1].strip()):
        tag_line = lines.pop().strip()
        cleaned = "\n".join(lines).strip()

    # Split any overly long paragraph (>145 chars) into 1~2 sentence chunks (<=140 chars)
    out_paras: List[str] = []
    for raw_p in cleaned.split("\n\n"):
        p = raw_p.strip()
        if not p:
            continue
        if len(p) <= 145:
            out_paras.append(p)
            continue
        sents = re.split(r"(?<=[.!?])\s+", p)
        buf = ""
        for s in sents:
            s = s.strip()
            if not s:
                continue
            if buf and len(buf) + len(s) + 1 > 140:
                out_paras.append(buf)
                buf = s
            else:
                buf = f"{buf} {s}".strip() if buf else s
        if buf:
            out_paras.append(buf)

    # Ensure >= 2 paragraph breaks when body >= 200 chars
    if len(cleaned) >= 200 and len(out_paras) < 3 and out_paras:
        rebuilt: List[str] = []
        for p in out_paras:
            parts = re.split(r"(?<=[.!?])\s+", p)
            if len(parts) >= 2:
                mid = max(1, len(parts) // 2)
                rebuilt.append(" ".join(parts[:mid]).strip())
                rebuilt.append(" ".join(parts[mid:]).strip())
            else:
                rebuilt.append(p)
        out_paras = [x for x in rebuilt if x]

    # Format NAP lines cleanly under a `—` divider if NAP keywords appear in the final paragraph
    # (Instagram skips business-card NAP footer per 2026-12 engagement analysis — contacts go to pinned comment/bio)
    if (channel or "").lower() != "instagram" and out_paras and any(k in out_paras[-1] for k in ("051-311-0141", "강변대로 570", "평일 08:30")):
        nap_raw = out_paras.pop()
        if not nap_raw.startswith("—"):
            nap_formatted = (
                "—\n"
                "우진토탈하우징 (우진인테리어디자인)\n"
                "부산 사상구 강변대로 570, D동 7호 (1층 자재 도소매 / 2층 쇼룸)\n"
                "문의: 051-311-0141\n"
                "영업시간: 평일 08:30 - 18:00 · 토 08:30 - 16:00 (일요일 휴무)"
            )
            if (channel or "").lower() == "gbp":
                nap_formatted = (
                    "—\n"
                    "우진토탈하우징 (우진인테리어디자인)\n"
                    "부산 사상구 강변대로 570, D동 7호 (1층 자재 도소매 / 2층 쇼룸)\n"
                    "영업시간: 평일 08:30 - 18:00 · 토 08:30 - 16:00 (일요일 휴무)"
                )
            out_paras.append(nap_formatted)
        else:
            out_paras.append(nap_raw)

    result = "\n\n".join(out_paras)
    if tag_line:
        result = f"{result}\n\n{tag_line}"
    return preserve_newlines_clean(result)


def humanize_text_local(text: str, channel: str = "facebook") -> str:
    """Deterministic local Humanizer pass removing AI textbook clichés & wall-of-text formatting."""
    s = preserve_newlines_clean(text)
    for bad, natural in _LOCAL_HUMANIZE_REPLACEMENTS:
        if bad in s:
            s = s.replace(bad, natural)
    return format_sns_paragraphs_and_nap(s, channel=channel)


def build_dynamic_style_prompt_block(
    *,
    category: str = "all_remodeling",
    style_mode: str = "woojin_top49",
    channel: str = "facebook",
    dna_path: Optional[Path] = None,
) -> str:
    """
    Build a concrete Few-Shot + quantitative style instruction block injected into LLM prompts.
    """
    dna = load_style_dna_v2(dna_path)
    m = dna.get("metrics") or {}
    pool = (dna.get("fewShotPool") or {}).get(category) or (dna.get("fewShotPool") or {}).get("all_remodeling") or []
    samples = pool[:2]

    lines: List[str] = [
        "[우진 글쓴이 1위 블로그 49편 + 전체 286편 심층 실측 문체 DNA (필수 모방 규칙)]",
        f"- 평균 문장 길이: {m.get('avgSentenceLength', 28)}자 / 평균 문단 길이: {m.get('avgCharsPerParagraph', 45)}자 / 짧은 펀치라인 비율: {m.get('shortPunchLinePct', 65)}%.",
        f"- 종결어미 실제 비율: 정중 실무체(~합니다/~습니다) {m.get('formalEndingPct', 88)}% + 친근 구어체(~죠/~거든요/~해요) {m.get('colloquialEndingPct', 12)}%.",
        f"- 실제 도입 인사말: {', '.join((dna.get('greetingFormulas') or ['안녕하세요! 우진디자인입니다.'])[:3])}",
        f"- 실제 공간 전개 동선: {', '.join((dna.get('spaceProgressionFlows') or ['현관 → 거실 → 주방 → 욕실 → 방'])[:2])}",
        f"- 자주 쓰는 현장 자재·공법 표현: {', '.join((dna.get('topFieldExpressions') or [])[:12]) or '현대리바트, 붙박이장, 디아망, 무몰딩, 600각 포세린'}.",
        f"- [절대 금지 AI 교과서체 30종]: {', '.join(AI_SMELL_CLICHES[:15])} 등 번역투·AI 상투어 사용 금지.",
        "- [줄바꿈 강제]: 문단 사이 반드시 빈 줄(\\n\\n)을 최소 2회 이상 넣고, 한 문단은 140자 이내로 끊으며, 하단 상호/위치/전화/영업시간은 `—` 구분선 아래 1줄씩 분리.",
    ]

    if samples:
        lines.append("\n[글쓴이 실제 상위노출 원문 샘플 — 사실/스펙은 새 현장만 쓰고 문장 호흡·줄바꿈·말투만 똑같이 모방, 문장 복사 금지]")
        for idx, smp in enumerate(samples, 1):
            lines.append(f"--- 샘플 {idx} ({smp.get('title', '')}) ---\n{smp.get('excerpt', '')[:420]}")

    if style_mode == "benchmark_plus_woojin":
        bms = list_style_benchmarks().get("items") or []
        if bms:
            bm = bms[0].get("structureDna") or {}
            lines.append("\n[외부 상위권 인기글 전개 구조 참고 (타사명·내용 복사 금지, 뼈대만 반영)]")
            lines.append(" / ".join(bm.get("skeletonOutline") or []))

    return "\n".join(lines)
