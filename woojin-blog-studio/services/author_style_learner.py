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
    t_low = str(title or "").lower()
    hay = f"{title} {body[:350]}".lower()
    # 1. Public / commercial / material wholesale (strictly title-first or explicit institutional cues)
    if any(k in t_low for k in ("관공서", "수의계약", "도소매", "총판", "방염", "준불연", "아트센터", "미술관", "한국선급", "품질관리원", "회의실", "보닥월", "타일카펫")) or any(
        k in hay for k in ("관공서", "수의계약", "낙동아트센터", "현대미술관", "한국선급", "품질관리원")
    ):
        return "public_material"
    # 2. Kids / student room & The Room custom furniture
    if any(k in t_low for k in ("아이방", "자녀방", "더룸", "공부방", "학생방", "여아방", "남아방", "여학생방", "남학생방")):
        return "kids_room"
    # 3. Brand-new move-in apartment (do NOT misclassify 15~30yr 구축 posts that mention "2010년 입주")
    is_old_apt = any(k in hay for k in ("구축", "년 차", "년차", "199", "200")) and not any(
        k in t_low for k in ("신축", "무옵션", "입주박람회", "사전점검", "리오몬트", "에코델타", "디아이엘", "우미린")
    )
    if not is_old_apt and any(k in t_low for k in ("신축", "무옵션", "입주인테리어", "입주 인테리어", "리오몬트", "에코델타", "디아이엘", "다운2", "우미린")):
        return "new_movein"
    # 4. Bathroom / partial remodeling
    if any(k in t_low for k in ("욕실", "화장실", "부분", "주방만", "싱크대", "도배", "장판", "거주 중", "돌마루", "아르톤", "에디톤")):
        return "bathroom_partial"
    return "all_remodeling"


