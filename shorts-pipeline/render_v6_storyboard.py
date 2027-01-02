#!/usr/bin/env python3
"""
우진토탈하우징 숏츠 디렉터 스튜디오 v6.0 — 고속 스토리보드 전용 렌더러
- 사용자가 스토리보드에서 눈으로 확인·수정한 [사진 + 자막 + 나레이션]을 100% 그대로 렌더링
- 유튜브 쇼츠 / 인스타 릴스 Safe Zone 완벽 준수:
    * 상단(Y=88..210): 깔끔한 공간 태그 + 1줄 타이틀 (우측 상단 로고와 겹침 0%)
    * 중앙(Y=230..1300): 순수 인테리어 사진/영상 영역 (텍스트 가림 0%)
    * 하단 안전영역(Y=1330..1570): 우측/하단 UI 버튼 회피 고시인성 자막 존
- 우분투 2 vCPU 클라우드 서버에서도 1~2분 내 완료되도록 FFmpeg 파이프라인 최적화
- 음성: Gemini TTS → edge-tts 자동 폴백 (무음성 BGM 전용 모드 지원)
"""
from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from media_utils import FPS, HEIGHT, WIDTH, get_ffmpeg_exe, pick_font, run_ffmpeg

BRAND_LOGO_BLACK = HERE / "brand_assets" / "logo_black_transparent.png"
BRAND_LOGO_WHITE = HERE / "brand_assets" / "logo_white_transparent.png"
BRAND_LOGO_FALLBACK = HERE / "brand_assets" / "logo_transparent.png"

