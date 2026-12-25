r"""
우진토탈하우징 유튜브 업로더 호환 래퍼 (SNS Automation Safety Rules v2026.12 준수)
================================================================================
- [안전 규칙 제1조] 브라우저 RPA(Playwright / Selenium / Chrome CDP 원격 디버깅),
  비공식 프라이빗 API, 계정 비밀번호 직접 입력 방식은 영구 금지되었습니다.
- 본 모듈의 기존 `upload_hybrid()` 호출은 100% 공식 `YouTube Data API v3`
  (`youtube_uploader.upload_video`)로만 안전하게 라우팅되며,
  사전 비공개 검수(`privacyStatus='private'` + `publishAt` 6~24시간 예약),
  지터(±7~23분), 새벽(01:00~05:00) 차단, 할당량 및 Circuit Breaker를 강제 적용합니다.
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from sns_safety_guard import (
    KST,
    SafetyBlockError,
    compute_safe_youtube_publish_at,
)
from youtube_uploader import parse_meta_txt, upload_video

RPA_BLOCK_MSG = (
    "SNS Automation Safety Rules v2026.12 제1조 위반: "
    "브라우저 RPA(Playwright/Selenium/Chrome CDP) 및 비공식 자동 로그인은 영구 금지되었습니다. "
    "공식 YouTube Data API v3(`youtube_uploader.py`)만 사용하세요."
)


def launch_dedicated_chrome(*args, **kwargs):
    raise SafetyBlockError(RPA_BLOCK_MSG)


def login_dedicated_profile(*args, **kwargs):
    raise SafetyBlockError(RPA_BLOCK_MSG)


def upload_via_studio(*args, **kwargs):
    raise SafetyBlockError(RPA_BLOCK_MSG)


def upload_hybrid(
    video_file: Path,
    meta_file: Path | None = None,
    *,
    title: str | None = None,
    description: str | None = None,
    pinned_comment: str | None = None,
    mode: str = "schedule",
    schedule_at: dt.datetime | None = None,
    engine: str = "api",
    close_after: bool = True,
    slug: str = "",
    slot_index: int = 0,
    contains_synthetic_media: bool = True,
    has_copyrighted_music: bool = False,
) -> dict:
    """
    공식 YouTube Data API v3 전용 안전 업로드 라우터.
    - engine='studio' 지정 시에도 브라우저 RPA를 절대 실행하지 않고 차단하거나 공식 API로 강제 전환합니다.
    - mode='public'이 들어와도 규칙 제3조에 따라 반드시 `private + publishAt (6~24h)`로 검수 예약 발행합니다.
    """
    if engine == "studio":
        raise SafetyBlockError(RPA_BLOCK_MSG)

    meta = parse_meta_txt(meta_file) if (meta_file and meta_file.exists()) else {
        "title": "", "description": "", "tags": [], "comment": "",
    }
    final_title = (title or meta.get("title") or video_file.stem)[:98]
    final_desc = description if description is not None else meta.get("description", "")
    final_comment = pinned_comment if pinned_comment is not None else meta.get("comment", "")
    tags = meta.get("tags") or []

    # Ensure schedule_at complies with 6~24h private pre-check, jitter (!= :00), and non-overnight
    now_kst = dt.datetime.now(KST)
    if schedule_at is None:
        safe_dt = compute_safe_youtube_publish_at(slot_index=slot_index, now_kst=now_kst)
    else:
        cand = schedule_at if schedule_at.tzinfo else schedule_at.replace(tzinfo=KST)
        if cand < now_kst + dt.timedelta(hours=6) or cand.minute == 0 or (1 <= cand.hour < 5):
            safe_dt = compute_safe_youtube_publish_at(slot_index=slot_index, now_kst=now_kst)
        else:
            safe_dt = cand

    publish_at_iso = safe_dt.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    result = upload_video(
        video_file=video_file,
        title=final_title,
        description=final_desc,
        tags=tags,
        comment_text=final_comment,
        publish_at=publish_at_iso,
        slug=slug or video_file.stem,
        slot_index=slot_index,
        contains_synthetic_media=contains_synthetic_media,
        has_copyrighted_music=has_copyrighted_music,
    )
    return {
        "engine": "youtube_data_api_v3",
        "url": result["url"],
        "video_id": result["video_id"],
        "visibility": f"private -> scheduled {safe_dt.strftime('%Y-%m-%d %H:%M KST')}",
        "publish_at_utc": result["publish_at_utc"],
        "comment_posted": result.get("comment_posted", False),
        "contains_synthetic_media": result.get("contains_synthetic_media", contains_synthetic_media),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="우진토탈하우징 유튜브 공식 API v3 안전 업로더 (RPA 영구 차단)")
    parser.add_argument("--video", required=True, help="업로드할 MP4 경로")
    parser.add_argument("--meta", default=None, help="upload_info.txt 경로")
    parser.add_argument("--slot-index", type=int, default=0, help="당일 슬롯 순번 (0, 1, 2)")
    parser.add_argument("--synthetic-media", action="store_true", default=True, help="AI 합성 음성/영상 포함 고지")
    args = parser.parse_args()

    res = upload_hybrid(
        video_file=Path(args.video),
        meta_file=Path(args.meta) if args.meta else None,
        slot_index=args.slot_index,
        contains_synthetic_media=args.synthetic_media,
    )
    print(f"[공식 API 완료] {res}")


if __name__ == "__main__":
    main()
