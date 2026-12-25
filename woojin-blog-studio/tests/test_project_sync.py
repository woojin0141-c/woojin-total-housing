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


def test_series_part2_and_part3_owned_pool_blocked_from_other_projects(tmp_path):
    """
    Regression guard: ALL Naver blog logNos (1편·2편·3편) referenced inside a project's markdown
    are registered into that project's ownership pool and NEVER auto-assigned to another site
    (e.g. 명지대방노블랜드 2편 224436257941 must never attach to 일광비스타동원).
    """
    # 1) Live 39-project check: 명지대방노블랜드 owns both 224434303236 (1편) & 224436257941 (2편)
    res = load_homepage_projects()
    by_slug = {p["slug"]: p for p in res["projects"]}
    daebang = by_slug["busan-gangseo-myeongji-daebang-34py-bathroom"]
    ilgwang = by_slug["busan-gijang-ilgwang-vista-dongwon-remodeling"]

    assert "224434303236" in daebang["ownedBlogLogNos"]
    assert "224436257941" in daebang["ownedBlogLogNos"]
    assert ilgwang["blogLogNo"] not in {"224434303236", "224436257941"}
    # Also verify NO other project in the entire 39+ catalog uses ANY secondary series logNo from another project
    for slug, proj in by_slug.items():
        lno = proj.get("blogLogNo")
        if not lno:
            continue
        for other_slug, other_proj in by_slug.items():
            if other_slug == slug:
                continue
            assert lno not in (other_proj.get("explicitBlogLogNos") or []), (
                f"{slug}가 {other_slug}의 명시적 연작 logNo({lno})를 침범함"
            )

    # 2) Isolated synthetic 1·2·3편 series pool test
    db_path = str(tmp_path / "series_pool_test.db")
    conn = get_conn(db_path)
    init_schema(conn)
    conn.close()

    with write_tx(db_path) as conn:
        conn.execute(
            """
            INSERT INTO posts (log_no, title, grade_code, is_locked, kw_blog_tab_rank, internal_dup_max_pct, internal_dup_match_log_no)
            VALUES
            ('200000001', '명지대방노블랜드 34평 욕실 1편', 'GREEN', 1, '1위', 0.0, ''),
            ('200000002', '명지대방노블랜드 34평 일광비스타동원 비교 2편', 'YELLOW', 0, '8위', 0.0, ''),
            ('200000003', '명지대방노블랜드 34평 마무리 3편', 'WHITE', 0, '미검증', 0.0, '')
            """
        )

    projects = [
        {
            "slug": "site-daebang-series",
            "siteName": "명지대방노블랜드",
            "folderName": "명지대방노블랜드",
            "title": "명지대방노블랜드 34평",
            "location": "부산 강서구",
            "explicitBlogLogNos": ["200000001", "200000002", "200000003"],
        },
        {
            "slug": "site-ilgwang-other",
            "siteName": "일광비스타동원",
            "folderName": "일광비스타동원",
            "title": "일광비스타동원 34평",
            "location": "부산 기장군",
            "explicitBlogLogNos": [],
        },
    ]

    _assign_blog_posts_to_projects(projects, db_path=db_path)

    # Site 1 picks GREEN 1편 and owns all 3 series logNos
    assert projects[0]["blogLogNo"] == "200000001"
    assert set(projects[0]["ownedBlogLogNos"]) == {"200000001", "200000002", "200000003"}
    # Even though 200000002's title mentions '일광비스타동원', it is reserved in site 1's series pool -> site 2 MUST stay unlinked!
    assert projects[1]["blogLogNo"] == ""
    assert projects[1]["blogPost"] is None

