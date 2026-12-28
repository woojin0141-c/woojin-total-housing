"""
Unit & Isolation Tests for Control Center v4.3.6:
1. Global pytest DB isolation: `core.db.DB_PATH` points to temp DB, never production `data/studio.db`.
2. `InstagramCollector.publish_image_post` official Graph API v26.0 3-step flow
   (/media -> FINISHED poll -> /media_publish -> postId & permalink).
3. `exchange_and_persist_meta_tokens` 3-step permanent Page Token refresher
   (fb_exchange_token -> /me/accounts -> /me verification + .env & SQLite update).
4. `/health` returns unified `v4.3.6` (zero `vv` typo).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

STUDIO_DIR = Path(__file__).resolve().parent.parent
if str(STUDIO_DIR) not in sys.path:
    sys.path.insert(0, str(STUDIO_DIR))

import core.db as core_db
from app import app, APP_VERSION
from collectors.instagram_collector import InstagramCollector
from routers.publish_control_router import exchange_and_persist_meta_tokens


def test_pytest_db_is_isolated_from_production():
    prod_db = (STUDIO_DIR / "data" / "studio.db").resolve()
    active_db = Path(core_db.DB_PATH).resolve()
    assert active_db != prod_db, "pytest MUST NOT write to production data/studio.db!"


def test_instagram_publish_image_post_three_step_flow():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        calls.append((request.method, path))
        if request.method == "POST" and path.endswith("/media"):
            return httpx.Response(200, json={"id": "creation_1001"})
        if request.method == "GET" and path.endswith("/creation_1001"):
            return httpx.Response(200, json={"status_code": "FINISHED"})
        if request.method == "POST" and path.endswith("/media_publish"):
            return httpx.Response(200, json={"id": "ig_post_2002"})
        if request.method == "GET" and path.endswith("/ig_post_2002"):
            return httpx.Response(200, json={"permalink": "https://www.instagram.com/p/ig_post_2002/"})
        return httpx.Response(404, json={"error": "not_found"})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    col = InstagramCollector(
        access_token="fake_token",
        ig_user_id="17841473356926648",
        http_client=client,
        sleep_fn=lambda _: None,
    )
    res = col.publish_image_post(
        image_url="https://woojin-total-housing.pages.dev/images/ig-covers/daedae-lotte-castle-33py-remodeling.jpg",
        caption="부산 사하구 다대롯데캐슬몰운대 33평 리모델링 #부산인테리어",
        poll_timeout_s=5,
        poll_interval_s=0.01,
    )
    assert res["ok"] is True
    assert res["postId"] == "ig_post_2002"
    assert res["creationId"] == "creation_1001"
    assert res["permalink"] == "https://www.instagram.com/p/ig_post_2002/"
    assert len(calls) == 4


def test_meta_permanent_page_token_refresher(tmp_path: Path):
    fake_env = tmp_path / ".env"
    fake_env.write_text("META_APP_ID=12345\nMETA_APP_SECRET=sec999\n", encoding="utf-8")

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/oauth/access_token"):
            return httpx.Response(200, json={"access_token": "long_user_tok_60d", "token_type": "bearer"})
        if path.endswith("/me/accounts"):
            return httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "id": "page_777",
                            "name": "인테리어 실무반",
                            "access_token": "never_expiring_page_tok",
                            "instagram_business_account": {"id": "ig_biz_888"},
                        }
                    ]
                },
            )
        if path.endswith("/me"):
            return httpx.Response(200, json={"id": "page_777", "name": "인테리어 실무반"})
        return httpx.Response(404, json={"error": "unexpected"})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    res = exchange_and_persist_meta_tokens(
        "short_user_tok",
        app_id="12345",
        app_secret="sec999",
        http_client=client,
        env_path=fake_env,
    )
    assert res["ok"] is True
    assert res["verified"] is True
    assert res["pageId"] == "page_777"
    assert res["igBusinessId"] == "ig_biz_888"

    env_txt = fake_env.read_text(encoding="utf-8")
    assert "META_FB_PAGE_ACCESS_TOKEN=never_expiring_page_tok" in env_txt
    assert "META_GRAPH_ACCESS_TOKEN=long_user_tok_60d" in env_txt


def test_health_version_v436_clean():
    assert APP_VERSION == "v4.3.6"
    with TestClient(app) as client:
        r = client.get("/health")
        assert r.status_code == 200
        v = r.json()["version"]
        assert v == "v4.3.6"
        assert not v.startswith("vv")