V6_BOLD_FONTS = [
    r"C:\Windows\Fonts\Pretendard-Bold.ttf",
    r"C:\Windows\Fonts\GmarketSansTTFBold.ttf",
    r"C:\Windows\Fonts\malgunbd.ttf",
    "/usr/share/fonts/truetype/nanum/NanumSquareB.ttf",
    "/usr/share/fonts/truetype/nanum/NanumSquareRoundB.ttf",
    "/usr/share/fonts/truetype/nanum/NanumBarunGothicBold.ttf",
    "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf",
]
V6_REG_FONTS = [
    r"C:\Windows\Fonts\Pretendard-Regular.ttf",
    r"C:\Windows\Fonts\malgun.ttf",
    "/usr/share/fonts/truetype/nanum/NanumSquareR.ttf",
    "/usr/share/fonts/truetype/nanum/NanumBarunGothic.ttf",
    "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
]
V6_EN_SANS_FONTS = [
    r"C:\Windows\Fonts\Pretendard-Medium.ttf",
    r"C:\Windows\Fonts\Pretendard-Regular.ttf",
    r"C:\Windows\Fonts\segoeui.ttf",
    r"C:\Windows\Fonts\arial.ttf",
    "/usr/share/fonts/truetype/nanum/NanumSquareR.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]

PACE_SPEED_MAP = {
    "slow_luxury": 0.92,
    "standard": 1.00,
    "snappy": 1.12,
    "turbo": 1.22,
}


def _load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    path = pick_font(V6_BOLD_FONTS if bold else V6_REG_FONTS)
    return ImageFont.truetype(path, size)


def _wrap_korean_lines(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int, max_lines: int = 2) -> list[str]:
    text = re.sub(r"\s+", " ", (text or "").strip())
    if not text:
        return []
    words = text.split(" ")
    lines: list[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip() if cur else w
        if draw.textlength(cand, font=font) <= max_w:
            cur = cand
        else:
            if cur:
                lines.append(cur)
                cur = w
            else:
                # Single long word: split by char
                buf = ""
                for ch in w:
                    if draw.textlength(buf + ch, font=font) <= max_w:
                        buf += ch
                    else:
                        if buf:
                            lines.append(buf)
                        buf = ch
                cur = buf
        if len(lines) >= max_lines:
            break
    if cur and len(lines) < max_lines:
        lines.append(cur)
    return lines[:max_lines]


def _load_en_sans_font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(pick_font(V6_EN_SANS_FONTS), size)


def _sample_region_luminance(photo_path: Path, box_1080: tuple[int, int, int, int]) -> float:
    """Measure average perceived luminance (0..255) of the fitted 1080x1920 photo under a target region."""
    try:
        im = ImageOps.fit(
            ImageOps.exif_transpose(Image.open(photo_path)).convert("RGB"),
            (WIDTH, HEIGHT),
            method=Image.Resampling.BILINEAR,
        )
        x1, y1, x2, y2 = box_1080
        crop = im.crop((max(0, x1), max(0, y1), min(WIDTH, x2), min(HEIGHT, y2))).convert("L")
        px = list(crop.getdata())
        return (sum(px) / float(len(px))) if px else 128.0
    except Exception:
        return 128.0


def _paste_adaptive_english_logo(canvas: Image.Image, photo_path: Path, lw: int = 148, x_right: int = 44, y_top: int = 84) -> str:
    """Paste pure transparent English-only logo (black on bright bg, white on dark bg) — ZERO box!"""
    # Estimate logo height (~0.88 aspect ratio for 3-line 'woojin interior design')
    est_h = int(lw * 0.88)
    x = WIDTH - lw - x_right
    y = y_top
    luma = _sample_region_luminance(photo_path, (x - 10, y - 10, x + lw + 10, y + est_h + 10))
    use_black = luma >= 132.0
    logo_path = BRAND_LOGO_BLACK if (use_black and BRAND_LOGO_BLACK.is_file()) else (
        BRAND_LOGO_WHITE if BRAND_LOGO_WHITE.is_file() else BRAND_LOGO_FALLBACK
    )
    if not logo_path.is_file():
        return "none"
    try:
        logo = Image.open(logo_path).convert("RGBA")
        lh = int(logo.height * (lw / max(1, logo.width)))
        logo = logo.resize((lw, lh), Image.Resampling.LANCZOS)
        # Subtle opacity polish (94%) + soft halo shadow for crispness on mixed backgrounds
        alpha = logo.split()[3].point(lambda a: int(a * 0.94))
        logo.putalpha(alpha)
        shadow_rgb = (255, 255, 255) if use_black else (0, 0, 0)
        shadow = Image.new("RGBA", logo.size, (*shadow_rgb, 0))
        shadow.putalpha(alpha.point(lambda a: int(a * (0.28 if use_black else 0.42))))
        shadow = shadow.filter(ImageFilter.GaussianBlur(radius=3))
        canvas.alpha_composite(shadow, (x, y + 2))
        canvas.alpha_composite(logo, (x, y))
        return "black" if use_black else "white"
    except Exception:
        return "none"


def _draw_tracked_en_center(
    draw: ImageDraw.ImageDraw,
    y: int,
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: tuple[int, int, int, int],
    tracking: int = 4,
    shadow_alpha: int = 135,
) -> None:
    widths = [draw.textlength(ch, font=font) for ch in text]
    total_w = sum(widths) + tracking * max(0, len(text) - 1)
    cx = (WIDTH - total_w) / 2.0
    for ch, w in zip(text, widths):
        draw.text((cx, y + 2), ch, font=font, fill=(0, 0, 0, shadow_alpha))
        draw.text((cx, y), ch, font=font, fill=fill)
        cx += w + tracking


def _make_cut_overlay(
    out_png: Path,
    *,
    photo_path: Path,
    cut_index: int,
    total_cuts: int,
    room_tag: str,
    headline: str,
    caption: str,
    minimal_mode: bool = False,
) -> tuple[Path, str]:
    """Editorial Safe-Zone overlay:
    - ZERO top-left AI text box / tag / headline
    - Top-right: background-adaptive black/white English-only transparent logo
    - Bottom safe zone: clean centered caption + small centered English brand name (no cursive, no phone)
    """
    canvas = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)

    # 1) Soft bottom-only gradient scrim so photo top & center stay 100% crisp and untouched
    for y in range(1290, HEIGHT):
        ratio = (y - 1290) / float(HEIGHT - 1290)
        alpha = int(190 * (ratio ** 1.3))
        draw.line([(0, y), (WIDTH, y)], fill=(10, 12, 16, alpha))

    # 2) Top-right adaptive English-only transparent logo (black on bright, white on dark)
    logo_tone = _paste_adaptive_english_logo(canvas, photo_path, lw=148, x_right=44, y_top=84)

    # 3) Bottom Safe-Zone main caption (Y=1390..1555, boxless, centered, high contrast)
    if caption:
        f_cap = _load_font(50 if not minimal_mode else 40, bold=True)
        cap_lines = _wrap_korean_lines(draw, caption, f_cap, max_w=860, max_lines=2)
        cy = 1405 if len(cap_lines) == 2 else 1445
        for ln in cap_lines:
            lw = draw.textlength(ln, font=f_cap)
            cx = int((WIDTH - lw) / 2)
            for ox, oy in ((-2, 0), (2, 0), (0, -2), (0, 2), (0, 4)):
                draw.text((cx + ox, cy + oy), ln, font=f_cap, fill=(0, 0, 0, 185))
            draw.text((cx, cy), ln, font=f_cap, fill=(255, 255, 255, 255))
            cy += 64

    # 4) Bottom-center ONLY: small clean sans-serif English company name (NO cursive, NO phone number)
    f_en = _load_en_sans_font(19)
    _draw_tracked_en_center(
        draw,
        1660,
        "WOOJIN INTERIOR DESIGN",
        f_en,
        (255, 255, 255, 215),
        tracking=4,
        shadow_alpha=140,
    )

    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png, format="PNG")
    return out_png, logo_tone


