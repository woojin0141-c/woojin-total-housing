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
    # Shorts: no unclickable long Shorts UTM; guide to clickable [▶ 관련 동영상] & profile link
    assert "utm_medium=shorts#reservation" not in res["description"]
    assert "[▶ 관련 동영상]" in res["description"]
    assert "051-311-0141" in res["description"]
    assert "평일 08:30~18:00 / 토 08:30~16:00" in res["description"]
    assert len(res["hashtags"]) <= 5
    assert "#shorts" in res["hashtags"]

    # Longform: clickable /estimate?utm_source=youtube&utm_medium=longform guaranteed
    res_lf = preview_shorts_quality_gate(
        title="부산 사하구 28평 구축 올리모델링 실제 견적 공개",
        description="현대L&C 1등급 창호와 현대리바트 주방 시공 사례입니다.\n#우진토탈하우징 #부산인테리어",
        project_slug="jangrim-28py",
        record_audit=False,
        is_longform=True,
    )
    assert "https://woojin-total-housing.pages.dev/estimate?utm_source=youtube&utm_medium=longform" in res_lf["description"]
    assert "#shorts" not in res_lf["hashtags"]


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
        assert len(sd["catalogs"]["formats"]) == 17
        assert sd["catalogs"]["formats"][0]["id"] == "blender3d_real_100x"
        assert sd["catalogs"]["formats"][0]["defaultPace"] == "standard"
        assert sd["catalogs"]["formats"][0]["previewUrl"] == "/api/shorts/style-preview/blender3d_real_100x"
        assert sd["catalogs"]["formats"][0]["benchmarkViews"] >= sd["catalogs"]["formats"][-1]["benchmarkViews"]
        assert len(sd["catalogs"]["emotions"]) == 7
        assert len(sd["catalogs"]["engines"]) == 4

        # 1b. Style 2.7s/2.8s looping MP4 preview streaming + traversal block
        r_prev = client.get("/api/shorts/style-preview/formatB_3d_hybrid")
        assert r_prev.status_code == 200
        assert r_prev.headers.get("content-type", "").startswith("video/mp4")
        assert len(r_prev.content) > 20000
        r_prev_b3d = client.get("/api/shorts/style-preview/blender3d_real_100x")
        assert r_prev_b3d.status_code == 200
        assert r_prev_b3d.headers.get("content-type", "").startswith("video/mp4")
        assert len(r_prev_b3d.content) > 20000
        r_prev_bad = client.get("/api/shorts/style-preview/not_a_real_style")
        assert r_prev_bad.status_code == 404

        # 1c. Verify blender3d_real_100x routes directly to run_blender3d_omni_hybrid.py (dry_run, review-first!)
        r_b3d = client.post(
            "/api/shorts/render",
            json={
                "format_id": "blender3d_real_100x",
                "project_slug": "busan-bukgu-hwamyeong-kolon-45py",
                "voice_id": "gemini:Charon",
                "pace_id": "standard",
                "dry_run": True,
            },
        )
        assert r_b3d.status_code == 200
        b3d_job = r_b3d.json()["job"]
        assert "run_blender3d_omni_hybrid.py" in b3d_job["command"]
        assert "--auto-upload" not in b3d_job["command"]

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


