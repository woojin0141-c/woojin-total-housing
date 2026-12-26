import io
import os
import sys

import openpyxl
from fastapi.testclient import TestClient

STUDIO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if STUDIO_DIR not in sys.path:
    sys.path.insert(0, STUDIO_DIR)

from services.project_sync import (
    build_3channel_roi_matrix,
    clean_site_name,
    export_notebooklm_markdown,
    export_weekly_roi_excel,
    load_homepage_projects,
)
from services.shorts_bridge import preview_shorts_quality_gate


def test_site_name_prefix_normalization():
    assert clean_site_name(".09 화명코오롱하늘채", "149㎡ (45평형)") == "화명코오롱하늘채 45평"
    assert clean_site_name("26.03.09 화명코오롱하늘채", "149㎡ (45평형)") == "화명코오롱하늘채 45평"
    assert clean_site_name("24.06 명륜2차아이파크", "25평형") == "명륜2차아이파크 25평"
    assert clean_site_name("01_해운대좌동SK뷰", "24평형") == "해운대좌동SK뷰 24평"

    # Live 39+ catalog verification
    proj_res = load_homepage_projects()
    by_slug = {p["slug"]: p for p in proj_res["projects"]}
    hwamyeong = by_slug["busan-bukgu-hwamyeong-kolon-45py"]
    assert hwamyeong["siteName"] == "화명코오롱하늘채 45평"
    for p in proj_res["projects"]:
        assert not p["siteName"].startswith("."), f"접두어 잔재 감지: {p['slug']} -> {p['siteName']}"


def test_roi_public_views_primary_and_oauth_pending_display():
    matrix = build_3channel_roi_matrix(demo_mode=False)
    assert matrix["ok"] is True
    assert "totalYoutubeViews" in matrix["summary"]
    assert "youtubeOauthConnected" in matrix["summary"]

    # Simulate OAuth disconnected with real public views to verify Markdown & Excel exports
    sample_matrix = {
        "ok": True,
        "demoMode": False,
        "projectSource": "local_repo",
        "projectCount": 1,
        "summary": {
            "blogWIndex": 78.1,
            "youtubeWYtIndex": 68.3,
            "instagramWIgIndex": 0.0,
            "youtubeOauthConnected": False,
            "mappedBlogCount": 1,
            "mappedYoutubeCount": 1,
            "mappedInstagramCount": 0,
            "totalYoutubeViews": 4376,
            "totalEngagedViews": None,
            "totalIgReach": 0,
            "totalIgSaved": 0,
            "totalIgShares": 0,
            "totalInquiryComments": 2,
        },
        "rows": [
            {
                "slug": "busan-bukgu-hwamyeong-kolon-45py",
                "siteName": "화명코오롱하늘채 45평",
                "title": "화명코오롱하늘채 45평 리모델링",
                "category": "주거 리모델링",
                "location": "부산광역시 북구",
                "area": "149㎡ (45평형)",
                "completedDate": "2026-03",
                "homepageUrl": "https://woojin-total-housing.pages.dev/projects/busan-bukgu-hwamyeong-kolon-45py",
                "channelsCovered": 2,
                "blog": {"logNo": "224000001", "gradeCode": "GREEN", "blogTabRank": "1위", "monthlyViews": 120},
                "youtube": {"videoCount": 3, "views": 4376, "engagedViews": None, "oauthConnected": False, "inquiryComments": 2},
                "instagram": {"mediaCount": 0, "reach": 0, "saved": 0, "shares": 0, "inquiryComments": 0},
                "totalInquiryComments": 2,
            }
        ],
    }

    md = export_notebooklm_markdown(sample_matrix)
    assert "4,376회 / 3편" in md
    assert "OAuth 대기" in md
    assert "유튜브 공개 조회수" in md

    xlsx_bytes = export_weekly_roi_excel(sample_matrix)
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes))
    ws2 = wb["현장별_ROI_매트릭스"]
    headers = [cell.value for cell in ws2[1]]
    row1 = [cell.value for cell in ws2[2]]
    assert "유튜브 공개 조회수" in headers
    assert row1[headers.index("유튜브 공개 조회수")] == 4376
    assert row1[headers.index("유튜브 실질 시청수 (OAuth)")] == "OAuth 대기"