def _render_cover(photo_path: Path, out_png: Path, title: str, subtitle: str) -> Path:
    im = ImageOps.fit(ImageOps.exif_transpose(Image.open(photo_path)).convert("RGB"), (WIDTH, HEIGHT), Image.Resampling.LANCZOS)
    im = ImageEnhance.Contrast(im).enhance(1.05)
    im = ImageEnhance.Brightness(im).enhance(0.95).convert("RGBA")
    ovl = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(ovl)
    for y in range(1140, HEIGHT):
        a = int(195 * ((y - 1140) / float(HEIGHT - 1140)) ** 1.25)
        draw.line([(0, y), (WIDTH, y)], fill=(12, 14, 18, a))
    comp = Image.alpha_composite(im, ovl)
    _paste_adaptive_english_logo(comp, photo_path, lw=156, x_right=44, y_top=84)
    cd = ImageDraw.Draw(comp)
    f_title = _load_font(64, bold=True)
    t_lines = _wrap_korean_lines(cd, title.replace("#shorts", "").strip(), f_title, max_w=920, max_lines=2)
    ty = 1320 if len(t_lines) == 2 else 1380
    for ln in t_lines:
        lw = cd.textlength(ln, font=f_title)
        cx = int((WIDTH - lw) / 2)
        for ox, oy in ((-3, 0), (3, 0), (0, -3), (0, 3), (0, 5)):
            cd.text((cx + ox, ty + oy), ln, font=f_title, fill=(0, 0, 0, 200))
        cd.text((cx, ty), ln, font=f_title, fill=(255, 255, 255, 255))
        ty += 80
    f_en = _load_en_sans_font(20)
    _draw_tracked_en_center(cd, 1660, "WOOJIN INTERIOR DESIGN", f_en, (255, 255, 255, 220), tracking=4, shadow_alpha=145)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    comp.convert("RGB").save(out_png, format="PNG")
    return out_png


def _probe_wav_duration(wav_path: Path) -> float:
    try:
        with wave.open(str(wav_path), "rb") as wf:
            return wf.getnframes() / float(wf.getframerate() or 48000)
    except Exception:
        return 3.0


async def _edge_tts_to_mp3(text: str, voice: str, rate_str: str, out_mp3: Path) -> None:
    import edge_tts
    comm = edge_tts.Communicate(text, voice=voice, rate=rate_str)
    await comm.save(str(out_mp3))


