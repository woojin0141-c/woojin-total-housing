"""
Regression & Pipeline Tests for Control Center v4.3.3 (STEP 3):
1. Project slug -> real site photo `public_image_url`, `local_image_path`, `aspect_ok_jpeg_url` auto-matching
2. `savedDraftIds` returns non-null integer IDs and persists `image_url` / `local_image_path` in SQLite
3. `auto_publish=True` calls mock Facebook & Instagram APIs with attached photo and records `postId` & `permalink`
4. Exceeding `recovery_1perday` (1 post/day/channel) transitions cleanly to `SCHEDULED_NEXT_SLOT` (no crash/error)
5. Quality gate failure (unfixable prohibited term) blocks publishing (`BLOCKED_QUALITY_GATE`)
"""
from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

STUDIO_DIR = Path(__file__).resolve().parent.parent
if str(STUDIO_DIR) not in sys.path:
    sys.path.insert(0, str(STUDIO_DIR))

from app import app, APP_VERSION
from services.ai_writing_studio import get_ai_draft
from services.control_dispatcher import run_auto_generate_and_publish
from services.project_media_resolver import resolve_project_media


# ---------------------------------------------------------------------------
# 1. Project slug -> real site photo URL & local path auto-matching
# ---------------------------------------------------------------------------
def test_project_media_resolver_matches_real_photos():
    media = resolve_project_media("daedae-lotte-castle-33py-remodeling", max_photos=3, run_preflight=False)
    assert media["ok"] is True
    assert media["matchedSlug"] == "daedae-lotte-castle-33py-remodeling"
    assert media["public_image_url"].startswith("https://woojin-total-housing.pages.dev/images/projects/")
    assert Path(media["local_image_path"]).exists()
    assert len(media["photos"]) >= 1
    assert media["aspect_ok_jpeg_url"]["ok"] is True
    assert 0.80 <= float(media["aspect_ok_jpeg_url"]["aspectRatio"]) <= 1.91

    # Fuzzy Korean title lookup also resolves the same project
    by_title = resolve_project_media("다대롯데캐슬몰운대 33평", max_photos=2, run_preflight=False)
    assert by_title["ok"] is True
    assert by_title["matchedSlug"] == "daedae-lotte-castle-33py-remodeling"


# ---------------------------------------------------------------------------
# 2 & 3. savedDraftIds integers + auto_publish=True FB/IG mock API & permalink
# ---------------------------------------------------------------------------
def test_auto_generate_and_publish_saves_int_ids_and_publishes_fb_ig():
    called_channels = []

    def fake_publish(**kwargs):
        ch = kwargs["channel"]
        called_channels.append((ch, kwargs.get("image_url"), kwargs.get("local_image_path")))
        if ch == "facebook":
            return {"ok": True, "postId": "fb_999001", "permalink": "https://www.facebook.com/fb_999001"}
        if ch == "instagram":
            return {"ok": True, "postId": "ig_888001", "permalink": "https://www.instagram.com/p/ig_888001/"}
        return {"ok": False, "error": "unexpected"}

    clean_drafts = {
        "instagram": {
            "title": "다대롯데캐슬몰운대 33평 리모델링",
            "body": "부산 사하구 다대롯데캐슬몰운대 33평 아파트 리모델링 시공 사례입니다. 부산 사상구 강변대로 570 D동 7호 우진토탈하우징 #부산인테리어 #사하구인테리어 #33평인테리어",
            "tags": ["부산인테리어", "사하구인테리어", "33평인테리어"],
        },
        "facebook": {
            "title": "다대롯데캐슬몰운대 33평 올수리",
            "body": "부산 사하구 다대롯데캐슬몰운대 33평 아파트 전체 리모델링 현장입니다. 현대L&C 창호와 LX하우시스 디아망 벽지로 마감했습니다.",
            "tags": ["부산인테리어", "우진토탈하우징"],
        },
        "blog": {
            "title": "부산 사하구 다대롯데캐슬몰운대 33평 아파트 리모델링 후기",
            "body": "부산 사하구 다대롯데캐슬몰운대 33평 아파트 리모델링 상세 시공기입니다. 부산 사상구 강변대로 570, D동 7호 우진토탈하우징 2층 쇼룸에서 자재를 직접 확인하실 수 있습니다.",
            "tags": ["부산인테리어", "사하구인테리어"],
        },
        "gbp": {
            "title": "다대롯데캐슬몰운대 33평 시공 완료",
            "body": "부산 사하구 다대롯데캐슬몰운대 33평 아파트 리모델링 완료 소식입니다. 사상구 2층 쇼룸에서 실물 자재 상담을 도와드립니다.",
            "tags": [],
        },
    }

    res = run_auto_generate_and_publish(
        project_slug_or_memo="daedae-lotte-castle-33py-remodeling",
        project_title="다대롯데캐슬몰운대 33평 올수리 리모델링",
        channels=["instagram", "facebook", "blog", "gbp"],
        auto_publish=True,
        publish_fn=fake_publish,
        cooldown_fn=lambda ch: {"blocked": False},
        drafts_override=clean_drafts,
    )

    assert res["ok"] is True
    # savedDraftIds must all be non-null positive integers
    for ch in ("instagram", "facebook", "blog", "gbp"):
        did = res["savedDraftIds"].get(ch)
        assert isinstance(did, int) and did > 0, f"{ch} draftId must be positive int, got {did}"
        stored = get_ai_draft(did)
        assert stored and stored["item"]["image_url"].startswith("https://woojin-total-housing.pages.dev/")
        assert stored["item"]["local_image_path"]

    # Facebook & Instagram auto-published with permalinks
    assert res["published"]["facebook"]["postId"] == "fb_999001"
    assert res["published"]["facebook"]["permalink"] == "https://www.facebook.com/fb_999001"
    assert res["published"]["instagram"]["postId"] == "ig_888001"
    assert res["published"]["instagram"]["permalink"] == "https://www.instagram.com/p/ig_888001/"
    assert len(called_channels) == 2

    # Blog & GBP stay READY_FOR_1CLICK (never auto-published)
    assert res["readyFor1Click"]["blog"]["status"] == "READY_FOR_1CLICK"
    assert res["readyFor1Click"]["gbp"]["status"] == "READY_FOR_1CLICK"


