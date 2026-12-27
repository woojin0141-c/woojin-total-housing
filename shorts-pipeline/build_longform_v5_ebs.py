r"""
우진토탈하우징 (우진인테리어디자인) 3분 롱폼 v5.0 — EBS 교양 방송 스타일 & 고민→해결 구조
==========================================================================================
사용자 피드백 100% 반영:
  1) AI 느낌(어두운 글래스 박스·네온 HUD·가짜 쇼룸 이미지) 전면 제거!
  2) 참고 영상(EBSCulture 「나의 두 번째 교과서」 hF2fAOWvf9w) 글씨체·자막·박스·효과 100% 이식:
     - Gmarket Sans Bold/Light + 나눔손글씨 펜(네온 글로우 필기체) + 배민 도현체(굵은 주황 강조)
     - 배경 박스 없는 방송용 외곽선 자막 + 흰/주황 소형 태그 라벨 + [Q] 질문 뱃지 + 노란 형광펜 밑줄
     - 좌상단 프로그램 뱃지(우진토탈하우징 | 설계·시공 | 아이방 + 주황 챕터 박스) + 우상단 실제 로고
     - 우진 실제 로고(logo_transparent.png) 기반 웜 아이보리 스튜디오 엔드카드
  3) 소비자 고민·불편함 공감(CH 01) → 1mm 맞춤 설계·시공 해결(CH 02~04) → 무료 3D 상담(CH 05)
  4) 실제 시공중 4K 영상·대표님·직원 실물 시연 4K 영상 대거 투입 (4K 비중 50%+, 1.08x TTS, 7.5+ Mbps)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from typing import Any

import imageio_ffmpeg
import numpy as np
from dotenv import load_dotenv
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
V4_DIR = Path(r"D:\숏츠\_longform\2026-12-26_woojin-design-system-v4-3min")
FX_DIR = V4_DIR / "assets_fx_plates"
OUT_DIR = Path(r"D:\숏츠\_longform\2026-12-26_woojin-design-system-v5-ebs-3min")
DRIVE_WOOJIN_ROOT = Path(r"G:\내 드라이브\woojinhome")
DRIVE_UPLOAD_DIR = DRIVE_WOOJIN_ROOT / "_영상편집_프로젝트" / "리바트더룸자료" / "완성본_롱폼_2026-12-26"
DRIVE_HANDOFF_DIR = DRIVE_WOOJIN_ROOT / "_shorts_handoff" / "_longform" / "2026-12-26_woojin-design-system-v5-ebs-3min"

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
from gemini_tts import synth_gemini_tts_voices
from media_utils import run_ffmpeg
from sns_safety_guard import enforce_hashtag_hygiene, run_youtube_quality_gate


def _probe_mp4_dur(p: Path) -> float:
    """Return actual decoded media duration in seconds (0.0 if missing or corrupt moov atom)."""
    if not p.exists() or p.stat().st_size < 10_000:
        return 0.0
    r = subprocess.run([FFMPEG, "-hide_banner", "-i", str(p)], capture_output=True, text=True, encoding="utf-8", errors="ignore").stderr
    if "moov atom not found" in r or "Invalid data found" in r:
        return 0.0
    m = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", r)
    if not m:
        return 0.0
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def _clean_wall_watermark(src_path: Path, out_path: Path, box_norm: tuple[float, float, float, float], src_shift_y: float = -0.11) -> str:
    """Feather-patch legacy text watermark sitting on a plain wall using adjacent clean wall pixels."""
    if out_path.exists() and out_path.stat().st_size > 20_000:
        return str(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    im = Image.open(src_path).convert("RGB")
    w, h = im.size
    x1, y1, x2, y2 = int(w * box_norm[0]), int(h * box_norm[1]), int(w * box_norm[2]), int(h * box_norm[3])
    sy1 = max(0, min(h - (y2 - y1), int(y1 + h * src_shift_y)))
    patch = im.crop((x1, sy1, x2, sy1 + (y2 - y1)))
    from PIL import ImageFilter
    patch = patch.filter(ImageFilter.GaussianBlur(radius=3))
    mask = Image.new("L", (x2 - x1, y2 - y1), 255)
    # Soft feathered border (14px)
    dr_m = ImageDraw.Draw(mask)
    for b in range(14):
        val = int(255 * (b / 14.0))
        dr_m.rectangle((b, b, (x2 - x1) - 1 - b, (y2 - y1) - 1 - b), outline=val)
    im.paste(patch, (x1, y1), mask)
    im.save(out_path, quality=94)
    return str(out_path)


def build_v5_ebs_storyboard() -> list[dict[str, Any]]:
    dr_lib_root = DRIVE_WOOJIN_ROOT / "_영상편집_프로젝트" / "리바트더룸자료" / "더룸 서재"
    dr_lib = dr_lib_root / "자료"
    dr_boy = DRIVE_WOOJIN_ROOT / "25.11더룸솔루션 정관해모로_남아방"
    dr_girl = DRIVE_WOOJIN_ROOT / "25.11 더룸솔루션 정관해모로_여중학생방"
    dr_yeonsan = DRIVE_WOOJIN_ROOT / "26.06 연산파크시티 34평_더룸"
    dr_garak = DRIVE_WOOJIN_ROOT / "26.05 가락타운 더룸"
    pub_proj = REPO_ROOT / "public" / "images" / "projects"
    real_logo = str(HERE / "brand_assets" / "logo_transparent.png")

    def _p(*cands: Path) -> str:
        for p in cands:
            if p.exists():
                return str(p)
        raise FileNotFoundError(f"Missing asset: {cands[0]}")

    # Real 4K Horizontal DJI Videos (including raw construction-in-progress & CEO/staff on camera!)
    v_const_raw = _p(dr_girl / "시공중" / "DJI_20251023111441_0008_D.MP4")   # 153s raw site + yellow level tool
    v_boy_team = _p(dr_boy / "DJI_20251029120013_0005_D.MP4")               # 321s Woojin team + bed storage open
    v_boy_ceo_talk = _p(dr_boy / "DJI_20251029121100_0007_D.MP4")           # 899s CEO real walkthrough
    v_boy_ceo = _p(dr_boy / "DJI_20251029122605_0008_D.MP4")                # CEO 3-tier drawer demo
    v_boy_tour = _p(dr_boy / "DJI_20251029134718_0011_D.MP4")               # L-desk, LED, damper
    v_girl_ceo = _p(dr_girl / "DJI_20251029122756_0009_D.MP4")              # 557s CEO greeting & girl room tour
    v_girl_pan = _p(dr_girl / "DJI_20251029124222_0012_D.MP4")              # Girl room pan
    v_yeon_tour = _p(dr_yeonsan / "영상" / "DJI_20260103134601_0027_D.MP4") # Reading House tour
    v_yeon_staff = _p(dr_yeonsan / "영상" / "DJI_20260103135347_0028_D.MP4")# Staff inside Reading House LED demo
    v_garak_desk = _p(dr_garak / "영상" / "DJI_20260501110600_0048_D.MP4")  # Old apt desk 1mm fit
    v_garak_cab = _p(dr_garak / "영상" / "DJI_20260501110738_0049_D.MP4")   # Old apt ceiling/wall fit

    # Verified Nano Banana Blueprint Mattes + 16:9 Outpainting
    bp_jeonggwan = _p(FX_DIR / "bp_01_jeonggwan_desk.png")
    bp_yeonsan = _p(FX_DIR / "bp_02_yeonsan_readinghouse.png")
    bp_changwon = _p(FX_DIR / "bp_03_changwon_fullwall.png")
    outpaint_swatches = _p(FX_DIR / "outpaint_01_material_swatches_16x9.png")
    outpaint_changwon = _p(FX_DIR / "outpaint_02_changwon_fullwall_16x9.png")

    # Clean plain-wall legacy watermark from before-01 / before-02 (ZERO AI API cost)
    clean_dir = OUT_DIR / "_cache" / "clean_plates"
    clean_b01 = _clean_wall_watermark(pub_proj / "gimhae-samgye-gusan-ipark-kids-room" / "before-01.webp", clean_dir / "before01_clean.jpg", (0.50, 0.25, 0.78, 0.44), src_shift_y=-0.16)
    clean_b02 = _clean_wall_watermark(pub_proj / "gimhae-samgye-gusan-ipark-kids-room" / "before-02.webp", clean_dir / "before02_clean_v2.jpg", (0.44, 0.21, 0.82, 0.49), src_shift_y=-0.16)

    scenes: list[dict[str, Any]] = [
        # =================== CH 01 (00:00~00:35) 소비자 고민 & 현실 공감 ===================
        {
            "id": "s01", "ch": "01", "chTitle": "2~3평 작은 아이방, 부모님들이 가장 막막한 이유",
            "chBadge": "좁은 방의 현실 고민", "program": "아이방",
            "renderMode": "full", "fxType": "parallax", "panDir": 1,
            "imagePath": clean_b01,
            "ebsCaption": {"type": "hand", "text": ["아이 방에 책상 넣고 침대 넣으면..."], "glow": "blue"},
            "source": "실제 시공 전 2~3평 아이방",
            "voice": "아이 방에 책상 넣고 침대까지 넣으면,",
        },
        {
            "id": "s02", "ch": "01", "chBadge": "좁은 방의 현실 고민", "program": "아이방",
            "renderMode": "full", "fxType": "parallax", "panDir": -1,
            "imagePath": clean_b02,
            "ebsCaption": {"type": "aside", "text": "(방문도 제대로 안 열립니다)"},
            "voice": "방문도 제대로 안 열리고 발 디딜 틈이 사라집니다.",
        },
        {
            "id": "s03", "ch": "01", "chBadge": "좁은 방의 현실 고민", "program": "아이방",
            "renderMode": "full", "fxType": "parallax", "panDir": 1,
            "imagePath": _p(dr_boy / "더룸솔루션_우진인테리어 디자인 (94).JPG"),
            "ebsCaption": {"type": "main", "tag": "현실 고민", "text": "기성 가구{를} 사도 [애매한 틈새]{에} 먼지만 쌓이고", "highlight": True},
            "voice": "기성 가구를 새로 사도 구석구석 남는 애매한 틈새에 먼지만 쌓이고,",
        },
        {
            "id": "s04", "ch": "01", "chBadge": "좁은 방의 현실 고민", "program": "아이방",
            "renderMode": "overlay", "fxType": "overlay_video",
            "videoPath": v_const_raw, "videoStartSec": 22.0, "videoSpeed": 1.05,
            "ebsCaption": {"type": "hand", "text": ["아이가 중학생이 되면", "또 다 바꿔야 할까 봐 막막하시죠"], "glow": "orange"},
            "source": "부산 정관 시공 전 현장 실측",
            "voice": "아이가 초등학생에서 중학생이 되면 또 다 바꿔야 할까 봐 막막하시죠.",
        },
        {
            "id": "s05", "ch": "01", "chBadge": "좁은 방의 현실 고민", "program": "아이방",
            "renderMode": "overlay", "fxType": "overlay_video", "transIn": "whip_left",
            "videoPath": v_const_raw, "videoStartSec": 129.0, "videoSpeed": 1.05,
            "ebsCaption": {"type": "q", "text": "2~3평 작은 방, 왜 가구만 바꿔선 [답답할까요?]"},
            "sfxCue": {"kind": "ui_tick", "offsetSec": 0.12},
            "voice": "2~3평 작은 방, 도대체 왜 가구만 바꿔선 답답할까요?",
        },
        {
            "id": "s06", "ch": "01", "chBadge": "시공 후회 TOP 3", "program": "아이방",
            "renderMode": "full", "fxType": "parallax", "panDir": 1,
            "imagePath": _p(dr_boy / "더룸솔루션_우진인테리어 디자인 (45).JPG"),
            "ebsCaption": {"type": "main", "tag": "후회 1순위", "text": "도배·마루·가구 [공정 순서]{가} 꼬이면 틈새 발생"},
            "voice": "실제로 부모님들이 가장 후회하는 첫 번째는 도배와 마루, 가구 순서가 꼬이는 겁니다.",
        },
        {
            "id": "s07", "ch": "01", "chBadge": "시공 후회 TOP 3", "program": "아이방",
            "renderMode": "overlay", "fxType": "overlay_video",
            "videoPath": v_const_raw, "videoStartSec": 124.0, "videoSpeed": 1.05,
            "ebsCaption": {"type": "title2", "line1": "창문·배관 간섭과 휜 벽면", "line2": "시공 틈새"},
            "source": "실제 현장 수평·수직 오차 점검",
            "sfxCue": {"kind": "sub_swish", "offsetSec": 0.12},
            "voice": "창문과 에어컨 배관 간섭, 구축 아파트의 휜 벽면까지 놓치면 결국 틈새가 벌어집니다.",
        },
        {
            "id": "s08", "ch": "01", "chBadge": "", "hideChrome": True,
            "renderMode": "full", "fxType": "ebs_bumper", "fixedDur": 1.90,
            "imagePath": _p(dr_boy / "더룸솔루션_우진인테리어 디자인 (1).JPG"),
            "bumperKicker": "우리 아이 2~3평 작은 방 해결법",
            "bumperTitle": "우진토탈하우징 [정밀 맞춤 설계]",
            "bumperSub": "소비자의 고민을 디테일한 설계와 마감으로 풀어냅니다",
            "transOut": "light_leak",
            "sfxCue": {"kind": "sub_swish", "offsetSec": 0.05},
            "voice": "",
        },

        # =================== CH 02 (00:35~01:12) 우진토탈하우징 3단계 해결 시스템 ===================
        {
            "id": "s09", "ch": "02", "chTitle": "고민을 끝내는 우진토탈하우징 3단계 맞춤 해결법",
            "chBadge": "해결 1단계 · 정밀 실측", "program": "설계",
            "renderMode": "overlay", "fxType": "overlay_video", "transIn": "light_leak",
            "videoPath": v_boy_ceo_talk, "videoStartSec": 135.0, "videoSpeed": 1.05,
            "ebsCaption": {"type": "main", "tag": "해결 1단계", "text": "가구보다 먼저 [정밀한 현장 실측]{부터} 시작합니다"},
            "source": "우진토탈하우징 현장 실측",
            "voice": "우진토탈하우징은 가구 추천보다 정밀한 현장 실측부터 시작합니다.",
        },
        {
            "id": "s10", "ch": "02", "chBadge": "해결 1단계 · 정밀 실측", "program": "설계",
            "renderMode": "overlay", "fxType": "overlay_video",
            "videoPath": v_boy_ceo_talk, "videoStartSec": 450.0, "videoSpeed": 1.05,
            "ebsCallout": {"target": [620, 440], "labelPos": [760, 260], "title": "벽 기울기 · 천장 보 실측", "sub": "방문 반경·배관 간섭 사전 차단"},
            "ebsCaption": {"type": "main", "text": "벽 기울기·천장 보·배관 간섭까지 [착공 전 계산]"},
            "sfxCue": {"kind": "ui_tick", "offsetSec": 0.42},
            "voice": "벽 기울기와 천장 보, 방문 반경과 에어컨 배관 간섭까지 착공 전에 전부 계산합니다.",
        },
        {
            "id": "s11", "ch": "02", "chBadge": "해결 2단계 · 실물 매칭", "program": "쇼룸",
            "renderMode": "full", "fxType": "parallax", "panDir": -1, "rackFocus": True,
            "imagePath": outpaint_swatches,
            "ebsCaption": {"type": "main", "tag": "해결 2단계", "text": "사상구 1층 건자재 · 2층 쇼룸 [실물 컬러 매칭]"},
            "source": "우진토탈하우징 2층 쇼룸 자재 매칭",
            "voice": "2단계는 사상구 1층 건자재 매장과 2층 쇼룸에서 벽지, 필름, 가구를 실물로 맞춥니다.",
        },
        {
            "id": "s12", "ch": "02", "chBadge": "해결 3단계 · 사전 3D", "program": "3D검증",
            "renderMode": "full", "fxType": "ebs_slider",
            "leftImagePath": _p(pub_proj / "busan-nfqs-conference-room-public" / "after-01.webp"),
            "rightImagePath": _p(pub_proj / "busan-nfqs-conference-room-public" / "cover.webp"),
            "leftLabel": "국립수산물품질관리원 3D", "rightLabel": "관공서 실제 완공",
            "ebsCaption": {"type": "main", "tag": "해결 3단계", "text": "관공서부터 아파트까지 검증된 [사전 3D 시뮬레이션]"},
            "sfxCue": {"kind": "slider_sweep", "offsetSec": 0.55},
            "voice": "3단계는 국립수산물품질관리원 같은 관공서부터 검증된 사전 3D 시뮬레이션입니다.",
        },
        {
            "id": "s13", "ch": "02", "chBadge": "해결 3단계 · 사전 3D", "program": "3D검증",
            "renderMode": "overlay", "fxType": "overlay_video",
            "videoPath": v_boy_team, "videoStartSec": 48.0, "videoSpeed": 1.05,
            "ebsPip": {"x": 1350, "y": 175, "w": 480, "h": 285, "label": "김해 3D 사전 시안", "delaySec": 0.30},
            "extraImagePath": _p(pub_proj / "gimhae-samgye-gusan-ipark-kids-room" / "after-02.webp"),
            "ebsCaption": {"type": "hand", "text": ["부모님과 아이가 조명과 수납을", "눈으로 먼저 보고 확정합니다"], "glow": "blue"},
            "source": "김해 삼계구산아이파크 3D · 실제 현장",
            "voice": "시공 전에 부모님과 아이가 조명과 수납 분할을 눈으로 먼저 보고 확정합니다.",
        },
        {
            "id": "s14", "ch": "02", "chBadge": "3D 그대로 완공", "program": "3D검증",
            "renderMode": "full", "fxType": "ebs_slider",
            "leftImagePath": _p(dr_lib / "0102.jpg"), "rightImagePath": _p(dr_yeonsan / "IMG_6629.jpeg"),
            "leftLabel": "사전 3D 도면", "rightLabel": "연산 파크시티 실준공",
            "ebsCaption": {"type": "main", "text": "3D 도면 그대로 [디테일한 완성] — 현장 재시공 없음", "highlight": True},
            "sfxCue": {"kind": "slider_sweep", "offsetSec": 0.55},
            "voice": "도면 오차를 착공 전에 끝내기 때문에 실제 시공 후 후회나 재시공이 없습니다.",
        },
        {
            "id": "s15", "ch": "02", "chBadge": "3D 그대로 완공", "program": "시공",
            "renderMode": "overlay", "fxType": "overlay_video", "transOut": "light_leak",
            "videoPath": v_boy_tour, "videoStartSec": 18.0, "videoSpeed": 1.05,
            "ebsCaption": {"type": "aside", "text": "(좁은 방일수록 공정 순서와 디테일이 전부입니다)"},
            "source": "부산 정관 한진해모로 실제 시공",
            "voice": "좁은 방일수록 자재보다 실측과 설계, 공정 순서가 결과를 가릅니다.",
        },

        # =================== CH 03 (01:20~01:46) 검증된 정품 모듈 결합 (≤ 25%) ===================
        {
            "id": "s16", "ch": "03", "chTitle": "정밀 설계 위에 결합하는 검증된 정품 모듈 · 현대리바트 더룸",
            "chBadge": "공식 정품 모듈", "program": "더룸",
            "renderMode": "full", "fxType": "parallax", "panDir": -1,
            "imagePath": _p(dr_lib_root / "KakaoTalk_20250501_154712306.jpg"),
            "ebsCaption": {"type": "main", "tag": "공식 파트너", "text": "설계 위{에} 결합하는 정품 모듈 [현대리바트 더룸]"},
            "voice": "이 정밀한 설계 위에 결합하는 하드웨어가 공식 파트너 현대리바트 더룸입니다.",
        },
        {
            "id": "s17", "ch": "03", "chBadge": "초등 미니도서관", "program": "더룸",
            "renderMode": "overlay", "fxType": "scan_wipe_video",
            "videoPath": v_yeon_tour, "videoStartSec": 6.0, "videoSpeed": 1.05,
            "blueprintPath": bp_yeonsan, "scanStartSec": 0.25, "scanDurSec": 2.0,
            "ebsCaption": {"type": "main", "text": "초등 미니도서관{은} 3D 그대로 [포근한 독서 아지트]"},
            "source": "부산 연산 더샵파크시티 34평",
            "sfxCue": {"kind": "laser_scan", "offsetSec": 0.25},
            "voice": "초등학생 미니도서관은 3D 설계 그대로 포근한 부클레 독서 아지트가 되고,",
        },
        {
            "id": "s18", "ch": "03", "chBadge": "초등 미니도서관", "program": "더룸",
            "renderMode": "overlay", "fxType": "overlay_video",
            "videoPath": v_yeon_staff, "videoStartSec": 50.0, "videoSpeed": 1.05,
            "ebsCallout": {"target": [1080, 390], "labelPos": [1320, 260], "title": "매립 독서등 · 부클레 소파", "sub": "아이가 스스로 앉아 책 읽는 공간", "inverse": True},
            "ebsCaption": {"type": "main", "text": "매립 독서등{과} 부클레 소파{로} [스스로 책 읽는 방]"},
            "sfxCue": {"kind": "ui_tick", "offsetSec": 0.42},
            "voice": "스위치 매립 독서등과 부클레 소파 덕분에 아이가 스스로 들어가 책을 읽습니다.",
        },
        {
            "id": "s19", "ch": "03", "chBadge": "중·고등 스터디카페", "program": "더룸",
            "renderMode": "full", "fxType": "parallax", "panDir": 1, "transIn": "whip_left",
            "imagePath": _p(dr_lib / "큰방2.png"),
            "ebsCaption": {"type": "main", "text": "중·고등·성인 방{은} 집중력을 높이는 [스터디카페 모듈]"},
            "sfxCue": {"kind": "sub_swish", "offsetSec": 0.0},
            "voice": "중고등학생과 성인 방은 집중력을 높이는 스터디카페 모듈로 구성합니다.",
        },
        {
            "id": "s20", "ch": "03", "chBadge": "친환경 · 3년 A/S", "program": "더룸",
            "renderMode": "overlay", "fxType": "overlay_video", "transIn": "whip_right",
            "videoPath": v_boy_tour, "videoStartSec": 118.0, "videoSpeed": 1.05,
            "ebsCaption": {"type": "big", "text": "친환경 E0 [3년 무상 A/S]"},
            "sfxCue": {"kind": "ui_tick", "offsetSec": 0.15},
            "voice": "전 구간 친환경 E0 보드와 업계 최초 3년 무상 A/S가 기본입니다.",
        },
        {
            "id": "s21", "ch": "03", "chBadge": "집 구조 맞춤 재설계", "program": "설계",
            "renderMode": "overlay", "fxType": "overlay_video", "transOut": "light_leak",
            "videoPath": v_boy_ceo_talk, "videoStartSec": 765.0, "videoSpeed": 1.05,
            "ebsCaption": {"type": "main", "text": "단순 조립 아닌 [팬트리·조명·도배] 일괄 재설계"},
            "voice": "기성 패키지 단순 조립이 아니라 집 구조에 맞춰 조명과 도배까지 재설계합니다.",
        },

        # =================== CH 04 (01:46~02:40) 실제 4K 시공으로 증명하는 해결 결과 ===================
        {
            "id": "s22", "ch": "04", "chTitle": "실제 4K 시공 투어 · 부산·창원·울산 해결 사례",
            "chBadge": "시공 사례 ① · 정관 남아방", "program": "4K현장",
            "renderMode": "overlay", "fxType": "scan_wipe_video", "transIn": "light_leak",
            "videoPath": v_boy_tour, "videoStartSec": 1.5, "videoSpeed": 1.05,
            "blueprintPath": bp_jeonggwan, "scanStartSec": 0.22, "scanDurSec": 1.95,
            "ebsCaption": {"type": "main", "tag": "부산 정관 39평", "text": "창가 라인에 딱 맞춘 [디테일한] L자 책상"},
            "source": "부산 정관 한진해모로 남아방",
            "sfxCue": {"kind": "laser_scan", "offsetSec": 0.22},
            "voice": "실제 해결 사례입니다. 부산 정관 한진해모로 남아방, 창가 라인에 딱 맞춘 디테일한 L자 책상입니다.",
        },
        {
            "id": "s23", "ch": "04", "chBadge": "시공 사례 ① · 정관 남아방", "program": "4K현장",
            "renderMode": "overlay", "fxType": "overlay_video",
            "videoPath": v_boy_ceo, "videoStartSec": 34.0, "videoSpeed": 1.05,
            "ebsCaption": {"type": "main", "text": "붙박이장 안쪽 깊은 [3단 서랍]{으로} 옷장 걱정 끝"},
            "voice": "붙박이장 문을 열어보면 깊은 3단 서랍과 행거가 들어가 사계절 옷이 깔끔히 정리됩니다.",
        },
        {
            "id": "s24", "ch": "04", "chBadge": "시공 사례 ① · 정관 남아방", "program": "4K현장",
            "renderMode": "overlay", "fxType": "overlay_video",
            "videoPath": v_boy_tour, "videoStartSec": 198.0, "videoSpeed": 1.05,
            "ebsCallout": {"target": [1455, 455], "labelPos": [1120, 290], "title": "안전 유압 댐퍼 플랩장", "sub": "부드러운 닫힘 · 모서리 라운딩", "inverse": True},
            "ebsCaption": {"type": "main", "text": "머리맡 플랩장{엔} [유압 댐퍼]{로} 아이 안전까지"},
            "sfxCue": {"kind": "ui_tick", "offsetSec": 0.42},
            "voice": "머리맡 플랩장엔 부드럽게 닫히는 유압 댐퍼를 넣어 아이 손 끼임을 막았습니다.",
        },
        {
            "id": "s25", "ch": "04", "chBadge": "시공 사례 ① · 정관 여중학생방", "program": "4K현장",
            "renderMode": "full", "fxType": "ebs_slider",
            "leftImagePath": _p(dr_girl / "1.jpg"), "rightImagePath": _p(dr_girl / "2.jpg"),
            "leftLabel": "시공 전 빈 방", "rightLabel": "여중학생방 완공",
            "ebsCaption": {"type": "main", "text": "텅 빈 작은 방{이} [완전히 다른 공간]{으로} 변신"},
            "sfxCue": {"kind": "slider_sweep", "offsetSec": 0.55},
            "voice": "바로 옆 여중학생 방도 텅 빈 공간에서 완전히 다른 방으로 바뀌었습니다.",
        },
        {
            "id": "s26", "ch": "04", "chBadge": "시공 사례 ① · 정관 여중학생방", "program": "4K현장",
            "renderMode": "overlay", "fxType": "overlay_video", "transIn": "whip_left",
            "videoPath": v_girl_pan, "videoStartSec": 28.0, "videoSpeed": 1.06,
            "ebsCallout": {"target": [920, 440], "labelPos": [1200, 270], "title": "파스텔 핑크 · 타공보드", "sub": "책상·간접조명·북가이드 일체"},
            "ebsCaption": {"type": "main", "text": "파스텔 핑크 포인트장{과} [대형 타공보드] 일체 마감"},
            "sfxCue": {"kind": "ui_tick", "offsetSec": 0.42},
            "voice": "파스텔 핑크 포인트장과 대형 타공보드, 간접 조명으로 학습과 취향을 모두 담았고,",
        },
        {
            "id": "s27", "ch": "04", "chBadge": "시공 사례 ① · 침대 하부 수납", "program": "4K현장",
            "renderMode": "overlay", "fxType": "overlay_video",
            "videoPath": v_boy_team, "videoStartSec": 270.0, "videoSpeed": 1.05,
            "ebsCaption": {"type": "main", "tag": "수납 해결", "text": "매트리스 아래 전체{가} [대형 비밀 수납창고]"},
            "voice": "매트리스 아래 전체는 계절 옷과 대형 캐리어까지 들어가는 비밀 수납창고로 살렸습니다.",
        },
        {
            "id": "s28", "ch": "04", "chBadge": "시공 사례 ② · 연산 파크시티", "program": "4K현장",
            "renderMode": "full", "fxType": "parallax", "panDir": 1,
            "imagePath": _p(dr_yeonsan / "IMG_6640.jpeg"),
            "ebsPip": {"x": 86, "y": 195, "w": 420, "h": 255, "label": "3D 설계 시안", "delaySec": 0.35},
            "extraImagePath": _p(dr_lib / "작은방1.png"),
            "ebsCallout": {"target": [1460, 500], "labelPos": [1180, 300], "title": "도어 안쪽 숨은 전신거울", "sub": "공간 낭비 ZERO 설계", "inverse": True},
            "ebsCaption": {"type": "main", "tag": "부산 연산 34평", "text": "붙박이장 문 안쪽{에} [전신거울]{을} 숨겼습니다"},
            "sfxCue": {"kind": "ui_tick", "offsetSec": 0.42},
            "voice": "연산 더샵파크시티는 3D와 똑같이 완성하고 도어 안쪽에 전신거울을 숨겼습니다.",
        },
        {
            "id": "s29", "ch": "04", "chBadge": "시공 사례 ③ · 창원 프리빌리지", "program": "4K현장",
            "renderMode": "full", "fxType": "scan_wipe_image",
            "imagePath": outpaint_changwon, "blueprintPath": bp_changwon,
            "scanStartSec": 0.25, "scanDurSec": 2.05,
            "ebsCaption": {"type": "main", "tag": "창원 33평", "text": "거실 기둥·창가 [정밀 풀월] 매트 화이트 책장"},
            "source": "창원 프리빌리지 1차 33평",
            "sfxCue": {"kind": "laser_scan", "offsetSec": 0.25},
            "voice": "창원 프리빌리지 33평은 거실 기둥에 맞춰 정밀하게 풀월 책장을 시공했습니다.",
        },
        {
            "id": "s30", "ch": "04", "chBadge": "시공 사례 ④ · 울산 우미린", "program": "4K현장",
            "renderMode": "full", "fxType": "parallax", "panDir": -1,
            "imagePath": _p(pub_proj / "ulsan-daun2-umirin-34py-interior" / "cover.webp"),
            "ebsCallout": {"target": [1100, 240], "labelPos": [760, 310], "title": "LX 디아망 · 라인조명 · 무몰딩", "sub": "도배·조명·가구 원스톱 마감"},
            "ebsCaption": {"type": "main", "tag": "울산 34평", "text": "[LX 디아망 · 라인조명 · 무몰딩] 일괄 마감"},
            "source": "울산 다운2 우미린더시그니처 34평",
            "sfxCue": {"kind": "ui_tick", "offsetSec": 0.42},
            "voice": "울산 우미린 34평은 LX 디아망 도배와 라인조명, 무몰딩을 한 번에 마감했습니다.",
        },
        {
            "id": "s31", "ch": "04", "chBadge": "디테일 밀착 마감 기술", "program": "마감",
            "renderMode": "overlay", "fxType": "overlay_video", "transIn": "whip_right",
            "videoPath": v_girl_pan, "videoStartSec": 12.0, "videoSpeed": 1.05,
            "ebsCaption": {"type": "title2", "line1": "구축 아파트 휜 벽과 천장 보", "line2": "디테일한 마감"},
            "source": "부산 정관 한진해모로 실제 시공",
            "sfxCue": {"kind": "sub_swish", "offsetSec": 0.12},
            "voice": "구축 아파트의 휜 벽과 천장 보도 빈틈없이 정밀하게 밀착 마감하는 것이 진짜 기술입니다.",
        },
        {
            "id": "s32", "ch": "04", "chBadge": "전담팀 공정 연계", "program": "마감",
            "renderMode": "overlay", "fxType": "overlay_video",
            "videoPath": v_boy_tour, "videoStartSec": 105.0, "videoSpeed": 1.05,
            "ebsCallout": {"target": [860, 350], "labelPos": [1180, 255], "title": "목공·필름·도배·전기 전담팀", "sub": "한 공정 연계 책임 시공", "inverse": True},
            "ebsCaption": {"type": "main", "text": "목공·필름·도배·전기 [전담팀 연계]{로} 완벽 마감"},
            "sfxCue": {"kind": "ui_tick", "offsetSec": 0.42},
            "voice": "목공, 필름, 도배, 전기 전담팀이 한 공정으로 연계되기에 가능한 마감입니다.",
        },
        {
            "id": "s33", "ch": "04", "chBadge": "우진의 기준", "program": "마감",
            "renderMode": "overlay", "fxType": "overlay_video", "transOut": "light_leak",
            "videoPath": v_boy_team, "videoStartSec": 155.0, "videoSpeed": 1.05,
            "ebsCaption": {"type": "hand", "text": ["불편함을 먼저 듣고 디테일하게 책임지는 것", "그게 우진토탈하우징의 기준입니다"], "glow": "orange"},
            "voice": "불편함을 먼저 듣고 디테일한 마감까지 끝까지 책임지는 것, 그게 우진토탈하우징의 기준입니다.",
        },

        # =================== CH 05 (02:40~03:02) 무료 3D 상담 & 따뜻한 브랜드 엔딩 ===================
        {
            "id": "s34", "ch": "05", "chTitle": "부산·경남·울산 무료 현장 실측 & 3D 설계 상담 안내",
            "chBadge": "원스톱 인프라", "program": "상담",
            "renderMode": "overlay", "fxType": "overlay_video", "transIn": "light_leak",
            "videoPath": v_girl_ceo, "videoStartSec": 82.0, "videoSpeed": 1.05,
            "ebsCaption": {"type": "main", "tag": "사상구 직영", "text": "1층 건자재 · 2층 쇼룸 · [관공서 실적 전담팀]"},
            "voice": "1층 건자재 도소매, 2층 쇼룸, 여성기업 관공서 실적 전담팀이 끝까지 함께합니다.",
        },
        {
            "id": "s35", "ch": "05", "chBadge": "무료 실측 · 3D 제안", "program": "상담",
            "renderMode": "overlay", "fxType": "overlay_video",
            "videoPath": v_girl_ceo, "videoStartSec": 470.0, "videoSpeed": 1.05,
            "ebsCaption": {"type": "main", "text": "부산·경남·울산 [무료 실측 · 3D 사전 설계] 제안", "highlight": True},
            "voice": "부산, 경남, 울산 어디든 무료 현장 실측과 3D 사전 설계를 제안해 드립니다.",
        },
        {
            "id": "s36", "ch": "05", "chBadge": "맞춤 상담 신청", "program": "상담",
            "renderMode": "overlay", "fxType": "overlay_video", "transOut": "light_leak",
            "videoPath": v_girl_pan, "videoStartSec": 4.0, "videoSpeed": 1.05,
            "ebsCaption": {"type": "q", "text": "방 크기와 학년, [고정 댓글]로 남겨주시겠어요?"},
            "sfxCue": {"kind": "ui_tick", "offsetSec": 0.15},
            "voice": "고정 댓글에 방 크기와 학년을 남겨주시면 맞춤 설계안을 바로 안내해 드리겠습니다.",
        },
        {
            "id": "s37", "ch": "05", "chBadge": "", "hideChrome": True,
            "renderMode": "full", "fxType": "ebs_endcard", "fixedDur": 5.00,
            "imagePath": _p(dr_girl / "16.jpg"),
            "sfxCue": {"kind": "sub_swish", "offsetSec": 0.05},
            "voice": "우진토탈하우징, 우진인테리어디자인이었습니다.",
        },
    ]

    # Attach EBS styleMode + real official logo to every single scene
    for sc in scenes:
        sc["styleMode"] = "ebs"
        sc["logoPath"] = real_logo
        sc["logoInvertWhite"] = sc["fxType"] != "ebs_endcard"

    # Pre-render structural gate assertions
    seen_imgs: set[str] = set()
    consec_non_vid = 0
    max_consec_non_vid = 0
    callout_count = 0
    prev_callout = False
    for sc in scenes:
        is_vid = sc["renderMode"] == "overlay"
        if is_vid:
            consec_non_vid = 0
        else:
            consec_non_vid += 1
            max_consec_non_vid = max(max_consec_non_vid, consec_non_vid)
        for k in ("imagePath", "leftImagePath", "rightImagePath"):
            if sc.get(k):
                norm = os.path.normcase(os.path.abspath(sc[k]))
                if norm in seen_imgs:
                    raise ValueError(f"ZERO-REPEAT VIOLATION on {sc['id']}: {sc[k]}")
                seen_imgs.add(norm)
        has_c = bool(sc.get("ebsCallout"))
        if has_c:
            callout_count += 1
            if prev_callout:
                raise ValueError(f"CONSECUTIVE CALLOUT VIOLATION on {sc['id']}")
        prev_callout = has_c

    # Permanent Guard: Block misleading absolute unit claims (1mm/0mm/오차 ZERO) forever!
    misleading_pat = re.compile(r"(?:[01]\s*mm|[01]\s*미리|[01]\s*밀리미터|오차\s*ZERO|오차\s*0)", re.IGNORECASE)
    for sc in scenes:
        blob = json.dumps({
            "chBadge": sc.get("chBadge", ""), "bumperTitle": sc.get("bumperTitle", ""),
            "bumperSub": sc.get("bumperSub", ""), "ebsCaption": sc.get("ebsCaption", {}),
            "ebsCallout": sc.get("ebsCallout", {}), "voice": sc.get("voice", ""),
        }, ensure_ascii=False)
        m = misleading_pat.search(blob)
        if m:
            raise ValueError(f"MISLEADING UNIT CLAIM BLOCKED on {sc['id']}: '{m.group(0)}' -> use 정밀한 실측/디테일한 마감!")

    assert max_consec_non_vid <= 3, f"max_consec_still={max_consec_non_vid} > 3"
    print(
        f"[PRE-CHECK PASS] scenes={len(scenes)} | unique_imgs={len(seen_imgs)} (0 repeats) | "
        f"max_consec_still={max_consec_non_vid} (<=3) | ebs_callouts={callout_count} (0 consec) | misleading_units=0"
    )
    return scenes


def build_v5_upload_info(chapters: list[dict[str, Any]], total_sec: float, metrics: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    title = "2~3평 좁은 아이방, 왜 가구만 바꿔선 답답할까요? (고민 해결 정밀 맞춤 설계·4K 실물 3분 총정리)"
    ch_lines = "\n".join(f"{c['timestamp']} {c['title']}" for c in chapters)
    longform_utm = "https://woojin-total-housing.pages.dev/?utm_source=youtube&utm_medium=longform#reservation"

    raw_desc = (
        "아이 방에 책상 넣고, 침대 넣고, 옷장까지 넣으면 방문도 제대로 안 열리고 애매한 틈새에 먼지만 쌓이죠.\n"
        "실제로 부모님들이 가장 많이 후회하는 공정 순서 꼬임·창문/에어컨 배관 간섭·구축 휜 벽면 틈새 문제를 "
        "우진토탈하우징 (우진인테리어디자인)이 정밀한 현장 실측, 사상구 쇼룸 실물 매칭, 사전 3D 시뮬레이션, "
        "그리고 검증된 현대리바트 더룸 정품 모듈과 전담팀 연계 디테일 마감으로 어떻게 해결하는지 3분 안에 정리했습니다.\n\n"
        "[타임라인 챕터]\n"
        f"{ch_lines}\n\n"
        "[영상 등장 실제 시공 후기 5선]\n"
        "- 부산 정관 한진해모로 (남아방·여중학생방): https://blog.naver.com/woojin0141/224230296999\n"
        "- 창원 프리빌리지 1차 33평 (풀월 매트 화이트 책장): https://blog.naver.com/woojin0141/224493127925\n"
        "- 울산 다운2 우미린더시그니처 34평 (LX 디아망·라인조명·무몰딩): https://blog.naver.com/woojin0141/224442826571\n"
        "- 김해 삼계구산아이파크 맞춤가구: https://blog.naver.com/woojin0141/224446585918\n"
        "- 해양수산부 국립수산물품질관리원 (관공서 3D·완공): https://blog.naver.com/woojin0141/224379255140\n\n"
        "#우진토탈하우징 #부산맞춤가구 #좁은방인테리어 #리바트더룸 #아이방인테리어"
    )
    clean_desc_tags, clean_tags = enforce_hashtag_hygiene(raw_desc, platform="youtube", max_tags=5, require_shorts_tag=False)
    qgate = run_youtube_quality_gate(title, clean_desc_tags, slug="woojin-design-system-v5-ebs-3min")
    clean_title = qgate["title"]
    clean_desc = qgate["description"].replace("utm_medium=shorts", "utm_medium=longform")

    assert "utm_medium=longform" in clean_desc and "utm_medium=shorts" not in clean_desc
    assert len(clean_tags) == 5
    assert "우진토탈하우징 (우진인테리어디자인)" in clean_desc
    assert "동래점" not in clean_desc

    pinned = (
        "우리 아이 방 크기(예: 2.5평·3평)와 학년, 또는 현재 가장 불편한 점을 댓글로 남겨주시면 "
        "우진토탈하우징 (우진인테리어디자인)에서 3D 맞춤 해결 방향을 바로 안내해 드립니다.\n"
        f"▶ 무료 실측·2층 쇼룸 예약: {longform_utm} | 대표전화 051-311-0141"
    )

    info_txt = (
        "========================================================\n"
        "우진토탈하우징 (우진인테리어디자인) 3분 롱폼 v5.0 EBS 방송 스타일 (2026-12-26)\n"
        "========================================================\n\n"
        f"[최종 영상] {OUT_DIR / 'woojin-design-system-v5-ebs-3min_16x9.mp4'}\n"
        f"[대표 썸네일 A안] {OUT_DIR / 'thumbnail_v5_16x9.png'}\n"
        f"[비교 썸네일 B안] {OUT_DIR / 'thumbnail_v5_B_16x9.png'}\n"
        f"[규격·품질] 1920x1080 30fps · {_fmt_ts(total_sec)} ({total_sec:.2f}초) · {metrics['avg_bitrate_mbps']:.2f} Mbps · {metrics['file_size_mb']:.1f} MB\n"
        f"[공통 품질 게이트] {'PASS' if qgate['ok'] else 'WARN'} | 오타교정 {len(qgate['typo_fixes'])}건 · 구문구제거 {len(qgate['legacy_removed'])}건 · 태그 {len(clean_tags)}/5개\n\n"
        f"[유튜브 추천 제목]\n{clean_title}\n\n"
        f"[유튜브 설명란]\n{clean_desc}\n\n"
        f"[고정 댓글 추천]\n{pinned}\n"
    )
    return info_txt, {"ok": qgate["ok"], "title": clean_title, "tags": clean_tags, "typo_fixes": qgate["typo_fixes"], "legacy_removed": qgate["legacy_removed"]}


def make_v5_qa_contact_sheet(mp4_path: Path, scenes: list[dict[str, Any]], out_png: Path) -> None:
    """Extract 9 showcase EBS broadcast cuts (3x3): hand, Q, tag+highlighter, bumper, callout, slider, PIP, title2, real-logo endcard!"""
    pick_ids = ["s01", "s05", "s08", "s10", "s12", "s18", "s28", "s31", "s37"]
    by_id = {sc["id"]: sc for sc in scenes}
    tw, th = 640, 360
    sheet = Image.new("RGB", (tw * 3, th * 3), (18, 18, 18))
    dr = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype(r"C:\Windows\Fonts\GmarketSansTTFBold.ttf", 16)
    except Exception:
        font = ImageFont.load_default()

    tmp_frame_dir = OUT_DIR / "_tmp_qa_frames"
    tmp_frame_dir.mkdir(exist_ok=True)
    for idx, sid in enumerate(pick_ids):
        sc = by_id[sid]
        offset = min(sc["durationSec"] * 0.42, max(0.3, sc["durationSec"] - 1.2))
        ts = sc["sceneStartGlobal"] + offset
        jpg = tmp_frame_dir / f"{sid}.png"
        if sid == "s37":
            cmd_f = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-sseof", "-2.2", "-i", str(mp4_path), "-frames:v", "1", str(jpg)]
        else:
            cmd_f = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{ts:.2f}", "-i", str(mp4_path), "-frames:v", "1", str(jpg)]
        subprocess.run(cmd_f, check=True)
        r, c = divmod(idx, 3)
        im = Image.open(jpg).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        sheet.paste(im, (c * tw, r * th))
        dr.rectangle((c * tw, r * th, c * tw + 260, r * th + 26), fill=(18, 18, 18))
        ctype = (sc.get("ebsCaption") or {}).get("type", sc["fxType"])
        dr.text((c * tw + 8, r * th + 5), f"{sid} · {ctype} @ {ts:.1f}s", font=font, fill=(255, 164, 27))

    sheet.save(out_png, "PNG")
    shutil.rmtree(tmp_frame_dir, ignore_errors=True)
    print(f"[QA CONTACT SHEET] Saved: {out_png}")


def _sha1(obj: Any) -> str:
    return hashlib.sha1(json.dumps(obj, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:12]


def _make_preview_sheets(scenes: list[dict[str, Any]], prev_dir: Path, out_dir: Path) -> list[Path]:
    out_paths = []
    chunks = [(scenes[:20], out_dir / "preview_sheet_01.jpg"), (scenes[20:], out_dir / "preview_sheet_02.jpg")]
    for chunk, sp in chunks:
        cols = 4
        rows = (len(chunk) + cols - 1) // cols
        tw, th = 480, 270
        im_s = Image.new("RGB", (tw * cols, th * rows), (15, 15, 15))
        dr = ImageDraw.Draw(im_s)
        for i, sc in enumerate(chunk):
            fp = prev_dir / f"{sc['id']}.jpg"
            if fp.exists():
                r, c = divmod(i, cols)
                im = Image.open(fp).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
                im_s.paste(im, (c * tw, r * th))
                dr.rectangle((c * tw, r * th, c * tw + 220, r * th + 20), fill=(0, 0, 0))
                dr.text((c * tw + 5, r * th + 3), f"{sc['id']} [{sc['renderMode'][:3]}:{sc['fxType']}]", fill=(255, 220, 60))
        im_s.save(sp, quality=88)
        out_paths.append(sp)
    return out_paths


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview-only", action="store_true", help="10-second 1-frame/scene visual QA preview (0 TTS API calls, 0 full render)")
    ap.add_argument("--skip-encode", action="store_true")
    args = ap.parse_args()

    load_all_env()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    cache_dir = OUT_DIR / "_cache"
    tts_cache_dir = cache_dir / "tts_cache"
    pad_tts_dir = cache_dir / "tts_pad"
    clips_cache_dir = cache_dir / "clips_cache"
    for d in (cache_dir, tts_cache_dir, pad_tts_dir, clips_cache_dir):
        d.mkdir(parents=True, exist_ok=True)

    print(f"[1/6] 3분 롱폼 v5.1 (EBS 스타일 · 영구 캐시 · 1mm/0mm 방지 가드) 검증 중...")
    scenes = build_v5_ebs_storyboard()

    # Fast 10-second 37-cut visual preview mode (ZERO TTS API calls, ZERO full video render!)
    if args.preview_only:
        prev_dir = cache_dir / "preview"
        for sc in scenes:
            sc["durationSec"] = float(sc.get("fixedDur") or 4.5)
            sc["fps"] = FPS
        manifest_path = cache_dir / "preview_manifest.json"
        manifest_path.write_text(json.dumps({"ffmpegExe": FFMPEG, "tmpDir": str(cache_dir), "scenes": scenes}, ensure_ascii=False, indent=2), encoding="utf-8")
        subprocess.run([
            "node", str(HERE / "ae_vfx_renderer.mjs"),
            "--manifest", str(manifest_path), "--ffmpeg", FFMPEG,
            "--workers", "4", "--port", "9361", "--preview-dir", str(prev_dir),
        ], check=True)
        sheets = _make_preview_sheets(scenes, prev_dir, OUT_DIR)
        print("[PREVIEW READY]", [str(s) for s in sheets])
        return

    # Step 2: Hash-cached Gemini TTS 1.08x (ONLY synthesizes changed/uncached sentences!)
    print(f"[2/6] Gemini TTS {VOICE_SPEED:.2f}x 영구 해시 캐시 합성 (변경된 문장만 호출)...")
    spoken_scenes = [sc for sc in scenes if sc.get("voice")]
    raw_wav_map: dict[str, Path] = {}
    missing_spoken: list[dict[str, Any]] = []
    for sc in spoken_scenes:
        h = _sha1({"voice": sc["voice"], "speed": VOICE_SPEED, "model": "g38_kore"})
        cached_wav = tts_cache_dir / f"{sc['id']}_{h}.wav"
        if cached_wav.exists() and cached_wav.stat().st_size > 2000:
            raw_wav_map[sc["id"]] = cached_wav
        else:
            missing_spoken.append({"id": sc["id"], "voice": sc["voice"], "cache_target": cached_wav})

    print(f"  -> TTS 캐시 적중: {len(raw_wav_map)}/{len(spoken_scenes)}컷 | 신규 합성 필요: {len(missing_spoken)}컷")
    if missing_spoken:
        tmp_tts = cache_dir / "_tmp_tts_batch"
        tmp_tts.mkdir(exist_ok=True)
        for i in range(0, len(missing_spoken), 8):
            chunk = missing_spoken[i:i + 8]
            items = [{"id": x["id"], "voice": x["voice"]} for x in chunk]
            batch_out = synth_gemini_tts_voices(
                items, tmp_tts, fmt="viral_story_letterbox", voice_name="Kore",
                lead_pad_sec=0.05, tail_pad_sec=0.0, speed_factor=VOICE_SPEED,
            )
            for x in chunk:
                val = batch_out[x["id"]]
                src_w = val[0] if isinstance(val, tuple) else val
                shutil.copy2(src_w, x["cache_target"])
                raw_wav_map[x["id"]] = x["cache_target"]

    scene_audio_map: dict[str, Path] = {}
    for sc in scenes:
        sid = sc["id"]
        is_vid = sc["renderMode"] == "overlay"
        if sc.get("fixedDur"):
            dur = float(sc["fixedDur"])
            if sid in raw_wav_map:
                out_w = pad_tts_dir / f"{sid}.wav"
                _pad_and_trim_wav(raw_wav_map[sid], out_w, pad_after=SENTENCE_PAD_SEC, fixed_dur=dur)
                scene_audio_map[sid] = out_w
            sc["durationSec"] = dur
        elif sid in raw_wav_map:
            out_w = pad_tts_dir / f"{sid}.wav"
            max_cap = None if is_vid else 5.40
            dur = _pad_and_trim_wav(raw_wav_map[sid], out_w, pad_after=SENTENCE_PAD_SEC, max_dur=max_cap)
            scene_audio_map[sid] = out_w
            sc["durationSec"] = round(dur, 3)
        else:
            sc["durationSec"] = float(sc.get("fixedDur", 1.90))

    # Keep total runtime cleanly inside exact 3-minute target [176.5 .. 184.0]s
    total_sec = sum(sc["durationSec"] for sc in scenes)
    if total_sec < 176.5:
        deficit = 179.5 - total_sec
        vid_scenes = [sc for sc in scenes if sc["renderMode"] == "overlay"]
        add_each = deficit / max(1, len(vid_scenes))
        for sc in vid_scenes:
            sc["durationSec"] = round(sc["durationSec"] + add_each, 3)
            if sc["id"] in scene_audio_map:
                wpath = scene_audio_map[sc["id"]]
                ext_w = pad_tts_dir / f"{sc['id']}_ext.wav"
                run_ffmpeg(["-y", "-i", str(wpath), "-af", f"apad=whole_dur={sc['durationSec']:.4f},atrim=0:{sc['durationSec']:.4f}", "-ac", "1", "-ar", str(SR), str(ext_w)], desc=f"ext_{sc['id']}")
                scene_audio_map[sc["id"]] = ext_w
        total_sec = sum(sc["durationSec"] for sc in scenes)
    elif total_sec > 184.0:
        excess = total_sec - 181.5
        vid_scenes = sorted([sc for sc in scenes if sc["renderMode"] == "overlay"], key=lambda x: -x["durationSec"])
        for sc in vid_scenes:
            if excess <= 0.1:
                break
            trim_s = min(0.55, excess)
            new_d = max(3.6, sc["durationSec"] - trim_s)
            wpath = scene_audio_map[sc["id"]]
            adj_w = pad_tts_dir / f"{sc['id']}_adj.wav"
            tempo = min(1.09, sc["durationSec"] / new_d)
            run_ffmpeg(["-y", "-i", str(wpath), "-af", f"atempo={tempo:.4f},apad=whole_dur={new_d:.4f},atrim=0:{new_d:.4f}", "-ac", "1", "-ar", str(SR), str(adj_w)], desc=f"adj_{sc['id']}")
            scene_audio_map[sc["id"]] = adj_w
            excess -= (sc["durationSec"] - new_d)
            sc["durationSec"] = round(new_d, 3)
        total_sec = sum(sc["durationSec"] for sc in scenes)

    cum = 0.0
    chapters, act_times, seen_ch = [], [], set()
    to_render_ids: list[str] = []
    for sc in scenes:
        sc["sceneStartGlobal"] = round(cum, 3)
        sc["totalVideoSec"] = round(total_sec, 3)
        sc["fps"] = FPS
        # Content-hash clip cache key (excludes volatile paths; includes exact visual/caption/duration!)
        clip_key = _sha1({
            k: v for k, v in sc.items()
            if k not in ("outMp4", "sceneStartGlobal", "totalVideoSec", "voice", "sfxCue")
        })
        clip_path = clips_cache_dir / f"{sc['id']}_{clip_key}.mp4"
        sc["outMp4"] = str(clip_path)
        # Strict clip integrity verification (actual FFmpeg duration probe — catches corrupt moov atoms!)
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
    print(f"  -> 확정 러닝타임: {total_sec:.2f}s ({_fmt_ts(total_sec)}) | 4K 실물 비중: {vid_sec:.1f}s ({vid_ratio*100:.1f}%) | 정지 컷 최대: {max(still_durs):.2f}s")
    assert max(still_durs) <= 5.50
    assert vid_ratio >= 0.40

    print(f"[3/6] EBS 방송 스타일 30fps 렌더링 (캐시 적중 {len(scenes)-len(to_render_ids)}/{len(scenes)}컷 · 신규 렌더링 {len(to_render_ids)}컷)...")
    if to_render_ids:
        manifest_path = cache_dir / "ae_manifest.json"
        manifest_path.write_text(json.dumps({"ffmpegExe": FFMPEG, "tmpDir": str(cache_dir), "scenes": scenes}, ensure_ascii=False, indent=2), encoding="utf-8")
        # Render in fresh Chrome batches of <=18 scenes to guarantee zero GPU compositor exhaustion forever!
        for b_idx in range(0, len(to_render_ids), 18):
            batch_ids = to_render_ids[b_idx:b_idx + 18]
            subprocess.run([
                "node", str(HERE / "ae_vfx_renderer.mjs"),
                "--manifest", str(manifest_path), "--ffmpeg", FFMPEG,
                "--workers", "3", "--port", str(9363 + b_idx), "--only", ",".join(batch_ids),
            ], check=True)

    final_mp4 = OUT_DIR / "woojin-design-system-v5-ebs-3min_16x9.mp4"
    if not (args.skip_encode and final_mp4.exists() and final_mp4.stat().st_size > 150 * 1024 * 1024):
        print("[4/6] 4막 다큐멘터리 BGM 자동 덕킹 + 4종 SFX 마스터 오디오 믹싱 중...")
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
        abs_v = np.abs(voice_buf)
        win = int(0.32 * SR)
        v_env = np.convolve(abs_v, np.ones(win, dtype=np.float32) / float(win), mode="same")
        duck = np.where(v_env > 0.015, 0.22, 0.56).astype(np.float32)
        duck = np.convolve(duck, np.ones(int(0.25 * SR), dtype=np.float32) / float(int(0.25 * SR)), mode="same")

        mix_l = voice_buf * 0.94 + bgm_l * duck * 0.44 + sfx_buf * 0.85
        mix_r = voice_buf * 0.94 + bgm_r * duck * 0.44 + sfx_buf * 0.85
        peak = max(float(np.max(np.abs(mix_l))), float(np.max(np.abs(mix_r))), 1e-4)
        if peak > 0.94:
            mix_l *= 0.94 / peak
            mix_r *= 0.94 / peak
        master_wav = cache_dir / "master_mix_48k.wav"
        _write_stereo_wav(master_wav, mix_l, mix_r)

        print("[5/6] 37개 컷 병합 및 bt709 고화질 마스터 인코딩 (>= 7.0 Mbps, >= 150 MB)...")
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
        ], desc="final_v5_ebs_master")

    size_bytes = final_mp4.stat().st_size
    size_mb = size_bytes / (1024 * 1024)
    actual_mp4_dur = _probe_mp4_dur(final_mp4)
    avg_mbps = (size_bytes * 8.0) / (max(1.0, actual_mp4_dur) * 1_000_000.0)
    print(f"  -> 최종 마스터 완료: {final_mp4.name} | {size_mb:.2f} MB | 실측 {actual_mp4_dur:.2f}s (목표 {total_sec:.2f}s) | {avg_mbps:.2f} Mbps")
    # Permanent Post-Encode Integrity Gate: NEVER allow truncated concat or missing endcard!
    if abs(actual_mp4_dur - total_sec) > 0.60:
        raise RuntimeError(f"FINAL MP4 DURATION DRIFT/TRUNCATION GATE FAIL: actual={actual_mp4_dur:.2f}s vs expected={total_sec:.2f}s")

    print("[6/6] 품질 게이트 검증, 9컷 QA 시트 생성 및 구글 드라이브 동기화 중...")
    metrics = {
        "total_sec": round(total_sec, 2),
        "total_cuts": len(scenes),
        "live_4k_cuts": sum(1 for sc in scenes if sc["renderMode"] == "overlay"),
        "live_4k_sec": round(vid_sec, 2),
        "live_4k_ratio_pct": round(vid_ratio * 100.0, 1),
        "max_still_sec": round(max(still_durs), 2),
        "ebs_callout_count": sum(1 for sc in scenes if sc.get("ebsCallout")),
        "voice_speed": VOICE_SPEED,
        "sentence_pad_sec": SENTENCE_PAD_SEC,
        "file_size_mb": round(size_mb, 2),
        "avg_bitrate_mbps": round(avg_mbps, 2),
    }
    info_txt, qgate_res = build_v5_upload_info(chapters, total_sec, metrics)
    (OUT_DIR / "upload_info.txt").write_text(info_txt, encoding="utf-8")
    (OUT_DIR / "storyboard.json").write_text(json.dumps({
        "ok": True, "version": "v5.1_ebs_broadcast_golden", "title": qgate_res["title"],
        "video": str(final_mp4), "metrics": metrics, "qualityGate": qgate_res, "chapters": chapters,
        "scenes": [{"id": sc["id"], "ch": sc["ch"], "renderMode": sc["renderMode"], "fxType": sc["fxType"],
                    "startSec": sc["sceneStartGlobal"], "durationSec": sc["durationSec"],
                    "captionType": (sc.get("ebsCaption") or {}).get("type", ""), "voice": sc.get("voice", "")} for sc in scenes],
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    make_v5_qa_contact_sheet(final_mp4, scenes, OUT_DIR / "qa_contact_sheet.png")

    for dst_dir in (DRIVE_UPLOAD_DIR, DRIVE_HANDOFF_DIR):
        try:
            dst_dir.mkdir(parents=True, exist_ok=True)
            for fname in (
                "woojin-design-system-v5-ebs-3min_16x9.mp4",
                "thumbnail_v5_16x9.png", "thumbnail_v5_B_16x9.png",
                "upload_info.txt", "storyboard.json", "qa_contact_sheet.png",
            ):
                sf = OUT_DIR / fname
                if sf.exists():
                    shutil.copy2(sf, dst_dir / fname)
            print(f"  [DRIVE SYNC] Copied v5.1 -> {dst_dir}")
        except Exception as e:
            print(f"  [WARN] Drive sync failed ({dst_dir}): {e}")

    print("\n================ v5.1 EBS GOLDEN QA SUMMARY ================")
    print(json.dumps({"metrics": metrics, "qualityGate_ok": qgate_res["ok"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
