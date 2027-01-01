r"""
우진토탈하우징 Blender 5.3.1 + Gemini Omni V2V + 실물 100% 일치 마스터 (EP.04 — 학장 무학아파트 32평 무문선 히든도어)
========================================================================================================================
영구 표준 5대 준수:
1) Blender 5.3.1 OPTIX 강체 3D 애니메이션 -> Gemini Omni 1.2 Flash V2V 초실사화 (형태 왜곡·녹아내림 0%)
2) 실물 100% 동일 공법·동일 현장 매칭: 부산 사상구 학장 무학아파트 32평 (`after-03.webp` 히든도어 정면 · `after-06.webp` 유리 파티션+히든도어 · `cover.webp` 미니멀 거실)
3) 정상 속도(Charon 1.00x 무가속 + 차분한 3D/실물 무빙) & FFmpeg `zoompan` 영구 폐기 (`render_subpixel_smooth_cut` 0.000px 무흔들림)
4) 음성·자막 비중첩·무잘림 하드 게이트 + 신규 화이트 로고(+50% 확대 110px) + 3D 구간만 연출 표기
5) 대표님 육안 검토·명시적 승인 전 유튜브/인스타 업로드 및 대기열 등록 절대 금지!
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from build_longform_v4_ae import (
    SR,
    _read_wav_mono_48k,
    _write_stereo_wav,
    load_all_env,
    synth_4act_documentary_bgm,
)
from gemini_tts import synth_gemini_tts_voices
from media_utils import get_ffmpeg_exe, probe_media_info, render_subpixel_smooth_cut, run_ffmpeg
from sns_safety_guard import (
    enforce_hashtag_hygiene,
    inspect_video_media_safety,
    normalize_woojin_text,
    run_youtube_quality_gate,
)

W, H, FPS = 1080, 1920, 30
SHORTS_WORK_ROOT = Path(r"D:\숏츠") if (os.name == "nt" and Path("D:/").exists()) else (HERE / "output" / "blender3d_hybrid")
OUT_DIR = SHORTS_WORK_ROOT / "_hiddendoor_hakjang_3d_20261229"
WORK_DIR = OUT_DIR / "_work"
PROJ_DIR = REPO_ROOT / "public" / "images" / "projects" / "busan-sasang-hakjang-muhak-32py-remodeling"
LOGO_WHITE = HERE / "brand_assets" / "logo_white_transparent.png"
DRIVE_OUT = Path(r"G:\내 드라이브\woojinhome\_shorts_handoff\hiddendoor_hakjang_3d_20261229") if os.name == "nt" else Path("/nonexistent_drive_mirror")


def _font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    fdir = HERE / "brand_assets" / "fonts"
    cands = [
        fdir / ("GmarketSansTTFBold.ttf" if bold else "GmarketSansTTFMedium.ttf"),
        Path(r"C:\Windows\Fonts\malgunbd.ttf" if bold else r"C:\Windows\Fonts\malgun.ttf"),
        Path("/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf" if bold else "/usr/share/fonts/truetype/nanum/NanumGothic.ttf"),
        Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc" if bold else "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
        Path("/usr/share/fonts/truetype/noto/NotoSansKR-Bold.ttf" if bold else "/usr/share/fonts/truetype/noto/NotoSansKR-Regular.ttf"),
    ]
    for p in cands:
        if p.exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


def _make_logo_and_grad_png(out_png: Path) -> Path:
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(canvas)
    for y in range(0, 240):
        a = int(118 * (1.0 - y / 240.0))
        dr.line([(0, y), (W, y)], fill=(8, 10, 14, a))
    for y in range(1190, 1590):
        dist = abs(y - 1390) / 200.0
        a = int(125 * max(0.0, 1.0 - dist * dist))
        dr.line([(0, y), (W, y)], fill=(8, 10, 14, a))

    if LOGO_WHITE.exists():
        lg = Image.open(LOGO_WHITE).convert("RGBA")
        lh = 110
        lw = int(round(lh * (lg.width / max(1, lg.height))))
        lg_r = lg.resize((lw, lh), Image.Resampling.LANCZOS)
        sh = Image.new("RGBA", (lw + 12, lh + 12), (0, 0, 0, 0))
        sh.paste(Image.new("RGBA", (lw, lh), (0, 0, 0, 175)), (6, 8), lg_r.split()[3])
        sh = sh.filter(ImageFilter.GaussianBlur(4))
        lx, ly = W - 54 - lw, 84
        canvas.alpha_composite(sh, (lx - 6, ly - 6))
        canvas.alpha_composite(lg_r, (lx, ly))

    canvas.save(out_png, "PNG")
    return out_png


def _make_badge_png(out_png: Path, text: str, bg_rgba: tuple[int, int, int, int], txt_rgba: tuple[int, int, int, int]) -> Path:
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(canvas)
    f_k = _font(28, True)
    kb = dr.textbbox((0, 0), text, font=f_k)
    kw = (kb[2] - kb[0]) + 42
    dr.rectangle((54, 96, 54 + kw, 148), fill=bg_rgba)
    dr.text((75, 108), text, fill=txt_rgba, font=f_k)
    canvas.save(out_png, "PNG")
    return out_png


def _make_caption_png(out_png: Path, lines: list[str], hl: str, ai_tag: bool) -> Path:
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(canvas)
    f_cap = _font(50, True)
    y_cur = 1318 if len(lines) >= 2 else 1352
    for line in lines:
        lb = dr.textbbox((0, 0), line, font=f_cap)
        x0 = (W - (lb[2] - lb[0])) // 2
        if hl and hl in line:
            p0, p1 = line.split(hl, 1)
            cx = x0
            for seg, col in (
                (p0, (255, 255, 255, 255)),
                (hl, (255, 204, 62, 255)),
                (p1, (255, 255, 255, 255)),
            ):
                if not seg:
                    continue
                dr.text((cx, y_cur), seg, font=f_cap, fill=col, stroke_width=8, stroke_fill=(12, 14, 18, 255))
                cx += dr.textbbox((0, 0), seg, font=f_cap)[2] - dr.textbbox((0, 0), seg, font=f_cap)[0]
        else:
            dr.text((x0, y_cur), line, font=f_cap, fill=(255, 255, 255, 255), stroke_width=8, stroke_fill=(12, 14, 18, 255))
        y_cur += 70

    if ai_tag:
        f_ai = _font(22, False)
        txt = "*3D 시공 단면 연출"
        ab = dr.textbbox((0, 0), txt, font=f_ai)
        dr.text((W - 54 - (ab[2] - ab[0]), 1515), txt, font=f_ai, fill=(235, 235, 235, 215), stroke_width=3, stroke_fill=(12, 14, 18, 220))

    canvas.save(out_png, "PNG")
    return out_png


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    load_all_env()

    c1 = WORK_DIR / "stage1_hiddendoor_v2_omni_v2v.mp4"
    if not c1.exists():
        c1 = WORK_DIR / "blender_hiddendoor_v2_raw.mp4"
    assert c1.exists(), f"Missing 3D video: {c1}"

    # 1) Render 3 ZERO-JITTER subpixel bicubic cuts of REAL Hakjang Muhak 32py frameless hidden door & living room!
    real_specs = [
        ("real_01_hiddendoor_front.mp4", PROJ_DIR / "after-03.webp", 3.6, 1.06, 1.00, -0.015, 0.015),
        ("real_02_hiddendoor_glass.mp4", PROJ_DIR / "after-06.webp", 3.4, 1.00, 1.05, 0.012, -0.012),
        ("real_03_living_wide.mp4", PROJ_DIR / "cover.webp", 3.5, 1.05, 1.00, -0.018, 0.018),
    ]
    real_clips = []
    for fname, img_p, dur, z0, z1, px0, px1 in real_specs:
        assert img_p.exists(), f"Missing real photo: {img_p}"
        out_c = WORK_DIR / fname
        if not out_c.exists() or out_c.stat().st_size < 50000:
            render_subpixel_smooth_cut(
                img_p, out_c, dur,
                width=W, height=H, fps=FPS,
                zoom_start=z0, zoom_end=z1,
                pan_x_start=px0, pan_x_end=px1,
            )
        real_clips.append(out_c)

    # 2) Synthesize Charon at 1.00x NORMAL calm architect speed (4 detailed steps, ZERO burned-in *3D text per user request!)
    steps = [
        {
            "id": "v1",
            "voice": "문틀 없이 벽면과 하나로 이어지는 무문선 히든도어, 벽체 속 정석 시공 과정을 디테일하게 공개합니다.",
            "lines": ["문틀 없이 벽과 하나 되는 무문선 히든도어", "벽체 속 정석 시공 과정을 공개합니다"],
            "hl": "무문선 히든도어",
            "ai_tag": False,
        },
        {
            "id": "v2",
            "voice": "목재 스터드 옆으로 매립 알루미늄 프레임을 피스 고정하고, 메쉬테이프와 2단계 퍼티로 벽면을 평탄화합니다.",
            "lines": ["매립 프레임 피스 고정 · 크랙방지 메쉬테이프", "2단계 퍼티로 벽면을 빈틈없이 평탄화"],
            "hl": "메쉬테이프",
            "ai_tag": False,
        },
        {
            "id": "v3",
            "voice": "여기에 벽체 속 3D 히든 경첩을 정밀 체결해 도어를 밀착해서 닫아주면,",
            "lines": ["벽체 속 3D 히든 경첩 정밀 볼트 체결", "도어를 빈틈없이 밀착해 닫아주면,"],
            "hl": "3D 히든 경첩",
            "ai_tag": False,
        },
        {
            "id": "v4",
            "voice": "부산 사상구 학장 무학아파트 32평 실제 완공 현장처럼, 얇은 그림자 선만 남는 미니멀 공간이 완성됩니다.",
            "lines": ["실제 완공 · 부산 학장 무학 32평", "얇은 그림자 선만 남는 미니멀 히든도어"],
            "hl": "부산 학장 무학 32평",
            "ai_tag": False,
        },
    ]

    forbid = re.compile(r"(?:1\s*mm|0\s*mm|1\s*밀리|0\s*밀리|오차\s*ZERO|동래점|최저가|할인|특가|이벤트)", re.IGNORECASE)
    m_bad = forbid.search(json.dumps(steps, ensure_ascii=False))
    assert not m_bad, f"Forbidden phrase: {m_bad.group(0)}"

    tts_dir = WORK_DIR / "tts_100x_v2"
    tts_dir.mkdir(parents=True, exist_ok=True)
    tts_map = synth_gemini_tts_voices(
        [{"id": s["id"], "voice": s["voice"]} for s in steps],
        tts_dir,
        fmt="formatB_3d_hybrid",
        voice_name="Charon",
        lead_pad_sec=0.05,
        tail_pad_sec=0.10,
        speed_factor=1.00,
    )

    seg_arrays = []
    for s in steps:
        val = tts_map[s["id"]]
        wp = Path(val[0] if isinstance(val, (tuple, list)) else val)
        arr = _read_wav_mono_48k(wp)
        seg_arrays.append((s, arr, len(arr) / SR))

    d0_raw = float(probe_media_info(c1).get("duration") or 14.5)
    xf = 0.30
    # Fit v1 + v2 + v3 naturally at 1.00x inside Stage 1 (+5s richer 3D construction detail!)
    needed_s1 = 0.25 + seg_arrays[0][2] + 0.25 + seg_arrays[1][2] + 0.25 + seg_arrays[2][2] + 0.22 + xf
    s1_slow = max(1.15, min(1.55, needed_s1 / max(1.0, d0_raw)))
    d0 = d0_raw * s1_slow
    d1 = float(probe_media_info(real_clips[0]).get("duration") or 3.6)
    d2 = float(probe_media_info(real_clips[1]).get("duration") or 3.4)
    d3 = float(probe_media_info(real_clips[2]).get("duration") or 3.5)
    off1 = d0 - xf
    off2 = off1 + d1 - xf
    off3 = off2 + d2 - xf

    joined_v = WORK_DIR / "joined_hiddendoor_hakjang_v2_norm.mp4"
    fc_join = (
        f"[0:v]setpts={s1_slow:.4f}*PTS,scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},setsar=1,format=yuv420p[s0];"
        f"[1:v]fps={FPS},setsar=1,format=yuv420p[s1];"
        f"[2:v]fps={FPS},setsar=1,format=yuv420p[s2];"
        f"[3:v]fps={FPS},setsar=1,format=yuv420p[s3];"
        f"[s0][s1]xfade=transition=fade:duration={xf:.2f}:offset={off1:.2f}[x1];"
        f"[x1][s2]xfade=transition=fade:duration={xf:.2f}:offset={off2:.2f}[x2];"
        f"[x2][s3]xfade=transition=fade:duration={xf:.2f}:offset={off3:.2f},format=yuv420p[v]"
    )
    run_ffmpeg([
        "-y", "-i", str(c1), "-i", str(real_clips[0]), "-i", str(real_clips[1]), "-i", str(real_clips[2]),
        "-filter_complex", fc_join, "-map", "[v]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "16",
        "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-an", str(joined_v),
    ], desc="join_blender3d_v2_and_hakjang_real")

    total_dur = float(probe_media_info(joined_v).get("duration") or (d0 + d1 + d2 + d3 - 3 * xf))
    handoff = off1
    print(f"[1/4] Joined Blender3D+Omni v2 ({d0:.2f}s, {s1_slow:.2f}x calm) + Real Hakjang ({d1+d2+d3-2*xf:.2f}s) -> {total_dur:.2f}s (handoff @ {handoff:.2f}s)")

    omni_wav = WORK_DIR / "omni_asmr_v2_norm.wav"
    r_oa = subprocess.run([
        get_ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(c1), "-vn", "-af", f"atempo={1.0/s1_slow:.4f}", "-ac", "1", "-ar", str(SR), str(omni_wav)
    ])
    omni_arr = _read_wav_mono_48k(omni_wav) if r_oa.returncode == 0 and omni_wav.exists() else np.zeros(int(total_dur * SR), dtype=np.float32)

    n_tot = int(round(total_dur * SR))
    voice_buf = np.zeros(n_tot, dtype=np.float32)
    speech_mask = np.zeros(n_tot, dtype=np.float32)

    t0_1 = 0.25
    t0_2 = t0_1 + seg_arrays[0][2] + 0.25
    t0_3 = t0_2 + seg_arrays[1][2] + 0.25
    t0_4 = handoff + 0.16
    starts = [t0_1, t0_2, t0_3, t0_4]
    ends = [starts[i] + seg_arrays[i][2] for i in range(4)]
    assert ends[2] <= handoff + 0.05, f"v3 bled into real footage: {ends[2]:.2f} > {handoff:.2f}"
    for i in range(len(starts) - 1):
        assert ends[i] + 0.12 <= starts[i + 1], f"Voice overlap: {ends[i]:.2f} vs {starts[i+1]:.2f}"
    assert ends[-1] + 0.25 <= total_dur, f"Voice tail cutoff: {ends[-1]:.2f} vs {total_dur:.2f}"
    print("  [VOICE SYNC PASS — 1.00x NORMAL v2] " + " | ".join(f"{seg_arrays[i][0]['id']}={starts[i]:.2f}~{ends[i]:.2f}s" for i in range(len(starts))) + f" / handoff={handoff:.2f}s / total={total_dur:.2f}s")

    cap_windows = [
        (0.08, starts[1] - 0.08),
        (starts[1], starts[2] - 0.08),
        (starts[2], handoff - 0.06),
        (handoff + 0.02, total_dur - 0.05),
    ]
    for i in range(len(cap_windows) - 1):
        assert cap_windows[i][1] + 0.05 <= cap_windows[i + 1][0], f"Caption overlap: {cap_windows}"

    for (s, arr, _), t0 in zip(seg_arrays, starts):
        i0 = int(round(t0 * SR))
        i1 = min(n_tot, i0 + len(arr))
        if i1 > i0:
            voice_buf[i0:i1] += arr[:i1 - i0]
            speech_mask[max(0, i0 - int(0.10 * SR)):min(n_tot, i1 + int(0.12 * SR))] = 1.0

    omni_pad = np.zeros(n_tot, dtype=np.float32)
    n_o = min(n_tot, len(omni_arr))
    omni_pad[:n_o] = omni_arr[:n_o]
    fade_n = min(int(0.5 * SR), n_o)
    if fade_n > 0:
        omni_pad[n_o - fade_n:n_o] *= np.linspace(1.0, 0.0, fade_n, dtype=np.float32)
    pk_o = max(1e-5, float(np.max(np.abs(omni_pad))))
    omni_pad = omni_pad * (0.40 / pk_o)

    bgm_L, bgm_R = synth_4act_documentary_bgm(
        total_dur + 0.2,
        [0.0, total_dur * 0.22, handoff, handoff + 3.0, total_dur * 0.88],
    )
    bgm_L = np.asarray(bgm_L, dtype=np.float32)[:n_tot]
    bgm_R = np.asarray(bgm_R, dtype=np.float32)[:n_tot]
    pk_b = max(1e-5, float(np.max(np.abs(bgm_L))), float(np.max(np.abs(bgm_R))))
    bgm_L, bgm_R = bgm_L * (0.78 / pk_b), bgm_R * (0.78 / pk_b)

    win = int(0.25 * SR)
    sm = np.convolve(speech_mask, np.ones(win, dtype=np.float32) / win, mode="same")
    duck = (0.70 - (0.70 - 0.30) * np.clip(sm, 0.0, 1.0)) * 0.44
    mix_L = np.clip(voice_buf * 1.08 + omni_pad * 0.28 + bgm_L * duck, -0.96, 0.96)
    mix_R = np.clip(voice_buf * 1.08 + omni_pad * 0.28 + bgm_R * duck, -0.96, 0.96)
    fn_tail = min(int(0.28 * SR), n_tot)
    ramp = np.linspace(1.0, 0.0, fn_tail, dtype=np.float32)
    mix_L[-fn_tail:] *= ramp
    mix_R[-fn_tail:] *= ramp

    master_wav = WORK_DIR / "master_hiddendoor_hakjang.wav"
    _write_stereo_wav(master_wav, mix_L, mix_R)

    # 3) Composite persistent logo + dynamic 3D/Real badge + non-overlapping outline captions
    logo_png = _make_logo_and_grad_png(WORK_DIR / "chrome_logo.png")
    badge_3d = _make_badge_png(WORK_DIR / "badge_3d.png", "3D 시공 단면 · 무문선 히든도어", (232, 78, 54, 238), (255, 255, 255, 255))
    badge_real = _make_badge_png(WORK_DIR / "badge_real.png", "실제 완공 · 학장 무학 32평", (22, 24, 28, 228), (255, 206, 82, 255))

    cap_pngs = []
    for s, (c0, c1) in zip(steps, cap_windows):
        cp = _make_caption_png(WORK_DIR / f"cap_{s['id']}.png", s["lines"], s["hl"], s["ai_tag"])
        cap_pngs.append((cp, c0, c1))

    final_mp4 = OUT_DIR / "woojin_hakjang_hiddendoor_blender3d_hybrid.mp4"
    cmd = ["-y", "-i", str(joined_v), "-i", str(logo_png), "-i", str(badge_3d), "-i", str(badge_real)]
    for cp, _, _ in cap_pngs:
        cmd += ["-i", str(cp)]
    cmd += ["-i", str(master_wav)]

    fc = [
        "[0:v][1:v]overlay=0:0:format=auto[v0]",
        f"[v0][2:v]overlay=0:0:format=auto:enable='between(t,0,{handoff - 0.05:.2f})'[v1]",
        f"[v1][3:v]overlay=0:0:format=auto:enable='gte(t,{handoff:.2f})'[v2]",
    ]
    prev = "v2"
    for i, (_, c0, c1) in enumerate(cap_pngs):
        in_idx = 4 + i
        nxt = f"vc{i}"
        fc.append(f"[{prev}][{in_idx}:v]overlay=0:0:format=auto:enable='between(t,{c0:.2f},{c1:.2f})'[{nxt}]")
        prev = nxt
    fc.append(f"[{prev}]format=yuv420p[vout]")
    a_idx = 4 + len(cap_pngs)

    cmd += [
        "-filter_complex", ";".join(fc),
        "-map", "[vout]", "-map", f"{a_idx}:a:0",
        "-c:v", "libx264", "-profile:v", "high", "-level", "4.1",
        "-preset", "medium", "-crf", "18", "-maxrate", "5500k", "-bufsize", "11000k",
        "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-c:a", "aac", "-b:a", "192k", "-ar", str(SR), "-ac", "2",
        "-movflags", "+faststart", "-shortest",
        str(final_mp4),
    ]
    run_ffmpeg(cmd, desc="master_hiddendoor_hakjang_blender3d")

    yt_audit = inspect_video_media_safety(final_mp4, platform="youtube")
    ig_audit = inspect_video_media_safety(final_mp4, platform="instagram")
    mb = final_mp4.stat().st_size / (1024 * 1024)
    print(f"[MEDIA GATE PASS] dur={ig_audit['duration_sec']:.2f}s | size={mb:.2f}MB | mean_db={ig_audit['mean_db']} | letterbox={ig_audit['letterbox']}")

    # 6-frame QA contact sheet (4 detailed 3D construction frames incl. 3D hinge + 2 real Hakjang frames!)
    qa_times = [1.2, 6.0, 12.8, handoff - 1.2, handoff + 1.4, total_dur - 1.2]
    qa_frames = []
    for k, ts in enumerate(qa_times):
        fp = WORK_DIR / f"qa_{k}.jpg"
        subprocess.run([get_ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{max(0.1, ts):.2f}", "-i", str(final_mp4), "-vframes", "1", str(fp)], check=True)
        qa_frames.append(Image.open(fp).convert("RGB").resize((360, 640), Image.Resampling.LANCZOS))
    sheet = Image.new("RGB", (360 * 3, 640 * 2), (18, 18, 18))
    for i, im in enumerate(qa_frames):
        r, c = divmod(i, 3)
        sheet.paste(im, (c * 360, r * 640))
    qa_path = OUT_DIR / "qa_hakjang_hiddendoor_sheet.jpg"
    sheet.save(qa_path, quality=92)

    # Save metadata ONLY (DO NOT upload or enqueue — await explicit user review & approval!)
    ig_cap_raw = (
        "문틀 없이 벽면과 하나로 이어지는 무문선 히든도어, 벽체 속 3D 시공 구조 → 부산 사상구 학장 무학 32평 실제 완공 현장 ✨\n\n"
        "목재 스터드 옆 매립 알루미늄 프레임 피스 고정 → 메쉬테이프·퍼티 평탄화 → 3D 히든 경첩 도어 마감까지, "
        "얇은 그림자 선만 남기는 미니멀 히든도어 정석 공법을 확인하세요.\n\n"
        "📐 1분 셀프 견적 & 학장 무학 32평 시공 사례\n"
        "👉 프로필 링크 (woojin-total-housing.pages.dev)\n"
        "📞 부산·경남·울산 무료 실측: 051-311-0141\n"
        "📍 부산 사상구 강변대로 570, D동 7호 (1층 건자재 도소매 · 2층 쇼룸)\n\n"
        "#히든도어 #무문선도어 #부산사상구인테리어 #32평리모델링 #미니멀인테리어"
    )
    ig_clean, typos_ig, leg_ig = normalize_woojin_text(ig_cap_raw, strip_legacy_lines=True)
    assert not typos_ig and not leg_ig
    ig_clean, ig_tags = enforce_hashtag_hygiene(ig_clean, platform="instagram", max_tags=5, require_shorts_tag=False)
    (OUT_DIR / "caption_instagram.txt").write_text(ig_clean, encoding="utf-8")

    yt_title = "문틀 없이 벽면과 하나 되는 무문선 히든도어 3D 시공 단면 → 부산 사상구 학장 32평 실제 완공 #shorts"
    yt_desc_raw = (
        "부산 사상구 학장 무학아파트 32평 실제 완공 현장! "
        "벽체 매립 알루미늄 프레임 피스 고정 → 메쉬테이프·퍼티 평탄화 → 3D 히든 경첩으로 얇은 그림자 선만 남기는 무문선 히든도어 정석 공법을 확인하세요.\n\n"
        "#shorts #히든도어 #무문선도어 #부산인테리어 #우진토탈하우징"
    )
    yt_clean, yt_tags = enforce_hashtag_hygiene(yt_desc_raw, platform="youtube", max_tags=5, require_shorts_tag=True)
    qg_yt = run_youtube_quality_gate(yt_title, yt_clean, slug="busan-sasang-hakjang-muhak-32py-remodeling", is_longform=False)
    (OUT_DIR / "upload_info_youtube.txt").write_text(
        f"[제목]\n{qg_yt['title']}\n\n[설명란]\n{qg_yt['description']}\n\n[해시태그]\n{' '.join(yt_tags)}\n",
        encoding="utf-8",
    )

    try:
        DRIVE_OUT.mkdir(parents=True, exist_ok=True)
        for fn in (final_mp4.name, "qa_hakjang_hiddendoor_sheet.jpg", "caption_instagram.txt", "upload_info_youtube.txt"):
            shutil.copy2(OUT_DIR / fn, DRIVE_OUT / fn)
    except Exception as e:
        print("[Drive sync warn]", e)

    print(f"[REVIEW READY — NOT UPLOADED] {final_mp4} ({mb:.2f}MB) | QA={qa_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
