r"""
레퍼런스 쇼츠(UHhk4Ri4qL8 - '18평 인테리어 자재 모음') 1:1 감성 큐레이션 룩북 렌더러
현장: 해운대 좌동 SK뷰 24평 구축 올수리 ('24평 구축 아파트 인테리어 자재 모음 / 캡처준비!')
- 음성 0% · 경쾌하고 힙한 어반 재즈 피아노 + 브러시 드럼(120 BPM) 1박 1컷 비트 싱크 (총 ~12.8초)
- 중앙 미니멀 Pretendard 2줄 라벨(카테고리 + 브랜드 | 자재명, 띠지/굵은 외곽선 없이 은은한 그림자만)
- 우측 상단 공식 3캐릭터 로고 배지 + 하단 미니멀 영문 크레딧
- 따뜻한 필름 톤 그레이딩 + 미세 슬로우 줌인(스테디 숏 느낌)
- BGM 포함판 + 무음원판 + 에디토리얼 커버 + 자재 총정리 복붙 캡션 동시 생성
"""
from __future__ import annotations

import math
import random
import shutil
import struct
import tempfile
import wave
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFont, ImageOps

from media_utils import (
    FPS,
    HEIGHT,
    WIDTH,
    concat_video_clips,
    pick_font,
    run_ffmpeg,
)

HERE = Path(__file__).resolve().parent
BRAND_LOGO = HERE / "brand_assets" / "logo.png"

SRC_JWADONG = Path(r"D:\숏츠\좌동sk")
SRC_WEB = Path(r"d:\woojin home\public\images\projects\haeundae-jwadong-sk-view-24py-remodeling")
OUT_DIR = Path(r"D:\숏츠\_output\좌동SK뷰24평")

FONT_BOLD = pick_font([r"C:\Windows\Fonts\Pretendard-Bold.ttf", r"C:\Windows\Fonts\malgunbd.ttf"])
FONT_REG = pick_font([r"C:\Windows\Fonts\Pretendard-Regular.ttf", r"C:\Windows\Fonts\malgun.ttf"])


def _midi_hz(m: int) -> float:
    return 440.0 * (2.0 ** ((m - 69) / 12.0))


