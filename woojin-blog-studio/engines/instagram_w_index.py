import json
import math
import re
import statistics
from typing import Any, Dict, List, Optional

from collectors.sns_config import load_sns_config
from core.db import get_conn
from core.quality_rules import detect_typos, load_quality_rules


def _grade_from_score(score: float, grades: Dict[str, float]) -> str:
    for g in ("S", "A", "B", "C", "D"):
        if score >= float(grades.get(g, 0)):
            return g
    return "D"


def evaluate_skip_rate(skip_rate: Optional[float], config: Optional[dict] = None) -> Dict[str, Any]:
    """
    Evaluate Instagram Reels skip rate against 2026 thresholds:
    - <= 45% : EXCELLENT (최상)
    - <= 60% : GOOD (양호)
    - <  65% : CAUTION (주의)
    - >= 65% : WARNING (경고)
    """
    cfg = (config or load_sns_config()).get("instagram", {})
    th = cfg.get("skip_rate_thresholds", {"excellent_max": 45.0, "good_max": 60.0, "warn_min": 65.0})
    ex_max = float(th.get("excellent_max", 45.0))
    good_max = float(th.get("good_max", 60.0))
    warn_min = float(th.get("warn_min", 65.0))

    if skip_rate is None:
        return {"status": "NO_DATA", "label": "미수집", "score": None, "warning": False}

    sr = float(skip_rate)
    if sr <= ex_max:
        # 45% -> 95, 25% -> 100
        score = min(100.0, 95.0 + max(0.0, ex_max - sr) * 0.25)
        return {"status": "EXCELLENT", "label": "최상 (초반 흡입 우수)", "score": round(score, 1), "warning": False}
    if sr <= good_max:
        # 45~60% -> 94..72
        ratio = (sr - ex_max) / max(good_max - ex_max, 1.0)
        score = 94.0 - ratio * 22.0
        return {"status": "GOOD", "label": "양호", "score": round(score, 1), "warning": False}
    if sr < warn_min:
        # 60~65% -> 69..52
        ratio = (sr - good_max) / max(warn_min - good_max, 1.0)
        score = 69.0 - ratio * 17.0
        return {"status": "CAUTION", "label": "주의 (초반 3초 훅 보강 필요)", "score": round(score, 1), "warning": False}
    # >= 65% -> WARNING (45 down to 10)
    score = max(10.0, 45.0 - (sr - warn_min) * 1.5)
    return {"status": "WARNING", "label": "경고 (스킵률 65% 이상 — 오프닝 전면 수정 필요)", "score": round(score, 1), "warning": True}


def compute_content_wer(item: Dict[str, Any], wer_weights: Dict[str, float]) -> Optional[float]:
    """
    Reach-based weighted engagement rate (WER %):
    saved(6x) + shares(8x) + reposts(6x) + comments(3x) + likes(1x).
    Gracefully handles `likes=None` (hidden likes) by re-normalizing so hidden likes aren't treated as 0 engagement.
    """
    denom = item.get("reach") or item.get("views")
    if not denom or float(denom) <= 0:
        return None

    saved = float(item.get("saved") or 0)
    shares = float(item.get("shares") or 0)
    reposts = float(item.get("reposts") or 0)
    comments = float(item.get("comments") or 0)
    likes = item.get("likes")  # None when hidden!

    weighted = (
        saved * float(wer_weights.get("saved", 6.0))
        + shares * float(wer_weights.get("shares", 8.0))
        + reposts * float(wer_weights.get("reposts", 6.0))
        + comments * float(wer_weights.get("comments", 3.0))
    )
    if likes is not None:
        weighted += float(likes) * float(wer_weights.get("likes", 1.0))
    else:
        # Compensate modestly (~12%) when likes are hidden so saved/shares/reposts drive WER fairly
        weighted *= 1.12

    return round((weighted / float(denom)) * 100.0, 2)


