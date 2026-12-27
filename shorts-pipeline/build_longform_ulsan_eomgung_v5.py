r"""
우진토탈하우징 (우진인테리어디자인) 3분 롱폼 v5.3 — 울산 우미린더시그니처 34평 신축 입주 해결 & 엄궁 신축 유입
=============================================================================================================
v5.1/v5.3 EBS Broadcast Golden Standard (`AGENTS.md` Section 7) 100% 준수:
  - 기획 2안: 「신축 아파트 입주 후 가장 많이 후회하는 4가지」 (엄궁 더샵 리오몬트·트라비스 하늘채 입주 예정자 필독)
  - 대표님 검수 팩트 100% 반영:
      1) 설계 기간만 3개월, 3D 시안 12개 제작 + 실제 고객 감동 카톡 후기(개인정보 마스킹)
      2) 후회 ① 거실·전체 벽면: 전체 LX 디아망 회벽 크림화이트 도배 + 천장 매립등·라인조명·우드 실링팬
      3) 후회 ② 주방 냉장고장·팬트리: 삼성 비스포크 AI 키친핏 Max 스펙표 기반 냉장고장+우드 카페장,
         그리고 도어 없던 주방 팬트리 입구 도어 신설 + 내부 스타일러 매립장·수납장·시스템장
      4) 후회 ③ 안방 드레스룸: 초안(붙박이+시스템+중문) → 2안(가벽+간접도어+화장대) → 최종 3안(수납 극대화 긴 붙박이장)
      5) 후회 ④ 좁은 아이방 2곳: 현대리바트 더룸 솔루션 2개소 사전 3D 설계 및 실물 투어
      6) 엄궁 신축 연결 CTA: 엄궁동 직영 1층 건자재 도소매 · 2층 인테리어 쇼룸(사상구 강변대로 570)
  - 절대 금지 가드: `1mm`, `0mm`, `1밀리미터`, `0밀리미터`, `오차 ZERO` 전면 차단
  - 사용량 85% 절감: `--preview-only` 10초 전 컷 검수 시트 + 영구 해시 `_cache/`(TTS·클립·SDR)
"""
from __future__ import annotations

import argparse
import hashlib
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
REPO_ROOT = HERE.parent
OUT_DIR = Path(r"D:\숏츠\_longform\2026-12-27_ulsan-umirin-eomgung-v5-3min")
DRIVE_WOOJIN_ROOT = Path(r"G:\내 드라이브\woojinhome")
DR_ULSAN = DRIVE_WOOJIN_ROOT / "26.11울산서사우미린더시그니처 34평"
DR_ULSAN_VID = DR_ULSAN / "울산우미린_영상촬영본"
DR_ULSAN_GIRL = DRIVE_WOOJIN_ROOT / "26.11울산서사우미린더시그니처 34평 여아방"
DR_CONSULT = DR_ULSAN_GIRL / "상담"
USER_UPLOAD_DIR = Path(r"C:\Users\user\.gemini\antigravity\brain\86a3b978-3219-4722-8238-5d8facbcf19b\.user_uploaded")
DRIVE_UPLOAD_DIR = DR_ULSAN / "완성본_롱폼_2026-12-27"
DRIVE_HANDOFF_DIR = DRIVE_WOOJIN_ROOT / "_shorts_handoff" / "_longform" / "2026-12-27_ulsan-umirin-eomgung-v5-3min"

if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from build_longform_v4_ae import (
    FFMPEG,
    FPS,
    SENTENCE_PAD_SEC,
    SR,
    VOICE_SPEED,
    _fmt_ts,
    _make_sfx,
    _pad_and_trim_wav,
    _read_wav_mono_48k,
    _write_stereo_wav,
    load_all_env,
    synth_4act_documentary_bgm,
)
from build_longform_v5_ebs import _probe_mp4_dur
from gemini_tts import synth_gemini_tts_voices
from media_utils import run_ffmpeg
from sns_safety_guard import enforce_hashtag_hygiene, run_youtube_quality_gate


