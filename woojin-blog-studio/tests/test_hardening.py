import io
import os
import re
import sqlite3
import subprocess
import sys
import threading
import zipfile

import openpyxl
import pytest
from fastapi.testclient import TestClient

STUDIO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if STUDIO_DIR not in sys.path:
    sys.path.insert(0, STUDIO_DIR)

from app import app, create_app
from core.analyzer import WOOJIN_USER_DICT_WORDS, init_kiwi_singleton
from core.db import backup_database, get_conn, init_schema, write_tx
from core.keyword_api import export_keywords_excel
from core.rate_limiter import (
    QuotaExceededError,
    SQLiteNaverRateLimiter,
    clamp_naver_search_params,
    load_api_limits,
)
from core.security import (
    build_allowed_hosts,
    build_allowed_origins,
    export_safe_csv_bytes,
    sanitize_spreadsheet_cell,
    validate_excel_upload,
    verify_studio_access_token,
)


# ============================================================
# Gate 1: Dependency Security (defusedxml + Starlette >= 1.0.1)
# ============================================================
def test_openpyxl_defusedxml_enabled():
    assert openpyxl.DEFUSEDXML is True


def test_starlette_patched_version():
    import starlette
    parts = tuple(int(x) for x in starlette.__version__.split(".")[:3])
    assert parts >= (1, 0, 1), f"Vulnerable starlette version detected: {starlette.__version__}"


# ============================================================
# Gate 2: SQLite WAL, 20-Thread Concurrent Writes, & Online Backup
# ============================================================
def test_sqlite_wal_pragmas_and_20_thread_concurrent_writes(tmp_path):
    db_file = str(tmp_path / "concurrency_test.db")
    conn = get_conn(db_file)
    init_schema(conn)
    assert str(conn.execute("PRAGMA journal_mode;").fetchone()[0]).lower() == "wal"
    assert int(conn.execute("PRAGMA busy_timeout;").fetchone()[0]) == 5000
    assert int(conn.execute("PRAGMA foreign_keys;").fetchone()[0]) == 1
    conn.close()

    errors = []

    def worker(tid: int):
        try:
            for step in range(5):
                with write_tx(db_file) as wconn:
                    wconn.execute(
                        "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
                        (f"t{tid}_s{step}", f"val_{tid}_{step}"),
                    )
        except Exception as exc:
            errors.append((tid, repr(exc)))

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert errors == [], f"SQLite concurrency errors occurred: {errors}"

    check_conn = get_conn(db_file)
    cnt = check_conn.execute("SELECT COUNT(*) FROM settings WHERE key LIKE 't%_s%'").fetchone()[0]
    check_conn.close()
    assert cnt == 100


def test_sqlite_online_backup_and_14_file_rotation(tmp_path):
    db_file = str(tmp_path / "src.db")
    conn = get_conn(db_file)
    init_schema(conn)
    conn.execute("INSERT INTO settings (key, value) VALUES ('backup_probe', 'ok')")
    conn.commit()
    conn.close()

    bdir = str(tmp_path / "backups" / "db")
    last_res = None
    for _ in range(16):
        last_res = backup_database(backup_dir=bdir, keep_latest=14, db_path=db_file)
        assert last_res["ok"] is True

    assert last_res["retainedCount"] == 14
    assert os.path.exists(last_res["path"])
    # Verify backup DB is readable and intact
    bconn = sqlite3.connect(last_res["path"])
    val = bconn.execute("SELECT value FROM settings WHERE key='backup_probe'").fetchone()[0]
    bconn.close()
    assert val == "ok"


# ============================================================
# Gate 3: Formula Injection, ZIP Bomb Defense, & XSS escapeHtml
# ============================================================
def test_formula_injection_defense_excel_and_csv():
    payloads = [
        "=CMD|' /C calc'!A0",
        "+2+5+cmd|' /C calc'!A0",
        "-2+3+cmd|' /C calc'!A0",
        "@SUM(1+1)*cmd|' /C calc'!A0",
        "\t=1+1",
        "\r=1+1",
    ]
    for p in payloads:
        sanitized = sanitize_spreadsheet_cell(p)
        assert sanitized.startswith("'"), f"Failed to escape formula payload: {p!r}"

    # Numeric values remain numeric
    assert sanitize_spreadsheet_cell(123) == 123
    assert sanitize_spreadsheet_cell(4.56) == 4.56
    assert sanitize_spreadsheet_cell("부산 욕실 리모델링") == "부산 욕실 리모델링"

    # Excel export applies escaping cleanly
    xlsx_bytes = export_keywords_excel([
        {"keyword": "=HYPERLINK(\"http://evil\",\"click\")", "pcVolume": 100, "moVolume": 200, "totalVolume": 300, "blogDocCount": 50, "saturation": 0.17, "grade": "@BAD", "woojinPostCount": 1}
    ])
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes))
    ws = wb.active
    assert ws["A2"].value.startswith("'=")
    assert ws["G2"].value.startswith("'@")
    wb.close()

    # CSV export applies escaping cleanly
    csv_text = export_safe_csv_bytes(["kw"], [["=1+1"], ["+CMD"], ["-SUM"]]).decode("utf-8-sig")
    assert "'=1+1" in csv_text
    assert "'+CMD" in csv_text
    assert "'-SUM" in csv_text


