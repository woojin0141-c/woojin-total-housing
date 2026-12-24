r"""
우진토탈하우징 7번 진짜 영상감 포맷 — 키네틱 휩팬 시네마 (kinetic_whip_cinema)
================================================================================
"PPT 슬라이드쇼 느낌"을 100% 없애고, 사진만으로도 CapCut/프리미어 프로 100만 조회 인테리어 릴스처럼
살아 움직이는 진짜 영상 느낌을 구현하는 CUDA GPU 모션블러 시네마 엔진:

1. 0.0s ~ 1.35s 초고속 3컷 플래시 티저 몽타주 (0.45초 x 3 + 셔터음 + 미세 플래시)
   -> 스크롤 0.3초 만에 시선을 강탈하는 진짜 영상 오프닝!
2. 스피드 램프 방향성 모션블러 휩팬(Whip-Pan) / 휩줌(Whip-Zoom) 전환 (CUDA GPU 실시간 렌더링)
   -> 컷 사이가 뚝 끊기지 않고 카메라가 실제로 휙! 돌아가며 다음 공간으로 이어지는 역동적 영상감!
3. 거대한 하단 박스 0% — 풀스크린 100% 에디토리얼 화보 + 비트 팝인 키네틱 1줄 자막
4. 124 BPM 트렌디 하우스/릴스 비트 BGM + 휩 우쉬(Whoosh) + 셔터 클릭 SFX 싱크
5. 전 컷 2x SSAA Bicubic + `-bf 0 -crf 15` 무흔들림(Zero-Jitter) 영구 보장 + 중복 사진 0장
"""
from __future__ import annotations

import math
import subprocess
import wave
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

from media_utils import (
    FONT_BOLD_CANDIDATES,
    FONT_TREND_HOOK_CANDIDATES,
    FPS,
    HEIGHT,
    WIDTH,
    get_ffmpeg_exe,
    pick_font,
)

HERE = Path(__file__).resolve().parent
BRAND_LOGO_PATH = HERE / "brand_assets" / "logo.png"

ACCENT_YELLOW = (255, 224, 92)
WARM_WHITE = (255, 255, 255)


def _paste_clean_logo(ov: Image.Image, target_w: int = 235, right_margin: int = 34, top_y: int = 62) -> None:
    if not BRAND_LOGO_PATH.exists():
        return
    raw = Image.open(BRAND_LOGO_PATH).convert("RGBA")
    bg = Image.new("RGB", raw.size, (255, 255, 255))
    bbox = ImageChops.difference(raw.convert("RGB"), bg).getbbox()
    if bbox:
        raw = raw.crop(bbox)
    lw = target_w - 26
    lh = max(22, int(round(raw.height * (lw / max(1, raw.width)))))
    logo_r = raw.resize((lw, lh), Image.Resampling.LANCZOS)
    px, py = 13, 10
    pw, ph = lw + px * 2, lh + py * 2
    x0, y0 = WIDTH - pw - right_margin, top_y
    d = ImageDraw.Draw(ov)
    d.rounded_rectangle([x0 + 2, y0 + 4, x0 + pw + 2, y0 + ph + 4], radius=20, fill=(0, 0, 0, 58))
    d.rounded_rectangle([x0, y0, x0 + pw, y0 + ph], radius=20, fill=(255, 255, 255, 228))
    ov.paste(logo_r, (x0 + px, y0 + py), logo_r)


