"""
Unit & Integration Tests for Control Center v5.0.0 (Humanizer, Author Style DNA, Benchmarks & Formatting):
1. Paragraph line-break (`\n\n`) preservation across cleaners & GBP sanitizer
2. Author style DNA extraction from locked GREEN posts (`learn_author_style_from_db`)
3. 30 AI textbook clichés detection + automatic Humanizer 2nd-pass trigger
4. External top-rank benchmark registration & structural DNA extraction (no phone/URL leak)
5. Wall-of-text SNS publish block (`BLOCKED_WALL_OF_TEXT`)
"""
from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

STUDIO_DIR = Path(__file__).resolve().parent.parent
if str(STUDIO_DIR) not in sys.path:
    sys.path.insert(0, str(STUDIO_DIR))

from app import app, APP_VERSION
from core.db import write_tx
from services.author_style_learner import (
    AI_SMELL_CLICHES,
    add_style_benchmark,
    analyze_ai_smell_and_readability,
    delete_style_benchmark,
    format_sns_paragraphs_and_nap,
    humanize_text_local,
    learn_author_style_from_db,
    list_style_benchmarks,
    preserve_newlines_clean,
)
from services.oneclick_publisher import execute_channel_publish, sanitize_gbp_text


# ---------------------------------------------------------------------------
# 1. Paragraph line-break (\n\n) preservation
# ---------------------------------------------------------------------------
def test_newline_preservation_in_cleaners_and_gbp():
    sample = "첫 번째 문단입니다.   여백이  좀 있어요.\n\n\n\n두 번째 문단입니다.\n\n문의: 051-311-0141 https://woojin-total-housing.pages.dev"
    cleaned = preserve_newlines_clean(sample)
    assert cleaned.count("\n\n") == 2
    assert "첫 번째 문단입니다. 여백이 좀 있어요." in cleaned

    gbp = sanitize_gbp_text(sample)
    assert "\n\n" in gbp["cleanedText"]
    assert "051-311-0141" not in gbp["cleanedText"]
    assert "https://" not in gbp["cleanedText"]