def compute_aqs_from_cv(values: List[float]) -> Dict[str, Any]:
    """
    Authenticity Quality Score (AQS, 0~100) via Coefficient of Variation (CV = std / mean).
    - Natural organic growth shows healthy variance (0.20 <= CV <= 1.20 -> 90~100 pts)
    - Unnaturally flat bot-like uniformity (CV < 0.08) or extreme erratic spikes (CV > 2.2) lower AQS.
    """
    clean = [float(v) for v in values if v is not None and float(v) > 0]
    if len(clean) < 3:
        return {"cv": None, "aqsScore": 75.0, "status": "표본 부족 (최소 3개 게시물 필요)"}

    mean = statistics.mean(clean)
    stdev = statistics.pstdev(clean)
    cv = round(stdev / mean, 3) if mean > 0 else 0.0

    if 0.20 <= cv <= 1.20:
        score = 95.0
        status = "정상 자연 분산 (진정성 우수)"
    elif 0.10 <= cv < 0.20:
        score = 80.0
        status = "다소 균일함 (정상 범위)"
    elif cv < 0.10:
        score = 45.0
        status = "비정상적 초균일 패턴 주의 (자동화/인위적 유입 의심)"
    elif 1.20 < cv <= 2.0:
        score = 78.0
        status = "바이럴 편차 존재 (상위 히트작 중심)"
    else:
        score = 60.0
        status = "극단적 조회 편차 (특정 1건 쏠림)"

    return {"cv": cv, "aqsScore": score, "status": status}


