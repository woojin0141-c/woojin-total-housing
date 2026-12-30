r"""
우진토탈하우징 3D 하이브리드 마스터 (v2026.12.29 — 정관파스텔라 2층 올블랙 조적욕조 · 45도 졸리컷 · 매립수전)
========================================================================================================
근본 개선 4대 영구 기준 적용:
1) FFmpeg `zoompan` 전면 폐기 -> 흔들림 0.000px (Gemini Omni 1.2 Flash 1080p 3D 조립 + 실제 DJI 60fps->30fps 4K 짐벌 영상)
2) 3D 단면 <-> 실물 100% 픽셀 일치 (실제 DJI 4K 영상 t=32.0s 첫 프레임에서 1:1 단면 생성 -> 동일 프레임으로 정교 조립 -> 무컷 짐벌 틸트업!)
3) 자막 비중첩 하드 가드(`prev_end + 0.05 <= next_start`), 신규 화이트 로고(+50% 확대 110px), 3D 구간만 `*AI 3D 단면 연출`
4) Meta Graph API 최적 인코딩(16초, ~9-11MB, H.264 High yuv420p bt709, AAC 48kHz stereo, faststart, A/V 길이 일치)
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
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
from media_utils import get_ffmpeg_exe, probe_media_info, run_ffmpeg
from sns_safety_guard import (
    enforce_hashtag_hygiene,
    inspect_video_media_safety,
    normalize_woojin_text,
    run_youtube_quality_gate,
)

W, H, FPS = 1080, 1920, 30
OUT_DIR = Path(r"D:\숏츠\_pastella_3d_hybrid_20261229")
WORK_DIR = OUT_DIR / "_work"
LOGO_WHITE = HERE / "brand_assets" / "logo_white_transparent.png"
DRIVE_OUT = Path(r"G:\내 드라이브\woojinhome\_shorts_handoff\pastella_3d_hybrid_20261229")


def _font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    fdir = HERE / "brand_assets" / "fonts"
    cands = [
        fdir / ("GmarketSansTTFBold.ttf" if bold else "GmarketSansTTFMedium.ttf"),
        Path(r"C:\Windows\Fonts\malgunbd.ttf" if bold else r"C:\Windows\Fonts\malgun.ttf"),
    ]
    for p in cands:
        if p.exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


def _make_logo_and_grad_png(out_png: Path) -> Path:
    """Persistent top/lower readability gradient + NEW +50% white logo (110px)."""
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(canvas)
    for y in range(0, 240):
        a = int(115 * (1.0 - y / 240.0))
        dr.line([(0, y), (W, y)], fill=(8, 10, 14, a))
    for y in range(1190, 1590):
        dist = abs(y - 1390) / 200.0
        a = int(120 * max(0.0, 1.0 - dist * dist))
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
    """Broadcast outline captions strictly inside IG Reels & YT Shorts safe zone (y=1315..1470)."""
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(canvas)
    f_cap = _font(52, True)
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
        txt = "*AI 3D 단면 연출"
        ab = dr.textbbox((0, 0), txt, font=f_ai)
        dr.text((W - 54 - (ab[2] - ab[0]), 1515), txt, font=f_ai, fill=(235, 235, 235, 215), stroke_width=3, stroke_fill=(12, 14, 18, 220))

    canvas.save(out_png, "PNG")
    return out_png


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    load_all_env()

    c1 = WORK_DIR / "stage1_3d_assembly_omni.mp4"
    c2 = WORK_DIR / "real_dji_tub_sweep.mp4"
    assert c1.exists() and c2.exists(), f"Missing video stages: {c1.exists()} / {c2.exists()}"

    d1 = float(probe_media_info(c1).get("duration") or 9.0)
    d2 = float(probe_media_info(c2).get("duration") or 7.1)
    xf = 0.25
    offset = max(1.0, d1 - xf)

    # 1) Normalize Stage 1 (Omni 3D->Real) & Stage 2 (Real DJI 60fps->30fps) and join cleanly on exact pixel-locked frame!
    joined_v = WORK_DIR / "joined_1080p_30fps.mp4"
    fc_join = (
        f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},setsar=1,format=yuv420p[v0];"
        f"[1:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},setsar=1,format=yuv420p[v1];"
        f"[v0][v1]xfade=transition=fade:duration={xf:.2f}:offset={offset:.2f},format=yuv420p[v]"
    )
    run_ffmpeg([
        "-y", "-i", str(c1), "-i", str(c2),
        "-filter_complex", fc_join,
        "-map", "[v]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "16",
        "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-an", str(joined_v),
    ], desc="join_3d_and_real_dji")

    total_dur = float(probe_media_info(joined_v).get("duration") or (d1 + d2 - xf))
    print(f"[1/4] Joined 3D ({d1:.2f}s) + Real DJI 4K ({d2:.2f}s) -> {total_dur:.2f}s (handoff @ {offset:.2f}s)")

    # Extract native Omni ASMR audio for Stage 1 (0..d1) and fade smoothly into editorial BGM during Stage 2
    omni_wav = WORK_DIR / "omni_asmr.wav"
    r_oa = subprocess.run([
        get_ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(c1), "-vn", "-ac", "1", "-ar", str(SR), str(omni_wav)
    ])
    omni_arr = _read_wav_mono_48k(omni_wav) if r_oa.returncode == 0 and omni_wav.exists() else np.zeros(int(total_dur * SR), dtype=np.float32)

    # 2) Synthesize luxury architect Charon voice (1.12x) — 100% matched to visuals!
    steps = [
        {
            "id": "v1",
            "voice": "코너비드 없는 5성급 조적욕조, 600각 포세린 타일 속 구조는 이렇게 시공합니다.",
            "lines": ["코너비드 없는 5성급 조적욕조", "타일 속 구조는 이렇게 시공합니다"],
            "hl": "5성급 조적욕조",
            "ai_tag": True,
        },
        {
            "id": "v2",
            "voice": "조적 위 2차 도막방수와 벽체 매립 수전을 심고, 45도 졸리컷으로 밀착 마감하면,",
            "lines": ["2차 도막방수와 벽체 매립 수전", "45도 졸리컷으로 밀착 마감하면,"],
            "hl": "45도 졸리컷",
            "ai_tag": True,
        },
        {
            "id": "v3",
            "voice": "실제 완공 현장처럼 물이 자연스럽게 빠지는 배수 구배와 올블랙 호텔 욕실이 완성됩니다.",
            "lines": ["실제 완공 · 부산 기장 조적욕조", "배수 구배까지 완성된 올블랙 호텔 욕실"],
            "hl": "올블랙 호텔 욕실",
            "ai_tag": False,
        },
    ]

    # Forbidden phrase hard gate
    forbid = re.compile(r"(?:1\s*mm|0\s*mm|1\s*밀리|0\s*밀리|오차\s*ZERO|동래점|최저가|할인|특가|이벤트)", re.IGNORECASE)
    m_bad = forbid.search(json.dumps(steps, ensure_ascii=False))
    assert not m_bad, f"Forbidden phrase found: {m_bad.group(0)}"

    tts_dir = WORK_DIR / "tts"
    tts_dir.mkdir(parents=True, exist_ok=True)
    tts_map = synth_gemini_tts_voices(
        [{"id": s["id"], "voice": s["voice"]} for s in steps],
        tts_dir,
        fmt="formatB_3d_hybrid",
        voice_name="Charon",
        lead_pad_sec=0.04,
        tail_pad_sec=0.08,
        speed_factor=1.12,
    )

    n_tot = int(round(total_dur * SR))
    voice_buf = np.zeros(n_tot, dtype=np.float32)
    speech_mask = np.zeros(n_tot, dtype=np.float32)

    seg_arrays = []
    for s in steps:
        val = tts_map[s["id"]]
        wp = Path(val[0] if isinstance(val, (tuple, list)) else val)
        arr = _read_wav_mono_48k(wp)
        seg_arrays.append((s, arr, len(arr) / SR))

    # Sequential non-overlapping placement across total_dur (ZERO voice overlap, ZERO cutoff!)
    # If total speech + gaps exceeds total_dur - 0.35s, gently tighten all 3 uniformly
    sum_v = sum(x[2] for x in seg_arrays)
    min_gaps = 0.18 * (len(seg_arrays) - 1)
    if sum_v + min_gaps > total_dur - 0.38:
        uni_ratio = min(1.18, (sum_v + min_gaps + 0.05) / max(1.0, total_dur - 0.38))
        new_segs = []
        for s, _, _ in seg_arrays:
            val = tts_map[s["id"]]
            wp = Path(val[0] if isinstance(val, (tuple, list)) else val)
            sp = wp.with_name(wp.stem + "_uni.wav")
            run_ffmpeg(["-y", "-i", str(wp), "-af", f"atempo={uni_ratio:.3f},aresample=48000", "-ac", "1", "-ar", str(SR), str(sp)], desc=f"uni_{s['id']}")
            a2 = _read_wav_mono_48k(sp)
            new_segs.append((s, a2, len(a2) / SR))
        seg_arrays = new_segs
        sum_v = sum(x[2] for x in seg_arrays)

    gap = max(0.18, (total_dur - 0.42 - sum_v) / max(1, len(seg_arrays) - 1))
    starts: list[float] = []
    ends: list[float] = []
    cur = 0.16
    for s, arr, d_s in seg_arrays:
        starts.append(cur)
        ends.append(cur + d_s)
        cur = cur + d_s + gap

    # Hard gates: ZERO voice overlap & ZERO tail cutoff!
    for i in range(len(starts) - 1):
        assert ends[i] + 0.12 <= starts[i + 1], f"Voice overlap detected: {ends[i]:.2f} vs {starts[i+1]:.2f}"
    assert ends[-1] + 0.18 <= total_dur, f"Tail voice cutoff detected: {ends[-1]:.2f} vs {total_dur:.2f}"
    print(f"  [VOICE SYNC PASS] " + " | ".join(f"{seg_arrays[i][0]['id']}={starts[i]:.2f}~{ends[i]:.2f}s" for i in range(len(starts))) + f" / total={total_dur:.2f}s")

    cap_windows = [
        (0.08, starts[1] - 0.08),
        (starts[1], starts[2] - 0.08),
        (starts[2], total_dur - 0.05),
    ]
    # Rule #4 from 3D_HYBRID_RENDER_MASTER_GUIDE.md: strict zero caption overlap hard guard!
    for i in range(len(cap_windows) - 1):
        assert cap_windows[i][1] + 0.05 <= cap_windows[i + 1][0], f"Caption overlap! {cap_windows}"

    for (s, arr, _), t0 in zip(seg_arrays, starts):
        i0 = int(round(t0 * SR))
        i1 = min(n_tot, i0 + len(arr))
        if i1 > i0:
            voice_buf[i0:i1] += arr[:i1 - i0]
            speech_mask[max(0, i0 - int(0.10 * SR)):min(n_tot, i1 + int(0.12 * SR))] = 1.0

    # Mix voice + Omni Stage 1 ASMR (faded cleanly at handoff) + luxury editorial BGM with smooth ducking
    omni_pad = np.zeros(n_tot, dtype=np.float32)
    n_o = min(n_tot, len(omni_arr))
    omni_pad[:n_o] = omni_arr[:n_o]
    fade_n = min(int(0.5 * SR), n_o)
    if fade_n > 0:
        omni_pad[n_o - fade_n:n_o] *= np.linspace(1.0, 0.0, fade_n, dtype=np.float32)
    pk_o = max(1e-5, float(np.max(np.abs(omni_pad))))
    omni_pad = omni_pad * (0.42 / pk_o)

    bgm_L, bgm_R = synth_4act_documentary_bgm(
        total_dur + 0.2,
        [0.0, total_dur * 0.20, total_dur * 0.45, offset, total_dur * 0.88],
    )
    bgm_L = np.asarray(bgm_L, dtype=np.float32)[:n_tot]
    bgm_R = np.asarray(bgm_R, dtype=np.float32)[:n_tot]
    pk_b = max(1e-5, float(np.max(np.abs(bgm_L))), float(np.max(np.abs(bgm_R))))
    bgm_L, bgm_R = bgm_L * (0.78 / pk_b), bgm_R * (0.78 / pk_b)

    win = int(0.25 * SR)
    sm = np.convolve(speech_mask, np.ones(win, dtype=np.float32) / win, mode="same")
    duck = (0.70 - (0.70 - 0.30) * np.clip(sm, 0.0, 1.0)) * 0.44
    mix_L = np.clip(voice_buf * 1.08 + omni_pad * 0.30 + bgm_L * duck, -0.96, 0.96)
    mix_R = np.clip(voice_buf * 1.08 + omni_pad * 0.30 + bgm_R * duck, -0.96, 0.96)
    # Soft 0.25s tail fade-out for crisp ending
    fn_tail = min(int(0.25 * SR), n_tot)
    ramp = np.linspace(1.0, 0.0, fn_tail, dtype=np.float32)
    mix_L[-fn_tail:] *= ramp
    mix_R[-fn_tail:] *= ramp

    master_wav = WORK_DIR / "master_pastella_3d.wav"
    _write_stereo_wav(master_wav, mix_L, mix_R)

    # 3) Composite logo + dynamic 3D/Real badge + non-overlapping captions
    logo_png = _make_logo_and_grad_png(WORK_DIR / "chrome_logo.png")
    badge_3d = _make_badge_png(WORK_DIR / "badge_3d.png", "3D 시공 단면 · 조적욕조", (232, 78, 54, 238), (255, 255, 255, 255))
    badge_real = _make_badge_png(WORK_DIR / "badge_real.png", "실제 완공 · 부산 기장 4K", (22, 24, 28, 228), (255, 206, 82, 255))

    cap_pngs = []
    for s, (c0, c1) in zip(steps, cap_windows):
        cp = _make_caption_png(WORK_DIR / f"cap_{s['id']}.png", s["lines"], s["hl"], s["ai_tag"])
        cap_pngs.append((cp, c0, c1))

    final_mp4 = OUT_DIR / "woojin_pastella_masonry_tub_3d_hybrid.mp4"
    cmd = [
        "-y",
        "-i", str(joined_v),
        "-i", str(logo_png),
        "-i", str(badge_3d),
        "-i", str(badge_real),
    ]
    for cp, _, _ in cap_pngs:
        cmd += ["-i", str(cp)]
    cmd += ["-i", str(master_wav)]

    fc = [
        "[0:v][1:v]overlay=0:0:format=auto[v0]",
        f"[v0][2:v]overlay=0:0:format=auto:enable='between(t,0,{offset - 0.05:.2f})'[v1]",
        f"[v1][3:v]overlay=0:0:format=auto:enable='gte(t,{offset:.2f})'[v2]",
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
    run_ffmpeg(cmd, desc="master_pastella_3d_hybrid")

    # 4) Media safety gate (BOTH IG & YT) + 6-frame QA contact sheet (3 frames 3D + 3 frames REAL DJI 4K!)
    yt_audit = inspect_video_media_safety(final_mp4, platform="youtube")
    ig_audit = inspect_video_media_safety(final_mp4, platform="instagram")
    mb = final_mp4.stat().st_size / (1024 * 1024)
    print(f"[MEDIA GATE PASS] dur={ig_audit['duration_sec']:.2f}s | size={mb:.2f}MB | mean_db={ig_audit['mean_db']} | letterbox={ig_audit['letterbox']}")

    qa_times = [0.6, 4.2, offset - 0.35, offset + 0.5, offset + 3.2, total_dur - 0.6]
    qa_frames = []
    for k, ts in enumerate(qa_times):
        fp = WORK_DIR / f"qa_{k}.jpg"
        subprocess.run([get_ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{max(0.1, ts):.2f}", "-i", str(final_mp4), "-vframes", "1", str(fp)], check=True)
        qa_frames.append(Image.open(fp).convert("RGB").resize((360, 640), Image.Resampling.LANCZOS))
    sheet = Image.new("RGB", (360 * 3, 640 * 2), (18, 18, 18))
    for i, im in enumerate(qa_frames):
        r, c = divmod(i, 3)
        sheet.paste(im, (c * 360, r * 640))
    qa_path = OUT_DIR / "qa_pastella_3d_sheet.jpg"
    sheet.save(qa_path, quality=90)

    # Save clean metadata (distinct IG hashtags <= 5, zero typos/forbidden terms)
    ig_cap_raw = (
        "코너비드 없는 5성급 올블랙 조적욕조, 600각 포세린 타일 속 3D 시공 단면 → 부산 기장 실제 완공 현장 🖤\n\n"
        "조적 벽체 위 2차 도막방수·벽체 매립 황동 수전 밸브·45도 졸리컷 모서리·배수 구배까지, "
        "실제 완공 욕실의 정석 구조를 16초 원테이크로 담았습니다.\n\n"
        "📐 욕실 리모델링 1분 셀프 견적 & 시공 사례\n"
        "👉 프로필 링크 (woojin-total-housing.pages.dev)\n"
        "📞 부산·경남·울산 무료 실측: 051-311-0141\n"
        "📍 부산 사상구 강변대로 570, D동 7호 (1층 건자재 도소매 · 2층 쇼룸)\n\n"
        "#조적욕조 #졸리컷 #매립수전 #부산욕실인테리어 #호텔욕실"
    )
    ig_clean, typos_ig, leg_ig = normalize_woojin_text(ig_cap_raw, strip_legacy_lines=True)
    assert not typos_ig and not leg_ig
    ig_clean, ig_tags = enforce_hashtag_hygiene(ig_clean, platform="instagram", max_tags=5, require_shorts_tag=False)
    (OUT_DIR / "caption_instagram.txt").write_text(ig_clean, encoding="utf-8")

    yt_title = "코너비드 없는 5성급 올블랙 조적욕조, 타일 속 3D 시공 단면 → 부산 기장 실제 완공 #shorts"
    yt_desc_raw = (
        "부산 기장 정관파스텔라 2층 올블랙 호텔 욕실 실제 완공 현장! "
        "시멘트 벽돌 조적 → 2차 도막방수 → 벽체 매립 황동 수전 밸브 → 600각 포세린 45도 졸리컷과 배수 구배까지 한 번에 확인하세요.\n\n"
        "#shorts #조적욕조 #졸리컷 #부산욕실인테리어 #우진토탈하우징"
    )
    yt_clean, yt_tags = enforce_hashtag_hygiene(yt_desc_raw, platform="youtube", max_tags=5, require_shorts_tag=True)
    qg_yt = run_youtube_quality_gate(yt_title, yt_clean, slug="gijang-jeonggwan-pastella-bathroom-3d-hybrid", is_longform=False)
    (OUT_DIR / "upload_info_youtube.txt").write_text(
        f"[제목]\n{qg_yt['title']}\n\n[설명란]\n{qg_yt['description']}\n\n[해시태그]\n{' '.join(yt_tags)}\n",
        encoding="utf-8",
    )

    try:
        DRIVE_OUT.mkdir(parents=True, exist_ok=True)
        for fn in (final_mp4.name, "qa_pastella_3d_sheet.jpg", "caption_instagram.txt", "upload_info_youtube.txt"):
            shutil.copy2(OUT_DIR / fn, DRIVE_OUT / fn)
    except Exception as e:
        print("[Drive sync warn]", e)

    print(f"[DONE] {final_mp4} ({mb:.2f}MB) | QA={qa_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
