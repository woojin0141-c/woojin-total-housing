import io
import os
import sys

import openpyxl
from fastapi.testclient import TestClient

STUDIO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if STUDIO_DIR not in sys.path:
    sys.path.insert(0, STUDIO_DIR)

from services.project_sync import (
    build_3channel_roi_matrix,
    export_notebooklm_markdown,
    export_weekly_roi_excel,
    load_homepage_projects,
    match_text_to_project,
)


def test_dynamic_homepage_projects_loading_and_matching():
    res = load_homepage_projects()
    assert res["ok"] is True
    assert res["source"] == "local_repo"
    # Currently 39 projects in src/content/projects/*.md — dynamically loaded, never hardcoded
    assert res["count"] >= 39
    sample = res["projects"][0]
    assert sample["slug"]
    assert sample["siteName"]
    assert "homepageUrl" in sample

    # Match a sample YouTube title to a real homepage project slug
    slug, score = match_text_to_project("화명코오롱하늘채 45평 미니멀 리모델링 라인조명 시공기", res["projects"])
    assert slug is not None and "hwamyeong" in slug
    assert score >= 0.45


def test_roi_matrix_and_safe_exports():
    matrix = build_3channel_roi_matrix(demo_mode=True)
    assert matrix["ok"] is True
    assert matrix["projectCount"] >= 39
    assert len(matrix["rows"]) == matrix["projectCount"]
    assert matrix["summary"]["totalEngagedViews"] > 0
    assert matrix["summary"]["totalIgReach"] > 0

    # Inject a formula-injection test row to ensure Excel export neutralizes leading '='
    matrix_for_excel = dict(matrix)
    matrix_for_excel["rows"] = list(matrix["rows"]) + [{
        "slug": "formula-test",
        "siteName": "=CMD|' /C calc'!A0",
        "location": "+부산 사상구",
        "area": "34평",
        "completedDate": "2026-12",
        "channelsCovered": 1,
        "blog": {"logNo": "", "gradeCode": "", "blogTabRank": "-", "monthlyViews": 0},
        "youtube": {"videoCount": 0, "views": 0, "engagedViews": 0},
        "instagram": {"mediaCount": 0, "reach": 0, "saved": 0, "shares": 0},
        "totalInquiryComments": 0,
    }]
    xlsx_bytes = export_weekly_roi_excel(matrix_for_excel)
    assert xlsx_bytes[:4] == b"PK\x03\x04"

    wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes))
    assert "현장별_ROI_매트릭스" in wb.sheetnames
    ws = wb["현장별_ROI_매트릭스"]
    last_row_vals = [ws.cell(ws.max_row, c).value for c in range(1, 5)]
    assert str(last_row_vals[1]).startswith("'=")
    assert str(last_row_vals[2]).startswith("'+")

    # NotebookLM Markdown export
    md = export_notebooklm_markdown(matrix)
    assert "# 우진토탈하우징 3채널 통합 성과 & 현장 ROI 리포트" in md
    assert "## 2. 홈페이지 시공 사례별 3채널 통합 매트릭스" in md


def test_stage3_ui_and_roi_endpoints():
    import app as studio_app

    os.environ["STUDIO_DISABLE_SCHEDULER"] = "1"
    test_app = studio_app.create_app()
    with TestClient(test_app) as client:
        # HTML & JS assets
        r_idx = client.get("/")
        assert r_idx.status_code == 200
        html = r_idx.text
        assert 'data-tab="tab6"' in html
        assert 'data-tab="tab7"' in html
        assert 'data-tab="tab8"' in html
        assert "/static/sns_tabs.js" in html

        r_js = client.get("/static/sns_tabs.js")
        assert r_js.status_code == 200
        assert "renderRadarChart" in r_js.text
        assert "escapeHtml" in r_js.text

        # Projects endpoint
        r_proj = client.get("/api/sns/projects")
        assert r_proj.status_code == 200
        pj = r_proj.json()
        assert pj["ok"] is True
        assert pj["count"] >= 39
        first_slug = pj["projects"][0]["slug"]

        # Manual mapping + cleanup
        r_map = client.post(
            "/api/sns/content-mapping",
            json={"platform": "YOUTUBE", "content_id": "pytest_map_tmp", "project_slug": first_slug},
        )
        assert r_map.status_code == 200
        assert r_map.json()["projectSlug"] == first_slug

        r_unmap = client.post(
            "/api/sns/content-mapping",
            json={"platform": "YOUTUBE", "content_id": "pytest_map_tmp", "project_slug": ""},
        )
        assert r_unmap.status_code == 200
        assert r_unmap.json()["action"] == "cleared"

        # Demo preview & ROI matrix
        r_demo = client.get("/api/sns/demo-preview")
        assert r_demo.status_code == 200
        assert r_demo.json()["youtube"]["demoMode"] is True
        assert r_demo.json()["instagram"]["demoMode"] is True

        r_roi = client.get("/api/sns/roi-matrix?demo=true")
        assert r_roi.status_code == 200
        assert r_roi.json()["projectCount"] >= 39

        # Export endpoints
        r_xlsx = client.get("/api/sns/export/weekly-excel?demo=true")
        assert r_xlsx.status_code == 200
        assert r_xlsx.content[:4] == b"PK\x03\x04"

        r_md = client.get("/api/sns/export/notebooklm-md?demo=true")
        assert r_md.status_code == 200
        assert "3채널 통합" in r_md.text

        # Comment classify endpoint
        r_cmt = client.post(
            "/api/sns/comments/classify",
            json={"comments": ["부산 명지 34평 견적 비용 문의합니다", "영상 잘 봤어요!"]},
        )
        assert r_cmt.status_code == 200
        assert r_cmt.json()["inquiryCount"] == 1
