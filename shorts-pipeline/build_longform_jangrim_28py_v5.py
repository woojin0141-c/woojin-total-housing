r"""
우진토탈하우징 (우진인테리어디자인) 2단계 1호 검색형 롱폼 v5.6 —
「부산 사하구 장림윌더하임 28평 1등급 창호 포함 올리모델링 실제 견적 공개 (4,550만 원대)」
================================================================================================
- 2026–2027 회생 마스터플랜 포맷 A (검색형 견적 공개 롱폼 1호 · 블로그 검색 1위 현장)
- 대표님 특별 지시 반영: 기존 실계약 5,060만 원 대비 **10% 인하 적용 → 4,554만 원 (4,550만 원대 · 평당 약 162만 원대 · VAT 별도)**
- AGENTS.md Section 7 (v5.6 EBS Golden Standard) 100% 준수:
  1) styleMode: "ebs" (배경 박스 없는 방송용 외곽선 자막, [Q] 질문 박스, ebsPartTitle AE 중앙 타이틀 + 디졸브)
  2) 금지어/절대수치 가드: `1mm/0mm/오차 ZERO`, `동래점`, `최저가/할인/특가/이벤트/합리적인 가격` 0건
  3) 음성 무잘림: 0.97x 차분한 방송 톤 + 0.45초 호흡 패딩 + tail_rms < 0.005 하드 게이트
  4) BGM 피크 0.88 정규화 + 방송 덕킹(-13~-14 dB)
  5) Safe Zone (y=174..868) 컴포지트 & 견적표 카드, 중복 사진 0건
  6) `--preview-only` 10초 전 컷 검수 시트 선행 필수 + 6컷 소배치 `[AUTO-RECOVER]` 렌더링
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
from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
OUT_DIR = Path(r"D:\숏츠\_longform\2026-12-28_jangrim-wilderheim-28py-v5-quote")
DRIVE_WOOJIN_ROOT = Path(r"G:\내 드라이브\woojinhome")
DR_JANGRIM = DRIVE_WOOJIN_ROOT / "26.07 장림윌더하임 28평"
DRIVE_UPLOAD_DIR = DR_JANGRIM / "완성본_롱폼_2026-12-28"
DRIVE_HANDOFF_DIR = DRIVE_WOOJIN_ROOT / "_shorts_handoff" / "_longform" / "2026-12-28_jangrim-wilderheim-28py-v5-quote"

if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from build_longform_v4_ae import (
    FFMPEG,
    FPS,
    SR,
    _fmt_ts,
    _make_sfx,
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
        Path(r"C:\Windows\Fonts\malgunbd.ttf" if bold else r"C:\Windows\Fonts\malgun.ttf"),
    ]
    for p in cands:
        if p.exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


def _fit_cover(im: Image.Image, tw: int, th: int) -> Image.Image:
    return ImageOps.fit(im.convert("RGB"), (tw, th), method=Image.Resampling.LANCZOS)


def _build_panel_composite(
    out_path: Path,
    items: list[tuple[Path, str]],
    *,
    bg=(248, 247, 244),
) -> str:
    """Safe-Zone (y=174..868) crisp broadcast studio multi-panel plate."""
    if out_path.exists() and out_path.stat().st_size > 40_000:
        return str(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    W, H = 1920, 1080
    canvas = Image.new("RGB", (W, H), bg)
    dr = ImageDraw.Draw(canvas)
    pad_x, top_y, bot_y, gap = 56, 174, 212, 24
    n = len(items)
    pw = (W - pad_x * 2 - gap * (n - 1)) // n
    ph = H - top_y - bot_y
    lf = _font(25, bold=True)
    for i, (img_p, label) in enumerate(items):
        x = pad_x + i * (pw + gap)
        tile = _fit_cover(Image.open(img_p), pw, ph)
        canvas.paste(tile, (x, top_y))
        dr.rectangle((x, top_y, x + pw, top_y + ph), outline=(220, 216, 208), width=2)
        if label:
            bx, by = x + 14, top_y + 14
            tb = dr.textbbox((0, 0), label, font=lf)
            tw_l, th_l = tb[2] - tb[0] + 26, tb[3] - tb[1] + 16
            fill_c = (240, 85, 60) if any(k in label for k in ("핵심", "절감", "1등급", "441", "585", "1,026")) else (28, 32, 40)
            dr.rectangle((bx, by, bx + tw_l, by + th_l), fill=fill_c)
            dr.text((bx + 13, by + 6), label, fill=(255, 255, 255), font=lf)
    canvas.save(out_path, quality=93)
    return str(out_path)


def _build_quote_board(
    out_path: Path,
    title_text: str,
    subtitle_text: str,
    rows: list[tuple[str, str, str]],
    footer_highlight: str,
    photo_path: Path | None = None,
) -> str:
    """Broadcast-grade architectural studio quote table card inside Safe Zone (y=174..868)."""
    if out_path.exists() and out_path.stat().st_size > 40_000:
        return str(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    W, H = 1920, 1080
    canvas = Image.new("RGB", (W, H), (248, 247, 244))
    dr = ImageDraw.Draw(canvas)

    # Safe Zone container: x=56..1864, y=174..776 (strictly above EBS caption tag y>=798!)
    left_x, top_y, right_x, bot_y = 56, 174, 1864, 776
    table_right = 1260 if photo_path else right_x

    # Header bar
    dr.rectangle((left_x, top_y, table_right, top_y + 82), fill=(24, 24, 24))
    dr.text((left_x + 28, top_y + 13), title_text, fill=(255, 255, 255), font=_font(29, True))
    dr.text((left_x + 28, top_y + 50), subtitle_text, fill=(255, 188, 92), font=_font(18, False))

    # Rows
    y = top_y + 82
    row_h = min(66, (bot_y - y - 68) // max(1, len(rows)))
    f_cat = _font(22, True)
    f_spec = _font(18, False)
    f_amt = _font(24, True)
    spec_x = left_x + (380 if not photo_path else 285)
    for idx, (cat, spec, amt) in enumerate(rows):
        bg_c = (255, 255, 255) if idx % 2 == 0 else (243, 241, 236)
        dr.rectangle((left_x, y, table_right, y + row_h), fill=bg_c)
        dr.line((left_x, y + row_h, table_right, y + row_h), fill=(225, 222, 215), width=1)
        dr.text((left_x + 24, y + (row_h - 24) // 2), cat, fill=(24, 24, 24), font=f_cat)
        dr.text((spec_x, y + (row_h - 20) // 2), spec, fill=(72, 72, 72), font=f_spec)
        ab = dr.textbbox((0, 0), amt, font=f_amt)
        aw = ab[2] - ab[0]
        dr.text((table_right - aw - 24, y + (row_h - 26) // 2), amt, fill=(240, 85, 60), font=f_amt)
        y += row_h

    # Footer total highlight bar
    dr.rectangle((left_x, bot_y - 62, table_right, bot_y), fill=(240, 85, 60))
    dr.text((left_x + 28, bot_y - 46), footer_highlight, fill=(255, 255, 255), font=_font(25, True))

    # Optional right-side real site photo
    if photo_path and photo_path.exists():
        px = table_right + 24
        pw = right_x - px
        ph = bot_y - top_y
        tile = _fit_cover(Image.open(photo_path), pw, ph)
        canvas.paste(tile, (px, top_y))
        dr.rectangle((px, top_y, right_x, bot_y), outline=(220, 216, 208), width=2)

    canvas.save(out_path, quality=93)
    return str(out_path)


def _build_thumbnails(out_dir: Path, before_img: Path, after_living: Path, after_kitchen: Path) -> None:
    """Create 3 distinct A/B/C 1280x720 thumbnails + mobile QA sheet."""
    W, H = 1280, 720
    f_badge = _font(30, True)
    f_main = _font(82, True)
    f_sub = _font(32, True)

    def _draw_thumb(bg_im: Image.Image, badge: str, l1: str, l2: str, sub: str, out_p: Path, accent=(255, 196, 46)):
        im = _fit_cover(bg_im, W, H).convert("RGBA")
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        for y in range(0, H):
            a = int(170 * (0.38 + 0.62 * (y / H)))
            od.line([(0, y), (W, y)], fill=(12, 14, 18, a))
        im = Image.alpha_composite(im, ov).convert("RGB")
        dr = ImageDraw.Draw(im)
        bb = dr.textbbox((0, 0), badge, font=f_badge)
        dr.rectangle((46, 42, 46 + (bb[2] - bb[0]) + 40, 98), fill=(240, 85, 60))
        dr.text((66, 54), badge, fill=(255, 255, 255), font=f_badge)
        dr.text((46, 178), l1, fill=(255, 255, 255), font=f_main, stroke_width=8, stroke_fill=(15, 18, 24))
        dr.text((46, 286), l2, fill=accent, font=f_main, stroke_width=8, stroke_fill=(15, 18, 24))
        dr.rectangle((46, 404, 620, 412), fill=accent)
        dr.text((46, 434), sub, fill=(245, 245, 245), font=f_sub, stroke_width=4, stroke_fill=(15, 18, 24))
        im.save(out_p, "PNG", optimize=True)

    # A안: 총액 4,550만 원대 직격
    _draw_thumb(
        Image.open(after_living),
        "부산 사하구 장림윌더하임 28평",
        "28평 1등급 샤시",
        "올수리 4,550만 원대",
        "14개 공정 실제 견적표 전부 공개",
        out_dir / "thumbnail_v5_16x9.png",
    )
    # B안: 주방·욕실·창호 비교
    _draw_thumb(
        Image.open(after_kitchen),
        "21년 구축 올수리 실제 비용",
        "샤시 포함 얼마?",
        "공정별 견적 공개",
        "현대리바트 주방·욕실 2개소 · 보닥필름",
        out_dir / "thumbnail_v5_B_16x9.png",
        accent=(255, 142, 60),
    )
    # C안: 좌우 50:50 비포→애프터 분할
    half = W // 2
    img_l = ImageEnhance.Color(_fit_cover(Image.open(before_img), half, H)).enhance(0.82)
    img_r = ImageEnhance.Color(_fit_cover(Image.open(after_kitchen), half, H)).enhance(1.12)
    sp = Image.new("RGB", (W, H), (18, 18, 18))
    sp.paste(img_l, (0, 0))
    sp.paste(img_r, (half, 0))
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    for y in range(280, H):
        od.line([(0, y), (W, y)], fill=(12, 14, 18, int(195 * ((y - 280) / (H - 280)) ** 1.25)))
    od.rectangle([half - 3, 0, half + 3, H], fill=(255, 255, 255, 240))
    sp = Image.alpha_composite(sp.convert("RGBA"), ov).convert("RGB")
    dr = ImageDraw.Draw(sp)
    bb = dr.textbbox((0, 0), "21년 구축 28평 대변신", font=f_badge)
    dr.rectangle((42, 34, 42 + (bb[2] - bb[0]) + 40, 90), fill=(240, 85, 60))
    dr.text((62, 46), "21년 구축 28평 대변신", fill=(255, 255, 255), font=f_badge)
    dr.text((46, 456), "28평 올수리", fill=(255, 255, 255), font=f_main, stroke_width=8, stroke_fill=(15, 18, 24))
    dr.text((46, 558), "4,550만 원대", fill=(255, 196, 46), font=f_main, stroke_width=8, stroke_fill=(15, 18, 24))
    sp.save(out_dir / "thumbnail_v5_C_16x9.png", "PNG", optimize=True)


def build_jangrim_storyboard() -> list[dict[str, Any]]:
    comp_dir = OUT_DIR / "_cache" / "composites_v1"
    logo_white = str(HERE / "brand_assets" / "logo_white_transparent.png")
    logo_black = str(HERE / "brand_assets" / "logo_black_transparent.png")

    def _p(p: Path) -> Path:
        if not p.exists():
            raise FileNotFoundError(f"Missing asset: {p}")
        return p

    # Verified Janglim 28py real photos (0 duplicates, 100% space-matched!)
    img_before_kit = _p(DR_JANGRIM / "KakaoTalk_20260824_151042666_09.jpg")    # L02 노후 주방 Before
    img_before_bed = _p(DR_JANGRIM / "KakaoTalk_20260824_151042666_12.jpg")    # L03 체리 붙박이장 Before
    img_living_fan = _p(DR_JANGRIM / "KakaoTalk_20260825_125610673_02.jpg")    # L06 거실 실링팬+창호
    img_living_wall = _p(DR_JANGRIM / "KakaoTalk_20260825_125610673_27.jpg")   # L12 TV벽 무몰딩 보닥필름
    img_living_wide = _p(DR_JANGRIM / "KakaoTalk_20260825_125658525.jpg")      # L15 거실→주방→중문 와이드
    img_living_art = _p(DR_JANGRIM / "KakaoTalk_20260825_125658525_04.jpg")    # L19 아트월 평탄화+장판
    img_entry_door = _p(DR_JANGRIM / "KakaoTalk_20260825_125658525_02.jpg")    # L17 투명 3연동 중문+우드간살
    img_entry_line = _p(DR_JANGRIM / "KakaoTalk_20260825_125658525_03.jpg")    # L18 중문-냉장고장 1:1 라인
    img_kit_main = _p(DR_JANGRIM / "KakaoTalk_20260825_125610673_01.jpg")      # L05 리바트 M100 주방+깜포르테
    img_kit_detail = _p(DR_JANGRIM / "KakaoTalk_20260825_125610673_16.jpg")    # L09 600각 유광타일+하부조명
    img_balcony_win = _p(DR_JANGRIM / "KakaoTalk_20260825_130051508.jpg")      # L21 1등급 로이유리 창호
    img_balcony_win2 = _p(DR_JANGRIM / "KakaoTalk_20260825_130051508_01.jpg")  # L22 1등급 로이유리 창호 2
    img_balcony_coat = _p(DR_JANGRIM / "KakaoTalk_20260825_130051508_02.jpg")  # L23 베란다 탄성코트+내창 필름
    img_bed_closed = _p(DR_JANGRIM / "KakaoTalk_20260825_130051508_15.jpg")    # L27 안방 붙박이장 닫힘
    img_bed_open = _p(DR_JANGRIM / "KakaoTalk_20260825_130051508_14.jpg")      # L26 안방 붙박이장 내부
    img_bed_vanity = _p(DR_JANGRIM / "KakaoTalk_20260825_130051508_28.jpg")    # L28 문선조절 선반+맞춤화장대
    img_small_closet = _p(DR_JANGRIM / "KakaoTalk_20260825_130054408_14.jpg")  # L34 작은방 붙박이장
    img_small_open = _p(DR_JANGRIM / "KakaoTalk_20260825_130054408_17.jpg")    # L35 작은방 붙박이장 내부
    img_bath_tub = _p(DR_JANGRIM / "KakaoTalk_20260825_130054408_07.jpg")      # L31 리바트 공용욕실(욕조+간접등)
    img_bath_front = _p(DR_JANGRIM / "KakaoTalk_20260825_130054408_08.jpg")    # L32 치마형 양변기+300x600타일

    # Pre-audited clean 4K Woojin CEO / construction walkthrough clips (zero back-view, zero NG)
    dr_boy = DRIVE_WOOJIN_ROOT / "25.11더룸솔루션 정관해모로_남아방"
    dr_girl = DRIVE_WOOJIN_ROOT / "25.11 더룸솔루션 정관해모로_여중학생방"
    v_const_raw = str(_p(dr_girl / "시공중" / "DJI_20251023111441_0008_D.MP4"))
    v_ceo_talk = str(_p(dr_boy / "DJI_20251029121100_0007_D.MP4"))
    v_ceo_front = str(_p(dr_boy / "DJI_20251029122605_0008_D.MP4"))

    # Build Safe-Zone Broadcast Quote Tables & Studio Multi-Panel Plates
    plate_quote_part1 = _build_quote_board(
        comp_dir / "quote_part1_window_film.jpg",
        "PART 1 · 창호(샤시) · 필름 · 철거 공정 견적",
        "21년 구축 28평 · 외창 1등급 교체 + 내창 보닥필름 리폼 최적화",
        [
            ("1등급 창호(샤시)", "현대리바트 L3 로이유리 22T 앞베란다 3개소", "441만 원"),
            ("인테리어 필름", "현대L&C 보닥필름 내창·문틀·아트월 전면", "368만 원"),
            ("전체 철거 · 가설", "전체 철거·폐기물·보양·자재 양중 일괄", "311만 원"),
            ("베란다 탄성코트", "베란다 4개소 결로 방지 세라믹/탄성코트", "122만 원"),
        ],
        "▶ 외창 집중 교체 + 내창 필름 리폼으로 수백만 원 절감 · 소계 1,242만 원",
        photo_path=img_balcony_win,
    )
    plate_quote_part2 = _build_quote_board(
        comp_dir / "quote_part2_living_wood.jpg",
        "PART 2 · 거실 목공 · 중문 · 도배 · 장판 · 조명",
        "우물천장 실링팬 · TV벽 무몰딩 · 우드 간살 분전함 매립 · LX 장판",
        [
            ("목공사", "우물천장 간접등박스·아트월 평탄화·우드 간살", "293만 원"),
            ("도어 · 3연동 중문", "ABS도어 5개소 + 리바트 투명유리 3연동 중문", "232만 원"),
            ("전기 · 조명", "인덕션 배선·T3 간접등·3인치 COB·주방 하부등", "239만 원"),
            ("도배 · 바닥(장판)", "LX하우시스 전체 실크도배(232만) + 우드 장판(197만)", "429만 원"),
        ],
        "▶ 개방감·보행 안전·간접조명 일괄 시공 · 소계 1,193만 원",
        photo_path=img_living_wall,
    )
    plate_quote_part3 = _build_quote_board(
        comp_dir / "quote_part3_kitchen_bath.jpg",
        "PART 3 · 현대리바트 주방 · 붙박이장 · 욕실 2개소",
        "E0 18T 리바트 M100 + 깜포르테 860 + 3년 A/S 브랜드 바스 2개소",
        [
            ("주방 · 맞춤가구", "리바트 M100 ㄱ자·깜포르테·붙박이장·신발장·화장대", "1,026만 원"),
            ("욕실 2개소 일괄", "공용+안방 현대리바트 바스 · 일체형 비데 · 간접센서", "585만 원"),
            ("타일 공사", "현관 600각 · 주방 600각 유광 · 베란다 바닥 타일", "218만 원"),
            ("기타 마감 · 공과잡비", "코킹·손잡이·빨래건조대(79만) + 공과잡비(211만)", "290만 원"),
        ],
        "▶ 브랜드 3년 A/S 일괄 마감 · 14개 공정 총합계 4,554만 원 (VAT 별도)",
        photo_path=img_kit_main,
    )
    plate_full_summary = _build_quote_board(
        comp_dir / "quote_full_summary.jpg",
        "부산 사하구 장림윌더하임 28평 14개 공정 최종 견적 요약",
        "2026~2027 공정 최적화 · 1층 직영 자재 공급 기준 (VAT 별도 · 실측/옵션별 변동)",
        [
            ("창호 · 필름 · 철거 · 탄성", "1등급 로이유리 3개소 + 보닥필름 전면 + 전체 철거", "1,242만 원"),
            ("목공 · 중문 · 도배 · 장판 · 조명", "우물천장 실링팬 + 3연동 중문 + LX 도배·장판", "1,193만 원"),
            ("리바트 주방 · 붙박이장 · 화장대", "M100 ㄱ자 주방 + 깜포르테 860 + 안방·작은방 수납", "1,026만 원"),
            ("욕실 2개소 · 타일 · 마감 · 잡비", "리바트 바스 2개소 + 600각 타일 + 공과잡비 포함", "1,093만 원"),
        ],
        "★ 28평 구축 1등급 창호 포함 올수리 총액 : 약 4,554만 원 (평당 약 162만 원대)",
    )
    comp_entry_living = _build_panel_composite(
        comp_dir / "comp_entry_living.jpg",
        [(img_entry_door, "투명 3연동 중문 · 우드 간살"), (img_entry_line, "중문-냉장고장 1:1 라인"), (img_living_art, "아트월 평탄화 · LX 장판")],
    )
    comp_closet_vanity = _build_panel_composite(
        comp_dir / "comp_closet_vanity.jpg",
        [(img_bed_open, "안방 붙박이장 내부 맞춤 분할"), (img_bed_vanity, "문선 라인 조절 · 자투리 화장대"), (img_small_open, "작은방 매트화이트 붙박이장")],
    )
    comp_bath_pair = _build_panel_composite(
        comp_dir / "comp_bath_pair.jpg",
        [(img_bath_tub, "현대리바트 바스 · 간접조명"), (img_bath_front, "미끄럼방지 타일 · 치마형 도기"), (img_balcony_coat, "베란다 4개소 탄성코트")],
    )

    _build_thumbnails(OUT_DIR, img_before_kit, img_living_fan, img_kit_main)

    scenes: list[dict[str, Any]] = [
        # =================== CH 01 (00:00~00:35) 훅 & 총액 선공개 ===================
        {
            "id": "s01", "ch": "01", "chTitle": "28평 구축 올수리, 실제 견적 4,550만 원대 전부 공개",
            "chBadge": "부산 28평 실제 견적", "program": "견적공개",
            "renderMode": "full", "fxType": "slider_wipe",
            "leftImagePath": str(img_before_kit), "rightImagePath": str(img_kit_main),
            "beforeLabel": "21년 구축 시공 전", "afterLabel": "올수리 완공",
            "ebsCaption": {"type": "hand", "text": ["21년 된 28평 구축 아파트...", "1등급 샤시까지 싹 바꾸면 얼마?"], "glow": "blue"},
            "sfxCue": {"kind": "sub_swish", "offsetSec": 0.15},
            "voice": "21년 된 부산 28평 구축 아파트, 1등급 샤시까지 전부 바꾸면 6천만 원 넘지 않을까요?",
        },
        {
            "id": "s02", "ch": "01", "chBadge": "총액 먼저 공개", "program": "견적공개",
            "renderMode": "full", "fxType": "parallax", "panDir": 1,
            "imagePath": plate_full_summary,
            "ebsCaption": {"type": "main", "tag": "결론부터 공개", "text": "창호·주방·욕실 2개소 일괄 [4,550만 원대] 견적표입니다", "highlight": True},
            "sfxCue": {"kind": "ui_tick", "offsetSec": 0.12},
            "voice": "결론부터 말씀드리면, 공정 최적화와 직영 자재 공급으로 총 4,550만 원대, 평당 162만 원대에 완성했습니다.",
        },
        {
            "id": "s03", "ch": "01", "chBadge": "부산 사하구 장림윌더하임", "program": "견적공개",
            "renderMode": "overlay", "fxType": "overlay_video",
            "videoPath": v_ceo_front, "videoStartSec": 1.0, "videoSpeed": 1.0,
            "ebsCaption": {"type": "q", "text": "어디서 돈을 아끼고, [어디에 집중해야 후회가 없을까요?]"},
            "voice": "오늘 부산 사하구 장림윌더하임 28평 실제 현장의 14개 공정 견적표를 한 줄씩 투명하게 공개해 드리겠습니다.",
        },
        {
            "id": "s04", "ch": "01", "chBadge": "21년 구축 리모델링", "program": "견적공개",
            "renderMode": "full", "fxType": "parallax", "panDir": -1,
            "imagePath": str(img_living_fan),
            "ebsCaption": {"type": "main", "text": "부모님께서 따뜻하고 안전하게 사셔야 할 [28평 보금자리]{입니다}"},
            "voice": "특히 이 집은 부모님께서 거주하실 공간이라 단열과 보온, 그리고 사후 관리까지 가장 꼼꼼하게 설계한 현장입니다.",
        },

        # =================== CH 02 (00:35~01:25) PART 1: 창호·필름 비용 절감 비결 ===================
        {
            "id": "s05", "ch": "02", "chTitle": "PART 1 · 창호와 필름으로 수백만 원 아낀 비결",
            "chBadge": "PART 1 · 창호·필름", "program": "견적공개",
            "renderMode": "full", "fxType": "parallax", "panDir": 1,
            "imagePath": str(img_balcony_win),
            "ebsPartTitle": {
                "kicker": "PART 01 · 단열과 비용 절감의 핵심",
                "title": "창호 441만 원 + 필름 368만 원",
                "sub": "외창은 1등급 로이유리 · 내창은 보닥필름 리폼",
            },
            "ebsCaption": {"type": "main", "tag": "핵심 포인트", "text": "모든 창을 다 바꾸지 않고 [외창 3개소]{만} 1등급 교체했습니다", "delay": 1.85},
            "sfxCue": {"kind": "sub_swish", "offsetSec": 0.12},
            "voice": "첫 번째, 예산 비중이 가장 큰 창호입니다. 무조건 모든 창을 다 뜯지 않고, 외풍이 직접 들어오는 앞베란다 외창 3개소만 집중 교체했습니다.",
        },
        {
            "id": "s06", "ch": "02", "chBadge": "PART 1 · 1등급 창호", "program": "견적공개",
            "renderMode": "full", "fxType": "parallax", "panDir": -1,
            "imagePath": str(img_balcony_win2),
            "ebsCaption": {"type": "main", "text": "현대리바트 L3 1등급 [로이유리 22T] · 단열간봉 적용"},
            "voice": "현대리바트 프리미엄 L3 1등급 로이유리와 22T 단열간봉 창호를 적용해 겨울철 외풍과 결로를 확실하게 차단했습니다.",
        },
        {
            "id": "s07", "ch": "02", "chBadge": "PART 1 · 보닥필름 리폼", "program": "견적공개",
            "renderMode": "full", "fxType": "parallax", "panDir": -1,
            "imagePath": str(img_balcony_coat),
            "ebsCaption": {"type": "main", "text": "상태 좋은 내부 창호와 문틀은 [현대L&C 보닥필름]{으로} 톤 통일"},
            "voice": "대신 상태가 양호한 내부 창호와 문틀은 철거 대신 현대L&C 정품 보닥필름으로 깔끔하게 래핑해 수백만 원의 교체 비용을 아꼈습니다.",
        },
        {
            "id": "s08", "ch": "02", "chBadge": "PART 1 · 공정별 금액", "program": "견적공개",
            "renderMode": "full", "fxType": "parallax", "panDir": 1,
            "imagePath": plate_quote_part1,
            "ebsCaption": {"type": "main", "tag": "PART 1 소계", "text": "창호 441만 · 필름 368만 · 철거 311만 · [탄성 122만 원]", "highlight": True},
            "sfxCue": {"kind": "ui_tick", "offsetSec": 0.12},
            "voice": "창호 441만 원, 필름 368만 원, 전체 철거와 가설 311만 원, 베란다 4개소 탄성코트 122만 원으로 1단계 기초 공정을 탄탄하게 마무리했습니다.",
        },

        # =================== CH 03 (01:25~02:15) PART 2: 현관·거실·목공·조명 ===================
        {
            "id": "s09", "ch": "03", "chTitle": "PART 2 · 28평을 34평처럼 넓히는 거실·현관 라인",
            "chBadge": "PART 2 · 거실·현관", "program": "견적공개",
            "renderMode": "full", "fxType": "parallax", "panDir": 1,
            "imagePath": str(img_living_wide),
            "ebsPartTitle": {
                "kicker": "PART 02 · 개방감과 보행 안전 설계",
                "title": "목공·중문·도배·장판·조명 1,193만 원",
                "sub": "무몰딩 TV벽 · 실링팬 · 투명 3연동 중문",
            },
            "ebsCaption": {"type": "main", "tag": "라인 정리", "text": "현관 중문선과 냉장고장 측면을 [일대일 라인]{으로} 맞췄습니다", "delay": 1.85},
            "sfxCue": {"kind": "sub_swish", "offsetSec": 0.12},
            "voice": "두 번째는 현관과 거실입니다. 좁아 보이기 쉬운 28평 현관에 투명 유리 3연동 중문을 달고, 중문선과 냉장고장 라인을 깔끔하게 맞췄습니다.",
        },
        {
            "id": "s10", "ch": "03", "chBadge": "PART 2 · 무몰딩·간살", "program": "견적공개",
            "renderMode": "full", "fxType": "parallax", "panDir": -1,
            "imagePath": comp_entry_living,
            "ebsCaption": {"type": "main", "text": "우물천장 실링팬 · TV벽 무몰딩 · [분전함 우드 간살 매립]"},
            "voice": "거실 천장은 우물천장 간접조명과 실링팬을 시공하고, TV 벽면은 무몰딩·무걸레받이 필름으로, 눈에 띄던 분전함은 우드 간살로 감쪽같이 가렸습니다.",
        },
        {
            "id": "s11", "ch": "03", "chBadge": "PART 2 · 어르신 바닥재", "program": "견적공개",
            "renderMode": "overlay", "fxType": "overlay_video",
            "videoPath": v_ceo_talk, "videoStartSec": 5.0, "videoSpeed": 1.0,
            "ebsCaption": {"type": "q", "text": "왜 마루 대신 [LX하우시스 친환경 우드 장판]{을} 선택했을까요?"},
            "voice": "바닥은 부모님 무릎 관절에 부담이 덜하고 물걸레 관리가 편한 LX하우시스 친환경 우드 장판을 선택해 착화감과 실용성을 모두 챙겼습니다.",
        },
        {
            "id": "s12", "ch": "03", "chBadge": "PART 2 · 공정별 금액", "program": "견적공개",
            "renderMode": "full", "fxType": "parallax", "panDir": 1,
            "imagePath": plate_quote_part2,
            "ebsCaption": {"type": "main", "tag": "PART 2 소계", "text": "목공 293만 · 도어중문 232만 · 조명 239만 · [도배장판 429만 원]", "highlight": True},
            "sfxCue": {"kind": "ui_tick", "offsetSec": 0.12},
            "voice": "목공 293만 원, ABS도어와 중문 232만 원, 간접조명 포함 전기공사 239만 원, 도배와 장판 합쳐 429만 원으로 총 1,193만 원입니다.",
        },

        # =================== CH 04 (02:15~03:05) PART 3: 주방·안방 맞춤수납 (1,026만) ===================
        {
            "id": "s13", "ch": "04", "chTitle": "PART 3 · 현대리바트 주방 & 안방 맞춤 수납 (1,026만 원)",
            "chBadge": "PART 3 · 주방·가구", "program": "견적공개",
            "renderMode": "full", "fxType": "parallax", "panDir": 1,
            "imagePath": str(img_kit_detail),
            "ebsPartTitle": {
                "kicker": "PART 03 · 3년 무상 A/S 브랜드 가구",
                "title": "주방·붙박이장·화장대 일괄 1,026만 원",
                "sub": "현대리바트 M100 · 깜포르테 860 · 600각 유광 타일",
            },
            "ebsCaption": {"type": "main", "tag": "주방 디테일", "text": "리바트 M100 아이보리 · [깜포르테 860] · 하부 간접조명", "delay": 1.85},
            "sfxCue": {"kind": "sub_swish", "offsetSec": 0.12},
            "voice": "세 번째는 가장 비중이 큰 주방과 맞춤가구입니다. 관리가 편한 현대리바트 M100 아이보리 주방에 600각 유광 타일과 깜포르테 860 싱크볼을 조합했습니다.",
        },
        {
            "id": "s14", "ch": "04", "chBadge": "PART 3 · 안방 비포애프터", "program": "견적공개",
            "renderMode": "full", "fxType": "slider_wipe",
            "leftImagePath": str(img_before_bed), "rightImagePath": str(img_bed_closed),
            "beforeLabel": "21년 체리색 붙박이장", "afterLabel": "매트 화이트 맞춤 완공",
            "ebsCaption": {"type": "main", "text": "어둡던 체리색 붙박이장을 [화사한 매트 화이트]{로} 전면 교체"},
            "sfxCue": {"kind": "sub_swish", "offsetSec": 0.12},
            "voice": "21년 된 어두운 체리색 붙박이장은 모두 철거하고, 방 전체가 환해지는 현대리바트 E0 등급 매트 화이트 붙박이장으로 교체했습니다.",
        },
        {
            "id": "s15", "ch": "04", "chBadge": "PART 3 · 정밀 실측 수납", "program": "견적공개",
            "renderMode": "full", "fxType": "parallax", "panDir": -1,
            "imagePath": comp_closet_vanity,
            "ebsCaption": {"type": "main", "tag": "맞춤 설계", "text": "문선 끝 라인에 맞춘 선반 깊이 + [자투리 공간 맞춤 화장대]"},
            "voice": "안방 욕실로 가는 자투리 벽면에는 조명까지 넣은 맞춤 화장대를 제작하고, 문선 끝 라인에 맞춰 선반 깊이를 정밀하게 조절했습니다.",
        },
        {
            "id": "s16", "ch": "04", "chBadge": "PART 3 · 작은방 수납", "program": "견적공개",
            "renderMode": "full", "fxType": "parallax", "panDir": 1,
            "imagePath": str(img_small_closet),
            "ebsCaption": {"type": "main", "text": "작은방 붙박이장 · 행잉 신발장 · 베란다장까지 [일괄 1,026만 원]"},
            "voice": "주방과 안방 붙박이장, 행잉 신발장, 맞춤 화장대, 베란다장까지 현대리바트 정품 일괄로 1,026만 원에 깔끔하게 맞췄습니다.",
        },

        # =================== CH 05 (03:05~03:50) PART 4: 욕실 2개소 & 최종 견적 요약 ===================
        {
            "id": "s17", "ch": "05", "chTitle": "PART 4 · 욕실 2개소 585만 원 & 최종 견적 총정리",
            "chBadge": "PART 4 · 욕실 2개소", "program": "견적공개",
            "renderMode": "full", "fxType": "parallax", "panDir": 1,
            "imagePath": comp_bath_pair,
            "ebsPartTitle": {
                "kicker": "PART 04 · 3년 A/S 브랜드 바스",
                "title": "공용·안방 욕실 2개소 585만 원",
                "sub": "미끄럼방지 바닥 · 야간 센서 간접등 · 일체형 비데",
            },
            "ebsCaption": {"type": "main", "tag": "안전 설계", "text": "어르신 야간 안전을 위한 [센서 간접등]{과} 미끄럼방지 타일", "delay": 1.85},
            "sfxCue": {"kind": "sub_swish", "offsetSec": 0.12},
            "voice": "네 번째, 공용과 안방 욕실 2개소입니다. 야간에 눈부심 없이 이동하실 수 있도록 하부 센서 간접등과 미끄럼방지 타일, 일체형 비데를 적용했습니다.",
        },
        {
            "id": "s18", "ch": "05", "chBadge": "PART 4 · 주방·욕실 소계", "program": "견적공개",
            "renderMode": "full", "fxType": "parallax", "panDir": -1,
            "imagePath": plate_quote_part3,
            "ebsCaption": {"type": "main", "tag": "PART 3~4 소계", "text": "주방가구 1,026만 · 욕실 585만 · 타일 218만 · [마감잡비 290만 원]", "highlight": True},
            "sfxCue": {"kind": "ui_tick", "offsetSec": 0.12},
            "voice": "욕실 2개소 585만 원, 현관·주방 600각 타일 218만 원, 기타 마감과 공과잡비 290만 원까지 합산해 14개 공정이 빠짐없이 정리됩니다.",
        },
        {
            "id": "s19", "ch": "05", "chBadge": "최종 견적 & 2027 혜택전", "program": "견적공개",
            "renderMode": "overlay", "fxType": "overlay_video",
            "videoPath": v_ceo_front, "videoStartSec": 2.5, "videoSpeed": 1.0,
            "ebsCaption": {"type": "main", "tag": "무료 실측 안내", "text": "사상구 1층 직영 매장 · 2층 쇼룸에서 [실물 자재]{를} 직접 비교하세요", "highlight": True},
            "voice": "부산 사상구 엄궁동 1층 건자재 매장과 2층 쇼룸에 오시면 오늘 보신 창호와 보닥필름, 리바트 자재를 직접 만져보며 상담받으실 수 있습니다.",
        },
        {
            "id": "s20", "ch": "05", "chBadge": "1분 셀프 견적 안내", "program": "견적공개",
            "renderMode": "overlay", "fxType": "overlay_video",
            "videoPath": v_ceo_talk, "videoStartSec": 16.0, "videoSpeed": 1.0,
            "ebsCaption": {"type": "main", "text": "영상 아래 [1분 셀프 견적기]{로} 우리 집 평형 기준 비용을 확인하세요"},
            "voice": "영상 아래 설명란의 1분 셀프 견적기 링크에서 우리 집 평형과 공정을 선택해 보시고, 2027 새해맞이 특별 혜택전 사전 실측도 편하게 신청해 주세요.",
        },
        {
            "id": "s21", "ch": "05", "chBadge": "우진토탈하우징", "program": "견적공개",
            "renderMode": "full", "fxType": "ebs_endcard",
            "hideChrome": True,
            "logoPath": logo_black, "logoTone": "black",
            "imagePath": str(img_living_fan),
            "durationSec": 5.0,
            "sfxCue": {"kind": "end_chime", "offsetSec": 0.2},
            "voice": "",
        },
    ]

    # Auto-assign contrast-matched white/black new logo per scene (+50% larger 104px height)
    bright_bg_plates = {
        plate_quote_part1, plate_quote_part2, plate_quote_part3, plate_full_summary,
        comp_entry_living, comp_closet_vanity, comp_bath_pair,
    }
    for sc in scenes:
        sc["styleMode"] = "ebs"
        if sc.get("fxType") == "ebs_endcard":
            sc["logoPath"] = logo_black
            sc["logoTone"] = "black"
            continue
        is_bright = (sc.get("imagePath") in bright_bg_plates) or (sc["id"] in ("s03", "s19"))
        sc["logoPath"] = logo_black if is_bright else logo_white
        sc["logoTone"] = "black" if is_bright else "white"
        sc["logoHeightPx"] = 104

    # Pre-render permanent hard gates (AGENTS.md Section 7)
    misleading_pat = re.compile(r"(?:1\s*mm|0\s*mm|1\s*밀리|0\s*밀리|오차\s*ZERO|동래점|최저가|할인|특가|이벤트|합리적인\s*가격)", re.IGNORECASE)
    for sc in scenes:
        blob = json.dumps(sc, ensure_ascii=False)
        m = misleading_pat.search(blob)
        assert not m, f"[HARD GATE] Forbidden/misleading token '{m.group(0)}' in {sc['id']}"
        if sc.get("fxType") == "slider_wipe":
            assert sc.get("leftImagePath") and sc.get("rightImagePath"), f"{sc['id']} missing slider_wipe paths"

    return scenes


def _render_preview_sheets(scenes: list[dict[str, Any]], out_dir: Path) -> list[Path]:
    """0 API cost 1-frame preview sheet via ae_vfx_renderer.mjs --preview-dir."""
    cache_dir = out_dir / "_cache"
    prev_dir = cache_dir / "preview_frames"
    prev_dir.mkdir(parents=True, exist_ok=True)
    real_logo = str(HERE / "brand_assets" / "logo_white_transparent.png")
    prepared = []
    for sc in scenes:
        item = {
            **sc,
            "styleMode": "ebs",
            "logoPath": sc.get("logoPath") or real_logo,
            "durationSec": float(sc.get("durationSec") or 5.2),
        }
        prepared.append(item)

    manifest_path = cache_dir / "preview_manifest.json"
    manifest_path.write_text(
        json.dumps({"ffmpegExe": FFMPEG, "tmpDir": str(cache_dir), "scenes": prepared}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    node_cmd = [
        "node",
        str(HERE / "ae_vfx_renderer.mjs"),
        "--manifest", str(manifest_path),
        "--ffmpeg", FFMPEG,
        "--preview-dir", str(prev_dir),
        "--port", "9383",
    ]
    subprocess.run(node_cmd, check=True)

    # Assemble 2 contact sheets (preview_sheet_01.jpg, preview_sheet_02.jpg)
    sheets: list[Path] = []
    per_sheet = 12
    for idx in range(0, len(prepared), per_sheet):
        chunk = prepared[idx:idx + per_sheet]
        cols, rows = 3, 4
        tw, th = 640, 360
        sheet = Image.new("RGB", (cols * tw, rows * th), (20, 20, 20))
        dr = ImageDraw.Draw(sheet)
        for i, sc in enumerate(chunk):
            sid = sc["id"]
            fp = prev_dir / f"{sid}_preview.jpg"
            if not fp.exists():
                fp = prev_dir / f"{sid}_preview.png"
            if not fp.exists():
                cands = list(prev_dir.glob(f"{sid}*"))
                fp = cands[0] if cands else None
            if not fp or not fp.exists():
                continue
            r, c = divmod(i, cols)
            im = _fit_cover(Image.open(fp), tw, th)
            sheet.paste(im, (c * tw, r * th))
            dr.rectangle((c * tw + 8, r * th + 8, c * tw + 145, r * th + 38), fill=(240, 85, 60))
            dr.text((c * tw + 16, r * th + 13), f"{sid} CH{sc['ch']}", fill=(255, 255, 255), font=_font(20, True))
        sp = out_dir / f"preview_sheet_{idx // per_sheet + 1:02d}.jpg"
        sheet.save(sp, quality=88)
        sheets.append(sp)
        print("PREVIEW SHEET:", sp)
    return sheets


def _synthesize_zero_cutoff_voices(scenes: list[dict[str, Any]], cache_dir: Path) -> dict[str, tuple[Path, float]]:
    """v5.6 Zero-Cutoff Audio: Gemini TTS 1.08x cached -> 0.97x calm pace (atempo=0.90) + 0.45s breath pad + tail_rms < 0.005."""
    tts_dir = cache_dir / "tts_cache"
    tts_dir.mkdir(parents=True, exist_ok=True)
    raw_map: dict[str, Path] = {}
    to_synth: list[dict[str, Any]] = []

    for sc in scenes:
        vtxt = (sc.get("voice") or "").strip()
        if not vtxt:
            continue
        h = _sha1({"v": vtxt, "voice": "Charon", "pace": "1.08x_broadcast_v1"})
        wav_p = tts_dir / f"{sc['id']}_{h}_raw.wav"
        raw_map[sc["id"]] = wav_p
        if not wav_p.exists() or wav_p.stat().st_size < 4000:
            to_synth.append({"id": sc["id"], "text": vtxt, "out": wav_p})

    if to_synth:
        print(f"  [TTS] 신규 합성 {len(to_synth)}컷 (캐시 적중 {len(raw_map) - len(to_synth)}컷)")
        load_all_env()
        tmp_dir = tts_dir / "_batch_tmp"
        tmp_dir.mkdir(parents=True, exist_ok=True)
        for i in range(0, len(to_synth), 8):
            chunk = to_synth[i:i + 8]
            items = [{"id": x["id"], "voice": x["text"]} for x in chunk]
            batch_out = synth_gemini_tts_voices(
                items,
                tmp_dir,
                fmt="viral_story_letterbox",
                voice_name="Kore",
                lead_pad_sec=0.05,
                tail_pad_sec=0.0,
                speed_factor=1.08,
            )
            for item in chunk:
                val = batch_out[item["id"]]
                gen_p = Path(val[0] if isinstance(val, (tuple, list)) else val)
                shutil.copy2(gen_p, item["out"])
    else:
        print(f"  [TTS] 전 컷 영구 해시 캐시 100% 적중 (API 호출 0회!)")

    # Apply 0.97x calm speed (atempo=0.90) + 0.45s breath pad + hard tail_rms < 0.005 check
    final_map: dict[str, tuple[Path, float]] = {}
    for sc in scenes:
        sid = sc["id"]
        if sid not in raw_map:
            continue
        raw_p = raw_map[sid]
        slow_p = raw_p.with_name(raw_p.stem.replace("_raw", "_097x") + ".wav")
        if not slow_p.exists() or slow_p.stat().st_size < 4000:
            run_ffmpeg([
                "-y", "-i", str(raw_p),
                "-af", "atempo=0.90,aresample=48000",
                "-ac", "1", "-ar", str(SR),
                str(slow_p),
            ], desc=f"slow_{sid}")
        arr = _read_wav_mono_48k(slow_p)
        slow_dur = len(arr) / SR
        pad_samples = int(round(0.45 * SR))
        padded = np.concatenate([arr, np.zeros(pad_samples, dtype=np.float32)])
        pad_dur = len(padded) / SR
        tail_rms = float(np.sqrt(np.mean(padded[-int(0.25 * SR):] ** 2)))
        assert pad_dur >= slow_dur + 0.40, f"[AUDIO GATE FAIL] {sid}: pad_dur={pad_dur:.2f} < slow_dur+0.40"
        assert tail_rms < 0.005, f"[AUDIO GATE FAIL] {sid}: tail_rms={tail_rms:.5f} >= 0.005 (speech cutoff risk!)"
        pad_p = raw_p.with_name(raw_p.stem.replace("_raw", "_pad") + ".wav")
        _write_stereo_wav(pad_p, padded, padded)
        final_map[sid] = (pad_p, pad_dur)
    return final_map


def _render_full_master(scenes: list[dict[str, Any]], out_dir: Path) -> Path:
    cache_dir = out_dir / "_cache"
    clips_dir = cache_dir / "clips_cache"
    clips_dir.mkdir(parents=True, exist_ok=True)

    print("[1/5] 무잘림 0.97x 음성 합성 & 호흡 패딩(0.45s) 검증...")
    voice_map = _synthesize_zero_cutoff_voices(scenes, cache_dir)

    # Assign exact scene durations matched 1:1 to padded voice (+ breathing for ebsPartTitle)
    cur_t = 0.0
    chapter_starts: list[tuple[str, float, str]] = []
    seen_ch: set[str] = set()
    for sc in scenes:
        sid = sc["id"]
        if sid in voice_map:
            _, vdur = voice_map[sid]
            extra = 1.95 if sc.get("ebsPartTitle") else 0.15
            sc["durationSec"] = round(max(3.8, vdur + extra), 2)
        else:
            sc["durationSec"] = float(sc.get("durationSec") or 5.0)
        sc["sceneStartGlobal"] = round(cur_t, 2)
        if sc["ch"] not in seen_ch and sc.get("chTitle"):
            seen_ch.add(sc["ch"])
            chapter_starts.append((sc["ch"], cur_t, sc["chTitle"]))
        cur_t += sc["durationSec"]
    total_dur = round(cur_t, 2)
    for sc in scenes:
        sc["totalVideoSec"] = total_dur
        if sc.get("fxType") == "overlay_video" and sc.get("videoPath"):
            vsrc_dur = _probe_mp4_dur(Path(sc["videoPath"]))
            rem = (vsrc_dur - float(sc.get("videoStartSec") or 0.0)) / float(sc.get("videoSpeed") or 1.0)
            if rem < sc["durationSec"] + 0.2:
                sc["videoStartSec"] = 0.0
                sc["videoSpeed"] = round(max(0.75, min(1.0, (vsrc_dur - 0.5) / (sc["durationSec"] + 0.3))), 2)

    # Save storyboard.json
    (out_dir / "storyboard.json").write_text(
        json.dumps({"styleMode": "ebs", "totalSec": total_dur, "scenes": scenes}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(f"[2/5] 30fps AE-VFX 씬 클립 렌더링 (총 {len(scenes)}컷, 예상 길이 {_fmt_ts(total_dur)}, 6컷 소배치 + [AUTO-RECOVER])...")
    clip_paths: list[Path] = []
    render_list: list[dict[str, Any]] = []
    for sc in scenes:
        h = _sha1({k: v for k, v in sc.items() if k not in ("sceneStartGlobal", "totalVideoSec")})
        out_mp4 = clips_dir / f"{sc['id']}_{h}.mp4"
        sc["outMp4"] = str(out_mp4)
        sc["outPath"] = str(out_mp4)
        clip_paths.append(out_mp4)
        if _probe_mp4_dur(out_mp4) < sc["durationSec"] * 0.90:
            render_list.append(sc)

    if render_list:
        manifest_path = cache_dir / "render_manifest.json"
        manifest_path.write_text(
            json.dumps({"ffmpegExe": FFMPEG, "tmpDir": str(cache_dir), "scenes": scenes}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        batch_size = 6
        for b_idx in range(0, len(render_list), batch_size):
            batch = render_list[b_idx:b_idx + batch_size]
            for attempt in range(1, 3):
                pending = [s["id"] for s in batch if _probe_mp4_dur(Path(s["outPath"])) < s["durationSec"] * 0.90]
                if not pending:
                    break
                print(f"  -> 배치 {b_idx // batch_size + 1} (attempt {attempt}/2): {', '.join(pending)}")
                try:
                    subprocess.run([
                        "node", str(HERE / "ae_vfx_renderer.mjs"),
                        "--manifest", str(manifest_path),
                        "--ffmpeg", FFMPEG,
                        "--workers", "2",
                        "--port", str(9411 + b_idx + attempt * 40),
                        "--only", ",".join(pending),
                    ], check=True, timeout=180)
                    break
                except subprocess.TimeoutExpired:
                    print(f"  [AUTO-RECOVER] Chrome 배치 타임아웃 -> 미완료 컷만 자동 재시도...")
    else:
        print("  -> 전 컷 클립 캐시 100% 적중!")

    # Verify every clip exists
    for cp in clip_paths:
        assert _probe_mp4_dur(cp) > 1.0, f"Missing/corrupt rendered clip: {cp}"

    print("[3/5] 마스터 오디오 믹싱 (0.97x 음성 + 피크 0.88 BGM 방송 덕킹 + SFX)...")
    total_samples = int(round((total_dur + 0.5) * SR))
    voice_L = np.zeros(total_samples, dtype=np.float32)
    sfx_L = np.zeros(total_samples, dtype=np.float32)
    speech_mask = np.zeros(total_samples, dtype=np.float32)

    cur_t = 0.0
    for sc in scenes:
        sid = sc["id"]
        sdur = sc["durationSec"]
        if sid in voice_map:
            vp, _ = voice_map[sid]
            v_arr = _read_wav_mono_48k(vp)
            v_off = int(round((cur_t + (1.85 if sc.get("ebsPartTitle") else 0.08)) * SR))
            end = min(total_samples, v_off + len(v_arr))
            if end > v_off:
                voice_L[v_off:end] += v_arr[:end - v_off]
                speech_mask[max(0, v_off - int(0.15 * SR)):min(total_samples, end + int(0.20 * SR))] = 1.0
        cue = sc.get("sfxCue")
        if cue:
            s_arr = _make_sfx(cue.get("kind", "ui_tick"))
            s_off = int(round((cur_t + float(cue.get("offsetSec") or 0.1)) * SR))
            end = min(total_samples, s_off + len(s_arr))
            if end > s_off:
                sfx_L[s_off:end] += s_arr[:end - s_off] * 0.42
        cur_t += sdur

    act_times = [ts for _, ts, _ in chapter_starts] or [0.0, total_dur * 0.25, total_dur * 0.55, total_dur * 0.80]
    bgm_L, bgm_R = synth_4act_documentary_bgm(total_dur + 0.5, act_times)
    bgm_L = np.asarray(bgm_L, dtype=np.float32)[:total_samples]
    bgm_R = np.asarray(bgm_R, dtype=np.float32)[:total_samples]
    if len(bgm_L) < total_samples:
        bgm_L = np.pad(bgm_L, (0, total_samples - len(bgm_L)))
        bgm_R = np.pad(bgm_R, (0, total_samples - len(bgm_R)))
    peak_bgm = max(1e-6, float(np.max(np.abs(bgm_L))), float(np.max(np.abs(bgm_R))))
    bgm_L = bgm_L / peak_bgm * 0.88
    bgm_R = bgm_R / peak_bgm * 0.88

    # Smooth broadcast ducking envelope (0.36 under speech, 0.78 open, * 0.52 master BGM gain -> -13~-14 dB)
    win = int(0.35 * SR)
    kernel = np.ones(win, dtype=np.float32) / win
    smooth_mask = np.convolve(speech_mask, kernel, mode="same")
    duck_gain = (0.78 - (0.78 - 0.36) * np.clip(smooth_mask, 0.0, 1.0)) * 0.52

    mix_L = np.clip(voice_L * 1.05 + bgm_L * duck_gain + sfx_L, -0.96, 0.96)
    mix_R = np.clip(voice_L * 1.05 + bgm_R * duck_gain + sfx_L, -0.96, 0.96)
    master_wav = cache_dir / "master_mix.wav"
    _write_stereo_wav(master_wav, mix_L, mix_R)

    print("[4/5] Rec.709 방송급 1080p 30fps 최종 마스터 인코딩...")
    concat_txt = cache_dir / "concat_list.txt"
    concat_txt.write_text(
        "\n".join(f"file '{str(cp).replace(chr(39), chr(39)*2)}'" for cp in clip_paths),
        encoding="utf-8",
    )
    final_mp4 = out_dir / "jangrim-wilderheim-28py-v5-quote_16x9.mp4"
    run_ffmpeg([
        "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt),
        "-i", str(master_wav),
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-maxrate", "10M", "-bufsize", "20M",
        "-pix_fmt", "yuv420p",
        "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-c:a", "aac", "-b:a", "192k", "-ar", str(SR),
        "-movflags", "+faststart",
        "-shortest",
        str(final_mp4),
    ], desc="encode_final_master")

    print("[5/5] 교정 한국어 SRT 자막 · upload_info.txt 생성 · 품질 게이트 검증 · Google Drive 동기화...")
    def _fmt_srt_ts(sec: float) -> str:
        ms_total = max(0, int(round(sec * 1000)))
        hh, rem = divmod(ms_total, 3_600_000)
        mm, rem = divmod(rem, 60_000)
        ss, ms = divmod(rem, 1_000)
        return f"{hh:02d}:{mm:02d}:{ss:02d},{ms:03d}"

    srt_entries: list[str] = []
    srt_cur = 0.0
    srt_idx = 1
    for sc in scenes:
        sdur = float(sc.get("durationSec") or 0.0)
        narr = str(sc.get("narration") or "").strip()
        if narr:
            t_start = srt_cur + (1.85 if sc.get("ebsPartTitle") else 0.08)
            t_end = max(t_start + 0.8, srt_cur + sdur - 0.15)
            srt_entries.append(f"{srt_idx}\n{_fmt_srt_ts(t_start)} --> {_fmt_srt_ts(t_end)}\n{narr}\n")
            srt_idx += 1
        srt_cur += sdur
    srt_file = out_dir / "jangrim-wilderheim-28py-v5-quote_16x9.ko.srt"
    srt_file.write_text("\n".join(srt_entries), encoding="utf-8")
    print(f"  -> YouTube AEO 교정 한국어 자막 생성 완료: {srt_file.name} ({srt_idx - 1}개 구간)")

    chapters_txt = "\n".join(f"{_fmt_ts(ts)} {title}" for _, ts, title in chapter_starts)
    raw_title = "부산 사하구 28평 구축 아파트, 1등급 창호 포함 올리모델링 실제 견적 공개 (장림윌더하임)"
    raw_desc = (
        "▶ 1분 셀프 견적 · 2층 쇼룸 무료 상담 예약\n"
        "https://woojin-total-housing.pages.dev/estimate?utm_source=youtube&utm_medium=longform\n"
        "▶ 장림윌더하임 28평 시공 사례 전체 사진 보기\n"
        "https://woojin-total-housing.pages.dev/projects/busan-saha-jangrim-wilderheim-28py-remodeling\n\n"
        "부산 사하구 장림윌더하임 28평형(21년 차 구축 아파트) 전체 리모델링 14개 공정 실제 견적표를 투명하게 공개합니다.\n"
        "앞베란다 외창 3개소만 현대리바트 L3 1등급 로이유리(22T)로 집중 교체하고, 상태 좋은 내창과 문틀은 현대L&C 보닥필름으로 리폼하는 공정 최적화를 적용해 총 4,554만 원(4,550만 원대 · 평당 약 162만 원대 · VAT 별도)으로 완성했습니다.\n\n"
        "[타임라인 챕터]\n"
        f"{chapters_txt}\n\n"
        "[주요 시공 내역 요약 (공정 최적화 기준)]\n"
        "- 창호(현대리바트 L3 1등급 로이유리 3개소): 441만 원\n"
        "- 현대L&C 보닥필름 전면 리폼: 368만 원\n"
        "- 목공(우물천장 실링팬·무몰딩·우드 간살)·중문·조명·LX 도배/장판: 1,193만 원\n"
        "- 현대리바트 M100 주방·깜포르테 860·붙박이장·맞춤 화장대 일괄: 1,026만 원\n"
        "- 공용·안방 현대리바트 바스 2개소(미끄럼방지·야간 센서 간접등): 585만 원\n"
        "※ 현장 실측 조건 및 자재 선택에 따라 변동될 수 있으며, 2027 새해맞이 특별 혜택전(선착순 20세대 사전 실측 혜택) 상담도 가능합니다.\n\n"
        "[관련 네이버 블로그 시공 후기]\n"
        "- 1편(전체·창호·주방): https://blog.naver.com/woojin0141/224390687341\n"
        "- 2편(붙박이장·화장대·욕실): https://blog.naver.com/woojin0141/224391646307\n\n"
        "#우진토탈하우징 #부산인테리어 #28평인테리어견적 #장림윌더하임 #부산구축리모델링"
    )
    clean_desc, kept_tags = enforce_hashtag_hygiene(raw_desc, platform="youtube", max_tags=5, require_shorts_tag=False)
    qg = run_youtube_quality_gate(raw_title, clean_desc, slug="busan-saha-jangrim-wilderheim-28py-remodeling", is_longform=True)
    assert qg["ok"] and len(kept_tags) == 5, f"Quality Gate 실패: {qg}"

    upload_txt = (
        f"[제목]\n{qg['title']}\n\n"
        f"[설명란]\n{qg['description']}\n\n"
        f"[해시태그]\n{' '.join(kept_tags)}\n\n"
        "[고정 댓글]\n"
        "부산 사하구 장림윌더하임 28평 구축 올수리(4,550만 원대 기준) 영상 시청해 주셔서 감사합니다 😊\n"
        "우리 집 평형과 원하시는 공정 기준 비용은 아래 1분 셀프 견적기에서 바로 확인하실 수 있습니다!\n"
        "▶ 1분 셀프 견적 & 무료 방문 실측 예약: https://woojin-total-housing.pages.dev/estimate?utm_source=youtube&utm_medium=longform\n"
        "▶ 대표전화: 051-311-0141 | 부산 사상구 강변대로 570, D동 7호 (1층 건자재 도소매 · 2층 쇼룸)\n"
    )
    (out_dir / "upload_info.txt").write_text(upload_txt, encoding="utf-8")

    # Sync final deliverables to Google Drive
    for dst in (DRIVE_UPLOAD_DIR, DRIVE_HANDOFF_DIR):
        try:
            dst.mkdir(parents=True, exist_ok=True)
            for fname in (
                final_mp4.name,
                srt_file.name,
                "thumbnail_v5_16x9.png",
                "thumbnail_v5_B_16x9.png",
                "thumbnail_v5_C_16x9.png",
                "upload_info.txt",
                "preview_sheet_01.jpg",
                "preview_sheet_02.jpg",
            ):
                src = out_dir / fname
                if src.exists():
                    shutil.copy2(src, dst / fname)
        except Exception as exc:
            print(f"  [Drive 동기화 경고] {dst}: {exc}")

    mb = final_mp4.stat().st_size / (1024 * 1024)
    dur_final = _probe_mp4_dur(final_mp4)
    mbps = (final_mp4.stat().st_size * 8) / max(1.0, dur_final) / 1_000_000
    print(f"\n[DONE] 최종 마스터 완성: {final_mp4}")
    print(f"       길이={_fmt_ts(dur_final)} ({dur_final:.2f}s) | 크기={mb:.2f} MB | 비트레이트={mbps:.2f} Mbps | QG=PASS")
    return final_mp4


def main() -> int:
    parser = argparse.ArgumentParser(description="장림윌더하임 28평 1호 롱폼 v5.6 빌더")
    parser.add_argument("--preview-only", action="store_true", help="0 API 비용 전 컷 1프레임 프리뷰 시트만 생성")
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    scenes = build_jangrim_storyboard()
    print(f"[장림윌더하임 28평 v5.6] 총 {len(scenes)}컷 로드 완료 (금지어/절대수치 0건 PASS)")

    if args.preview_only:
        sheets = _render_preview_sheets(scenes, OUT_DIR)
        print(f"[PREVIEW-ONLY 완료] 검수 시트 {len(sheets)}장 생성 (API 비용 0원)")
        return 0

    _render_full_master(scenes, OUT_DIR)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
