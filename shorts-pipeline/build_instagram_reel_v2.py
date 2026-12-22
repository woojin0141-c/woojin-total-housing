"""
@insil_van 1:1 Authentic Clone Instagram Reels Builder (v2)
Calibrated directly against @insil_van's viral Reels:
  - DITNbemhHSA (56.9만), DIcw8SrhHRQ (16.4만), DIxcgzVhTM_ (3만)

Exact @insil_van DNA matched:
  1. Voice:
     - `--voice-engine qwen`: Local GPU Qwen3-TTS cloned directly from Demucs-isolated
       @insil_van signature voice (voices/insil_van_sig/ref.wav)
     - `--voice-engine tuned`: High-pitch, snappy playful character voice fallback
  2. Typography & Zero Clutter:
     - NO corporate top tags, NO dark bottom spec boxes, NO in-video watermarks, NO outro card
     - Handwritten cute Korean font (GamjaFlower-Regular) at y ~ 64% (lower-middle),
       white fill + thin crisp black stroke + subtle drop shadow
     - Hand-drawn top section stamps (Gaegu-Bold) ONLY on key flips (3F / BEFORE / AFTER)
     - Signature @insil_van cover: Cafe24Ssurround bright yellow + thick black outline + WOOJIN DESIGN
  3. Pacing & Structure:
     - 14 snappy cuts (~2.0-2.4s/cut, ~31-35s total)
     - Includes Drive BEFORE/construction shot -> FINGER SNAP -> AFTER 2F all-black reveal
     - Outputs BOTH:
         (a) *_v2_bgm.mp4   (voice + finger-snap + bouncy cute marimba/pizzicato vlog BGM)
         (b) *_v2_nobgm.mp4 (voice + finger-snap ONLY, to attach Instagram's native '달빛 블루스')
"""
from __future__ import annotations

import argparse
import asyncio
import math
import os
import random
import re
import shutil
import struct
import subprocess
import sys
import wave
from pathlib import Path
from typing import Any

import edge_tts
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
FONTS_DIR = HERE / "fonts"
VOICES_DIR = HERE / "voices"

HERO_DIR = REPO_ROOT / "public" / "images" / "projects" / "gijang-jeonggwan-pastella-bathroom-remodeling"
DRIVE_PASTELLA_DIR = Path(r"G:\내 드라이브\woojinhome\26.07 정관파스텔라 욕실3개소")

OUT_DIR = HERE / "output" / "insil_van_pastella_33py_v2"
WORK_DIR = OUT_DIR / "_work"
DRIVE_HANDOFF = Path(r"G:\내 드라이브\woojinhome\_shorts_handoff\insil_van_reels_pastella_33py_v2")

W, H = 1080, 1920
FPS = 30

# Exact @insil_van matched fonts
FONT_SUB = FONTS_DIR / "GamjaFlower-Regular.ttf"      # Matches DIcw8SrhHRQ / DITNbemhHSA cute pen subtitle
FONT_STAMP = FONTS_DIR / "Gaegu-Bold.ttf"             # Matches DIxcgzVhTM_ BEFORE / AFTER stamp
FONT_COVER = FONTS_DIR / "Cafe24Ssurround.ttf"        # Matches @insil_van chunky rounded cover
FONT_BRAND = Path(r"C:\Users\wooji\AppData\Local\Microsoft\Windows\Fonts\Pretendard-Bold.ttf")


def run_cmd(cmd: list[str], desc: str = "") -> None:
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"Command failed ({desc}):\n{' '.join(cmd)}\n{r.stderr[-1500:]}")


def probe_duration(path: Path) -> float:
    r = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        capture_output=True, text=True, check=True,
    )
    return float(r.stdout.strip())


def resolve_img(spec: str) -> Path:
    if spec.startswith("hero:"):
        p = HERO_DIR / spec.split(":", 1)[1]
    elif spec.startswith("drive:"):
        p = DRIVE_PASTELLA_DIR / spec.split(":", 1)[1]
    else:
        p = Path(spec)
    if not p.exists():
        raise FileNotFoundError(f"Image not found: {p}")
    return p


