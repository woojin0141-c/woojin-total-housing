from collections import Counter
import os
import sys

STUDIO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if STUDIO_DIR not in sys.path:
    sys.path.insert(0, STUDIO_DIR)

from core.db import get_conn, init_schema, write_tx
from services.project_sync import (
    _assign_blog_posts_to_projects,
    build_3channel_roi_matrix,
    load_homepage_projects,
)


def test_no_duplicate_logno_across_all_homepage_projects():
    """Principle 3 regression guard: no two distinct homepage projects may share the same blog logNo."""
    res = load_homepage_projects()
    assert res["ok"] is True
    assert res["count"] >= 39

    assigned = [p["blogLogNo"] for p in res["projects"] if p.get("blogLogNo")]
    dups = {lno: cnt for lno, cnt in Counter(assigned).items() if cnt > 1}
    assert dups == {}, f"중복 logNo 배정 감지: {dups}"

    # Also verify via full 3-channel ROI matrix output
    matrix = build_3channel_roi_matrix(demo_mode=False)
    matrix_lognos = [r["blog"]["logNo"] for r in matrix["rows"] if r["blog"]["logNo"]]
    matrix_dups = {lno: cnt for lno, cnt in Counter(matrix_lognos).items() if cnt > 1}
    assert matrix_dups == {}, f"ROI 매트릭스 중복 logNo 감지: {matrix_dups}"


def test_flagged_three_projects_mapped_accurately():
    """Regression guard for the 3 Gemini cross-audit findings."""
    res = load_homepage_projects()
    by_slug = {p["slug"]: p for p in res["projects"]}

    # 1) 신평 한성임호 44평 -> must promote RED/private 224347231712 to GREEN #1 original 224217915488
    hanseong = by_slug["busan-saha-44py-full-remodeling"]
    assert hanseong["blogLogNo"] == "224217915488"
    assert hanseong["blogPost"] is not None
    assert hanseong["blogPost"]["grade_code"] == "GREEN"

    # 2) 명지삼정그린코아 must NOT steal 명지 엘크루블루오션's 224413845286
    elcru = by_slug["myeongji-elcru-blueocean-47py-remodeling"]
    samjeong = by_slug["busan-gangseo-myeongji-samjeong-greencore-remodeling"]
    assert elcru["blogLogNo"] == "224413845286"
    assert samjeong["blogLogNo"] != "224413845286"
    if samjeong["blogLogNo"]:
        assert "삼정그린코아" in (samjeong["blogPost"]["title"] or "")

    # 3) 시립미술관(부산현대미술관) must NOT steal 국립수산물품질관리원's 224379255140
    nfqs = by_slug["busan-nfqs-conference-room-public"]
    moca = by_slug["busan-moca-public-counter-film"]
    assert nfqs["blogLogNo"] == "224379255140"
    assert moca["blogLogNo"] != "224379255140"
    if moca["blogLogNo"]:
        assert "미술관" in (moca["blogPost"]["title"] or "")


def test_mapping_three_principles_isolated_db(tmp_path):
    """Unit test covering explicit URL priority, GREEN promotion over RED/private, and strict 1:1 non-reuse."""
    db_path = str(tmp_path / "map_test.db")
    conn = get_conn(db_path)
    init_schema(conn)
    conn.close()

    with write_tx(db_path) as conn:
        conn.execute(
            """
            INSERT INTO posts (log_no, title, grade_code, is_locked, kw_blog_tab_rank, internal_dup_max_pct, internal_dup_match_log_no)
            VALUES
            ('100000001', '신평 한성 44평 올리모델링', 'RED', 0, '20위밖/미노출', 100.0, '100000002'),
            ('100000002', '신평 한성 44평 올리모델링', 'GREEN', 1, '1위', 0.0, ''),
            ('100000003', '명지 엘크루블루오션 47평 시공기', 'GREEN', 1, '1위', 0.0, '')
            """
        )
        conn.execute(
            """
            INSERT INTO edit_logs (log_no, edited_at, edit_summary, next_check_7d, next_check_14d, lock_until_14d)
            VALUES ('100000001', '2026-12-24', '비공개 전환', '2026-12-31', '2027-01-07', '2027-01-07')
            """
        )

    projects = [
        {
            "slug": "site-hanseong",
            "siteName": "신평 한성 44평",
            "folderName": "신평 한성",
            "title": "신평 한성 44평 올리모델링",
            "location": "부산 사하구",
            "explicitBlogLogNos": ["100000001"],
        },
        {
            "slug": "site-elcru",
            "siteName": "명지 엘크루블루오션",
            "folderName": "명지 엘크루블루오션",
            "title": "명지 엘크루블루오션 47평",
            "location": "부산 강서구",
            "explicitBlogLogNos": ["100000003"],
        },
        {
            "slug": "site-elcru-dup-candidate",
            "siteName": "명지 엘크루블루오션 2차",
            "folderName": "명지 엘크루블루오션 2차",
            "title": "명지 엘크루블루오션 2차",
            "location": "부산 강서구",
            "explicitBlogLogNos": [],
        },
    ]

    _assign_blog_posts_to_projects(projects, db_path=db_path)

    # RED/private explicit 100000001 promoted to GREEN original 100000002
    assert projects[0]["blogLogNo"] == "100000002"
    assert projects[0]["blogMatchMethod"] == "explicit_green_promoted"
    # Explicit 100000003 claimed exclusively by site-elcru
    assert projects[1]["blogLogNo"] == "100000003"
    # Second project MUST NOT reuse 100000003 -> remains unlinked
    assert projects[2]["blogLogNo"] == ""
    assert projects[2]["blogPost"] is None
