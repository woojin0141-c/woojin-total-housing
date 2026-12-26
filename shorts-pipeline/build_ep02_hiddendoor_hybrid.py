r"""
우진토탈하우징 공식 표준 하이브리드 3D 엔진 — EP.02 〈히든도어(무문선 도어) 매립 프레임 + 메쉬테이프 + 3D 히든 경첩〉
=======================================================================================================================
공식 표준 파이프라인: [Blender 5.3.1 OPTIX 3D 물리 뼈대 (축·단면 100% 고정)] + [Gemini Omni 1.2 Flash V2V 초실사 리렌더 (2×12s 병렬)]
- 3대 브랜드 조건 100% 준수:
  1) 좌측 상단: 박스 없는 자유 필기체(`Gaegu-Bold.ttf`, -2.4° 기울기 + 브러시 밑줄)
  2) 우측 상단: 배경 100% 투명(`logo_transparent.png`) + 2배 크기(`500px`)
  3) 마지막 상호·전화번호·엔딩카드 공개 0%
"""
from __future__ import annotations

import concurrent.futures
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

from build_formatB_sample import build_step_caption_png
from gemini_tts import _call_gemini_tts_rest, _polish_scene_wav
from media_utils import HEIGHT, WIDTH, get_ffmpeg_exe, probe_media_info, run_ffmpeg

