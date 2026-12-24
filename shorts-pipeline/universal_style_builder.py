r"""
우진토탈하우징 통합 멀티-스타일 숏츠/릴스 렌더 엔진 (4종 신규 벤치마크 스타일 실행기)
지원 스타일 프리셋:
  1) viral_story_letterbox    (105만 조회 썰·스토리 레터박스 — 상하 블랙 + 2줄 대형 헤드라인 + 남성 썰 보이스)
  2) fast_list_tips           (58만 조회 초고속 꿀템 TOP 리스트 — 1.2초 컷 + 파스텔 번호 배지 + 속사포 여성 보이스)
  3) luxury_hometour_silent   (한성아이디 무자막 하이엔드 홈투어 — 4.8초 슬로우 롱테이크 + 크로스페이드 + 감성 로파이)
  4) before_after_detail_loop (588만 조회 무음성 비포애프터 루프 — 16초 초단편 BEFORE/AFTER + 우상단 원형 로고 + 오르골)

사용법:
  shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\universal_style_builder.py --style viral_story_letterbox
  shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\universal_style_builder.py --style fast_list_tips --storyboard my_project.json
"""
from __future__ import annotations

import argparse
import asyncio
import json
import math
import random
import shutil
import struct
import subprocess
import wave
from pathlib import Path
from typing import Any

import edge_tts
from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps

from style_manager import load_style, resolve_font_path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
HERO_DIR = REPO_ROOT / "public" / "images" / "projects" / "gijang-jeonggwan-pastella-bathroom-remodeling"
DRIVE_PASTELLA_DIR = Path(r"G:\내 드라이브\woojinhome\26.07 정관파스텔라 욕실3개소")
BRAND_LOGO = HERE / "brand_assets" / "logo.png"

W, H = 1080, 1920
FPS = 30


def run_cmd(cmd: list[str], desc: str = "") -> None:
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"Command failed ({desc}):\n{' '.join(cmd)}\n{r.stderr[-1500:]}")


def probe_duration(path: Path) -> float:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(r.stdout.strip())


def resolve_img(spec: str) -> Path:
    if spec.startswith("hero:"):
        p = HERO_DIR / spec.split(":", 1)[1]
    elif spec.startswith("drive:"):
        p = DRIVE_PASTELLA_DIR / spec.split(":", 1)[1]
    else:
        p = Path(spec)
    if not p.exists():
        raise FileNotFoundError(f"Image not found: {p}")
    return p


# ---------------------------------------------------------------------------
# 1. FOUR CUSTOM BGM SYNTHESIZERS (matching each viral Short's real audio!)
# ---------------------------------------------------------------------------
def _midi_hz(m: int) -> float:
    return 440.0 * (2.0 ** ((m - 69) / 12.0))


