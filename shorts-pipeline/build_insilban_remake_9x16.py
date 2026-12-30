r"""
우진토탈하우징(@인실반 · @insil_van) 9:16 숏츠·릴스 리메이크 빌더
원본: https://youtu.be/f5WnSX8YE3U ("대한민국 인테리어 실무를 담당하고있는 인테리어실무반 입니다")
- 100% 실제 현장 촬영본 20컷 하이라이트 (약 34.5초, 1080×1920, 30fps, bt709)
- 원본 NCS 음원 (More Plastic - So Good) 클라이맥스 구간 자연스러운 페이드 인/아웃 믹싱
- 2026-12-28 확정 신규 공식 로고(+50% 확대): 본편 우상단 화이트(`110px`) + 엔드카드 중앙 블랙(`240px`)
- 검은 레터박스 0%, AI 표기 0%(100% 실사), 업로드 미실행(대표님 검토 승인 후 진행)
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from media_utils import get_ffmpeg_exe, probe_media_info, run_ffmpeg
from sns_safety_guard import (
    enforce_hashtag_hygiene,
    inspect_video_media_safety,
    normalize_woojin_text,
    run_youtube_quality_gate,
)

W, H, FPS = 1080, 1920, 30
SRC_MP4 = Path(r"D:\숏츠\_insilban_remake_20261230\_source\f5WnSX8YE3U.mp4")
OUT_DIR = Path(r"D:\숏츠\_insilban_remake_20261230")
WORK_DIR = OUT_DIR / "_work"
LOGO_WHITE = HERE / "brand_assets" / "logo_white_transparent.png"
LOGO_BLACK = HERE / "brand_assets" / "logo_black_transparent.png"
DRIVE_OUT = Path(r"G:\내 드라이브\woojinhome\_shorts_handoff\insilban_remake_20261230")


def _font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    fdir = HERE / "brand_assets" / "fonts"
    for p in (
        fdir / ("GmarketSansTTFBold.ttf" if bold else "GmarketSansTTFMedium.ttf"),
        Path(r"C:\Windows\Fonts\malgunbd.ttf" if bold else r"C:\Windows\Fonts\malgun.ttf"),
    ):
        if p.exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


def _make_chrome_logo_png(out_png: Path) -> Path:
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(canvas)
    # Soft top gradient & lower readability vignette (NO black letterbox bars!)
    for y in range(0, 230):
        a = int(115 * (1.0 - y / 230.0))
        dr.line([(0, y), (W, y)], fill=(8, 10, 14, a))
    for y in range(1240, 1590):
        dist = abs(y - 1415) / 175.0
        a = int(118 * max(0.0, 1.0 - dist * dist))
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

    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png, "PNG")
    return out_png


def _font_en_script(size: int) -> ImageFont.FreeTypeFont:
    for p in (
        Path(r"C:\Windows\Fonts\MISTRAL.TTF"),
        Path(r"C:\Windows\Fonts\BRUSHSCI.TTF"),
        Path(r"C:\Windows\Fonts\segoescb.ttf"),
    ):
        if p.exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


def _font_kr_script(size: int) -> ImageFont.FreeTypeFont:
    for p in (
        Path(r"C:\Windows\Fonts\KimjungchulScript-Regular.otf"),
        Path(r"C:\Windows\Fonts\KimjungchulScript-Bold.otf"),
        HERE / "brand_assets" / "fonts" / "NanumPenScript-Regular.ttf",
    ):
        if p.exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


def _make_phase_overlay_png(out_png: Path, en_text: str, kr_text: str) -> Path:
    """
    Hip Music-Video style typography:
    - ZERO top-left badge (removed per user request)
    - Large expressive English brush-script headline (MISTRAL.TTF, subtle soft cinematic shadow + glow)
    - Small delicate Korean cursive subtitle underneath (KimjungchulScript-Regular.otf, warm champagne gold)
    """
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    txt_layer = Image.new("RGBA", (W, 440), (0, 0, 0, 0))
    dr = ImageDraw.Draw(txt_layer)

    # Auto-fit English cursive comfortably within 960px width
    en_size = 112
    f_en = _font_en_script(en_size)
    eb = dr.textbbox((0, 0), en_text, font=f_en)
    while (eb[2] - eb[0]) > 960 and en_size > 68:
        en_size -= 4
        f_en = _font_en_script(en_size)
        eb = dr.textbbox((0, 0), en_text, font=f_en)
    en_w = eb[2] - eb[0]
    en_h = eb[3] - eb[1]
    en_x = (W - en_w) // 2 - eb[0]
    en_y = 70 - eb[1]

    f_kr = _font_kr_script(40)
    kb = dr.textbbox((0, 0), kr_text, font=f_kr)
    kr_w = kb[2] - kb[0]
    kr_x = (W - kr_w) // 2 - kb[0]
    kr_y = 70 + en_h + 26 - kb[1]

    # Soft cinematic music-video shadow (NO heavy cartoon black stroke!)
    sh = Image.new("RGBA", (W, 440), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.text((en_x + 4, en_y + 6), en_text, font=f_en, fill=(0, 0, 0, 215))
    sd.text((kr_x + 2, kr_y + 3), kr_text, font=f_kr, fill=(0, 0, 0, 220))
    sh = sh.filter(ImageFilter.GaussianBlur(8))

    # Crisp dark anchor shadow for effortless readability on bright kitchen shots
    dr.text((en_x + 2, en_y + 3), en_text, font=f_en, fill=(0, 0, 0, 145))
    dr.text((en_x, en_y), en_text, font=f_en, fill=(255, 255, 255, 255))

    # Warm champagne-gold Korean cursive subtitle + delicate hairline flanking dashes
    dr.text((kr_x + 1, kr_y + 2), kr_text, font=f_kr, fill=(0, 0, 0, 165))
    dr.text((kr_x, kr_y), kr_text, font=f_kr, fill=(255, 224, 138, 252))

    # Compose shadow + crisp text + subtle hip -1.8 deg tilt!
    combined = Image.alpha_composite(sh, txt_layer)
    combined = combined.rotate(1.8, resample=Image.Resampling.BICUBIC, center=(W // 2, 165))
    canvas.alpha_composite(combined, (0, 1235))
    canvas.save(out_png, "PNG")
    return out_png


def _make_logo_zoom_outro_mp4(out_mp4: Path, dur_sec: float = 2.60) -> Path:
    """
    Minimalist music-video outro: ONLY the company logo (ZERO extra text/phone/address)
    smoothly zooming in (0.86x -> 1.18x, 0.000px subpixel bicubic, ZERO zoompan!) with smooth dissolve.
    """
    assert LOGO_BLACK.exists(), f"Missing {LOGO_BLACK}"
    lg_orig = Image.open(LOGO_BLACK).convert("RGBA")
    n_frames = max(10, int(round(dur_sec * FPS)))
    ff = get_ffmpeg_exe()
    cmd = [
        ff, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{W}x{H}", "-pix_fmt", "rgb24", "-r", str(FPS),
        "-i", "-",
        "-vf", f"fade=t=out:st={max(0.5, dur_sec - 0.50):.2f}:d=0.50:color=#F8F7F4,format=yuv420p",
        "-c:v", "libx264", "-preset", "fast", "-crf", "16",
        "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-an", str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    bg_base = Image.new("RGBA", (W, H), (248, 247, 244, 255))
    try:
        for i in range(n_frames):
            t = i / float(max(1, n_frames - 1))
            # Smooth ease-out zoom: 0.86x -> 1.18x (base height 270px)
            u = 1.0 - (1.0 - t) ** 2.2
            lh = int(round(270 * (0.86 + 0.32 * u)))
            lw = int(round(lh * (lg_orig.width / max(1, lg_orig.height))))
            lg_r = lg_orig.resize((lw, lh), Image.Resampling.LANCZOS)
            frame = bg_base.copy()
            frame.alpha_composite(lg_r, ((W - lw) // 2, (H - lh) // 2))
            proc.stdin.write(frame.convert("RGB").tobytes())
    finally:
        proc.stdin.close()
        rc = proc.wait()
        if rc != 0:
            raise RuntimeError(f"logo_zoom_outro ffmpeg failed (rc={rc})")
    return out_mp4


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    assert SRC_MP4.exists(), f"Missing source: {SRC_MP4}"

    # Hand-picked 20 best real cuts from f5WnSX8YE3U (0..136.8s)
    # Format: (start_sec, dur_sec, x_bias) — x_bias in [0..1] centers horizontal crop cleanly on action
    selected_cuts = [
        # --- HOOK (0.0 -> 4.3s): Sparks -> Laser -> Woojin vest ---
        (94.75, 1.45, 0.50),  # sc_31 flying metal sparks
        (82.45, 1.40, 0.50),  # sc_28 glowing green laser level
        (41.15, 1.45, 0.50),  # sc_14 WOOJIN DESIGN 1998 vest
        # --- FIELD CRAFT (4.3 -> 20.4s): High-energy authentic trade montage ---
        (1.00,  1.45, 0.50),  # sc_00 female staff working wall
        (30.60, 1.40, 0.50),  # sc_10 smiling staff checking wall
        (73.10, 1.35, 0.50),  # sc_25 floor demolition machine
        (59.95, 1.35, 0.50),  # sc_21 hammer drill
        (6.40,  1.25, 0.50),  # sc_01 mortar mixing
        (15.85, 1.45, 0.50),  # sc_05 tile adhesive comb & placement
        (38.65, 1.45, 0.50),  # sc_13 porcelain edge grinding
        (56.60, 1.35, 0.50),  # sc_20 air nail gun
        (49.80, 1.35, 0.50),  # sc_18 green laser across framing wall
        (85.20, 1.40, 0.50),  # sc_29 custom cabinet assembly
        (99.00, 1.55, 0.50),  # sc_32 full crew wide framing
        # --- PAYOFF: COMPLETED SPACES (20.4 -> 32.0s) ---
        (109.20, 1.70, 0.50), # sc_36 crisp white kitchen
        (111.60, 1.50, 0.50), # sc_37 pendant lamp & backsplash
        (118.20, 2.20, 0.50), # sc_39 luxury dark charcoal kitchen
        (122.05, 1.50, 0.50), # sc_40 warm wood & white island
        (126.40, 2.60, 0.50), # sc_42 living room ceiling fan + arch glow
        (133.20, 2.10, 0.50), # sc_43 island kitchen & arch mirror
    ]

    # 1) Reuse cached 1080x1920 30fps segments if already rendered (10x faster iteration!)
    seg_files: list[Path] = []
    for idx, (st, dur, xb) in enumerate(selected_cuts):
        seg_p = WORK_DIR / f"seg_{idx:02d}.mp4"
        if not seg_p.exists() or seg_p.stat().st_size < 20000:
            crop_x = int(round(1312 * max(0.0, min(1.0, xb))))
            vf = (
                f"crop=608:1080:{crop_x}:0,"
                f"scale={W}:{H}:flags=lanczos,"
                f"eq=contrast=1.08:brightness=0.01:saturation=1.08,"
                f"unsharp=5:5:0.42:5:5:0.0,"
                f"fps={FPS},setsar=1,format=yuv420p"
            )
            run_ffmpeg([
                "-y", "-ss", f"{st:.2f}", "-t", f"{dur:.2f}", "-i", str(SRC_MP4),
                "-vf", vf,
                "-c:v", "libx264", "-preset", "fast", "-crf", "16",
                "-pix_fmt", "yuv420p", "-r", str(FPS),
                "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                "-an", str(seg_p),
            ], desc=f"cut_{idx:02d}")
        seg_files.append(seg_p)

    # 2) Concatenate the 20 main footage cuts first
    concat_txt = WORK_DIR / "concat_main.txt"
    concat_txt.write_text("\n".join(f"file '{p.as_posix()}'" for p in seg_files), encoding="utf-8")
    main_v = WORK_DIR / "main_20cuts.mp4"
    run_ffmpeg([
        "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt),
        "-c", "copy", str(main_v),
    ], desc="concat_main_20cuts")
    main_dur = float(probe_media_info(main_v).get("duration") or 31.83)

    # 3) Build 2.6s logo-only smooth zoom outro and cross-dissolve (0.45s xfade) seamlessly from the last shot!
    outro_dur = 2.60
    xf_dur = 0.45
    outro_mp4 = _make_logo_zoom_outro_mp4(WORK_DIR / "seg_logo_zoom_outro.mp4", dur_sec=outro_dur)
    joined_v = WORK_DIR / "joined_insilban_dissolve.mp4"
    xf_off = max(1.0, main_dur - xf_dur)
    run_ffmpeg([
        "-y", "-i", str(main_v), "-i", str(outro_mp4),
        "-filter_complex", f"[0:v]eq=contrast=1.07:brightness=-0.01:saturation=1.05,vignette=angle=0.38,format=yuv420p[v0];[1:v]format=yuv420p[v1];[v0][v1]xfade=transition=fade:duration={xf_dur:.2f}:offset={xf_off:.2f},format=yuv420p[v]",
        "-map", "[v]",
        "-c:v", "libx264", "-preset", "fast", "-crf", "16",
        "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-an", str(joined_v),
    ], desc="xfade_logo_dissolve")

    total_dur = float(probe_media_info(joined_v).get("duration") or (main_dur + outro_dur - xf_dur))
    main_end = xf_off
    print(f"[1/4] Joined 20 real cuts ({main_dur:.2f}s) + logo-zoom dissolve outro -> {total_dur:.2f}s (dissolve @ {main_end:.2f}s)")

    # 4) Overlay NEW +50% white logo (NO top-left badge!) + RAPID friendly 1-2 word EN/KR cursive beats!
    chrome_png = _make_chrome_logo_png(WORK_DIR / "chrome_logo.png")
    phases = [
        (0.00,  1.42, "Spark!",       "현장의 시작"),
        (1.46,  2.82, "On Point",     "딱 맞게"),
        (2.86,  4.28, "Team Woojin",  "인테리어실무반"),
        (4.32,  7.12, "Real Crew",    "직접 뛰는 우리 팀"),
        (7.16,  9.82, "Break It",     "과감하게 비우고"),
        (9.86, 12.52, "Base First",   "기초부터 탄탄히"),
        (12.56, 15.32, "Sharp",       "디테일 한 끗"),
        (15.36, 18.08, "Custom Fit",  "집에 딱 맞춤"),
        (18.12, 20.32, "Together",    "처음부터 끝까지"),
        (20.36, 23.52, "Clean",       "군더더기 없이"),
        (23.56, 27.22, "Mood",        "호텔 같은 하루"),
        (27.26, main_end - 0.12, "Your Home", "기분 좋은 완성"),
    ]
    ph_pngs = []
    for i, (t0, t1, en_t, kr_t) in enumerate(phases):
        pp = _make_phase_overlay_png(WORK_DIR / f"ph_fast_{i:02d}.png", en_t, kr_t)
        ph_pngs.append((pp, t0, t1))

    final_mp4 = OUT_DIR / "woojin_insilban_field_remake_9x16.mp4"
    cmd = ["-y", "-i", str(joined_v), "-loop", "1", "-t", f"{total_dur:.2f}", "-i", str(chrome_png)]
    for pp, _, _ in ph_pngs:
        cmd += ["-loop", "1", "-t", f"{total_dur:.2f}", "-i", str(pp)]
    cmd += ["-ss", "90.0", "-t", f"{total_dur:.2f}", "-i", str(SRC_MP4)]

    # Fade out top-right white logo smoothly right as the centered black logo dissolves in!
    fc = [
        f"[1:v]format=rgba,fade=t=out:st={max(0.5, main_end - 0.35):.2f}:d=0.35:alpha=1[lgf]",
        f"[0:v][lgf]overlay=0:0:format=auto:enable='lt(t,{main_end + 0.05:.2f})'[v0]",
    ]
    prev = "v0"
    for i, (_, t0, t1) in enumerate(ph_pngs):
        idx = 2 + i
        nxt = f"vp{i}"
        flbl = f"tf{i}"
        fade_in_d = 0.14
        fade_out_d = 0.14
        fade_out_st = max(t0 + 0.2, t1 - fade_out_d)
        fc.append(f"[{idx}:v]format=rgba,fade=t=in:st={t0:.2f}:d={fade_in_d:.2f}:alpha=1,fade=t=out:st={fade_out_st:.2f}:d={fade_out_d:.2f}:alpha=1[{flbl}]")
        fc.append(f"[{prev}][{flbl}]overlay=0:0:format=auto:enable='between(t,{t0:.2f},{t1:.2f})'[{nxt}]")
        prev = nxt
    fc.append(f"[{prev}]format=yuv420p[vout]")

    a_idx = 2 + len(ph_pngs)
    fc.append(
        f"[{a_idx}:a]aresample=48000,volume=0.82,"
        f"afade=t=in:st=0:d=0.35,afade=t=out:st={max(1.0, total_dur - 1.2):.2f}:d=1.2[aout]"
    )

    cmd += [
        "-filter_complex", ";".join(fc),
        "-map", "[vout]", "-map", "[aout]",
        "-c:v", "libx264", "-profile:v", "high", "-level", "4.1",
        "-preset", "medium", "-crf", "18", "-maxrate", "6000k", "-bufsize", "12000k",
        "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-movflags", "+faststart", "-shortest",
        str(final_mp4),
    ]
    run_ffmpeg(cmd, desc="master_insilban_remake")

    # 5) Media safety gate + 6-frame visual QA sheet
    yt_audit = inspect_video_media_safety(final_mp4, platform="youtube")
    ig_audit = inspect_video_media_safety(final_mp4, platform="instagram")
    mb = final_mp4.stat().st_size / (1024 * 1024)
    print(f"[MEDIA GATE PASS] dur={ig_audit['duration_sec']:.2f}s | size={mb:.2f}MB | mean_db={ig_audit['mean_db']} | letterbox={ig_audit['letterbox']}")

    qa_times = [0.6, 3.5, 9.8, 17.5, 25.0, total_dur - 0.8]
    qa_frames = []
    for k, ts in enumerate(qa_times):
        fp = WORK_DIR / f"qa_{k}.jpg"
        subprocess.run([get_ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{max(0.1, ts):.2f}", "-i", str(final_mp4), "-vframes", "1", str(fp)], check=True)
        qa_frames.append(Image.open(fp).convert("RGB").resize((360, 640), Image.Resampling.LANCZOS))
    sheet = Image.new("RGB", (360 * 3, 640 * 2), (18, 18, 18))
    for i, im in enumerate(qa_frames):
        r, c = divmod(i, 3)
        sheet.paste(im, (c * 360, r * 640))
    qa_path = OUT_DIR / "qa_insilban_remake_sheet.jpg"
    sheet.save(qa_path, quality=92)

    # Save review metadata ONLY (NO upload / NO queue until explicit user approval!)
    ig_cap_raw = (
        "대한민국 인테리어 실무를 현장에서 직접 뛰는 인테리어실무반 (우진토탈하우징) 🔥\n\n"
        "철거·레이저 레벨·타일·목공·그라인딩·맞춤가구 시공부터 실제 완공 아파트까지! "
        "땀 흘린 진짜 현장의 리듬을 34초 릴스로 담았습니다.\n\n"
        "🎵 Music: More Plastic - So Good (NoCopyrightSounds)\n"
        "📐 1분 셀프 견적 & 시공 사례 → 프로필 링크 (woojin-total-housing.pages.dev)\n"
        "📞 부산·경남·울산 무료 실측: 051-311-0141\n"
        "📍 부산 사상구 강변대로 570, D동 7호 (1층 건자재 도소매 · 2층 쇼룸)\n\n"
        "#인테리어실무반 #부산인테리어 #우진토탈하우징 #인테리어현장 #아파트리모델링"
    )
    ig_clean, typos_ig, leg_ig = normalize_woojin_text(ig_cap_raw, strip_legacy_lines=True)
    assert not typos_ig and not leg_ig
    ig_clean, _ = enforce_hashtag_hygiene(ig_clean, platform="instagram", max_tags=5, require_shorts_tag=False)
    (OUT_DIR / "caption_instagram.txt").write_text(ig_clean, encoding="utf-8")

    yt_title = "대한민국 인테리어 실무를 직접 뛰는 인테리어실무반 현장 총정리 | 우진토탈하우징 #shorts"
    yt_desc_raw = (
        "철거·레이저 레벨·타일·목공·맞춤가구부터 실제 완공 아파트까지! "
        "부산·경남·울산 현장을 직접 뛰는 우진토탈하우징 (우진인테리어디자인) 인테리어실무반 리얼 시공 몽타주입니다.\n\n"
        "Song: More Plastic - So Good\n"
        "Music provided by NoCopyrightSounds\n\n"
        "#shorts #인테리어실무반 #부산인테리어 #우진토탈하우징 #아파트리모델링"
    )
    yt_clean, yt_tags = enforce_hashtag_hygiene(yt_desc_raw, platform="youtube", max_tags=5, require_shorts_tag=True)
    qg_yt = run_youtube_quality_gate(yt_title, yt_clean, slug="insilban-field-remake-20261230", is_longform=False)
    (OUT_DIR / "upload_info_youtube.txt").write_text(
        f"[제목]\n{qg_yt['title']}\n\n[설명란]\n{qg_yt['description']}\n\n[해시태그]\n{' '.join(yt_tags)}\n",
        encoding="utf-8",
    )

    try:
        DRIVE_OUT.mkdir(parents=True, exist_ok=True)
        for fn in (final_mp4.name, "qa_insilban_remake_sheet.jpg", "caption_instagram.txt", "upload_info_youtube.txt"):
            shutil.copy2(OUT_DIR / fn, DRIVE_OUT / fn)
    except Exception as e:
        print("[Drive sync warn]", e)

    print(f"[REVIEW READY — NOT UPLOADED] {final_mp4} ({mb:.2f}MB) | QA={qa_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
