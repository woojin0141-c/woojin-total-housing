r"""
우진토탈하우징 고퀄리티 비포→애프터 매직 디졸브 숏츠 빌더 v2 (EP.01 욕실 디테일 업그레이드 4선)
- ALL 4쌍 100% 픽셀 고정 스튜디오 화보 사진 사용 (저화질 스마트폰/카톡 컷 완전 제거)
- 스튜디오 사진 보정 파이프라인 적용: 잡티/노이즈 클린업 + 음영/하이라이트 S-커브 톤 보정 + 선명도(Clarity) + 웜 건축 색감
- 'AI 연출 예시' 안내 문구 완전 삭제 (브랜드 워터마크만 깔끔하게 유지)
- 기계음 edge-tts 완전 제거 -> 실제 우진 직원 육성(`staff_main`)을 로컬 GPU Qwen3-TTS 원속도 1.0x 문단 통합 합성으로 자연스러운 인간 억양 구현!
- 2종 동시 출력 + 구글 드라이브 자동 백업:
  (A) 6번 스타일 (15초 무음성 오르골 루프)
  (B) 4번 스타일 (직원 육성 보강 한글 꿀팁 버전)
"""
from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from style_manager import resolve_font_path
from universal_style_builder import synth_style_bgm, probe_duration, run_cmd, W, H, FPS

BRAIN_DIR = Path(r"C:\Users\wooji\.gemini\antigravity\brain\3f12f9db-d4f0-4cc8-81f9-7bd410ac63ab")
VOICES_DIR = HERE / "voices"
BRAND_LOGO_PATH = HERE / "brand_assets" / "logo.png"

OUT_DIR = HERE / "output" / "ai_ep01_bathroom_regrets_v2"
WORK_DIR = OUT_DIR / "_work"
DRIVE_OUT = Path(r"G:\내 드라이브\woojinhome\_shorts_handoff\ai_ep01_bathroom_regrets_v2")

# ALL 4 pairs are 100% pixel-locked architectural studio-grade 9:16 photos!
PAIRS = [
    {
        "id": "p01",
        "before": BRAIN_DIR / "korean_apartment_shower_corner_before_1797942668956.jpg",
        "after": BRAIN_DIR / "korean_apartment_shower_corner_after_1797942806846.jpg",
        "badge_before": "1. 녹·물때 끼는 코너 선반",
        "sub_before": "욕실 후회 1순위! 철제 선반 대신",
        "badge_after": "1. 45° 졸리컷 매립 니치",
        "sub_after": "타일 매립 + 3000K 간접등으로 5성급!",
        "voice_before": "욕실 인테리어 후회 일순위, 물때 끼는 철제 코너 선반 대신에",
        "voice_after": "사십오도 졸리컷 매립 선반에 은은한 간접등을 넣으면 호텔처럼 바뀝니다.",
    },
    {
        "id": "p02",
        "before": BRAIN_DIR / "korean_bathroom_shower_before_drain_1797942665769.jpg",
        "after": BRAIN_DIR / "korean_bathroom_shower_after_drain_1797943431716.jpg",
        "badge_before": "2. 시선 깨는 사각 스텐 유가",
        "sub_before": "바닥 한가운데 투박한 배수구 대신",
        "badge_after": "2. 타일 매립 트렌치 유가",
        "sub_after": "벽면 일체형 매립으로 깔끔하게!",
        "voice_before": "바닥 한가운데 시선을 깨는 사각 스테인리스 배수구 대신,",
        "voice_after": "벽면 가장자리로 타일 매립 트렌치 유가를 숨기면 바닥이 훨씬 넓어 보입니다.",
    },
    {
        "id": "p03",
        "before": BRAIN_DIR / "korean_bathroom_before_tp_holder_1797942666002.jpg",
        "after": BRAIN_DIR / "korean_bathroom_after_recessed_niche_1797943507587.jpg",
        "badge_before": "3. 툭 튀어나온 휴지걸이",
        "sub_before": "동선 걸리는 돌출 휴지걸이 대신",
        "badge_after": "3. 벽체 매립 휴지 니치",
        "sub_after": "45° 졸리컷 매립으로 군더더기 제로!",
        "voice_before": "벽면에서 툭 튀어나와 동선에 걸리는 휴지걸이 대신,",
        "voice_after": "타일 벽체 안으로 쏙 매립하면 군더더기 없는 미니멀 욕실이 완성됩니다.",
    },
    {
        "id": "p04",
        "before": BRAIN_DIR / "korean_bathroom_shower_before_1797942664527.jpg",
        "after": BRAIN_DIR / "korean_bathroom_shower_after_final_1797942800570.jpg",
        "badge_before": "4. 배관 노출 크롬 샤워기",
        "sub_before": "복잡한 배관과 호스 노출 대신",
        "badge_after": "4. 블랙 매립 수전 + 스톤 니치",
        "sub_after": "배관 완벽 매립! 5성급 호텔 샤워부스",
        "voice_before": "복잡한 배관이 그대로 드러나는 노출 샤워 수전 대신,",
        "voice_after": "블랙 매립 수전과 스톤 니치로 마감하면 오성급 호텔 부럽지 않습니다.",
    },
]