def synth_style_bgm(style_name: str, out_wav: Path, duration_sec: float, sr: int = 48000) -> None:
    n_samples = int((duration_sec + 1.0) * sr)
    buf_l = [0.0] * n_samples
    buf_r = [0.0] * n_samples

    if style_name == "musicbox_dreamy":
        # Sparkling musicbox / kalimba loop (matching 588만 ref4!)
        step = 60.0 / 94.0 / 2.0
        notes = [76, 81, 83, 88, 83, 81, 79, 83, 74, 79, 81, 86, 81, 79, 76, 79]
        total = int(duration_sec / step) + 2
        for s in range(total):
            i0 = int(s * step * sr)
            f = _midi_hz(notes[s % len(notes)])
            nlen = int(0.85 * sr)
            pan = 0.55 if s % 2 == 0 else 0.45
            for k in range(nlen):
                pos = i0 + k
                if pos >= n_samples:
                    break
                t = k / sr
                env = math.exp(-t * 4.5) * (1.0 - math.exp(-t * 400.0))
                v = 0.24 * env * (math.sin(2 * math.pi * f * t) + 0.30 * math.sin(2 * math.pi * f * 2.0 * t) * math.exp(-t * 9.0))
                buf_l[pos] += v * pan
                buf_r[pos] += v * (1.0 - pan)

    elif style_name == "lofi_chill_piano":
        # Warm dreamy lo-fi R&B Rhodes chords (matching 한성아이디 ref3!)
        bar = 60.0 / 82.0 * 4.0
        chords = [(53, 57, 60, 64), (52, 55, 59, 62), (50, 53, 57, 60), (48, 52, 55, 59)]
        total_bars = int(duration_sec / bar) + 2
        for b in range(total_bars):
            i0 = int(b * bar * sr)
            ch = chords[b % len(chords)]
            nlen = int(bar * 0.98 * sr)
            for k in range(nlen):
                pos = i0 + k
                if pos >= n_samples:
                    break
                t = k / sr
                env = math.exp(-t * 0.85) * (1.0 - math.exp(-t * 45.0))
                v = sum(math.sin(2 * math.pi * _midi_hz(m) * t) for m in ch) * 0.095 * env
                buf_l[pos] += v * 0.52
                buf_r[pos] += v * 0.48

    elif style_name == "punchy_story_beat":
        # Energetic story beat (118 BPM, matching 105만 ref1!)
        step = 60.0 / 118.0 / 2.0
        bass = [45, None, 45, 48, 50, None, 48, None, 43, None, 43, 45, 48, None, 45, None]
        total = int(duration_sec / step) + 2
        for s in range(total):
            i0 = int(s * step * sr)
            # Kick on 0, 4
            if s % 4 == 0:
                for k in range(int(0.14 * sr)):
                    pos = i0 + k
                    if pos >= n_samples:
                        break
                    t = k / sr
                    f = 135.0 * math.exp(-t * 28.0) + 46.0
                    v = 0.32 * math.sin(2 * math.pi * f * t) * math.exp(-t * 16.0)
                    buf_l[pos] += v * 0.5
                    buf_r[pos] += v * 0.5
            # Crisp hat on off-beat
            if s % 2 == 1:
                rng = random.Random(s * 31)
                for k in range(int(0.03 * sr)):
                    pos = i0 + k
                    if pos >= n_samples:
                        break
                    t = k / sr
                    v = 0.07 * (rng.random() * 2 - 1) * math.exp(-t * 95.0)
                    buf_l[pos] += v * 0.48
                    buf_r[pos] += v * 0.52
            bm = bass[s % len(bass)]
            if bm is not None:
                f = _midi_hz(bm)
                for k in range(int(0.22 * sr)):
                    pos = i0 + k
                    if pos >= n_samples:
                        break
                    t = k / sr
                    v = 0.18 * math.exp(-t * 11.0) * math.sin(2 * math.pi * f * t)
                    buf_l[pos] += v * 0.5
                    buf_r[pos] += v * 0.5

    else:
        # soft_lofi_tips (106 BPM gentle bright plucks for rapid-fire ref2!)
        step = 60.0 / 106.0 / 2.0
        mel = [72, None, 76, None, 79, None, 76, 74, 72, None, 74, None, 76, None, None, None]
        total = int(duration_sec / step) + 2
        for s in range(total):
            i0 = int(s * step * sr)
            m = mel[s % len(mel)]
            if m is not None:
                f = _midi_hz(m)
                for k in range(int(0.26 * sr)):
                    pos = i0 + k
                    if pos >= n_samples:
                        break
                    t = k / sr
                    env = math.exp(-t * 12.0) * (1.0 - math.exp(-t * 250.0))
                    v = 0.17 * env * math.sin(2 * math.pi * f * t)
                    buf_l[pos] += v * 0.5
                    buf_r[pos] += v * 0.5

    fade_in, fade_out = int(0.25 * sr), int(1.0 * sr)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for i in range(n_samples):
            g = 1.0
            if i < fade_in:
                g = i / max(1, fade_in)
            elif i > n_samples - fade_out:
                g = max(0.0, (n_samples - i) / max(1, fade_out))
            sl = max(-0.95, min(0.95, buf_l[i] * g))
            sr_v = max(-0.95, min(0.95, buf_r[i] * g))
            frames += struct.pack("<hh", int(sl * 32767), int(sr_v * 32767))
        wf.writeframes(frames)