def _synth_cut_voice(
    text: str,
    out_wav: Path,
    *,
    voice_id: str,
    pace_factor: float,
    tmp_dir: Path,
    idx: int,
) -> float:
    """Synthesize clean Korean voiceover (Gemini TTS -> edge-tts fallback). Returns duration in seconds."""
    clean_txt = re.sub(r"\s+", " ", (text or "").strip())
    if not clean_txt or voice_id.startswith("none"):
        return 0.0

    v_engine, _, v_name = voice_id.partition(":")
    # 1) Try Gemini TTS if requested
    if v_engine == "gemini":
        try:
            import gemini_tts as _gtts
            _gtts._load_env()
            if os.environ.get("GEMINI_API_KEY"):
                raw_wav = tmp_dir / f"v_gem_{idx:02d}.wav"
                _gtts._call_gemini_tts_rest(
                    prompt_text=clean_txt,
                    voice_name=v_name or "Kore",
                    out_wav=raw_wav,
                )
                if raw_wav.exists() and raw_wav.stat().st_size > 1000:
                    af = f"aresample=48000,atempo={min(1.35, max(0.85, pace_factor)):.3f},apad=pad_dur=0.14"
                    run_ffmpeg(["-i", str(raw_wav), "-af", af, "-ac", "2", "-ar", "48000", str(out_wav)], desc=f"gem_norm_{idx}")
                    return _probe_wav_duration(out_wav)
        except Exception as exc:
            print(f"  [TTS 폴백] 컷 {idx+1} Gemini TTS 불가 ({str(exc)[:80]}) → edge-tts 자동 전환")

    # 2) Reliable edge-tts fallback (works on both Windows and Ubuntu with zero API quota!)
    edge_voice = "ko-KR-InJoonNeural" if any(k in (v_name or "").lower() for k in ("charon", "ceo", "injoon")) else "ko-KR-SunHiNeural"
    pct = int(round((pace_factor - 1.0) * 100))
    rate_str = f"{pct:+d}%"
    mp3_path = tmp_dir / f"v_edge_{idx:02d}.mp3"
    try:
        asyncio.run(_edge_tts_to_mp3(clean_txt, edge_voice, rate_str, mp3_path))
        if mp3_path.exists() and mp3_path.stat().st_size > 500:
            run_ffmpeg(
                ["-i", str(mp3_path), "-af", "aresample=48000,apad=pad_dur=0.14", "-ac", "2", "-ar", "48000", str(out_wav)],
                desc=f"edge_norm_{idx}",
            )
            return _probe_wav_duration(out_wav)
    except Exception as exc:
        print(f"  [TTS 경고] 컷 {idx+1} edge-tts 실패 ({str(exc)[:80]}) → 무음성 진행")
    return 0.0


def _render_fast_ken_burns_cut(
    photo_path: Path,
    overlay_png: Path,
    out_mp4: Path,
    duration_sec: float,
    cut_index: int,
    tmp_dir: Path,
) -> None:
    """Fast, smooth 1080x1920 30fps Ken Burns clip optimized for both 2-vCPU cloud & PC."""
    # Pre-fit photo in Pillow once to 1188x2112 (1.10x headroom for silky zoom/pan without heavy FFmpeg scaling)
    im = ImageOps.exif_transpose(Image.open(photo_path)).convert("RGB")
    im = ImageOps.fit(im, (1188, 2112), method=Image.Resampling.LANCZOS)
    im = ImageEnhance.Contrast(im).enhance(1.04)
    im = ImageEnhance.Color(im).enhance(1.03)
    pre_jpg = tmp_dir / f"pre_{cut_index:02d}.jpg"
    im.save(pre_jpg, format="JPEG", quality=92)

    frames = max(15, int(round(duration_sec * FPS)))
    # Alternate gentle zoom-in and pan-left/right using fast zoompan on pre-sized image
    mode = cut_index % 3
    if mode == 0:
        zp = f"zoompan=z='1+0.07*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS}"
    elif mode == 1:
        zp = f"zoompan=z='1.07-0.06*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS}"
    else:
        zp = f"zoompan=z='1.06':x='(iw-iw/zoom)*on/{frames}':y='ih/2-(ih/zoom/2)':d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS}"

    preset = "veryfast" if os.name != "nt" else "fast"
    fc = f"[0:v]{zp},setsar=1,format=yuv420p[vb];[vb][1:v]overlay=0:0:eof_action=repeat[vout]"
    run_ffmpeg(
        [
            "-loop", "1", "-i", str(pre_jpg),
            "-i", str(overlay_png),
            "-filter_complex", fc,
            "-map", "[vout]", "-an",
            "-c:v", "libx264", "-preset", preset, "-crf", "20", "-pix_fmt", "yuv420p",
            "-r", str(FPS), "-t", f"{duration_sec:.3f}",
            str(out_mp4),
        ],
        desc=f"v6_cut_{cut_index:02d}",
    )


def _generate_bgm(out_wav: Path, total_dur: float) -> Path | None:
    try:
        from hometour_renderer import synth_luxury_hotel_bgm
        return synth_luxury_hotel_bgm(out_wav, total_dur + 1.2)
    except Exception:
        return None


