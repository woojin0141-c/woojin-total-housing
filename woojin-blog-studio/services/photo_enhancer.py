"""
Interior Real-Photo 1-Second Auto-Enhancer (v4.3.4 STEP 1)
- Local-only Pillow (+ optional numpy) pipeline (<0.5s/photo, zero paid external API).
- Original-preserving: NEVER overwrites source image; outputs to `cache/enhanced/{hash}_{channel}.jpg`.
- 5-step clipped pipeline:
  1) EXIF orientation auto-fix (`ImageOps.exif_transpose`)
  2) Gray-World indoor white balance blended 65:35 with original (anti over-correction)
  3) Subtle indoor exposure (+4~8% adaptive), contrast 1.06, saturation 1.05 hard cap
  4) Architectural edge micro-sharpening (`UnsharpMask(radius=1.2, percent=65, threshold=3)`)
  5) Channel-safe sRGB JPEG(92): IG 4:5~1.91:1 center crop & <=1440px; FB/Blog/GBP aspect-kept & <=2048px
- Optional watermark (`add_watermark=True`): bottom-right luma-adaptive white/black logo @ 14% width, 55% opacity.
"""
from __future__ import annotations

import hashlib
import shutil
import time
from pathlib import Path
from typing import Any, Dict, Optional

from PIL import Image, ImageEnhance, ImageFilter, ImageOps, ImageStat

try:
    import numpy as np  # type: ignore
except ImportError:  # pragma: no cover
    np = None  # type: ignore

STUDIO_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = STUDIO_DIR.parent
DEFAULT_CACHE_DIR = STUDIO_DIR / "cache" / "enhanced"
BRAND_ASSETS_DIR = REPO_ROOT / "shorts-pipeline" / "brand_assets"

LOGO_WHITE_PATH = BRAND_ASSETS_DIR / "logo_white_transparent.png"
LOGO_BLACK_PATH = BRAND_ASSETS_DIR / "logo_black_transparent.png"

IG_MIN_ASPECT = 0.80   # 4:5
IG_MAX_ASPECT = 1.91   # 1.91:1


