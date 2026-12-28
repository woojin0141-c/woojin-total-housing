"""
Unit & API Tests for 2027 GEO/AX Final Closure (STEP 1~6):
- 8 AI bot probe service & `/api/geo/bot-probe`
- YouTube metadata typo & Shorts 2-step funnel cleaner (`scripts/fix_youtube_metadata.py`)
- 30 core AI search queries seeded in `geo_ai_citations`
- Smartstore Excel export with formula injection (`'`) protection
- External Launch 1-Click Wizard API & SQLite checklist persistence
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient
from openpyxl import load_workbook

STUDIO_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = STUDIO_DIR.parent


def _load_fix_yt_module():
    spec = importlib.util.spec_from_file_location(
        "fix_youtube_metadata",
        str(REPO_ROOT / "scripts" / "fix_youtube_metadata.py"),
    )
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def test_youtube_metadata_cleaner_fixes_typos_and_shorts_link():
    mod = _load_fix_yt_module()
    res_shorts = mod.clean_youtube_metadata(
        "힘펠 휴젠트 + 펜트리 + 실링펜 + 아메리칸스텐다드 시공 #shorts",
        "LG하우시스와 현대엘엔씨, 깜뽀르떼 시공!\n인스타 @hyundai_livart_woojin 동래점\nhttps://woojin-total-housing.pages.dev/?utm_source=youtube&utm_medium=shorts#reservation",
        is_shorts=True,
    )
    assert res_shorts["changed"] is True
    assert "힘펠 휴젠뜨" in res_shorts["title"]
    assert "팬트리" in res_shorts["title"]
    assert "실링팬" in res_shorts["title"]
    assert "아메리칸스탠다드" in res_shorts["title"]
    assert "LX하우시스" in res_shorts["description"]
    assert "현대L&C" in res_shorts["description"]
    assert "깜포르테" in res_shorts["description"]
    assert "insil_van" in res_shorts["description"]
    assert "hyundai_livart_woojin" not in res_shorts["description"]
    assert "utm_medium=shorts#reservation" not in res_shorts["description"]
    assert "화면 하단 [▶ 관련 동영상]" in res_shorts["description"]

    res_long = mod.clean_youtube_metadata("부산 34평 올수리", "기본 설명입니다.", is_shorts=False)
    assert res_long["changed"] is True
    assert "utm_medium=longform" in res_long["description"]
    assert "051-311-0141" in res_long["description"]


def test_ai_bot_probe_service_handles_ok_and_cf_mitigated():
    from services.ai_bot_probe import probe_ai_bots

    def fake_get(url: str, headers: dict, timeout: float):
        if "Yeti" in headers.get("User-Agent", "") and url.endswith("/guides"):
            return SimpleNamespace(status_code=200, headers={"cf-mitigated": "challenge"})
        return SimpleNamespace(status_code=200, headers={})

    res = probe_ai_bots(base_url="https://example.test", http_get=fake_get)
    assert res["botCount"] == 8
    assert res["pathCount"] == 6
    assert res["totalChecks"] == 48
    assert res["passedChecks"] == 47
    assert res["ok"] is False


def test_smartstore_excel_formula_injection_protection(tmp_path: Path):
    from services.launch_wizard import generate_smartstore_excel, sanitize_excel_cell

    assert sanitize_excel_cell("=SUM(A1:A2)") == "'=SUM(A1:A2)"
    assert sanitize_excel_cell("+1+1") == "'+1+1"
    assert sanitize_excel_cell("-cmd") == "'-cmd"
    assert sanitize_excel_cell("@evil") == "'@evil"
    assert sanitize_excel_cell("보닥필름 1m") == "보닥필름 1m"

    out_xlsx = tmp_path / "test_smartstore.xlsx"
    generated = generate_smartstore_excel(out_xlsx)
    assert generated.exists()
    wb = load_workbook(str(generated))
    ws = wb.active
    assert ws.max_row == 4  # 1 header + 3 products
    titles = [ws.cell(row=r, column=2).value for r in range(2, 5)]
    assert any("보닥필름" in t and "1m" in t for t in titles)
    assert any("현대보닥월" in t for t in titles)
    assert any("휴젠뜨" in t for t in titles)


def test_wizard_endpoints_and_30_geo_citations_and_sns_queue():
    import app as studio_app

    with TestClient(studio_app.app) as client:
        r_state = client.get("/api/wizard/state?probe_bots=false")
        assert r_state.status_code == 200
        st = r_state.json()
        assert st["ok"] is True
        assert st["citationsTotal"] >= 30
        assert len(st["snsQueue"]) >= 4
        assert len(st["smartstoreProducts"]) == 3
        assert len(st["gscTop10Urls"]) == 10

        # Toggle checklist item & verify persistence
        r_chk = client.patch("/api/wizard/check/card7_soomgo_typo", json={"checked": True})
        assert r_chk.status_code == 200
        assert r_chk.json()["checked"] is True
        r_chk_off = client.patch("/api/wizard/check/card7_soomgo_typo", json={"checked": False})
        assert r_chk_off.status_code == 200

        # Export Excel download endpoint
        r_xlsx = client.get("/api/wizard/export-smartstore-xlsx")
        assert r_xlsx.status_code == 200
        assert r_xlsx.content[:2] == b"PK"

        # Dry-run 1st SNS publish & YT inquiry reply
        r_pub = client.post("/api/wizard/publish-first", json={"slot_order": 1, "dry_run": True})
        assert r_pub.status_code == 200
        assert r_pub.json()["ok"] is True

        r_yt = client.post("/api/sns/yt/reply-inquiries", json={"dry_run": True})
        assert r_yt.status_code == 200
        assert "ok" in r_yt.json()
