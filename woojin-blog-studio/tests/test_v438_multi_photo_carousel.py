"""
Unit Tests for Multi-Photo Upload (2~6 photos: IG Carousel & FB Album) + IG No-Raw-URL Rule:
1. `resolve_project_media` returns 2~6 real photos (`local_image_paths`)
2. `InstagramCollector.publish_carousel_post` official 4-step Graph API v26.0 flow
3. `FacebookCollector.publish_multi_local_photos` official `published=false` + `attached_media` flow
4. Instagram caption generator strips unclickable raw `https://` URLs and guides to profile bio link
"""
from __future__ import annotations

import sys
from pathlib import Path

import httpx
from PIL import Image

STUDIO_DIR = Path(__file__).resolve().parent.parent
if str(STUDIO_DIR) not in sys.path:
    sys.path.insert(0, str(STUDIO_DIR))

from collectors.facebook_collector import FacebookCollector
from collectors.instagram_collector import InstagramCollector
from services.ai_writing_studio import generate_channel_draft
from services.project_media_resolver import resolve_project_media


def test_project_media_resolver_returns_2_to_6_photos():
    media = resolve_project_media("daedae-lotte-castle-33py-remodeling", max_photos=6)
    assert media["ok"] is True
    assert 2 <= len(media["local_image_paths"]) <= 6
    assert 2 <= len(media["photos"]) <= 6


def test_instagram_publish_carousel_post_2_to_6_photos():
    child_seq = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        body_str = request.content.decode("utf-8", errors="ignore")
        if request.method == "POST" and path.endswith("/media"):
            if "is_carousel_item=true" in body_str:
                child_seq["n"] += 1
                return httpx.Response(200, json={"id": f"child_{child_seq['n']}"})
            if "media_type=CAROUSEL" in body_str:
                return httpx.Response(200, json={"id": "carousel_9001"})
        if request.method == "GET" and path.endswith("/carousel_9001"):
            return httpx.Response(200, json={"status_code": "FINISHED"})
        if request.method == "POST" and path.endswith("/media_publish"):
            return httpx.Response(200, json={"id": "ig_carousel_post_777"})
        if request.method == "GET" and path.endswith("/ig_carousel_post_777"):
            return httpx.Response(200, json={"permalink": "https://www.instagram.com/p/carousel777/"})
        return httpx.Response(404, json={"error": "unexpected"})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    col = InstagramCollector(
        access_token="fake_tok",
        ig_user_id="17841473356926648",
        http_client=client,
        sleep_fn=lambda _: None,
    )
    urls = [
        "https://woojin-total-housing.pages.dev/images/ig-covers/daedae-lotte-castle-33py-remodeling.jpg",
        "https://woojin-total-housing.pages.dev/images/ig-gallery/daedae-lotte-castle-33py-remodeling/02.jpg",
        "https://woojin-total-housing.pages.dev/images/ig-gallery/daedae-lotte-castle-33py-remodeling/03.jpg",
    ]
    res = col.publish_carousel_post(urls, "다대롯데캐슬 33평 시공 사례", poll_timeout_s=5, poll_interval_s=0.01)
    assert res["ok"] is True
    assert res["photoCount"] == 3
    assert res["postId"] == "ig_carousel_post_777"
    assert res["permalink"] == "https://www.instagram.com/p/carousel777/"


def test_facebook_publish_multi_local_photos_2_to_6(tmp_path: Path):
    files = []
    for i in range(3):
        fp = tmp_path / f"site_{i}.jpg"
        Image.new("RGB", (800, 600), color=(200, 195, 190)).save(fp, format="JPEG")
        files.append(str(fp))

    photo_seq = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if request.method == "GET" and path.endswith("/me/accounts"):
            return httpx.Response(200, json={"data": [{"id": "101171059546245", "name": "인테리어 실무반", "access_token": "ptok"}]})
        if request.method == "POST" and path.endswith("/photos"):
            photo_seq["n"] += 1
            return httpx.Response(200, json={"id": f"fb_photo_{photo_seq['n']}"})
        if request.method == "POST" and path.endswith("/feed"):
            return httpx.Response(200, json={"id": "101171059546245_888999"})
        return httpx.Response(404, json={"error": "unexpected"})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    col = FacebookCollector()
    col.access_token = "fake_tok"
    col.page_id = "101171059546245"
    res = col.publish_multi_local_photos("다대롯데캐슬 33평 3장 시공기", files, http_client=client)
    assert res["ok"] is True
    assert res["photoCount"] == 3
    assert res["postId"] == "101171059546245_888999"


def test_instagram_caption_has_no_unclickable_raw_urls():
    res = generate_channel_draft(
        channel="instagram",
        engine="local_fallback",
        project_slug="daedae-lotte-castle-33py-remodeling",
        topic="다대롯데캐슬몰운대 33평 올수리",
    )
    assert res["ok"] is True
    assert "https://" not in res["body"]
    assert "프로필" in res["body"]