def _extract_middle_excerpt(paras: List[str], min_chars: int = 380, max_chars: int = 580) -> str:
    """Extract a representative mid-body section (space heading + short-line real craft explanation)."""
    if len(paras) < 18:
        return ""
    # Skip intro (first ~20%) and footer/hashtags (last ~20%)
    start = max(12, len(paras) // 4)
    end = max(start + 12, int(len(paras) * 0.75))
    mid_slice = [
        p for p in paras[start:end]
        if p and not p.startswith("#") and "동래점" not in p and "http" not in p
    ]
    if not mid_slice:
        return ""
    # Prefer starting right at a brand divider or short space heading
    anchor = 0
    for i, p in enumerate(mid_slice[:15]):
        if "woojin" in p.lower() or (len(p) <= 28 and any(sp in p for sp in ("현관", "거실", "주방", "욕실", "안방", "작은방", "드레스룸", "시공전", "시공후"))):
            anchor = i
            break
    joined = "\n\n".join(mid_slice[anchor : anchor + 18])
    return _excerpt_body(joined, min_chars=min_chars, max_chars=max_chars)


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
    brand_divider_posts = 0
    overview_box_posts = 0
    quote_notice_posts = 0
    before_after_posts = 0
    section_subheadings: List[str] = []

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

        low_body = body.lower()
        if "woojin design interior" in low_body:
            brand_divider_posts += 1
        if "▶개요" in body or "▶overview" in low_body or "공급 면적" in body or "주거 유형" in body:
            overview_box_posts += 1
        if "네이버 톡톡" in body and ("시공 금액" in body or "견적 금액" in body or "시공금액" in body):
            quote_notice_posts += 1
        if "시공전" in body or "시공 전" in body or "비포" in body:
            before_after_posts += 1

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

        # Hashtags frequency (both hashtags_json AND inline #tags in body/paragraphs)
        found_tags_this_post: set[str] = set()
        try:
            htags = json.loads(str(r["hashtags_json"] or "[]"))
            if isinstance(htags, list):
                for ht in htags:
                    hclean = str(ht).strip().lstrip("#")
                    if hclean:
                        found_tags_this_post.add(hclean)
        except Exception:
            pass
        for ht in re.findall(r"#([0-9A-Za-z가-힣_]{2,24})", body):
            if ht and "동래" not in ht:
                found_tags_this_post.add(ht.strip())
        for ht in found_tags_this_post:
            hashtag_counter[ht] += 1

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

        # Opening & closing excerpts (filter out legacy 동래점 & hashtag lines)
        for p in paras[:6]:
            if len(p) >= 12 and "woojin" not in p.lower() and "동래점" not in p:
                openings.append(p[:70])
                break
        for p in reversed(paras[-10:]):
            if len(p) >= 12 and "http" not in p and "동래점" not in p and not p.startswith("#") and "|" not in p:
                closings.append(p[:80])
                break

        for p in paras[2:-2]:
            if 4 <= len(p) <= 32 and not p.startswith(("#", "▼", "↓")) and "http" not in p and "동래점" not in p:
                if any(k in p for k in ("거실", "주방", "욕실", "현관", "안방", "작은방", "베란다", "창호", "필름", "가구", "조명", "드레스룸", "시공전", "시공후")):
                    transitions.append(p)
                    if p.startswith(("│", "▶", "■")) or len(p) <= 22:
                        section_subheadings.append(p)

        for expr in _FIELD_EXPR_CANDIDATES:
            c = body.count(expr)
            if c > 0:
                expr_counter[expr] += c

        cat = _classify_post_category(title, body)
        if len(few_shot_pool[cat]) < 3:
            clean_paras = [p for p in paras if "동래점" not in p]
            real_joined = "\n\n".join(clean_paras[:20])
            mid_ex = _extract_middle_excerpt(clean_paras, min_chars=360, max_chars=560)
            few_shot_pool[cat].append(
                {
                    "log_no": str(r["log_no"]),
                    "title": title,
                    "views": int(r["monthly_views_latest"] or 0),
                    "is_locked": bool(r["is_locked"]),
                    "excerpt": _excerpt_body(real_joined, min_chars=420, max_chars=640),
                    "middleExcerpt": mid_ex,
                }
            )

    # Secondary corpus-wide vocabulary & category backfill across ALL posts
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
            paras = [p for p in _extract_true_paragraphs(body, str(r["paragraphs_json"] or "")) if "동래점" not in p]
            few_shot_pool[cat].append(
                {
                    "log_no": str(r["log_no"]),
                    "title": title,
                    "views": int(r["monthly_views_latest"] or 0),
                    "is_locked": bool(r["is_locked"]),
                    "excerpt": _excerpt_body("\n\n".join(paras[:20]), min_chars=400, max_chars=620),
                    "middleExcerpt": _extract_middle_excerpt(paras, min_chars=340, max_chars=520),
                }
            )

    total_endings = max(1, colloquial_cnt + formal_cnt)
    n_smp = max(1, len(sample_rows))
    dna: Dict[str, Any] = {
        "version": "v4-exact",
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
            "questionHookPct": round(100.0 * question_hook_cnt / n_smp, 1),
            "colloquialEndingPct": round(100.0 * colloquial_cnt / total_endings, 1),
            "formalEndingPct": round(100.0 * formal_cnt / total_endings, 1),
            "dominantTone": "구어체(~해요/~어요)" if colloquial_cnt >= formal_cnt else "정중·친근 실무체(~합니다/~습니다 + ~죠/~거든요 혼합)",
        },
        "formatSignature": {
            "brandDividerPct": round(100.0 * brand_divider_posts / n_smp, 1),
            "overviewBoxPct": round(100.0 * overview_box_posts / n_smp, 1),
            "quoteNoticePct": round(100.0 * quote_notice_posts / n_smp, 1),
            "beforeAfterPct": round(100.0 * before_after_posts / n_smp, 1),
            "canonicalDivider": "Woojin design Interior",
            "canonicalGreeting": "안녕하세요! 우진디자인입니다.",
            "canonicalQuoteNotice": "※ 구체적인 시공 금액은 네이버 톡톡 또는\n댓글을 남겨주시면 개별적으로 답변드리겠습니다.",
            "canonicalOverviewHeader": "▶개요:",
        },
        "titlePatterns": [k for k, _ in Counter(title_patterns).most_common(4)],
        "greetingFormulas": [k for k, _ in Counter(greeting_formulas).most_common(6)],
        "spaceProgressionFlows": [k for k, _ in space_sequences.most_common(5)],
        "sectionSubheadings": [k for k, _ in Counter(section_subheadings).most_common(12)],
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


def list_reference_style_posts(limit: int = 30, db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Return top locked Woojin blog posts so users can pick a specific post's exact format to mimic."""
    conn = get_conn(db_path)
    try:
        rows = conn.execute(
            """
            SELECT log_no, title, COALESCE(monthly_views_latest, 0) AS views,
                   COALESCE(image_count, 0) AS image_count, is_locked, substr(COALESCE(body_text,''), 1, 300) AS head
            FROM posts
            WHERE length(COALESCE(body_text, '')) > 300
            ORDER BY is_locked DESC, COALESCE(monthly_views_latest, 0) DESC, log_no DESC
            LIMIT ?
            """,
            (max(5, min(int(limit or 30), 60)),),
        ).fetchall()
    finally:
        conn.close()
    out: List[Dict[str, Any]] = []
    for r in rows:
        title = str(r["title"] or "").strip()
        cat = _classify_post_category(title, str(r["head"] or ""))
        out.append({
            "logNo": str(r["log_no"]),
            "title": title,
            "views": int(r["views"] or 0),
            "imageCount": int(r["image_count"] or 0),
            "isLocked": bool(r["is_locked"]),
            "category": cat,
        })
    return out


def load_reference_post_style_excerpt(log_no: str, db_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Load intro + middle real excerpts of a specific Woojin blog post (read-only)."""
    if not str(log_no or "").strip():
        return None
    conn = get_conn(db_path)
    try:
        cols = {r[1] for r in conn.execute("PRAGMA table_info(posts)").fetchall()}
        sel_p = "paragraphs_json" if "paragraphs_json" in cols else "'' AS paragraphs_json"
        row = conn.execute(
            f"SELECT log_no, title, body_text, {sel_p}, COALESCE(monthly_views_latest,0) AS views FROM posts WHERE log_no = ?",
            (str(log_no).strip(),),
        ).fetchone()
    finally:
        conn.close()
    if not row:
        return None
    paras = [p for p in _extract_true_paragraphs(str(row["body_text"] or ""), str(row["paragraphs_json"] or "")) if "동래점" not in p]
    return {
        "log_no": str(row["log_no"]),
        "title": str(row["title"] or "").strip(),
        "views": int(row["views"] or 0),
        "excerpt": _excerpt_body("\n\n".join(paras[:22]), min_chars=460, max_chars=700),
        "middleExcerpt": _extract_middle_excerpt(paras, min_chars=380, max_chars=600),
    }


def compute_woojin_style_match_score(text: str, dna: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Quantitatively measure how closely a generated blog draft matches Woojin's real 49-post blog format (0~100).
    """
    cleaned = preserve_newlines_clean(text)
    if not cleaned:
        return {"score": 0, "grade": "미충족", "matched": [], "missing": ["본문이 비어 있습니다"]}

    d = dna or load_style_dna_v2()
    low = cleaned.lower()
    paras = [p.strip() for p in re.split(r"\n{2,}|\n", cleaned) if p.strip() and not p.strip().startswith(("![", "[사진"))]
    short_paras = [p for p in paras if len(p) <= 65]
    short_ratio = (len(short_paras) / max(1, len(paras))) * 100.0

    ai_check = analyze_ai_smell_and_readability(cleaned, channel="blog")
    field_exprs = d.get("topFieldExpressions") or _FIELD_EXPR_CANDIDATES[:15]
    expr_hits = [e for e in field_exprs if e in cleaned]

    checks = [
        ("brand_divider", "Woojin design Interior 브랜드 구분선", "woojin design interior" in low, 16),
        ("greeting", "우진 시그니처 인사말 (안녕하세요! 우진디자인/우진인테리어디자인)", any(g in cleaned for g in ("안녕하세요! 우진디자인", "안녕하세요, 우진디자인", "안녕하세요, 우진인테리어디자인", "안녕하세요! 우진인테리어디자인", "오늘 소개해 드릴 현장은")), 16),
        ("quote_notice", "견적 안내 시그니처 문구 (네이버 톡톡/댓글 개별 안내)", ("네이버 톡톡" in cleaned or "댓글" in cleaned) and any(k in cleaned for k in ("시공 금액", "시공금액", "견적")), 12),
        ("overview_box", "▶개요: 현장 스펙 요약 블록", any(k in cleaned for k in ("▶개요", "▶ 개요", "주거 유형", "공급 면적", "주요 공정")), 14),
        ("short_rhythm", f"모바일 짧은 호흡 문단 비율({short_ratio:.0f}% >= 55%)", short_ratio >= 55.0, 14),
        ("no_robotic_md", "딱딱한 마크다운 보고서(## 1.) 미사용", not bool(re.search(r"^##\s*\d+\.", cleaned, re.MULTILINE)), 10),
        ("field_vocab", f"우진 실제 자재·공법 어휘 3개 이상 ({len(expr_hits)}개)", len(expr_hits) >= 3, 10),
        ("zero_ai_smell", f"AI 교과서 상투어 0건 ({ai_check['clicheCount']}건)", ai_check["clicheCount"] == 0, 8),
    ]

    score = sum(pts for _, _, ok, pts in checks if ok)
    matched = [label for _, label, ok, _ in checks if ok]
    missing = [label for _, label, ok, _ in checks if not ok]
    grade = "🟢 우진 양식 완벽 일치" if score >= 82 else ("🟡 우진 양식 부분 일치" if score >= 60 else "🔴 AI 보고서체 교정 필요")
    return {
        "score": int(score),
        "grade": grade,
        "shortParagraphRatioPct": round(short_ratio, 1),
        "fieldVocabCount": len(expr_hits),
        "aiSmellScore": ai_check["aiSmellScore"],
        "aiClichesFound": ai_check["clichesFound"],
        "matched": matched,
        "missing": missing,
    }


def build_dynamic_style_prompt_block(
    *,
    category: str = "all_remodeling",
    style_mode: str = "woojin_exact",
    channel: str = "facebook",
    reference_log_no: str = "",
    dna_path: Optional[Path] = None,
) -> str:
    """
    Build a concrete Few-Shot + structural template instruction block injected into LLM prompts.
    Separates Blog exact-template mode (`woojin_exact`) from SNS cadence cleanly.
    """
    dna = load_style_dna_v2(dna_path)
    m = dna.get("metrics") or {}
    ch = (channel or "facebook").strip().lower()

    samples: List[Dict[str, Any]] = []
    if reference_log_no:
        ref = load_reference_post_style_excerpt(reference_log_no)
        if ref:
            samples.append(ref)
    if not samples:
        pool = (dna.get("fewShotPool") or {}).get(category) or (dna.get("fewShotPool") or {}).get("all_remodeling") or []
        samples = pool[:2]

    if ch in ("blog", "naver_blog"):
        lines: List[str] = [
            "[우진토탈하우징 실제 상위노출 블로그 49편 심층 학습 양식 — 반드시 이 구조·호흡·말투를 그대로 따르세요]",
            f"- 실측 문단 호흡: 평균 문장 {m.get('avgSentenceLength', 28)}자 / 평균 문단 {m.get('avgCharsPerParagraph', 30)}자 / 짧은 펀치라인 비율 {m.get('shortPunchLinePct', 85)}% (네이버 모바일 블로그 특유의 1문장~1.5문장 짧은 줄바꿈!).",
            f"- 실측 종결어미: 정중·친근 실무체(~합니다/~습니다 {m.get('formalEndingPct', 92)}% + ~죠/~거든요/~드릴게요! {m.get('colloquialEndingPct', 8)}% 자연 혼용).",
            f"- 자주 쓰는 현장 자재·공법 어휘: {', '.join((dna.get('topFieldExpressions') or [])[:15]) or '현대리바트, 붙박이장, 디아망, 무몰딩, 600각 포세린, 9mm 문선, 보닥필름'}.",
            "",
            "[필수 5단 우진 블로그 실제 양식 — 딱딱한 `## 1. 현장 조건` 같은 보고서 마크다운 절대 금지!]",
            "① 상단 브랜드 헤더 (딱 4줄, 각 줄 빈 줄 구분):",
            "   [단지명/지역 + 평형 핵심 1줄]",
            "   [핵심 컨셉/공종 서브 1줄]",
            "   Woojin design Interior",
            "   [지역 단지명 평형 핵심 키워드 1줄]",
            "② 친근한 인사말 + 현장 스토리 도입:",
            "   안녕하세요! 우진디자인입니다.",
            "   오늘 소개해 드릴 현장은 [지역]에 위치한 [단지명/주제]입니다.",
            "   (고객의 현실 고민·구조 제약·요청사항을 3~5개의 짧은 문단으로 공감 있게 풀고 '어떻게 달라졌는지 하나씩 보여드릴게요!'로 연결)",
            "③ 견적 안내 고정 2줄 + 현장 개요 블록:",
            "   ※ 구체적인 시공 금액은 네이버 톡톡 또는",
            "   댓글을 남겨주시면 개별적으로 답변드리겠습니다.",
            "   ",
            "   ▶개요:",
            "   주거 유형: 공동주택 (아파트)",
            "   공급 면적: [평형]",
            "   주요 공정: [핵심 공종 요약]",
            "   적용 자재: [브랜드·자재 요약]",
            "④ 공간·공정별 본문 전개 (4~6개 섹션, 각 섹션 시작에 `Woojin design Interior` + 짧은 공간 소제목 예: `│현관 및 중문`, `│거실 인테리어`, `│주방 리모델링`, `│욕실 마감` 사용):",
            "   - 각 문단은 반드시 1~2문장(35~75자)으로 짧게 끊고 빈 줄(\\n\\n)로 띄워 모바일에서 시원하게 읽히게 작성하세요.",
            "   - '시공 전 불편함 → 우진이 선택한 자재/디테일 이유 → 시공 후 달라진 생활감' 순서로 실제 현장 소장이 직접 설명하듯 쓰세요.",
            "   - `## 1.`, `## 2.`, `**굵게**` 같은 AI 마크다운 문법과 AI 교과서체(" + ", ".join(AI_SMELL_CLICHES[:12]) + ")를 절대 쓰지 마세요.",
            "⑤ 마무리 인사 & 상담 안내 (구 '동래점' 절대 언급 금지, 반드시 사상구 1층 자재매장·2층 쇼룸 + 네이버 톡톡/카카오톡/051-311-0141 안내).",
        ]
    else:
        lines = [
            "[우진 글쓴이 1위 블로그 49편 + 전체 286편 심층 실측 문체 DNA (필수 모방 규칙)]",
            f"- 평균 문장 길이: {m.get('avgSentenceLength', 28)}자 / 평균 문단 길이: {m.get('avgCharsPerParagraph', 35)}자 / 짧은 펀치라인 비율: {m.get('shortPunchLinePct', 80)}%.",
            f"- 종결어미 실제 비율: 정중 실무체(~합니다/~습니다) {m.get('formalEndingPct', 90)}% + 친근 구어체(~죠/~거든요/~해요) {m.get('colloquialEndingPct', 10)}%.",
            f"- 실제 도입 인사말: {', '.join((dna.get('greetingFormulas') or ['안녕하세요! 우진디자인입니다.'])[:3])}",
            f"- 실제 공간 전개 동선: {', '.join((dna.get('spaceProgressionFlows') or ['현관 → 거실 → 주방 → 욕실 → 방'])[:2])}",
            f"- 자주 쓰는 현장 자재·공법 표현: {', '.join((dna.get('topFieldExpressions') or [])[:12]) or '현대리바트, 붙박이장, 디아망, 무몰딩, 600각 포세린'}.",
            f"- [절대 금지 AI 교과서체 30종]: {', '.join(AI_SMELL_CLICHES[:15])} 등 번역투·AI 상투어 사용 금지.",
            "- [줄바꿈 강제]: 문단 사이 반드시 빈 줄(\\n\\n)을 최소 2회 이상 넣고, 한 문단은 140자 이내로 끊으며, 하단 상호/위치/전화/영업시간은 `—` 구분선 아래 1줄씩 분리.",
        ]

    if samples:
        lines.append("\n[우진 블로그 실제 상위노출 원문 샘플 — 사실/스펙은 새 현장만 쓰고 헤더·▶개요·짧은 줄바꿈·어투를 그대로 모방 (문장 복사 금지)]")
        for idx, smp in enumerate(samples, 1):
            lines.append(f"--- 샘플 {idx} 도입부 ({smp.get('title', '')}) ---\n{smp.get('excerpt', '')[:560]}")
            if ch in ("blog", "naver_blog") and smp.get("middleExcerpt"):
                lines.append(f"--- 샘플 {idx} 본문 전개부 (호흡·소제목 참고) ---\n{smp.get('middleExcerpt', '')[:460]}")

    if style_mode == "benchmark_plus_woojin":
        bms = list_style_benchmarks().get("items") or []
        if bms:
            bm = bms[0].get("structureDna") or {}
            lines.append("\n[외부 상위권 인기글 전개 구조 참고 (타사명·내용 복사 금지, 뼈대만 반영)]")
            lines.append(" / ".join(bm.get("skeletonOutline") or []))

    # Append closed-loop self-learning memory (performance winners + user edit feedback rules)
    try:
        from services.self_learning_engine import build_self_learning_prompt_block

        sl_block = build_self_learning_prompt_block()
        if sl_block:
            lines.append("\n" + sl_block)
    except Exception:
        pass

    return "\n".join(lines)