def test_3way_platform_classification_ssot_and_autopilot_balanced_slots(monkeypatch):
    import importlib.util
    import random
    import app as studio_app
    from services.shorts_bridge import SHORTS_FORMATS

    # 1) Verify all 17 formats have exact 3-way platformFit (instagram=3, youtube=6, both=8)
    valid_fits = {"instagram", "youtube", "both"}
    counts = {"instagram": 0, "youtube": 0, "both": 0}
    bridge_map = {}
    for f in SHORTS_FORMATS:
        pf = f.get("platformFit")
        assert pf in valid_fits, f"invalid platformFit on {f['id']}: {pf}"
        assert f.get("platformLabel")
        assert f.get("platformReason")
        assert f["igOk"] is (pf in ("instagram", "both"))
        counts[pf] += 1
        bridge_map[f["id"]] = pf
    assert counts == {"instagram": 3, "youtube": 6, "both": 8}

    # 2) Verify zero drift with shorts-pipeline/daily_shorts_autopilot.py & shorts_studio_app.py
    repo_root = os.path.dirname(STUDIO_DIR)
    sp_dir = os.path.join(repo_root, "shorts-pipeline")
    if sp_dir not in sys.path:
        sys.path.insert(0, sp_dir)

    spec_studio = importlib.util.spec_from_file_location(
        "shorts_studio_app_test", os.path.join(sp_dir, "shorts_studio_app.py")
    )
    mod_studio = importlib.util.module_from_spec(spec_studio)
    spec_studio.loader.exec_module(mod_studio)
    studio_map = {f["id"]: f["platform_fit"] for f in mod_studio.FORMATS_CATALOG}
    assert studio_map == bridge_map

    # Parse FORMAT_PLATFORM_FIT & pick_studio_random_slots directly from daily_shorts_autopilot.py source
    # (lightweight check that works even in woojin-blog-studio .venv without PIL/google-genai extras)
    ap_src = open(os.path.join(sp_dir, "daily_shorts_autopilot.py"), "r", encoding="utf-8").read()
    assert "--platform-target" in ap_src
    assert 'FORMAT_PLATFORM_FIT' in ap_src
    for fid, pf in bridge_map.items():
        assert f'"{fid}": "{pf}"' in ap_src, f"daily_shorts_autopilot.py drift for {fid}"

    # Execute isolated helper functions from daily_shorts_autopilot.py to verify slot selection logic
    import ast
    tree = ast.parse(ap_src)
    ns: dict = {"random": random, "Any": object}
    wanted_assigns = {
        "VOICE_FORMATS", "VISUAL_FORMATS", "SPECIAL_3D_FORMATS",
        "STUDIO_RANDOM_FORMATS", "ALL_AUTOPILOT_FORMATS",
        "STUDIO_FORMAT_DEFAULTS", "FORMAT_PLATFORM_FIT",
        "PLATFORM_FIT_LABELS", "INSTAGRAM_ALLOWED_FORMATS",
    }
    wanted_funcs = {"get_format_platform_fit", "channel_targets_label", "pick_studio_random_slots"}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            targets = [t.id for t in node.targets if isinstance(t, ast.Name)]
            if any(t in wanted_assigns for t in targets):
                exec(compile(ast.Module([node], []), "ap_snip", "exec"), ns)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.target.id in wanted_assigns:
            exec(compile(ast.Module([node], []), "ap_snip", "exec"), ns)
        elif isinstance(node, ast.FunctionDef) and node.name in wanted_funcs:
            exec(compile(ast.Module([node], []), "ap_snip", "exec"), ns)

    pick_fn = ns["pick_studio_random_slots"]
    for seed in range(12):
        slots = pick_fn(count=3, produced=[], platform_target="balanced", rng=random.Random(seed))
        assert len(slots) == 3
        assert len({s["format"] for s in slots}) == 3
        assert {s["platform_fit"] for s in slots} == {"instagram", "youtube", "both"}

    ig_slots = pick_fn(count=3, produced=[], platform_target="instagram", rng=random.Random(7))
    assert len(ig_slots) == 3
    assert all(s["platform_fit"] in ("instagram", "both") for s in ig_slots)

    yt_slots = pick_fn(count=3, produced=[], platform_target="youtube", rng=random.Random(7))
    assert len(yt_slots) == 3
    assert all(s["platform_fit"] in ("youtube", "both") for s in yt_slots)

    # 3) Verify FastAPI /api/shorts/status, /api/shorts/render platform_target, and UI assets
    monkeypatch.setenv("STUDIO_DISABLE_SCHEDULER", "1")
    test_app = studio_app.create_app()
    with TestClient(test_app) as client:
        st = client.get("/api/shorts/status").json()
        ps = st["catalogs"]["platformSummary"]
        assert ps["all"] == 17
        assert ps["instagram"] == 3
        assert ps["youtube"] == 6
        assert ps["both"] == 8

        r_ok = client.post(
            "/api/shorts/render",
            json={"mode": "random_pack", "count": 3, "platform_target": "balanced", "dry_run": True},
        )
        assert r_ok.status_code == 200
        assert "--platform-target balanced" in r_ok.json()["job"]["command"]
        assert r_ok.json()["job"]["platformTarget"] == "balanced"

        r_ig = client.post(
            "/api/shorts/render",
            json={"mode": "random_pack", "count": 3, "platform_target": "instagram", "dry_run": True},
        )
        assert r_ig.status_code == 200
        assert "--platform-target instagram" in r_ig.json()["job"]["command"]

        r_bad = client.post(
            "/api/shorts/render",
            json={"mode": "random_pack", "count": 3, "platform_target": "tiktok", "dry_run": True},
        )
        assert r_bad.status_code == 400

        html = client.get("/").text
        for fid in ("btnShortsPfAll", "btnShortsPfIg", "btnShortsPfYt", "btnShortsPfBoth", "shortsAutopilotPlatformTarget"):
            assert fid in html
        css = client.get("/static/style.css").text
        for cls in (".badge-IG", ".badge-YT", ".badge-BOTH"):
            assert cls in css
        js = client.get("/static/shorts_tab.js").text
        assert "setShortsPlatformFilter" in js
        assert "platform_target" in js


