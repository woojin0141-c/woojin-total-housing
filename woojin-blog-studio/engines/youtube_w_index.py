import json
import statistics
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from collectors.sns_config import KST, load_sns_config
from collectors.youtube_collector import classify_youtube_cohort
from core.db import get_conn
from core.quality_rules import detect_typos, load_quality_rules


def determine_subscriber_tier(subscribers: Optional[int], config: Optional[dict] = None) -> Dict[str, Any]:
    cfg = (config or load_sns_config()).get("youtube", {})
    tiers = cfg.get("subscriber_tiers", {})
    subs = max(0, int(subscribers or 0))
    for name in ("NANO", "MICRO", "MID", "MACRO"):
        t = tiers.get(name)
        if not t:
            continue
        t_min = int(t.get("min", 0))
        t_max = t.get("max")
        if subs >= t_min and (t_max is None or subs <= int(t_max)):
            return {"tier": name, **t}
    return {
        "tier": "NANO",
        "min": 0,
        "max": 999,
        "ctr_baseline_pct": 5.5,
        "vtr_long_baseline_pct": 38.0,
        "vtr_shorts_baseline_pct": 65.0,
        "view_sub_ratio_target": 0.45,
    }


def _grade_from_score(score: float, grades: Dict[str, float]) -> str:
    for g in ("S", "A", "B", "C", "D"):
        if score >= float(grades.get(g, 0)):
            return g
    return "D"


def _median_or_none(values: List[float]) -> Optional[float]:
    clean = [float(v) for v in values if v is not None]
    if not clean:
        return None
    return round(float(statistics.median(clean)), 2)


def _check_woojin_youtube_seo(contents: List[dict], cfg: dict) -> Dict[str, Any]:
    seo_cfg = cfg.get("seo_checks", {})
    q_rules = load_quality_rules()
    nap = q_rules.get("nap") or {}
    domain = seo_cfg.get("homepage_domain", nap.get("homepageDomain", "woojin-total-housing.pages.dev"))
    phone = seo_cfg.get("phone", nap.get("phone", "051-311-0141"))
    legacy_phrases = q_rules.get("legacyShowroomPhrases") or ["동래점 쇼룸", "동래점"]

    if not contents:
        return {
            "score": 0.0,
            "homepageLinkRatioPct": 0.0,
            "phoneRatioPct": 0.0,
            "typoCount": 0,
            "typoHits": [],
        }

    hp_hits = 0
    phone_hits = 0
    typo_hits: List[dict] = []
    for c in contents:
        text = f"{c.get('title') or ''}\n{c.get('caption') or ''}"
        if domain in text:
            hp_hits += 1
        if phone in text:
            phone_hits += 1
        found = [h["wrong"] for h in detect_typos(text, q_rules)]
        for lp in legacy_phrases:
            if lp in text and lp not in found:
                found.append(lp)
        if found:
            typo_hits.append({"contentId": c.get("content_id", ""), "title": c.get("title", ""), "typos": found})

    n = len(contents)
    hp_ratio = hp_hits / n
    phone_ratio = phone_hits / n
    typo_ratio = len(typo_hits) / n

    # 50% homepage link + 30% phone + 20% clean spelling
    raw = (min(1.0, hp_ratio / 0.7) * 50.0) + (min(1.0, phone_ratio / 0.7) * 30.0) + (max(0.0, 1.0 - typo_ratio * 2.0) * 20.0)
    return {
        "score": round(max(0.0, min(100.0, raw)), 1),
        "homepageLinkRatioPct": round(hp_ratio * 100.0, 1),
        "phoneRatioPct": round(phone_ratio * 100.0, 1),
        "typoCount": len(typo_hits),
        "typoHits": typo_hits,
    }


def _tag_youtube_content(c: dict, tier_info: dict, is_public_competitor: bool) -> str:
    views = int(c.get("views") or 0)
    likes = c.get("likes")
    comments = int(c.get("comments") or 0)
    vtr = c.get("avg_view_pct")
    ctr = c.get("ctr_pct")
    ctype = c.get("content_type", "YT_LONG")
    vtr_base = float(tier_info["vtr_shorts_baseline_pct"] if ctype == "YT_SHORTS" else tier_info["vtr_long_baseline_pct"])
    ctr_base = float(tier_info["ctr_baseline_pct"])

    score = 0.0
    if not is_public_competitor and (vtr is not None or ctr is not None):
        vtr_s = min(100.0, (float(vtr) / max(vtr_base, 1.0)) * 80.0) if vtr is not None else 60.0
        ctr_s = min(100.0, (float(ctr) / max(ctr_base, 1.0)) * 80.0) if ctr is not None else 60.0
        eng_rate = (((likes or 0) + comments * 4) / max(views, 1)) * 100.0
        eng_s = min(100.0, (eng_rate / 4.0) * 80.0)
        score = vtr_s * 0.45 + ctr_s * 0.35 + eng_s * 0.20
    else:
        eng_rate = (((likes or 0) + comments * 4) / max(views, 1)) * 100.0
        score = min(100.0, (eng_rate / 3.5) * 70.0 + (30.0 if views >= 300 else (views / 300.0) * 30.0))

    if score >= 72.0:
        return "GREEN"
    if score >= 45.0:
        return "YELLOW"
    return "RED"


