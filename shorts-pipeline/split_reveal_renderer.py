r"""
우진토탈하우징 7번 신규 포맷 렌더러 — 비포·애프터 스플릿 리빌 (before_after_split_reveal)
=========================================================================================
기존 6대 스타일과 완전히 차별화된 2026 프리미엄 건축 리빌 숏폼 포맷:
1. 실시간 샴페인 골드 수직 스캐너 커튼 (`BEFORE ◀ | ▶ AFTER`) 물리 이징(ease-in-out cubic) 리빌
   - Before 사진이 있는 컷: 시공 전(BEFORE) → 완공(AFTER) 실시간 수직 슬라이드 커튼 변신
   - After 단독 컷: 2x SSAA Bicubic -bf 0 제로-지터 마이크로 글라이드 + 0.32초 부드러운 커튼 오프닝
2. 하단 다크 글래스 건축 스펙 HUD 카드 (`01 / 07` + 공간 태그 + 브랜드 배지 + 핵심 시공 카피)
3. 상단 세그먼트 타임라인 진행 바 + 우상단 공식 3캐릭터 우진인테리어디자인 로고 필
4. 106 BPM 모던 아키텍처 딥라운지 BGM + 스플릿 커튼 순간 새틴 우쉬(Whoosh) SFX
5. 전 컷 2x SSAA Bicubic GPU + `-bf 0 -crf 15` 무흔들림(Zero-Jitter) 인코딩 영구 적용
"""
from __future__ import annotations

import math
import subprocess
import wave
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

from media_utils import (
    FONT_BOLD_CANDIDATES,
    FONT_REGULAR_CANDIDATES,
    FPS,
    HEIGHT,
    WIDTH,
    get_ffmpeg_exe,
    pick_font,
    render_subpixel_motion_clip,
)

HERE = Path(__file__).resolve().parent
BRAND_LOGO_PATH = HERE / "brand_assets" / "logo.png"

GOLD = (214, 178, 108)
GOLD_BRIGHT = (242, 214, 152)
IVORY = (248, 247, 244)
OBSIDIAN = (14, 15, 18)


def _ease_in_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 4.0 * t * t * t if t < 0.5 else 1.0 - ((-2.0 * t + 2.0) ** 3) / 2.0


def _paste_official_logo_pill(ov: Image.Image, target_w: int = 265, right_margin: int = 38, top_y: int = 72) -> None:
    if not BRAND_LOGO_PATH.exists():
        return
    raw = Image.open(BRAND_LOGO_PATH).convert("RGBA")
    bg = Image.new("RGB", raw.size, (255, 255, 255))
    bbox = ImageChops.difference(raw.convert("RGB"), bg).getbbox()
    if bbox:
        raw = raw.crop(bbox)
    lw = target_w - 30
    lh = max(24, int(round(raw.height * (lw / max(1, raw.width)))))
    logo_r = raw.resize((lw, lh), Image.Resampling.LANCZOS)
    px, py = 15, 12
    pw, ph = lw + px * 2, lh + py * 2
    x0, y0 = WIDTH - pw - right_margin, top_y
    d = ImageDraw.Draw(ov)
    d.rounded_rectangle([x0 + 2, y0 + 5, x0 + pw + 2, y0 + ph + 5], radius=22, fill=(0, 0, 0, 70))
    d.rounded_rectangle([x0, y0, x0 + pw, y0 + ph], radius=22, fill=(255, 255, 255, 236), outline=(228, 224, 216, 240), width=2)
    ov.paste(logo_r, (x0 + px, y0 + py), logo_r)