# 14 snappy @insil_van-tempo cuts (~2.0 - 2.5s each, ~32s total)
SCENES: list[dict[str, Any]] = [
    {
        "id": "s01",
        "mode": "split",
        "img_top": "hero:after-01.webp",
        "img_bot": "hero:after-06.webp",
        "stamp": "",
        "sub": ["안녕 인실반 친구들!", "같은 집 욕실 반전 변신! Let's go!"],
        "voice": "안녕 인실반 친구들! 같은 집 욕실 반전 변신! 렛츠 고!",
        "motion": "zoom_in",
        "sfx": None,
    },
    {
        "id": "s02",
        "mode": "single",
        "img": "hero:after-01.webp",
        "stamp": "3F YELLOW",
        "sub": ["먼저 3층 아이들 욕실!", "상큼한 노랑 모자이크로 포인트 줬어!"],
        "voice": "먼저 삼층 아이들 욕실! 상큼한 노랑 모자이크로 포인트 줬어!",
        "motion": "zoom_in",
        "sfx": None,
    },
    {
        "id": "s03",
        "mode": "single",
        "img": "drive:정관파스텔라 욕실인테리어 (9).jpg",
        "stamp": "",
        "sub": ["라우체 세면대에 코인 수전,", "거울까지 톤 맞춰서 깔끔하게!"],
        "voice": "라우체 세면대에 코인 수전, 거울까지 톤 맞춰서 깔끔하게!",
        "motion": "pan_right",
        "sfx": None,
    },
    {
        "id": "s04",
        "mode": "single",
        "img": "drive:정관파스텔라 욕실인테리어 (5).jpg",
        "stamp": "",
        "sub": ["수납장은 하늘색 맞춤장!", "변기는 아메리칸스탠다드 자동개폐야!"],
        "voice": "수납장은 하늘색 맞춤장! 변기는 아메리칸 스탠다드 자동 개폐야!",
        "motion": "zoom_out",
        "sfx": None,
    },
    {
        "id": "s05",
        "mode": "single",
        "img": "hero:after-04.webp",
        "stamp": "",
        "sub": ["하부는 600각 포세린 타일로", "물때 걱정까지 완벽하게 끝냈어!"],
        "voice": "하부는 육백각 포세린 타일로 물때 걱정까지 완벽하게 끝냈어!",
        "motion": "pan_left",
        "sfx": None,
    },
    {
        "id": "s06",
        "mode": "single",
        "img": "drive:KakaoTalk_20260905_142614357_07.jpg",
        "stamp": "BEFORE",
        "sub": ["근데 2층은... 엘베 없는 계단으로", "타일 다 날라서 시공했거든?"],
        "voice": "근데 이층은, 엘리베이터 없는 계단으로 타일 다 날라서 시공했거든?",
        "motion": "zoom_in",
        "sfx": None,
    },
    {
        "id": "s07",
        "mode": "single",
        "img": "hero:after-06.webp",
        "stamp": "AFTER",
        "sub": ["완전 180도 반전!", "5성급 올블랙 호텔로 바꿨어!"],
        "voice": "완전 백팔십도 반전! 오성급 올블랙 호텔로 바꿨어!",
        "motion": "zoom_in",
        "sfx": "snap",
    },
    {
        "id": "s08",
        "mode": "single",
        "img": "drive:정관파스텔라 2층 욕실인테리어 (17).jpg",
        "stamp": "AFTER",
        "sub": ["욕조도 기성품 말고,", "600각 포세린으로 직접 조적했어!"],
        "voice": "욕조도 기성품 말고, 육백각 포세린으로 직접 조적했어!",
        "motion": "pan_right",
        "sfx": None,
    },
    {
        "id": "s09",
        "mode": "single",
        "img": "drive:정관파스텔라 2층 욕실인테리어 (7).jpg",
        "stamp": "",
        "sub": ["블랙 매립 수전에, 코너는 전부", "45도 졸리컷 칼각 마감!"],
        "voice": "블랙 매립 수전에, 코너는 전부 사십오도 졸리컷 칼각 마감!",
        "motion": "zoom_in",
        "sfx": None,
    },
    {
        "id": "s10",
        "mode": "single",
        "img": "drive:정관파스텔라 2층 욕실인테리어 (13).jpg",
        "stamp": "",
        "sub": ["1000mm 3색 LED 거울이라", "분위기 따라 조명 색도 바뀌어!"],
        "voice": "천밀리 삼색 엘이디 거울이라 분위기 따라 조명 색도 바뀌어!",
        "motion": "zoom_out",
        "sfx": "pop",
    },
    {
        "id": "s11",
        "mode": "single",
        "img": "drive:정관파스텔라 2층 욕실인테리어 (4).jpg",
        "stamp": "",
        "sub": ["은은한 웜톤 조명 켜면", "진짜 고급 호텔 스파 느낌이지?"],
        "voice": "은은한 웜톤 조명 켜면 진짜 고급 호텔 스파 느낌이지?",
        "motion": "pan_left",
        "sfx": None,
    },
    {
        "id": "s12",
        "mode": "single",
        "img": "drive:KakaoTalk_20260905_142614357_04.jpg",
        "stamp": "",
        "sub": ["꺾인 벽면도 버리지 않고,", "삼각형 맞춤장 쏙 넣었어!"],
        "voice": "꺾인 벽면도 버리지 않고, 삼각형 맞춤장 쏙 넣었어!",
        "motion": "zoom_in",
        "sfx": None,
    },
    {
        "id": "s13",
        "mode": "single",
        "img": "drive:KakaoTalk_20260905_142614357_05.jpg",
        "stamp": "",
        "sub": ["힘펠 휴젠트 환풍기에,", "블랙 자동변기까지 완벽 조합!"],
        "voice": "힘펠 휴젠트 환풍기에, 블랙 자동변기까지 완벽 조합!",
        "motion": "zoom_out",
        "sfx": None,
    },
    {
        "id": "s14",
        "mode": "split",
        "img_top": "hero:after-01.webp",
        "img_bot": "hero:after-07.webp",
        "stamp": "",
        "sub": ["위층 노랑 vs 아래층 올블랙!", "자재 리스트 궁금하면 댓글에 '궁금해요'!"],
        "voice": "위층 노랑 대 아래층 올블랙! 자재 리스트 궁금하면 댓글에 궁금해요 남겨줘!",
        "motion": "zoom_in",
        "sfx": "snap",
    },
]


