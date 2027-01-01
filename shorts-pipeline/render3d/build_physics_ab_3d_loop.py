r"""
우진토탈하우징 15번 기법 (`physics_ab_3d_loop` · BuildPedia 45.8만뷰형) 5배 고속·완전체 마스터 제작기 (v3)
- 5배 고속화 (`--fast-2x` 기본 활성): 24fps(624f) + persistent_data + animation=True + 720x1280@12샘플 -> lanczos+unsharp 1080x1920 업스케일 + Shot 6 PIL 상하 분할(0.4초)
- 하부장 Z-fighting 0% / 자연 화이트오크 질감 / 연속 고광택 시안 액체 리본 / 철근 콘크리트 단면 + 입체 냉기 화살표
- 통합관리센터 `🧊 3D 영상 스튜디오` 탭에서 에이전트 토큰 0으로 직접 실행 가능 (`--custom-lines-json`, `--out-name`)

사용법:
  shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\render3d\build_physics_ab_3d_loop.py --sample sample1
  shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\render3d\build_physics_ab_3d_loop.py --sample sample2
  shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\render3d\build_physics_ab_3d_loop.py --sample all
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import subprocess
import sys
import time
import wave
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
PIPELINE_DIR = HERE.parent
REPO_ROOT = PIPELINE_DIR.parent
if str(PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(PIPELINE_DIR))

from dotenv import load_dotenv
from gemini_tts import _call_gemini_tts_rest

for env_p in (
    REPO_ROOT / "woojin-blog-studio" / ".env",
    PIPELINE_DIR / ".env",
    REPO_ROOT / ".env",
):
    if env_p.exists():
        load_dotenv(env_p, override=False)

def _resolve_blender_exe() -> Path:
    import shutil
    for env_key in ("BLENDER_EXE", "BLENDER_BIN"):
        val = (os.environ.get(env_key) or "").strip()
        if val and Path(val).is_file():
            return Path(val)
    found = shutil.which("blender")
    if found and Path(found).is_file():
        return Path(found)
    cands: list[Path] = []
    if os.name == "nt":
        pf = Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")) / "Blender Foundation"
        if pf.is_dir():
            for d in sorted(pf.glob("Blender*"), reverse=True):
                cands.append(d / "blender.exe")
        la = os.environ.get("LOCALAPPDATA", "")
        if la:
            cands.append(Path(la) / "Programs" / "Blender" / "blender-5.3.1-windows-x64" / "blender.exe")
    else:
        cands.extend([Path("/usr/bin/blender"), Path("/usr/local/bin/blender"), Path("/snap/bin/blender"), Path("/opt/blender/blender")])
    for c in cands:
        if c.is_file():
            return c
    return Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Blender" / "blender-5.3.1-windows-x64" / "blender.exe"


BLENDER_EXE = _resolve_blender_exe()
OUT_ROOT = PIPELINE_DIR / "output" / "physics_ab_3d_samples"
WORK_ROOT = OUT_ROOT / "_work"
PREVIEWS_DIR = PIPELINE_DIR / "preview_clips"
FONT_SUB = PIPELINE_DIR / "fonts" / "Cafe24Ssurround.ttf"
LOGO_PATH = PIPELINE_DIR / "brand_assets" / "logo_transparent.png"
FPS = 24

SAMPLES: dict[str, dict[str, Any]] = {
    "sample1": {
        "id": "sample1_sink_drip_groove",
        "filename": "physics3d_sample1_싱크대_물끊기홈_AB루프.mp4",
        "blender_script": HERE / "blender_sample1_sink_drip.py",
        "sfx_mode": "water_grinder",
        "split_top_label": "물끊기 홈 없음 ❌ (하부장 문짝 침투)",
        "split_bot_label": "3mm 물끊기 홈 ✅ (수직 낙하 차단)",
        "split_src_a_start": 272,  # Shot 3: water crawling onto oak door + wet stain
        "split_src_b_start": 488,  # Shot 5: water beading at drip groove + falling clear
        "split_crop_a_y": 0.14,
        "split_crop_b_y": 0.18,
        "lines": [
            (0.05, 2.55, "물방울이 이렇게 유턴합니다!", ["물방울이", "유턴합니다!"]),
            (2.80, 7.60, "싱크대 상판이 바깥으로 기울었는데 왜 물이 안 떨어질까요?", ["싱크대", "기울었는데", "안", "떨어질까요?"]),
            (7.95, 13.30, "표면장력 때문에 바닥면을 타고 하부장 문짝까지 기어 들어갑니다.", ["표면장력", "바닥면을", "하부장", "문짝까지"]),
            (13.60, 16.05, "이제 아래에 작은 홈을 팝니다.", ["작은", "홈을", "팝니다."]),
            (16.30, 22.30, "같은 물방울, 같은 경사. 하지만 홈에서 맺히더니 뚝 떨어집니다.", ["홈에서", "맺히더니", "뚝", "떨어집니다."]),
            (22.60, 24.35, "이게 바로 물끊기 홈입니다.", ["물끊기", "홈입니다."]),
            (24.50, 25.92, "이 홈 하나를 빼버리면...", ["홈", "하나를", "빼버리면..."]),
        ],
    },
    "sample2": {
        "id": "sample2_corner_thermal_bridge",
        "filename": "physics3d_sample2_아파트모서리_꺾임단열_AB루프.mp4",
        "blender_script": HERE / "blender_sample2_thermal_bridge.py",
        "sfx_mode": "thermal_snap",
        "split_top_label": "꺾임 단열 없음 ❌ (열교 결로·곰팡이)",
        "split_bot_label": "30cm 꺾임 단열 ✅ (냉기 완벽 차단)",
        "split_src_a_start": 272,  # Shot 3: cold arrow plunging into corner + organic mold
        "split_src_b_start": 470,  # Shot 5: 30cm return insulation blocking cold + dry corner
        "split_crop_a_y": 0.16,
        "split_crop_b_y": 0.12,
        "lines": [
            (0.05, 2.55, "모서리만 곰팡이가 피어오릅니다!", ["모서리만", "곰팡이가", "피어오릅니다!"]),
            (2.80, 7.60, "외벽에 단열재를 두껍게 붙였는데 왜 여기만 젖을까요?", ["단열재를", "두껍게", "여기만", "젖을까요?"]),
            (7.95, 13.30, "차가운 냉기가 옆 콘크리트 벽을 타고 실내 코너로 우회합니다.", ["냉기가", "콘크리트", "코너로", "우회합니다."]),
            (13.60, 16.05, "이제 삼십 센티 꺾임 단열을 넣습니다.", ["삼십", "센티", "꺾임", "단열을"]),
            (16.30, 22.30, "같은 겨울 냉기, 같은 외벽. 하지만 꺾임 보드에 막혀 뽀송합니다.", ["꺾임", "보드에", "막혀", "뽀송합니다."]),
            (22.60, 24.35, "이게 바로 열교 차단 단열입니다.", ["열교", "차단", "단열입니다."]),
            (24.50, 25.92, "이 꺾임 단열을 빼버리면...", ["꺾임", "단열을", "빼버리면..."]),
        ],
    },
}


def run_cmd(cmd: list[str], desc: str) -> None:
    print(f"[RUN] {desc}", flush=True)
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        print(res.stdout[-1200:])
        print(res.stderr[-1200:])
        raise RuntimeError(f"{desc} failed (rc={res.returncode})")


def synth_sfx_track(out_wav: Path, mode: str, duration: float = 26.0, sr: int = 44100) -> None:
    n = int(duration * sr)
    buf = np.zeros(n, dtype=np.float64)
    rng = np.random.default_rng(42)

    def add_tone(t0: float, dur: float, f0: float, f1: float, amp: float, env="exp"):
        i0 = max(0, int(t0 * sr))
        i1 = min(n, int((t0 + dur) * sr))
        if i1 <= i0:
            return
        t = np.linspace(0.0, (i1 - i0) / sr, i1 - i0, endpoint=False)
        freq = np.linspace(f0, f1, len(t))
        phase = 2.0 * math.pi * np.cumsum(freq) / sr
        sig = np.sin(phase)
        e = np.exp(-t * (6.5 / max(0.02, dur))) if env == "exp" else np.sin(math.pi * t / max(0.01, dur))
        buf[i0:i1] += sig * e * amp

    def add_noise(t0: float, dur: float, amp: float, lp_k: int = 12):
        i0 = max(0, int(t0 * sr))
        i1 = min(n, int((t0 + dur) * sr))
        if i1 <= i0:
            return
        raw = rng.standard_normal(i1 - i0)
        kernel = np.ones(lp_k) / lp_k
        filt = np.convolve(raw, kernel, mode="same")
        t = np.linspace(0.0, 1.0, i1 - i0)
        env = np.minimum(1.0, np.minimum(t * 10.0, (1.0 - t) * 10.0))
        buf[i0:i1] += filt * env * amp

    if mode == "water_grinder":
        add_noise(0.0, 13.4, 0.028, lp_k=18)
        add_noise(16.2, 26.0, 0.024, lp_k=18)
        for td in (0.45, 5.2, 8.8, 11.8, 17.5, 25.2):
            add_tone(td, 0.14, 520, 980, 0.18, env="exp")
        add_noise(13.55, 2.30, 0.15, lp_k=4)
        add_tone(13.55, 2.30, 310, 340, 0.10, env="sine")
        add_tone(13.55, 2.30, 620, 680, 0.06, env="sine")
        add_tone(16.02, 0.55, 1318.5, 1318.5, 0.24, env="exp")
        add_tone(16.02, 0.40, 2637.0, 2637.0, 0.10, env="exp")
        add_tone(20.75, 0.18, 380, 1150, 0.30, env="exp")
        add_tone(23.65, 0.18, 400, 1180, 0.25, env="exp")
    else:
        add_noise(0.0, 13.4, 0.032, lp_k=36)
        add_noise(16.2, 26.0, 0.022, lp_k=36)
        for td in (0.5, 8.6, 11.2, 25.2):
            add_tone(td, 0.25, 880, 640, 0.10, env="exp")
        add_noise(13.65, 1.4, 0.11, lp_k=14)
        add_tone(15.10, 0.10, 240, 120, 0.28, env="exp")
        add_tone(15.95, 0.55, 1318.5, 1318.5, 0.24, env="exp")
        add_tone(15.95, 0.40, 2637.0, 2637.0, 0.10, env="exp")
        add_tone(20.40, 0.28, 523.2, 784.0, 0.22, env="exp")
        add_tone(23.55, 0.25, 587.3, 880.0, 0.18, env="exp")

    buf = np.clip(buf, -0.95, 0.95)
    pcm = (buf * 32767.0).astype(np.int16)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def synth_voice_lines(spec: dict[str, Any], work_dir: Path, voice_name: str = "Charon") -> list[tuple[float, float, Path]]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    style = (
        "Consistent calm, crisp, authoritative Korean male building-science architect narrator "
        "(same 30s-40s man throughout; NEVER switch gender or tone). "
        "Clear, measured, documentary-style delivery with crisp articulation and zero hype."
    )
    results: list[tuple[float, float, Path]] = []
    for idx, (t0, t1, text, _hi) in enumerate(spec["lines"]):
        slot_dur = t1 - t0
        # Reuse cached WAV if exact default slot exists, else hash-keyed cache for custom scripts!
        default_fit = work_dir / f"v_{idx:02d}_fit.wav"
        h = hashlib.sha1(f"{voice_name}:{text}".encode("utf-8")).hexdigest()[:8]
        hashed_fit = work_dir / f"v_{idx:02d}_{h}_fit.wav"
        fit_p = default_fit if (default_fit.exists() and not spec.get("_is_custom")) else hashed_fit

        if not fit_p.exists():
            if not api_key:
                raise RuntimeError("GEMINI_API_KEY is missing in .env")
            raw_p = work_dir / f"v_{idx:02d}_{h}_raw.wav"
            audio_bytes = None
            for mdl in ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts"):
                try:
                    audio_bytes = _call_gemini_tts_rest(api_key, text, voice_name, style, model=mdl, timeout_sec=45)
                    break
                except Exception as e:
                    print(f"  [TTS retry {mdl}] {e}")
            if not audio_bytes:
                raise RuntimeError(f"Gemini TTS failed on line {idx}: {text}")
            raw_p.write_bytes(audio_bytes)
            trim_p = work_dir / f"v_{idx:02d}_{h}_trim.wav"
            run_cmd(
                [
                    "ffmpeg", "-y", "-i", str(raw_p),
                    "-af", "silenceremove=start_periods=1:start_silence=0.03:start_threshold=-50dB,"
                           "areverse,silenceremove=start_periods=1:start_silence=0.06:start_threshold=-52dB,areverse",
                    "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", str(trim_p),
                ],
                f"trim_v{idx}",
            )
            pr = subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(trim_p)],
                capture_output=True, text=True,
            )
            dur = float(pr.stdout.strip() or "1.5")
            if dur > slot_dur * 0.96:
                ratio = min(1.38, dur / (slot_dur * 0.94))
                run_cmd(
                    ["ffmpeg", "-y", "-i", str(trim_p), "-af", f"atempo={ratio:.3f}", "-ar", "44100", "-ac", "1", str(fit_p)],
                    f"fit_v{idx}",
                )
            else:
                fit_p.write_bytes(trim_p.read_bytes())
        results.append((t0, t1, fit_p))
    return results


def mix_audio(voice_segs: list[tuple[float, float, Path]], sfx_wav: Path, out_wav: Path) -> None:
    inputs = ["-i", str(sfx_wav)]
    filter_parts = ["[0:a]volume=0.85[sfx]"]
    mix_labels = ["[sfx]"]
    for i, (t0, _t1, vp) in enumerate(voice_segs, start=1):
        inputs += ["-i", str(vp)]
        ms = int(round(t0 * 1000))
        filter_parts.append(f"[{i}:a]adelay={ms}|{ms},volume=1.25[v{i}]")
        mix_labels.append(f"[v{i}]")
    fc = ";".join(filter_parts) + f";{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:normalize=0,loudnorm=I=-20:TP=-1.5:LRA=5[out]"
    run_cmd(
        ["ffmpeg", "-y", *inputs, "-filter_complex", fc, "-map", "[out]", "-t", "26.0", "-ar", "44100", "-ac", "2", str(out_wav)],
        "mix_audio_lufs",
    )


def build_shot6_split_frames(frames_dir: Path, spec: dict[str, Any]) -> None:
    """
    Generate razor-sharp Shot 6 (frames 541..585 @ 24fps, 1.88s) Top/Bottom A/B split frames
    directly from already-rendered Shot 3 (Before) & Shot 5 (After) frames in <0.4s!
    """
    a0 = int(spec["split_src_a_start"])
    b0 = int(spec["split_src_b_start"])
    cy_a = float(spec.get("split_crop_a_y", 0.15))
    cy_b = float(spec.get("split_crop_b_y", 0.15))

    sample_img = Image.open(frames_dir / f"frame_{a0:04d}.jpg")
    w, h = sample_img.size
    bar_h = max(4, int(round(h * 0.004)))
    half_h = (h - bar_h) // 2

    for i, target_f in enumerate(range(541, 586)):
        fa = min(324, a0 + i)
        fb = min(540, b0 + i)
        im_a = Image.open(frames_dir / f"frame_{fa:04d}.jpg").convert("RGB")
        im_b = Image.open(frames_dir / f"frame_{fb:04d}.jpg").convert("RGB")

        ya = min(h - half_h, max(0, int(h * cy_a)))
        yb = min(h - half_h, max(0, int(h * cy_b)))
        top = im_a.crop((0, ya, w, ya + half_h))
        bot = im_b.crop((0, yb, w, yb + half_h))

        canvas = Image.new("RGB", (w, h), (255, 255, 255))
        canvas.paste(top, (0, 0))
        canvas.paste(bot, (0, half_h + bar_h))
        canvas.save(frames_dir / f"frame_{target_f:04d}.jpg", quality=95)
    print(f"[SHOT6_VSTACK] Built 45 razor-sharp split frames (541..585) at {w}x{h}", flush=True)


def build_word_events(spec: dict[str, Any]) -> list[tuple[float, float, str, bool]]:
    events: list[tuple[float, float, str, bool]] = []
    for t0, t1, text, hi_words in spec["lines"]:
        words = text.split()
        if not words:
            continue
        hi_set = set(hi_words)
        weights = [max(2, len(w)) for w in words]
        total_w = sum(weights)
        cur = t0
        usable = (t1 - t0) * 0.96
        for w, wt in zip(words, weights):
            d = usable * (wt / total_w)
            is_hi = (w in hi_set) or any(h in w for h in hi_set)
            events.append((cur, cur + d, w, is_hi))
            cur += d
    return events


def write_ass_subtitles(spec: dict[str, Any], ass_path: Path) -> None:
    font_name = "Cafe24 Ssurround" if FONT_SUB.exists() else "Malgun Gothic"
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: WordWhite,{font_name},88,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,7,3,5,40,40,0,1
Style: WordGold,{font_name},94,&H004FD5FF,&H004FD5FF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,8,3,5,40,40,0,1
Style: SplitBadge,{font_name},42,&H00FFFFFF,&H00FFFFFF,&H00000000,&HC0000000,-1,0,0,0,100,100,0,0,3,10,0,7,30,30,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    def fmt_ts(sec: float) -> str:
        cs = int(round(sec * 100))
        h = cs // 360000
        m = (cs % 360000) // 6000
        s = (cs % 6000) // 100
        c = cs % 100
        return f"{h}:{m:02d}:{s:02d}.{c:02d}"

    rows = []
    for t0, t1, word, is_hi in build_word_events(spec):
        st = "WordGold" if is_hi else "WordWhite"
        rows.append(
            f"Dialogue: 1,{fmt_ts(t0)},{fmt_ts(t1)},{st},,0,0,0,,{{\\pos(540,1390)\\fscx108\\fscy108\\t(0,70,\\fscx100\\fscy100)}}{word}"
        )

    rows.append(f"Dialogue: 2,{fmt_ts(22.55)},{fmt_ts(24.38)},SplitBadge,,0,0,0,,{{\\pos(48,140)}}{spec['split_top_label']}")
    rows.append(f"Dialogue: 2,{fmt_ts(22.55)},{fmt_ts(24.38)},SplitBadge,,0,0,0,,{{\\pos(48,1010)}}{spec['split_bot_label']}")
    ass_path.write_text(header + "\n".join(rows) + "\n", encoding="utf-8")


def build_contact_sheet(video_path: Path, sheet_path: Path) -> None:
    tmp = video_path.parent / "_inspect_frames"
    tmp.mkdir(exist_ok=True)
    times = [0.2, 1.8, 5.2, 10.5, 13.0, 14.8, 17.5, 20.5, 21.8, 23.4, 24.8, 25.8]
    imgs = []
    for i, t in enumerate(times):
        fp = tmp / f"c_{i:02d}.jpg"
        subprocess.run(["ffmpeg", "-y", "-ss", str(t), "-i", str(video_path), "-frames:v", "1", "-q:v", "2", str(fp)], capture_output=True)
        im = Image.open(fp).convert("RGB").resize((360, 640), Image.Resampling.LANCZOS)
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, 140, 32], fill=(0, 0, 0))
        d.text((10, 8), f"#{i+1:02d} {t:05.2f}s", fill=(255, 255, 0))
        imgs.append(im)
    sheet = Image.new("RGB", (4 * 360, 3 * 640), (12, 12, 12))
    for i, im in enumerate(imgs):
        r, c = divmod(i, 4)
        sheet.paste(im, (c * 360, r * 640))
    sheet.save(sheet_path, quality=90)


def build_one_sample(
    sample_key: str,
    *,
    skip_blender: bool = False,
    fast_2x: bool = True,
    custom_lines: list[tuple[float, float, str, list[str]]] | None = None,
    custom_split_labels: tuple[str, str] | None = None,
    out_filename: str | None = None,
    voice_name: str = "Charon",
) -> Path:
    t_start = time.time()
    spec = dict(SAMPLES[sample_key])
    if custom_lines:
        spec["lines"] = custom_lines
        spec["_is_custom"] = True
    if custom_split_labels:
        spec["split_top_label"], spec["split_bot_label"] = custom_split_labels
    if out_filename:
        safe_fn = out_filename if out_filename.lower().endswith(".mp4") else f"{out_filename}.mp4"
        spec["filename"] = safe_fn

    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    work_dir = WORK_ROOT / spec["id"]
    frames_dir = work_dir / "frames"
    work_dir.mkdir(parents=True, exist_ok=True)
    frames_dir.mkdir(parents=True, exist_ok=True)

    # 1. Render pure Blender 3D frames (5x speedup: 24fps, 720x1280 @ 12 TAA, persistent_data + animation=True)
    res_w, res_h, samples = ("720", "1280", "12") if fast_2x else ("1080", "1920", "24")
    if not skip_blender:
        if not BLENDER_EXE.is_file():
            raise FileNotFoundError(f"Blender 5.3.1 not found at {BLENDER_EXE}")
        for old_f in frames_dir.glob("frame_*.jpg"):
            old_f.unlink(missing_ok=True)
        run_cmd(
            [str(BLENDER_EXE), "--background", "--python", str(spec["blender_script"]), "--", str(frames_dir), res_w, res_h, "1", samples],
            f"blender_render_{sample_key}_{res_w}x{res_h}_{samples}spp",
        )

    # 2. Composite crisp Shot 6 Top/Bottom Split frames (541..585) in <0.4s
    build_shot6_split_frames(frames_dir, spec)

    # 3. Synthesize Gemini 3.8 TTS (cached!) + Pure Physical SFX (0% BGM)
    sfx_wav = work_dir / "sfx.wav"
    synth_sfx_track(sfx_wav, spec["sfx_mode"], duration=26.0)
    voice_segs = synth_voice_lines(spec, work_dir, voice_name=voice_name)
    mixed_wav = work_dir / "mixed_audio.wav"
    mix_audio(voice_segs, sfx_wav, mixed_wav)

    # 4. Word-by-word gold-highlighted ASS subtitles
    ass_path = work_dir / "subs.ass"
    write_ass_subtitles(spec, ass_path)

    # 5. Upscale 720p->1080p via lanczos+unsharp + ASS subtitles + top-right transparent logo -> final MP4
    out_mp4 = OUT_ROOT / spec["filename"]
    ass_esc = str(ass_path).replace("\\", "/").replace(":", "\\:")
    fonts_esc = str(PIPELINE_DIR / "fonts").replace("\\", "/").replace(":", "\\:")
    scale_chain = "scale=1080:1920:flags=lanczos,unsharp=3:3:0.35:3:3:0.0," if fast_2x else ""

    if LOGO_PATH.is_file():
        fc = (
            f"[0:v]{scale_chain}ass='{ass_esc}':fontsdir='{fonts_esc}'[subv];"
            f"[2:v]scale=220:-1,format=rgba,colorchannelmixer=aa=0.88[lg];"
            f"[subv][lg]overlay=W-w-36:44[vout]"
        )
        run_cmd(
            [
                "ffmpeg", "-y",
                "-framerate", str(FPS), "-start_number", "0", "-i", str(frames_dir / "frame_%04d.jpg"),
                "-i", str(mixed_wav),
                "-i", str(LOGO_PATH),
                "-filter_complex", fc,
                "-map", "[vout]", "-map", "1:a",
                "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-t", "26.0", "-movflags", "+faststart",
                str(out_mp4),
            ],
            f"mux_final_{sample_key}",
        )
    else:
        run_cmd(
            [
                "ffmpeg", "-y",
                "-framerate", str(FPS), "-start_number", "0", "-i", str(frames_dir / "frame_%04d.jpg"),
                "-i", str(mixed_wav),
                "-vf", f"{scale_chain}ass='{ass_esc}':fontsdir='{fonts_esc}'",
                "-map", "0:v", "-map", "1:a",
                "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-t", "26.0", "-movflags", "+faststart",
                str(out_mp4),
            ],
            f"mux_final_{sample_key}",
        )

    sheet_path = work_dir / f"inspect_{spec['id']}.jpg"
    build_contact_sheet(out_mp4, sheet_path)
    elapsed = time.time() - t_start
    print(f"[DONE] {out_mp4} ({out_mp4.stat().st_size / (1024*1024):.2f} MB) | elapsed={elapsed:.1f}s | inspect={sheet_path}", flush=True)

    # Refresh 2.8s looping preview clip when rebuilding default sample1
    if sample_key == "sample1" and not custom_lines:
        PREVIEWS_DIR.mkdir(parents=True, exist_ok=True)
        prev_mp4 = PREVIEWS_DIR / "physics_ab_3d_loop.mp4"
        fc_prev = (
            "[0:v]trim=start=0.2:duration=1.4,setpts=PTS-STARTPTS,scale=360:640[v1];"
            "[0:v]trim=start=22.7:duration=1.4,setpts=PTS-STARTPTS,scale=360:640[v2];"
            "[v1][v2]concat=n=2:v=1:a=0[vout]"
        )
        run_cmd(
            [
                "ffmpeg", "-y", "-i", str(out_mp4),
                "-filter_complex", fc_prev, "-map", "[vout]", "-an",
                "-c:v", "libx264", "-preset", "fast", "-crf", "26", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                str(prev_mp4),
            ],
            "build_2.8s_preview_clip",
        )
        print(f"[PREVIEW_CLIP] {prev_mp4} ({prev_mp4.stat().st_size / 1024:.1f} KB)", flush=True)

    return out_mp4


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", choices=["sample1", "sample2", "all"], default="all")
    ap.add_argument("--skip-blender", action="store_true")
    ap.add_argument("--full-1080p", action="store_true", help="Render native 1080p@24spp instead of 5x fast 720p->1080p")
    ap.add_argument("--voice", default="Charon")
    ap.add_argument("--out-name", default="")
    ap.add_argument("--custom-lines-json", default="", help="Optional JSON file with custom 7-line script & split labels")
    args = ap.parse_args()

    custom_lines = None
    custom_split_labels = None
    if args.custom_lines_json:
        cfg = json.loads(Path(args.custom_lines_json).read_text(encoding="utf-8"))
        if isinstance(cfg.get("lines"), list) and len(cfg["lines"]) == 7:
            base_slots = SAMPLES[args.sample if args.sample != "all" else "sample1"]["lines"]
            custom_lines = []
            for (t0, t1, _def_txt, _def_hi), item in zip(base_slots, cfg["lines"]):
                if isinstance(item, dict):
                    txt = str(item.get("text", "")).strip()
                    hi = [str(x) for x in (item.get("highlights") or [])]
                else:
                    txt = str(item).strip()
                    hi = txt.split()[-2:] if txt else []
                custom_lines.append((t0, t1, txt, hi))
        if cfg.get("split_top_label") and cfg.get("split_bot_label"):
            custom_split_labels = (str(cfg["split_top_label"]), str(cfg["split_bot_label"]))

    keys = ["sample1", "sample2"] if args.sample == "all" else [args.sample]
    for k in keys:
        build_one_sample(
            k,
            skip_blender=args.skip_blender,
            fast_2x=not args.full_1080p,
            custom_lines=custom_lines,
            custom_split_labels=custom_split_labels,
            out_filename=args.out_name or None,
            voice_name=args.voice,
        )


if __name__ == "__main__":
    main()
