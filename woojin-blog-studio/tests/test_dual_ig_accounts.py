from unittest.mock import patch

from services.oneclick_publisher import (
    check_facebook_cross_page_duplicate,
    execute_channel_publish,
    resolve_facebook_page_target,
    resolve_instagram_targets,
)


def test_resolve_instagram_targets_insilvan_only(monkeypatch):
    monkeypatch.setenv("IG_WOOJIN_HANDLE", "@dddd.toon")
    monkeypatch.setenv("META_IG_BUSINESS_ID_WOOJIN", "17841401941291738")
    monkeypatch.setenv("IG_INSILVAN_HANDLE", "@insil_van")
    monkeypatch.setenv("META_IG_BUSINESS_ID_INSILVAN", "17841473356926648")

    # Regardless of requested target, Instagram MUST route exclusively to @insil_van
    for req in (None, "woojin_totalhousing", "insil_van", "both"):
        targets = resolve_instagram_targets(req)
        assert len(targets) == 1
        assert targets[0]["key"] == "insil_van"
        assert targets[0]["handle"] == "@insil_van"
        assert targets[0]["ig_user_id"] == "17841473356926648"
        assert targets[0]["policy"] == "insil_van_only"


def test_execute_instagram_publishes_only_to_insilvan(monkeypatch):
    monkeypatch.setenv("IG_WOOJIN_HANDLE", "@dddd.toon")
    monkeypatch.setenv("META_IG_BUSINESS_ID_WOOJIN", "17841401941291738")
    monkeypatch.setenv("IG_INSILVAN_HANDLE", "@insil_van")
    monkeypatch.setenv("META_IG_BUSINESS_ID_INSILVAN", "17841473356926648")

    called_ids = []

    class FakeCollector:
        def __init__(self, ig_user_id=None, **kwargs):
            self.ig_user_id = ig_user_id

        def publish_image_post(self, image_url, caption):
            called_ids.append(self.ig_user_id)
            return {"ok": True, "postId": f"post-{self.ig_user_id}", "permalink": f"https://instagram.com/p/{self.ig_user_id}"}

    with (
        patch("services.oneclick_publisher.check_channel_cooldown", return_value={"ok": True, "blocked": False}),
        patch("services.oneclick_publisher.preflight_instagram_image_url", return_value={"ok": True}),
        patch("services.oneclick_publisher._record_publish_audit"),
        patch("collectors.instagram_collector.InstagramCollector", FakeCollector),
    ):
        res = execute_channel_publish(
            channel="instagram",
            body="부산 사상구 인테리어실무반 시공 안내입니다.\n\n1층 건자재 도소매 매장과 2층 쇼룸에서 직접 만나보세요.\n\n#부산인테리어 #인테리어실무반",
            image_url="https://woojin-total-housing.pages.dev/images/ig-covers/showroom-materials.jpg",
            ig_account="both",
            enhance_photo=False,
        )

    assert res["ok"] is True
    assert called_ids == ["17841473356926648"]
    assert len(res["accounts"]) == 1


def test_facebook_cross_page_duplicate_blocked_and_distinct_allowed(monkeypatch, tmp_path):
    db_file = str(tmp_path / "fb_dedup_test.db")
    monkeypatch.setenv("WOOJIN_STUDIO_DB_PATH", db_file)

    assert resolve_facebook_page_target("insilvan")["key"] == "insilvan"
    assert resolve_facebook_page_target("woojin")["key"] == "woojin"

    published_pages = []

    class FakeFbCollector:
        def __init__(self, *, page_key="insilvan", **kwargs):
            self.page_key = page_key

        def publish_post(self, message):
            published_pages.append(self.page_key)
            return {"ok": True, "id": f"fb-{self.page_key}-1"}

    body_a = (
        "부산 사상구 우진토탈하우징 32평 강마루 시공 후기입니다.\n\n"
        "동화마루 나투스진 그란데로 넓고 화사한 거실을 완성했습니다.\n\n"
        "1층 건자재 도소매 매장과 2층 쇼룸에서 상담 가능합니다.\n\n"
        "#부산인테리어 #강마루"
    )
    body_b = (
        "명지국제신도시 인테리어필름 리모델링 시공 사례입니다.\n\n"
        "영림 인테리어필름으로 주방 싱크대와 현관문을 새것처럼 바꿨습니다.\n\n"
        "사상구 감전동 2층 쇼룸에서 실물 샘플을 확인해 보세요.\n\n"
        "#부산인테리어필름 #우진토탈하우징"
    )

    with (
        patch("services.oneclick_publisher.check_channel_cooldown", return_value={"ok": True, "blocked": False}),
        patch("collectors.facebook_collector.FacebookCollector", FakeFbCollector),
    ):
        # 1. Publish Post A to 인테리어 실무반 -> OK
        r1 = execute_channel_publish(
            channel="facebook",
            fb_page="insilvan",
            project_slug="sasang-maru-32py",
            title="사상구 32평 동화마루 시공",
            body=body_a,
            enhance_photo=False,
        )
        assert r1["ok"] is True
        assert r1["fbPageKey"] == "insilvan"

        # 2. Attempt SAME project_slug OR SAME body on 우진토탈하우징 -> BLOCKED!
        r_dup_slug = execute_channel_publish(
            channel="facebook",
            fb_page="woojin",
            project_slug="sasang-maru-32py",
            title="다른 제목이어도 동일 현장",
            body=body_b,
            enhance_photo=False,
        )
        assert r_dup_slug["ok"] is False
        assert r_dup_slug["blocked"] is True
        assert r_dup_slug["reason"] == "BLOCKED_FB_CROSS_PAGE_DUPLICATE"

        r_dup_body = execute_channel_publish(
            channel="facebook",
            fb_page="woojin",
            project_slug="another-slug-99",
            title="사상구 32평 동화마루 시공",
            body=body_a,
            enhance_photo=False,
        )
        assert r_dup_body["ok"] is False
        assert r_dup_body["blocked"] is True
        assert r_dup_body["reason"] == "BLOCKED_FB_CROSS_PAGE_DUPLICATE"

        # 3. Publish DISTINCT Post B on 우진토탈하우징 -> OK!
        r2 = execute_channel_publish(
            channel="facebook",
            fb_page="woojin",
            project_slug="myeongji-film-34py",
            title="명지 인테리어필름 시공 사례",
            body=body_b,
            enhance_photo=False,
        )
        assert r2["ok"] is True
        assert r2["fbPageKey"] == "woojin"

    assert published_pages == ["insilvan", "woojin"]
    # Direct helper check confirms duplicate detection works cleanly
    chk = check_facebook_cross_page_duplicate(fb_page="insilvan", project_slug="myeongji-film-34py", body=body_b)
    assert chk["blocked"] is True
