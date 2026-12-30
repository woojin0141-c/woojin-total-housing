from fastapi.testclient import TestClient

from app import app


def test_facebook_status_endpoint_returns_200():
    with TestClient(app) as client:
        res = client.get("/api/sns/fb/status")
        assert res.status_code == 200
        data = res.json()
        assert data["ok"] is True
        assert data["page"]["handle"] == "insilvan.woojin"
        assert "facebook.com/insilvan.woojin" in data["page"]["url"]
        assert data["geoLinks"]["homepageSameAs"] is True


def test_facebook_check_post_quality_gate():
    with TestClient(app) as client:
        res = client.post(
            "/api/sns/fb/check-post",
            json={
                "message": "부산 사상구 실링펜과 펜트리 시공 후기! 051-311-0141 https://woojin-total-housing.pages.dev/estimate #부산인테리어 #우진토탈하우징"
            },
        )
        assert res.status_code == 200
        data = res.json()
        assert data["ok"] is True
        assert data["passed"] is True
        assert "실링팬" in data["cleaned"]
        assert "팬트리" in data["cleaned"]
        assert data["hashtagCount"] == 2


def test_homepage_html_includes_facebook_tab10():
    with TestClient(app) as client:
        res = client.get("/")
        assert res.status_code == 200
        assert 'data-tab="tab10"' in res.text
        assert 'id="tab10"' in res.text
        assert "페이스북 인테리어실무반" in res.text


def test_facebook_recommendations_and_generate_draft():
    with TestClient(app) as client:
        r1 = client.get("/api/sns/fb/recommendations?limit=5")
        assert r1.status_code == 200
        d1 = r1.json()
        assert d1["ok"] is True
        assert d1["count"] >= 2
        assert all("051-311-0141" in item["message"] for item in d1["recommendations"])

        r2 = client.post("/api/sns/fb/generate-draft", json={"theme": "window", "custom_memo": "사상구 32평 구축"})
        assert r2.status_code == 200
        d2 = r2.json()
        assert d2["ok"] is True
        assert d2["quality"]["passed"] is True
        assert "사상구 32평 구축" in d2["message"]
        assert "051-311-0141" in d2["message"]


def test_upload_limits_realtime_endpoint():
    with TestClient(app) as client:
        res = client.get("/api/sns/upload-limits")
        assert res.status_code == 200
        data = res.json()
        assert data["ok"] is True
        assert "nowKst" in data
        assert data["quietHoursWindow"] == "01:00 ~ 07:00 KST"
        platforms = {p["platform"]: p for p in data["platforms"]}
        assert set(platforms.keys()) == {"youtube", "instagram", "facebook", "naver_blog"}
        assert platforms["youtube"]["dailyLimit"] == 1
        assert platforms["instagram"]["dailyLimit"] == 1
        assert platforms["instagram"]["minIntervalHours"] == 6.0
        assert platforms["facebook"]["dailyLimit"] == 1
        assert platforms["facebook"]["minIntervalHours"] == 6.0


def test_channel_cooldown_blocks_overnight_quiet_hours():
    from datetime import datetime
    from services.oneclick_publisher import KST, check_channel_cooldown

    overnight = datetime(2026, 12, 30, 3, 15, tzinfo=KST)
    res_ig = check_channel_cooldown("instagram", now_kst=overnight)
    assert res_ig["ok"] is False
    assert res_ig["reason"] == "QUIET_HOURS_BLOCK"

    res_fb = check_channel_cooldown("facebook", now_kst=overnight)
    assert res_fb["ok"] is False
    assert res_fb["reason"] == "QUIET_HOURS_BLOCK"


def test_blog_recommendations_and_auto_photos():
    with TestClient(app) as client:
        r1 = client.get("/api/sns/blog/recommendations?limit=5")
        assert r1.status_code == 200
        d1 = r1.json()
        assert d1["ok"] is True
        assert d1["count"] >= 1
        assert all(len(item["photos"]) >= 1 for item in d1["recommendations"])

        r2 = client.post("/api/sns/blog/generate-draft", json={"theme": "bath"})
        assert r2.status_code == 200
        d2 = r2.json()
        assert d2["ok"] is True
        assert len(d2["photos"]) >= 1
        assert "051-311-0141" in d2["body"]


def test_control_center_v45_self_check_and_facebook_light():
    with TestClient(app) as client:
        r_home = client.get("/api/center/home-summary")
        assert r_home.status_code == 200
        lights = r_home.json().get("lights") or {}
        assert "facebook" in lights
        assert lights["facebook"]["targetTab"] == "tab10"

        r_sns = client.get("/api/sns/status")
        assert r_sns.status_code == 200
        assert "facebook" in r_sns.json()

        r_sc = client.get("/api/center/self-check")
        assert r_sc.status_code == 200
        sc = r_sc.json()
        assert sc["ok"] is True
        assert sc["version"] == "4.5.0"
        assert len(sc["checks"]) == 5
