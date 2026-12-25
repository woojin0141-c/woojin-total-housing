r"""
우진토탈하우징 블로그 스토리텔링 숏츠 1편 — "필름에만 600만 원 썼는데, 문 하나 열었더니 10년 전 우리 집?!"
========================================================================================================
- 벤치마킹 구조: 히로움 집(hellojvv) 5단계 공감·반전 스토리텔링 공식
- 비주얼 구성:
  * 우리 부산 실제 현장 사진 3장 (명지 더샵퍼스트월드 2단지 보닥필름 주방·키큰장 + 사상 럭키주례 화이트 방문/중문)
  * 나노바나나 스튜디오 반전/하자 비교 컷 4장 (겉 아이보리·속 체리 수납장 / 문짝만 화이트·문틀 체리 -> 완벽 화이트 픽셀 고정 변신 / 내창 vs 외창 샷시 / 퍼티·샌딩 불량 들뜸)
- 무흔들림(Zero-Jitter) 보장:
  * 4단계 스튜디오 사진 보정 + 정지 초선명 화질 + 0.30s 실키 디졸브 + 3번 컷 픽셀 고정 매직 변신 + `-bf 0 -crf 15`
  * 거대한 하단 박스 0% · 깔끔한 1번 스타일 손글씨/볼드 자막 + 우상단 공식 3캐릭터 로고
- 더빙: 로컬 GPU Qwen3-TTS 원패스 화자 고정 (기본: C-1안 대표님 실제 목소리 `ceo_main`, ₩0) + 브이로그 BGM + 반전 스냅 SFX
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
sys.path.insert(0, str(HERE))

from build_ai_before_after_short import paste_official_logo_badge, retouch_studio_photo
from build_ulsan_extra_styles import mux_final, synth_qwen_single_pass_voices, synth_soft_click
from daily_shorts_autopilot import ensure_local_voices_from_drive
from gemini_tts import synth_gemini_tts_voices
from media_utils import (
    FONT_BOLD_CANDIDATES,
    FONT_TREND_HOOK_CANDIDATES,
    FPS,
    HEIGHT,
    WIDTH,
    build_synced_voice_track,
    concat_video_clips,
    get_ffmpeg_exe,
    pick_font,
    run_ffmpeg,
    verify_zero_jitter,
)
from reels_renderer import render_reels_cover, synth_cute_vlog_bgm, synth_snap_sfx
from universal_style_builder import probe_duration
from voice_clone import QwenVoiceCloner

ART_DIR = Path(r"C:\Users\wooji\.gemini\antigravity\brain\85540198-5c61-43a0-9712-d9c4f654c633")
PROJ_DIR = REPO_ROOT / "public" / "images" / "projects"

OUT_DIR = HERE / "output" / "blog01_film600"
WORK_DIR = OUT_DIR / "_work"
DRIVE_OUT = Path(r"G:\내 드라이브\woojinhome\_shorts_handoff\blog01_film600")

SCENES: list[dict[str, Any]] = [
    {
        "id": "b01",
        "img": PROJ_DIR / "busan-gangseo-myeongji-thesharp-firstworld2-remodeling" / "after-03.webp",
        "tag": "부산 실제 현장",
        "tag_color": (24, 26, 30, 205),
        "sub_lines": ["필름에만 600만 원 써서", "새집처럼 바꿨는데..."],
        "voice": "필름에만 육백만 원 써서 새집처럼 바꿨는데요.",
        "sfx": None,
    },
    {
        "id": "b02",
        "img": ART_DIR / "blog01_c1_cabinet_twist_jpg_1798165416284.jpg",
        "tag": "충격 반전",
        "tag_color": (212, 54, 54, 228),
        "sub_lines": ["문 하나 열었더니", "10년 전 우리 집 등장?!"],
        "voice": "수납장 문 하나 열었더니, 십 년 전 우리 집이 그대로 나왔습니다.",
        "sfx": "snap",
    },
    {
        "id": "b03",
        "img": ART_DIR / "blog01_c2_door_vs_frame_comp.jpg",
        "morph_to": ART_DIR / "ep02_p02_after_door_1798111316133.jpg",
        "tag": "필수 체크 01",
        "tag_color": (24, 26, 30, 212),
        "sub_lines": ["문짝과 문틀은 별개!", "견적 범위 꼭 확인하세요"],
        "voice": "전체 필름이라고 맡겼다가, 문짝만 바뀌고 문틀은 옛날 색으로 남는 경우 정말 많아요.",
        "sfx": "click",
    },
    {
        "id": "b04",
        "img": ART_DIR / "blog01_c3_sash_inner_outer_1798165417384.jpg",
        "tag": "필수 체크 02",
        "tag_color": (24, 26, 30, 212),
        "sub_lines": ["샷시 내창만? 외창까지?", "계약서에 꼭 적으세요"],
        "voice": "샷시도 거실 내창만인지, 베란다 외창까지 포함인지 계약서에 꼭 적으셔야 합니다.",
        "sfx": "click",
    },
    {
        "id": "b05",
        "img": ART_DIR / "blog01_c4_bad_film_prep_jpg_1798165409934.jpg",
        "tag": "필수 체크 03",
        "tag_color": (212, 54, 54, 220),
        "sub_lines": ["퍼티·샌딩 안 하면", "금방 들뜨고 자국 남아요"],
        "voice": "기존 필름 위에 퍼티랑 샌딩 없이 대충 붙이면, 금방 들뜨고 자국이 다 드러나요.",
        "sfx": "click",
    },
    {
        "id": "b06",
        "img": PROJ_DIR / "busan-sasang-lucky-jurye-28py-remodeling" / "after-03.webp",
        "tag": "우진 직영 보닥필름",
        "tag_color": (30, 34, 42, 215),
        "sub_lines": ["범위만 딱 잡고 시공하면", "새집 퀄리티 완성!"],
        "voice": "문선부터 중문, 수납장까지 범위만 정확히 잡고 정품 보닥필름으로 시공하면요.",
        "sfx": "snap",
    },
    {
        "id": "b07",
        "img": PROJ_DIR / "busan-gangseo-myeongji-thesharp-firstworld2-remodeling" / "cover.webp",
        "tag": "우진토탈하우징 · 부산",
        "tag_color": (30, 34, 42, 215),
        "sub_lines": ["문 닫으면 다시 새집!", "안쪽까지 붙이실 건가요?"],
        "voice": "솔직히 문 닫으면 다시 새집이라 대만족입니다! 여러분은 수납장 안쪽까지 붙이실 건가요?",
        "sfx": None,
    },
]


def draw_clean_story_frame(img_path: Path, tag: str, tag_color: tuple[int, int, int, int], sub_lines: list[str], out_png: Path) -> None:
    im = retouch_studio_photo(img_path).convert("RGBA")
    ov = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    # Subtle bottom gradient ONLY for crisp legibility (ZERO heavy rectangle box!)
    for i in range(460):
        a = int(140 * ((i / 460.0) ** 1.75))
        d.line([(0, HEIGHT - 460 + i), (WIDTH, HEIGHT - 460 + i)], fill=(0, 0, 0, a))

    # Top-right official 3-character Woojin logo pill
    paste_official_logo_badge(ov, target_w=270, right_margin=36, top_y=68)

    # Top-left clean pill tag
    if tag:
        f_tag = ImageFont.truetype(pick_font(FONT_BOLD_CANDIDATES), 30)
        bb = d.textbbox((0, 0), tag, font=f_tag)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        d.rounded_rectangle([38, 76, 38 + tw + 36, 76 + th + 22], radius=18, fill=tag_color)
        d.text((56, 85), tag, font=f_tag, fill=(255, 255, 255, 255))

    # Floating crisp 2-line caption (Gmarket Sans Bold — zero bulky box, 2nd line warm highlight yellow!)
    f_sub = ImageFont.truetype(pick_font(FONT_TREND_HOOK_CANDIDATES), 56)
    y_cur = 1385 if len(sub_lines) >= 2 else 1435
    for idx, ln in enumerate(sub_lines[:2]):
        bb = d.textbbox((0, 0), ln, font=f_sub, stroke_width=6)
        tw = bb[2] - bb[0]
        x = (WIDTH - tw) // 2
        d.text((x + 3, y_cur + 5), ln, font=f_sub, fill=(0, 0, 0, 145), stroke_width=6, stroke_fill=(0, 0, 0, 145))
        col = (255, 224, 92, 255) if idx == 1 else (255, 255, 255, 255)
        d.text((x, y_cur), ln, font=f_sub, fill=col, stroke_width=6, stroke_fill=(14, 14, 18, 242))
        y_cur += 76

    # Minimal bottom brand signature
    f_sig = ImageFont.truetype(pick_font(FONT_BOLD_CANDIDATES), 23)
    sig = "WOOJIN INTERIOR DESIGN · 051-311-0141"
    sb = d.textbbox((0, 0), sig, font=f_sig, stroke_width=2)
    d.text(((WIDTH - (sb[2] - sb[0])) // 2, 1745), sig, font=f_sig, fill=(255, 255, 255, 195), stroke_width=2, stroke_fill=(0, 0, 0, 115))

    out_png.parent.mkdir(parents=True, exist_ok=True)
    Image.alpha_composite(im, ov).convert("RGB").save(out_png)


def render_static_or_morph_clip(
    frame_a: Path,
    out_mp4: Path,
    dur: float,
    frame_b: Path | None = None,
) -> None:
    """Zero-jitter stationary studio frame (or pixel-locked magic dissolve morph) with -bf 0 -crf 15."""
    if frame_b is not None:
        xf = 0.45
        d1 = max(1.0, dur * 0.56)
        d2 = max(0.8, dur - d1 + xf)
        fc = (
            f"[0:v]scale={WIDTH}:{HEIGHT},fps={FPS},format=yuv420p,trim=0:{d1:.3f},setpts=PTS-STARTPTS[v0];"
            f"[1:v]scale={WIDTH}:{HEIGHT},fps={FPS},format=yuv420p,trim=0:{d2:.3f},setpts=PTS-STARTPTS[v1];"
            f"[v0][v1]xfade=transition=fade:duration={xf:.2f}:offset={d1 - xf:.3f},format=yuv420p[v]"
        )
        run_ffmpeg(
            [
                "-loop", "1", "-i", str(frame_a), "-loop", "1", "-i", str(frame_b),
                "-filter_complex", fc, "-map", "[v]", "-r", str(FPS),
                "-c:v", "libx264", "-preset", "medium", "-crf", "15", "-bf", "0",
                "-x264-params", "aq-mode=2:ipratio=1.1:pbratio=1.0:deblock=-1,-1",
                "-pix_fmt", "yuv420p", "-t", f"{dur:.3f}", str(out_mp4),
            ],
            desc=f"morph_{out_mp4.name}",
        )
    else:
        run_ffmpeg(
            [
                "-loop", "1", "-t", f"{dur:.3f}", "-i", str(frame_a),
                "-vf", f"scale={WIDTH}:{HEIGHT},fps={FPS},format=yuv420p",
                "-c:v", "libx264", "-preset", "medium", "-crf", "15", "-bf", "0",
                "-x264-params", "aq-mode=2:ipratio=1.1:pbratio=1.0:deblock=-1,-1",
                "-pix_fmt", "yuv420p", "-r", str(FPS), "-t", f"{dur:.3f}", str(out_mp4),
            ],
            desc=f"still_{out_mp4.name}",
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Woojin Blog Storytelling Short EP.01 (Film 600)")
    parser.add_argument("--engine", choices=["gemini", "qwen"], default="gemini", help="Voice engine: gemini (Gemini 3.8 Flash TTS) or qwen (local GPU)")
    parser.add_argument("--voice-name", default="Kore", help="Gemini 3.8 TTS voice name (e.g., Kore, Puck, Aoede)")
    parser.add_argument("--voice-profile", default="ceo_main", help="Local Qwen3-TTS profile (ceo_main, sister_songseokri, insil_van_sig, staff_main)")
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    WORK_DIR.mkdir(parents=True, exist_ok=True)

    # 1) Single-pass voice synthesis
    if args.engine == "gemini":
        print(f"[1/4] Synthesizing Gemini 3.8 Flash TTS single-pass dubbing ({args.voice_name})...")
        vmap = synth_gemini_tts_voices(
            SCENES,
            WORK_DIR,
            fmt="insilvan_vlog",
            voice_name=args.voice_name,
            lead_pad_sec=0.05,
            tail_pad_sec=0.14,
        )
    else:
        ensure_local_voices_from_drive()
        print(f"[1/4] Synthesizing local GPU Qwen3-TTS single-pass dubbing ({args.voice_profile})...")
        cloner = QwenVoiceCloner()
        vmap, voice_audit = synth_qwen_single_pass_voices(
            cloner,
            SCENES,
            args.voice_profile,
            WORK_DIR,
            lead_pad_sec=0.05,
            tail_pad_sec=0.14,
            verify_asr=False,
        )
        print(f"  -> Voice Audit: {voice_audit}")

    # 2) Render 7 studio-retouched zero-jitter cuts (Cut 3 does pixel-locked mismatch -> clean white morph!)
    print("[2/4] Rendering 7 zero-jitter studio frames & clips...")
    snap_wav = synth_snap_sfx(WORK_DIR / "snap.wav", kind="snap")
    click_wav = synth_soft_click(WORK_DIR / "click.wav")

    clips: list[Path] = []
    audio_segs: list[tuple[Path, float, float]] = []
    sfx_events: list[tuple[Path, float, float]] = []
    frame_pngs: list[Path] = []
    cursor = 0.0

    for sc in SCENES:
        wav_p, vdur = vmap[sc["id"]]
        cdur = round(max(2.0, vdur + 0.04), 3)
        st = round(cursor, 3)
        audio_segs.append((wav_p, st, cdur))
        if sc["sfx"] == "snap":
            sfx_events.append((snap_wav, st, 0.28))
        elif sc["sfx"] == "click":
            sfx_events.append((click_wav, st, 0.22))

        f_a = WORK_DIR / f"{sc['id']}_a.png"
        draw_clean_story_frame(sc["img"], sc["tag"], sc["tag_color"], sc["sub_lines"], f_a)
        frame_pngs.append(f_a)

        f_b: Path | None = None
        if sc.get("morph_to"):
            f_b = WORK_DIR / f"{sc['id']}_b.png"
            draw_clean_story_frame(sc["morph_to"], "정상 시공 완료", (36, 130, 88, 225), ["문짝+문틀 함께 시공해야", "완벽한 새집 됩니다!"], f_b)

        c_mp4 = WORK_DIR / f"{sc['id']}.mp4"
        render_static_or_morph_clip(f_a, c_mp4, cdur, frame_b=f_b)
        clips.append(c_mp4)
        cursor = round(cursor + cdur, 3)

    # 3) Concat + Mix voice + SFX + cozy vlog BGM
    print("[3/4] Mixing voiceover + SFX + vlog BGM...")
    concat_mp4 = WORK_DIR / "concat.mp4"
    concat_video_clips(clips, concat_mp4, WORK_DIR)
    total_dur = round(probe_duration(concat_mp4), 3)

    vo_wav = WORK_DIR / "voice_track.wav"
    build_synced_voice_track(audio_segs, total_dur, vo_wav, sfx_events=sfx_events)
    bgm_wav = synth_cute_vlog_bgm(WORK_DIR / "bgm.wav", total_dur + 1.5)

    final_mp4 = OUT_DIR / "blog01_필름600만원_문열면10년전우리집.mp4"
    mux_final(concat_mp4, vo_wav, bgm_wav, final_mp4, total_dur, bgm_vol=0.18)

    # Cover + 4x2 Preview Sheet
    cover_png = OUT_DIR / "cover.png"
    render_reels_cover(ART_DIR / "blog01_c1_cabinet_twist_jpg_1798165416284.jpg", cover_png, "필름 600만 원 썼는데", "문 열면 10년 전 우리 집?!")

    sheet = Image.new("RGB", (360 * 4, 640 * 2), (18, 20, 26))
    thumbs = frame_pngs[:7] + [WORK_DIR / "b03_b.png"]
    for idx, tp in enumerate(thumbs[:8]):
        im_t = Image.open(tp).resize((360, 640), Image.Resampling.LANCZOS)
        sheet.paste(im_t, ((idx % 4) * 360, (idx // 4) * 640))
    preview_jpg = OUT_DIR / "blog01_preview_sheet.jpg"
    sheet.save(preview_jpg, quality=92)

    # 4) Automated Zero-Jitter check + Meta files + Drive backup
    jitter = verify_zero_jitter(final_mp4)
    print(f"[4/4] Zero-Jitter Audit: {jitter}")

    yt_meta = OUT_DIR / "blog01_youtube_meta.txt"
    yt_meta.write_text(
        "[유튜브 쇼츠 제목]\n"
        "필름에만 600만 원 썼는데, 문 열면 10년 전 우리 집?! 😱 인테리어 필름 필수 체크 3가지 #인테리어필름 #shorts\n\n"
        "[유튜브 쇼츠 설명란]\n"
        "\"그냥 전체 필름 다 해주세요\"라고 맡겼다가 후회하는 포인트 3가지!\n"
        "현대L&C 보닥필름 경남 총판 우진토탈하우징이 알려드리는 필름 견적 전 필수 체크리스트입니다.\n\n"
        "✔️ 필름 시공 계약 전 꼭 확인할 3곳\n"
        "1. 문짝 vs 문틀(문선) — 문짝만 포함되고 문틀이 빠지면 색이 따로 놉니다\n"
        "2. 샷시 내창 vs 외창 — 거실 안쪽 창만인지, 베란다 외창까지인지 범위 명시 필수\n"
        "3. 기존 필름 제거 & 퍼티·샌딩 — 바탕 정리 없이 덧붙이면 들뜸·기포 발생\n\n"
        "📌 우진인테리어디자인 · 우진토탈하우징 (현대L&C 보닥필름 경남 총판)\n"
        "• 부산 사상구 강변대로 570, D동 7호 (1F 건자재 도소매 · 2F 쇼룸)\n"
        "• 무료 방문 실측 & 상담: 051-311-0141\n"
        "• 포트폴리오: https://woojin-total-housing.pages.dev/\n\n"
        "#shorts #인테리어필름 #보닥필름 #필름시공 #아파트리모델링 #인테리어꿀팁 #부산인테리어 #우진토탈하우징 #인실반\n\n"
        "[유튜브 태그]\n"
        "인테리어필름, 보닥필름, 필름시공, 필름견적, 샷시필름, 방문필름, 아파트리모델링, 인테리어꿀팁, 부산인테리어, 우진토탈하우징, 우진인테리어디자인, 인실반\n\n"
        "[게시 직후 고정 댓글]\n"
        "솔직히 수납장 안쪽까지 필름 다 붙이실 건가요, 아니면 문 닫으면 안 보이니 겉면만 하실 건가요? 댓글로 의견 남겨주세요! 💬\n"
        "📌 보닥필름 견적·색상 샘플 상담은 댓글에 '궁금해요' 또는 051-311-0141로 편하게 문의하세요!\n",
        encoding="utf-8",
    )

    if DRIVE_OUT.parent.exists():
        DRIVE_OUT.mkdir(parents=True, exist_ok=True)
        for f in [final_mp4, cover_png, preview_jpg, yt_meta]:
            shutil.copy2(f, DRIVE_OUT / f.name)

    print(f"\n=== BLOG01 SHORT COMPLETE: {final_mp4} ({total_dur:.2f}s) ===")


if __name__ == "__main__":
    main()