def _wrap_korean_lines(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int, max_lines: int = 2) -> list[str]:
    text = " ".join(text.strip().split())
    if not text:
        return []
    if draw.textbbox((0, 0), text, font=font)[2] <= max_w:
        return [text]
    words = text.split(" ")
    lines: list[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip()
        if draw.textbbox((0, 0), cand, font=font)[2] <= max_w:
            cur = cand
        else:
            if cur:
                lines.append(cur)
            cur = w
            if len(lines) >= max_lines - 1:
                break
    rest_idx = sum(len(l.split(" ")) for l in lines)
    rem = " ".join(words[rest_idx:]).strip()
    if rem:
        while len(rem) > 2 and draw.textbbox((0, 0), rem, font=font)[2] > max_w:
            rem = rem[:-1]
        lines.append(rem)
    return lines[:max_lines]


def _prepare_editorial_photo(src_img: Path, out_w: int, out_h: int, is_before: bool = False) -> Image.Image:
    im = ImageOps.exif_transpose(Image.open(src_img)).convert("RGB")
    im = ImageOps.fit(im, (out_w, out_h), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
    if is_before:
        # Subtle desaturated cool editorial contrast for BEFORE so AFTER pops dramatically
        im = ImageEnhance.Color(im).enhance(0.76)
        im = ImageEnhance.Brightness(im).enhance(0.92)
    else:
        im = ImageEnhance.Color(im).enhance(1.06)
        im = ImageEnhance.Contrast(im).enhance(1.04)
    return im


def make_split_reveal_overlay(
    out_png: Path,
    cut_index: int,
    total_cuts: int,
    site_label: str,
    room_tag: str,
    headline: str,
    spec_note: str = "",
    brand_badge: str = "우진토탈하우징",
) -> Path:
    """
    Create transparent 1080x1920 Architectural Split-Reveal HUD overlay:
    - Top gradient + segmented gold timeline + site label + official 3-character logo pill
    - Bottom frosted dark-glass architectural spec card inside YouTube Shorts safe zone
    """
    ov = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    # Top subtle dark gradient for timeline readability
    for y in range(250):
        a = int(165 * ((1.0 - y / 250.0) ** 1.6))
        d.line([(0, y), (WIDTH, y)], fill=(10, 11, 14, a))

    # Bottom soft vignette behind HUD card
    for i in range(620):
        a = int(155 * ((i / 620.0) ** 1.5))
        d.line([(0, HEIGHT - 620 + i), (WIDTH, HEIGHT - 620 + i)], fill=(10, 11, 14, a))

    # Segmented top progress bar (y=44..50)
    bar_x0, bar_x1 = 44, WIDTH - 44
    gap = 10
    seg_w = (bar_x1 - bar_x0 - gap * (max(1, total_cuts) - 1)) / max(1, total_cuts)
    for k in range(max(1, total_cuts)):
        sx0 = int(round(bar_x0 + k * (seg_w + gap)))
        sx1 = int(round(sx0 + seg_w))
        if k < cut_index:
            fill = (*GOLD, 235)
        elif k == cut_index:
            fill = (*GOLD_BRIGHT, 255)
        else:
            fill = (255, 255, 255, 72)
        d.rounded_rectangle([sx0, 42, sx1, 49], radius=3, fill=fill)

    # Top-left site tag pill
    f_site = ImageFont.truetype(pick_font(FONT_BOLD_CANDIDATES), 25)
    f_step = ImageFont.truetype(pick_font(FONT_BOLD_CANDIDATES), 24)
    site_txt = site_label.strip() or "WOOJIN INTERIOR"
    sb = d.textbbox((0, 0), site_txt, font=f_site)
    sw, sh = sb[2] - sb[0], sb[3] - sb[1]
    d.rounded_rectangle([44, 76, 44 + sw + 34, 76 + sh + 20], radius=16, fill=(14, 15, 18, 178), outline=(*GOLD, 185), width=1)
    d.text((61, 84), site_txt, font=f_site, fill=(*IVORY, 245))

    # Official 3-character logo top-right
    _paste_official_logo_pill(ov, target_w=260, right_margin=40, top_y=68)

    # Bottom Dark-Glass Architectural Spec HUD Card (safe above YouTube Shorts UI: y=1325..1610)
    cx0, cy0, cx1, cy1 = 46, 1315, WIDTH - 46, 1595
    # Drop shadow
    d.rounded_rectangle([cx0 + 3, cy0 + 8, cx1 + 3, cy1 + 8], radius=24, fill=(0, 0, 0, 95))
    # Frosted dark glass body
    d.rounded_rectangle([cx0, cy0, cx1, cy1], radius=24, fill=(14, 15, 18, 214), outline=(*GOLD, 165), width=2)
    # Left gold accent bar inside card
    d.rounded_rectangle([cx0 + 22, cy0 + 26, cx0 + 29, cy1 - 26], radius=3, fill=(*GOLD, 245))

    # Card header row: STEP 01/07 + ROOM TAG + BRAND PILL
    ix = cx0 + 50
    iy = cy0 + 28
    step_str = f"{cut_index + 1:02d} / {total_cuts:02d}"
    d.text((ix, iy), step_str, font=f_step, fill=(*GOLD_BRIGHT, 255))
    st_w = d.textbbox((0, 0), step_str, font=f_step)[2]

    room_clean = (room_tag or "시공 포인트").strip()
    d.text((ix + st_w + 18, iy), f"·  {room_clean}", font=f_step, fill=(228, 224, 216, 240))

    if brand_badge:
        bb = d.textbbox((0, 0), brand_badge, font=f_step)
        bw, bh = bb[2] - bb[0], bb[3] - bb[1]
        bx1 = cx1 - 28
        bx0 = bx1 - bw - 26
        d.rounded_rectangle([bx0, iy - 5, bx1, iy + bh + 9], radius=12, fill=(42, 36, 24, 236), outline=(*GOLD, 210), width=1)
        d.text((bx0 + 13, iy), brand_badge, font=f_step, fill=(*GOLD_BRIGHT, 255))

    # Divider hairline
    d.line([(ix, iy + 44), (cx1 - 28, iy + 44)], fill=(255, 255, 255, 38), width=1)

    # Main copy (1-2 crisp lines)
    f_main = ImageFont.truetype(pick_font(FONT_BOLD_CANDIDATES), 44)
    max_tw = (cx1 - 30) - ix
    lines = _wrap_korean_lines(d, headline, f_main, max_tw, max_lines=2)
    ty = iy + 62
    for ln in lines:
        d.text((ix, ty), ln, font=f_main, fill=(255, 255, 255, 255))
        ty += 56

    # Bottom spec sub-line
    spec_clean = spec_note.strip() or "부산·경남 직영 시공 · 무료 실측 051-311-0141"
    f_spec = ImageFont.truetype(pick_font(FONT_REGULAR_CANDIDATES), 25)
    while len(spec_clean) > 6 and d.textbbox((0, 0), spec_clean, font=f_spec)[2] > max_tw:
        spec_clean = spec_clean[:-1]
    d.text((ix, cy1 - 52), spec_clean, font=f_spec, fill=(208, 203, 194, 232))

    # Subtle brand signature below card
    f_sig = ImageFont.truetype(pick_font(FONT_REGULAR_CANDIDATES), 22)
    sig = "WOOJIN INTERIOR DESIGN · 051-311-0141"
    sb2 = d.textbbox((0, 0), sig, font=f_sig)
    d.text(((WIDTH - (sb2[2] - sb2[0])) // 2, cy1 + 26), sig, font=f_sig, fill=(240, 236, 228, 175))

    out_png.parent.mkdir(parents=True, exist_ok=True)
    ov.save(out_png, format="PNG")
    return out_png


def render_split_wipe_clip(
    before_img: Path,
    after_img: Path,
    out_mp4: Path,
    duration_sec: float,
    overlay_png: Path,
    fps: int = FPS,
    crf: int = 15,
) -> Path:
    """
    Render a 100% zero-jitter real-time vertical BEFORE -> AFTER split-wipe curtain clip!
    - Stationary razor-sharp architectural photos (ZERO shaking!) while a champagne-gold
      vertical scanner bar sweeps smoothly across from x=12% -> x=96% with cubic ease-in-out,
      revealing AFTER out of BEFORE!
    - Encoded with `-bf 0 -crf 15` (zero B-frame pumping).
    """
    bef = _prepare_editorial_photo(before_img, WIDTH, HEIGHT, is_before=True)
    aft = _prepare_editorial_photo(after_img, WIDTH, HEIGHT, is_before=False)
    ov = Image.open(overlay_png).convert("RGBA")

    bef_arr = np.array(bef, dtype=np.uint8)
    aft_arr = np.array(aft, dtype=np.uint8)
    ov_arr = np.array(ov, dtype=np.float32)
    ov_rgb = ov_arr[:, :, :3]
    ov_a = ov_arr[:, :, 3:4] / 255.0

    # Pre-render BEFORE (right side) and AFTER (left side) floating corner tags matching left->right reveal
    f_tag = ImageFont.truetype(pick_font(FONT_BOLD_CANDIDATES), 30)
    bef_tag_img = bef.copy()
    dt1 = ImageDraw.Draw(bef_tag_img, "RGBA")
    dt1.rounded_rectangle([WIDTH - 220, 218, WIDTH - 46, 272], radius=12, fill=(24, 24, 28, 215), outline=(210, 210, 215, 200), width=2)
    dt1.text((WIDTH - 193, 228), "BEFORE", font=f_tag, fill=(238, 238, 242, 255))
    bef_arr = np.array(bef_tag_img, dtype=np.uint8)

    aft_tag_img = aft.copy()
    dt2 = ImageDraw.Draw(aft_tag_img, "RGBA")
    dt2.rounded_rectangle([46, 218, 210, 272], radius=12, fill=(*GOLD, 242), outline=(255, 248, 230, 235), width=2)
    dt2.text((78, 228), "AFTER", font=f_tag, fill=(18, 18, 20, 255))
    aft_arr = np.array(aft_tag_img, dtype=np.uint8)

    frames = max(1, int(round(duration_sec * fps)))
    wipe_start_f = int(round(frames * 0.16))
    wipe_end_f = int(round(frames * 0.72))

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        get_ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WIDTH}x{HEIGHT}", "-r", str(fps), "-i", "pipe:0",
        "-an",
        "-c:v", "libx264", "-preset", "medium", "-crf", str(crf), "-bf", "0",
        "-x264-params", "aq-mode=2:ipratio=1.1:pbratio=1.0:deblock=-1,-1",
        "-pix_fmt", "yuv420p", "-r", str(fps), "-t", f"{duration_sec:.3f}",
        str(out_mp4),
    ]

    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None and proc.stderr is not None

    try:
        for k in range(frames):
            if k <= wipe_start_f:
                prog = 0.0
            elif k >= wipe_end_f:
                prog = 1.0
            else:
                prog = _ease_in_out_cubic((k - wipe_start_f) / max(1, wipe_end_f - wipe_start_f))

            # Sweep reveal line from right-to-left OR left-to-right (left->right feels natural in Korean!)
            # Left of split_x = AFTER (newly revealed), Right of split_x = BEFORE (being transformed)
            split_x = int(round(WIDTH * (0.04 + 0.96 * prog)))
            frame = bef_arr.copy()
            if split_x > 0:
                frame[:, :split_x, :] = aft_arr[:, :split_x, :]

            # Draw champagne-gold vertical architectural scan bar & subtle glow while sweeping
            if 6 < split_x < WIDTH - 6:
                x_l = max(0, split_x - 3)
                x_r = min(WIDTH, split_x + 4)
                frame[:, x_l:x_r, 0] = GOLD_BRIGHT[0]
                frame[:, x_l:x_r, 1] = GOLD_BRIGHT[1]
                frame[:, x_l:x_r, 2] = GOLD_BRIGHT[2]

            # Alpha composite HUD overlay cleanly
            comp = (frame.astype(np.float32) * (1.0 - ov_a) + ov_rgb * ov_a).clip(0, 255).astype(np.uint8)
            proc.stdin.write(comp.tobytes())
    finally:
        proc.stdin.close()

    stderr_b = proc.stderr.read()
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"[render_split_wipe_clip] FFmpeg failed: {stderr_b.decode('utf-8', errors='replace')}")
    return out_mp4


def render_split_reveal_cut(
    after_img: Path,
    out_mp4: Path,
    duration_sec: float,
    overlay_png: Path,
    before_img: Path | None = None,
    motion: str = "zoom_in",
    fps: int = FPS,
) -> Path:
    """
    Render one cut of Format #7:
    - If `before_img` is provided: real-time champagne-gold BEFORE -> AFTER vertical split wipe!
    - Otherwise: 2x SSAA Bicubic -bf 0 zero-jitter cinema glide (zoom_amount=0.055) with HUD overlay!
    """
    if before_img is not None and before_img.exists() and before_img.resolve() != after_img.resolve():
        return render_split_wipe_clip(before_img, after_img, out_mp4, duration_sec, overlay_png, fps=fps, crf=15)

    return render_subpixel_motion_clip(
        src_img=after_img,
        out_mp4=out_mp4,
        duration_sec=duration_sec,
        motion=motion,
        out_w=WIDTH,
        out_h=HEIGHT,
        zoom_amount=0.055,
        fit_crop=False,
        header_png=overlay_png,
        crf=15,
        fps=fps,
        supersample=2,
    )


def render_split_reveal_cover(
    after_img: Path,
    out_png: Path,
    title_line1: str,
    title_line2: str,
    site_label: str,
    before_img: Path | None = None,
) -> Path:
    """Dramatic 50:50 vertical BEFORE | AFTER champagne-gold architectural cover."""
    aft = _prepare_editorial_photo(after_img, WIDTH, HEIGHT, is_before=False)
    if before_img is not None and before_img.exists() and before_img.resolve() != after_img.resolve():
        bef = _prepare_editorial_photo(before_img, WIDTH, HEIGHT, is_before=True)
        canvas = aft.copy()
        canvas.paste(bef.crop((0, 0, WIDTH // 2, HEIGHT)), (0, 0))
        has_split = True
    else:
        canvas = aft.copy()
        has_split = False

    ov = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    if has_split:
        # Center champagne-gold vertical bar
        mid = WIDTH // 2
        d.rectangle([mid - 4, 0, mid + 4, HEIGHT], fill=(*GOLD_BRIGHT, 255))
        f_ba = ImageFont.truetype(pick_font(FONT_BOLD_CANDIDATES), 34)
        d.rounded_rectangle([48, 250, 232, 310], radius=14, fill=(20, 20, 24, 215), outline=(220, 220, 225, 200), width=2)
        d.text((74, 261), "BEFORE", font=f_ba, fill=(240, 240, 245, 255))
        d.rounded_rectangle([WIDTH - 222, 250, WIDTH - 48, 310], radius=14, fill=(*GOLD, 240), outline=(255, 248, 230, 240), width=2)
        d.text((WIDTH - 190, 261), "AFTER", font=f_ba, fill=(18, 18, 20, 255))

    # Center architectural glass banner
    by0, by1 = 760, 1145
    d.rounded_rectangle([54, by0, WIDTH - 54, by1], radius=26, fill=(14, 15, 18, 218), outline=(*GOLD, 215), width=3)

    f_site = ImageFont.truetype(pick_font(FONT_BOLD_CANDIDATES), 30)
    f_t1 = ImageFont.truetype(pick_font(FONT_BOLD_CANDIDATES), 64)
    f_t2 = ImageFont.truetype(pick_font(FONT_BOLD_CANDIDATES), 66)

    def draw_c(y: int, txt: str, font: ImageFont.FreeTypeFont, col: tuple[int, int, int, int]) -> None:
        bb = d.textbbox((0, 0), txt, font=font)
        d.text(((WIDTH - (bb[2] - bb[0])) // 2, y), txt, font=font, fill=col)

    draw_c(by0 + 42, f"BEFORE  ▶  AFTER  ·  {site_label}", f_site, (*GOLD_BRIGHT, 255))
    draw_c(by0 + 114, title_line1, f_t1, (255, 255, 255, 255))
    draw_c(by0 + 206, title_line2, f_t2, (*GOLD_BRIGHT, 255))
    draw_c(by1 - 56, "WOOJIN INTERIOR DESIGN · 051-311-0141", ImageFont.truetype(pick_font(FONT_REGULAR_CANDIDATES), 25), (218, 214, 206, 230))

    _paste_official_logo_pill(ov, target_w=300, right_margin=46, top_y=72)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    Image.alpha_composite(canvas.convert("RGBA"), ov).convert("RGB").save(out_png, format="PNG")
    return out_png


def synth_architectural_reveal_bgm(out_wav: Path, duration_sec: float, bpm: float = 106.0, sr: int = 48000) -> Path:
    """
    106 BPM Modern Architectural Deep-Lounge BGM:
    Warm velvet Rhodes seventh chords + subtle deep sub-kick + crisp rim pulse.
    """
    def midi_hz(m: int) -> float:
        return 440.0 * (2.0 ** ((m - 69) / 12.0))

    n = int((duration_sec + 1.0) * sr)
    buf_l = np.zeros(n, dtype=np.float32)
    buf_r = np.zeros(n, dtype=np.float32)
    beat = 60.0 / bpm
    bar = beat * 4.0

    # Sophisticated architectural lounge progression: Fmaj7 -> Em7 -> Dm9 -> Cmaj7
    chords = [
        (53, 57, 60, 64, 67),
        (52, 55, 59, 62, 67),
        (50, 53, 57, 60, 64),
        (48, 52, 55, 59, 62),
    ]
    n_bars = int(duration_sec / bar) + 2
    for b in range(n_bars):
        i0 = int(b * bar * sr)
        nlen = min(int(bar * 0.96 * sr), n - i0)
        if nlen <= 0:
            break
        t = np.arange(nlen, dtype=np.float32) / sr
        env = np.exp(-t * 0.95) * (1.0 - np.exp(-t * 38.0))
        sig = np.zeros(nlen, dtype=np.float32)
        for m in chords[b % len(chords)]:
            f = midi_hz(m)
            sig += (np.sin(2.0 * np.pi * f * t) + 0.18 * np.sin(4.0 * np.pi * f * t)) * 0.055
        sig *= env
        buf_l[i0 : i0 + nlen] += sig * 0.54
        buf_r[i0 : i0 + nlen] += sig * 0.46

    # Gentle deep-house pulse on beats 1 & 3 + soft rim click on beats 2 & 4
    n_beats = int(duration_sec / beat) + 2
    for bt in range(n_beats):
        i0 = int(bt * beat * sr)
        if bt % 2 == 0:
            klen = min(int(0.16 * sr), n - i0)
            if klen > 0:
                tk = np.arange(klen, dtype=np.float32) / sr
                freq = 92.0 * np.exp(-tk * 26.0) + 46.0
                kick = np.sin(2.0 * np.pi * np.cumsum(freq) / sr) * np.exp(-tk * 18.0) * 0.22
                buf_l[i0 : i0 + klen] += kick
                buf_r[i0 : i0 + klen] += kick
        else:
            rlen = min(int(0.045 * sr), n - i0)
            if rlen > 0:
                tr = np.arange(rlen, dtype=np.float32) / sr
                rim = np.sin(2.0 * np.pi * 1280.0 * tr) * np.exp(-tr * 85.0) * 0.055
                buf_l[i0 : i0 + rlen] += rim * 0.45
                buf_r[i0 : i0 + rlen] += rim * 0.55

    stereo = np.stack([buf_l, buf_r], axis=-1)
    peak = float(np.max(np.abs(stereo))) or 1.0
    stereo = (stereo / max(1.0, peak) * 0.85 * 32767.0).astype(np.int16)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(stereo.tobytes())
    return out_wav
