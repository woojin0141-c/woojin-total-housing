r"""
우진토탈하우징 인스타그램(@insil_van) 릴스 무인 자동 업로더 (전용 크롬 `C:\WoojinAutoChrome`)
==========================================================================================
- 유튜브 전용 자동화 크롬 프로필(`C:\WoojinAutoChrome`)의 `@insil_van` 세션을 그대로 사용
- 채널 정책 준수: 인스타그램은 `1번(인실반 브이로그)` · `5번(무자막 홈투어)` · `6번(15초 비포애프터 루프)` 전용!
- 원본 9:16 비율('원본' 자동 선택) + 캡션 전문 입력 + 공유 완료 확인 + 라이브 URL 추출

사용법:
  python shorts-pipeline\instagram_reels_uploader.py --video "..." --caption-file "..."
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from youtube_studio_uploader import (
    AUTO_CDP_PORT,
    AUTO_CHROME_PROFILE,
    launch_dedicated_chrome,
)

IG_URL = "https://www.instagram.com/"
IG_REELS_URL = "https://www.instagram.com/insil_van/reels/"


def _click_any(page: Any, selectors: list[str], timeout_ms: int = 6000) -> bool:
    for sel in selectors:
        try:
            loc = page.locator(sel).first
            loc.wait_for(state="visible", timeout=timeout_ms)
            loc.click(timeout=timeout_ms)
            return True
        except Exception:
            continue
    return False


def _dismiss_popups(page: Any) -> None:
    for _ in range(2):
        clicked = _click_any(
            page,
            [
                "button:has-text('나중에 하기')",
                "button:has-text('Not Now')",
                "button:has-text('확인')",
                "button:has-text('OK')",
            ],
            timeout_ms=2000,
        )
        if not clicked:
            break
        time.sleep(0.8)


def upload_reel(
    video_file: Path,
    caption_text: str,
    profile_dir: Path = AUTO_CHROME_PROFILE,
    port: int = AUTO_CDP_PORT,
    close_after: bool = True,
) -> dict[str, Any]:
    from playwright.sync_api import sync_playwright

    if not video_file.exists():
        raise FileNotFoundError(f"릴스 영상 파일이 없습니다: {video_file}")

    launched_proc = launch_dedicated_chrome(profile_dir=profile_dir, port=port, start_url=IG_URL, minimized=False)
    try:
        with sync_playwright() as p:
            browser = p.chromium.connect_over_cdp(f"http://127.0.0.1:{port}")
            ctx = browser.contexts[0]
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            page.bring_to_front()
            page.goto(IG_URL, wait_until="domcontentloaded", timeout=30000)
            time.sleep(4.0)
            _dismiss_popups(page)

            if page.locator("input[name='username']").count() > 0:
                raise PermissionError("전용 크롬(C:\\WoojinAutoChrome)에 인스타그램 로그인이 필요합니다.")

            # 1) Open Create modal (만들기 -> 게시물; 2026 Instagram uses svg[aria-label='게시물'] or '새로운 게시물')
            opened_create = _click_any(
                page,
                [
                    "a:has(svg[aria-label='게시물'])",
                    "div[role='button']:has(svg[aria-label='게시물'])",
                    "svg[aria-label='게시물']",
                    "a:has(svg[aria-label='새로운 게시물'])",
                    "div[role='button']:has(svg[aria-label='새로운 게시물'])",
                    "svg[aria-label='새로운 게시물']",
                    "a:has(svg[aria-label='New post'])",
                    "span:text-is('만들기')",
                    "span:text-is('Create')",
                ],
                timeout_ms=8000,
            )
            if not opened_create:
                raise RuntimeError("인스타그램 '만들기(새 게시물)' 버튼을 찾지 못했습니다.")
            time.sleep(1.2)

            # Click submenu '게시물' / 'Post' if dropdown appeared
            _click_any(
                page,
                [
                    "span:text-is('게시물')",
                    "span:text-is('Post')",
                    "a:has-text('게시물')",
                ],
                timeout_ms=2500,
            )
            time.sleep(1.0)

            # 2) Attach MP4 video via hidden file input
            file_input = page.locator("div[role='dialog'] input[type='file'], input[type='file'][accept*='video'], input[type='file']").first
            file_input.wait_for(state="attached", timeout=15000)
            file_input.set_input_files(str(video_file.resolve()))
            print(f"  [Instagram] 파일 첨부 완료: {video_file.name}", flush=True)
            time.sleep(4.0)

            # Dismiss "동영상 게시물이 이제 릴스로 공유됩니다" modal if shown
            _click_any(page, ["div[role='dialog'] button:has-text('확인')", "div[role='dialog'] button:has-text('OK')"], timeout_ms=3000)
            time.sleep(1.0)

            # 3) Crop step -> Select '원본' (Original 9:16 vertical) so it is NOT cropped to 1:1!
            crop_clicked = _click_any(
                page,
                [
                    "div[role='dialog'] button:has(svg[aria-label='자르기 선택'])",
                    "div[role='dialog'] svg[aria-label='자르기 선택']",
                    "div[role='dialog'] button:has(svg[aria-label='Select crop'])",
                    "div[role='dialog'] svg[aria-label='Select crop']",
                ],
                timeout_ms=5000,
            )
            if crop_clicked:
                time.sleep(0.8)
                _click_any(
                    page,
                    [
                        "div[role='dialog'] button:has-text('원본')",
                        "div[role='dialog'] span:text-is('원본')",
                        "div[role='dialog'] button:has-text('Original')",
                        "div[role='dialog'] span:text-is('Original')",
                    ],
                    timeout_ms=4000,
                )
                time.sleep(0.8)
                print("  [Instagram] 비율 '원본(9:16)' 선택 완료", flush=True)

            # Next (Crop -> Edit)
            if not _click_any(
                page,
                [
                    "div[role='dialog'] div[role='button']:text-is('다음')",
                    "div[role='dialog'] button:text-is('다음')",
                    "div[role='dialog'] div[role='button']:text-is('Next')",
                    "div[role='dialog'] button:text-is('Next')",
                ],
                timeout_ms=10000,
            ):
                raise RuntimeError("자르기 단계 '다음' 버튼을 찾지 못했습니다.")
            time.sleep(2.5)

            # Next (Edit -> Caption)
            if not _click_any(
                page,
                [
                    "div[role='dialog'] div[role='button']:text-is('다음')",
                    "div[role='dialog'] button:text-is('다음')",
                    "div[role='dialog'] div[role='button']:text-is('Next')",
                    "div[role='dialog'] button:text-is('Next')",
                ],
                timeout_ms=10000,
            ):
                raise RuntimeError("편집 단계 '다음' 버튼을 찾지 못했습니다.")
            time.sleep(2.5)

            # 4) Fill caption verbatim
            cap_box = page.locator(
                "div[role='dialog'] div[aria-label*='문구'][contenteditable='true'], "
                "div[role='dialog'] div[aria-label*='caption'][contenteditable='true'], "
                "div[role='dialog'] div[role='textbox'][contenteditable='true']"
            ).first
            cap_box.wait_for(state="visible", timeout=15000)
            cap_box.click()
            time.sleep(0.4)
            # Use insert_text so line breaks & emojis paste cleanly without triggering shortcut keys
            page.keyboard.insert_text(caption_text.strip())
            time.sleep(1.0)
            print(f"  [Instagram] 캡션 입력 완료 ({len(caption_text.strip())}자)", flush=True)

            # 5) Click Share (공유하기)
            if not _click_any(
                page,
                [
                    "div[role='dialog'] div[role='button']:text-is('공유하기')",
                    "div[role='dialog'] button:text-is('공유하기')",
                    "div[role='dialog'] div[role='button']:text-is('Share')",
                    "div[role='dialog'] button:text-is('Share')",
                ],
                timeout_ms=10000,
            ):
                raise RuntimeError("'공유하기' 버튼을 찾지 못했습니다.")
            print("  [Instagram] 공유하기 클릭 — 업로드 완료 대기 중...", flush=True)

            # 6) Wait for confirmation ("릴스가 공유되었습니다" / "게시물이 공유되었습니다")
            shared = False
            for _ in range(60):
                try:
                    txt = page.locator("div[role='dialog']").first.inner_text(timeout=1500)
                    if any(k in txt for k in ("공유되었습니다", "has been shared", "Reel shared")):
                        shared = True
                        break
                except Exception:
                    pass
                time.sleep(2.0)

            if not shared:
                raise RuntimeError("인스타그램 릴스 공유 완료 확인이 시간 내에 나타나지 않았습니다.")

            print("  [Instagram] 릴스 공유 완료 확인!", flush=True)
            # Close modal
            _click_any(page, ["svg[aria-label='닫기']", "svg[aria-label='Close']"], timeout_ms=4000)
            time.sleep(2.0)

            # Fetch latest Reel URL from @insil_van/reels/
            reel_url = ""
            try:
                page.goto(IG_REELS_URL, wait_until="domcontentloaded", timeout=30000)
                time.sleep(4.0)
                first_link = page.locator("a[href*='/reel/']").first
                if first_link.count() > 0:
                    href = (first_link.get_attribute("href") or "").strip()
                    if href.startswith("/"):
                        reel_url = f"https://www.instagram.com{href}"
                    elif href.startswith("http"):
                        reel_url = href
            except Exception:
                pass

            return {"status": "shared", "video": video_file.name, "reel_url": reel_url}
    finally:
        if close_after and launched_proc is not None:
            try:
                launched_proc.terminate()
                launched_proc.wait(timeout=5)
            except Exception:
                pass


def main() -> None:
    parser = argparse.ArgumentParser(description="우진토탈하우징 인스타그램(@insil_van) 릴스 자동 업로더")
    parser.add_argument("--video", required=True, help="업로드할 MP4 경로")
    parser.add_argument("--caption-file", required=True, help="캡션 텍스트 파일 경로")
    args = parser.parse_args()

    cap = Path(args.caption_file).read_text(encoding="utf-8")
    res = upload_reel(Path(args.video), cap)
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
