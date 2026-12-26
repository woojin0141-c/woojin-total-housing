import glob
import os
import re
import sys

from fastapi.testclient import TestClient

STUDIO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if STUDIO_DIR not in sys.path:
    sys.path.insert(0, STUDIO_DIR)

from app import app
from core.security import validate_csv_upload


def test_csv_upload_validation_blocks_binary_and_non_csv():
    ok, msg = validate_csv_upload("payload.exe", b"col1,col2\n1,2\n")
    assert ok is False and ".csv" in msg

    ok, msg = validate_csv_upload("empty.csv", b"")
    assert ok is False

    ok, msg = validate_csv_upload("disguised.csv", b"PK\x03\x04fakezip")
    assert ok is False and "바이너리" in msg

    ok, msg = validate_csv_upload("pe_disguised.csv", b"MZ\x90\x00\x03\x00")
    assert ok is False

    ok, msg = validate_csv_upload("nullbyte.csv", b"col1,col2\nval\x00evil\n")
    assert ok is False and "NULL" in msg

    ok, msg = validate_csv_upload("huge.csv", b"a,b\n" + b"1,2\n" * (3 * 1024 * 1024))
    assert ok is False

    ok, msg = validate_csv_upload("valid_utf8.csv", "제목,조회수\n욕실 시공,120\n".encode("utf-8-sig"))
    assert ok is True and msg == "OK"


def test_security_headers_and_api_no_store():
    client = TestClient(app)

    r_root = client.get("/")
    assert r_root.status_code == 200
    assert r_root.headers.get("x-content-type-options") == "nosniff"
    assert r_root.headers.get("x-frame-options") == "SAMEORIGIN"
    assert r_root.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
    assert "camera=()" in (r_root.headers.get("permissions-policy") or "")
    assert r_root.headers.get("x-permitted-cross-domain-policies") == "none"

    r_api = client.get("/api/health")
    assert r_api.status_code == 200
    assert r_api.headers.get("cache-control") == "no-store"


def test_sns_csv_endpoints_reject_disguised_binary_uploads():
    client = TestClient(app)
    for ep in ("/api/sns/yt/import-csv", "/api/sns/ig/import-csv"):
        r = client.post(
            ep,
            files={"file": ("evil.csv", b"PK\x03\x04not_a_csv", "text/csv")},
        )
        assert r.status_code == 400
        assert "바이너리" in r.json().get("detail", "")


def test_editor_bridge_rejects_oversized_payload():
    client = TestClient(app)
    r = client.post(
        "/api/editor-bridge/patches",
        json={"log_no": "224504056024", "custom_title": "A" * 500},
    )
    assert r.status_code == 422


def test_static_js_has_no_unsafe_href_or_hardcoded_secrets():
    secret_re = re.compile(r"(AIza[0-9A-Za-z\-_]{30,}|sk-[0-9A-Za-z]{20,}|ghp_[0-9A-Za-z]{30,})")
    for path in glob.glob(os.path.join(STUDIO_DIR, "static", "*.js")) + glob.glob(
        os.path.join(STUDIO_DIR, "chrome-extension", "*.js")
    ):
        with open(path, "r", encoding="utf-8") as f:
            src = f.read()
        assert not secret_re.search(src), f"Hardcoded secret pattern found in {path}"
        for m in re.finditer(r'href\s*=\s*"\$\{([^}]+)\}"', src):
            expr = m.group(1).strip()
            assert "safeUrl" in expr or expr == "editUrl" or expr.startswith("/api/"), (
                f"Unsafe href interpolation in {path}: {expr}"
            )


def test_instagram_insights_temporary_skip_env(monkeypatch, tmp_path):
    from collectors.instagram_collector import InstagramCollector
    from core.db import get_conn, init_schema

    db_file = str(tmp_path / "ig_skip_test.db")
    conn = get_conn(db_file)
    init_schema(conn)
    conn.close()

    monkeypatch.setenv("META_SKIP_INSIGHTS", "1")
    monkeypatch.setenv("META_GRAPH_ACCESS_TOKEN", "dummy-token")
    monkeypatch.setenv("META_IG_BUSINESS_ID", "17841473356926648")

    collector = InstagramCollector(db_path=db_file)
    called_endpoints = []

    def fake_graph_get(endpoint, params=None, account_handle="@insil_van"):
        called_endpoints.append(endpoint)
        if endpoint.endswith("/media"):
            return ({"data": []}, {"maxPct": 1.0})
        return (
            {
                "id": "17841473356926648",
                "username": "insil_van",
                "name": "인실반",
                "followers_count": 120,
                "follows_count": 10,
                "media_count": 5,
            },
            {"maxPct": 1.0},
        )

    monkeypatch.setattr(collector, "_graph_get", fake_graph_get)
    res = collector.sync_own_account(handle="@insil_van", limit=5)
    assert res["ok"] is True
    assert not any("insights" in ep for ep in called_endpoints), f"insights should be skipped: {called_endpoints}"
    assert "META_SKIP_INSIGHTS" in (res.get("insightsWarning") or "")