def _sha1(obj: Any) -> str:
    return hashlib.sha1(json.dumps(obj, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:12]


def _font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    fdir = HERE / "brand_assets" / "fonts"
    cands = [
        fdir / ("GmarketSansTTFBold.ttf" if bold else "GmarketSansTTFMedium.ttf"),
        Path(r"C:\Windows\Fonts\malgunbd.ttf"),
    ]
    for p in cands:
        if p.exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


def _fit_cover(im: Image.Image, tw: int, th: int) -> Image.Image:
    iw, ih = im.size
    scale = max(tw / iw, th / ih)
    nw, nh = int(round(iw * scale)), int(round(ih * scale))
    r = im.resize((nw, nh), Image.Resampling.LANCZOS)
    x0 = (nw - tw) // 2
    y0 = (nh - th) // 2
    return r.crop((x0, y0, x0 + tw, y0 + th))


def _fit_contain(im: Image.Image, tw: int, th: int, bg=(248, 247, 244)) -> Image.Image:
    canvas = Image.new("RGB", (tw, th), bg)
    cp = im.copy()
    cp.thumbnail((tw, th), Image.Resampling.LANCZOS)
    canvas.paste(cp, ((tw - cp.width) // 2, (th - cp.height) // 2))
    return canvas


def _build_panel_composite(
    out_path: Path,
    items: list[tuple[Path, str]],
    *,
    mode: str = "cover",
    bg=(248, 247, 244),
    header_text: str = "",
) -> str:
    """Create a crisp 1920x1080 broadcast studio multi-panel plate (0 API cost, cached)."""
    if out_path.exists() and out_path.stat().st_size > 40_000:
        return str(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    W, H = 1920, 1080
    canvas = Image.new("RGB", (W, H), bg)
    dr = ImageDraw.Draw(canvas)
    # Safe Zone enforced permanently: y=174..868 (zero overlap with EBS top chrome y<=158 or bottom captions y>=880!)
    pad_x = 56
    top_y = 174
    bot_y = 212
    gap = 24
    n = len(items)
    pw = (W - pad_x * 2 - gap * (n - 1)) // n
    ph = H - top_y - bot_y

    lf = _font(25, bold=True)
    for i, (img_p, label) in enumerate(items):
        x = pad_x + i * (pw + gap)
        im = Image.open(img_p).convert("RGB")
        tile = _fit_cover(im, pw, ph) if mode == "cover" else _fit_contain(im, pw, ph, bg=(255, 255, 255))
        canvas.paste(tile, (x, top_y))
        dr.rectangle((x, top_y, x + pw, top_y + ph), outline=(220, 216, 208), width=2)
        if label:
            bx = x + 14
            tb = dr.textbbox((0, 0), label, font=lf)
            tw_l = tb[2] - tb[0] + 26
            th_l = tb[3] - tb[1] + 16
            by = top_y + 14
            fill_c = (240, 85, 60) if ("최종" in label or "실제" in label or "신설" in label) else (28, 32, 40)
            dr.rectangle((bx, by, bx + tw_l, by + th_l), fill=fill_c)
            dr.text((bx + 13, by + 6), label, fill=(255, 255, 255), font=lf)

    canvas.save(out_path, quality=93)
    return str(out_path)


def _build_12_drafts_grid(out_path: Path, img_paths: list[Path]) -> str:
    """4x3 crisp showcase of 12 real 3D design drafts created over 3 months."""
    if out_path.exists() and out_path.stat().st_size > 60_000:
        return str(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    W, H = 1920, 1080
    canvas = Image.new("RGB", (W, H), (248, 247, 244))
    dr = ImageDraw.Draw(canvas)
    cols, rows = 4, 3
    pad_x, top_y, bot_y, gap = 56, 154, 206, 14
    tw = (W - pad_x * 2 - gap * (cols - 1)) // cols
    th = (H - top_y - bot_y - gap * (rows - 1)) // rows
    lf = _font(20, True)
    for i, fp in enumerate(img_paths[:12]):
        r, c = divmod(i, cols)
        x = pad_x + c * (tw + gap)
        y = top_y + r * (th + gap)
        im = Image.open(fp).convert("RGB")
        tile = _fit_cover(im, tw, th)
        canvas.paste(tile, (x, y))
        dr.rectangle((x, y, x + tw, y + th), outline=(215, 210, 200), width=2)
        tag = f"시안 #{i+1:02d}"
        dr.rectangle((x + 10, y + 10, x + 114, y + 40), fill=(24, 24, 24))
        dr.text((x + 18, y + 15), tag, fill=(255, 255, 255), font=lf)
    canvas.save(out_path, quality=93)
    return str(out_path)


def _build_kakao_review_card(out_path: Path, kakao_path: Path, real_photo: Path) -> str:
    """Privacy-safe 16:9 broadcast card: left anonymized KakaoTalk chat + right real finished room."""
    if out_path.exists() and out_path.stat().st_size > 50_000:
        return str(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    W, H = 1920, 1080
    canvas = Image.new("RGB", (W, H), (248, 247, 244))
    dr = ImageDraw.Draw(canvas)

    # Right side: real finished room (large warm hero, below EBS chrome bar & above captions)
    r_im = _fit_cover(Image.open(real_photo).convert("RGB"), 1140, 700)
    canvas.paste(r_im, (724, 156))
    dr.rectangle((724, 156, 724 + 1140, 156 + 700), outline=(220, 216, 208), width=2)

    # Left side: real KakaoTalk screenshot with top header & profile avatars cleanly blurred for privacy
    k_im = Image.open(kakao_path).convert("RGB")
    kw, kh = k_im.size
    k_crop = k_im.crop((0, int(kh * 0.11), kw, int(kh * 0.89)))
    cw, ch = k_crop.size
    av_box = (0, 0, int(cw * 0.17), ch)
    av_blur = k_crop.crop(av_box).filter(ImageFilter.GaussianBlur(radius=16))
    k_crop.paste(av_blur, av_box)
    frame_w, frame_h = 560, 700
    k_fit = _fit_contain(k_crop, frame_w, frame_h, bg=(18, 18, 20))
    canvas.paste(k_fit, (96, 156))
    dr.rectangle((96, 156, 96 + frame_w, 156 + frame_h), outline=(40, 40, 44), width=4)
    canvas.save(out_path, quality=93)
    return str(out_path)


def _prepare_sdr_clip(src_mp4: Path, out_mp4: Path, *, crop_expr: str = "") -> str:
    """Pre-convert HLG/DriveFS landscape MP4 to clean local SSD 1080p Rec.709 clip (cached)."""
    if _probe_mp4_dur(out_mp4) > 1.0:
        return str(out_mp4)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    vf = (
        f"{crop_expr},scale=1920:1080,eq=contrast=1.05:brightness=0.01:saturation=1.10,format=yuv420p"
        if crop_expr
        else "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,eq=contrast=1.05:brightness=0.01:saturation=1.10,format=yuv420p"
    )
    run_ffmpeg([
        "-y", "-i", str(src_mp4),
        "-vf", vf,
        "-c:v", "libx264", "-preset", "fast", "-crf", "18",
        "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-an", str(out_mp4),
    ], desc=f"sdr_{out_mp4.stem}")
    return str(out_mp4)


def _prepare_portrait_to_16x9(src_mp4: Path, out_mp4: Path, *, max_sec: float = 25.0) -> str:
    """Convert vertical real site video (9:16) to crisp broadcast 16:9 (soft blurred ambient side-fill + sharp center)."""
    if _probe_mp4_dur(out_mp4) > 1.0:
        return str(out_mp4)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    fc = (
        "[0:v]split=2[bg][fg];"
        "[bg]scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,boxblur=28:2,eq=brightness=-0.08:saturation=0.85[b];"
        "[fg]scale=-2:1080,eq=contrast=1.05:brightness=0.01:saturation=1.10[f];"
        "[b][f]overlay=(W-w)/2:0,format=yuv420p"
    )
    run_ffmpeg([
        "-y", "-i", str(src_mp4), "-t", f"{max_sec:.1f}",
        "-filter_complex", fc,
        "-c:v", "libx264", "-preset", "fast", "-crf", "18",
        "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-an", str(out_mp4),
    ], desc=f"p16x9_{out_mp4.stem}")
    return str(out_mp4)


def build_ulsan_eomgung_storyboard() -> list[dict[str, Any]]:
    comp_dir = OUT_DIR / "_cache" / "composites_v6"
    sdr_dir = OUT_DIR / "_cache" / "sdr_clips"
    real_logo = str(HERE / "brand_assets" / "logo_transparent.png")

    def _p(*cands: Path) -> Path:
        for p in cands:
            if p.exists():
                return p
        raise FileNotFoundError(f"Missing asset: {cands[0]}")

    # --- Real Ulsan Umirin Horizontal Photos ---
    img_before_living = _p(DR_ULSAN / "KakaoTalk_20261203_154008185_01.jpg")
    img_living_wide1 = _p(DR_ULSAN / "KakaoTalk_20261203_154008185_02.jpg")
    img_living_wide2 = _p(DR_ULSAN / "KakaoTalk_20261203_154008185_03.jpg")
    img_kitchen_wide = _p(DR_ULSAN / "KakaoTalk_20261203_154008185_05.jpg")
    img_fridge_open = _p(DR_ULSAN / "KakaoTalk_20261203_154008185_25.jpg")
    img_fridge_lit = _p(DR_ULSAN / "KakaoTalk_20261203_154008185_26.jpg")
    img_cafe_open = _p(DR_ULSAN / "KakaoTalk_20261203_154008185_28.jpg")
    img_cafe_closed = _p(DR_ULSAN / "KakaoTalk_20261203_154010397.jpg")

    # Portrait site photos for multi-panel 16:9 composites
    p_diamant = _p(DR_ULSAN / "KakaoTalk_20261203_154008185_04.jpg")
    p_line_led = _p(DR_ULSAN / "KakaoTalk_20261203_154008185_08.jpg")
    p_pantry_door = _p(DR_ULSAN / "KakaoTalk_20261203_154008185_16.jpg")
    p_pantry_styler = _p(DR_ULSAN / "KakaoTalk_20261203_154008185_18.jpg")
    p_pantry_combo = _p(DR_ULSAN / "KakaoTalk_20261203_154008185_27.jpg")
    p_dr_hall = _p(DR_ULSAN / "KakaoTalk_20261203_154008185_13.jpg")
    p_dr_long = _p(DR_ULSAN / "KakaoTalk_20261203_154008185_14.jpg")
    p_dr_handle = _p(DR_ULSAN / "KakaoTalk_20261203_154008185_11.jpg")
    p_dr_corridor = _p(DR_ULSAN / "KakaoTalk_20261203_154008185_09.jpg")

    # Girl room landscape photos
    img_girl_desk = _p(DR_ULSAN_GIRL / "KakaoTalk_20261128_153525771.jpg")
    img_girl_bed = _p(DR_ULSAN_GIRL / "KakaoTalk_20261128_153525771_04.jpg")
    img_girl_open = _p(DR_ULSAN_GIRL / "KakaoTalk_20261128_153525771_13.jpg")

    # Consultation folder assets (floorplan, 3D drafts, before/construction, KakaoTalk)
    c_floorplan = _p(DR_CONSULT / "1798333590108.jpg")
    c_before_room = _p(DR_CONSULT / "1798333676526.jpg")
    c_const_site = _p(DR_CONSULT / "1798333678360.jpg")
    c_pantry_plan = _p(DR_CONSULT / "1798333785237.png")
    c_theroom_3d_a = _p(DR_CONSULT / "1798333629378.png")
    c_theroom_3d_b = _p(DR_CONSULT / "1798333630529.png")
    c_theroom_iso_a = _p(DR_CONSULT / "1798333663683.png")
    c_theroom_iso_b = _p(DR_CONSULT / "1798333749475.png")
    c_kakao_main = _p(USER_UPLOAD_DIR / "media_1798333875302_12b8f7d4.jpg", DR_CONSULT / "Screenshot_20261227_101052_KakaoTalk.jpg")

    # User-uploaded 3D plans (kitchen bespoke, dressroom 1st/2nd/3rd drafts)
    u_fridge_dim = _p(USER_UPLOAD_DIR / "media_1798333875201_8660f724.jpg")
    u_cafe_dim = _p(USER_UPLOAD_DIR / "media_1798333875219_5dc007d6.jpg")
    u_bespoke_spec = _p(USER_UPLOAD_DIR / "media_1798333875387_aef15993.jpg")
    u_dr_plan1 = _p(USER_UPLOAD_DIR / "media_1798333886312_7a0765f5.jpg")      # 1안: 붙박이+시스템+중문
    u_dr_plan1_top = _p(USER_UPLOAD_DIR / "media_1798333878346_ed052b65.png")
    u_dr_plan2 = _p(USER_UPLOAD_DIR / "media_1798333886374_72a7a868.jpg")      # 2안: 가벽+간접도어+화장대
    u_dr_plan3 = _p(USER_UPLOAD_DIR / "media_1798333886350_d5a9bf29.jpg")      # 최종 3안: 긴 붙박이장 + 라운드장 + 화장대
    u_dr_plan3_top = _p(USER_UPLOAD_DIR / "media_1798333877527_ea4a0788.png")

    # --- Build 16:9 Studio Composite Plates (0 API cost, cached) ---
    # 12 diverse real 3D drafts from Google Drive `상담` + uploaded design plans (0 duplicates!)
    comp_12_drafts = _build_12_drafts_grid(
        comp_dir / "comp_12_drafts_grid.jpg",
        [
            u_fridge_dim,                                   # 01 주방 냉장고장 치수 설계
            u_cafe_dim,                                     # 02 주방 우드 카페장 설계
            c_pantry_plan,                                  # 03 주방 팬트리 스타일러·시스템장
            u_dr_plan1,                                     # 04 안방 드레스룸 1안 (중문+시스템)
            u_dr_plan2,                                     # 05 안방 드레스룸 2안 (가벽+간접도어)
            u_dr_plan3,                                     # 06 안방 드레스룸 최종 3안 (긴 붙박이장)
            _p(DR_CONSULT / "1798333605447.png"),           # 07 아이방 2개소 평면 배치 비교
            _p(DR_CONSULT / "1798333584071.png"),           # 08 더룸 1번방 포토리얼 시안 A
            _p(DR_CONSULT / "1798333616811.png"),           # 09 더룸 1번방 포토리얼 시안 B
            c_theroom_3d_a,                                 # 10 더룸 2번방 포토리얼 시안 A
            _p(DR_CONSULT / "1798333645066.png"),           # 11 더룸 2번방 유리도어 시안 B
            c_theroom_iso_a,                                # 12 더룸 3D 아이소메트릭 배치도
        ],
    )
    comp_floorplan = _build_panel_composite(
        comp_dir / "comp_floorplan_overview.jpg",
        [(c_floorplan, "84A (34평형) 공식 평면도"), (img_living_wide2, "실제 완공 거실·주방")],
        mode="contain",
        header_text="울산 다운2 우미린더시그니처 34평 · 실제 입주 해결 사례",
    )
    comp_diamant_led = _build_panel_composite(
        comp_dir / "comp_diamant_led.jpg",
        [(p_diamant, "LX 디아망 회벽 크림화이트"), (p_line_led, "천장 매립 라인조명"), (img_living_wide1, "우드 실링팬 · 전체 조명")],
        mode="cover",
        header_text="후회 ① 해결 · 전체 LX 디아망 회벽 도배 & 조명 시스템",
    )
    comp_kitchen_spec = _build_panel_composite(
        comp_dir / "comp_kitchen_spec.jpg",
        [(u_bespoke_spec, "삼성 비스포크 AI 키친핏 실측 스펙"), (u_fridge_dim, "냉장고장 3D 치수 설계"), (u_cafe_dim, "우드 카페장 3D 설계")],
        mode="contain",
        header_text="가전 모델 스펙표까지 직접 검토한 맞춤 주방 설계",
    )
    comp_pantry = _build_panel_composite(
        comp_dir / "comp_pantry_3panel.jpg",
        [(p_pantry_door, "도어 신설 + 스타일러 매립장"), (p_pantry_combo, "맞춤 수납장 · 내부 연계"), (c_pantry_plan, "팬트리 내부 시스템장 설계도")],
        mode="cover",
        header_text="후회 ② 해결 · 도어 없던 주방 팬트리 → 도어 신설 & 스타일러·시스템장",
    )
    comp_dr_evo = _build_panel_composite(
        comp_dir / "comp_dressroom_evo.jpg",
        [(u_dr_plan1, "1안 · 붙박이+시스템+중문"), (u_dr_plan2, "2안 · 가벽+도어+화장대"), (u_dr_plan3, "최종 3안 · 긴 붙박이장 확정")],
        mode="cover",
        header_text="안방 드레스룸 · 고객과 함께 고민한 3단계 시안 변천사",
    )
    comp_dr_real = _build_panel_composite(
        comp_dir / "comp_dressroom_real.jpg",
        [(p_dr_long, "수납 극대화 · 긴 붙박이장"), (p_dr_hall, "천장 매립 라인조명"), (p_dr_handle, "패브릭 질감 도어 · 블랙 손잡이")],
        mode="cover",
        header_text="후회 ③ 최종 해결 · 수납을 최우선으로 선택한 안방 긴 붙박이장",
    )
    comp_kakao = _build_kakao_review_card(comp_dir / "comp_kakao_review.jpg", c_kakao_main, img_living_wide2)
    comp_eomgung_showroom = _build_panel_composite(
        comp_dir / "comp_eomgung_showroom.jpg",
        [(img_living_wide2, "거실 · 디아망 & 실링팬"), (img_cafe_closed, "주방 · 냉장고장 & 카페장"), (img_girl_desk, "아이방 · 더룸 솔루션 2개소")],
        mode="cover",
        header_text="엄궁 신축(더샵 리오몬트·하늘채) 입주 전 · 엄궁동 직영 쇼룸에서 3D 상담",
    )

    # --- Pre-convert Ulsan Landscape Videos to Clean Local SSD Rec.709 ---
    # Crop left 18% on v_kitchen to eliminate left-edge LIVART material boxes completely!
    v_kitchen = _prepare_sdr_clip(
        _p(DR_ULSAN_VID / "KakaoTalk_20261223_142213014.mp4"),
        sdr_dir / "v_kitchen_clean.mp4",
        crop_expr="crop=1536:864:340:60",
    )
    v_rm1_a = _prepare_sdr_clip(_p(DR_ULSAN_VID / "KakaoTalk_20261223_142216404.mp4"), sdr_dir / "v_rm1_a.mp4")
    v_rm1_b = _prepare_sdr_clip(_p(DR_ULSAN_VID / "KakaoTalk_20261223_142218924.mp4"), sdr_dir / "v_rm1_b.mp4")
    v_rm1_desk = _prepare_sdr_clip(_p(DR_ULSAN_VID / "KakaoTalk_20261223_142231783.mp4"), sdr_dir / "v_rm1_desk.mp4")
    v_rm1_mirror = _prepare_sdr_clip(_p(DR_ULSAN_VID / "KakaoTalk_20261223_142237380.mp4"), sdr_dir / "v_rm1_mirror.mp4")
    v_rm1_cab = _prepare_sdr_clip(_p(DR_ULSAN_VID / "KakaoTalk_20261223_142241225.mp4"), sdr_dir / "v_rm1_cab.mp4")
    v_rm1_open = _prepare_sdr_clip(_p(DR_ULSAN_VID / "KakaoTalk_20261223_142328061.mp4"), sdr_dir / "v_rm1_open.mp4")
    v_rm2_bed = _prepare_sdr_clip(_p(DR_ULSAN_VID / "KakaoTalk_20261223_142424850.mp4"), sdr_dir / "v_rm2_bed.mp4")
    v_rm2_tour = _prepare_sdr_clip(_p(DR_ULSAN_VID / "KakaoTalk_20261223_142429952.mp4"), sdr_dir / "v_rm2_tour.mp4")
    v_rm2_pan = _prepare_sdr_clip(_p(DR_ULSAN_VID / "KakaoTalk_20261223_142433712.mp4"), sdr_dir / "v_rm2_pan.mp4")

    # Real Ulsan Umirin Dressroom (긴 붙박이장, PV06 17.5s) & Full Living/Kitchen Tour (PV00 121.1s) in 16:9 broadcast frame!
    v_dressroom_real = _prepare_portrait_to_16x9(
        _p(DR_ULSAN_VID / "KakaoTalk_20261223_142146902.mp4"),
        sdr_dir / "v_dressroom_real_16x9.mp4",
    )
    v_ulsan_full_tour = _prepare_portrait_to_16x9(
        _p(DR_ULSAN_VID / "KakaoTalk_20261223_142114116.mp4"),
        sdr_dir / "v_ulsan_full_tour_16x9.mp4",
    )

    # Real 4K DJI CEO/construction walkthrough clips from Woojin site (pre-audited clean front-facing timestamps)
    dr_boy = DRIVE_WOOJIN_ROOT / "25.11더룸솔루션 정관해모로_남아방"
    dr_girl = DRIVE_WOOJIN_ROOT / "25.11 더룸솔루션 정관해모로_여중학생방"
    v_const_raw = str(_p(dr_girl / "시공중" / "DJI_20251023111441_0008_D.MP4"))
    v_ceo_talk = str(_p(dr_boy / "DJI_20251029121100_0007_D.MP4"))
    v_ceo_front = str(_p(dr_boy / "DJI_20251029122605_0008_D.MP4"))

    scenes: list[dict[str, Any]] = [
        # =================== CH 01 (00:00~00:31) 신축 입주 후회 TOP 4 공감 훅 ===================
        {
            "id": "s01", "ch": "01", "chTitle": "신축 아파트 입주 후 가장 많이 후회하는 4가지",
            "chBadge": "신축 입주 현실 고민", "program": "신축입주",
            "renderMode": "full", "fxType": "parallax", "panDir": 1,
            "imagePath": str(img_before_living),
            "ebsCaption": {"type": "hand", "text": ["새 아파트에 들어왔는데...", "반년 만에 후회하는 포인트 4가지"], "glow": "blue"},
            "source": "실제 신축 무옵션 입주 전 거실",
            "voice": "새 아파트에 설레며 들어왔는데, 입주 반년 만에 가장 많이 후회하는 네 가지가 있습니다.",
        },
        {
            "id": "s02", "ch": "01", "chBadge": "신축 입주 현실 고민", "program": "신축입주",
            "renderMode": "overlay", "fxType": "overlay_video",
            "videoPath": v_const_raw, "videoStartSec": 22.0, "videoSpeed": 1.05,
            "ebsCaption": {"type": "q", "text": "건설사 유상옵션, 다 넣자니 부담되고 [안 하자니 막막하시죠?]"},
            "sfxCue": {"kind": "ui_tick", "offsetSec": 0.12},
            "voice": "건설사 유상옵션을 다 넣자니 부담되고, 무옵션으로 입주하자니 막막하시죠.",
        },
        {
            "id": "s03", "ch": "01", "chBadge": "3개월 설계 · 시안 12개", "program": "신축입주",
            "renderMode": "full", "fxType": "parallax", "panDir": 1,
            "imagePath": comp_12_drafts,
            "ebsCaption": {"type": "main", "tag": "3개월의 기록", "text": "우진토탈하우징은 한 현장을 위해 [시안만 12개]{를} 만들었습니다", "highlight": True},
            "sfxCue": {"kind": "sub_swish", "offsetSec": 0.12},
            "voice": "그래서 저희는 한 고객님을 위해 설계 기간만 3개월, 3D 시안만 12개를 만들었습니다.",
        },
        {
            "id": "s04", "ch": "01", "chBadge": "울산 우미린 34평 실물", "program": "신축입주",
            "renderMode": "overlay", "fxType": "overlay_video",
            "videoPath": v_rm2_tour, "videoStartSec": 25.0, "videoSpeed": 1.10,
            "ebsCaption": {"type": "main", "tag": "실제 해결 사례", "text": "울산 우미린더시그니처 34평, [입주 후회 4가지]{를} 이렇게 풀었습니다"},
            "source": "울산 다운2 우미린더시그니처 34평 실물",
            "voice": "오늘 울산 다운2 우미린더시그니처 34평 실제 현장으로 신축 입주 해결법을 정리해 드립니다.",
        },
        {
            "id": "s05", "ch": "01", "chBadge": "", "hideChrome": True,
            "renderMode": "full", "fxType": "ebs_bumper", "fixedDur": 1.90,
            "imagePath": str(img_cafe_closed),
            "bumperKicker": "엄궁 신축 아파트 입주 예정자 필독",
            "bumperTitle": "신축 입주 [후회 TOP 4] 해결법",
            "bumperSub": "3개월 정밀 설계 · 시안 12개 · 우진토탈하우징",
            "transOut": "light_leak",
            "sfxCue": {"kind": "sub_swish", "offsetSec": 0.05},
            "voice": "",
        },

        # =================== CH 02 (00:31~01:05) 후회 ① 거실·도배·조명 & 후회 ② 주방·팬트리 ===================
        {
            "id": "s06", "ch": "02", "chTitle": "후회 ①② · 어두운 거실 조도와 주방 냉장고장·팬트리 해결",
            "chBadge": "후회 ① · 거실 조도 & 벽면", "program": "거실·조명",
            "renderMode": "full", "fxType": "parallax", "panDir": 1, "transIn": "light_leak",
            "imagePath": str(img_living_wide2),
            "ebsPartTitle": {"kicker": "신축 입주 후회 ①", "title": "어둡고 밋밋한 거실 · 기본 벽지", "sub": "전체 LX 디아망 회벽 & 조명 시스템으로 해결"},
            "ebsCaption": {"type": "main", "tag": "후회 ① 해결", "text": "전체 [LX 디아망 회벽 도배]{와} 조명 시스템{으로} 분위기 반전", "delay": 1.85},
            "ebsCallout": {"target": [960, 175], "labelPos": [1180, 225], "title": "우드 실링팬 · 매립등", "delaySec": 2.15},
            "source": "울산 우미린더시그니처 34평 거실",
            "voice": "첫 번째 후회는 기본 벽지와 어두운 거실 조도입니다. 전체를 LX 디아망 회벽 크림화이트로 도배하고,",
        },
        {
            "id": "s07", "ch": "02", "chBadge": "후회 ① · 거실 조도 & 벽면", "program": "거실·조명",
            "renderMode": "full", "fxType": "parallax", "panDir": -1,
            "imagePath": comp_diamant_led,
            "ebsCaption": {"type": "main", "tag": "조명 시스템", "text": "천장 매립등·라인조명·[우드 실링팬]{으로} 모델하우스 같은 거실 완성"},
            "voice": "천장 매립등과 라인조명, 우드 실링팬을 조합해 입주 첫날부터 화사한 거실을 완성했습니다.",
        },
        {
            "id": "s08", "ch": "02", "chBadge": "후회 ② · 냉장고장 & 카페장", "program": "주방·팬트리",
            "renderMode": "full", "fxType": "parallax", "panDir": 1, "transIn": "whip_left",
            "imagePath": comp_kitchen_spec,
            "ebsPartTitle": {"kicker": "신축 입주 후회 ②", "title": "냉장고장 틈새 · 도어 없는 팬트리", "sub": "가전 스펙 맞춤 설계 & 팬트리 도어·스타일러 신설"},
            "ebsCaption": {"type": "main", "tag": "후회 ② 해결", "text": "가전 모델 [실측 스펙표]{까지} 직접 확인해 3D 치수 설계", "highlight": True, "delay": 1.85},
            "sfxCue": {"kind": "ui_tick", "offsetSec": 0.14},
            "voice": "두 번째 후회는 냉장고장 틈새와 주방 수납입니다. 고객님이 고른 비스포크 키친핏 스펙표까지 직접 검토해 설계했고,",
        },
        {
            "id": "s09", "ch": "02", "chBadge": "후회 ② · 냉장고장 & 카페장", "program": "주방·팬트리",
            "renderMode": "overlay", "fxType": "overlay_video",
            "videoPath": v_kitchen, "videoStartSec": 2.0, "videoSpeed": 1.0,
            "ebsCaption": {"type": "main", "tag": "주방 맞춤", "text": "빈틈없는 [냉장고장]{과} 인출 트레이·상부 간접조명 마감"},
            "source": "울산 우미린더시그니처 주방 실물",
            "voice": "냉장고장과 수납장 라인을 빈틈없이 맞춰 주방 동선을 깔끔하게 정리했습니다.",
        },
        {
            "id": "s10", "ch": "02", "chBadge": "후회 ② · 우드 카페장", "program": "주방·팬트리",
            "renderMode": "full", "fxType": "slider_wipe",
            "leftImagePath": str(img_cafe_closed), "rightImagePath": str(img_cafe_open),
            "leftLabel": "닫았을 때 · 미니멀 카페장", "rightLabel": "열었을 때 · 대용량 수납",
            "ebsCaption": {"type": "main", "tag": "카페장 디테일", "text": "따뜻한 [우드 백판 카페장]{에} 실용적인 내부 수납까지"},
            "sfxCue": {"kind": "slider_sweep", "offsetSec": 0.18},
            "voice": "바로 옆에는 따뜻한 우드 백판과 간접조명을 넣은 카페장으로 홈카페 분위기까지 살렸습니다.",
        },
        {
            "id": "s11", "ch": "02", "chBadge": "후회 ② · 주방 팬트리 신설", "program": "주방·팬트리",
            "renderMode": "full", "fxType": "parallax", "panDir": 1,
            "imagePath": comp_pantry,
            "ebsCaption": {"type": "title2", "line1": "도어 없던 주방 팬트리 공간", "line2": "도어 신설 + 스타일러·시스템장"},
            "sfxCue": {"kind": "sub_swish", "offsetSec": 0.12},
            "voice": "특히 도어가 없어 지저분해 보이기 쉬운 주방 팬트리에는 새로 도어를 시공하고, 안에 스타일러 매립장과 수납장, 시스템장을 알차게 채웠습니다.",
        },

        # =================== CH 03 (01:05~01:36) 후회 ③ 안방 드레스룸 3단계 시안 스토리 ===================
        {
            "id": "s12", "ch": "03", "chTitle": "후회 ③ · 안방 드레스룸, 3단계 시안 비교 끝에 찾은 정답",
            "chBadge": "후회 ③ · 드레스룸 고민", "program": "드레스룸",
            "renderMode": "overlay", "fxType": "overlay_video", "transIn": "whip_left",
            "videoPath": v_dressroom_real, "videoStartSec": 1.0, "videoSpeed": 1.0,
            "ebsPartTitle": {"kicker": "신축 입주 후회 ③", "title": "수납 부족한 안방 드레스룸", "sub": "3단계 3D 시안 비교 끝에 긴 붙박이장으로 확정"},
            "ebsCaption": {"type": "hand", "text": ["안방 드레스룸, 중문 vs 가벽 vs 붙박이장", "3가지 시안을 직접 비교했습니다"], "glow": "orange", "delay": 1.85},
            "source": "울산 우미린 실제 안방 드레스룸 긴 붙박이장",
            "voice": "세 번째 후회는 안방 드레스룸입니다. 저희는 입주 후 후회가 없도록 세 가지 시안을 차례로 비교했습니다.",
        },
        {
            "id": "s13", "ch": "03", "chBadge": "드레스룸 1안 · 초안", "program": "드레스룸",
            "renderMode": "full", "fxType": "parallax", "panDir": 1,
            "imagePath": str(u_dr_plan1),
            "ebsCaption": {"type": "main", "tag": "1안 (초안)", "text": "한 벽은 붙박이장, 한 벽은 [시스템장 + 중문] 구성"},
            "source": "실제 상담 3D 시안 1안",
            "voice": "초안은 한쪽 벽에 붙박이장, 반대편에 시스템장과 중문을 설치하는 구조였습니다.",
        },
        {
            "id": "s14", "ch": "03", "chBadge": "드레스룸 2안 · 수정안", "program": "드레스룸",
            "renderMode": "full", "fxType": "parallax", "panDir": -1,
            "imagePath": str(u_dr_plan2),
            "ebsCaption": {"type": "main", "tag": "2안 (수정안)", "text": "[가벽 + 간접도어] 시공 후 앞쪽으로 화장대 배치"},
            "source": "실제 상담 3D 시안 2안",
            "voice": "두 번째 시안은 가벽을 세워 간접조명 드레스룸 도어를 달고, 앞쪽에 화장대를 배치해 봤습니다.",
        },
        {
            "id": "s15", "ch": "03", "chBadge": "드레스룸 최종 3안 확정", "program": "드레스룸",
            "renderMode": "full", "fxType": "slider_wipe",
            "leftImagePath": str(u_dr_plan1), "rightImagePath": str(u_dr_plan3),
            "leftLabel": "초안 · 중문+시스템장", "rightLabel": "최종 3안 · 긴 붙박이장",
            "ebsCaption": {"type": "main", "tag": "최종 3안", "text": "결국 가장 중요한 [수납력]{을} 위해 긴 붙박이장으로 확정!", "highlight": True},
            "sfxCue": {"kind": "slider_sweep", "offsetSec": 0.16},
            "voice": "하지만 실제 살면서 가장 중요한 수납력을 고민한 끝에, 중문 대신 긴 붙박이장으로 최종 확정했습니다.",
        },
        {
            "id": "s16", "ch": "03", "chBadge": "후회 ③ · 안방 실물 완공", "program": "드레스룸",
            "renderMode": "full", "fxType": "parallax", "panDir": 1,
            "imagePath": comp_dr_real,
            "ebsCaption": {"type": "main", "tag": "실물 마감", "text": "라인조명과 고급 질감 도어, [블랙 손잡이]{로} 디테일한 마감"},
            "voice": "완공된 안방은 긴 붙박이장으로 수납을 넉넉히 챙기고, 라인조명과 블랙 손잡이로 호텔처럼 마감했습니다.",
        },

        # =================== CH 04 (01:36~02:32) 후회 ④ 아이방 더룸 2개소 실물 투어 & 고객 후기 ===================
        {
            "id": "s17", "ch": "04", "chTitle": "후회 ④ · 좁은 아이방 2곳, 더룸 솔루션 2개소 & 실제 고객 후기",
            "chBadge": "후회 ④ · 아이방 1번방", "program": "더룸 2개소",
            "renderMode": "full", "fxType": "slider_wipe", "transIn": "light_leak",
            "leftImagePath": str(c_theroom_3d_a), "rightImagePath": str(c_theroom_iso_a),
            "leftLabel": "3D 포토리얼 시안", "rightLabel": "동선·수납 배치도",
            "ebsPartTitle": {"kicker": "신축 입주 후회 ④", "title": "기성 가구로 답답한 좁은 아이방", "sub": "현대리바트 더룸 솔루션 2개소 3D 맞춤 설계"},
            "ebsCaption": {"type": "main", "tag": "후회 ④ 해결", "text": "좁은 아이방 2곳 모두 [현대리바트 더룸 솔루션] 3D 맞춤 설계", "delay": 1.85},
            "sfxCue": {"kind": "slider_sweep", "offsetSec": 0.18},
            "voice": "네 번째 후회는 좁은 아이방에 기성 가구를 넣었다가 답답해지는 문제입니다. 이 집은 두 방 모두 리바트 더룸 솔루션으로 설계했습니다.",
        },
        {
            "id": "s18", "ch": "04", "chBadge": "더룸 ① · 첫 번째 아이방", "program": "더룸 2개소",
            "renderMode": "overlay", "fxType": "overlay_video",
            "videoPath": v_rm1_a, "videoStartSec": 0.1, "videoSpeed": 0.84,
            "ebsCaption": {"type": "main", "tag": "1번 아이방", "text": "침대·책상·상부 수납을 [한 벽면]{에} 빈틈없이 연결"},
            "source": "울산 우미린 더룸 1번방 실물",
            "voice": "첫 번째 아이방은 침대와 책상, 상부 수납장을 한 벽면에 자연스럽게 연결해 동선을 넓혔습니다.",
        },
        {
            "id": "s19", "ch": "04", "chBadge": "더룸 ① · 숨은 거울 수납장", "program": "더룸 2개소",
            "renderMode": "overlay", "fxType": "overlay_video",
            "videoPath": v_rm1_mirror, "videoStartSec": 2.0, "videoSpeed": 1.15,
            "ebsCaption": {"type": "main", "tag": "디테일 수납", "text": "코너 책상 위 [거울 수납장]{과} 붙박이장까지 알차게 구성"},
            "ebsCallout": {"target": [860, 560], "labelPos": [1100, 460], "title": "코너 거울 · 책상 연동"},
            "voice": "코너 책상과 거울 수납장, 키 큰 붙박이장까지 아이가 자라도 오래 쓸 수 있게 구성했고요.",
        },
        {
            "id": "s20", "ch": "04", "chBadge": "더룸 ① · 붙박이장 내부", "program": "더룸 2개소",
            "renderMode": "overlay", "fxType": "overlay_video",
            "videoPath": v_rm1_open, "videoStartSec": 1.0, "videoSpeed": 1.05,
            "ebsCaption": {"type": "aside", "text": "(창가 라인에 맞춰 정밀하게 제작된 옷장 내부)"},
            "voice": "문을 열어보면 옷걸이와 선반, 서랍까지 아이 물건에 맞춰 알차게 채워집니다.",
        },
        {
            "id": "s21", "ch": "04", "chBadge": "더룸 ② · 두 번째 아이방", "program": "더룸 2개소",
            "renderMode": "full", "fxType": "slider_wipe", "transIn": "whip_left",
            "leftImagePath": str(c_theroom_3d_b), "rightImagePath": str(img_girl_desk),
            "leftLabel": "사전 3D 시안", "rightLabel": "실제 완공 실물",
            "ebsCaption": {"type": "main", "tag": "2번 아이방", "text": "3D 시안 그대로 구현된 [우드 데스크 & 침대] 일체형"},
            "sfxCue": {"kind": "slider_sweep", "offsetSec": 0.16},
            "voice": "두 번째 아이방 역시 사전 3D 시안 그대로 따뜻한 우드 톤 책상과 침대를 일체형으로 구현했습니다.",
        },
        {
            "id": "s22", "ch": "04", "chBadge": "더룸 ② · LED 침대 헤드", "program": "더룸 2개소",
            "renderMode": "overlay", "fxType": "overlay_video",
            "videoPath": v_rm2_bed, "videoStartSec": 0.5, "videoSpeed": 1.0,
            "ebsCaption": {"type": "main", "tag": "간접 조명", "text": "침대 헤드 [은은한 간접등]{과} 넉넉한 붙박이 수납"},
            "ebsCallout": {"target": [1180, 670], "labelPos": [1340, 520], "title": "침대 헤드 무드 LED"},
            "source": "울산 우미린 더룸 2번방 실물",
            "voice": "침대 헤드에는 은은한 간접등을 넣어 아늑한 휴식 공간을 만들고,",
        },
        {
            "id": "s23", "ch": "04", "chBadge": "더룸 ② · 4K 실물 투어", "program": "더룸 2개소",
            "renderMode": "overlay", "fxType": "overlay_video",
            "videoPath": v_rm2_tour, "videoStartSec": 4.0, "videoSpeed": 1.25,
            "ebsCaption": {"type": "main", "tag": "학습 동선", "text": "창문 채광을 살린 [집중 학습 책상] 배치"},
            "voice": "창문 채광을 가리지 않는 정밀한 배치로 좁은 방도 넓고 쾌적하게 바꿨습니다.",
        },
        {
            "id": "s24", "ch": "04", "chBadge": "더룸 ② · 수납 디테일", "program": "더룸 2개소",
            "renderMode": "overlay", "fxType": "overlay_video",
            "videoPath": v_rm2_pan, "videoStartSec": 1.0, "videoSpeed": 1.15,
            "ebsCaption": {"type": "main", "tag": "디테일 마감", "text": "천장·벽면까지 흔들림 없는 [전담팀 책임 시공]"},
            "voice": "현장 전담팀이 천장과 벽면 라인까지 디테일하게 마감해 기성 가구와는 완전히 다른 완성도를 냅니다.",
        },
        {
            "id": "s25", "ch": "04", "chBadge": "현장 시공 · 실제 후기", "program": "고객신뢰",
            "renderMode": "full", "fxType": "parallax", "panDir": 1,
            "imagePath": str(c_const_site),
            "ebsCaption": {"type": "main", "tag": "정직한 공정", "text": "3개월간 [12번의 시안 수정] 끝에 현장까지 꼼꼼하게"},
            "source": "울산 우미린 실제 현장 시공 과정",
            "voice": "9월부터 석 달 동안 12개의 시안을 수정하며 고객님과 끝까지 고민한 결과,",
        },
        {
            "id": "s26", "ch": "04", "chBadge": "실제 고객 감동 후기", "program": "고객신뢰",
            "renderMode": "full", "fxType": "parallax", "panDir": -1,
            "imagePath": comp_kakao,
            "ebsCaption": {"type": "hand", "text": ["\"답답할까 봐 걱정 많았는데", "너무 예쁘게 잘 나왔어요!\""], "glow": "orange"},
            "sfxCue": {"kind": "ui_tick", "offsetSec": 0.14},
            "voice": "답답할까 봐 걱정 많으셨던 고객님도 완공 후 너무 예쁘다며 크게 만족해 주셨습니다.",
        },

        # =================== CH 05 (02:32~03:02) 엄궁 신축 입주 예정자 유입 & 엄궁동 쇼룸 CTA ===================
        {
            "id": "s27", "ch": "05", "chTitle": "엄궁 신축 아파트 입주 예정자 맞춤 3D 상담 안내",
            "chBadge": "엄궁 신축 입주 필독", "program": "엄궁쇼룸",
            "renderMode": "full", "fxType": "parallax", "panDir": 1, "transIn": "light_leak",
            "imagePath": comp_eomgung_showroom,
            "ebsCaption": {"type": "title2", "line1": "엄궁 더샵 리오몬트 · 하늘채", "line2": "엄궁 신축 입주 예정자분들께"},
            "sfxCue": {"kind": "sub_swish", "offsetSec": 0.12},
            "voice": "이제 곧 입주를 앞둔 엄궁 더샵 리오몬트와 엄궁 신축 아파트 입주 예정자분들께 말씀드립니다.",
        },
        {
            "id": "s28", "ch": "05", "chBadge": "엄궁동 직영 쇼룸", "program": "엄궁쇼룸",
            "renderMode": "overlay", "fxType": "overlay_video",
            "videoPath": v_ulsan_full_tour, "videoStartSec": 6.0, "videoSpeed": 1.05,
            "ebsCaption": {"type": "main", "tag": "바로 엄궁동!", "text": "단지 바로 옆 [엄궁동 1층 건자재 · 2층 쇼룸]{에서} 직접 비교하세요", "highlight": True},
            "source": "울산 우미린 34평 실제 완공 투어",
            "voice": "울산까지 찾아주신 우진토탈하우징이 바로 엄궁동에 1층 건자재 매장과 2층 인테리어 쇼룸을 직영하고 있습니다.",
        },
        {
            "id": "s29", "ch": "05", "chBadge": "무료 3D 시안 상담", "program": "엄궁쇼룸",
            "renderMode": "overlay", "fxType": "overlay_video",
            "videoPath": v_ceo_front, "videoStartSec": 5.0, "videoSpeed": 1.05,
            "ebsCaption": {"type": "main", "tag": "사전 3D 상담", "text": "도면만 챙겨 오시면 [맞춤 3D 시안]{으로} 후회 없는 입주를 돕습니다"},
            "voice": "입주 전 평면도만 편하게 챙겨 오시면 자재 실물 확인부터 3D 맞춤 설계까지 차분하게 도와드리겠습니다.",
        },
        {
            "id": "s30", "ch": "05", "chBadge": "상담 예약 안내", "program": "엄궁쇼룸",
            "renderMode": "overlay", "fxType": "overlay_video",
            "videoPath": v_rm1_b, "videoStartSec": 0.5, "videoSpeed": 1.0,
            "ebsCaption": {"type": "main", "tag": "상담 예약", "text": "아래 [더보기·고정 댓글] 링크{로} 엄궁 쇼룸 상담을 예약하세요"},
            "voice": "자세한 상담 예약은 아래 설명란과 고정 댓글 링크를 확인해 주세요.",
        },
        {
            "id": "s31", "ch": "05", "chBadge": "", "hideChrome": True,
            "renderMode": "full", "fxType": "ebs_endcard", "fixedDur": 5.00,
            "logoPath": real_logo,
            "brandName": "우진토탈하우징 (우진인테리어디자인)",
            "phone": "051-311-0141",
            "address": "부산 사상구 강변대로 570, D동 7호 (엄궁동 1층 건자재 · 2층 쇼룸)",
            "hours": "평일 08:30~18:00  |  토 08:30~16:00  |  부산·경남·울산 전 지역",
            "cta": "엄궁 신축 입주 전 · 무료 3D 설계 & 쇼룸 상담",
            "sfxCue": {"kind": "ui_tick", "offsetSec": 0.15},
            "voice": "감사합니다. 우진토탈하우징이었습니다.",
        },
    ]

    for sc in scenes:
        sc["styleMode"] = "ebs"
        sc["logoPath"] = real_logo
    return scenes


def make_thumbnails(out_dir: Path) -> None:
    """Create clean editorial A/B thumbnails (zero 1mm claims, mobile-legible, 0 API cost)."""
    hero_path = DR_ULSAN / "KakaoTalk_20261203_154008185_03.jpg"
    hero_b_path = DR_ULSAN / "KakaoTalk_20261203_154010397.jpg"
    f_badge = _font(30, True)
    f_big = _font(84, True)
    f_sub = _font(36, True)

    configs = [
        (
            out_dir / "thumbnail_v5_16x9.png",
            hero_path,
            "엄궁 신축 입주 전 필독 · 울산 우미린 34평",
            "신축 입주 후회 TOP 4",
            "시안 12개로 끝냈습니다",
            (255, 196, 54),
        ),
        (
            out_dir / "thumbnail_v5_B_16x9.png",
            hero_b_path,
            "설계만 3개월 · 엄궁동 직영 쇼룸",
            "무옵션 34평 신축",
            "이렇게 바꾸면 후회 ZERO",
            (255, 130, 70),
        ),
    ]
    for out_p, src_p, badge, line1, line2, accent in configs:
        im = _fit_cover(Image.open(src_p).convert("RGB"), 1280, 720)
        # Left dark gradient scrim for crisp mobile readability (right 50% stays bright real room)
        ov = Image.new("RGBA", (1280, 720), (0, 0, 0, 0))
        odr = ImageDraw.Draw(ov)
        for x in range(860):
            alpha = int(215 * (1.0 - (x / 860.0) ** 1.35))
            odr.line([(x, 0), (x, 720)], fill=(14, 18, 26, alpha))
        comp = Image.alpha_composite(im.convert("RGBA"), ov).convert("RGB")
        dr = ImageDraw.Draw(comp)

        # Top badge
        tb = dr.textbbox((0, 0), badge, font=f_badge)
        bw = tb[2] - tb[0] + 34
        dr.rectangle((56, 62, 56 + bw, 114), fill=(240, 85, 60))
        dr.text((73, 73), badge, fill=(255, 255, 255), font=f_badge)

        # Big 2-line title with crisp outline
        def _draw_outline(xy, txt, font, fill):
            x0, y0 = xy
            for dx, dy in ((-3, 0), (3, 0), (0, -3), (0, 3), (-2, -2), (2, 2), (-2, 2), (2, -2)):
                dr.text((x0 + dx, y0 + dy), txt, fill=(10, 12, 16), font=font)
            dr.text((x0, y0), txt, fill=fill, font=font)

        _draw_outline((56, 178), line1, f_big, (255, 255, 255))
        _draw_outline((56, 290), line2, f_big, accent)

        # Bottom sub strip (leaving bottom-right 03:00 duration area empty)
        dr.rectangle((56, 434, 620, 440), fill=accent)
        _draw_outline((56, 464), "우진토탈하우징 · 3D 맞춤 설계·시공", f_sub, (242, 244, 248))
        comp.save(out_p, quality=95)


def make_qa_contact_sheet(final_mp4: Path, scenes: list[dict[str, Any]], out_png: Path) -> None:
    picks = ["s01", "s03", "s05", "s06", "s11", "s15", "s19", "s26", "s31"]
    smap = {sc["id"]: sc for sc in scenes}
    tw, th = 640, 360
    sheet = Image.new("RGB", (tw * 3, th * 3), (18, 18, 22))
    dr = ImageDraw.Draw(sheet)
    lf = _font(22, True)
    tmp_dir = OUT_DIR / "_cache" / "qa_frames"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    for idx, sid in enumerate(picks):
        sc = smap.get(sid)
        if not sc:
            continue
        fp = tmp_dir / f"{sid}.png"
        if sid == "s31":
            run_ffmpeg(["-y", "-sseof", "-2.2", "-i", str(final_mp4), "-frames:v", "1", "-vf", f"scale={tw}:{th}", str(fp)], desc=f"qa_{sid}")
        else:
            ts = float(sc["sceneStartGlobal"]) + float(sc["durationSec"]) * 0.50
            run_ffmpeg(["-y", "-ss", f"{ts:.2f}", "-i", str(final_mp4), "-frames:v", "1", "-vf", f"scale={tw}:{th}", str(fp)], desc=f"qa_{sid}")
        if fp.exists():
            im = Image.open(fp).convert("RGB")
            r, c = divmod(idx, 3)
            sheet.paste(im, (c * tw, r * th))
            dr.rectangle((c * tw, r * th, c * tw + 165, r * th + 32), fill=(0, 0, 0))
            dr.text((c * tw + 8, r * th + 5), f"{sid} · CH{sc['ch']}", fill=(255, 220, 90), font=lf)
    sheet.save(out_png)


def build_upload_info(chapters: list[dict[str, Any]], total_sec: float, metrics: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    title = "신축 아파트 입주 후 가장 많이 후회하는 4가지 (부산 엄궁 신축 필독 · 울산 우미린 34평 실물)"
    chap_lines = "\n".join(f"{c['timestamp']} {c['title']}" for c in chapters)
    raw_desc = f"""새 아파트에 들어왔는데 입주 반년 만에 '이사 전에 꼭 할 걸' 후회하는 4가지 포인트, 알고 계신가요?
설계 기간만 3개월, 3D 시안만 12개를 만들며 고객과 끝까지 소통한 울산 다운2 우미린더시그니처 34평 실제 입주 시공 사례로 신축 무옵션 인테리어의 정답을 정리해 드립니다.

특히 2027년 입주 예정인 부산 사상구 엄궁 더샵 리오몬트, 엄궁역 트라비스 하늘채 등 엄궁 신축 아파트 입주 예정자분들은 단지에서 차로 3~5분 거리인 엄궁동 우진토탈하우징 (우진인테리어디자인) 1층 건자재 매장과 2층 인테리어 쇼룸에서 자재를 직접 보고 3D 시안으로 미리 비교해 보실 수 있습니다.

[타임라인 챕터]
{chap_lines}

[울산 우미린더시그니처 34평 실제 시공 후기 3편]
- 무옵션 34평 거실(LX 디아망·실링팬·조명)·주방(냉장고장·카페장·팬트리)·안방 긴 붙박이장: https://blog.naver.com/woojin0141/224442826571
- 좁은 아이방 맞춤가구 리바트 더룸 솔루션 1편: https://blog.naver.com/woojin0141/224450162605
- 좁은 아이방 맞춤가구 리바트 더룸 솔루션 2편: https://blog.naver.com/woojin0141/224499422184

---
▶ 무료 견적 · 엄궁동 2층 쇼룸 상담 예약
https://woojin-total-housing.pages.dev/?utm_source=youtube&utm_medium=longform#reservation
▶ 대표전화 (부산·경남·울산 시공 & 1층 건자재 도소매): 051-311-0141
▶ 위치: 부산 사상구 강변대로 570, D동 7호 (평일 08:30~18:00 / 토 08:30~16:00)
---

#우진토탈하우징 #엄궁더샵리오몬트 #신축아파트인테리어 #울산우미린더시그니처 #부산인테리어"""

    clean_desc, kept_tags = enforce_hashtag_hygiene(raw_desc, platform="youtube", max_tags=5, require_shorts_tag=False)
    qg = run_youtube_quality_gate(title, clean_desc, slug="ulsan-umirin-eomgung-v5-3min", is_longform=True)
    desc_final = qg["description"].replace("utm_medium=shorts", "utm_medium=longform")

    # Permanent guard against misleading unit claims
    misleading_pat = re.compile(r"(?:1\s*mm|0\s*mm|1\s*밀리|0\s*밀리|오차\s*ZERO)", re.IGNORECASE)
    if misleading_pat.search(qg["title"] + "\n" + desc_final):
        raise ValueError("Misleading absolute-unit claim detected in metadata!")

    info_txt = f"""========================================================
우진토탈하우징 (우진인테리어디자인) 3분 롱폼 v5.3 EBS 방송 스타일 (2026-12-27)
========================================================

[최종 영상] {OUT_DIR / 'ulsan-umirin-eomgung-v5-3min_16x9.mp4'}
[대표 썸네일 A안] {OUT_DIR / 'thumbnail_v5_16x9.png'}
[비교 썸네일 B안] {OUT_DIR / 'thumbnail_v5_B_16x9.png'}
[규격·품질] 1920x1080 30fps · {_fmt_ts(total_sec)} ({total_sec:.2f}초) · {metrics['avg_bitrate_mbps']:.2f} Mbps · {metrics['file_size_mb']:.1f} MB
[공통 품질 게이트] PASS | 오타교정 {len(qg['typo_fixes'])}건 · 구문구제거 {len(qg['legacy_removed'])}건 · 태그 {len(kept_tags)}/5개

[유튜브 추천 제목]
{qg['title']}

[유튜브 설명란]
{desc_final}

[고정 댓글 추천]
엄궁 더샵 리오몬트·엄궁 신축 입주를 앞두고 계신가요? 희망 평형(예: 84A·34평)과 가장 고민되는 공간(주방·팬트리·드레스룸·아이방)을 댓글로 남겨주시면 엄궁동 우진토탈하우징 (우진인테리어디자인) 2층 쇼룸에서 3D 맞춤 해결 방향을 안내해 드립니다.
▶ 무료 실측·2층 쇼룸 예약: https://woojin-total-housing.pages.dev/?utm_source=youtube&utm_medium=longform#reservation | 대표전화 051-311-0141
"""
    return info_txt, qg


def main() -> None:
    parser = argparse.ArgumentParser(description="우진토탈하우징 v5.3 울산 우미린 · 엄궁 신축 유입 3분 롱폼")
    parser.add_argument("--preview-only", action="store_true", help="전 컷 1프레임 초고속 검수 시트 생성 (약 10초, API 0원)")
    parser.add_argument("--skip-encode", action="store_true", help="기존 마스터 MP4 재사용")
    args = parser.parse_args()

    load_all_env()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    cache_dir = OUT_DIR / "_cache"
    tts_cache_dir = cache_dir / "tts_cache"
    pad_tts_dir = cache_dir / "tts_padded"
    clips_cache_dir = cache_dir / "clips_cache"
    for d in (tts_cache_dir, pad_tts_dir, clips_cache_dir):
        d.mkdir(parents=True, exist_ok=True)

    print("[1/6] 울산 우미린 · 엄궁 신축 유입 v5.3 스토리보드 및 16:9 컴포지트 자산 준비 중...")
    scenes = build_ulsan_eomgung_storyboard()

    # Permanent anti-misleading-unit guard on ALL captions, voices, bumpers, callouts
    misleading_pat = re.compile(r"(?:1\s*mm|0\s*mm|1\s*밀리|0\s*밀리|오차\s*ZERO)", re.IGNORECASE)
    for sc in scenes:
        blob = json.dumps(sc, ensure_ascii=False)
        if misleading_pat.search(blob):
            raise ValueError(f"[SAFETY GUARD] Misleading unit claim found in scene {sc['id']}!")

    if args.preview_only:
        print("[PREVIEW-ONLY] 31개 컷 1프레임 초고속 시각 검수 시트 생성 (API 호출 0건)...")
        prev_dir = cache_dir / "preview_frames"
        prev_dir.mkdir(parents=True, exist_ok=True)
        for sc in scenes:
            sc["durationSec"] = float(sc.get("fixedDur") or 4.5)
            sc["sceneStartGlobal"] = 0.0
            sc["totalVideoSec"] = 180.0
            sc["fps"] = FPS
            sc["outMp4"] = str(clips_cache_dir / f"{sc['id']}_prev.mp4")
        manifest_path = cache_dir / "preview_manifest.json"
        manifest_path.write_text(json.dumps({"ffmpegExe": FFMPEG, "tmpDir": str(cache_dir), "scenes": scenes}, ensure_ascii=False, indent=2), encoding="utf-8")
        subprocess.run([
            "node", str(HERE / "ae_vfx_renderer.mjs"),
            "--manifest", str(manifest_path), "--ffmpeg", FFMPEG,
            "--preview-dir", str(prev_dir), "--port", "9381",
        ], check=True)

        # Build 2 contact sheets (s01..s16 and s17..s31)
        tw, th = 480, 270
        lf = _font(22, True)
        for s_idx, chunk in enumerate((scenes[:16], scenes[16:]), start=1):
            cols, rows = 4, 4
            sheet = Image.new("RGB", (tw * cols, th * rows), (20, 20, 24))
            dr = ImageDraw.Draw(sheet)
            for i, sc in enumerate(chunk):
                fp = prev_dir / f"{sc['id']}.jpg"
                if not fp.exists():
                    fp = prev_dir / f"{sc['id']}.png"
                if fp.exists():
                    im = Image.open(fp).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
                    r, c = divmod(i, cols)
                    sheet.paste(im, (c * tw, r * th))
                    dr.rectangle((c * tw, r * th, c * tw + 150, r * th + 30), fill=(0, 0, 0))
                    dr.text((c * tw + 8, r * th + 5), f"{sc['id']} CH{sc['ch']}", fill=(255, 225, 90), font=lf)
            out_s = OUT_DIR / f"preview_sheet_{s_idx:02d}.jpg"
            sheet.save(out_s, quality=88)
            print(f"  -> {out_s}")
        make_thumbnails(OUT_DIR)
        print("[PREVIEW-ONLY DONE] preview_sheet_01.jpg, preview_sheet_02.jpg, thumbnail A/B 생성 완료!")
        return

    print(f"[2/6] Gemini TTS 1.08x 합성 + 영구 해시 캐시 확인...")
    raw_wav_map: dict[str, Path] = {}
    to_synth: list[dict[str, Any]] = []
    for sc in scenes:
        vtxt = (sc.get("voice") or "").strip()
        if not vtxt:
            continue
        vhash = _sha1({"voice": vtxt, "speed": VOICE_SPEED, "speaker": "Kore"})
        cwav = tts_cache_dir / f"{sc['id']}_{vhash}.wav"
        if cwav.exists() and cwav.stat().st_size > 4000:
            raw_wav_map[sc["id"]] = cwav
        else:
            to_synth.append({"id": sc["id"], "voice": vtxt, "cache_target": cwav})

    print(f"  -> TTS 캐시 적중: {len(raw_wav_map)}컷 | 신규 합성: {len(to_synth)}컷")
    if to_synth:
        tmp_tts = cache_dir / "tts_tmp_batch"
        if tmp_tts.exists():
            shutil.rmtree(tmp_tts)
        tmp_tts.mkdir(parents=True, exist_ok=True)
        for i in range(0, len(to_synth), 8):
            chunk = to_synth[i:i + 8]
            items = [{"id": x["id"], "voice": x["voice"]} for x in chunk]
            batch_out = synth_gemini_tts_voices(
                items,
                tmp_tts,
                fmt="viral_story_letterbox",
                voice_name="Kore",
                lead_pad_sec=0.05,
                tail_pad_sec=0.0,
                speed_factor=VOICE_SPEED,
            )
            for x in chunk:
                val = batch_out[x["id"]]
                src_w = val[0] if isinstance(val, tuple) else val
                shutil.copy2(src_w, x["cache_target"])
                raw_wav_map[x["id"]] = x["cache_target"]

    # ===== 10% SLOWER VOICE (atempo=0.90) + ZERO-CUTOFF AUDIO GATE (v5.5) =====
    SLOW_TEMPO = 0.90           # 10% slower than 1.08x -> ~0.97x calm broadcast pace (0 API cost!)
    BREATH_PAD_AFTER = 0.45     # Generous 0.45s breath pause after every sentence so speech NEVER cuts off!
    pad_tts_slow_dir = cache_dir / "tts_padded_slow90"
    pad_tts_slow_dir.mkdir(parents=True, exist_ok=True)

    scene_audio_map: dict[str, Path] = {}
    for sc in scenes:
        sid = sc["id"]
        if sc.get("fixedDur"):
            dur = float(sc["fixedDur"])
            if sid in raw_wav_map:
                out_w = pad_tts_slow_dir / f"{sid}.wav"
                run_ffmpeg([
                    "-y", "-i", str(raw_wav_map[sid]),
                    "-af", f"atempo={SLOW_TEMPO:.4f},apad=whole_dur={dur:.4f},atrim=0:{dur:.4f}",
                    "-ac", "1", "-ar", str(SR), str(out_w),
                ], desc=f"slow_{sid}")
                scene_audio_map[sid] = out_w
            sc["durationSec"] = dur
        elif sid in raw_wav_map:
            # 1) Apply 10% slower tempo first (NEVER trim speech!)
            slow_raw = pad_tts_slow_dir / f"{sid}_raw.wav"
            run_ffmpeg([
                "-y", "-i", str(raw_wav_map[sid]),
                "-af", f"atempo={SLOW_TEMPO:.4f}",
                "-ac", "1", "-ar", str(SR), str(slow_raw),
            ], desc=f"slowraw_{sid}")
            v_slow = _read_wav_mono_48k(slow_raw)
            slow_dur = len(v_slow) / float(SR)
            # 2) Append generous 0.45s silence breath pause (NEVER max_dur cut!)
            out_w = pad_tts_slow_dir / f"{sid}.wav"
            target_dur = round(slow_dur + BREATH_PAD_AFTER, 3)
            run_ffmpeg([
                "-y", "-i", str(slow_raw),
                "-af", f"apad=pad_dur={BREATH_PAD_AFTER:.3f}",
                "-ac", "1", "-ar", str(SR), str(out_w),
            ], desc=f"pad_{sid}")
            # PERMANENT ZERO-CUTOFF AUDIO GATE: verify tail 0.25s is clean silence & no truncation!
            v_pad = _read_wav_mono_48k(out_w)
            pad_dur = len(v_pad) / float(SR)
            tail_rms = float(np.sqrt(np.mean(v_pad[-int(0.25 * SR):] ** 2)))
            assert pad_dur >= slow_dur + 0.40, f"[AUDIO CUTOFF GATE FAIL] {sid}: pad={pad_dur:.2f}s < raw={slow_dur:.2f}s+0.40s"
            assert tail_rms < 0.005, f"[AUDIO TAIL GATE FAIL] {sid}: tail_rms={tail_rms:.5f} (speech cut off!)"
            scene_audio_map[sid] = out_w
            sc["durationSec"] = round(pad_dur, 3)
        else:
            sc["durationSec"] = float(sc.get("fixedDur", 1.90))

    total_sec = sum(sc["durationSec"] for sc in scenes)

    cum = 0.0
    chapters, act_times, seen_ch = [], [], set()
    to_render_ids: list[str] = []
    for sc in scenes:
        sc["sceneStartGlobal"] = round(cum, 3)
        sc["totalVideoSec"] = round(total_sec, 3)
        sc["fps"] = FPS
        clip_key = _sha1({
            k: v for k, v in sc.items()
            if k not in ("outMp4", "sceneStartGlobal", "totalVideoSec", "voice", "sfxCue")
        })
        clip_path = clips_cache_dir / f"{sc['id']}_{clip_key}.mp4"
        sc["outMp4"] = str(clip_path)
        cached_dur = _probe_mp4_dur(clip_path)
        if cached_dur <= 0.1 or abs(cached_dur - float(sc["durationSec"])) > 0.15:
            if clip_path.exists():
                clip_path.unlink(missing_ok=True)
            to_render_ids.append(sc["id"])
        if sc["ch"] not in seen_ch:
            seen_ch.add(sc["ch"])
            act_times.append(cum)
            chapters.append({"num": sc["ch"], "timestamp": _fmt_ts(cum), "startSec": round(cum, 2), "title": sc.get("chTitle", f"Chapter {sc['ch']}")})
        cum += sc["durationSec"]
    while len(act_times) < 5:
        act_times.append(total_sec * 0.85)

    vid_sec = sum(sc["durationSec"] for sc in scenes if sc["renderMode"] == "overlay")
    still_durs = [sc["durationSec"] for sc in scenes if sc["renderMode"] != "overlay"]
    vid_ratio = vid_sec / total_sec

    # ===== PERMANENT RECURRENCE-PREVENTION HARD GATES (v5.4) =====
    # Gate 1: Real video ratio >= 40.0%
    assert vid_ratio >= 0.40, f"[GATE FAIL] Real video ratio {vid_ratio*100:.1f}% < 40.0%"
    # Gate 2: Max still cut <= 11.0s (NEVER truncate narration with hard 5.45s trim!)
    assert max(still_durs) <= 11.00, f"[GATE FAIL] Max still duration {max(still_durs):.2f}s > 11.00s"
    # Gate 3: Consecutive static parallax cuts <= 3 (excludes motion slider_wipe / bumper / endcard)
    consec_p, max_consec_p = 0, 0
    for sc in scenes:
        if sc["fxType"] == "parallax":
            consec_p += 1
            max_consec_p = max(max_consec_p, consec_p)
        else:
            consec_p = 0
    assert max_consec_p <= 3, f"[GATE FAIL] Consecutive static parallax cuts {max_consec_p} > 3"
    # Gate 4: Schema validation for slider_wipe & ebsCallout
    for sc in scenes:
        if sc["fxType"] == "slider_wipe":
            assert sc.get("leftImagePath") and sc.get("rightImagePath"), f"[GATE FAIL] {sc['id']} slider_wipe missing leftImagePath/rightImagePath"
        if sc.get("ebsCallout"):
            c = sc["ebsCallout"]
            assert isinstance(c.get("target"), list) and isinstance(c.get("labelPos"), list) and c.get("title"), f"[GATE FAIL] {sc['id']} invalid ebsCallout schema"
        # Gate 5: Source video remaining duration >= scene duration (prevents concat drift forever!)
        if sc["renderMode"] == "overlay":
            src_dur = _probe_mp4_dur(Path(sc["videoPath"]))
            rem = (src_dur - float(sc.get("videoStartSec", 0.0))) / float(sc.get("videoSpeed", 1.0))
            assert rem >= float(sc["durationSec"]) - 0.05, (
                f"[GATE FAIL] {sc['id']} source video too short: rem={rem:.2f}s < dur={sc['durationSec']:.2f}s ({Path(sc['videoPath']).name})"
            )
    print(f"  -> 확정 러닝타임: {total_sec:.2f}s ({_fmt_ts(total_sec)}) | 실물 영상 비중: {vid_sec:.1f}s ({vid_ratio*100:.1f}%) | 연속 정지 최대: {max_consec_p}컷 | 정지 최대: {max(still_durs):.2f}s [ALL 5 PRE-GATES PASS]")

    print(f"[3/6] EBS 방송 스타일 30fps 렌더링 (캐시 적중 {len(scenes)-len(to_render_ids)}/{len(scenes)}컷 · 신규 {len(to_render_ids)}컷)...")
    if to_render_ids:
        manifest_path = cache_dir / "ae_manifest.json"
        manifest_path.write_text(json.dumps({"ffmpegExe": FFMPEG, "tmpDir": str(cache_dir), "scenes": scenes}, ensure_ascii=False, indent=2), encoding="utf-8")
        for b_idx in range(0, len(to_render_ids), 6):
            batch_ids = to_render_ids[b_idx:b_idx + 6]
            for attempt in range(1, 3):
                # Skip any scenes already completed cleanly on previous attempt
                pending = [
                    sid for sid in batch_ids
                    if _probe_mp4_dur(Path(next(s["outMp4"] for s in scenes if s["id"] == sid))) < 0.5
                ]
                if not pending:
                    break
                try:
                    subprocess.run([
                        "node", str(HERE / "ae_vfx_renderer.mjs"),
                        "--manifest", str(manifest_path), "--ffmpeg", FFMPEG,
                        "--workers", "2", "--port", str(9391 + b_idx + attempt * 50), "--only", ",".join(pending),
                    ], check=True, timeout=150)
                    break
                except subprocess.TimeoutExpired:
                    print(f"  [AUTO-RECOVER] Chrome batch timeout (attempt {attempt}/2) -> retrying remaining clips cleanly...")

    final_mp4 = OUT_DIR / "ulsan-umirin-eomgung-v5-3min_16x9.mp4"
    if not (args.skip_encode and final_mp4.exists() and final_mp4.stat().st_size > 150 * 1024 * 1024):
        print("[4/6] 4막 다큐멘터리 BGM 자동 덕킹 + SFX 마스터 오디오 믹싱 중...")
        n_total = int(round(total_sec * SR))
        voice_buf = np.zeros(n_total, dtype=np.float32)
        sfx_buf = np.zeros(n_total, dtype=np.float32)
        sfx_cache = {k: _make_sfx(k) for k in ("sub_swish", "laser_scan", "ui_tick", "slider_sweep")}

        for sc in scenes:
            i0 = int(round(sc["sceneStartGlobal"] * SR))
            if sc["id"] in scene_audio_map:
                v = _read_wav_mono_48k(scene_audio_map[sc["id"]])
                pk = float(np.max(np.abs(v))) if len(v) else 0.0
                if pk > 1e-4:
                    v = v * (0.86 / pk)
                end = min(n_total, i0 + len(v))
                voice_buf[i0:end] += v[:end - i0]
            cue = sc.get("sfxCue")
            if cue and cue["kind"] in sfx_cache:
                si0 = int(round((sc["sceneStartGlobal"] + float(cue.get("offsetSec", 0.0))) * SR))
                s_arr = sfx_cache[cue["kind"]]
                send = min(n_total, si0 + len(s_arr))
                if si0 < n_total and send > si0:
                    sfx_buf[si0:send] += s_arr[:send - si0] * 0.40

        bgm_l, bgm_r = synth_4act_documentary_bgm(total_sec, act_times)
        # Normalize BGM cleanly to peak 0.88 so warm broadcast piano/guitar bed is clearly audible!
        bgm_pk = max(float(np.max(np.abs(bgm_l))), float(np.max(np.abs(bgm_r))), 1e-4)
        bgm_l = bgm_l * (0.88 / bgm_pk)
        bgm_r = bgm_r * (0.88 / bgm_pk)
        abs_v = np.abs(voice_buf)
        win = int(0.32 * SR)
        v_env = np.convolve(abs_v, np.ones(win, dtype=np.float32) / float(win), mode="same")
        # Broadcast-grade ducking: clearly audible warm BGM under speech (-13~-14 dB) & swells smoothly in pauses!
        duck = np.where(v_env > 0.015, 0.36, 0.78).astype(np.float32)
        duck = np.convolve(duck, np.ones(int(0.28 * SR), dtype=np.float32) / float(int(0.28 * SR)), mode="same")

        mix_l = voice_buf * 0.94 + bgm_l * duck * 0.52 + sfx_buf * 0.85
        mix_r = voice_buf * 0.94 + bgm_r * duck * 0.52 + sfx_buf * 0.85
        peak = max(float(np.max(np.abs(mix_l))), float(np.max(np.abs(mix_r))), 1e-4)
        if peak > 0.94:
            mix_l *= 0.94 / peak
            mix_r *= 0.94 / peak
        master_wav = cache_dir / "master_mix_48k.wav"
        _write_stereo_wav(master_wav, mix_l, mix_r)

        print("[5/6] 31개 컷 병합 및 bt709 고화질 마스터 인코딩 (>= 7.0 Mbps, >= 150 MB)...")
        concat_txt = cache_dir / "concat.txt"
        concat_txt.write_text("\n".join(f"file '{Path(sc['outMp4']).as_posix()}'" for sc in scenes) + "\n", encoding="utf-8")
        run_ffmpeg([
            "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt),
            "-i", str(master_wav), "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "libx264", "-preset", "medium", "-pix_fmt", "yuv420p",
            "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-b:v", "8200k", "-minrate", "7400k", "-maxrate", "10M", "-bufsize", "20M",
            "-x264-params", "nal-hrd=vbr",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-movflags", "+faststart", "-shortest", str(final_mp4),
        ], desc="final_ulsan_eomgung_v5")

    size_bytes = final_mp4.stat().st_size
    size_mb = size_bytes / (1024 * 1024)
    actual_mp4_dur = _probe_mp4_dur(final_mp4)
    avg_mbps = (size_bytes * 8.0) / (max(1.0, actual_mp4_dur) * 1_000_000.0)
    print(f"  -> 최종 마스터 완료: {final_mp4.name} | {size_mb:.2f} MB | 실측 {actual_mp4_dur:.2f}s (목표 {total_sec:.2f}s) | {avg_mbps:.2f} Mbps")
    if abs(actual_mp4_dur - total_sec) > 0.60:
        raise RuntimeError(f"FINAL MP4 DURATION DRIFT GATE FAIL: actual={actual_mp4_dur:.2f}s vs expected={total_sec:.2f}s")

    print("[6/6] 썸네일 A/B, 품질 게이트, 9컷 QA 시트 생성 및 구글 드라이브 동기화...")
    make_thumbnails(OUT_DIR)
    metrics = {
        "total_sec": round(total_sec, 2),
        "total_cuts": len(scenes),
        "live_video_cuts": sum(1 for sc in scenes if sc["renderMode"] == "overlay"),
        "live_video_sec": round(vid_sec, 2),
        "live_video_ratio_pct": round(vid_ratio * 100.0, 1),
        "max_still_sec": round(max(still_durs), 2),
        "voice_speed": round(VOICE_SPEED * SLOW_TEMPO, 2),
        "sentence_pad_sec": BREATH_PAD_AFTER,
        "file_size_mb": round(size_mb, 2),
        "avg_bitrate_mbps": round(avg_mbps, 2),
    }
    info_txt, qgate_res = build_upload_info(chapters, total_sec, metrics)
    (OUT_DIR / "upload_info.txt").write_text(info_txt, encoding="utf-8")
    (OUT_DIR / "storyboard.json").write_text(json.dumps({
        "ok": True, "version": "v5.3_ulsan_eomgung_ebs", "title": qgate_res["title"],
        "video": str(final_mp4), "metrics": metrics, "qualityGate": qgate_res, "chapters": chapters,
        "scenes": [{"id": sc["id"], "ch": sc["ch"], "renderMode": sc["renderMode"], "fxType": sc["fxType"],
                    "startSec": sc["sceneStartGlobal"], "durationSec": sc["durationSec"], "voice": sc.get("voice", "")} for sc in scenes],
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    make_qa_contact_sheet(final_mp4, scenes, OUT_DIR / "qa_contact_sheet.png")

    for dst_dir in (DRIVE_UPLOAD_DIR, DRIVE_HANDOFF_DIR):
        try:
            dst_dir.mkdir(parents=True, exist_ok=True)
            for fname in (
                "ulsan-umirin-eomgung-v5-3min_16x9.mp4",
                "thumbnail_v5_16x9.png", "thumbnail_v5_B_16x9.png",
                "upload_info.txt", "storyboard.json", "qa_contact_sheet.png",
            ):
                sf = OUT_DIR / fname
                if sf.exists():
                    shutil.copy2(sf, dst_dir / fname)
            print(f"  [DRIVE SYNC] Copied -> {dst_dir}")
        except Exception as e:
            print(f"  [WARN] Drive sync failed ({dst_dir}): {e}")

    print("\n================ v5.3 ULSAN-EOMGUNG QA SUMMARY ================")
    print(json.dumps({"metrics": metrics, "qualityGate_ok": qgate_res["ok"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
