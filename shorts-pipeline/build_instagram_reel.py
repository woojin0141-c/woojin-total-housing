"""
@insil_van (우진디자인 · 우진토탈하우징) 감성 전용 인스타그램 릴스 자동 제작기
- 정관파스텔라 33평 타운하우스 반전 욕실 (3F 옐로우 모자이크 vs 2F 올블랙 조적욕조)
- instagram_playbook.json DNA 100% 반영:
  * 28~34초 9:16 (1080x1920, 30fps) 매거진 웜톤 비주얼
  * 유튜브식 거대 상단 헤더·캐릭터 스티커 제거 → 하단 중앙 미니멀 자막 + 자재 스펙 마이크로 태그
  * 친근한 반말 스토리텔링 내레이션("안녕 인실반 친구들!") + 따뜻한 브이로그 라운지 BGM + 부드러운 SFX
  * @insil_van 시그니처 옐로우/화이트 둥근 볼드 아웃라인 커버 이미지(4:5 피드 안전영역) + WOOJIN DESIGN 워터마크
  * 댓글 유도형("궁금해요") 인스타 본문 캡션 + 해시태그 자동 생성
"""
from __future__ import annotations

import asyncio
import math
import shutil
import subprocess
import sys
from pathlib import Path

import edge_tts
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

# Local pipeline modules
SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
sys.path.insert(0, str(SCRIPT_DIR))

from bgm_synth import generate_ambient_bgm
from sfx_synth import generate_sfx_pack

WIDTH = 1080
HEIGHT = 1920
FPS = 30

PHOTO_DIR = REPO_ROOT / "public" / "images" / "projects" / "gijang-jeonggwan-pastella-bathroom-remodeling"
OUT_DIR = SCRIPT_DIR / "output" / "insil_van_pastella_33py"
DRIVE_OUT_DIR = Path(r"G:\내 드라이브\woojinhome\_shorts_handoff\insil_van_reels_pastella_33py")

FONT_BOLD = Path(r"C:\Users\wooji\AppData\Local\Microsoft\Windows\Fonts\Pretendard-Bold.ttf")
FONT_REG = Path(r"C:\Users\wooji\AppData\Local\Microsoft\Windows\Fonts\Pretendard-Regular.ttf")
FONT_SCRIPT = Path(r"C:\Users\wooji\AppData\Local\Microsoft\Windows\Fonts\NanumPenScript-Regular.ttf")
if not FONT_BOLD.exists():
    FONT_BOLD = Path(r"C:\Windows\Fonts\malgunbd.ttf")
if not FONT_REG.exists():
    FONT_REG = Path(r"C:\Windows\Fonts\malgun.ttf")
if not FONT_SCRIPT.exists():
    FONT_SCRIPT = FONT_REG

TTS_VOICE = "ko-KR-SunHiNeural"
TTS_RATE = "+10%"
TTS_PITCH = "+2Hz"

