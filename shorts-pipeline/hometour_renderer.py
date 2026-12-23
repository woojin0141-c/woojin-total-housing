r"""
우진토탈하우징 무자막 하이엔드 랜선홈투어 전용 렌더러 (v2 럭셔리 에디션)
- 기존 승인 포맷(`ep01_v2_6번_고화질_비포애프터루프` + `5번 무자막 하이엔드 홈투어`) 로고·타이포 배치 1:1 반영:
  * 우측 상단 공식 3캐릭터 `WOOJIN INTERIOR DESIGN` 화이트 라운드 로고 배지 (소프트 섀도우)
  * 상단 중앙 초미니멀 연락처 (`시공문의 051-311-0141`)
  * 오프닝 씬: 에디토리얼 얇은 타이틀 (`ULSAN UMIRIN · 34PY` / `HOME TOUR` / `by Woojin Design`, 아웃라인 없이 은은한 그림자만)
  * 공간별 씬: 중앙 상단 미니멀 트래킹 영문 챕터 (`LIVING ROOM`, `WOOD HOME BAR`, `DRESSING ROOM`, `THE ROOM · KIDS` 등)
  * 하단 중앙 미니멀 영문 브랜드 크레딧 (`WOOJIN INTERIOR DESIGN · 051-311-0141`)
- 고급 톤앤매너:
  * HLG HDR -> SDR 정밀 노출 보정 + 시네마틱 웜 에디토리얼 그레이딩 + 상하 은은한 시네마 비네팅
  * 여유롭고 우아한 3.3~3.6초 컷 + 부드러운 1.22~1.30x 글라이딩 + 0.55초 시네마틱 크로스페이드 (~25초)
  * 깊은 호텔 라운지 로파이 재즈 피아노 + 웜 스트링 패드 BGM (+ 무음원판 동시 출력)
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import struct
import tempfile
import wave
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFont, ImageOps

from media_utils import (
    FPS,
    HEIGHT,
    WIDTH,
    _hdr_filter_chain,
    pick_font,
    prepare_portrait_photo,
    probe_media_info,
    run_ffmpeg,
    stage_file_ascii,
)

HERE = Path(__file__).resolve().parent
FONTS_DIR = HERE / "fonts"
BRAND_LOGO = HERE / "brand_assets" / "logo.png"

FONT_TITLE_CANDIDATES = [
    r"C:\Windows\Fonts\Pretendard-Regular.ttf",
    r"C:\Windows\Fonts\Pretendard-Bold.ttf",
    r"C:\Windows\Fonts\malgun.ttf",
]
FONT_SCRIPT_CANDIDATES = [
    str(FONTS_DIR / "SingleDay-Regular.ttf"),
    str(FONTS_DIR / "GamjaFlower-Regular.ttf"),
    r"C:\Windows\Fonts\Pretendard-Regular.ttf",
]


def _midi_hz(m: int) -> float:
    return 440.0 * (2.0 ** ((m - 69) / 12.0))


def synth_luxury_hotel_bgm(out_wav: Path, duration_sec: float, sr: int = 48000) -> Path:
    """Deep luxury hotel lobby Rhodes piano + lush warm cello/pad undertone (78 BPM)."""
    bar = (60.0 / 78.0) * 4.0  # ~3.08s per bar (matches unhurried luxury home tour!)
    n_samples = int((duration_sec + 1.8) * sr)
    buf_l = [0.0] * n_samples
    buf_r = [0.0] * n_samples

    # Sophisticated architectural jazz-lounge progression: Fmaj9 -> Em11 -> Dm9 -> Cmaj9
    chords = [
        [53, 57, 60, 64, 67],
        [52, 55, 59, 62, 66],
        [50, 53, 57, 60, 64],
        [48, 52, 55, 59, 62],
    ]
    basses = [41, 40, 38, 36]
    bell_notes = [76, 79, 81, 79, 74, 76, 79, 76]

    total_bars = int(duration_sec / bar) + 2
    for b in range(total_bars):
        i0 = int(b * bar * sr)
        ch = chords[b % len(chords)]
        bass_m = basses[b % len(basses)]
        nlen = int(bar * 1.04 * sr)

        # Warm Rhodes + silky low pad
        for k in range(nlen):
            pos = i0 + k
            if pos >= n_samples:
                break
            t = k / sr
            env_rh = math.exp(-t * 0.55) * (1.0 - math.exp(-t * 28.0))
            env_pad = math.sin(min(math.pi, math.pi * t / bar)) * 0.65
            trem = 1.0 + 0.05 * math.sin(2.0 * math.pi * 2.6 * t)

            rh = 0.0
            for m in ch:
                f = _midi_hz(m)
                rh += math.sin(2.0 * math.pi * f * t) + 0.14 * math.sin(2.0 * math.pi * f * 2.0 * t) * math.exp(-t * 3.5)
            rh *= 0.082 * env_rh * trem

            bf = _midi_hz(bass_m)
            pad = (0.11 * math.sin(2.0 * math.pi * bf * t) + 0.045 * math.sin(2.0 * math.pi * bf * 2.0 * t)) * env_pad

            buf_l[pos] += rh * 0.54 + pad * 0.50
            buf_r[pos] += rh * 0.46 + pad * 0.50

        # Sparse delicate upper piano sparkle (2 gentle notes per bar)
        for sub in (0, 2):
            si = i0 + int(sub * (bar / 4.0) * sr)
            f = _midi_hz(bell_notes[(b * 2 + sub // 2) % len(bell_notes)])
            clen = int(1.1 * sr)
            pan = 0.60 if sub == 0 else 0.40
            for k in range(clen):
                pos = si + k
                if pos >= n_samples:
                    break
                t = k / sr
                env = math.exp(-t * 3.0) * (1.0 - math.exp(-t * 150.0))
                v = 0.075 * env * math.sin(2.0 * math.pi * f * t)
                buf_l[pos] += v * pan
                buf_r[pos] += v * (1.0 - pan)

    fade_in = int(0.8 * sr)
    fade_out = int(2.0 * sr)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for i in range(n_samples):
            g = 1.0
            if i < fade_in:
                g = i / max(1, fade_in)
            elif i > n_samples - fade_out:
                g = max(0.0, (n_samples - i) / max(1, fade_out))
            sl = max(-0.95, min(0.95, buf_l[i] * g))
            sr_v = max(-0.95, min(0.95, buf_r[i] * g))
            frames += struct.pack("<hh", int(sl * 32767), int(sr_v * 32767))
        wf.writeframes(frames)
    return out_wav


def paste_official_logo_badge(canvas: Image.Image, lw: int = 296, x_right: int = 38, y_top: int = 72) -> None:
    """Paste official 3-character Woojin Interior Design white pill logo badge (exact ep01_v2 format!)."""
    if not BRAND_LOGO.exists():
        return
    draw = ImageDraw.Draw(canvas)
    raw_l = Image.open(BRAND_LOGO).convert("RGBA")
    diff = ImageChops.difference(raw_l.convert("RGB"), Image.new("RGB", raw_l.size, (255, 255, 255)))
    bb_l = diff.getbbox()
    if bb_l:
        raw_l = raw_l.crop(bb_l)
    lh = max(24, int(round(raw_l.height * (lw / max(1, raw_l.width)))))
    raw_l = raw_l.resize((lw, lh), Image.Resampling.LANCZOS)
    pw, ph = lw + 34, lh + 26
    bx, by = WIDTH - pw - x_right, y_top
    draw.rounded_rectangle([bx + 2, by + 5, bx + pw + 2, by + ph + 5], radius=24, fill=(0, 0, 0, 68))
    draw.rounded_rectangle([bx, by, bx + pw, by + ph], radius=24, fill=(255, 255, 255, 240), outline=(228, 224, 218, 240), width=2)
    canvas.paste(raw_l, (bx + 17, by + 13), raw_l)


def _draw_soft_shadow_centered(
    draw: ImageDraw.ImageDraw,
    y: int,
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: tuple[int, int, int, int],
    shadow_alpha: int = 115,
    shadow_offset: int = 2,
) -> None:
    """Clean editorial typography — NO chunky cartoon outline, only whisper-soft luxury drop shadow!"""
    bb = draw.textbbox((0, 0), text, font=font)
    tw = bb[2] - bb[0]
    x = (WIDTH - tw) // 2
    draw.text((x + shadow_offset, y + shadow_offset), text, font=font, fill=(0, 0, 0, shadow_alpha))
    draw.text((x, y), text, font=font, fill=fill)


def _draw_tracked_centered(
    draw: ImageDraw.ImageDraw,
    y: int,
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: tuple[int, int, int, int],
    tracking: int = 5,
    shadow_alpha: int = 110,
) -> None:
    """Refined wide letter-spaced architectural typography."""
    widths = [draw.textbbox((0, 0), ch, font=font)[2] - draw.textbbox((0, 0), ch, font=font)[0] for ch in text]
    total_w = sum(widths) + tracking * max(0, len(text) - 1)
    cx = (WIDTH - total_w) // 2
    for ch, w in zip(text, widths):
        draw.text((cx + 2, y + 2), ch, font=font, fill=(0, 0, 0, shadow_alpha))
        draw.text((cx, y), ch, font=font, fill=fill)
        cx += w + tracking


def _draw_cinema_vignette(canvas: Image.Image) -> Image.Image:
    """Subtle architectural top & bottom translucent gradient (alpha-composited, 100% full-bleed!)."""
    vig = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(vig)
    for i in range(240):
        a = int(95 * ((1.0 - i / 240.0) ** 1.8))
        draw.line([(0, i), (WIDTH, i)], fill=(12, 11, 10, a))
    b_start = HEIGHT - 280
    for i in range(280):
        a = int(115 * ((i / 280.0) ** 1.7))
        draw.line([(0, b_start + i), (WIDTH, b_start + i)], fill=(12, 11, 10, a))
    return Image.alpha_composite(canvas, vig)


def make_hometour_overlay(
    out_png: Path,
    is_opening: bool = False,
    chapter_label: str = "",
    contact_text: str = "시공문의 051-311-0141",
    subtitle_place: str = "ULSAN UMIRIN · 34PY",
) -> Path:
    """Luxury editorial overlay matching approved Woojin studio format (3-char badge + refined thin typography)."""
    canvas = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    canvas = _draw_cinema_vignette(canvas)
    draw = ImageDraw.Draw(canvas)

    # 1) Official top-right 3-character Woojin Interior Design logo pill
    paste_official_logo_badge(canvas, lw=290, x_right=38, y_top=72)

    # 2) Subtle top-left minimal contact line (balanced opposite the top-right logo badge!)
    f_top = ImageFont.truetype(pick_font(FONT_TITLE_CANDIDATES), 25)
    draw.text((54, 112), contact_text, font=f_top, fill=(0, 0, 0, 100))
    draw.text((52, 110), contact_text, font=f_top, fill=(255, 255, 255, 195))

    # 3) Opening editorial title OR minimal tracked chapter label
    if is_opening:
        # Delicate center atmospheric soft band behind opening title for magazine legibility
        band = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
        bd = ImageDraw.Draw(band)
        for i in range(440):
            dist = abs(i - 220) / 220.0
            a = int(68 * (1.0 - dist * dist))
            bd.line([(0, 690 + i), (WIDTH, 690 + i)], fill=(14, 13, 12, a))
        canvas = Image.alpha_composite(canvas, band)
        draw = ImageDraw.Draw(canvas)

        f_eye = ImageFont.truetype(pick_font(FONT_TITLE_CANDIDATES), 26)
        f_main = ImageFont.truetype(pick_font(FONT_TITLE_CANDIDATES), 86)
        f_sub = ImageFont.truetype(pick_font(FONT_SCRIPT_CANDIDATES), 60)

        _draw_tracked_centered(draw, 760, subtitle_place, f_eye, (248, 245, 238, 225), tracking=6, shadow_alpha=95)
        _draw_tracked_centered(draw, 818, "HOME TOUR", f_main, (255, 255, 255, 248), tracking=9, shadow_alpha=120)
        draw.line([(WIDTH // 2 - 75, 932), (WIDTH // 2 + 75, 932)], fill=(255, 255, 255, 185), width=2)
        _draw_soft_shadow_centered(draw, 956, "by Woojin Design", f_sub, (252, 249, 243, 238), shadow_alpha=105)
    elif chapter_label:
        # Ultra-refined minimal tracked uppercase chapter cue (like BEFORE/AFTER in ep01_v2)
        f_ch = ImageFont.truetype(pick_font(FONT_TITLE_CANDIDATES), 32)
        _draw_tracked_centered(draw, 485, chapter_label, f_ch, (255, 255, 255, 222), tracking=7, shadow_alpha=115)

    # 4) Bottom centered minimal architectural credit (exact ep01_v2 footer placement)
    f_bot = ImageFont.truetype(pick_font(FONT_TITLE_CANDIDATES), 23)
    _draw_tracked_centered(draw, 1765, "WOOJIN INTERIOR DESIGN  ·  051-311-0141", f_bot, (255, 255, 255, 195), tracking=3, shadow_alpha=110)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png, format="PNG")
    return out_png


def render_hometour_cover(bg_photo: Path, out_png: Path, place_label: str = "ULSAN UMIRIN · 34PY") -> Path:
    """Luxury editorial cover matching the video's exact logo badge & refined typography."""
    base = ImageOps.fit(
        ImageOps.exif_transpose(Image.open(bg_photo)).convert("RGB"),
        (WIDTH, HEIGHT),
        method=Image.Resampling.LANCZOS,
    )
    base = ImageEnhance.Brightness(base).enhance(0.93)
    base = ImageEnhance.Contrast(base).enhance(1.08)
    base = ImageEnhance.Color(base).enhance(1.04).convert("RGBA")

    scrim = Image.new("RGBA", (WIDTH, HEIGHT), (12, 11, 10, 48))
    comp = Image.alpha_composite(base, scrim)
    comp = _draw_cinema_vignette(comp)
    paste_official_logo_badge(comp, lw=290, x_right=38, y_top=72)
    draw = ImageDraw.Draw(comp)

    f_top = ImageFont.truetype(pick_font(FONT_TITLE_CANDIDATES), 25)
    draw.text((54, 112), "시공문의 051-311-0141", font=f_top, fill=(0, 0, 0, 105))
    draw.text((52, 110), "시공문의 051-311-0141", font=f_top, fill=(255, 255, 255, 200))

    f_eye = ImageFont.truetype(pick_font(FONT_TITLE_CANDIDATES), 28)
    f_main = ImageFont.truetype(pick_font(FONT_TITLE_CANDIDATES), 92)
    f_sub = ImageFont.truetype(pick_font(FONT_SCRIPT_CANDIDATES), 64)
    f_bot = ImageFont.truetype(pick_font(FONT_TITLE_CANDIDATES), 23)

    _draw_tracked_centered(draw, 755, place_label, f_eye, (248, 245, 238, 232), tracking=6, shadow_alpha=100)
    _draw_tracked_centered(draw, 815, "HOME TOUR", f_main, (255, 255, 255, 250), tracking=10, shadow_alpha=125)
    draw.line([(WIDTH // 2 - 85, 938), (WIDTH // 2 + 85, 938)], fill=(255, 255, 255, 195), width=2)
    _draw_soft_shadow_centered(draw, 962, "by Woojin Design", f_sub, (252, 249, 243, 242), shadow_alpha=110)
    _draw_tracked_centered(draw, 1765, "WOOJIN INTERIOR DESIGN  ·  051-311-0141", f_bot, (255, 255, 255, 200), tracking=3, shadow_alpha=110)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    comp.convert("RGB").save(out_png, format="PNG")
    return out_png


def render_clean_clip(
    sc: dict[str, Any],
    video_dir: Path,
    photo_dir: Path,
    stage_dir: Path,
    out_mp4: Path,
    ovl_png: Path,
) -> float:
    """Render a luxury editorial color-corrected silky clip."""
    dur = float(sc["duration"])
    sid = sc["id"]
    if sc["type"] == "video":
        staged = stage_file_ascii(video_dir / sc["file"], stage_dir, f"htv_{sid}")
        info = probe_media_info(staged)
        src_dur = info["duration"]
        start_t = float(sc.get("start", 0.0))
        spd = float(sc.get("speed", 1.25))
        avail = max(0.8, src_dur - start_t - 0.1)
        if avail < dur * spd:
            start_t = 0.0
            avail = max(0.8, src_dur - 0.1)
            if avail < dur * spd:
                spd = max(0.95, avail / max(0.5, dur))

        needed = dur * spd + 0.4
        v_chain = _hdr_filter_chain(info["is_hdr"], info.get("hdr_mode", "hlg")) + [
            "eq=brightness=-0.01:contrast=1.03:saturation=0.98",
            f"setpts=PTS/{spd:.4f}",
            f"fps={FPS}",
            f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,crop={WIDTH}:{HEIGHT},setsar=1",
            f"trim=duration={dur:.3f},setpts=PTS-STARTPTS",
        ]
        fc = f"[0:v]{','.join(v_chain)}[vb];[vb][1:v]overlay=0:0:eof_action=repeat[vout]"
        run_ffmpeg([
            "-ss", f"{start_t:.3f}", "-t", f"{needed:.3f}", "-i", str(staged),
            "-i", str(ovl_png),
            "-filter_complex", fc,
            "-map", "[vout]", "-an",
            "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-r", str(FPS),
            "-t", f"{dur:.3f}",
            str(out_mp4),
        ], desc=f"ht_video({sid})")
    else:
        staged = stage_file_ascii(photo_dir / sc["file"], stage_dir, f"hti_{sid}")
        prep = stage_dir / f"hti_{sid}_prep.png"
        prepare_portrait_photo(staged, prep)
        frames = max(1, int(round(dur * FPS)))
        motion = sc.get("motion", "zoom_in")
        if motion == "zoom_in":
            z_expr = f"1+0.075*(on/{frames})"
            x_expr, y_expr = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
        elif motion == "zoom_out":
            z_expr = f"1.075-0.075*(on/{frames})"
            x_expr, y_expr = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
        else:
            z_expr = "1.08"
            x_expr = f"(iw-iw/zoom)*(0.25+0.50*(on/{frames}))"
            y_expr = "ih/2-(ih/zoom/2)"
        zp = f"zoompan=z='{z_expr}':x='{x_expr}':y='{y_expr}':d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS},setsar=1,eq=brightness=-0.025:contrast=1.08:saturation=1.02,format=yuv420p"
        fc = f"[0:v]{zp}[vb];[vb][1:v]overlay=0:0:eof_action=repeat[vout]"
        run_ffmpeg([
            "-i", str(prep),
            "-i", str(ovl_png),
            "-filter_complex", fc,
            "-map", "[vout]", "-an",
            "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-r", str(FPS),
            "-t", f"{dur:.3f}",
            str(out_mp4),
        ], desc=f"ht_photo({sid})")
    return dur


def xfade_concat(clips: list[tuple[Path, float]], out_mp4: Path, fade_sec: float = 0.55) -> float:
    """Buttery smooth cinematic xfade crossfade chain."""
    inputs: list[str] = []
    for p, _ in clips:
        inputs += ["-i", str(p)]
    fc = []
    cur_label = "[0:v]"
    cur_dur = clips[0][1]
    for i in range(1, len(clips)):
        offset = max(0.1, cur_dur - fade_sec)
        nxt = f"[v{i}]" if i < len(clips) - 1 else "[vout]"
        fc.append(f"{cur_label}[{i}:v]xfade=transition=fade:duration={fade_sec:.3f}:offset={offset:.3f}{nxt}")
        cur_label = nxt
        cur_dur = offset + clips[i][1]
    run_ffmpeg([
        *inputs,
        "-filter_complex", ";".join(fc),
        "-map", "[vout]", "-an",
        "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-r", str(FPS),
        str(out_mp4),
    ], desc="xfade_concat")
    return round(cur_dur, 3)


def run_hometour(config_path: Path, output_stem: str = "luxury_hometour_무자막") -> None:
    project = json.loads(config_path.read_text(encoding="utf-8"))
    video_dir = Path(project["video_dir"])
    photo_dir = Path(project["photo_dir"])
    out_dir = Path(project["output_dir"])
    out_dir.mkdir(parents=True, exist_ok=True)

    # Refined architectural home tour pacing (~25.5s total with 0.55s silky crossfades)
    ht_scenes = project.get("hometour_scenes") or [
        {"id": "h01", "type": "video", "file": "KakaoTalk_20261208_101918378.mp4", "start": 0.0, "speed": 1.25, "duration": 3.4, "chapter": ""},
        {"id": "h02", "type": "video", "file": "KakaoTalk_20261208_101905988.mp4", "start": 3.5, "speed": 1.30, "duration": 3.6, "chapter": "LIVING ROOM"},
        {"id": "h03", "type": "photo", "file": "KakaoTalk_20261203_154008185.jpg", "motion": "zoom_in", "duration": 3.4, "chapter": "WOOD HOME BAR"},
        {"id": "h04", "type": "video", "file": "KakaoTalk_20261208_102006322.mp4", "start": 0.4, "speed": 1.22, "duration": 3.4, "chapter": "CAFE CABINET"},
        {"id": "h05", "type": "photo", "file": "KakaoTalk_20261203_154008185_20.jpg", "motion": "pan_right", "duration": 3.2, "chapter": "BUILT-IN PANTRY"},
        {"id": "h06", "type": "video", "file": "KakaoTalk_20261208_101924166.mp4", "start": 0.5, "speed": 1.25, "duration": 3.6, "chapter": "DRESSING ROOM"},
        {"id": "h07", "type": "video", "file": "KakaoTalk_20261208_102122012.mp4", "start": 0.4, "speed": 1.25, "duration": 3.6, "chapter": "THE ROOM · KIDS"},
        {"id": "h08", "type": "video", "file": "KakaoTalk_20261208_102210897.mp4", "start": 0.8, "speed": 1.25, "duration": 3.6, "chapter": "ARCH BEDROOM"},
    ]

    cover_src = photo_dir / project.get("reels_cover_photo", project["fallback_thumb_top"])
    cover_out = out_dir / "hometour_cover.png"
    render_hometour_cover(cover_src, cover_out, place_label="ULSAN UMIRIN · 34PY")
    print(f"[HomeTour 1/3] 럭셔리 홈투어 커버 생성 완료: {cover_out}")

    tmp_root = Path(tempfile.mkdtemp(prefix="woojin_ht_"))
    stage_dir, clips_dir, ovl_dir = tmp_root / "src", tmp_root / "clips", tmp_root / "ovl"
    for d in (stage_dir, clips_dir, ovl_dir):
        d.mkdir(parents=True, exist_ok=True)

    try:
        print(f"[HomeTour 2/3] 공식 3캐릭터 로고 배지 · 에디토리얼 타이포 · 럭셔리 그레이딩 렌더링 중...")
        rendered: list[tuple[Path, float]] = []
        for idx, sc in enumerate(ht_scenes):
            ovl = make_hometour_overlay(
                ovl_dir / f"ovl_{idx:02d}.png",
                is_opening=(idx == 0),
                chapter_label=sc.get("chapter", ""),
                subtitle_place="ULSAN UMIRIN · 34PY",
            )
            c_out = clips_dir / f"ht_{idx:02d}_{sc['id']}.mp4"
            dur = render_clean_clip(sc, video_dir, photo_dir, stage_dir, c_out, ovl)
            rendered.append((c_out, dur))

        merged_v = tmp_root / "merged.mp4"
        total_dur = xfade_concat(rendered, merged_v, fade_sec=0.55)

        print(f"[HomeTour 3/3] 럭셔리 호텔 라운지 로파이 피아노·패드 BGM 합성 (총 {total_dur:.2f}s)...")
        bgm_wav = synth_luxury_hotel_bgm(tmp_root / "luxury_bgm.wav", duration_sec=total_dur + 1.8)

        final_bgm = out_dir / f"{output_stem}.mp4"
        tmp_bgm = tmp_root / "final_bgm.mp4"
        run_ffmpeg([
            "-i", str(merged_v),
            "-i", str(bgm_wav),
            "-filter_complex", f"[1:a]aresample=48000,atrim=0:{total_dur:.3f},volume=0.85,afade=t=in:st=0:d=0.7,afade=t=out:st={max(0.5, total_dur - 1.8):.3f}:d=1.8[aout]",
            "-map", "0:v", "-map", "[aout]",
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            "-movflags", "+faststart", "-t", f"{total_dur:.3f}",
            str(tmp_bgm),
        ], desc="mux_hometour_bgm")
        shutil.copy2(tmp_bgm, final_bgm)

        final_nobgm = out_dir / f"{output_stem}_nobgm.mp4"
        shutil.copy2(merged_v, final_nobgm)

        mb = final_bgm.stat().st_size / (1024 * 1024)
        print(f"\n[완료] 럭셔리 무자막 하이엔드 홈투어 v2 렌더링 성공!")
        print(f"  - BGM 포함판 : {final_bgm} ({mb:.1f} MB, {total_dur:.2f}s)")
        print(f"  - 무음원판   : {final_nobgm}")
        print(f"  - 커버       : {cover_out}")
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="우진토탈하우징 럭셔리 무자막 하이엔드 홈투어 v2")
    parser.add_argument("--config", required=True)
    parser.add_argument("--output-stem", default="luxury_hometour_무자막")
    args = parser.parse_args()
    run_hometour(Path(args.config).resolve(), output_stem=args.output_stem)


if __name__ == "__main__":
    main()
