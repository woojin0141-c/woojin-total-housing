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

        # 3. AI Citations CRUD (30 seeded Share of Model queries + Meta Muse / Pickle / homonym_risk)
        r_cit = client.get("/api/center/geo/citations")
        assert r_cit.status_code == 200
        cit_data = r_cit.json()
        assert cit_data["total"] >= 30
        assert "summary" in cit_data and "shareOfModelPct" in cit_data["summary"]

        tmp_q = "__pytest_ai_citation_probe__"
        r_new = client.post(
            "/api/center/geo/citations",
            json={
                "query_text": tmp_q,
                "category": "테스트",
                "perplexity_status": "노출",
                "meta_muse_status": "노출",
                "pickle_status": "미확인",
                "homonym_risk": 1,
                "trial_hits": 3,
                "trial_total": 5,
            },
        )
        assert r_new.status_code == 200
        cid = r_new.json()["item"]["id"]
        assert r_new.json()["item"]["meta_muse_status"] == "노출"
        assert r_new.json()["item"]["homonym_risk"] == 1

        r_upd = client.patch(
            f"/api/center/geo/citations/{cid}",
            json={"chatgpt_status": "개선필요", "pickle_status": "노출", "homonym_risk": 0, "memo": "점검 완료"},
        )
        assert r_upd.status_code == 200
        assert r_upd.json()["item"]["chatgpt_status"] == "개선필요"
        assert r_upd.json()["item"]["pickle_status"] == "노출"
        assert r_upd.json()["item"]["homonym_risk"] == 0
        assert r_upd.json()["item"]["memo"] == "점검 완료"

        # Invalid status rejected
        r_bad = client.patch(f"/api/center/geo/citations/{cid}", json={"gemini_status": "INVALID"})
        assert r_bad.status_code == 400

        r_del = client.delete(f"/api/center/geo/citations/{cid}")
        assert r_del.status_code == 200

        # 3-2. Bing Webmaster Tools AI Performance CSV parser
        r_bing = client.post(
            "/api/center/geo/bing-ai-csv",
            json={
                "csv_text": "Grounding Query,Citations,Citation Share\n부산 보닥필름 컷팅,12,45.0%\n부산 에코델타시티 입주 인테리어,0,0%\n"
            },
        )
        assert r_bing.status_code == 200
        bd = r_bing.json()
        assert bd["totalParsed"] == 2
        assert bd["opportunityQueries"][0]["query"] == "부산 에코델타시티 입주 인테리어"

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


def test_home_summary_recommendations_have_sequential_priorities():
    import app as studio_app

    os.environ["STUDIO_DISABLE_SCHEDULER"] = "1"
    test_app = studio_app.create_app()
    with TestClient(test_app) as client:
        r = client.get("/api/center/home-summary?probe_live=false")
        assert r.status_code == 200
        recs = r.json()["recommendations"]
        assert len(recs) == 3
        assert [rec["priority"] for rec in recs] == [1, 2, 3]


def test_youtube_overview_excludes_own_channel_pinned_comments_from_inquiries(tmp_path):
    import json
    from core.db import get_conn, init_schema, write_tx
    from engines.youtube_w_index import compute_youtube_overview_from_db

    db_file = str(tmp_path / "yt_own_filter.db")
    conn = get_conn(db_file)
    init_schema(conn)
    conn.close()

    with write_tx(db_file) as conn:
        row = conn.execute(
            "SELECT id FROM sns_accounts WHERE platform='YOUTUBE' AND handle='@인실반'"
        ).fetchone()
        assert row is not None
        acc_id = row["id"]
        conn.execute(
            "UPDATE sns_accounts SET external_id='UC_OWN_TEST', display_name='인테리어실무반' WHERE id=?",
            (acc_id,),
        )
        extra = json.dumps({
            "inquiry_comments": [
                {"id": "c_own", "author": "@인실반", "text": "시공 디테일 댓글로 남겨주세요!", "matchedKeywords": ["시공"], "confidence": "HIGH", "videoId": "v1"},
                {"id": "c_viewer", "author": "@부산고객", "text": "32평 올수리 견적 문의드립니다", "matchedKeywords": ["견적", "문의"], "confidence": "HIGH", "videoId": "v1"},
            ]
        }, ensure_ascii=False)
        cur2 = conn.execute(
            """
            INSERT INTO sns_contents (account_id, platform, content_id, content_type, title, caption, published_at, cohort, extra_json, updated_at)
            VALUES (?, 'YOUTUBE', 'v1', 'YT_SHORTS', '테스트 쇼츠', '설명', '2026-12-25', 'POST_20260824', ?, '2026-12-26T00:00:00+09:00')
            """,
            (acc_id, extra),
        )
        cpk = cur2.lastrowid
        conn.execute(
            """
            INSERT INTO sns_content_metrics (content_pk, captured_at, views, likes, comments, inquiry_comment_count)
            VALUES (?, '2026-12-26T00:00:00+09:00', 500, 20, 2, 2)
            """,
            (cpk,),
        )

    ov = compute_youtube_overview_from_db("@인실반", db_path=db_file)
    assert ov["ok"] is True
    assert ov["inquiryComments"]["inquiryCount"] == 1
    assert [m["author"] for m in ov["inquiryComments"]["matchedComments"]] == ["@부산고객"]
    assert ov["metrics"]["inquiryCommentsTotal"] == 1