# ---------------------------------------------------------------------------
# 2. Author style DNA extraction from locked GREEN posts (isolated temp DB)
# ---------------------------------------------------------------------------
def test_author_style_learner_extracts_dna_and_few_shots(tmp_path: Path):
    sample_body = (
        "안녕하세요, 우진토탈하우징입니다.\n\n"
        "오늘은 부산 사하구 다대롯데캐슬 33평 구축 아파트 현장 실측 이야기를 전해드릴게요. "
        "기존 우드톤을 정리하고 현대L&C 보닥필름이랑 600각 포세린 타일로 깔끔하게 마감했어요.\n\n"
        "거실 천장은 무몰딩 라인에 실링팬을 달아드렸거든요. "
        "주방은 현대리바트 가구로 수납을 넉넉하게 채워드렸어요. "
        "공사 끝나고 고객님이 정말 편하다고 좋아하셨답니다.\n\n"
        "부산 사상구 2층 쇼룸에서 실물 자재 보시고 편하게 상담받아 보세요."
    )
    with write_tx() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO posts (log_no, title, body_text, norm_date, is_locked, grade, monthly_views_latest)
            VALUES ('999000111', '다대롯데캐슬 33평 아파트 올수리 시공기', ?, '2026-12-28', 1, 'GREEN', 1200)
            """,
            (sample_body,),
        )

    out_json = tmp_path / "style_dna_v2.json"
    dna = learn_author_style_from_db(out_path=out_json)
    assert out_json.exists()
    assert dna["analyzedPostsCount"] >= 1
    assert dna["metrics"]["colloquialEndingPct"] > 0
    assert dna["metrics"]["avgSentenceLength"] > 0
    assert "현대리바트" in dna["topFieldExpressions"]
    assert len(dna["fewShotPool"]["all_remodeling"]) >= 1


# ---------------------------------------------------------------------------
# 3. 30 AI clichés detection & Humanizer trigger
# ---------------------------------------------------------------------------
def test_ai_smell_30_cliches_detection_and_humanizer():
    assert len(AI_SMELL_CLICHES) >= 30
    robotic = (
        "이번 현장은 공간에 품격을 더하며 완성도를 높였습니다. "
        "뿐만 아니라 체계적인 A/S 관리 기준을 운영하고 있습니다. "
        "결론적으로 주거 환경을 완성했습니다."
    )
    report_before = analyze_ai_smell_and_readability(robotic, channel="facebook")
    assert report_before["clicheCount"] >= 4
    assert report_before["needsHumanizer"] is True
    assert report_before["badge"] == "🔴 AI 티 수정 필요"

    humanized = humanize_text_local(robotic, channel="facebook")
    report_after = analyze_ai_smell_and_readability(humanized, channel="facebook")
    assert report_after["clicheCount"] == 0
    assert report_after["aiSmellScore"] < report_before["aiSmellScore"]


# ---------------------------------------------------------------------------
# 4. External benchmark registration & structural DNA extraction
# ---------------------------------------------------------------------------
def test_style_benchmark_crud_and_structure_dna():
    raw_ref = (
        "30평대 올수리, 어디서부터 손대야 할까요?\n\n"
        "거실은 9mm 문선과 간접조명으로 시원하게 뺐습니다.\n\n"
        "주방 동선을 ㄷ자 구조로 바꾸니 요리 시간이 절반으로 줄었어요.\n\n"
        "문의 010-1234-5678 https://example.com"
    )
    added = add_style_benchmark(title="상위권 30평 참고", channel="blog", raw_text=raw_ref)
    assert added["ok"] is True
    assert added["id"] > 0
    dna = added["structureDna"]
    assert "질문형" in dna["hookType"]
    assert "010-1234-5678" not in str(dna)
    assert "https://example.com" not in str(dna)

    listed = list_style_benchmarks(channel="blog")
    assert listed["ok"] is True
    assert any(x["id"] == added["id"] for x in listed["items"])

    deleted = delete_style_benchmark(added["id"])
    assert deleted["deleted"] is True


# ---------------------------------------------------------------------------
# 5. Wall-of-text SNS publish block + unified v5.0.0 health
# ---------------------------------------------------------------------------
def test_wall_of_text_sns_publish_blocked_and_v437_health():
    wall_text = (
        "부산 사하구 다대롯데캐슬몰운대 33평 아파트 리모델링 현장입니다. "
        "노후된 우드톤을 깔끔하게 정리하고 화이트와 베이지 톤으로 밝게 바꿨습니다. "
        "현대L&C 창호와 LX하우시스 디아망 벽지를 시공했고 맞춤 붙박이장으로 수납을 넉넉하게 채웠습니다. "
        "욕실 두 곳도 600각 포세린 타일과 힘펠 휴젠뜨로 깔끔하게 마무리했습니다. "
        "부산 사상구 강변대로 570 D동 7호 우진토탈하우징 2층 쇼룸에서 상담 도와드립니다."
    )
    assert len(wall_text) >= 200
    assert "\n\n" not in wall_text

    res = execute_channel_publish(channel="facebook", body=wall_text, dry_run=True)
    assert res["ok"] is False
    assert res["blocked"] is True
    assert res["reason"] == "BLOCKED_WALL_OF_TEXT"

    # Once formatted with paragraph breaks, wall-of-text guard passes
    formatted = format_sns_paragraphs_and_nap(wall_text, channel="facebook")
    assert formatted.count("\n\n") >= 2
    res_ok = execute_channel_publish(channel="facebook", body=formatted, dry_run=True)
    assert res_ok["ok"] is True

    assert APP_VERSION == "v5.0.0"
    with TestClient(app) as client:
        h = client.get("/health")
        assert h.status_code == 200
        assert h.json()["version"] == "v5.0.0"
