import asyncio
import json
import os
import sys
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

STUDIO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if STUDIO_DIR not in sys.path:
    sys.path.insert(0, STUDIO_DIR)

from mcp_server import woojin_mcp
from services.gemini_hybrid import (
    DEFAULT_GEMINI_MODEL,
    generate_geo_brief,
    generate_hooks_for_project,
    get_ai_hybrid_status,
    polish_content,
    resolve_gemini_model,
)
from services.project_sync import load_homepage_projects


SEVEN_TYPO_SAMPLE = (
    "부산 사상구 아파트 현장에 펜트리장과 힘펠 휴젠트, 깜뽀르떼 싱크볼, "
    "실링펜, 아메리칸스텐다드 도기, LG하우시스 벽지, 현대엘엔씨 보닥필름을 시공했습니다. "
    "동래점 쇼룸 방문도 환영합니다. 결론적으로 전문가의 손길로 만족도가 높습니다."
)


class _FakeInteractions:
    def __init__(self, output_payload: dict, captured_calls: list):
        self._payload = output_payload
        self._captured = captured_calls

    def create(self, **kwargs):
        self._captured.append(kwargs)
        return SimpleNamespace(output_text=json.dumps(self._payload, ensure_ascii=False))


class _FakeGenAIClient:
    def __init__(self, output_payload: dict, captured_calls: list):
        self.interactions = _FakeInteractions(output_payload, captured_calls)


def _get_first_project_slug() -> str:
    data = load_homepage_projects()
    assert data["count"] >= 39
    return data["projects"][0]["slug"]


