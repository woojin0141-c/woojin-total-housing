r"""
우진토탈하우징 인스타그램(@insil_van) 브이로그 전용 릴스 자동 제작 엔진 (v2.1 Pro)
- @insil_van 실제 인스타그램 목소리(`voices/insil_van_sig/ref.wav`) 로컬 GPU Qwen3-TTS 복제
- 1.5배속 경쾌한 보이스 템포 + 씬별 개별 합성 & 0.22초 여유 쿠션으로 다음 대본 넘어갈 때 음성 잘림 0%!
- HLG HDR -> SDR 정밀 노출 보정(하이라이트 날림 완전 해결) + 빠른 영상 템포(1.6~1.8x)
- @insil_van v2 제로클러터 감성:
  * 손글씨 자막 (`fonts/GamjaFlower-Regular.ttf`) + 공간 전환 스탬프 (`fonts/Gaegu-Bold.ttf`)
  * Cafe24Ssurround 시그니처 커버 (`reels_cover.png`) + 마림바 브이로그 BGM판 / 무BGM판 2종 출력
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import re
import shutil
import struct
import tempfile
import wave
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from google import genai
from google.genai import types
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFont, ImageOps

from media_utils import (
    FPS,
    HEIGHT,
    WIDTH,
    build_synced_voice_track,
    concat_video_clips,
    pick_font,
    probe_media_info,
    render_ken_burns_clip,
    render_video_clip,
    run_ffmpeg,
    stage_file_ascii,
    synthesize_tts,
)
from voice_clone import QwenVoiceCloner, load_staff_profile, normalize_korean_for_tts

HERE = Path(__file__).resolve().parent
FONTS_DIR = HERE / "fonts"
PLAYBOOK_PATH = HERE / "instagram_playbook.json"
BRAND_LOGO = HERE / "brand_assets" / "logo.png"

FONT_SUB_CANDIDATES = [
    str(FONTS_DIR / "GamjaFlower-Regular.ttf"),
    str(FONTS_DIR / "Gaegu-Bold.ttf"),
    r"C:\Windows\Fonts\Pretendard-Bold.ttf",
]
FONT_STAMP_CANDIDATES = [
    str(FONTS_DIR / "Gaegu-Bold.ttf"),
    str(FONTS_DIR / "Cafe24Ssurround.ttf"),
    r"C:\Windows\Fonts\GmarketSansTTFBold.ttf",
]
FONT_COVER_CANDIDATES = [
    str(FONTS_DIR / "Cafe24Ssurround.ttf"),
    os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\Windows\Fonts\Binggrae2-Bold.ttf"),
    r"C:\Windows\Fonts\GmarketSansTTFBold.ttf",
]
FONT_CLEAN_CANDIDATES = [
    r"C:\Windows\Fonts\Pretendard-Bold.ttf",
    r"C:\Windows\Fonts\Pretendard-Regular.ttf",
    r"C:\Windows\Fonts\malgunbd.ttf",
]


def load_env() -> None:
    for p in [HERE / ".env", HERE.parent / ".env"]:
        if p.exists():
            load_dotenv(p, override=False)


def _extract_json(txt: str) -> dict[str, Any]:
    s = txt.strip()
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", s, flags=re.DOTALL)
    if m:
        s = m.group(1)
    else:
        i, j = s.find("{"), s.rfind("}")
        if i != -1 and j != -1:
            s = s[i : j + 1]
    return json.loads(s)


def synth_cute_vlog_bgm(out_wav: Path, duration_sec: float, sr: int = 48000) -> Path:
    """Cheerful bouncy cute vlog BGM (marimba + pizzicato pluck + soft bass, 128 BPM)."""
    bpm = 128.0
    beat = 60.0 / bpm
    step = beat / 2.0
    n_samples = int((duration_sec + 1.0) * sr)
    buf_l = [0.0] * n_samples
    buf_r = [0.0] * n_samples

    melody = [
        76, None, 79, 81, 79, None, 76, 72,
        74, None, 76, 79, 76, None, None, None,
        81, None, 84, 81, 79, None, 76, 79,
        74, 76, 79, None, 72, None, None, None,
    ]
    bass = [
        48, None, None, None, 55, None, None, None,
        53, None, None, None, 55, None, None, None,
        57, None, None, None, 53, None, None, None,
        55, None, 55, None, 48, None, None, None,
    ]
    chords = [
        (60, 64, 67), (60, 64, 67), (65, 69, 72), (67, 71, 74),
        (69, 72, 76), (65, 69, 72), (67, 71, 74), (60, 64, 67),
    ]

    def midi_hz(m: int) -> float:
        return 440.0 * (2.0 ** ((m - 69) / 12.0))

    total_steps = int(duration_sec / step) + 2
    for s in range(total_steps):
        i0 = int(s * step * sr)
        idx = s % len(melody)

        m = melody[idx]
        if m is not None:
            f = midi_hz(m)
            note_len = int(0.22 * sr)
            pan_l, pan_r = (0.58, 0.42) if (s % 2 == 0) else (0.42, 0.58)
            for k in range(note_len):
                pos = i0 + k
                if pos >= n_samples:
                    break
                tt = k / sr
                env = math.exp(-tt * 14.0) * (1.0 - math.exp(-tt * 350.0))
                val = 0.24 * env * (
                    math.sin(2.0 * math.pi * f * tt)
                    + 0.22 * math.sin(2.0 * math.pi * f * 4.0 * tt) * math.exp(-tt * 35.0)
                )
                buf_l[pos] += val * pan_l
                buf_r[pos] += val * pan_r

        b = bass[idx]
        if b is not None:
            f = midi_hz(b)
            note_len = int(0.30 * sr)
            for k in range(note_len):
                pos = i0 + k
                if pos >= n_samples:
                    break
                tt = k / sr
                env = math.exp(-tt * 9.5) * (1.0 - math.exp(-tt * 220.0))
                val = 0.22 * env * (math.sin(2.0 * math.pi * f * tt) + 0.30 * math.sin(2.0 * math.pi * f * 2.0 * tt))
                buf_l[pos] += val * 0.5
                buf_r[pos] += val * 0.5

        if s % 4 == 2:
            ch = chords[(s // 4) % len(chords)]
            note_len = int(0.15 * sr)
            for k in range(note_len):
                pos = i0 + k
                if pos >= n_samples:
                    break
                tt = k / sr
                env = math.exp(-tt * 18.0) * (1.0 - math.exp(-tt * 300.0))
                val = sum(math.sin(2.0 * math.pi * midi_hz(cm) * tt) for cm in ch) * 0.065 * env
                buf_l[pos] += val * 0.55
                buf_r[pos] += val * 0.45

        if s % 2 == 1:
            sh_len = int(0.032 * sr)
            rng = random.Random(s * 97 + 13)
            for k in range(sh_len):
                pos = i0 + k
                if pos >= n_samples:
                    break
                tt = k / sr
                val = 0.035 * math.exp(-tt * 85.0) * (rng.random() * 2.0 - 1.0)
                buf_l[pos] += val * 0.45
                buf_r[pos] += val * 0.55

    fade_in = int(0.20 * sr)
    fade_out = int(1.0 * sr)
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


def synth_snap_sfx(out_wav: Path, kind: str = "snap", sr: int = 48000) -> Path:
    """Crisp subtle finger-snap ('딱!') or cute bubble pop SFX."""
    dur = 0.14
    n = int(dur * sr)
    rng = random.Random(42 if kind == "snap" else 99)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for i in range(n):
            t = i / sr
            if kind == "snap":
                crack = (rng.random() * 2.0 - 1.0) * math.exp(-t * 145.0)
                body = math.sin(2.0 * math.pi * 2450.0 * t) * math.exp(-t * 60.0)
                low = math.sin(2.0 * math.pi * 850.0 * t) * math.exp(-t * 95.0)
                val = 0.55 * (0.55 * crack + 0.45 * body + 0.25 * low)
            else:
                f = 480.0 + 1800.0 * (t / dur)
                val = 0.40 * math.sin(2.0 * math.pi * f * t) * math.exp(-t * 38.0)
            s16 = int(max(-0.95, min(0.95, val)) * 32767)
            frames += struct.pack("<hh", s16, s16)
        wf.writeframes(frames)
    return out_wav


def generate_reels_script(project: dict[str, Any]) -> dict[str, Any]:
    """Generate @insil_van friendly 반말 storytelling Reels script & high-comment caption."""
    load_env()
    pb = json.loads(PLAYBOOK_PATH.read_text(encoding="utf-8")) if PLAYBOOK_PATH.exists() else {}
    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"), http_options=types.HttpOptions(timeout=40_000))

    reels_scenes = project["reels_scenes"]
    prompt = f"""당신은 팔로워 1천 명에서 56.9만·16.4만 조회수를 터뜨린 인스타그램 인테리어 계정 '@insil_van (인테리어 실무반)'의 감성 디렉터입니다.
