import json
import os
import sys
from datetime import datetime, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient

STUDIO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if STUDIO_DIR not in sys.path:
    sys.path.insert(0, STUDIO_DIR)

from collectors.instagram_collector import (
    ForbiddenInstagramMetricError,
    InstagramCollector,
    InstagramReauthRequiredError,
    assert_allowed_ig_metrics,
    compute_is_finalized,
    import_meta_business_csv,
    normalize_ig_media_item,
    parse_ig_insights_response,
    parse_ig_usage_backoff,
    parse_meta_business_csv,
)
from collectors.sns_config import KST, load_sns_config
from collectors.youtube_collector import (
    ForbiddenYouTubeEndpointError,
    YouTubeCollector,
    assert_allowed_youtube_endpoint,
    classify_youtube_cohort,
    classify_youtube_content_type,
    consume_youtube_quota,
    get_youtube_quota_status,
    import_youtube_studio_csv,
    parse_reporting_reach_csv,
    parse_youtube_studio_csv,
)
from core.db import get_conn, init_schema, write_tx
from engines.comment_intent_kiwi import classify_inquiry_comments
from engines.instagram_w_index import (
    check_instagram_caption,
    evaluate_skip_rate,
    score_instagram_account,
)
from engines.youtube_w_index import (
    determine_subscriber_tier,
    score_youtube_channel,
)
from jobs.sns_scheduler import create_sns_scheduler, job_check_token_expiry


def _init_tmp_db(tmp_path) -> str:
    db_path = str(tmp_path / "test_sns.db")
    conn = get_conn(db_path)
    init_schema(conn)
    conn.close()
    return db_path


# =============================================================================
# 1. YouTube 61~180s Shorts Dual Classification, 2026-08-24 Cohort & Guard Tests
# =============================================================================
def test_youtube_shorts_dual_classification_61_to_180s():
    # > 180s => always YT_LONG without network call
    ctype, src = classify_youtube_content_type("vid_long", 181, uush_video_ids={"vid_long"}, allow_network_head=False)
    assert ctype == "YT_LONG"
    assert src == "duration_gt_180"

    # 61~180s (e.g. 125s) present in UUSH playlist => YT_SHORTS
    ctype, src = classify_youtube_content_type("vid_short_uush", 125, uush_video_ids={"vid_short_uush"}, allow_network_head=False)
    assert ctype == "YT_SHORTS"
    assert src == "uush_playlist"

    # 61~180s (e.g. 140s) not in UUSH, HEAD returns 200 => YT_SHORTS
    ctype, src = classify_youtube_content_type(
        "vid_short_head", 140, uush_video_ids=set(), head_checker=lambda _v: 200, allow_network_head=False
    )
    assert ctype == "YT_SHORTS"
    assert src == "head_200"

    # 61~180s (e.g. 140s) not in UUSH, HEAD returns 303 redirect => YT_LONG
    ctype, src = classify_youtube_content_type(
        "vid_long_head", 140, uush_video_ids=set(), head_checker=lambda _v: 303, allow_network_head=False
    )
    assert ctype == "YT_LONG"
    assert src == "head_303"


def test_youtube_cohort_split_and_forbidden_search_list(tmp_path):
    assert classify_youtube_cohort("2026-08-23") == "PRE_20260824"
    assert classify_youtube_cohort("2026-08-24") == "POST_20260824"
    assert classify_youtube_cohort("2026-10-05") == "POST_20260824"

    with pytest.raises(ForbiddenYouTubeEndpointError):
        assert_allowed_youtube_endpoint("search.list")
    with pytest.raises(ForbiddenYouTubeEndpointError):
        assert_allowed_youtube_endpoint("https://www.googleapis.com/youtube/v3/search")

    # Separate PST quota bucket tracking
    db_path = _init_tmp_db(tmp_path)
    consume_youtube_quota("daily_default", cost=5, db_path=db_path)
    consume_youtube_quota("batch_get_stats", cost=12, db_path=db_path)
    consume_youtube_quota("videos_insert", cost=2, db_path=db_path)
    q = get_youtube_quota_status(db_path=db_path)
    assert q["timezone"] == "America/Los_Angeles"
    assert q["buckets"]["daily_default"]["used"] == 5
    assert q["buckets"]["batch_get_stats"]["used"] == 12
    assert q["buckets"]["videos_insert"]["used"] == 2
    assert q["buckets"]["videos_insert"]["limit"] == 100