def test_shorts_quality_gate_preview_7_typos_and_conversion_footer():
    res = preview_shorts_quality_gate(
        title="부산 사상구 32평 실링펜과 펜트리장 시공 #shorts",
        description=(
            "힘펠 휴젠트, 깜뽀르떼, 아메리칸스텐다드, LG하우시스, 현대엘엔씨 마감입니다.\n"
            "동래점 쇼룸 방문하세요.\n"
            "#부산인테리어 #사상구 #보닥필름 #무몰딩 #우진토탈하우징 #초과태그6"
        ),
        project_slug="test-slug",
        record_audit=False,
    )
    assert res["ok"] is True
    assert res["passed"] is True
    assert res["remainingTypos"] == []
    assert "실링팬" in res["title"]
    assert "팬트리장" in res["title"]
    for right_word in ("힘펠 휴젠뜨", "깜포르테", "아메리칸스탠다드", "LX하우시스", "현대L&C"):
        assert right_word in res["description"]
    assert "동래점 쇼룸" not in res["description"]
    assert "https://woojin-total-housing.pages.dev/?utm_source=youtube&utm_medium=shorts#reservation" in res["description"]
    assert "051-311-0141" in res["description"]
    assert "평일 08:30~18:00 / 토 08:30~16:00" in res["description"]
    assert len(res["hashtags"]) <= 5
    assert "#shorts" in res["hashtags"]


def test_shorts_studio_router_endpoints_and_ui_integration(monkeypatch):
    import app as studio_app

    monkeypatch.setenv("STUDIO_DISABLE_SCHEDULER", "1")
    test_app = studio_app.create_app()

    with TestClient(test_app) as client:
        # 1. Status
        r_st = client.get("/api/shorts/status")
        assert r_st.status_code == 200
        sd = r_st.json()
        assert sd["ok"] is True
        assert sd["quota"]["videosInsertCap"] == 100
        assert len(sd["catalogs"]["formats"]) == 12
        assert sd["catalogs"]["formats"][0]["benchmarkViews"] >= sd["catalogs"]["formats"][-1]["benchmarkViews"]
        assert len(sd["catalogs"]["emotions"]) == 7
        assert len(sd["catalogs"]["engines"]) == 4

        # 1b. Style 2.8s looping MP4 preview streaming + traversal block
        r_prev = client.get("/api/shorts/style-preview/formatB_3d_hybrid")
        assert r_prev.status_code == 200
        assert r_prev.headers.get("content-type", "").startswith("video/mp4")
        assert len(r_prev.content) > 20000
        r_prev_bad = client.get("/api/shorts/style-preview/not_a_real_style")
        assert r_prev_bad.status_code == 404

        # 2. Projects (39+ with Blog GREEN + 0 YouTube prioritized)
        r_pr = client.get("/api/shorts/projects")
        assert r_pr.status_code == 200
        pd = r_pr.json()
        assert pd["ok"] is True
        assert pd["totalProjects"] >= 39
        first_slug = pd["projects"][0]["slug"]

        # 3. Preview gate
        r_pg = client.post(
            "/api/shorts/preview-gate",
            json={
                "title": "명지 34평 실링펜 욕실 시공",
                "description": "펜트리장과 현대엘엔씨 보닥필름 마감 #부산인테리어 #명지",
                "project_slug": first_slug,
            },
        )
        assert r_pg.status_code == 200
        assert "실링팬" in r_pg.json()["title"]
        assert "051-311-0141" in r_pg.json()["description"]

        # 4. Dry-run Render Job & Poll
        r_rnd = client.post(
            "/api/shorts/render",
            json={
                "project_slug": first_slug,
                "format_id": "insilvan_vlog",
                "voice_id": "gemini:Kore",
                "pace_id": "standard",
                "custom_title": "부산 34평 실링펜 리모델링",
                "custom_description": "테스트 설명",
                "dry_run": True,
            },
        )
        assert r_rnd.status_code == 200
        job_id = r_rnd.json()["job"]["jobId"]
        assert r_rnd.json()["job"]["status"] == "done"

        r_poll = client.get(f"/api/shorts/jobs/{job_id}")
        assert r_poll.status_code == 200
        assert r_poll.json()["job"]["progressPct"] == 100

        # 5. Outputs & safe media traversal block
        r_out = client.get("/api/shorts/outputs")
        assert r_out.status_code == 200
        assert r_out.json()["ok"] is True
        r_bad_media = client.get("/api/shorts/media/nonexistent_traversal/video")
        assert r_bad_media.status_code == 404

        # 6. UI integrates tab9, quick button, and shorts_tab.js safely
        r_html = client.get("/")
        assert r_html.status_code == 200
        html = r_html.text
        assert 'data-tab="tab9"' in html
        assert 'id="tab9"' in html
        assert "quickGoShortsStudio()" in html
        assert "/static/shorts_tab.js" in html

        r_js = client.get("/static/shorts_tab.js")
        assert r_js.status_code == 200
        assert "escapeHtml" in r_js.text
        assert "openShortsStudioForSlug" in r_js.text


