"""
Unit & Integration Tests for Interior Photo Auto-Enhancer & Drive Worker (v4.3.5 STEP 4):
1. Original file SHA-256 hash immutable (never overwritten)
2. Non-standard wide/tall image -> Instagram 4:5 ~ 1.91:1 sRGB JPEG <= 1440px conversion
3. EXIF orientation auto-fix (`ImageOps.exif_transpose`)
4. Optional watermark ON/OFF behavior (luma-adaptive white/black logo)
5. `/health` exposes `driveBridgeActive: True`, `lastPollAt`, and `version: "v4.3.5"`
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

STUDIO_DIR = Path(__file__).resolve().parent.parent
if str(STUDIO_DIR) not in sys.path:
    sys.path.insert(0, str(STUDIO_DIR))

from app import app, APP_VERSION
from services.photo_enhancer import enhance_interior_photo


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# ---------------------------------------------------------------------------
# 1. Original file hash immutability (zero mutation of source image)
# ---------------------------------------------------------------------------
def test_original_file_hash_unchanged_after_enhancement(tmp_path: Path):
    src = tmp_path / "interior_raw.png"
    Image.new("RGB", (1200, 900), color=(110, 95, 80)).save(src, format="PNG")
    before_hash = _sha256(src)

    res = enhance_interior_photo(src, channel="facebook", add_watermark=False, cache_dir=tmp_path / "cache")
    assert res["ok"] is True
    assert Path(res["enhancedPath"]).exists()
    assert Path(res["enhancedPath"]).resolve() != src.resolve()
    assert _sha256(src) == before_hash, "Source image must NEVER be modified!"


# ---------------------------------------------------------------------------
# 2. Non-standard wide & tall images -> Instagram 4:5 ~ 1.91:1 JPEG <= 1440px
# ---------------------------------------------------------------------------
def test_instagram_aspect_crop_and_jpeg_spec(tmp_path: Path):
    wide_src = tmp_path / "pano_wide.png"
    Image.new("RGB", (2400, 600), color=(140, 130, 120)).save(wide_src, format="PNG")
    r_wide = enhance_interior_photo(wide_src, channel="instagram", cache_dir=tmp_path / "cache")
    assert r_wide["ok"] is True
    assert r_wide["croppedForInstagram"] is True
    assert 0.80 <= r_wide["aspectRatio"] <= 1.91
    assert max(r_wide["finalSize"]) <= 1440
    with Image.open(r_wide["enhancedPath"]) as out_im:
        assert out_im.format == "JPEG"

    tall_src = tmp_path / "tall_strip.png"
    Image.new("RGB", (600, 2000), color=(120, 120, 125)).save(tall_src, format="PNG")
    r_tall = enhance_interior_photo(tall_src, channel="instagram", cache_dir=tmp_path / "cache")
    assert r_tall["ok"] is True
    assert r_tall["croppedForInstagram"] is True
    assert 0.80 <= r_tall["aspectRatio"] <= 1.91
    assert max(r_tall["finalSize"]) <= 1440


# ---------------------------------------------------------------------------
# 3. EXIF orientation auto-fix (90-degree rotated smartphone photo)
# ---------------------------------------------------------------------------
def test_exif_orientation_auto_transpose(tmp_path: Path):
    src = tmp_path / "exif_rotated.jpg"
    im = Image.new("RGB", (800, 400), color=(150, 145, 140))
    exif = im.getexif()
    exif[274] = 6  # Orientation = Rotate 90 CW -> transposed becomes 400x800
    im.save(src, format="JPEG", exif=exif)

    res = enhance_interior_photo(src, channel="facebook", cache_dir=tmp_path / "cache")
    assert res["ok"] is True
    assert res["originalSize"] == [400, 800]
    assert res["finalSize"] == [400, 800]


# ---------------------------------------------------------------------------
# 4. Watermark ON/OFF behavior (dark background -> white logo, bright -> black logo)
# ---------------------------------------------------------------------------
def test_watermark_on_off_and_luma_adaptive(tmp_path: Path):
    dark_src = tmp_path / "dark_room.jpg"
    Image.new("RGB", (1000, 800), color=(30, 30, 35)).save(dark_src, format="JPEG")

    r_off = enhance_interior_photo(dark_src, channel="facebook", add_watermark=False, cache_dir=tmp_path / "cache")
    assert r_off["ok"] is True
    assert r_off["watermark"]["applied"] is False

    r_on_dark = enhance_interior_photo(dark_src, channel="facebook", add_watermark=True, cache_dir=tmp_path / "cache")
    assert r_on_dark["ok"] is True
    assert r_on_dark["watermark"]["applied"] is True
    assert r_on_dark["watermark"]["logoVariant"] == "white"

    bright_src = tmp_path / "bright_room.jpg"
    Image.new("RGB", (1000, 800), color=(235, 235, 235)).save(bright_src, format="JPEG")
    r_on_bright = enhance_interior_photo(bright_src, channel="facebook", add_watermark=True, cache_dir=tmp_path / "cache")
    assert r_on_bright["ok"] is True
    assert r_on_bright["watermark"]["applied"] is True
    assert r_on_bright["watermark"]["logoVariant"] == "black"


# ---------------------------------------------------------------------------
# 5. /health exposes driveBridgeActive, lastPollAt, and unified version v4.3.5
# ---------------------------------------------------------------------------
def test_health_exposes_drive_bridge_active_and_v434():
    assert APP_VERSION == "v4.3.5"
    with TestClient(app) as client:
        r = client.get("/health")
        assert r.status_code == 200
        data = r.json()
        assert data["version"] == "v4.3.5"
        assert data["driveBridgeActive"] is True
        assert "lastPollAt" in data