def test_youtube_own_channel_comment_excluded_and_reporting_jobs(tmp_path):
    # 1) @인실반 own pinned CTA comments must be excluded from inquiry count without deleting comments
    sample_comments = [
        {
            "id": "c_own_1",
            "author": "@인실반",
            "authorChannelId": "UCf65LLL4mbrToK67peWgi2g",
            "text": "무료 견적 · 2층 쇼룸 상담 예약 https://woojin-total-housing.pages.dev 051-311-0141",
        },
        {
            "id": "c_viewer_1",
            "author": "@톤초이",
            "authorChannelId": "UC_VIEWER_999",
            "text": "24평 올수리 예산 얼마 잡아야할까요? 문의는 어디로?",
        },
    ]
    res = classify_inquiry_comments(sample_comments)
    assert res["excludedOwnCommentsCount"] == 1
    assert res["totalComments"] == 1
    assert res["inquiryCount"] == 1
    assert res["matchedComments"][0]["author"] == "@톤초이"

    # 2) YouTube Reporting API job auto-creation & SHORTS_CONTENT_LINKS mocked verification
    db_path = _init_tmp_db(tmp_path)
    created_types = []

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "youtubeanalytics.googleapis.com" in url and "SHORTS_CONTENT_LINKS" in url:
            return httpx.Response(
                200,
                json={
                    "columnHeaders": [{"name": "video"}, {"name": "views"}, {"name": "estimatedMinutesWatched"}],
                    "rows": [["aH-qlcKIma8", 42, 118.5]],
                },
            )
        if "youtubereporting.googleapis.com/v1/jobs" in url and request.method == "GET":
            return httpx.Response(200, json={"jobs": [{"id": "job_basic_1", "reportTypeId": "channel_reach_basic_a1"}]})
        if "youtubereporting.googleapis.com/v1/jobs" in url and request.method == "POST":
            body = json.loads(request.content.decode("utf-8"))
            created_types.append(body.get("reportTypeId"))
            return httpx.Response(200, json={"id": "job_comb_2", "reportTypeId": body.get("reportTypeId")})
        return httpx.Response(404, json={"error": {"code": 404, "message": "not found"}})

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        col = YouTubeCollector(api_key="TEST_KEY", oauth_token="TEST_OAUTH", db_path=db_path, http_client=client)
        sl = col.fetch_analytics_shorts_content_links("2026-12-01", "2026-12-28")
        assert sl["aH-qlcKIma8"]["shorts_content_links_views"] == 42
        jobs_res = col.ensure_reporting_jobs()
        assert jobs_res["ok"] is True
        assert jobs_res["jobs"]["channel_reach_basic_a1"]["status"] == "existing"
        assert jobs_res["jobs"]["channel_reach_combined_a1"]["status"] == "created"
        assert created_types == ["channel_reach_combined_a1"]


