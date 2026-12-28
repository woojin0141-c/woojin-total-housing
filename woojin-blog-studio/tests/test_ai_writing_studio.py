import json
import os
import re
import sys
from types import SimpleNamespace

from fastapi.testclient import TestClient

STUDIO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if STUDIO_DIR not in sys.path:
    sys.path.insert(0, STUDIO_DIR)

from app import create_app
from core.db import get_conn
from services.ai_writing_studio import (
    delete_ai_draft,
    generate_blog_draft,
    generate_channel_draft,
    generate_facebook_draft,
    generate_multi_channel_draft,
)
from services.gemini_hybrid import test_gemini_connection as probe_gemini_connection
from services.project_sync import load_homepage_projects


class _FakeInteractions:
    def __init__(self, payload: dict):
        self._payload = payload

    def create(self, **kwargs):
        if "response_format" not in kwargs:
            return SimpleNamespace(output_text="OK")
        return SimpleNamespace(output_text=json.dumps(self._payload, ensure_ascii=False))


class _FakeClient:
    def __init__(self, payload: dict):
        self.interactions = _FakeInteractions(payload)


def _sample_slug() -> str:
    data = load_homepage_projects()
    assert data["count"] >= 39
    return data["projects"][0]["slug"]


def test_ai_status_and_connection_ping(monkeypatch):
    os.environ["STUDIO_DISABLE_SCHEDULER"] = "1"
    app = create_app()
    with TestClient(app) as client:
        r = client.get("/api/ai/status")
        assert r.status_code == 200
        d = r.json()
        assert d["ok"] is True
        assert "configured" in d
        assert d["mode"] in ("gemini_live", "local_fallback")
        for ch in ("blog", "facebook", "instagram", "youtube", "gbp", "geo"):
            assert ch in d["supported_channels"]

    # Mocked connection test
    monkeypatch.setenv("GEMINI_API_KEY", "fake-key-for-unit-test")
    ping = probe_gemini_connection(client_factory=lambda _k: _FakeClient({}))
    assert ping["ok"] is True
    assert ping["mode"] == "gemini_live"
    assert ping["reply"] == "OK"

    # Missing key safe fallback
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    ping_no_key = probe_gemini_connection()
    assert ping_no_key["ok"] is False
    assert ping_no_key["mode"] == "local_fallback"


def test_blog_draft_local_fallback_and_mocked_gemini_and_locked_49_intact(monkeypatch):
    conn = get_conn()
    locked_before = conn.execute("SELECT COUNT(*) FROM posts WHERE is_locked = 1").fetchone()[0]
    conn.close()
    assert locked_before >= 49

    slug = _sample_slug()

    # 1) Local fallback mode (no keys)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    res_fb = generate_blog_draft(
        project_slug=slug,
        region="부산 사상구",
        pyeong="34평형",
        main_keywords=["부산 사상구 인테리어", "34평 리모델링"],
        field_notes="현대리바트 M100, 백조씽크 깜포르테, 600각 포세린",
        photo_count=25,
        signature_variant="auto",
    )
    assert res_fb["ok"] is True
    assert res_fb["mode"] == "local_fallback"
    assert len(res_fb["title_candidates"]) == 3
    assert 7 <= len(res_fb["tags"]) <= 8
    qr = res_fb["quality_report"]
    assert qr["passed"] is True
    assert qr["typos"] == []
    assert qr["bannedDefensive"] == []
    assert qr["photoMarkersCount"] >= 20
    assert 2200 <= qr["charCountNoSpace"] <= 3700
    assert len(re.findall(r"https?://\S+", res_fb["body"])) == 1

    # 2) Mocked Gemini response leaking typos & banned phrases -> double-blocked & cleaned
    monkeypatch.setenv("GEMINI_API_KEY", "fake-key-for-unit-test")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    mock_blog_payload = {
        "title_candidates": [
            "부산 사상구 34평 실링펜·펜트리 시공 후기",
            "최저가 해운대 로드숍 비교 없는 사상구 리모델링",
            "아메리칸스텐다드 욕실과 LG하우시스 벽지 마감",
        ],
        "body": (
            "부산 사상구 34평 현장입니다. 동래점 쇼룸과 해운대 로드숍, 임대료 거품, 아버지, 2세 경영인, 올라운더 표현과 "
            "펜트리장, 힘펠 휴젠트, 깜뽀르떼, 실링펜, 아메리칸스텐다드, LG하우시스, 현대엘엔씨, 전문가의 손길, 결론적으로 "
            "표현이 섞여 있어도 모두 정제됩니다.\n\n"
            + "\n\n".join(f"[사진 삽입 가이드 {i:02d}: 마감 컷 {i}]" for i in range(1, 23))
        ),
        "tags": ["부산인테리어", "우진토탈하우징", "실링펜", "펜트리", "보닥필름", "현대리바트", "LX하우시스", "사상구인테리어"],
    }
    res_gm = generate_blog_draft(
        project_slug=slug,
        photo_count=22,
        client_factory=lambda _k: _FakeClient(mock_blog_payload),
    )
    assert res_gm["ok"] is True
    assert res_gm["mode"] == "gemini_live"
    body_out = res_gm["body"]
    for right_term in ("팬트리장", "힘펠 휴젠뜨", "깜포르테", "실링팬", "아메리칸스탠다드", "LX하우시스", "현대L&C"):
        assert right_term in body_out
    for banned in ("동래점 쇼룸", "해운대 로드숍", "임대료 거품", "2세 경영인", "올라운더", "전문가의 손길", "결론적으로"):
        assert banned not in body_out
    assert res_gm["quality_report"]["typos"] == []

    # Verify locked 49+ posts untouched
    conn = get_conn()
    locked_after = conn.execute("SELECT COUNT(*) FROM posts WHERE is_locked = 1").fetchone()[0]
    conn.close()
    assert locked_after == locked_before


