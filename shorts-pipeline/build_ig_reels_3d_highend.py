r"""
우진토탈하우징(@insil_van) 인스타그램 릴스 2종 전용 빌더 (2026-12-29)
======================================================================
1) 릴스 1번 (3D 하이브리드): 무몰딩·마이너스 걸레받이 3D 단면 투시 → 완공 실사 반전 (9:16, ~27초)
2) 릴스 2번 (하이엔드 시공법): 600각 포세린 45도 졸리컷·조적욕조 정석 시공법 4단계 (9:16, ~28초)

품질·안전 기준 100% 준수:
- 1080x1920 30fps bt709, 검은 레터박스 0%(풀블리드), 무음 0%
- 2026-12-28 확정 신규 화이트 로고(`logo_white_transparent.png`) +50% 확대 배치 (우상단 높이 110px)
- 인스타 릴스 UI 세이프존 준수(자막 y=1320~1480), 배경 박스 없는 방송용 외곽선 자막
- AI 3D 단면 컷 하단 우측에 `*3D 단면 연출` 정직 표기 + `is_ai_generated=True`
- 금지어(`1mm/0mm/오차 ZERO`, `동래점`, `최저가/할인/특가/이벤트`) 0건, 해시태그 5개 이하(2편 서로 다른 조합)
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
OUT_ROOT = Path(r"D:\숏츠\_ig_reels_20261229")
AI_DIR = OUT_ROOT / "_ai_plates"
PROJ_IMG = REPO_ROOT / "public" / "images" / "projects"
LOGO_WHITE = HERE / "brand_assets" / "logo_white_transparent.png"
DRIVE_OUT = Path(r"G:\내 드라이브\woojinhome\_shorts_handoff\ig_reels_20261229")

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
from media_utils import run_ffmpeg
from sns_safety_guard import (
    enforce_hashtag_hygiene,
    inspect_video_media_safety,
    normalize_woojin_text,
)

W, H, FPS = 1080, 1920, 30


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


def _sha1(obj: Any) -> str:
    return hashlib.sha1(json.dumps(obj, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:12]


def _make_reel_overlay_png(
    out_png: Path,
    *,
    kicker: str,
    step_label: str,
    caption_lines: list[str],
    highlight_word: str = "",
    is_ai_cut: bool = False,
) -> Path:
    """Create crisp 1080x1920 transparent overlay with new +50% white logo & IG Reels Safe-Zone captions."""
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(canvas)

    # Subtle top & lower-middle readability gradients (NO black letterbox bars!)
    for y in range(0, 260):
        a = int(110 * (1.0 - y / 260.0))
        dr.line([(0, y), (W, y)], fill=(10, 12, 16, a))
    for y in range(1180, 1580):
        dist = abs(y - 1380) / 200.0
        a = int(115 * max(0.0, 1.0 - dist * dist))
        dr.line([(0, y), (W, y)], fill=(10, 12, 16, a))

    # Top-left minimal editorial badge (y=96, strictly inside IG Reels safe zone)
    f_kick = _font(28, True)
    kb = dr.textbbox((0, 0), kicker, font=f_kick)
    kw = (kb[2] - kb[0]) + 40
    dr.rectangle((54, 96, 54 + kw, 148), fill=(240, 85, 60, 235))
    dr.text((74, 108), kicker, fill=(255, 255, 255, 255), font=f_kick)

    if step_label:
        f_st = _font(25, True)
        sb = dr.textbbox((0, 0), step_label, font=f_st)
        sw = (sb[2] - sb[0]) + 32
        dr.rectangle((54, 160, 54 + sw, 204), fill=(20, 22, 26, 210))
        dr.text((70, 169), step_label, fill=(255, 206, 92, 255), font=f_st)

    # Top-right NEW 2026-12-28 white logo (+50% larger: height 110px + soft shadow)
    if LOGO_WHITE.exists():
        lg = Image.open(LOGO_WHITE).convert("RGBA")
        lh = 110
        lw = int(round(lh * (lg.width / max(1, lg.height))))
        lg_r = lg.resize((lw, lh), Image.Resampling.LANCZOS)
        # Drop shadow
        sh = Image.new("RGBA", (lw + 12, lh + 12), (0, 0, 0, 0))
        alpha_mask = lg_r.split()[3]
        sh_solid = Image.new("RGBA", (lw, lh), (0, 0, 0, 165))
        sh.paste(sh_solid, (6, 8), alpha_mask)
        sh = sh.filter(ImageFilter.GaussianBlur(4))
        lx = W - 54 - lw
        ly = 84
        canvas.alpha_composite(sh, (lx - 6, ly - 6))
        canvas.alpha_composite(lg_r, (lx, ly))

    # Broadcast outline captions inside IG Reels safe zone (y=1315..1470, strictly above IG bottom UI!)
    f_cap = _font(54, True)
    y_cur = 1320 if len(caption_lines) >= 2 else 1355
    for line in caption_lines:
        lb = dr.textbbox((0, 0), line, font=f_cap)
        lw_txt = lb[2] - lb[0]
        x0 = (W - lw_txt) // 2
        if highlight_word and highlight_word in line:
            parts = line.split(highlight_word, 1)
            cx = x0
            for seg, col in ((parts[0], (255, 255, 255, 255)), (highlight_word, (255, 198, 52, 255)), (parts[1], (255, 255, 255, 255))):
                if not seg:
                    continue
                dr.text((cx, y_cur), seg, font=f_cap, fill=col, stroke_width=8, stroke_fill=(15, 18, 24, 255))
                cx += dr.textbbox((0, 0), seg, font=f_cap)[2] - dr.textbbox((0, 0), seg, font=f_cap)[0]
        else:
            dr.text((x0, y_cur), line, font=f_cap, fill=(255, 255, 255, 255), stroke_width=8, stroke_fill=(15, 18, 24, 255))
        y_cur += 72

    if is_ai_cut:
        f_ai = _font(22, False)
        ai_txt = "*3D 단면 연출"
        ab = dr.textbbox((0, 0), ai_txt, font=f_ai)
        aw = ab[2] - ab[0]
        dr.text((W - 54 - aw, 1515), ai_txt, font=f_ai, fill=(235, 235, 235, 210), stroke_width=3, stroke_fill=(15, 18, 24, 220))

    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png, "PNG")
    return out_png


def _prepare_9x16_photo(src_img: Path, out_jpg: Path) -> Path:
    """Full-bleed 9:16 1440x2560 high-res cover crop (for 2x SSAA zero-jitter smooth zoom/pan, ZERO letterbox!)."""
    im = Image.open(src_img).convert("RGB")
    im = ImageOps.fit(im, (1440, 2560), method=Image.Resampling.LANCZOS)
    im = ImageEnhance.Contrast(ImageEnhance.Color(im).enhance(1.06)).enhance(1.05)
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    im.save(out_jpg, quality=94)
    return out_jpg


def _render_reel_cut(
    photo_1440: Path,
    overlay_png: Path,
    out_mp4: Path,
    dur_sec: float,
    pan_dir: int = 1,
) -> Path:
    """Render 1080x1920 30fps zero-jitter smooth zoom/pan cut with transparent brand overlay."""
    n_frames = max(30, int(round(dur_sec * FPS)))
    if pan_dir > 0:
        z_expr = f"1.0+0.08*(on/{n_frames})"
        x_expr = f"(iw-iw/zoom)*0.5+(iw-iw/zoom)*0.12*(on/{n_frames})"
    else:
        z_expr = f"1.08-0.07*(on/{n_frames})"
        x_expr = f"(iw-iw/zoom)*0.5-(iw-iw/zoom)*0.12*(on/{n_frames})"
    y_expr = "(ih-ih/zoom)*0.5"
    fc = (
        f"[0:v]zoompan=z='{z_expr}':x='{x_expr}':y='{y_expr}':d={n_frames}:s={W}x{H}:fps={FPS},setsar=1[bg];"
        f"[bg][1:v]overlay=0:0:format=auto,format=yuv420p[v]"
    )
    run_ffmpeg([
        "-y", "-loop", "1", "-i", str(photo_1440),
        "-loop", "1", "-i", str(overlay_png),
        "-filter_complex", fc,
        "-map", "[v]", "-t", f"{dur_sec:.2f}",
        "-c:v", "libx264", "-preset", "fast", "-crf", "17",
        "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-an", str(out_mp4),
    ], desc=f"cut_{out_mp4.stem}")
    return out_mp4


def build_single_reel(spec: dict[str, Any]) -> dict[str, Any]:
    rdir = OUT_ROOT / spec["dir_name"]
    work = rdir / "_work"
    work.mkdir(parents=True, exist_ok=True)

    # Hard guard against forbidden phrases
    forbid = re.compile(r"(?:1\s*mm|0\s*mm|1\s*밀리|0\s*밀리|오차\s*ZERO|동래점|최저가|할인|특가|이벤트)", re.IGNORECASE)
    blob = json.dumps(spec, ensure_ascii=False)
    m = forbid.search(blob)
    assert not m, f"[HARD GATE] Forbidden token '{m.group(0)}' in {spec['dir_name']}"

    # 1) Synthesize zero-cutoff 0.97x voice + 0.40s breath pad (cached)
    tts_dir = work / "tts"
    tts_dir.mkdir(parents=True, exist_ok=True)
    to_synth = []
    raw_map: dict[str, Path] = {}
    for sc in spec["scenes"]:
        h = _sha1({"v": sc["voice"], "voice": "Kore", "r": "1.08"})
        wp = tts_dir / f"{sc['id']}_{h}_raw.wav"
        raw_map[sc["id"]] = wp
        if not wp.exists() or wp.stat().st_size < 4000:
            to_synth.append({"id": sc["id"], "voice": sc["voice"], "out": wp})

    if to_synth:
        load_all_env()
        tmp_t = tts_dir / "_tmp"
        tmp_t.mkdir(parents=True, exist_ok=True)
        out_map = synth_gemini_tts_voices(
            [{"id": x["id"], "voice": x["voice"]} for x in to_synth],
            tmp_t,
            fmt="viral_story_letterbox",
            voice_name="Kore",
            lead_pad_sec=0.04,
            tail_pad_sec=0.0,
            speed_factor=1.08,
        )
        for x in to_synth:
            val = out_map[x["id"]]
            shutil.copy2(Path(val[0] if isinstance(val, (tuple, list)) else val), x["out"])

    # Slow 0.97x + 0.40s pad
    voice_segs: list[tuple[np.ndarray, float]] = []
    scene_durs: list[float] = []
    for sc in spec["scenes"]:
        rp = raw_map[sc["id"]]
        sp = rp.with_name(rp.stem.replace("_raw", "_097x") + ".wav")
        if not sp.exists():
            run_ffmpeg(["-y", "-i", str(rp), "-af", "atempo=0.90,aresample=48000", "-ac", "1", "-ar", str(SR), str(sp)], desc=f"slow_{sc['id']}")
        arr = _read_wav_mono_48k(sp)
        padded = np.concatenate([arr, np.zeros(int(0.40 * SR), dtype=np.float32)])
        dur = max(3.2, round(len(padded) / SR + 0.10, 2))
        voice_segs.append((padded, dur))
        scene_durs.append(dur)

    total_dur = sum(scene_durs)
    assert total_dur <= 58.0, f"Instagram Reel duration {total_dur:.1f}s > 58s!"

    # 2) Render each 9:16 scene cut
    clip_paths: list[Path] = []
    preview_thumbs: list[Image.Image] = []
    for idx, (sc, dur) in enumerate(zip(spec["scenes"], scene_durs)):
        p_1440 = _prepare_9x16_photo(Path(sc["image"]), work / f"{sc['id']}_src.jpg")
        ov_png = _make_reel_overlay_png(
            work / f"{sc['id']}_ov.png",
            kicker=spec["kicker"],
            step_label=sc.get("step", ""),
            caption_lines=sc["caption_lines"],
            highlight_word=sc.get("highlight", ""),
            is_ai_cut=bool(sc.get("is_ai")),
        )
        # Build quick preview thumbnail for QA contact sheet
        bg_im = Image.open(p_1440).convert("RGBA").resize((W, H), Image.Resampling.LANCZOS)
        ov_im = Image.open(ov_png).convert("RGBA")
        comp = Image.alpha_composite(bg_im, ov_im).convert("RGB").resize((360, 640), Image.Resampling.LANCZOS)
        preview_thumbs.append(comp)

        out_c = work / f"{sc['id']}.mp4"
        _render_reel_cut(p_1440, ov_png, out_c, dur, pan_dir=1 if idx % 2 == 0 else -1)
        clip_paths.append(out_c)

    # Save 6-cut QA contact sheet (3x2)
    qa_sheet = Image.new("RGB", (360 * 3, 640 * 2), (20, 20, 20))
    for i, th in enumerate(preview_thumbs[:6]):
        r, c = divmod(i, 3)
        qa_sheet.paste(th, (c * 360, r * 640))
    qa_path = rdir / "qa_reel_sheet.jpg"
    qa_sheet.save(qa_path, quality=88)

    # 3) Mix voice + normalized warm BGM ducking
    total_samples = int(round((total_dur + 0.3) * SR))
    voice_buf = np.zeros(total_samples, dtype=np.float32)
    speech_mask = np.zeros(total_samples, dtype=np.float32)
    cur_t = 0.0
    for (v_arr, dur) in voice_segs:
        off = int(round((cur_t + 0.06) * SR))
        end = min(total_samples, off + len(v_arr))
        if end > off:
            voice_buf[off:end] += v_arr[:end - off]
            speech_mask[max(0, off - int(0.12 * SR)):min(total_samples, end + int(0.15 * SR))] = 1.0
        cur_t += dur

    bgm_L, bgm_R = synth_4act_documentary_bgm(
        total_dur + 0.3,
        [0.0, total_dur * 0.20, total_dur * 0.45, total_dur * 0.70, total_dur * 0.85],
    )
    bgm_L = np.asarray(bgm_L, dtype=np.float32)[:total_samples]
    bgm_R = np.asarray(bgm_R, dtype=np.float32)[:total_samples]
    if len(bgm_L) < total_samples:
        bgm_L = np.pad(bgm_L, (0, total_samples - len(bgm_L)))
        bgm_R = np.pad(bgm_R, (0, total_samples - len(bgm_R)))
    pk = max(1e-6, float(np.max(np.abs(bgm_L))), float(np.max(np.abs(bgm_R))))
    bgm_L, bgm_R = bgm_L * (0.85 / pk), bgm_R * (0.85 / pk)
    win = int(0.30 * SR)
    smooth = np.convolve(speech_mask, np.ones(win, dtype=np.float32) / win, mode="same")
    duck = (0.76 - (0.76 - 0.34) * np.clip(smooth, 0.0, 1.0)) * 0.50
    mix_L = np.clip(voice_buf * 1.05 + bgm_L * duck, -0.96, 0.96)
    mix_R = np.clip(voice_buf * 1.05 + bgm_R * duck, -0.96, 0.96)
    master_wav = work / "master_audio.wav"
    _write_stereo_wav(master_wav, mix_L, mix_R)

    # 4) Concat & encode final 9:16 IG Reel MP4
    concat_txt = work / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{str(c)}'" for c in clip_paths), encoding="utf-8")
    final_mp4 = rdir / spec["file_name"]
    run_ffmpeg([
        "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt),
        "-i", str(master_wav),
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-c:a", "aac", "-b:a", "192k", "-ar", str(SR),
        "-movflags", "+faststart", "-shortest",
        str(final_mp4),
    ], desc=f"final_{spec['dir_name']}")

    # 5) Mandatory Instagram media safety gate (no letterbox, no mute, <=60s, no watermark)
    media_audit = inspect_video_media_safety(final_mp4, platform="instagram")
    clean_cap, typos, legacy = normalize_woojin_text(spec["caption"], strip_legacy_lines=True)
    assert not typos and not legacy, f"Caption QG failed: {typos} {legacy}"
    clean_cap, kept_tags = enforce_hashtag_hygiene(clean_cap, platform="instagram", max_tags=5, require_shorts_tag=False)
    assert 3 <= len(kept_tags) <= 5, f"IG hashtags must be 3~5: {kept_tags}"

    (rdir / "caption.txt").write_text(clean_cap, encoding="utf-8")
    # Mirror to Drive handoff
    try:
        dst = DRIVE_OUT / spec["dir_name"]
        dst.mkdir(parents=True, exist_ok=True)
        for fn in (spec["file_name"], "caption.txt", "qa_reel_sheet.jpg"):
            shutil.copy2(rdir / fn, dst / fn)
    except Exception:
        pass

    print(f"[REEL DONE] {final_mp4} | dur={media_audit['duration_sec']:.1f}s | mean_db={media_audit['mean_db']} | letterbox={media_audit['letterbox']} | tags={kept_tags}")
    return {
        "dir": str(rdir),
        "video": str(final_mp4),
        "qa_sheet": str(qa_path),
        "caption_file": str(rdir / "caption.txt"),
        "caption": clean_cap,
        "hashtags": kept_tags,
        "slug": spec["slug"],
        "is_ai_generated": True,
        "media_audit": media_audit,
    }


def main() -> int:
    samhan = PROJ_IMG / "busanjingu-samhan-goldenview-35py-remodeling"
    pastella = PROJ_IMG / "gijang-jeonggwan-pastella-bathroom-remodeling"

    reels = [
        {
            "dir_name": "01_3d_hybrid_minus_baseboard",
            "file_name": "woojin_ig_reel_01_3d_hybrid_minus_baseboard.mp4",
            "slug": "ig-3d-hybrid-minus-baseboard-20261229",
            "kicker": "3D 시공 단면",
            "scenes": [
                {
                    "id": "r1_s1", "step": "3D 단면 투시", "is_ai": True,
                    "image": str(AI_DIR / "r1_3d_01_overview.png"),
                    "caption_lines": ["벽이 떠 보이는 마이너스 걸레받이", "벽 속은 이렇게 생겼습니다"],
                    "highlight": "마이너스 걸레받이",
                    "voice": "벽이 공중에 떠 보이는 마이너스 걸레받이, 벽 속 구조는 이렇게 생겼습니다.",
                },
                {
                    "id": "r1_s2", "step": "STEP 01 · 매립 비드", "is_ai": True,
                    "image": str(AI_DIR / "r1_3d_02_bead_putty.png"),
                    "caption_lines": ["석고 1차 위에 매립 비드 고정", "메쉬테이프와 퍼티로 평탄화"],
                    "highlight": "매립 비드",
                    "voice": "석고보드 1차 마감 위에 매립 알루미늄 비드를 고정하고, 메쉬테이프와 퍼티로 날개를 벽 속에 숨깁니다.",
                },
                {
                    "id": "r1_s3", "step": "STEP 02 · 히든 LED", "is_ai": True,
                    "image": str(AI_DIR / "r1_3d_03_led_floor.png"),
                    "caption_lines": ["숨은 홈에 3000K 간접 LED", "마루를 아래로 밀어 넣어 밀착"],
                    "highlight": "3000K 간접 LED",
                    "voice": "숨은 홈에 따뜻한 3000K 간접 조명과 디퓨저를 결합하고, 마루를 벽 아래로 밀어 넣어 밀착 마감합니다.",
                },
                {
                    "id": "r1_s4", "step": "실물 완공 · 부산 35평", "is_ai": False,
                    "image": str(samhan / "after-01.webp"),
                    "caption_lines": ["몰딩과 걸레받이가 사라지니", "거실이 한 뼘 더 넓어집니다"],
                    "highlight": "한 뼘 더 넓어집니다",
                    "voice": "튀어나온 몰딩과 걸레받이가 사라지니, 실제 완공 거실이 훨씬 넓고 단정해 보입니다.",
                },
                {
                    "id": "r1_s5", "step": "실물 디테일", "is_ai": False,
                    "image": str(samhan / "after-03.webp"),
                    "caption_lines": ["간접조명과 무몰딩 벽면의 조화", "하이엔드 미니멀 마감의 핵심"],
                    "highlight": "무몰딩 벽면",
                    "voice": "천장 라인조명과 무몰딩 벽면이 이어질 때 진짜 하이엔드 미니멀 공간이 완성됩니다.",
                },
                {
                    "id": "r1_s6", "step": "저장 필수", "is_ai": False,
                    "image": str(samhan / "after-02.webp"),
                    "caption_lines": ["리모델링 준비 중이라면", "이 3D 시공 단면 꼭 저장하세요"],
                    "highlight": "꼭 저장하세요",
                    "voice": "우리 집 리모델링 준비 중이라면 이 3D 시공 단면 꼭 저장해 두세요.",
                },
            ],
            "caption": (
                "부산 하이엔드 무몰딩·마이너스 걸레받이 벽 속 3D 단면부터 실제 완공 거실까지 한눈에 공개합니다 ✨\n\n"
                "겉에서는 깔끔한 직선 하나지만, 벽 속에서는 1차 석고보드 → 매립 알루미늄 비드 → 메쉬테이프·퍼티 평탄화 → 3000K 간접 LED → 마루 하부 삽입까지 정석 공정이 차곡차곡 들어갑니다.\n\n"
                "📐 우리 집 평형 1분 셀프 견적 & 시공 사례\n"
                "👉 프로필 링크 (woojin-total-housing.pages.dev)\n"
                "📞 부산·경남·울산 무료 실측 상담: 051-311-0141\n"
                "📍 부산 사상구 강변대로 570, D동 7호 (1층 건자재 도소매 · 2층 쇼룸)\n\n"
                "#무몰딩인테리어 #마이너스걸레받이 #부산인테리어 #우진토탈하우징 #3D시공단면"
            ),
        },
        {
            "dir_name": "02_highend_jollycut_bathroom",
            "file_name": "woojin_ig_reel_02_highend_jollycut_bathroom.mp4",
            "slug": "ig-highend-jollycut-bathroom-20261229",
            "kicker": "하이엔드 시공법",
            "scenes": [
                {
                    "id": "r2_s1", "step": "호텔 욕실의 비밀", "is_ai": False,
                    "image": str(pastella / "after-01.webp"),
                    "caption_lines": ["호텔 욕실이 비싸 보이는 이유", "타일 모서리 45도 졸리컷"],
                    "highlight": "45도 졸리컷",
                    "voice": "호텔 욕실이 유독 고급스러워 보이는 진짜 이유, 타일 모서리 45도 졸리컷 시공에 있습니다.",
                },
                {
                    "id": "r2_s2", "step": "공법 01 · 45도 면치기", "is_ai": True,
                    "image": str(AI_DIR / "r2_3d_01_jollycut.png"),
                    "caption_lines": ["플라스틱 코너비드 없이", "600각 포세린을 45도로 정밀 가공"],
                    "highlight": "600각 포세린",
                    "voice": "플라스틱 코너비드를 끼우지 않고, 두꺼운 600각 포세린 타일 뒷면을 45도로 정밀하게 갈아내 맞댑니다.",
                },
                {
                    "id": "r2_s3", "step": "공법 02 · 방수·조적 구배", "is_ai": True,
                    "image": str(AI_DIR / "r2_3d_02_waterproof_tub.png"),
                    "caption_lines": ["조적욕조 2차 도막방수와 배수 구배", "눈에 안 보이는 기초가 핵심"],
                    "highlight": "2차 도막방수",
                    "voice": "조적욕조는 2차 도막방수와 물이 고이지 않는 배수 구배를 먼저 탄탄하게 잡은 뒤 타일을 밀착 시공합니다.",
                },
                {
                    "id": "r2_s4", "step": "실물 마감 · 에폭시 줄눈", "is_ai": False,
                    "image": str(pastella / "after-02.webp"),
                    "caption_lines": ["오염·변색 강한 에폭시 줄눈으로", "모서리 이음새까지 빈틈없이"],
                    "highlight": "에폭시 줄눈",
                    "voice": "모서리 이음새는 물때와 변색에 강한 에폭시 줄눈으로 빈틈없이 채워 오래도록 깔끔하게 유지됩니다.",
                },
                {
                    "id": "r2_s5", "step": "실물 완성 · 매립 수전", "is_ai": False,
                    "image": str(pastella / "after-03.webp"),
                    "caption_lines": ["벽체 매립 수전과 간접조명까지", "매일 머무는 5성급 호텔 욕실"],
                    "highlight": "벽체 매립 수전",
                    "voice": "벽체 매립 블랙 수전과 은은한 간접조명까지 더해지면 매일 머무는 5성급 호텔 욕실이 완성됩니다.",
                },
                {
                    "id": "r2_s6", "step": "저장 필수", "is_ai": False,
                    "image": str(pastella / "after-04.webp"),
                    "caption_lines": ["욕실 리모델링 전 필수 체크", "정석 시공법 지금 저장해 두세요"],
                    "highlight": "지금 저장해 두세요",
                    "voice": "욕실 리모델링 준비 중이라면 45도 졸리컷 정석 시공법 지금 저장해 두세요.",
                },
            ],
            "caption": (
                "부산 600각 포세린 45도 졸리컷 & 조적욕조 하이엔드 욕실 정석 시공법 4단계 공개 🛁\n\n"
                "코너비드 없는 45도 정밀 면치기 → 2차 도막방수·배수 구배 → 에폭시 줄눈 밀착 마감 → 벽체 매립 수전·간접조명까지! 눈에 보이지 않는 기초 공정부터 디테일하게 시공합니다.\n\n"
                "📐 욕실 리모델링 1분 셀프 견적 확인\n"
                "👉 프로필 링크 (woojin-total-housing.pages.dev)\n"
                "📞 부산·경남·울산 무료 실측: 051-311-0141\n"
                "📍 부산 사상구 강변대로 570, D동 7호 (1층 건자재 도소매 · 2층 쇼룸)\n\n"
                "#욕실리모델링 #졸리컷 #600각포세린 #조적욕조 #부산욕실인테리어"
            ),
        },
    ]

    results = [build_single_reel(r) for r in reels]
    (OUT_ROOT / "reels_manifest.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n[ALL 2 REELS COMPLETE] manifest saved:", OUT_ROOT / "reels_manifest.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