# =============================================================================
# 2. W-YT Index Own (100pt) & Competitor Normalized (75 -> 100pt) Scoring Tests
# =============================================================================
def test_w_yt_index_own_and_competitor_normalization():
    now_ref = datetime(2026, 12, 25, 12, 0, tzinfo=KST)
    sample_videos = [
        {
            "content_id": "yt1",
            "content_type": "YT_SHORTS",
            "title": "명지 34평 욕실 조적욕조 리모델링 전후",
            "caption": "무료 견적 문의 https://woojin-total-housing.pages.dev 전화 051-311-0141",
            "published_at": "2026-08-10",  # PRE_20260824
            "views": 4200,
            "engaged_views": 3150,
            "likes": 190,
            "comments": 18,
            "inquiry_comment_count": 6,
            "avg_view_pct": 82.0,
            "ctr_pct": 6.2,
        },
        {
            "content_id": "yt2",
            "content_type": "YT_LONG",
            "title": "부산 구축 아파트 28평 올수리 리바트 주방 보닥필름",
            "caption": "사상구 쇼룸 https://woojin-total-housing.pages.dev/projects 051-311-0141",
            "published_at": "2026-11-15",  # POST_20260824
            "views": 2600,
            "engaged_views": 2100,
            "likes": 120,
            "comments": 14,
            "inquiry_comment_count": 5,
            "avg_view_pct": 48.0,
            "ctr_pct": 5.8,
        },
        {
            "content_id": "yt3",
            "content_type": "YT_SHORTS",
            "title": "울산 우미린 신축 입주 무몰딩 9mm문선 시공",
            "caption": "https://woojin-total-housing.pages.dev 051-311-0141",
            "published_at": "2026-12-01",  # POST_20260824
            "views": 5100,
            "engaged_views": 3900,
            "likes": 240,
            "comments": 22,
            "inquiry_comment_count": 7,
            "avg_view_pct": 76.0,
            "ctr_pct": 6.5,
        },
    ]

    assert determine_subscriber_tier(850)["tier"] == "NANO"
    assert determine_subscriber_tier(3200)["tier"] == "MICRO"
    assert determine_subscriber_tier(45000)["tier"] == "MID"
    assert determine_subscriber_tier(150000)["tier"] == "MACRO"

    own = score_youtube_channel(sample_videos, subscribers=2500, is_public_competitor=False, now=now_ref)
    assert own["scoringMode"] == "OWN_FULL_100"
    assert own["rawMaxScore"] == 100.0
    assert own["subscriberTier"] == "MICRO"
    assert own["cohorts"]["PRE_20260824"]["count"] == 1
    assert own["cohorts"]["POST_20260824"]["count"] == 2
    assert own["metrics"]["longMedianVtrPct"] == 48.0
    assert own["metrics"]["shortsMedianVtrPct"] == 79.0
    assert own["metrics"]["hookEfficiencyPct"] is not None and own["metrics"]["hookEfficiencyPct"] > 70.0
    assert own["seoAudit"]["homepageLinkRatioPct"] == 100.0
    assert own["seoAudit"]["typoCount"] == 0
    assert 0.0 <= own["wYtIndex"] <= 100.0
    assert own["grade"] in ("S", "A", "B", "C", "D")

    # Public competitor mode: excludes 25-pt private hookPackaging and normalizes 75 -> 100
    comp = score_youtube_channel(sample_videos, subscribers=2500, is_public_competitor=True, now=now_ref)
    assert comp["scoringMode"] == "PUBLIC_COMPETITOR_75_TO_100"
    assert comp["rawMaxScore"] == 75.0
    assert comp["subScores"]["hookPackaging"]["points"] is None
    assert comp["wYtIndex"] == round((comp["rawScore"] / 75.0) * 100.0, 1)


# =============================================================================
# 3. W-IG Index Guards, Hidden Likes, <100 Followers, 5-Tag Cap, Skip Rate, 190/460
# =============================================================================
def test_instagram_forbidden_metrics_guard():
    cfg = load_sns_config()
    forbidden = cfg["instagram"]["forbidden_metrics"]
    assert len(forbidden) == 11
    for metric in forbidden:
        with pytest.raises(ForbiddenInstagramMetricError):
            assert_allowed_ig_metrics([metric], cfg)

    allowed = assert_allowed_ig_metrics(["views", "reach", "reels_skip_rate", "saved", "shares", "reposts"], cfg)
    assert len(allowed) == 6

    # Breakdown strictly requires total_value
    col = InstagramCollector(access_token="tok", ig_user_id="123")
    with pytest.raises(ValueError):
        col.build_insights_params(["reach"], metric_type="time_series", breakdown="follow_type")
    ok_params = col.build_insights_params(["reach"], breakdown="follow_type")
    assert ok_params["metric_type"] == "total_value"
    assert ok_params["breakdown"] == "follow_type"