def check_instagram_caption(
    caption: str,
    content_type: str = "IG_REELS",
    config: Optional[dict] = None,
) -> Dict[str, Any]:
    """
    Pre-publish Instagram caption, 5-hashtag cap, typo & legacy phrase diagnostic.
    """
    cfg = (config or load_sns_config()).get("instagram", {})
    q_rules = load_quality_rules()
    ig_rules = q_rules.get("instagram") or {}
    max_tags = int(cfg.get("max_hashtags", ig_rules.get("maxHashtags", 5)))
    text = (caption or "").strip()

    hashtags = re.findall(r"#([0-9A-Za-z가-힣_]+)", text)
    unique_tags = list(dict.fromkeys(hashtags))
    tag_count = len(hashtags)
    tag_exceeded = tag_count > max_tags

    warnings: List[Dict[str, str]] = []
    suggestions: List[str] = []
    score = 100.0

    # 1. Hashtag > 5 warning (2026 Instagram cap)
    if tag_exceeded:
        score -= min(30.0, 15.0 + (tag_count - max_tags) * 3.0)
        warnings.append({
            "category": "해시태그 5개 초과",
            "severity": "HIGH",
            "detail": f"현재 해시태그 {tag_count}개 감지 — 2026 인스타 권장 상한({max_tags}개)을 {tag_count - max_tags}개 초과했습니다.",
        })
        suggestions.append(f"핵심 지역+공종 해시태그 {max_tags}개만 남기고 나머지 {tag_count - max_tags}개는 제거하세요.")
    elif tag_count == 0:
        score -= 8.0
        warnings.append({
            "category": "해시태그 누락",
            "severity": "LOW",
            "detail": "검색 노출용 핵심 해시태그가 없습니다 (권장 3~5개).",
        })
        suggestions.append("지역명·공종·자재 기반 해시태그 3~5개를 본문 하단에 배치하세요.")

    # 2. Woojin 7 standard typos (SSOT: config/woojin_quality_rules.json)
    typo_hits = [f"`{h['wrong']}` → `{h['right']}`" for h in detect_typos(text, q_rules)]
    if typo_hits:
        score -= min(30.0, len(typo_hits) * 15.0)
        warnings.append({
            "category": "우진 오타 적발",
            "severity": "HIGH",
            "detail": ", ".join(typo_hits),
        })
        suggestions.append("오타를 표준 자재 표기로 수정하세요: " + ", ".join(typo_hits))

    # 3. Legacy Dongnae showroom phrase
    banned_legacy = q_rules.get("legacyShowroomPhrases") or ["동래점 쇼룸", "동래점"]
    legacy_hits = [p for p in banned_legacy if p in text]
    if legacy_hits:
        score -= 25.0
        warnings.append({
            "category": "구 동래점 쇼룸 문구",
            "severity": "HIGH",
            "detail": f"폐기된 과거 지점 문구 감지: {', '.join(legacy_hits)} (현 사상구 엄궁동 부산건축자재판매단지 1층 매장 · 2층 쇼룸)",
        })
        suggestions.append("구 '동래점 쇼룸' 문구를 삭제하고 사상구 강변대로 570 쇼룸 정보로 교체하세요.")

    # 4. Hook first-line & CTA check
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    first_line = lines[0] if lines else ""
    if len(first_line) > 55:
        score -= 6.0
        suggestions.append(f"첫 줄 훅 문구({len(first_line)}자)를 45자 이내로 압축해 '더 보기' 클릭 전 핵심이 보이게 하세요.")

    has_cta = any(k in text for k in ("프로필", "링크", "DM", "디엠", "댓글", "051-311-0141", "woojin-total-housing.pages.dev", "저장", "공유"))
    if not has_cta and text:
        score -= 8.0
        suggestions.append("저장/공유 유도 또는 프로필 링크·전화(051-311-0141) 상담 CTA를 1줄 추가하세요.")

    if len(text) < 40:
        score -= 10.0
        suggestions.append("캡션에 현장 지역·평형·적용 자재(예: 보닥필름, 디아망, 포세린)를 2~3문장 이상 담아 인스타 SEO 검색에 걸리게 하세요.")

    score = round(max(0.0, min(100.0, score)), 1)
    has_high = any(w["severity"] == "HIGH" for w in warnings)
    if score >= 85.0 and not has_high:
        verdict = "발행 적합 (PASS)"
        verdict_code = "PASS"
    elif score >= 65.0 and not has_high:
        verdict = "소폭 보정 권장 (WARN)"
        verdict_code = "WARN"
    else:
        verdict = "수정 필요 — 5태그/오타/구문구 위반 (FAIL)"
        verdict_code = "FAIL"

    return {
        "ok": True,
        "contentType": content_type,
        "score": score,
        "verdict": verdict,
        "verdictCode": verdict_code,
        "captionLength": len(text),
        "firstLineLength": len(first_line),
        "hashtagCount": tag_count,
        "maxHashtags": max_tags,
        "hashtagExceeded": tag_exceeded,
        "hashtags": hashtags,
        "excessHashtags": hashtags[max_tags:] if tag_exceeded else [],
        "recommendedHashtags": unique_tags[:max_tags],
        "typoHits": typo_hits,
        "legacyHits": legacy_hits,
        "hasCta": has_cta,
        "warnings": warnings,
        "suggestions": suggestions or ["2026 인스타그램 캡션·5태그·오타 기준을 모두 통과했습니다."],
    }


