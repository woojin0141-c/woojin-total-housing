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