def test_instagram_defensive_rules_and_scoring(tmp_path):
    now_ref = datetime(2026, 12, 25, 12, 0, tzinfo=KST)

    # Rule #1: hidden likes -> None (NOT 0)
    # Rule #3: copyrighted audio Reels missing media_url -> permalink/thumbnail fallback
    # Rule #7: 48h delay (T+3 finalized)
    recent_item = normalize_ig_media_item(
        {
            "id": "ig_recent",
            "media_product_type": "REELS",
            "caption": "명지 34평 욕실 리모델링 #부산인테리어 #명지인테리어",
            "permalink": "https://www.instagram.com/reel/abc/",
            "thumbnail_url": "https://cdn.example/thumb.jpg",
            "timestamp": (now_ref - timedelta(days=1)).isoformat(),
            "comments_count": 5,
        },
        now=now_ref,
    )
    assert recent_item["like_count"] is None
    assert recent_item["media_url"] == "https://cdn.example/thumb.jpg"
    assert recent_item["is_finalized"] == 0

    finalized_item = normalize_ig_media_item(
        {
            "id": "ig_old",
            "media_product_type": "REELS",
            "caption": "보닥필름 리폼 시공기",
            "permalink": "https://www.instagram.com/reel/def/",
            "timestamp": (now_ref - timedelta(days=4)).isoformat(),
            "like_count": 42,
            "comments_count": 3,
        },
        now=now_ref,
    )
    assert finalized_item["like_count"] == 42
    assert finalized_item["media_url"] == "https://www.instagram.com/reel/def/"
    assert finalized_item["is_finalized"] == 1

    # Rule #2: <100 followers empty data array => None / sampleInsufficient (NOT 0)
    ins_empty = parse_ig_insights_response({"data": []}, followers_count=82)
    assert ins_empty["sampleInsufficient"] is True
    assert ins_empty["metrics"] == {}
    assert "표본 부족" in ins_empty["sampleStatus"]

    # Rule #5: Error 190 / Subcode 460 => REAUTH_REQUIRED in SQLite
    db_path = _init_tmp_db(tmp_path)

    def _mock_190_transport(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            status_code=400,
            json={"error": {"message": "Session expired", "code": 190, "error_subcode": 460}},
        )

    mock_client = httpx.Client(transport=httpx.MockTransport(_mock_190_transport))
    col = InstagramCollector(access_token="expired", ig_user_id="999", db_path=db_path, http_client=mock_client)
    with pytest.raises(InstagramReauthRequiredError):
        col.fetch_media_insights("media_1", ["views", "reach"], account_handle="@insil_van")
    mock_client.close()

    conn = get_conn(db_path)
    status = conn.execute("SELECT token_status FROM sns_accounts WHERE platform='INSTAGRAM' AND handle='@insil_van'").fetchone()["token_status"]
    conn.close()
    assert status == "REAUTH_REQUIRED"

    # Rule #6: X-App-Usage > 75% backoff trigger
    usage_high = parse_ig_usage_backoff({"X-App-Usage": json.dumps({"call_count": 82, "total_cputime": 40, "total_time": 35})})
    assert usage_high["shouldBackoff"] is True
    assert usage_high["backoffSec"] > 0
    usage_low = parse_ig_usage_backoff({"X-App-Usage": json.dumps({"call_count": 30, "total_cputime": 20, "total_time": 10})})
    assert usage_low["shouldBackoff"] is False

    # Skip rate boundaries: 45% (excellent), 60% (good), 65% (warning)
    sr45 = evaluate_skip_rate(45.0)
    sr60 = evaluate_skip_rate(60.0)
    sr65 = evaluate_skip_rate(65.0)
    assert sr45["status"] == "EXCELLENT" and sr45["warning"] is False
    assert sr60["status"] == "GOOD" and sr60["warning"] is False
    assert sr65["status"] == "WARNING" and sr65["warning"] is True
    assert sr45["score"] > sr60["score"] > sr65["score"]

    # Caption pre-publish checker: >5 hashtags warning + typos + legacy Dongnae phrase
    bad_cap = check_instagram_caption(
        "거실 실링펜과 펜트리 시공 완료! 동래점 쇼룸 방문하세요 #태그1 #태그2 #태그3 #태그4 #태그5 #태그6"
    )
    assert bad_cap["hashtagExceeded"] is True
    assert bad_cap["hashtagCount"] == 6
    assert bad_cap["verdictCode"] == "FAIL"
    assert len(bad_cap["typoHits"]) >= 2
    assert len(bad_cap["legacyHits"]) >= 1

    good_cap = check_instagram_caption(
        "부산 사상구 32평 무몰딩 거실 마감기\n디아망 도배와 보닥필름으로 깔끔하게 정리했습니다.\n견적 상담은 프로필 링크 또는 051-311-0141로 문의 주세요.\n#부산인테리어 #사상구리모델링 #보닥필름 #무몰딩인테리어 #우진토탈하우징"
    )
    assert good_cap["hashtagExceeded"] is False
    assert good_cap["verdictCode"] == "PASS"

    # Full W-IG Index scoring with <100 followers and hidden likes
    ig_scored = score_instagram_account(
        contents=[
            {
                "content_id": "m1",
                "content_type": "IG_REELS",
                "caption": "명지 34평 욕실 #부산인테리어 #명지인테리어 #욕실리모델링 #포세린타일 #우진토탈하우징 #초과태그",
                "views": 1800,
                "reach": 1100,
                "likes": None,  # hidden likes
                "comments": 12,
                "saved": 45,
                "shares": 28,
                "reposts": 10,
                "reels_skip_rate": 43.0,
                "profile_links_taps": 18,
                "follows_gained": 9,
            },
            {
                "content_id": "m2",
                "content_type": "IG_REELS",
                "caption": "사상구 주방 시공 #부산주방인테리어 #리바트주방 #우진토탈하우징",
                "views": 950,
                "reach": 720,
                "likes": 35,
                "comments": 6,
                "saved": 22,
                "shares": 14,
                "reposts": 4,
                "reels_skip_rate": 67.0,  # >= 65% warning!
            },
            {
                "content_id": "m3",
                "content_type": "IG_FEED",
                "caption": "창원 보닥필름 시공기 프로필 링크 확인 #창원인테리어 #보닥필름 #우진토탈하우징",
                "views": 1350,
                "reach": 900,
                "likes": 50,
                "comments": 8,
                "saved": 30,
                "shares": 12,
                "reposts": 3,
            },
        ],
        followers=85,  # < 100 => sampleInsufficient=True
    )
    assert ig_scored["sampleInsufficient"] is True
    assert ig_scored["metrics"]["nonFollowerReachRatio"] is None
    assert ig_scored["metrics"]["hiddenLikesMediaCount"] == 1
    assert ig_scored["metrics"]["hashtagExceededCount"] == 1
    assert len(ig_scored["metrics"]["skipRateWarnings"]) == 1
    assert 0.0 <= ig_scored["wIgIndex"] <= 100.0


