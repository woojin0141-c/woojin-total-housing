import re
from typing import Any, Dict, Iterable, List, Optional

from collectors.sns_config import load_sns_config
from core.analyzer import init_kiwi_singleton

DEFAULT_INQUIRY_KEYWORDS = [
    "견적",
    "비용",
    "가격",
    "평수",
    "평형",
    "자재",
    "보닥",
    "리바트",
    "디아망",
    "시공",
    "어디",
    "연락",
    "쇼룸",
    "부산",
    "명지",
    "울산",
    "김해",
    "창원",
]

HIGH_INTENT_KEYWORDS = {"견적", "비용", "가격", "평수", "평형", "연락", "쇼룸", "시공"}
QUESTION_CUES = ("?", "얼마", "궁금", "알려주", "가능한가요", "가능할까요", "문의", "상담", "부탁", "어떻게", "어디서", "몇평", "몇 평")


def _extract_morphemes(text: str, kiwi_inst: Any) -> List[str]:
    if not text:
        return []
    if kiwi_inst is not None:
        forms = []
        for tok in kiwi_inst.tokenize(text):
            if tok.tag.startswith(("NN", "NP", "VV", "VA", "MAG")):
                forms.append(tok.form)
        return forms
    return re.findall(r"[가-힣0-9A-Za-z]+", text)


def classify_inquiry_comments(
    comments: Iterable[Any],
    config: Optional[dict] = None,
) -> Dict[str, Any]:
    """
    Reuse the single global Kiwi(num_workers=4) singleton from `core.analyzer`
    to detect real construction/interior inquiry intent in YouTube & Instagram comments.
    Accepts list of strings or dicts with {'text': ..., 'author': ..., 'id': ...}.
    """
    kiwi_inst, morph_engine = init_kiwi_singleton()
    cfg = config or load_sns_config()
    keywords = list(cfg.get("comment_intent", {}).get("inquiry_keywords", DEFAULT_INQUIRY_KEYWORDS))

    total = 0
    matched_items: List[Dict[str, Any]] = []
    high_intent_count = 0
    keyword_hits: Dict[str, int] = {}

    for raw in comments or []:
        if isinstance(raw, dict):
            text = str(raw.get("text") or raw.get("comment") or "").strip()
            author = str(raw.get("author") or "")
            cid = str(raw.get("id") or "")
        else:
            text = str(raw or "").strip()
            author = ""
            cid = ""

        if not text:
            continue
        total += 1

        morphemes = _extract_morphemes(text, kiwi_inst)
        morph_set = set(morphemes)
        matched_kws: List[str] = []
        for kw in keywords:
            if kw in morph_set or kw in text:
                matched_kws.append(kw)

        has_question = any(cue in text for cue in QUESTION_CUES)
        has_high = any(k in HIGH_INTENT_KEYWORDS for k in matched_kws)

        # Positive inquiry classification:
        # - Any high-intent keyword (견적/비용/가격/평수/평형/연락/쇼룸/시공), OR
        # - 2+ inquiry keywords (e.g., 부산 + 보닥, 명지 + 자재), OR
        # - 1+ inquiry keyword combined with a question/inquiry cue
        is_inquiry = has_high or len(matched_kws) >= 2 or (len(matched_kws) >= 1 and has_question)

        if is_inquiry:
            for k in matched_kws:
                keyword_hits[k] = keyword_hits.get(k, 0) + 1
            confidence = "HIGH" if (has_high and (has_question or len(matched_kws) >= 2)) else ("HIGH" if has_high else "MEDIUM")
            if confidence == "HIGH":
                high_intent_count += 1
            matched_items.append({
                "id": cid,
                "author": author,
                "text": text,
                "matchedKeywords": matched_kws,
                "hasQuestionCue": has_question,
                "confidence": confidence,
            })

    inquiry_count = len(matched_items)
    ratio_pct = round((inquiry_count / total) * 100.0, 1) if total > 0 else 0.0

    # Inquiry score (0~100): combines inquiry ratio (20%+ ratio = top tier) & volume bonus
    if total == 0:
        score = 0.0
    else:
        ratio_component = min(75.0, (ratio_pct / 25.0) * 75.0)
        high_bonus = min(25.0, high_intent_count * 5.0 + max(0, inquiry_count - high_intent_count) * 2.5)
        score = round(min(100.0, ratio_component + high_bonus), 1)

    top_keywords = [
        {"keyword": k, "count": c}
        for k, c in sorted(keyword_hits.items(), key=lambda x: x[1], reverse=True)
    ]

    return {
        "morphEngine": morph_engine,
        "totalComments": total,
        "inquiryCount": inquiry_count,
        "highIntentCount": high_intent_count,
        "inquiryRatioPct": ratio_pct,
        "inquiryScore": score,
        "topKeywords": top_keywords,
        "matchedComments": matched_items,
    }