def _compute_file_hash(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def _gray_world_white_balance_blend(rgb_img: Image.Image, blend_ratio: float = 0.35) -> Image.Image:
    """
    Gray-World white balance with 65:35 (original:balanced) blending to prevent over-correction.
    """
    if np is not None:
        arr = np.asarray(rgb_img, dtype=np.float32)
        means = arr.mean(axis=(0, 1))
        avg_gray = float(means.mean())
        if avg_gray < 1.0:
            return rgb_img
        gains = np.clip(avg_gray / np.maximum(means, 1.0), 0.82, 1.18)
        balanced = np.clip(arr * gains, 0, 255)
        blended = np.clip(arr * (1.0 - blend_ratio) + balanced * blend_ratio, 0, 255).astype(np.uint8)
        return Image.fromarray(blended, mode="RGB")

    # Pure Pillow fallback
    stat = ImageStat.Stat(rgb_img)
    r_m, g_m, b_m = stat.mean[:3]
    avg = (r_m + g_m + b_m) / 3.0
    if avg < 1.0:
        return rgb_img
    gains = [
        max(0.82, min(1.18, avg / max(m, 1.0)))
        for m in (r_m, g_m, b_m)
    ]
    r, g, b = rgb_img.split()
    r2 = r.point(lambda p: int(min(255, p * gains[0])))
    g2 = g.point(lambda p: int(min(255, p * gains[1])))
    b2 = b.point(lambda p: int(min(255, p * gains[2])))
    balanced = Image.merge("RGB", (r2, g2, b2))
    return Image.blend(rgb_img, balanced, blend_ratio)


def _apply_watermark(rgb_img: Image.Image) -> Dict[str, Any]:
    """Composite luma-adaptive transparent official logo at bottom-right (14% width, 55% opacity)."""
    w, h = rgb_img.size
    margin = max(16, int(min(w, h) * 0.03))
    target_w = max(80, int(round(w * 0.14)))

    # Inspect bottom-right corner luminance
    crop_x0 = max(0, w - target_w - margin * 2)
    crop_y0 = max(0, h - int(target_w * 0.6) - margin * 2)
    corner = rgb_img.crop((crop_x0, crop_y0, w, h)).convert("L")
    avg_luma = float(ImageStat.Stat(corner).mean[0])

    logo_path = LOGO_WHITE_PATH if avg_luma < 128.0 else LOGO_BLACK_PATH
    if not logo_path.exists():
        alt = LOGO_BLACK_PATH if logo_path == LOGO_WHITE_PATH else LOGO_WHITE_PATH
        logo_path = alt if alt.exists() else logo_path
    if not logo_path.exists():
        return {"applied": False, "reason": "LOGO_FILE_NOT_FOUND", "image": rgb_img}

    with Image.open(logo_path) as logo_raw:
        logo = logo_raw.convert("RGBA")
        lw, lh = logo.size
        if lw <= 0 or lh <= 0:
            return {"applied": False, "reason": "INVALID_LOGO", "image": rgb_img}
        scale = target_w / float(lw)
        new_h = max(1, int(round(lh * scale)))
        logo = logo.resize((target_w, new_h), Image.Resampling.LANCZOS)
        # Apply 55% opacity to alpha channel
        r, g, b, a = logo.split()
        a = a.point(lambda px: int(px * 0.55))
        logo = Image.merge("RGBA", (r, g, b, a))

        base = rgb_img.convert("RGBA")
        pos_x = max(0, w - target_w - margin)
        pos_y = max(0, h - new_h - margin)
        base.alpha_composite(logo, (pos_x, pos_y))
        return {
            "applied": True,
            "logoVariant": "white" if avg_luma < 128.0 else "black",
            "cornerLuma": round(avg_luma, 1),
            "image": base.convert("RGB"),
        }


def enhance_interior_photo(
    input_path: str | Path,
    channel: str = "facebook",
    add_watermark: bool = False,
    *,
    cache_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Enhance an interior photo locally without modifying the original file.
    Saves output to `woojin-blog-studio/cache/enhanced/{hash}_{channel}[_wm].jpg`.
    """
    t0 = time.perf_counter()
    src = Path(input_path)
    if not src.exists():
        return {"ok": False, "error": f"원본 이미지 파일을 찾을 수 없습니다: {src}"}

    ch = (channel or "facebook").strip().lower()
    if ch not in ("instagram", "facebook", "blog", "gbp", "naver_blog", "geo"):
        ch = "facebook"

    file_hash = _compute_file_hash(src)
    out_dir = Path(cache_dir) if cache_dir is not None else DEFAULT_CACHE_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    suffix = "_wm" if add_watermark else ""
    out_path = out_dir / f"{file_hash}_{ch}{suffix}.jpg"

    with Image.open(src) as raw_img:
        # 1) EXIF orientation auto-fix
        img = ImageOps.exif_transpose(raw_img)
        if img.mode != "RGB":
            img = img.convert("RGB")
        orig_w, orig_h = img.size

        # 2) Gray-World white balance (65% original + 35% balanced)
        img = _gray_world_white_balance_blend(img, blend_ratio=0.35)

        # 3) Subtle indoor exposure (+4~8% adaptive), contrast 1.06, saturation 1.05 cap
        mean_luma = float(ImageStat.Stat(img.convert("L")).mean[0])
        if mean_luma < 105.0:
            bright_factor = 1.08
        elif mean_luma < 135.0:
            bright_factor = 1.06
        elif mean_luma < 165.0:
            bright_factor = 1.04
        else:
            bright_factor = 1.00
        if bright_factor > 1.0:
            img = ImageEnhance.Brightness(img).enhance(bright_factor)
        img = ImageEnhance.Contrast(img).enhance(1.06)
        img = ImageEnhance.Color(img).enhance(1.05)

        # 4) Architectural edge sharpening
        img = img.filter(ImageFilter.UnsharpMask(radius=1.2, percent=65, threshold=3))

        # 5) Channel-safe aspect ratio & resolution
        w, h = img.size
        cropped = False
        if ch == "instagram":
            aspect = w / float(h)
            if aspect < IG_MIN_ASPECT:
                target_h = int(round(w / IG_MIN_ASPECT))
                top = max(0, (h - target_h) // 2)
                img = img.crop((0, top, w, top + target_h))
                cropped = True
            elif aspect > IG_MAX_ASPECT:
                target_w = int(round(h * IG_MAX_ASPECT))
                left = max(0, (w - target_w) // 2)
                img = img.crop((left, 0, left + target_w, h))
                cropped = True
            max_long = 1440
        else:
            max_long = 2048

        w, h = img.size
        long_side = max(w, h)
        if long_side > max_long:
            scale = max_long / float(long_side)
            img = img.resize((max(1, int(round(w * scale))), max(1, int(round(h * scale)))), Image.Resampling.LANCZOS)

        # Optional watermark
        wm_info: Dict[str, Any] = {"applied": False}
        if add_watermark:
            wm_res = _apply_watermark(img)
            img = wm_res.pop("image")
            wm_info = wm_res

        final_w, final_h = img.size
        img.save(out_path, format="JPEG", quality=92, optimize=True)

    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    return {
        "ok": True,
        "channel": ch,
        "originalPath": str(src),
        "enhancedPath": str(out_path),
        "originalSize": [orig_w, orig_h],
        "finalSize": [final_w, final_h],
        "aspectRatio": round(final_w / float(final_h), 3),
        "croppedForInstagram": cropped,
        "brightnessFactor": bright_factor,
        "watermark": wm_info,
        "elapsedMs": elapsed_ms,
    }


def copy_enhanced_for_manual_upload(enhanced_path: str | Path, original_path: str | Path) -> str:
    """Copy enhanced JPEG into `<original_parent>/_enhanced_upload/` for drag-and-drop blog/GBP upload."""
    enh = Path(enhanced_path)
    orig = Path(original_path)
    if not enh.exists() or not orig.exists():
        return ""
    dest_dir = orig.parent / "_enhanced_upload"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_file = dest_dir / f"{orig.stem}_enhanced.jpg"
    shutil.copy2(enh, dest_file)
    return str(dest_file)