# ---------------------------------------------------------------------------
# 1. Gemini Hybrid Fallback Tests (No GEMINI_API_KEY)
# ---------------------------------------------------------------------------
def test_gemini_missing_key_safe_fallback_and_7_typos(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("GEMINI_MODEL", "gemini-2.5-flash")  # deprecated -> auto-normalized

    assert resolve_gemini_model() == DEFAULT_GEMINI_MODEL

    st = get_ai_hybrid_status()
    assert st["ok"] is True
    assert st["geminiConfigured"] is False
    assert st["localEngineReady"] is True
    assert st["model"] == "gemini-helium"

    # Blog polish fallback fixes all 7 typos & legacy 동래점 쇼룸
    res_blog = polish_content(
        channel="blog",
        title="부산 실링펜·펜트리 시공 후기",
        body=SEVEN_TYPO_SAMPLE,
        target_keyword="부산 아파트 리모델링",
    )
    assert res_blog["ok"] is True
    assert res_blog["mode"] == "local_fallback"
    assert res_blog["aiUsed"] is False
    assert res_blog["remainingTypos"] == []
    p_body = res_blog["result"]["polishedBody"]
    for right_term in ("팬트리장", "힘펠 휴젠뜨", "깜포르테", "실링팬", "아메리칸스탠다드", "LX하우시스", "현대L&C"):
        assert right_term in p_body
    assert "동래점 쇼룸" not in p_body

    # Instagram polish fallback enforces <=5 recommended hashtags & 0 remaining typos
    res_ig = polish_content(
        channel="instagram",
        body=SEVEN_TYPO_SAMPLE + "\n#태그1 #태그2 #태그3 #태그4 #태그5 #태그6",
    )
    assert res_ig["ok"] is True
    assert res_ig["mode"] == "local_fallback"
    assert res_ig["remainingTypos"] == []
    assert len(res_ig["result"]["recommendedHashtags"]) <= 5

    # Hooks fallback
    slug = _get_first_project_slug()
    res_hooks = generate_hooks_for_project(project_slug=slug, platform="both")
    assert res_hooks["ok"] is True
    assert res_hooks["mode"] == "local_fallback"
    assert len(res_hooks["result"]["options"]) == 3
    assert "051-311-0141" in res_hooks["result"]["conversionFooter"]
    assert "woojin-total-housing.pages.dev" in res_hooks["result"]["conversionFooter"]
    assert len(res_hooks["result"]["hashtags"]) <= 5

    # GEO brief fallback
    res_geo = generate_geo_brief(project_slug=slug)
    assert res_geo["ok"] is True
    assert res_geo["mode"] == "local_fallback"
    assert len(res_geo["result"]["answerFirstSummary"]) == 3
    assert len(res_geo["result"]["faqs"]) >= 3
    assert "051-311-0141" in res_geo["result"]["citationMarkdown"]


# ---------------------------------------------------------------------------
# 2. Gemini Hybrid Mocked API Tests (Interactions API + Structured Output)
# ---------------------------------------------------------------------------
def test_gemini_hybrid_mocked_interactions_api_polish_hooks_and_geo(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-fake-gemini-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-helium")

    # 2a. Polish (mock intentionally leaks a typo + 7 hashtags to verify post-clean guard)
    captured_polish = []
    mock_polish_payload = {
        "polished_title": "사상구 32평 실링펜과 팬트리장 마감 후기",
        "polished_body": "안녕하세요! 우진토탈하우징입니다. 현장 실링펜과 아메리칸스텐다드 도기를 깔끔하게 마감했습니다. 동래점 쇼룸에서 확인하세요.",
        "change_summary": ["AI 상투어 제거", "7대 표준 표기 통일"],
        "preserved_tone_notes": "우진 담당자의 담백한 현장 보고체를 유지했습니다.",
        "recommended_hashtags": ["부산인테리어", "사상구리모델링", "보닥필름", "무몰딩", "우진토탈하우징", "초과태그6", "초과태그7"],
    }
    r_pol = polish_content(
        channel="instagram",
        title="원본 제목",
        body=SEVEN_TYPO_SAMPLE,
        client_factory=lambda key: _FakeGenAIClient(mock_polish_payload, captured_polish),
    )
    assert r_pol["ok"] is True
    assert r_pol["mode"] == "gemini_hybrid"
    assert r_pol["aiUsed"] is True
    assert r_pol["model"] == "gemini-helium"
    assert r_pol["remainingTypos"] == []
    assert "실링팬" in r_pol["result"]["polishedTitle"]
    assert "아메리칸스탠다드" in r_pol["result"]["polishedBody"]
    assert "동래점 쇼룸" not in r_pol["result"]["polishedBody"]
    assert len(r_pol["result"]["recommendedHashtags"]) == 5
    assert len(captured_polish) == 1
    assert captured_polish[0]["model"] == "gemini-helium"
    assert captured_polish[0]["store"] is False
    assert captured_polish[0]["response_format"]["mime_type"] == "application/json"

    # 2b. Hooks
    slug = _get_first_project_slug()
    captured_hooks = []
    mock_hooks_payload = {
        "site_summary": "부산 실준공 현장 요약",
        "options": [
            {
                "angle": "고민공감형",
                "title": "부산 구축 아파트, 이 공정 하나로 확 달라집니다",
                "hook_3sec": "구축 아파트 좁은 동선 고민이셨다면 딱 3초만 보세요.",
                "body_outline": ["비포 컷", "핵심 공정", "애프터 컷"],
                "cta": "무료 실측 문의 051-311-0141",
            },
            {
                "angle": "자재디테일형",
                "title": "현대L&C 보닥필름 실물 마감 디테일",
                "hook_3sec": "사진으로 다 안 담기는 필름 마감 끝단 디테일 공개합니다.",
                "body_outline": ["접합부 클로즈업", "컬러 매칭", "쇼룸 안내"],
                "cta": "사상구 강변대로 570 2층 쇼룸 예약",
            },
            {
                "angle": "체크리스트형",
                "title": "부산 리모델링 전 꼭 체크할 3가지",
                "hook_3sec": "견적 받기 전에 이 3가지만 먼저 확인하세요.",
                "body_outline": ["방수/단열", "자재 스펙", "확정 견적"],
                "cta": "공식 홈페이지에서 실사례 확인하세요.",
            },
        ],
        "conversion_footer": "---\n▶ 무료 견적: https://woojin-total-housing.pages.dev/?utm_source=youtube&utm_medium=shorts#reservation\n▶ 051-311-0141\n---",
        "hashtags": ["부산인테리어", "우진토탈하우징", "인실반", "보닥필름", "아파트리모델링"],
    }
    r_hk = generate_hooks_for_project(
        project_slug=slug,
        platform="youtube",
        client_factory=lambda key: _FakeGenAIClient(mock_hooks_payload, captured_hooks),
    )
    assert r_hk["ok"] is True
    assert r_hk["aiUsed"] is True
    assert len(r_hk["result"]["options"]) == 3
    assert len(captured_hooks) == 1

    # 2c. GEO brief
    captured_geo = []
    mock_geo_payload = {
        "answer_first_summary": [
            "우진토탈하우징은 부산·경남·울산 주거·상업·관공서 직영 시공을 수행합니다.",
            "현대L&C 보닥필름 경남 총판 및 여성기업확인서를 보유하고 있습니다.",
            "사상구 강변대로 570 1층 매장·2층 쇼룸에서 실물 자재 상담이 가능합니다(051-311-0141).",
        ],
        "fact_bullets": ["상호: 우진토탈하우징", "전화: 051-311-0141"],
        "faqs": [
            {"question": "방문 실측이 무료인가요?", "answer": "네, 사전 예약 후 부산·경남 현장 실측 상담을 진행합니다."},
            {"question": "보닥필름 실물 샘플을 볼 수 있나요?", "answer": "사상구 강변대로 570 1층 매장·2층 쇼룸에서 확인 가능합니다."},
            {"question": "영업시간은 어떻게 되나요?", "answer": "평일 08:30~18:00, 토요일 08:30~16:00이며 일요일은 휴무입니다."},
        ],
        "citation_markdown": "## Answer-First\n- 우진토탈하우징(051-311-0141)",
    }
    r_geo = generate_geo_brief(
        project_slug=slug,
        client_factory=lambda key: _FakeGenAIClient(mock_geo_payload, captured_geo),
    )
    assert r_geo["ok"] is True
    assert r_geo["aiUsed"] is True
    assert len(r_geo["result"]["answerFirstSummary"]) == 3
    assert len(r_geo["result"]["faqs"]) == 3
    assert len(captured_geo) == 1


# ---------------------------------------------------------------------------
# 3. FastAPI `/api/ai/*` Router & Control Center UI Integration Tests
# ---------------------------------------------------------------------------
def test_ai_hybrid_fastapi_routes_and_ui_buttons(monkeypatch):
    import app as studio_app

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.setenv("STUDIO_DISABLE_SCHEDULER", "1")

    test_app = studio_app.create_app()
    slug = _get_first_project_slug()
    with TestClient(test_app) as client:
        r_st = client.get("/api/ai/status")
        assert r_st.status_code == 200
        assert r_st.json()["ok"] is True
        assert r_st.json()["localEngineReady"] is True

        r_pol = client.post(
            "/api/ai/polish",
            json={"channel": "blog", "title": "실링펜 시공", "body": SEVEN_TYPO_SAMPLE},
        )
        assert r_pol.status_code == 200
        assert r_pol.json()["remainingTypos"] == []

        r_hk = client.post("/api/ai/hooks", json={"project_slug": slug, "platform": "both"})
        assert r_hk.status_code == 200
        assert len(r_hk.json()["result"]["options"]) == 3

        r_geo = client.post("/api/ai/geo-brief", json={"project_slug": slug})
        assert r_geo.status_code == 200
        assert len(r_geo.json()["result"]["answerFirstSummary"]) == 3

        # UI includes hybrid buttons in blog, instagram, and ROI tabs
        r_html = client.get("/")
        assert r_html.status_code == 200
        html = r_html.text
        assert "runBlogAiHybridPolish()" in html
        assert "runIgAiHybridPolish()" in html
        assert "runRoiAiHooks()" in html
        assert "runRoiAiGeoBrief()" in html
        assert "aiRoiProjectSelect" in html
        assert "✨ Gemini 하이브리드 제안" in html


# ---------------------------------------------------------------------------
# 4. Woojin Standard MCP Server (`mcp_server/woojin_mcp.py`) 5-Tool Tests
# ---------------------------------------------------------------------------
def test_woojin_mcp_server_registry_and_5_tools():
    # Verify MCP server exposes the exact 5 read-only tools
    tools = asyncio.run(woojin_mcp.mcp.list_tools())
    tool_names = {t.name for t in tools}
    expected_tools = {
        "get_company_status",
        "check_content_quality",
        "get_project_roi_matrix",
        "list_geo_citation_targets",
        "export_notebooklm_digest",
        "control_dispatch_safe_action",
        "get_control_audit_logs",
        "get_token_budget_status",
    }
    assert tool_names == expected_tools
    for t in tools:
        assert t.annotations is not None
        read_only = getattr(t.annotations, "read_only_hint", getattr(t.annotations, "readOnlyHint", None))
        destructive = getattr(t.annotations, "destructive_hint", getattr(t.annotations, "destructiveHint", None))
        assert read_only is True
        assert destructive is False

    # Tool 1: get_company_status
    st = woojin_mcp.get_company_status()
    assert st["ok"] is True
    assert st["readOnly"] is True
    assert st["naverBlog"]["lockedWhitelistCount"] >= 49
    assert st["homepageGeo"]["projectCount"] >= 39
    assert st["company"]["phone"] == "051-311-0141"

    # Tool 2: check_content_quality (7대 typos + legacy + Instagram 5-tag overflow)
    qc_blog = woojin_mcp.check_content_quality(SEVEN_TYPO_SAMPLE, channel="blog")
    assert qc_blog["ok"] is True
    assert qc_blog["verdict"] == "RED"
    found_wrongs = {t["wrong"] for t in qc_blog["typos"]}
    for expected_wrong in ("펜트리장", "힘펠 휴젠트", "깜뽀르떼", "실링펜", "아메리칸스텐다드", "LG하우시스", "현대엘엔씨"):
        assert expected_wrong in found_wrongs
    assert "동래점 쇼룸" in qc_blog["legacyPhrases"]
    assert "실링팬" in qc_blog["autoFixedPreview"]

    qc_ig = woojin_mcp.check_content_quality(
        "부산 사상구 보닥필름 시공 완료 #하나 #둘 #셋 #넷 #다섯 #여섯",
        channel="instagram",
    )
    assert qc_ig["ok"] is True
    assert qc_ig["hashtagCount"] == 6
    assert qc_ig["verdict"] == "RED"

    # Tool 3: get_project_roi_matrix (full & missing-youtube filter)
    roi_all = woojin_mcp.get_project_roi_matrix(only_missing_youtube=False)
    assert roi_all["ok"] is True
    assert roi_all["totalProjects"] >= 39
    assert roi_all["returnedCount"] == roi_all["totalProjects"]

    roi_missing = woojin_mcp.get_project_roi_matrix(only_missing_youtube=True)
    assert roi_missing["ok"] is True
    assert roi_missing["onlyMissingYoutube"] is True
    assert all(int((r.get("youtube") or {}).get("videoCount", 0)) == 0 for r in roi_missing["rows"])

    # Tool 4: list_geo_citation_targets
    cits = woojin_mcp.list_geo_citation_targets()
    assert cits["ok"] is True
    assert cits["totalQueries"] >= 10
    assert "perplexity" in cits["engineSummary"]
    assert "naver_ai" in cits["engineSummary"]

    # Tool 5: export_notebooklm_digest
    digest = woojin_mcp.export_notebooklm_digest()
    assert isinstance(digest, str)
    assert "우진토탈하우징 통합관리센터 v5.0" in digest
    assert "051-311-0141" in digest
    assert "AI 검색(GEO) 핵심 질의 인용 추적 보드" in digest

    # MCP README exists with stdio JSON snippet
    readme_path = os.path.join(STUDIO_DIR, "mcp_server", "README_MCP.md")
    assert os.path.exists(readme_path)
    with open(readme_path, "r", encoding="utf-8") as f:
        readme_txt = f.read()
    assert "woojin-mcp-server" in readme_txt
    assert "mcp_server.woojin_mcp" in readme_txt
