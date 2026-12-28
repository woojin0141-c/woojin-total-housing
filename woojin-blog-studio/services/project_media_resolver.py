"""
Project Real-Photo Auto-Matching Engine (v4.3.3 STEP 1)
- Resolves a project slug or Korean title against `src/content/projects/*.md` and `public/images/projects/*`.
- Returns up to 3 real site photos with:
  * `public_image_url`: https://woojin-total-housing.pages.dev/... (for Instagram Graph API)
  * `local_image_path`: resolved local file path (for Facebook /photos & local folder open)
  * `aspect_ok_jpeg_url`: Pillow JPEG/aspect (4:5..1.91:1) check & optional HTTP 200 preflight result
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from services.oneclick_publisher import (
    preflight_instagram_image_url,
    validate_and_prepare_instagram_image,
)

STUDIO_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = STUDIO_DIR.parent
PROJECTS_MD_DIR = REPO_ROOT / "src" / "content" / "projects"
PUBLIC_DIR = REPO_ROOT / "public"
HOMEPAGE_BASE_URL = "https://woojin-total-housing.pages.dev"

_TITLE_RE = re.compile(r'^title:\s*["\']?(.+?)["\']?\s*$', re.MULTILINE)
_COVER_RE = re.compile(r'^coverImage:\s*["\']?(.+?)["\']?\s*$', re.MULTILINE)
_GALLERY_SRC_RE = re.compile(r'^\s*-\s*src:\s*["\']?(.+?)["\']?\s*$', re.MULTILINE)
_GALLERY_ALT_RE = re.compile(r'^\s*alt:\s*["\']?(.+?)["\']?\s*$', re.MULTILINE)


def _extract_frontmatter(md_text: str) -> str:
    if md_text.startswith("---"):
        parts = md_text.split("---", 2)
        if len(parts) >= 3:
            return parts[1]
    return md_text[:2500]


def _parse_project_md(md_path: Path) -> Dict[str, Any]:
    raw = md_path.read_text(encoding="utf-8", errors="ignore")
    fm = _extract_frontmatter(raw)
    title_m = _TITLE_RE.search(fm)
    cover_m = _COVER_RE.search(fm)

    # Only inspect gallery section (exclude beforeImages)
    gallery_block = fm
    before_idx = fm.find("beforeImages:")
    if before_idx != -1:
        gallery_block = fm[:before_idx]

    gallery_srcs = _GALLERY_SRC_RE.findall(gallery_block)
    gallery_alts = _GALLERY_ALT_RE.findall(gallery_block)

    images: List[Dict[str, str]] = []
    if cover_m:
        images.append({"rel_path": cover_m.group(1).strip(), "alt": "대표 시공 사진"})
    for idx, src in enumerate(gallery_srcs):
        s = src.strip()
        if s and all(x["rel_path"] != s for x in images):
            alt = gallery_alts[idx].strip() if idx < len(gallery_alts) else f"시공 갤러리 {idx + 1}"
            images.append({"rel_path": s, "alt": alt})

    return {
        "slug": md_path.stem,
        "title": title_m.group(1).strip() if title_m else md_path.stem,
        "images": images,
    }


def _load_all_project_media_index() -> List[Dict[str, Any]]:
    if not PROJECTS_MD_DIR.exists():
        return []
    out: List[Dict[str, Any]] = []
    for p in sorted(PROJECTS_MD_DIR.glob("*.md")):
        try:
            out.append(_parse_project_md(p))
        except Exception:
            continue
    return out


def _normalize_match_tokens(text: str) -> List[str]:
    cleaned = re.sub(r"[^0-9a-zA-Z가-힣]+", " ", str(text or "").lower()).strip()
    return [t for t in cleaned.split() if len(t) >= 2]


def _find_best_project(query: str, index: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    q = str(query or "").strip().lower()
    if not q or not index:
        return None

    # 1. Exact slug match
    for item in index:
        if item["slug"].lower() == q:
            return item

    # 2. Substring match on slug or title
    for item in index:
        if q in item["slug"].lower() or q in item["title"].lower():
            return item

    # 3. Token overlap score
    q_tokens = set(_normalize_match_tokens(q))
    if not q_tokens:
        return None
    best_item = None
    best_score = 0
    for item in index:
        hay = set(_normalize_match_tokens(f"{item['slug']} {item['title']}"))
        score = len(q_tokens & hay)
        if score > best_score:
            best_score = score
            best_item = item
    return best_item if best_score > 0 else None


def resolve_project_media(
    project_slug_or_title: str,
    *,
    channel: str = "facebook",
    max_photos: int = 6,
    run_preflight: bool = False,
    http_request: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """
    Auto-match 1~3 real site photos for a given project slug or Korean title.
    Always returns `public_image_url`, `local_image_path`, `aspect_ok_jpeg_url`, and `photos`.
    """
    index = _load_all_project_media_index()
    matched = _find_best_project(project_slug_or_title, index)

    if not matched:
        return {
            "ok": False,
            "matchedSlug": "",
            "matchedTitle": "",
            "public_image_url": "",
            "local_image_path": "",
            "aspect_ok_jpeg_url": {"ok": False, "reason": "PROJECT_NOT_FOUND"},
            "photos": [],
        }

    photos: List[Dict[str, Any]] = []
    for img in matched["images"]:
        rel = img["rel_path"]
        if not rel.startswith("/"):
            rel = "/" + rel
        local_path = (PUBLIC_DIR / rel.lstrip("/")).resolve()
        if not local_path.exists():
            continue
        pub_url = f"{HOMEPAGE_BASE_URL}{rel}"
        photos.append(
            {
                "rel_path": rel,
                "public_image_url": pub_url,
                "local_image_path": str(local_path),
                "alt": img.get("alt") or matched["title"],
            }
        )
        if len(photos) >= max(1, min(int(max_photos), 10)):
            break

    # Fallback: scan public/images/projects/<slug> directly if frontmatter had no valid files
    if not photos:
        proj_dir = PUBLIC_DIR / "images" / "projects" / matched["slug"]
        if proj_dir.exists():
            for fp in sorted(proj_dir.iterdir()):
                if fp.suffix.lower() in (".jpg", ".jpeg", ".webp", ".png") and not fp.name.startswith("before"):
                    rel = f"/images/projects/{matched['slug']}/{fp.name}"
                    photos.append(
                        {
                            "rel_path": rel,
                            "public_image_url": f"{HOMEPAGE_BASE_URL}{rel}",
                            "local_image_path": str(fp.resolve()),
                            "alt": matched["title"],
                        }
                    )
                    if len(photos) >= max(1, min(int(max_photos), 10)):
                        break

    if not photos:
        return {
            "ok": False,
            "matchedSlug": matched["slug"],
            "matchedTitle": matched["title"],
            "public_image_url": "",
            "local_image_path": "",
            "aspect_ok_jpeg_url": {"ok": False, "reason": "NO_LOCAL_PHOTOS"},
            "photos": [],
        }

    primary = photos[0]
    ig_cover_file = PUBLIC_DIR / "images" / "ig-covers" / f"{matched['slug']}.jpg"
    ig_public_url = f"{HOMEPAGE_BASE_URL}/images/ig-covers/{matched['slug']}.jpg" if ig_cover_file.exists() else primary["public_image_url"]
    ch_norm = (channel or "facebook").strip().lower()
    selected_pub_url = ig_public_url if ch_norm == "instagram" else primary["public_image_url"]

    prep = validate_and_prepare_instagram_image(ig_cover_file if ig_cover_file.exists() else Path(primary["local_image_path"]))
    preflight_res: Optional[Dict[str, Any]] = None
    if run_preflight:
        preflight_res = preflight_instagram_image_url(ig_public_url, http_request=http_request)

    aspect_info: Dict[str, Any] = {
        "ok": bool(prep.get("ok")) and (preflight_res["ok"] if preflight_res is not None else True),
        "aspectRatio": prep.get("aspectRatio"),
        "publicJpegUrl": ig_public_url if ig_cover_file.exists() else "",
        "jpegReadyLocalPath": str(ig_cover_file.resolve()) if ig_cover_file.exists() else prep.get("outputPath", ""),
        "originalFormat": prep.get("originalFormat", ""),
        "convertedToJpeg": bool(prep.get("convertedToJpeg")),
        "preflightChecked": run_preflight,
        "preflightOk": preflight_res["ok"] if preflight_res is not None else None,
        "preflightDetail": preflight_res,
    }

    # Build 2~6 photo lists for Carousel (IG) and Album (FB)
    ig_gallery_dir = PUBLIC_DIR / "images" / "ig-gallery" / matched["slug"]
    ig_public_urls: List[str] = []
    if ig_cover_file.exists():
        ig_public_urls.append(ig_public_url)
    if ig_gallery_dir.exists():
        for gfp in sorted(ig_gallery_dir.glob("*.jpg")):
            u = f"{HOMEPAGE_BASE_URL}/images/ig-gallery/{matched['slug']}/{gfp.name}"
            if u not in ig_public_urls:
                ig_public_urls.append(u)
            if len(ig_public_urls) >= max(2, min(int(max_photos), 6)):
                break
    if not ig_public_urls:
        ig_public_urls = [p["public_image_url"] for p in photos[:6]]

    local_paths = [p["local_image_path"] for p in photos[:6]]

    return {
        "ok": True,
        "matchedSlug": matched["slug"],
        "matchedTitle": matched["title"],
        "public_image_url": selected_pub_url,
        "ig_public_image_url": ig_public_url,
        "ig_public_image_urls": ig_public_urls[:6],
        "local_image_path": primary["local_image_path"],
        "local_image_paths": local_paths,
        "aspect_ok_jpeg_url": aspect_info,
        "photos": photos,
    }
