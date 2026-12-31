"""
Room-by-Room Series Sequential Publisher (v4.7)
- Splits a single Woojin site project into room-specific multi-photo posts
  (거실 / 주방 / 안방 / 작은방 / 드레스룸 / 욕실 / 현관, 2~6 deduplicated photos each).
- Enforces `recovery_1perday` safety rule:
  * Exactly 1 room post per day per channel
  * Non-`:00` jittered daytime KST slots (10:19, 10:27, 10:34, 10:41 ...)
  * Photo enhancement (`enhance_photo=True`) enabled by default via `photo_enhancer.py`
  * Quality gate (`validate_channel_quality`) checked on every room post before enqueueing
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from core.db import get_conn, write_tx
from core.quality_rules import load_quality_rules, validate_channel_quality
from services.launch_wizard import ensure_wizard_tables_and_seed
from services.photo_enhancer import enhance_interior_photo
from services.project_media_resolver import resolve_project_media_by_room

KST = timezone(timedelta(hours=9))
_SAFE_JITTER_MINUTES = (19, 27, 34, 41, 49, 13, 23)


_ROOM_IG_HOOKS: Dict[str, tuple[str, str]] = {
    "거실": (
        "집의 첫인상을 결정하는 거실, 천장 라인과 마감 톤만 정리해도 체감 평수가 달라집니다.",
        "거실 리모델링에서 가장 신경 쓰이는 포인트(조명·아트월·바닥)는 어디인가요? 댓글로 알려주세요.",
    ),
    "주방": (
        "매일 머무는 주방은 예쁜 것보다 동선과 수납이 먼저입니다.",
        "대면형 아일랜드와 실용 수납형 중 어떤 주방 구조를 더 선호하시나요?",
    ),
    "안방": (
        "하루를 마무리하는 안방, 과한 장식 대신 차분한 톤과 수납 균형에 집중했습니다.",
        "안방에 붙박이장·화장대 일체형 설계가 고민이라면 저장해 두고 참고해 보세요.",
    ),
    "작은방": (
        "2~3평 작은방도 가구 배치와 맞춤 수납을 함께 설계하면 여유롭게 쓸 수 있습니다.",
        "아이방이나 서재 수납 동선이 고민이라면 댓글로 평형을 남겨주세요.",
    ),
    "드레스룸": (
        "옷이 많아질수록 빛을 발하는 드레스룸, 동선과 조명까지 한 번에 정리했습니다.",
        "오픈형 시스템장과 도어형 붙박이장 중 어떤 쪽이 편하신가요?",
    ),
    "욕실": (
        "매일 물이 닿는 욕실은 타일 각도와 배수·수납 디테일이 만족도를 좌우합니다.",
        "호텔식 600각 포세린 욕실 준비 중이라면 저장해 두고 미팅 때 참고해 보세요.",
    ),
    "현관": (
        "문을 여는 순간 집의 분위기를 전하는 현관, 중문과 수납·타일 톤을 하나로 맞췄습니다.",
        "현관 중문과 벤치·하부 간접등 중 가장 마음에 드는 디테일을 골라주세요.",
    ),
}


def _extract_region_tag(location: str, title: str) -> str:
    src = f"{location} {title}"
    mapping = [
        ("명지", "#명지인테리어"), ("해운대", "#해운대인테리어"), ("사하구", "#사하구인테리어"),
        ("사상구", "#사상구인테리어"), ("동래구", "#동래구인테리어"), ("부산진구", "#서면인테리어"),
        ("수영구", "#수영구인테리어"), ("기장", "#기장인테리어"), ("김해", "#김해인테리어"),
        ("창원", "#창원인테리어"), ("울산", "#울산인테리어"), ("양산", "#양산인테리어"),
    ]
    for kw, tag in mapping:
        if kw in src:
            return tag
    return "#부산아파트리모델링"


def _build_room_copy(
    *,
    title: str,
    slug: str,
    location: str,
    area: str,
    room: str,
    series_index: int,
    series_total: int,
    photo_alts: List[str],
    channel: str,
) -> str:
    area_txt = f" ({area})" if area else ""
    loc_txt = f"{location} " if location else ""
    alt_lines = "\n".join(f"• {a}" for a in photo_alts[:4] if a)
    detail_block = f"\n{alt_lines}\n" if alt_lines else ""

    site_short = title.split(",")[-1].strip() if "," in title else title
    tag_room = f"#{room}인테리어"
    tag_region = _extract_region_tag(location, title)
    tag_site = f"#{''.join(ch for ch in site_short if ch.isalnum())[:16]}" if site_short else ""

    if channel == "instagram":
        hook, cta_q = _ROOM_IG_HOOKS.get(
            room,
            (
                f"같은 현장이라도 공간마다 디테일이 다릅니다. 이번에는 {room} 마감 포인트를 모았습니다.",
                "저장해 두고 인테리어 미팅 때 참고해 보세요. 궁금한 자재는 댓글로 남겨주세요.",
            ),
        )
        ig_tags = list(dict.fromkeys([t for t in (tag_region, tag_room, tag_site, "#부산인테리어", "#우진토탈하우징") if t]))[:5]
        return (
            f"[{series_index}/{series_total}] {loc_txt}{site_short}{area_txt} — {room} 편\n"
            f"{hook}\n"
            f"{detail_block}\n"
            f"{cta_q}\n\n"
            f"전체 시공 사진과 1분 셀프 견적은 프로필 상단 링크(@woojin_totalhousing)에서 확인하실 수 있습니다.\n\n"
            f"{' '.join(ig_tags)}"
        )

    # Facebook (clickable UTM link allowed)
    fb_tags = list(dict.fromkeys([t for t in (tag_room, tag_region, tag_site, "#부산인테리어", "#우진토탈하우징") if t]))[:5]
    return (
        f"[{series_index}/{series_total}] {loc_txt}{title}{area_txt} — {room} 편\n\n"
        f"같은 현장이라도 공간마다 자재와 디테일이 다릅니다. 이번 게시물은 {room} 시공 컷만 모아 소개해 드립니다.\n"
        f"{detail_block}\n"
        f"▶ 현장 사진·스펙 전체 보기: https://woojin-total-housing.pages.dev/projects/{slug}?utm_source=facebook&utm_medium=post\n"
        f"▶ 1분 셀프 견적 확인: https://woojin-total-housing.pages.dev/estimate?utm_source=facebook&utm_medium=post\n\n"
        f"—\n"
        f"우진토탈하우징 (우진인테리어디자인)\n"
        f"부산광역시 사상구 강변대로 570, D동 7호 (엄궁동, 부산건축자재판매단지)\n"
        f"대표전화: 051-311-0141\n"
        f"영업시간: 평일 08:30 - 18:00 / 토요일 08:30 - 16:00 (일요일 휴무)\n\n"
        f"{' '.join(fb_tags)}"
    )


def schedule_room_series_publish(
    *,
    project_slug_or_title: str,
    channels: Optional[List[str]] = None,
    rooms: Optional[List[str]] = None,
    max_per_room: int = 6,
    min_per_room: int = 2,
    enhance_photo: bool = True,
    add_watermark: bool = False,
    start_date: Optional[str] = None,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """
    Build (and optionally enqueue) a room-by-room sequential publishing series.
    Spaces rooms 1 day apart per channel (`recovery_1perday`) with non-`:00` KST jitter.
    """
    target_channels = [
        c.strip().lower()
        for c in (channels or ["facebook", "instagram"])
        if c.strip().lower() in ("facebook", "instagram")
    ] or ["facebook", "instagram"]

    grouped = resolve_project_media_by_room(
        project_slug_or_title,
        channel=target_channels[0],
        max_per_room=max_per_room,
        min_per_room=min_per_room,
    )
    if not grouped.get("ok"):
        return {"ok": False, "error": "현장을 찾지 못했거나 사용 가능한 사진이 없습니다.", "media": grouped}

    selected_rooms = grouped["rooms"]
    if rooms:
        wanted = {r.strip() for r in rooms if r.strip()}
        selected_rooms = [r for r in selected_rooms if r["room"] in wanted]
    if not selected_rooms:
        return {
            "ok": False,
            "error": f"조건(공간당 최소 {min_per_room}장)을 만족하는 공간 그룹이 없습니다.",
            "availableRooms": [r["label"] for r in grouped["rooms"]],
        }

    # Determine start date in KST
    if start_date:
        try:
            base_date = datetime.strptime(start_date.strip(), "%Y-%m-%d").replace(tzinfo=KST)
        except ValueError:
            base_date = datetime.now(KST) + timedelta(days=1)
    else:
        base_date = datetime.now(KST) + timedelta(days=1)

    rules = load_quality_rules()
    total = len(selected_rooms)
    plan: List[Dict[str, Any]] = []

    for idx, rm in enumerate(selected_rooms):
        series_idx = idx + 1
        room_name = rm["room"]
        jitter_min = _SAFE_JITTER_MINUTES[idx % len(_SAFE_JITTER_MINUTES)]
        sched_dt = (base_date + timedelta(days=idx)).replace(hour=10, minute=jitter_min, second=0, microsecond=0)
        sched_iso = sched_dt.isoformat()

        photo_alts = [p.get("alt", "") for p in rm["photos"]]
        local_paths = list(rm["localImagePaths"])
        enhanced_paths: List[str] = []
        if enhance_photo and not dry_run:
            for lp in local_paths:
                ei = enhance_interior_photo(lp, channel=target_channels[0], add_watermark=add_watermark)
                enhanced_paths.append(ei["enhancedPath"] if (ei.get("ok") and ei.get("enhancedPath")) else lp)
        else:
            enhanced_paths = local_paths

        fb_msg = _build_room_copy(
            title=grouped["matchedTitle"],
            slug=grouped["matchedSlug"],
            location=grouped.get("location", ""),
            area=grouped.get("area", ""),
            room=room_name,
            series_index=series_idx,
            series_total=total,
            photo_alts=photo_alts,
            channel="facebook",
        )
        ig_cap = _build_room_copy(
            title=grouped["matchedTitle"],
            slug=grouped["matchedSlug"],
            location=grouped.get("location", ""),
            area=grouped.get("area", ""),
            room=room_name,
            series_index=series_idx,
            series_total=total,
            photo_alts=photo_alts,
            channel="instagram",
        )

        q_fb = validate_channel_quality("facebook", fb_msg, rules=rules)
        q_ig = validate_channel_quality("instagram", ig_cap, rules=rules)
        quality_ok = bool(q_fb.get("passed") and q_ig.get("passed"))

        plan.append({
            "seriesIndex": series_idx,
            "seriesTotal": total,
            "queueKey": f"{grouped['matchedSlug']}::room::{room_name}",
            "room": room_name,
            "scheduledAtKst": sched_iso,
            "photoCount": len(enhanced_paths),
            "enhancePhoto": bool(enhance_photo),
            "localImagePaths": enhanced_paths,
            "imageUrl": rm["publicImageUrls"][0] if rm["publicImageUrls"] else "",
            "fbMessage": fb_msg,
            "igCaption": ig_cap,
            "qualityPassed": quality_ok,
        })

    enqueued_count = 0
    if not dry_run:
        ensure_wizard_tables_and_seed()
        now_iso = datetime.now(KST).isoformat()
        with write_tx() as conn:
            max_order_row = conn.execute("SELECT COALESCE(MAX(slot_order), 0) FROM sns_publish_queue").fetchone()
            base_order = int(max_order_row[0] or 0)
            for item in plan:
                ig_st = "READY" if "instagram" in target_channels else "SKIPPED"
                fb_st = "READY" if "facebook" in target_channels else "SKIPPED"
                site_label = f"{grouped['matchedTitle']} [{item['seriesIndex']}/{item['seriesTotal']} {item['room']} 편 · {item['scheduledAtKst'][:16].replace('T', ' ')}]"
                conn.execute(
                    """
                    INSERT INTO sns_publish_queue
                    (slot_order, project_slug, site_name, image_url, ig_caption, fb_message, ig_status, fb_status, quality_passed, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(project_slug) DO UPDATE SET
                        site_name = excluded.site_name,
                        image_url = excluded.image_url,
                        ig_caption = excluded.ig_caption,
                        fb_message = excluded.fb_message,
                        quality_passed = excluded.quality_passed,
                        updated_at = excluded.updated_at
                    """,
                    (
                        base_order + item["seriesIndex"],
                        item["queueKey"],
                        site_label,
                        item["imageUrl"],
                        item["igCaption"],
                        item["fbMessage"],
                        ig_st,
                        fb_st,
                        1 if item["qualityPassed"] else 0,
                        now_iso,
                        now_iso,
                    ),
                )
                enqueued_count += 1

    return {
        "ok": True,
        "dryRun": bool(dry_run),
        "matchedSlug": grouped["matchedSlug"],
        "matchedTitle": grouped["matchedTitle"],
        "channels": target_channels,
        "duplicatesRemoved": grouped.get("duplicatesRemoved", 0),
        "totalRooms": len(plan),
        "enqueuedCount": enqueued_count,
        "schedule": plan,
    }
