"""EXIF GPS extraction, Korean reverse geocoding, time clustering, and privacy-safe export."""

from __future__ import annotations

import json
import math
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import requests
from PIL import ExifTags, Image, ImageOps

try:
    import pillow_heif

    pillow_heif.register_heif_opener()
except Exception:
    pass


EXIF_TAG_MAP = {v: k for k, v in ExifTags.TAGS.items()}
GPS_TAG_MAP = ExifTags.GPSTAGS


def _to_float(val: Any) -> float:
    try:
        return float(val)
    except Exception:
        if isinstance(val, tuple) and len(val) == 2 and val[1]:
            return float(val[0]) / float(val[1])
        raise


def _dms_to_decimal(dms: Any, ref: str) -> float:
    deg = _to_float(dms[0])
    minute = _to_float(dms[1])
    sec = _to_float(dms[2])
    dec = deg + minute / 60.0 + sec / 3600.0
    if str(ref).upper() in ("S", "W"):
        dec = -dec
    return round(dec, 7)


def extract_photo_metadata(path: Path) -> dict[str, Any]:
    """Extract EXIF timestamp, GPS coordinates, camera info, and dimensions."""
    meta: dict[str, Any] = {
        "file_name": path.name,
        "local_path": str(path),
        "width": None,
        "height": None,
        "taken_at": None,
        "lat": None,
        "lon": None,
        "camera_make": None,
        "camera_model": None,
        "has_gps": False,
    }
    try:
        with Image.open(path) as img:
            meta["width"], meta["height"] = img.size
            exif = img.getexif()
            if not exif:
                return meta

            meta["camera_make"] = str(exif.get(EXIF_TAG_MAP.get("Make"), "")).strip() or None
            meta["camera_model"] = str(exif.get(EXIF_TAG_MAP.get("Model"), "")).strip() or None

            # SubIFD Exif (0x8769) holds DateTimeOriginal
            exif_ifd = exif.get_ifd(0x8769) if hasattr(exif, "get_ifd") else {}
            dt_raw = (
                exif_ifd.get(EXIF_TAG_MAP.get("DateTimeOriginal"))
                or exif_ifd.get(EXIF_TAG_MAP.get("DateTimeDigitized"))
                or exif.get(EXIF_TAG_MAP.get("DateTime"))
            )
            if dt_raw:
                dt_str = str(dt_raw).strip().replace("\x00", "")
                for fmt in ("%Y:%m:%d %H:%M:%S", "%Y-%m-%d %H:%M:%S"):
                    try:
                        meta["taken_at"] = datetime.strptime(dt_str, fmt).isoformat()
                        break
                    except ValueError:
                        continue

            # GPS IFD (0x8825)
            gps_ifd = exif.get_ifd(0x8825) if hasattr(exif, "get_ifd") else {}
            if gps_ifd:
                gps_named = {GPS_TAG_MAP.get(k, k): v for k, v in gps_ifd.items()}
                lat_dms = gps_named.get("GPSLatitude")
                lat_ref = gps_named.get("GPSLatitudeRef")
                lon_dms = gps_named.get("GPSLongitude")
                lon_ref = gps_named.get("GPSLongitudeRef")
                if lat_dms and lat_ref and lon_dms and lon_ref:
                    meta["lat"] = _dms_to_decimal(lat_dms, lat_ref)
                    meta["lon"] = _dms_to_decimal(lon_dms, lon_ref)
                    meta["has_gps"] = True
    except Exception as exc:
        meta["exif_error"] = str(exc)

    if not meta["taken_at"]:
        meta["taken_at"] = datetime.fromtimestamp(path.stat().st_mtime).isoformat()
    return meta


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def reverse_geocode_korea(lat: float, lon: float, cache_path: Path) -> dict[str, Any]:
    """Resolve GPS lat/lon to Korean address/area using Nominatim with local cache."""
    cache: dict[str, Any] = {}
    if cache_path.exists():
        try:
            cache = json.loads(cache_path.read_text(encoding="utf-8"))
        except Exception:
            cache = {}

    key = f"{round(lat, 4)},{round(lon, 4)}"
    if key in cache:
        return cache[key]

    url = "https://nominatim.openstreetmap.org/reverse"
    params = {
        "lat": lat,
        "lon": lon,
        "format": "jsonv2",
        "accept-language": "ko",
        "zoom": 18,
        "addressdetails": 1,
    }
    headers = {"User-Agent": "WoojinSitePhotoOrganizer/1.0 (woojin-total-housing)"}
    result: dict[str, Any] = {"display_name": "", "short_area": "", "place_name": "", "raw": {}}
    try:
        resp = requests.get(url, params=params, headers=headers, timeout=12)
        resp.raise_for_status()
        data = resp.json()
        addr = data.get("address", {})
        city = addr.get("city") or addr.get("province") or ""
        borough = addr.get("borough") or addr.get("county") or addr.get("city_district") or ""
        town = (
            addr.get("suburb")
            or addr.get("town")
            or addr.get("village")
            or addr.get("neighbourhood")
            or addr.get("quarter")
            or ""
        )
        road = addr.get("road") or ""
        place = (
            data.get("name")
            or addr.get("building")
            or addr.get("apartments")
            or addr.get("residential")
            or ""
        )
        short_parts = [p for p in [city, borough, town] if p]
        result = {
            "display_name": data.get("display_name", ""),
            "city": city,
            "borough": borough,
            "town": town,
            "road": road,
            "place_name": place,
            "short_area": " ".join(short_parts),
            "suggested_folder_hint": " ".join([p for p in [borough or city, town, place] if p]).strip(),
        }
        cache[key] = result
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")
        time.sleep(1.05)  # Respect Nominatim rate limit
    except Exception as exc:
        result["error"] = str(exc)
    return result


