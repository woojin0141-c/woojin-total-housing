r"""
우진토탈하우징 (우진인테리어디자인) 3분 롱폼 v4.2 마스터 파이프라인
====================================================================
「우진토탈하우징 맞춤 설계·시공 시스템」 (180초 · 5막 · 38컷)
- AE급 모션그래픽·VFX 엔진 (`ae_vfx_renderer.mjs`: Headless Chrome 30fps CDP + SVG/Canvas + FFmpeg)
- 나노바나나 FX 매트 3종 (픽셀 정합 블루프린트 스캔 와이프) + 16:9 아웃페인팅 2종
- Gemini TTS 1.08x 고정 + 전 문장 끝 0.30초 무음 패딩 + 1:1 실측 WAV 싱크
- 4막 다큐멘터리 BGM 자동 덕킹 + 키프레임 ±1프레임 정밀 4종 SFX
- 7.0+ Mbps / 150+ MB 고화질 H.264 인코딩 + 품질 게이트 + 시각 검수 시트 + 드라이브 동기화
"""
from __future__ import annotations

import datetime as dt
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from typing import Any

import imageio_ffmpeg
import numpy as np
from dotenv import load_dotenv
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
OUT_DIR = Path(r"D:\숏츠\_longform\2026-12-26_woojin-design-system-v4-3min")
FX_DIR = OUT_DIR / "assets_fx_plates"
THUMB_WORK = OUT_DIR / "thumbnail_work"
DRIVE_WOOJIN_ROOT = Path(r"G:\내 드라이브\woojinhome")
DRIVE_UPLOAD_DIR = DRIVE_WOOJIN_ROOT / "_영상편집_프로젝트" / "리바트더룸자료" / "완성본_롱폼_2026-12-26"
DRIVE_HANDOFF_DIR = DRIVE_WOOJIN_ROOT / "_shorts_handoff" / "_longform" / "2026-12-26_woojin-design-system-v4-3min"

if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from gemini_tts import synth_gemini_tts_voices
from media_utils import run_ffmpeg
from sns_safety_guard import enforce_hashtag_hygiene, run_youtube_quality_gate

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
FPS = 30
SR = 48000
VOICE_SPEED = 1.08   # STRICTLY 1.08x (1.22x banned!)
SENTENCE_PAD_SEC = 0.30


def load_all_env() -> None:
    for p in (HERE / ".env", REPO_ROOT / ".env", REPO_ROOT / "woojin-blog-studio" / ".env"):
        if p.exists():
            load_dotenv(p, override=False)


def _wav_duration(p: Path) -> float:
    with wave.open(str(p), "rb") as wf:
        return wf.getnframes() / float(wf.getframerate() or 1)


def _read_wav_mono_48k(p: Path) -> np.ndarray:
    """Decode any audio file to float32 mono 48kHz via FFmpeg."""
    proc = subprocess.run(
        [FFMPEG, "-hide_banner", "-loglevel", "error", "-i", str(p),
         "-f", "f32le", "-acodec", "pcm_f32le", "-ac", "1", "-ar", str(SR), "pipe:1"],
        capture_output=True, check=True,
    )
    return np.frombuffer(proc.stdout, dtype=np.float32).copy()