def test_facebook_and_all_channels_quality_gates(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    slug = _sample_slug()

    # Facebook draft
    fb = generate_facebook_draft(
        project_slug=slug,
        post_type="case_story",
        field_notes="실링펜과 펜트리장, 깜뽀르떼 시공",
        cta_target="estimate",
    )
    assert fb["ok"] is True
    assert "utm_source=facebook" in fb["cta_block"]
    assert "#shorts" not in fb["full_copy"].lower()
    assert 3 <= len(fb["hashtags"]) <= 5
    assert fb["first_comment"]
    assert fb["quality_report"]["passed"] is True
    assert fb["quality_report"]["typos"] == []
    assert "실링팬" in fb["full_copy"]
    assert "깜포르테" in fb["full_copy"]

    # Instagram draft (no unclickable raw URLs; guide to profile bio link)
    ig = generate_channel_draft(channel="instagram", project_slug=slug)
    assert ig["ok"] is True
    assert len(ig["hashtags"]) <= 5
    assert "프로필 상단 링크" in ig["full_copy"]
    assert "https://" not in ig["body"]
    assert "#shorts" not in ig["full_copy"].lower()
    assert ig["quality_report"]["passed"] is True

    # GBP draft — strictly zero phone numbers & zero URLs in body
    gbp = generate_channel_draft(
        channel="gbp",
        project_slug=slug,
        field_notes="전화 051-311-0141 링크 https://woojin-total-housing.pages.dev/estimate 테스트",
    )
    assert gbp["ok"] is True
    assert not re.search(r"0\d{1,2}-\d{3,4}-\d{4}", gbp["body"])
    assert "http://" not in gbp["body"] and "https://" not in gbp["body"]
    assert gbp["quality_report"]["passed"] is True

    # YouTube Shorts & Longform UTMs
    yt_s = generate_channel_draft(channel="youtube_shorts", project_slug=slug)
    assert yt_s["ok"] is True
    assert "utm_source=youtube&utm_medium=shorts#reservation" in yt_s["full_copy"]

    yt_l = generate_channel_draft(channel="youtube_longform", project_slug=slug)
    assert yt_l["ok"] is True
    assert "utm_source=youtube&utm_medium=longform" in yt_l["full_copy"]
    assert len(yt_l["title_candidates"]) == 3
    assert len(yt_l["chapters"]) >= 3


def test_multi_channel_batch_and_drafts_vault_crud(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    os.environ["STUDIO_DISABLE_SCHEDULER"] = "1"
    slug = _sample_slug()

    multi = generate_multi_channel_draft(
        channels=["blog", "facebook", "instagram", "youtube_shorts", "gbp", "geo"],
        project_slug=slug,
        field_notes="보닥필름 톤통일, 9mm 문선",
    )
    assert multi["ok"] is True
    assert set(multi["channelsGenerated"]) == {"blog", "facebook", "instagram", "youtube_shorts", "gbp", "geo"}

    app = create_app()
    with TestClient(app) as client:
        # Save draft
        r_save = client.post(
            "/api/ai/drafts",
            json={
                "channel": "facebook",
                "project_slug": slug,
                "topic": "pytest 페이스북 초안 테스트",
                "title": "pytest 페이스북 초안",
                "body": multi["drafts"]["facebook"]["full_copy"],
                "tags": multi["drafts"]["facebook"]["hashtags"],
                "first_comment": multi["drafts"]["facebook"]["first_comment"],
                "mode": "local_fallback",
            },
        )
        assert r_save.status_code == 200
        draft_id = r_save.json()["item"]["id"]

        # List & search draft
        r_list = client.get("/api/ai/drafts?channel=facebook&q=pytest")
        assert r_list.status_code == 200
        assert any(it["id"] == draft_id for it in r_list.json()["items"])

        # Get single draft
        r_get = client.get(f"/api/ai/drafts/{draft_id}")
        assert r_get.status_code == 200
        assert r_get.json()["item"]["channel"] == "facebook"

        # Polish extended channels (facebook & gbp)
        r_pol_fb = client.post(
            "/api/ai/polish",
            json={"channel": "facebook", "body": "실링펜과 펜트리 시공 완료! 051-311-0141"},
        )
        assert r_pol_fb.status_code == 200
        assert "실링팬" in r_pol_fb.json()["result"]["polishedBody"]

        # Delete draft
        r_del = client.delete(f"/api/ai/drafts/{draft_id}")
        assert r_del.status_code == 200
        assert r_del.json()["deleted"] is True

        # Verify UI contains tab11 & Gemini status badge
        r_idx = client.get("/")
        assert r_idx.status_code == 200
        assert 'id="geminiLiveBadge"' in r_idx.text
        assert 'id="tab11"' in r_idx.text
        assert "ai_writing_studio.js" in r_idx.text


def test_multi_ai_engine_manager_auto_routing_placeholder_and_chained_fallback(monkeypatch):
    from services.ai_engine_manager import build_engine_chain, get_engines_snapshot

    # 1) Placeholder keys must be auto-disabled and NEVER exposed in /api/ai/engines
    monkeypatch.setenv("GEMINI_API_KEY", "your_key_here")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-valid-mock-key-12345")
    monkeypatch.setenv("OPENAI_API_KEY", "   ")
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)

    snap = get_engines_snapshot()
    assert snap["gemini"]["enabled"] is False
    assert snap["claude"]["enabled"] is True
    assert snap["openai"]["enabled"] is False

    # Verify API response never leaks any key value
    os.environ["STUDIO_DISABLE_SCHEDULER"] = "1"
    app = create_app()
    with TestClient(app) as client:
        r_eng = client.get("/api/ai/engines")
        assert r_eng.status_code == 200
        raw_txt = r_eng.text
        assert "sk-ant-valid-mock-key" not in raw_txt
        assert "your_key_here" not in raw_txt
        assert r_eng.json()["default_engine"] == "claude"

    # 2) Auto routing priority when both Gemini & Claude are enabled
    monkeypatch.setenv("GEMINI_API_KEY", "AIzaMockGeminiValidKey987654321")
    assert build_engine_chain("auto", "blog_draft")[0] == "claude"
    assert build_engine_chain("auto", "facebook_draft")[0] == "gemini"
    assert build_engine_chain("gemini", "blog_draft")[0] == "gemini"
    assert build_engine_chain("local_fallback", "blog_draft") == []

    # 3) Chained fallback: Claude fails HTTP 500 -> automatically falls back to Gemini
    def _failing_claude_post(*args, **kwargs):
        return SimpleNamespace(status_code=500, json=lambda: {"error": "overloaded"})

    mock_fb_payload = {
        "hook_line": "사상구 34평 실준공 핵심 정리",
        "body": "현대L&C 보닥필름과 현대리바트 주방으로 정돈한 현장입니다.",
        "hashtags": ["부산인테리어", "우진토탈하우징", "사상구인테리어"],
        "first_comment": "1분 셀프 견적은 프로필 링크에서 확인하세요.",
    }
    res = generate_facebook_draft(
        engine="claude",
        project_slug=_sample_slug(),
        http_post=_failing_claude_post,
        client_factory=lambda _k: _FakeClient(mock_fb_payload),
    )
    assert res["ok"] is True
    assert res["requested_engine"] == "claude"
    assert res["used_engine"] == "gemini"
    assert "claude" in res["fallback_reason"]
