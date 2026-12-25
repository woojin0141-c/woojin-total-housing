import os
import sys

from fastapi.testclient import TestClient

STUDIO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if STUDIO_DIR not in sys.path:
    sys.path.insert(0, STUDIO_DIR)


def test_launcher_bat_files_present_and_port_8766_single_worker():
    main_bat = os.path.join(STUDIO_DIR, "우진통합관리센터.bat")
    compat_bat = os.path.join(STUDIO_DIR, "start_studio.bat")
    assert os.path.exists(main_bat)
    assert os.path.exists(compat_bat)
    with open(main_bat, "r", encoding="utf-8") as f:
        txt = f.read()
    assert "--port 8766" in txt
    assert "--workers 1" in txt
    assert "http://localhost:8766" in txt
    assert "우진토탈하우징 통합관리센터" in txt


def test_control_center_ui_branding_5_menus_and_quick_bar():
    import app as studio_app

    os.environ["STUDIO_DISABLE_SCHEDULER"] = "1"
    test_app = studio_app.create_app()
    with TestClient(test_app) as client:
        r_idx = client.get("/")
        assert r_idx.status_code == 200
        html = r_idx.text
        assert "<title>우진토탈하우징 통합관리센터</title>" in html
        for menu_id in ("menu-home", "menu-geo", "menu-marketing", "menu-portal", "menu-system"):
            assert f'data-menu="{menu_id}"' in html
            assert f'id="{menu_id}"' in html
        for quick_fn in ("quickGoBlogCheck()", "quickGoInstaCheck()", "quickSyncAll()", "quickWeeklyReport()"):
            assert quick_fn in html
        assert "/static/control_center.js" in html

        r_cc_js = client.get("/static/control_center.js")
        assert r_cc_js.status_code == 200
        assert "escapeHtml" in r_cc_js.text
        assert "safeUrl" in r_cc_js.text

        r_css = client.get("/static/style.css")
        assert r_css.status_code == 200
        assert "font-size: 15px" in r_css.text
        assert "min-height: 40px" in r_css.text


def test_control_center_home_geo_citations_portal_and_system_apis():
    import app as studio_app

    os.environ["STUDIO_DISABLE_SCHEDULER"] = "1"
    test_app = studio_app.create_app()
    with TestClient(test_app) as client:
        # 1. Home summary (5 traffic lights + TOP 3 recommendations)
        r_home = client.get("/api/center/home-summary?probe_live=false")
        assert r_home.status_code == 200
        hd = r_home.json()
        assert hd["ok"] is True
        for k in ("geo", "blog", "youtube", "instagram", "portal"):
            assert k in hd["lights"]
        assert len(hd["recommendations"]) == 3
        assert "49편 보호" in hd["lights"]["blog"]["headline"]

        # 2. GEO status & quality gate logs
        r_geo = client.get("/api/center/geo/status?probe_live=false")
        assert r_geo.status_code == 200
        gd = r_geo.json()
        assert gd["ok"] is True
        assert gd["projectCount"] >= 39
        assert len(gd["endpoints"]) >= 6
        assert isinstance(gd["qualityGateLogs"], list)

        # 3. AI Citations CRUD (10 seeded core queries + create/update/delete)
        r_cit = client.get("/api/center/geo/citations")
        assert r_cit.status_code == 200
        assert r_cit.json()["total"] >= 10

        tmp_q = "__pytest_ai_citation_probe__"
        r_new = client.post(
            "/api/center/geo/citations",
            json={"query_text": tmp_q, "category": "테스트", "perplexity_status": "노출"},
        )
        assert r_new.status_code == 200
        cid = r_new.json()["item"]["id"]

        r_upd = client.patch(
            f"/api/center/geo/citations/{cid}",
            json={"chatgpt_status": "개선필요", "memo": "점검 완료"},
        )
        assert r_upd.status_code == 200
        assert r_upd.json()["item"]["chatgpt_status"] == "개선필요"
        assert r_upd.json()["item"]["memo"] == "점검 완료"

        # Invalid status rejected
        r_bad = client.patch(f"/api/center/geo/citations/{cid}", json={"gemini_status": "INVALID"})
        assert r_bad.status_code == 400

        r_del = client.delete(f"/api/center/geo/citations/{cid}")
        assert r_del.status_code == 200

        # 4. Portal hub health & shortcuts
        r_portal = client.get("/api/center/portal-health?force=false")
        assert r_portal.status_code == 200
        pd = r_portal.json()
        assert pd["ok"] is True
        urls = [s["url"] for s in pd["shortcuts"]]
        assert "https://woojin-contract-portal.a-boss89.workers.dev/staff" in urls
        assert any("/upload/" in u for u in urls)

        # 5. System overview & built-in Staff Quick Guide
        r_sys = client.get("/api/center/system/overview")
        assert r_sys.status_code == 200
        sd = r_sys.json()
        assert sd["ok"] is True
        assert sd["appTitle"] == "우진토탈하우징 통합관리센터"
        assert "naver" in sd["apis"]
        assert "youtube" in sd["apis"]
        assert "meta" in sd["apis"]
        assert "gemini" in sd["apis"]
        assert "49편" in sd["staffGuideMarkdown"]
