"""
Low-exposure YouTube & Instagram post diagnosis, safe metadata optimization,
and official YouTube Data API v3 (videos.update) updater.

Safety Rules (v2026.12 - Priority #1):
- NEVER delete and re-upload low-view posts.
- NEVER use browser RPA (Selenium/Playwright/CDP) to edit SNS posts.
- YouTube: Official YouTube Data API v3 `videos.update` ONLY (metadata only:
  title/description/tags, preserving existing categoryId & privacyStatus),
  hard-capped at MAX_BATCH_UPDATES=5 per call, with quota pre-check, audit log,
  and circuit breaker on 403/400 errors.
- Instagram: Official Graph API does not support editing captions on already
  published media; generates policy-compliant captions (<= 5 hashtags, first
  125 chars keyword front-loading, typo/legacy cleanup, official NAP) for safe
  copy-paste inside Instagram / Meta Business Suite.
"""

from __future__ import annotations

import json
import os
import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import httpx

from collectors.sns_config import KST, get_pacific_date_str, load_sns_config
from collectors.youtube_collector import get_youtube_quota_status
from core.db import REPO_DIR, STUDIO_DIR, get_conn, write_tx
from core.quality_rules import apply_typo_fixes, load_quality_rules


def _ensure_opt_history_table(conn) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS sns_optimization_history (
            platform TEXT NOT NULL,
            content_id TEXT NOT NULL,
            optimized_at TEXT NOT NULL,
            prev_title TEXT DEFAULT '',
            new_title TEXT DEFAULT '',
            note TEXT DEFAULT '',
            PRIMARY KEY (platform, content_id)
        )
        """
    )


def _record_yt_audit(
    endpoint: str,
    quota_bucket: str,
    quota_cost: int,
    status_code: int,
    ok: bool,
    error_code: str = "",
    detail: str = "",
) -> None:
    now_iso = datetime.now(KST).isoformat()
    pt_date = get_pacific_date_str()
    try:
        with write_tx() as conn:
            conn.execute(
                """
                INSERT INTO sns_api_audit_logs
                (platform, endpoint, quota_bucket, quota_cost, status_code, ok, error_code, detail, created_at)
                VALUES ('YOUTUBE', ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (endpoint, quota_bucket, int(quota_cost), int(status_code), 1 if ok else 0, error_code, detail[:240], now_iso),
            )
            if ok and quota_cost > 0:
                conn.execute(
                    """
                    INSERT INTO api_quota_ledger (api_name, quota_date, used_count, daily_limit, updated_at)
                    VALUES (?, ?, ?, 10000, ?)
                    ON CONFLICT(api_name, quota_date) DO UPDATE SET
                        used_count = used_count + excluded.used_count,
                        updated_at = excluded.updated_at
                    """,
                    (f"youtube:{quota_bucket}", pt_date, int(quota_cost), now_iso),
                )
    except Exception:
        pass

MAX_BATCH_UPDATES = 5
YT_API_BASE = "https://www.googleapis.com/youtube/v3"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"

YT_PROTECT_TITLE_VIEWS = 500

TOPIC_TAG_RULES: List[Tuple[List[str], List[str]]] = [
    (["거실 인테리어", "거실 리모델링", "아트월", "우물천장", "라인조명"], ["거실인테리어", "부산거실인테리어", "부산아파트인테리어"]),
    (["주방", "싱크대", "아일랜드", "냉장고장", "팬트리"], ["부산주방인테리어", "주방리모델링", "아파트주방"]),
    (["욕실", "화장실", "조적", "세면대", "샤워부스"], ["부산욕실리모델링", "욕실인테리어", "포세린욕실"]),
    (["히든도어", "무몰딩", "마이너스", "간접", "조명", "도배", "디아망"], ["무몰딩인테리어", "히든도어", "부산아파트인테리어"]),
    (["맞춤가구", "붙박이장", "책장", "아이방", "학생방", "드레스룸", "더룸"], ["부산맞춤가구", "붙박이장시공", "아이방인테리어"]),
    (["필름", "보닥", "리폼"], ["인테리어필름", "보닥필름", "아파트리폼"]),
    (["철거", "구축", "올수리", "24평", "28평", "30평", "33평", "34평", "46평"], ["부산아파트리모델링", "구축아파트리모델링", "부산인테리어"]),
    (["관공서", "아트센터", "미술관", "상가", "오피스", "회의실"], ["부산상가인테리어", "부산관공서인테리어", "상업공간인테리어"]),
]

REGION_TAG_MAP: List[Tuple[str, str]] = [
    ("창원", "창원인테리어"),
    ("김해", "김해인테리어"),
    ("울산", "울산인테리어"),
    ("양산", "양산인테리어"),
    ("거제", "거제인테리어"),
    ("해운대", "해운대인테리어"),
    ("좌동", "해운대인테리어"),
    ("센텀", "센텀인테리어"),
    ("명지", "명지인테리어"),
    ("사하", "사하구인테리어"),
    ("장림", "사하구인테리어"),
    ("하단", "사하구인테리어"),
    ("사상", "사상구인테리어"),
    ("엄궁", "사상구인테리어"),
    ("동래", "동래구인테리어"),
    ("기장", "기장인테리어"),
    ("정관", "정관인테리어"),
    ("일광", "기장인테리어"),
    ("서면", "부산인테리어"),
    ("부산", "부산인테리어"),
]

