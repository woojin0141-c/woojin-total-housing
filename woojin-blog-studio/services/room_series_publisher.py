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
    alt_lines = "\n".join(f"- {a}" for a in photo_alts[:4] if a)
    detail_block = f"\n{alt_lines}\n" if alt_lines else ""

    site_short = title.split(",")[-1].strip() if "," in title else title
    tag_room = f"#{room}인테리어"
    tag_site = f"#{''.join(ch for ch in site_short if ch.isalnum())[:16]}" if site_short else "#우진토탈하우징"

    if channel == "instagram":
        return (
            f"[{series_index}/{series_total}] {loc_txt}{site_short}{area_txt} — {room} 편\n\n"
            f"한 현장을 공간별로 디테일하게 소개해 드립니다.\n"
            f"{detail_block}\n"
            f"자재 실물은 부산 사상구 엄궁동 1층 건자재 매장 · 2층 예약제 쇼룸에서 직접 보실 수 있습니다.\n\n"
            f"문의 · 무료 실측은 프로필 링크에서 1분 셀프 견적을 확인해 주세요.\n\n"
            f"{tag_room} {tag_site} #부산인테리어 #우진토탈하우징 #사상구인테리어"
        )

    # Facebook (clickable UTM link allowed)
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
        f"{tag_room} {tag_site} #부산인테리어 #부산리모델링 #우진토탈하우징"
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