def test_views_ranked_3pack_and_viewer_reaction_feedback_loop(tmp_path, monkeypatch):
    import json
    import app as studio_app
    from core.db import get_conn, init_schema, write_tx
    from jobs.sns_scheduler import create_sns_scheduler
    from services.shorts_bridge import sync_viewer_reactions_and_reflect

    # 1) Verify scheduler registers all 3 new non-:00 Shorts autopilot & viewer-reaction jobs
    test_db = str(tmp_path / "reactions_test.db")
    conn = get_conn(test_db)
    init_schema(conn)
    conn.close()

    sched = create_sns_scheduler(db_path=test_db)
    for jid in ("shorts_viewer_reaction_sync", "shorts_upload_queue_processor", "shorts_daily_views_autopilot"):
        job = sched.get_job(jid)
        assert job is not None, f"Missing scheduler job: {jid}"
        assert "minute='0'" not in str(job.trigger), f"Exact :00 trigger forbidden by Rule #1 on {jid}"

    # 2) Seed SQLite sns_contents + sns_content_metrics and produced_history.json from 2026-12-26
    with write_tx(test_db) as c:
        c.execute(
            """
            INSERT OR IGNORE INTO sns_accounts (platform, handle, external_id, display_name, is_own, is_active, token_status, created_at, updated_at)
            VALUES ('YOUTUBE', '@인실반', 'UCtest', '인실반', 1, 1, 'OK', '2026-12-26T00:00:00+09:00', '2026-12-26T00:00:00+09:00')
            """
        )
        acc_id = c.execute("SELECT id FROM sns_accounts WHERE handle='@인실반'").fetchone()["id"]
        c.execute(
            """
            INSERT INTO sns_contents (account_id, platform, content_id, content_type, title, caption, permalink, duration_sec, published_at, updated_at)
            VALUES (?, 'YOUTUBE', 'VID_TODAY_01', 'YT_SHORTS', '장림 지큐빌 23평 리모델링', '#shorts', 'https://www.youtube.com/shorts/VID_TODAY_01', 32, '2026-12-26', '2026-12-26T14:00:00+09:00')
            """,
            (acc_id,),
        )
        pk1 = c.execute("SELECT id FROM sns_contents WHERE content_id='VID_TODAY_01'").fetchone()["id"]
        c.execute(
            """
            INSERT INTO sns_content_metrics (content_pk, captured_at, views, likes, comments, inquiry_comment_count, is_finalized)
            VALUES (?, '2026-12-26T14:00:00+09:00', 4820, 95, 12, 3, 1)
            """,
            (pk1,),
        )

    rep_dir = tmp_path / "reports"
    rep_dir.mkdir(parents=True, exist_ok=True)
    (rep_dir / "produced_history.json").write_text(
        json.dumps([
            {
                "date": "2026-12-23",
                "slug": "old-pre-tracking-site",
                "title": "이전 날짜 영상",
                "format": "fast_list_tips",
            },
            {
                "date": "2026-12-26",
                "slug": "busan-saha-jangrim-gqvill-23py-remodeling",
                "title": "장림 지큐빌 23평 리모델링",
                "format": "insilvan_vlog",
                "views_rank": 1,
                "video": str(tmp_path / "v1.mp4"),
                "upload": {
                    "engine": "youtube_data_api_v3",
                    "video_id": "VID_TODAY_01",
                    "url": "https://www.youtube.com/shorts/VID_TODAY_01",
                    "publish_at_kst": "2026-12-26 20:16 KST",
                },
            },
            {
                "date": "2026-12-26",
                "slug": "changwon-previllage-custom-furniture",
                "title": "창원 프리빌리지 맞춤가구",
                "format": "material_lookbook",
                "views_rank": 2,
                "video": str(tmp_path / "v2.mp4"),
                "upload": {
                    "engine": "youtube_data_api_v3_queued",
                    "status": "queued_3h_spacing",
                    "scheduled_upload_kst": "2026-12-26T17:27:00+09:00",
                },
            },
        ], ensure_ascii=False),
        encoding="utf-8",
    )

    res = sync_viewer_reactions_and_reflect(
        db_path=test_db,
        tracking_since="2026-12-26",
        sync_live_api=False,
        reports_root=rep_dir,
    )
    assert res["ok"] is True
    assert res["trackedCount"] == 2
    by_slug = {v["slug"]: v for v in res["trackedVideos"]}
    assert by_slug["busan-saha-jangrim-gqvill-23py-remodeling"]["views"] == 4820
    assert by_slug["busan-saha-jangrim-gqvill-23py-remodeling"]["inquiryComments"] == 3
    assert by_slug["busan-saha-jangrim-gqvill-23py-remodeling"]["reactionState"] == "live_collected"
    assert by_slug["changwon-previllage-custom-furniture"]["uploadStatus"] == "queued_3h_spacing"
    assert res["formatPerformance"][0]["format"] == "insilvan_vlog"
    assert res["formatPerformance"][0]["maxViews"] == 4820
    assert (rep_dir / "viewer_reactions_ledger.json").exists()

    # 3) FastAPI endpoints: views_rank_pack + auto_upload dry_run + /api/shorts/reactions + UI elements
    monkeypatch.setenv("STUDIO_DISABLE_SCHEDULER", "1")
    test_app = studio_app.create_app()
    with TestClient(test_app) as client:
        r_vr = client.post(
            "/api/shorts/render",
            json={
                "mode": "views_rank_pack",
                "count": 3,
                "platform_target": "all",
                "auto_upload": True,
                "dry_run": True,
            },
        )
        assert r_vr.status_code == 200
        cmd = r_vr.json()["job"]["command"]
        assert "--selection-mode ranking" in cmd
        assert "--auto-upload" in cmd
        assert "--count 3" in cmd

        r_rx = client.get("/api/shorts/reactions")
        assert r_rx.status_code == 200
        assert r_rx.json()["ok"] is True
        assert "formatPerformance" in r_rx.json()

        html = client.get("/").text
        assert "shortsTrackedReactionsTbody" in html
        assert "shortsFormatPerfTbody" in html
        assert "views_rank_pack" in html

        js = client.get("/static/shorts_tab.js").text
        assert "loadShortsViewerReactions" in js
        assert "syncShortsViewerReactionsNow" in js
        assert "runLongform5MinRender" in js

        # 4) Longform 16:9 5-minute endpoint dry-run (VideoMug +15% default & studio) & UI button check
        r_lf = client.post(
            "/api/shorts/longform/render",
            json={"query": "더룸", "voice_id": "gemini:Kore", "style": "videomug", "speed_factor": 1.22, "dry_run": True},
        )
        assert r_lf.status_code == 200
        lf_job = r_lf.json()["job"]
        assert lf_job["mode"] == "longform_16x9"
        assert "build_longform_videomug.py" in lf_job["command"]
        assert "--speed 1.22" in lf_job["command"]
        assert "runLongform5MinRender" in html