아래 현장 정보와 릴스 씬 구성을 바탕으로 **@insil_van 특유의 친근하고 속도감 있는 반말 스토리텔링 릴스 대본**과 **댓글 폭발형 인스타 본문 캡션**을 순수 JSON으로 작성하세요.

[학습된 @insil_van 감성 플레이북]
- 브랜드 DNA: {pb.get('brand_aesthetic_dna', '')}
- 성공 공식: "안녕 인실반 친구들! 렛츠고!" 같은 경쾌한 반말 시작, 솔직한 실무 꿀팁, 짧고 리듬감 있는 구어체("~바꿨어!", "~완전 달라져!", "~진짜 대박이지?"), 댓글 유도("저장해 두고 댓글에 '궁금해요' 남겨주면 자재 리스트 공유해줄게 🙌")

[현장 정보]
- 현장명: {project['site_name']}
- 핵심 포인트: {project.get('reels_summary_points', project.get('points_3f', ''))}
- 시공 자재: {project.get('craft_tech', '')}

[릴스 씬 구성 ({len(reels_scenes)}컷 — 문장 끝이 자연스럽게 완결되도록, 각 씬 15~26자 내외로 작성!)]
{json.dumps([{"id": s["id"], "stamp": s.get("stamp", ""), "visual": s.get("visual_summary", ""), "hint": s.get("hint", "")} for s in reels_scenes], ensure_ascii=False, indent=2)}