def render_storyboard(storyboard_path: Path, out_dir: Path) -> dict[str, Any]:
    sb = json.loads(storyboard_path.read_text(encoding="utf-8-sig"))
    cuts = sb.get("cuts") or []
    if not cuts:
        raise ValueError("스토리보드에 렌더링할 컷이 없습니다.")

    title = str(sb.get("title") or "우진토탈하우징 인테리어 쇼츠").strip()
    subtitle = str(sb.get("subtitle") or "우진토탈하우징 실준공").strip()
    voice_id = str(sb.get("voiceId") or "gemini:Kore").strip()
    pace_id = str(sb.get("paceId") or "standard").strip()
    format_id = str(sb.get("formatId") or "insilvan_vlog").strip()
    slug = str(sb.get("slug") or "free_topic").strip()
    minimal_mode = voice_id.startswith("none") or format_id in ("luxury_hometour", "luxury_detail_macro_16s", "before_after_detail_loop")
    pace_factor = PACE_SPEED_MAP.get(pace_id, 1.00)

    out_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir = Path(tempfile.mkdtemp(prefix="woojin_v6_"))
    print(f"[Shorts Studio v6] 스토리보드 렌더링 시작: {title} ({len(cuts)}컷 · voice={voice_id} · pace={pace_id})")

    try:
        # 1) Cover image: always prefer a gorgeous finished (non-before) photo over demolition rubble
        raw_cov = Path(sb.get("coverPhotoPath") or cuts[0]["photoPath"])
        if "before" in raw_cov.name.lower():
            non_before = next((Path(c["photoPath"]) for c in cuts if "before" not in Path(c["photoPath"]).name.lower()), raw_cov)
            first_photo = non_before
        else:
            first_photo = raw_cov
        cover_out = out_dir / "cover.png"
        _render_cover(first_photo, cover_out, title=title, subtitle=subtitle)
        print(f"[1/4] 커버 이미지 생성 완료: {cover_out.name}")

        # 2) Synthesize voice per cut & render cut clips
        cut_clips: list[Path] = []
        cut_wavs: list[Path] = []
        cut_durs: list[float] = []
        total_dur = 0.0
        has_any_voice = False

        for i, cut in enumerate(cuts):
            photo_p = Path(cut["photoPath"])
            if not photo_p.is_file():
                raise FileNotFoundError(f"컷 {i+1} 사진을 찾을 수 없습니다: {photo_p}")
            room_tag = str(cut.get("roomTag") or f"CUT {i+1}").strip()
            headline = str(cut.get("headline") or "").strip()
            caption = str(cut.get("caption") or "").strip()
            voice_txt = str(cut.get("voiceText") or caption).strip()
            base_dur = float(cut.get("durationSec") or (2.8 if minimal_mode else 3.4))

            v_wav = tmp_dir / f"voice_{i:02d}.wav"
            v_dur = _synth_cut_voice(voice_txt, v_wav, voice_id=voice_id, pace_factor=pace_factor, tmp_dir=tmp_dir, idx=i)
            if v_dur > 0.2:
                has_any_voice = True
                dur = max(1.8, round(v_dur + 0.15, 2))
            else:
                dur = max(1.8, round(base_dur / pace_factor, 2))
                # Create silent wav of exact cut duration so concat stays 100% in sync!
                run_ffmpeg(
                    ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", f"{dur:.3f}", str(v_wav)],
                    desc=f"sil_{i:02d}",
                )

            ovl_png, logo_tone = _make_cut_overlay(
                tmp_dir / f"ovl_{i:02d}.png",
                photo_path=photo_p,
                cut_index=i,
                total_cuts=len(cuts),
                room_tag=room_tag,
                headline=headline,
                caption=caption,
                minimal_mode=minimal_mode,
            )
            c_mp4 = tmp_dir / f"cut_{i:02d}.mp4"
            print(f"[2/4] 컷 {i+1}/{len(cuts)} 렌더링: {photo_p.name} (로고={logo_tone}, {dur:.2f}s) | {caption[:28]}")
            _render_fast_ken_burns_cut(photo_p, ovl_png, c_mp4, dur, i, tmp_dir)
            cut_clips.append(c_mp4)
            cut_wavs.append(v_wav)
            cut_durs.append(dur)
            total_dur += dur

        # 3) Concat video & voice tracks cleanly
        print(f"[3/4] {len(cut_clips)}개 컷 병합 및 BGM 믹싱 중 (총 {total_dur:.2f}초)...")
        v_list = tmp_dir / "v_list.txt"
        v_list.write_text("\n".join(f"file '{p.as_posix()}'" for p in cut_clips), encoding="utf-8")
        merged_v = tmp_dir / "merged_v.mp4"
        run_ffmpeg(["-f", "concat", "-safe", "0", "-i", str(v_list), "-c", "copy", str(merged_v)], desc="v6_vconcat")

        a_list = tmp_dir / "a_list.txt"
        a_list.write_text("\n".join(f"file '{p.as_posix()}'" for p in cut_wavs), encoding="utf-8")
        merged_voice = tmp_dir / "merged_voice.wav"
        run_ffmpeg(["-f", "concat", "-safe", "0", "-i", str(a_list), "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", str(merged_voice)], desc="v6_aconcat")

        bgm_wav = _generate_bgm(tmp_dir / "bgm.wav", total_dur)
        safe_slug = re.sub(r"[^0-9A-Za-z가-힣_\-]", "_", slug).strip("_")[:48] or "woojin_shorts"
        ts_tag = dt.datetime.now().strftime("%H%M%S")
        video_out = out_dir / f"{safe_slug}_{format_id}_v6_{ts_tag}.mp4"

        if bgm_wav and bgm_wav.is_file():
            bgm_vol = "0.18" if has_any_voice else "0.82"
            fc_a = (
                f"[1:a]aresample=44100,volume=1.15[v1];"
                f"[2:a]aresample=44100,atrim=0:{total_dur:.3f},volume={bgm_vol},afade=t=in:st=0:d=0.4,afade=t=out:st={max(0.5, total_dur-1.0):.3f}:d=1.0[b1];"
                f"[v1][b1]amix=inputs=2:duration=first:dropout_transition=0,alimiter=limit=0.95[aout]"
            )
            run_ffmpeg(
                [
                    "-i", str(merged_v),
                    "-i", str(merged_voice),
                    "-i", str(bgm_wav),
                    "-filter_complex", fc_a,
                    "-map", "0:v", "-map", "[aout]",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
                    "-movflags", "+faststart", "-t", f"{total_dur:.3f}",
                    str(video_out),
                ],
                desc="v6_mux",
            )
        else:
            run_ffmpeg(
                [
                    "-i", str(merged_v), "-i", str(merged_voice),
                    "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
                    "-movflags", "+faststart", "-t", f"{total_dur:.3f}",
                    str(video_out),
                ],
                desc="v6_mux_nobgm",
            )

        # 4) Write upload_info.txt + storyboard_used.json
        desc = str(sb.get("description") or "").strip()
        if not desc:
            desc = (
                f"{title}\n\n"
                "---\n"
                "▶ 풀버전 견적·시공 상세: 화면 하단 [▶ 관련 동영상] 클릭\n"
                "▶ 1분 셀프 견적·쇼룸 예약: 채널 프로필 첫 번째 링크 (woojin-total-housing.pages.dev)\n"
                "▶ 대표전화 (부산·경남·울산 시공 & 1층 건자재 도소매): 051-311-0141\n"
                "▶ 위치: 부산 사상구 강변대로 570, D동 7호 (평일 08:30~18:00 / 토 08:30~16:00)\n"
                "---\n\n"
                "#shorts #부산인테리어 #우진토탈하우징 #인실반"
            )
        meta_out = out_dir / "upload_info.txt"
        meta_out.write_text(
            f"[제목]\n{title}\n\n[설명란]\n{desc}\n",
            encoding="utf-8",
        )
        (out_dir / "storyboard_used.json").write_text(json.dumps(sb, ensure_ascii=False, indent=2), encoding="utf-8")

        mb = round(video_out.stat().st_size / (1024 * 1024), 2)
        print(f"[4/4] [DONE] v6 숏츠 렌더링 완료: {video_out} ({mb} MB, {total_dur:.2f}s)")
        return {
            "ok": True,
            "video": str(video_out),
            "cover": str(cover_out),
            "meta": str(meta_out),
            "durationSec": round(total_dur, 2),
            "sizeMb": mb,
        }
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="우진토탈하우징 v6 스토리보드 고속 숏츠 렌더러")
    parser.add_argument("--storyboard-json", required=True)
    parser.add_argument("--out-dir", required=True)
    args = parser.parse_args()
    render_storyboard(Path(args.storyboard_json).resolve(), Path(args.out_dir).resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