# =============================================================================
# 4. Kiwi Inquiry Comment Classifier Accuracy Test
# =============================================================================
def test_comment_intent_kiwi_accuracy():
    inquiry_comments = [
        "부산 명지 34평형 전체 리모델링 견적 비용이 얼마나 될까요?",
        "보닥필름 사상 쇼룸 어디인가요? 연락처 알려주세요",
        "울산 아파트 리바트 주방 시공 가격 궁금합니다",
        "김해 28평수 디아망 벽지 자재 시공 문의드립니다",
        "창원인데 욕실 리모델링도 시공 가능한가요?",
    ]
    non_inquiry_comments = [
        "영상 너무 깔끔하고 잘 봤습니다!",
        "구독 좋아요 누르고 갑니다 화이팅하세요",
        "배경음악이 잔잔해서 보기 좋네요 ㅎㅎ",
        "인테리어 센스가 정말 대박이네요",
        "깔끔하게 잘 나왔네요 멋집니다",
    ]
    res = classify_inquiry_comments(inquiry_comments + non_inquiry_comments)
    assert res["morphEngine"] == "kiwipiepy"
    assert res["totalComments"] == 10
    assert res["inquiryCount"] == len(inquiry_comments)
    assert res["inquiryRatioPct"] == 50.0
    assert res["inquiryScore"] > 60.0
    matched_texts = {m["text"] for m in res["matchedComments"]}
    assert matched_texts == set(inquiry_comments)