[반환 JSON 스키마]
{{
  "cover_line1": "커버 첫 줄 (7~11자, 예: 울산 신축 무옵션 34평)",
  "cover_line2": "커버 둘째 줄 (7~11자, 예: 이렇게 대변신했어!)",
  "instagram_caption": "친근한 반말 훅 + ✔️ 자재/꿀팁 리스트 + 댓글 '궁금해요' 유도 + @insil_van 언급 (해시태그 제외)",
  "hashtags": ["#울산인테리어", "#부산인테리어", "#우진디자인", "#인실반", "#인테리어실무반", "#신축입주인테리어", "#무옵션인테리어", "#LX디아망", "#리바트더룸", "#랜선집들이"],
  "scenes": [
    {{
      "id": "r01",
      "narration": "친근한 반말 구어체 내레이션 (문장 끝 마침표/느낌표/물음표로 완결)",
      "subtitle_lines": ["첫째 줄 (최대 14자)", "둘째 줄 (최대 14자)"]
    }}
  ]
}}"""

    for mdl in ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.5-flash"]:
        try:
            resp = client.models.generate_content(
                model=mdl,
                contents=prompt,
                config=types.GenerateContentConfig(temperature=0.6, response_mime_type="application/json"),
            )
            data = _extract_json(resp.text)
            data["_model_used"] = mdl
            return data
        except Exception as e:
            print(f"[Reels Gemini] {mdl} err: {str(e)[:120]}")
    raise RuntimeError("인스타 릴스 대본 생성 실패")


def _draw_outlined_centered(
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
            (x + shadow_offset, y + shadow_offset),
            text,
            font=font,
            fill=(0, 0, 0, 125),
            stroke_width=stroke_w,
            stroke_fill=(0, 0, 0, 125),
        )
    draw.text((x, y), text, font=font, fill=fill, stroke_width=stroke_w, stroke_fill=stroke_fill)


def _paste_reels_logo_badge(canvas: Image.Image, lw: int = 250, x_right: int = 36, y_top: int = 74) -> None:
    """Official 3-character Woojin Interior Design white pill badge in top-right safe zone."""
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
    pw, ph = lw + 30, lh + 22
    bx, by = WIDTH - pw - x_right, y_top
    draw.rounded_rectangle([bx + 2, by + 4, bx + pw + 2, by + ph + 4], radius=22, fill=(0, 0, 0, 62))
    draw.rounded_rectangle([bx, by, bx + pw, by + ph], radius=22, fill=(255, 255, 255, 238), outline=(228, 224, 218, 240), width=2)
    canvas.paste(raw_l, (bx + 15, by + 11), raw_l)


def make_insilvan_v2_overlay(out_png: Path, subtitle_lines: list[str], stamp: str = "") -> Path:
    """
    @insil_van Uploaded Instagram Reels Layout:
    - Top-right: Official 3-character 'WOOJIN INTERIOR DESIGN' logo badge
    - Top-left: Subtle 'woojin vlog' tag
    - Top-center (key room switches only): Clean white hand-drawn Gaegu-Bold stamp (exact v2_reels style)
    - Lower-middle (y~1230): Cute GamjaFlower handwritten white+thin-stroke 2-line subtitle
    - Lower-center (y=1515): @insil_van's signature 'WOOJIN DESIGN' watermark (exact uploaded IG Reels placement!)
    """
    canvas = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)

    # Top-right official logo badge
    _paste_reels_logo_badge(canvas, lw=250, x_right=36, y_top=74)

    # Top-left delicate 'woojin vlog' watermark (matching approved v1/Style #2)
    f_vlog = ImageFont.truetype(pick_font(FONT_SUB_CANDIDATES), 32)
    draw.text((54, 108), "woojin vlog", font=f_vlog, fill=(0, 0, 0, 120), stroke_width=2, stroke_fill=(0, 0, 0, 120))
    draw.text((52, 106), "woojin vlog", font=f_vlog, fill=(255, 255, 255, 220), stroke_width=2, stroke_fill=(20, 20, 20, 155))

    # Optional crisp WHITE hand-drawn top room stamp (matching v2_reels '3F YELLOW' / 'BEFORE')
    if stamp:
        f_stamp = ImageFont.truetype(pick_font(FONT_STAMP_CANDIDATES), 74)
        _draw_outlined_centered(
            draw, y=225, text=stamp, font=f_stamp,
            fill=(255, 255, 255, 252), stroke_w=5, stroke_fill=(20, 20, 20, 240), shadow_offset=3,
        )

    # Cute handwritten GamjaFlower 2-line subtitle at y ~ 64%
    lines = [ln.strip() for ln in subtitle_lines if ln and ln.strip()][:2]
    if lines:
        f_sub = ImageFont.truetype(pick_font(FONT_SUB_CANDIDATES), 58)
        y_base = 1230 if len(lines) == 2 else 1265
        for i, ln in enumerate(lines):
            _draw_outlined_centered(
                draw, y=y_base + i * 74, text=ln, font=f_sub,
                fill=(255, 255, 255, 255), stroke_w=4, stroke_fill=(15, 15, 15, 245), shadow_offset=3,
            )

    # @insil_van uploaded IG Reels signature lower-center 'WOOJIN DESIGN' watermark
    f_wm = ImageFont.truetype(pick_font(FONT_CLEAN_CANDIDATES), 28)
    _draw_outlined_centered(
        draw, y=1515, text="WOOJIN DESIGN", font=f_wm,
        fill=(255, 255, 255, 225), stroke_w=3, stroke_fill=(18, 18, 18, 190), shadow_offset=2,
    )

    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png, format="PNG")
    return out_png


def render_reels_cover(bg_photo: Path, out_png: Path, line1: str, line2: str) -> Path:
    """@insil_van v2 Signature Reels Grid Cover (Cafe24Ssurround yellow + black outline + WOOJIN DESIGN)."""
    base = ImageOps.fit(
        ImageOps.exif_transpose(Image.open(bg_photo)).convert("RGB"),
        (WIDTH, HEIGHT),
        method=Image.Resampling.LANCZOS,
    )
    base = ImageEnhance.Brightness(base).enhance(0.98)
    base = ImageEnhance.Contrast(base).enhance(1.06)
    base = ImageEnhance.Color(base).enhance(1.06).convert("RGBA")

    scrim = Image.new("RGBA", (WIDTH, HEIGHT), (12, 12, 12, 42))
    comp = Image.alpha_composite(base, scrim)
    draw = ImageDraw.Draw(comp)

    f_title = ImageFont.truetype(pick_font(FONT_COVER_CANDIDATES), 96)
    f_sub = ImageFont.truetype(pick_font(FONT_COVER_CANDIDATES), 84)
    f_wm = ImageFont.truetype(pick_font(FONT_CLEAN_CANDIDATES), 32)

    _draw_outlined_centered(draw, 765, line1, f_title, (255, 224, 72, 255), stroke_w=12, shadow_offset=5)
    _draw_outlined_centered(draw, 895, line2, f_sub, (255, 255, 255, 255), stroke_w=11, shadow_offset=5)
    _draw_outlined_centered(draw, 1265, "WOOJIN DESIGN", f_wm, (255, 255, 255, 235), stroke_w=4, shadow_offset=2)
    _paste_reels_logo_badge(comp, lw=250, x_right=36, y_top=74)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    comp.convert("RGB").save(out_png, format="PNG")
    return out_png


def synthesize_uncut_scene_voices(
    items: list[dict[str, Any]],
    audio_dir: Path,
    voice_profile: str,
    voice_speed: float = 1.50,
    tail_pad_sec: float = 0.22,
) -> dict[str, tuple[Path, float]]:
    """
    Synthesize EACH scene cleanly via Qwen3-TTS individually (NO paragraph boundary slicing!)
    so trailing syllables are NEVER clipped when transitioning to the next scene!
    - Gently trims leading silence only (-45dB) and keeps 90ms natural end decay (-52dB)
    - Applies clean `atempo` speed (default 1.50x)
    - Appends `apad=pad_dur=tail_pad_sec` (0.22s clean breathing cushion) and returns exact full duration!
    """
    import soundfile as sf

    prof = load_staff_profile(voice_profile)
    if prof is None:
        raise FileNotFoundError(f"음성 프로필을 찾을 수 없습니다: {voice_profile}")

    cloner = QwenVoiceCloner()

    results: dict[str, tuple[Path, float]] = {}
    for it in items:
        sid = it["id"]
        spoken = normalize_korean_for_tts(it["narration"]).strip()
        if not spoken.endswith((".", "!", "?")):
            spoken += "."
        raw_wav = audio_dir / f"{sid}_raw.wav"
        out_mp3 = audio_dir / f"{sid}.mp3"

        cloner._generate_raw_wav(spoken, raw_wav, prof["ref_wav"], prof["ref_text"])

        # Safe anti-clipping chain:
        # 1) Trim ONLY leading silence (start_threshold=-45dB)
        # 2) Trim ONLY dead tail silence (-52dB, leave 0.10s natural tail decay so last consonant NEVER clips!)
        # 3) Apply exact requested speech speed (`atempo`)
        # 4) Clean highpass + loudnorm + gentle 15ms tail fade + 0.22s silent cushion (`apad`)
        af = (
            "silenceremove=start_periods=1:start_silence=0.02:start_threshold=-45dB,"
            "areverse,silenceremove=start_periods=1:start_silence=0.10:start_threshold=-52dB,areverse,"
            f"atempo={voice_speed:.3f},"
            "highpass=f=85,loudnorm=I=-15:TP=-1.5:LRA=9,"
            f"apad=pad_dur={tail_pad_sec:.3f}"
        )
        run_ffmpeg(
            [
                "-i", str(raw_wav),
                "-af", af,
                "-ar", "48000", "-ac", "2", "-c:a", "libmp3lame", "-q:a", "2",
                str(out_mp3),
            ],
            desc=f"uncut_voice({sid})",
        )
        raw_wav.unlink(missing_ok=True)
        exact_dur = probe_media_info(out_mp3)["duration"]
        results[sid] = (out_mp3, exact_dur)
    return results


def finalize_reels_video(
    concat_video: Path,
    voice_wav: Path,
    bgm_wav: Path | None,
    out_mp4: Path,
    total_duration: float,
    bgm_volume: float = 0.24,
) -> Path:
    """Clean color-accurate Instagram Reels encode (ZERO extra brightness boost so HLG grading stays rich!)."""
    if bgm_wav is not None:
        fc = (
            f"[0:v]format=yuv420p[vout];"
            f"[1:a]aresample=48000,volume=1.0[vo];"
            f"[2:a]aresample=48000,aloop=loop=-1:size=2e+09,atrim=0:{total_duration:.3f},"
            f"volume={bgm_volume:.3f},afade=t=in:st=0:d=0.35,afade=t=out:st={max(0.4, total_duration - 1.0):.3f}:d=1.0[bgm];"
            f"[vo][bgm]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[aout]"
        )
        args = ["-i", str(concat_video), "-i", str(voice_wav), "-i", str(bgm_wav), "-filter_complex", fc]
    else:
        fc = (
            f"[0:v]format=yuv420p[vout];"
            f"[1:a]aresample=48000,volume=1.0,alimiter=limit=0.95[aout]"
        )
        args = ["-i", str(concat_video), "-i", str(voice_wav), "-filter_complex", fc]

    run_ffmpeg(
        [
            *args,
            "-map", "[vout]",
            "-map", "[aout]",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(FPS),
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            "-movflags", "+faststart", "-t", f"{total_duration:.3f}",
            str(out_mp4),
        ],
        desc="finalize_reels_video",
    )
    return out_mp4


def run_reels(
    config_path: Path,
    voice_profile: str = "insil_van_sig",
    voice_speed: float = 1.50,
    video_speed_mult: float = 1.45,
    output_stem: str = "reels_인실반브이로그",
    reuse_script: bool = False,
) -> None:
    load_env()
    project = json.loads(config_path.read_text(encoding="utf-8"))
    video_dir = Path(project["video_dir"])
    photo_dir = Path(project["photo_dir"])
    out_dir = Path(project["output_dir"])
    out_dir.mkdir(parents=True, exist_ok=True)

    sb_path = out_dir / "reels_storyboard.json"
    if reuse_script and sb_path.exists():
        print("[Reels 1/5] 기존 reels_storyboard.json 재사용")
        script_data = json.loads(sb_path.read_text(encoding="utf-8"))
    else:
        print("[Reels 1/5] @insil_van v2 플레이북 기반 반말 스토리텔링 대본·캡션 생성 중...")
        script_data = generate_reels_script(project)
        print(f"            사용 모델: {script_data.get('_model_used')}")

    gen_by_id = {s["id"]: s for s in script_data["scenes"]}

    cover_src = photo_dir / project.get("reels_cover_photo", project["fallback_thumb_top"])
    cover_out = out_dir / "reels_cover.png"
    render_reels_cover(
        bg_photo=cover_src,
        out_png=cover_out,
        line1=script_data.get("cover_line1", "울산 신축 무옵션 34평"),
        line2=script_data.get("cover_line2", "이렇게 대변신했어!"),
    )
    print(f"[Reels 2/5] @insil_van 시그니처 커버 생성 완료: {cover_out}")

    tmp_root = Path(tempfile.mkdtemp(prefix="woojin_reels_"))
    stage_dir, clips_dir, audio_dir, ovl_dir, sfx_dir = [tmp_root / d for d in ("src", "clips", "audio", "ovl", "sfx")]
    for d in (stage_dir, clips_dir, audio_dir, ovl_dir, sfx_dir):
        d.mkdir(parents=True, exist_ok=True)

    try:
        items = []
        for sc in project["reels_scenes"]:
            g = gen_by_id.get(sc["id"], {})
            sub_lines = g.get("subtitle_lines")
            if not sub_lines:
                raw_sub = g.get("subtitle") or sc.get("hint", "")[:24]
                sub_lines = [raw_sub]
            items.append({
                **sc,
                "stamp": sc.get("stamp", ""),
                "narration": g.get("narration", sc.get("hint", "")),
                "subtitle_lines": sub_lines,
            })

        print(f"[Reels 3/5] @insil_van 목소리({voice_profile}) {voice_speed:.2f}x 개별 무잘림 합성 중...")
        audio_map = synthesize_uncut_scene_voices(
            items=items,
            audio_dir=audio_dir,
            voice_profile=voice_profile,
            voice_speed=voice_speed,
            tail_pad_sec=0.22,
        )

        snap_wav = synth_snap_sfx(sfx_dir / "snap.wav", kind="snap")
        pop_wav = synth_snap_sfx(sfx_dir / "pop.wav", kind="pop")
        sfx_map = {"snap": snap_wav, "pop": pop_wav}

        cursor = 0.0
        audio_segs = []
        sfx_events = []
        timeline = []

        for it in items:
            mp3, vdur = audio_map[it["id"]]
            # vdur ALREADY includes 0.22s silent tail cushion -> add tiny +0.05s safety margin so 0% clipping!
            cdur = round(max(1.55, vdur + 0.05), 3)
            st, en = round(cursor, 3), round(cursor + cdur, 3)
            audio_segs.append((mp3, st, cdur))
            if it.get("sfx") in sfx_map:
                # Subtle volume (0.24) so SFX never overpowers voice!
                sfx_events.append((sfx_map[it["sfx"]], st, 0.24))
            timeline.append({**it, "start_sec": st, "end_sec": en, "duration_sec": cdur, "voice_dur_sec": round(vdur, 3)})
            cursor = en
            print(f"            {it['id']}: {st:05.2f}s~{en:05.2f}s (clip={cdur:.2f}s, voice={vdur:.2f}s) | {it['narration']}")

        total_dur = round(cursor, 3)
        script_data["scenes"] = timeline
        script_data["total_duration_sec"] = total_dur
        script_data["voice_profile"] = voice_profile
        script_data["voice_speed"] = voice_speed
        sb_path.write_text(json.dumps(script_data, ensure_ascii=False, indent=2), encoding="utf-8")

        hashtags = " ".join(script_data.get("hashtags", []))
        cap_out = out_dir / "reels_caption.txt"
        cap_out.write_text(
            "========================================================\n"
            "인스타그램 릴스(@insil_van 브이로그 v2.1) 복붙용 캡션\n"
            "========================================================\n\n"
            f"[커버 이미지]   {cover_out}\n"
            f"[BGM 포함판]   {out_dir / (output_stem + '.mp4')}\n"
            f"[무BGM 버전]   {out_dir / (output_stem + '_nobgm.mp4')} (인스타 '달빛 블루스' 등 음원 직접 추가용)\n"
            f"[릴스 길이]     {total_dur:.1f}초 (9:16, 1080x1920 | 목소리: {voice_profile} {voice_speed:.2f}x)\n\n"
            "[인스타 본문 (그대로 복사·붙여넣기)]\n"
            + script_data.get("instagram_caption", "").strip()
            + "\n\n"
            + hashtags
            + "\n",
            encoding="utf-8",
        )

        print(f"[Reels 4/5] HLG 노출 보정 + 빠른 템포({video_speed_mult:.2f}x) 제로클러터 릴스 클립 렌더링 중...")
        rendered = []
        for idx, sc in enumerate(timeline):
            sid = sc["id"]
            c_out = clips_dir / f"r_{idx:02d}_{sid}.mp4"
            ovl = make_insilvan_v2_overlay(
                ovl_dir / f"ovl_{sid}.png",
                subtitle_lines=sc["subtitle_lines"],
                stamp=sc.get("stamp", ""),
            )
            if sc["type"] == "video":
                staged = stage_file_ascii(video_dir / sc["file"], stage_dir, f"rv_{sid}")
                # Check source clip length so faster playback never runs past EOF!
                src_dur = probe_media_info(staged)["duration"]
                start_t = float(sc.get("start", 0.0))
                desired_spd = min(1.35, max(1.05, float(sc.get("speed", 1.15)) * video_speed_mult))
                avail = max(0.8, src_dur - start_t - 0.1)
                if avail < sc["duration_sec"] * desired_spd:
                    # Pull start_t back to 0.0 first to maximize usable footage at fast speed
                    start_t = 0.0
                    avail = max(0.8, src_dur - 0.1)
                    if avail < sc["duration_sec"] * desired_spd:
                        desired_spd = max(1.05, avail / max(0.5, sc["duration_sec"]))
                render_video_clip(
                    staged, c_out, start_t, sc["duration_sec"],
                    header_png=ovl, speed=desired_spd,
                )
            else:
                staged = stage_file_ascii(photo_dir / sc["file"], stage_dir, f"ri_{sid}")
                render_ken_burns_clip(
                    staged, c_out, sc["duration_sec"], motion=sc.get("motion", "zoom_in"),
                    work_dir=stage_dir, header_png=ovl,
                )
            rendered.append(c_out)

        print("[Reels 5/5] 마림바 브이로그 BGM판 + 무BGM판 2종 최종 마스터링 중...")
        concat_mp4 = tmp_root / "reels_concat.mp4"
        concat_video_clips(rendered, concat_mp4, tmp_root)

        voice_wav = tmp_root / "reels_voice.wav"
        build_synced_voice_track(audio_segs, total_dur, voice_wav, sfx_events=sfx_events)
        bgm_wav = synth_cute_vlog_bgm(tmp_root / "reels_bgm.wav", duration_sec=total_dur + 2.0)

        tmp_bgm_mp4 = tmp_root / "reels_bgm.mp4"
        finalize_reels_video(concat_mp4, voice_wav, bgm_wav, tmp_bgm_mp4, total_dur, bgm_volume=0.23)
        final_bgm = out_dir / f"{output_stem}.mp4"
        shutil.copy2(tmp_bgm_mp4, final_bgm)

        tmp_nobgm_mp4 = tmp_root / "reels_nobgm.mp4"
        finalize_reels_video(concat_mp4, voice_wav, None, tmp_nobgm_mp4, total_dur)
        final_nobgm = out_dir / f"{output_stem}_nobgm.mp4"
        shutil.copy2(tmp_nobgm_mp4, final_nobgm)

        mb_bgm = final_bgm.stat().st_size / (1024 * 1024)
        mb_no = final_nobgm.stat().st_size / (1024 * 1024)
        print(f"\n[완료] @insil_van 브이로그 v2.1 (1.5x · HLG보정 · 무잘림) 2종 렌더링 성공!")
        print(f"  - BGM 포함판 : {final_bgm} ({mb_bgm:.1f} MB, {total_dur:.2f}s)")
        print(f"  - 무BGM판    : {final_nobgm} ({mb_no:.1f} MB, {total_dur:.2f}s)")
        print(f"  - 커버       : {cover_out}")
        print(f"  - 캡션       : {cap_out}")
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="우진토탈하우징 @insil_van 브이로그 릴스 제작기 (v2.1)")
    parser.add_argument("--config", required=True, help="프로젝트 JSON 경로")
    parser.add_argument("--voice-profile", default="insil_van_sig")
    parser.add_argument("--voice-speed", type=float, default=1.50)
    parser.add_argument("--video-speed-mult", type=float, default=1.45)
    parser.add_argument("--output-stem", default="reels_인실반브이로그")
    parser.add_argument("--reuse-script", action="store_true")
    args = parser.parse_args()
    run_reels(
        Path(args.config).resolve(),
        voice_profile=args.voice_profile,
        voice_speed=args.voice_speed,
        video_speed_mult=args.video_speed_mult,
        output_stem=args.output_stem,
        reuse_script=args.reuse_script,
    )


if __name__ == "__main__":
    main()
