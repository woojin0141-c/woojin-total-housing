"""Woojin Total Housing — Site Photo EXIF/GPS Analyzer, Time-Cluster Matcher & Privacy-Safe Exporter.

Google Drive I/O (ls / download / mkdir / mv / rename) runs directly via bare `gdrive` CLI.
This module performs local EXIF GPS extraction, Korean reverse geocoding, active-site matching,
indoor time-clustering, thumbnail generation, and EXIF-stripped public image exports.

Commands:
  python pipeline.py analyze --index staging/inbox_index.json
  python pipeline.py export-public --plan staging/routing_plan.json
  python pipeline.py register-site --folder "26.12 기장OO" --area "부산 기장군 OO읍" --lat 35.xx --lon 129.xx
"""

from __future__ import annotations

import argparse
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps

from exif_geo import (
    export_privacy_safe_jpg,
    extract_photo_metadata,
    match_site_with_time_clustering,
    reverse_geocode_korea,
)

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.json"
CACHE_PATH = BASE_DIR / "state" / "geo_cache.json"
STAGING_INBOX = BASE_DIR / "staging" / "inbox"
STAGING_THUMBS = BASE_DIR / "staging" / "thumbs"
PUBLIC_EXPORT_DIR = BASE_DIR / "staging" / "public_safe"
MANIFEST_PATH = BASE_DIR / "staging" / "inbox_manifest.json"

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}


def load_config() -> dict[str, Any]:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def save_config(cfg: dict[str, Any]) -> None:
    CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


def sanitize_filename(name: str) -> str:
    return re.sub(r'[\\/:*?"<>|]+', "_", name).strip()


def make_thumbnail(src: Path, dst: Path, max_side: int = 768) -> str | None:
    try:
        dst.parent.mkdir(parents=True, exist_ok=True)
        with Image.open(src) as img:
            img = ImageOps.exif_transpose(img)
            if img.mode != "RGB":
                img = img.convert("RGB")
            img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
            img.save(dst, format="JPEG", quality=82)
        return str(dst)
    except Exception:
        return None


def cmd_analyze(args: argparse.Namespace) -> None:
    cfg = load_config()
    STAGING_THUMBS.mkdir(parents=True, exist_ok=True)

    index_map: dict[str, dict[str, Any]] = {}
    if args.index and Path(args.index).exists():
        raw = json.loads(Path(args.index).read_text(encoding="utf-8-sig"))
        items = raw.get("files") or raw.get("items") or raw if isinstance(raw, dict) else raw
        for item in items:
            fid = str(item.get("id", ""))
            if fid:
                index_map[fid] = item

    photos: list[dict[str, Any]] = []
    inbox_dir = Path(args.inbox_dir) if args.inbox_dir else STAGING_INBOX
    inbox_dir.mkdir(parents=True, exist_ok=True)

    for path in sorted(inbox_dir.iterdir()):
        if not path.is_file() or path.suffix.lower() not in IMAGE_EXTS:
            continue
        fid = ""
        orig_name = path.name
        if "__" in path.name:
            fid, orig_name = path.name.rsplit("__", 1)

        meta = extract_photo_metadata(path)
        meta["drive_id"] = fid
        meta["drive_name"] = index_map.get(fid, {}).get("name") or orig_name
        meta["drive_modified"] = index_map.get(fid, {}).get("modifiedTime")

        thumb_name = f"{fid or path.stem}.jpg"
        meta["thumb_path"] = make_thumbnail(path, STAGING_THUMBS / thumb_name)

        if meta.get("has_gps") and meta["lat"] is not None and meta["lon"] is not None:
            meta["geo"] = reverse_geocode_korea(meta["lat"], meta["lon"], CACHE_PATH)
        else:
            meta["geo"] = None

        photos.append(meta)

    matching = cfg.get("matching", {})
    photos = match_site_with_time_clustering(
        photos,
        cfg.get("active_sites", []),
        radius_m=float(matching.get("site_radius_m", 450)),
        cluster_minutes=int(matching.get("time_cluster_minutes", 45)),
    )

    manifest = {
        "analyzed_at": datetime.now().isoformat(),
        "total_images": len(photos),
        "photos": photos,
    }
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"ANALYZE_OK total_images={len(photos)} manifest={MANIFEST_PATH}")
    for i, p in enumerate(photos, 1):
        geo = p.get("geo") or {}
        area = geo.get("short_area") or "NO_GPS"
        place = geo.get("place_name") or geo.get("road") or ""
        print(
            f"  [{i}] {p['drive_name']} | taken={p['taken_at']} | gps=({p['lat']},{p['lon']}) "
            f"| area={area} {place} | matched={p['matched_site']} ({p['match_method']})"
        )


def cmd_export_public(args: argparse.Namespace) -> None:
    plan = json.loads(Path(args.plan).read_text(encoding="utf-8-sig"))
    exported: list[str] = []
    for entry in plan.get("items", []):
        if entry.get("category") != "SITE" or not entry.get("public_safe_eligible"):
            continue
        src = Path(entry["local_path"])
        if not src.exists():
            continue
        target_name = entry.get("new_name") or src.name
        dst = PUBLIC_EXPORT_DIR / sanitize_filename(entry["site_folder"]) / sanitize_filename(
            Path(target_name).with_suffix(".jpg").name
        )
        export_privacy_safe_jpg(src, dst)
        exported.append(str(dst))
        print(f"  [PUBLIC_SAFE_NO_EXIF] {dst}")
    print(f"EXPORT_OK count={len(exported)}")


def cmd_register_site(args: argparse.Namespace) -> None:
    cfg = load_config()
    sites = cfg.setdefault("active_sites", [])
    updated = False
    for s in sites:
        if s.get("folder_name") == args.folder or (args.replace_id and s.get("id") == args.replace_id):
            s["folder_name"] = args.folder
            s["public_area"] = args.area
            s["address"] = args.address or args.area
            s["lat"] = args.lat
            s["lon"] = args.lon
            s["status"] = "active"
            updated = True
            break
    if not updated:
        sites.append(
            {
                "id": f"site-{datetime.now().strftime('%y%m%d%H%M')}",
                "folder_name": args.folder,
                "public_area": args.area,
                "address": args.address or args.area,
                "lat": args.lat,
                "lon": args.lon,
                "status": "active",
                "trades": ["인테리어"],
            }
        )
    save_config(cfg)
    print(f"SITE_REGISTERED folder={args.folder} lat={args.lat} lon={args.lon}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Woojin Site Photo Analyzer & Privacy Exporter")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_an = sub.add_parser("analyze", help="Analyze staged inbox images (EXIF/GPS/geocode/time-cluster)")
    p_an.add_argument("--index", default="", help="Optional gdrive ls JSON file")
    p_an.add_argument("--inbox-dir", default="", help="Local inbox directory")

    p_exp = sub.add_parser("export-public", help="Export GPS-stripped JPEGs for public web/GBP use")
    p_exp.add_argument("--plan", required=True, help="Routing plan JSON path")

    p_reg = sub.add_parser("register-site", help="Register/update active site coordinates")
    p_reg.add_argument("--folder", required=True)
    p_reg.add_argument("--area", required=True)
    p_reg.add_argument("--address", default="")
    p_reg.add_argument("--lat", type=float, required=True)
    p_reg.add_argument("--lon", type=float, required=True)
    p_reg.add_argument("--replace-id", default="")

    args = parser.parse_args()
    if args.cmd == "analyze":
        cmd_analyze(args)
    elif args.cmd == "export-public":
        cmd_export_public(args)
    elif args.cmd == "register-site":
        cmd_register_site(args)


if __name__ == "__main__":
    main()