def synth_urban_jazz_lookbook_bgm(out_wav: Path, duration_sec: float, bpm: float = 120.0, sr: int = 48000) -> Path:
    """
    Chic upbeat urban jazz-lounge Rhodes piano + light crisp brush snare/hi-hat + walking warm bass (120 BPM).
    Every 2 beats = 1.000s exact cut sync!
    """
    beat = 60.0 / bpm       # 0.500s
    eighth = beat / 2.0     # 0.250s
    n_samples = int((duration_sec + 1.0) * sr)
    buf_l = [0.0] * n_samples
    buf_r = [0.0] * n_samples

    # Stylish neo-soul / cafe jazz progression (4 bars = 8.0s loop):
    # Dm9 -> G13 -> Cmaj9 -> A7alt
    chords = [
        [62, 65, 69, 72, 76],  # Dm9
        [59, 64, 65, 69, 74],  # G13
        [60, 64, 67, 71, 74],  # Cmaj9
        [57, 61, 67, 70, 76],  # A7b9
    ]
    bass_line = [
        50, None, None, 57,  55, None, 53, None,
        55, None, None, 59,  52, None, 50, None,
        48, None, None, 55,  52, None, 48, None,
        45, None, None, 52,  55, None, 52, None,
    ]
    melody = [
        81, None, 79, 76,  None, 74, None, 72,
        74, None, 76, 79,  None, 81, None, None,
        79, None, 76, 74,  None, 72, 74, 76,
        79, None, 76, 72,  74, None, None, None,
    ]

    total_eighths = int(duration_sec / eighth) + 4
    for s in range(total_eighths):
        i0 = int(s * eighth * sr)

        # 1) Rhodes jazz comping on beats 0 & 3 (syncopated urban bounce!)
        if s % 8 in (0, 3):
            ch = chords[(s // 8) % len(chords)]
            nlen = int((0.75 if s % 8 == 0 else 0.95) * sr)
            for k in range(nlen):
                pos = i0 + k
                if pos >= n_samples:
                    break
                t = k / sr
                env = math.exp(-t * 3.0) * (1.0 - math.exp(-t * 180.0))
                v = 0.0
                for m in ch:
                    f = _midi_hz(m)
                    v += math.sin(2 * math.pi * f * t) + 0.18 * math.sin(2 * math.pi * f * 2 * t) * math.exp(-t * 8.0)
                v *= 0.068 * env
                buf_l[pos] += v * 0.54
                buf_r[pos] += v * 0.46

        # 2) Playful sparkly jazz piano top line
        mel = melody[s % len(melody)]
        if mel is not None:
            f = _midi_hz(mel)
            nlen = int(0.32 * sr)
            pan = 0.60 if (s % 2 == 0) else 0.40
            for k in range(nlen):
                pos = i0 + k
                if pos >= n_samples:
                    break
                t = k / sr
                env = math.exp(-t * 9.5) * (1.0 - math.exp(-t * 320.0))
                v = 0.13 * env * (math.sin(2 * math.pi * f * t) + 0.25 * math.sin(2 * math.pi * f * 2 * t) * math.exp(-t * 18.0))
                buf_l[pos] += v * pan
                buf_r[pos] += v * (1.0 - pan)

        # 3) Warm upright walking bass
        bm = bass_line[s % len(bass_line)]
        if bm is not None:
            f = _midi_hz(bm)
            nlen = int(0.38 * sr)
            for k in range(nlen):
                pos = i0 + k
                if pos >= n_samples:
                    break
                t = k / sr
                env = math.exp(-t * 7.5) * (1.0 - math.exp(-t * 160.0))
                v = 0.22 * env * (math.sin(2 * math.pi * f * t) + 0.25 * math.sin(2 * math.pi * f * 2 * t))
                buf_l[pos] += v * 0.5
                buf_r[pos] += v * 0.5

        # 4) Soft lo-fi jazz kick on 1 & 3 (s % 4 == 0)
        if s % 4 == 0:
            for k in range(int(0.11 * sr)):
                pos = i0 + k
                if pos >= n_samples:
                    break
                t = k / sr
                f = 120.0 * math.exp(-t * 30.0) + 48.0
                v = 0.22 * math.sin(2 * math.pi * f * t) * math.exp(-t * 20.0)
                buf_l[pos] += v * 0.5
                buf_r[pos] += v * 0.5

        # 5) Crisp light brush hi-hat / rim tick on off-beats
        if s % 2 == 1:
            rng = random.Random(s * 73 + 5)
            nlen = int((0.055 if s % 4 == 3 else 0.032) * sr)
            amp = 0.075 if s % 4 == 3 else 0.042
            for k in range(nlen):
                pos = i0 + k
                if pos >= n_samples:
                    break
                t = k / sr
                v = amp * (rng.random() * 2.0 - 1.0) * math.exp(-t * 68.0)
                buf_l[pos] += v * 0.46
                buf_r[pos] += v * 0.54

    fi, fo = int(0.15 * sr), int(0.9 * sr)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for i in range(n_samples):
            g = 1.0
            if i < fi:
                g = i / max(1, fi)
            elif i > n_samples - fo:
                g = max(0.0, (n_samples - i) / max(1, fo))
            sl = max(-0.95, min(0.95, buf_l[i] * g))
            sr_v = max(-0.95, min(0.95, buf_r[i] * g))
            frames += struct.pack("<hh", int(sl * 32767), int(sr_v * 32767))
        wf.writeframes(frames)
    return out_wav


def paste_compact_logo(canvas: Image.Image, lw: int = 216, x_right: int = 36, y_top: int = 64) -> None:
    if not BRAND_LOGO.exists():
        return
    draw = ImageDraw.Draw(canvas)
    raw_l = Image.open(BRAND_LOGO).convert("RGBA")
    diff = ImageChops.difference(raw_l.convert("RGB"), Image.new("RGB", raw_l.size, (255, 255, 255)))
    bb_l = diff.getbbox()
    if bb_l:
        raw_l = raw_l.crop(bb_l)
    lh = max(20, int(round(raw_l.height * (lw / max(1, raw_l.width)))))
    raw_l = raw_l.resize((lw, lh), Image.Resampling.LANCZOS)
    pw, ph = lw + 26, lh + 20
    bx, by = WIDTH - pw - x_right, y_top
    draw.rounded_rectangle([bx + 2, by + 4, bx + pw + 2, by + ph + 4], radius=18, fill=(0, 0, 0, 58))
    draw.rounded_rectangle([bx, by, bx + pw, by + ph], radius=18, fill=(255, 255, 255, 238), outline=(228, 224, 218, 238), width=2)
    canvas.paste(raw_l, (bx + 13, by + 10), raw_l)


def _draw_shadow_centered(
    draw: ImageDraw.ImageDraw,
    y: int,
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: tuple[int, int, int, int],
    shadow_alpha: int = 165,
) -> None:
    bb = draw.textbbox((0, 0), text, font=font)
    tw = bb[2] - bb[0]
    x = (WIDTH - tw) // 2
    for dx, dy in ((0, 2), (2, 2), (-1, 1), (1, -1)):
        draw.text((x + dx, y + dy), text, font=font, fill=(0, 0, 0, shadow_alpha // 2))
    draw.text((x + 2, y + 3), text, font=font, fill=(0, 0, 0, shadow_alpha))
    draw.text((x, y), text, font=font, fill=fill)


def make_lookbook_overlay(out_png: Path, sc: dict[str, Any]) -> Path:
    """
    Exact UHhk4Ri4qL8 minimal centered lookbook typography:
    - ZERO heavy boxes, ZERO cartoon strokes!
    - Whisper-soft center atmospheric contrast + crisp Pretendard white/ivory text centered around y ~ 47%
    - Compact official 3-char Woojin badge top-right + subtle bottom studio line
    """
    canvas = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    # Ultra-subtle center band so white minimalist text stays 100% legible over bright walls & wood alike
    band = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    bd = ImageDraw.Draw(band)
    for i in range(360):
        dist = abs(i - 180) / 180.0
        a = int(66 * (1.0 - dist * dist))
        bd.line([(0, 725 + i), (WIDTH, 725 + i)], fill=(14, 12, 10, a))
    # Soft bottom vignette for footer
    for i in range(200):
        a = int(85 * ((i / 200.0) ** 1.7))
        bd.line([(0, HEIGHT - 200 + i), (WIDTH, HEIGHT - 200 + i)], fill=(12, 11, 10, a))
    canvas = Image.alpha_composite(canvas, band)
    paste_compact_logo(canvas, lw=216, x_right=36, y_top=64)
    draw = ImageDraw.Draw(canvas)

    kind = sc.get("kind", "item")
    if kind == "opening":
        f_title = ImageFont.truetype(FONT_BOLD, 46)
        f_sub = ImageFont.truetype(FONT_REG, 32)
        _draw_shadow_centered(draw, 815, sc["line1"], f_title, (255, 255, 255, 252))
        _draw_shadow_centered(draw, 875, sc["line2"], f_title, (255, 255, 255, 252))
        _draw_shadow_centered(draw, 955, sc["sub"], f_sub, (245, 236, 214, 245))
    elif kind == "ending":
        f_end = ImageFont.truetype(FONT_BOLD, 38)
        f_sub = ImageFont.truetype(FONT_REG, 28)
        _draw_shadow_centered(draw, 875, sc["line1"], f_end, (255, 255, 255, 252))
        _draw_shadow_centered(draw, 938, sc.get("sub", "해운대 좌동 SK뷰 24평 · 우진토탈하우징"), f_sub, (238, 234, 224, 230))
    else:
        f_cat = ImageFont.truetype(FONT_REG, 29)
        f_spec = ImageFont.truetype(FONT_BOLD, 37)
        _draw_shadow_centered(draw, 830, sc["category"], f_cat, (245, 238, 222, 238))
        lines = sc["spec_lines"]
        for i, ln in enumerate(lines):
            _draw_shadow_centered(draw, 882 + i * 50, ln, f_spec, (255, 255, 255, 255))

    f_bot = ImageFont.truetype(FONT_REG, 22)
    _draw_shadow_centered(draw, 1775, "WOOJIN INTERIOR DESIGN  ·  051-311-0141", f_bot, (255, 255, 255, 195), shadow_alpha=120)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png, format="PNG")
    return out_png


def prepare_warm_editorial_photo(src_img: Path, dst_png: Path) -> Path:
    """Warm cozy architectural film grade matching UHhk4Ri4qL8."""
    im = ImageOps.fit(ImageOps.exif_transpose(Image.open(src_img)).convert("RGB"), (1350, 2400), Image.Resampling.LANCZOS)
    # Gentle warm film tone: slightly richer contrast & deep cozy midtones
    im = ImageEnhance.Brightness(im).enhance(0.95)
    im = ImageEnhance.Contrast(im).enhance(1.06)
    im = ImageEnhance.Color(im).enhance(1.04)
    dst_png.parent.mkdir(parents=True, exist_ok=True)
    im.save(dst_png, format="PNG")
    return dst_png


def render_lookbook_cut(src_img: Path, ovl_png: Path, dur: float, out_mp4: Path, work_dir: Path, idx: int) -> None:
    prep = work_dir / f"prep_{idx:02d}.png"
    prepare_warm_editorial_photo(src_img, prep)
    frames = max(1, int(round(dur * FPS)))
    # Ultra-subtle steady slow zoom-in (1.00 -> 1.032) matching steady camera lookbook shots!
    z_expr = f"1+0.032*(on/{frames})"
    zp = f"zoompan=z='{z_expr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS},setsar=1,format=yuv420p"
    fc = f"[0:v]{zp}[vb];[vb][1:v]overlay=0:0:eof_action=repeat[vout]"
    run_ffmpeg([
        "-i", str(prep), "-i", str(ovl_png),
        "-filter_complex", fc, "-map", "[vout]", "-an",
        "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-t", f"{dur:.3f}", str(out_mp4),
    ], desc=f"cut_{idx:02d}")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # Exact 12-cut beat-synced material lookbook (120 BPM: 1.00s per beat-aligned cut, 12.6s total!)
    scenes: list[dict[str, Any]] = [
        {
            "kind": "opening",
            "img": SRC_JWADONG / "KakaoTalk_20261028_124736847_04.jpg",
            "dur": 1.30,
            "line1": "24평 구축 아파트",
            "line2": "인테리어 자재 모음",
            "sub": "캡처준비!",
        },
        {
            "kind": "item",
            "img": SRC_JWADONG / "KakaoTalk_20261028_124736847_24.jpg",
            "dur": 1.00,
            "category": "주방",
            "spec_lines": ["주방 가구 | 현대리바트 M100 우드·화이트"],
        },
        {
            "kind": "item",
            "img": SRC_JWADONG / "KakaoTalk_20261028_124736847_18.jpg",
            "dur": 1.00,
            "category": "주방",
            "spec_lines": ["수전 · 싱크볼 | 무광 니켈 거위목 · 사각볼"],
        },
        {
            "kind": "item",
            "img": SRC_JWADONG / "KakaoTalk_20261028_124736847_20.jpg",
            "dur": 1.00,
            "category": "주방",
            "spec_lines": ["하부장 · 빌트인 | 비내력벽 철거 확장 구조"],
        },
        {
            "kind": "item",
            "img": SRC_JWADONG / "KakaoTalk_20261028_124736847_19.jpg",
            "dur": 1.00,
            "category": "주방",
            "spec_lines": ["냉장고장 | 비스포크 맞춤 우드 프레임"],
        },
        {
            "kind": "item",
            "img": SRC_JWADONG / "KakaoTalk_20261028_124736847_22.jpg",
            "dur": 1.00,
            "category": "바닥재",
            "spec_lines": ["현대리바트 플로깅 7.5T 합판 강마루"],
        },
        {
            "kind": "item",
            "img": SRC_JWADONG / "KakaoTalk_20261028_124736847_28.jpg",
            "dur": 1.00,
            "category": "벽지 · 스위치",
            "spec_lines": ["벽지 | LX 베스띠 실크벽지", "스위치 | 융(JUNG) 스위치 · 월패드"],
        },
        {
            "kind": "item",
            "img": SRC_JWADONG / "KakaoTalk_20261028_124736847_11.jpg",
            "dur": 1.00,
            "category": "현관 · 중문",
            "spec_lines": ["블랙 슬림 모루유리 중문 · 모자이크 타일"],
        },
        {
            "kind": "item",
            "img": SRC_WEB / "after-05.webp",
            "dur": 1.00,
            "category": "욕실",
            "spec_lines": ["그레이지 포세린 타일 · 일체형 세면대"],
        },
        {
            "kind": "item",
            "img": SRC_JWADONG / "KakaoTalk_20261028_124736847_15.jpg",
            "dur": 1.00,
            "category": "드레스룸",
            "spec_lines": ["맞춤 붙박이장 · 화장대 일체형 제작"],
        },
        {
            "kind": "item",
            "img": SRC_JWADONG / "KakaoTalk_20261028_124736847_27.jpg",
            "dur": 1.00,
            "category": "샷시 · 단열",
            "spec_lines": ["현대리바트 1등급 로이유리 외창 샷시"],
        },
        {
            "kind": "ending",
            "img": SRC_JWADONG / "KakaoTalk_20261028_124736847_12.jpg",
            "dur": 1.40,
            "line1": "자세한 내용은 캡션을 참고해주세요",
            "sub": "해운대 좌동 SK뷰 24평 · 우진토탈하우징",
        },
    ]

    tmp = Path(tempfile.mkdtemp(prefix="woojin_lb_"))
    clips_dir, ovl_dir, work_dir = tmp / "clips", tmp / "ovl", tmp / "work"
    for d in (clips_dir, ovl_dir, work_dir):
        d.mkdir(parents=True, exist_ok=True)

    try:
        # 1) Render matching cover (Opening frame)
        cov_bg = prepare_warm_editorial_photo(scenes[0]["img"], tmp / "cov_bg.png")
        cov_ovl = make_lookbook_overlay(ovl_dir / "cov_ovl.png", scenes[0])
        bg_im = ImageOps.fit(Image.open(cov_bg).convert("RGB"), (WIDTH, HEIGHT), Image.Resampling.LANCZOS).convert("RGBA")
        cov_comp = Image.alpha_composite(bg_im, Image.open(cov_ovl).convert("RGBA"))
        cover_out = OUT_DIR / "cover_24평_자재모음.png"
        cov_comp.convert("RGB").save(cover_out, format="PNG")
        print(f"[Lookbook 1/3] 커버 생성 완료: {cover_out}")

        # 2) Render all 12 beat-synced steady cuts
        print("[Lookbook 2/3] 12컷 비트 싱크 자재 룩북 클립 렌더링 중...")
        rendered = []
        total_dur = 0.0
        for idx, sc in enumerate(scenes):
            ovl_p = make_lookbook_overlay(ovl_dir / f"o_{idx:02d}.png", sc)
            c_out = clips_dir / f"c_{idx:02d}.mp4"
            render_lookbook_cut(sc["img"], ovl_p, sc["dur"], c_out, work_dir, idx)
            rendered.append(c_out)
            total_dur += sc["dur"]

        concat_mp4 = tmp / "concat.mp4"
        concat_video_clips(rendered, concat_mp4, tmp)

        # 3) Synthesize 120 BPM chic urban jazz-lounge BGM and mux
        print(f"[Lookbook 3/3] 120 BPM 어반 재즈 라운지 BGM 합성 (총 {total_dur:.2f}s)...")
        bgm_wav = synth_urban_jazz_lookbook_bgm(tmp / "jazz_bgm.wav", duration_sec=total_dur + 0.8, bpm=120.0)

        out_bgm = OUT_DIR / "24평_인테리어_자재모음.mp4"
        out_no = OUT_DIR / "24평_인테리어_자재모음_nobgm.mp4"
        tmp_bgm = tmp / "final_bgm.mp4"
        run_ffmpeg([
            "-i", str(concat_mp4), "-i", str(bgm_wav),
            "-filter_complex", f"[1:a]aresample=48000,atrim=0:{total_dur:.3f},volume=0.88,afade=t=in:st=0:d=0.15,afade=t=out:st={max(0.5, total_dur - 0.8):.3f}:d=0.8[aout]",
            "-map", "0:v", "-map", "[aout]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            "-movflags", "+faststart", "-t", f"{total_dur:.3f}", str(tmp_bgm),
        ], desc="mux_lookbook")
        shutil.copy2(tmp_bgm, out_bgm)
        shutil.copy2(concat_mp4, out_no)

        # 4) Write UHhk4Ri4qL8-style copy-paste Material Summary Caption
        cap_out = OUT_DIR / "caption_24평_자재모음.txt"
        cap_out.write_text(
            "========================================================\n"
            "해운대 좌동 SK뷰 24평 인테리어 자재 모음 (유튜브·인스타 복붙용)\n"
            "========================================================\n\n"
            "[추천 제목 (유튜브 쇼츠)]\n"
            "24평 구축 아파트 인테리어 자재 모음 📕 (캡처 필수!) #우진디자인 #인테리어 #shorts\n\n"
            "[설명란 / 인스타 캡션 (그대로 복사·붙여넣기)]\n"
            "해운대 좌동 SK뷰 24평 구축 올수리, 실제 사용한 자재 총정리 📕\n"
            "저장해 두고 리모델링할 때 참고하세요!\n\n"
            "바닥재\n"
            "마루 | 현대리바트 플로깅 7.5T 합판 강마루\n\n"
            "벽지\n"
            "전체 | LX 베스띠 실크벽지\n\n"
            "주방\n"
            "주방 가구 | 현대리바트 M100 (우드 & 화이트)\n"
            "구조 변경 | 비내력벽 철거 확장 + 아일랜드 바 테이블\n"
            "수전 · 싱크볼 | 무광 니켈 거위목 수전 · 사각 스테인리스 볼\n"
            "냉장고장 | 비스포크 맞춤 우드 프레임 리폼\n\n"
            "현관 · 중문\n"
            "중문 | 블랙 슬림 프레임 모루유리 중문\n"
            "현관 타일 | 블랙 모자이크 그리드 타일\n\n"
            "욕실\n"
            "타일 | 그레이지 무광 포세린 타일\n"
            "도기 | 일체형 사각 세면대 & 슬라이딩 거울장\n\n"
            "드레스룸 · 샷시 · 전기\n"
            "드레스룸 | 맞춤 붙박이장 + 화장대 일체형 제작\n"
            "샷시 · 단열 | 현대리바트 1등급 외창 샷시(로이유리) · 터닝도어\n"
            "스위치 | 융(JUNG) 스위치 · 전기 분전함 개별 증설\n\n"
            "🏢 시공 · 자재 상담 : 우진토탈하우징 (우진인테리어디자인)\n"
            "- 1층 건자재 도소매 / 2층 인테리어 상담 쇼룸\n"
            "- 부산 사상구 강변대로 570 | 051-311-0141\n\n"
            "#24평인테리어 #구축아파트인테리어 #인테리어자재 #자재모음 #해운대인테리어 #부산인테리어 #우드화이트인테리어 #현대리바트 #융스위치 #우진토탈하우징 #우진디자인 #인실반 #shorts\n",
            encoding="utf-8",
        )

        mb = out_bgm.stat().st_size / (1024 * 1024)
        print(f"\n[완료] 24평 인테리어 자재 모음 룩북 생성 완료!")
        print(f"  - BGM 포함판 : {out_bgm} ({mb:.1f} MB, {total_dur:.2f}s)")
        print(f"  - 무음원판   : {out_no}")
        print(f"  - 커버       : {cover_out}")
        print(f"  - 캡션       : {cap_out}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