def match_site_with_time_clustering(
    photos: list[dict[str, Any]],
    active_sites: list[dict[str, Any]],
    radius_m: float = 450.0,
    cluster_minutes: int = 45,
) -> list[dict[str, Any]]:
    """Assign site matches using GPS proximity first, then time-cluster inheritance."""
    # Pass 1: direct GPS matching against registered active sites
    for p in photos:
        p["matched_site"] = None
        p["match_method"] = None
        p["match_distance_m"] = None
        if not p.get("has_gps"):
            continue
        best_site = None
        best_dist = float("inf")
        for s in active_sites:
            if s.get("status") != "active":
                continue
            if s.get("lat") is None or s.get("lon") is None:
                continue
            d = haversine_m(p["lat"], p["lon"], float(s["lat"]), float(s["lon"]))
            if d <= radius_m and d < best_dist:
                best_dist = d
                best_site = s
        if best_site:
            p["matched_site"] = best_site["folder_name"]
            p["match_method"] = "gps_registered_site"
            p["match_distance_m"] = round(best_dist, 1)
        elif p.get("geo") and p["geo"].get("suggested_folder_hint"):
            # Unregistered site: use reverse-geocoded area/building hint
            dt = datetime.fromisoformat(p["taken_at"])
            yymm = dt.strftime("%y.%m")
            hint = p["geo"]["suggested_folder_hint"]
            p["matched_site"] = f"{yymm} {hint}"
            p["match_method"] = "gps_reverse_geocode"

    # Pass 2: Indoor GPS-missing photos inherit site from nearest GPS-matched photo within cluster window
    gps_anchored = [p for p in photos if p.get("matched_site") and p.get("taken_at")]
    window = timedelta(minutes=cluster_minutes)
    for p in photos:
        if p.get("matched_site") or not p.get("taken_at"):
            continue
        t = datetime.fromisoformat(p["taken_at"])
        nearest = None
        nearest_delta = window + timedelta(seconds=1)
        for anchor in gps_anchored:
            at = datetime.fromisoformat(anchor["taken_at"])
            delta = abs(t - at)
            if delta <= window and delta < nearest_delta:
                nearest_delta = delta
                nearest = anchor
        if nearest:
            p["matched_site"] = nearest["matched_site"]
            p["match_method"] = f"time_cluster_{int(nearest_delta.total_seconds() // 60)}m"
            p["geo"] = p.get("geo") or nearest.get("geo")

    return photos


def export_privacy_safe_jpg(src: Path, dst: Path, max_side: int = 1600, quality: int = 88) -> Path:
    """Create EXIF-stripped (GPS removed), orientation-fixed JPEG for public web/GBP use."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src) as img:
        img = ImageOps.exif_transpose(img)
        if img.mode not in ("RGB",):
            img = img.convert("RGB")
        img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
        # Save WITHOUT exif kwarg -> strips all GPS/camera metadata completely
        img.save(dst, format="JPEG", quality=quality, optimize=True)
    return dst
