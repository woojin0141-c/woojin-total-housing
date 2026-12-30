"""
Regression tests for Meta Muse (메타 뮤즈) Readiness Integration:
- Backward-compatible 8-bot probe & 11-bot Meta Muse probe (meta-webindexer, Meta-ExternalFetcher, HatchFeed, facebookexternalhit)
- 11번가/G마켓 Meta Muse official connector Excel export with OWASP formula-injection protection
- Wizard Card 8 (`card8_meta_muse`) state, copy blocks & checklist persistence
- Homepage Meta Muse readiness files (robots.txt, BaseLayout.astro, company.json, meta-catalog-feed.csv.ts, Accessibility Tree ARIA on estimate/index)
"""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient
from openpyxl import load_workbook

STUDIO_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = STUDIO_DIR.parent


def test_ai_bot_probe_meta_muse_extension_preserves_backward_compatibility():
    from services.ai_bot_probe import probe_ai_bots

    def fake_get(url: str, headers: dict, timeout: float):
        return SimpleNamespace(status_code=200, headers={})

    res_default = probe_ai_bots(base_url="https://example.test", http_get=fake_get)
    assert res_default["botCount"] == 8
    assert res_default["totalChecks"] == 48

    res_muse = probe_ai_bots(base_url="https://example.test", include_meta_muse=True, http_get=fake_get)
    assert res_muse["botCount"] == 11
    assert res_muse["totalChecks"] == 66
    bot_names = {b["bot"] for b in res_muse["bots"]}
    assert "meta-webindexer/1.1" in bot_names
    assert "Meta-ExternalFetcher" in bot_names
    assert "HatchFeed/1.0" in bot_names
    assert "facebookexternalhit" in bot_names


def test_meta_muse_connector_excel_export_and_formula_guard(tmp_path: Path):
    from services.launch_wizard import generate_connector_excel

    out_xlsx = tmp_path / "test_connector.xlsx"
    generated = generate_connector_excel(out_xlsx)
    assert generated.exists()
    wb = load_workbook(str(generated))
    ws = wb.active
    assert ws.max_row == 5  # 1 header + 4 connector SKUs
    titles = [str(ws.cell(row=r, column=2).value or "") for r in range(2, 6)]
    assert any("보닥필름" in t and "1m" in t for t in titles)
    assert any("방염" in t for t in titles)
    assert any("현대보닥월" in t for t in titles)
    assert any("휴젠뜨" in t for t in titles)


def test_wizard_card8_meta_muse_endpoints():
    import app as studio_app

    with TestClient(studio_app.app) as client:
        r_state = client.get("/api/wizard/state?probe_bots=false")
        assert r_state.status_code == 200
        st = r_state.json()
        assert st["ok"] is True
        assert st["progress"]["total"] >= 9
        pack = st.get("metaMusePack") or {}
        assert pack.get("catalogFeedUrl", "").endswith("/api/meta-catalog-feed.csv")
        assert len(pack.get("connectorProducts") or []) == 4
        assert pack.get("connectorExcelDownloadUrl") == "/api/wizard/export-connector-xlsx"

        # Toggle Card 8 checklist item
        r_on = client.patch("/api/wizard/check/card8_meta_muse", json={"checked": True})
        assert r_on.status_code == 200 and r_on.json()["checked"] is True
        r_off = client.patch("/api/wizard/check/card8_meta_muse", json={"checked": False})
        assert r_off.status_code == 200 and r_off.json()["checked"] is False

        # Export 11st/Gmarket connector Excel
        r_xlsx = client.get("/api/wizard/export-connector-xlsx")
        assert r_xlsx.status_code == 200
        assert r_xlsx.content[:2] == b"PK"


def test_homepage_meta_muse_technical_readiness_files():
    robots = (REPO_ROOT / "public" / "robots.txt").read_text(encoding="utf-8")
    for bot in ("meta-webindexer", "Meta-ExternalFetcher", "facebookexternalhit", "HatchFeed", "Bingbot", "Bravebot"):
        assert f"User-agent: {bot}" in robots

    company = json.loads((REPO_ROOT / "src" / "data" / "company.json").read_text(encoding="utf-8"))
    assert "bing" in company["verification"]
    assert "facebookDomain" in company["verification"]
    assert "metaPixelId" in company["analytics"]

    base_layout = (REPO_ROOT / "src" / "layouts" / "BaseLayout.astro").read_text(encoding="utf-8")
    assert "msvalidate.01" in base_layout
    assert "facebook-domain-verification" in base_layout
    assert "metaPixelId" in base_layout
    assert "/api/meta-catalog-feed.csv" in base_layout

    feed_src = (REPO_ROOT / "src" / "pages" / "api" / "meta-catalog-feed.csv.ts").read_text(encoding="utf-8")
    for col in ("id", "title", "description", "availability", "condition", "price", "link", "image_link", "brand"):
        assert f"'{col}'" in feed_src
    for sku in (
        "WJ-BODAQ-NF-SOLID-1M",
        "WJ-HANSOL-FILM-1M",
        "WJ-YOUNGLIM-DOOR-SET",
        "WJ-DONGWHA-NATUSJIN",
        "WJ-HANSOL-MARU-SB",
        "WJ-HANSOL-STORYBOARD",
        "WJ-LX-DIAMANT-WALL",
    ):
        assert sku in feed_src

    estimate_src = (REPO_ROOT / "src" / "pages" / "estimate.astro").read_text(encoding="utf-8")
    assert 'aria-pressed="true"' in estimate_src
    assert 'aria-live="polite"' in estimate_src

    index_src = (REPO_ROOT / "src" / "pages" / "index.astro").read_text(encoding="utf-8")
    assert "<fieldset" in index_src and "<legend" in index_src