# ---------------------------------------------------------------------------
# 4. recovery_1perday cooldown exceeded -> SCHEDULED_NEXT_SLOT (no error)
# ---------------------------------------------------------------------------
def test_recovery_1perday_schedules_next_slot_instead_of_error():
    res = run_auto_generate_and_publish(
        project_slug_or_memo="daedae-lotte-castle-33py-remodeling",
        channels=["instagram", "facebook"],
        auto_publish=True,
        publish_fn=lambda **kw: (_ for _ in ()).throw(AssertionError("Should not publish when cooldown active")),
        cooldown_fn=lambda ch: {"blocked": True, "nextSlotAt": "2026-12-29 11:00 KST", "reason": "오늘 1편 발행 완료"},
        drafts_override={
            "instagram": {"title": "테스트", "body": "부산 사하구 33평 시공 사례 #부산인테리어", "tags": ["부산인테리어"]},
            "facebook": {"title": "테스트", "body": "부산 사하구 33평 아파트 리모델링 사례입니다.", "tags": []},
        },
    )
    assert res["ok"] is True
    assert res["scheduled"]["instagram"]["status"] == "SCHEDULED_NEXT_SLOT"
    assert res["scheduled"]["facebook"]["status"] == "SCHEDULED_NEXT_SLOT"
    assert len(res["published"]) == 0


# ---------------------------------------------------------------------------
# 5. Quality gate failure blocks publish (BLOCKED_QUALITY_GATE)
# ---------------------------------------------------------------------------
def test_quality_gate_failure_blocks_auto_publish():
    # Prohibited old branch name ("동래점") is NOT auto-replaced by typo map -> must block after 1 retry
    res = run_auto_generate_and_publish(
        project_slug_or_memo="daedae-lotte-castle-33py-remodeling",
        channels=["facebook"],
        auto_publish=True,
        publish_fn=lambda **kw: (_ for _ in ()).throw(AssertionError("Must not publish failing quality gate")),
        cooldown_fn=lambda ch: {"blocked": False},
        drafts_override={
            "facebook": {
                "title": "동래점 초특가 이벤트 무료견적",
                "body": "지금 바로 동래점 방문 시 초특가 이벤트 혜택을 드립니다.",
                "tags": [],
            }
        },
    )
    assert res["ok"] is True
    assert "facebook" in res["blocked"]
    assert res["blocked"]["facebook"]["status"] == "BLOCKED_QUALITY_GATE"
    assert len(res["published"]) == 0

    # Unified version check
    assert APP_VERSION == "v5.0.0"
    client = TestClient(app)
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["version"] == "v5.0.0"


# ---------------------------------------------------------------------------
# 6. YouTube longform routing & already-scheduled detection (never misclassify as shorts!)
# ---------------------------------------------------------------------------
def test_youtube_longform_preserved_and_already_scheduled_detected():
    res = run_auto_generate_and_publish(
        project_slug_or_memo="jangrim-28py-longform-ep01",
        project_title="롱폼 EP01 (장림 28평) — 화요일 오후 롱폼 발행 규칙 적용",
        channels=["youtube"],
        content_type="longform",
        auto_publish=True,
        drafts_override={
            "youtube_longform": {
                "title": "부산 사하구 28평 구축 아파트, 1등급 창호 포함 올리모델링 실제 견적 공개",
                "body": "부산 사하구 장림윌더하임 28평 올수리 실제 견적 4,550만 원대 공개",
                "tags": ["우진토탈하우징", "부산인테리어"],
            }
        },
        youtube_lookup_fn=lambda slug, is_longform: {
            "videoId": "0J0ZCv_zkAk",
            "url": "https://www.youtube.com/watch?v=0J0ZCv_zkAk",
            "studioUrl": "https://studio.youtube.com/video/0J0ZCv_zkAk/edit",
            "title": "장림윌더하임 28평",
            "publishAtUtc": "2026-12-29T05:17:00Z",
            "uploadedAtUtc": "2026-12-28T03:33:00Z",
            "isLongform": is_longform,
        },
    )
    assert res["ok"] is True
    assert "youtube_shorts" not in res["savedDraftIds"]
    assert "youtube_longform" in res["savedDraftIds"]
    assert "youtube_longform" in res["scheduled"]
    assert res["scheduled"]["youtube_longform"]["status"] == "ALREADY_SCHEDULED"
    assert res["scheduled"]["youtube_longform"]["videoId"] == "0J0ZCv_zkAk"
    assert res["scheduled"]["youtube_longform"]["contentType"] == "longform"
    assert "youtube_shorts" not in res["readyFor1Click"]
