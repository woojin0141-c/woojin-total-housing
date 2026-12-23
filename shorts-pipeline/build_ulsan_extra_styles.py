r"""
울산 다운2지구 우미린더시그니처 34평 추가 2종 스타일 빌더:
  1) 4번 스타일 (`fast_list_tips`, 58만 벤치마크): 초고속 자재·꿀템 TOP 5 리스트
     - 목소리: `@insil_van` 시그니처 목소리 (`insil_van_sig`, 정상 경쾌 1.06x, 씬별 개별 무잘림)
     - 디자인: HLG 보정 풀스크린 + 상단 파스텔 블루 번호 배지(코너 도트) + HiMelody 손글씨 + 우측 상단 공식 3캐릭터 로고 배지 + 하단 WOOJIN DESIGN
     - 출력: `4번_초고속꿀템리스트_울산우미린.mp4`, `_nobgm.mp4`, `cover_4번_꿀템리스트.png`
  2) 3번 스타일 (`viral_story_letterbox`, 105만 벤치마크): 썰·스토리 레터박스 쇼츠
     - 목소리: 직원 목소리 (`staff_main`, 정상 힘있는 1.05x, 씬별 개별 무잘림)
     - 디자인: 상하 순수 블랙 레터박스 + 우측 상단 공식 3캐릭터 로고 배지 + 초대형 BlackHanSans 2줄 헤드라인(흰색+형광노랑) + 중앙 HLG 보정 1080x880 실사 + 하단 굵은 초단문 자막 + 펀치 비트 BGM
     - 출력: `3번_썰레터박스_울산우미린.mp4`, `cover_3번_썰레터박스.png`
"""
from __future__ import annotations

import json
import math
import random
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
    build_synced_voice_track,
    concat_video_clips,
    pick_font,
    prepare_portrait_photo,
    probe_media_info,
    render_ken_burns_clip,
    render_video_clip,
    run_ffmpeg,
    stage_file_ascii,
)
from sfx_synth import generate_sfx_pack
from voice_clone import QwenVoiceCloner, load_staff_profile, normalize_korean_for_tts

HERE = Path(__file__).resolve().parent
FONTS_DIR = HERE / "fonts"
BRAND_LOGO = HERE / "brand_assets" / "logo.png"

VIDEO_DIR = Path(r"D:\숏츠\울산우미린더시그니처\울산")
PHOTO_DIR = Path(r"G:\내 드라이브\woojinhome\26.11울산서사우미린더시그니처 34평")
OUT_DIR = Path(r"D:\숏츠\_output\울산우미린더시그니처")

FONT_HIMELODY = str(FONTS_DIR / "HiMelody-Regular.ttf")
FONT_BLACKHAN = str(FONTS_DIR / "BlackHanSans-Regular.ttf")
FONT_CAFE24 = str(FONTS_DIR / "Cafe24Ssurround.ttf")
FONT_CLEAN = pick_font([r"C:\Windows\Fonts\Pretendard-Bold.ttf", r"C:\Windows\Fonts\malgunbd.ttf"])
FONT_REGULAR = pick_font([r"C:\Windows\Fonts\Pretendard-Regular.ttf", r"C:\Windows\Fonts\malgun.ttf"])


def _midi_hz(m: int) -> float:
    return 440.0 * (2.0 ** ((m - 69) / 12.0))


def paste_official_logo_badge(canvas: Image.Image, lw: int = 246, x_right: int = 36, y_top: int = 64) -> None:
    if not BRAND_LOGO.exists():
        return
    draw = ImageDraw.Draw(canvas)
    raw_l = Image.open(BRAND_LOGO).convert("RGBA")
    diff = ImageChops.difference(raw_l.convert("RGB"), Image.new("RGB", raw_l.size, (255, 255, 255)))
    bb_l = diff.getbbox()
    if bb_l:
        raw_l = raw_l.crop(bb_l)
    lh = max(22, int(round(raw_l.height * (lw / max(1, raw_l.width)))))
    raw_l = raw_l.resize((lw, lh), Image.Resampling.LANCZOS)
    pw, ph = lw + 28, lh + 22
    bx, by = WIDTH - pw - x_right, y_top
    draw.rounded_rectangle([bx + 2, by + 4, bx + pw + 2, by + ph + 4], radius=20, fill=(0, 0, 0, 62))
    draw.rounded_rectangle([bx, by, bx + pw, by + ph], radius=20, fill=(255, 255, 255, 240), outline=(228, 224, 218, 240), width=2)
    canvas.paste(raw_l, (bx + 14, by + 11), raw_l)