# =============================================================================
# 5. CSV Parsers, Reporting Parser, Scheduler & FastAPI /api/sns/* Smoke Tests
# =============================================================================
def test_youtube_and_meta_csv_parsers_and_scheduler(tmp_path):
    db_path = _init_tmp_db(tmp_path)

    # YouTube Studio Korean CSV (with 합계 row to skip)
    yt_csv = (
        "콘텐츠,동영상 제목,동영상 게시 시간,길이,조회수,참여 조회수,노출 클릭률 (%),평균 시청 비율 (%),좋아요,댓글 추가,구독자\n"
        "합계,, , ,9999,8000,5.5,60.0,300,30,20\n"
        "vid_pre_1,구축 25평 욕실 리모델링,2026-08-15,0:55,1500,1150,5.8,74.5,72,8,4\n"
        "vid_post_1,명지 34평 올수리 풀투어,2026-10-20,6:12,2400,1900,5.2,46.0,110,14,11\n"
    ).encode("utf-8-sig")

    yt_parsed = parse_youtube_studio_csv(yt_csv)
    assert len(yt_parsed) == 2
    assert yt_parsed[0]["cohort"] == "PRE_20260824"
    assert yt_parsed[0]["content_type"] == "YT_SHORTS"
    assert yt_parsed[1]["cohort"] == "POST_20260824"
    assert yt_parsed[1]["content_type"] == "YT_LONG"

    yt_imp = import_youtube_studio_csv(yt_csv, handle="@인실반", followers_count=1200, db_path=db_path)
    assert yt_imp["ok"] is True
    assert yt_imp["importedCount"] == 2
    assert yt_imp["preCohortCount"] == 1
    assert yt_imp["postCohortCount"] == 1

    # YouTube Reporting API channel_reach_basic_a1 CSV parser
    reach_csv = (
        "date,video_id,video_thumbnail_impressions,video_thumbnail_impressions_ctr\n"
        "20261101,vid_post_1,1000,0.06\n"
        "20261102,vid_post_1,1000,0.04\n"
    )
    reach_map = parse_reporting_reach_csv(reach_csv)
    assert reach_map["vid_post_1"]["impressions"] == 2000.0
    assert reach_map["vid_post_1"]["ctr_pct"] == 5.0

    # Meta Business Suite CSV (hidden likes blank -> None)
    meta_csv = (
        "게시물 ID,게시물 유형,설명,게시 시간,고유 링크,조회수,도달,좋아요,댓글,공유,저장,리포스트,스킵률\n"
        "ig_c1,릴스,부산 사상구 보닥필름 시공기 #부산인테리어 #보닥필름,2026-11-10,https://instagram.com/reel/1,2100,1400,,9,20,38,6,42.5\n"
        "ig_c2,릴스,명지 욕실 리폼 #명지인테리어 #욕실리모델링,2026-12-24,https://instagram.com/reel/2,800,600,25,3,8,12,2,66.0\n"
    ).encode("utf-8-sig")

    ig_parsed = parse_meta_business_csv(meta_csv)
    assert len(ig_parsed) == 2
    assert ig_parsed[0]["likes"] is None
    assert ig_parsed[1]["likes"] == 25

    ig_imp = import_meta_business_csv(meta_csv, handle="@insil_van", followers_count=540, db_path=db_path)
    assert ig_imp["ok"] is True
    assert ig_imp["importedCount"] == 2

    # Scheduler job configuration & 10-day token expiry warning check
    sched = create_sns_scheduler(db_path=db_path)
    job_ids = {j.id for j in sched.get_jobs()}
    assert {"ig_story_6h_snapshot", "sns_weekly_channel_snapshot", "sns_token_expiry_check"}.issubset(job_ids)
    for j in sched.get_jobs():
        assert j.max_instances == 1
        assert j.coalesce is True

    now_ref = datetime(2026, 12, 25, 12, 0, tzinfo=KST)
    soon_exp = (now_ref + timedelta(days=5)).isoformat()
    with write_tx(db_path) as conn:
        conn.execute(
            "UPDATE sns_accounts SET token_status='OK', token_expires_at=? WHERE platform='INSTAGRAM' AND handle='@insil_van'",
            (soon_exp,),
        )
    exp_res = job_check_token_expiry(db_path=db_path, now=now_ref)
    assert exp_res["flaggedCount"] == 1
    assert exp_res["flagged"][0]["newStatus"] == "EXPIRING_SOON"


