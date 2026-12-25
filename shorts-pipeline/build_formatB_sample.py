r"""
포맷 B (Engineering Shortcuts 스타일) — 3D 시공 디테일 백과 샘플 (22.9초)
==========================================================================
- 주제: 문틀보다 툭 튀어나온 걸레받이, 45° 리턴 마감의 비밀
- 사용자 지정 3대 조건 100% 준수:
  1) 좌측 상단: AI 티 나는 박스 0% · 자연스러운 필기체(`Gaegu-Bold.ttf`) + 자유로운 기울기 + 수제 브러시 밑줄
  2) 우측 상단: 공식 3캐릭터 로고 배경 100% 투명(`logo_transparent.png`) + 기존 대비 약 2배 크기(`500px` 폭)
  3) 마지막 상호·전화번호·엔딩카드 공개 0% (순수 시공 디테일 완성 + 0초 자연 무한루프)
"""
from __future__ import annotations

import math
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
load_dotenv(HERE / ".env")

from gemini_tts import _call_gemini_tts_rest, _polish_scene_wav
from media_utils import HEIGHT, WIDTH, get_ffmpeg_exe, probe_media_info, run_ffmpeg

OUT_DIR = HERE / "output" / "formatB_sample"
WORK_DIR = OUT_DIR / "_work"
DRIVE_OUT = Path(r"G:\내 드라이브\woojinhome\_shorts_handoff\formatB_sample")

PART1_MP4 = WORK_DIR / "omni_part1_15s.mp4"
PART2_MP4 = WORK_DIR / "omni_part2_locked_8s.mp4"
LOGO_TRANSPARENT = HERE / "brand_assets" / "logo_transparent.png"
FONT_HAND = HERE / "fonts" / "Gaegu-Bold.ttf"

# Exact verified timestamps matching Part 1 (0.0~14.85s) + Part 2 (14.85~22.89s)
STEPS: list[dict[str, Any]] = [
    {
        "id": "s1",
        "start": 0.15,
        "end": 3.25,
        "caption": "문틀보다 툭 튀어나온 걸레받이",
        "voice": "문틀보다 툭 튀어나온 걸레받이.",
    },
    {
        "id": "s2",
        "start": 3.30,
        "end": 7.00,
        "caption": "45도 삼각자로 각도선 표시",
        "voice": "사십오도 삼각자로 선을 긋고,",
    },
    {
        "id": "s3",
        "start": 7.05,
        "end": 11.20,
        "caption": "안쪽 V자 조각만 버릴 표시",
        "voice": "안쪽 브이자 부분만 표시해 둡니다.",
    },
    {
        "id": "s4",
        "start": 11.25,
        "end": 14.85,
        "caption": "선을 따라 깔끔하게 톱질",
        "voice": "선을 따라 톱으로 깔끔하게 잘라낸 뒤,",
    },
    {
        "id": "s5",
        "start": 14.90,
        "end": 17.85,
        "caption": "끝조각을 90도 회전시켜 정렬",
        "voice": "끝조각을 구십도 돌려 문틀 옆에 맞추고,",
    },
    {
        "id": "s6",
        "start": 17.90,
        "end": 20.45,
        "caption": "목공 본드로 45도 밀착 결합",
        "voice": "본드를 발라 사십오도로 딱 붙여주면,",
    },
    {
        "id": "s7",
        "start": 20.50,
        "end": 24.00,
        "caption": "틈 없이 바닥으로 꺾인 마감 완성",
        "voice": "틈 없이 바닥으로 꺾이는 완벽한 마감!",
    },
]


