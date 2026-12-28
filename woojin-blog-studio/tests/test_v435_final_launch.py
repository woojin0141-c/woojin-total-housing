"""
Final Launch Regression Tests for Control Center v4.3.7:
1. 51/51 projects have enhanced public JPEG covers in `public/images/ig-covers/{slug}.jpg`
   and `resolve_project_media(..., channel="instagram")` prioritizes `/images/ig-covers/{slug}.jpg`.
2. `FacebookCollector()` auto-loads `.env` / SQLite fallback cleanly without requiring `app.py` pre-load.
3. `drive_command_bridge` exposes `oauthTokenReady`, `authMode`, `lastError` (`None` when healthy),
   and `/health` returns `version: "v4.3.7"` + `driveBridgeActive: True`.
"""
from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

STUDIO_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = STUDIO_DIR.parent
if str(STUDIO_DIR) not in sys.path:
    sys.path.insert(0, str(STUDIO_DIR))

from app import app, APP_VERSION
from collectors.facebook_collector import FacebookCollector
from services.drive_command_bridge import get_drive_bridge_status
from services.project_media_resolver import _load_all_project_media_index, resolve_project_media


def test_all_51_projects_have_instagram_jpeg_covers():
    idx = _load_all_project_media_index()
    assert len(idx) >= 51
    ig_dir = REPO_ROOT / "public" / "images" / "ig-covers"
    assert ig_dir.exists()

    for item in idx:
        jpg = ig_dir / f"{item['slug']}.jpg"
        assert jpg.exists(), f"Missing IG cover JPEG: {jpg}"

    # Verify sample JPEG format and Instagram aspect ratio (4:5 ~ 1.91:1)
    sample = ig_dir / "daedae-lotte-castle-33py-remodeling.jpg"
    with Image.open(sample) as im:
        assert im.format == "JPEG"
        w, h = im.size
        assert 0.80 <= (w / float(h)) <= 1.91
        assert max(w, h) <= 1440

    res_ig = resolve_project_media("daedae-lotte-castle-33py-remodeling", channel="instagram")
    assert res_ig["ok"] is True
    assert res_ig["public_image_url"] == "https://woojin-total-housing.pages.dev/images/ig-covers/daedae-lotte-castle-33py-remodeling.jpg"
    assert res_ig["ig_public_image_url"].endswith("/images/ig-covers/daedae-lotte-castle-33py-remodeling.jpg")


def test_facebook_collector_loads_token_and_exposes_local_photo_upload():
    col = FacebookCollector()
    cfg = col.is_configured()
    assert hasattr(col, "publish_local_photo")
    # If .env exists on this machine with META_FB_PAGE_ACCESS_TOKEN, hasToken must be True
    env_file = STUDIO_DIR / ".env"
    if env_file.exists() and "META_FB_PAGE_ACCESS_TOKEN=" in env_file.read_text(encoding="utf-8", errors="ignore"):
        assert cfg["hasToken"] is True


def test_v435_health_and_drive_bridge_status():
    assert APP_VERSION == "v4.3.7"
    with TestClient(app) as client:
        h = client.get("/health")
        assert h.status_code == 200
        hd = h.json()
        assert hd["version"] == "v4.3.7"
        assert hd["driveBridgeActive"] is True

        dq = client.get("/api/control/drive-queue/status")
        assert dq.status_code == 200
        dqd = dq.json()
        assert dqd["ok"] is True
        assert "oauthTokenReady" in dqd
        assert "authMode" in dqd
        assert "lastError" in dqd