def draw_centered_stroke(
    draw: ImageDraw.ImageDraw,
    y: int,
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: tuple[int, int, int, int],
    stroke_w: int = 4,
    stroke_fill: tuple[int, int, int, int] = (18, 18, 18, 245),
    shadow_offset: int = 3,
) -> None:
    bb = draw.textbbox((0, 0), text, font=font, stroke_width=stroke_w)
    tw = bb[2] - bb[0]
    x = (WIDTH - tw) // 2
    if shadow_offset > 0:
        draw.text(
            (x + shadow_offset, y + shadow_offset), text, font=font,
            fill=(0, 0, 0, 120), stroke_width=stroke_w, stroke_fill=(0, 0, 0, 120),
        )
    draw.text((x, y), text, font=font, fill=fill, stroke_width=stroke_w, stroke_fill=stroke_fill)


# ---------------------------------------------------------------------------
# BGM & SFX synthesizers matching styles #4 (soft_lofi_tips) & #3 (punchy_story_beat)
# ---------------------------------------------------------------------------
def synth_soft_lofi_tips_bgm(out_wav: Path, duration_sec: float, sr: int = 48000) -> Path:
    """Light cheerful soft lo-fi tips BGM (112 BPM) for Style #4."""
    step = (60.0 / 112.0) / 2.0
    n_samples = int((duration_sec + 1.5) * sr)
    buf_l = [0.0] * n_samples
    buf_r = [0.0] * n_samples
    chords = [(60, 64, 67, 71), (57, 60, 64, 69), (62, 65, 69, 72), (67, 71, 74, 77)]
    plucks = [76, None, 79, None, 81, None, 79, 76, 74, None, 76, None, 79, None, 74, None]
    total = int(duration_sec / step) + 2
    for s in range(total):
        i0 = int(s * step * sr)
        if s % 8 == 0:
            ch = chords[(s // 8) % len(chords)]
            nlen = int(step * 8 * sr)
            for k in range(nlen):
                pos = i0 + k
                if pos >= n_samples:
                    break
                t = k / sr
                env = math.exp(-t * 1.4) * (1.0 - math.exp(-t * 80.0))
                v = sum(math.sin(2 * math.pi * _midi_hz(m) * t) for m in ch) * 0.055 * env
                buf_l[pos] += v * 0.52
                buf_r[pos] += v * 0.48
        p = plucks[s % len(plucks)]
        if p is not None:
            f = _midi_hz(p)
            nlen = int(0.22 * sr)
            pan = 0.56 if s % 2 == 0 else 0.44
            for k in range(nlen):
                pos = i0 + k
                if pos >= n_samples:
                    break
                t = k / sr
                env = math.exp(-t * 14.0) * (1.0 - math.exp(-t * 320.0))
                v = 0.16 * env * math.sin(2 * math.pi * f * t)
                buf_l[pos] += v * pan
                buf_r[pos] += v * (1.0 - pan)
    _write_wav(out_wav, buf_l, buf_r, sr, fade_in_s=0.3, fade_out_s=1.2)
    return out_wav


def synth_punchy_story_bgm(out_wav: Path, duration_sec: float, sr: int = 48000) -> Path:
    """Energetic 118 BPM punchy storytelling beat for Style #3."""
    step = (60.0 / 118.0) / 2.0
    n_samples = int((duration_sec + 1.5) * sr)
    buf_l = [0.0] * n_samples
    buf_r = [0.0] * n_samples
    bass = [45, None, 45, 48, 50, None, 48, None, 43, None, 43, 45, 48, None, 45, None]
    total = int(duration_sec / step) + 2
    for s in range(total):
        i0 = int(s * step * sr)
        if s % 4 == 0:
            for k in range(int(0.14 * sr)):
                pos = i0 + k
                if pos >= n_samples:
                    break
                t = k / sr
                f = 135.0 * math.exp(-t * 28.0) + 46.0
                v = 0.30 * math.sin(2 * math.pi * f * t) * math.exp(-t * 16.0)
                buf_l[pos] += v * 0.5
                buf_r[pos] += v * 0.5
        if s % 2 == 1:
            rng = random.Random(s * 31)
            for k in range(int(0.03 * sr)):
                pos = i0 + k
                if pos >= n_samples:
                    break
                t = k / sr
                v = 0.065 * (rng.random() * 2 - 1) * math.exp(-t * 95.0)
                buf_l[pos] += v * 0.48
                buf_r[pos] += v * 0.52
        bm = bass[s % len(bass)]
        if bm is not None:
            f = _midi_hz(bm)
            for k in range(int(0.22 * sr)):
                pos = i0 + k
                if pos >= n_samples:
                    break
                t = k / sr
                v = 0.17 * math.exp(-t * 11.0) * math.sin(2 * math.pi * f * t)
                buf_l[pos] += v * 0.5
                buf_r[pos] += v * 0.5
    _write_wav(out_wav, buf_l, buf_r, sr, fade_in_s=0.25, fade_out_s=1.0)
    return out_wav


def synth_soft_click(out_wav: Path, sr: int = 48000) -> Path:
    dur = 0.09
    n = int(dur * sr)
    buf = [0.0] * n
    for i in range(n):
        t = i / sr
        f = 950.0 + 1400.0 * (t / dur)
        buf[i] = 0.42 * math.sin(2 * math.pi * f * t) * math.exp(-t * 52.0)
    _write_wav(out_wav, buf, buf, sr, fade_in_s=0.002, fade_out_s=0.02)
    return out_wav


def _write_wav(out_wav: Path, buf_l: list[float], buf_r: list[float], sr: int, fade_in_s: float, fade_out_s: float) -> None:
    n_samples = len(buf_l)
    fi = int(fade_in_s * sr)
    fo = int(fade_out_s * sr)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for i in range(n_samples):
            g = 1.0
            if i < fi:
                g = i / max(1, fi)
            elif i > n_samples - fo:
                g = max(0.0, (n_samples - i) / max(1, fo))
            sl = max(-0.95, min(0.95, buf_l[i] * g))
            sr_v = max(-0.95, min(0.95, buf_r[i] * g))
            frames += struct.pack("<hh", int(sl * 32767), int(sr_v * 32767))
        wf.writeframes(frames)


# ---------------------------------------------------------------------------
# Uncut per-scene Qwen3-TTS synthesis (ZERO syllable clipping!)
# ---------------------------------------------------------------------------
def synth_uncut_voices(
    cloner: QwenVoiceCloner,
    scenes: list[dict[str, Any]],
    profile_name: str,
    audio_dir: Path,
    voice_speed: float = 1.05,
    tail_pad_sec: float = 0.20,
) -> dict[str, tuple[Path, float]]:
    prof = load_staff_profile(profile_name)
    if prof is None:
        raise FileNotFoundError(f"Voice profile not found: {profile_name}")
    out: dict[str, tuple[Path, float]] = {}
    for sc in scenes:
        sid = sc["id"]
        spoken = normalize_korean_for_tts(sc["voice"]).strip()
        if not spoken.endswith((".", "!", "?")):
            spoken += "."
        raw_wav = audio_dir / f"{sid}_raw.wav"
        out_mp3 = audio_dir / f"{sid}.mp3"
        cloner._generate_raw_wav(spoken, raw_wav, prof["ref_wav"], prof["ref_text"])
        af = (
            "silenceremove=start_periods=1:start_silence=0.02:start_threshold=-45dB,"
            "areverse,silenceremove=start_periods=1:start_silence=0.10:start_threshold=-52dB,areverse,"
            f"atempo={voice_speed:.3f},"
            "highpass=f=85,loudnorm=I=-15:TP=-1.5:LRA=9,"
            f"apad=pad_dur={tail_pad_sec:.3f}"
        )
        run_ffmpeg(
            ["-i", str(raw_wav), "-af", af, "-ar", "48000", "-ac", "2", "-c:a", "libmp3lame", "-q:a", "2", str(out_mp3)],
            desc=f"voice_{sid}",
        )
        raw_wav.unlink(missing_ok=True)
        out[sid] = (out_mp3, probe_media_info(out_mp3)["duration"])
    return out


def mux_final(concat_video: Path, voice_wav: Path, bgm_wav: Path | None, out_mp4: Path, total_dur: float, bgm_vol: float) -> None:
    if bgm_wav is not None:
        fc = (
            f"[1:a]aresample=48000,volume=1.0[vo];"
            f"[2:a]aresample=48000,aloop=loop=-1:size=2e+09,atrim=0:{total_dur:.3f},"
            f"volume={bgm_vol:.3f},afade=t=in:st=0:d=0.35,afade=t=out:st={max(0.4, total_dur - 1.0):.3f}:d=1.0[bgm];"
            f"[vo][bgm]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[aout]"
        )
        args = ["-i", str(concat_video), "-i", str(voice_wav), "-i", str(bgm_wav), "-filter_complex", fc]
    else:
        fc = "[1:a]aresample=48000,volume=1.0,alimiter=limit=0.95[aout]"
        args = ["-i", str(concat_video), "-i", str(voice_wav), "-filter_complex", fc]
    run_ffmpeg(
        [
            *args,
            "-map", "0:v", "-map", "[aout]",
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            "-movflags", "+faststart", "-t", f"{total_dur:.3f}",
            str(out_mp4),
        ],
        desc=f"mux_{out_mp4.name}",
    )


# ---------------------------------------------------------------------------
# BUILD 1: Style #4 — 초고속 꿀템 리스트 (58만 벤치마크)
# ---------------------------------------------------------------------------
def make_style4_overlay(out_png: Path, badge: str, subtitle: str) -> Path:
    canvas = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    paste_official_logo_badge(canvas, lw=246, x_right=36, y_top=70)

    if badge:
        f_b = ImageFont.truetype(FONT_HIMELODY, 54)
        bb = draw.textbbox((0, 0), badge, font=f_b)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        pad_x, pad_y = 28, 16
        bx0 = (WIDTH - tw) // 2 - pad_x
        by0 = 405
        bx1 = bx0 + tw + pad_x * 2
        by1 = by0 + th + pad_y * 2
        draw.rectangle([bx0 + 3, by0 + 5, bx1 + 3, by1 + 5], fill=(0, 0, 0, 75))
        draw.rectangle([bx0, by0, bx1, by1], fill=(134, 164, 232, 235))
        dot_c = (64, 108, 236, 255)
        draw.ellipse([bx0 - 8, by0 - 8, bx0 + 8, by0 + 8], fill=dot_c)
        draw.ellipse([bx1 - 8, by0 - 8, bx1 + 8, by0 + 8], fill=dot_c)
        draw.text((bx0 + pad_x, by0 + pad_y - 4), badge, font=f_b, fill=(255, 255, 255, 255))

    if subtitle:
        f_s = ImageFont.truetype(FONT_HIMELODY, 56)
        draw_centered_stroke(draw, 548, subtitle, f_s, (255, 255, 255, 255), stroke_w=4, stroke_fill=(24, 24, 24, 235), shadow_offset=3)

    f_wm = ImageFont.truetype(FONT_CLEAN, 26)
    draw_centered_stroke(draw, 1660, "WOOJIN DESIGN", f_wm, (255, 255, 255, 215), stroke_w=3, stroke_fill=(18, 18, 18, 185), shadow_offset=2)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png, format="PNG")
    return out_png


def render_style4_cover(bg_photo: Path, out_png: Path) -> None:
    base = ImageOps.fit(ImageOps.exif_transpose(Image.open(bg_photo)).convert("RGB"), (WIDTH, HEIGHT), Image.Resampling.LANCZOS)
    base = ImageEnhance.Brightness(base).enhance(0.95)
    base = ImageEnhance.Contrast(base).enhance(1.07).convert("RGBA")
    comp = Image.alpha_composite(base, Image.new("RGBA", (WIDTH, HEIGHT), (14, 14, 14, 48)))
    paste_official_logo_badge(comp, lw=246, x_right=36, y_top=70)
    draw = ImageDraw.Draw(comp)

    # Pastel blue TOP 5 pill above title
    f_pill = ImageFont.truetype(FONT_HIMELODY, 56)
    ptxt = "울산 신축 무옵션 34평"
    bb = draw.textbbox((0, 0), ptxt, font=f_pill)
    pw, ph = bb[2] - bb[0] + 56, bb[3] - bb[1] + 28
    px0, py0 = (WIDTH - pw) // 2, 650
    draw.rectangle([px0, py0, px0 + pw, py0 + ph], fill=(134, 164, 232, 242))
    draw.ellipse([px0 - 8, py0 - 8, px0 + 8, py0 + 8], fill=(64, 108, 236, 255))
    draw.ellipse([px0 + pw - 8, py0 - 8, px0 + pw + 8, py0 + 8], fill=(64, 108, 236, 255))
    draw.text((px0 + 28, py0 + 10), ptxt, font=f_pill, fill=(255, 255, 255, 255))

    f_t1 = ImageFont.truetype(FONT_CAFE24, 92)
    f_t2 = ImageFont.truetype(FONT_CAFE24, 84)
    f_wm = ImageFont.truetype(FONT_CLEAN, 30)
    draw_centered_stroke(draw, 775, "입주 필수 시공 TOP 5", f_t1, (255, 226, 82, 255), stroke_w=11, shadow_offset=5)
    draw_centered_stroke(draw, 900, "저장해 두고 그대로 하세요!", f_t2, (255, 255, 255, 255), stroke_w=10, shadow_offset=5)
    draw_centered_stroke(draw, 1285, "WOOJIN DESIGN", f_wm, (255, 255, 255, 235), stroke_w=4, shadow_offset=2)
    comp.convert("RGB").save(out_png, format="PNG")


def build_style4_fast_tips(cloner: QwenVoiceCloner) -> None:
    print("\n================ [1/2] 4번 스타일: 울산 초고속 꿀템 리스트 ================")
    scenes = [
        {"id": "t00", "type": "video", "file": "KakaoTalk_20261208_101918378.mp4", "start": 0.0, "speed": 1.25,
         "badge": "신축 무옵션 34평 TOP 5", "sub": "입주 전 안 하면 후회하는 필수 시공!",
         "voice": "신축 무옵션 34평! 입주 전에 꼭 해야 할 필수 시공 다섯 가지 알려줄게!"},
        {"id": "t01", "type": "video", "file": "KakaoTalk_20261208_101905988.mp4", "start": 3.5, "speed": 1.30,
         "badge": "1. LX 디아망 · 우드 실링팬", "sub": "회벽 질감 도배에 간접조명 조합!",
         "voice": "첫 번째, LX 디아망 회벽 도배에 우드 실링팬이랑 간접조명! 거실 분위기가 확 살아나."},
        {"id": "t02", "type": "video", "file": "KakaoTalk_20261208_102006322.mp4", "start": 0.4, "speed": 1.20,
         "badge": "2. 주방 우드 홈바 카페장", "sub": "냉장고장 리폼으로 감성 홈카페 완성!",
         "voice": "두 번째, 냉장고장 리폼하면서 만든 우드 홈바 카페장! 커피 머신 올려두면 딱이야."},
        {"id": "t03", "type": "photo", "file": "KakaoTalk_20261203_154008185_20.jpg", "motion": "zoom_in",
         "badge": "3. 빌트인 인출식 팬트리", "sub": "숨은 공간까지 수납력 2배 업그레이드!",
         "voice": "세 번째, 문 열면 쏙 나오는 인출식 팬트리 서랍장! 주방 수납 걱정이 싹 사라져."},
        {"id": "t04", "type": "video", "file": "KakaoTalk_20261208_101924166.mp4", "start": 0.5, "speed": 1.25,
         "badge": "4. 원슬라이딩 · 스톤 붙박이장", "sub": "블랙 라인조명으로 호텔 드레스룸 무드!",
         "voice": "네 번째, 안방 드레스룸 투명 원 슬라이딩 중문에 블랙 라인조명과 맞춤 붙박이장!"},
        {"id": "t05", "type": "video", "file": "KakaoTalk_20261208_102122012.mp4", "start": 0.4, "speed": 1.25,
         "badge": "5. 좁은 아이방 리바트 더룸", "sub": "책상·책장·옷장 3D 일체형 맞춤가구!",
         "voice": "다섯 번째, 좁은 아이방엔 리바트 더룸 3D 맞춤가구! 책상부터 옷장까지 하나로 해결했어."},
        {"id": "t06", "type": "video", "file": "KakaoTalk_20261208_102210897.mp4", "start": 0.8, "speed": 1.25,
         "badge": "저장 필수 · 우진토탈하우징", "sub": "입주 앞두고 있다면 꼭 저장해 두세요!",
         "voice": "아치형 수납 침대까지 완벽하지? 신축 입주 앞두고 있다면 저장해 두고 상담받아 봐!"},
    ]
    render_style4_cover(PHOTO_DIR / "KakaoTalk_20261203_154008185.jpg", OUT_DIR / "cover_4번_꿀템리스트.png")

    tmp = Path(tempfile.mkdtemp(prefix="woojin_s4_"))
    stage, clips, aud, ovl = [tmp / d for d in ("src", "clips", "aud", "ovl")]
    for d in (stage, clips, aud, ovl):
        d.mkdir(parents=True, exist_ok=True)
    try:
        vmap = synth_uncut_voices(cloner, scenes, "insil_van_sig", aud, voice_speed=1.06, tail_pad_sec=0.20)
        click_wav = synth_soft_click(aud / "click.wav")
        cursor = 0.0
        audio_segs, sfx_events, rendered, timeline = [], [], [], []
        for idx, sc in enumerate(scenes):
            mp3, vdur = vmap[sc["id"]]
            cdur = round(max(1.8, vdur + 0.05), 3)
            st, en = round(cursor, 3), round(cursor + cdur, 3)
            audio_segs.append((mp3, st, cdur))
            if idx >= 1:
                sfx_events.append((click_wav, st, 0.24))
            ovl_p = make_style4_overlay(ovl / f"{sc['id']}.png", sc["badge"], sc["sub"])
            c_out = clips / f"c_{idx:02d}.mp4"
            if sc["type"] == "video":
                staged = stage_file_ascii(VIDEO_DIR / sc["file"], stage, f"v_{sc['id']}")
                src_dur = probe_media_info(staged)["duration"]
                start_t, spd = float(sc.get("start", 0.0)), float(sc.get("speed", 1.25))
                if src_dur - start_t - 0.1 < cdur * spd:
                    start_t = 0.0
                    if src_dur - 0.1 < cdur * spd:
                        spd = max(0.95, (src_dur - 0.1) / cdur)
                render_video_clip(staged, c_out, start_t, cdur, header_png=ovl_p, speed=spd)
            else:
                staged = stage_file_ascii(PHOTO_DIR / sc["file"], stage, f"i_{sc['id']}")
                render_ken_burns_clip(staged, c_out, cdur, motion=sc.get("motion", "zoom_in"), work_dir=stage, header_png=ovl_p)
            rendered.append(c_out)
            timeline.append({**sc, "start_sec": st, "end_sec": en, "duration_sec": cdur})
            cursor = en
            print(f"  {sc['id']}: {st:05.2f}s~{en:05.2f}s ({cdur:.2f}s) | {sc['badge']}")

        total_dur = round(cursor, 3)
        concat_mp4 = tmp / "concat.mp4"
        concat_video_clips(rendered, concat_mp4, tmp)
        vo_wav = tmp / "voice.wav"
        build_synced_voice_track(audio_segs, total_dur, vo_wav, sfx_events=sfx_events)
        bgm_wav = synth_soft_lofi_tips_bgm(tmp / "bgm.wav", total_dur + 1.5)

        out_bgm = OUT_DIR / "4번_초고속꿀템리스트_울산우미린.mp4"
        out_no = OUT_DIR / "4번_초고속꿀템리스트_울산우미린_nobgm.mp4"
        mux_final(concat_mp4, vo_wav, bgm_wav, tmp / "f_bgm.mp4", total_dur, bgm_vol=0.20)
        mux_final(concat_mp4, vo_wav, None, tmp / "f_no.mp4", total_dur, bgm_vol=0.0)
        shutil.copy2(tmp / "f_bgm.mp4", out_bgm)
        shutil.copy2(tmp / "f_no.mp4", out_no)
        (OUT_DIR / "4번_꿀템리스트_timeline.json").write_text(json.dumps({"total_duration_sec": total_dur, "scenes": timeline}, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[완료] 4번 스타일: {out_bgm.name} ({total_dur:.2f}s)")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ---------------------------------------------------------------------------
# BUILD 2: Style #3 — 썰·스토리 레터박스 쇼츠 (105만 벤치마크)
# ---------------------------------------------------------------------------
def make_style3_overlay(out_png: Path, sub_text: str) -> Path:
    """Pure black top (0..520) & bottom (1400..1920) letterbox + huge BlackHanSans 2-line title + official badge + bold lower sub."""
    canvas = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    # Top & bottom solid black letterbox frames
    draw.rectangle([0, 0, WIDTH, 520], fill=(0, 0, 0, 255))
    draw.rectangle([0, 1400, WIDTH, HEIGHT], fill=(0, 0, 0, 255))

    # Official 3-character Woojin logo badge top-right inside top black letterbox
    paste_official_logo_badge(canvas, lw=220, x_right=36, y_top=48)

    # Subtle top-left site tag
    f_eye = ImageFont.truetype(FONT_REGULAR, 26)
    draw.text((48, 86), "울산 우미린더시그니처 34평", font=f_eye, fill=(195, 195, 195, 235))

    # Huge 2-line BlackHanSans viral headline (Line 1 White + Line 2 Neon Yellow)
    f_hl = ImageFont.truetype(FONT_BLACKHAN, 92)
    draw_centered_stroke(draw, 240, "신축 무옵션 34평,", f_hl, (255, 255, 255, 255), stroke_w=2, stroke_fill=(0, 0, 0, 255), shadow_offset=0)
    draw_centered_stroke(draw, 355, "옵션 안 넣고 꾸몄더니?!", f_hl, (248, 255, 46, 255), stroke_w=2, stroke_fill=(0, 0, 0, 255), shadow_offset=0)

    # Crisp yellow 1-line punchy subtitle cleanly on the lower black letterbox (max contrast, never blocks video!)
    if sub_text:
        sz = 64 if len(sub_text) <= 17 else 54
        f_sub = ImageFont.truetype(FONT_BLACKHAN, sz)
        draw_centered_stroke(draw, 1455, sub_text, f_sub, (255, 238, 56, 255), stroke_w=4, stroke_fill=(0, 0, 0, 255), shadow_offset=0)

    # Clean bottom brand contact line
    f_bot = ImageFont.truetype(FONT_REGULAR, 25)
    draw_centered_stroke(draw, 1745, "우진토탈하우징 (우진인테리어디자인)  ·  051-311-0141", f_bot, (180, 180, 180, 220), stroke_w=0, shadow_offset=0)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png, format="PNG")
    return out_png


def render_style3_letterbox_clip(
    sc: dict[str, Any],
    cdur: float,
    ovl_png: Path,
    stage: Path,
    out_mp4: Path,
) -> None:
    """Place HLG-corrected video/photo centered inside the 1080x880 letterbox window (y=520..1400)."""
    box_h = 880
    sid = sc["id"]
    if sc["type"] == "video":
        staged = stage_file_ascii(VIDEO_DIR / sc["file"], stage, f"s3v_{sid}")
        info = probe_media_info(staged)
        src_dur = info["duration"]
        start_t, spd = float(sc.get("start", 0.0)), float(sc.get("speed", 1.25))
        if src_dur - start_t - 0.1 < cdur * spd:
            start_t = 0.0
            if src_dur - 0.1 < cdur * spd:
                spd = max(0.95, (src_dur - 0.1) / cdur)
        needed = cdur * spd + 0.4
        v_chain = _hdr_filter_chain(info["is_hdr"], info.get("hdr_mode", "hlg")) + [
            f"setpts=PTS/{spd:.4f}",
            f"fps={FPS}",
            f"scale={WIDTH}:{box_h}:force_original_aspect_ratio=increase,crop={WIDTH}:{box_h},setsar=1",
            f"pad={WIDTH}:{HEIGHT}:0:520:black",
            f"trim=duration={cdur:.3f},setpts=PTS-STARTPTS",
        ]
        fc = f"[0:v]{','.join(v_chain)}[vb];[vb][1:v]overlay=0:0:eof_action=repeat[vout]"
        run_ffmpeg([
            "-ss", f"{start_t:.3f}", "-t", f"{needed:.3f}", "-i", str(staged),
            "-i", str(ovl_png),
            "-filter_complex", fc,
            "-map", "[vout]", "-an",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(FPS),
            "-t", f"{cdur:.3f}",
            str(out_mp4),
        ], desc=f"s3_video_{sid}")
    else:
        staged = stage_file_ascii(PHOTO_DIR / sc["file"], stage, f"s3i_{sid}")
        im = ImageOps.fit(ImageOps.exif_transpose(Image.open(staged)).convert("RGB"), (1620, 1320), Image.Resampling.LANCZOS)
        prep = stage / f"s3i_{sid}_prep.png"
        im.save(prep)
        frames = max(1, int(round(cdur * FPS)))
        z_expr = f"1+0.08*(on/{frames})" if sc.get("motion", "zoom_in") == "zoom_in" else f"1.08-0.08*(on/{frames})"
        zp = (
            f"zoompan=z='{z_expr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={WIDTH}x{box_h}:fps={FPS},"
            f"setsar=1,pad={WIDTH}:{HEIGHT}:0:520:black,format=yuv420p"
        )
        fc = f"[0:v]{zp}[vb];[vb][1:v]overlay=0:0:eof_action=repeat[vout]"
        run_ffmpeg([
            "-i", str(prep), "-i", str(ovl_png),
            "-filter_complex", fc,
            "-map", "[vout]", "-an",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(FPS),
            "-t", f"{cdur:.3f}",
            str(out_mp4),
        ], desc=f"s3_photo_{sid}")


def render_style3_cover(bg_photo: Path, out_png: Path) -> None:
    canvas = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 255))
    mid = ImageOps.fit(ImageOps.exif_transpose(Image.open(bg_photo)).convert("RGB"), (WIDTH, 880), Image.Resampling.LANCZOS).convert("RGBA")
    canvas.paste(mid, (0, 520))
    ovl_tmp = out_png.with_name("_tmp_s3_cov.png")
    make_style3_overlay(ovl_tmp, "모델하우스보다 예뻐진 34평 반전!")
    comp = Image.alpha_composite(canvas, Image.open(ovl_tmp).convert("RGBA"))
    comp.convert("RGB").save(out_png, format="PNG")
    ovl_tmp.unlink(missing_ok=True)