def test_excel_upload_magic_bytes_size_and_zip_bomb_defense():
    # 1. Non-xlsx extension rejected
    ok, msg = validate_excel_upload("evil.xls", b"PK\x03\x04dummy")
    assert ok is False

    # 2. Invalid magic bytes rejected
    ok, msg = validate_excel_upload("fake.xlsx", b"NOT_A_ZIP_FILE_AT_ALL")
    assert ok is False and "매직바이트" in msg

    # 3. Over 20MB rejected
    ok, msg = validate_excel_upload("huge.xlsx", b"PK\x03\x04" + b"0" * (20 * 1024 * 1024 + 10))
    assert ok is False and "20MB" in msg

    # 4. ZIP Bomb (small compressed payload, >100MB uncompressed) rejected
    bomb_buf = io.BytesIO()
    with zipfile.ZipFile(bomb_buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        # 105 MB of zeroes compresses down to ~105 KB!
        zf.writestr("xl/worksheets/sheet1.xml", b"0" * (105 * 1024 * 1024))
    bomb_bytes = bomb_buf.getvalue()
    assert len(bomb_bytes) < 2 * 1024 * 1024  # tiny compressed size
    ok, msg = validate_excel_upload("bomb.xlsx", bomb_bytes)
    assert ok is False and "ZIP Bomb" in msg

    # 5. Valid small XLSX passes
    valid_buf = io.BytesIO()
    wb = openpyxl.Workbook()
    wb.save(valid_buf)
    wb.close()
    ok, msg = validate_excel_upload("valid.xlsx", valid_buf.getvalue())
    assert ok is True


def test_frontend_xss_escape_html_and_safe_url():
    js_path = os.path.join(STUDIO_DIR, "static", "app.js")
    with open(js_path, "r", encoding="utf-8") as f:
        js_code = f.read()

    assert "function escapeHtml(" in js_code
    assert "function safeUrl(" in js_code

    # Run real Node.js check against the exact escapeHtml & safeUrl definitions in static/app.js
    m_esc = re.search(r"function escapeHtml\(s\)\s*\{[\s\S]*?\n\}", js_code)
    m_url = re.search(r"function safeUrl\(u\)\s*\{[\s\S]*?\n\}", js_code)
    assert m_esc and m_url

    probe_js = (
        m_esc.group(0)
        + "\n"
        + m_url.group(0)
        + """
const xss = `<img src=x onerror="alert('xss')">`;
const out = escapeHtml(xss);
if (out.includes("<") || out.includes(">") || out.includes("'") || out.includes('"')) {
  throw new Error("escapeHtml failed: " + out);
}
if (safeUrl("javascript:alert(1)") !== "#") {
  throw new Error("safeUrl failed to block javascript:");
}
if (safeUrl("https://blog.naver.com/woojin0141/123") !== "https://blog.naver.com/woojin0141/123") {
  throw new Error("safeUrl blocked valid https url");
}
console.log("XSS_OK");
"""
    )
    proc = subprocess.run(["node", "-e", probe_js], capture_output=True, text=True, check=True)
    assert "XSS_OK" in proc.stdout


# ============================================================
# Gate 4: Naver API Atomic Limiter, Config & 24h SQLite Cache
# ============================================================
def test_naver_api_limits_atomic_limiter_and_24h_cache(tmp_path):
    limits = load_api_limits()
    assert limits["naver_search"]["qps_max"] == 8
    assert limits["naver_search"]["cache_ttl_hours"] == 24
    assert clamp_naver_search_params(display=999, start=5000) == (
        limits["naver_search"]["display_max"],
        limits["naver_search"]["start_max"],
    )

    db_file = str(tmp_path / "limiter_test.db")
    conn = get_conn(db_file)
    init_schema(conn)
    conn.close()

    limiter = SQLiteNaverRateLimiter(
        db_path=db_file,
        limits={
            "naver_search": {
                "display_max": 100,
                "start_max": 1000,
                "qps_max": 3,
                "daily_limit": 5,
                "cache_ttl_hours": 24,
            }
        },
    )

    # Wait briefly if we are near the end of a wall-clock second to prevent 1s boundary flake
    import time as _time
    frac = _time.time() % 1.0
    if frac > 0.65:
        _time.sleep(1.03 - frac)

    # Atomic QPS limit enforcement (wait_on_qps=False)
    for expected in (1, 2, 3):
        info = limiter.acquire("naver_search", cost=1, wait_on_qps=False)
        assert info["secCount"] == expected
        assert info["dayCount"] == expected

    with pytest.raises(QuotaExceededError):
        limiter.acquire("naver_search", cost=1, wait_on_qps=False)

    # 24h SQLite cache hit
    limiter.set_cache("naver_blog_total:부산욕실리모델링", {"total": 258329}, service="naver_search", ttl_hours=24)
    hit = limiter.get_cache("naver_blog_total:부산욕실리모델링")
    assert hit == {"total": 258329}

    # Expired cache returns None
    limiter.set_cache("expired_key", {"total": 1}, service="naver_search", ttl_hours=0)
    assert limiter.get_cache("expired_key") is None


# ============================================================
# Gate 5: Security Middleware, Kiwi Singleton/Dict, /health & Regression
# ============================================================
def test_kiwi_singleton_and_woojin_user_dictionary():
    k1, eng1 = init_kiwi_singleton()
    k2, eng2 = init_kiwi_singleton()
    assert eng1 == "kiwipiepy" and eng2 == "kiwipiepy"
    assert k1 is k2, "Kiwi must be initialized as a single process-wide singleton"

    sample = "현대보닥월과 보닥필름, 디아망, 에디톤, 졸리컷, 휴젠뜨, 융스위치, 더룸솔루션, 깜포르테, 무몰딩, 9mm문선, 히든도어, 조적욕조, 매립수전, 포세린 시공"
    tokens = [t.form for t in k1.tokenize(sample)]
    for term in ("보닥필름", "현대보닥월", "디아망", "에디톤", "졸리컷", "휴젠뜨", "융스위치", "더룸솔루션", "깜포르테", "무몰딩", "히든도어", "조적욕조", "매립수전", "포세린"):
        assert term in tokens, f"User dict term '{term}' not tokenized cleanly: {tokens}"
    assert len(WOOJIN_USER_DICT_WORDS) == 16


def test_cors_and_trusted_host_no_wildcard():
    hosts = build_allowed_hosts("192.168.0.10", "100.64.0.5")
    origins, regex = build_allowed_origins("192.168.0.10", "100.64.0.5", 8765)
    assert "*" not in hosts
    assert "*" not in origins
    assert "localhost" in hosts and "127.0.0.1" in hosts
    assert "http://localhost:8765" in origins


def test_token_guard_and_production_docs_disabled(monkeypatch):
    monkeypatch.setenv("STUDIO_ENV", "production")
    monkeypatch.setenv("STUDIO_ACCESS_TOKEN", "super-secret-studio-token")

    prod_app = create_app()
    with TestClient(prod_app) as client:
        # /docs, /redoc, /openapi.json disabled in production
        assert client.get("/docs").status_code == 404
        assert client.get("/redoc").status_code == 404
        assert client.get("/openapi.json").status_code == 404

        # GET /health still works without token
        assert client.get("/health").status_code == 200

        # State-changing POST without token blocked with 401
        r_no_tok = client.post("/api/draft/analyze", json={"title": "테스트", "body": "테스트 본문", "image_count": 20})
        assert r_no_tok.status_code == 401

        # With X-Studio-Token header -> 200 OK
        r_hdr = client.post(
            "/api/draft/analyze",
            headers={"X-Studio-Token": "super-secret-studio-token"},
            json={"title": "테스트", "body": "테스트 본문", "image_count": 20},
        )
        assert r_hdr.status_code == 200

        # With studio_token cookie -> 200 OK
        client.cookies.set("studio_token", "super-secret-studio-token")
        r_ck = client.post("/api/draft/analyze", json={"title": "테스트", "body": "테스트 본문", "image_count": 20})
        assert r_ck.status_code == 200


def test_health_and_blog_studio_api_regression():
    with TestClient(app) as client:
        # GET /health HTTP 200
        rh = client.get("/health")
        assert rh.status_code == 200
        hd = rh.json()
        assert hd["ok"] is True
        assert hd["sqliteJournalMode"] == "WAL"
        assert hd["defusedxml"] is True
        assert hd["postsCount"] >= 287
        assert hd["lockedCount"] >= 49  # Permanent 49+ LOCKED whitelist intact!

        # GET /api/health
        rah = client.get("/api/health")
        assert rah.status_code == 200
        assert rah.json()["lockedCount"] >= 49

        # GET /api/dashboard
        rd = client.get("/api/dashboard")
        assert rd.status_code == 200
        assert "wIndex" in rd.json()

        # GET /api/posts
        rp = client.get("/api/posts?locked=LOCKED")
        assert rp.status_code == 200
        assert rp.json()["total"] >= 49

        # POST /api/draft/analyze
        ra = client.post(
            "/api/draft/analyze",
            json={
                "title": "[해운대 센텀SK뷰 34평] 600각 포세린 욕실 조적욕조 시공 후기",
                "body": "현대보닥월과 보닥필름, 졸리컷, 매립수전, 휴젠뜨로 마감했습니다.",
                "image_count": 25,
                "target_keyword": "센텀SK뷰 욕실",
            },
        )
        assert ra.status_code == 200
        assert ra.json()["morphEngine"] == "kiwipiepy"

        # POST /api/system/backup
        rb = client.post("/api/system/backup")
        assert rb.status_code == 200
        bd = rb.json()
        assert bd["ok"] is True
        assert os.path.exists(bd["path"])
        assert bd["retainedCount"] <= 14

        # GET /api/system/quota
        rq = client.get("/api/system/quota")
        assert rq.status_code == 200
        assert rq.json()["ok"] is True