def test_unified_duplicate_guard_control_center_auto_and_manual(monkeypatch, tmp_path):
    import json
    import app as studio_app
    import services.shorts_bridge as sb

    monkeypatch.setenv("STUDIO_DISABLE_SCHEDULER", "1")
    # Isolate queue & safety files so live reports are untouched
    q_path = tmp_path / "yt_upload_queue.json"
    ig_q_path = tmp_path / "ig_publish_queue.json"
    st_path = tmp_path / "sns_safety_state.json"
    q_path.write_text(
        json.dumps([
            {
                "id": "ytq_test_pending_1",
                "slug": "busan-sasang-eomgung-daelim-32py-remodeling",
                "format": "hiroom_empathy_story",
                "title": "엄궁대림 32평 리모델링 테스트",
                "status": "pending",
                "scheduled_upload_kst": "2026-12-27T10:15:00+09:00",
                "publish_at_kst": "2026-12-27T18:20:00+09:00",
            }
        ], ensure_ascii=False),
        encoding="utf-8",
    )
    monkeypatch.setattr(sb, "YT_UPLOAD_QUEUE_PATH", q_path)
    monkeypatch.setattr(sb, "IG_PUBLISH_QUEUE_PATH", ig_q_path)
    monkeypatch.setattr(sb, "SAFETY_STATE_PATH", st_path)
    monkeypatch.setattr(sb, "DRIVE_REPORTS_MIRROR_DIR", tmp_path / "no_drive")

    # Create a fake output MP4 in an approved temp root matching a recently uploaded site
    fake_out_dir = tmp_path / "changwon-previllage-custom-furniture_material_lookbook"
    fake_out_dir.mkdir(parents=True, exist_ok=True)
    fake_mp4 = fake_out_dir / "shorts_test.mp4"
    fake_mp4.write_bytes(b"FAKE_MP4_DATA" * 64)
    monkeypatch.setattr(sb, "SHORTS_OUTPUT_DIR", tmp_path)
    monkeypatch.setattr(sb, "SHORTS_REPORTS_ROOT", tmp_path)
    monkeypatch.setattr(sb, "SHORTS_LONGFORM_ROOT", tmp_path / "no_lf")
    monkeypatch.setattr(sb, "PRODUCED_HISTORY_PATH", tmp_path / "produced_history.json")
    monkeypatch.setattr(sb, "YT_STATS_HISTORY_PATH", tmp_path / "youtube_stats_history.json")

    test_app = studio_app.create_app()
    with TestClient(test_app) as client:
        # 1) /api/shorts/status exposes duplicateGuard metadata
        st_res = client.get("/api/shorts/status")
        assert st_res.status_code == 200
        assert st_res.json()["duplicateGuard"]["enabled"] is True
        assert st_res.json()["duplicateGuard"]["coversAutoAndManual"] is True

        # 2) /api/shorts/duplicate-check detects pending queue / live DB duplicate
        dup_res = client.post(
            "/api/shorts/duplicate-check",
            json={"platform": "youtube", "project_slug": "busan-sasang-eomgung-daelim-32py-remodeling"},
        )
        assert dup_res.status_code == 200
        assert dup_res.json()["blocked"] is True

        # 3) Auto-upload single render on duplicate site -> HTTP 409 blocked!
        r_auto_blk = client.post(
            "/api/shorts/render",
            json={
                "mode": "single",
                "project_slug": "busan-sasang-eomgung-daelim-32py-remodeling",
                "format_id": "insilvan_vlog",
                "auto_upload": True,
                "dry_run": True,
            },
        )
        assert r_auto_blk.status_code == 409

        # 4) Manual upload of duplicate MP4 -> HTTP 409 blocked!
        outs = client.get("/api/shorts/outputs").json()["items"]
        target_out = next(o for o in outs if o["fileName"] == "shorts_test.mp4")
        assert target_out["duplicateCheck"]["blocked"] is True
        r_man_blk = client.post(
            "/api/shorts/upload",
            json={"output_id": target_out["outputId"], "dry_run": True},
        )
        assert r_man_blk.status_code == 409

        # 5) Queue list & manual cancellation endpoint
        q_list = client.get("/api/shorts/upload-queues")
        assert q_list.status_code == 200
        assert q_list.json()["summary"]["pending"] == 1
        r_cancel = client.post("/api/shorts/queues/ytq_test_pending_1/cancel", json={"platform": "youtube"})
        assert r_cancel.status_code == 200
        assert r_cancel.json()["status"] == "cancelled"
        assert client.get("/api/shorts/upload-queues").json()["summary"]["pending"] == 0

        # 6) UI exposes duplicate guard & queue controls
        html = client.get("/").text
        assert "shortsUploadQueuesTbody" in html
        assert "shortsDupGuardBadge" in html
        js = client.get("/static/shorts_tab.js").text
        assert "loadShortsUploadQueues" in js
        assert "cancelShortsQueueItem" in js
        assert "/api/shorts/duplicate-check" in js


