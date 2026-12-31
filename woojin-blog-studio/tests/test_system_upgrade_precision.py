"""
Precision System Upgrade Regression Tests:
1. SQLite 24/7 WAL maintenance (`optimize_database`, `get_database_footprint`, bounded cache_size pragma)
2. `/health` & `/api/health` additive telemetry (`dbSizeMb`, `walSizeMb`, `dualIgAccounts`, `metaCatalogSkus`, `godhand`)
   without breaking `version == "v5.0.0"`.
3. `POST /api/system/optimize` endpoint returns healthy WAL checkpoint stats.
4. `/api/center/self-check` preserves 5-check contract (`version == "4.5.0"`, `len(checks) == 5`)
   while exposing `metaMuseCatalog`, `dbFootprint`, `dualIgAccounts`, and `godhand`.
"""
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import APP_VERSION, app
from core.db import get_conn, get_database_footprint, optimize_database


def test_sqlite_optimize_and_pragmas_isolated(tmp_path):
    db_file = str(tmp_path / "isolated_upgrade.db")
    conn = get_conn(db_file)
    try:
        cache_sz = conn.execute("PRAGMA cache_size;").fetchone()[0]
        jmode = str(conn.execute("PRAGMA journal_mode;").fetchone()[0]).lower()
        conn.execute("CREATE TABLE t (id INTEGER PRIMARY KEY, v TEXT)")
        conn.execute("INSERT INTO t (v) VALUES ('ok')")
        conn.commit()
    finally:
        conn.close()

    assert jmode == "wal"
    assert cache_sz == -8000

    res = optimize_database(db_file)
    assert res["ok"] is True
    assert res["journalMode"] == "WAL"
    assert "walCheckpoint" in res
    assert res["totalSizeMb"] >= 0.0

    fp = get_database_footprint(db_file)
    assert fp["dbSizeMb"] >= 0.0
    assert fp["totalSizeMb"] >= fp["dbSizeMb"]


def test_health_and_optimize_endpoints(monkeypatch, tmp_path):
    monkeypatch.delenv("STUDIO_ACCESS_TOKEN", raising=False)
    iso_db = str(tmp_path / "api_opt.db")
    with TestClient(app) as client:
        r_root = client.get("/health")
        assert r_root.status_code == 200
        d = r_root.json()
        assert d["version"] == APP_VERSION == "v5.0.0"
        assert d["sqliteJournalMode"] == "WAL"
        assert isinstance(d["dbSizeMb"], (int, float))
        assert d["metaCatalogSkus"] == 18
        assert "@woojin_totalhousing" in d["dualIgAccounts"]
        assert "@insil_van" in d["dualIgAccounts"]
        assert d["godhand"]["protocol"] == "v2.0-batch-720p"

        r_api = client.get("/api/health")
        assert r_api.status_code == 200
        da = r_api.json()
        assert da["version"] == "v5.0.0"
        assert da["metaCatalogSkus"] == 18
        assert da["godhand"]["brand"] == "갓핸드 (GodHand)"

        with patch("app.optimize_database", side_effect=lambda: optimize_database(iso_db)):
            r_opt = client.post("/api/system/optimize")
            assert r_opt.status_code == 200
            assert r_opt.json()["ok"] is True


def test_self_check_includes_meta_muse_catalog_and_keeps_5_checks():
    fake_probe = {
        "url": "https://woojin-total-housing.pages.dev/",
        "ok": True,
        "statusCode": 200,
        "latencyMs": 42,
        "contentLength": 4096,
    }
    with patch("routers.control_center_router._http_probe", return_value=fake_probe):
        with TestClient(app) as client:
            r = client.get("/api/center/self-check")
            assert r.status_code == 200
            sc = r.json()
            assert sc["ok"] is True
            assert sc["version"] == "4.5.0"
            assert len(sc["checks"]) == 5
            assert sc["metaMuseCatalog"]["ok"] is True
            assert sc["metaMuseCatalog"]["statusCode"] == 200
            assert "dbFootprint" in sc
            assert sc["godhand"]["protocol"] == "v2.0-batch-720p"
