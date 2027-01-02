"""
FFmpeg, Pillow, edge-tts, and safe ASCII-staging media utilities
for 2026 High-Retention 9:16 (1080x1920, 30fps) YouTube Shorts production on Windows.

2026 Trend Features:
- Dual-font typography: Gmarket Sans Bold (high-CTR hooks/headers/impact) + Pretendard Bold (clean modern captions)
- Simultaneous 50:50 split-screen contrast opening (3F Yellow vs 2F All-Black real videos!)
- Persistent top hook header + current section tag + animated top gold progress bar
- Clean outline+shadow pop-in subtitles (no heavy black box) with automatic keyword color highlighting
- HDR HLG -> Rec.709 Mobius tonemapping for 10-bit DJI videos
- Jitter-free 1.5x supersampled Ken Burns motion for Google Drive photos
- Crisp SFX mixing (impact / whoosh / pop) + normalized voiceover + soft ambient BGM
"""
from __future__ import annotations

import asyncio
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import edge_tts
import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

WIDTH = 1080
HEIGHT = 1920
FPS = 30

# 2026 High-View Korean Shorts Font Hierarchy (Windows + Linux cross-platform)
_SHORTS_FONTS_DIR = Path(__file__).resolve().parent / "fonts"
_LINUX_BOLD_FONT_FALLBACKS = [
    "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf",
    "/usr/share/fonts/truetype/nanum/NanumBarunGothicBold.ttf",
    "/usr/share/fonts/truetype/nanum/NanumSquareB.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
    str(_SHORTS_FONTS_DIR / "SingleDay-Regular.ttf"),
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]
_LINUX_REGULAR_FONT_FALLBACKS = [
    "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
    "/usr/share/fonts/truetype/nanum/NanumBarunGothic.ttf",
    "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    str(_SHORTS_FONTS_DIR / "SingleDay-Regular.ttf"),
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]

FONT_TREND_HOOK_CANDIDATES = [
    r"C:\Windows\Fonts\GmarketSansTTFBold.ttf",
    r"C:\Windows\Fonts\NotoSansKR-Black.ttf",
    r"C:\Windows\Fonts\Pretendard-Bold.ttf",
    r"C:\Windows\Fonts\malgunbd.ttf",
    *_LINUX_BOLD_FONT_FALLBACKS,
]
FONT_BOLD_CANDIDATES = [
    r"C:\Windows\Fonts\Pretendard-Bold.ttf",
    r"C:\Windows\Fonts\GmarketSansTTFBold.ttf",
    r"C:\Windows\Fonts\NotoSansKR-ExtraBold.ttf",
    r"C:\Windows\Fonts\malgunbd.ttf",
    *_LINUX_BOLD_FONT_FALLBACKS,
]
FONT_REGULAR_CANDIDATES = [
    r"C:\Windows\Fonts\Pretendard-Regular.ttf",
    r"C:\Windows\Fonts\GmarketSansTTFMedium.ttf",
    r"C:\Windows\Fonts\NotoSansKR-Medium.ttf",
    r"C:\Windows\Fonts\malgun.ttf",
    *_LINUX_REGULAR_FONT_FALLBACKS,
]

# Keywords automatically highlighted in vibrant Trend Yellow (#FFE047) inside ASS captions
DEFAULT_HIGHLIGHT_KEYWORDS = [
    "노랑 모자이크", "노랑", "옐로우", "올블랙", "5성급", "반전 욕실", "반전",
    "600각 포세린", "600각", "포세린", "인력 양중", "4개 층",
    "아치형 거울", "라우체", "코인 수전", "코인수전", "하늘색", "아메리칸 스탠다드", "자동 개폐 변기", "자동개폐 변기",
    "45도 졸리컷", "졸리컷", "퍼플렉스", "180도",
    "조적 욕조", "조적욕조", "타일 세면대", "매립 블랙 수전", "매립 수전",
    "3색 LED", "힘펠 휴젠트", "삼각형 맞춤 수납장", "삼각형 맞춤장", "삼각형",
    "우진토탈하우징", "우진 토탈 하우징",
]


def get_ffmpeg_exe() -> str:
    found = shutil.which("ffmpeg")
    if found:
        return found
    return imageio_ffmpeg.get_ffmpeg_exe()


def pick_font(candidates: list[str]) -> str:
    for p in candidates:
        if p and os.path.exists(p):
            return p
    for fb in (*_LINUX_BOLD_FONT_FALLBACKS, *_LINUX_REGULAR_FONT_FALLBACKS, r"C:\Windows\Fonts\malgunbd.ttf"):
        if fb and os.path.exists(fb):
            return fb
    return r"C:\Windows\Fonts\malgunbd.ttf"


def run_ffmpeg(args: list[str], desc: str = "ffmpeg") -> None:
    ff = get_ffmpeg_exe()
    cmd = [ff, "-y", "-hide_banner", "-loglevel", "error", *args]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        raise RuntimeError(f"[{desc}] FFmpeg failed (code {res.returncode}):\n{res.stderr}\nCMD: {' '.join(cmd)}")