BLENDER_EXE = Path(os.getenv("WOOJIN_BLENDER_EXE", "")) if os.getenv("WOOJIN_BLENDER_EXE") else (
    Path(os.getenv("LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))) / "Programs" / "Blender" / "blender-5.3.1-windows-x64" / "blender.exe"
)
BLENDER_SCRIPT = HERE / "render3d" / "blender_ep02_hiddendoor_v2.py"
OMNI_GEN_SCRIPT = Path.home() / ".gemini" / "config" / "plugins" / "gemini-api" / "skills" / "gemini-omni-flash-api" / "scripts" / "video" / "generate_video.py"
LOGO_TRANSPARENT = HERE / "brand_assets" / "logo_transparent.png"
FONT_HAND = HERE / "fonts" / "Gaegu-Bold.ttf"

OUT_DIR = HERE / "output" / "formatB_ep02_hiddendoor"
WORK_DIR = OUT_DIR / "_work"
DRIVE_OUT = Path(r"G:\내 드라이브\woojinhome\_shorts_handoff\formatB_ep02_hiddendoor")

FPS = 24
DURATION = 24.0
BLENDER_SAMPLES = 10  # Fast mathematically-exact 3D spine (~1.05s/frame -> Omni V2V handles cinema micro-textures!)

STEPS: list[dict[str, Any]] = [
    {
        "id": "e2_1",
        "start": 0.15,
        "end": 3.30,
        "caption": "두꺼운 나무 문틀은 이제 그만",
        "voice": "두꺼운 일반 나무 문틀은 이제 그만.",
    },
    {
        "id": "e2_2",
        "start": 3.45,
        "end": 7.70,
        "caption": "보강 각재에 매립 알루미늄 프레임 고정",
        "voice": "보강 각재에 매립용 알루미늄 프레임을 단단히 고정하고,",
    },
    {
        "id": "e2_3",
        "start": 7.85,
        "end": 12.50,
        "caption": "메쉬 테이프와 퍼티로 벽 속에 완전 매립",
        "voice": "크랙 방지 메쉬 테이프를 붙인 뒤 퍼티로 완전히 숨깁니다.",
    },
    {
        "id": "e2_4",
        "start": 12.65,
        "end": 17.30,
        "caption": "안쪽에 3D 히든 경첩을 심어 도어 결합",
        "voice": "문틀 안쪽에 쓰리디 히든 경첩을 심어 도어를 걸어주면,",
    },
    {
        "id": "e2_5",
        "start": 17.45,
        "end": 20.70,
        "caption": "문이 닫히면 경첩까지 감쪽같이 숨김",
        "voice": "문을 닫는 순간 경첩까지 감쪽같이 사라지며,",
    },
    {
        "id": "e2_6",
        "start": 20.52,
        "end": 23.98,
        "caption": "얇은 선 하나만 남는 하이엔드 히든도어",
        "voice": "오직 얇은 선 하나만 남는 완벽한 히든도어 완성!",
    },
]

OMNI_V2V_PROMPT_PART1 = (
    "Re-render this exact 3D architectural hidden-door installation animation with ultra-photorealistic luxury Korean interior "
    "cinematography and physical material realism (V-Ray / Corona architectural studio photography). "
    "Upgrade ONLY surface textures, organic pine wood stud grain & subtle knots, real porous white-grey gypsum cutaway edge, "
    "crisp brushed anodized champagne-silver extruded aluminum frame with matte black EPDM rubber gasket, countersunk brass-center steel screws, "
    "authentic woven fiberglass mesh tape grid texture, smooth creamy joint compound applied by a realistic polished stainless steel putty trowel, "
    "and fine matte warm-greige Venetian limewash plaster wall. "
    "CRITICAL: Keep EVERY single 3D axis, exact cutaway layer thickness, object position, exact animation timing, and camera movement 100% IDENTICAL to the input video. "
    "Do NOT add human hands, do NOT add text, do NOT add logos, do NOT alter geometry. "
    "Sound design: Pure crisp physical carpentry ASMR foley only (solid aluminum seating click, precision cordless screw fastening clicks, mesh tape crisp unroll, stainless steel putty trowel smooth scrape). No speech, no music."
)

OMNI_V2V_PROMPT_PART2 = (
    "Re-render this exact 3D architectural hidden-door hinge & closing animation with ultra-photorealistic luxury Korean interior "
    "cinematography and physical material realism (V-Ray / Corona architectural studio photography). "
    "Upgrade ONLY surface textures, fine matte warm-greige Venetian limewash plaster wall & flush hidden door surface, "
    "precision brushed gunmetal-stainless 3D concealed Tectus hinge cup & gleaming solid brass 3-axis adjustment bolts & articulated steel link arms, "
    "rich matte-black minimalist rosette-less lever handle, natural wide-plank European oak wood flooring grain, crisp recessed shadow-gap baseboard, and soft architectural daylight shadows. "
    "CRITICAL KINEMATICS LOCK: The flush hidden door opens INWARD into the warm-lit room, pivoting STRICTLY on the LEFT hinge side with the matte-black lever handle STRICTLY on the RIGHT edge at all times, "
    "and closes smoothly forward from 52 deg inward-open to 0 deg dead-flush against the wall leaving a razor-sharp 3.5mm perimeter shadow reveal. "
    "NEVER place a handle on the left side, NEVER flip or reverse the door swing direction, and keep EVERY single 3D axis, hinge position, door angle, and camera movement 100% IDENTICAL to the input video. "
    "Do NOT add human hands, do NOT add text, do NOT add logos, do NOT alter geometry. "
    "Sound design: Pure crisp physical architectural ASMR foley only (precision steel hinge seating click, smooth air-damped heavy luxury door swing, satisfying soft-close magnetic door latch click). No speech, no music."
)


def build_ep02_header_overlay(out_png: Path) -> None:
    """User's 3 locked brand conditions: box-free top-left freehand script + 2x transparent 500px top-right logo + zero bottom signature."""
    canvas = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))

    note_w, note_h = 560, 250
    note = Image.new("RGBA", (note_w, note_h), (0, 0, 0, 0))
    f_line1 = ImageFont.truetype(str(FONT_HAND), 46)
    f_line2 = ImageFont.truetype(str(FONT_HAND), 54)

    t1 = "문틀이 사라졌다?!"
    t2 = "히든도어 벽 속 비밀"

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
        px = 26 + u * 410
        py = 144 + math.sin(u * math.pi * 1.15) * -6.5 + (u * 5.0)
        pts.append((px, py))
    nd.line(pts, fill=(224, 132, 54, 230), width=7, joint="curve")

    nd.text((28, 22), t1, font=f_line1, fill=(255, 253, 248, 252), stroke_width=2, stroke_fill=(40, 32, 26, 175))
    nd.text((24, 82), t2, font=f_line2, fill=(255, 244, 210, 255), stroke_width=2, stroke_fill=(40, 32, 26, 185))

    note_rot = note.rotate(2.4, resample=Image.Resampling.BICUBIC, expand=True)
    canvas.alpha_composite(note_rot, (24, 54))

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