def score_instagram_account(
    contents: List[Dict[str, Any]],
    followers: Optional[int] = None,
    account_insights: Optional[Dict[str, Any]] = None,
    config: Optional[dict] = None,
) -> Dict[str, Any]:
    """
    Compute W-IG Index v2.0 (0~100):
    1) WER (30%): reach-based weighted saved(6x) + shares(8x) + reposts(6x) + comments(3x) + likes(1x, handles None)
    2) Reels Hook & Rewatch (25%): views/reach rewatch factor + reels_skip_rate inverse score (45%/60%/65%)
    3) Non-Follower Reach & AQS (20%): reach/followers (or sample_insufficient if <100) + CV-based AQS
    4) Business Conversion (15%): profile_links_taps, follows_gained, story link_clicks, inquiry comments
    5) 2026 Hygiene & SEO (10%): <=5 hashtags cap, Woojin typo/legacy check, SEO cues
    """
    cfg = (config or load_sns_config()).get("instagram", {})
    weights = cfg.get(
        "weights",
        {
            "wer": 30,
            "reels_hook_rewatch": 25,
            "non_follower_aqs": 20,
            "business_conversion": 15,
            "hygiene_seo_2026": 10,
        },
    )
    wer_w = cfg.get("wer_weights", {"saved": 6.0, "shares": 8.0, "reposts": 6.0, "comments": 3.0, "likes": 1.0})
    grades = cfg.get("grades", {"S": 88, "A": 76, "B": 62, "C": 48, "D": 0})
    max_tags = int(cfg.get("max_hashtags", 5))
    min_followers = int(cfg.get("min_followers_for_insights", 100))

    items = [dict(c) for c in (contents or [])]
    sample_insufficient = followers is not None and int(followers) < min_followers

    # Area 1: WER (30%)
    wer_vals = []
    hidden_likes_count = 0
    for c in items:
        if c.get("likes") is None:
            hidden_likes_count += 1
        w_val = compute_content_wer(c, wer_w)
        c["wer_pct"] = w_val
        if w_val is not None:
            wer_vals.append(w_val)
    med_wer = round(float(statistics.median(wer_vals)), 2) if wer_vals else 0.0
    # 18% weighted WER (e.g. 2% saves + 0.5% shares + 2% likes) => ~90 pts
    area1_pct = round(min(100.0, (med_wer / 20.0) * 100.0), 1) if wer_vals else 0.0

    # Area 2: Reels Hook & Rewatch (25%)
    rewatch_factors = []
    skip_rates = []
    skip_warnings = []
    for c in items:
        reach = c.get("reach")
        views = c.get("views")
        if reach and views and float(reach) > 0:
            rf = round(float(views) / float(reach), 2)
            c["rewatch_factor"] = rf
            rewatch_factors.append(rf)
        else:
            c["rewatch_factor"] = None

        sr = c.get("reels_skip_rate")
        sr_eval = evaluate_skip_rate(sr, {"instagram": cfg})
        c["skip_rate_eval"] = sr_eval
        if sr is not None:
            skip_rates.append(float(sr))
            if sr_eval["warning"]:
                skip_warnings.append({"contentId": c.get("content_id", ""), "skipRate": sr, "label": sr_eval["label"]})

    med_rewatch = round(float(statistics.median(rewatch_factors)), 2) if rewatch_factors else None
    med_skip = round(float(statistics.median(skip_rates)), 1) if skip_rates else None
    med_skip_eval = evaluate_skip_rate(med_skip, {"instagram": cfg})

    hook_parts = []
    if med_rewatch is not None:
        # 1.0x -> 60 pts, 1.5x+ -> 100 pts
        hook_parts.append(min(100.0, max(20.0, (med_rewatch / 1.5) * 100.0)))
    if med_skip_eval["score"] is not None:
        hook_parts.append(float(med_skip_eval["score"]))
    area2_pct = round(sum(hook_parts) / len(hook_parts), 1) if hook_parts else 0.0

    # Area 3: Non-Follower Diffusion & AQS (20%)
    reach_list = [float(c["reach"]) for c in items if c.get("reach") is not None and float(c["reach"]) > 0]
    view_list = [float(c["views"]) for c in items if c.get("views") is not None and float(c["views"]) > 0]
    aqs_info = compute_aqs_from_cv(reach_list if len(reach_list) >= 3 else view_list)

    if sample_insufficient or not followers or int(followers) <= 0:
        non_follower_ratio = None
        area3_pct = round(float(aqs_info["aqsScore"]), 1) if items else 0.0
    else:
        med_reach = float(statistics.median(reach_list)) if reach_list else 0.0
        non_follower_ratio = round(med_reach / float(followers), 2)
        # reach >= 2.0x followers => strong non-follower spread (100 pts)
        spread_score = min(100.0, (non_follower_ratio / 2.0) * 100.0)
        area3_pct = round(spread_score * 0.55 + float(aqs_info["aqsScore"]) * 0.45, 1)

    # Area 4: Business Conversion (15%)
    acct_m = (account_insights or {}).get("metrics") or {}
    taps = sum(int(c.get("profile_links_taps") or 0) for c in items) + int(acct_m.get("profile_links_taps") or 0)
    follows = sum(int(c.get("follows_gained") or 0) for c in items) + int(acct_m.get("follows_and_unfollows") or 0)
    story_clicks = sum(int(c.get("link_clicks") or 0) for c in items)
    inq_comments = sum(int(c.get("inquiry_comment_count") or 0) for c in items)
    total_reach = sum(int(c.get("reach") or 0) for c in items)

    if total_reach > 0:
        conv_actions = taps * 3.0 + follows * 2.0 + story_clicks * 3.0 + inq_comments * 5.0
        conv_rate_pct = (conv_actions / total_reach) * 100.0
        area4_pct = round(min(100.0, (conv_rate_pct / 3.0) * 100.0), 1)
    elif taps + follows + story_clicks + inq_comments > 0:
        area4_pct = round(min(100.0, (taps + follows + story_clicks + inq_comments) * 4.0), 1)
    else:
        area4_pct = 0.0

    # Area 5: 2026 Hygiene & SEO (10%)
    tag_exceeded_items = []
    hygiene_scores = []
    for c in items:
        cap = c.get("caption") or ""
        tags = c.get("hashtags")
        if tags is None:
            raw_hj = c.get("hashtags_json")
            if isinstance(raw_hj, str) and raw_hj:
                try:
                    tags = json.loads(raw_hj)
                except Exception:
                    tags = re.findall(r"#([0-9A-Za-z가-힣_]+)", cap)
            else:
                tags = re.findall(r"#([0-9A-Za-z가-힣_]+)", cap)
        c["hashtag_count"] = len(tags)
        c["hashtag_warning"] = len(tags) > max_tags
        if c["hashtag_warning"]:
            tag_exceeded_items.append({"contentId": c.get("content_id", ""), "hashtagCount": len(tags)})
        cap_check = check_instagram_caption(cap, c.get("content_type", "IG_REELS"), {"instagram": cfg})
        hygiene_scores.append(cap_check["score"])

    area5_pct = round(sum(hygiene_scores) / len(hygiene_scores), 1) if hygiene_scores else 0.0

    # Weighted total
    pts1 = round(area1_pct * float(weights["wer"]) / 100.0, 2)
    pts2 = round(area2_pct * float(weights["reels_hook_rewatch"]) / 100.0, 2)
    pts3 = round(area3_pct * float(weights["non_follower_aqs"]) / 100.0, 2)
    pts4 = round(area4_pct * float(weights["business_conversion"]) / 100.0, 2)
    pts5 = round(area5_pct * float(weights["hygiene_seo_2026"]) / 100.0, 2)
    w_ig_index = round(pts1 + pts2 + pts3 + pts4 + pts5, 1)
    grade = _grade_from_score(w_ig_index, grades)

    # Tag each post GREEN/YELLOW/RED
    for c in items:
        wer_v = c.get("wer_pct") or 0.0
        sr_warn = (c.get("skip_rate_eval") or {}).get("warning", False)
        if wer_v >= 14.0 and not sr_warn and not c.get("hashtag_warning"):
            c["health_tag"] = "GREEN"
        elif sr_warn or (wer_v > 0 and wer_v < 5.0):
            c["health_tag"] = "RED"
        else:
            c["health_tag"] = "YELLOW"

    return {
        "wIgIndex": w_ig_index,
        "grade": grade,
        "apiVersion": cfg.get("graph_api_version", "v26.0"),
        "sampleInsufficient": sample_insufficient,
        "subScores": {
            "wer": {"pct": area1_pct, "points": pts1, "maxPoints": float(weights["wer"])},
            "reelsHookRewatch": {"pct": area2_pct, "points": pts2, "maxPoints": float(weights["reels_hook_rewatch"])},
            "nonFollowerAqs": {"pct": area3_pct, "points": pts3, "maxPoints": float(weights["non_follower_aqs"])},
            "businessConversion": {"pct": area4_pct, "points": pts4, "maxPoints": float(weights["business_conversion"])},
            "hygieneSeo2026": {"pct": area5_pct, "points": pts5, "maxPoints": float(weights["hygiene_seo_2026"])},
        },
        "metrics": {
            "totalMedia": len(items),
            "medianWerPct": med_wer,
            "medianRewatchFactor": med_rewatch,
            "medianSkipRatePct": med_skip,
            "skipRateEvaluation": med_skip_eval,
            "nonFollowerReachRatio": non_follower_ratio,
            "aqs": aqs_info,
            "hiddenLikesMediaCount": hidden_likes_count,
            "hashtagExceededCount": len(tag_exceeded_items),
            "hashtagExceededItems": tag_exceeded_items,
            "skipRateWarnings": skip_warnings,
            "conversionTotals": {
                "profileLinksTaps": taps,
                "followsGained": follows,
                "storyLinkClicks": story_clicks,
                "inquiryComments": inq_comments,
            },
        },
        "healthTagCounts": {
            "GREEN": sum(1 for c in items if c["health_tag"] == "GREEN"),
            "YELLOW": sum(1 for c in items if c["health_tag"] == "YELLOW"),
            "RED": sum(1 for c in items if c["health_tag"] == "RED"),
        },
        "contents": items,
    }