def score_youtube_channel(
    contents: List[Dict[str, Any]],
    subscribers: int = 500,
    is_public_competitor: bool = False,
    config: Optional[dict] = None,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """
    Compute W-YT Index v2.0 (0~100):
    - Splits videos into PRE_20260824 vs POST_20260824 cohorts
    - Computes separate median VTR for YT_LONG vs YT_SHORTS
    - Computes Hook Efficiency = engagedViews / views
    - Applies subscriber-tier baselines (NANO/MICRO/MID/MACRO)
    - 5 weighted areas (25/20/25/15/15 = 100 pts) for own channel;
      for public competitor comparison, excludes the 25pt private hook/packaging area
      and normalizes raw 75 pts -> 100 pts!
    """
    cfg = (config or load_sns_config()).get("youtube", {})
    weights = cfg.get(
        "weights",
        {
            "effective_views_activity": 25,
            "high_engagement_inquiry": 20,
            "hook_packaging": 25,
            "publishing_vitality": 15,
            "seo_conversion": 15,
        },
    )
    grades = cfg.get("grades", {"S": 88, "A": 76, "B": 62, "C": 48, "D": 0})
    tier_info = determine_subscriber_tier(subscribers, {"youtube": cfg})
    ref_now = now or datetime.now(KST)

    # Enrich cohort & classify content tags
    enriched: List[Dict[str, Any]] = []
    for raw in contents or []:
        c = dict(raw)
        c["cohort"] = c.get("cohort") if c.get("cohort") in ("PRE_20260824", "POST_20260824") else classify_youtube_cohort(c.get("published_at", ""), {"youtube": cfg})
        c["health_tag"] = _tag_youtube_content(c, tier_info, is_public_competitor)
        enriched.append(c)

    pre_items = [c for c in enriched if c["cohort"] == "PRE_20260824"]
    post_items = [c for c in enriched if c["cohort"] == "POST_20260824"]
    long_items = [c for c in enriched if c.get("content_type") == "YT_LONG"]
    shorts_items = [c for c in enriched if c.get("content_type") == "YT_SHORTS"]

    # Separate median VTR (Long vs Shorts)
    long_median_vtr = _median_or_none([c.get("avg_view_pct") for c in long_items if c.get("avg_view_pct") is not None])
    shorts_median_vtr = _median_or_none([c.get("avg_view_pct") for c in shorts_items if c.get("avg_view_pct") is not None])
    median_ctr = _median_or_none([c.get("ctr_pct") for c in enriched if c.get("ctr_pct") is not None])

    # Hook Efficiency = engagedViews / views
    hook_ratios = []
    for c in enriched:
        v = c.get("views")
        ev = c.get("engaged_views")
        if v and v > 0 and ev is not None:
            hook_ratios.append(min(1.2, float(ev) / float(v)))
    hook_efficiency_pct = round(float(statistics.median(hook_ratios)) * 100.0, 1) if hook_ratios else None

    # Area 1: Effective Views & Activity (25 pts)
    subs_denom = max(int(subscribers or 0), 100)
    views_list = [int(c.get("views") or 0) for c in enriched]
    med_views = float(statistics.median(views_list)) if views_list else 0.0
    vsr = med_views / subs_denom
    vsr_target = float(tier_info.get("view_sub_ratio_target", 0.30))
    vsr_score = min(100.0, (vsr / max(vsr_target, 0.05)) * 80.0) if enriched else 0.0
    if hook_efficiency_pct is not None and not is_public_competitor:
        eff_bonus = min(100.0, (hook_efficiency_pct / 75.0) * 100.0)
        area1_pct = round(vsr_score * 0.65 + eff_bonus * 0.35, 1)
    else:
        area1_pct = round(vsr_score, 1)

    # Area 2: High Engagement & Inquiry Intent (20 pts)
    eng_rates = []
    total_comments = 0
    total_inquiries = 0
    for c in enriched:
        v = max(int(c.get("views") or 0), 1)
        likes = int(c.get("likes") or 0)
        cmts = int(c.get("comments") or 0)
        inqs = int(c.get("inquiry_comment_count") or 0)
        total_comments += cmts
        total_inquiries += inqs
        eng_rates.append(((likes + cmts * 4.0 + inqs * 10.0) / v) * 100.0)
    med_eng_rate = float(statistics.median(eng_rates)) if eng_rates else 0.0
    eng_base_score = min(100.0, (med_eng_rate / 4.5) * 85.0)
    inq_ratio = (total_inquiries / total_comments * 100.0) if total_comments > 0 else 0.0
    inq_bonus = min(20.0, inq_ratio * 0.8)
    area2_pct = round(min(100.0, eng_base_score + inq_bonus), 1) if enriched else 0.0

    # Area 3: Hook & Packaging (25 pts — Private Analytics/Reporting area)
    has_private_metrics = (not is_public_competitor) and (
        median_ctr is not None or long_median_vtr is not None or shorts_median_vtr is not None or hook_efficiency_pct is not None
    )
    if has_private_metrics:
        comps = []
        if median_ctr is not None:
            comps.append(min(100.0, (median_ctr / max(float(tier_info["ctr_baseline_pct"]), 1.0)) * 82.0))
        if long_median_vtr is not None:
            comps.append(min(100.0, (long_median_vtr / max(float(tier_info["vtr_long_baseline_pct"]), 1.0)) * 82.0))
        if shorts_median_vtr is not None:
            comps.append(min(100.0, (shorts_median_vtr / max(float(tier_info["vtr_shorts_baseline_pct"]), 1.0)) * 82.0))
        if hook_efficiency_pct is not None:
            comps.append(min(100.0, (hook_efficiency_pct / 75.0) * 85.0))
        area3_pct: Optional[float] = round(sum(comps) / len(comps), 1) if comps else 0.0
    else:
        area3_pct = None

    # Area 4: Publishing Vitality (15 pts)
    cutoff_90 = (ref_now - timedelta(days=90)).strftime("%Y-%m-%d")
    recent_90 = [c for c in enriched if (c.get("published_at") or "") >= cutoff_90]
    cadence_score = min(100.0, (len(recent_90) / 12.0) * 100.0) if enriched else 0.0
    has_both_formats = bool(long_items and shorts_items)
    mix_bonus = 15.0 if has_both_formats else (5.0 if enriched else 0.0)
    area4_pct = round(min(100.0, cadence_score * 0.85 + mix_bonus), 1)

    # Area 5: SEO & Conversion (15 pts)
    seo_info = _check_woojin_youtube_seo(enriched, cfg)
    area5_pct = seo_info["score"]

    # Weighted totals & 75 -> 100 normalization for public competitor comparison
    w1 = float(weights["effective_views_activity"])
    w2 = float(weights["high_engagement_inquiry"])
    w3 = float(weights["hook_packaging"])
    w4 = float(weights["publishing_vitality"])
    w5 = float(weights["seo_conversion"])

    pts1 = round(area1_pct * w1 / 100.0, 2)
    pts2 = round(area2_pct * w2 / 100.0, 2)
    pts4 = round(area4_pct * w4 / 100.0, 2)
    pts5 = round(area5_pct * w5 / 100.0, 2)

    if is_public_competitor or area3_pct is None:
        pts3 = None
        raw_max = w1 + w2 + w4 + w5  # 75.0
        raw_sum = round(pts1 + pts2 + pts4 + pts5, 2)
        normalized_score = round((raw_sum / raw_max) * 100.0, 1) if raw_max > 0 else 0.0
        scoring_mode = "PUBLIC_COMPETITOR_75_TO_100"
    else:
        pts3 = round(area3_pct * w3 / 100.0, 2)
        raw_max = w1 + w2 + w3 + w4 + w5  # 100.0
        raw_sum = round(pts1 + pts2 + pts3 + pts4 + pts5, 2)
        normalized_score = round(raw_sum, 1)
        scoring_mode = "OWN_FULL_100"

    grade = _grade_from_score(normalized_score, grades)

    def _cohort_summary(items: List[dict]) -> Dict[str, Any]:
        return {
            "count": len(items),
            "medianViews": _median_or_none([x.get("views") for x in items if x.get("views") is not None]),
            "medianVtrLong": _median_or_none([x.get("avg_view_pct") for x in items if x.get("content_type") == "YT_LONG" and x.get("avg_view_pct") is not None]),
            "medianVtrShorts": _median_or_none([x.get("avg_view_pct") for x in items if x.get("content_type") == "YT_SHORTS" and x.get("avg_view_pct") is not None]),
            "medianCtr": _median_or_none([x.get("ctr_pct") for x in items if x.get("ctr_pct") is not None]),
        }

    tag_counts = {
        "GREEN": sum(1 for c in enriched if c["health_tag"] == "GREEN"),
        "YELLOW": sum(1 for c in enriched if c["health_tag"] == "YELLOW"),
        "RED": sum(1 for c in enriched if c["health_tag"] == "RED"),
    }

    return {
        "wYtIndex": normalized_score,
        "grade": grade,
        "scoringMode": scoring_mode,
        "rawScore": raw_sum,
        "rawMaxScore": raw_max,
        "subscriberTier": tier_info["tier"],
        "tierBaselines": tier_info,
        "subScores": {
            "effectiveViewsActivity": {"pct": area1_pct, "points": pts1, "maxPoints": w1},
            "highEngagementInquiry": {"pct": area2_pct, "points": pts2, "maxPoints": w2},
            "hookPackaging": {"pct": area3_pct, "points": pts3, "maxPoints": w3},
            "publishingVitality": {"pct": area4_pct, "points": pts4, "maxPoints": w4},
            "seoConversion": {"pct": area5_pct, "points": pts5, "maxPoints": w5},
        },
        "metrics": {
            "totalVideos": len(enriched),
            "longCount": len(long_items),
            "shortsCount": len(shorts_items),
            "recent90dCount": len(recent_90),
            "medianViews": round(med_views, 1),
            "medianCtrPct": median_ctr,
            "longMedianVtrPct": long_median_vtr,
            "shortsMedianVtrPct": shorts_median_vtr,
            "hookEfficiencyPct": hook_efficiency_pct,
            "inquiryCommentsTotal": total_inquiries,
        },
        "cohorts": {
            "cutoffDate": cfg.get("cohort_cutoff_date", "2026-08-24"),
            "PRE_20260824": _cohort_summary(pre_items),
            "POST_20260824": _cohort_summary(post_items),
        },
        "seoAudit": seo_info,
        "healthTagCounts": tag_counts,
        "contents": enriched,
    }


def compute_youtube_overview_from_db(handle: str = "@인실반", db_path: Optional[str] = None) -> Dict[str, Any]:
    conn = get_conn(db_path)
    try:
        acc = conn.execute(
            "SELECT * FROM sns_accounts WHERE platform='YOUTUBE' AND handle=?",
            (handle,),
        ).fetchone()
        if not acc:
            return {"ok": False, "message": f"YouTube 계정({handle})을 찾을 수 없습니다."}

        snap = conn.execute(
            "SELECT * FROM sns_account_snapshots WHERE account_id=? ORDER BY snapshot_date DESC LIMIT 1",
            (acc["id"],),
        ).fetchone()
        subs = int(snap["followers_count"]) if (snap and snap["followers_count"] is not None) else 0

        rows = conn.execute(
            """
            SELECT c.*, m.views, m.engaged_views, m.likes, m.comments, m.avg_view_pct,
                   m.avg_watch_time_sec, m.ctr_pct, m.follows_gained, m.inquiry_comment_count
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

        snap_rows = conn.execute(
            "SELECT snapshot_date, w_index FROM sns_account_snapshots WHERE account_id=? AND w_index > 0 ORDER BY snapshot_date ASC LIMIT 12",
            (acc["id"],),
        ).fetchall()
        weekly_trend = [
            {"week": str(sr["snapshot_date"])[5:].replace("-", "/"), "score": round(float(sr["w_index"]), 1)}
            for sr in snap_rows
        ]
    finally:
        conn.close()

    # Aggregate stored kiwipiepy inquiry comments from extra_json (excluding own channel's pinned comments)
    own_channel_id = str(acc["external_id"] or "").strip()
    own_names = {
        n.strip().lower()
        for n in (
            acc["handle"] or "",
            str(acc["handle"] or "").lstrip("@"),
            acc["display_name"] or "",
            "@" + str(acc["display_name"] or "").lstrip("@"),
        )
        if n and n.strip()
    }
    all_inquiry_comments: List[Dict[str, Any]] = []
    for c in contents:
        raw_ex = c.get("extra_json") or "{}"
        try:
            ex = json.loads(raw_ex) if isinstance(raw_ex, str) else {}
        except Exception:
            ex = {}
        raw_list = ex.get("inquiry_comments") or []
        viewer_inquiries = [
            cm
            for cm in raw_list
            if not (
                (own_channel_id and str(cm.get("authorChannelId") or "").strip() == own_channel_id)
                or str(cm.get("author") or "").strip().lower() in own_names
                or str(cm.get("author") or "").strip().lstrip("@").lower() in own_names
            )
        ]
        if raw_list and len(viewer_inquiries) != len(raw_list):
            c["inquiry_comment_count"] = len(viewer_inquiries)
        for cm in viewer_inquiries:
            all_inquiry_comments.append(cm)

    scored = score_youtube_channel(
        contents=contents,
        subscribers=subs,
        is_public_competitor=(acc["is_own"] == 0),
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
            "subscribers": subs,
            "latestSnapshotDate": snap["snapshot_date"] if snap else "",
        },
        "weeklyTrend": weekly_trend,
        "inquiryComments": {
            "inquiryCount": len(all_inquiry_comments),
            "matchedComments": all_inquiry_comments,
        },
        **scored,
    }