def test_safety_state_schema_preservation_and_korean_schtasks_parser(tmp_path):
    from jobs.sns_scheduler import create_sns_scheduler
    from services.shorts_bridge import (
        _load_safety_state,
        _parse_schtasks_list_output,
        _save_safety_state,
    )

    # 1) Safety state round-trip MUST preserve sns_safety_guard.py fields (cross_platform_slugs, account_ready, etc.)
    sp = tmp_path / "sns_safety_state.json"
    orig = {
        "youtube": {
            "status": "active",
            "pt_date": "2026-12-26",
            "pt_videos_insert_count": 2,
            "recent_captions": ["샘플 캡션 1"],
            "recent_hashtag_sets": [["#shorts", "#부산인테리어"]],
            "consecutive_zero_feed_impressions": 1,
        },
        "instagram": {
            "status": "active",
            "account_ready": {"professional_account": True, "two_fa_enabled": True, "manual_warmup_days": 21},
            "recovery_cap_ratio": 0.25,
        },
        "cross_platform_slugs": {"sample-site": {"youtube_utc": "2026-12-26T00:00:00Z"}},
        "audit_log": [],
    }
    sp.write_text(__import__("json").dumps(orig, ensure_ascii=False), encoding="utf-8")
    loaded = _load_safety_state(sp)
    _save_safety_state(loaded, sp)
    reloaded = _load_safety_state(sp)
    assert reloaded["cross_platform_slugs"]["sample-site"]["youtube_utc"] == "2026-12-26T00:00:00Z"
    assert reloaded["instagram"]["account_ready"]["manual_warmup_days"] == 21
    assert reloaded["youtube"]["recent_captions"] == ["샘플 캡션 1"]

    # 2) Korean Windows schtasks /fo LIST output parses cleanly
    sample_ko = (
        "폴더: \\\n"
        "작업 이름:                            \\WoojinDailyShortsAutopilot\n"
        "다음 실행 시간:                       2026-12-27 오전 9:13:00\n"
        "상태:                                 준비\n"
    )
    parsed = _parse_schtasks_list_output(sample_ko)
    assert parsed["installed"] is True
    assert parsed["status"] == "준비"
    assert parsed["enabled"] is True
    assert "9:13" in parsed["nextRunTime"]

    # 3) Weekly SNS snapshot scheduler MUST NOT trigger on exact :00 minute (Safety Rule v2026.12)
    sched = create_sns_scheduler(db_path=str(tmp_path / "t.db"))
    wk = sched.get_job("sns_weekly_channel_snapshot")
    assert wk is not None
    assert "minute='0'" not in str(wk.trigger)
