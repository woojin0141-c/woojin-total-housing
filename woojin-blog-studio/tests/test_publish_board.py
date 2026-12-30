import pytest
from fastapi.testclient import TestClient

from app import app
from services.ai_writing_studio import save_ai_draft


client = TestClient(app)


def test_publish_board_snapshot_and_chat_intent():
    r = client.get("/api/control/publish-board")
    assert r.status_code == 200
    d = r.json()
    assert d["ok"] is True
    assert "todayKst" in d
    assert isinstance(d["platforms"], list)
    assert isinstance(d["inProgress"], list)
    assert isinstance(d["todayItems"], list)
    assert isinstance(d["todayPublished"], list)
    assert "counts" in d

    rc = client.post("/api/control/chat", json={"command": "오늘 발행 현황", "source": "pytest"})
    assert rc.status_code == 200
    dc = rc.json()
    assert dc["ok"] is True
    assert dc["action"] == "get_publish_board"
    msg = dc.get("message") or (dc.get("data") or {}).get("message", "")
    assert "발행 현황" in msg


def test_publish_board_blog_manual_only_and_fb_toggle_dry_run():
    # Create temporary blog & facebook drafts
    sv_blog = save_ai_draft(
        channel="blog",
        project_slug="busan-kitchen-remodeling-livart-sink-guide",
        topic="테스트 주방 블로그",
        title="테스트 주방 블로그 제목",
        body="안녕하세요! 우진디자인입니다.\n\n테스트 본문입니다.",
        tags=["부산주방리모델링", "우진토탈하우징"],
        meta={"scheduled_date": "2099-01-01", "rank": 99},
    )
    blog_id = sv_blog["id"]

    sv_fb = save_ai_draft(
        channel="facebook",
        project_slug="busan-kitchen-remodeling-livart-sink-guide",
        topic="테스트 주방 페북",
        title="테스트 주방 페북 제목",
        body="부산 사상구 강변대로 570 우진토탈하우징 주방 리모델링 안내입니다.",
        tags=["우진토탈하우징", "부산주방리모델링"],
        meta={"scheduled_date": "2099-01-01", "rank": 99},
    )
    fb_id = sv_fb["id"]

    try:
        # 1) Naver Blog auto-publish toggle must be hard-blocked
        rt_blog = client.post(f"/api/control/publish-board/toggle-auto/{blog_id}", json={"enabled": True})
        assert rt_blog.status_code == 200
        assert rt_blog.json()["ok"] is False
        assert rt_blog.json()["blocked"] is True

        # 2) Naver Blog publish endpoint must return manualOnly=True (never auto-publish)
        rp_blog = client.post(f"/api/control/publish-board/publish/{blog_id}")
        assert rp_blog.status_code == 200
        pb = rp_blog.json()
        assert pb["ok"] is True
        assert pb["manualOnly"] is True
        assert "richHtml" in pb and len(pb["richHtml"]) > 10

        # 3) Facebook auto-publish toggle ON/OFF works
        rt_fb_on = client.post(f"/api/control/publish-board/toggle-auto/{fb_id}", json={"enabled": True})
        assert rt_fb_on.status_code == 200
        assert rt_fb_on.json()["ok"] is True
        assert rt_fb_on.json()["autoPublish"] is True

        rt_fb_off = client.post(f"/api/control/publish-board/toggle-auto/{fb_id}", json={"enabled": False})
        assert rt_fb_off.status_code == 200
        assert rt_fb_off.json()["autoPublish"] is False

        # 4) Facebook dry-run publish succeeds and maps guide slug to real project slug
        rp_fb = client.post(f"/api/control/publish-board/publish/{fb_id}?dry_run=true")
        assert rp_fb.status_code == 200
        pfb = rp_fb.json()
        assert pfb["ok"] is True
        assert pfb["dryRun"] is True
        assert pfb["mappedProjectSlug"] == "busan-saha-jangrim-wilderheim-28py-remodeling"
    finally:
        client.delete(f"/api/ai/drafts/{blog_id}")
        client.delete(f"/api/ai/drafts/{fb_id}")