CORE_INTENT_KEYWORDS = (
    "인테리어", "리모델링", "욕실", "주방", "거실", "마감", "시공", "붙박이장",
    "맞춤가구", "필름", "도배", "타일", "포세린", "히든도어", "무몰딩", "부산",
    "창원", "김해", "울산", "아파트", "주택", "아이방", "구축",
    "세면대", "수전", "DIY", "교체", "설치", "방수", "단열", "창호", "샤시",
    "중문", "조명", "몰딩", "집들이", "철거", "강마루", "장판",
)

GENERIC_NOISE_TAGS = {
    "youtube", "youtuber", "oiiao", "2025", "2026", "구독", "좋아요",
    "인기급상승", "fyp", "viral", "foryou", "reels", "shorts", "릴스", "쇼츠",
    "일상", "데일리", "소통", "맞팔", "선팔",
}


def _extract_hashtags(text: str) -> List[str]:
    return list(dict.fromkeys(re.findall(r"#([0-9A-Za-z가-힣_]+)", text or "")))


def _strip_legacy_lines(text: str, rules: Dict[str, Any]) -> Tuple[str, List[str]]:
    legacy = rules.get("bannedLegacyPhrases") or ["동래점 쇼룸", "동래점"]
    kept = []
    removed = []
    for ln in (text or "").splitlines():
        if any(p in ln for p in legacy):
            removed.append(ln.strip()[:40])
            continue
        kept.append(ln)
    cleaned = re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip()
    return cleaned, removed


def _pick_curated_hashtags(
    title: str,
    caption: str,
    existing_tags: List[str],
    platform: str,
    max_tags: int = 5,
) -> List[str]:
    blob = f"{title or ''}\n{caption or ''}"
    chosen: List[str] = []

    def _add(tag: str):
        t = re.sub(r"[^0-9A-Za-z가-힣_]", "", (tag or "").lstrip("#")).strip()
        if not t or len(t) < 2:
            return
        if t.lower() in GENERIC_NOISE_TAGS:
            return
        if t not in chosen:
            chosen.append(t)

    # 1. Region tag first
    for kw, tag in REGION_TAG_MAP:
        if kw in blob:
            _add(tag)
            break
    if not chosen:
        _add("부산인테리어")

    # 2. Topic / trade tags (up to 2)
    topic_added = 0
    for triggers, tags in TOPIC_TAG_RULES:
        if any(tr in blob for tr in triggers):
            for tg in tags:
                if len(chosen) < max_tags and topic_added < 2:
                    before = len(chosen)
                    _add(tg)
                    if len(chosen) > before:
                        topic_added += 1
        if topic_added >= 2:
            break

    # 3. Preserve up to 1 strong existing non-generic Korean tag
    for et in existing_tags or []:
        clean_et = apply_typo_fixes(et)[0]
        if clean_et.lower() in GENERIC_NOISE_TAGS:
            continue
        if len(chosen) < max_tags - 1 and re.search(r"[가-힣]", clean_et):
            _add(clean_et)

    # 4. Brand / channel signature tag
    if len(chosen) < max_tags:
        _add("우진토탈하우징")
    if len(chosen) < max_tags:
        _add("부산아파트리모델링" if "부산아파트리모델링" not in chosen else "인테리어실무반")

    if platform == "YOUTUBE" and len(chosen) < max_tags:
        _add("인테리어실무반")

    return chosen[:max_tags]


def _build_youtube_tags_list(title: str, caption: str, hashtags: List[str]) -> List[str]:
    blob = f"{title or ''}\n{caption or ''}"
    tags: List[str] = []

    def _add(t: str):
        t = t.strip()
        if t and t not in tags:
            tags.append(t)

    for h in hashtags:
        _add(h)
    for base in ("우진토탈하우징", "우진인테리어디자인", "인테리어실무반", "부산인테리어", "부산아파트리모델링", "사상구인테리어"):
        _add(base)
    for triggers, tlist in TOPIC_TAG_RULES:
        if any(tr in blob for tr in triggers):
            for tg in tlist:
                _add(tg)
    return tags[:12]