SCENES = [
    {
        "id": "s01",
        "kind": "split",
        "top_photo": "after-01.webp",
        "bottom_photo": "after-07.webp",
        "line1": "안녕 인실반 친구들!",
        "line2": "같은 집 욕실 맞냐고?!",
        "spec": "정관파스텔라 33PY · 3F 옐로우 vs 2F 올블랙",
        "narration": "안녕 인실반 친구들! 같은 집 욕실 맞냐고? 위는 노랑, 아래는 올블랙이야.",
        "sfx": "impact",
    },
    {
        "id": "s02",
        "kind": "photo",
        "photo": "after-03.webp",
        "motion": "pan_right",
        "line1": "엘베 없는 4층 타운하우스",
        "line2": "600각 포세린 직접 양중했어",
        "spec": "기장 정관파스텔라 · 4개 층 인력 양중 시공",
        "narration": "엘리베이터 없는 4층 타운하우스에 600각 포세린 타일을 계단으로 다 올렸어.",
        "sfx": None,
    },
    {
        "id": "s03",
        "kind": "photo",
        "photo": "after-01.webp",
        "motion": "zoom_in",
        "line1": "먼저 3층 아이들 욕실!",
        "line2": "노랑 모자이크 + 아치 거울",
        "spec": "3F · 600각 포세린 · 노랑 모자이크 투톤",
        "narration": "먼저 3층 아이들 욕실! 노랑 모자이크에 아치형 거울로 화사하게 뺐고,",
        "sfx": "pop",
    },
    {
        "id": "s04",
        "kind": "photo",
        "photo": "after-04.webp",
        "motion": "pan_left",
        "line1": "라우체 코인수전 디테일",
        "line2": "45° 졸리컷 + 퍼플렉스 마감",
        "spec": "3F · 라우체 세면대 · 45° 졸리컷 · 퍼플렉스",
        "narration": "라우체 코인수전이랑 모서리 45도 졸리컷, 퍼플렉스로 칼같이 마감했지.",
        "sfx": None,
    },
    {
        "id": "s05",
        "kind": "photo",
        "photo": "after-02.webp",
        "motion": "zoom_out",
        "line1": "하늘색 맞춤 수납장에",
        "line2": "자동개폐 변기까지 딱!",
        "spec": "3F · 하늘색 맞춤 욕실장 · 아메리칸스탠다드",
        "narration": "하늘색 맞춤 수납장에 아메리칸스탠다드 자동개폐 변기까지 실용성 끝판왕.",
        "sfx": "pop",
    },
    {
        "id": "s06",
        "kind": "photo",
        "photo": "after-07.webp",
        "motion": "zoom_out",
        "line1": "근데 2층은 완전 180° 반전!",
        "line2": "5성급 올블랙 조적욕조",
        "spec": "2F · 600각 포세린 맞춤형 조적욕조",
        "narration": "근데 2층 내려가면 분위기 완전 반전! 5성급 올블랙 조적욕조로 확 바꿨어.",
        "sfx": "whoosh",
    },
    {
        "id": "s07",
        "kind": "photo",
        "photo": "after-10.webp",
        "motion": "pan_up",
        "line1": "배관 숨긴 매립 블랙 수전",
        "line2": "동일 타일 일체형 선반까지",
        "spec": "2F · 블랙 매립 수전 · 45° 졸리컷 선반",
        "narration": "배관 숨긴 매립 블랙 수전에 동일 타일 일체형 선반까지 호텔 라인 그대로야.",
        "sfx": "pop",
    },
    {
        "id": "s08",
        "kind": "photo",
        "photo": "after-06.webp",
        "motion": "zoom_in",
        "line1": "타일 세면대 + 3색 LED 거울",
        "line2": "조명 하나로 호텔 무드 완성",
        "spec": "2F · 동일 타일 제작 세면대 · 1000mm LED 거울",
        "narration": "바닥이랑 같은 타일로 세면대 직접 짜고, 3색 LED 거울로 무드까지 챙겼지.",
        "sfx": None,
    },
    {
        "id": "s09",
        "kind": "photo",
        "photo": "after-08.webp",
        "motion": "pan_right",
        "line1": "꺾인 벽면엔 삼각형 맞춤장!",
        "line2": "블랙 자동변기 · 휴젠트 통일",
        "spec": "2F · 삼각형 맞춤장 · 블랙 자동변기 · 힘펠 휴젠트",
        "narration": "꺾인 벽면엔 삼각형 맞춤 수납장 짜고, 블랙 자동변기에 힘펠 휴젠트까지 톤 통일!",
        "sfx": "pop",
    },
    {
        "id": "s10",
        "kind": "outro",
        "top_photo": "after-01.webp",
        "bottom_photo": "after-06.webp",
        "line1": "자재 리스트 궁금하면",
        "line2": "댓글에 '궁금해요' 남겨줘!",
        "spec": "WOOJIN DESIGN · 부산 사상구 051-311-0141",
        "narration": "여기 쓴 자재 리스트 궁금하면 댓글에 궁금해요 남겨줘! 디엠으로 바로 보내줄게.",
        "sfx": "whoosh",
    },
]

