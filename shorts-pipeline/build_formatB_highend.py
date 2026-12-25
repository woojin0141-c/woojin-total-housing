r"""
포맷 B 하이엔드 시공 공법 — 매립형 마이너스 걸레받이(섀도우갭) + 히든 3000K 간접 LED (24.0초 · 30fps · 1080×1920)
=======================================================================================================================
- 진짜 하이엔드 미니멀 인테리어 3D 단면 투시 공법:
  콘크리트 골조 → 목공 각재 → 석고보드 1P → 브러시드 알루미늄 Z형 매립 비드 → 석고보드 2P & 퍼티 매립
  → 히든 3000K COB LED & 유백 PC 디퓨저 → 원목마루 하부 삽입 & 플로팅 간접조명 점등 (HDR Bloom + RectAreaLight)
- 사용자 지정 3대 조건 100% 준수:
  1) 좌측 상단: 박스 없는 자연스러운 필기체(`Gaegu-Bold.ttf`, -2.4° 기울기 + 따뜻한 브러시 밑줄)
  2) 우측 상단: 배경 100% 투명(`logo_transparent.png`) + 2배 크기(`500px`)
  3) 마지막 상호·전화번호·엔딩카드 공개 0%
"""
from __future__ import annotations

import math
import os
import random
import shutil
import struct
import subprocess
import sys
import wave
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
load_dotenv(HERE / ".env")

from build_formatB_sample import build_step_caption_png
from gemini_tts import _call_gemini_tts_rest, _polish_scene_wav
from media_utils import HEIGHT, WIDTH, get_ffmpeg_exe, probe_media_info, run_ffmpeg

OUT_DIR = HERE / "output" / "formatB_highend_shadowgap"
WORK_DIR = OUT_DIR / "_work"
DRIVE_OUT = Path(r"G:\내 드라이브\woojinhome\_shorts_handoff\formatB_highend_shadowgap")
RENDER_SCRIPT = HERE / "render3d" / "render_frames.py"
LOGO_TRANSPARENT = HERE / "brand_assets" / "logo_transparent.png"
FONT_HAND = HERE / "fonts" / "Gaegu-Bold.ttf"
PY = sys.executable

FPS = 30
DURATION = 24.0

# Exact synchronized 6 phases matching highend_shadowgap_3d.html (0.0s .. 24.0s)
STEPS: list[dict[str, Any]] = [
    {
        "id": "h1",
        "start": 0.15,
        "end": 3.30,
        "caption": "튀어나온 일반 걸레받이는 이제 끝",
        "voice": "벽보다 툭 튀어나온 일반 걸레받이는 이제 끝.",
    },
    {
        "id": "h2",
        "start": 3.45,
        "end": 7.90,
        "caption": "석고 1P 위에 매립 알루미늄 비드 고정",
        "voice": "석고보드 일차 마감 위에 매립용 알루미늄 비드를 고정하고,",
    },
    {
        "id": "h3",
        "start": 8.05,
        "end": 12.50,
        "caption": "석고 2P와 퍼티로 벽면을 평탄하게 매립",
        "voice": "이차 석고와 퍼티로 금속 날개를 벽 속에 완전히 숨깁니다.",
    },
    {
        "id": "h4",
        "start": 12.65,
        "end": 16.70,
        "caption": "안쪽 홈에 간접 LED와 디퓨저 결합",
        "voice": "안쪽 숨은 홈에 간접 엘이디와 유백 디퓨저를 끼우고,",
    },
    {
        "id": "h5",
        "start": 16.85,
        "end": 20.30,
        "caption": "마루를 벽 아래로 넣어 틈새 없이 점등",
        "voice": "원목마루를 벽 아래로 밀어 넣고 불을 켜면,",
    },
    {
        "id": "h6",
        "start": 20.45,
        "end": 23.95,
        "caption": "벽이 떠 있는 듯한 하이엔드 마감",
        "voice": "벽이 공중에 뜬 듯한 하이엔드 마이너스 마감 완성!",
    },
]