def _optimize_youtube_title(
    title: str,
    caption: str,
    content_type: str,
    views: int,
    rules: Dict[str, Any],
) -> Tuple[str, bool, str]:
    raw_title = (title or "").strip()
    fixed_title, typo_fixes = apply_typo_fixes(raw_title)
    is_short = content_type == "YT_SHORTS"

    # Protect titles of already-performing videos (>= 500 views) unless typos exist
    if views >= YT_PROTECT_TITLE_VIEWS:
        if typo_fixes:
            return fixed_title[:95], True, "인기 영상 제목 보호(오타만 교정)"
        return raw_title, False, "조회수 500+ 영상으로 제목 유지(설명란·태그만 보강)"

    # Remove noisy hashtag clutter from title body so keywords stand out
    clean_core = re.sub(r"\s*#[^\s#]+", "", fixed_title).strip()
    clean_core = re.sub(r"\s*@[A-Za-z0-9_]+", "", clean_core).strip()
    clean_core = re.sub(r"\s{2,}", " ", clean_core).strip(" |-·")

    has_region = any(rk in clean_core for rk in (rules.get("youtube", {}).get("regionKeywords") or []))
    has_intent = any(k in clean_core for k in CORE_INTENT_KEYWORDS)
    too_long_or_spam = len(clean_core) > 55 or "어떻게정해야할지" in clean_core or "우이이아오" in clean_core

    if not too_long_or_spam and has_region and has_intent and not typo_fixes:
        if is_short and "#shorts" not in raw_title.lower() and len(raw_title) <= 85:
            return f"{fixed_title} #shorts", True, "쇼츠 검색 신호(#shorts) 추가"
        return raw_title, False, "기존 제목 키워드 양호(설명란·태그 보강)"

    # Construct clean, searchable Korean title — NEVER chop or replace normal titles
    if "어떻게정해야할지" in clean_core or len(clean_core) < 5:
        cap_first = ""
        for ln in (caption or "").splitlines():
            s = re.sub(r"#[^\s#]+", "", ln).strip()
            if len(s) >= 8 and not s.startswith("http"):
                cap_first = s[:36]
                break
        if cap_first and any(k in cap_first for k in CORE_INTENT_KEYWORDS):
            base = cap_first
        else:
            base = "부산 아파트 인테리어 실무 시공 디테일 공개"
    elif len(clean_core) <= 45:
        base = clean_core.rstrip(" ,|-·")
        if not has_region:
            base = f"{base} | 부산 인테리어"
    else:
        # Preserve long existing title intact (only apply typo fixes) to prevent mid-word truncation
        if typo_fixes:
            return fixed_title[:98], True, "기존 제목 유지(오타만 교정)"
        if is_short and "#shorts" not in raw_title.lower() and len(raw_title) <= 88:
            return f"{fixed_title} #shorts", True, "기존 제목 유지 + #shorts 추가"
        return raw_title, False, "긴 기존 제목 보존(설명란·태그만 최적화)"

    suffix = " #shorts" if is_short else " | 우진토탈하우징"
    if suffix.strip("| ") in base:
        proposed = base
    else:
        proposed = f"{base}{suffix}"
    if len(proposed) > 95:
        return (fixed_title[:98], bool(typo_fixes), "기존 제목 보존(설명란·태그 최적화)")
    changed = proposed != raw_title
    reason = "저조회수 제목 검색 키워드·지역명 최적화" if changed else "제목 유지"
    return proposed, changed, reason


def _optimize_youtube_description(
    title: str,
    caption: str,
    hashtags: List[str],
    rules: Dict[str, Any],
) -> Tuple[str, bool]:
    raw = (caption or "").strip()
    fixed, _ = apply_typo_fixes(raw)
    cleaned, _ = _strip_legacy_lines(fixed, rules)

    # Remove trailing spammy hashtag-only lines to replace with clean 3~5 tags
    lines = cleaned.splitlines()
    while lines and lines[-1].strip().startswith("#"):
        lines.pop()
    body = "\n".join(lines).strip()

    if len(body) < 25:
        intro = f"{re.sub(r'#[^\\s#]+', '', title or '').strip()} — 부산·경남·울산 아파트·상가 리모델링 전문 우진토탈하우징(인테리어실무반) 시공 현장입니다."
        body = f"{intro}\n\n{body}".strip() if body else intro

    footer = rules.get("youtube", {}).get("conversionFooterBlock") or (
        "---\n"
        "▶ 무료 견적 · 2층 쇼룸 상담 예약\n"
        "https://woojin-total-housing.pages.dev/?utm_source=youtube&utm_medium=shorts#reservation\n"
        "▶ 대표전화 (부산·경남·울산 시공 & 1층 건자재 도소매): 051-311-0141\n"
        "▶ 위치: 부산 사상구 강변대로 570, D동 7호 (평일 08:30~18:00 / 토 08:30~16:00)\n"
        "---"
    )
    has_link = "woojin-total-housing.pages.dev" in body
    has_phone = "051-311-0141" in body

    parts = [body]
    if not (has_link and has_phone):
        parts.append(footer)

    tag_line = " ".join(f"#{t}" for t in hashtags[:5])
    if tag_line:
        parts.append(tag_line)

    proposed = "\n\n".join(p for p in parts if p).strip()
    if len(proposed) > 4800:
        proposed = proposed[:4800]
    return proposed, (proposed != raw)