CAPTION_TEXT = """안녕 인실반 친구들! 👷‍♂️✨
같은 집 욕실 맞냐고?! 위층은 상큼한 옐로우, 아래층은 5성급 올블랙 호텔 🛁

엘리베이터 없는 4층 타운하우스(부산 기장 정관파스텔라 33평)에
600각 포세린 타일 전부 계단으로 인력 양중해서 완성한 반전 욕실 2개소야!

✔️ 3층 아이들 욕실 (옐로우 감성)
• 600각 포세린 + 노랑 모자이크 타일 투톤
• 아치형 거울 + 라우체 세면대 & 코인수전
• 하늘색 맞춤 수납장 + 아메리칸스탠다드 자동개폐 변기

✔️ 2층 메인 욕실 (올블랙 호텔)
• 600각 포세린 직접 제작 조적욕조 & 동일 타일 세면대
• 배관 숨긴 블랙 매립 수전 + 일체형 45° 졸리컷 선반
• 1000mm 3색 LED 거울 + 힘펠 휴젠트 복합환풍기
• 꺾인 벽면 삼각형 맞춤 수납장 + 아메리칸스탠다드 블랙 자동변기

✔️ 전 구간 45° 졸리컷 & 퍼플렉스 칼각 마감!

👉 여기 들어간 정확한 타일·수전·도기 자재 리스트가 궁금하다면
댓글에 '궁금해요' 남겨줘! DM으로 바로 보내줄게 💬

📌 부산 사상구 강변대로 570, D동 7호 (부산건축자재판매단지 1F 도소매 · 2F 쇼룸)
📞 무료 실측·쇼룸 예약: 051-311-0141
🔗 포트폴리오 보기: 프로필 링크 (woojin-total-housing.pages.dev)

#부산인테리어 #우진디자인 #인실반 #우진토탈하우징 #정관인테리어 #기장인테리어 #부산욕실리모델링 #조적욕조 #블랙욕실 #포세린타일욕실 #타운하우스인테리어 #인테리어실무
"""


def run_cmd(cmd: list[str]) -> None:
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Command failed ({res.returncode}): {' '.join(cmd)}\n{res.stderr[-1200:]}")


def probe_duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        text=True,
    ).strip()
    return float(out)


async def synth_tts_all(work_dir: Path) -> list[tuple[Path, float]]:
    results: list[tuple[Path, float]] = []
    for scene in SCENES:
        mp3_path = work_dir / f"{scene['id']}_tts.mp3"
        wav_path = work_dir / f"{scene['id']}_tts.wav"
        comm = edge_tts.Communicate(
            scene["narration"],
            voice=TTS_VOICE,
            rate=TTS_RATE,
            pitch=TTS_PITCH,
        )
        await comm.save(str(mp3_path))
        # Trim tiny leading/trailing silence and convert to crisp 48kHz stereo WAV
        run_cmd(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(mp3_path),
                "-af",
                "silenceremove=start_periods=1:start_silence=0.04:start_threshold=-42dB,areverse,silenceremove=start_periods=1:start_silence=0.04:start_threshold=-42dB,areverse,acompressor=threshold=-16dB:ratio=2.5:attack=10:release=80,loudnorm=I=-15:TP=-1.5:LRA=8",
                "-ar",
                "48000",
                "-ac",
                "2",
                str(wav_path),
            ]
        )
        dur = probe_duration(wav_path)
        results.append((wav_path, dur))
    return results


def warm_magazine_grade(img: Image.Image) -> Image.Image:
    """Apply subtle warm architectural magazine tone matching @insil_van aesthetic."""
    img = img.convert("RGB")
    # Gentle warm lift & crisp contrast
    r, g, b = img.split()
    r = r.point(lambda v: min(255, int(v * 1.03)))
    g = g.point(lambda v: min(255, int(v * 1.01)))
    b = b.point(lambda v: max(0, int(v * 0.96)))
    img = Image.merge("RGB", (r, g, b))
    img = ImageEnhance.Contrast(img).enhance(1.05)
    img = ImageEnhance.Color(img).enhance(1.06)
    return img