def build_highend_header_overlay(out_png: Path) -> None:
    """
    User's 3 locked conditions:
    1) Top-left: Box-free organic Korean handwriting (`Gaegu-Bold.ttf`, tilted -2.4°, terracotta brush underline)
    2) Top-right: 100% transparent Woojin 3-character logo at ~2x size (`500px` wide, ZERO white box!)
    3) Bottom: ZERO company name / phone / signature!
    """
    canvas = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))

    note_w, note_h = 560, 250
    note = Image.new("RGBA", (note_w, note_h), (0, 0, 0, 0))
    f_line1 = ImageFont.truetype(str(FONT_HAND), 46)
    f_line2 = ImageFont.truetype(str(FONT_HAND), 54)

    t1 = "하이엔드 무걸레받이,"
    t2 = "벽 속 비밀은 이거예요"

    sh = Image.new("RGBA", (note_w, note_h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.text((28, 22), t1, font=f_line1, fill=(28, 22, 18, 175), stroke_width=4, stroke_fill=(28, 22, 18, 150))
    sd.text((24, 82), t2, font=f_line2, fill=(28, 22, 18, 185), stroke_width=4, stroke_fill=(28, 22, 18, 160))
    sh = sh.filter(ImageFilter.GaussianBlur(radius=4.5))
    note = Image.alpha_composite(note, sh)
    nd = ImageDraw.Draw(note)

    pts = []
    for k in range(36):
        u = k / 35.0
        px = 26 + u * 415
        py = 144 + math.sin(u * math.pi * 1.15) * -6.5 + (u * 5.0)
        pts.append((px, py))
    nd.line(pts, fill=(224, 132, 54, 230), width=7, joint="curve")

    nd.text((28, 22), t1, font=f_line1, fill=(255, 253, 248, 252), stroke_width=2, stroke_fill=(40, 32, 26, 175))
    nd.text((24, 82), t2, font=f_line2, fill=(255, 244, 210, 255), stroke_width=2, stroke_fill=(40, 32, 26, 185))

    note_rot = note.rotate(2.4, resample=Image.Resampling.BICUBIC, expand=True)
    canvas.alpha_composite(note_rot, (24, 54))

    # Top-right 2x enlarged 100% transparent Woojin official logo (500px wide, ZERO background box!)
    logo = Image.open(LOGO_TRANSPARENT).convert("RGBA")
    target_w = 500
    target_h = int(round(logo.height * (target_w / logo.width)))
    logo = logo.resize((target_w, target_h), Image.Resampling.LANCZOS)

    lx = WIDTH - target_w - 28
    ly = 62
    logo_shadow = Image.new("RGBA", logo.size, (0, 0, 0, 0))
    ls_a = logo.split()[3].point(lambda p: int(p * 0.16))
    logo_shadow.paste((255, 255, 255, 255), (0, 0), ls_a)
    logo_shadow = logo_shadow.filter(ImageFilter.GaussianBlur(radius=3))
    canvas.alpha_composite(logo_shadow, (lx, ly))
    canvas.alpha_composite(logo, (lx, ly))

    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png)


def synth_architectural_asmr_foley(out_wav: Path, duration: float = 24.0, sr: int = 48000) -> Path:
    """Luxury tactile architectural ASMR foley: metallic clicks, drywall thud, putty trowel sweep, LED clip snap, warm ambient swell."""
    n = int((duration + 0.5) * sr)
    buf_l = [0.0] * n
    buf_r = [0.0] * n
    rng = random.Random(20261226)

    def add_tone_click(t_s: float, freq: float, decay: float, amp: float, metallic: bool = False) -> None:
        i0 = int(t_s * sr)
        dur_s = min(0.32, 5.0 / decay)
        for k in range(int(dur_s * sr)):
            p = i0 + k
            if p >= n:
                break
            t = k / sr
            env = math.exp(-t * decay)
            if metallic:
                v = amp * env * (
                    0.50 * math.sin(2 * math.pi * freq * t)
                    + 0.30 * math.sin(2 * math.pi * freq * 2.76 * t)
                    + 0.20 * math.sin(2 * math.pi * freq * 4.12 * t)
                )
            else:
                v = amp * env * (
                    0.75 * math.sin(2 * math.pi * freq * t)
                    + 0.25 * (rng.random() * 2 - 1) * math.exp(-t * 110.0)
                )
            buf_l[p] += v * 0.85
            buf_r[p] += v * 0.85

    def add_sweep(t0: float, t1: float, amp: float, lp_alpha: float = 0.16) -> None:
        i0, i1 = int(t0 * sr), min(n, int(t1 * sr))
        prev = 0.0
        prev2 = 0.0
        for p in range(i0, i1):
            u = (p - i0) / max(1, i1 - i0)
            env = math.sin(min(1.0, u * 8.0) * math.pi * 0.5) * math.sin(min(1.0, (1.0 - u) * 8.0) * math.pi * 0.5)
            raw = rng.random() * 2 - 1
            prev = prev + lp_alpha * (raw - prev)
            hp = prev - prev2
            prev2 = prev2 + 0.025 * (prev - prev2)
            v = amp * env * hp * 2.2
            buf_l[p] += v * 0.52
            buf_r[p] += v * 0.48

    # 1) Old baseboard red X pop + swoosh removal
    add_tone_click(1.05, freq=420.0, decay=48.0, amp=0.14)
    add_sweep(2.25, 3.25, amp=0.06, lp_alpha=0.07)

    # 2) Aluminum Z-channel metallic glide + crisp metallic seating click (5.75s) + 3 anchor screw lock clicks!
    add_sweep(3.75, 5.70, amp=0.08, lp_alpha=0.20)
    add_tone_click(5.76, freq=880.0, decay=34.0, amp=0.28, metallic=True)
    for st in (6.15, 6.55, 6.95):
        add_tone_click(st, freq=1320.0, decay=58.0, amp=0.16, metallic=True)

    # 3) Gypsum 2P soft solid drywall seat thud (9.55s) + crisp steel putty knife trowel sweep (9.85s - 11.45s)!
    add_tone_click(9.55, freq=145.0, decay=22.0, amp=0.30, metallic=False)
    add_sweep(9.85, 11.45, amp=0.15, lp_alpha=0.24)

    # 4) Hidden COB LED glide (12.9s - 14.3s) + crisp PC diffuser snap-lock click (16.12s)!
    add_sweep(12.90, 14.35, amp=0.07, lp_alpha=0.18)
    add_tone_click(14.38, freq=980.0, decay=46.0, amp=0.18, metallic=True)
    add_tone_click(16.12, freq=1180.0, decay=52.0, amp=0.30, metallic=True)

    # 5) Wide-plank oak flooring smooth slide under shadow gap (16.85s - 18.2s) + solid wood seat tap!
    add_sweep(16.85, 18.18, amp=0.09, lp_alpha=0.11)
    add_tone_click(18.20, freq=215.0, decay=25.0, amp=0.26, metallic=False)

    # 6) Subtle warm luxury 3000K lighting turn-on switch click (18.38s) + ultra-soft warm gallery pad chord (18.4s - 24.0s)!
    add_tone_click(18.38, freq=1650.0, decay=75.0, amp=0.18, metallic=True)
    i0, i1 = int(18.40 * sr), min(n, int(24.0 * sr))
    chord_hz = [196.0, 293.66, 369.99, 493.88]  # warm Gmaj9 gallery chord
    for p in range(i0, i1):
        u = (p - i0) / max(1, i1 - i0)
        env = min(1.0, u / 0.25) * (1.0 - max(0.0, (u - 0.85) / 0.15))
        t = (p - i0) / sr
        v = 0.0
        for f in chord_hz:
            v += math.sin(2 * math.pi * f * t)
        v *= 0.018 * env
        buf_l[p] += v
        buf_r[p] += v

    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for i in range(n):
            sl = max(-0.95, min(0.95, buf_l[i]))
            sr_v = max(-0.95, min(0.95, buf_r[i]))
            frames += struct.pack("<hh", int(sl * 32767), int(sr_v * 32767))
        wf.writeframes(frames)
    return out_wav


def synth_voice_steps(audio_dir: Path) -> list[tuple[Path, float, float]]:
    """Calm, authoritative Korean luxury interior architect voice (Gemini 3.8 TTS Charon, zero overlap, zero company name)."""
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY missing")

    style = (
        "Poised, calm, trustworthy Korean male high-end residential interior architect explaining a luxury architectural "
        "wall detail (identical steady refined tone on every sentence, crisp Korean pronunciation, zero hype)."
    )
    voice = "Charon"
    segs: list[tuple[Path, float, float]] = []
    for st in STEPS:
        sid = st["id"]
        slot_dur = max(1.5, st["end"] - st["start"] - 0.10)
        raw_wav = audio_dir / f"{sid}_raw.wav"
        pol_wav = audio_dir / f"{sid}_pol.wav"
        fit_wav = audio_dir / f"{sid}_fit.wav"

        audio_bytes = None
        for mdl in ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts"):
            try:
                audio_bytes = _call_gemini_tts_rest(key, st["voice"], voice, style, model=mdl, timeout_sec=40)
                break
            except Exception as e:
                print(f"  [TTS retry] {sid} {mdl}: {str(e)[:80]}")
        if not audio_bytes:
            raise RuntimeError(f"TTS failed on {sid}")

        raw_wav.write_bytes(audio_bytes)
        dur = _polish_scene_wav(raw_wav, pol_wav, lead_pad_sec=0.02, tail_pad_sec=0.05, desc=f"pol_{sid}")
        raw_wav.unlink(missing_ok=True)

        if dur > slot_dur:
            spd = min(1.36, (dur / slot_dur) * 1.03)
            run_ffmpeg(
                ["-i", str(pol_wav), "-af", f"atempo={spd:.3f}", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(fit_wav)],
                desc=f"fit_{sid}",
            )
            pol_wav.unlink(missing_ok=True)
            final_wav = fit_wav
            final_dur = probe_media_info(fit_wav)["duration"]
        else:
            final_wav = pol_wav
            final_dur = dur

        print(f"  [Voice {sid}] window={st['start']:.2f}-{st['end']:.2f}s (slot {slot_dur:.2f}s) -> voice={final_dur:.2f}s")
        segs.append((final_wav, st["start"], final_dur))
    return segs


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    WORK_DIR.mkdir(parents=True, exist_ok=True)

    # 1) Render 720 deterministic 30fps 1080x1920 HDR+Bloom 3D frames on local GPU
    frames_dir = WORK_DIR / "frames"
    if not (frames_dir / "f_00719.jpg").exists() or "--rerender-3d" in sys.argv:
        print(f"[1/4] Rendering {int(DURATION * FPS)} High-End HDR+Bloom 3D frames (1080x1920 @ {FPS}fps)...")
        subprocess.run(
            [
                PY, str(RENDER_SCRIPT),
                "--html", "highend_shadowgap_3d.html",
                "--mode", "full",
                "--fps", str(FPS),
                "--duration", str(DURATION),
                "--out-dir", str(WORK_DIR),
            ],
            check=True,
        )
    else:
        print("[1/4] Reusing 720 rendered High-End 3D frames...")

    raw_3d_mp4 = WORK_DIR / "raw_highend_24s.mp4"
    run_ffmpeg(
        [
            "-framerate", str(FPS),
            "-i", str(frames_dir / "f_%05d.jpg"),
            "-c:v", "libx264", "-preset", "medium", "-crf", "14", "-bf", "0",
            "-pix_fmt", "yuv420p", "-r", str(FPS), str(raw_3d_mp4),
        ],
        desc="encode_raw_highend_3d",
    )

    # 2) Build transparent overlays (freehand top-left + 2x transparent top-right logo + step captions, ZERO company outro!)
    print("[2/4] Building freehand header, 2x transparent logo, and step captions...")
    header_png = WORK_DIR / "overlay_header.png"
    build_highend_header_overlay(header_png)

    cap_pngs: list[tuple[Path, float, float]] = []
    for st in STEPS:
        cp = WORK_DIR / f"cap_{st['id']}.png"
        build_step_caption_png(st["caption"], cp)
        cap_pngs.append((cp, st["start"], st["end"]))

    # 3) Synchronized architectural ASMR foley + calm Korean architect narration
    mixed_wav = WORK_DIR / "final_audio.wav"
    if mixed_wav.exists() and "--resynth" not in sys.argv:
        print("[3/4] Reusing verified final_audio.wav...")
    else:
        print("[3/4] Synthesizing synced architectural ASMR foley + calm architect voiceover...")
        asmr_wav = synth_architectural_asmr_foley(WORK_DIR / "arch_asmr.wav", duration=DURATION)
        voice_segs = synth_voice_steps(WORK_DIR)

        inputs = ["-i", str(asmr_wav)]
        f_parts = ["[0:a]volume=0.95[asmr]"]
        mix_labels = ["[asmr]"]
        for idx, (vp, start_s, _dur) in enumerate(voice_segs, start=1):
            inputs += ["-i", str(vp)]
            ms = int(round(start_s * 1000))
            f_parts.append(f"[{idx}:a]adelay={ms}|{ms},volume=1.15[v{idx}]")
            mix_labels.append(f"[v{idx}]")
        f_parts.append(
            f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:dropout_transition=0:normalize=0,"
            f"loudnorm=I=-15.5:TP=-1.0:LRA=9,atrim=0:{DURATION:.3f}[aout]"
        )
        run_ffmpeg(
            inputs + ["-filter_complex", ";".join(f_parts), "-map", "[aout]", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(mixed_wav)],
            desc="mix_highend_audio",
        )

    # 4) Composite final broadcast-grade 1080p 30fps MP4
    print("[4/4] Compositing final High-End 3D MP4 + QA sheets...")
    v_inputs = ["-i", str(raw_3d_mp4), "-i", str(header_png)]
    v_filter = ["[0:v][1:v]overlay=0:0:eof_action=repeat[b0]"]
    prev = "b0"
    for i, (cp, st_t, en_t) in enumerate(cap_pngs, start=2):
        v_inputs += ["-i", str(cp)]
        nxt = f"b{i-1}"
        v_filter.append(f"[{prev}][{i}:v]overlay=0:0:eof_action=repeat:enable='between(t,{st_t:.2f},{en_t:.2f})'[{nxt}]")
        prev = nxt
    v_inputs += ["-i", str(mixed_wav)]
    audio_idx = 2 + len(cap_pngs)

    final_mp4 = OUT_DIR / "formatB_하이엔드_매립마이너스걸레받이_LED_3D.mp4"
    run_ffmpeg(
        v_inputs
        + [
            "-filter_complex", ";".join(v_filter),
            "-map", f"[{prev}]", "-map", f"{audio_idx}:a",
            "-c:v", "libx264", "-preset", "medium", "-crf", "15", "-bf", "0",
            "-x264-params", "aq-mode=2:ipratio=1.1:pbratio=1.0",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-t", f"{DURATION:.3f}", str(final_mp4),
        ],
        desc="compose_final_highend",
    )

    # Export 8-step QA sheet + full-res hero frame
    ff = get_ffmpeg_exe()
    sheet = Image.new("RGB", (360 * 4, 640 * 2), (16, 18, 24))
    sample_ts = [1.4, 5.2, 8.8, 10.6, 13.8, 15.8, 18.2, 22.8]
    qa_dir = WORK_DIR / "_final_qa"
    qa_dir.mkdir(exist_ok=True)
    for idx, t in enumerate(sample_ts):
        fp = qa_dir / f"q_{idx}.png"
        subprocess.run(
            [ff, "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{t:.2f}", "-i", str(final_mp4), "-frames:v", "1", str(fp)],
            check=False,
        )
        if fp.exists():
            im = Image.open(fp).convert("RGB").resize((360, 640), Image.Resampling.LANCZOS)
            sheet.paste(im, ((idx % 4) * 360, (idx // 4) * 640))
    qa_sheet = OUT_DIR / "formatB_highend_qa_sheet.jpg"
    sheet.save(qa_sheet, quality=92)

    hero_png = OUT_DIR / "formatB_highend_hero.png"
    subprocess.run(
        [ff, "-hide_banner", "-loglevel", "error", "-y", "-ss", "22.80", "-i", str(final_mp4), "-frames:v", "1", str(hero_png)],
        check=False,
    )

    if DRIVE_OUT.parent.exists():
        DRIVE_OUT.mkdir(parents=True, exist_ok=True)
        for f in [final_mp4, qa_sheet, hero_png]:
            if f.exists():
                shutil.copy2(f, DRIVE_OUT / f.name)

    print(f"\n=== FORMAT B HIGH-END COMPLETE: {final_mp4} ({DURATION:.2f}s @ {FPS}fps) ===")


if __name__ == "__main__":
    main()