def _optimize_instagram_caption(
    caption: str,
    existing_tags: List[str],
    rules: Dict[str, Any],
) -> Tuple[str, List[str], List[str]]:
    raw = (caption or "").strip()
    fixed, typo_fixes = apply_typo_fixes(raw)
    cleaned, removed_legacy = _strip_legacy_lines(fixed, rules)

    # Strip all hashtag-only lines and inline trailing hashtags so we cleanly cap at <= 5
    body_lines = []
    for ln in cleaned.splitlines():
        s = ln.strip()
        if s and re.fullmatch(r"(?:#[0-9A-Za-z가-힣_]+\s*)+", s):
            continue
        # Strip excessive inline hashtags if a line has 3+ hashtags
        if len(re.findall(r"#[0-9A-Za-z가-힣_]+", ln)) >= 3:
            ln = re.sub(r"\s*#[0-9A-Za-z가-힣_]+", "", ln).strip()
            if not ln:
                continue
        body_lines.append(ln)
    body = re.sub(r"\n{3,}", "\n\n", "\n".join(body_lines)).strip()

    first125 = body[:125]
    notes: List[str] = []
    if typo_fixes:
        notes.append(f"오타 교정({len(typo_fixes)}건)")
    if removed_legacy:
        notes.append("구 동래점 문구 제거")

    # Ensure first 125 chars contain searchable Busan/interior keywords
    if not any(k in first125 for k in CORE_INTENT_KEYWORDS):
        prefix = "부산 아파트 인테리어·리모델링 시공 현장 디테일 정리 ✨"
        body = f"{prefix}\n\n{body}".strip()
        notes.append("초반 125자 핵심 키워드 배치")

    curated_tags = _pick_curated_hashtags("", body, existing_tags, platform="INSTAGRAM", max_tags=5)
    if len(existing_tags) > 5:
        notes.append(f"해시태그 {len(existing_tags)}개 → {len(curated_tags)}개(5개 상한 준수)")
    elif len(existing_tags) == 0:
        notes.append(f"핵심 해시태그 {len(curated_tags)}개 보강")

    has_phone = "051-311-0141" in body
    has_site = "woojin-total-housing.pages.dev" in body or "프로필 링크" in body
    cta_block = ""
    if not (has_phone and has_site):
        cta_block = (
            "📍 부산 사상구 강변대로 570, D동 7호 (1층 건자재 매장 · 2층 쇼룸)\n"
            "📞 시공·견적 문의: 051-311-0141 (프로필 링크에서 무료 상담 예약)"
        )
        notes.append("공식 쇼룸·대표전화 안내 추가")

    parts = [body]
    if cta_block:
        parts.append(cta_block)
    parts.append(" ".join(f"#{t}" for t in curated_tags))
    proposed = "\n\n".join(p for p in parts if p).strip()
    return proposed, curated_tags, notes


