import os
import sys

import pytest
from fastapi.testclient import TestClient

STUDIO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if STUDIO_DIR not in sys.path:
    sys.path.insert(0, STUDIO_DIR)

from services.project_media_resolver import (
    ROOM_ORDER,
    classify_room,
    resolve_project_media,
    resolve_project_media_by_room,
)
from services.room_series_publisher import schedule_room_series_publish


def test_classify_room_7_categories():
    assert classify_room("01. 거실 — 우물천장") == "거실"
    assert classify_room("02. 주방 아일랜드") == "주방"
    assert classify_room("01. 안방 붙박이장") == "안방"
    assert classify_room("02. 작은방 — 아이방") == "작은방"
    assert classify_room("04. 드레스룸 시스템장") == "드레스룸"
    assert classify_room("공용 욕실 600각 포세린") == "욕실"
    assert classify_room("현관 3연동 중문") == "현관"


def test_elcru_groups_by_room_and_deduplicates():
    res = resolve_project_media_by_room("myeongji-elcru-blueocean-47py-remodeling", max_per_room=6, min_per_room=1)
    assert res["ok"] is True
    assert res["duplicatesRemoved"] == 0  # All duplicates cleaned from frontmatter
    room_names = [r["room"] for r in res["rooms"]]
    assert "안방" in room_names
    assert "작은방" in room_names
    assert "드레스룸" in room_names
    all_rels = [p["rel_path"] for r in res["rooms"] for p in r["photos"]]
    assert not any(bad in rel for rel in all_rels for bad in ("after-04.webp", "after-07.webp", "after-09.webp"))
    for r in res["rooms"]:
        assert 1 <= r["photoCount"] <= 6
        assert len(r["localImagePaths"]) == r["photoCount"]
        assert all("before" not in p["rel_path"].lower() for p in r["photos"])


def test_resolve_project_media_room_filter():
    res = resolve_project_media("myeongji-elcru-blueocean-47py-remodeling", room="드레스룸", max_photos=6)
    assert res["ok"] is True
    assert len(res["photos"]) >= 1
    assert all(p["room"] == "드레스룸" for p in res["photos"])


def test_room_series_dry_run_spacing_and_quality():
    res = schedule_room_series_publish(
        project_slug_or_title="myeongji-elcru-blueocean-47py-remodeling",
        channels=["facebook", "instagram"],
        min_per_room=2,
        max_per_room=6,
        enhance_photo=True,
        start_date="2026-12-30",
        dry_run=True,
    )
    assert res["ok"] is True
    assert res["dryRun"] is True
    assert res["totalRooms"] >= 2
    assert res["enqueuedCount"] == 0
    dates = [item["scheduledAtKst"][:10] for item in res["schedule"]]
    assert len(dates) == len(set(dates)), "Rooms must be scheduled 1 per day"
    for item in res["schedule"]:
        assert item["enhancePhoto"] is True
        assert item["scheduledAtKst"][14:16] != "00", "Must use non-:00 jitter"
        assert 2 <= item["photoCount"] <= 6
        assert item["qualityPassed"] is True


def test_room_series_api_endpoints():
    import app as studio_app

    os.environ["STUDIO_DISABLE_SCHEDULER"] = "1"
    test_app = studio_app.create_app()
    with TestClient(test_app) as client:
        r1 = client.get("/api/publish/resolve-media-by-room?query=myeongji-elcru-blueocean-47py-remodeling")
        assert r1.status_code == 200
        d1 = r1.json()
        assert d1["ok"] is True
        assert d1["totalRooms"] >= 2

        r2 = client.post(
            "/api/publish/room-series",
            json={
                "project_slug_or_title": "myeongji-elcru-blueocean-47py-remodeling",
                "channels": ["facebook"],
                "min_per_room": 2,
                "max_per_room": 6,
                "enhance_photo": True,
                "dry_run": True,
            },
        )
        assert r2.status_code == 200
        d2 = r2.json()
        assert d2["ok"] is True
        assert d2["dryRun"] is True
        assert d2["totalRooms"] >= 2
