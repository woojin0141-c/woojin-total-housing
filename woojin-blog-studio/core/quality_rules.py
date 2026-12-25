import json
import os
import re
from functools import lru_cache
from typing import Any, Dict, List, Tuple

from core.db import REPO_DIR

QUALITY_RULES_PATH = os.path.join(REPO_DIR, "config", "woojin_quality_rules.json")

_DEFAULT_RULES: Dict[str, Any] = {
    "version": "4.0.0",
    "nap": {
        "companyName": "우진토탈하우징",
        "subName": "우진인테리어디자인",
        "phone": "051-311-0141",
        "addressFull": "부산광역시 사상구 강변대로 570, D동 7호 (엄궁동, 부산건축자재판매단지)",
        "addressShort": "부산 사상구 강변대로 570, D동 7호",
        "hoursSummary": "평일 08:30 ~ 18:00 / 토요일 08:30 ~ 16:00 / 일요일 휴무",
        "hoursShort": "평일 08:30~18:00 / 토 08:30~16:00",
        "siteUrl": "https://woojin-total-housing.pages.dev",
        "homepageDomain": "woojin-total-housing.pages.dev",
        "youtubeChannelIdUrl": "https://www.youtube.com/channel/UCf65LLL4mbrToK67peWgi2g",
    },
    "typos": [
        {"wrong": "펜트리장", "right": "팬트리장", "group": "팬트리"},
        {"wrong": "펜트리", "right": "팬트리", "group": "팬트리"},
        {"wrong": "힘펠 휴젠트", "right": "힘펠 휴젠뜨", "group": "휴젠뜨"},
        {"wrong": "휴젠트", "right": "휴젠뜨", "group": "휴젠뜨"},
        {"wrong": "깜뽀르떼", "right": "깜포르테", "group": "깜포르테"},
        {"wrong": "캄포르떼", "right": "깜포르테", "group": "깜포르테"},
        {"wrong": "깜뽀르테", "right": "깜포르테", "group": "깜포르테"},
        {"wrong": "실링펜", "right": "실링팬", "group": "실링팬"},
        {"wrong": "아메리칸스텐다드", "right": "아메리칸스탠다드", "group": "아메리칸스탠다드"},
        {"wrong": "스텐다드", "right": "스탠다드", "group": "아메리칸스탠다드"},
        {"wrong": "LG하우시스", "right": "LX하우시스", "group": "LX하우시스"},
        {"wrong": "현대엘엔씨", "right": "현대L&C", "group": "현대L&C"},
        {"wrong": "명지아파트인테리", "right": "명지아파트인테리어", "group": "기타오타", "matchRegex": "명지아파트인테리(?!어)"},
        {"wrong": "포쉐린", "right": "포세린", "group": "기타오타"},
        {"wrong": "리모댈링", "right": "리모델링", "group": "기타오타"},
        {"wrong": "보닥필림", "right": "보닥필름", "group": "기타오타"},
    ],
    "bannedLegacyPhrases": ["동래점 쇼룸", "동래점", "구경가기 ↓", "▼ 명함을 클릭하면"],
    "legacyShowroomPhrases": ["동래점 쇼룸", "동래점"],
    "commercialCliches": [
        "최저가", "할인", "특가", "이벤트", "초특가", "파격",
        "강력추천", "강추", "합리적인 가격", "무료견적", "1등", "100% 보장", "가성비 최고",
    ],
    "instagram": {"maxHashtags": 5, "recommendedMinHashtags": 3},
}


@lru_cache(maxsize=2)
def load_quality_rules(rules_path: str = QUALITY_RULES_PATH) -> Dict[str, Any]:
    """Load unified Woojin quality rules JSON (SSOT) with safe defaults fallback."""
    if rules_path and os.path.exists(rules_path):
        try:
            with open(rules_path, "r", encoding="utf-8-sig") as f:
                data = json.load(f)
            if isinstance(data, dict):
                merged = dict(_DEFAULT_RULES)
                merged.update(data)
                return merged
        except Exception:
            pass
    return dict(_DEFAULT_RULES)


def detect_typos(text: str, rules: Dict[str, Any] | None = None) -> List[Dict[str, str]]:
    """
    Detect all Woojin standard spelling/brand typos in `text` without duplicate parent/child hits
    (e.g., if '펜트리장' is matched, don't report redundant '펜트리' on the exact same span).
    """
    src = text or ""
    if not src:
        return []
    cfg = rules or load_quality_rules()
    hits: List[Dict[str, str]] = []
    seen_pairs = set()
    masked = src
    for item in cfg.get("typos", []):
        wrong = item.get("wrong", "")
        right = item.get("right", "")
        if not wrong or not right:
            continue
        pat = item.get("matchRegex") or re.escape(wrong)
        if re.search(pat, masked):
            pair = (wrong, right)
            if pair not in seen_pairs:
                seen_pairs.add(pair)
                hits.append({"wrong": wrong, "right": right, "group": item.get("group", "")})
            # Mask matched spans so shorter sub-rules (e.g. 스텐다드 after 아메리칸스텐다드) only fire if independently present
            masked = re.sub(pat, lambda m: " " * len(m.group(0)), masked)
    return hits


def apply_typo_fixes(text: str, rules: Dict[str, Any] | None = None) -> Tuple[str, List[str]]:
    """Auto-fix all standard Woojin typos in `text`, returning (fixed_text, notes)."""
    fixed = text or ""
    if not fixed:
        return fixed, []
    cfg = rules or load_quality_rules()
    notes: List[str] = []
    for item in cfg.get("typos", []):
        wrong = item.get("wrong", "")
        right = item.get("right", "")
        if not wrong or not right:
            continue
        pat = item.get("matchRegex") or re.escape(wrong)
        new_fixed, count = re.subn(pat, right, fixed)
        if count > 0:
            fixed = new_fixed
            notes.append(f"오타 자동교정: {wrong} → {right}")
    return fixed, list(dict.fromkeys(notes))
