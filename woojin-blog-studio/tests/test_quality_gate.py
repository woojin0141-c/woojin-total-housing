import os

from core.analyzer import BlogStudioAnalyzer
from core.db import REPO_DIR
from core.quality_rules import QUALITY_RULES_PATH, apply_typo_fixes, detect_typos, load_quality_rules
from engines.instagram_w_index import check_instagram_caption
from engines.youtube_w_index import _check_woojin_youtube_seo

SEVEN_TYPO_SAMPLE = (
    "부산 명지 34평 아파트 펜트리장과 힘펠 휴젠트, 깜뽀르떼 싱크볼, 캄포르떼 옵션, "
    "실링펜, 아메리칸스텐다드 도기, LG하우시스 디아망, 현대엘엔씨 보닥필름 시공 후기! "
    "명지아파트인테리어 추천 #명지아파트인테리어"
)


def test_quality_rules_ssot_loaded():
    assert os.path.exists(QUALITY_RULES_PATH), "config/woojin_quality_rules.json must exist"
    rules = load_quality_rules()
    assert rules.get("version") == "4.0.0"
    assert rules["nap"]["phone"] == "051-311-0141"
    assert rules["instagram"]["maxHashtags"] == 5
    assert "woojin-total-housing.pages.dev/?utm_source=youtube&utm_medium=shorts#reservation" in rules["youtube"]["conversionUrl"]


def test_detect_and_fix_all_seven_standard_typos():
    hits = detect_typos(SEVEN_TYPO_SAMPLE)
    groups = {h["group"] for h in hits}
    for expected_group in ("팬트리", "휴젠뜨", "깜포르테", "실링팬", "아메리칸스탠다드", "LX하우시스", "현대L&C"):
        assert expected_group in groups, f"Missing typo group: {expected_group} in {hits}"

    # Should NOT false-positive on correct '명지아파트인테리어'
    assert all(h["wrong"] != "명지아파트인테리" for h in hits)

    fixed, notes = apply_typo_fixes(SEVEN_TYPO_SAMPLE)
    assert len(notes) >= 7
    for expected in ("팬트리장", "힘펠 휴젠뜨", "깜포르테", "실링팬", "아메리칸스탠다드", "LX하우시스", "현대L&C", "#명지아파트인테리어"):
        assert expected in fixed
    assert "#명지아파트인테리어어" not in fixed


def test_tab3_blog_analyzer_detects_all_seven_typos_and_auto_cleans():
    analyzer = BlogStudioAnalyzer(load_on_init=False)
    res = analyzer.analyze_draft(
        title="부산 명지 34평 펜트리장·휴젠트·실링펜 시공",
        body=SEVEN_TYPO_SAMPLE + "\n동래점 쇼룸 방문 안내입니다.",
        image_count=24,
        target_keyword="명지 인테리어",
    )
    typo_penalty = next((p for p in res["penalties"] if "오타" in p["category"]), None)
    assert typo_penalty is not None
    detail = typo_penalty["detail"]
    for wrong in ("펜트리장", "휴젠트", "깜뽀르떼", "캄포르떼", "실링펜", "아메리칸스텐다드", "LG하우시스", "현대엘엔씨"):
        assert wrong in detail, f"Tab 3 missed typo {wrong} in {detail}"

    ready = res["ctaSuggestion"]["publishReadyText"]
    for bad in ("펜트리", "휴젠트", "깜뽀르떼", "캄포르떼", "실링펜", "아메리칸스텐다드", "LG하우시스", "현대엘엔씨", "동래점"):
        assert bad not in ready, f"publishReadyText still contains {bad}"
    for good in ("팬트리장", "힘펠 휴젠뜨", "깜포르테", "실링팬", "아메리칸스탠다드", "LX하우시스", "현대L&C"):
        assert good in ready


def test_tab7_instagram_caption_checker_detects_all_seven_typos():
    res = check_instagram_caption(
        SEVEN_TYPO_SAMPLE + "\n동래점 쇼룸 상담 #1 #2 #3 #4 #5 #6",
        content_type="IG_REELS",
    )
    assert res["verdictCode"] == "FAIL"
    assert res["hashtagExceeded"] is True
    joined_typos = " ".join(res["typoHits"])
    for wrong in ("펜트리장", "힘펠 휴젠트", "깜뽀르떼", "캄포르떼", "실링펜", "아메리칸스텐다드", "LG하우시스", "현대엘엔씨"):
        assert wrong in joined_typos, f"Tab 7 missed typo {wrong} in {joined_typos}"
    assert len(res["legacyHits"]) >= 1


def test_youtube_seo_checker_uses_unified_seven_typos():
    seo = _check_woojin_youtube_seo(
        [
            {
                "content_id": "yt1",
                "title": "명지 34평 깜뽀르떼·LG하우시스·현대엘엔씨 후기",
                "caption": "힘펠 휴젠트 시공 완료 https://woojin-total-housing.pages.dev 051-311-0141",
            }
        ],
        {},
    )
    assert seo["typoCount"] == 1
    found = set(seo["typoHits"][0]["typos"])
    assert {"깜뽀르떼", "LG하우시스", "현대엘엔씨", "힘펠 휴젠트"}.issubset(found)


def test_staff_quick_guide_corrections():
    guide_path = os.path.join(REPO_DIR, "woojin-blog-studio", "docs", "STAFF_QUICK_GUIDE.md")
    with open(guide_path, "r", encoding="utf-8") as f:
        text = f.read()
    assert "세부키워드 상위노출 예외 보호 글(`224377162043` · 서면 삼한골든뷰 35평 안방욕실)" in text
    for pair in (
        "펜트리→팬트리",
        "휴젠트→휴젠뜨",
        "깜뽀르떼/캄포르떼→깜포르테",
        "실링펜→실링팬",
        "아메리칸스텐다드→아메리칸스탠다드",
        "LG하우시스→LX하우시스",
        "현대엘엔씨→현대L&C",
    ):
        assert pair in text, f"Missing typo mapping {pair} in STAFF_QUICK_GUIDE.md"
