import json
import pytest

from services.sns_low_exposure_optimizer import (
    MAX_BATCH_UPDATES,
    apply_youtube_metadata_updates,
    diagnose_sns_content_row,
)


def test_diagnose_youtube_low_exposure_optimizes_title_desc_and_tags():
    row = {
        "platform": "YOUTUBE",
        "content_id": "testVid001",
        "content_type": "YT_SHORTS",
        "title": "숏츠제목을정해야하는데이것저것요즘유행하는건다해서어떻게정해야할지모르겠어서",
        "caption": "실링펜과 아메리칸스텐다드로 시공한 부산 사하구 욕실 현장입니다.\n동래점 쇼룸 방문하세요",
        "hashtags_json": "[]",
        "published_at": "2026-11-21",
        "views": 44,
        "likes": 1,
        "comments": 0,
        "extra_json": "{}",
    }
    res = diagnose_sns_content_row(row)
    assert res["needsOptimization"] is True
    assert res["titleProtected"] is False
    assert "어떻게정해야할지" not in res["proposedTitle"]
    assert "#shorts" in res["proposedTitle"].lower()
    assert "woojin-total-housing.pages.dev" in res["proposedDescription"]
    assert "051-311-0141" in res["proposedDescription"]
    assert "실링팬" in res["proposedDescription"]
    assert "아메리칸스탠다드" in res["proposedDescription"]
    assert "동래점" not in res["proposedDescription"]
    assert 3 <= len(res["proposedHashtags"]) <= 5
    assert len(res["proposedYoutubeTags"]) >= 5


def test_diagnose_youtube_protects_popular_video_title():
    row = {
        "platform": "YOUTUBE",
        "content_id": "popVid999",
        "content_type": "YT_SHORTS",
        "title": "반응 터진 24평 구축 올수리 대공개",
        "caption": "시공 완료 영상입니다.",
        "hashtags_json": "[]",
        "published_at": "2026-11-01",
        "views": 1800,
        "likes": 55,
        "comments": 4,
        "extra_json": "{}",
    }
    res = diagnose_sns_content_row(row)
    assert res["titleProtected"] is True
    assert res["proposedTitle"] == row["title"]
    assert "woojin-total-housing.pages.dev" in res["proposedDescription"]


def test_diagnose_instagram_caps_hashtags_to_5_and_frontloads_keywords():
    row = {
        "platform": "INSTAGRAM",
        "content_id": "ig123456",
        "content_type": "IG_REELS",
        "title": "",
        "caption": "안녕 인실반 친구들! 오늘도 힘차게 시작해 볼까요?\n실링펜 시공했습니다.\n#태그1 #태그2 #태그3 #태그4 #태그5 #태그6 #태그7 #태그8 #태그9 #태그10 #태그11 #태그12",
        "hashtags_json": json.dumps([f"태그{i}" for i in range(1, 13)], ensure_ascii=False),
        "published_at": "2026-12-24",
        "views": 0,
        "likes": 3,
        "comments": 0,
        "extra_json": "{}",
    }
    res = diagnose_sns_content_row(row)
    assert res["needsOptimization"] is True
    assert res["apiUpdateSupported"] is False
    assert len(res["proposedHashtags"]) <= 5
    assert "실링팬" in res["proposedCaption"]
    assert "051-311-0141" in res["proposedCaption"]
    # First 125 chars should now include core Busan/interior keywords
    assert any(k in res["proposedCaption"][:125] for k in ("부산", "인테리어", "리모델링"))


def test_apply_youtube_metadata_updates_enforces_batch_cap():
    too_many = [f"vid{i}" for i in range(MAX_BATCH_UPDATES + 2)]
    res = apply_youtube_metadata_updates(too_many, dry_run=True)
    assert res["ok"] is False
    assert str(MAX_BATCH_UPDATES) in res["error"]


def test_long_youtube_title_is_never_truncated_mid_word():
    long_title = "아이방 100점짜리 공간배치 [살면서도 할 수 있나요?] | Ch.1 낱낱이 파헤쳐보기"
    row = {
        "platform": "YOUTUBE",
        "content_id": "longVid1",
        "content_type": "YT_LONG",
        "title": long_title,
        "caption": "아이방 시공 현장입니다.",
        "hashtags_json": "[]",
        "published_at": "2026-05-06",
        "views": 182,
        "likes": 5,
        "comments": 0,
        "extra_json": "{}",
    }
    res = diagnose_sns_content_row(row)
    assert res["proposedTitle"] == long_title
    assert "woojin-total-housing.pages.dev" in res["proposedDescription"]


def test_scheduler_registers_daily_yt_low_exposure_optimizer():
    from jobs.sns_scheduler import create_sns_scheduler
    sched = create_sns_scheduler()
    job = sched.get_job("yt_low_exposure_daily_optimizer")
    assert job is not None
    assert "15:23" in job.name