def fit_cover(img: Image.Image, target_w: int, target_h: int) -> Image.Image:
    iw, ih = img.size
    scale = max(target_w / iw, target_h / ih)
    nw, nh = int(round(iw * scale)), int(round(ih * scale))
    resized = img.resize((nw, nh), Image.Resampling.LANCZOS)
    left = (nw - target_w) // 2
    top = (nh - target_h) // 2
    return resized.crop((left, top, left + target_w, top + target_h))


def draw_text_centered(
    draw: ImageDraw.ImageDraw,
    y: int,
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: tuple[int, int, int, int],
    stroke_width: int = 3,
    stroke_fill: tuple[int, int, int, int] = (20, 20, 20, 220),
    shadow_offset: int = 4,
) -> int:
    bbox = draw.textbbox((0, 0), text, font=font, stroke_width=stroke_width)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    x = (WIDTH - tw) // 2
    if shadow_offset > 0:
        draw.text(
            (x + shadow_offset, y + shadow_offset),
            text,
            font=font,
            fill=(0, 0, 0, 140),
            stroke_width=stroke_width,
            stroke_fill=(0, 0, 0, 120),
        )
    draw.text((x, y), text, font=font, fill=fill, stroke_width=stroke_width, stroke_fill=stroke_fill)
    return th