# ---------------------------------------------------------------------------
# 2. DEFAULT SAMPLE STORYBOARDS PER STYLE (using Pastella 33py assets)
# ---------------------------------------------------------------------------
def get_default_storyboard(style_id: str) -> dict[str, Any]:
    if style_id == "viral_story_letterbox":
        return {
            "project_slug": "pastella_33py_story",
            "headline": ["엘베 없는 4층 집주인의", "파격적인 욕실 요청?!"],
            "scenes": [
                {"img": "drive:KakaoTalk_20260905_142614357_07.jpg", "sub": "엘베 없는 4층 타운하우스", "voice": "엘리베이터 없는 사층 타운하우스에서 파격적인 요청을 받았습니다."},
                {"img": "hero:after-01.webp", "sub": "3층은 상큼한 노랑으로", "voice": "삼층 아이들 욕실은 상큼한 노랑 모자이크로 꾸며달라고 하시더니"},
                {"img": "hero:after-06.webp", "sub": "2층은 5성급 올블랙 호텔?!", "voice": "이층 메인 욕실은 백팔십도 반전, 오성급 올블랙 호텔로 해달라는 겁니다."},
                {"img": "drive:정관파스텔라 2층 욕실인테리어 (17).jpg", "sub": "600각 포세린 전부 계단 양중", "voice": "무거운 육백각 포세린 타일을 전부 계단으로 날라 직접 조적욕조까지 만들었죠."},
                {"img": "drive:정관파스텔라 2층 욕실인테리어 (7).jpg", "sub": "전 구간 45도 졸리컷 마감", "voice": "매립 수전에 코너는 전부 사십오도 졸리컷으로 칼같이 마감했습니다."},
                {"img": "hero:after-07.webp", "sub": "여러분이라면 어떤 선택?", "voice": "여러분이라면 상큼한 노랑 욕실 대 올블랙 호텔, 어떤 걸 선택하시겠나요?"},
            ],
        }
    if style_id == "fast_list_tips":
        return {
            "project_slug": "pastella_33py_tips",
            "scenes": [
                {"img": "hero:after-01.webp", "badge": "욕실 시공 찐템 5가지!", "sub": "후회 없는 욕실 옵션만 모았어요", "voice": "욕실 수백 번 시공하고 무조건 추천하는 찐 자재 다섯 가지!"},
                {"img": "hero:after-04.webp", "badge": "1. 600각 포세린 타일", "sub": "줄눈 적어서 물때 걱정 끝!", "voice": "첫째 육백각 포세린 타일! 줄눈이 적어서 물때 관리가 진짜 편해요."},
                {"img": "drive:정관파스텔라 욕실인테리어 (9).jpg", "badge": "2. 라우체 코인 수전", "sub": "디자인·수압 둘 다 잡아요", "voice": "둘째 코인 수전! 작고 깔끔한데 물튐도 적어서 추천!"},
                {"img": "drive:정관파스텔라 2층 욕실인테리어 (7).jpg", "badge": "3. 블랙 매립 수전", "sub": "배관 숨겨서 5성급 호텔 무드", "voice": "셋째 블랙 매립 수전! 배관을 벽에 숨기니 호텔 욕실 완성!"},
                {"img": "drive:정관파스텔라 2층 욕실인테리어 (13).jpg", "badge": "4. 3색 터치 LED 거울", "sub": "터치 한 번에 분위기 전환", "voice": "넷째 삼색 엘이디 거울! 기분 따라 조명 색이 바로 바뀌어요."},
                {"img": "drive:KakaoTalk_20260905_142614357_03.jpg", "badge": "5. 힘펠 휴젠트 환풍기", "sub": "제습·온풍·건조까지 한 번에!", "voice": "다섯째 힘펠 휴젠트! 습기 잡는 데 이거 따라올 게 없어요!"},
            ],
        }
    if style_id == "luxury_hometour_silent":
        return {
            "project_slug": "pastella_33py_hometour",
            "scenes": [
                {"img": "hero:after-01.webp", "dur": 4.8},
                {"img": "hero:after-04.webp", "dur": 4.8},
                {"img": "hero:after-06.webp", "dur": 5.0},
                {"img": "hero:after-07.webp", "dur": 5.0},
                {"img": "drive:정관파스텔라 2층 욕실인테리어 (13).jpg", "dur": 5.0},
            ],
        }
    # before_after_detail_loop
    return {
        "project_slug": "pastella_33py_loop",
        "scenes": [
            {"img": "drive:KakaoTalk_20260905_142614357_07.jpg", "label": "BEFORE", "dur": 1.6},
            {"img": "hero:after-06.webp", "label": "AFTER", "dur": 2.2},
            {"img": "drive:KakaoTalk_20260905_142614357_01.jpg", "label": "BEFORE", "dur": 1.6},
            {"img": "hero:after-07.webp", "label": "AFTER", "dur": 2.2},
            {"img": "drive:정관파스텔라 2층 욕실인테리어 (13).jpg", "label": "WHITE LED", "dur": 1.8},
            {"img": "drive:정관파스텔라 2층 욕실인테리어 (4).jpg", "label": "WARM LED", "dur": 2.2},
            {"img": "hero:after-01.webp", "label": "3F YELLOW", "dur": 2.2},
            {"img": "hero:after-06.webp", "label": "2F BLACK", "dur": 2.4},
        ],
    }