# ---------------------------------------------------------------------------
# 1. VOICE GENERATION (Qwen3-TTS Cloned @insil_van OR Playful High-Pitch Tuned)
# ---------------------------------------------------------------------------
def generate_voices_qwen(voice_profile: str = "insil_van_sig", speed: float = 1.12) -> list[tuple[Path, float]]:
    """Use local GTX 1660 Ti GPU Qwen3-TTS cloned directly from real @insil_van Reels."""
    import json
    import torch
    import soundfile as sf
    from qwen_tts import Qwen3TTSModel

    prof_path = VOICES_DIR / voice_profile / "profile.json"
    if not prof_path.exists():
        raise FileNotFoundError(f"Voice profile not found: {prof_path}")
    prof = json.loads(prof_path.read_text(encoding="utf-8"))
    ref_wav = prof["ref_wav"]
    ref_text = prof["ref_text"]

    device = "cuda:0" if torch.cuda.is_available() else "cpu"
    # GTX 1660 Ti (Turing sm_75): float16 overflows Qwen3-TTS logits -> NaN; float32 fits 0.6B easily (~2.6GB VRAM)
    dtype = torch.float32
    model_id = "Qwen/Qwen3-TTS-12Hz-0.6B-Base"
    print(f"      Loading {model_id} on {device} ({dtype})...")
    model = Qwen3TTSModel.from_pretrained(model_id, device_map=device, dtype=dtype)
    prompt_items = model.create_voice_clone_prompt(ref_audio=ref_wav, ref_text=ref_text)

    results: list[tuple[Path, float]] = []
    for sc in SCENES:
        raw_wav = WORK_DIR / f"{sc['id']}_qwen_raw.wav"
        out_mp3 = WORK_DIR / f"{sc['id']}_voice.mp3"
        wavs, sr = model.generate_voice_clone(
            text=sc["voice"],
            language="Korean",
            voice_clone_prompt=prompt_items,
        )
        sf.write(str(raw_wav), wavs[0], sr)

        # Clean trim + gentle snappy tempo matching @insil_van's fast lively rhythm
        af = (
            "silenceremove=start_periods=1:start_silence=0.03:start_threshold=-40dB,"
            "areverse,silenceremove=start_periods=1:start_silence=0.03:start_threshold=-40dB,areverse,"
            f"atempo={speed:.3f},highpass=f=90,loudnorm=I=-15:TP=-1.5:LRA=9"
        )
        run_cmd(
            ["ffmpeg", "-y", "-i", str(raw_wav), "-af", af, "-ar", "48000", "-ac", "2", "-c:a", "libmp3lame", "-q:a", "2", str(out_mp3)],
            desc=f"qwen_post_{sc['id']}",
        )
        dur = max(1.65, probe_duration(out_mp3) + 0.14)
        results.append((out_mp3, dur))
        print(f"      ✓ {sc['id']} voice ({dur:.2f}s): {sc['voice'][:28]}...")
    return results


async def _gen_one_edge(text: str, raw_mp3: Path) -> None:
    # Fast lively Korean base voice
    comm = edge_tts.Communicate(text, voice="ko-KR-SunHiNeural", rate="+22%", pitch="+18Hz")
    await comm.save(str(raw_mp3))


def generate_voices_tuned() -> list[tuple[Path, float]]:
    """Fast fallback: lively high-pitched playful character voice matching TikTok/CapCut vibe."""
    results: list[tuple[Path, float]] = []
    for sc in SCENES:
        raw_mp3 = WORK_DIR / f"{sc['id']}_edge_raw.mp3"
        out_mp3 = WORK_DIR / f"{sc['id']}_voice.mp3"
        asyncio.run(_gen_one_edge(sc["voice"], raw_mp3))
        # Slight playful pitch/formant lift (1.13x) + tempo compensate + bright EQ
        af = (
            "silenceremove=start_periods=1:start_silence=0.03:start_threshold=-40dB,"
            "areverse,silenceremove=start_periods=1:start_silence=0.03:start_threshold=-40dB,areverse,"
            "asetrate=48000*1.12,aresample=48000,atempo=0.95,"
            "equalizer=f=2800:t=q:w=1.2:g=3,loudnorm=I=-15:TP=-1.5:LRA=9"
        )
        run_cmd(
            ["ffmpeg", "-y", "-i", str(raw_mp3), "-af", af, "-ar", "48000", "-ac", "2", "-c:a", "libmp3lame", "-q:a", "2", str(out_mp3)],
            desc=f"tuned_post_{sc['id']}",
        )
        dur = max(1.65, probe_duration(out_mp3) + 0.14)
        results.append((out_mp3, dur))
    return results