def _prepare_rich_canvas(src_img: Path, oversample: float = 1.60, is_before: bool = False) -> Image.Image:
    tw = int(round(WIDTH * oversample))
    th = int(round(HEIGHT * oversample))
    im = ImageOps.exif_transpose(Image.open(src_img)).convert("RGB")
    im = ImageOps.fit(im, (tw, th), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
    if is_before:
        im = ImageEnhance.Color(im).enhance(0.75)
        im = ImageEnhance.Contrast(im).enhance(1.06)
    else:
        # Warm crisp architectural magazine look
        im = ImageEnhance.Color(im).enhance(1.10)
        im = ImageEnhance.Contrast(im).enhance(1.06)
        im = ImageEnhance.Brightness(im).enhance(1.02)
    im = im.filter(ImageFilter.GaussianBlur(radius=0.35))
    return im


def make_kinetic_overlay(
    out_png: Path,
    subtitle: str,
    tag_text: str = "",
    is_before: bool = False,
    is_teaser: bool = False,
    hook_title: str = "",
) -> Path:
    """
    ZERO heavy boxes! Full-bleed edge-to-edge architectural frame with:
    - Floating ultra-clean kinetic bold typography + crisp drop shadow (no bulky dark HUD card!)
    - Minimal floating space tag pill (top-left) + official 3-character logo (top-right)
    """
    ov = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    # Very subtle bottom shadow fade (invisible seam, keeps white text legible without ANY box)
    for i in range(420):
        a = int(128 * ((i / 420.0) ** 1.8))
        d.line([(0, HEIGHT - 420 + i), (WIDTH, HEIGHT - 420 + i)], fill=(0, 0, 0, a))

    _paste_clean_logo(ov, target_w=230, right_margin=34, top_y=64)

    if tag_text:
        f_tag = ImageFont.truetype(pick_font(FONT_BOLD_CANDIDATES), 27)
        bb = d.textbbox((0, 0), tag_text, font=f_tag)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        bg_col = (24, 24, 28, 195) if not is_before else (215, 52, 52, 225)
        d.rounded_rectangle([38, 72, 38 + tw + 34, 72 + th + 20], radius=16, fill=bg_col)
        d.text((55, 81), tag_text, font=f_tag, fill=(255, 255, 255, 252))

    if is_teaser and hook_title:
        # Punchy center kinetic hook during 0~1.35s flash montage
        f_hk = ImageFont.truetype(pick_font(FONT_TREND_HOOK_CANDIDATES), 72)
        lines = [ln.strip() for ln in hook_title.split("\n") if ln.strip()][:2]
        y_cur = 820 if len(lines) == 2 else 880
        for idx, ln in enumerate(lines):
            bb = d.textbbox((0, 0), ln, font=f_hk, stroke_width=7)
            tw = bb[2] - bb[0]
            col = (*ACCENT_YELLOW, 255) if idx == 1 else (255, 255, 255, 255)
            d.text(((WIDTH - tw) // 2, y_cur), ln, font=f_hk, fill=col, stroke_width=7, stroke_fill=(12, 12, 14, 240))
            y_cur += 94
    elif subtitle:
        # Clean floating bold caption in YouTube Shorts golden safe zone (y=1430) — ZERO box!
        f_sub = ImageFont.truetype(pick_font(FONT_TREND_HOOK_CANDIDATES), 56)
        txt = subtitle.strip()
        # Wrap cleanly into 2 short lines if > 14 chars or wider than 920px
        if d.textbbox((0, 0), txt, font=f_sub, stroke_width=5)[2] > 920 and " " in txt:
            words = txt.split(" ")
            mid = max(1, len(words) // 2)
            lines = [" ".join(words[:mid]), " ".join(words[mid:])]
        else:
            lines = [txt]
        y_cur = 1410 if len(lines) == 2 else 1455
        for idx, ln in enumerate(lines):
            bb = d.textbbox((0, 0), ln, font=f_sub, stroke_width=5)
            tw = bb[2] - bb[0]
            x = (WIDTH - tw) // 2
            # Soft shadow + crisp dark outline
            d.text((x + 3, y_cur + 5), ln, font=f_sub, fill=(0, 0, 0, 145), stroke_width=5, stroke_fill=(0, 0, 0, 145))
            col = (*ACCENT_YELLOW, 255) if (idx == 1 or is_before) else (255, 255, 255, 255)
            d.text((x, y_cur), ln, font=f_sub, fill=col, stroke_width=5, stroke_fill=(15, 15, 18, 240))
            y_cur += 74

    out_png.parent.mkdir(parents=True, exist_ok=True)
    ov.save(out_png, format="PNG")
    return out_png


def render_kinetic_whip_sequence(
    cuts: list[dict[str, Any]],
    out_mp4: Path,
    fps: int = FPS,
    crf: int = 15,
) -> float:
    """
    Render the ENTIRE sequence as ONE continuous GPU-accelerated cinema video stream
    with REAL speed-ramp Whip-Pan / Whip-Zoom directional motion-blur transitions!

    Each cut dict:
      - img: Path
      - overlay_png: Path
      - duration: float
      - transition: 'whip_left' | 'whip_right' | 'whip_up' | 'whip_zoom' | 'flash' | 'cut'
      - is_before: bool (optional)
      - motion: 'push' | 'pull' | 'drift_right' | 'drift_left'
    """
    import torch
    import torch.nn.functional as F

    device = "cuda" if torch.cuda.is_available() else "cpu"
    ss = 2 if device == "cuda" else 1
    ss_w, ss_h = WIDTH * ss, HEIGHT * ss

    ys = (torch.arange(ss_h, device=device, dtype=torch.float32) + 0.5) * (2.0 / ss_h) - 1.0
    xs = (torch.arange(ss_w, device=device, dtype=torch.float32) + 0.5) * (2.0 / ss_w) - 1.0
    gy, gx = torch.meshgrid(ys, xs, indexing="ij")

    # Preload tensors for fast continuous GPU rendering (<= 10 photos ~ 250MB VRAM)
    prepared: list[dict[str, Any]] = []
    total_frames = 0
    for c in cuts:
        im = _prepare_rich_canvas(Path(c["img"]), oversample=1.60, is_before=bool(c.get("is_before")))
        ten = torch.from_numpy(np.array(im, copy=True)).permute(2, 0, 1).unsqueeze(0).float().to(device) / 255.0
        ov = Image.open(c["overlay_png"]).convert("RGBA")
        ov_arr = np.array(ov, dtype=np.float32)
        ov_rgb = torch.from_numpy(ov_arr[:, :, :3]).permute(2, 0, 1).unsqueeze(0).to(device) / 255.0
        ov_a = torch.from_numpy(ov_arr[:, :, 3:4]).permute(2, 0, 1).unsqueeze(0).to(device) / 255.0
        n_f = max(8, int(round(float(c["duration"]) * fps)))
        prepared.append({
            **c,
            "ten": ten,
            "ov_rgb": ov_rgb,
            "ov_a": ov_a,
            "frames": n_f,
        })
        total_frames += n_f

    def sample_frame(ten: torch.Tensor, z: float, dx: float, dy: float) -> torch.Tensor:
        grid = torch.stack([gx / z + dx, gy / z + dy], dim=-1).unsqueeze(0)
        s = F.grid_sample(ten, grid, mode="bicubic", padding_mode="border", align_corners=False)
        if ss > 1:
            s = F.avg_pool2d(s, kernel_size=ss, stride=ss)
        return s.clamp(0.0, 1.0)

    def directional_blur(img_t: torch.Tensor, vx: float, vy: float, taps: int = 7) -> torch.Tensor:
        """True directional shutter motion blur along velocity vector (vx, vy) in pixels."""
        speed = math.hypot(vx, vy)
        if speed < 2.0:
            return img_t
        acc = img_t.clone()
        h_px, w_px = HEIGHT, WIDTH
        for s_idx in range(1, taps):
            frac = (s_idx / float(taps)) * 0.85
            sx = int(round(vx * frac))
            sy = int(round(vy * frac))
            shifted = torch.roll(img_t, shifts=(sy, sx), dims=(2, 3))
            acc += shifted
        return acc / float(taps)

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    total_dur = total_frames / float(fps)
    cmd = [
        get_ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WIDTH}x{HEIGHT}", "-r", str(fps), "-i", "pipe:0",
        "-an",
        "-c:v", "libx264", "-preset", "medium", "-crf", str(crf), "-bf", "0",
        "-x264-params", "aq-mode=2:ipratio=1.1:pbratio=1.0:deblock=-1,-1",
        "-pix_fmt", "yuv420p", "-r", str(fps), "-t", f"{total_dur:.3f}",
        str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None and proc.stderr is not None

    whip_frames = max(4, int(round(0.20 * fps)))  # 6 frames @ 30fps = ultra-snappy 0.20s CapCut speed-ramp whip!

    try:
        with torch.no_grad():
            for ci, cur in enumerate(prepared):
                nf = cur["frames"]
                mot = cur.get("motion", "push")
                tr_out = cur.get("transition", "whip_left") if ci < len(prepared) - 1 else "cut"
                tr_in = prepared[ci - 1].get("transition", "cut") if ci > 0 else "cut"
                nxt = prepared[ci + 1] if ci < len(prepared) - 1 else None

                for k in range(nf):
                    t = k / max(1, nf - 1) if nf > 1 else 0.0
                    # Base smooth zero-jitter cinema glide (faster, livelier 10% push/pull + slight elastic punch-in!)
                    punch = 0.032 * math.exp(-t * 9.0) if (ci > 0 and tr_in != "cut") else 0.0
                    if mot == "push":
                        z = 1.03 + 0.095 * t + punch
                        dx, dy = 0.0, 0.0
                    elif mot == "pull":
                        z = 1.13 - 0.095 * t + punch
                        dx, dy = 0.0, 0.0
                    elif mot == "drift_right":
                        z = 1.11 + punch
                        slack = 1.0 - 1.0 / z
                        dx, dy = (-0.85 + 1.70 * t) * slack, 0.0
                    else:
                        z = 1.11 + punch
                        slack = 1.0 - 1.0 / z
                        dx, dy = (0.85 - 1.70 * t) * slack, 0.0

                    # Speed-ramp Whip-IN deceleration on first 4 frames (smooth camera landing!)
                    in_vel_x, in_vel_y = 0.0, 0.0
                    if k < 4 and tr_in in ("whip_left", "whip_right", "whip_up", "whip_zoom"):
                        p_in = 1.0 - (k / 4.0)
                        ease = p_in * p_in
                        if tr_in == "whip_left":
                            dx += 0.16 * ease
                            in_vel_x = -65.0 * ease
                        elif tr_in == "whip_right":
                            dx -= 0.16 * ease
                            in_vel_x = 65.0 * ease
                        elif tr_in == "whip_up":
                            dy += 0.14 * ease
                            in_vel_y = -60.0 * ease
                        elif tr_in == "whip_zoom":
                            z += 0.18 * ease

                    # Speed-ramp Whip-OUT acceleration on last `whip_frames` frames seamlessly blending into NEXT cut!
                    rem = nf - 1 - k
                    frame = sample_frame(cur["ten"], z, dx, dy)
                    if abs(in_vel_x) > 2.0 or abs(in_vel_y) > 2.0:
                        frame = directional_blur(frame, in_vel_x, in_vel_y, taps=6)

                    # Flash transition burst on teaser cuts (first 2 frames)
                    if k < 2 and tr_in == "flash":
                        flash_w = 0.55 if k == 0 else 0.22
                        frame = (frame * (1.0 - flash_w) + flash_w).clamp(0.0, 1.0)

                    # Seamless Whip-Pan / Whip-Zoom outgoing bridge into NEXT photo!
                    if nxt is not None and rem < whip_frames and tr_out in ("whip_left", "whip_right", "whip_up", "whip_zoom"):
                        wp = (whip_frames - rem) / float(whip_frames)  # 0 -> 1
                        ease_out = wp * wp * wp
                        if tr_out == "whip_zoom":
                            f_cur = sample_frame(cur["ten"], z + 0.34 * ease_out, dx, dy)
                            f_nxt = sample_frame(nxt["ten"], max(1.01, 1.24 - 0.18 * ease_out), 0.0, 0.0)
                            frame = (f_cur * (1.0 - ease_out) + f_nxt * ease_out).clamp(0.0, 1.0)
                            # Subtle radial zoom flash peak
                            frame = (frame + 0.08 * math.sin(math.pi * wp)).clamp(0.0, 1.0)
                        else:
                            dim_px = WIDTH if tr_out != "whip_up" else HEIGHT
                            shift_px = max(1, min(dim_px - 1, int(round(dim_px * ease_out))))
                            f_nxt = sample_frame(nxt["ten"], 1.08, 0.0, 0.0)
                            comp_w = torch.zeros_like(frame)
                            if tr_out == "whip_left":
                                cut_x = WIDTH - shift_px
                                comp_w[:, :, :, :cut_x] = frame[:, :, :, shift_px:]
                                comp_w[:, :, :, cut_x:] = f_nxt[:, :, :, :shift_px]
                                frame = directional_blur(comp_w, -95.0 * math.sin(math.pi * wp), 0.0, taps=8)
                            elif tr_out == "whip_right":
                                cut_x = shift_px
                                comp_w[:, :, :, cut_x:] = frame[:, :, :, : WIDTH - cut_x]
                                comp_w[:, :, :, :cut_x] = f_nxt[:, :, :, WIDTH - cut_x :]
                                frame = directional_blur(comp_w, 95.0 * math.sin(math.pi * wp), 0.0, taps=8)
                            elif tr_out == "whip_up":
                                cut_y = HEIGHT - shift_px
                                comp_w[:, :, :cut_y, :] = frame[:, :, shift_px:, :]
                                comp_w[:, :, cut_y:, :] = f_nxt[:, :, :shift_px, :]
                                frame = directional_blur(comp_w, 0.0, -95.0 * math.sin(math.pi * wp), taps=8)

                    # Pop-in kinetic subtitle opacity (snappy 0.12s fade-in, clean fade-out before whip)
                    ov_alpha_mul = min(1.0, (k + 1) / 3.0)
                    if nxt is not None and rem < whip_frames and tr_out != "cut":
                        ov_alpha_mul *= max(0.0, rem / float(whip_frames))
                    oa = cur["ov_a"] * ov_alpha_mul
                    out_t = (frame * (1.0 - oa) + cur["ov_rgb"] * oa).clamp(0.0, 1.0)
                    raw_b = out_t[0].mul(255.0).round().byte().permute(1, 2, 0).contiguous().cpu().numpy().tobytes()
                    proc.stdin.write(raw_b)
    finally:
        proc.stdin.close()
        for p in prepared:
            del p["ten"], p["ov_rgb"], p["ov_a"]
        if device == "cuda":
            torch.cuda.empty_cache()

    stderr_b = proc.stderr.read()
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"[render_kinetic_whip_sequence] FFmpeg failed: {stderr_b.decode('utf-8', errors='replace')}")
    return round(total_dur, 3)


def render_kinetic_cover(
    after_img: Path,
    out_png: Path,
    line1: str,
    line2: str,
    site_tag: str,
) -> Path:
    """Clean, high-CTR full-bleed trendy Reels/Shorts cover (NO corporate box!)."""
    bg = ImageOps.fit(ImageOps.exif_transpose(Image.open(after_img)).convert("RGB"), (WIDTH, HEIGHT), Image.Resampling.LANCZOS)
    bg = ImageEnhance.Color(bg).enhance(1.12)
    bg = ImageEnhance.Contrast(bg).enhance(1.06)
    ov = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    # Subtle center vignette so floating bold text pops off the photo cleanly
    for y in range(620, 1320):
        dist = abs(y - 970) / 350.0
        a = int(125 * max(0.0, 1.0 - dist * dist))
        d.line([(0, y), (WIDTH, y)], fill=(0, 0, 0, a))

    _paste_clean_logo(ov, target_w=260, right_margin=40, top_y=68)

    f_tag = ImageFont.truetype(pick_font(FONT_BOLD_CANDIDATES), 32)
    tb = d.textbbox((0, 0), site_tag, font=f_tag)
    tw, th = tb[2] - tb[0], tb[3] - tb[1]
    tx = (WIDTH - tw) // 2
    d.rounded_rectangle([tx - 24, 760, tx + tw + 24, 760 + th + 22], radius=18, fill=(18, 18, 22, 200))
    d.text((tx, 770), site_tag, font=f_tag, fill=(*ACCENT_YELLOW, 255))

    f_big = ImageFont.truetype(pick_font(FONT_TREND_HOOK_CANDIDATES), 78)
    for idx, txt in enumerate([line1, line2]):
        bb = d.textbbox((0, 0), txt, font=f_big, stroke_width=8)
        w = bb[2] - bb[0]
        y = 855 + idx * 102
        col = (*ACCENT_YELLOW, 255) if idx == 1 else (255, 255, 255, 255)
        d.text(((WIDTH - w) // 2, y), txt, font=f_big, fill=col, stroke_width=8, stroke_fill=(12, 12, 16, 245))

    out_png.parent.mkdir(parents=True, exist_ok=True)
    Image.alpha_composite(bg.convert("RGBA"), ov).convert("RGB").save(out_png, format="PNG")
    return out_png


def synth_trendy_house_bgm(out_wav: Path, duration_sec: float, bpm: float = 124.0, sr: int = 48000) -> Path:
    """
    124 BPM Trendy Short-Form Architecture House Groove:
    Punchy 4-on-the-floor kick + crisp off-beat hi-hat + warm Rhodes chord stabs + deep sub bass!
    Feels 100% like an energetic Instagram Reels / YouTube Shorts video soundtrack.
    """
    def midi_hz(m: int) -> float:
        return 440.0 * (2.0 ** ((m - 69) / 12.0))

    n = int((duration_sec + 1.0) * sr)
    buf_l = np.zeros(n, dtype=np.float32)
    buf_r = np.zeros(n, dtype=np.float32)
    beat = 60.0 / bpm
    half_beat = beat * 0.5
    rng = np.random.default_rng(42)

    # Punchy 4-on-the-floor kick + crisp off-beat closed hi-hat + clap on 2 & 4
    n_beats = int(duration_sec / beat) + 2
    for bt in range(n_beats):
        i0 = int(bt * beat * sr)
        # Kick
        klen = min(int(0.14 * sr), n - i0)
        if klen > 0:
            tk = np.arange(klen, dtype=np.float32) / sr
            freq = 125.0 * np.exp(-tk * 36.0) + 48.0
            kick = np.sin(2.0 * np.pi * np.cumsum(freq) / sr) * np.exp(-tk * 20.0) * 0.34
            buf_l[i0 : i0 + klen] += kick
            buf_r[i0 : i0 + klen] += kick
        # Snappy clap on beats 1, 3 (2 & 4 in 1-indexed)
        if bt % 2 == 1:
            clen = min(int(0.08 * sr), n - i0)
            if clen > 0:
                tc = np.arange(clen, dtype=np.float32) / sr
                clap = rng.standard_normal(clen).astype(np.float32) * np.exp(-tc * 48.0) * 0.14
                buf_l[i0 : i0 + clen] += clap * 0.55
                buf_r[i0 : i0 + clen] += clap * 0.45
        # Off-beat bright hi-hat
        ih = int((bt * beat + half_beat) * sr)
        hlen = min(int(0.04 * sr), n - ih)
        if hlen > 0:
            th = np.arange(hlen, dtype=np.float32) / sr
            noise = rng.standard_normal(hlen).astype(np.float32)
            # Simple 1st-diff high-pass for crisp metallic hat
            hp = np.diff(noise, prepend=0.0) * np.exp(-th * 95.0) * 0.085
            buf_l[ih : ih + hlen] += hp * 0.45
            buf_r[ih : ih + hlen] += hp * 0.55

    # Warm trendy Rhodes stab chords (Am9 -> Fmaj7 -> Cmaj9 -> G6) on syncopated groove
    chords = [
        (45, 57, 60, 64, 67, 71),
        (41, 53, 57, 60, 64, 69),
        (48, 55, 60, 64, 67, 74),
        (43, 55, 59, 62, 67, 71),
    ]
    bar = beat * 4.0
    n_bars = int(duration_sec / bar) + 2
    for b in range(n_bars):
        ch = chords[b % len(chords)]
        # Bass root + rhythmic stabs at 0.0, 1.5, 3.0 beats
        for sub_b, dur_b, gain in [(0.0, 1.3, 0.075), (1.5, 1.1, 0.065), (3.0, 0.85, 0.06)]:
            i0 = int((b * bar + sub_b * beat) * sr)
            nlen = min(int(dur_b * beat * sr), n - i0)
            if nlen <= 0:
                continue
            t = np.arange(nlen, dtype=np.float32) / sr
            env = np.exp(-t * 2.8) * (1.0 - np.exp(-t * 60.0))
            sig = np.zeros(nlen, dtype=np.float32)
            for idx_m, m in enumerate(ch):
                f = midi_hz(m)
                w = 1.6 if idx_m == 0 else 1.0
                sig += (np.sin(2.0 * np.pi * f * t) + 0.22 * np.sin(4.0 * np.pi * f * t)) * (gain * w)
            sig *= env
            buf_l[i0 : i0 + nlen] += sig * 0.53
            buf_r[i0 : i0 + nlen] += sig * 0.47

    stereo = np.stack([buf_l, buf_r], axis=-1)
    peak = float(np.max(np.abs(stereo))) or 1.0
    stereo = (stereo / max(1.0, peak) * 0.88 * 32767.0).astype(np.int16)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(stereo.tobytes())
    return out_wav
