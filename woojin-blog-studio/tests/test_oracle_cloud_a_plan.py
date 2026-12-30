"""
Tests for Option A 24/7 Cloud Architecture (Oracle ARM + Google Drive + Cloudflare R2/Tunnel):
- Oracle ARM installer & sync scripts existence and single-worker/security invariants
- Cloudflare R2 zero-dependency S3 SigV4 signing & upload + unconfigured graceful fallback
- `/api/v5/cloud/status` endpoint
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient

STUDIO_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = STUDIO_DIR.parent


def test_oracle_arm_deploy_scripts_and_safety_invariants():
    deploy_dir = REPO_ROOT / "deploy" / "oracle-arm"
    installer = (deploy_dir / "install_woojin_oracle.sh").read_text(encoding="utf-8")
    syncer = (deploy_dir / "sync_and_restart.sh").read_text(encoding="utf-8")
    readme = (deploy_dir / "README_ORACLE_SETUP.md").read_text(encoding="utf-8")

    assert "--workers 1" in installer
    assert "Restart=always" in installer
    assert "chmod 600" in installer
    assert "cloudflared-linux-arm64.deb" in installer
    assert "backup_studio_db_to_drive" in installer
    assert "systemctl restart" in syncer
    assert "Pay-As-You-Go" in readme


def test_r2_sigv4_headers_and_mock_upload(monkeypatch, tmp_path):
    from services.r2_media_uploader import build_s3_sigv4_headers, get_r2_status, upload_jpeg_to_r2

    # Unconfigured fallback
    for k in ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_PUBLIC_BASE_URL"):
        monkeypatch.delenv(k, raising=False)
    assert get_r2_status()["configured"] is False

    img = tmp_path / "sample.jpg"
    img.write_bytes(b"\xff\xd8\xff\xe0TESTJPEG")
    res_unconf = upload_jpeg_to_r2(str(img), "ig/sample.jpg")
    assert res_unconf["ok"] is False and res_unconf["configured"] is False

    # Configured SigV4 upload
    monkeypatch.setenv("R2_ACCOUNT_ID", "acct123")
    monkeypatch.setenv("R2_ACCESS_KEY_ID", "AKIA_TEST")
    monkeypatch.setenv("R2_SECRET_ACCESS_KEY", "SECRET_TEST")
    monkeypatch.setenv("R2_BUCKET_NAME", "woojin-media")
    monkeypatch.setenv("R2_PUBLIC_BASE_URL", "https://media.woojin.example")

    hdrs = build_s3_sigv4_headers(
        method="PUT",
        host="acct123.r2.cloudflarestorage.com",
        canonical_uri="/woojin-media/ig/sample.jpg",
        payload=b"\xff\xd8\xff\xe0TESTJPEG",
        content_type="image/jpeg",
        access_key_id="AKIA_TEST",
        secret_access_key="SECRET_TEST",
        now_utc=datetime(2026, 12, 31, 0, 0, 0, tzinfo=timezone.utc),
    )
    assert hdrs["Authorization"].startswith("AWS4-HMAC-SHA256 Credential=AKIA_TEST/20261231/auto/s3/aws4_request")
    assert "x-amz-content-sha256" in hdrs

    captured = {}

    def fake_put(url, headers, content, timeout):
        captured["url"] = url
        captured["content_type"] = headers["Content-Type"]
        return SimpleNamespace(status_code=200, text="OK")

    res_ok = upload_jpeg_to_r2(str(img), "ig/sample.jpg", http_put=fake_put)
    assert res_ok["ok"] is True
    assert res_ok["publicUrl"] == "https://media.woojin.example/ig/sample.jpg"
    assert captured["url"] == "https://acct123.r2.cloudflarestorage.com/woojin-media/ig/sample.jpg"
    assert captured["content_type"] == "image/jpeg"


def test_cloud_status_endpoint():
    import app as studio_app

    with TestClient(studio_app.app) as client:
        r = client.get("/api/v5/cloud/status")
        assert r.status_code == 200
        d = r.json()
        assert d["ok"] is True
        assert d["installerReady"] is True
        assert "r2" in d