def build_overlay_png(scene: dict, out_path: Path) -> Path:
    """Create a transparent 1080x1920 @insil_van minimal editorial overlay."""
    overlay = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Subtle bottom gradient vignette so minimal lower subtitles stay crisp on any tile brightness
    grad = Image.new("RGBA", (WIDTH, 640), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(grad)
    for row in range(640):
        alpha = int(178 * ((row / 639.0) ** 1.5))
        gdraw.line([(0, row), (WIDTH, row)], fill=(12, 12, 12, alpha))
    overlay.alpha_composite(grad, (0, HEIGHT - 640))

    # Very subtle top vignette for clean watermark legibility
    tgrad = Image.new("RGBA", (WIDTH, 220), (0, 0, 0, 0))
    tgdraw = ImageDraw.Draw(tgrad)
    for row in range(220):
        alpha = int(105 * (((219 - row) / 219.0) ** 1.6))
        tgdraw.line([(0, row), (WIDTH, row)], fill=(12, 12, 12, alpha))
    overlay.alpha_composite(tgrad, (0, 0))

    # Minimal vlog top branding (NO bulky YouTube header block!)
    f_script = ImageFont.truetype(str(FONT_SCRIPT), 44)
    f_tiny = ImageFont.truetype(str(FONT_REG), 24)
    draw.text((54, 82), "WooJin Vlog", font=f_script, fill=(255, 255, 255, 230))
    tag_right = "INSIL.VAN · 33PY"
    rb = draw.textbbox((0, 0), tag_right, font=f_tiny)
    draw.text((WIDTH - 54 - (rb[2] - rb[0]), 94), tag_right, font=f_tiny, fill=(255, 255, 255, 210))

    # Split-opening minimal floor pills (only on s01)
    if scene["kind"] == "split":
        draw.line([(0, HEIGHT // 2), (WIDTH, HEIGHT // 2)], fill=(255, 255, 255, 230), width=4)
        f_pill = ImageFont.truetype(str(FONT_BOLD), 30)
        for label, py, bg_col, txt_col in [
            ("3F · 옐로우 모자이크", 210, (255, 224, 102, 235), (24, 24, 24, 255)),
            ("2F · 올블랙 조적욕조", HEIGHT // 2 + 54, (24, 24, 24, 225), (255, 255, 255, 255)),
        ]:
            bb = draw.textbbox((0, 0), label, font=f_pill)
            pw, ph = bb[2] - bb[0] + 44, bb[3] - bb[1] + 24
            px = (WIDTH - pw) // 2
            draw.rounded_rectangle([px, py, px + pw, py + ph], radius=ph // 2, fill=bg_col)
            draw.text((px + 22, py + 10), label, font=f_pill, fill=txt_col)

    # Outro center CTA badge (s10)
    if scene["kind"] == "outro":
        f_outro_brand = ImageFont.truetype(str(FONT_BOLD), 42)
        f_outro_sub = ImageFont.truetype(str(FONT_REG), 28)
        box_y = 670
        draw.rounded_rectangle(
            [140, box_y, WIDTH - 140, box_y + 240],
            radius=28,
            fill=(18, 18, 18, 205),
            outline=(255, 224, 102, 220),
            width=3,
        )
        draw_text_centered(draw, box_y + 44, "WOOJIN DESIGN", f_outro_brand, (255, 224, 102, 255), stroke_width=0, shadow_offset=0)
        draw_text_centered(draw, box_y + 112, "우진토탈하우징 · 인테리어 실무반", f_outro_sub, (255, 255, 255, 240), stroke_width=0, shadow_offset=0)
        draw_text_centered(draw, box_y + 162, "부산 사상구 강변대로 570 · 051-311-0141", f_tiny, (215, 213, 207, 230), stroke_width=0, shadow_offset=0)

    # Minimal lower-center 2-line subtitle (safe above Instagram caption/UI bar)
    f_sub1 = ImageFont.truetype(str(FONT_BOLD), 50)
    f_sub2 = ImageFont.truetype(str(FONT_BOLD), 56)
    draw_text_centered(draw, 1385, scene["line1"], f_sub1, (255, 255, 255, 255), stroke_width=3)
    draw_text_centered(draw, 1458, scene["line2"], f_sub2, (255, 224, 102, 255), stroke_width=3)

    # Bottom fixed material spec micro-pill (playbook save-rate booster!)
    f_spec = ImageFont.truetype(str(FONT_REG), 27)
    spec_text = scene["spec"]
    sb = draw.textbbox((0, 0), spec_text, font=f_spec)
    spw = sb[2] - sb[0] + 44
    sph = sb[3] - sb[1] + 22
    spx = (WIDTH - spw) // 2
    spy = 1556
    draw.rounded_rectangle(
        [spx, spy, spx + spw, spy + sph],
        radius=sph // 2,
        fill=(18, 18, 18, 175),
        outline=(255, 255, 255, 90),
        width=1,
    )
    draw.text((spx + 22, spy + 9), spec_text, font=f_spec, fill=(245, 243, 238, 245))

    # Signature subtle footer watermark
    f_wm = ImageFont.truetype(str(FONT_BOLD), 22)
    draw_text_centered(draw, 1648, "W O O J I N   D E S I G N", f_wm, (255, 255, 255, 195), stroke_width=0, shadow_offset=0)

    overlay.save(out_path, "PNG")
    return out_path


def build_cover_image(out_path: Path) -> Path:
    """
    Generate @insil_van signature Instagram Reels Cover (1080x1920):
    - Top half: 3F Yellow Mosaic Bathroom / Bottom half: 2F All-Black Masonry Bathtub
    - Rounded bold yellow/white alternating headline inside center 4:5 profile grid safe zone
    - Signature 'WOOJIN DESIGN' bottom watermark
    """
    top_img = warm_magazine_grade(Image.open(PHOTO_DIR / "after-01.webp"))
    bot_img = warm_magazine_grade(Image.open(PHOTO_DIR / "after-07.webp"))

    canvas = Image.new("RGBA", (WIDTH, HEIGHT), (18, 18, 18, 255))
    canvas.paste(fit_cover(top_img, WIDTH, HEIGHT // 2), (0, 0))
    canvas.paste(fit_cover(bot_img, WIDTH, HEIGHT // 2), (0, HEIGHT // 2))

    # Subtle center scrim so bold cover text pops cleanly on Instagram Reels grid
    scrim = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(scrim)
    for y in range(HEIGHT):
        dist = abs(y - HEIGHT // 2) / (HEIGHT * 0.34)
        alpha = int(145 * max(0.0, 1.0 - dist * dist))
        sdraw.line([(0, y), (WIDTH, y)], fill=(12, 12, 12, alpha))
    canvas.alpha_composite(scrim)

    draw = ImageDraw.Draw(canvas)
    draw.line([(0, HEIGHT // 2), (WIDTH, HEIGHT // 2)], fill=(255, 255, 255, 200), width=4)

    # Top pill inside 4:5 grid safe zone (y=580..1340)
    f_pill = ImageFont.truetype(str(FONT_BOLD), 34)
    pill_txt = "부산 기장 정관파스텔라 33평"
    pb = draw.textbbox((0, 0), pill_txt, font=f_pill)
    pw, ph = pb[2] - pb[0] + 52, pb[3] - pb[1] + 28
    px = (WIDTH - pw) // 2
    draw.rounded_rectangle([px, 650, px + pw, 650 + ph], radius=ph // 2, fill=(24, 24, 24, 235), outline=(255, 224, 102, 255), width=3)
    draw.text((px + 26, 650 + 12), pill_txt, font=f_pill, fill=(255, 224, 102, 255))

    # Bold signature 2-line alternating yellow / white title with heavy rounded outline
    f_title1 = ImageFont.truetype(str(FONT_BOLD), 92)
    f_title2 = ImageFont.truetype(str(FONT_BOLD), 84)
    draw_text_centered(draw, 765, "같은 집 욕실 맞냐고?!", f_title1, (255, 224, 102, 255), stroke_width=10, stroke_fill=(24, 24, 24, 255), shadow_offset=7)
    draw_text_centered(draw, 895, "3층 노랑 vs 2층 올블랙", f_title2, (255, 255, 255, 255), stroke_width=10, stroke_fill=(24, 24, 24, 255), shadow_offset=7)

    # Sub-pill
    f_sub = ImageFont.truetype(str(FONT_BOLD), 36)
    draw_text_centered(draw, 1030, "엘베 없는 4층 타운하우스 반전 욕실", f_sub, (245, 243, 238, 255), stroke_width=5, stroke_fill=(20, 20, 20, 240), shadow_offset=4)

    # Signature WOOJIN DESIGN watermark inside safe zone
    f_wm = ImageFont.truetype(str(FONT_BOLD), 40)
    draw_text_centered(draw, 1215, "WOOJIN DESIGN", f_wm, (255, 255, 255, 245), stroke_width=5, stroke_fill=(20, 20, 20, 230), shadow_offset=3)

    canvas.convert("RGB").save(out_path, "PNG", optimize=True)
    return out_path


def render_scene_clip(scene: dict, duration: float, work_dir: Path) -> Path:
    """Render a smooth 1080x1920 30fps Ken Burns / Split clip with transparent overlay composited."""
    frames = max(30, int(round(duration * FPS)))
    overlay_png = build_overlay_png(scene, work_dir / f"{scene['id']}_ov.png")
    out_mp4 = work_dir / f"{scene['id']}_clip.mp4"

    if scene["kind"] in ("split", "outro"):
        top_src = warm_magazine_grade(Image.open(PHOTO_DIR / scene["top_photo"]))
        bot_src = warm_magazine_grade(Image.open(PHOTO_DIR / scene["bottom_photo"]))
        base = Image.new("RGB", (WIDTH, HEIGHT), (18, 18, 18))
        base.paste(fit_cover(top_src, WIDTH, HEIGHT // 2), (0, 0))
        base.paste(fit_cover(bot_src, WIDTH, HEIGHT // 2), (0, HEIGHT // 2))
        if scene["kind"] == "outro":
            base = ImageEnhance.Brightness(base).enhance(0.72)
        base_jpg = work_dir / f"{scene['id']}_base.jpg"
        base.save(base_jpg, "JPEG", quality=95)
        motion = "zoom_in" if scene["kind"] == "split" else "zoom_out"
    else:
        src = warm_magazine_grade(Image.open(PHOTO_DIR / scene["photo"]))
        # Pre-fit to 1296x2304 (1.2x oversample) for buttery-smooth Ken Burns pan/zoom without jitter
        pre = fit_cover(src, int(WIDTH * 1.22), int(HEIGHT * 1.22))
        base_jpg = work_dir / f"{scene['id']}_base.jpg"
        pre.save(base_jpg, "JPEG", quality=95)
        motion = scene.get("motion", "zoom_in")

    # Smooth zoompan expressions at exact 30fps
    if motion == "zoom_in":
        zp = f"zoompan=z='1.0+0.10*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS}"
    elif motion == "zoom_out":
        zp = f"zoompan=z='1.10-0.10*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS}"
    elif motion == "pan_right":
        zp = f"zoompan=z='1.12':x='(iw-iw/zoom)*on/{frames}':y='ih/2-(ih/zoom/2)':d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS}"
    elif motion == "pan_left":
        zp = f"zoompan=z='1.12':x='(iw-iw/zoom)*(1-on/{frames})':y='ih/2-(ih/zoom/2)':d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS}"
    elif motion == "pan_up":
        zp = f"zoompan=z='1.12':x='iw/2-(iw/zoom/2)':y='(ih-ih/zoom)*(1-on/{frames})':d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS}"
    else:
        zp = f"zoompan=z='1.0+0.08*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS}"

    filter_complex = (
        f"[0:v]{zp},format=rgba[bg];"
        f"[bg][1:v]overlay=0:0:shortest=1,format=yuv420p[v]"
    )

    run_cmd(
        [
            "ffmpeg",
            "-y",
            "-loop",
            "1",
            "-i",
            str(base_jpg),
            "-loop",
            "1",
            "-i",
            str(overlay_png),
            "-filter_complex",
            filter_complex,
            "-map",
            "[v]",
            "-t",
            f"{duration:.3f}",
            "-r",
            str(FPS),
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "19",
            "-pix_fmt",
            "yuv420p",
            str(out_mp4),
        ]
    )
    return out_mp4


async def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    work_dir = OUT_DIR / "_work"
    work_dir.mkdir(parents=True, exist_ok=True)

    print("[1/5] Generating @insil_van friendly Korean vlog narration (edge-tts)...")
    tts_list = await synth_tts_all(work_dir)

    # Compute exact scene durations (speech + 0.30s breathing gap; outro gets extra 0.7s hold)
    scene_durs: list[float] = []
    start_times: list[float] = []
    cursor = 0.0
    for idx, (wav_p, speech_dur) in enumerate(tts_list):
        pad = 0.75 if idx == len(SCENES) - 1 else 0.28
        dur = max(2.2, speech_dur + pad)
        start_times.append(cursor)
        scene_durs.append(dur)
        cursor += dur
    total_dur = cursor
    print(f"      Total Reel duration: {total_dur:.2f}s across {len(SCENES)} scenes")

    print("[2/5] Rendering 10 magazine-grade 1080x1920 30fps clips + overlays...")
    clip_paths: list[Path] = []
    for scene, dur in zip(SCENES, scene_durs):
        clip = render_scene_clip(scene, dur, work_dir)
        clip_paths.append(clip)
        print(f"      ✓ {scene['id']} ({dur:.2f}s)")

    # Concatenate video clips cleanly with subtle fade-out at the very end
    concat_txt = work_dir / "concat.txt"
    concat_txt.write_text(
        "\n".join(f"file '{p.as_posix()}'" for p in clip_paths),
        encoding="utf-8",
    )
    video_only = work_dir / "video_concat.mp4"
    run_cmd(
        [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_txt),
            "-vf",
            f"fade=t=in:st=0:d=0.25,fade=t=out:st={max(0.0, total_dur - 0.5):.3f}:d=0.5",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "18",
            "-pix_fmt",
            "yuv420p",
            str(video_only),
        ]
    )

    print("[3/5] Synthesizing warm lounge BGM + crisp SFX and mixing final master audio...")
    bgm_wav = generate_ambient_bgm(work_dir / "bgm.wav", duration_sec=total_dur + 0.5)
    sfx_pack = generate_sfx_pack(work_dir / "sfx")

    # Build FFmpeg audio mix: BGM + delayed narration tracks + subtle SFX hits
    inputs = ["-i", str(bgm_wav)]
    filter_parts = [f"[0:a]aresample=48000,volume=0.30,afade=t=out:st={max(0.0, total_dur - 1.2):.3f}:d=1.2[bgm]"]
    mix_labels = ["[bgm]"]
    inp_idx = 1

    for idx, (wav_p, _dur) in enumerate(tts_list):
        delay_ms = int(round((start_times[idx] + 0.10) * 1000))
        inputs.extend(["-i", str(wav_p)])
        filter_parts.append(f"[{inp_idx}:a]aresample=48000,adelay={delay_ms}|{delay_ms},volume=1.18[v{idx}]")
        mix_labels.append(f"[v{idx}]")
        inp_idx += 1

    for idx, scene in enumerate(SCENES):
        sfx_name = scene.get("sfx")
        if sfx_name and sfx_name in sfx_pack:
            delay_ms = int(round(start_times[idx] * 1000))
            inputs.extend(["-i", str(sfx_pack[sfx_name])])
            vol = 0.24 if sfx_name == "pop" else 0.30
            filter_parts.append(f"[{inp_idx}:a]aresample=48000,adelay={delay_ms}|{delay_ms},volume={vol}[fx{idx}]")
            mix_labels.append(f"[fx{idx}]")
            inp_idx += 1

    filter_parts.append(
        f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:normalize=0,"
        f"alimiter=limit=0.92:level=disabled[aout]"
    )

    audio_mix = work_dir / "master_audio.wav"
    run_cmd(
        [
            "ffmpeg",
            "-y",
            *inputs,
            "-filter_complex",
            ";".join(filter_parts),
            "-map",
            "[aout]",
            "-t",
            f"{total_dur:.3f}",
            "-ar",
            "48000",
            "-ac",
            "2",
            str(audio_mix),
        ]
    )

    final_mp4 = OUT_DIR / "insil_van_pastella_33py_reels.mp4"
    run_cmd(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(video_only),
            "-i",
            str(audio_mix),
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            "-shortest",
            str(final_mp4),
        ]
    )

    print("[4/5] Generating @insil_van signature Reels cover image & Instagram caption...")
    cover_png = build_cover_image(OUT_DIR / "cover_insil_van_pastella_33py.png")
    caption_txt = OUT_DIR / "instagram_caption.txt"
    caption_txt.write_text(CAPTION_TEXT.strip() + "\n", encoding="utf-8")

    # Export 4 verification frames (0.8s opening, 8s 3F, 18s 2F black, end CTA)
    for tag, sec in [("frame_01_open.png", 0.8), ("frame_02_3f.png", start_times[2] + 1.0), ("frame_03_2f.png", start_times[5] + 1.0), ("frame_04_outro.png", start_times[-1] + 1.0)]:
        run_cmd(
            [
                "ffmpeg",
                "-y",
                "-ss",
                f"{sec:.2f}",
                "-i",
                str(final_mp4),
                "-frames:v",
                "1",
                str(work_dir / tag),
            ]
        )

    print("[5/5] Copying final deliverables to Google Drive handoff folder...")
    if DRIVE_OUT_DIR.parent.exists():
        DRIVE_OUT_DIR.mkdir(parents=True, exist_ok=True)
        for src_file in [final_mp4, cover_png, caption_txt]:
            shutil.copy2(src_file, DRIVE_OUT_DIR / src_file.name)
        print(f"      ✓ Synced to Google Drive: {DRIVE_OUT_DIR}")

    final_dur = probe_duration(final_mp4)
    size_mb = final_mp4.stat().st_size / (1024 * 1024)
    print(f"\n=== DONE! ===")
    print(f"Video   : {final_mp4} ({final_dur:.2f}s, {size_mb:.2f} MB)")
    print(f"Cover   : {cover_png}")
    print(f"Caption : {caption_txt}")


if __name__ == "__main__":
    asyncio.run(main())
