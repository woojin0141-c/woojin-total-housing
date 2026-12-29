r"""
우진토탈하우징 유튜브 쇼츠 공식 API(YouTube Data API v3) 안전 자동 업로더
=========================================================================
SNS Automation Safety Rules v2026.12 (`.agents/rules/sns-upload-safety.md`) 100% 준수:
  1) 공식 `YouTube Data API v3` (`videos.insert`) 전용 (RPA/비공식 API 일절 금지)
  2) 사전 비공개 검수 강제: 모든 업로드는 명시적으로 `status.privacyStatus = "private"` +
     `status.publishAt` (최소 6~24시간 뒤 예약, ±7~23분 지터, 정각 `:00` 및 새벽 01:00~05:00 금지)
  3) 필수 메타데이터·투명성 파라미터 강제:
     - `paidProductPlacementDetails.hasPaidProductPlacement = False` (유료 광고 미포함 시 명시)
     - `status.containsSyntheticMedia = True` (사실적 AI 음성/영상/변형 포함 시 명시)
     - `notifySubscribers = False` (24시간 3회 초과 불가피 시 자동 설정)
  4) 업로드 전 할당량(PT 자정 기준 `videos.insert` 일 100회 / 일반 풀 10,000유닛),
     일일/주간 상한, 연속 3시간 간격, 해시태그 3~5개(5개 이하), 음소거·저작권 60초 미만 검증
  5) API 에러 자동 차단기(Circuit Breaker):
     - `403 quotaExceeded` -> 다음 PT 자정까지 전면 일시정지
     - `400 uploadLimitExceeded` -> 24시간 일시정지
     - `403 rateLimitExceeded` -> 지수 백오프 + 지터 (최대 3회)
     - `403 channelSuspended` / `authenticatedUserAccountSuspended` / 스팸 잠금 -> 영구 Kill Switch
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import random
import re
import sys
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from sns_safety_guard import (
    DEFAULT_SITE_COOLDOWN_DAYS,
    DEFAULT_STATE_PATH,
    KST,
    YT_COMMENT_UNIT_COST,
    YT_INSERT_UNIT_COST,
    SafetyBlockError,
    assert_not_duplicate_upload,
    check_caption_variation_and_ymyl,
    compute_file_sha256,
    compute_safe_youtube_publish_at,
    enforce_hashtag_hygiene,
    ensure_youtube_conversion_footer,
    handle_youtube_api_error,
    infer_project_slug,
    inspect_video_media_safety,
    load_safety_state,
    precheck_youtube_upload,
    record_youtube_upload_success,
    run_youtube_quality_gate,
    save_safety_state,
)

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.force-ssl",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]
DEFAULT_SECRETS = HERE / "client_secrets.json"
DRIVE_SECRETS = Path(r"G:\내 드라이브\woojinhome\_shorts_handoff\client_secrets.json")
DEFAULT_TOKEN = HERE / "youtube_token.json"
DRIVE_TOKEN = Path(r"G:\내 드라이브\woojinhome\_shorts_handoff\youtube_token.json")


def find_secrets_path(explicit: str | None = None) -> Path:
    candidates = [Path(explicit)] if explicit else []
    candidates += [DEFAULT_SECRETS, DRIVE_SECRETS]
    for p in candidates:
        if p and p.exists():
            return p
    raise FileNotFoundError(
        "YouTube OAuth 클라이언트 JSON(client_secrets.json)이 없습니다.\n"
        "1) Google Cloud Console -> API 및 서비스 -> 사용자 인증 정보 -> OAuth 2.0 클라이언트 ID(데스크톱 앱) JSON 다운로드\n"
        f"2) '{DEFAULT_SECRETS}' 또는 구글 드라이브 공용 폴더 '{DRIVE_SECRETS}'에 저장 후 다시 실행하세요."
    )


def parse_meta_txt(meta_path: Path) -> dict[str, Any]:
    raw = meta_path.read_text(encoding="utf-8")
    sections: dict[str, str] = {}
    cur_key = None
    buf: list[str] = []
    top_section_tokens = ("제목", "설명란", "태그", "해시태그", "고정 댓글", "최종 영상", "대표 썸네일", "비교 썸네일", "규격", "공통 품질")
    for line in raw.splitlines():
        m = re.match(r"^\[(.+?)\]\s*$", line.strip())
        if m and any(tok in m.group(1) for tok in top_section_tokens):
            if cur_key is not None:
                sections[cur_key] = "\n".join(buf).strip()
            cur_key = m.group(1)
            buf = []
        else:
            buf.append(line)
    if cur_key is not None:
        sections[cur_key] = "\n".join(buf).strip()

    def get_by_prefix(prefix: str) -> str:
        for k, v in sections.items():
            if prefix in k:
                return v
        return ""

    title = get_by_prefix("제목").splitlines()[0].strip() if get_by_prefix("제목") else "우진토탈하우징 인테리어 리모델링 #shorts"
    desc = get_by_prefix("설명란")
    tags_raw = get_by_prefix("태그")
    tags = [t.strip().lstrip("#") for t in re.split(r"[,\n]+", tags_raw) if t.strip()]
    if not tags and desc:
        tags = [m.group(1) for m in re.finditer(r"#([가-힣a-zA-Z0-9_]+)", desc)]
    comment = get_by_prefix("고정 댓글")
    return {"title": title[:98], "description": desc, "tags": tags[:15], "comment": comment}


def get_credentials(secrets_path: Path):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow

    token_path = DEFAULT_TOKEN if DEFAULT_TOKEN.exists() else (DRIVE_TOKEN if DRIVE_TOKEN.exists() else DEFAULT_TOKEN)
    creds = None
    if token_path.exists():
        # Preserve the token's own granted scopes so refresh never fails with invalid_scope
        # when upload/comment scopes (youtube.upload + youtube.force-ssl) are already present.
        creds = Credentials.from_authorized_user_file(str(token_path))
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(str(secrets_path), SCOPES)
            creds = flow.run_local_server(port=0)
        DEFAULT_TOKEN.write_text(creds.to_json(), encoding="utf-8")
        if DRIVE_TOKEN.parent.exists():
            DRIVE_TOKEN.write_text(creds.to_json(), encoding="utf-8")
    return creds


def _parse_http_error(err: Exception) -> tuple[int, str, str]:
    status = int(getattr(getattr(err, "resp", None), "status", 0) or 0)
    reason = ""
    message = str(err)
    content = getattr(err, "content", None)
    if content:
        try:
            raw = content.decode("utf-8", errors="replace") if isinstance(content, (bytes, bytearray)) else str(content)
            payload = json.loads(raw)
            e_obj = payload.get("error") or {}
            message = str(e_obj.get("message") or message)
            errs = e_obj.get("errors") or []
            if errs and isinstance(errs[0], dict):
                reason = str(errs[0].get("reason") or "")
        except Exception:
            pass
    return status, reason, message


def _resolve_safe_publish_at(
    publish_at: str | None,
    *,
    slot_index: int = 0,
    now_utc: dt.datetime | None = None,
    strict_publish_at: bool = False,
) -> tuple[str, dt.datetime]:
    """
    Validate or generate a rule-compliant ISO-8601 UTC `publishAt` timestamp:
    - Mandatory 6~24h private pre-check window
    - Never :00 exact minute
    - Never 01:00~05:00 KST overnight
    """
    now = now_utc or dt.datetime.now(dt.timezone.utc)
    now_kst = now.astimezone(KST)
    if publish_at:
        try:
            parsed = dt.datetime.fromisoformat(publish_at.replace("Z", "+00:00"))
        except Exception as e:
            raise SafetyBlockError(f"[YouTube publishAt 형식 오류] {publish_at}: {e}") from e
        parsed_kst = parsed.astimezone(KST)
        delay_h = (parsed.astimezone(dt.timezone.utc) - now).total_seconds() / 3600.0
        bad_reasons = []
        if delay_h < 6.0:
            bad_reasons.append(f"예약 시차가 {delay_h:.2f}h로 6시간 미만")
        if parsed_kst.minute == 0:
            bad_reasons.append("정각(:00) 예약 금지")
        if 1 <= parsed_kst.hour < 5:
            bad_reasons.append(f"새벽({parsed_kst.strftime('%H:%M')} KST) 발행 금지")
        if not bad_reasons:
            return parsed.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), parsed_kst
        if strict_publish_at:
            raise SafetyBlockError(f"[YouTube 예약 시각 규칙 위반] {', '.join(bad_reasons)}")

    safe_kst = compute_safe_youtube_publish_at(slot_index=slot_index, now_kst=now_kst)
    return safe_kst.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), safe_kst


def build_youtube_insert_body(
    *,
    title: str,
    description: str,
    tags: list[str],
    publish_at_iso: str,
    contains_synthetic_media: bool = True,
    has_paid_product_placement: bool = False,
    is_longform: bool = False,
) -> dict[str, Any]:
    """Build YouTube Data API v3 `videos.insert` request body strictly enforcing Rule v2026.12."""
    status_obj: dict[str, Any] = {
        "privacyStatus": "private",  # MANDATORY: 2026.11+ unverified API defaults to public -> always force private!
        "publishAt": publish_at_iso,
        "selfDeclaredMadeForKids": False,
        "containsSyntheticMedia": bool(contains_synthetic_media),
    }
    qg = run_youtube_quality_gate(title, description, is_longform=is_longform)
    return {
        "snippet": {
            "title": qg["title"][:98],
            "description": qg["description"],
            "tags": [t.lstrip("#") for t in tags][:15],
            "categoryId": "26",  # Howto & Style
            "defaultLanguage": "ko",
        },
        "status": status_obj,
        "paidProductPlacementDetails": {
            "hasPaidProductPlacement": bool(has_paid_product_placement),
        },
    }


def upload_video(
    video_file: Path,
    title: str,
    description: str,
    tags: list[str],
    privacy: str = "private",
    comment_text: str = "",
    secrets_path: Path | None = None,
    publish_at: str | None = None,
    *,
    slug: str = "",
    slot_index: int = 0,
    contains_synthetic_media: bool = True,
    has_paid_product_placement: bool = False,
    has_copyrighted_music: bool = False,
    notify_subscribers: bool | None = None,
    allow_over_three_silent: bool = False,
    strict_publish_at: bool = False,
    allow_duplicate: bool = False,
    cooldown_days: int = DEFAULT_SITE_COOLDOWN_DAYS,
    exclude_queue_id: str = "",
    state_path: Path = DEFAULT_STATE_PATH,
    youtube_service: Any = None,
    is_longform: bool = False,
    thumbnail_file: Path | None = None,
) -> dict[str, Any]:
    """
    Upload a Short or Longform video strictly via official `YouTube Data API v3` (`videos.insert`)
    with full safety pre-checks, mandatory private+publishAt, AI disclosure, thumbnail upload, and Circuit Breaker.
    """
    if not video_file.exists():
        raise FileNotFoundError(f"영상 파일이 없습니다: {video_file}")

    # 1) Pre-upload media safety gate (mute block, copyrighted music <60s, watermark block)
    media_audit = inspect_video_media_safety(
        video_file,
        platform="youtube",
        has_copyrighted_music=has_copyrighted_music,
    )
    eff_longform = bool(
        is_longform
        or float(media_audit.get("duration_sec") or 0.0) > 65.0
        or "16x9" in video_file.name.lower()
        or "longform" in str(video_file).lower()
    )

    # 2) Load safety state + unified quality gate (7 typos, legacy Dongnae strip, UTM footer, SEO warnings)
    #    + enforce hashtag <=5, duplicate check, YMYL AI check
    state = load_safety_state(state_path)
    clean_desc, kept_tags = enforce_hashtag_hygiene(
        description,
        platform="youtube",
        max_tags=5,
        require_shorts_tag=not eff_longform,
    )
    qg = run_youtube_quality_gate(title, clean_desc, state=state, slug=slug, is_longform=eff_longform)
    title = qg["title"]
    clean_desc = qg["description"]
    if qg["warnings"]:
        print(f"[Quality Gate 경고] {', '.join(qg['warnings'])}")
    check_caption_variation_and_ymyl(
        f"{title}\n{clean_desc}",
        kept_tags,
        state["youtube"].get("recent_captions", []),
        state["youtube"].get("recent_hashtag_sets", []),
        platform="youtube",
        is_ai_persona=contains_synthetic_media,
    )

    # 2.5) Unified cross-source duplicate upload gate (Studio DB + Queues + Safety Registry + SHA-256)
    eff_slug = infer_project_slug(slug=slug, video_path=video_file, title=title, description=clean_desc)
    video_sha256 = compute_file_sha256(video_file)
    if not allow_duplicate:
        assert_not_duplicate_upload(
            platform="youtube",
            slug=eff_slug,
            video_path=video_file,
            title=title,
            description=clean_desc,
            cooldown_days=cooldown_days,
            state=state,
            state_path=state_path,
            exclude_queue_id=exclude_queue_id,
            save_audit_on_block=True,
        )

    # 3) Quota, daily/weekly cap, spacing, longform-day Shorts protection, and circuit breaker gate
    publish_at_iso, publish_kst = _resolve_safe_publish_at(
        publish_at,
        slot_index=slot_index,
        strict_publish_at=strict_publish_at,
    )
    units_needed = YT_INSERT_UNIT_COST + (YT_COMMENT_UNIT_COST if comment_text.strip() else 0)
    gate = precheck_youtube_upload(
        state,
        units_needed=units_needed,
        allow_over_three_silent=allow_over_three_silent,
        is_longform=eff_longform,
        publish_at_utc=publish_at_iso,
    )
    eff_notify = gate["notify_subscribers"] if notify_subscribers is None else (notify_subscribers and gate["notify_subscribers"])

    # 4) Enforce mandatory private + publishAt (6~24h ahead, jittered, non-overnight)
    if privacy != "private":
        print(f"[Safety Guard] 요청된 privacy='{privacy}' -> 규칙 제3조에 따라 'private + 6~24h publishAt'으로 강제 전환")

    body = build_youtube_insert_body(
        title=title,
        description=clean_desc,
        tags=tags or [h.lstrip("#") for h in kept_tags],
        publish_at_iso=publish_at_iso,
        contains_synthetic_media=contains_synthetic_media,
        has_paid_product_placement=has_paid_product_placement,
        is_longform=eff_longform,
    )

    if youtube_service is None:
        from googleapiclient.discovery import build
        sec = find_secrets_path(str(secrets_path) if secrets_path else None)
        creds = get_credentials(sec)
        youtube_service = build("youtube", "v3", credentials=creds)

    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload

    media = MediaFileUpload(str(video_file), mimetype="video/mp4", resumable=True)
    resp = None
    max_attempts = 3
    for attempt in range(1, max_attempts + 1):
        try:
            req = youtube_service.videos().insert(
                part="snippet,status,paidProductPlacementDetails",
                body=body,
                media_body=media,
                notifySubscribers=eff_notify,
            )
            resp = None
            while resp is None:
                status, resp = req.next_chunk()
                if status:
                    print(f"[YouTube API v3] {int(status.progress() * 100)}%")
            break
        except HttpError as he:
            h_status, h_reason, h_msg = _parse_http_error(he)
            decision = handle_youtube_api_error(state, http_status=h_status, reason=h_reason, message=h_msg)
            save_safety_state(state, state_path)
            if decision.get("retryable") and attempt < max_attempts:
                wait_s = (2 ** attempt) * 5 + random.uniform(2.0, 9.0)
                print(f"[YouTube Circuit Breaker] 403 rateLimitExceeded -> {wait_s:.1f}초 백오프+지터 후 재시도 ({attempt}/{max_attempts})")
                time.sleep(wait_s)
                continue
            raise SafetyBlockError(
                f"[YouTube Circuit Breaker 중단] action={decision['action']} | HTTP {h_status} {h_reason}: {h_msg[:180]}"
            ) from he

    assert resp is not None
    vid_id = resp["id"]
    url = f"https://www.youtube.com/watch?v={vid_id}" if eff_longform else f"https://www.youtube.com/shorts/{vid_id}"
    print(f"[YouTube API v3 비공개 예약 완료] {url} -> 공개 예정: {publish_kst.strftime('%Y-%m-%d %H:%M KST')}")

    thumbnail_uploaded = False
    if thumbnail_file and Path(thumbnail_file).exists():
        try:
            t_path = Path(thumbnail_file)
            t_ext = t_path.suffix.lower()
            t_mime = "image/png" if t_ext == ".png" else "image/jpeg"
            youtube_service.thumbnails().set(
                videoId=vid_id,
                media_body=MediaFileUpload(str(t_path), mimetype=t_mime),
            ).execute()
            thumbnail_uploaded = True
            print(f"[YouTube 썸네일 등록 완료] {t_path.name}")
        except Exception as e:
            print(f"[YouTube 썸네일 경고] 썸네일 업로드 건너뜀: {e}")

    comment_posted = False
    used_units = YT_INSERT_UNIT_COST
    if comment_text.strip():
        try:
            youtube_service.commentThreads().insert(
                part="snippet",
                body={
                    "snippet": {
                        "videoId": vid_id,
                        "topLevelComment": {"snippet": {"textOriginal": comment_text.strip()}},
                    }
                },
            ).execute()
            comment_posted = True
            used_units += YT_COMMENT_UNIT_COST
            print("[YouTube Comment 등록 완료] 스튜디오에서 '고정(Pin)'만 필요 시 선택해 주세요.")
        except Exception as e:
            print(f"[YouTube Comment 경고] 비공개 상태 댓글 등록 건너뜀: {e}")

    record_youtube_upload_success(
        state,
        slug=eff_slug or slug or video_file.stem,
        caption=f"{title}\n{clean_desc}",
        hashtags=kept_tags,
        units_used=used_units,
        video_id=vid_id,
        video_sha256=video_sha256,
        file_name=video_file.name,
        title=title,
        publish_at_utc=publish_at_iso,
        is_longform=eff_longform,
    )
    save_safety_state(state, state_path)

    return {
        "url": url,
        "video_id": vid_id,
        "privacy_status": "private",
        "publish_at_utc": publish_at_iso,
        "publish_at_kst": publish_kst.strftime("%Y-%m-%d %H:%M KST"),
        "contains_synthetic_media": bool(contains_synthetic_media),
        "has_paid_product_placement": bool(has_paid_product_placement),
        "notify_subscribers": eff_notify,
        "hashtags": kept_tags,
        "comment_posted": comment_posted,
        "thumbnail_uploaded": thumbnail_uploaded,
        "is_longform": eff_longform,
        "media_audit": media_audit,
    }


def upload_short(out_dir: Path, secrets_path: Path | None = None, slot_index: int = 0) -> dict[str, Any]:
    video_file = out_dir / "shorts_완성본.mp4"
    sb_file = out_dir / "storyboard.json"
    sb = json.loads(sb_file.read_text(encoding="utf-8")) if sb_file.exists() else {}
    title = sb.get("youtube_title", "우진토탈하우징 인테리어 리모델링")[:98]
    tags = [t.lstrip("#") for t in sb.get("hashtags", [])]
    hashtags_line = " ".join(sb.get("hashtags", []))
    desc = (sb.get("youtube_description", "") + "\n\n" + hashtags_line + " #shorts").strip()
    return upload_video(video_file, title, desc, tags, secrets_path=secrets_path, slot_index=slot_index)


def main() -> None:
    parser = argparse.ArgumentParser(description="우진토탈하우징 유튜브 쇼츠 공식 API v3 안전 업로더 (v2026.12)")
    parser.add_argument("--dir", default=None, help="기존 pipeline.py 출력 폴더")
    parser.add_argument("--video", default=None, help="직접 업로드할 MP4 경로")
    parser.add_argument("--meta-file", default=None, help="제목/설명/태그/고정댓글 텍스트 파일 경로")
    parser.add_argument("--title", default=None)
    parser.add_argument("--description", default=None)
    parser.add_argument("--tags", default=None, help="쉼표 구분 태그")
    parser.add_argument("--slug", default="", help="현장 프로젝트 slug (중복 업로드 검수용)")
    parser.add_argument("--publish-at", default=None, help="예약 공개 UTC ISO 시각 (생략 시 6~24h 지터 자동 배정)")
    parser.add_argument("--slot-index", type=int, default=0, help="당일 슬롯 순번 (0, 1, 2)")
    parser.add_argument("--allow-duplicate", action="store_true", help="중복 차단 경고 확인 후 강제 업로드 허용 (기본 False)")
    parser.add_argument("--no-synthetic-media", action="store_true", help="실사·육성 전용(AI 합성 미포함)인 경우 지정")
    parser.add_argument("--paid-placement", action="store_true", help="유료 광고 포함 시 지정 (기본 False)")
    parser.add_argument("--copyrighted-music", action="store_true", help="저작권 음원 포함 시 지정 (60초 미만 강제)")
    parser.add_argument("--longform", action="store_true", help="16:9 롱폼 영상 모드 (#shorts 미강제, utm_medium=longform)")
    parser.add_argument("--thumbnail", default=None, help="커스텀 썸네일 이미지 경로 (PNG/JPG)")
    parser.add_argument("--comment", default=None, help="고정 댓글 추천 텍스트")
    parser.add_argument("--secrets", default=None)
    args = parser.parse_args()

    sec = Path(args.secrets) if args.secrets else None
    if args.video:
        meta = parse_meta_txt(Path(args.meta_file)) if args.meta_file else {"title": "", "description": "", "tags": [], "comment": ""}
        title = args.title or meta["title"] or "우진토탈하우징 인테리어 리모델링 #shorts"
        desc = args.description or meta["description"]
        tags = [t.strip() for t in args.tags.split(",") if t.strip()] if args.tags else meta["tags"]
        comment_text = args.comment if args.comment is not None else meta.get("comment", "")
        res = upload_video(
            Path(args.video),
            title,
            desc,
            tags,
            comment_text=comment_text,
            secrets_path=sec,
            publish_at=args.publish_at,
            slug=args.slug,
            slot_index=args.slot_index,
            contains_synthetic_media=not args.no_synthetic_media,
            has_paid_product_placement=args.paid_placement,
            has_copyrighted_music=args.copyrighted_music,
            allow_duplicate=args.allow_duplicate,
            is_longform=args.longform,
            thumbnail_file=Path(args.thumbnail) if args.thumbnail else None,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
    elif args.dir:
        res = upload_short(Path(args.dir), secrets_path=sec, slot_index=args.slot_index)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        raise SystemExit("--video 또는 --dir 중 하나를 지정해 주세요.")


if __name__ == "__main__":
    main()