# ---------------------------------------------------------------------------
# 3. IMAGE & STYLE-SPECIFIC OVERLAY RENDERING
# ---------------------------------------------------------------------------
def crop_fill(img_path: Path, tw: int, th: int, warm_luxury: bool = False) -> Image.Image:
    im = ImageOps.exif_transpose(Image.open(img_path)).convert("RGB")
    sr, dr = im.width / im.height, tw / th
    if sr > dr:
        nw = int(im.height * dr)
        im = im.crop(((im.width - nw) // 2, 0, (im.width + nw) // 2, im.height))
    else:
        nh = int(im.width / dr)
        im = im.crop((0, (im.height - nh) // 2, im.width, (im.height + nh) // 2))
    im = im.resize((tw, th), Image.Resampling.LANCZOS)
    if warm_luxury:
        im = ImageEnhance.Color(im).enhance(0.92)
        im = ImageEnhance.Contrast(im).enhance(1.05)
    else:
        im = ImageEnhance.Brightness(im).enhance(1.03)
        im = ImageEnhance.Contrast(im).enhance(1.05)
    return im


def draw_centered_text(
    draw: ImageDraw.ImageDraw,
    y: int,
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: tuple[int, int, int, int],
    stroke_w: int = 0,
    stroke_fill: tuple[int, int, int, int] = (0, 0, 0, 255),
) -> int:
    bb = draw.textbbox((0, 0), text, font=font, stroke_width=stroke_w)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    x = (W - tw) // 2
    draw.text((x, y), text, font=font, fill=fill, stroke_width=stroke_w, stroke_fill=stroke_fill)
    return th


def build_overlay_for_style(st: dict[str, Any], sb: dict[str, Any], sc: dict[str, Any], idx: int, out_png: Path) -> None:
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(ov)
    mode = st["layout"]["mode"]

    if mode == "letterbox_square":
        # Pure black top & bottom bars
        y0, y1 = st["layout"]["media_box_y"]
        draw.rectangle([0, 0, W, y0], fill=(0, 0, 0, 255))
        draw.rectangle([0, y1, W, H], fill=(0, 0, 0, 255))
        # Huge 2-line white + neon yellow headline
        f_hl = ImageFont.truetype(str(resolve_font_path(st["fonts"]["headline"])), st["fonts"]["headline_size"])
        hl = sb.get("headline", ["우진토탈하우징", "반전 인테리어"])
        ys = st["layout"]["headline_y"]
        draw_centered_text(draw, ys[0], hl[0], f_hl, tuple(st["layout"]["headline_line1_color"]))
        if len(hl) > 1:
            draw_centered_text(draw, ys[1], hl[1], f_hl, tuple(st["layout"]["headline_line2_color"]))
        # Bottom-edge punchy 1-line subtitle
        f_sub = ImageFont.truetype(str(resolve_font_path(st["fonts"]["subtitle"])), st["fonts"]["subtitle_size"])
        draw_centered_text(
            draw, st["layout"]["subtitle_y"], sc.get("sub", ""), f_sub,
            tuple(st["layout"]["subtitle_color"]),
            stroke_w=st["fonts"]["subtitle_stroke_width"],
            stroke_fill=tuple(st["layout"]["subtitle_stroke_color"]),
        )

    elif mode == "fullscreen_top_badge":
        badge = sc.get("badge", "")
        if badge:
            f_b = ImageFont.truetype(str(resolve_font_path(st["fonts"]["badge"])), st["fonts"]["badge_size"])
            bb = draw.textbbox((0, 0), badge, font=f_b)
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
            pad_x, pad_y = 26, 16
            bx0 = (W - tw) // 2 - pad_x
            by0 = st["layout"]["badge_y"]
            bx1 = bx0 + tw + pad_x * 2
            by1 = by0 + th + pad_y * 2
            draw.rectangle([bx0, by0, bx1, by1], fill=tuple(st["layout"]["badge_bg_color"]))
            # Cute corner accent dots (matching 58만 ref2!)
            dot_c = tuple(st["layout"]["badge_dot_color"])
            draw.ellipse([bx0 - 8, by0 - 8, bx0 + 8, by0 + 8], fill=dot_c)
            draw.ellipse([bx1 - 8, by1 - 8, bx1 + 8, by1 + 8], fill=dot_c)
            draw.text((bx0 + pad_x, by0 + pad_y - 4), badge, font=f_b, fill=tuple(st["layout"]["badge_text_color"]))
        sub = sc.get("sub", "")
        if sub:
            f_s = ImageFont.truetype(str(resolve_font_path(st["fonts"]["subtitle"])), st["fonts"]["subtitle_size"])
            draw_centered_text(
                draw, st["layout"]["subtitle_y"], sub, f_s,
                tuple(st["layout"]["subtitle_color"]),
                stroke_w=st["fonts"]["subtitle_stroke_width"],
                stroke_fill=tuple(st["layout"]["subtitle_stroke_color"]),
            )

    elif mode == "silent_luxury_hometour":
        # Subtle top contact line only
        f_wm = ImageFont.truetype(str(resolve_font_path(st["fonts"]["watermark"])), 26)
        alpha = int(st["layout"].get("top_contact_alpha", 145))
        draw_centered_text(draw, st["layout"]["top_contact_y"], st["layout"]["top_contact_text"], f_wm, (255, 255, 255, alpha))
        # Opening scene: refined centered editorial title
        if idx == 0:
            f_main = ImageFont.truetype(str(resolve_font_path(st["fonts"]["opening_title"])), 86)
            f_sub = ImageFont.truetype(str(resolve_font_path(st["fonts"]["opening_script"])), 64)
            draw_centered_text(draw, 820, st["layout"]["opening_title_main"], f_main, (255, 255, 255, 235), stroke_w=1, stroke_fill=(0, 0, 0, 70))
            draw_centered_text(draw, 935, st["layout"]["opening_title_sub"], f_sub, (255, 255, 255, 225), stroke_w=1, stroke_fill=(0, 0, 0, 70))

    elif mode == "before_after_loop":
        # Tiny minimal BEFORE / AFTER centered label
        lbl = sc.get("label", "")
        if lbl:
            f_lbl = ImageFont.truetype(str(resolve_font_path(st["fonts"]["label"])), st["fonts"]["label_size"])
            draw_centered_text(draw, st["layout"]["label_y"], lbl, f_lbl, tuple(st["layout"]["label_color"]), stroke_w=2, stroke_fill=(0, 0, 0, 110))
        # Top-right official 3-character Woojin Interior Design logo pill
        if st["layout"].get("show_corner_logo_badge") and BRAND_LOGO.exists():
            from PIL import ImageChops
            raw_l = Image.open(BRAND_LOGO).convert("RGBA")
            diff = ImageChops.difference(raw_l.convert("RGB"), Image.new("RGB", raw_l.size, (255, 255, 255)))
            bb_l = diff.getbbox()
            if bb_l:
                raw_l = raw_l.crop(bb_l)
            lw = 296
            lh = max(24, int(round(raw_l.height * (lw / raw_l.width))))
            raw_l = raw_l.resize((lw, lh), Image.Resampling.LANCZOS)
            pw, ph = lw + 34, lh + 28
            bx, by = W - pw - 38, 72
            draw.rounded_rectangle([bx + 2, by + 5, bx + pw + 2, by + ph + 5], radius=24, fill=(0, 0, 0, 65))
            draw.rounded_rectangle([bx, by, bx + pw, by + ph], radius=24, fill=(255, 255, 255, 238), outline=(225, 225, 225, 240), width=2)
            ov.paste(raw_l, (bx + 17, by + 14), raw_l)
        # Subtle bottom brand mark
        f_bot = ImageFont.truetype(str(resolve_font_path(st["fonts"]["watermark"])), 24)
        draw_centered_text(draw, st["layout"]["bottom_brand_y"], st["layout"]["bottom_brand_text"], f_bot, (255, 255, 255, 165))

    ov.save(out_png)


async def _edge_tts_one(text: str, voice: str, rate: str, pitch: str, out_mp3: Path) -> None:
    await edge_tts.Communicate(text, voice=voice, rate=rate, pitch=pitch).save(str(out_mp3))


def main() -> None:
    parser = argparse.ArgumentParser(description="우진토탈하우징 통합 멀티-스타일 숏츠/릴스 렌더러")
    parser.add_argument("--style", required=True, help="스타일 프리셋 ID")
    parser.add_argument("--storyboard", default=None, help="커스텀 스토리보드 JSON 경로 (생략 시 기본 데모)")
    parser.add_argument("--dry-run", action="store_true", help="프리셋/폰트/구성 검증만 실행")
    args = parser.parse_args()

    st = load_style(args.style)
    sb = json.loads(Path(args.storyboard).read_text(encoding="utf-8")) if args.storyboard else get_default_storyboard(args.style)
    slug = sb.get("project_slug", args.style)
    out_dir = HERE / "output" / f"{slug}_{args.style}"
    work_dir = out_dir / "_work"

    if args.dry_run:
        print(f"[DRY-RUN OK] style={st['id']} | mode={st['layout']['mode']} | scenes={len(sb['scenes'])} | has_voice={st['audio']['has_voice']} | bgm={st['audio']['bgm_style']}")
        return

    out_dir.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir(parents=True, exist_ok=True)

    has_voice = bool(st["audio"].get("has_voice", True))
    scenes = sb["scenes"]
    voice_tracks: list[tuple[Path | None, float]] = []

    print(f"[1/4] Preparing audio timeline ({st['id']}, has_voice={has_voice})...")
    for idx, sc in enumerate(scenes):
        if has_voice and sc.get("voice"):
            raw_mp3 = work_dir / f"s{idx:02d}_raw.mp3"
            out_mp3 = work_dir / f"s{idx:02d}_voice.mp3"
            vcfg = st["voice"]
            asyncio.run(_edge_tts_one(sc["voice"], vcfg.get("edge_voice", "ko-KR-SunHiNeural"), vcfg.get("edge_rate", "+18%"), vcfg.get("edge_pitch", "+0Hz"), raw_mp3))
            af = (
                "silenceremove=start_periods=1:start_silence=0.03:start_threshold=-40dB,"
                "areverse,silenceremove=start_periods=1:start_silence=0.03:start_threshold=-40dB,areverse,"
                "loudnorm=I=-15:TP=-1.5:LRA=9"
            )
            run_cmd(["ffmpeg", "-y", "-i", str(raw_mp3), "-af", af, "-ar", "48000", "-ac", "2", "-c:a", "libmp3lame", "-q:a", "2", str(out_mp3)], f"v_{idx}")
            dur = max(float(st["pacing"]["min_cut_sec"]), probe_duration(out_mp3) + float(st["pacing"]["pad_after_voice_sec"]))
            voice_tracks.append((out_mp3, dur))
        else:
            dur = float(sc.get("dur", st["pacing"].get("avg_cut_sec", 2.2)))
            voice_tracks.append((None, dur))

    total_dur = sum(d for _, d in voice_tracks)
    print(f"      Total duration: {total_dur:.2f}s across {len(scenes)} cuts")

    print(f"[2/4] Rendering {len(scenes)} clips in mode={st['layout']['mode']}...")
    clips: list[Path] = []
    zoom_delta = float(st["pacing"].get("ken_burns_zoom_delta", 0.06))
    warm_lux = st["layout"]["mode"] in {"silent_luxury_hometour", "before_after_loop"}
    for idx, (sc, (_, dur)) in enumerate(zip(scenes, voice_tracks)):
        base_png = work_dir / f"s{idx:02d}_base.png"
        ov_png = work_dir / f"s{idx:02d}_ov.png"
        clip_mp4 = work_dir / f"s{idx:02d}_clip.mp4"

        from media_utils import render_subpixel_motion_clip
        from PIL import ImageFilter

        build_overlay_for_style(st, sb, sc, idx, ov_png)
        mot = "zoom_in" if idx % 2 == 0 else "zoom_out"
        if st["layout"]["mode"] == "letterbox_square":
            y0, y1 = st["layout"]["media_box_y"]
            box_h = y1 - y0
            im_box = crop_fill(resolve_img(sc["img"]), int(W * 1.60), int(box_h * 1.60), warm_luxury=warm_lux)
            im_box = im_box.filter(ImageFilter.GaussianBlur(radius=0.35))
            render_subpixel_motion_clip(
                src_img=base_png,
                out_mp4=clip_mp4,
                duration_sec=dur,
                motion=mot,
                out_w=W,
                out_h=box_h,
                zoom_amount=zoom_delta,
                pad_to=(W, H),
                pad_y=y0,
                header_png=ov_png,
                crf=17,
                fps=FPS,
                preloaded_im=im_box,
            )
        else:
            im_full = crop_fill(resolve_img(sc["img"]), int(W * 1.60), int(H * 1.60), warm_luxury=warm_lux)
            im_full = im_full.filter(ImageFilter.GaussianBlur(radius=0.35))
            render_subpixel_motion_clip(
                src_img=base_png,
                out_mp4=clip_mp4,
                duration_sec=dur,
                motion=mot,
                out_w=W,
                out_h=H,
                zoom_amount=zoom_delta,
                header_png=ov_png,
                crf=17,
                fps=FPS,
                preloaded_im=im_full,
            )
        clips.append(clip_mp4)

    concat_txt = work_dir / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{c.as_posix()}'" for c in clips), encoding="utf-8")
    video_only = work_dir / "video_only.mp4"
    run_cmd(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(video_only)], "concat")

    print(f"[3/4] Synthesizing BGM ({st['audio']['bgm_style']}) and mixing master audio...")
    bgm_wav = work_dir / "bgm.wav"
    synth_style_bgm(st["audio"]["bgm_style"], bgm_wav, total_dur)
    master_m4a = work_dir / "master.m4a"
    bgm_vol = float(st["audio"].get("bgm_volume", 0.25))

    if has_voice:
        inputs: list[str] = ["-i", str(bgm_wav)]
        fparts = [f"[0:a]volume={bgm_vol:.2f},afade=t=out:st={max(0.5, total_dur-1.0):.2f}:d=1.0[bg]"]
        labels = ["[bg]"]
        t_cur = 0.0
        for idx, (v_mp3, dur) in enumerate(voice_tracks):
            if v_mp3:
                inputs += ["-i", str(v_mp3)]
                in_i = len(inputs) // 2 - 1
                fparts.append(f"[{in_i}:a]adelay={int(round(t_cur*1000))}|{int(round(t_cur*1000))},volume=1.18[v{in_i}]")
                labels.append(f"[v{in_i}]")
            t_cur += dur
        fc = ";".join(fparts) + f";{''.join(labels)}amix=inputs={len(labels)}:normalize=0,alimiter=limit=0.95,atrim=0:{total_dur:.3f}[out]"
        run_cmd(["ffmpeg", "-y"] + inputs + ["-filter_complex", fc, "-map", "[out]", "-ar", "48000", "-ac", "2", "-c:a", "aac", "-b:a", "192k", str(master_m4a)], "mix")
    else:
        run_cmd(
            ["ffmpeg", "-y", "-i", str(bgm_wav), "-af", f"volume={bgm_vol:.2f},afade=t=out:st={max(0.5, total_dur-0.8):.2f}:d=0.8,atrim=0:{total_dur:.3f}",
             "-ar", "48000", "-ac", "2", "-c:a", "aac", "-b:a", "192k", str(master_m4a)],
            "bgm_only",
        )

    final_mp4 = out_dir / f"{slug}_{args.style}.mp4"
    run_cmd(
        ["ffmpeg", "-y", "-i", str(video_only), "-i", str(master_m4a), "-map", "0:v:0", "-map", "1:a:0",
         "-c:v", "copy", "-c:a", "copy", "-movflags", "+faststart", "-shortest", str(final_mp4)],
        "mux",
    )
    print(f"[4/4] DONE! -> {final_mp4} ({total_dur:.2f}s, {final_mp4.stat().st_size/1024/1024:.2f} MB)")


if __name__ == "__main__":
    main()
