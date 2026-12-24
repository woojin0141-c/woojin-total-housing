r"""
우진토탈하우징 하이브리드 유튜브 쇼츠 무인 자동 업로더 (방법 2 + 방법 1 통합)
==========================================================================
- 방법 2 (기본 · 전용 자동화 크롬 프로필 `C:\WoojinAutoChrome` + Playwright CDP):
  * 평소 사용하는 크롬과 완전히 분리된 전용 프로필 사용 -> "원격 디버깅 허용" 팝업 0회!
  * Google Cloud API 감사(Audit) 없이도 100% 즉시 '공개(Public)' 발행 지원!
  * 하루 3편 시간차 '예약 발행(Schedule)' 지원 (예: 10:00 / 14:00 / 19:00 KST)
  * 공개 발행 시 구독·댓글 유도 '첫 댓글 작성 + 댓글 고정(Pin)' 자동 처리
- 방법 1 (공식 YouTube Data API v3 연동 폴백 · `youtube_uploader.py`):
  * `client_secrets.json` + `youtube_token.json`이 준비되어 있으면 API 모드(`--engine api`) 또는
    전용 크롬 세션 만료 시 안전 폴백(`--engine hybrid`)으로 자동 업로드 + 예약(`publishAt`) 지원!

사용법:
  1) 최초 1회 전용 크롬 프로필 로그인:
     python shorts-pipeline\youtube_studio_uploader.py --login
  2) 즉시 공개 업로드 + 고정 댓글 핀:
     python shorts-pipeline\youtube_studio_uploader.py --video "..." --meta-file "..." --mode public
  3) 시간차 예약 발행 (오늘 또는 내일 HH:MM KST):
     python shorts-pipeline\youtube_studio_uploader.py --video "..." --meta-file "..." --mode schedule --schedule-at "2026-12-25 14:00"
  4) 하이브리드(전용 크롬 우선 -> 실패 시 공식 API 폴백):
     python shorts-pipeline\youtube_studio_uploader.py --video "..." --meta-file "..." --engine hybrid
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from youtube_uploader import (
    DEFAULT_SECRETS,
    DRIVE_SECRETS,
    parse_meta_txt,
    upload_video as upload_video_api,
)

AUTO_CHROME_PROFILE = Path(os.getenv("WOOJIN_AUTO_CHROME_DIR", r"C:\WoojinAutoChrome"))
AUTO_CDP_PORT = int(os.getenv("WOOJIN_AUTO_CDP_PORT", "9225"))
STUDIO_URL = "https://studio.youtube.com"
CHROME_CANDIDATES = [
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
    Path.home() / r"AppData\Local\Google\Chrome\Application\chrome.exe",
]


def find_chrome_exe() -> Path:
    for p in CHROME_CANDIDATES:
        if p.exists():
            return p
    raise FileNotFoundError("Google Chrome 실행 파일(chrome.exe)을 찾을 수 없습니다.")


def _cdp_ready(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version", timeout=1.5) as r:
            return r.status == 200
    except Exception:
        return False


def launch_dedicated_chrome(
    profile_dir: Path = AUTO_CHROME_PROFILE,
    port: int = AUTO_CDP_PORT,
    start_url: str = STUDIO_URL,
    minimized: bool = False,
) -> subprocess.Popen | None:
    """Launch genuine Google Chrome with a dedicated profile dir (zero default-profile debugging popup)."""
    if _cdp_ready(port):
        return None
    chrome = find_chrome_exe()
    profile_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(chrome),
        f"--user-data-dir={profile_dir}",
        f"--remote-debugging-port={port}",
        "--no-first-run",
        "--no-default-browser-check",
        "--lang=ko-KR",
        "--window-size=1360,900",
    ]
    if minimized:
        cmd.append("--start-minimized")
    cmd.append(start_url)
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(30):
        if _cdp_ready(port):
            return proc
        time.sleep(0.5)
    raise RuntimeError(f"전용 자동화 크롬 CDP({port}) 연결에 실패했습니다.")


def _is_logged_in_studio(page: Any) -> bool:
    url = page.url or ""
    if "accounts.google.com" in url:
        return False
    if "studio.youtube.com" in url:
        # Check for Studio channel dashboard or Create button
        for sel in ["#create-icon", "ytcp-button#create-icon", "ytcp-entity-page", "#channel-title"]:
            try:
                if page.locator(sel).count() > 0:
                    return True
            except Exception:
                pass
    return False


def login_dedicated_profile(profile_dir: Path = AUTO_CHROME_PROFILE, port: int = AUTO_CDP_PORT) -> None:
    """Open genuine Chrome on the dedicated automation profile so the user can sign into @인실반 once."""
    print(f"[전용 크롬 로그인] 프로필 폴더: {profile_dir}")
    print("  1) 새로 열린 Chrome 창에서 우진토탈하우징(@인실반) Google 계정으로 로그인해 주세요.")
    print("  2) YouTube Studio 대시보드가 보이면 그대로 두시면 자동 감지됩니다 (최대 5분 대기).")
    launch_dedicated_chrome(profile_dir=profile_dir, port=port, start_url=STUDIO_URL, minimized=False)
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp(f"http://127.0.0.1:{port}")
        ctx = browser.contexts[0]
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        deadline = time.time() + 300
        while time.time() < deadline:
            try:
                if _is_logged_in_studio(page):
                    print("[전용 크롬 로그인 확인 완료] YouTube Studio(@인실반) 세션이 안전하게 저장되었습니다!")
                    return
            except Exception:
                pass
            time.sleep(2.0)
        raise TimeoutError("로그인 대기 시간(5분)이 초과되었습니다. 로그인 후 다시 시도해 주세요.")


def _click_first(page: Any, selectors: list[str], timeout_ms: int = 8000) -> bool:
    for sel in selectors:
        try:
            loc = page.locator(sel).first
            loc.wait_for(state="visible", timeout=timeout_ms)
            loc.click(timeout=timeout_ms)
            return True
        except Exception:
            continue
    return False


def _fill_contenteditable(loc: Any, text: str) -> None:
    loc.click()
    loc.press("Control+A")
    loc.press("Backspace")
    # Insert via clipboard-safe fill/type preserving line breaks
    loc.fill(text)


def _extract_hashtags(desc: str) -> list[str]:
    return [m.group(1) for m in re.finditer(r"#([가-힣a-zA-Z0-9_]+)", desc)]


def _set_schedule_datetime(page: Any, schedule_dt: dt.datetime) -> None:
    """Select Schedule (예약) radio and enter date & time in YouTube Studio Korean/English UI."""
    # Expand schedule section
    _click_first(
        page,
        [
            "#schedule-radio-button",
            "tp-yt-paper-radio-button[name='SCHEDULE']",
            "#second-container-expand-button",
            "button:has-text('예약')",
            "button:has-text('Schedule')",
        ],
        timeout_ms=6000,
    )
    time.sleep(1.0)

    # Set date input (YouTube Studio datepicker accepts YYYY. M. D. in ko-KR or MMM D, YYYY in en-US)
    date_clicked = _click_first(
        page,
        [
            "#datepicker-trigger",
            "ytcp-text-dropdown-trigger#datepicker-trigger",
            "ytcp-datetime-picker #datepicker-trigger",
        ],
        timeout_ms=5000,
    )
    if date_clicked:
        time.sleep(0.6)
        date_input = page.locator("ytcp-date-picker input, tp-yt-paper-dialog input[type='text']").first
        try:
            date_input.wait_for(state="visible", timeout=4000)
            date_str_ko = f"{schedule_dt.year}. {schedule_dt.month}. {schedule_dt.day}."
            date_input.click()
            date_input.press("Control+A")
            date_input.fill(date_str_ko)
            date_input.press("Enter")
            time.sleep(0.5)
        except Exception as e:
            print(f"  [Studio 예약 날짜 입력 경고] {e}")

    # Set time input (HH:MM in 24h or 오전/오후)
    hhmm = schedule_dt.strftime("%H:%M")
    time_inputs = [
        "ytcp-form-input-container#time-of-day-container input",
        "#time-of-day-container input",
        "ytcp-datetime-picker input[aria-label*='시간']",
        "ytcp-datetime-picker input[aria-label*='Time']",
    ]
    for sel in time_inputs:
        try:
            loc = page.locator(sel).first
            loc.wait_for(state="visible", timeout=4000)
            loc.click()
            loc.press("Control+A")
            loc.fill(hhmm)
            loc.press("Enter")
            time.sleep(0.5)
            break
        except Exception:
            continue


def _post_and_pin_comment(page: Any, video_url: str, comment_text: str) -> bool:
    """Open the published YouTube watch/shorts URL, post the engagement comment, and pin it."""
    if not comment_text.strip():
        return False
    # Convert /shorts/ID -> /watch?v=ID for reliable desktop comment box & Pin menu!
    m = re.search(r"(?:/shorts/|v=|youtu\.be/)([A-Za-z0-9_-]{11})", video_url)
    watch_url = f"https://www.youtube.com/watch?v={m.group(1)}" if m else video_url
    try:
        page.goto(watch_url, wait_until="domcontentloaded", timeout=30000)
        time.sleep(4.0)
        # Scroll comments section into view reliably so YouTube lazy-loads #simplebox-placeholder
        for sy in (500, 900, 1200):
            page.evaluate(f"window.scrollTo(0, {sy})")
            time.sleep(1.0)
            if page.locator("#simplebox-placeholder, ytd-comment-simplebox-renderer #placeholder-area").count() > 0:
                break
        placeholder = page.locator("#simplebox-placeholder, ytd-comment-simplebox-renderer #placeholder-area").first
        placeholder.scroll_into_view_if_needed(timeout=8000)
        placeholder.wait_for(state="visible", timeout=15000)
        placeholder.click()
        time.sleep(0.8)
        box = page.locator("#contenteditable-root[contenteditable='true']").first
        box.wait_for(state="visible", timeout=8000)
        box.click()
        box.fill(comment_text.strip())
        time.sleep(0.5)
        submit = page.locator("#submit-button button, ytd-button-renderer#submit-button").first
        submit.click()
        time.sleep(3.5)

        # Pin our newly posted top comment via the 3-dot menu
        menu_btn = page.locator("ytd-comment-thread-renderer #action-menu button, ytd-comment-thread-renderer yt-icon-button#button").first
        if menu_btn.count() > 0:
            menu_btn.click()
            time.sleep(1.0)
            pinned = _click_first(
                page,
                [
                    "tp-yt-paper-item:has-text('고정')",
                    "ytd-menu-service-item-renderer:has-text('고정')",
                    "tp-yt-paper-item:has-text('Pin')",
                    "ytd-menu-service-item-renderer:has-text('Pin')",
                ],
                timeout_ms=4000,
            )
            if pinned:
                time.sleep(0.8)
                _click_first(
                    page,
                    [
                        "yt-confirm-dialog-renderer #confirm-button button",
                        "yt-button-renderer#confirm-button button",
                        "button:has-text('고정')",
                        "button:has-text('Pin')",
                    ],
                    timeout_ms=4000,
                )
                time.sleep(1.5)
                print("  [Studio 고정 댓글] 댓글 작성 및 상단 고정(Pin) 완료!")
                return True
        print("  [Studio 고정 댓글] 댓글 작성 완료 (고정 버튼은 Studio에서 확인)")
        return True
    except Exception as e:
        print(f"  [Studio 고정 댓글 경고] {str(e)[:120]}")
        return False


def upload_via_studio(
    video_file: Path,
    title: str,
    description: str,
    mode: str = "public",
    schedule_at: dt.datetime | None = None,
    comment_text: str = "",
    profile_dir: Path = AUTO_CHROME_PROFILE,
    port: int = AUTO_CDP_PORT,
    close_after: bool = True,
) -> dict[str, Any]:
    """Upload a Short directly via YouTube Studio on the dedicated Chrome profile (0 popups, instant Public/Schedule)."""
    from playwright.sync_api import sync_playwright

    if not video_file.exists():
        raise FileNotFoundError(f"영상 파일이 없습니다: {video_file}")

    launched_proc = launch_dedicated_chrome(profile_dir=profile_dir, port=port, start_url=STUDIO_URL, minimized=False)
    try:
        with sync_playwright() as p:
            browser = p.chromium.connect_over_cdp(f"http://127.0.0.1:{port}")
            ctx = browser.contexts[0]
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            # Always bring the Studio tab to front (avoids background-tab throttling!) and open dashboard root
            page.bring_to_front()
            cur_url = page.url or ""
            if ("studio.youtube.com" not in cur_url) or ("/video/" in cur_url):
                page.goto(STUDIO_URL, wait_until="domcontentloaded", timeout=30000)
                time.sleep(3.5)
            else:
                time.sleep(1.5)

            if not _is_logged_in_studio(page):
                raise PermissionError(
                    "전용 자동화 크롬 프로필에 YouTube Studio(@인실반) 로그인이 되어 있지 않습니다. "
                    "먼저 `--login`으로 1회 로그인해 주세요."
                )

            # Duplicate-upload guard: check recent Shorts titles before uploading
            try:
                m_ch = re.search(r"/channel/([^/?#]+)", page.url or "")
                if m_ch:
                    shorts_list_url = f"https://studio.youtube.com/channel/{m_ch.group(1)}/videos/short"
                    page.goto(shorts_list_url, wait_until="domcontentloaded", timeout=25000)
                    time.sleep(2.8)
                    norm_target = re.sub(r"\s+", " ", title[:98]).strip()
                    dup = page.evaluate(
                        """(target) => {
                          for (const r of [...document.querySelectorAll('ytcp-video-row')].slice(0, 12)) {
                            const a = r.querySelector('a#video-title');
                            const t = (a?.innerText || '').replace(/\\s+/g, ' ').trim();
                            if (t && t === target) {
                              return {href: a.getAttribute('href') || '', vis: r.querySelector('.label-span')?.innerText?.trim() || ''};
                            }
                          }
                          return null;
                        }""",
                        norm_target,
                    )
                    if dup:
                        m_vid = re.search(r"/video/([A-Za-z0-9_-]{11})", dup.get("href") or "")
                        dup_url = f"https://www.youtube.com/shorts/{m_vid.group(1)}" if m_vid else ""
                        print(f"  [중복 업로드 자동 방지] 동일 제목 영상이 이미 존재합니다 ({dup.get('vis')}): {dup_url}", flush=True)
                        return {
                            "engine": "studio_chrome_dedup",
                            "url": dup_url,
                            "visibility": f"기존 업로드 유지 ({dup.get('vis', '')})",
                            "pinned_comment": False,
                            "duplicate_skipped": True,
                        }
            except Exception as e:
                print(f"  [중복 확인 참고] {str(e)[:80]}")

            # Close any leftover upload dialog before starting fresh
            dlg = page.locator("ytcp-uploads-dialog").first
            if dlg.count() > 0:
                try:
                    if dlg.is_visible():
                        _click_first(page, ["ytcp-uploads-dialog #close-button", "ytcp-uploads-dialog ytcp-icon-button#close-button"], timeout_ms=2000)
                        time.sleep(0.8)
                except Exception:
                    pass

            # 1) Open Upload Dialog cleanly (retry once if Studio SPA redirect interrupts menu)
            file_input = page.locator(
                "ytcp-uploads-dialog ytcp-uploads-file-picker input[type='file'], "
                "ytcp-uploads-dialog input[type='file'], "
                "input[type='file'][name='Filedata']"
            ).first
            opened = False
            for _attempt in range(3):
                try:
                    if file_input.count() > 0:
                        opened = True
                        break
                except Exception:
                    pass
                if _attempt == 0:
                    # Direct Studio deep-link ?d=ud opens the upload dialog immediately
                    base_ch = cur_url.split("/videos")[0].split("?")[0]
                    if "/channel/" in base_ch:
                        page.goto(f"{base_ch}/videos/short?d=ud", wait_until="domcontentloaded", timeout=30000)
                        time.sleep(3.5)
                if file_input.count() > 0:
                    opened = True
                    break
                if _click_first(
                    page,
                    [
                        "#create-icon",
                        "ytcp-button#create-icon",
                        "button[aria-label='만들기']",
                        "button[aria-label='Create']",
                    ],
                    timeout_ms=8000,
                ):
                    time.sleep(0.9)
                    _click_first(
                        page,
                        [
                            "tp-yt-paper-item#text-item-0",
                            "tp-yt-paper-item:has-text('동영상 업로드')",
                            "tp-yt-paper-item:has-text('Upload videos')",
                        ],
                        timeout_ms=6000,
                    )
                    time.sleep(1.5)
                try:
                    file_input.wait_for(state="attached", timeout=6000)
                    opened = True
                    break
                except Exception:
                    time.sleep(1.0)
            if not opened:
                raise RuntimeError("YouTube Studio 업로드 파일 입력창을 열지 못했습니다.")

            # 2) Attach MP4 file strictly to the upload dialog's file picker input!
            file_input.set_input_files(str(video_file.resolve()))
            print(f"  [Studio 업로드] 파일 첨부 완료: {video_file.name}", flush=True)

            # Wait strictly for the NEW upload dialog's Details editor (without brittle intermediate tag names!)
            title_box = page.locator(
                "ytcp-uploads-dialog ytcp-social-suggestions-textbox#title-textarea #textbox"
            ).first
            title_box.wait_for(state="visible", timeout=45000)
            time.sleep(1.5)

            # 3) Fill Title & Description verbatim inside ytcp-uploads-dialog
            _fill_contenteditable(title_box, title[:98])
            time.sleep(0.4)
            desc_box = page.locator(
                "ytcp-uploads-dialog ytcp-social-suggestions-textbox#description-textarea #textbox"
            ).first
            if desc_box.count() > 0:
                _fill_contenteditable(desc_box, description)
            time.sleep(0.5)

            # 4) Select "Not made for kids" inside upload dialog (scroll into view & verify!)
            not_mfk = page.locator(
                "ytcp-uploads-dialog tp-yt-paper-radio-button[name='VIDEO_MADE_FOR_KIDS_NOT_MFK']"
            ).first
            try:
                not_mfk.scroll_into_view_if_needed(timeout=8000)
                not_mfk.click(timeout=8000, force=True)
                time.sleep(0.5)
                if not_mfk.get_attribute("aria-checked") != "true":
                    not_mfk.locator("#radioContainer").first.click(timeout=4000, force=True)
            except Exception as e_mfk:
                print(f"  [Studio 경고] 아동용 아님 클릭 재시도: {str(e_mfk)[:80]}", flush=True)
            time.sleep(0.5)

            # Capture video link displayed in upload dialog right sidebar
            video_url = ""
            try:
                link_loc = page.locator(
                    "ytcp-uploads-dialog a.ytcp-video-info[href*='youtu'], ytcp-uploads-dialog a[href*='youtube.com/shorts/'], ytcp-uploads-dialog a[href*='youtu.be/']"
                ).first
                if link_loc.count() > 0:
                    video_url = (link_loc.get_attribute("href") or "").strip()
            except Exception:
                pass

            # 5) Advance cleanly through Details -> Video Elements -> Checks -> Visibility
            vis_radio = page.locator("ytcp-uploads-dialog tp-yt-paper-radio-button[name='PUBLIC']").first
            for step_i in range(6):
                try:
                    if vis_radio.is_visible():
                        break
                except Exception:
                    pass
                nxt_btn = page.locator("ytcp-uploads-dialog #next-button, ytcp-uploads-dialog ytcp-button#next-button").first
                if nxt_btn.count() > 0:
                    try:
                        nxt_btn.click(timeout=6000)
                    except Exception:
                        pass
                time.sleep(1.3)

            # Fallback: click the Visibility stepper badge directly if Next was blocked by a transient UI animation
            try:
                if not vis_radio.is_visible():
                    _click_first(page, ["ytcp-uploads-dialog #step-badge-3", "ytcp-uploads-dialog button[test-id='REVIEW']"], timeout_ms=5000)
                    time.sleep(1.2)
            except Exception:
                pass

            # 6) Set Visibility (Public / Unlisted / Private / Schedule)
            if mode == "schedule" and schedule_at is not None:
                _set_schedule_datetime(page, schedule_at)
                vis_label = f"예약 ({schedule_at.strftime('%Y-%m-%d %H:%M')} KST)"
            elif mode == "unlisted":
                loc_v = page.locator("ytcp-uploads-dialog tp-yt-paper-radio-button[name='UNLISTED']").first
                loc_v.scroll_into_view_if_needed(timeout=6000)
                loc_v.click(timeout=6000, force=True)
                vis_label = "일부 공개"
            elif mode == "private":
                loc_v = page.locator("ytcp-uploads-dialog tp-yt-paper-radio-button[name='PRIVATE']").first
                loc_v.scroll_into_view_if_needed(timeout=6000)
                loc_v.click(timeout=6000, force=True)
                vis_label = "비공개"
            else:
                vis_radio.scroll_into_view_if_needed(timeout=8000)
                vis_radio.click(timeout=8000, force=True)
                vis_label = "공개"
            time.sleep(0.8)

            # Wait briefly for upload % to finish before clicking Done/Publish
            for _ in range(45):
                try:
                    prog_txt = page.locator("ytcp-uploads-dialog span.progress-label").first.inner_text(timeout=1500)
                    if any(k in prog_txt for k in ("완료", "처리", "검사", "complete", "Checks", "Processing")):
                        break
                except Exception:
                    break
                time.sleep(2.0)

            # Refresh video URL if not captured yet
            if not video_url:
                try:
                    link_loc = page.locator(
                        "ytcp-uploads-dialog a.ytcp-video-info[href*='youtu'], ytcp-uploads-dialog a[href*='youtube.com/shorts/'], ytcp-uploads-dialog a[href*='youtu.be/']"
                    ).first
                    if link_loc.count() > 0:
                        video_url = (link_loc.get_attribute("href") or "").strip()
                except Exception:
                    pass

            # 7) Click Publish / Schedule / Save (#done-button)
            done_btn = page.locator("ytcp-uploads-dialog #done-button, ytcp-uploads-dialog ytcp-button#done-button").first
            done_btn.wait_for(state="visible", timeout=15000)
            for _ in range(15):
                if done_btn.get_attribute("aria-disabled") != "true":
                    break
                time.sleep(1.0)
            done_btn.click(timeout=10000)
            time.sleep(4.5)

            # Grab final link from confirmation modal if shown
            try:
                share_url = page.locator("ytcp-video-share-dialog a[href*='youtu'], #share-url, a#share-url").first
                if share_url.count() > 0:
                    href = (share_url.get_attribute("href") or share_url.inner_text() or "").strip()
                    if "youtu" in href:
                        video_url = href
            except Exception:
                pass

            # Close confirmation modal
            _click_first(page, ["ytcp-video-share-dialog #close-button", "#close-button", "ytcp-button#close-button"], timeout_ms=4000)
            print(f"  [Studio 발행 완료] {vis_label} | {video_url}", flush=True)

            pinned_ok = False
            if mode == "public" and comment_text.strip() and video_url:
                pinned_ok = _post_and_pin_comment(page, video_url, comment_text)

            return {
                "engine": "studio_chrome",
                "url": video_url,
                "visibility": vis_label,
                "pinned_comment": pinned_ok,
            }
    finally:
        if close_after and launched_proc is not None:
            try:
                launched_proc.terminate()
                launched_proc.wait(timeout=5)
            except Exception:
                pass


def has_api_secrets() -> bool:
    return DEFAULT_SECRETS.exists() or DRIVE_SECRETS.exists()


def upload_hybrid(
    video_file: Path,
    meta_file: Path | None = None,
    title: str | None = None,
    description: str | None = None,
    comment_text: str | None = None,
    mode: str = "public",
    schedule_at: dt.datetime | None = None,
    engine: str = "hybrid",
    close_after: bool = True,
) -> dict[str, Any]:
    """
    Hybrid uploader combining Method 2 (dedicated Chrome Studio -> instant Public/Schedule/Pin)
    and Method 1 (official YouTube Data API v3 fallback).
    """
    meta = parse_meta_txt(meta_file) if (meta_file and meta_file.exists()) else {"title": "", "description": "", "tags": [], "comment": ""}
    final_title = (title or meta["title"] or video_file.stem)[:98]
    final_desc = description if description is not None else meta["description"]
    final_comment = comment_text if comment_text is not None else meta.get("comment", "")
    final_tags = meta.get("tags") or _extract_hashtags(final_desc)

    if engine in ("hybrid", "studio"):
        try:
            return upload_via_studio(
                video_file=video_file,
                title=final_title,
                description=final_desc,
                mode=mode,
                schedule_at=schedule_at,
                comment_text=final_comment,
                close_after=close_after,
            )
        except Exception as e:
            if engine == "studio":
                raise
            print(f"  [Hybrid 전환] 전용 크롬 스튜디오 업로드 실패 ({str(e)[:120]}) -> 공식 YouTube API(방법 1) 폴백 시도...")

    if engine in ("hybrid", "api"):
        if not has_api_secrets():
            raise RuntimeError(
                "전용 크롬 로그인 세션이 없거나 만료되었고, 공식 API용 client_secrets.json도 아직 없습니다.\n"
                "1) 방법 2 활성화: `python shorts-pipeline\\youtube_studio_uploader.py --login` (1회 로그인)\n"
                "2) 방법 1 연동: Google Cloud Console에서 OAuth JSON을 `G:\\내 드라이브\\woojinhome\\_shorts_handoff\\client_secrets.json`에 저장"
            )
        publish_iso = None
        privacy = mode
        if mode == "schedule" and schedule_at is not None:
            # YouTube API requires privacyStatus='private' + RFC3339 publishAt
            privacy = "private"
            kst = dt.timezone(dt.timedelta(hours=9))
            sched_kst = schedule_at.replace(tzinfo=kst) if schedule_at.tzinfo is None else schedule_at
            publish_iso = sched_kst.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        url = upload_video_api(
            video_file=video_file,
            title=final_title,
            description=final_desc,
            tags=final_tags,
            privacy=privacy,
            comment_text=final_comment if mode == "public" else "",
            publish_at=publish_iso,
        )
        return {
            "engine": "youtube_api_v3",
            "url": url,
            "visibility": f"API 예약 ({publish_iso})" if publish_iso else f"API ({privacy})",
            "pinned_comment": False,
        }

    raise ValueError(f"Unsupported engine: {engine}")


def main() -> None:
    parser = argparse.ArgumentParser(description="우진토탈하우징 하이브리드 유튜브 쇼츠 자동 업로더 (전용 크롬 Studio + 공식 API)")
    parser.add_argument("--login", action="store_true", help="전용 자동화 크롬 프로필(C:\\WoojinAutoChrome) 최초 1회 로그인")
    parser.add_argument("--video", default=None, help="업로드할 MP4 파일 경로")
    parser.add_argument("--meta-file", default=None, help="upload_info*.txt 메타 파일 경로")
    parser.add_argument("--mode", choices=["public", "schedule", "unlisted", "private"], default="public")
    parser.add_argument("--schedule-at", default=None, help="예약 발행 시각 (예: '2026-12-25 14:00')")
    parser.add_argument("--engine", choices=["hybrid", "studio", "api"], default="hybrid")
    args = parser.parse_args()

    if args.login:
        login_dedicated_profile()
        return

    if not args.video:
        raise SystemExit("--login 또는 --video 경로를 지정해 주세요.")

    sched_dt = None
    if args.schedule_at:
        sched_dt = dt.datetime.strptime(args.schedule_at.strip(), "%Y-%m-%d %H:%M")

    res = upload_hybrid(
        video_file=Path(args.video),
        meta_file=Path(args.meta_file) if args.meta_file else None,
        mode=args.mode,
        schedule_at=sched_dt,
        engine=args.engine,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
