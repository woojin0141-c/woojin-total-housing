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



def validate_channel_quality(
    channel: str,
    text: str,
    title: str = "",
    rules: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    """
    Unified channel quality gate for facebook, instagram, youtube_shorts, youtube_longform, gbp, blog, geo.
    Enforces Woojin 7-typo standard, banned defensive/commercial/AI-slop phrases, channel UTMs, and NAP consistency.
    """
    cfg = rules or load_quality_rules()
    ch = (channel or "facebook").strip().lower()
    combined = f"{title}\n{text}".strip()
    typos = detect_typos(combined, cfg)

    banned_defensive = [
        p for p in (cfg.get("bannedDefensivePhrases") or [
            "동래점 쇼룸", "해운대 로드숍", "임대료 거품", "아버지", "2세 경영인",
            "올라운더", "합법", "추진 중", "LIVE SLOT",
        ])
        if p and p in combined
    ]
    banned_commercial = [
        p for p in ("최저가", "특가", "급매", "파격할인")
        if p in combined
    ]
    ai_slop = [
        p for p in (cfg.get("aiSlopPhrases") or [
            "전문가의 손길", "만족도가 높습니다", "결론적으로", "완벽하게 탈바꿈", "인생 인테리어",
        ])
        if p and p in combined
    ]
    hashtags = re.findall(r"#[^\s#]+", combined)
    warnings: List[str] = []
    blockers: List[str] = []

    if typos:
        blockers.append(f"7대 표준 표기 오타 감지: {', '.join(t['wrong'] + '→' + t['right'] for t in typos)}")
    if banned_defensive:
        blockers.append(f"금지/반려 표현 감지: {', '.join(banned_defensive)}")
    if banned_commercial:
        blockers.append(f"금지 상업어 감지: {', '.join(banned_commercial)}")
    if ai_slop:
        warnings.append(f"AI 상투어 감지: {', '.join(ai_slop)}")

    if ch == "facebook":
        fb_cfg = cfg.get("facebook") or {}
        if "utm_source=youtube" in combined or "utm_source=instagram" in combined:
            blockers.append("타 채널 UTM(youtube/instagram) 혼입 차단 — utm_source=facebook을 사용하세요.")
        if any(t.lower() == "#shorts" for t in hashtags):
            blockers.append("페이스북 게시물에 #shorts 태그는 사용할 수 없습니다.")
        if "utm_source=facebook" not in combined:
            warnings.append("페이스북 전용 UTM(utm_source=facebook) 링크 포함을 권장합니다.")
        if len(hashtags) > int(fb_cfg.get("maxHashtags", 5)):
            warnings.append(f"해시태그 {len(hashtags)}개 (권장 3~5개)")
        if "051-311-0141" not in combined:
            warnings.append("공식 대표전화(051-311-0141) 누락")
    elif ch == "instagram":
        if any(t.lower() == "#shorts" for t in hashtags):
            blockers.append("인스타그램 캡션에 #shorts 태그는 사용할 수 없습니다.")
        if len(hashtags) > 5:
            blockers.append(f"인스타그램 해시태그 5개 상한 초과 ({len(hashtags)}개)")
        if "utm_source=youtube" in combined:
            blockers.append("인스타그램에 youtube UTM 혼입 차단")
        if re.search(r"https?://", combined):
            warnings.append("인스타그램 본문 URL은 클릭 불가하므로 프로필 링크 유도를 권장합니다.")
        if "051-311-0141" in combined or "강변대로 570" in combined:
            warnings.append("인스타그램 본문 하단 명함 푸터(주소·전화)는 첫 댓글로 분리하는 것을 권장합니다.")
    elif ch == "youtube_shorts":
        if "utm_source=youtube&utm_medium=shorts#reservation" not in combined and "woojin-total-housing.pages.dev" not in combined:
            warnings.append("유튜브 쇼츠 전환 링크/안내 누락")
        if len(hashtags) > 5:
            warnings.append(f"유튜브 해시태그 5개 이하 권장 (현재 {len(hashtags)}개)")
    elif ch == "youtube_longform":
        if "utm_source=youtube&utm_medium=longform" not in combined:
            warnings.append("유튜브 롱폼 전용 UTM(utm_source=youtube&utm_medium=longform) 권장")
    elif ch == "gbp":
        if re.search(r"0\d{1,2}-\d{3,4}-\d{4}", combined):
            blockers.append("구글 비즈니스 프로필 본문에는 전화번호를 직접 기재할 수 없습니다 (버튼 사용).")
        if re.search(r"https?://", combined):
            blockers.append("구글 비즈니스 프로필 본문에는 URL을 직접 기재할 수 없습니다 (CTA 버튼 사용).")

    passed = len(blockers) == 0
    signal = "GREEN" if (passed and len(warnings) == 0) else ("YELLOW" if passed else "RED")
    return {
        "channel": ch,
        "passed": passed,
        "signal": signal,
        "typos": typos,
        "bannedDefensive": banned_defensive,
        "bannedCommercial": banned_commercial,
        "aiSlop": ai_slop,
        "hashtagCount": len(hashtags),
        "blockers": blockers,
        "warnings": warnings,
    }