def run_omni_v2v(spine_mp4: Path, out_mp4: Path, prompt: str, label: str) -> Path:
    if out_mp4.exists() and out_mp4.stat().st_size > 1_000_000 and "--reomni" not in sys.argv:
        print(f"  [{label}] Reusing existing Omni V2V clip: {out_mp4.name}")
        return out_mp4
    print(f"  [{label}] Launching Gemini Omni 1.2 Flash V2V photorealism pass (1080p, 9:16)...")
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    cmd = [
        sys.executable, str(OMNI_GEN_SCRIPT),
        prompt,
        "--video", str(spine_mp4),
        "--strip-audio",
        "--aspect-ratio", "9:16",
        "--resolution", "1080p",
        "--timeout", "600",
        "--output", str(out_mp4),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    if r.returncode != 0 or not out_mp4.exists():
        print(r.stdout[-600:])
        print(r.stderr[-600:])
        raise RuntimeError(f"Omni V2V failed for {label} (rc={r.returncode})")
    print(f"  [{label}] Complete -> {out_mp4.name} ({out_mp4.stat().st_size / 1048576:.2f} MB)")
    return out_mp4


def synth_voice_steps(audio_dir: Path) -> list[tuple[Path, float, float]]:
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY missing")
    style = (
        "Poised, calm, trustworthy Korean male high-end residential interior architect explaining a luxury flush hidden-door "
        "detail (identical steady refined tone on every sentence, crisp Korean articulation, zero hype, never mention any brand)."
    )
    voice = "Charon"
    segs: list[tuple[Path, float, float]] = []
    for st in STEPS:
        sid = st["id"]
        slot_dur = max(1.5, st["end"] - st["start"] - 0.10)
        raw_wav = audio_dir / f"{sid}_raw.wav"
        pol_wav = audio_dir / f"{sid}_pol.wav"
        fit_wav = audio_dir / f"{sid}_fit.wav"
        final_wav = fit_wav if fit_wav.exists() else pol_wav
        if final_wav.exists() and "--resynth" not in sys.argv:
            segs.append((final_wav, st["start"], probe_media_info(final_wav)["duration"]))
            continue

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
    frames_dir = WORK_DIR / "frames"
    n_frames = int(round(DURATION * FPS))

    # [1/5] Render 576 mathematically exact Blender 5.3.1 OPTIX 3D Spine frames (resumable!)
    if not (frames_dir / f"f_{n_frames - 1:05d}.jpg").exists() or "--rerender-blender" in sys.argv:
        print(f"[1/5] Rendering {n_frames} Blender 3D physics spine frames (720x1280 @ {FPS}fps, {BLENDER_SAMPLES} samples)...")
        subprocess.run(
            [
                str(BLENDER_EXE),
                "--background",
                "--python", str(BLENDER_SCRIPT),
                "--",
                "--mode", "full",
                "--fps", str(FPS),
                "--duration", str(DURATION),
                "--samples", str(BLENDER_SAMPLES),
                "--width", "720",
                "--height", "1280",
                "--out-dir", str(WORK_DIR),
            ],
            check=True,
        )
    else:
        print(f"[1/5] Reusing {n_frames} Blender 3D spine frames...")

    spine_full = WORK_DIR / "blender_spine_24s.mp4"
    spine_p1 = WORK_DIR / "blender_spine_p1_12s.mp4"
    spine_p2 = WORK_DIR / "blender_spine_p2_12s.mp4"
    run_ffmpeg(
        [
            "-framerate", str(FPS), "-i", str(frames_dir / "f_%05d.jpg"),
            "-c:v", "libx264", "-preset", "fast", "-crf", "15", "-pix_fmt", "yuv420p", "-r", str(FPS), str(spine_full),
        ],
        desc="encode_spine_full",
    )
    run_ffmpeg(["-ss", "0.0", "-t", "12.0", "-i", str(spine_full), "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-pix_fmt", "yuv420p", str(spine_p1)], desc="split_spine_p1")
    run_ffmpeg(["-ss", "12.0", "-t", "12.0", "-i", str(spine_full), "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-pix_fmt", "yuv420p", str(spine_p2)], desc="split_spine_p2")

    # [2/5] Run Gemini Omni 1.2 Flash V2V Photorealism Pass on BOTH 12s halves IN PARALLEL!
    print("[2/5] Running parallel 2x12s Gemini Omni 1.2 Flash V2V Photorealism Pass (1080p, 9:16)...")
    omni_p1 = WORK_DIR / "hybrid_omni_p1_12s.mp4"
    omni_p2 = WORK_DIR / "hybrid_omni_p2_12s.mp4"
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
        f1 = ex.submit(run_omni_v2v, spine_p1, omni_p1, OMNI_V2V_PROMPT_PART1, "Omni-Part1")
        f2 = ex.submit(run_omni_v2v, spine_p2, omni_p2, OMNI_V2V_PROMPT_PART2, "Omni-Part2")
        f1.result()
        f2.result()

    # Stitch both 12s photorealistic hybrid halves seamlessly into 24.0s 1080p video + native ASMR track
    hybrid_24s = WORK_DIR / "hybrid_stitched_24s.mp4"
    run_ffmpeg(
        [
            "-i", str(omni_p1), "-i", str(omni_p2),
            "-filter_complex",
            "[0:v]trim=0:12.0,setpts=PTS-STARTPTS,fps=24,scale=1080:1920:flags=lanczos,format=yuv420p[v0];"
            "[0:a]atrim=0:12.0,asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo[a0];"
            "[1:v]trim=0:12.0,setpts=PTS-STARTPTS,fps=24,scale=1080:1920:flags=lanczos,format=yuv420p[v1];"
            "[1:a]atrim=0:12.0,asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo[a1];"
            "[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]",
            "-map", "[v]", "-map", "[a]",
            "-c:v", "libx264", "-preset", "medium", "-crf", "14", "-bf", "0", "-pix_fmt", "yuv420p",
            "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", str(hybrid_24s),
        ],
        desc="stitch_hybrid_24s",
    )

    # [3/5] Polish native Omni ASMR foley + synthesize calm Korean architect narration
    print("[3/5] Mixing native Omni physical ASMR + calm Korean architect narration...")
    asmr_wav = WORK_DIR / "omni_native_asmr.wav"
    run_ffmpeg(
        ["-i", str(hybrid_24s), "-vn", "-af", "highpass=f=85,dynaudnorm=f=150:g=15,volume=0.62", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(asmr_wav)],
        desc="extract_omni_asmr",
    )
    voice_segs = synth_voice_steps(WORK_DIR)
    inputs = ["-i", str(asmr_wav)]
    f_parts = ["[0:a]volume=0.88[asmr]"]
    mix_labels = ["[asmr]"]
    for idx, (vp, start_s, _dur) in enumerate(voice_segs, start=1):
        inputs += ["-i", str(vp)]
        ms = int(round(start_s * 1000))
        f_parts.append(f"[{idx}:a]adelay={ms}|{ms},volume=1.18[v{idx}]")
        mix_labels.append(f"[v{idx}]")
    f_parts.append(
        f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:dropout_transition=0:normalize=0,"
        f"loudnorm=I=-15.5:TP=-1.0:LRA=9,atrim=0:{DURATION:.3f}[aout]"
    )
    mixed_wav = WORK_DIR / "final_audio.wav"
    run_ffmpeg(
        inputs + ["-filter_complex", ";".join(f_parts), "-map", "[aout]", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(mixed_wav)],
        desc="mix_ep02_audio",
    )

    # [4/5] Build locked 3-condition transparent overlays + composite final 1080p MP4
    print("[4/5] Compositing 3 locked brand conditions + step captions into final 1080p MP4...")
    header_png = WORK_DIR / "overlay_header.png"
    build_ep02_header_overlay(header_png)

    cap_pngs: list[tuple[Path, float, float]] = []
    for st in STEPS:
        cp = WORK_DIR / f"cap_{st['id']}.png"
        build_step_caption_png(st["caption"], cp)
        cap_pngs.append((cp, st["start"], st["end"]))

    v_inputs = ["-i", str(hybrid_24s), "-i", str(header_png)]
    v_filter = ["[0:v][1:v]overlay=0:0:eof_action=repeat[b0]"]
    prev = "b0"
    for i, (cp, st_t, en_t) in enumerate(cap_pngs, start=2):
        v_inputs += ["-i", str(cp)]
        nxt = f"b{i-1}"
        v_filter.append(f"[{prev}][{i}:v]overlay=0:0:eof_action=repeat:enable='between(t,{st_t:.2f},{en_t:.2f})'[{nxt}]")
        prev = nxt
    v_inputs += ["-i", str(mixed_wav)]
    audio_idx = 2 + len(cap_pngs)

    final_mp4 = OUT_DIR / "formatB_ep02_하이브리드_히든도어_3D경첩.mp4"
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
        desc="compose_final_ep02",
    )

    # [5/5] Export 8-step Final QA Sheet + Before/After Comparison Sheet + Hero Frame + Drive Backup
    print("[5/5] Exporting QA sheets & Drive backup...")
    ff = get_ffmpeg_exe()
    qa_dir = WORK_DIR / "_final_qa"
    qa_dir.mkdir(exist_ok=True)
    sample_ts = [1.4, 5.4, 9.0, 10.6, 14.0, 16.0, 19.2, 22.8]
    sheet = Image.new("RGB", (360 * 4, 640 * 2), (16, 18, 24))
    for idx, tv in enumerate(sample_ts):
        fp = qa_dir / f"q_{idx}.png"
        subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{tv:.2f}", "-i", str(final_mp4), "-frames:v", "1", str(fp)], check=False)
        if fp.exists():
            sheet.paste(Image.open(fp).convert("RGB").resize((360, 640), Image.Resampling.LANCZOS), ((idx % 4) * 360, (idx // 4) * 640))
    qa_sheet = OUT_DIR / "ep02_final_qa_sheet.jpg"
    sheet.save(qa_sheet, quality=92)

    hero_png = OUT_DIR / "ep02_hero_frame.png"
    subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-ss", "22.80", "-i", str(final_mp4), "-frames:v", "1", str(hero_png)], check=False)

    if DRIVE_OUT.parent.exists():
        DRIVE_OUT.mkdir(parents=True, exist_ok=True)
        for f in [final_mp4, qa_sheet, hero_png]:
            if f.exists():
                shutil.copy2(f, DRIVE_OUT / f.name)

    print(f"\n=== EP.02 HYBRID HIDDEN DOOR COMPLETE: {final_mp4} ({DURATION:.2f}s @ {FPS}fps) ===")


if __name__ == "__main__":
    main()
