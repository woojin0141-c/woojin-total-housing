r"""
우진토탈하우징 3D 하이브리드 Volka 마스터링 — 「무몰딩 천장 매립 라인 LED(PA-38) + 거실 원테이크 줌아웃」
=============================================================================================================
- 영상 소스: Gemini Omni 1.2 Flash 1080p 9:16 2-Stage (8s PA-38 3D 조립·점등 + 8s 실제 부산 35평 거실 원테이크 줌아웃)
- 보이스: Gemini TTS `Charon` (건축가 남성 · 럭셔리 절제 톤 · 1.12× 빠르고 경쾌한 호흡)
- 브랜드 오버레이: 2026-12-28 확정 신규 화이트 로고(+50% 확대, 110px) + 방송용 외곽선 자막 (YT/IG 공통 세이프존)
- 안전 규칙(Rule #1) 100% 준수:
  * 오늘(12/29) 롱폼 발행일(0J0ZCv_zkAk) 및 인스타 일일 2편 상한 준수 → 내일(12/30) 유튜브 15:23 KST / 인스타 18:41 KST 안전 예약 등록
  * containsSyntheticMedia=True / is_ai_generated=True 투명 고지, 무레터박스·무음 차단 게이트 통과
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
OUT_DIR = Path(r"D:\숏츠\_volka_pa38_20261229")
WORK_DIR = OUT_DIR / "_work"
LOGO_WHITE = HERE / "brand_assets" / "logo_white_transparent.png"
DRIVE_OUT = Path(r"G:\내 드라이브\woojinhome\_shorts_handoff\volka_pa38_20261229")

if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from build_longform_v4_ae import SR, _read_wav_mono_48k, _write_stereo_wav, load_all_env, synth_4act_documentary_bgm
from gemini_tts import synth_gemini_tts_voices
from media_utils import get_ffmpeg_exe, run_ffmpeg
from sns_safety_guard import (
    KST,
    enforce_hashtag_hygiene,
    inspect_video_media_safety,
    normalize_woojin_text,
    run_youtube_quality_gate,
)

W, H, FPS = 1080, 1920, 30


def _font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    fdir = HERE / "brand_assets" / "fonts"
    for p in (
        fdir / ("GmarketSansTTFBold.ttf" if bold else "GmarketSansTTFMedium.ttf"),
        Path(r"C:\Windows\Fonts\malgunbd.ttf" if bold else r"C:\Windows\Fonts\malgun.ttf"),
    ):
        if p.exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


def _make_base_chrome_png(out_png: Path) -> Path:
    """Persistent top-left minimal kicker + top-right NEW +50% white logo (110px)."""
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(canvas)
    for y in range(0, 240):
        dr.line([(0, y), (W, y)], fill=(10, 12, 16, int(105 * (1.0 - y / 240.0))))

    # Top-left minimal editorial badge
    kicker = "3D 시공 단면 · PA-38"
    f_k = _font(27, True)
    kb = dr.textbbox((0, 0), kicker, font=f_k)
    dr.rectangle((54, 96, 54 + (kb[2] - kb[0]) + 40, 146), fill=(240, 85, 60, 235))
    dr.text((74, 108), kicker, fill=(255, 255, 255, 255), font=f_k)

    # Top-right NEW 2026-12-28 white logo (+50% larger: height 110px)
    if LOGO_WHITE.exists():
        lg = Image.open(LOGO_WHITE).convert("RGBA")
        lh = 110
        lw = int(round(lh * (lg.width / max(1, lg.height))))
        lg_r = lg.resize((lw, lh), Image.Resampling.LANCZOS)
        sh = Image.new("RGBA", (lw + 12, lh + 12), (0, 0, 0, 0))
        sh.paste(Image.new("RGBA", (lw, lh), (0, 0, 0, 165)), (6, 8), lg_r.split()[3])
        sh = sh.filter(ImageFilter.GaussianBlur(4))
        lx, ly = W - 54 - lw, 84
        canvas.alpha_composite(sh, (lx - 6, ly - 6))
        canvas.alpha_composite(lg_r, (lx, ly))

    canvas.save(out_png, "PNG")
    return out_png


def _make_caption_png(out_png: Path, lines: list[str], highlight: str = "", show_ai_tag: bool = False) -> Path:
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(canvas)
    for y in range(1220, 1560):
        dist = abs(y - 1390) / 170.0
        dr.line([(0, y), (W, y)], fill=(10, 12, 16, int(115 * max(0.0, 1.0 - dist * dist))))

    f_cap = _font(54, True)
    y_cur = 1320 if len(lines) >= 2 else 1355
    for line in lines:
        lb = dr.textbbox((0, 0), line, font=f_cap)
        x0 = (W - (lb[2] - lb[0])) // 2
        if highlight and highlight in line:
            p0, p1 = line.split(highlight, 1)
            cx = x0
            for seg, col in ((p0, (255, 255, 255, 255)), (highlight, (255, 198, 52, 255)), (p1, (255, 255, 255, 255))):
                if not seg:
                    continue
                dr.text((cx, y_cur), seg, font=f_cap, fill=col, stroke_width=8, stroke_fill=(15, 18, 24, 255))
                cx += dr.textbbox((0, 0), seg, font=f_cap)[2] - dr.textbbox((0, 0), seg, font=f_cap)[0]
        else:
            dr.text((x0, y_cur), line, font=f_cap, fill=(255, 255, 255, 255), stroke_width=8, stroke_fill=(15, 18, 24, 255))
        y_cur += 72

    if show_ai_tag:
        f_ai = _font(22, False)
        txt = "*AI 3D 단면 연출"
        ab = dr.textbbox((0, 0), txt, font=f_ai)
        dr.text((W - 54 - (ab[2] - ab[0]), 1515), txt, font=f_ai, fill=(235, 235, 235, 210), stroke_width=3, stroke_fill=(15, 18, 24, 220))

    canvas.save(out_png, "PNG")
    return out_png


def _probe_dur(p: Path) -> float:
    r = subprocess.run([get_ffmpeg_exe(), "-hide_banner", "-i", str(p)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    import re
    m = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", r.stderr)
    return (int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))) if m else 0.0


def main() -> int:
    clip1 = WORK_DIR / "clip1_pa38_assembly.mp4"
    clip2 = WORK_DIR / "clip2_one_take_zoomout.mp4"
    assert clip1.exists() and clip2.exists(), "Both Omni clips must exist!"

    # 1) Normalize & concat both 1080p 9:16 Omni clips (30fps bt709) + extract native Omni ASMR audio
    c1_norm = WORK_DIR / "c1_norm.mp4"
    c2_norm = WORK_DIR / "c2_norm.mp4"
    for src, dst in ((clip1, c1_norm), (clip2, c2_norm)):
        run_ffmpeg([
            "-y", "-i", str(src),
            "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},setsar=1,format=yuv420p",
            "-c:v", "libx264", "-preset", "fast", "-crf", "16",
            "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-c:a", "aac", "-b:a", "192k", "-ar", str(SR), "-ac", "2",
            str(dst),
        ], desc=f"norm_{dst.stem}")

    concat_txt = WORK_DIR / "concat_omni.txt"
    concat_txt.write_text(f"file '{c1_norm}'\nfile '{c2_norm}'\n", encoding="utf-8")
    raw_joined = WORK_DIR / "omni_joined_16s.mp4"
    run_ffmpeg(["-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(raw_joined)], desc="concat_omni")
    total_dur = _probe_dur(raw_joined)
    print(f"[1/4] Omni 2-stage joined duration: {total_dur:.2f}s")

    # Extract native Omni ASMR/ambient audio track
    omni_wav = WORK_DIR / "omni_native_asmr.wav"
    run_ffmpeg(["-y", "-i", str(raw_joined), "-vn", "-ac", "1", "-ar", str(SR), str(omni_wav)], desc="extract_omni_audio")
    omni_arr = _read_wav_mono_48k(omni_wav)

    # 2) Synthesize Gemini TTS Charon (럭셔리 절제 건축가 남성, 1.12x 빠르고 경쾌한 호흡)
    steps = [
        {
            "id": "v1",
            "lines": ["몰딩 없이 천장에 빛만 남기는", "매립 라인 LED, PA-38 단면입니다"],
            "hl": "PA-38 단면",
            "ai_tag": True,
            "voice": "몰딩 없이 천장에 빛만 남기는 매립 라인 조명, 피에이 삼십팔 시공 단면입니다.",
        },
        {
            "id": "v2",
            "lines": ["메쉬테이프와 퍼티로 프레임을 숨기고", "3000K 간접 조명을 점등하면,"],
            "hl": "3000K 간접 조명",
            "ai_tag": True,
            "voice": "메쉬테이프와 퍼티로 프레임을 완전히 숨기고, 유백 디퓨저를 결합해 점등하면,",
        },
        {
            "id": "v3",
            "lines": ["선 하나 없이 완성되는", "하이엔드 무몰딩 거실입니다"],
            "hl": "하이엔드 무몰딩",
            "ai_tag": False,
            "voice": "선 하나 없이 군더더기 없는 하이엔드 무몰딩 거실이 완성됩니다.",
        },
    ]

    tts_dir = WORK_DIR / "tts_charon"
    tts_dir.mkdir(parents=True, exist_ok=True)
    load_all_env()
    tts_map = synth_gemini_tts_voices(
        [{"id": s["id"], "voice": s["voice"]} for s in steps],
        tts_dir,
        fmt="formatB_3d_hybrid",
        voice_name="Charon",
        lead_pad_sec=0.04,
        tail_pad_sec=0.0,
        speed_factor=1.12,
    )

    # Place 3 voice segments cleanly across total_dur (~16s) without clipping or overlapping
    n_tot = int(round(total_dur * SR))
    voice_buf = np.zeros(n_tot, dtype=np.float32)
    speech_mask = np.zeros(n_tot, dtype=np.float32)
    seg_arrays = []
    for s in steps:
        val = tts_map[s["id"]]
        wp = Path(val[0] if isinstance(val, (tuple, list)) else val)
        arr = _read_wav_mono_48k(wp)
        seg_arrays.append((s, arr, len(arr) / SR))

    sum_voice = sum(d for _, _, d in seg_arrays)
    # If total voice slightly exceeds total_dur - 0.6s, gently tighten tempo slightly so zero cutoff!
    if sum_voice > total_dur - 0.7:
        ratio = min(1.22, (sum_voice + 0.7) / max(1.0, total_dur - 0.5))
        new_segs = []
        for s, _, _ in seg_arrays:
            val = tts_map[s["id"]]
            wp = Path(val[0] if isinstance(val, (tuple, list)) else val)
            sp = wp.with_name(wp.stem + "_fit.wav")
            run_ffmpeg(["-y", "-i", str(wp), "-af", f"atempo={ratio:.3f},aresample=48000", "-ac", "1", "-ar", str(SR), str(sp)], desc=f"fit_{s['id']}")
            a2 = _read_wav_mono_48k(sp)
            new_segs.append((s, a2, len(a2) / SR))
        seg_arrays = new_segs

    timings: list[tuple[dict[str, Any], float, float]] = []
    cur = 0.25
    gap = max(0.18, (total_dur - 0.55 - sum(d for _, _, d in seg_arrays)) / max(1, len(seg_arrays) - 1))
    for idx, (s, arr, dur) in enumerate(seg_arrays):
        t0 = cur
        t1 = min(total_dur - 0.05, t0 + dur)
        i0 = int(round(t0 * SR))
        i1 = min(n_tot, i0 + len(arr))
        if i1 > i0:
            voice_buf[i0:i1] += arr[:i1 - i0]
            speech_mask[max(0, i0 - int(0.1 * SR)):min(n_tot, i1 + int(0.12 * SR))] = 1.0
        timings.append((s, t0, t1 + 0.25 if idx < len(seg_arrays) - 1 else total_dur))
        cur = t1 + gap

    # Mix Charon 1.12x + native Omni ASMR + luxury editorial BGM bed
    omni_pad = omni_arr[:n_tot]
    if len(omni_pad) < n_tot:
        omni_pad = np.pad(omni_pad, (0, n_tot - len(omni_pad)))
    pk_o = max(1e-5, float(np.max(np.abs(omni_pad))))
    omni_pad = omni_pad * (0.45 / pk_o)

    bgm_L, bgm_R = synth_4act_documentary_bgm(
        total_dur + 0.2,
        [0.0, total_dur * 0.2, total_dur * 0.48, total_dur * 0.72, total_dur * 0.88],
    )
    bgm_L = np.asarray(bgm_L, dtype=np.float32)[:n_tot]
    bgm_R = np.asarray(bgm_R, dtype=np.float32)[:n_tot]
    pk_b = max(1e-5, float(np.max(np.abs(bgm_L))), float(np.max(np.abs(bgm_R))))
    bgm_L, bgm_R = bgm_L * (0.80 / pk_b), bgm_R * (0.80 / pk_b)

    win = int(0.25 * SR)
    sm = np.convolve(speech_mask, np.ones(win, dtype=np.float32) / win, mode="same")
    duck = (0.72 - (0.72 - 0.30) * np.clip(sm, 0.0, 1.0)) * 0.44
    mix_L = np.clip(voice_buf * 1.05 + omni_pad * 0.32 + bgm_L * duck, -0.96, 0.96)
    mix_R = np.clip(voice_buf * 1.05 + omni_pad * 0.32 + bgm_R * duck, -0.96, 0.96)
    master_wav = WORK_DIR / "master_volka_pa38.wav"
    _write_stereo_wav(master_wav, mix_L, mix_R)

    # 3) Composite persistent brand chrome + timed outline captions over 1080p Omni master
    chrome_png = _make_base_chrome_png(WORK_DIR / "chrome.png")
    cap_pngs = []
    for s, t0, t1 in timings:
        cp = _make_caption_png(WORK_DIR / f"cap_{s['id']}.png", s["lines"], s["hl"], s["ai_tag"])
        cap_pngs.append((cp, t0, t1))

    final_mp4 = OUT_DIR / "woojin_volka_pa38_line_led_3d_hybrid.mp4"
    cmd = ["-y", "-i", str(raw_joined), "-i", str(chrome_png)]
    for cp, _, _ in cap_pngs:
        cmd += ["-i", str(cp)]
    cmd += ["-i", str(master_wav)]

    fc_parts = ["[0:v][1:v]overlay=0:0:format=auto[v0]"]
    prev = "v0"
    for i, (_, t0, t1) in enumerate(cap_pngs):
        in_idx = i + 2
        nxt = f"v{i+1}"
        fc_parts.append(f"[{prev}][{in_idx}:v]overlay=0:0:format=auto:enable='between(t,{t0:.2f},{t1:.2f})'[{nxt}]")
        prev = nxt
    fc_parts.append(f"[{prev}]format=yuv420p[vout]")
    audio_idx = 2 + len(cap_pngs)

    cmd += [
        "-filter_complex", ";".join(fc_parts),
        "-map", "[vout]", "-map", f"{audio_idx}:a:0",
        "-c:v", "libx264", "-preset", "medium", "-crf", "17",
        "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-c:a", "aac", "-b:a", "192k", "-ar", str(SR),
        "-movflags", "+faststart", "-shortest",
        str(final_mp4),
    ]
    run_ffmpeg(cmd, desc="master_volka_pa38")

    # 4) Media safety gate (BOTH YouTube & Instagram) + 6-frame visual QA strip
    yt_audit = inspect_video_media_safety(final_mp4, platform="youtube")
    ig_audit = inspect_video_media_safety(final_mp4, platform="instagram")
    print(f"[MEDIA GATE PASS] dur={ig_audit['duration_sec']:.2f}s | mean_db={ig_audit['mean_db']} | letterbox={ig_audit['letterbox']}")

    # Extract 6 evenly spaced frames for visual QA strip
    qa_frames = []
    for k, ts in enumerate((0.8, 3.5, 6.8, 9.2, 12.2, total_dur - 0.6)):
        fp = WORK_DIR / f"qa_{k}.jpg"
        subprocess.run([get_ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{max(0.1, ts):.2f}", "-i", str(final_mp4), "-vframes", "1", str(fp)], check=True)
        qa_frames.append(Image.open(fp).convert("RGB").resize((360, 640), Image.Resampling.LANCZOS))
    sheet = Image.new("RGB", (360 * 3, 640 * 2), (20, 20, 20))
    for i, im in enumerate(qa_frames):
        r, c = divmod(i, 3)
        sheet.paste(im, (c * 360, r * 640))
    qa_path = OUT_DIR / "qa_volka_pa38_sheet.jpg"
    sheet.save(qa_path, quality=88)

    # Save YouTube Shorts upload_info.txt & Instagram caption.txt (Rule #1 compliant, distinct hashtags <=5)
    yt_title = "천장 몰딩 없이 빛만 남긴다? 매립 라인 LED(PA-38) 3D 시공 단면 → 35평 거실 원테이크 #shorts"
    yt_desc_raw = (
        "부산 35평 하이엔드 무몰딩 천장 매립 라인 LED(PA-38) 3D 시공 단면부터 실제 완공 거실 원테이크까지!\n"
        "메쉬테이프·퍼티로 알루미늄 프레임을 천장 속에 완전히 숨기고 3000K 간접 조명을 점등하는 정석 공법을 확인하세요.\n\n"
        "#shorts #라인조명 #무몰딩천장 #부산인테리어 #우진토탈하우징"
    )
    yt_clean, yt_tags = enforce_hashtag_hygiene(yt_desc_raw, platform="youtube", max_tags=5, require_shorts_tag=True)
    qg_yt = run_youtube_quality_gate(yt_title, yt_clean, slug="volka-pa38-line-led-3d-hybrid", is_longform=False)
    (OUT_DIR / "upload_info_youtube.txt").write_text(
        f"[제목]\n{qg_yt['title']}\n\n[설명란]\n{qg_yt['description']}\n\n[해시태그]\n{' '.join(yt_tags)}\n",
        encoding="utf-8",
    )

    ig_cap_raw = (
        "천장 몰딩 없이 빛만 남기는 PA-38 매립 라인 LED 3D 시공 단면 → 부산 35평 무몰딩 거실 원테이크 줌아웃 ✨\n\n"
        "천장 석고보드 속 매립 프레임부터 메쉬테이프·퍼티 평탄화, 유백 디퓨저 점등까지 하이엔드 라인조명의 핵심 구조를 16초에 담았습니다.\n\n"
        "📐 1분 셀프 견적 & 하이엔드 시공 사례\n"
        "👉 프로필 링크 (woojin-total-housing.pages.dev)\n"
        "📞 부산·경남·울산 무료 실측: 051-311-0141\n"
        "📍 부산 사상구 강변대로 570, D동 7호 (1층 건자재 도소매 · 2층 쇼룸)\n\n"
        "#라인조명 #PA38 #무몰딩인테리어 #부산하이엔드인테리어 #거실조명"
    )
    ig_clean, typos_ig, leg_ig = normalize_woojin_text(ig_cap_raw, strip_legacy_lines=True)
    assert not typos_ig and not leg_ig
    ig_clean, ig_tags = enforce_hashtag_hygiene(ig_clean, platform="instagram", max_tags=5, require_shorts_tag=False)
    (OUT_DIR / "caption_instagram.txt").write_text(ig_clean, encoding="utf-8")

    # Enqueue into BOTH yt_upload_queue.json & ig_publish_queue.json respecting Rule #1:
    # - Today 2026-12-29 is Longform publish day (0J0ZCv_zkAk) & IG already has 2 reels (17:47, 22:07)
    # - Schedule tomorrow 2026-12-30: YT upload 08:17 -> publish 15:23 KST; IG publish 18:41 KST (+3h 18m cross-gap!)
    import datetime as dt
    now_iso = dt.datetime.now(KST).isoformat()
    rep_dir = Path(r"D:\숏츠\_daily_reports")

    yt_q_path = rep_dir / "yt_upload_queue.json"
    yt_items = json.loads(yt_q_path.read_text(encoding="utf-8-sig")) if yt_q_path.exists() else []
    yt_id = "ytq_20261230_volka_pa38_3d_hybrid"
    if not any(isinstance(x, dict) and x.get("id") == yt_id for x in yt_items):
        yt_items.append({
            "id": yt_id,
            "slug": "volka-pa38-line-led-3d-hybrid",
            "format": "formatB_3d_hybrid",
            "title": qg_yt["title"],
            "video": str(final_mp4),
            "meta": str(OUT_DIR / "upload_info_youtube.txt"),
            "slot_index": 0,
            "contains_synthetic_media": True,
            "scheduled_upload_kst": "2026-12-30T08:17:00+09:00",
            "scheduled_upload_utc": "2026-12-29T23:17:00Z",
            "publish_at_kst": "2026-12-30 15:23 KST",
            "publish_at_utc": "2026-12-30T06:23:00Z",
            "status": "pending",
            "created_at": now_iso,
            "note": "Rule #1 12/29 롱폼 발행일 보호 -> 12/30 08:17 API 비공개 업로드, 15:23 KST 공개 예약",
        })
        yt_q_path.write_text(json.dumps(yt_items, ensure_ascii=False, indent=2), encoding="utf-8")

    ig_q_path = rep_dir / "ig_publish_queue.json"
    ig_items = json.loads(ig_q_path.read_text(encoding="utf-8-sig")) if ig_q_path.exists() else []
    ig_id = "igq_20261230_volka_pa38_3d_hybrid"
    if not any(isinstance(x, dict) and x.get("id") == ig_id for x in ig_items):
        ig_items.append({
            "id": ig_id,
            "slug": "volka-pa38-line-led-3d-hybrid",
            "format": "formatB_3d_hybrid",
            "video": str(final_mp4),
            "video_file": str(final_mp4),
            "video_url": "",
            "caption": ig_clean,
            "caption_file": str(OUT_DIR / "caption_instagram.txt"),
            "hashtags": ig_tags,
            "is_ai_generated": True,
            "scheduled_ig_kst": "2026-12-30T18:41:00+09:00",
            "scheduled_ig_utc": "2026-12-30T09:41:00Z",
            "status": "queued",
            "created_at": now_iso,
            "note": "Rule #1 12/29 일일 2편 상한 + 12/30 유튜브(15:23) 대비 +3h18m 교차 시차 준수",
        })
        ig_q_path.write_text(json.dumps(ig_items, ensure_ascii=False, indent=2), encoding="utf-8")

    # Sync to Google Drive
    try:
        DRIVE_OUT.mkdir(parents=True, exist_ok=True)
        for fn in (final_mp4.name, "qa_volka_pa38_sheet.jpg", "upload_info_youtube.txt", "caption_instagram.txt"):
            shutil.copy2(OUT_DIR / fn, DRIVE_OUT / fn)
        drv_rep = Path(r"G:\내 드라이브\woojinhome\_shorts_handoff\_daily_reports")
        if drv_rep.exists():
            shutil.copy2(yt_q_path, drv_rep / yt_q_path.name)
            shutil.copy2(ig_q_path, drv_rep / ig_q_path.name)
    except Exception as e:
        print("[Drive sync warn]", e)

    print(f"\n[VOLKA PA-38 COMPLETE] {final_mp4} | qa={qa_path}")
    print("  YT QUEUED: 2026-12-30 08:17 upload -> 15:23 KST publish (private pre-check)")
    print("  IG QUEUED: 2026-12-30 18:41 KST publish (+3h 18m cross-platform offset)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