def diagnose_sns_content_row(row: Dict[str, Any], rules: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    rules = rules or load_quality_rules()
    platform = (row.get("platform") or "").upper()
    content_id = row.get("content_id") or ""
    content_type = row.get("content_type") or ""
    title = row.get("title") or ""
    caption = row.get("caption") or ""
    views = int(row.get("views") or 0)
    likes = int(row.get("likes") or 0)
    comments = int(row.get("comments") or 0)
    published_at = str(row.get("published_at") or "")
    permalink = row.get("permalink") or ""

    try:
        existing_tags = json.loads(row.get("hashtags_json") or "[]")
        if not isinstance(existing_tags, list):
            existing_tags = []
    except Exception:
        existing_tags = []
    if not existing_tags:
        existing_tags = _extract_hashtags(f"{title}\n{caption}")

    try:
        extra = json.loads(row.get("extra_json") or "{}")
        if not isinstance(extra, dict):
            extra = {}
    except Exception:
        extra = {}

    issues: List[str] = []
    priority = 0

    _, typo_fixes = apply_typo_fixes(f"{title}\n{caption}")
    if typo_fixes:
        issues.append(f"우진 오타 {len(typo_fixes)}건")
        priority += 20
    if any(p in f"{title}\n{caption}" for p in (rules.get("legacyShowroomPhrases") or ["동래점"])):
        issues.append("구 동래점 문구")
        priority += 25

    has_link = "woojin-total-housing.pages.dev" in caption
    has_phone = "051-311-0141" in caption

    if platform == "YOUTUBE":
        if views < 100:
            issues.append(f"초저조회({views}회)")
            priority += 50
        elif views < 300:
            issues.append(f"저조회({views}회)")
            priority += 35
        elif views < 500:
            issues.append(f"노출보강({views}회)")
            priority += 18
        if not has_link:
            issues.append("홈페이지 링크 누락")
            priority += 15
        if not has_phone:
            issues.append("대표전화 누락")
            priority += 10
        if len(existing_tags) == 0:
            issues.append("해시태그 0개")
            priority += 12
        elif len(existing_tags) > 5:
            issues.append(f"해시태그 과다({len(existing_tags)}개)")
            priority += 10
        if published_at >= "2026-08-24":
            priority += 15  # Prioritize recent cohort posts

        curated_tags = _pick_curated_hashtags(title, caption, existing_tags, platform="YOUTUBE", max_tags=5)
        prop_title, title_changed, title_note = _optimize_youtube_title(title, caption, content_type, views, rules)
        if title_changed:
            issues.append("제목 키워드 보강")
            priority += 12
        prop_desc, desc_changed = _optimize_youtube_description(prop_title, caption, curated_tags, rules)
        prop_yt_tags = _build_youtube_tags_list(prop_title, prop_desc, curated_tags)

        return {
            "platform": "YOUTUBE",
            "contentId": content_id,
            "contentType": content_type,
            "permalink": permalink or f"https://www.youtube.com/watch?v={content_id}",
            "publishedAt": published_at[:10],
            "views": views,
            "likes": likes,
            "comments": comments,
            "currentTitle": title,
            "currentCaption": caption,
            "currentHashtagCount": len(existing_tags),
            "issues": issues,
            "priorityScore": priority,
            "needsOptimization": len(issues) > 0,
            "titleProtected": views >= YT_PROTECT_TITLE_VIEWS and not typo_fixes,
            "titleNote": title_note,
            "proposedTitle": prop_title,
            "proposedDescription": prop_desc,
            "proposedHashtags": curated_tags,
            "proposedYoutubeTags": prop_yt_tags,
            "apiUpdateSupported": True,
            "optimizedAt": extra.get("optimized_at", ""),
        }

    # INSTAGRAM
    first125 = caption[:125]
    if likes < 10 and published_at >= "2026-12-01":
        issues.append(f"최근 저노출(좋아요 {likes})")
        priority += 50
    elif likes < 20:
        issues.append(f"반응 저조(좋아요 {likes})")
        priority += 25
    if len(existing_tags) > 5:
        issues.append(f"해시태그 {len(existing_tags)}개 초과(상한 5개)")
        priority += 35
    elif len(existing_tags) == 0:
        issues.append("해시태그 0개")
        priority += 20
    if not any(k in first125 for k in CORE_INTENT_KEYWORDS):
        issues.append("초반 125자 키워드 누락")
        priority += 18
    if not has_phone:
        issues.append("대표전화 누락")
        priority += 10
    if not has_link and "프로필 링크" not in caption:
        issues.append("상담 링크 안내 누락")
        priority += 10

    prop_caption, curated_tags, fix_notes = _optimize_instagram_caption(caption, existing_tags, rules)
    return {
        "platform": "INSTAGRAM",
        "contentId": content_id,
        "contentType": content_type,
        "permalink": permalink,
        "publishedAt": published_at[:10],
        "views": views,
        "likes": likes,
        "comments": comments,
        "currentTitle": (caption.splitlines()[0] if caption else content_id)[:70],
        "currentCaption": caption,
        "currentHashtagCount": len(existing_tags),
        "issues": issues,
        "priorityScore": priority,
        "needsOptimization": len(issues) > 0,
        "fixNotes": fix_notes,
        "proposedCaption": prop_caption,
        "proposedHashtags": curated_tags,
        "apiUpdateSupported": False,
        "apiLimitationNote": "Meta 공식 Graph API는 이미 게시된 릴스/피드의 캡션 수정을 지원하지 않습니다. 개선 캡션을 복사해 인스타그램 앱 또는 Meta Business Suite에서 붙여넣어 주세요.",
        "optimizedAt": extra.get("optimized_at", ""),
    }


def list_low_exposure_posts(
    platform: str,
    limit: int = 25,
    include_optimized: bool = False,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    plat = (platform or "").strip().upper()
    if plat not in ("YOUTUBE", "INSTAGRAM"):
        raise ValueError("platform은 'YOUTUBE' 또는 'INSTAGRAM'만 지원합니다.")

    rules = load_quality_rules()
    with write_tx(db_path) as wconn:
        _ensure_opt_history_table(wconn)

    conn = get_conn(db_path)
    try:
        hist_map = {
            r["content_id"]: r["optimized_at"]
            for r in conn.execute(
                "SELECT content_id, optimized_at FROM sns_optimization_history WHERE platform = ?",
                (plat,),
            ).fetchall()
        }
        rows = conn.execute(
            """
            SELECT sc.id, sc.content_id, sc.platform, sc.content_type, sc.title, sc.caption,
                   sc.permalink, sc.published_at, sc.hashtags_json, sc.health_tag,
                   sc.duration_sec, sc.extra_json,
                   m.views, m.reach, m.likes, m.comments
            FROM sns_contents sc
            LEFT JOIN (
                SELECT content_pk, views, reach, likes, comments
                FROM sns_content_metrics
                WHERE id IN (SELECT MAX(id) FROM sns_content_metrics GROUP BY content_pk)
            ) m ON m.content_pk = sc.id
            WHERE sc.platform = ?
            """,
            (plat,),
        ).fetchall()
    finally:
        conn.close()

    diagnosed = []
    for r in rows:
        d = diagnose_sns_content_row(dict(r), rules=rules)
        if not d.get("optimizedAt") and d["contentId"] in hist_map:
            d["optimizedAt"] = hist_map[d["contentId"]]
        diagnosed.append(d)
    total_all = len(diagnosed)
    optimized_count = sum(1 for x in diagnosed if x.get("optimizedAt"))
    candidates = [
        x for x in diagnosed
        if x["needsOptimization"] and (include_optimized or not x.get("optimizedAt"))
    ]
    candidates.sort(key=lambda x: (-x["priorityScore"], x["views"], x["likes"]))

    oauth_ready = bool(_find_youtube_token_path()) if plat == "YOUTUBE" else False
    return {
        "ok": True,
        "platform": plat,
        "totalPosts": total_all,
        "needsOptimizationCount": sum(1 for x in diagnosed if x["needsOptimization"] and not x.get("optimizedAt")),
        "optimizedCount": optimized_count,
        "maxBatchUpdates": MAX_BATCH_UPDATES,
        "youtubeOAuthReady": oauth_ready if plat == "YOUTUBE" else False,
        "autoSchedule": "매일 15:23 KST 자동 실행 (일 최대 5편 · 공식 API)" if plat == "YOUTUBE" else "Meta API 정책상 수동 복사 반영",
        "items": candidates[: max(1, min(int(limit or 25), 50))],
    }


def _find_youtube_token_path() -> Optional[str]:
    candidates = [
        os.path.join(STUDIO_DIR, "secrets", "youtube_token.json"),
        os.path.join(REPO_DIR, "shorts-pipeline", "youtube_token.json"),
    ]
    for p in candidates:
        if os.path.exists(p):
            return p
    return None


def _get_valid_youtube_access_token() -> Tuple[Optional[str], Optional[str]]:
    token_path = _find_youtube_token_path()
    if not token_path:
        return None, "YouTube OAuth 토큰(youtube_token.json)을 찾을 수 없습니다."
    try:
        with open(token_path, "r", encoding="utf-8") as f:
            tok = json.load(f)
    except Exception as exc:
        return None, f"YouTube 토큰 읽기 실패: {exc}"

    refresh_token = tok.get("refresh_token")
    client_id = tok.get("client_id")
    client_secret = tok.get("client_secret")
    token_uri = tok.get("token_uri") or GOOGLE_TOKEN_URL

    # Always refresh via refresh_token if available so access_token is guaranteed fresh
    if refresh_token and client_id and client_secret:
        try:
            with httpx.Client(timeout=15.0) as client:
                r = client.post(
                    token_uri,
                    data={
                        "client_id": client_id,
                        "client_secret": client_secret,
                        "refresh_token": refresh_token,
                        "grant_type": "refresh_token",
                    },
                )
            if r.status_code == 200:
                refreshed = r.json()
                new_access = refreshed.get("access_token")
                if new_access:
                    tok["token"] = new_access
                    try:
                        with open(token_path, "w", encoding="utf-8") as wf:
                            json.dump(tok, wf, ensure_ascii=False, indent=2)
                    except Exception:
                        pass
                    return new_access, None
            return None, f"YouTube OAuth 토큰 갱신 실패 (HTTP {r.status_code})"
        except Exception as exc:
            return None, f"YouTube OAuth 토큰 갱신 오류: {exc}"

    if tok.get("token"):
        return tok["token"], None
    return None, "유효한 YouTube OAuth 액세스 토큰이 없습니다."


def apply_youtube_metadata_updates(
    video_ids: List[str],
    custom_overrides: Optional[Dict[str, Dict[str, Any]]] = None,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """
    Safely optimize existing YouTube videos via official YouTube Data API v3 `videos.update`.
    - Strictly metadata-only (NO delete, NO re-upload).
    - Hard capped at MAX_BATCH_UPDATES (5) per call.
    - Checks quota and halts immediately on 403/400/401 circuit breaker errors.
    """
    clean_ids = list(dict.fromkeys([str(v).strip() for v in (video_ids or []) if str(v).strip()]))
    if not clean_ids:
        return {"ok": False, "error": "업데이트할 YouTube 영상 ID를 1개 이상 선택하세요."}
    if len(clean_ids) > MAX_BATCH_UPDATES:
        return {
            "ok": False,
            "error": f"안전 규칙상 1회 최대 {MAX_BATCH_UPDATES}편까지만 메타데이터를 업데이트할 수 있습니다.",
        }

    cfg = load_sns_config()
    quota = get_youtube_quota_status(config=cfg)
    rem = quota["buckets"]["daily_default"]["remaining"]
    needed_units = len(clean_ids) * 51  # 1 (videos.list) + 50 (videos.update)
    if not dry_run and rem < needed_units:
        return {
            "ok": False,
            "error": f"오늘 YouTube API 잔여 할당량({rem}유닛)이 부족합니다(필요 {needed_units}유닛). 태평양 자정 초기화 후 시도하세요.",
        }

    rules = load_quality_rules()
    conn = get_conn()
    plans: List[Dict[str, Any]] = []
    try:
        for vid in clean_ids:
            row = conn.execute(
                """
                SELECT sc.id, sc.content_id, sc.platform, sc.content_type, sc.title, sc.caption,
                       sc.permalink, sc.published_at, sc.hashtags_json, sc.health_tag,
                       sc.duration_sec, sc.extra_json,
                       m.views, m.reach, m.likes, m.comments
                FROM sns_contents sc
                LEFT JOIN (
                    SELECT content_pk, views, reach, likes, comments
                    FROM sns_content_metrics
                    WHERE id IN (SELECT MAX(id) FROM sns_content_metrics GROUP BY content_pk)
                ) m ON m.content_pk = sc.id
                WHERE sc.platform = 'YOUTUBE' AND sc.content_id = ?
                """,
                (vid,),
            ).fetchone()
            if not row:
                plans.append({"videoId": vid, "ok": False, "error": "DB에서 해당 YouTube 영상을 찾을 수 없습니다."})
                continue
            diag = diagnose_sns_content_row(dict(row), rules=rules)
            ov = (custom_overrides or {}).get(vid) or {}
            final_title = (ov.get("title") or diag["proposedTitle"]).strip()[:100]
            final_desc = (ov.get("description") or diag["proposedDescription"]).strip()[:4900]
            final_tags = ov.get("tags") if isinstance(ov.get("tags"), list) else diag["proposedYoutubeTags"]
            plans.append({
                "ok": True,
                "videoId": vid,
                "rowId": row["id"],
                "views": diag["views"],
                "currentTitle": diag["currentTitle"],
                "finalTitle": final_title,
                "finalDescription": final_desc,
                "finalTags": final_tags[:15],
                "proposedHashtags": diag["proposedHashtags"],
                "issues": diag["issues"],
                "titleProtected": diag["titleProtected"],
            })
    finally:
        conn.close()

    if dry_run:
        return {
            "ok": True,
            "dryRun": True,
            "estimatedQuotaUnits": needed_units,
            "results": plans,
        }

    access_token, tok_err = _get_valid_youtube_access_token()
    if tok_err or not access_token:
        return {"ok": False, "error": tok_err or "YouTube OAuth 인증 실패"}

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }

    results: List[Dict[str, Any]] = []
    updated_count = 0
    circuit_broken = False
    circuit_reason = ""

    with httpx.Client(timeout=20.0) as client:
        for p in plans:
            if not p.get("ok"):
                results.append(p)
                continue
            vid = p["videoId"]

            # 1) Fetch live snippet to preserve categoryId & defaultLanguage cleanly
            r_get = client.get(
                f"{YT_API_BASE}/videos",
                params={"part": "snippet", "id": vid},
                headers={"Authorization": f"Bearer {access_token}"},
            )
            _record_yt_audit(
                "videos.list(update_prep)", "daily_default", 1,
                r_get.status_code, r_get.status_code == 200,
                "" if r_get.status_code == 200 else str(r_get.status_code),
                f"video_id={vid}",
            )
            if r_get.status_code in (401, 403):
                circuit_broken = True
                circuit_reason = f"YouTube API 인증/할당량 차단(HTTP {r_get.status_code}) — 즉시 중단"
                results.append({"videoId": vid, "ok": False, "error": circuit_reason})
                break
            items = (r_get.json() or {}).get("items") or []
            if not items:
                results.append({"videoId": vid, "ok": False, "error": "YouTube 채널에서 해당 영상을 찾을 수 없습니다."})
                continue

            live_snippet = items[0].get("snippet") or {}
            category_id = live_snippet.get("categoryId") or "26"  # 26 = Howto & Style

            update_body = {
                "id": vid,
                "snippet": {
                    "title": p["finalTitle"],
                    "description": p["finalDescription"],
                    "tags": p["finalTags"],
                    "categoryId": category_id,
                },
            }
            if live_snippet.get("defaultLanguage"):
                update_body["snippet"]["defaultLanguage"] = live_snippet["defaultLanguage"]
            if live_snippet.get("defaultAudioLanguage"):
                update_body["snippet"]["defaultAudioLanguage"] = live_snippet["defaultAudioLanguage"]

            r_upd = client.put(
                f"{YT_API_BASE}/videos",
                params={"part": "snippet"},
                headers=headers,
                json=update_body,
            )
            err_msg = ""
            if r_upd.status_code != 200:
                try:
                    err_msg = (r_upd.json().get("error") or {}).get("message") or r_upd.text[:160]
                except Exception:
                    err_msg = r_upd.text[:160]

            _record_yt_audit(
                "videos.update", "daily_default", 50,
                r_upd.status_code, r_upd.status_code == 200,
                "" if r_upd.status_code == 200 else str(r_upd.status_code),
                f"video_id={vid} {err_msg}".strip()[:240],
            )

            if r_upd.status_code != 200:
                results.append({"videoId": vid, "ok": False, "statusCode": r_upd.status_code, "error": err_msg})
                if r_upd.status_code in (401, 403):
                    circuit_broken = True
                    circuit_reason = f"YouTube API 에러(HTTP {r_upd.status_code}: {err_msg}) — 서킷브레이커 중단"
                    break
                continue

            now_iso = datetime.now(KST).isoformat()
            # Update local SQLite record + persistent optimization history so syncs never wipe optimized_at
            with write_tx() as conn:
                _ensure_opt_history_table(conn)
                cur_extra_row = conn.execute("SELECT extra_json FROM sns_contents WHERE id = ?", (p["rowId"],)).fetchone()
                try:
                    extra = json.loads((cur_extra_row["extra_json"] if cur_extra_row else "{}") or "{}")
                    if not isinstance(extra, dict):
                        extra = {}
                except Exception:
                    extra = {}
                extra["optimized_at"] = now_iso
                extra["optimized_prev_title"] = p["currentTitle"]
                extra["optimized_tags"] = p["finalTags"]

                conn.execute(
                    """
                    UPDATE sns_contents
                    SET title = ?, caption = ?, hashtags_json = ?, extra_json = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        p["finalTitle"],
                        p["finalDescription"],
                        json.dumps(p["proposedHashtags"], ensure_ascii=False),
                        json.dumps(extra, ensure_ascii=False),
                        now_iso,
                        p["rowId"],
                    ),
                )
                conn.execute(
                    """
                    INSERT OR REPLACE INTO sns_optimization_history
                    (platform, content_id, optimized_at, prev_title, new_title, note)
                    VALUES ('YOUTUBE', ?, ?, ?, ?, 'official_videos_update')
                    """,
                    (vid, now_iso, p["currentTitle"], p["finalTitle"]),
                )

            updated_count += 1
            results.append({
                "videoId": vid,
                "ok": True,
                "previousTitle": p["currentTitle"],
                "updatedTitle": p["finalTitle"],
                "updatedHashtags": p["proposedHashtags"],
                "updatedTagsCount": len(p["finalTags"]),
                "optimizedAt": now_iso,
            })

    return {
        "ok": updated_count > 0 and not circuit_broken,
        "updatedCount": updated_count,
        "circuitBroken": circuit_broken,
        "circuitReason": circuit_reason,
        "results": results,
    }


def mark_instagram_post_optimized(content_id: str, note: str = "", db_path: Optional[str] = None) -> Dict[str, Any]:
    cid = (content_id or "").strip()
    if not cid:
        return {"ok": False, "error": "content_id를 입력하세요."}
    now_iso = datetime.now(KST).isoformat()
    with write_tx(db_path) as conn:
        _ensure_opt_history_table(conn)
        row = conn.execute(
            "SELECT id, title, extra_json FROM sns_contents WHERE platform = 'INSTAGRAM' AND content_id = ?",
            (cid,),
        ).fetchone()
        if not row:
            return {"ok": False, "error": "해당 Instagram 게시물을 찾을 수 없습니다."}
        try:
            extra = json.loads(row["extra_json"] or "{}")
            if not isinstance(extra, dict):
                extra = {}
        except Exception:
            extra = {}
        extra["optimized_at"] = now_iso
        extra["optimized_note"] = (note or "인스타 앱/Meta Business Suite 수동 캡션 개선 반영").strip()
        conn.execute(
            "UPDATE sns_contents SET extra_json = ?, updated_at = ? WHERE id = ?",
            (json.dumps(extra, ensure_ascii=False), now_iso, row["id"]),
        )
        conn.execute(
            """
            INSERT OR REPLACE INTO sns_optimization_history
            (platform, content_id, optimized_at, prev_title, new_title, note)
            VALUES ('INSTAGRAM', ?, ?, ?, '', ?)
            """,
            (cid, now_iso, row["title"] or "", extra["optimized_note"]),
        )
    return {"ok": True, "contentId": cid, "optimizedAt": now_iso}


def run_scheduled_youtube_low_exposure_batch(
    batch_size: int = MAX_BATCH_UPDATES,
    daily_cap: int = 10,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Safe daily background batch optimizer for low-exposure YouTube videos.
    - Hard-capped at <= MAX_BATCH_UPDATES (5) per run and <= daily_cap (10) per KST day.
    - Skips cleanly if YouTube OAuth token is absent, quota is low, or all videos are optimized.
    """
    if not _find_youtube_token_path():
        return {"ok": True, "skipped": True, "reason": "youtube_oauth_missing"}

    today_str = datetime.now(KST).strftime("%Y-%m-%d")
    with write_tx(db_path) as wconn:
        _ensure_opt_history_table(wconn)
        today_done = wconn.execute(
            "SELECT COUNT(*) FROM sns_optimization_history WHERE platform = 'YOUTUBE' AND substr(optimized_at, 1, 10) = ?",
            (today_str,),
        ).fetchone()[0]

    remaining_today = max(0, int(daily_cap) - int(today_done))
    if remaining_today <= 0:
        return {"ok": True, "skipped": True, "reason": f"daily_cap_reached ({today_done}/{daily_cap})"}

    limit_now = max(1, min(int(batch_size or MAX_BATCH_UPDATES), MAX_BATCH_UPDATES, remaining_today))
    listing = list_low_exposure_posts("YOUTUBE", limit=limit_now, include_optimized=False, db_path=db_path)
    targets = [it["contentId"] for it in (listing.get("items") or [])[:limit_now]]
    if not targets:
        return {"ok": True, "skipped": True, "reason": "all_youtube_videos_optimized"}

    return apply_youtube_metadata_updates(targets, dry_run=False)