def test_sns_fastapi_routes_smoke():
    import app as studio_app

    os.environ["STUDIO_DISABLE_SCHEDULER"] = "1"
    test_app = studio_app.create_app()
    with TestClient(test_app) as client:
        # 1. Status & Cross-channel
        r_status = client.get("/api/sns/status")
        assert r_status.status_code == 200
        s_data = r_status.json()
        assert s_data["ok"] is True
        assert s_data["instagram"]["graphApiVersion"] == "v26.0"
        own_handles = {(a["platform"], a["handle"]) for a in s_data["accounts"] if a["is_own"]}
        assert ("YOUTUBE", "@인실반") in own_handles
        assert ("INSTAGRAM", "@insil_van") in own_handles

        # 2. YT & IG Overview
        r_yt = client.get("/api/sns/yt/overview")
        assert r_yt.status_code == 200
        assert r_yt.json()["ok"] is True

        r_ig = client.get("/api/sns/ig/overview")
        assert r_ig.status_code == 200
        assert r_ig.json()["ok"] is True

        # 3. Sync routes gracefully return structured response even if API keys unset
        r_yt_sync = client.post("/api/sns/yt/sync", json={"handle": "@인실반"})
        assert r_yt_sync.status_code == 200
        r_ig_sync = client.post("/api/sns/ig/sync", json={"handle": "@insil_van"})
        assert r_ig_sync.status_code == 200

        # 4. IG Caption + Kiwi comment intent check
        r_cap = client.post(
            "/api/sns/ig/check-caption",
            json={
                "caption": "실링펜 시공 완료 #1 #2 #3 #4 #5 #6",
                "content_type": "IG_REELS",
                "comments": ["부산 32평 견적 비용 알려주세요", "영상 잘 봤어요"],
            },
        )
        assert r_cap.status_code == 200
        cap_json = r_cap.json()
        assert cap_json["hashtagExceeded"] is True
        assert cap_json["commentIntent"]["inquiryCount"] == 1

        # 5. Competitors CRUD + CSV import on temporary competitor handle (then clean delete)
        r_create = client.post(
            "/api/sns/competitors",
            json={"platform": "YOUTUBE", "handle": "@pytest_comp_tmp", "display_name": "테스트경쟁사"},
        )
        assert r_create.status_code == 200
        comp_id = r_create.json()["item"]["id"]

        r_list = client.get("/api/sns/competitors?platform=YOUTUBE")
        assert r_list.status_code == 200
        assert any(it["id"] == comp_id for it in r_list.json()["items"])

        r_patch = client.patch(f"/api/sns/competitors/{comp_id}", json={"display_name": "테스트경쟁사2"})
        assert r_patch.status_code == 200
        assert r_patch.json()["item"]["display_name"] == "테스트경쟁사2"

        # Upload CSV to the temporary competitor account
        yt_csv_bytes = (
            "콘텐츠,동영상 제목,동영상 게시 시간,길이,조회수,좋아요,댓글 추가\n"
            "tmp_vid_1,테스트 시공 영상,2026-10-01,1:30,500,20,3\n"
        ).encode("utf-8-sig")
        r_csv = client.post(
            "/api/sns/yt/import-csv",
            data={"handle": "@pytest_comp_tmp", "followers_count": "1500"},
            files={"file": ("yt.csv", yt_csv_bytes, "text/csv")},
        )
        assert r_csv.status_code == 200
        assert r_csv.json()["importedCount"] == 1

        # Clean up competitor (cascades its test contents/metrics)
        r_del = client.delete(f"/api/sns/competitors/{comp_id}")
        assert r_del.status_code == 200

        # Ensure own account cannot be deleted
        own_id = next(a["id"] for a in s_data["accounts"] if a["is_own"])
        r_del_own = client.delete(f"/api/sns/competitors/{own_id}")
        assert r_del_own.status_code == 400

        # 6. Cross-channel summary
        r_cross = client.get("/api/sns/cross-channel")
        assert r_cross.status_code == 200
        c_json = r_cross.json()
        assert c_json["ok"] is True
        assert "naverBlog" in c_json["channels"]
        assert "youtube" in c_json["channels"]
        assert "instagram" in c_json["channels"]
