"""
Integration tests for Control Center v6.0 Logic & Knowledge Hub Upgrade:
1. Unified MD Knowledge Hub indexing, search, traversal block, and 2026-2027 GEO RAG injection
2. Multi-AI Engine runtime 401/429 Circuit Breaker routing
3. Shorts Director v6 accurate room classification (vanity != kitchen, kitchen faucet != bathroom)
4. 8-point Deep Self-Check + @insil_van-only policy hygiene (zero stale @dddd.toon in UI/API)
"""
from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

STUDIO_DIR = Path(__file__).resolve().parent.parent
if str(STUDIO_DIR) not in sys.path:
    sys.path.insert(0, str(STUDIO_DIR))

import app as studio_app
from services.ai_engine_manager import (
    _get_engine_circuit_status,
    _record_engine_failure,
    _record_engine_success,
    reset_engine_circuit,
)
from services.knowledge_hub import (
    build_ai_context_injection,
    get_knowledge_hub_summary,
    read_knowledge_doc,
    search_knowledge_hub,
)
from services.shorts_v6_engine import classify_room_accurate


def test_knowledge_hub_indexes_all_md_and_blocks_traversal():
    summary = get_knowledge_hub_summary(force=True)
    assert summary["ok"] is True
    assert summary["totalDocs"] >= 50
    assert summary["coreKnowledgeDocs"] >= 15
    assert summary["projectCaseDocs"] >= 35
    assert len(summary["geoBestPractices"]) >= 5

    res = search_knowledge_hub("우진", limit=10)
    assert res["ok"] is True
    assert len(res["items"]) >= 1

    # Traversal guard MUST block outside repo or non-md files
    assert read_knowledge_doc("../secrets/.env") is None
    assert read_knowledge_doc("woojin-blog-studio/.env") is None
    assert read_knowledge_doc("../../etc/passwd") is None
    doc = read_knowledge_doc("AGENTS.md")
    assert doc is not None and doc["ok"] is True and len(doc["content"]) > 100

    ctx = build_ai_context_injection("부산 사상구 34평 욕실 리모델링")
    assert "2026–2027 GEO" in ctx
    assert "@insil_van" in ctx


def test_ai_engine_circuit_breaker_trips_and_recovers(monkeypatch):
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    reset_engine_circuit()
    try:
        assert _get_engine_circuit_status("openai")["circuitStatus"] == "healthy"
        _record_engine_failure("openai", "OpenAI API HTTP 401 Unauthorized")
        st = _get_engine_circuit_status("openai")
        assert st["circuitStatus"] == "cooldown_auth"
        assert st["cooldownRemainingSec"] > 0

        _record_engine_failure("gemini", "HTTP 429 quota exceeded")
        assert _get_engine_circuit_status("gemini")["circuitStatus"] == "cooldown_quota"

        _record_engine_success("openai")
        assert _get_engine_circuit_status("openai")["circuitStatus"] == "healthy"
    finally:
        reset_engine_circuit()


def test_shorts_v6_accurate_room_classification():
    assert classify_room_accurate("대리석 상판과 깔끔한 수납장이 돋보이는 모던한 맞춤 화장대") == "드레스룸·화장대"
    assert classify_room_accurate("미니멀한 무광 거위목 주방 수전과 사각 스테인리스 싱크볼") == "주방·싱크대"
    assert classify_room_accurate("명지 퀸덤 욕실 리모델링 완료 후 매립욕실장과 젠다이") == "욕실·화장실"
    assert classify_room_accurate("철거 전 기존 거실", is_before=True) == "시공전(BEFORE)"


def test_v6_control_center_endpoints_and_insilvan_hygiene(monkeypatch):
    monkeypatch.setenv("STUDIO_DISABLE_SCHEDULER", "1")
    test_app = studio_app.create_app()
    with TestClient(test_app) as client:
        r_html = client.get("/")
        assert r_html.status_code == 200
        assert "@dddd.toon" not in r_html.text
        assert "@insil_van" in r_html.text
        assert "knowledgeHubCard" in r_html.text
        assert "v6DirectorWorkbench" in r_html.text

        r_ig = client.get("/api/publish/ig-accounts")
        assert r_ig.status_code == 200
        assert r_ig.json()["defaultAccount"] == "insil_van"

        r_kh = client.get("/api/center/knowledge/summary")
        assert r_kh.status_code == 200
        assert r_kh.json()["totalDocs"] >= 50

        r_ks = client.get("/api/center/knowledge/search?q=GEO")
        assert r_ks.status_code == 200
        assert r_ks.json()["ok"] is True

        r_bad_doc = client.get("/api/center/knowledge/doc?rel_path=../.env")
        assert r_bad_doc.status_code == 404

        r_sc = client.get("/api/center/self-check")
        assert r_sc.status_code == 200
        sc = r_sc.json()
        assert sc["version"] == "6.0.0"
        assert sc["total"] == 8
        assert "knowledgeHub" in sc

        # Self-Evolution 4-stage cycle + status persistence
        r_ev_run = client.post("/api/center/evolution/run", json={"probe_ai": False, "trigger": "pytest"})
        assert r_ev_run.status_code == 200
        ev = r_ev_run.json()
        assert ev["ok"] is True
        assert ev["cycleNo"] >= 1
        assert ev["evolutionScore"] >= 50
        assert len(ev["healedActions"]) >= 2

        r_ev_st = client.get("/api/center/evolution/status")
        assert r_ev_st.status_code == 200
        assert r_ev_st.json()["cycleNo"] == ev["cycleNo"]
        assert "selfEvolutionCard" in r_html.text
