import os
from unittest.mock import patch

from services.oneclick_publisher import execute_channel_publish, resolve_instagram_targets


def test_resolve_instagram_targets_dual(monkeypatch):
    monkeypatch.setenv("IG_WOOJIN_HANDLE", "@woojin_totalhousing")
    monkeypatch.setenv("META_IG_BUSINESS_ID_WOOJIN", "17841401941291738")
    monkeypatch.setenv("IG_INSILVAN_HANDLE", "@insil_van")
    monkeypatch.setenv("META_IG_BUSINESS_ID_INSILVAN", "17841473356926648")

    default_t = resolve_instagram_targets()
    assert len(default_t) == 1
    assert default_t[0]["key"] == "woojin_totalhousing"
    assert default_t[0]["ig_user_id"] == "17841401941291738"

    insil_t = resolve_instagram_targets("insil_van")
    assert len(insil_t) == 1
    assert insil_t[0]["key"] == "insil_van"
    assert insil_t[0]["ig_user_id"] == "17841473356926648"

    both_t = resolve_instagram_targets("both")
    assert [a["key"] for a in both_t] == ["woojin_totalhousing", "insil_van"]


def test_execute_instagram_both_accounts(monkeypatch):
    monkeypatch.setenv("IG_WOOJIN_HANDLE", "@woojin_totalhousing")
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
            body="부산 사상구 우진토탈하우징 시공 안내입니다.\n\n1층 건자재 도소매 매장과 2층 쇼룸에서 직접 만나보세요.\n\n#부산인테리어 #우진토탈하우징",
            image_url="https://woojin-total-housing.pages.dev/images/ig-covers/showroom-materials.jpg",
            ig_account="both",
            enhance_photo=False,
        )

    assert res["ok"] is True
    assert called_ids == ["17841401941291738", "17841473356926648"]
    assert len(res["accounts"]) == 2
