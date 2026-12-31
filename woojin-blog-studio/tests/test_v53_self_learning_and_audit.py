"""
Tests for v5.3 Closed-Loop Self-Learning Engine & Control Center Error Audit Fixes:
1. User edit feedback diff extraction (`avoidPhrases` & `preferredPhrases`) + prompt auto-injection.
2. Full self-learning generation cycle (`run_self_learning_cycle`) incrementing generation counter + performance analysis.
3. API endpoints (`/api/ai/self-learning/status`, `/api/ai/self-learning/run`, `/api/ai/self-learning/feedback`).
4. Regression checks for audit fixes: no `esc(` ReferenceError in `oneclick_hub.js`, `draftTags` present in `index.html`.
"""
from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app import app
from services.self_learning_engine import (
    build_self_learning_prompt_block,
    get_self_learning_status,
    record_user_edit_feedback,
    run_self_learning_cycle,
)

STUDIO_DIR = Path(__file__).resolve().parent.parent


def test_user_edit_feedback_learns_avoid_and_preferred_phrases(tmp_path: Path):
    mem_path = tmp_path / "self_learning_memory.json"
    orig = (
        "안녕하세요! 우진디자인입니다.\n\n"
        "이번 현장은 차분한 모던 콘셉트로 시공을 완료하였습니다.\n\n"
        "세부적인 마감 디테일을 꼼꼼하게 확인했습니다."
    )
    edited = (
        "안녕하세요! 우진디자인입니다.\n\n"
        "이번 현장은 실제 살기 편한 화이트앤우드 감성으로 딱 맞춰드렸어요.\n\n"
        "2층 쇼룸에서 직접 고른 자재 그대로 깔끔하게 마무리했습니다."
    )

    fb = record_user_edit_feedback(
        channel="blog",
        project_slug="test-self-learn-site",
        original_body=orig,
        edited_body=edited,
        memory_path=mem_path,
    )
    assert fb["ok"] is True
    assert fb["recorded"] is True
    assert fb["editRatio"] > 0.1
    assert len(fb["removedPhrases"]) >= 1
    assert len(fb["addedPhrases"]) >= 1

    prompt_block = build_self_learning_prompt_block(memory_path=mem_path)
    assert "대표님·담당자 최근 수정 피드백 자기학습 규칙" in prompt_block
    assert "사용자가 직접 삭제한 비선호 표현" in prompt_block
    assert "사용자가 직접 추가·선호한 표현" in prompt_block


def test_self_learning_cycle_increments_generation_and_learns_performance(tmp_path: Path):
    dna_path = tmp_path / "style_dna_v2.json"
    mem_path = tmp_path / "self_learning_memory.json"

    res1 = run_self_learning_cycle(trigger="test", dna_path=dna_path, memory_path=mem_path)
    assert res1["ok"] is True
    assert res1["generation"] >= 1
    assert res1["analyzedPostsCount"] >= 10
    assert res1["performance"]["topAvgChars"] > 500
    assert mem_path.is_file()
    assert dna_path.is_file()

    st = get_self_learning_status(limit=5, memory_path=mem_path)
    assert st["ok"] is True
    assert st["generation"] == res1["generation"]
    assert len(st["recentRuns"]) >= 1


def test_self_learning_api_endpoints():
    client = TestClient(app)
    r_st = client.get("/api/ai/self-learning/status")
    assert r_st.status_code == 200
    assert r_st.json()["ok"] is True

    r_fb = client.post(
        "/api/ai/self-learning/feedback",
        json={
            "channel": "blog",
            "project_slug": "api-test",
            "original_body": "안녕하세요! 우진디자인입니다.\n\n동일한 본문입니다.",
            "edited_body": "안녕하세요! 우진디자인입니다.\n\n동일한 본문입니다.",
        },
    )
    assert r_fb.status_code == 200
    assert r_fb.json()["recorded"] is False


def test_audit_regression_no_undefined_esc_and_draft_tags_exists():
    hub_js = (STUDIO_DIR / "static" / "oneclick_hub.js").read_text(encoding="utf-8")
    assert "${esc(" not in hub_js
    index_html = (STUDIO_DIR / "static" / "index.html").read_text(encoding="utf-8")
    assert 'id="draftTags"' in index_html
    ai_js = (STUDIO_DIR / "static" / "ai_writing_studio.js").read_text(encoding="utf-8")
    assert "aiStudioState?.results?" not in ai_js