def compute_instagram_overview_from_db(handle: str = "@insil_van", db_path: Optional[str] = None) -> Dict[str, Any]:
    conn = get_conn(db_path)
    try:
        acc = conn.execute(
            "SELECT * FROM sns_accounts WHERE platform='INSTAGRAM' AND handle=?",
            (handle,),
        ).fetchone()
        if not acc:
            return {"ok": False, "message": f"Instagram 계정({handle})을 찾을 수 없습니다."}

        snap = conn.execute(
            "SELECT * FROM sns_account_snapshots WHERE account_id=? ORDER BY snapshot_date DESC LIMIT 1",
            (acc["id"],),
        ).fetchone()
        followers = snap["followers_count"] if snap else None
        raw_acct_insights = {}
        if snap and snap["raw_metrics_json"]:
            try:
                raw_acct_insights = json.loads(snap["raw_metrics_json"])
            except Exception:
                raw_acct_insights = {}

        rows = conn.execute(
            """
            SELECT c.*, m.views, m.reach, m.likes, m.comments, m.saved, m.shares, m.reposts,
                   m.avg_watch_time_sec, m.video_view_total_time_sec, m.reels_skip_rate,
                   m.profile_links_taps, m.follows_gained, m.link_clicks, m.inquiry_comment_count
            FROM sns_contents c
            LEFT JOIN sns_content_metrics m ON m.id = (
                SELECT id FROM sns_content_metrics WHERE content_pk = c.id ORDER BY captured_at DESC, id DESC LIMIT 1
            )
            WHERE c.account_id = ?
            ORDER BY c.published_at DESC, c.id DESC
            """,
            (acc["id"],),
        ).fetchall()
        contents = [dict(r) for r in rows]
    finally:
        conn.close()

    scored = score_instagram_account(
        contents=contents,
        followers=followers,
        account_insights=raw_acct_insights,
    )
    return {
        "ok": True,
        "account": {
            "id": acc["id"],
            "handle": acc["handle"],
            "displayName": acc["display_name"],
            "externalId": acc["external_id"],
            "isOwn": bool(acc["is_own"]),
            "tokenStatus": acc["token_status"],
            "tokenExpiresAt": acc["token_expires_at"],
            "followers": followers,
            "latestSnapshotDate": snap["snapshot_date"] if snap else "",
        },
        **scored,
    }
