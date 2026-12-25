r"""
우진토탈하우징 인스타그램 릴스 호환 래퍼 (SNS Automation Safety Rules v2026.12 준수)
================================================================================
- [안전 규칙 제1조] 브라우저 RPA(Playwright / Selenium / Chrome CDP 원격 디버깅),
  비공식 프라이빗 API, 계정 비밀번호 직접 입력 방식은 영구 금지되었습니다.
- 본 모듈의 `upload_reel()` 호출은 100% 공식 `Instagram Graph API` (`media_publish`)
  구현체인 `instagram_graph_uploader.publish_reel_via_graph_api()`로만 라우팅됩니다.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from instagram_graph_uploader import publish_reel_via_graph_api


def upload_reel(
    video_file: Path,
    caption_text: str,
    *,
    video_public_url: str | None = None,
    slug: str = "",
    is_ai_generated: bool = True,
    close_after: bool = True,
) -> dict:
    """공식 Instagram Graph API (`media_publish`)로만 릴스 발행을 위임합니다."""
    return publish_reel_via_graph_api(
        video_file=video_file,
        caption_text=caption_text,
        video_public_url=video_public_url,
        slug=slug or video_file.stem,
        is_ai_generated=is_ai_generated,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="우진토탈하우징 인스타그램 릴스 공식 Graph API 업로더")
    parser.add_argument("--video", required=True, help="로컬 MP4 파일 경로 (사전 미디어 검증용)")
    parser.add_argument("--video-url", default=None, help="Graph API가 다운로드할 공개 HTTPS MP4 URL")
    parser.add_argument("--caption", required=True, help="릴스 캡션 (해시태그 최대 5개 자동 검수)")
    parser.add_argument("--slug", default="", help="교차 시차 검수용 프로젝트 slug")
    parser.add_argument("--ai-generated", action="store_true", default=True, help="AI 생성/변형 고지 플래그")
    args = parser.parse_args()

    res = upload_reel(
        video_file=Path(args.video),
        caption_text=args.caption,
        video_public_url=args.video_url,
        slug=args.slug,
        is_ai_generated=args.ai_generated,
    )
    print(f"[Instagram Graph API 완료] {res}")


if __name__ == "__main__":
    main()