# ---------------------------------------------------------------------------
# 2. CUTE BOUNCY MARIMBA / PIZZICATO VLOG BGM + CRISP FINGER SNAP SFX
# ---------------------------------------------------------------------------
def synth_cute_vlog_bgm(out_wav: Path, duration_sec: float, sr: int = 48000) -> None:
    """
    Synthesize a cheerful, bouncy cute vlog BGM (marimba + pizzicato pluck + soft bass, 124 BPM)
    matching the exact playful upbeat feel of '달빛 블루스 • 귀여운 아기 고양이의 하루'.
    """
    bpm = 124.0
    beat = 60.0 / bpm
    step = beat / 2.0  # 8th note
    n_samples = int((duration_sec + 1.0) * sr)
    buf_l = [0.0] * n_samples
    buf_r = [0.0] * n_samples

    # Bright playful C-major / F-major / G-major cute pentatonic loop (16 steps = 2 bars)
    # MIDI notes: C5=72, D5=74, E5=76, G5=79, A5=81, C6=84
    melody = [
        76, None, 79, 81,  79, None, 76, 72,
        74, None, 76, 79,  76, None, None, None,
        81, None, 84, 81,  79, None, 76, 79,
        74, 76, 79, None,  72, None, None, None,
    ]
    bass = [
        48, None, None, None,  55, None, None, None,  # C3 - G3
        53, None, None, None,  55, None, None, None,  # F3 - G3
        57, None, None, None,  53, None, None, None,  # A3 - F3
        55, None, 55, None,    48, None, None, None,  # G3 - C3
    ]
    chords = [
        (60, 64, 67), (60, 64, 67), (65, 69, 72), (67, 71, 74),
        (69, 72, 76), (65, 69, 72), (67, 71, 74), (60, 64, 67),
    ]

    def midi_hz(m: int) -> float:
        return 440.0 * (2.0 ** ((m - 69) / 12.0))

    total_steps = int(duration_sec / step) + 2
    for s in range(total_steps):
        t0 = s * step
        i0 = int(t0 * sr)
        idx = s % len(melody)

        # 1) Cute woody marimba melody pluck
        m = melody[idx]
        if m is not None:
            f = midi_hz(m)
            note_len = int(0.24 * sr)
            pan_l, pan_r = (0.58, 0.42) if (s % 2 == 0) else (0.42, 0.58)
            for k in range(note_len):
                pos = i0 + k
                if pos >= n_samples:
                    break
                tt = k / sr
                env = math.exp(-tt * 14.0) * (1.0 - math.exp(-tt * 350.0))
                # Marimba tone: fundamental + subtle 4th harmonic click
                val = 0.24 * env * (
                    math.sin(2.0 * math.pi * f * tt)
                    + 0.22 * math.sin(2.0 * math.pi * f * 4.0 * tt) * math.exp(-tt * 35.0)
                )
                buf_l[pos] += val * pan_l
                buf_r[pos] += val * pan_r

        # 2) Bouncy pizzicato bass
        b = bass[idx]
        if b is not None:
            f = midi_hz(b)
            note_len = int(0.32 * sr)
            for k in range(note_len):
                pos = i0 + k
                if pos >= n_samples:
                    break
                tt = k / sr
                env = math.exp(-tt * 9.5) * (1.0 - math.exp(-tt * 220.0))
                val = 0.22 * env * (math.sin(2.0 * math.pi * f * tt) + 0.30 * math.sin(2.0 * math.pi * f * 2.0 * tt))
                buf_l[pos] += val * 0.5
                buf_r[pos] += val * 0.5

        # 3) Off-beat ukulele/pizzicato chord chop (every 2 steps on off-beat)
        if s % 4 == 2:
            ch = chords[(s // 4) % len(chords)]
            note_len = int(0.16 * sr)
            for k in range(note_len):
                pos = i0 + k
                if pos >= n_samples:
                    break
                tt = k / sr
                env = math.exp(-tt * 18.0) * (1.0 - math.exp(-tt * 300.0))
                val = 0.0
                for cm in ch:
                    val += math.sin(2.0 * math.pi * midi_hz(cm) * tt)
                val *= 0.065 * env
                buf_l[pos] += val * 0.55
                buf_r[pos] += val * 0.45

        # 4) Soft cute shaker tick on off-beats
        if s % 2 == 1:
            sh_len = int(0.035 * sr)
            rng = random.Random(s * 97 + 13)
            for k in range(sh_len):
                pos = i0 + k
                if pos >= n_samples:
                    break
                tt = k / sr
                env = math.exp(-tt * 85.0)
                val = 0.035 * env * (rng.random() * 2.0 - 1.0)
                buf_l[pos] += val * 0.45
                buf_r[pos] += val * 0.55

    # Gentle fade in/out + pack 16-bit stereo WAV
    fade_in = int(0.25 * sr)
    fade_out = int(1.2 * sr)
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


def synth_snap_sfx(out_wav: Path, kind: str = "snap", sr: int = 48000) -> None:
    """Crisp finger-snap ('딱!') or cute bubble pop SFX."""
    dur = 0.16
    n = int(dur * sr)
    rng = random.Random(42 if kind == "snap" else 99)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for i in range(n):
            t = i / sr
            if kind == "snap":
                # Sharp broadband crack + 2.4kHz resonant finger-snap body
                crack = (rng.random() * 2.0 - 1.0) * math.exp(-t * 140.0)
                body = math.sin(2.0 * math.pi * 2450.0 * t) * math.exp(-t * 58.0)
                low = math.sin(2.0 * math.pi * 850.0 * t) * math.exp(-t * 95.0)
                val = 0.65 * (0.55 * crack + 0.45 * body + 0.25 * low)
            else:
                # Cute upward bubble pop
                f = 480.0 + 1800.0 * (t / dur)
                val = 0.48 * math.sin(2.0 * math.pi * f * t) * math.exp(-t * 36.0)
            s16 = int(max(-0.95, min(0.95, val)) * 32767)
            frames += struct.pack("<hh", s16, s16)
        wf.writeframes(frames)


# ---------------------------------------------------------------------------
# 3. IMAGE & ZERO-CLUTTER @insil_van OVERLAY RENDERING
# ---------------------------------------------------------------------------
def load_and_grade(img_path: Path, target_w: int, target_h: int) -> Image.Image:
    im = ImageOps.exif_transpose(Image.open(img_path)).convert("RGB")
    src_ratio = im.width / im.height
    dst_ratio = target_w / target_h
    if src_ratio > dst_ratio:
        new_w = int(im.height * dst_ratio)
        left = (im.width - new_w) // 2
        im = im.crop((left, 0, left + new_w, im.height))
    else:
        new_h = int(im.width / dst_ratio)
        top = (im.height - new_h) // 2
        im = im.crop((0, top, im.width, top + new_h))
    im = im.resize((target_w, target_h), Image.Resampling.LANCZOS)
    # Clean bright natural Instagram tone (no heavy dark vignette!)
    im = ImageEnhance.Brightness(im).enhance(1.03)
    im = ImageEnhance.Contrast(im).enhance(1.04)
    im = ImageEnhance.Color(im).enhance(1.05)
    return im


def make_split_canvas(top_path: Path, bot_path: Path, target_w: int, target_h: int) -> Image.Image:
    half = target_h // 2
    canvas = Image.new("RGB", (target_w, target_h), (255, 255, 255))
    canvas.paste(load_and_grade(top_path, target_w, half), (0, 0))
    canvas.paste(load_and_grade(bot_path, target_w, target_h - half), (0, half))
    draw = ImageDraw.Draw(canvas)
    draw.line([(0, half), (target_w, half)], fill=(255, 255, 255), width=6)
    return canvas


def draw_outlined_centered(
    draw: ImageDraw.ImageDraw,
    y: int,
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: tuple[int, int, int, int],
    stroke_w: int = 4,
    stroke_fill: tuple[int, int, int, int] = (0, 0, 0, 240),
    shadow_offset: tuple[int, int] = (2, 3),
) -> int:
    bbox = draw.textbbox((0, 0), text, font=font, stroke_width=stroke_w)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    x = (W - tw) // 2
    if shadow_offset != (0, 0):
        draw.text(
            (x + shadow_offset[0], y + shadow_offset[1]),
            text, font=font,
            fill=(0, 0, 0, 120),
            stroke_width=stroke_w, stroke_fill=(0, 0, 0, 120),
        )
    draw.text((x, y), text, font=font, fill=fill, stroke_width=stroke_w, stroke_fill=stroke_fill)
    return th


def build_insil_van_overlay(sc: dict[str, Any], out_png: Path) -> None:
    """
    100% Authentic @insil_van Minimal Overlay:
      - NO top brand badges, NO bottom dark spec pills, NO in-video watermarks, NO outro box!
      - ONLY cute handwritten subtitle (GamjaFlower-Regular) at y ~ 64% (1210px)
      - Optional hand-drawn top BEFORE/AFTER/3F stamp (Gaegu-Bold) on key flips
    """
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(ov)

    # 1) Optional hand-drawn BEFORE / AFTER stamp (matches DIxcgzVhTM_ exactly!)
    stamp = sc.get("stamp", "")
    if stamp:
        f_stamp = ImageFont.truetype(str(FONT_STAMP), 76)
        draw_outlined_centered(
            draw, y=215, text=stamp, font=f_stamp,
            fill=(255, 255, 255, 252), stroke_w=3, stroke_fill=(0, 0, 0, 150),
            shadow_offset=(2, 3),
        )

    # 2) Signature @insil_van cute handwritten subtitle at lower-middle (~64% height)
    f_sub = ImageFont.truetype(str(FONT_SUB), 56)
    lines = sc["sub"]
    y_cursor = 1225 if len(lines) == 2 else 1260
    for line in lines:
        th = draw_outlined_centered(
            draw, y=y_cursor, text=line, font=f_sub,
            fill=(255, 255, 255, 255),
            stroke_w=4,
            stroke_fill=(0, 0, 0, 245),
            shadow_offset=(2, 4),
        )
        y_cursor += th + 18

    ov.save(out_png)


def render_scene_clip(sc: dict[str, Any], dur: float, out_mp4: Path) -> None:
    # Overscan canvas (1240x2204) for smooth lively Ken Burns motion
    cw, ch = 1240, 2204
    base_png = WORK_DIR / f"{sc['id']}_base.png"
    ov_png = WORK_DIR / f"{sc['id']}_ov.png"

    if sc["mode"] == "split":
        im = make_split_canvas(resolve_img(sc["img_top"]), resolve_img(sc["img_bot"]), cw, ch)
    else:
        im = load_and_grade(resolve_img(sc["img"]), cw, ch)
    im.save(base_png)
    build_insil_van_overlay(sc, ov_png)

    frames = max(12, int(round(dur * FPS)))
    motion = sc["motion"]
    if motion == "zoom_in":
        z_expr = f"1.0+0.075*(on/{frames})"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = "ih/2-(ih/zoom/2)"
    elif motion == "zoom_out":
        z_expr = f"1.075-0.075*(on/{frames})"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = "ih/2-(ih/zoom/2)"
    elif motion == "pan_right":
        z_expr = "1.06"
        x_expr = f"(iw-iw/zoom)*0.25 + (iw-iw/zoom)*0.50*(on/{frames})"
        y_expr = "ih/2-(ih/zoom/2)"
    else:
        z_expr = "1.06"
        x_expr = f"(iw-iw/zoom)*0.75 - (iw-iw/zoom)*0.50*(on/{frames})"
        y_expr = "ih/2-(ih/zoom/2)"

    fc = (
        f"[0:v]zoompan=z='{z_expr}':x='{x_expr}':y='{y_expr}':d={frames}:s={W}x{H}:fps={FPS},"
        f"format=rgba[bg];"
        f"[1:v]format=rgba[ov];"
        f"[bg][ov]overlay=0:0:shortest=1,format=yuv420p[v]"
    )
    run_cmd(
        [
            "ffmpeg", "-y",
            "-loop", "1", "-i", str(base_png),
            "-loop", "1", "-i", str(ov_png),
            "-filter_complex", fc,
            "-map", "[v]",
            "-t", f"{dur:.3f}",
            "-r", str(FPS),
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-pix_fmt", "yuv420p",
            str(out_mp4),
        ],
        desc=f"render_{sc['id']}",
    )


def build_signature_cover(out_png: Path) -> None:
    """@insil_van Signature Cover: Cafe24Ssurround bright yellow + thick black outline + WOOJIN DESIGN."""
    bg = make_split_canvas(resolve_img("hero:after-01.webp"), resolve_img("hero:after-06.webp"), W, H).convert("RGBA")
    # Subtle readability band in middle
    shade = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    for y in range(620, 1280):
        dist = abs(y - 950) / 330.0
        a = int(115 * max(0.0, 1.0 - dist * dist))
        sd.line([(0, y), (W, y)], fill=(0, 0, 0, a))
    bg = Image.alpha_composite(bg, shade)
    draw = ImageDraw.Draw(bg)

    f_title = ImageFont.truetype(str(FONT_COVER), 98)
    f_sub = ImageFont.truetype(str(FONT_COVER), 84)
    f_small = ImageFont.truetype(str(FONT_SUB), 52)
    f_brand = ImageFont.truetype(str(FONT_BRAND), 34)

    # Classic @insil_van alternating warm yellow + white chunky outlined typography
    draw_outlined_centered(
        draw, y=735, text="같은 집 욕실 맞냐고?!", font=f_title,
        fill=(255, 224, 72, 255), stroke_w=12, stroke_fill=(18, 18, 18, 255), shadow_offset=(0, 7),
    )
    draw_outlined_centered(
        draw, y=870, text="3층 노랑 vs 2층 올블랙", font=f_sub,
        fill=(255, 255, 255, 255), stroke_w=11, stroke_fill=(18, 18, 18, 255), shadow_offset=(0, 7),
    )
    draw_outlined_centered(
        draw, y=1005, text="부산 정관파스텔라 33평 반전 욕실!", font=f_small,
        fill=(255, 244, 195, 255), stroke_w=5, stroke_fill=(18, 18, 18, 245), shadow_offset=(2, 4),
    )
    draw_outlined_centered(
        draw, y=1205, text="WOOJIN DESIGN", font=f_brand,
        fill=(255, 255, 255, 245), stroke_w=4, stroke_fill=(15, 15, 15, 220), shadow_offset=(0, 3),
    )
    bg.convert("RGB").save(out_png, quality=96)


def write_caption(out_txt: Path) -> None:
    caption = """안녕 인실반 친구들! 👷‍♂️✨
같은 집 욕실 맞냐고?! 위층은 상큼한 노랑, 아래층은 5성급 올블랙 호텔! Let's go 🛁

엘리베이터 없는 4층 타운하우스(부산 기장 정관파스텔라 33평)에
600각 포세린 타일 전부 계단으로 인력 양중해서 완성한 반전 욕실 2개소야!

✔️ 3층 아이들 욕실 (옐로우 감성)
• 600각 포세린 + 노랑 모자이크 타일 투톤
• 라우체 세면대 & 코인 수전 + 라운드 거울
• 하늘색 맞춤 수납장 + 아메리칸스탠다드 자동개폐 변기

✔️ 2층 메인 욕실 (올블랙 호텔)
• 600각 포세린 직접 제작 조적욕조 & 동일 타일 세면대
• 블랙 매립 수전 + 전 구간 45° 졸리컷 칼각 마감
• 1000mm 3색 LED 거울 + 힘펠 휴젠트 복합환풍기
• 꺾인 벽면 삼각형 맞춤장 + 아메리칸스탠다드 블랙 자동변기

👉 여기 들어간 타일·수전·도기 자재 리스트 궁금하면
댓글에 '궁금해요' 남겨줘! DM으로 바로 보내줄게 💬

📌 부산 사상구 강변대로 570, D동 7호 (부산건축자재판매단지 1F 도소매 · 2F 쇼룸)
📞 무료 실측·쇼룸 예약: 051-311-0141
🔗 포트폴리오: 프로필 링크 (woojin-total-housing.pages.dev)

#부산인테리어 #우진디자인 #인실반 #우진토탈하우징 #정관인테리어 #기장인테리어 #부산욕실리모델링 #조적욕조 #블랙욕실 #포세린타일욕실 #타운하우스인테리어 #인테리어실무
"""
    out_txt.write_text(caption.strip() + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="@insil_van 1:1 Authentic Clone Reels Builder v2")
    parser.add_argument("--style", default=None, help="스타일 프리셋 ID (styles/<id>.json, 예: insilvan_vlog)")
    parser.add_argument("--voice-engine", choices=["qwen", "tuned"], default=None)
    parser.add_argument("--voice-profile", default=None)
    parser.add_argument("--speed", type=float, default=None)
    parser.add_argument("--reuse-voices", action="store_true", help="Reuse existing _work/sXX_voice.mp3 files for fast visual re-render")
    args = parser.parse_args()

    global FONT_SUB, FONT_STAMP, FONT_COVER
    from style_manager import load_style, resolve_font_path
    st = load_style(args.style)
    if st.get("fonts", {}).get("subtitle"):
        FONT_SUB = resolve_font_path(st["fonts"]["subtitle"])
    if st.get("fonts", {}).get("stamp"):
        FONT_STAMP = resolve_font_path(st["fonts"]["stamp"])
    if st.get("fonts", {}).get("cover_title"):
        FONT_COVER = resolve_font_path(st["fonts"]["cover_title"])
    voice_engine = args.voice_engine or ("qwen" if st["voice"].get("engine") == "qwen" else "tuned")
    voice_profile = args.voice_profile or st["voice"].get("profile", "insil_van_sig")
    speed = args.speed if args.speed is not None else float(st["voice"].get("speed", 1.03))

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    WORK_DIR.mkdir(parents=True, exist_ok=True)

    print(f"[1/5] Generating voice (style={st['id']}, engine={voice_engine}, profile={voice_profile}, reuse={args.reuse_voices})...")
    if args.reuse_voices and all((WORK_DIR / f"{sc['id']}_voice.mp3").exists() for sc in SCENES):
        voice_tracks = []
        for sc in SCENES:
            mp3 = WORK_DIR / f"{sc['id']}_voice.mp3"
            dur = max(1.65, probe_duration(mp3) + 0.14)
            voice_tracks.append((mp3, dur))
        print("      ✓ Reused all 14 existing cloned voice clips!")
    elif voice_engine == "qwen":
        voice_tracks = generate_voices_qwen(voice_profile, speed=speed)
    else:
        voice_tracks = generate_voices_tuned()

    total_dur = sum(d for _, d in voice_tracks)
    print(f"      Total Reel duration: {total_dur:.2f}s across {len(SCENES)} snappy cuts (avg {total_dur/len(SCENES):.2f}s/cut)")

    print("[2/5] Rendering 14 zero-clutter @insil_van 1080x1920 30fps clips...")
    clip_paths: list[Path] = []
    for sc, (_, dur) in zip(SCENES, voice_tracks):
        clip = WORK_DIR / f"{sc['id']}_clip.mp4"
        render_scene_clip(sc, dur, clip)
        clip_paths.append(clip)
        print(f"      ✓ {sc['id']} ({dur:.2f}s)")

    concat_txt = WORK_DIR / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{p.as_posix()}'" for p in clip_paths), encoding="utf-8")
    video_only = WORK_DIR / "video_only.mp4"
    run_cmd(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(video_only)], "concat_video")

    print("[3/5] Mixing BOTH (A) Voice+SFX+Cute BGM AND (B) Voice+SFX Only (for Instagram native audio)...")
    # Build padded per-scene voice track aligned to exact clip timestamps
    sfx_snap = WORK_DIR / "sfx_snap.wav"
    sfx_pop = WORK_DIR / "sfx_pop.wav"
    synth_snap_sfx(sfx_snap, "snap")
    synth_snap_sfx(sfx_pop, "pop")

    bgm_wav = WORK_DIR / "cute_vlog_bgm.wav"
    synth_cute_vlog_bgm(bgm_wav, total_dur)

    # Assemble voice + SFX timeline using adelay
    inputs: list[str] = []
    fparts: list[str] = []
    mix_labels: list[str] = []
    t_cursor = 0.0
    in_idx = 0

    for sc, (v_mp3, dur) in zip(SCENES, voice_tracks):
        delay_ms = int(round(t_cursor * 1000))
        inputs += ["-i", str(v_mp3)]
        fparts.append(f"[{in_idx}:a]adelay={delay_ms}|{delay_ms},volume=1.18[v{in_idx}]")
        mix_labels.append(f"[v{in_idx}]")
        in_idx += 1

        if sc.get("sfx"):
            sfx_file = sfx_snap if sc["sfx"] == "snap" else sfx_pop
            sfx_ms = max(0, delay_ms - 40)
            inputs += ["-i", str(sfx_file)]
            fparts.append(f"[{in_idx}:a]adelay={sfx_ms}|{sfx_ms},volume=0.85[s{in_idx}]")
            mix_labels.append(f"[s{in_idx}]")
            in_idx += 1

        t_cursor += dur

    # Mix A: Voice + SFX only (for Instagram native '달빛 블루스' audio!)
    nobgm_m4a = WORK_DIR / "master_nobgm.m4a"
    fc_nobgm = (
        ";".join(fparts)
        + f";{''.join(mix_labels)}amix=inputs={len(mix_labels)}:normalize=0:dropout_transition=0,"
        f"alimiter=limit=0.95,atrim=0:{total_dur:.3f}[out]"
    )
    run_cmd(
        ["ffmpeg", "-y"] + inputs + ["-filter_complex", fc_nobgm, "-map", "[out]", "-ar", "48000", "-ac", "2", "-c:a", "aac", "-b:a", "192k", str(nobgm_m4a)],
        "mix_nobgm",
    )

    # Mix B: Voice + SFX + Bouncy Cute Marimba BGM
    bgm_m4a = WORK_DIR / "master_bgm.m4a"
    run_cmd(
        [
            "ffmpeg", "-y",
            "-i", str(nobgm_m4a),
            "-i", str(bgm_wav),
            "-filter_complex",
            f"[0:a]volume=1.0[vo];[1:a]volume=0.28,afade=t=out:st={max(0.5, total_dur-1.2):.2f}:d=1.2[bg];"
            f"[vo][bg]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[out]",
            "-map", "[out]", "-ar", "48000", "-ac", "2", "-c:a", "aac", "-b:a", "192k",
            str(bgm_m4a),
        ],
        "mix_bgm",
    )

    # Mux final MP4s
    final_bgm = OUT_DIR / "insil_van_pastella_33py_v2_bgm.mp4"
    final_nobgm = OUT_DIR / "insil_van_pastella_33py_v2_nobgm.mp4"
    for audio_src, dst_mp4 in [(bgm_m4a, final_bgm), (nobgm_m4a, final_nobgm)]:
        run_cmd(
            [
                "ffmpeg", "-y",
                "-i", str(video_only),
                "-i", str(audio_src),
                "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "copy", "-c:a", "copy",
                "-movflags", "+faststart",
                "-shortest",
                str(dst_mp4),
            ],
            f"mux_{dst_mp4.name}",
        )

    # Save 20s audio verification sample & 4 frame captures for QA
    run_cmd(["ffmpeg", "-y", "-i", str(final_bgm), "-t", "20", "-vn", "-c:a", "libmp3lame", "-b:a", "128k", str(WORK_DIR / "qa_audio_bgm.mp3")], "qa_aud")
    for idx, ts in [(1, 0.8), (2, 3.5), (3, 12.2), (4, 14.5), (5, max(1.0, total_dur - 1.2))]:
        run_cmd(["ffmpeg", "-y", "-ss", f"{ts:.2f}", "-i", str(final_bgm), "-frames:v", "1", str(WORK_DIR / f"qa_frame_{idx:02d}.png")], f"qa_f{idx}")

    print("[4/5] Building @insil_van signature cover & caption...")
    cover_png = OUT_DIR / "cover_insil_van_pastella_33py_v2.png"
    caption_txt = OUT_DIR / "instagram_caption_v2.txt"
    build_signature_cover(cover_png)
    write_caption(caption_txt)

    print("[5/5] Syncing all v2 deliverables to Google Drive...")
    if DRIVE_HANDOFF.parent.exists():
        DRIVE_HANDOFF.mkdir(parents=True, exist_ok=True)
        for p in [final_bgm, final_nobgm, cover_png, caption_txt]:
            shutil.copy2(p, DRIVE_HANDOFF / p.name)
        print(f"      ✓ Synced to: {DRIVE_HANDOFF}")

    print("\n=== V2 DONE! ===")
    print(f"BGM Reel    : {final_bgm} ({total_dur:.2f}s, {final_bgm.stat().st_size/1024/1024:.2f} MB)")
    print(f"No-BGM Reel : {final_nobgm} ({total_dur:.2f}s, {final_nobgm.stat().st_size/1024/1024:.2f} MB)")
    print(f"Cover       : {cover_png}")
    print(f"Caption     : {caption_txt}")


if __name__ == "__main__":
    main()