def probe_media_info(path: Path) -> dict[str, Any]:
    """Probe duration & HDR flags via ffmpeg -i stderr (works without ffprobe)."""
    ff = get_ffmpeg_exe()
    res = subprocess.run(
        [ff, "-hide_banner", "-i", str(path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    txt = res.stderr
    dur = 0.0
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", txt)
    if m:
        dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    low = txt.lower()
    is_hlg = "arib-std-b67" in low
    is_pq = "smpte2084" in low
    is_hdr = is_hlg or is_pq or ("bt2020" in low) or ("yuv420p10" in low)
    hdr_mode = "hlg" if is_hlg else ("pq" if is_pq else ("bt2020" if is_hdr else "sdr"))
    return {"duration": dur, "is_hdr": is_hdr, "hdr_mode": hdr_mode, "raw": txt}


def stage_file_ascii(src: Path, tmp_dir: Path, alias: str) -> Path:
    """Copy a file from Korean / Google Drive path to an ASCII-only staging directory."""
    if not src.exists():
        raise FileNotFoundError(f"소스 파일을 찾을 수 없습니다: {src}")
    tmp_dir.mkdir(parents=True, exist_ok=True)
    ext = src.suffix.lower() or ".bin"
    dst = tmp_dir / f"{alias}{ext}"
    if not dst.exists() or dst.stat().st_size != src.stat().st_size:
        shutil.copy2(src, dst)
    return dst


async def _tts_async(text: str, out_mp3: Path, voice: str, rate: str, pitch: str) -> None:
    comm = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch)
    await comm.save(str(out_mp3))


def synthesize_tts(
    text: str,
    out_mp3: Path,
    voice: str = "ko-KR-InJoonNeural",
    rate: str = "+20%",
    pitch: str = "+0Hz",
) -> float:
    """Generate Korean TTS mp3 via edge-tts, trim leading/trailing silence, and return exact duration."""
    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    raw_mp3 = out_mp3.with_name(out_mp3.stem + "_raw.mp3")
    asyncio.run(_tts_async(text, raw_mp3, voice, rate, pitch))
    run_ffmpeg(
        [
            "-i", str(raw_mp3),
            "-af", "silenceremove=start_periods=1:start_silence=0.04:start_threshold=-40dB,"
                   "areverse,silenceremove=start_periods=1:start_silence=0.04:start_threshold=-40dB,areverse",
            "-c:a", "libmp3lame",
            "-q:a", "2",
            str(out_mp3),
        ],
        desc=f"trim_tts({out_mp3.name})",
    )
    raw_mp3.unlink(missing_ok=True)
    info = probe_media_info(out_mp3)
    return max(0.9, info["duration"])


def prepare_portrait_photo(src_img: Path, dst_png: Path, target_w: int = 1620, target_h: int = 2880) -> Path:
    """Auto-orient EXIF and prepare a high-res 9:16 frame for smooth Ken Burns."""
    im = ImageOps.exif_transpose(Image.open(src_img)).convert("RGB")
    w, h = im.size
    ratio = w / h

    if ratio <= 1.05:
        out = ImageOps.fit(im, (target_w, target_h), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
    else:
        bg = ImageOps.fit(im, (target_w, target_h), method=Image.Resampling.LANCZOS)
        bg = bg.filter(ImageFilter.GaussianBlur(radius=42))
        dark = Image.new("RGB", (target_w, target_h), (18, 18, 18))
        bg = Image.blend(bg, dark, alpha=0.45)
        fg_w = target_w
        fg_h = int(round(target_w / ratio))
        fg = im.resize((fg_w, fg_h), Image.Resampling.LANCZOS)
        bg.paste(fg, (0, (target_h - fg_h) // 2))
        out = bg

    dst_png.parent.mkdir(parents=True, exist_ok=True)
    out.save(dst_png, format="PNG")
    return dst_png


def make_ai_label_overlay(out_png: Path, label: str = "*AI 연출 예시") -> Path:
    """Create a transparent 1080x1920 PNG with a subtle bottom-right '*AI 연출 예시' caption."""
    canvas = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.truetype(pick_font(FONT_REGULAR_CANDIDATES), 27)
    bbox = draw.textbbox((0, 0), label, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pad_x, pad_y = 16, 8
    x2 = WIDTH - 44
    y2 = HEIGHT - 225
    x1 = x2 - tw - pad_x * 2
    y1 = y2 - th - pad_y * 2
    draw.rectangle([x1, y1, x2, y2], fill=(18, 18, 18, 150))
    draw.text((x1 + pad_x, y1 + pad_y - 2), label, font=font, fill=(242, 242, 242, 235))
    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png, format="PNG")
    return out_png


def _paste_character_sticker(canvas: Image.Image, char_png: Path, max_h: int = 305) -> None:
    """
    Composite a transparent reaction character sticker cleanly in the Shorts golden safe zone
    (bottom-left above the subtitle band: x=24, bottom y=1415) with a soft drop shadow.
    """
    if not char_png or not char_png.exists():
        return
    ch = Image.open(char_png).convert("RGBA")
    # Tight trim transparent margins so sizing is consistent
    bbox = ch.getbbox()
    if bbox:
        ch = ch.crop(bbox)
    w, h = ch.size
    scale = max_h / max(1, h)
    nw, nh = int(round(w * scale)), int(round(h * scale))
    if nw > 290:
        scale2 = 290 / nw
        nw, nh = int(round(nw * scale2)), int(round(nh * scale2))
    ch = ch.resize((nw, nh), Image.Resampling.LANCZOS)

    # Subtle soft drop shadow for clean separation from tiles
    alpha = ch.split()[3]
    shadow = Image.new("RGBA", (nw + 24, nh + 24), (0, 0, 0, 0))
    sh_alpha = alpha.point(lambda a: int(a * 0.45))
    sh_fill = Image.new("RGBA", (nw, nh), (0, 0, 0, 255))
    sh_fill.putalpha(sh_alpha)
    shadow.paste(sh_fill, (12, 16))
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=8))

    x = 26
    y = 1418 - nh
    canvas.alpha_composite(shadow, (x - 12, y - 10))
    canvas.alpha_composite(ch, (x, y))


def make_trend_header_overlay(
    out_png: Path,
    header_eyebrow: str,
    header_title: str,
    section_badge: str,
    split_labels: tuple[str, str] | None = None,
    character_png: Path | None = None,
) -> Path:
    """
    2026 High-View Korean Interior Shorts Persistent Top Header + Section Tag:
    - Smooth dark top gradient fade for legibility without harsh boxing
    - Gmarket Sans Bold persistent hook title (viewer grasps topic in 0.3s!)
    - Crisp minimalist section tag right underneath
    - Optional split-screen center divider & floor badges for 0~2.5s contrast opening
    """
    canvas = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)

    # Smooth top vignette gradient (y=0..330)
    grad_h = 340
    for y in range(grad_h):
        alpha = int(185 * ((1.0 - y / grad_h) ** 1.45))
        draw.line([(0, y), (WIDTH, y)], fill=(14, 14, 14, alpha))

    # Subtle bottom shadow gradient for clean outline subtitle contrast (y=1420..1920)
    b_start = 1380
    b_h = HEIGHT - b_start
    for i in range(b_h):
        alpha = int(150 * ((i / b_h) ** 1.6))
        draw.line([(0, b_start + i), (WIDTH, b_start + i)], fill=(12, 12, 12, alpha))

    f_eye = ImageFont.truetype(pick_font(FONT_BOLD_CANDIDATES), 30)
    f_title = ImageFont.truetype(pick_font(FONT_TREND_HOOK_CANDIDATES), 56)
    f_badge = ImageFont.truetype(pick_font(FONT_BOLD_CANDIDATES), 30)

    def draw_centered_text(y: int, text: str, font: ImageFont.FreeTypeFont, fill, stroke_fill=(0, 0, 0, 235), sw=4):
        bbox = draw.textbbox((0, 0), text, font=font, stroke_width=sw)
        tw = bbox[2] - bbox[0]
        draw.text(((WIDTH - tw) // 2, y), text, font=font, fill=fill, stroke_width=sw, stroke_fill=stroke_fill)

    # Eyebrow location tag
    if header_eyebrow:
        draw_centered_text(98, header_eyebrow, f_eye, (255, 224, 92, 250), (0, 0, 0, 220), sw=3)

    # Bold persistent hook title (Gmarket Sans Bold)
    if header_title:
        if "VS" in header_title.upper():
            parts = re.split(r"(\s*VS\s*)", header_title, maxsplit=1, flags=re.IGNORECASE)
            # Measure combined width for crisp centered 2-color rendering
            seg_specs = [
                (parts[0], (255, 230, 105, 255)),
                (parts[1] if len(parts) > 1 else "", (255, 255, 255, 230)),
                (parts[2] if len(parts) > 2 else "", (255, 255, 255, 255)),
            ]
            total_w = sum(draw.textbbox((0, 0), s, font=f_title, stroke_width=5)[2] for s, _ in seg_specs)
            cx = (WIDTH - total_w) // 2
            for s, col in seg_specs:
                draw.text((cx, 146), s, font=f_title, fill=col, stroke_width=5, stroke_fill=(0, 0, 0, 245))
                cx += draw.textbbox((0, 0), s, font=f_title, stroke_width=5)[2]
        else:
            draw_centered_text(146, header_title, f_title, (255, 255, 255, 255), (0, 0, 0, 245), sw=5)

    # Crisp centered minimalist section tag directly below header
    if section_badge:
        bbox = draw.textbbox((0, 0), section_badge, font=f_badge)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        pad_x, pad_y = 24, 10
        x1 = (WIDTH - tw) // 2 - pad_x
        y1 = 232
        x2 = x1 + tw + pad_x * 2
        y2 = y1 + th + pad_y * 2
        draw.rectangle([x1, y1, x2, y2], fill=(20, 20, 20, 185), outline=(255, 224, 92, 220), width=2)
        draw.text((x1 + pad_x, y1 + pad_y - 2), section_badge, font=f_badge, fill=(255, 255, 255, 252))

    # Optional split-screen divider & top/bottom floor tags for 0~2.5s contrast opening
    if split_labels:
        top_lbl, bot_lbl = split_labels
        mid_y = HEIGHT // 2
        draw.rectangle([0, mid_y - 4, WIDTH, mid_y + 4], fill=(255, 224, 71, 255))
        f_sp = ImageFont.truetype(pick_font(FONT_TREND_HOOK_CANDIDATES), 40)

        # Top badge (left, above seam)
        tb = draw.textbbox((0, 0), top_lbl, font=f_sp)
        draw.rectangle([48, mid_y - 84, 48 + (tb[2] - tb[0]) + 40, mid_y - 18], fill=(255, 224, 71, 242))
        draw.text((68, mid_y - 72), top_lbl, font=f_sp, fill=(20, 20, 20, 255))

        # Bottom badge (left, below seam)
        bb = draw.textbbox((0, 0), bot_lbl, font=f_sp)
        draw.rectangle([48, mid_y + 20, 48 + (bb[2] - bb[0]) + 40, mid_y + 86], fill=(20, 20, 20, 232), outline=(255, 224, 71, 240), width=2)
        draw.text((68, mid_y + 32), bot_lbl, font=f_sp, fill=(255, 224, 71, 255))

    if character_png is not None:
        _paste_character_sticker(canvas, character_png)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png, format="PNG")
    return out_png


def _hdr_filter_chain(is_hdr: bool, hdr_mode: str = "hlg") -> list[str]:
    if is_hdr:
        if hdr_mode == "pq":
            return [
                "zscale=t=linear:npl=100,format=gbrpf32le,"
                "zscale=p=bt709,tonemap=mobius:desat=0,"
                "zscale=t=bt709:m=bt709:r=tv,format=yuv420p",
                "eq=contrast=1.06:saturation=1.08",
            ]
        # iPhone/Galaxy HLG (arib-std-b67): direct bt2020->bt709 gamut map + balanced architectural exposure
        # (avoids zscale linear npl=100 10x highlight blowout!)
        return [
            "zscale=p=bt709:m=bt709:r=tv,format=yuv420p",
            "eq=brightness=-0.025:contrast=1.09:gamma=0.91:saturation=1.08",
        ]
    return ["format=yuv420p"]


def render_split_video_clip(
    top_video: Path,
    bot_video: Path,
    out_mp4: Path,
    top_start: float,
    bot_start: float,
    duration_sec: float,
    header_png: Path,
    speed: float = 1.2,
) -> Path:
    """
    2026 High-Retention Split-Screen Opening:
    Plays 3F bright yellow bathroom on TOP half (1080x960) and 2F all-black hotel bathroom
    on BOTTOM half (1080x960) simultaneously so scroll-stopping contrast hits at 0.00s!
    """
    info_t = probe_media_info(top_video)
    info_b = probe_media_info(bot_video)
    half_h = HEIGHT // 2
    needed = duration_sec * speed + 0.5

    t_chain = _hdr_filter_chain(info_t["is_hdr"], info_t.get("hdr_mode", "hlg")) + [
        f"setpts=PTS/{speed:.4f}",
        f"fps={FPS}",
        f"scale={WIDTH}:{half_h}:force_original_aspect_ratio=increase,crop={WIDTH}:{half_h},setsar=1",
        f"trim=duration={duration_sec:.3f},setpts=PTS-STARTPTS",
    ]
    b_chain = _hdr_filter_chain(info_b["is_hdr"], info_b.get("hdr_mode", "hlg")) + [
        f"setpts=PTS/{speed:.4f}",
        f"fps={FPS}",
        f"scale={WIDTH}:{half_h}:force_original_aspect_ratio=increase,crop={WIDTH}:{half_h},setsar=1",
        f"trim=duration={duration_sec:.3f},setpts=PTS-STARTPTS",
    ]

    fc = (
        f"[0:v]{','.join(t_chain)}[vt];"
        f"[1:v]{','.join(b_chain)}[vb];"
        f"[vt][vb]vstack=inputs=2[vs];"
        f"[vs][2:v]overlay=0:0:eof_action=repeat[vout]"
    )
    args = [
        "-ss", f"{top_start:.3f}", "-t", f"{needed:.3f}", "-i", str(top_video),
        "-ss", f"{bot_start:.3f}", "-t", f"{needed:.3f}", "-i", str(bot_video),
        "-i", str(header_png),
        "-filter_complex", fc,
        "-map", "[vout]",
        "-an",
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "15",
        "-bf", "0",
        "-x264-params", "aq-mode=2:ipratio=1.1:pbratio=1.0:deblock=-1,-1",
        "-pix_fmt", "yuv420p",
        "-r", str(FPS),
        "-t", f"{duration_sec:.3f}",
        str(out_mp4),
    ]
    run_ffmpeg(args, desc=f"render_split_video({out_mp4.name})")
    return out_mp4


def render_video_clip(
    src_video: Path,
    out_mp4: Path,
    start_sec: float,
    duration_sec: float,
    header_png: Path | None = None,
    ai_overlay_png: Path | None = None,
    speed: float = 1.0,
) -> Path:
    """Extract & normalize a real video clip to 1080x1920@30fps SDR Rec.709."""
    info = probe_media_info(src_video)
    src_dur = max(0.5, info["duration"])
    needed_src = duration_sec * speed
    safe_start = min(start_sec, max(0.0, src_dur - needed_src - 0.1))

    filters = _hdr_filter_chain(info["is_hdr"], info.get("hdr_mode", "hlg"))
    if abs(speed - 1.0) > 0.01:
        filters.append(f"setpts=PTS/{speed:.4f}")
    filters.append(f"fps={FPS}")
    filters.append(f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,crop={WIDTH}:{HEIGHT},setsar=1")
    filters.append(f"trim=duration={duration_sec:.3f},setpts=PTS-STARTPTS")

    inputs = ["-ss", f"{safe_start:.3f}", "-t", f"{needed_src + 0.5:.3f}", "-i", str(src_video)]
    fc_parts = [f"[0:v]{','.join(filters)}[v0]"]
    cur = "v0"
    in_idx = 1

    if header_png is not None:
        inputs += ["-i", str(header_png)]
        fc_parts.append(f"[{cur}][{in_idx}:v]overlay=0:0:eof_action=repeat[v{in_idx}]")
        cur = f"v{in_idx}"
        in_idx += 1

    if ai_overlay_png is not None:
        inputs += ["-i", str(ai_overlay_png)]
        fc_parts.append(f"[{cur}][{in_idx}:v]overlay=0:0:eof_action=repeat[v{in_idx}]")
        cur = f"v{in_idx}"
        in_idx += 1

    args = [
        *inputs,
        "-filter_complex", ";".join(fc_parts),
        "-map", f"[{cur}]",
        "-an",
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "15",
        "-bf", "0",
        "-x264-params", "aq-mode=2:ipratio=1.1:pbratio=1.0:deblock=-1,-1",
        "-pix_fmt", "yuv420p",
        "-r", str(FPS),
        "-t", f"{duration_sec:.3f}",
        str(out_mp4),
    ]
    run_ffmpeg(args, desc=f"render_video_clip({out_mp4.name})")
    return out_mp4


def _prepare_subpixel_canvas(
    src_img: Path,
    out_w: int,
    out_h: int,
    fit_crop: bool = False,
    oversample: float = 1.60,
    anti_alias_radius: float = 0.35,
) -> Image.Image:
    """
    Prepare a high-resolution optical anti-aliased RGB PIL canvas (1.60x output)
    for zero-shimmer, zero-jitter 2x SSAA bicubic resampling.
    """
    tw = max(out_w, int(round(out_w * oversample)))
    th = max(out_h, int(round(out_h * oversample)))
    im = ImageOps.exif_transpose(Image.open(src_img)).convert("RGB")
    w, h = im.size
    ratio = w / max(1, h)
    target_ratio = tw / max(1, th)

    if fit_crop or ratio <= target_ratio * 1.65:
        out = ImageOps.fit(im, (tw, th), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
    else:
        bg = ImageOps.fit(im, (tw, th), method=Image.Resampling.LANCZOS)
        bg = bg.filter(ImageFilter.GaussianBlur(radius=42))
        dark = Image.new("RGB", (tw, th), (18, 18, 18))
        bg = Image.blend(bg, dark, alpha=0.45)
        fg_w = tw
        fg_h = int(round(tw / ratio))
        fg = im.resize((fg_w, fg_h), Image.Resampling.LANCZOS)
        bg.paste(fg, (0, (th - fg_h) // 2))
        out = bg

    # Subtle optical low-pass pre-filter prevents 1px architectural line moire/shimmer
    if anti_alias_radius > 0.0:
        out = out.filter(ImageFilter.GaussianBlur(radius=anti_alias_radius))
    return out


def render_subpixel_motion_clip(
    src_img: Path,
    out_mp4: Path,
    duration_sec: float,
    motion: str = "zoom_in",
    out_w: int = WIDTH,
    out_h: int = HEIGHT,
    zoom_amount: float = 0.065,
    fit_crop: bool = False,
    pad_to: tuple[int, int] | None = None,
    pad_y: int = 0,
    extra_vf: str = "",
    header_png: Path | None = None,
    ai_overlay_png: Path | None = None,
    crf: int = 15,
    fps: int = FPS,
    supersample: int = 2,
    preloaded_im: Image.Image | None = None,
) -> Path:
    """
    Cinema-smooth 2x SSAA Bicubic subpixel Ken Burns / pan clip generator
    (ZERO integer-pixel zoompan jitter AND ZERO bilinear edge-shimmer aliasing!).
    - Uses exact align_corners=False pixel-center grid at 2x resolution -> 16-tap Bicubic
      CUDA grid_sample -> exact 2x2 area integration (avg_pool2d) down to output resolution.
    - CPU fallback also performs 2x SSAA Bicubic AFFINE -> BOX area downsample.
    """
    src_im = preloaded_im if preloaded_im is not None else _prepare_subpixel_canvas(
        src_img, out_w=out_w, out_h=out_h, fit_crop=fit_crop, oversample=1.60, anti_alias_radius=0.35
    )
    src_w, src_h = src_im.size
    use_fps = max(24, int(fps))
    ss = max(1, min(2, int(supersample)))
    frames = max(1, int(round(duration_sec * use_fps)))

    v_chain = ["setsar=1"]
    if extra_vf:
        v_chain.append(extra_vf)
    if pad_to is not None:
        pw, ph = pad_to
        v_chain.append(f"pad={pw}:{ph}:0:{pad_y}:black")
    v_chain.append("format=yuv420p")

    inputs = [
        "-f", "rawvideo",
        "-pix_fmt", "rgb24",
        "-s", f"{out_w}x{out_h}",
        "-r", str(use_fps),
        "-i", "pipe:0",
    ]
    fc_parts = [f"[0:v]{','.join(v_chain)}[v0]"]
    cur = "v0"
    in_idx = 1

    if header_png is not None:
        inputs += ["-i", str(header_png)]
        fc_parts.append(f"[{cur}][{in_idx}:v]overlay=0:0:eof_action=repeat[v{in_idx}]")
        cur = f"v{in_idx}"
        in_idx += 1

    if ai_overlay_png is not None:
        inputs += ["-i", str(ai_overlay_png)]
        fc_parts.append(f"[{cur}][{in_idx}:v]overlay=0:0:eof_action=repeat[v{in_idx}]")
        cur = f"v{in_idx}"
        in_idx += 1

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        get_ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error",
        *inputs,
        "-filter_complex", ";".join(fc_parts),
        "-map", f"[{cur}]",
        "-an",
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", str(crf),
        "-bf", "0",
        "-x264-params", "aq-mode=2:ipratio=1.1:pbratio=1.0:deblock=-1,-1",
        "-pix_fmt", "yuv420p",
        "-r", str(use_fps),
        "-t", f"{duration_sec:.3f}",
        str(out_mp4),
    ]

    use_cuda = False
    torch_mod = None
    f_mod = None
    np_mod = None
    try:
        import numpy as np_mod  # type: ignore
        import torch as torch_mod  # type: ignore
        import torch.nn.functional as f_mod  # type: ignore

        use_cuda = bool(torch_mod.cuda.is_available())
    except Exception:
        use_cuda = False

    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None and proc.stderr is not None

    try:
        if use_cuda and torch_mod is not None and f_mod is not None and np_mod is not None:
            arr = np_mod.array(src_im, copy=True)
            ten = torch_mod.from_numpy(arr).permute(2, 0, 1).unsqueeze(0).float().cuda() / 255.0
            ss_h, ss_w = out_h * ss, out_w * ss
            # Exact align_corners=False pixel-center coordinates in [-1, 1]
            ys = (torch_mod.arange(ss_h, device="cuda", dtype=torch_mod.float32) + 0.5) * (2.0 / ss_h) - 1.0
            xs = (torch_mod.arange(ss_w, device="cuda", dtype=torch_mod.float32) + 0.5) * (2.0 / ss_w) - 1.0
            gy, gx = torch_mod.meshgrid(ys, xs, indexing="ij")
            with torch_mod.no_grad():
                for k in range(frames):
                    t = k / max(1, frames - 1) if frames > 1 else 0.0
                    z, px, py = _motion_params(motion, t, zoom_amount)
                    slack = max(0.0, 1.0 - 1.0 / z)
                    dx = px * slack
                    dy = py * slack
                    grid = torch_mod.stack([gx / z + dx, gy / z + dy], dim=-1).unsqueeze(0)
                    sampled = f_mod.grid_sample(ten, grid, mode="bicubic", padding_mode="border", align_corners=False)
                    if ss > 1:
                        sampled = f_mod.avg_pool2d(sampled, kernel_size=ss, stride=ss)
                    frame_bytes = (
                        sampled[0].clamp(0.0, 1.0).mul(255.0).round().byte()
                        .permute(1, 2, 0).contiguous().cpu().numpy().tobytes()
                    )
                    proc.stdin.write(frame_bytes)
            del ten, ys, xs, gy, gx
            torch_mod.cuda.empty_cache()
        else:
            ss_w, ss_h = out_w * ss, out_h * ss
            for k in range(frames):
                t = k / max(1, frames - 1) if frames > 1 else 0.0
                z, px, py = _motion_params(motion, t, zoom_amount)
                sx = (src_w / float(ss_w)) / z
                sy = (src_h / float(ss_h)) / z
                slack_x = max(0.0, src_w * (1.0 - 1.0 / z) * 0.5)
                slack_y = max(0.0, src_h * (1.0 - 1.0 / z) * 0.5)
                cx = src_w * 0.5 + px * slack_x
                cy = src_h * 0.5 + py * slack_y
                tx = cx - (ss_w * 0.5) * sx
                ty = cy - (ss_h * 0.5) * sy
                frame = src_im.transform(
                    (ss_w, ss_h),
                    Image.Transform.AFFINE,
                    (sx, 0.0, tx, 0.0, sy, ty),
                    resample=Image.Resampling.BICUBIC,
                )
                if ss > 1:
                    frame = frame.resize((out_w, out_h), Image.Resampling.BOX)
                proc.stdin.write(frame.tobytes())
    finally:
        proc.stdin.close()

    stderr_bytes = proc.stderr.read()
    ret = proc.wait()
    if ret != 0:
        err_txt = stderr_bytes.decode("utf-8", errors="replace")
        raise RuntimeError(f"[render_subpixel_motion({out_mp4.name})] FFmpeg failed (code {ret}):\n{err_txt}")
    return out_mp4


def verify_zero_jitter(mp4_path: Path, max_osc_limit: float = 0.08) -> dict[str, Any]:
    """
    Mathematical post-render anti-jitter gate:
    Measures per-cut 90th-percentile frame-to-frame oscillation (p90 |diff[t+1] - diff[t]|)
    on motion cuts so zoompan jumps (p90 ~1.5-4.4) and B-frame pulsing (p90 ~0.12-0.58) can NEVER ship,
    while deliberate single-event wipe curtains are handled cleanly without false positives.
    """
    import numpy as np

    ff = get_ffmpeg_exe()
    cmd = [
        ff, "-v", "error", "-i", str(mp4_path),
        "-vf", "crop=540:540:270:690,scale=270:270",
        "-f", "rawvideo", "-pix_fmt", "gray", "-",
    ]
    raw = subprocess.check_output(cmd)
    frames = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 270, 270).astype(np.float32)
    if len(frames) < 10:
        return {"ok": True, "cuts": [], "max_osc": 0.0, "threshold_osc": max_osc_limit}
    diffs = np.array([float(np.mean(np.abs(frames[i + 1] - frames[i]))) for i in range(len(frames) - 1)])
    cuts = [0] + [i + 1 for i, d in enumerate(diffs) if d > 12.0] + [len(frames)]
    cut_stats: list[dict[str, float]] = []
    for ci in range(len(cuts) - 1):
        s, e = cuts[ci] + 4, cuts[ci + 1] - 4
        if e <= s + 6:
            continue
        seg = diffs[s:e]
        mean_d = float(np.mean(seg))
        if mean_d < 0.03:
            cut_stats.append({"cut": ci + 1, "mean_diff": round(mean_d, 4), "p90_osc": 0.0, "max_osc": 0.0})
            continue
        osc = np.abs(np.diff(seg))
        # Deliberate split-wipe curtain: stationary before/after (>35% zero-diff frames) + single smooth wipe sweep
        zero_ratio = float(np.mean(seg < 0.05))
        if zero_ratio >= 0.35:
            cut_stats.append({"cut": ci + 1, "mean_diff": round(mean_d, 4), "p90_osc": 0.0, "max_osc": 0.0, "wipe_cut": 1})
            continue
        p90_osc = float(np.percentile(osc, 90))
        max_osc = float(np.max(osc))
        cut_stats.append({
            "cut": ci + 1,
            "mean_diff": round(mean_d, 4),
            "p90_osc": round(p90_osc, 4),
            "max_osc": round(max_osc, 4),
        })
    worst_p90 = max((c["p90_osc"] for c in cut_stats), default=0.0)
    return {
        "ok": worst_p90 <= max_osc_limit,
        "max_osc": round(worst_p90, 4),
        "threshold_osc": max_osc_limit,
        "cuts": cut_stats,
    }


def _motion_params(motion: str, t: float, zoom_amount: float) -> tuple[float, float, float]:
    """Return continuous (zoom, pan_x_norm[-1..1], pan_y_norm[-1..1]) for progress t in [0, 1]."""
    za = max(0.01, float(zoom_amount))
    if motion == "static":
        return 1.0, 0.0, 0.0
    if motion == "zoom_in":
        return 1.0 + za * t, 0.0, 0.0
    if motion == "zoom_out":
        return (1.0 + za) - za * t, 0.0, 0.0
    if motion == "pan_right":
        return 1.0 + za, -1.0 + 2.0 * t, 0.0
    if motion == "pan_left":
        return 1.0 + za, 1.0 - 2.0 * t, 0.0
    if motion == "pan_up":
        return 1.0 + za, 0.0, 1.0 - 2.0 * t
    return 1.0 + za, 0.0, -1.0 + 2.0 * t


def render_ken_burns_clip(
    src_img: Path,
    out_mp4: Path,
    duration_sec: float,
    motion: str = "zoom_in",
    work_dir: Path | None = None,
    header_png: Path | None = None,
    ai_overlay_png: Path | None = None,
    zoom_amount: float = 0.065,
    fps: int = FPS,
) -> Path:
    """Render a butter-smooth 9:16 Ken Burns clip using 2x SSAA Bicubic subpixel resampling."""
    return render_subpixel_motion_clip(
        src_img=src_img,
        out_mp4=out_mp4,
        duration_sec=duration_sec,
        motion=motion,
        out_w=WIDTH,
        out_h=HEIGHT,
        zoom_amount=zoom_amount,
        fit_crop=False,
        header_png=header_png,
        ai_overlay_png=ai_overlay_png,
        crf=15,
        fps=fps,
    )


def render_brand_outro(
    out_mp4: Path,
    work_dir: Path,
    duration_sec: float = 2.8,
    brand_title: str = "우진토탈하우징",
    brand_sub: str = "우진인테리어디자인",
    line1: str = "1층 건자재 도소매 · 2층 인테리어 상담 쇼룸",
    line2: str = "부산 사상구 강변대로 570",
    phone: str = "051-311-0141",
    logo_png: Path | None = None,
) -> Path:
    """
    Minimalist warm-ivory architectural studio outro card featuring the official
    WOOJIN INTERIOR DESIGN illustration logo (matches brand_assets/logo.png & AGENTS.md palette).
    """
    card_png = work_dir / "brand_outro_card.png"
    use_logo = logo_png is not None and logo_png.exists()

    if use_logo:
        # Ultra-clean minimalist warm-ivory architectural studio closing card (#F8F7F4)
        # Every element strictly constrained inside the inner hairline frame with generous breathing room!
        img = Image.new("RGB", (WIDTH, HEIGHT), (248, 247, 244))
        draw = ImageDraw.Draw(img)
        margin_x = 88
        frame_top = 240
        frame_bot = HEIGHT - 280
        draw.rectangle([margin_x, frame_top, WIDTH - margin_x, frame_bot], outline=(218, 214, 206), width=2)

        # Cleanly strip white background from official logo so artwork blends natively onto #F8F7F4
        logo = Image.open(logo_png).convert("RGBA")
        pix = logo.load()
        lw0, lh0 = logo.size
        for yy in range(lh0):
            for xx in range(lw0):
                r, g, b, a = pix[xx, yy]
                if r > 238 and g > 238 and b > 238:
                    pix[xx, yy] = (r, g, b, 0)
        lb = logo.getbbox()
        if lb:
            logo = logo.crop(lb)

        # Well-proportioned logo size (580px wide, plenty of margin inside 904px frame!)
        target_lw = 580
        target_lh = int(round(logo.height * (target_lw / max(1, logo.width))))
        logo = logo.resize((target_lw, target_lh), Image.Resampling.LANCZOS)

        img_rgba = img.convert("RGBA")
        logo_y = 510
        img_rgba.alpha_composite(logo, ((WIDTH - target_lw) // 2, logo_y))
        img = img_rgba.convert("RGB")
        draw = ImageDraw.Draw(img)

        max_text_w = WIDTH - margin_x * 2 - 96  # Guaranteed inner margin >= 48px on each side

        def fit_font(font_candidates: list[str], start_size: int, text: str) -> ImageFont.FreeTypeFont:
            fp = pick_font(font_candidates)
            sz = start_size
            while sz > 18:
                f = ImageFont.truetype(fp, sz)
                bb = draw.textbbox((0, 0), text, font=f)
                if (bb[2] - bb[0]) <= max_text_w:
                    return f
                sz -= 2
            return ImageFont.truetype(fp, 18)

        def draw_c(y: int, text: str, font: ImageFont.FreeTypeFont, fill: tuple[int, int, int]) -> None:
            bbox = draw.textbbox((0, 0), text, font=font)
            draw.text(((WIDTH - (bbox[2] - bbox[0])) // 2, y), text, font=font, fill=fill)

        f_eye = ImageFont.truetype(pick_font(FONT_REGULAR_CANDIDATES), 23)
        draw_c(375, "BUSAN · GYEONGNAM INTERIOR STUDIO", f_eye, (145, 140, 132))
        draw.line([(WIDTH // 2 - 70, 422), (WIDTH // 2 + 70, 422)], fill=(205, 200, 192), width=2)

        y_cur = logo_y + target_lh + 64
        draw.line([(WIDTH // 2 - 90, y_cur), (WIDTH // 2 + 90, y_cur)], fill=(200, 196, 188), width=2)

        # Refined 2-line Korean studio name in Pretendard (sleek, balanced, never clunky!)
        f_name = fit_font(FONT_BOLD_CANDIDATES, 46, brand_title)
        f_sub = fit_font(FONT_REGULAR_CANDIDATES, 27, brand_sub)
        f_info = fit_font(FONT_REGULAR_CANDIDATES, 29, line1)
        f_phone = fit_font(FONT_BOLD_CANDIDATES, 40, phone)
        f_cta = fit_font(FONT_REGULAR_CANDIDATES, 26, "저장해 두고 욕실 리모델링할 때 꺼내 보세요")

        draw_c(y_cur + 36, brand_title, f_name, (24, 24, 24))
        draw_c(y_cur + 100, brand_sub, f_sub, (116, 112, 106))

        draw_c(y_cur + 178, line1, f_info, (68, 66, 62))
        draw_c(y_cur + 224, line2, f_info, (108, 104, 98))

        # Sleek minimal charcoal contact bar
        box_w, box_h = 430, 82
        bx1 = (WIDTH - box_w) // 2
        by1 = y_cur + 300
        draw.rectangle([bx1, by1, bx1 + box_w, by1 + box_h], fill=(24, 24, 24))
        bb_p = draw.textbbox((0, 0), phone, font=f_phone)
        pw, ph = bb_p[2] - bb_p[0], bb_p[3] - bb_p[1]
        draw.text(((WIDTH - pw) // 2, by1 + (box_h - ph) // 2 - 4), phone, font=f_phone, fill=(248, 247, 244))

        draw_c(by1 + box_h + 44, "저장해 두고 욕실 리모델링할 때 꺼내 보세요", f_cta, (118, 113, 106))
    else:
        img = Image.new("RGB", (WIDTH, HEIGHT), (24, 24, 24))
        draw = ImageDraw.Draw(img)
        margin = 76
        draw.rectangle([margin, margin + 120, WIDTH - margin, HEIGHT - margin - 160], outline=(82, 80, 76), width=2)
        f_eyebrow = ImageFont.truetype(pick_font(FONT_REGULAR_CANDIDATES), 30)
        f_title = ImageFont.truetype(pick_font(FONT_TREND_HOOK_CANDIDATES), 78)
        f_sub = ImageFont.truetype(pick_font(FONT_REGULAR_CANDIDATES), 38)
        f_info = ImageFont.truetype(pick_font(FONT_REGULAR_CANDIDATES), 36)
        f_phone = ImageFont.truetype(pick_font(FONT_TREND_HOOK_CANDIDATES), 62)
        f_cta = ImageFont.truetype(pick_font(FONT_BOLD_CANDIDATES), 34)

        def draw_centered(y: int, text: str, font: ImageFont.FreeTypeFont, fill: tuple[int, int, int]) -> None:
            bbox = draw.textbbox((0, 0), text, font=font)
            draw.text(((WIDTH - (bbox[2] - bbox[0])) // 2, y), text, font=font, fill=fill)

        draw_centered(545, "ARCHITECTURAL INTERIOR STUDIO", f_eyebrow, (255, 224, 92))
        draw_centered(625, brand_title, f_title, (248, 247, 244))
        draw_centered(735, f"({brand_sub})", f_sub, (214, 210, 202))
        draw.line([(WIDTH // 2 - 180, 845), (WIDTH // 2 + 180, 845)], fill=(255, 224, 92), width=2)
        draw_centered(915, line1, f_info, (242, 240, 235))
        draw_centered(990, line2, f_info, (206, 202, 194))
        box_w, box_h = 640, 126
        bx1 = (WIDTH - box_w) // 2
        by1 = 1115
        draw.rectangle([bx1, by1, bx1 + box_w, by1 + box_h], fill=(248, 247, 244))
        draw_centered(by1 + 28, phone, f_phone, (24, 24, 24))
        draw_centered(1310, "저장해 두고 욕실 리모델링할 때 꺼내 보세요", f_cta, (255, 224, 92))

    img.save(card_png, format="PNG")

    args = [
        "-loop", "1",
        "-t", f"{duration_sec:.3f}",
        "-i", str(card_png),
        "-vf", f"fps={FPS},format=yuv420p,fade=t=in:st=0:d=0.30,fade=t=out:st={max(0.1, duration_sec - 0.30):.3f}:d=0.30",
        "-an",
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "15",
        "-bf", "0",
        "-x264-params", "aq-mode=2:ipratio=1.1:pbratio=1.0:deblock=-1,-1",
        "-pix_fmt", "yuv420p",
        "-r", str(FPS),
        str(out_mp4),
    ]
    run_ffmpeg(args, desc="render_brand_outro")
    return out_mp4


def render_thumbnail(
    bg_image: Path,
    out_png: Path,
    top_text: str,
    main_text: str,
    sub_text: str,
    is_ai_bg: bool = True,
    mascot_png: Path | None = None,
) -> Path:
    """2026 High-CTR Gmarket Sans Bold YouTube Shorts Thumbnail."""
    base = ImageOps.fit(
        ImageOps.exif_transpose(Image.open(bg_image)).convert("RGB"),
        (WIDTH, HEIGHT),
        method=Image.Resampling.LANCZOS,
    ).convert("RGBA")

    overlay = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)
    odraw.rectangle([0, 0, WIDTH, 265], fill=(15, 15, 15, 125))
    band_y1, band_y2 = 785, 1145
    odraw.rectangle([0, band_y1, WIDTH, band_y2], fill=(16, 16, 16, 228))
    odraw.line([(0, band_y1), (WIDTH, band_y1)], fill=(255, 224, 71, 255), width=7)
    odraw.line([(0, band_y2), (WIDTH, band_y2)], fill=(255, 224, 71, 255), width=7)

    comp = Image.alpha_composite(base, overlay)
    draw = ImageDraw.Draw(comp)

    f_top = ImageFont.truetype(pick_font(FONT_TREND_HOOK_CANDIDATES), 76)
    f_main = ImageFont.truetype(pick_font(FONT_TREND_HOOK_CANDIDATES), 86)
    f_sub = ImageFont.truetype(pick_font(FONT_BOLD_CANDIDATES), 42)
    f_tag = ImageFont.truetype(pick_font(FONT_TREND_HOOK_CANDIDATES), 36)
    f_ai = ImageFont.truetype(pick_font(FONT_REGULAR_CANDIDATES), 26)

    def draw_centered_stroke(y: int, text: str, font: ImageFont.FreeTypeFont, fill: tuple, stroke_fill=(0, 0, 0), sw=6):
        bbox = draw.textbbox((0, 0), text, font=font, stroke_width=sw)
        tw = bbox[2] - bbox[0]
        draw.text(((WIDTH - tw) // 2, y), text, font=font, fill=fill, stroke_width=sw, stroke_fill=stroke_fill)

    draw_centered_stroke(102, top_text, f_top, (255, 255, 255, 255), (0, 0, 0, 255), sw=8)

    draw.rectangle([52, 290, 395, 362], fill=(255, 224, 71, 245))
    draw.text((78, 307), "3F 옐로우 감성", font=f_tag, fill=(20, 20, 20, 255))

    draw.rectangle([52, 1185, 425, 1257], fill=(20, 20, 20, 235), outline=(255, 224, 71, 240), width=2)
    draw.text((78, 1202), "2F 올블랙 호텔", font=f_tag, fill=(255, 224, 71, 255))

    if "vs" in main_text.lower():
        parts = re.split(r"\s*[vV][sS]\s*", main_text, maxsplit=1)
        draw_centered_stroke(826, parts[0].strip(), f_main, (255, 224, 71, 255), (0, 0, 0, 255), sw=6)
        draw_centered_stroke(936, f"VS  {parts[1].strip()}", f_main, (255, 255, 255, 255), (0, 0, 0, 255), sw=6)
    else:
        draw_centered_stroke(870, main_text, f_main, (255, 224, 71, 255), (0, 0, 0, 255), sw=6)

    draw_centered_stroke(1062, sub_text, f_sub, (232, 230, 224, 255), (0, 0, 0, 255), sw=3)

    draw.rectangle([0, HEIGHT - 150, WIDTH, HEIGHT], fill=(18, 18, 18, 210))
    draw_centered_stroke(HEIGHT - 116, "우진토탈하우징 · 부산 기장 정관파스텔라", f_tag, (245, 243, 238, 255), (0, 0, 0, 255), sw=2)

    if mascot_png is not None and mascot_png.exists():
        m_im = Image.open(mascot_png).convert("RGBA")
        mb = m_im.getbbox()
        if mb:
            m_im = m_im.crop(mb)
        mh = 410
        mw = int(round(m_im.width * (mh / max(1, m_im.height))))
        m_im = m_im.resize((mw, mh), Image.Resampling.LANCZOS)
        comp.alpha_composite(m_im, (WIDTH - mw - 22, HEIGHT - 150 - mh + 12))

    if is_ai_bg:
        ai_txt = "*AI 연출 예시"
        bbox = draw.textbbox((0, 0), ai_txt, font=f_ai)
        tw = bbox[2] - bbox[0]
        draw.text((WIDTH - tw - 36, HEIGHT - 46), ai_txt, font=f_ai, fill=(205, 205, 205, 230))

    out_png.parent.mkdir(parents=True, exist_ok=True)
    comp.convert("RGB").save(out_png, format="PNG")
    return out_png


def _fmt_srt_time(sec: float) -> str:
    ms = int(round(max(0.0, sec) * 1000))
    h, rem = divmod(ms, 3600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _fmt_ass_time(sec: float) -> str:
    cs = int(round(max(0.0, sec) * 100))
    h, rem = divmod(cs, 360_000)
    m, rem = divmod(rem, 6_000)
    s, cs = divmod(rem, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _apply_keyword_highlights(text: str, keywords: list[str]) -> str:
    """Wrap high-impact interior keywords with Trend Yellow ASS inline color override."""
    # Sort longest first so "600각 포세린" matches before "포세린"
    ordered = sorted(set(keywords), key=len, reverse=True)
    if not ordered:
        return text
    pattern = re.compile("(" + "|".join(re.escape(k) for k in ordered) + ")")
    return pattern.sub(r"{\\c&H0047E0FF&}\1{\\c&H00FFFFFF&}", text)


def write_subtitles(
    entries: list[dict[str, Any]],
    srt_path: Path,
    ass_path: Path,
    highlight_keywords: list[str] | None = None,
) -> None:
    """
    Write 2026 High-Retention Trend Subtitles:
    - Rapid-fire phrase chunking: if a scene has 2 lines, display Line 1 then Line 2
      sequentially (1.1~1.8s per burst!) with subtle 85ms pop-in scale animation!
    - Clean bold outline + drop shadow (BorderStyle=1, zero bulky black box!)
    - Dual-font: Gmarket Sans TTF Bold for Hooks & high-impact keywords, Pretendard Bold for Body
    - Automatic Trend Yellow keyword color highlights!
    """
    kws = highlight_keywords or DEFAULT_HIGHLIGHT_KEYWORDS

    # Expand 2-line entries into crisp sequential rhythmic bursts when duration >= 2.2s
    expanded: list[dict[str, Any]] = []
    for e in entries:
        lines = [l.strip() for l in e["lines"] if l.strip()]
        if not lines:
            continue
        st, en = float(e["start"]), float(e["end"])
        dur = max(0.4, en - st)
        if len(lines) >= 2 and dur >= 2.1:
            weights = [max(4, len(l)) for l in lines]
            tot_w = sum(weights)
            cur = st
            for i, line in enumerate(lines):
                seg_d = dur * (weights[i] / tot_w)
                seg_en = en if i == len(lines) - 1 else round(cur + seg_d, 3)
                expanded.append(
                    {
                        "start": cur,
                        "end": max(cur + 0.35, seg_en),
                        "text": line,
                        "is_hook": bool(e.get("is_hook")),
                    }
                )
                cur = seg_en
        else:
            expanded.append(
                {
                    "start": st,
                    "end": en,
                    "text": r"\N".join(lines),
                    "is_hook": bool(e.get("is_hook")),
                }
            )

    # SRT
    srt_lines = []
    for idx, e in enumerate(expanded, 1):
        srt_lines.append(str(idx))
        srt_lines.append(f"{_fmt_srt_time(e['start'])} --> {_fmt_srt_time(e['end'])}")
        srt_lines.append(e["text"].replace(r"\N", "\n"))
        srt_lines.append("")
    srt_path.write_text("\n".join(srt_lines), encoding="utf-8")

    # ASS: Clean crisp outline + soft shadow (2026 Korean Interior Shorts gold standard!)
    hook_font = "Gmarket Sans TTF" if os.path.exists(r"C:\Windows\Fonts\GmarketSansTTFBold.ttf") else "Pretendard"
    body_font = "Gmarket Sans TTF" if os.path.exists(r"C:\Windows\Fonts\GmarketSansTTFBold.ttf") else "Pretendard"

    ass_header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {WIDTH}
PlayResY: {HEIGHT}
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Body,{body_font},68,&H00FFFFFF,&H0047E0FF,&H00121212,&H90000000,-1,0,0,0,100,100,1,0,1,7,3,2,64,64,395,1
Style: Hook,{hook_font},76,&H0047E0FF,&H00FFFFFF,&H00101010,&H99000000,-1,0,0,0,100,100,1,0,1,8,4,2,60,60,395,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev_lines = []
    for e in expanded:
        is_hook = e["is_hook"]
        style = "Hook" if is_hook else "Body"
        txt = e["text"]
        if not is_hook:
            txt = _apply_keyword_highlights(txt, kws)
        # Subtle 85ms snappy pop-in animation
        pop = r"{\fscx108\fscy108\t(0,85,\fscx100\fscy100)}"
        ev_lines.append(
            f"Dialogue: 0,{_fmt_ass_time(e['start'])},{_fmt_ass_time(e['end'])},{style},,0,0,0,,{pop}{txt}"
        )
    ass_path.write_text(ass_header + "\n".join(ev_lines) + "\n", encoding="utf-8")


def concat_video_clips(clip_paths: list[Path], out_mp4: Path, work_dir: Path) -> Path:
    list_file = work_dir / "concat_list.txt"
    lines = [f"file '{p.as_posix()}'" for p in clip_paths]
    list_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    run_ffmpeg(["-f", "concat", "-safe", "0", "-i", str(list_file), "-c", "copy", str(out_mp4)], desc="concat_video_clips")
    return out_mp4


def build_synced_voice_track(
    audio_segments: list[tuple[Path, float, float]],
    total_duration: float,
    out_wav: Path,
    sfx_events: list[tuple[Path, float, float]] | None = None,
) -> Path:
    """
    Place each scene's narration clip at its exact timestamp, normalize voice to -14 LUFS,
    and optionally layer crisp transition SFX (whoosh / pop / impact) on top!
    """
    inputs: list[str] = ["-f", "lavfi", "-t", f"{total_duration:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
    fc_parts: list[str] = []
    vo_labels = ["[0:a]"]
    idx = 1

    for mp3, start_sec, _dur in audio_segments:
        inputs += ["-i", str(mp3)]
        delay_ms = int(round(start_sec * 1000))
        fc_parts.append(
            f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,"
            f"adelay={delay_ms}|{delay_ms}[a{idx}]"
        )
        vo_labels.append(f"[a{idx}]")
        idx += 1

    fc_parts.append(
        f"{''.join(vo_labels)}amix=inputs={len(vo_labels)}:duration=first:normalize=0,"
        f"loudnorm=I=-14:TP=-1.5:LRA=10[vonorm]"
    )

    if sfx_events:
        mix_all = ["[vonorm]"]
        for sfx_p, ts, vol in sfx_events:
            inputs += ["-i", str(sfx_p)]
            d_ms = int(round(max(0.0, ts) * 1000))
            fc_parts.append(
                f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,"
                f"volume={vol:.3f},adelay={d_ms}|{d_ms}[s{idx}]"
            )
            mix_all.append(f"[s{idx}]")
            idx += 1
        fc_parts.append(
            f"{''.join(mix_all)}amix=inputs={len(mix_all)}:duration=first:normalize=0,"
            f"alimiter=limit=0.96[aout]"
        )
    else:
        fc_parts.append("[vonorm]acopy[aout]")

    args = [
        *inputs,
        "-filter_complex", ";".join(fc_parts),
        "-map", "[aout]",
        "-c:a", "pcm_s16le",
        "-ar", "48000",
        "-ac", "2",
        str(out_wav),
    ]
    run_ffmpeg(args, desc="build_synced_voice_track")
    return out_wav


def finalize_shorts_video(
    concat_video: Path,
    voice_wav: Path,
    bgm_wav: Path,
    ass_path: Path,
    out_mp4: Path,
    total_duration: float,
    bgm_volume: float = 0.13,
) -> Path:
    """
    Burn ASS pop-in subtitles + animated top gold progress bar onto video,
    and mix normalized voice/SFX + soft ambient BGM.
    """
    ass_escaped = ass_path.as_posix().replace(":", r"\:")
    # Animated 8px top retention progress bar (fills smoothly 0 -> 1080px over total_duration)
    bar_bg = f"drawbox=x=0:y=0:w={WIDTH}:h=8:color=black@0.45:t=fill"
    bar_fg = f"drawbox=x=0:y=0:w='min({WIDTH}, {WIDTH}*t/{total_duration:.3f})':h=8:color=0xFFE047@0.95:t=fill"

    fc = (
        f"[0:v]ass='{ass_escaped}',{bar_bg},{bar_fg}[vsub];"
        f"[1:a]aresample=48000,volume=1.0[vo];"
        f"[2:a]aresample=48000,aloop=loop=-1:size=2e+09,atrim=0:{total_duration:.3f},"
        f"volume={bgm_volume:.3f},afade=t=in:st=0:d=1.0,afade=t=out:st={max(0.5, total_duration - 1.8):.3f}:d=1.8[bgm];"
        f"[vo][bgm]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[aout]"
    )
    args = [
        "-i", str(concat_video),
        "-i", str(voice_wav),
        "-i", str(bgm_wav),
        "-filter_complex", fc,
        "-map", "[vsub]",
        "-map", "[aout]",
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "15",
        "-bf", "0",
        "-x264-params", "aq-mode=2:ipratio=1.1:pbratio=1.0:deblock=-1,-1",
        "-pix_fmt", "yuv420p",
        "-r", str(FPS),
        "-c:a", "aac",
        "-b:a", "192k",
        "-ar", "48000",
        "-ac", "2",
        "-movflags", "+faststart",
        "-t", f"{total_duration:.3f}",
        str(out_mp4),
    ]
    run_ffmpeg(args, desc="finalize_shorts_video")
    return out_mp4


def render_subpixel_smooth_cut(
    src_image: Path,
    out_mp4: Path,
    dur_sec: float,
    *,
    width: int = WIDTH,
    height: int = HEIGHT,
    fps: int = FPS,
    zoom_start: float = 1.0,
    zoom_end: float = 1.07,
    pan_x_start: float = 0.0,
    pan_x_end: float = 0.03,
    pan_y_start: float = 0.0,
    pan_y_end: float = 0.0,
    overlay_png: Path | None = None,
) -> Path:
    """
    Zero-jitter (0.000px shake) floating-point bicubic affine motion renderer.
    Permanently replaces FFmpeg `zoompan` (which rounds x/y to integer pixels and shakes vertical/tile lines).
    """
    src = Image.open(src_image).convert("RGB")
    base = ImageOps.fit(src, (int(width * 1.35), int(height * 1.35)), method=Image.Resampling.LANCZOS)
    bw, bh = base.size
    ov = Image.open(overlay_png).convert("RGBA").resize((width, height), Image.Resampling.LANCZOS) if overlay_png else None

    n_frames = max(2, int(round(dur_sec * fps)))
    ff = get_ffmpeg_exe()
    cmd = [
        ff, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{width}x{height}", "-pix_fmt", "rgb24", "-r", str(fps),
        "-i", "-",
        "-c:v", "libx264", "-profile:v", "high", "-level", "4.1",
        "-preset", "medium", "-crf", "17",
        "-pix_fmt", "yuv420p", "-r", str(fps),
        "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-an", str(out_mp4),
    ]
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    try:
        for i in range(n_frames):
            t = i / float(max(1, n_frames - 1))
            # Smooth cubic ease-in-out
            u = t * t * (3.0 - 2.0 * t)
            z = zoom_start + (zoom_end - zoom_start) * u
            px = pan_x_start + (pan_x_end - pan_x_start) * u
            py = pan_y_start + (pan_y_end - pan_y_start) * u
            # Map output pixel (x, y) -> floating-point source coordinate
            scale = (bw / float(width)) / z
            cx = bw * (0.5 + px)
            cy = bh * (0.5 + py)
            ox = cx - (width * 0.5) * scale
            oy = cy - (height * 0.5) * scale
            frame = base.transform(
                (width, height),
                Image.Transform.AFFINE,
                (scale, 0.0, ox, 0.0, scale, oy),
                resample=Image.Resampling.BICUBIC,
            )
            if ov is not None:
                frame = Image.alpha_composite(frame.convert("RGBA"), ov).convert("RGB")
            proc.stdin.write(frame.tobytes())
    finally:
        proc.stdin.close()
        rc = proc.wait()
        if rc != 0:
            raise RuntimeError(f"render_subpixel_smooth_cut ffmpeg failed (rc={rc})")
    return out_mp4
