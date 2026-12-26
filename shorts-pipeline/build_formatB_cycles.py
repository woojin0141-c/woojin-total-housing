r"""
포맷 B 시네마 에디션 — Blender 5.3.1 Cycles OPTIX 레이트레이싱 하이엔드 매립 마이너스 걸레받이 + 3000K LED
=============================================================================================================
- 진짜 물리 레이트레이싱(Cycles Path Tracing + OPTIX GPU Denoiser + AgX Filmic + 전 부품 Bevel 모따기)
- 24.0초 · 24fps (576프레임) · 720×1280 OPTIX 렌더링 -> Lanczos 초선명 1080×1920 마스터링
- 사용자 지정 3대 조건 100% 준수:
  1) 좌측 상단: 박스 없는 자연스러운 필기체(`Gaegu-Bold.ttf`, -2.4° 기울기 + 브러시 밑줄)
  2) 우측 상단: 배경 100% 투명(`logo_transparent.png`) + 2배 크기(`500px`)
  3) 마지막 상호·전화번호·엔딩카드 공개 0%
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from build_formatB_highend import (
    STEPS,
    build_highend_header_overlay,
    synth_architectural_asmr_foley,
    synth_voice_steps,
)
from build_formatB_sample import build_step_caption_png
from media_utils import get_ffmpeg_exe, run_ffmpeg

import os
BLENDER_EXE = Path(os.getenv("WOOJIN_BLENDER_EXE", "")) if os.getenv("WOOJIN_BLENDER_EXE") else (
    Path(os.getenv("LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))) / "Programs" / "Blender" / "blender-5.3.1-windows-x64" / "blender.exe"
)
BLENDER_SCRIPT = HERE / "render3d" / "blender_highend_shadowgap.py"
OUT_DIR = HERE / "output" / "formatB_cycles"
WORK_DIR = OUT_DIR / "_work"
PREV_AUDIO = HERE / "output" / "formatB_highend_shadowgap" / "_work" / "final_audio.wav"
DRIVE_OUT = Path(r"G:\내 드라이브\woojinhome\_shorts_handoff\formatB_cycles")

FPS = 24
DURATION = 24.0
SAMPLES = 16


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    frames_dir = WORK_DIR / "frames"
    n_frames = int(round(DURATION * FPS))

    # 1) Render 576 path-traced Cycles OPTIX GPU frames (resumable if interrupted!)
    if not (frames_dir / f"f_{n_frames - 1:05d}.jpg").exists() or "--rerender" in sys.argv:
        print(f"[1/4] Rendering {n_frames} Cycles OPTIX path-traced frames (720x1280 @ {FPS}fps, {SAMPLES} samples)...")
        subprocess.run(
            [
                str(BLENDER_EXE),
                "--background",
                "--python", str(BLENDER_SCRIPT),
                "--",
                "--mode", "full",
                "--fps", str(FPS),
                "--duration", str(DURATION),
                "--samples", str(SAMPLES),
                "--width", "720",
                "--height", "1280",
                "--out-dir", str(WORK_DIR),
            ],
            check=True,
        )
    else:
        print(f"[1/4] Reusing {n_frames} rendered Cycles OPTIX frames...")

    # Upscale cleanly via Lanczos + subtle cinema sharpening to crisp 1080x1920 master
    raw_mp4 = WORK_DIR / "raw_cycles_1080p.mp4"
    run_ffmpeg(
        [
            "-framerate", str(FPS),
            "-i", str(frames_dir / "f_%05d.jpg"),
            "-vf", "scale=1080:1920:flags=lanczos,unsharp=3:3:0.35:3:3:0.0",
            "-c:v", "libx264", "-preset", "medium", "-crf", "14", "-bf", "0",
            "-pix_fmt", "yuv420p", "-r", str(FPS), str(raw_mp4),
        ],
        desc="encode_cycles_1080p",
    )

    # 2) Build transparent overlays (3 locked user conditions!)
    print("[2/4] Building freehand script header, 2x transparent logo, and step captions...")
    header_png = WORK_DIR / "overlay_header.png"
    build_highend_header_overlay(header_png)

    cap_pngs: list[tuple[Path, float, float]] = []
    for st in STEPS:
        cp = WORK_DIR / f"cap_{st['id']}.png"
        build_step_caption_png(st["caption"], cp)
        cap_pngs.append((cp, st["start"], st["end"]))

    # 3) Reuse verified synced architectural ASMR + calm Korean architect narration (exact same 24.0s timing!)
    mixed_wav = WORK_DIR / "final_audio.wav"
    if PREV_AUDIO.exists() and not mixed_wav.exists():
        shutil.copy2(PREV_AUDIO, mixed_wav)
    if mixed_wav.exists():
        print("[3/4] Reusing verified synced architectural ASMR + calm architect voiceover...")
    else:
        print("[3/4] Synthesizing architectural ASMR + calm architect voiceover...")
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
            desc="mix_cycles_audio",
        )

    # 4) Composite final broadcast-grade Cycles cinema MP4 + QA sheets
    print("[4/4] Compositing final Cycles 1080p MP4 + QA sheets...")
    v_inputs = ["-i", str(raw_mp4), "-i", str(header_png)]
    v_filter = ["[0:v][1:v]overlay=0:0:eof_action=repeat[b0]"]
    prev = "b0"
    for i, (cp, st_t, en_t) in enumerate(cap_pngs, start=2):
        v_inputs += ["-i", str(cp)]
        nxt = f"b{i-1}"
        v_filter.append(f"[{prev}][{i}:v]overlay=0:0:eof_action=repeat:enable='between(t,{st_t:.2f},{en_t:.2f})'[{nxt}]")
        prev = nxt
    v_inputs += ["-i", str(mixed_wav)]
    audio_idx = 2 + len(cap_pngs)

    final_mp4 = OUT_DIR / "formatB_Cycles시네마_매립마이너스걸레받이_LED_3D.mp4"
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
        desc="compose_final_cycles",
    )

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
    qa_sheet = OUT_DIR / "formatB_cycles_qa_sheet.jpg"
    sheet.save(qa_sheet, quality=92)

    hero_png = OUT_DIR / "formatB_cycles_hero.png"
    subprocess.run(
        [ff, "-hide_banner", "-loglevel", "error", "-y", "-ss", "22.80", "-i", str(final_mp4), "-frames:v", "1", str(hero_png)],
        check=False,
    )

    if DRIVE_OUT.parent.exists():
        DRIVE_OUT.mkdir(parents=True, exist_ok=True)
        for f in [final_mp4, qa_sheet, hero_png]:
            if f.exists():
                shutil.copy2(f, DRIVE_OUT / f.name)

    print(f"\n=== FORMAT B BLENDER CYCLES CINEMA COMPLETE: {final_mp4} ({DURATION:.2f}s @ {FPS}fps) ===")


if __name__ == "__main__":
    main()
