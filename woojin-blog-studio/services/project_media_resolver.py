"""
Project Real-Photo Auto-Matching Engine (v4.3.3 STEP 1)
- Resolves a project slug or Korean title against `src/content/projects/*.md` and `public/images/projects/*`.
- Returns up to 3 real site photos with:
  * `public_image_url`: https://woojin-total-housing.pages.dev/... (for Instagram Graph API)
  * `local_image_path`: resolved local file path (for Facebook /photos & local folder open)
  * `aspect_ok_jpeg_url`: Pillow JPEG/aspect (4:5..1.91:1) check & optional HTTP 200 preflight result
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from services.oneclick_publisher import (
    preflight_instagram_image_url,
    validate_and_prepare_instagram_image,
)

STUDIO_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = STUDIO_DIR.parent
PROJECTS_MD_DIR = REPO_ROOT / "src" / "content" / "projects"
PUBLIC_DIR = REPO_ROOT / "public"
HOMEPAGE_BASE_URL = "https://woojin-total-housing.pages.dev"

# Standard 7-room showcase order for Woojin room-by-room series publishing
ROOM_ORDER: Tuple[str, ...] = ("거실", "주방", "안방", "작은방", "드레스룸", "욕실", "현관")

_ROOM_KEYWORDS: List[Tuple[str, Tuple[str, ...]]] = [
    ("드레스룸", ("드레스룸", "시스템장", "화장대", "파우더룸", "덴버", "스타일러")),
    ("욕실", ("욕실", "화장실", "샤워", "세면대", "양변기", "도기", "바스", "휴젠뜨")),
    ("주방", ("주방", "싱크대", "아일랜드", "식탁", "냉장고장", "팬트리", "키친", "후드")),
    ("현관", ("현관", "중문", "신발장", "전실", "파티션", "벤치")),
    ("작은방", ("작은방", "아이방", "자녀방", "서재", "공부방", "더룸", "침실2", "침실3", "트윈")),
    ("안방", ("안방", "부부침실", "침실", "마스터룸", "붙박이장")),
    ("거실", ("거실", "복도", "아트월", "우물천장", "실링팬", "소파", "베란다", "발코니", "거실창")),
]

_TITLE_RE = re.compile(r'^title:\s*["\']?(.+?)["\']?\s*$', re.MULTILINE)
_COVER_RE = re.compile(r'^coverImage:\s*["\']?(.+?)["\']?\s*$', re.MULTILINE)
_COVER_ALT_RE = re.compile(r'^coverAlt:\s*["\']?(.+?)["\']?\s*$', re.MULTILINE)
_LOCATION_RE = re.compile(r'^location:\s*["\']?(.+?)["\']?\s*$', re.MULTILINE)
_AREA_RE = re.compile(r'^area:\s*["\']?(.+?)["\']?\s*$', re.MULTILINE)
_GALLERY_SRC_RE = re.compile(r'^\s*-\s*src:\s*["\']?(.+?)["\']?\s*$')
_GALLERY_ALT_RE = re.compile(r'^\s*alt:\s*["\']?(.+?)["\']?\s*$')
_GALLERY_SECTION_RE = re.compile(r'^\s*section:\s*["\']?(.+?)["\']?\s*$')


def _file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def classify_room(section: str = "", alt: str = "", rel_path: str = "") -> str:
    """Classify a finished interior photo into one of the 7 Woojin room categories (or '기타')."""
    # Prioritize explicit section heading first, then alt text, then filename hints
    for text in (str(section or ""), str(alt or ""), str(rel_path or "")):
        low = text.lower()
        if not low.strip():
            continue
        for room_name, kws in _ROOM_KEYWORDS:
            if any(kw in low for kw in kws):
                return room_name
    return "기타"


def _extract_frontmatter(md_text: str) -> str:
    if md_text.startswith("---"):
        parts = md_text.split("---", 2)
        if len(parts) >= 3:
            return parts[1]
    return md_text[:2500]


def _parse_gallery_items(gallery_block: str) -> List[Dict[str, str]]:
    """Parse gallery entries keeping src, alt, and section accurately aligned."""
    items: List[Dict[str, str]] = []
    in_gallery = False
    cur: Optional[Dict[str, str]] = None
    for ln in gallery_block.splitlines():
        stripped = ln.strip()
        if not in_gallery:
            if stripped.startswith("gallery:"):
                in_gallery = True
            continue
        if stripped and not ln.startswith((" ", "\t")) and not stripped.startswith("-"):
            break
        m_src = _GALLERY_SRC_RE.match(ln)
        if m_src:
            if cur and cur.get("src"):
                items.append(cur)
            cur = {"src": m_src.group(1).strip(), "alt": "", "section": ""}
            continue
        if cur is not None:
            m_alt = _GALLERY_ALT_RE.match(ln)
            if m_alt:
                cur["alt"] = m_alt.group(1).strip()
                continue
            m_sec = _GALLERY_SECTION_RE.match(ln)
            if m_sec:
                cur["section"] = m_sec.group(1).strip()
                continue
    if cur and cur.get("src"):
        items.append(cur)
    return items


def _parse_project_md(md_path: Path) -> Dict[str, Any]:
    raw = md_path.read_text(encoding="utf-8", errors="ignore")
    fm = _extract_frontmatter(raw)
    title_m = _TITLE_RE.search(fm)
    cover_m = _COVER_RE.search(fm)
    cover_alt_m = _COVER_ALT_RE.search(fm)
    loc_m = _LOCATION_RE.search(fm)
    area_m = _AREA_RE.search(fm)

    # Only inspect gallery section (exclude beforeImages)
    gallery_block = fm
    before_idx = fm.find("beforeImages:")
    if before_idx != -1:
        gallery_block = fm[:before_idx]

    gallery_items = _parse_gallery_items(gallery_block)

    images: List[Dict[str, str]] = []
    if cover_m:
        c_src = cover_m.group(1).strip()
        c_alt = cover_alt_m.group(1).strip() if cover_alt_m else "대표 시공 사진"
        images.append({
            "rel_path": c_src,
            "alt": c_alt,
            "section": "대표",
            "room": classify_room("", c_alt, c_src),
        })
    for idx, g in enumerate(gallery_items):
        s = g["src"].strip()
        if s and all(x["rel_path"] != s for x in images):
            alt = g["alt"].strip() or f"시공 갤러리 {idx + 1}"
            sec = g["section"].strip()
            images.append({
                "rel_path": s,
                "alt": alt,
                "section": sec,
                "room": classify_room(sec, alt, s),
            })

    return {
        "slug": md_path.stem,
        "title": title_m.group(1).strip() if title_m else md_path.stem,
        "location": loc_m.group(1).strip() if loc_m else "",
        "area": area_m.group(1).strip() if area_m else "",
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


def resolve_project_media_by_room(
    project_slug_or_title: str,
    *,
    channel: str = "facebook",
    max_per_room: int = 6,
    min_per_room: int = 1,
) -> Dict[str, Any]:
    """
    Group a project's finished (non-before) photos by the 7 standard Woojin rooms
    (거실 / 주방 / 안방 / 작은방 / 드레스룸 / 욕실 / 현관, plus 기타) with SHA-256 deduplication.
    """
    index = _load_all_project_media_index()
    matched = _find_best_project(project_slug_or_title, index)
    if not matched:
        return {
            "ok": False,
            "matchedSlug": "",
            "matchedTitle": "",
            "totalRooms": 0,
            "totalUniquePhotos": 0,
            "duplicatesRemoved": 0,
            "rooms": [],
        }

    seen_hashes: set[str] = set()
    duplicates_removed = 0
    buckets: Dict[str, List[Dict[str, Any]]] = {}

    for img in matched["images"]:
        rel = img["rel_path"]
        if not rel.startswith("/"):
            rel = "/" + rel
        local_path = (PUBLIC_DIR / rel.lstrip("/")).resolve()
        if not local_path.exists():
            continue
        file_hash = _file_sha256(local_path)
        if file_hash in seen_hashes:
            duplicates_removed += 1
            continue
        seen_hashes.add(file_hash)

        room = img.get("room") or classify_room(img.get("section", ""), img.get("alt", ""), rel)
        buckets.setdefault(room, []).append({
            "rel_path": rel,
            "public_image_url": f"{HOMEPAGE_BASE_URL}{rel}",
            "local_image_path": str(local_path),
            "alt": img.get("alt") or matched["title"],
            "section": img.get("section") or "",
            "room": room,
            "sha256": file_hash,
        })

    # Fallback: scan folder directly if frontmatter had no valid images
    if not buckets:
        proj_dir = PUBLIC_DIR / "images" / "projects" / matched["slug"]
        if proj_dir.exists():
            for fp in sorted(proj_dir.iterdir()):
                if fp.suffix.lower() not in (".jpg", ".jpeg", ".webp", ".png") or fp.name.startswith("before"):
                    continue
                file_hash = _file_sha256(fp)
                if file_hash in seen_hashes:
                    duplicates_removed += 1
                    continue
                seen_hashes.add(file_hash)
                rel = f"/images/projects/{matched['slug']}/{fp.name}"
                room = classify_room("", "", fp.name)
                buckets.setdefault(room, []).append({
                    "rel_path": rel,
                    "public_image_url": f"{HOMEPAGE_BASE_URL}{rel}",
                    "local_image_path": str(fp.resolve()),
                    "alt": matched["title"],
                    "section": "",
                    "room": room,
                    "sha256": file_hash,
                })

    cap = max(1, min(int(max_per_room), 6))
    min_req = max(1, int(min_per_room))
    ordered_keys = [r for r in ROOM_ORDER if r in buckets] + [k for k in buckets if k not in ROOM_ORDER]

    rooms_out: List[Dict[str, Any]] = []
    for room_name in ordered_keys:
        room_photos = buckets[room_name]
        if len(room_photos) < min_req:
            continue
        selected = room_photos[:cap]
        rooms_out.append({
            "room": room_name,
            "label": f"{room_name} ({len(selected)}장)",
            "totalAvailable": len(room_photos),
            "photoCount": len(selected),
            "localImagePaths": [p["local_image_path"] for p in selected],
            "publicImageUrls": [p["public_image_url"] for p in selected],
            "photos": selected,
        })

    return {
        "ok": True,
        "matchedSlug": matched["slug"],
        "matchedTitle": matched["title"],
        "location": matched.get("location", ""),
        "area": matched.get("area", ""),
        "channel": (channel or "facebook").strip().lower(),
        "totalRooms": len(rooms_out),
        "totalUniquePhotos": len(seen_hashes),
        "duplicatesRemoved": duplicates_removed,
        "rooms": rooms_out,
    }


def resolve_project_media(
    project_slug_or_title: str,
    *,
    channel: str = "facebook",
    max_photos: int = 6,
    room: Optional[str] = None,
    run_preflight: bool = False,
    http_request: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """
    Auto-match 1~6 real site photos for a given project slug or Korean title.
    Optionally filter by `room` (거실 / 주방 / 안방 / 작은방 / 드레스룸 / 욕실 / 현관).
    Always returns `public_image_url`, `local_image_path`, `local_image_paths`, `aspect_ok_jpeg_url`, and `photos`.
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

    room_filter = (room or "").strip()
    seen_hashes: set[str] = set()
    photos: List[Dict[str, Any]] = []
    for img in matched["images"]:
        img_room = img.get("room") or classify_room(img.get("section", ""), img.get("alt", ""), img["rel_path"])
        if room_filter and img_room != room_filter:
            continue
        rel = img["rel_path"]
        if not rel.startswith("/"):
            rel = "/" + rel
        local_path = (PUBLIC_DIR / rel.lstrip("/")).resolve()
        if not local_path.exists():
            continue
        fhash = _file_sha256(local_path)
        if fhash in seen_hashes:
            continue
        seen_hashes.add(fhash)
        pub_url = f"{HOMEPAGE_BASE_URL}{rel}"
        photos.append(
            {
                "rel_path": rel,
                "public_image_url": pub_url,
                "local_image_path": str(local_path),
                "alt": img.get("alt") or matched["title"],
                "section": img.get("section") or "",
                "room": img_room,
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