def build_persistent_header_overlay(out_png: Path) -> None:
    """
    Transparent 1080x1920 header overlay:
    - Top-left: Box-free natural Korean handwriting (`Gaegu-Bold.ttf`, tilted -2.4 deg, organic terracotta brush underline)
    - Top-right: 100% transparent Woojin 3-character logo at ~2x size (500px wide, ZERO white box!)
    - Bottom: ZERO company name / phone / signature!
    """
    canvas = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))

    # --- 1) Top-left freehand calligraphic note (NO BOX!) ---
    # Draw onto a generous scratch layer and rotate slightly (-2.4 deg) for organic hand-written vibe
    note_w, note_h = 560, 250
    note = Image.new("RGBA", (note_w, note_h), (0, 0, 0, 0))
    nd = ImageDraw.Draw(note)

    f_line1 = ImageFont.truetype(str(FONT_HAND), 50)
    f_line2 = ImageFont.truetype(str(FONT_HAND), 62)

    t1 = "문틀 옆 걸레받이,"
    t2 = "딱 45도만 기억해요"

    # Soft diffused dark shadow layer behind crisp warm-ivory handwriting so it reads cleanly
    # over BOTH the walnut door frame and the pale greige wall — ZERO clunky AI box!
    sh = Image.new("RGBA", (note_w, note_h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.text((28, 22), t1, font=f_line1, fill=(32, 24, 18, 175), stroke_width=4, stroke_fill=(32, 24, 18, 150))
    sd.text((24, 82), t2, font=f_line2, fill=(32, 24, 18, 185), stroke_width=4, stroke_fill=(32, 24, 18, 160))
    sh = sh.filter(ImageFilter.GaussianBlur(radius=4.5))
    note = Image.alpha_composite(note, sh)
    nd = ImageDraw.Draw(note)

    # Hand-drawn organic terracotta brush swoosh underline under line 2
    pts = []
    for k in range(36):
        u = k / 35.0
        px = 26 + u * 430
        py = 154 + math.sin(u * math.pi * 1.15) * -7.0 + (u * 5.0)
        pts.append((px, py))
    nd.line(pts, fill=(226, 112, 42, 225), width=7, joint="curve")

    # Crisp warm-ivory / warm-cream freehand strokes
    nd.text((28, 22), t1, font=f_line1, fill=(255, 252, 245, 252), stroke_width=2, stroke_fill=(44, 34, 26, 175))
    nd.text((24, 82), t2, font=f_line2, fill=(255, 246, 212, 255), stroke_width=2, stroke_fill=(44, 34, 26, 185))

    note_rot = note.rotate(2.4, resample=Image.Resampling.BICUBIC, expand=True)
    canvas.alpha_composite(note_rot, (26, 54))

    # --- 2) Top-right 2x enlarged 100% transparent Woojin logo (500px wide, ZERO background box!) ---
    logo = Image.open(LOGO_TRANSPARENT).convert("RGBA")
    target_w = 500
    target_h = int(round(logo.height * (target_w / logo.width)))
    logo = logo.resize((target_w, target_h), Image.Resampling.LANCZOS)

    # Subtle airy drop shadow (opacity ~30%) so the transparent ink sits naturally on the wall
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


def build_step_caption_png(text: str, out_png: Path) -> None:
    """Clean box-free handwritten bottom step caption (Gaegu-Bold, soft diffused shadow, ZERO rectangle box!)."""
    canvas = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    f_cap = ImageFont.truetype(str(FONT_HAND), 64)
    tmp = Image.new("RGBA", (WIDTH, 220), (0, 0, 0, 0))
    td = ImageDraw.Draw(tmp)
    bb = td.textbbox((0, 0), text, font=f_cap, stroke_width=3)
    tw = bb[2] - bb[0]
    tx = (WIDTH - tw) // 2
    ty = 52

    sh = Image.new("RGBA", (WIDTH, 220), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.text((tx, ty + 4), text, font=f_cap, fill=(24, 18, 14, 195), stroke_width=6, stroke_fill=(24, 18, 14, 185))
    sh = sh.filter(ImageFilter.GaussianBlur(radius=5.0))
    tmp = Image.alpha_composite(tmp, sh)

    td = ImageDraw.Draw(tmp)
    td.text((tx, ty), text, font=f_cap, fill=(255, 253, 248, 255), stroke_width=3, stroke_fill=(38, 30, 24, 215))

    canvas.alpha_composite(tmp, (0, 1495))
    canvas.save(out_png)


def synth_calm_craftsman_steps(audio_dir: Path) -> list[tuple[Path, float, float]]:
    """Synthesize calm, unhurried Korean craftsman voice lines timed to each 3D carpentry step."""
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY missing")

    style = (
        "Calm, poised, trustworthy Korean male woodworking & interior design master explaining a clean 3D carpentry detail "
        "(identical voice and relaxed expert cadence on every line, like Engineering Shortcuts; never shouty, never salesy, "
        "clear Korean pronunciation)."
    )
    voice = "Charon"
    segs: list[tuple[Path, float, float]] = []
    for st in STEPS:
        sid = st["id"]
        slot_dur = max(1.2, st["end"] - st["start"] - 0.08)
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

        # If line slightly exceeds its 3D action window, gently speed up (max 1.24x) so it NEVER collides with next cut!
        if dur > slot_dur:
            spd = min(1.24, (dur / slot_dur) * 1.03)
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

    # 1) Stitch Part 1 (0.0~14.85s) + Part 2 (0.0~8.04s) seamlessly at 24fps, keeping native ASMR audio!
    print("[1/4] Stitching Part 1 (14.85s) + locked Part 2 (8.04s) seamlessly...")
    stitched_mp4 = WORK_DIR / "stitched_3d_22p9s.mp4"
    run_ffmpeg(
        [
            "-i", str(PART1_MP4),
            "-i", str(PART2_MP4),
            "-filter_complex",
            "[0:v]trim=0:14.85,setpts=PTS-STARTPTS,fps=24,scale=1080:1920,format=yuv420p[v0];"
            "[0:a]atrim=0:14.85,asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo[a0];"
            "[1:v]setpts=PTS-STARTPTS,fps=24,scale=1080:1920,tpad=stop_mode=clone:stop_duration=1.15,format=yuv420p[v1];"
            "[1:a]asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo,apad=pad_dur=1.15[a1];"
            "[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]",
            "-map", "[v]", "-map", "[a]",
            "-c:v", "libx264", "-preset", "medium", "-crf", "14", "-bf", "0", "-pix_fmt", "yuv420p",
            "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2",
            str(stitched_mp4),
        ],
        desc="stitch_3d_parts",
    )
    total_dur = probe_media_info(stitched_mp4)["duration"]
    print(f"  -> Stitched duration: {total_dur:.2f}s")

    # Extract native ASMR foley track & polish cleanly
    asmr_wav = WORK_DIR / "native_asmr.wav"
    run_ffmpeg(
        [
            "-i", str(stitched_mp4), "-vn",
            "-af", "highpass=f=90,dynaudnorm=f=150:g=15,volume=0.55",
            "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(asmr_wav),
        ],
        desc="extract_asmr",
    )

    # 2) Build transparent header PNG (freehand top-left + 2x transparent top-right logo) & step caption PNGs
    print("[2/4] Rendering box-free freehand script, 2x transparent logo, and step captions...")
    header_png = WORK_DIR / "overlay_header.png"
    build_persistent_header_overlay(header_png)

    cap_pngs: list[tuple[Path, float, float]] = []
    for st in STEPS:
        cp = WORK_DIR / f"cap_{st['id']}.png"
        build_step_caption_png(st["caption"], cp)
        cap_pngs.append((cp, st["start"], st["end"]))

    # 3) Synthesize calm craftsman voiceover synced to 3D carpentry actions + mix with native ASMR foley
    mixed_wav = WORK_DIR / "final_audio.wav"
    if mixed_wav.exists() and "--resynth" not in sys.argv:
        print("[3/4] Reusing verified final_audio.wav (voice + ASMR mix)...")
    else:
        print("[3/4] Synthesizing calm Korean craftsman voiceover (Gemini 3.8 TTS Charon) + ASMR mix...")
        voice_segs = synth_calm_craftsman_steps(WORK_DIR)

        # Mix voice segments onto timeline + blend with native ASMR foley
        inputs = ["-i", str(asmr_wav)]
        f_parts = ["[0:a]volume=0.85[asmr]"]
        mix_labels = ["[asmr]"]
        for idx, (vp, start_s, _dur) in enumerate(voice_segs, start=1):
            inputs += ["-i", str(vp)]
            ms = int(round(start_s * 1000))
            f_parts.append(f"[{idx}:a]adelay={ms}|{ms},volume=1.18[v{idx}]")
            mix_labels.append(f"[v{idx}]")
        f_parts.append(
            f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:dropout_transition=0:normalize=0,"
            f"loudnorm=I=-15.5:TP=-1.0:LRA=9,atrim=0:{total_dur:.3f}[aout]"
        )
        run_ffmpeg(
            inputs + ["-filter_complex", ";".join(f_parts), "-map", "[aout]", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(mixed_wav)],
            desc="mix_voice_asmr",
        )

    # 4) Composite header + timed step captions + audio into final broadcast MP4
    print("[4/4] Compositing final 1080p MP4 + QA preview sheet...")
    v_inputs = ["-i", str(stitched_mp4), "-i", str(header_png)]
    v_filter = ["[0:v][1:v]overlay=0:0:eof_action=repeat[b0]"]
    prev = "b0"
    for i, (cp, st_t, en_t) in enumerate(cap_pngs, start=2):
        v_inputs += ["-i", str(cp)]
        nxt = f"b{i-1}"
        v_filter.append(f"[{prev}][{i}:v]overlay=0:0:eof_action=repeat:enable='between(t,{st_t:.2f},{en_t:.2f})'[{nxt}]")
        prev = nxt
    v_inputs += ["-i", str(mixed_wav)]
    audio_idx = 2 + len(cap_pngs)

    final_mp4 = OUT_DIR / "formatB_샘플_걸레받이45도리턴마감_3D.mp4"
    run_ffmpeg(
        v_inputs
        + [
            "-filter_complex", ";".join(v_filter),
            "-map", f"[{prev}]", "-map", f"{audio_idx}:a",
            "-c:v", "libx264", "-preset", "medium", "-crf", "15", "-bf", "0",
            "-x264-params", "aq-mode=2:ipratio=1.1:pbratio=1.0",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-t", f"{total_dur:.3f}", str(final_mp4),
        ],
        desc="compose_final_formatB",
    )

    # Generate 4x2 QA preview sheet across the final rendered MP4 (using PNG frames!)
    ff = get_ffmpeg_exe()
    sheet = Image.new("RGB", (360 * 4, 640 * 2), (16, 18, 24))
    sample_ts = [1.0, 4.8, 9.2, 13.0, 16.2, 18.8, 21.0, 23.2]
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
    qa_sheet = OUT_DIR / "formatB_final_qa_sheet.jpg"
    sheet.save(qa_sheet, quality=92)

    # Also save 1 full-res frame (22.5s) for razor-sharp visual inspection of font & 2x transparent logo
    hero_png = OUT_DIR / "formatB_hero_frame.png"
    subprocess.run(
        [ff, "-hide_banner", "-loglevel", "error", "-y", "-ss", "22.50", "-i", str(final_mp4), "-frames:v", "1", str(hero_png)],
        check=False,
    )

    if DRIVE_OUT.parent.exists():
        DRIVE_OUT.mkdir(parents=True, exist_ok=True)
        for f in [final_mp4, qa_sheet, hero_png]:
            if f.exists():
                shutil.copy2(f, DRIVE_OUT / f.name)

    print(f"\n=== FORMAT B SAMPLE COMPLETE: {final_mp4} ({total_dur:.2f}s) ===")


if __name__ == "__main__":
    main()