def _write_stereo_wav(path: Path, left: np.ndarray, right: np.ndarray) -> None:
    n = min(len(left), len(right))
    inter = np.empty(n * 2, dtype=np.float32)
    inter[0::2] = np.clip(left[:n], -0.98, 0.98)
    inter[1::2] = np.clip(right[:n], -0.98, 0.98)
    pcm = (inter * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def _pad_and_trim_wav(src_wav: Path, out_wav: Path, pad_after: float = SENTENCE_PAD_SEC,
                      max_dur: float | None = None, fixed_dur: float | None = None) -> float:
    """Trim leading/trailing dead air gently, apply exact pad_after, optional mild tempo cap if > max_dur."""
    # First measure raw wav
    raw_dur = _wav_duration(src_wav)
    if fixed_dur is not None:
        # Used for 1.20s ultra-short kinetic hooks ("기성 책상,", "기성 침대,")
        target_speech = max(0.55, fixed_dur - 0.18)
        tempo = max(0.92, min(1.35, raw_dur / target_speech)) if raw_dur > target_speech else 1.0
        af = (
            f"atempo={tempo:.4f},"
            f"apad=whole_dur={fixed_dur:.4f},"
            f"atrim=0:{fixed_dur:.4f},aresample={SR}"
        )
        run_ffmpeg(["-y", "-i", str(src_wav), "-af", af, "-ac", "1", "-ar", str(SR), str(out_wav)], desc=f"fit_{out_wav.stem}")
        return fixed_dur

    target_total = raw_dur + pad_after
    tempo = 1.0
    if max_dur is not None and target_total > max_dur:
        # Enforce strict <= max_dur (5.40s) for still/FX cuts so <= 5.5s gate NEVER fails
        desired_speech = max(1.0, max_dur - pad_after - 0.05)
        tempo = min(1.30, max(1.0, raw_dur / desired_speech))
        target_total = (raw_dur / tempo) + pad_after

    af = f"atempo={tempo:.4f},apad=pad_dur={pad_after:.3f},aresample={SR}"
    if max_dur is not None:
        af += f",atrim=0:{max_dur:.4f}"
    run_ffmpeg(["-y", "-i", str(src_wav), "-af", af, "-ac", "1", "-ar", str(SR), str(out_wav)], desc=f"pad_{out_wav.stem}")
    return _wav_duration(out_wav)


# ============================================================================
# 1. Luxury 4-Act Architectural Documentary BGM + 4 Bespoke AE SFX Synthesizer
# ============================================================================
def _make_sfx(kind: str) -> np.ndarray:
    """High-end refined sound design (sub_swish, laser_scan, ui_tick, slider_sweep) at 48kHz mono."""
    if kind == "sub_swish":
        dur = 0.42
        t = np.linspace(0, dur, int(SR * dur), endpoint=False, dtype=np.float32)
        env = np.sin(np.pi * (t / dur)) ** 1.4
        f_sweep = 140.0 * np.exp(-3.8 * t) + 38.0
        phase = 2 * np.pi * np.cumsum(f_sweep) / SR
        sub = np.sin(phase) * env * 0.58
        rng = np.random.default_rng(101)
        noise = rng.standard_normal(len(t)).astype(np.float32)
        # Smooth low-pass air whoosh
        k = np.ones(24, dtype=np.float32) / 24.0
        air = np.convolve(noise, k, mode="same") * env * 0.24
        return (sub + air).astype(np.float32)

    if kind == "laser_scan":
        dur = 1.65
        t = np.linspace(0, dur, int(SR * dur), endpoint=False, dtype=np.float32)
        env = np.sin(np.pi * (t / dur)) ** 0.85
        f1 = 520.0 + 480.0 * (t / dur)
        f2 = 1040.0 + 720.0 * (t / dur)
        ph1 = 2 * np.pi * np.cumsum(f1) / SR
        ph2 = 2 * np.pi * np.cumsum(f2) / SR
        shimmer = (0.20 * np.sin(ph1) + 0.11 * np.sin(ph2) + 0.06 * np.sin(2 * np.pi * 1760 * t)) * env
        # Gentle crystal pulse modulation
        mod = 0.72 + 0.28 * np.sin(2 * np.pi * 12.0 * t)
        return (shimmer * mod * 0.55).astype(np.float32)

    if kind == "ui_tick":
        dur = 0.16
        t = np.linspace(0, dur, int(SR * dur), endpoint=False, dtype=np.float32)
        env = np.exp(-32.0 * t)
        sig = (0.48 * np.sin(2 * np.pi * 1320.0 * t) + 0.24 * np.sin(2 * np.pi * 2640.0 * t)) * env
        return (sig * 0.52).astype(np.float32)

    if kind == "slider_sweep":
        dur = 0.55
        t = np.linspace(0, dur, int(SR * dur), endpoint=False, dtype=np.float32)
        env = np.sin(np.pi * (t / dur)) ** 1.2
        rng = np.random.default_rng(202)
        air = np.convolve(rng.standard_normal(len(t)).astype(np.float32), np.ones(18) / 18.0, mode="same")
        tone = np.sin(2 * np.pi * (380.0 + 260.0 * t) * t) * 0.18
        return ((air * 0.22 + tone) * env * 0.55).astype(np.float32)

    return np.zeros(int(SR * 0.1), dtype=np.float32)


def synth_4act_documentary_bgm(total_sec: float, act_times: list[float]) -> tuple[np.ndarray, np.ndarray]:
    """
    Calm, refined high-end architectural documentary BGM (48kHz stereo):
      Act 1 (00:00~00:22): Minimalist dark pulse + tension felt piano (D minor)
      Act 2 (00:22~01:02): Precision architectural Rhodes + muted pluck groove (F major / D minor9)
      Act 3 (01:02~02:35): Warm sunlit Scandinavian guitar/Rhodes + gentle warm pad (C major9 / Am9)
      Act 4 (02:35~03:00): Uplifting confident resolution chord swell (Fmaj9 -> Cmaj9)
    """
    n = int(round(total_sec * SR))
    t = np.linspace(0, total_sec, n, endpoint=False, dtype=np.float32)
    left = np.zeros(n, dtype=np.float32)
    right = np.zeros(n, dtype=np.float32)

    # Chord progression per 4-second bar across the 3-minute arc
    # Frequencies in Hz: warm voicings
    chords_act1 = [[146.83, 220.00, 261.63, 329.63], [130.81, 196.00, 246.94, 329.63]]  # Dm9, Cmaj7
    chords_act2 = [[174.61, 220.00, 261.63, 329.63], [146.83, 220.00, 261.63, 349.23],
                   [196.00, 246.94, 293.66, 392.00], [164.81, 246.94, 293.66, 392.00]]  # Fmaj7, Dm7, G6, Em7
    chords_act3 = [[130.81, 196.00, 246.94, 293.66, 329.63], [110.00, 164.81, 220.00, 261.63, 329.63],
                   [174.61, 220.00, 261.63, 329.63, 392.00], [196.00, 246.94, 293.66, 329.63, 392.00]]
    chords_act4 = [[174.61, 220.00, 261.63, 329.63, 440.00], [130.81, 196.00, 261.63, 329.63, 392.00]]

    a2, a3, a4 = act_times[1], act_times[2], act_times[4]
    bar_sec = 4.0
    num_bars = int(math.ceil(total_sec / bar_sec))

    for b in range(num_bars):
        b_start = b * bar_sec
        i0 = int(b_start * SR)
        i1 = min(n, int((b_start + bar_sec) * SR))
        if i0 >= n:
            break
        blen = i1 - i0
        lt = np.linspace(0, blen / SR, blen, endpoint=False, dtype=np.float32)

        if b_start < a2:
            ch = chords_act1[b % len(chords_act1)]
            mood = 1
        elif b_start < a3:
            ch = chords_act2[b % len(chords_act2)]
            mood = 2
        elif b_start < a4:
            ch = chords_act3[b % len(chords_act3)]
            mood = 3
        else:
            ch = chords_act4[b % len(chords_act4)]
            mood = 4

        # Warm electric piano / soft architectural pad
        pad_env = np.minimum(1.0, lt / 0.35) * np.exp(-0.28 * lt)
        bar_l = np.zeros(blen, dtype=np.float32)
        bar_r = np.zeros(blen, dtype=np.float32)
        for idx, f in enumerate(ch):
            # Subtle stereo detune for studio width
            s_l = np.sin(2 * np.pi * (f * 0.999) * lt) + 0.16 * np.sin(2 * np.pi * (2 * f) * lt) * np.exp(-1.4 * lt)
            s_r = np.sin(2 * np.pi * (f * 1.001) * lt) + 0.16 * np.sin(2 * np.pi * (2 * f) * lt) * np.exp(-1.4 * lt)
            w = 0.085 if idx == 0 else 0.055
            bar_l += s_l * pad_env * w
            bar_r += s_r * pad_env * w

        # Gentle warm sub-bass on beat 1 & beat 3
        bass_f = ch[0] * 0.5
        for beat in (0.0, 2.0):
            bi = int(beat * SR)
            bd = min(blen - bi, int(1.6 * SR))
            if bd > 0:
                bt = np.linspace(0, bd / SR, bd, endpoint=False, dtype=np.float32)
                benv = np.minimum(1.0, bt / 0.04) * np.exp(-1.3 * bt)
                bsig = np.sin(2 * np.pi * bass_f * bt) * benv * 0.14
                bar_l[bi:bi + bd] += bsig
                bar_r[bi:bi + bd] += bsig

        # Refined minimalist marimba/felt arpeggio pulse (8th notes in Act 2/3, quarter notes in Act 1/4)
        step = 0.5 if mood in (2, 3) else 1.0
        n_steps = int(bar_sec / step)
        for st_i in range(n_steps):
            si = int(st_i * step * SR)
            sd = min(blen - si, int(0.45 * SR))
            if sd > 0:
                pt = np.linspace(0, sd / SR, sd, endpoint=False, dtype=np.float32)
                nf = ch[(st_i + 1) % len(ch)] * (2.0 if st_i % 2 == 1 else 1.0)
                penv = np.minimum(1.0, pt / 0.008) * np.exp(-7.5 * pt)
                psig = (np.sin(2 * np.pi * nf * pt) + 0.2 * np.sin(2 * np.pi * 2 * nf * pt)) * penv * 0.045
                pan = 0.35 if st_i % 2 == 0 else 0.65
                bar_l[si:si + sd] += psig * (1.0 - pan * 0.5)
                bar_r[si:si + sd] += psig * (0.5 + pan * 0.5)

        left[i0:i1] += bar_l
        right[i0:i1] += bar_r

    # Smooth fade in/out
    fi = min(n, int(0.8 * SR))
    fo = min(n, int(2.2 * SR))
    left[:fi] *= np.linspace(0, 1, fi, dtype=np.float32)
    right[:fi] *= np.linspace(0, 1, fi, dtype=np.float32)
    left[-fo:] *= np.linspace(1, 0, fo, dtype=np.float32)
    right[-fo:] *= np.linspace(1, 0, fo, dtype=np.float32)
    return left, right


# ============================================================================
# 2. 38-Scene 5-Act Master Blueprint (Woojin 75% / Livart The Room <= 25%)
# ============================================================================
def build_v4_storyboard() -> list[dict[str, Any]]:
    dr_lib_root = DRIVE_WOOJIN_ROOT / "_영상편집_프로젝트" / "리바트더룸자료" / "더룸 서재"
    dr_lib = dr_lib_root / "자료"
    dr_boy = DRIVE_WOOJIN_ROOT / "25.11더룸솔루션 정관해모로_남아방"
    dr_girl = DRIVE_WOOJIN_ROOT / "25.11 더룸솔루션 정관해모로_여중학생방"
    dr_yeonsan = DRIVE_WOOJIN_ROOT / "26.06 연산파크시티 34평_더룸"
    dr_garak = DRIVE_WOOJIN_ROOT / "26.05 가락타운 더룸"
    pub = REPO_ROOT / "public" / "images"
    pub_proj = pub / "projects"

    def _p(*cands: Path) -> str:
        for p in cands:
            if p.exists():
                return str(p)
        raise FileNotFoundError(f"Missing required asset: {cands[0]}")

    # Real 4K DJI Horizontal Rec.709 Videos
    v_boy_tour = _p(dr_boy / "DJI_20251029134718_0011_D.MP4")
    v_boy_ceo = _p(dr_boy / "DJI_20251029122605_0008_D.MP4")
    v_girl_pan = _p(dr_girl / "DJI_20251029124222_0012_D.MP4")
    v_yeon_tour = _p(dr_yeonsan / "영상" / "DJI_20260103134601_0027_D.MP4")
    v_garak_desk = _p(dr_garak / "영상" / "DJI_20260501110600_0048_D.MP4")
    v_garak_cab = _p(dr_garak / "영상" / "DJI_20260501110738_0049_D.MP4")

    # Nano Banana Verified FX Plates (pixel-locked blueprints + 16:9 outpainting)
    bp_jeonggwan = _p(FX_DIR / "bp_01_jeonggwan_desk.png")
    bp_yeonsan = _p(FX_DIR / "bp_02_yeonsan_readinghouse.png")
    bp_changwon = _p(FX_DIR / "bp_03_changwon_fullwall.png")
    outpaint_swatches = _p(FX_DIR / "outpaint_01_material_swatches_16x9.png")
    outpaint_changwon = _p(FX_DIR / "outpaint_02_changwon_fullwall_16x9.png")

    scenes: list[dict[str, Any]] = [
        # =================== CH 01 (00:00~00:22) 훅 & 문제 제기 ===================
        {
            "id": "s01", "ch": "01", "chTitle": "2~3평 작은 방, 기성 가구가 실패하는 이유",
            "chLabel": "01 · PROBLEM & HOOK",
            "renderMode": "full", "fxType": "kinetic_hook", "fixedDur": 1.20,
            "imagePath": _p(dr_boy / "더룸솔루션_우진인테리어 디자인 (94).JPG"),
            "hookWord": "기성 책상", "tiltDir": 1.5, "hideSubtitle": True,
            "sfxCue": {"kind": "sub_swish", "offsetSec": 0.0},
            "voice": "기성 책상,",
        },
        {
            "id": "s02", "ch": "01", "chLabel": "01 · PROBLEM & HOOK",
            "renderMode": "full", "fxType": "kinetic_hook", "fixedDur": 1.20,
            "imagePath": _p(pub_proj / "gimhae-samgye-gusan-ipark-kids-room" / "before-02.webp"),
            "hookWord": "기성 침대", "tiltDir": -1.5, "hideSubtitle": True,
            "sfxCue": {"kind": "sub_swish", "offsetSec": 0.0},
            "voice": "기성 침대,",
        },
        {
            "id": "s03", "ch": "01", "chLabel": "01 · BLUEPRINT TO REAL",
            "renderMode": "overlay", "fxType": "scan_wipe_video",
            "videoPath": v_boy_tour, "videoStartSec": 1.5, "videoSpeed": 1.05,
            "blueprintPath": bp_jeonggwan, "scanStartSec": 0.22, "scanDurSec": 1.95,
            "sfxCue": {"kind": "laser_scan", "offsetSec": 0.22},
            "subtitle": "2~3평 작은 방, 가구만 새로 산다고\n절대 넓어지지 않습니다.",
            "voice": "2~3평 작은 방, 가구만 새로 산다고 절대 넓어지지 않습니다.",
        },
        {
            "id": "s04", "ch": "01", "chLabel": "", "hideChrome": True, "hideSubtitle": True,
            "renderMode": "full", "fxType": "title_bumper", "fixedDur": 1.80,
            "transOut": "light_leak",
            "sfxCue": {"kind": "sub_swish", "offsetSec": 0.05},
            "voice": "",
        },
        {
            "id": "s05", "ch": "01", "chLabel": "01 · DESIGN PRECISION",
            "renderMode": "overlay", "fxType": "overlay_video", "transIn": "whip_left",
            "videoPath": v_yeon_tour, "videoStartSec": 16.0, "videoSpeed": 1.08,
            "sfxCue": {"kind": "sub_swish", "offsetSec": 0.0},
            "subtitle": "좁은 방의 성패는 제품이 아니라,",
            "voice": "좁은 방의 성패는 제품이 아니라,",
        },
        {
            "id": "s06", "ch": "01", "chLabel": "01 · DESIGN PRECISION",
            "renderMode": "overlay", "fxType": "overlay_video", "transIn": "whip_right",
            "videoPath": v_boy_ceo, "videoStartSec": 5.0, "videoSpeed": 1.05,
            "subtitle": "1mm 단위의 공간 설계와 현장 마감에서 갈립니다.",
            "voice": "1밀리미터 단위의 공간 설계와 현장 마감에서 갈립니다.",
        },
        {
            "id": "s07", "ch": "01", "chLabel": "01 · 3D VS REAL",
            "renderMode": "full", "fxType": "slider_wipe",
            "leftImagePath": _p(dr_lib / "0102.jpg"), "rightImagePath": _p(dr_yeonsan / "IMG_6629.jpeg"),
            "leftLabel": "사전 3D 설계 시안", "rightLabel": "연산 파크시티 실준공",
            "sfxCue": {"kind": "slider_sweep", "offsetSec": 0.55},
            "subtitle": "우진토탈하우징이 설계부터 완공까지\n오차 없이 만들어내는",
            "voice": "우진토탈하우징이 설계부터 완공까지 오차 없이 만들어내는",
        },
        {
            "id": "s08", "ch": "01", "chLabel": "01 · SYSTEM OVERVIEW",
            "renderMode": "overlay", "fxType": "overlay_video", "transOut": "light_leak",
            "videoPath": v_girl_pan, "videoStartSec": 4.0, "videoSpeed": 1.06,
            "subtitle": "맞춤 제작 시스템을 3분 안에 정확히 보여드리겠습니다.",
            "voice": "맞춤 제작 시스템을 3분 안에 정확히 보여드리겠습니다.",
        },

        # =================== CH 02 (00:22~01:02) 우진의 3단계 설계 시스템 ===================
        {
            "id": "s09", "ch": "02", "chTitle": "우진토탈하우징 3단계 맞춤 설계 시스템 (쇼룸·실측·3D)",
            "chLabel": "02 · STEP 01 SHOWROOM",
            "renderMode": "full", "fxType": "parallax", "rackFocus": True, "panDir": 1, "transIn": "light_leak",
            "imagePath": _p(pub / "showroom-materials.webp"),
            "stepBadge": {"kicker": "STEP 01 · MATERIAL MATCHING", "title": "사상구 1층 건자재 · 2층 상담 쇼룸", "w": 440},
            "sfxCue": {"kind": "ui_tick", "offsetSec": 0.15},
            "subtitle": "1단계는 부산 사상구 1층 건자재 매장과\n2층 상담 쇼룸입니다.",
            "voice": "1단계는 부산 사상구 1층 건자재 매장과 2층 상담 쇼룸입니다.",
        },
        {
            "id": "s10", "ch": "02", "chLabel": "02 · STEP 01 MATERIAL",
            "renderMode": "full", "fxType": "parallax", "rackFocus": True, "panDir": -1,
            "imagePath": outpaint_swatches,
            "subtitle": "LX 디아망 벽지·현대L&C 보닥필름·가구 컬러를\n실물로 한 번에 매칭합니다.",
            "voice": "LX 디아망 벽지, 현대L&C 보닥필름, 가구 컬러를 실물로 한 번에 매칭합니다.",
        },
        {
            "id": "s11", "ch": "02", "chLabel": "02 · STEP 02 LASER MEASURE",
            "renderMode": "overlay", "fxType": "overlay_video", "transIn": "whip_left",
            "videoPath": v_boy_tour, "videoStartSec": 18.0, "videoSpeed": 1.05,
            "stepBadge": {"kicker": "STEP 02 · 1MM PRECISION", "title": "현장 레이저 정밀 실측", "w": 360},
            "dimensionLines": [
                {"p1": [260, 195], "p2": [1460, 195], "label": "천장 보 1mm 수평 체크", "accent": "#38BDF8", "delaySec": 0.35},
                {"p1": [1460, 220], "p2": [1460, 820], "label": "벽체 수직 오차 보정", "accent": "#F59E0B", "delaySec": 0.70},
            ],
            "sfxCue": {"kind": "laser_scan", "offsetSec": 0.35},
            "subtitle": "2단계는 1mm 현장 실측으로\n벽면 기울기와 천장 보를 먼저 잡습니다.",
            "voice": "2단계는 1밀리미터 현장 실측으로 벽면 기울기와 천장 보를 먼저 잡습니다.",
        },
        {
            "id": "s12", "ch": "02", "chLabel": "02 · STEP 02 INTERFERENCE",
            "renderMode": "full", "fxType": "parallax", "panDir": 1,
            "imagePath": _p(dr_boy / "더룸솔루션_우진인테리어 디자인 (45).JPG"),
            # HUD Callout #1 (non-consecutive)
            "hudCallout": {
                "target": [680, 520], "elbow": [860, 340], "labelPos": [920, 340], "boxW": 370,
                "title": "창턱·배관·방문 간섭 사전 계산", "sub": "개폐 반경 · 콘센트 위치 1mm 반영", "accent": "#38BDF8", "delaySec": 0.42
            },
            "sfxCue": {"kind": "ui_tick", "offsetSec": 0.42},
            "subtitle": "창턱 높이, 방문 개폐 반경, 콘센트와\n에어컨 배관 간섭까지 착공 전 계산합니다.",
            "voice": "창턱 높이, 방문 개폐 반경, 콘센트와 에어컨 배관 간섭까지 착공 전에 계산합니다.",
        },
        {
            "id": "s13", "ch": "02", "chLabel": "02 · STEP 03 3D VERIFICATION",
            "renderMode": "full", "fxType": "slider_wipe",
            "leftImagePath": _p(pub_proj / "busan-nfqs-conference-room-public" / "after-01.webp"),
            "rightImagePath": _p(pub_proj / "busan-nfqs-conference-room-public" / "cover.webp"),
            "leftLabel": "국립수산물품질관리원 3D", "rightLabel": "관공서 실제 완공",
            "stepBadge": {"kicker": "STEP 03 · 3D SIMULATION", "title": "관공서·주거 사전 3D 검증", "w": 390},
            "sfxCue": {"kind": "slider_sweep", "offsetSec": 0.55},
            "subtitle": "3단계는 국립수산물품질관리원부터 아파트까지\n검증된 사전 3D 시뮬레이션입니다.",
            "voice": "3단계는 국립수산물품질관리원부터 아파트까지 검증된 3D 시뮬레이션입니다.",
        },
        {
            "id": "s14", "ch": "02", "chLabel": "02 · STEP 03 FAMILY SIGN-OFF",
            "renderMode": "full", "fxType": "parallax", "panDir": -1, "transOut": "light_leak",
            "imagePath": _p(pub_proj / "gimhae-samgye-gusan-ipark-kids-room" / "after-02.webp"),
            "subtitle": "부모님과 아이가 조명과 수납 분할을\n눈으로 100% 확정한 뒤 제작합니다.",
            "voice": "부모님과 아이가 조명과 수납 분할을 눈으로 100퍼센트 확정한 뒤 제작합니다.",
        },
        {
            "id": "s15", "ch": "02", "chLabel": "02 · ZERO REWORK",
            "renderMode": "overlay", "fxType": "overlay_video", "transIn": "light_leak",
            "videoPath": v_garak_desk, "videoStartSec": 12.0, "videoSpeed": 1.05,
            "subtitle": "도면 오차를 착공 전에 끝내기 때문에\n현장 재시공이 발생하지 않습니다.",
            "voice": "도면 오차를 착공 전에 끝내기 때문에 현장 재시공이 발생하지 않습니다.",
        },

        # =================== CH 03 (01:02~01:32) 검증된 하드웨어 결합 (리바트 더룸 초압축) ===================
        {
            "id": "s16", "ch": "03", "chTitle": "검증된 정품 하드웨어 결합 · 현대리바트 더룸 모듈",
            "chLabel": "03 · HARDWARE MODULE",
            "renderMode": "full", "fxType": "parallax", "panDir": 1, "partnerBadge": True,
            "imagePath": _p(dr_lib_root / "KakaoTalk_20250501_154712306.jpg"),
            "sfxCue": {"kind": "ui_tick", "offsetSec": 0.25},
            "subtitle": "이 정밀한 설계 위에 결합하는 모듈이\n공식 파트너 현대리바트 더룸입니다.",
            "voice": "이 정밀한 설계 위에 결합하는 모듈이 공식 파트너 현대리바트 더룸입니다.",
        },
        {
            "id": "s17", "ch": "03", "chLabel": "03 · MINI LIBRARY 4K",
            "renderMode": "overlay", "fxType": "scan_wipe_video",
            "videoPath": v_yeon_tour, "videoStartSec": 6.0, "videoSpeed": 1.05,
            "blueprintPath": bp_yeonsan, "scanStartSec": 0.25, "scanDurSec": 2.0,
            "sfxCue": {"kind": "laser_scan", "offsetSec": 0.25},
            "subtitle": "초등 미니도서관은 3D 설계 그대로\n포근한 부클레 독서 아지트가 되고,",
            "voice": "초등 미니도서관은 3D 설계 그대로 포근한 부클레 독서 아지트가 되고,",
        },
        {
            "id": "s18", "ch": "03", "chLabel": "03 · STUDY CAFE 3D",
            "renderMode": "full", "fxType": "parallax", "panDir": -1, "transIn": "whip_left",
            "imagePath": _p(dr_lib / "큰방2.png"),
            "sfxCue": {"kind": "sub_swish", "offsetSec": 0.0},
            "subtitle": "중고등과 성인 방은 집중력을 높이는\n스터디카페 모듈로 구성합니다.",
            "voice": "중고등과 성인 방은 집중력을 높이는 스터디카페 모듈로 구성합니다.",
        },
        {
            "id": "s19", "ch": "03", "chLabel": "03 · HARDWARE QUALITY",
            "renderMode": "overlay", "fxType": "overlay_video", "transIn": "whip_right",
            "videoPath": v_boy_tour, "videoStartSec": 118.0, "videoSpeed": 1.05,
            # HUD Callout #2 (non-consecutive)
            "hudCallout": {
                "target": [960, 430], "elbow": [1160, 270], "labelPos": [1220, 270], "boxW": 340,
                "title": "무선 간접 LED · 유압 댐퍼", "sub": "눈 편안한 조도 · 손 끼임 방지", "accent": "#F59E0B", "delaySec": 0.42
            },
            "sfxCue": {"kind": "ui_tick", "offsetSec": 0.42},
            "subtitle": "간접 조명과 유압 댐퍼, 깊은 서랍까지\n실사용 내구성이 탄탄합니다.",
            "voice": "간접 조명과 유압 댐퍼, 깊은 서랍까지 실사용 내구성이 탄탄합니다.",
        },
        {
            "id": "s20", "ch": "03", "chLabel": "03 · E0 & 3YR WARRANTY",
            "renderMode": "full", "fxType": "parallax", "panDir": 1,
            "imagePath": _p(dr_lib / "작은방1.png"),
            "rollingMetrics": [
                {"staticVal": "E0", "label": "전 구간 친환경 보드", "accent": "#34D399"},
                {"targetNum": 3, "suffix": "년 A/S", "label": "업계 최초 무상 보증", "accent": "#38BDF8"},
                {"targetNum": 1, "suffix": "mm", "label": "현장 레이저 정밀 설계", "accent": "#F59E0B"},
            ],
            "sfxCue": {"kind": "ui_tick", "offsetSec": 0.28},
            "subtitle": "전 구간 친환경 E0 보드와\n업계 최초 3년 무상 A/S가 기본입니다.",
            "voice": "전 구간 친환경 E0 보드와 업계 최초 3년 무상 A/S가 기본입니다.",
        },
        {
            "id": "s21", "ch": "03", "chLabel": "03 · CUSTOM REDESIGN",
            "renderMode": "overlay", "fxType": "overlay_video", "transOut": "light_leak",
            "videoPath": v_boy_ceo, "videoStartSec": 26.0, "videoSpeed": 1.06,
            "subtitle": "단순 패키지 조립이 아니라 집 구조에 맞춰\n팬트리·조명·도배까지 재설계합니다.",
            "voice": "단순 패키지 조립이 아니라 집 구조에 맞춰 팬트리, 조명, 도배까지 재설계합니다.",
        },

        # =================== CH 04 (01:32~02:35) 시공력 증명 (4K 실물 투어 + HUD 해부) ===================
        {
            "id": "s22", "ch": "04", "chTitle": "시공력 증명 · 부산·창원·울산 4K 실물 투어 & 마감 해부",
            "chLabel": "04 · SITE 01 정관 한진해모로",
            "renderMode": "overlay", "fxType": "overlay_video", "transIn": "light_leak",
            "videoPath": v_boy_tour, "videoStartSec": 52.0, "videoSpeed": 1.05,
            # HUD Callout #3 (non-consecutive)
            "hudCallout": {
                "target": [640, 560], "elbow": [840, 330], "labelPos": [900, 330], "boxW": 350,
                "title": "창가 1mm 밀착 L자 책상", "sub": "부산 정관 한진해모로 39평 남아방", "accent": "#38BDF8", "delaySec": 0.42
            },
            "sfxCue": {"kind": "ui_tick", "offsetSec": 0.42},
            "subtitle": "부산 정관 한진해모로 남아방,\n창가 라인에 1mm로 맞춘 L자 책상입니다.",
            "voice": "부산 정관 한진해모로 남아방, 창가 라인에 1밀리미터로 맞춘 L자 책상입니다.",
        },
        {
            "id": "s23", "ch": "04", "chLabel": "04 · SITE 01 3-TIER DRAWER",
            "renderMode": "overlay", "fxType": "overlay_video",
            "videoPath": v_boy_ceo, "videoStartSec": 34.0, "videoSpeed": 1.05,
            "subtitle": "붙박이장 내부는 깊은 3단 서랍과 행거로\n사계절 옷을 빈틈없이 수납합니다.",
            "voice": "붙박이장 내부는 깊은 3단 서랍과 행거로 사계절 옷을 빈틈없이 수납합니다.",
        },
        {
            "id": "s24", "ch": "04", "chLabel": "04 · SITE 01 DAMPER DETAIL",
            "renderMode": "overlay", "fxType": "overlay_video",
            "videoPath": v_boy_tour, "videoStartSec": 198.0, "videoSpeed": 1.05,
            # HUD Callout #4 (non-consecutive)
            "hudCallout": {
                "target": [1280, 540], "elbow": [1080, 320], "labelPos": [1020, 320], "boxW": 330,
                "title": "소프트 유압 댐퍼 플랩장", "sub": "부드러운 닫힘 · 모서리 안전 라운딩", "accent": "#F59E0B", "delaySec": 0.42
            },
            "sfxCue": {"kind": "ui_tick", "offsetSec": 0.42},
            "subtitle": "머리맡 플랩장은 부드럽게 닫히는 유압 댐퍼로\n아이 안전까지 세밀하게 챙겼습니다.",
            "voice": "머리맡 플랩장은 부드럽게 닫히는 유압 댐퍼로 아이 안전까지 세밀하게 챙겼습니다.",
        },
        {
            "id": "s25", "ch": "04", "chLabel": "04 · SITE 01 GIRL ROOM B/A",
            "renderMode": "full", "fxType": "slider_wipe",
            "leftImagePath": _p(dr_girl / "1.jpg"), "rightImagePath": _p(dr_girl / "2.jpg"),
            "leftLabel": "BEFORE · 빈 작은방", "rightLabel": "AFTER · 여중학생방 완공",
            "sfxCue": {"kind": "slider_sweep", "offsetSec": 0.55},
            "subtitle": "바로 옆 여중학생 방도 텅 빈 공간에서\n완전히 다른 방으로 변신했습니다.",
            "voice": "바로 옆 여중학생 방도 텅 빈 공간에서 완전히 다른 방으로 변신했습니다.",
        },
        {
            "id": "s26", "ch": "04", "chLabel": "04 · SITE 01 GIRL ROOM 4K",
            "renderMode": "overlay", "fxType": "overlay_video", "transIn": "whip_left",
            "videoPath": v_girl_pan, "videoStartSec": 28.0, "videoSpeed": 1.06,
            # HUD Callout #5 (non-consecutive)
            "hudCallout": {
                "target": [920, 440], "elbow": [1120, 280], "labelPos": [1180, 280], "boxW": 350,
                "title": "파스텔 핑크 · 대형 타공보드", "sub": "책상·간접조명·북가이드 일체 마감", "accent": "#38BDF8", "delaySec": 0.42
            },
            "sfxCue": {"kind": "ui_tick", "offsetSec": 0.42},
            "subtitle": "파스텔 핑크 포인트장과 대형 타공보드로\n학습과 취향을 모두 담았고,",
            "voice": "파스텔 핑크 포인트장과 대형 타공보드로 학습과 취향을 모두 담았고,",
        },
        {
            "id": "s27", "ch": "04", "chLabel": "04 · SITE 01 UNDER-BED STORAGE",
            "renderMode": "overlay", "fxType": "overlay_video",
            "videoPath": v_girl_pan, "videoStartSec": 12.0, "videoSpeed": 1.06,
            "subtitle": "매트리스 아래 전체를 계절 옷과 캐리어가\n들어가는 대형 수납장으로 살렸습니다.",
            "voice": "매트리스 아래 전체를 계절 옷과 캐리어가 들어가는 대형 수납장으로 살렸습니다.",
        },
        {
            "id": "s28", "ch": "04", "chLabel": "04 · SITE 02 연산 더샵파크시티",
            "renderMode": "full", "fxType": "parallax", "panDir": 1,
            "imagePath": _p(dr_yeonsan / "IMG_6640.jpeg"),
            # HUD Callout #6 (non-consecutive)
            "hudCallout": {
                "target": [1480, 490], "elbow": [1220, 300], "labelPos": [1160, 300], "boxW": 350,
                "title": "도어 안쪽 숨은 전신거울", "sub": "부산 연산 더샵파크시티 34평", "accent": "#38BDF8", "delaySec": 0.42
            },
            "sfxCue": {"kind": "ui_tick", "offsetSec": 0.42},
            "subtitle": "연산 더샵파크시티는 3D와 똑같이 완성하고\n도어 안에 전신거울을 숨겼습니다.",
            "voice": "연산 더샵파크시티는 3D와 똑같이 완성하고 도어 안에 전신거울을 숨겼습니다.",
        },
        {
            "id": "s29", "ch": "04", "chLabel": "04 · SITE 03 창원 프리빌리지 33평",
            "renderMode": "full", "fxType": "scan_wipe_image",
            "imagePath": outpaint_changwon, "blueprintPath": bp_changwon,
            "scanStartSec": 0.25, "scanDurSec": 2.15,
            "sfxCue": {"kind": "laser_scan", "offsetSec": 0.25},
            "subtitle": "창원 프리빌리지 33평, 거실 기둥에 맞춘\n1mm 풀월 매트 화이트 책장입니다.",
            "voice": "창원 프리빌리지 33평, 거실 기둥에 맞춘 1밀리미터 풀월 책장입니다.",
        },
        {
            "id": "s30", "ch": "04", "chLabel": "04 · SITE 04 울산 다운2 우미린 34평",
            "renderMode": "full", "fxType": "parallax", "panDir": -1,
            "imagePath": _p(pub_proj / "ulsan-daun2-umirin-34py-interior" / "cover.webp"),
            # HUD Callout #7 (non-consecutive)
            "hudCallout": {
                "target": [1120, 240], "elbow": [880, 340], "labelPos": [820, 340], "boxW": 380,
                "title": "LX 디아망 · 라인조명 · 무몰딩", "sub": "울산 다운2 우미린더시그니처 34평 원스톱", "accent": "#F59E0B", "delaySec": 0.42
            },
            "sfxCue": {"kind": "ui_tick", "offsetSec": 0.42},
            "subtitle": "울산 우미린 34평은 LX 디아망 도배,\n라인조명, 무몰딩을 일괄 마감했습니다.",
            "voice": "울산 우미린 34평은 LX 디아망 도배와 라인조명, 무몰딩을 일괄 마감했습니다.",
        },
        {
            "id": "s31", "ch": "04", "chLabel": "04 · 0MM GAP FINISH",
            "renderMode": "overlay", "fxType": "overlay_video", "transIn": "whip_right",
            "videoPath": v_garak_cab, "videoStartSec": 18.0, "videoSpeed": 1.05,
            "dimensionLines": [
                {"p1": [420, 170], "p2": [1500, 170], "label": "천장 보 · 벽체 0mm 밀착", "accent": "#34D399", "delaySec": 0.35},
            ],
            "sfxCue": {"kind": "laser_scan", "offsetSec": 0.35},
            "subtitle": "구축 아파트의 휜 벽과 천장 보도\n0mm 틈새로 밀착시키는 것이 진짜 기술입니다.",
            "voice": "구축 아파트의 휜 벽과 천장 보도 0밀리미터 틈새로 밀착시키는 것이 진짜 기술입니다.",
        },
        {
            "id": "s32", "ch": "04", "chLabel": "04 · DEDICATED CREW",
            "renderMode": "overlay", "fxType": "overlay_video",
            "videoPath": v_yeon_tour, "videoStartSec": 22.0, "videoSpeed": 1.05,
            # HUD Callout #8 (non-consecutive — total 8/38 = 21.1%!)
            "hudCallout": {
                "target": [960, 520], "elbow": [1160, 320], "labelPos": [1220, 320], "boxW": 360,
                "title": "목공·필름·도배·전기 전담팀", "sub": "공정 연계 일괄 책임 시공", "accent": "#38BDF8", "delaySec": 0.42
            },
            "sfxCue": {"kind": "ui_tick", "offsetSec": 0.42},
            "subtitle": "목공, 필름, 도배, 전기 전담팀이\n한 공정으로 연계되기에 가능한 마감입니다.",
            "voice": "목공, 필름, 도배, 전기 전담팀이 한 공정으로 연계되기에 가능한 마감입니다.",
        },
        {
            "id": "s33", "ch": "04", "chLabel": "04 · FIELD CHECKLIST",
            "renderMode": "full", "fxType": "checkcard_3", "transIn": "zoom_blur",
            "imagePath": _p(dr_girl / "16.jpg"),
            "sfxCue": {"kind": "ui_tick", "offsetSec": 0.35},
            "subtitle": "착공 전엔 도배·마루 순서와\n창문·배관 간섭을 먼저 잡아야 합니다.",
            "voice": "착공 전엔 도배와 마루 순서, 창문과 배관 간섭을 먼저 잡아야 합니다.",
        },
        {
            "id": "s34", "ch": "04", "chLabel": "04 · FIELD CHECKLIST",
            "renderMode": "full", "fxType": "parallax", "panDir": 1, "transOut": "light_leak",
            "imagePath": _p(dr_girl / "18.jpg"),
            "subtitle": "벽체 수직 오차까지 사전에 체크해야\n10년 써도 뒤틀림 없는 공간이 됩니다.",
            "voice": "벽체 수직 오차까지 사전에 체크해야 10년 써도 뒤틀림 없는 공간이 됩니다.",
        },

        # =================== CH 05 (02:35~03:00) 원스톱 인프라 & 상담 전환 CTA ===================
        {
            "id": "s35", "ch": "05", "chTitle": "원스톱 인프라 & 부산·경남·울산 무료 3D 상담 안내",
            "chLabel": "05 · ONE-STOP INFRA",
            "renderMode": "full", "fxType": "infra_4split", "transIn": "light_leak",
            "imagePath": _p(pub / "commercial-minimal.webp"),
            "sfxCue": {"kind": "ui_tick", "offsetSec": 0.25},
            "subtitle": "1층 건자재, 2층 쇼룸, 관공서 실적\n전담팀이 끝까지 책임집니다.",
            "voice": "1층 건자재, 2층 쇼룸, 관공서 실적 전담팀이 끝까지 책임집니다.",
        },
        {
            "id": "s36", "ch": "05", "chLabel": "05 · FREE 3D CONSULTATION",
            "renderMode": "overlay", "fxType": "overlay_video", "transIn": "light_leak", "transOut": "light_leak",
            "videoPath": v_boy_tour, "videoStartSec": 75.0, "videoSpeed": 1.05,
            "subtitle": "부산, 경남, 울산 무료 현장 실측과\n3D 사전 설계를 제안해 드립니다.",
            "voice": "부산, 경남, 울산 어디든 무료 현장 실측과 3D 사전 설계를 제안해 드립니다.",
        },
        {
            "id": "s37", "ch": "05", "chLabel": "05 · RESERVATION CTA",
            "renderMode": "full", "fxType": "parallax", "panDir": -1, "transOut": "fade_dark",
            "imagePath": _p(pub / "hero-minimal.webp"),
            "subtitle": "고정 댓글에 방 크기와 학년을 남기면\n맞춤 설계안을 바로 안내해 드립니다.",
            "voice": "고정 댓글에 방 크기와 학년을 남기면 맞춤 설계안을 안내해 드립니다.",
        },
        {
            "id": "s38", "ch": "05", "chLabel": "", "hideChrome": True, "hideSubtitle": True,
            "renderMode": "full", "fxType": "endcard", "fixedDur": 5.00,
            "imagePath": _p(pub / "public-minimal.webp"),
            "sfxCue": {"kind": "sub_swish", "offsetSec": 0.05},
            "voice": "우진토탈하우징, 우진인테리어디자인이었습니다.",
        },
    ]

    # ---- Pre-Render Structural Gate Assertions ----
    seen_imgs: set[str] = set()
    consec_non_vid = 0
    max_consec_non_vid = 0
    callout_count = 0
    prev_had_callout = False
    for sc in scenes:
        is_vid = sc["renderMode"] == "overlay"
        if is_vid:
            consec_non_vid = 0
        else:
            consec_non_vid += 1
            max_consec_non_vid = max(max_consec_non_vid, consec_non_vid)
        for k in ("imagePath", "leftImagePath", "rightImagePath"):
            if sc.get(k):
                norm = os.path.normcase(os.path.abspath(sc[k]))
                if norm in seen_imgs:
                    raise ValueError(f"ZERO-REPEAT VIOLATION on {sc['id']} ({k}): {sc[k]}")
                seen_imgs.add(norm)
        has_c = bool(sc.get("hudCallout"))
        if has_c:
            callout_count += 1
            if prev_had_callout:
                raise ValueError(f"CONSECUTIVE HUD CALLOUT VIOLATION on {sc['id']}")
        prev_had_callout = has_c

    if max_consec_non_vid > 3:
        raise ValueError(f"CONSECUTIVE STILL VIOLATION: {max_consec_non_vid} > 3")
    if not (7 <= callout_count <= 9):
        raise ValueError(f"HUD CALLOUT COUNT VIOLATION: {callout_count} not in [7..9]")

    print(
        f"[PRE-CHECK PASS] scenes={len(scenes)} | unique_imgs={len(seen_imgs)} (0 repeats) | "
        f"max_consec_still={max_consec_non_vid} (<=3) | hud_callouts={callout_count} ({callout_count/len(scenes)*100:.1f}%, 0 consec)"
    )
    return scenes


def _fmt_ts(sec: float) -> str:
    s = max(0, int(round(sec)))
    return f"{s // 60:02d}:{s % 60:02d}"


def build_upload_info(chapters: list[dict[str, Any]], total_sec: float, metrics: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    title = "3D 도면 그대로 1mm 오차 ZERO — 우진토탈하우징 맞춤 설계·시공 시스템 (4K 실물 검증 3분 총정리)"
    ch_lines = "\n".join(f"{c['timestamp']} {c['title']}" for c in chapters)
    # Longform dedicated UTM (strictly utm_medium=longform, NO utm_medium=shorts!)
    longform_utm = "https://woojin-total-housing.pages.dev/?utm_source=youtube&utm_medium=longform#reservation"

    raw_desc = (
        "2~3평 좁은 방, 기성 가구만 새로 산다고 절대 넓어지지 않습니다.\n"
        "우진토탈하우징 (우진인테리어디자인)의 1층 건자재 매장·2층 상담 쇼룸 실물 매칭, "
        "1mm 레이저 정밀 실측, 관공서·주거 사전 3D 시뮬레이션, 그리고 전담팀 공정 연계 마감까지 — "
        "검증된 현대리바트 더룸 정품 모듈을 집 구조에 완벽히 결합하는 맞춤 설계·시공 시스템을 3분 안에 압축 공개합니다.\n\n"
        "[타임라인 챕터]\n"
        f"{ch_lines}\n\n"
        "[영상 등장 실제 시공 후기 5선]\n"
        "- 부산 정관 한진해모로 (남아방·여중학생방): https://blog.naver.com/woojin0141/224230296999\n"
        "- 창원 프리빌리지 1차 33평 (풀월 매트 화이트 책장): https://blog.naver.com/woojin0141/224493127925\n"
        "- 울산 다운2 우미린더시그니처 34평 (LX 디아망·라인조명·무몰딩): https://blog.naver.com/woojin0141/224442826571\n"
        "- 김해 삼계구산아이파크 맞춤가구: https://blog.naver.com/woojin0141/224446585918\n"
        "- 해양수산부 국립수산물품질관리원 (관공서 3D·완공): https://blog.naver.com/woojin0141/224379255140\n\n"
        "#우진토탈하우징 #부산맞춤가구 #좁은방인테리어 #리바트더룸 #아이방인테리어"
    )
    clean_desc_tags, clean_tags = enforce_hashtag_hygiene(raw_desc, platform="youtube", max_tags=5, require_shorts_tag=False)
    qgate = run_youtube_quality_gate(title, clean_desc_tags, slug="woojin-design-system-v4-3min")
    clean_title = qgate["title"]
    # Strictly enforce longform dedicated UTM (NEVER utm_medium=shorts!)
    clean_desc = qgate["description"].replace("utm_medium=shorts", "utm_medium=longform")

    # Double check strictly NO utm_medium=shorts and official company name present
    assert "utm_medium=longform" in clean_desc and "utm_medium=shorts" not in clean_desc
    assert len(clean_tags) == 5
    assert "우진토탈하우징 (우진인테리어디자인)" in clean_desc
    assert "동래점" not in clean_desc

    pinned = (
        "우리 아이 방 크기(예: 2.5평·3평)와 학년, 또는 희망 공간을 댓글로 남겨주시면 "
        "우진토탈하우징 (우진인테리어디자인)에서 최적의 3D 맞춤 설계 방향을 바로 안내해 드립니다.\n"
        f"▶ 무료 실측·2층 쇼룸 예약: {longform_utm} | 대표전화 051-311-0141"
    )

    info_txt = (
        "========================================================\n"
        "우진토탈하우징 (우진인테리어디자인) 3분 롱폼 v4.2 (2026-12-26)\n"
        "========================================================\n\n"
        f"[최종 영상] {OUT_DIR / 'woojin-design-system-v4-3min_16x9.mp4'}\n"
        f"[대표 썸네일 A안] {OUT_DIR / 'thumbnail_v4_16x9.png'}\n"
        f"[비교 썸네일 B안] {OUT_DIR / 'thumbnail_v4_B_16x9.png'}\n"
        f"[규격·품질] 1920x1080 30fps · {_fmt_ts(total_sec)} ({total_sec:.2f}초) · {metrics['avg_bitrate_mbps']:.2f} Mbps · {metrics['file_size_mb']:.1f} MB\n"
        f"[공통 품질 게이트] {'PASS' if qgate['ok'] else 'WARN'} | 오타교정 {len(qgate['typo_fixes'])}건 · 구문구제거 {len(qgate['legacy_removed'])}건 · 태그 {len(clean_tags)}/5개\n\n"
        f"[유튜브 추천 제목]\n{clean_title}\n\n"
        f"[유튜브 설명란]\n{clean_desc}\n\n"
        f"[고정 댓글 추천]\n{pinned}\n"
    )
    return info_txt, {"ok": qgate["ok"], "title": clean_title, "tags": clean_tags, "typo_fixes": qgate["typo_fixes"], "legacy_removed": qgate["legacy_removed"]}


def make_qa_contact_sheet(mp4_path: Path, scenes: list[dict[str, Any]], out_png: Path) -> None:
    """Extract 9 showcase VFX/motion cuts (3x3) at exact keyframe sweet-spots."""
    pick_ids = ["s01", "s03", "s04", "s07", "s11", "s13", "s17", "s29", "s33"]
    by_id = {sc["id"]: sc for sc in scenes}
    tw, th = 640, 360
    sheet = Image.new("RGB", (tw * 3, th * 3), (9, 13, 22))
    dr = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype(r"C:\Windows\Fonts\Pretendard-Bold.ttf", 16)
    except Exception:
        font = ImageFont.load_default()

    tmp_frame_dir = OUT_DIR / "_tmp_qa_frames"
    tmp_frame_dir.mkdir(exist_ok=True)
    for idx, sid in enumerate(pick_ids):
        sc = by_id[sid]
        # Pick exact visual effect peak timestamp inside each cut
        offset = {
            "s01": 0.55, "s03": 1.15, "s04": 0.95,
            "s07": 2.10, "s11": 1.60, "s13": 2.20,
            "s17": 1.25, "s29": 1.35, "s33": 3.40,
        }.get(sid, sc["durationSec"] * 0.5)
        ts = sc["sceneStartGlobal"] + min(offset, sc["durationSec"] - 0.15)
        jpg = tmp_frame_dir / f"{sid}.jpg"
        subprocess.run([
            FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
            "-ss", f"{ts:.2f}", "-i", str(mp4_path),
            "-frames:v", "1", "-q:v", "2", str(jpg),
        ], check=True)
        r, c = divmod(idx, 3)
        im = Image.open(jpg).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        sheet.paste(im, (c * tw, r * th))
        dr.rectangle((c * tw, r * th, c * tw + 295, r * th + 28), fill=(9, 13, 22))
        dr.text((c * tw + 8, r * th + 5), f"{sid} · {sc['fxType']} @ {ts:.1f}s", font=font, fill=(56, 189, 248))

    sheet.save(out_png, "PNG")
    shutil.rmtree(tmp_frame_dir, ignore_errors=True)
    print(f"[QA CONTACT SHEET] Saved: {out_png}")


def main() -> None:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--resume-dir", default="", help="Resume Step 4-6 from an existing temp directory containing ae_manifest.json, clips/, and tts_pad/")
    ap.add_argument("--skip-encode", action="store_true", help="Skip Step 4-5 when final MP4 already exists and run Step 6 QA + Drive sync")
    args = ap.parse_args()

    load_all_env()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if args.resume_dir:
        tmp_dir = Path(args.resume_dir)
        manifest = json.loads((tmp_dir / "ae_manifest.json").read_text(encoding="utf-8"))
        scenes = manifest["scenes"]
        pad_tts_dir = tmp_dir / "tts_pad"
        scene_audio_map: dict[str, Path] = {}
        for sc in scenes:
            sid = sc["id"]
            for cand in (pad_tts_dir / f"{sid}_adj.wav", pad_tts_dir / f"{sid}_ext.wav", pad_tts_dir / f"{sid}.wav"):
                if cand.exists():
                    scene_audio_map[sid] = cand
                    break
        total_sec = sum(float(sc["durationSec"]) for sc in scenes)
        vid_sec = sum(float(sc["durationSec"]) for sc in scenes if sc["renderMode"] == "overlay")
        still_durs = [float(sc["durationSec"]) for sc in scenes if sc["renderMode"] != "overlay"]
        vid_ratio = vid_sec / total_sec
        chapters: list[dict[str, Any]] = []
        act_times: list[float] = []
        seen_ch: set[str] = set()
        for sc in scenes:
            if sc["ch"] not in seen_ch:
                seen_ch.add(sc["ch"])
                act_times.append(float(sc["sceneStartGlobal"]))
                chapters.append({
                    "num": sc["ch"],
                    "timestamp": _fmt_ts(float(sc["sceneStartGlobal"])),
                    "startSec": round(float(sc["sceneStartGlobal"]), 2),
                    "title": sc.get("chTitle", f"Chapter {sc['ch']}"),
                })
        while len(act_times) < 5:
            act_times.append(total_sec * 0.85)
        print(f"[RESUME] Loaded 38 clips from {tmp_dir} | total={total_sec:.2f}s | 4K={vid_ratio*100:.1f}% | max_still={max(still_durs):.2f}s")
    else:
        tmp_dir = Path(tempfile.mkdtemp(prefix="woojin_v4_ae_"))
        print(f"[1/6] 3분 롱폼 v4.2 스토리보드 검증 및 작업 폴더 준비 ({tmp_dir})...")
        scenes = build_v4_storyboard()

        # Step 2: Synthesize Gemini TTS at STRICT 1.08x in voice-locked batches!
        print(f"[2/6] Gemini TTS {VOICE_SPEED:.2f}x 고정 화자 합성 + 문장 끝 {SENTENCE_PAD_SEC:.2f}초 패딩 적용 중...")
        spoken_scenes = [sc for sc in scenes if sc.get("voice")]
        raw_tts_dir = tmp_dir / "tts_raw"
        pad_tts_dir = tmp_dir / "tts_pad"
        raw_tts_dir.mkdir(exist_ok=True)
        pad_tts_dir.mkdir(exist_ok=True)

        batch_size = 8
        raw_wav_map: dict[str, Path] = {}
        for i in range(0, len(spoken_scenes), batch_size):
            chunk = spoken_scenes[i:i + batch_size]
            items = [{"id": sc["id"], "voice": sc["voice"]} for sc in chunk]
            batch_out = synth_gemini_tts_voices(
                items,
                raw_tts_dir,
                fmt="viral_story_letterbox",
                voice_name="Kore",
                lead_pad_sec=0.05,
                tail_pad_sec=0.0,
                speed_factor=VOICE_SPEED,
            )
            for sid, val in batch_out.items():
                raw_wav_map[sid] = val[0] if isinstance(val, tuple) else val

        # Measure exact duration per scene with 0.30s silence padding & strict gates!
        scene_audio_map = {}
        for sc in scenes:
            sid = sc["id"]
            is_vid = sc["renderMode"] == "overlay"
            if sc.get("fixedDur"):
                dur = float(sc["fixedDur"])
                if sid in raw_wav_map:
                    out_w = pad_tts_dir / f"{sid}.wav"
                    _pad_and_trim_wav(raw_wav_map[sid], out_w, pad_after=SENTENCE_PAD_SEC, fixed_dur=dur)
                    scene_audio_map[sid] = out_w
                sc["durationSec"] = dur
            elif sid in raw_wav_map:
                out_w = pad_tts_dir / f"{sid}.wav"
                max_cap = None if is_vid else 5.40
                dur = _pad_and_trim_wav(raw_wav_map[sid], out_w, pad_after=SENTENCE_PAD_SEC, max_dur=max_cap)
                scene_audio_map[sid] = out_w
                sc["durationSec"] = round(dur, 3)
            else:
                sc["durationSec"] = float(sc.get("fixedDur", 1.80))

        total_sec = sum(sc["durationSec"] for sc in scenes)
        if total_sec < 176.5:
            deficit = 179.0 - total_sec
            vid_scenes = [sc for sc in scenes if sc["renderMode"] == "overlay"]
            add_each = deficit / max(1, len(vid_scenes))
            for sc in vid_scenes:
                sc["durationSec"] = round(sc["durationSec"] + add_each, 3)
                if sc["id"] in scene_audio_map:
                    wpath = scene_audio_map[sc["id"]]
                    ext_w = pad_tts_dir / f"{sc['id']}_ext.wav"
                    run_ffmpeg(["-y", "-i", str(wpath), "-af", f"apad=whole_dur={sc['durationSec']:.4f},atrim=0:{sc['durationSec']:.4f}", "-ac", "1", "-ar", str(SR), str(ext_w)], desc=f"ext_{sc['id']}")
                    scene_audio_map[sc["id"]] = ext_w
            total_sec = sum(sc["durationSec"] for sc in scenes)
        elif total_sec > 184.5:
            print(f"  [INFO] Total {total_sec:.2f}s slightly > 184.5s — tightening longest 4K video cuts gently")
            excess = total_sec - 182.5
            vid_scenes = sorted([sc for sc in scenes if sc["renderMode"] == "overlay"], key=lambda x: -x["durationSec"])
            for sc in vid_scenes:
                if excess <= 0.1:
                    break
                trim_s = min(0.25, excess)
                new_d = sc["durationSec"] - trim_s
                wpath = scene_audio_map[sc["id"]]
                adj_w = pad_tts_dir / f"{sc['id']}_adj.wav"
                tempo = min(1.06, sc["durationSec"] / new_d)
                run_ffmpeg(["-y", "-i", str(wpath), "-af", f"atempo={tempo:.4f},apad=whole_dur={new_d:.4f},atrim=0:{new_d:.4f}", "-ac", "1", "-ar", str(SR), str(adj_w)], desc=f"adj_{sc['id']}")
                scene_audio_map[sc["id"]] = adj_w
                sc["durationSec"] = round(new_d, 3)
                excess -= trim_s
            total_sec = sum(sc["durationSec"] for sc in scenes)

        cum = 0.0
        chapters = []
        act_times = []
        seen_ch = set()
        clips_dir = tmp_dir / "clips"
        clips_dir.mkdir(exist_ok=True)
        for sc in scenes:
            sc["sceneStartGlobal"] = round(cum, 3)
            sc["totalVideoSec"] = round(total_sec, 3)
            sc["fps"] = FPS
            sc["outMp4"] = str(clips_dir / f"{sc['id']}.mp4")
            if sc["ch"] not in seen_ch:
                seen_ch.add(sc["ch"])
                act_times.append(cum)
                chapters.append({
                    "num": sc["ch"],
                    "timestamp": _fmt_ts(cum),
                    "startSec": round(cum, 2),
                    "title": sc.get("chTitle", f"Chapter {sc['ch']}"),
                })
            cum += sc["durationSec"]
        while len(act_times) < 5:
            act_times.append(total_sec * 0.85)

        vid_sec = sum(sc["durationSec"] for sc in scenes if sc["renderMode"] == "overlay")
        still_durs = [sc["durationSec"] for sc in scenes if sc["renderMode"] != "overlay"]
        vid_ratio = vid_sec / total_sec
        print(
            f"  -> 확정 러닝타임: {total_sec:.2f}s ({_fmt_ts(total_sec)}) | 4K 실물 영상 비중: {vid_sec:.1f}s ({vid_ratio*100:.1f}%) | "
            f"정지 컷 최대: {max(still_durs):.2f}s (<=5.5s)"
        )
        if max(still_durs) > 5.50:
            raise RuntimeError(f"STILL CUT GATE FAIL: {max(still_durs):.2f}s > 5.50s")
        if vid_ratio < 0.40:
            raise RuntimeError(f"4K VIDEO RATIO GATE FAIL: {vid_ratio*100:.1f}% < 40%")

        # Step 3: Render all 38 scenes via AE-Grade Chromium Headless CDP Engine!
        print("[3/6] AE급 Headless Chrome 30fps 모션그래픽·VFX 엔진 렌더링 실행 (3 워커 병렬)...")
        manifest_path = tmp_dir / "ae_manifest.json"
        manifest_path.write_text(json.dumps({
            "ffmpegExe": FFMPEG,
            "tmpDir": str(tmp_dir),
            "scenes": scenes,
        }, ensure_ascii=False, indent=2), encoding="utf-8")

        subprocess.run(
            ["node", str(HERE / "ae_vfx_renderer.mjs"), "--manifest", str(manifest_path), "--ffmpeg", FFMPEG, "--workers", "3"],
            check=True,
        )

    final_mp4 = OUT_DIR / "woojin-design-system-v4-3min_16x9.mp4"
    if not (args.skip_encode and final_mp4.exists() and final_mp4.stat().st_size > 150 * 1024 * 1024):
        # Step 4: Build Master Audio (Voice 1:1 + Auto-Ducked 4-Act Documentary BGM + ±1 Frame Synced SFX)
        print("[4/6] 4막 다큐멘터리 BGM 자동 덕킹 + 키프레임 ±1프레임 4종 SFX 마스터 오디오 믹싱 중...")
        n_total = int(round(total_sec * SR))
        voice_buf = np.zeros(n_total, dtype=np.float32)
        sfx_buf = np.zeros(n_total, dtype=np.float32)
        sfx_cache = {k: _make_sfx(k) for k in ("sub_swish", "laser_scan", "ui_tick", "slider_sweep")}

        for sc in scenes:
            i0 = int(round(sc["sceneStartGlobal"] * SR))
            if sc["id"] in scene_audio_map:
                v = _read_wav_mono_48k(scene_audio_map[sc["id"]])
                pk = float(np.max(np.abs(v))) if len(v) else 0.0
                if pk > 1e-4:
                    v = v * (0.86 / pk)
                end = min(n_total, i0 + len(v))
                voice_buf[i0:end] += v[:end - i0]

            cue = sc.get("sfxCue")
            if cue and cue["kind"] in sfx_cache:
                si0 = int(round((sc["sceneStartGlobal"] + float(cue.get("offsetSec", 0.0))) * SR))
                s_arr = sfx_cache[cue["kind"]]
                send = min(n_total, si0 + len(s_arr))
                if si0 < n_total and send > si0:
                    sfx_buf[si0:send] += s_arr[:send - si0] * 0.42

        bgm_l, bgm_r = synth_4act_documentary_bgm(total_sec, act_times)

        abs_v = np.abs(voice_buf)
        win = int(0.32 * SR)
        kernel = np.ones(win, dtype=np.float32) / float(win)
        v_env = np.convolve(abs_v, kernel, mode="same")
        duck = np.where(v_env > 0.015, 0.22, 0.56).astype(np.float32)
        duck = np.convolve(duck, np.ones(int(0.25 * SR), dtype=np.float32) / float(int(0.25 * SR)), mode="same")

        mix_l = voice_buf * 0.94 + bgm_l * duck * 0.44 + sfx_buf * 0.85
        mix_r = voice_buf * 0.94 + bgm_r * duck * 0.44 + sfx_buf * 0.85
        peak = max(float(np.max(np.abs(mix_l))), float(np.max(np.abs(mix_r))), 1e-4)
        if peak > 0.94:
            gain = 0.94 / peak
            mix_l *= gain
            mix_r *= gain

        master_wav = tmp_dir / "master_mix_48k.wav"
        _write_stereo_wav(master_wav, mix_l, mix_r)

        # Step 5: Concat all 38 AE clips + High-Bitrate Cinema H.264 Encode (>= 7.0 Mbps, >= 150 MB!)
        print("[5/6] 38개 AE 컷 병합 및 고화질 마스터 인코딩 (>= 7.0 Mbps, >= 150 MB)...")
        concat_txt = tmp_dir / "concat.txt"
        concat_txt.write_text(
            "\n".join(f"file '{Path(sc['outMp4']).as_posix()}'" for sc in scenes) + "\n",
            encoding="utf-8",
        )
        run_ffmpeg([
            "-y",
            "-f", "concat", "-safe", "0", "-i", str(concat_txt),
            "-i", str(master_wav),
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "libx264", "-preset", "medium", "-pix_fmt", "yuv420p",
            "-b:v", "8200k", "-minrate", "7400k", "-maxrate", "10M", "-bufsize", "20M",
            "-x264-params", "nal-hrd=vbr",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-movflags", "+faststart", "-shortest",
            str(final_mp4),
        ], desc="final_v4_master")

    size_bytes = final_mp4.stat().st_size
    size_mb = size_bytes / (1024 * 1024)
    avg_mbps = (size_bytes * 8.0) / (total_sec * 1_000_000.0)
    print(f"  -> 최종 마스터 완료: {final_mp4.name} | {size_mb:.2f} MB | 평균 비트레이트 {avg_mbps:.2f} Mbps")

    # Step 6: Quality Gate, upload_info.txt, storyboard.json, qa_contact_sheet.png, Google Drive Sync!
    print("[6/6] 품질 게이트 검증, QA 9컷 시트 생성 및 구글 드라이브 동기화 중...")
    metrics = {
        "total_sec": round(total_sec, 2),
        "total_cuts": len(scenes),
        "live_4k_cuts": sum(1 for sc in scenes if sc["renderMode"] == "overlay"),
        "live_4k_sec": round(vid_sec, 2),
        "live_4k_ratio_pct": round(vid_ratio * 100.0, 1),
        "max_still_sec": round(max(still_durs), 2),
        "hud_callout_count": sum(1 for sc in scenes if sc.get("hudCallout")),
        "hud_callout_ratio_pct": round(sum(1 for sc in scenes if sc.get("hudCallout")) / len(scenes) * 100.0, 1),
        "voice_speed": VOICE_SPEED,
        "sentence_pad_sec": SENTENCE_PAD_SEC,
        "file_size_mb": round(size_mb, 2),
        "avg_bitrate_mbps": round(avg_mbps, 2),
    }

    info_txt, qgate_res = build_upload_info(chapters, total_sec, metrics)
    (OUT_DIR / "upload_info.txt").write_text(info_txt, encoding="utf-8")

    storyboard_out = {
        "ok": True,
        "version": "v4.2_ae_vfx",
        "title": qgate_res["title"],
        "video": str(final_mp4),
        "thumbnailA": str(OUT_DIR / "thumbnail_v4_16x9.png"),
        "thumbnailB": str(OUT_DIR / "thumbnail_v4_B_16x9.png"),
        "metrics": metrics,
        "qualityGate": qgate_res,
        "chapters": chapters,
        "scenes": [
            {
                "id": sc["id"], "ch": sc["ch"], "renderMode": sc["renderMode"],
                "fxType": sc["fxType"], "startSec": sc["sceneStartGlobal"],
                "durationSec": sc["durationSec"], "hasHudCallout": bool(sc.get("hudCallout")),
                "subtitle": sc.get("subtitle", ""), "voice": sc.get("voice", ""),
            }
            for sc in scenes
        ],
    }
    (OUT_DIR / "storyboard.json").write_text(json.dumps(storyboard_out, ensure_ascii=False, indent=2), encoding="utf-8")

    make_qa_contact_sheet(final_mp4, scenes, OUT_DIR / "qa_contact_sheet.png")

    # Sync deliverables to Google Drive 완성본_롱폼_2026-12-26 AND _shorts_handoff
    for dst_dir in (DRIVE_UPLOAD_DIR, DRIVE_HANDOFF_DIR):
        try:
            dst_dir.mkdir(parents=True, exist_ok=True)
            for fname in (
                "woojin-design-system-v4-3min_16x9.mp4",
                "thumbnail_v4_16x9.png",
                "thumbnail_v4_B_16x9.png",
                "upload_info.txt",
                "storyboard.json",
                "qa_contact_sheet.png",
                "qa_thumbnail_mobile_check.png",
            ):
                src_f = OUT_DIR / fname
                if src_f.exists():
                    shutil.copy2(src_f, dst_dir / fname)
            print(f"  [DRIVE SYNC] Copied v4.2 deliverables -> {dst_dir}")
        except Exception as e:
            print(f"  [WARN] Drive sync failed ({dst_dir}): {e}")

    shutil.rmtree(tmp_dir, ignore_errors=True)
    print("\n================ v4.2 QA GATE SUMMARY ================")
    print(json.dumps({"metrics": metrics, "qualityGate_ok": qgate_res["ok"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
