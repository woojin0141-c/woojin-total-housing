#!/usr/bin/env python3
"""
YouTube (@인실반) 전 영상 메타데이터 원본 백업 & 오타·구형 링크 공식 API 자동 정화기 (STEP 2)
- 절대 금지: 기존 영상·댓글 삭제 0건, 브라우저 RPA 0건
- 반드시 공식 YouTube Data API v3 (`videos.list` / `videos.update`)만 사용
- 변경이 실제로 발생한(`diff != 0`) 영상에만 `videos.update(part="snippet")` 호출
- 원본 snippet의 `categoryId`, `tags`, `defaultLanguage`, `defaultAudioLanguage` 100% 보존
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

KST = timezone(timedelta(hours=9))
ROOT = Path(__file__).resolve().parent.parent
STUDIO_DIR = ROOT / "woojin-blog-studio"
SHORTS_DIR = ROOT / "shorts-pipeline"
BACKUP_PATH = STUDIO_DIR / "backups" / "youtube_metadata_backup_20261228.json"
REPORT_PATH = ROOT / "reports" / "youtube_metadata_cleanup_20261228.json"

TYPO_REPLACEMENTS: List[Tuple[str, str]] = [
    ("힘펠 휴젠트", "힘펠 휴젠뜨"),
    ("휴젠트", "휴젠뜨"),
    ("펜트리", "팬트리"),
    ("깜뽀르떼", "깜포르테"),
    ("캄포르떼", "깜포르테"),
    ("실링펜", "실링팬"),
    ("아메리칸스텐다드", "아메리칸스탠다드"),
    ("LG하우시스", "LX하우시스"),
    ("현대엘엔씨", "현대L&C"),
    ("hyundai_livart_woojin", "insil_van"),
    ("우진토탈하우징 동래점", "우진토탈하우징 사상구 본점"),
    ("동래점", "사상구 본점"),
]

SHORTS_2STEP_BLOCK = (
    "▶ 풀버전 견적·시공 상세: 화면 하단 [▶ 관련 동영상] 클릭\n"
    "▶ 무료 셀프 견적: 채널 프로필(@인실반) 첫 번째 링크\n"
    "■ 대표전화: 051-311-0141\n"
    "■ 매장·쇼룸: 부산 사상구 강변대로 570, D동 7호 (1층 건자재 도소매 / 2층 인테리어 쇼룸)"
)

LONGFORM_ESTIMATE_URL = "https://woojin-total-housing.pages.dev/estimate?utm_source=youtube&utm_medium=longform"
LONGFORM_HEADER_BLOCK = (
    "▶ 1분 셀프 견적 · 2층 쇼룸 무료 상담 예약\n"
    f"{LONGFORM_ESTIMATE_URL}\n"
    "■ 대표전화: 051-311-0141 | 부산 사상구 강변대로 570, D동 7호 (1층 건자재 도소매 / 2층 인테리어 쇼룸)"
)

_OLD_SHORTS_UTM_RE = re.compile(
    r"https?://woojin-total-housing\.pages\.dev/\?utm_source=youtube&utm_medium=shorts[^\s]*",
    re.IGNORECASE,
)


def parse_iso8601_duration_sec(raw: str) -> int:
    m = re.match(r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$", str(raw or "").strip())
    if not m:
        return 0
    return int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0)


def is_shorts_video(title: str, description: str, duration_sec: int) -> bool:
    if "#shorts" in (title or "").lower() or "#shorts" in (description or "").lower():
        return True
    return 0 < duration_sec <= 65


def clean_youtube_metadata(title: str, description: str, *, is_shorts: bool) -> Dict[str, Any]:
    """Pure function: detect and fix 7 banned typos, legacy handles/branches, and Shorts/Longform link standards."""
    new_title = str(title or "")
    new_desc = str(description or "")
    changes: List[str] = []

    for old, new in TYPO_REPLACEMENTS:
        if old in new_title:
            new_title = new_title.replace(old, new)
            changes.append(f"title:{old}->{new}")
        if old in new_desc:
            new_desc = new_desc.replace(old, new)
            changes.append(f"desc:{old}->{new}")

    if is_shorts:
        if _OLD_SHORTS_UTM_RE.search(new_desc):
            new_desc = _OLD_SHORTS_UTM_RE.sub("", new_desc)
            new_desc = re.sub(r"\n{3,}", "\n\n", new_desc).strip()
            if "화면 하단 [▶ 관련 동영상]" not in new_desc:
                new_desc = f"{new_desc}\n\n{SHORTS_2STEP_BLOCK}".strip()
            changes.append("desc:shorts_old_utm->2step_funnel")
    else:
        has_estimate = "woojin-total-housing.pages.dev" in new_desc
        has_phone = "051-311-0141" in new_desc
        if not has_estimate or not has_phone:
            new_desc = f"{LONGFORM_HEADER_BLOCK}\n\n{new_desc}".strip() if new_desc.strip() else LONGFORM_HEADER_BLOCK
            changes.append("desc:longform_add_estimate_nap")

    changed = (new_title != str(title or "")) or (new_desc != str(description or ""))
    return {
        "changed": changed,
        "title": new_title[:100],
        "description": new_desc[:5000],
        "changes": changes,
    }


def _load_api_key() -> str:
    env_path = STUDIO_DIR / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.strip().startswith("YOUTUBE_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return os.getenv("YOUTUBE_API_KEY", "").strip()


def _load_write_credentials():
    """Load OAuth credentials if `youtube.force-ssl` or `youtube` scope is present."""
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    candidates = [
        SHORTS_DIR / "youtube_token.json",
        STUDIO_DIR / "secrets" / "youtube_token.json",
    ]
    for p in candidates:
        if not p.exists():
            continue
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
            scopes = raw.get("scopes") or []
            if not any(s in scopes for s in (
                "https://www.googleapis.com/auth/youtube.force-ssl",
                "https://www.googleapis.com/auth/youtube",
            )):
                continue
            creds = Credentials.from_authorized_user_info(raw, scopes=scopes)
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
                p.write_text(creds.to_json(), encoding="utf-8")
            if creds and creds.valid:
                return creds, str(p)
        except Exception:
            continue
    return None, ""


def fetch_all_channel_videos(api_key: str, handle: str = "@인실반") -> List[Dict[str, Any]]:
    import httpx

    base = "https://www.googleapis.com/youtube/v3"
    with httpx.Client(http1=True, http2=False, timeout=20.0) as client:
        r_ch = client.get(
            f"{base}/channels",
            params={"part": "contentDetails,snippet", "forHandle": handle, "key": api_key},
        )
        r_ch.raise_for_status()
        items = r_ch.json().get("items") or []
        if not items:
            return []
        uploads_pl = items[0]["contentDetails"]["relatedPlaylists"]["uploads"]

        video_ids: List[str] = []
        page_token = ""
        while True:
            params = {"part": "contentDetails", "playlistId": uploads_pl, "maxResults": 50, "key": api_key}
            if page_token:
                params["pageToken"] = page_token
            r_pl = client.get(f"{base}/playlistItems", params=params)
            r_pl.raise_for_status()
            data = r_pl.json()
            for it in data.get("items") or []:
                vid = (it.get("contentDetails") or {}).get("videoId")
                if vid:
                    video_ids.append(vid)
            page_token = data.get("nextPageToken") or ""
            if not page_token or len(video_ids) >= 250:
                break

        full_videos: List[Dict[str, Any]] = []
        for i in range(0, len(video_ids), 50):
            batch = video_ids[i : i + 50]
            r_v = client.get(
                f"{base}/videos",
                params={"part": "snippet,contentDetails,status", "id": ",".join(batch), "key": api_key},
            )
            r_v.raise_for_status()
            full_videos.extend(r_v.json().get("items") or [])
        return full_videos


def run_cleanup(*, apply_updates: bool = False, max_updates: int = 120) -> Dict[str, Any]:
    api_key = _load_api_key()
    if not api_key:
        return {"ok": False, "error": "YOUTUBE_API_KEY not configured"}

    videos = fetch_all_channel_videos(api_key)
    BACKUP_PATH.parent.mkdir(parents=True, exist_ok=True)
    BACKUP_PATH.write_text(
        json.dumps(
            {
                "backedUpAt": datetime.now(KST).isoformat(),
                "channelHandle": "@인실반",
                "totalVideos": len(videos),
                "videos": videos,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    plan: List[Dict[str, Any]] = []
    for v in videos:
        vid = v.get("id", "")
        sn = v.get("snippet") or {}
        dur = parse_iso8601_duration_sec((v.get("contentDetails") or {}).get("duration", ""))
        shorts = is_shorts_video(sn.get("title", ""), sn.get("description", ""), dur)
        res = clean_youtube_metadata(sn.get("title", ""), sn.get("description", ""), is_shorts=shorts)
        if res["changed"]:
            plan.append({
                "videoId": vid,
                "isShorts": shorts,
                "oldTitle": sn.get("title", ""),
                "newTitle": res["title"],
                "newDescription": res["description"],
                "changes": res["changes"],
                "originalSnippet": sn,
            })

    updated_ids: List[str] = []
    errors: List[Dict[str, str]] = []
    oauth_needed = False

    if apply_updates and plan:
        creds, token_path = _load_write_credentials()
        if creds is None:
            oauth_needed = True
        else:
            from googleapiclient.discovery import build

            yt = build("youtube", "v3", credentials=creds)
            for item in plan[:max_updates]:
                sn = item["originalSnippet"]
                body_snippet: Dict[str, Any] = {
                    "title": item["newTitle"],
                    "description": item["newDescription"],
                    "categoryId": sn.get("categoryId") or "26",
                }
                for keep_key in ("tags", "defaultLanguage", "defaultAudioLanguage"):
                    if sn.get(keep_key) is not None:
                        body_snippet[keep_key] = sn[keep_key]
                try:
                    yt.videos().update(part="snippet", body={"id": item["videoId"], "snippet": body_snippet}).execute()
                    updated_ids.append(item["videoId"])
                except Exception as exc:
                    errors.append({"videoId": item["videoId"], "error": str(exc)[:220]})

    summary = {
        "ok": True,
        "ranAt": datetime.now(KST).isoformat(),
        "backupPath": str(BACKUP_PATH),
        "totalVideos": len(videos),
        "candidatesCount": len(plan),
        "appliedCount": len(updated_ids),
        "oauthNeeded": oauth_needed,
        "updatedIds": updated_ids,
        "errors": errors,
        "sampleCandidates": [
            {"videoId": p["videoId"], "isShorts": p["isShorts"], "oldTitle": p["oldTitle"], "changes": p["changes"]}
            for p in plan[:30]
        ],
    }
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="YouTube @인실반 전 영상 백업 및 공식 API 정화")
    parser.add_argument("--apply", action="store_true", help="실제 videos.update(part=snippet) 실행")
    parser.add_argument("--max-updates", type=int, default=120)
    args = parser.parse_args()
    res = run_cleanup(apply_updates=args.apply, max_updates=args.max_updates)
    print(json.dumps({k: v for k, v in res.items() if k != "sampleCandidates"}, ensure_ascii=False, indent=2))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