def build_style3_viral_letterbox(cloner: QwenVoiceCloner) -> None:
    print("\n================ [2/2] 3번 스타일: 울산 썰·레터박스 쇼츠 ================")
    scenes = [
        {"id": "v01", "type": "video", "file": "KakaoTalk_20261208_101918378.mp4", "start": 0.0, "speed": 1.25, "sfx": "impact",
         "sub": "옵션 하나도 안 넣은 신축 34평!",
         "voice": "울산 신축 무옵션 34평, 건설사 옵션 하나도 안 넣고 직접 꾸몄습니다."},
        {"id": "v02", "type": "video", "file": "KakaoTalk_20261208_101905988.mp4", "start": 3.5, "speed": 1.30, "sfx": "whoosh",
         "sub": "LX 디아망 + 우드 실링팬 조합!",
         "voice": "거실은 LX 디아망 회벽 도배에 우드 실링팬과 라인조명으로 힘 줬고요."},
        {"id": "v03", "type": "photo", "file": "KakaoTalk_20261203_154008185.jpg", "motion": "zoom_in", "sfx": "pop",
         "sub": "냉장고장 리폼 → 우드 홈바 카페장",
         "voice": "주방은 냉장고장 리폼하면서 따뜻한 우드 홈바 카페장을 짰습니다."},
        {"id": "v04", "type": "photo", "file": "KakaoTalk_20261203_154008185_20.jpg", "motion": "zoom_out", "sfx": "pop",
         "sub": "숨겨진 인출식 팬트리 서랍장까지!",
         "voice": "문을 열면 인출식 팬트리 서랍장까지 알차게 들어가 수납력이 두 배!"},
        {"id": "v05", "type": "video", "file": "KakaoTalk_20261208_101924166.mp4", "start": 0.5, "speed": 1.25, "sfx": "whoosh",
         "sub": "드레스룸 라인조명 + 맞춤 붙박이장",
         "voice": "안방 드레스룸엔 원 슬라이딩 중문과 블랙 라인조명으로 호텔 무드 냈죠."},
        {"id": "v06", "type": "video", "file": "KakaoTalk_20261208_102122012.mp4", "start": 0.4, "speed": 1.25, "sfx": "impact",
         "sub": "진짜 반전은 좁은 아이방 리바트 더룸!",
         "voice": "진짜 반전은 좁은 아이방! 리바트 더룸 3D 가구로 책상과 옷장을 하나로 짰습니다."},
        {"id": "v07", "type": "video", "file": "KakaoTalk_20261208_102210897.mp4", "start": 0.8, "speed": 1.25, "sfx": "pop",
         "sub": "신축 옵션 vs 사제 시공, 선택은?",
         "voice": "아치형 침대까지 풀세팅! 여러분이라면 건설사 옵션 대 사제 시공, 어느 쪽인가요?"},
    ]
    render_style3_cover(PHOTO_DIR / "KakaoTalk_20261203_154008185.jpg", OUT_DIR / "cover_3번_썰레터박스.png")

    tmp = Path(tempfile.mkdtemp(prefix="woojin_s3_"))
    stage, clips, aud, ovl, sfx_dir = [tmp / d for d in ("src", "clips", "aud", "ovl", "sfx")]
    for d in (stage, clips, aud, ovl, sfx_dir):
        d.mkdir(parents=True, exist_ok=True)
    try:
        vmap = synth_uncut_voices(cloner, scenes, "staff_main", aud, voice_speed=1.05, tail_pad_sec=0.20)
        sfx_pack = generate_sfx_pack(sfx_dir)
        cursor = 0.0
        audio_segs, sfx_events, rendered, timeline = [], [], [], []
        for idx, sc in enumerate(scenes):
            mp3, vdur = vmap[sc["id"]]
            cdur = round(max(1.8, vdur + 0.05), 3)
            st, en = round(cursor, 3), round(cursor + cdur, 3)
            audio_segs.append((mp3, st, cdur))
            if sc.get("sfx") in sfx_pack:
                sfx_events.append((sfx_pack[sc["sfx"]], st, 0.24))
            ovl_p = make_style3_overlay(ovl / f"{sc['id']}.png", sc["sub"])
            c_out = clips / f"c_{idx:02d}.mp4"
            render_style3_letterbox_clip(sc, cdur, ovl_p, stage, c_out)
            rendered.append(c_out)
            timeline.append({**sc, "start_sec": st, "end_sec": en, "duration_sec": cdur})
            cursor = en
            print(f"  {sc['id']}: {st:05.2f}s~{en:05.2f}s ({cdur:.2f}s) | {sc['sub']}")

        total_dur = round(cursor, 3)
        concat_mp4 = tmp / "concat.mp4"
        concat_video_clips(rendered, concat_mp4, tmp)
        vo_wav = tmp / "voice.wav"
        build_synced_voice_track(audio_segs, total_dur, vo_wav, sfx_events=sfx_events)
        bgm_wav = synth_punchy_story_bgm(tmp / "bgm.wav", total_dur + 1.5)

        out_mp4 = OUT_DIR / "3번_썰레터박스_울산우미린.mp4"
        mux_final(concat_mp4, vo_wav, bgm_wav, tmp / "f_bgm.mp4", total_dur, bgm_vol=0.20)
        shutil.copy2(tmp / "f_bgm.mp4", out_mp4)
        (OUT_DIR / "3번_썰레터박스_timeline.json").write_text(json.dumps({"total_duration_sec": total_dur, "scenes": timeline}, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[완료] 3번 스타일: {out_mp4.name} ({total_dur:.2f}s)")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    cloner = QwenVoiceCloner()
    build_style4_fast_tips(cloner)
    build_style3_viral_letterbox(cloner)
    print("\n[전체 완료] 울산 우미린 34평 추가 2종 (4번 꿀템 리스트 + 3번 썰·레터박스) 생성 완료!")


if __name__ == "__main__":
    main()