# ---------------------------------------------------------------------------
# 1. STUDIO ARCHITECTURAL PHOTO RETOUCHING (Blemish + Shadow/Highlight + Tone)
# ---------------------------------------------------------------------------
def _build_studio_lut() -> list[int]:
    """
    Gentle Architectural Digest S-curve + shadow lift:
    - Lifts crushed deep shadows cleanly (dark charcoal tiles stay rich & detailed)
    - Smoothly compresses bright highlights (no blown-out white glare)
    """
    lut: list[int] = []
    for i in range(256):
        x = i / 255.0
        # Soft shadow lift on darks (0.0 -> 0.03) + gentle filmic S-curve
        y = x + 0.045 * math.sin(math.pi * x) * (1.0 - x) - 0.015 * math.sin(2.0 * math.pi * x)
        # Subtle micro-contrast S-curve around midtone
        y = 0.5 + (y - 0.5) * 1.04
        lut.append(max(0, min(255, int(round(y * 255.0)))))
    return lut


_STUDIO_LUT = _build_studio_lut()


def retouch_studio_photo(p: Path) -> Image.Image:
    """High-end interior retouching: clean upscale, blemish/noise smooth, shadow/highlight balance, clarity, subtle vignette."""
    im = ImageOps.exif_transpose(Image.open(p)).convert("RGB")
    sr, dr = im.width / im.height, W / H
    if sr > dr:
        nw = int(im.height * dr)
        im = im.crop(((im.width - nw) // 2, 0, (im.width + nw) // 2, im.height))
    else:
        nh = int(im.width / dr)
        im = im.crop((0, (im.height - nh) // 2, im.width, (im.height + nh) // 2))
    im = im.resize((W, H), Image.Resampling.LANCZOS)

    # 1) Blemish / micro-noise cleanup (blend 22% MedianFilter(3) to polish dust/specks without losing tile crispness)
    clean = im.filter(ImageFilter.MedianFilter(size=3))
    im = Image.blend(im, clean, alpha=0.22)

    # 2) Shadow lift & highlight roll-off tone curve
    r, g, b = im.split()
    r = r.point(_STUDIO_LUT)
    g = g.point(_STUDIO_LUT)
    b = b.point(_STUDIO_LUT)
    # Subtle warm architectural white balance (+2% warm red, -1.5% cool blue)
    r = r.point(lambda v: min(255, int(v * 1.015)))
    b = b.point(lambda v: max(0, int(v * 0.985)))
    im = Image.merge("RGB", (r, g, b))

    # 3) Editorial richness & crisp architectural clarity
    im = ImageEnhance.Color(im).enhance(1.06)
    im = ImageEnhance.Contrast(im).enhance(1.03)
    im = im.filter(ImageFilter.UnsharpMask(radius=1.5, percent=72, threshold=3))

    # 4) Subtle studio edge shading (draws viewer's eye cleanly to the center upgrade, max 14% at corners)
    vig = Image.new("L", (W, H), 255)
    vd = ImageDraw.Draw(vig)
    cx, cy = W / 2.0, H / 2.0
    max_r = math.hypot(cx, cy)
    # Fast banded radial shading (32 rings)
    for k in range(32, 0, -1):
        frac = k / 32.0
        # Only darken outer 35% softly
        dark = max(0.0, (frac - 0.62) / 0.38) ** 2 * 36.0
        val = int(round(255 - dark))
        rx, ry = cx * frac * 1.32, cy * frac * 1.15
        vd.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=val)
    vig = vig.filter(ImageFilter.GaussianBlur(radius=45))
    black = Image.new("RGB", (W, H), (12, 12, 14))
    im = Image.composite(im, black, vig)
    return im


def draw_centered(draw: ImageDraw.ImageDraw, y: int, txt: str, font: ImageFont.FreeTypeFont, fill, stroke_w=0, stroke_fill=(0, 0, 0, 140)):
    bb = draw.textbbox((0, 0), txt, font=font, stroke_width=stroke_w)
    x = (W - (bb[2] - bb[0])) // 2
    draw.text((x, y), txt, font=font, fill=fill, stroke_width=stroke_w, stroke_fill=stroke_fill)


def paste_official_logo_badge(ov: Image.Image, target_w: int = 330, right_margin: int = 38, top_y: int = 72) -> None:
    """Paste official 3-character Woojin Interior Design logo cleanly inside a frosted white rounded pill."""
    if not BRAND_LOGO_PATH.exists():
        return
    raw = Image.open(BRAND_LOGO_PATH).convert("RGBA")
    # Auto-trim surrounding white background to tight content bbox
    bg = Image.new("RGB", raw.size, (255, 255, 255))
    diff = ImageChops.difference(raw.convert("RGB"), bg)
    bbox = diff.getbbox()
    if bbox:
        raw = raw.crop(bbox)
    # Resize logo cleanly preserving aspect ratio
    lw = target_w - 34
    lh = max(24, int(round(raw.height * (lw / raw.width))))
    logo_resized = raw.resize((lw, lh), Image.Resampling.LANCZOS)

    pad_x, pad_y = 17, 14
    pw, ph = lw + pad_x * 2, lh + pad_y * 2
    x0 = W - pw - right_margin
    y0 = top_y

    d = ImageDraw.Draw(ov)
    # Subtle soft drop shadow + crisp frosted white pill
    d.rounded_rectangle([x0 + 2, y0 + 5, x0 + pw + 2, y0 + ph + 5], radius=24, fill=(0, 0, 0, 65))
    d.rounded_rectangle([x0, y0, x0 + pw, y0 + ph], radius=24, fill=(255, 255, 255, 238), outline=(225, 225, 225, 240), width=2)
    ov.paste(logo_resized, (x0 + pad_x, y0 + pad_y), logo_resized)


# ---------------------------------------------------------------------------
# 2. CLEAN BRAND-ONLY OVERLAYS (Official 3-Character Logo + ZERO AI Disclaimer!)
# ---------------------------------------------------------------------------
def build_style6_frame(img_path: Path, label: str, out_png: Path) -> None:
    im = retouch_studio_photo(img_path).convert("RGBA")
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    # Refined editorial BEFORE / AFTER label (exact 588만 ref4 look)
    f_lbl = ImageFont.truetype(str(resolve_font_path("Pretendard-Regular.ttf")), 46)
    draw_centered(d, 520, label, f_lbl, (255, 255, 255, 242), stroke_w=2, stroke_fill=(0, 0, 0, 115))

    # Top-right official 3-character Woojin Interior Design logo pill
    paste_official_logo_badge(ov, target_w=330, right_margin=38, top_y=72)

    # Clean brand-only footer (NO AI disclaimer!)
    f_bot = ImageFont.truetype(str(resolve_font_path("Pretendard-Regular.ttf")), 24)
    draw_centered(d, 1740, "WOOJIN INTERIOR DESIGN · 051-311-0141", f_bot, (255, 255, 255, 185), stroke_w=1, stroke_fill=(0, 0, 0, 100))

    Image.alpha_composite(im, ov).convert("RGB").save(out_png)


def build_style4_frame(img_path: Path, badge: str, sub: str, out_png: Path) -> None:
    im = retouch_studio_photo(img_path).convert("RGBA")
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    # Top-right compact official 3-character Woojin logo pill
    paste_official_logo_badge(ov, target_w=285, right_margin=36, top_y=72)

    f_b = ImageFont.truetype(str(resolve_font_path("HiMelody-Regular.ttf")), 54)
    bb = d.textbbox((0, 0), badge, font=f_b)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    pad_x, pad_y = 28, 16
    bx0, by0 = (W - tw) // 2 - pad_x, 375
    bx1, by1 = bx0 + tw + pad_x * 2, by0 + th + pad_y * 2
    d.rectangle([bx0, by0, bx1, by1], fill=(142, 168, 230, 232))
    d.ellipse([bx0 - 8, by0 - 8, bx0 + 8, by0 + 8], fill=(68, 114, 238, 255))
    d.ellipse([bx1 - 8, by1 - 8, bx1 + 8, by1 + 8], fill=(68, 114, 238, 255))
    d.text((bx0 + pad_x, by0 + pad_y - 4), badge, font=f_b, fill=(255, 255, 255, 255))

    f_s = ImageFont.truetype(str(resolve_font_path("HiMelody-Regular.ttf")), 54)
    draw_centered(d, 515, sub, f_s, (255, 255, 255, 255), stroke_w=3, stroke_fill=(20, 20, 20, 210))

    # Clean brand-only footer (NO AI disclaimer!)
    f_bot = ImageFont.truetype(str(resolve_font_path("Pretendard-Regular.ttf")), 23)
    draw_centered(d, 1745, "WOOJIN INTERIOR DESIGN · 051-311-0141", f_bot, (255, 255, 255, 175), stroke_w=1, stroke_fill=(0, 0, 0, 100))

    Image.alpha_composite(im, ov).convert("RGB").save(out_png)


# ---------------------------------------------------------------------------
# 3. REAL HUMAN VOICE CLONING (100% UNCUT CONTINUOUS AUDIO — ZERO TRANSITION CLIPPING!)
# ---------------------------------------------------------------------------
def generate_human_pair_voices(profile_name: str = "staff_main") -> list[tuple[Path, float, float]]:
    """
    Synthesize each BEFORE + AFTER pair as ONE continuous uncut WAV using real Woojin staff voice
    (native 1.0x speed, ZERO slicing/chopping!).
    Returns list of (uncut_wav_path, total_voice_dur, visual_split_sec) so the visual dissolve
    glides across the natural clause pause while the human voice plays 100% unbroken!
    """
    need_gen = any(not (WORK_DIR / f"s4_{p['id']}_para_trim.wav").exists() for p in PAIRS)
    model = None
    prompt_items = None
    if need_gen:
        import torch
        from qwen_tts import Qwen3TTSModel

        prof_path = VOICES_DIR / profile_name / "profile.json"
        prof = json.loads(prof_path.read_text(encoding="utf-8-sig"))
        ref_wav, ref_text = prof["ref_wav"], prof["ref_text"]
        device = "cuda:0" if torch.cuda.is_available() else "cpu"
        model_id = "Qwen/Qwen3-TTS-12Hz-0.6B-Base"
        print(f"    Loading real human voice cloner ({profile_name}) on {device} (float32, native 1.0x)...")
        model = Qwen3TTSModel.from_pretrained(model_id, device_map=device, dtype=torch.float32)
        prompt_items = model.create_voice_clone_prompt(ref_audio=ref_wav, ref_text=ref_text)
    else:
        print("    ✓ Reusing existing 4 uncut continuous human staff WAVs (zero clipping)!")

    results: list[tuple[Path, float, float]] = []
    for p in PAIRS:
        raw_wav = WORK_DIR / f"s4_{p['id']}_para_raw.wav"
        trim_wav = WORK_DIR / f"s4_{p['id']}_para_trim.wav"

        if not trim_wav.exists():
            import soundfile as sf
            joined = f"{p['voice_before']} {p['voice_after']}"
            wavs, sr = model.generate_voice_clone(
                text=joined,
                language="Korean",
                voice_clone_prompt=prompt_items,
            )
            sf.write(str(raw_wav), wavs[0], sr)
            af = (
                "silenceremove=start_periods=1:start_silence=0.05:start_threshold=-44dB,"
                "areverse,silenceremove=start_periods=1:start_silence=0.05:start_threshold=-44dB,areverse,"
                "highpass=f=80,equalizer=f=220:t=q:w=1.2:g=1.5,equalizer=f=3200:t=q:w=1.4:g=2.0,"
                "loudnorm=I=-15:TP=-1.5:LRA=9"
            )
            run_cmd(["ffmpeg", "-y", "-i", str(raw_wav), "-af", af, "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(trim_wav)], f"polish_{p['id']}")

        tot = probe_duration(trim_wav)

        # Detect natural midpoint pause ONLY for syncing the visual BEFORE->AFTER crossfade (audio stays 100% UNCUT!)
        det = subprocess.run(
            ["ffmpeg", "-hide_banner", "-i", str(trim_wav), "-af", "silencedetect=noise=-34dB:d=0.10", "-f", "null", "-"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        starts = [float(x) for x in re.findall(r"silence_start:\s*([\d.]+)", det.stderr)]
        ends = [float(x) for x in re.findall(r"silence_end:\s*([\d.]+)", det.stderr)]
        mids = [0.5 * (s + (ends[i] if i < len(ends) else s + 0.12)) for i, s in enumerate(starts)]

        l1 = len(re.sub(r"\s+", "", p["voice_before"]))
        l2 = len(re.sub(r"\s+", "", p["voice_after"]))
        expected = tot * (l1 / max(1, l1 + l2))
        cands = [m for m in mids if abs(m - expected) <= 1.2 and 1.2 < m < tot - 1.2]
        split_t = min(cands, key=lambda m: abs(m - expected)) if cands else expected

        print(f"    ✓ {p['id']} UNCUT voice={tot:.2f}s | visual dissolve@{split_t:.2f}s")
        results.append((trim_wav, tot, split_t))
    return results


# ---------------------------------------------------------------------------
# 4. RENDER BOTH V2 SHORTS
# ---------------------------------------------------------------------------
def render_style6_loop() -> Path:
    print("[A] Rendering Style 6 v2 (15.5s Studio Retouched Magic Dissolve Loop)...")
    pair_clips: list[Path] = []
    d_before, d_after, xf = 1.75, 2.55, 0.45

    for p in PAIRS:
        b_png = WORK_DIR / f"s6_{p['id']}_before.png"
        a_png = WORK_DIR / f"s6_{p['id']}_after.png"
        build_style6_frame(p["before"], "BEFORE", b_png)
        build_style6_frame(p["after"], "AFTER", a_png)
        out_pair = WORK_DIR / f"s6_{p['id']}_morph.mp4"

        fc = (
            f"[0:v]scale={W}:{H},fps={FPS},format=yuv420p,trim=0:{d_before:.2f},setpts=PTS-STARTPTS[v0];"
            f"[1:v]scale={W}:{H},fps={FPS},format=yuv420p,trim=0:{d_after:.2f},setpts=PTS-STARTPTS[v1];"
            f"[v0][v1]xfade=transition=fade:duration={xf:.2f}:offset={d_before - xf:.2f},format=yuv420p[v]"
        )
        run_cmd(
            ["ffmpeg", "-y", "-loop", "1", "-i", str(b_png), "-loop", "1", "-i", str(a_png),
             "-filter_complex", fc, "-map", "[v]", "-r", str(FPS),
             "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", str(out_pair)],
            f"s6_{p['id']}",
        )
        pair_clips.append(out_pair)

    concat_txt = WORK_DIR / "s6_concat.txt"
    concat_txt.write_text("\n".join(f"file '{c.as_posix()}'" for c in pair_clips), encoding="utf-8")
    vid_only = WORK_DIR / "s6_vid.mp4"
    run_cmd(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(vid_only)], "s6_concat")

    total_dur = probe_duration(vid_only)
    bgm_wav = WORK_DIR / "s6_musicbox.wav"
    synth_style_bgm("musicbox_dreamy", bgm_wav, total_dur)

    final_mp4 = OUT_DIR / "ep01_v2_6번_고화질_비포애프터루프.mp4"
    run_cmd(
        ["ffmpeg", "-y", "-i", str(vid_only), "-i", str(bgm_wav),
         "-filter_complex", f"[1:a]volume=0.75,afade=t=out:st={max(0.5, total_dur-0.8):.2f}:d=0.8,atrim=0:{total_dur:.3f}[a]",
         "-map", "0:v:0", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
         "-movflags", "+faststart", "-shortest", str(final_mp4)],
        "s6_mux",
    )
    print(f"    ✓ Style 6 v2 DONE: {final_mp4.name} ({total_dur:.2f}s)")
    return final_mp4


def render_style4_human_tips() -> Path:
    print("[B] Rendering Style 4 v2 (100% Uncut Seamless Woojin Staff Voice + Official 3-Char Logo)...")
    pair_voices = generate_human_pair_voices("staff_main")
    pair_clips: list[Path] = []
    voice_events: list[tuple[Path, float]] = []
    t_cursor = 0.0
    xf = 0.40
    lead_pad = 0.12
    tail_pad = 0.48  # Generous breathing silence between pairs -> ZERO audio cut!

    for p, (uncut_wav, voice_dur, split_t) in zip(PAIRS, pair_voices):
        b_png = WORK_DIR / f"s4_{p['id']}_before.png"
        a_png = WORK_DIR / f"s4_{p['id']}_after.png"
        build_style4_frame(p["before"], p["badge_before"], p["sub_before"], b_png)
        build_style4_frame(p["after"], p["badge_after"], p["sub_after"], a_png)

        # Total visual clip = lead_pad + full voice_dur + tail_pad
        # Visual dissolve starts right at lead_pad + split_t - xf/2 while voice stays 100% unbroken!
        pair_total = lead_pad + voice_dur + tail_pad
        xf_offset = max(1.0, lead_pad + split_t - xf * 0.5)
        db = xf_offset + xf
        da = max(1.2, pair_total - xf_offset)

        out_pair = WORK_DIR / f"s4_{p['id']}_morph.mp4"
        fc = (
            f"[0:v]scale={W}:{H},fps={FPS},format=yuv420p,trim=0:{db:.3f},setpts=PTS-STARTPTS[v0];"
            f"[1:v]scale={W}:{H},fps={FPS},format=yuv420p,trim=0:{da:.3f},setpts=PTS-STARTPTS[v1];"
            f"[v0][v1]xfade=transition=fade:duration={xf:.2f}:offset={xf_offset:.3f},format=yuv420p[v]"
        )
        run_cmd(
            ["ffmpeg", "-y", "-loop", "1", "-i", str(b_png), "-loop", "1", "-i", str(a_png),
             "-filter_complex", fc, "-map", "[v]", "-r", str(FPS),
             "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", str(out_pair)],
            f"s4_{p['id']}",
        )
        real_clip_dur = probe_duration(out_pair)
        pair_clips.append(out_pair)
        # Schedule the SINGLE UNCUT WAV cleanly inside this pair's exact timeline window!
        voice_events.append((uncut_wav, t_cursor + lead_pad))
        t_cursor += real_clip_dur

    concat_txt = WORK_DIR / "s4_concat.txt"
    concat_txt.write_text("\n".join(f"file '{c.as_posix()}'" for c in pair_clips), encoding="utf-8")
    vid_only = WORK_DIR / "s4_vid.mp4"
    run_cmd(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(vid_only)], "s4_concat")

    total_dur = probe_duration(vid_only)
    bgm_wav = WORK_DIR / "s4_bgm.wav"
    synth_style_bgm("lofi_chill_piano", bgm_wav, total_dur)

    inputs = ["-i", str(bgm_wav)]
    fparts = [f"[0:a]volume=0.22,afade=t=out:st={max(0.5, total_dur-0.8):.2f}:d=0.8[bg]"]
    labels = ["[bg]"]
    for idx, (vwav, ts) in enumerate(voice_events, start=1):
        inputs += ["-i", str(vwav)]
        ms = int(round(ts * 1000))
        fparts.append(f"[{idx}:a]adelay={ms}|{ms},volume=1.18[v{idx}]")
        labels.append(f"[v{idx}]")
    fc = ";".join(fparts) + f";{''.join(labels)}amix=inputs={len(labels)}:duration=first:normalize=0,alimiter=limit=0.95,atrim=0:{total_dur:.3f}[out]"
    master_m4a = WORK_DIR / "s4_master.m4a"
    run_cmd(["ffmpeg", "-y"] + inputs + ["-filter_complex", fc, "-map", "[out]", "-ar", "48000", "-ac", "2", "-c:a", "aac", "-b:a", "192k", str(master_m4a)], "s4_mix")

    final_mp4 = OUT_DIR / "ep01_v2_4번_고화질_직원육성_꿀팁.mp4"
    run_cmd(
        ["ffmpeg", "-y", "-i", str(vid_only), "-i", str(master_m4a),
         "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "copy",
         "-movflags", "+faststart", "-shortest", str(final_mp4)],
        "s4_mux",
    )
    run_cmd(["ffmpeg", "-y", "-i", str(final_mp4), "-vn", "-c:a", "libmp3lame", "-b:a", "128k", str(WORK_DIR / "qa_style4_voice.mp3")], "qa_aud")
    print(f"    ✓ Style 4 v2 DONE (100% uncut audio): {final_mp4.name} ({total_dur:.2f}s)")
    return final_mp4


def make_compare_sheet() -> Path:
    sheet = Image.new("RGB", (360 * 4, 640 * 2), (18, 20, 26))
    for i, p in enumerate(PAIRS):
        b = Image.open(WORK_DIR / f"s6_{p['id']}_before.png").resize((360, 640), Image.Resampling.LANCZOS)
        a = Image.open(WORK_DIR / f"s6_{p['id']}_after.png").resize((360, 640), Image.Resampling.LANCZOS)
        sheet.paste(b, (i * 360, 0))
        sheet.paste(a, (i * 360, 640))
    out_jpg = OUT_DIR / "ep01_v2_studio_preview.jpg"
    sheet.save(out_jpg, quality=90)
    return out_jpg


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    WORK_DIR.mkdir(parents=True, exist_ok=True)

    f6 = render_style6_loop()
    f4 = render_style4_human_tips()
    preview = make_compare_sheet()

    if DRIVE_OUT.parent.exists():
        DRIVE_OUT.mkdir(parents=True, exist_ok=True)
        for f in [f6, f4, preview]:
            shutil.copy2(f, DRIVE_OUT / f.name)
        print(f"    ✓ Synced v2 studio files to Google Drive: {DRIVE_OUT}")

    print("\n=== EP.01 V2 STUDIO UPGRADE COMPLETE ===")
    print("Style 6 Loop :", f6)
    print("Style 4 Voice:", f4)
    print("Preview Sheet:", preview)


if __name__ == "__main__":
    main()