def test_physics_ab_3d_loop_and_3d_studio_tab():
    from app import app
    client = TestClient(app)

    r_status = client.get("/api/shorts/status")
    assert r_status.status_code == 200
    fmt_ids = [f["id"] for f in r_status.json().get("catalogs", {}).get("formats", [])]
    assert "physics_ab_3d_loop" in fmt_ids

    r_3d = client.get("/api/shorts/3d-studio")
    assert r_3d.status_code == 200
    d3 = r_3d.json()
    assert d3["ok"] is True
    f3_ids = [f["id"] for f in d3["formats"]]
    for expected in ("physics_ab_3d_loop", "formatB_3d_hybrid", "volka_15s_3d_asmr", "blueprint_3d_loop"):
        assert expected in f3_ids
    assert len(d3["topicPresets"]) >= 5

    html = client.get("/").text
    assert 'data-tab="tab13"' in html
    assert 'id="tab13"' in html
    assert "studio_3d_tab.js" in html

    js_3d = client.get("/static/studio_3d_tab.js").text
    assert "load3dStudioTab" in js_3d
    assert "/api/shorts/3d-studio" in js_3d
    assert "startLocal3dRender" in js_3d
    assert "/api/shorts/3d-studio/render" in js_3d

    # Zero-Token local 3D render endpoint dry-run test
    r_3d_run = client.post(
        "/api/shorts/3d-studio/render",
        json={"template_key": "sample1", "voice_name": "Charon", "fast_2x": True, "out_name": "test_sink_v3", "dry_run": True},
    )
    assert r_3d_run.status_code == 200
    j3 = r_3d_run.json()["job"]
    assert j3["kind"] == "3d_physics_render"
    assert j3["fast2x"] is True
    assert "build_physics_ab_3d_loop.py" in j3["cmdPreview"]




