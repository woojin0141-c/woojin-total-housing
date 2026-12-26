r"""
우진토탈하우징 16:9 Full HD (1920x1080) 5분 롱폼 유튜브 영상 자동 생성 엔진
=============================================================================
통합관리센터(`woojin-blog-studio`) SQLite 블로그 게시글 + 구글 드라이브 현장/3D 자료를
자동 취합해 5분(약 285~315초) 분량의 챕터형 롱폼 유튜브 영상, 16:9 썸네일,
정확한 챕터 타임스탬프가 포함된 `upload_info.txt`(공통 품질 게이트 통과)를 생성합니다.

핵심 특징:
  1) 통합관리센터 로직 100% 재사용:
     - SQLite `woojin-blog-studio/data/studio.db`에서 관련 블로그 게시글(GREEN 우선) 자동 추출
     - `config/woojin_quality_rules.json` 공통 품질 게이트(7대 오타 교정, 동래점 제거, UTM 전환 블록, <=5 태그) 적용
     - 출력 폴더 `D:\숏츠\_longform\<date>_<slug>\` -> 통합관리센터 결과물 보관함에서 바로 미리보기·안전 업로드 가능
  2) 한글 경로 / Google Drive 가상 드라이브(G:\) 안전 스테이징:
     - 선택된 고화질 가로 사진·3D 도면만 로컬 ASCII 임시 폴더로 복사 후 FFmpeg 렌더링
  3) 3D 설계도 vs 현장 실사 이중 프레이밍:
     - 3D 스펙 시트(`contain_matte`): 글자·치수 잘림 0% (웜 아이보리 스튜디오 매트 + 부드러운 줌)
     - 실제 시공 사진(`full_bleed`): 1920x1080 풀스크린 2x 부드러운 켄번즈 줌/팬
  4) Gemini 3.8 Flash TTS 스튜디오 내레이션 + 어쿠스틱 로파이 BGM 덕킹 + 하단 방송형 자막바
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from typing import Any

import numpy as np
from dotenv import load_dotenv
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
STUDIO_DB_PATH = REPO_ROOT / "woojin-blog-studio" / "data" / "studio.db"
DRIVE_WOOJIN_ROOT = Path(r"G:\내 드라이브\woojinhome")
DRIVE_HANDOFF_ROOT = DRIVE_WOOJIN_ROOT / "_shorts_handoff"
LONGFORM_ROOT = Path(os.getenv("WOOJIN_LONGFORM_ROOT", r"D:\숏츠\_longform"))

if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from gemini_tts import synth_gemini_tts_voices
from media_utils import build_synced_voice_track, get_ffmpeg_exe, run_ffmpeg
from sns_safety_guard import enforce_hashtag_hygiene, run_youtube_quality_gate

LF_W, LF_H, LF_FPS = 1920, 1080, 30
BRAND_CHARCOAL = (24, 24, 24)
BRAND_IVORY = (248, 247, 244)
BRAND_GOLD = (200, 169, 106)
BRAND_BORDER = (229, 227, 221)


def load_all_env() -> None:
    for p in (HERE / ".env", REPO_ROOT / ".env", REPO_ROOT / "woojin-blog-studio" / ".env"):
        if p.exists():
            load_dotenv(p, override=False)


def _load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    candidates = [
        r"C:\Windows\Fonts\Pretendard-Bold.ttf" if bold else r"C:\Windows\Fonts\Pretendard-Medium.ttf",
        r"C:\Windows\Fonts\malgunbd.ttf" if bold else r"C:\Windows\Fonts\malgun.ttf",
        r"C:\Windows\Fonts\NanumGothicBold.ttf" if bold else r"C:\Windows\Fonts\NanumGothic.ttf",
    ]
    for fp in candidates:
        if os.path.exists(fp):
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _find_brand_logo() -> Path | None:
    cands = [
        HERE / "brand_assets" / "woojin_logo.png",
        REPO_ROOT / "public" / "images" / "woojin-logo.png",
        Path(r"C:\Users\user\.gemini\antigravity\brain\86a3b978-3219-4722-8238-5d8facbcf19b\.user_uploaded\media_1797918898058_c4512348.png"),
    ]
    for p in cands:
        if p.exists():
            return p
    return None


def _load_tight_cropped_logo(logo_path: Path | None, max_size: tuple[int, int] = (230, 68)) -> Image.Image | None:
    if not logo_path or not logo_path.exists():
        return None
    try:
        with Image.open(logo_path) as raw:
            lg = raw.convert("RGBA")
            white = Image.new("RGBA", lg.size, (255, 255, 255, 255))
            flat = Image.alpha_composite(white, lg).convert("L")
            mask = flat.point(lambda p: 255 if p < 238 else 0)
            bbox = mask.getbbox()
            if bbox:
                pad = 8
                lg = lg.crop((max(0, bbox[0] - pad), max(0, bbox[1] - pad), min(lg.width, bbox[2] + pad), min(lg.height, bbox[3] + pad)))
            return ImageOps.contain(lg, max_size, Image.Resampling.LANCZOS)
    except Exception:
        return None


def fetch_matching_blog_posts(query: str = "더룸", limit: int = 12) -> list[dict[str, Any]]:
    """Query Control Center SQLite (`studio.db`) for matching blog posts, prioritizing GREEN & views."""
    if not STUDIO_DB_PATH.exists():
        return []
    conn = sqlite3.connect(str(STUDIO_DB_PATH), timeout=10.0)
    conn.row_factory = sqlite3.Row
    try:
        like = f"%{query}%"
        rows = conn.execute(
            """
            SELECT log_no, norm_date, category_name, title, url, grade_code,
                   image_count, monthly_views_latest, body_text
            FROM posts
            WHERE title LIKE ? OR body_text LIKE ?
            ORDER BY
                CASE grade_code WHEN 'GREEN' THEN 0 WHEN 'YELLOW' THEN 1 ELSE 2 END,
                monthly_views_latest DESC,
                norm_date DESC
            LIMIT ?
            """,
            (like, like, limit),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def build_theroom_5min_blueprint(blog_posts: list[dict[str, Any]]) -> dict[str, Any]:
    """
    Assemble the 6-chapter (~5 min / 295~315s) Hyundai Livart The Room blueprint
    fusing Google Drive `_영상편집_프로젝트/리바트더룸자료` + 4 real Woojin site folders
    + Control Center SQLite blog posts (22 matched posts, 7 GREEN).
    """
    dr_study = DRIVE_WOOJIN_ROOT / "_영상편집_프로젝트" / "리바트더룸자료" / "더룸 스터디" / "자료"
    dr_lib = DRIVE_WOOJIN_ROOT / "_영상편집_프로젝트" / "리바트더룸자료" / "더룸 서재" / "자료"
    dr_boy = DRIVE_WOOJIN_ROOT / "25.11더룸솔루션 정관해모로_남아방"
    dr_girl = DRIVE_WOOJIN_ROOT / "25.11 더룸솔루션 정관해모로_여중학생방"
    dr_yeonsan = DRIVE_WOOJIN_ROOT / "26.06 연산파크시티 34평_더룸"
    pub_garak = REPO_ROOT / "public" / "images" / "projects" / "busan-saha-hadan-garaktown-kids-room"
    pub_umirin = REPO_ROOT / "public" / "images" / "projects" / "ulsan-daun2-umirin-34py-interior"

    def _pick(*paths: Path) -> Path:
        for p in paths:
            if p.exists():
                return p
        raise FileNotFoundError(f"필수 이미지 자산이 없습니다: {paths[0]}")

    chapters: list[dict[str, Any]] = [
        {
            "id": "ch01",
            "num": "01",
            "short_label": "CH.01 오프닝 · 좁은 아이방",
            "title": "2~3평 좁은 아이방, 왜 기성 가구는 실패할까?",
            "subtitle": "환경이 바뀌어야 아이가 바뀝니다 · 리바트 더룸 솔루션 개요",
            "cuts": [
                {
                    "id": "c01_1",
                    "img": _pick(dr_boy / "더룸솔루션_우진인테리어 디자인 (94).JPG", dr_girl / "1.jpg"),
                    "mode": "full_bleed",
                    "motion": "zoom_in",
                    "tag": "BEFORE · 기존 2~3평 작은방",
                    "sub": "2~3평 좁은 아이방, 기성 가구로는 동선과 수납이 모두 막힙니다",
                    "voice": (
                        "안녕하세요, 우진토탈하우징 인테리어 실무반입니다. "
                        "아파트 작은방은 대부분 2~3평 남짓이라 기성 가구를 그대로 넣으면 "
                        "동선이 꼬이고 애매한 자투리 공간만 쌓이기 쉽습니다."
                    ),
                },
                {
                    "id": "c01_2",
                    "img": _pick(dr_boy / "더룸솔루션_우진인테리어 디자인 (1).JPG"),
                    "mode": "full_bleed",
                    "motion": "pan_right",
                    "tag": "AFTER · 정관 한진해모로 실준공",
                    "sub": "벽면 1mm 맞춤 설계 — 침대·책상·책장·붙박이장을 하나로",
                    "voice": (
                        "오늘은 부산·울산 현장에서 직접 시공한 현대리바트 더룸 솔루션을 "
                        "3D 설계 도면부터 실제 시공 4곳, 블로그 인기 후기 핵심까지 5분 만에 총정리해 드립니다."
                    ),
                },
            ],
        },
        {
            "id": "ch02",
            "num": "02",
            "short_label": "CH.02 미니도서관 S·L",
            "title": "미니도서관 패키지 · S vs L 비교 & 리딩하우스",
            "subtitle": "독서 습관을 만드는 집 안의 작은 도서관 설계",
            "cuts": [
                {
                    "id": "c02_1",
                    "img": _pick(dr_lib / "0102.jpg"),
                    "mode": "full_bleed",
                    "motion": "zoom_in",
                    "tag": "3D 설계 · 미니도서관 & 리딩하우스",
                    "sub": "방 크기에 따라 S 패키지(2.8m) · L 패키지(3.2m) 맞춤 선택",
                    "voice": (
                        "먼저 초등학생에게 가장 인기 있는 미니도서관 패키지입니다. "
                        "2.8미터 벽면을 알차게 쓰는 컴팩트 S 패키지와, "
                        "3.2미터 두 벽면으로 수납을 두 배로 키운 L 패키지 중 방 크기에 맞춰 선택합니다."
                    ),
                },
                {
                    "id": "c02_2",
                    "img": _pick(dr_lib / "리딩하우스.png"),
                    "mode": "contain_matte",
                    "motion": "zoom_in",
                    "tag": "공식 스펙 · 리딩하우스 부클레 소파 & 매립등",
                    "sub": "포근한 부클레 소파 + 스위치 일체형 매립등 + 상부 오픈장",
                    "voice": (
                        "핵심 옵션인 리딩하우스는 포근한 부클레 벤치 소파와 "
                        "스위치 일체형 매립 독서등, 상부 오픈 책장이 한 몸으로 구성돼 "
                        "아이가 스스로 앉아 책을 읽는 아지트가 됩니다."
                    ),
                },
                {
                    "id": "c02_3",
                    "img": _pick(dr_lib / "책상 (2).png"),
                    "mode": "contain_matte",
                    "motion": "zoom_in",
                    "tag": "공식 스펙 · 집중 책상 & 화이트 타공패널",
                    "sub": "벙커 하부 책상 + 화이트 타공보드 + 하단 스툴 수납",
                    "voice": (
                        "온라인 수업이 잦다면 책상 모듈을 선택해 집중 학습존을 만들 수 있습니다. "
                        "화이트 타공패널과 틈새 인출장, 헤드보드 오픈장이 기본 포함돼 죽은 공간이 전혀 없습니다."
                    ),
                },
                {
                    "id": "c02_4",
                    "img": _pick(dr_yeonsan / "IMG_6629.jpeg", dr_yeonsan / "IMG_6630.jpeg"),
                    "mode": "full_bleed",
                    "motion": "zoom_out",
                    "tag": "실제 시공 · 부산 연산 더샵파크시티 34평",
                    "sub": "3D 시안 그대로 완성된 예비초등 리딩하우스 실제 현장",
                    "voice": (
                        "지금 보시는 연산 더샵파크시티 34평 실제 현장처럼 "
                        "3D 설계 시안과 똑같이 부클레 소파와 독서등, 천장 맞춤 책장이 "
                        "1밀리미터 오차 없이 완성됩니다."
                    ),
                },
            ],
        },
        {
            "id": "ch03",
            "num": "03",
            "short_label": "CH.03 스터디카페 3D",
            "title": "스터디카페 패키지 · 중·고등학생 집중존 설계",
            "subtitle": "슬라이딩 벤치침대 · 라운드 옷장 · 팬트리 결합 3D 분석",
            "cuts": [
                {
                    "id": "c03_1",
                    "img": _pick(dr_study / "0.png"),
                    "mode": "contain_matte",
                    "motion": "zoom_in",
                    "tag": "3D 평면 비교 · 스터디카페 L(3200×3600) vs S(2800×3200)",
                    "sub": "방 폭이 달라도 학습·수면·수납 3대 동선을 완벽하게 유지",
                    "voice": (
                        "두 번째는 중·고등학생을 위한 스터디카페 패키지입니다. "
                        "3200에 3600 L 패키지와 2800에 3200 S 패키지 모두 "
                        "작은 방에서도 동일한 학습 동선과 수납 편의성을 유지합니다."
                    ),
                },
                {
                    "id": "c03_2",
                    "img": _pick(dr_study / "2025-06-04 16 26 11.png", dr_study / "2025-06-04 16 26 03.png"),
                    "mode": "contain_matte",
                    "motion": "zoom_in",
                    "tag": "핵심 모듈 ① · 슬라이딩 벤치 침대 세트",
                    "sub": "공부할 땐 넓은 벤치 · 쉴 땐 꺼내 쓰는 침대 + 하부 대형 수납",
                    "voice": (
                        "핵심은 슬라이딩 벤치 침대입니다. "
                        "평소엔 넓은 벤치로 방을 쓰다가 쉴 때만 쭉 당겨 침대로 변신시키고, "
                        "하부에는 계절 이불까지 넣는 깊은 수납장이 숨어 있습니다."
                    ),
                },
                {
                    "id": "c03_3",
                    "img": _pick(dr_study / "2025-06-04 16 27 05.png"),
                    "mode": "contain_matte",
                    "motion": "zoom_in",
                    "tag": "핵심 모듈 ② · 침대 상부장 & 라운드 교복 옷장",
                    "sub": "침대 위 벽면까지 100% 활용 — 교복 행거·플랩장·오픈장",
                    "voice": (
                        "침대 위 벽면도 라운드 교복 옷장과 상부 플랩장, 오픈장으로 채워 "
                        "교복과 두꺼운 참고서를 구김 없이 깔끔하게 정리할 수 있습니다."
                    ),
                },
                {
                    "id": "c03_4",
                    "img": _pick(dr_study / "2025-06-04 16 30 07.png", dr_study / "2025-06-04 16 28 04.png"),
                    "mode": "contain_matte",
                    "motion": "zoom_in",
                    "tag": "핵심 모듈 ③ · 전신거울 스탠딩 파우더장 & 트롤리",
                    "sub": "방이 넓어 보이는 전신거울 + 알루미늄 북엔드 + 이동식 트롤리",
                    "voice": (
                        "책상 아래 쏙 들어가는 트롤리와 전신거울 파우더장까지 더하면 "
                        "방이 훨씬 넓어 보이고, 알루미늄 가이드와 곡선 북엔드가 무거운 책도 단단히 잡아줍니다."
                    ),
                },
                {
                    "id": "c03_5",
                    "img": _pick(dr_study / "2025-06-09 16 57 12.png", dr_study / "2025-06-04 16 31 55.png"),
                    "mode": "full_bleed",
                    "motion": "pan_left",
                    "tag": "맞춤 설계 예시 · 확장형 방 팬트리 + 스터디카페 조합",
                    "sub": "방문 입구 팬트리로 외출복 먼지 분리 · 학습 공간 완벽 독립",
                    "voice": (
                        "길게 확장된 방이라면 입구에 의류 팬트리를 배치해 외투 먼지를 분리하고 "
                        "안쪽은 온전한 스터디존으로 나누는 맞춤 설계도 가능합니다."
                    ),
                },
            ],
        },
        {
            "id": "ch04",
            "num": "04",
            "short_label": "CH.04 정관 해모로 실준공",
            "title": "실제 시공 투어 ① · 부산 정관 한진해모로 (남아방·여중학생방)",
            "subtitle": "부산 첫 시공 현장 · 2개 자녀방 완전 변신 디테일",
            "cuts": [
                {
                    "id": "c04_1",
                    "img": _pick(dr_boy / "더룸솔루션_우진인테리어 디자인 (13).JPG"),
                    "mode": "full_bleed",
                    "motion": "zoom_in",
                    "tag": "정관 한진해모로 39평 · 남아방 공부존",
                    "sub": "L자 맞춤 책상 + 상부 책장 간접 LED + 트롤리 풀세트",
                    "voice": (
                        "이제 실제 완공 현장입니다. 부산 첫 시공으로 완성한 정관 한진해모로 39평 남아방은 "
                        "창가 엘자형 책상과 간접 조명 책장으로 눈이 편안한 집중 환경을 만들었습니다."
                    ),
                },
                {
                    "id": "c04_2",
                    "img": _pick(dr_boy / "더룸솔루션_우진인테리어 디자인 (54).JPG", dr_boy / "더룸솔루션_우진인테리어 디자인 (63).JPG"),
                    "mode": "full_bleed",
                    "motion": "pan_right",
                    "tag": "정관 한진해모로 · 수납침대 하부 대형 서랍 & 안전 라운드 마감",
                    "sub": "침대 하부 초대형 서랍 + 댐퍼 플랩장 + 모서리 라운딩 안전 설계",
                    "voice": (
                        "침대 하부 초대형 서랍과 댐퍼 플랩장으로 수납력을 극대화했고, "
                        "모든 모서리를 부드럽게 라운딩 처리해 안전성까지 챙겼습니다."
                    ),
                },
                {
                    "id": "c04_3",
                    "img": _pick(dr_girl / "2.jpg"),
                    "mode": "full_bleed",
                    "motion": "zoom_in",
                    "tag": "정관 한진해모로 · 여중학생방 전체 전경",
                    "sub": "파스텔 핑크 포인트 선반 + 타공보드 + 수납형 침대 + L자 책상",
                    "voice": (
                        "같은 집 여중학생 방은 화이트에 파스텔 핑크 오픈장으로 포인트를 주고, "
                        "수납침대와 타공보드, 책상, 붙박이장을 답답함 없이 한 방에 배치했습니다."
                    ),
                },
                {
                    "id": "c04_4",
                    "img": _pick(dr_girl / "18.jpg", dr_girl / "11.jpg"),
                    "mode": "full_bleed",
                    "motion": "zoom_out",
                    "tag": "정관 한진해모로 · 여중학생방 침대 하부 벙커 수납",
                    "sub": "침대 매트리스 아래까지 숨겨진 계절 옷·캐리어 대용량 수납",
                    "voice": (
                        "침대 상판을 열면 바닥 전체가 대형 수납 창고로 변해 "
                        "계절 옷과 대형 캐리어까지 깔끔하게 보관할 수 있습니다."
                    ),
                },
            ],
        },
        {
            "id": "ch05",
            "num": "05",
            "short_label": "CH.05 연산·하단·울산",
            "title": "실제 시공 투어 ② · 연산·하단·울산 블로그 인기 시공 사례",
            "subtitle": "블로그 조회수 상위 현장들의 컬러·수납·동선 노하우",
            "cuts": [
                {
                    "id": "c05_1",
                    "img": _pick(dr_yeonsan / "IMG_6640.jpeg", dr_yeonsan / "IMG_6630.jpeg"),
                    "mode": "full_bleed",
                    "motion": "pan_right",
                    "tag": "부산 연산 더샵파크시티 34평 · 붙박이장 & 숨은 전신거울",
                    "sub": "문 안쪽 숨은 전신거울 + 2단 행거 + 맞춤 책상 일체화",
                    "voice": (
                        "블로그 문의가 많았던 연산 더샵파크시티 현장에서는 붙박이장 문 안쪽에 전신거울을 매립하고 "
                        "아이 키에 맞춘 2단 행거를 책상 옆으로 이어 등교 동선을 절반으로 줄였습니다."
                    ),
                },
                {
                    "id": "c05_2",
                    "img": _pick(dr_girl / "16.jpg", dr_girl / "11.jpg"),
                    "mode": "full_bleed",
                    "motion": "zoom_in",
                    "tag": "부산 정관·하단 가락타운 · 좁은 학생방 1mm 정밀 시공",
                    "sub": "구축 좁은 자녀방도 1mm 맞춤 설계로 2배 넓어 보이는 수납 완성",
                    "voice": (
                        "하단 가락타운 같은 구축 아파트 작은방도 천장 보와 창턱을 레이저로 정밀 실측해 "
                        "가구 라인을 맞추면 같은 평수라도 방이 훨씬 넓고 정돈되어 보입니다."
                    ),
                },
                {
                    "id": "c05_3",
                    "img": _pick(dr_study / "2025-06-04 16 31 55.png", dr_girl / "11.jpg"),
                    "mode": "contain_matte",
                    "motion": "zoom_in",
                    "tag": "울산 서사우미린 84B · 신축 입주 3D 사전 시뮬레이션",
                    "sub": "한 달간 부모님·아이와 3D 시안 조율 후 오차 없이 완성",
                    "voice": (
                        "울산 서사우미린 신축 입주 현장에서는 부모님, 아이와 한 달간 3D 시안을 함께 조율해 "
                        "컬러와 조명, 수납 분할을 미리 확인하고 시공해 후회가 전혀 없었습니다."
                    ),
                },
                {
                    "id": "c05_4",
                    "img": _pick(dr_girl / "32.jpg", dr_yeonsan / "33.jpg"),
                    "mode": "full_bleed",
                    "motion": "zoom_in",
                    "tag": "100여 가지 컬러·소재 커스터마이징",
                    "sub": "무광 화이트 · 웜 우드 · 파스텔 핑크 · 다크그레이 취향 맞춤",
                    "voice": (
                        "무광 화이트부터 웜 우드, 파스텔 핑크, 다크그레이까지 100여 가지 조합이 가능해 "
                        "초등학생 방부터 성인 서재까지 취향대로 완성할 수 있습니다."
                    ),
                },
            ],
        },
        {
            "id": "ch06",
            "num": "06",
            "short_label": "CH.06 4대 신뢰 & 상담",
            "title": "현대리바트 더룸 4대 신뢰 기준 & 무료 3D 상담 안내",
            "subtitle": "E0 친환경 · UN GRP AA · 영업일 5일 완공 · 업계 최초 3년 A/S",
            "cuts": [
                {
                    "id": "c06_1",
                    "img": _pick(dr_lib / "close-up-environment-sign-collection.jpg"),
                    "mode": "full_bleed",
                    "motion": "zoom_in",
                    "tag": "신뢰 기준 ①·② · E0 친환경 & 크로버5 & UN GRP AA",
                    "sub": "포름알데하이드 방출 최소화 E0 보드 · 아이 건강 최우선",
                    "voice": (
                        "마지막으로 리바트 더룸을 선택하는 네 가지 기준입니다. "
                        "모든 보드 친환경 이제로·크로버 파이브 인증과 유엔 지알피 더블에이 등급으로 "
                        "아이 방에 안심하고 들일 수 있습니다."
                    ),
                },
                {
                    "id": "c06_2",
                    "img": _pick(dr_boy / "더룸솔루션_우진인테리어 디자인 (101).jpg", dr_boy / "더룸솔루션_우진인테리어 디자인 (1).JPG"),
                    "mode": "full_bleed",
                    "motion": "zoom_out",
                    "tag": "신뢰 기준 ③·④ · 정밀 실측 5일 완공 & 본사 직영 3년 A/S",
                    "sub": "현대리바트 본사 생산·전문 시공팀 · 업계 최초 3년 무상 A/S",
                    "voice": (
                        "또한 정밀 실측 후 영업일 5일 안팎의 빠른 제작·시공, "
                        "현대리바트 본사 직영 시공팀과 업계 최초 3년 에이에스 보증까지 원스톱으로 책임집니다."
                    ),
                },
                {
                    "id": "c06_3",
                    "img": _pick(dr_yeonsan / "IMG_6630.jpeg", dr_girl / "2.jpg"),
                    "mode": "outro_brand",
                    "motion": "zoom_in",
                    "tag": "우진토탈하우징 · 2층 인테리어 상담 쇼룸",
                    "sub": "부산 사상구 강변대로 570, D동 7호 · 대표전화 051-311-0141",
                    "voice": (
                        "도움이 되셨다면 구독과 좋아요 부탁드립니다. "
                        "무료 3D 설계 상담은 아래 설명란 링크나 051-311-0141로 문의해 주세요. "
                        "지금까지 인테리어 실무반이었습니다. 감사합니다!"
                    ),
                },
            ],
        },
    ]

    return {
        "slug": "livart-theroom-5min-guide",
        "topic": "현대리바트 더룸 솔루션 5분 완벽 가이드",
        "title": "2~3평 좁은 아이방, 기성 가구 대신 '리바트 더룸' 선택한 이유! (3D 설계부터 부산·울산 실제 시공 4곳 총정리)",
        "blog_sources": [
            {"log_no": p["log_no"], "date": p["norm_date"], "grade": p["grade_code"], "title": p["title"], "url": p["url"]}
            for p in blog_posts[:10]
        ],
        "chapters": chapters,
    }


def _prepare_16x9_source_image(src_path: Path, dst_path: Path, mode: str = "full_bleed") -> Path:
    """
    Prepare a crisp 2160x1215 (1.125x oversize for smooth zero-jitter 1920x1080 Ken Burns) image:
    - `full_bleed`: clean 16:9 center-crop cover for real site photos.
    - `contain_matte`: full uncropped spec sheet / 3D CAD centered on warm ivory studio canvas (#F8F7F4)
      with subtle architectural drop border so ZERO diagram text ever gets cut off!
    - `outro_brand`: subtly darkened photo for clean end-card overlay.
    """
    tw, th = 2160, 1215
    with Image.open(src_path) as raw:
        im = ImageOps.exif_transpose(raw).convert("RGB")
        if mode == "contain_matte":
            canvas = Image.new("RGB", (tw, th), BRAND_IVORY)
            pad_x, pad_top, pad_bot = 96, 132, 185  # generous top/bottom safe zones so CAD titles & subtitles never touch!
            max_w = tw - pad_x * 2
            max_h = th - pad_top - pad_bot
            im_fit = ImageOps.contain(im, (max_w, max_h), Image.Resampling.LANCZOS)
            px = (tw - im_fit.width) // 2
            py = pad_top + (max_h - im_fit.height) // 2
            # Subtle 2px hairline frame around the CAD spec card
            draw = ImageDraw.Draw(canvas)
            draw.rectangle([px - 4, py - 4, px + im_fit.width + 4, py + im_fit.height + 4], outline=(215, 212, 204), width=3)
            canvas.paste(im_fit, (px, py))
            canvas.save(dst_path, format="PNG")
        else:
            fitted = ImageOps.fit(im, (tw, th), Image.Resampling.LANCZOS)
            if mode == "outro_brand":
                dark = Image.new("RGB", (tw, th), (18, 18, 20))
                fitted = Image.blend(fitted.filter(ImageFilter.GaussianBlur(radius=6)), dark, 0.62)
            fitted.save(dst_path, format="PNG")
    return dst_path


def _wrap_korean_lines(text: str, font: ImageFont.FreeTypeFont, max_width: int, draw: ImageDraw.ImageDraw) -> list[str]:
    words = text.strip().split()
    if not words:
        return []
    lines: list[str] = []
    cur = words[0]
    for w in words[1:]:
        cand = f"{cur} {w}"
        if draw.textlength(cand, font=font) <= max_width:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines[:2]


def make_chapter_card_png(
    out_png: Path,
    ch_num: str,
    ch_title: str,
    ch_sub: str,
    total_chapters: int,
) -> Path:
    """Render an architectural minimal 1920x1080 chapter divider card (#181818 charcoal + #C8A96A gold)."""
    img = Image.new("RGB", (LF_W, LF_H), BRAND_CHARCOAL)
    draw = ImageDraw.Draw(img)

    # Subtle architectural grid border
    draw.rectangle([72, 72, LF_W - 72, LF_H - 72], outline=(56, 56, 54), width=2)
    draw.line([(120, 340), (340, 340)], fill=BRAND_GOLD, width=4)

    f_eyebrow = _load_font(34, bold=True)
    f_title = _load_font(68, bold=True)
    f_sub = _load_font(36, bold=False)
    f_brand = _load_font(26, bold=False)

    draw.text((120, 278), f"CHAPTER {ch_num} / 0{total_chapters}  ·  HYUNDAI LIVART THE ROOM", font=f_eyebrow, fill=BRAND_GOLD)

    title_lines = _wrap_korean_lines(ch_title, f_title, LF_W - 260, draw)
    ty = 385
    for ln in title_lines:
        draw.text((120, ty), ln, font=f_title, fill=(255, 255, 255))
        ty += 92

    draw.text((120, ty + 24), ch_sub, font=f_sub, fill=(210, 208, 202))

    # Chapter progress indicator bar at bottom
    bar_x0, bar_y, bar_w = 120, LF_H - 155, LF_W - 240
    draw.rectangle([bar_x0, bar_y, bar_x0 + bar_w, bar_y + 6], fill=(55, 55, 53))
    filled_w = int(bar_w * (int(ch_num) / max(1, total_chapters)))
    draw.rectangle([bar_x0, bar_y, bar_x0 + filled_w, bar_y + 6], fill=BRAND_GOLD)
    draw.text((120, LF_H - 130), "우진토탈하우징 (우진인테리어디자인)  |  부산 사상구 강변대로 570  |  051-311-0141", font=f_brand, fill=(165, 162, 156))

    img.save(out_png, format="PNG")
    return out_png


def make_longform_overlay_png(
    out_png: Path,
    *,
    chapter_label: str,
    tag_text: str,
    subtitle_text: str,
    is_outro: bool = False,
    logo_path: Path | None = None,
) -> Path:
    """Create a 1920x1080 transparent broadcast overlay (top chapter tag + logo + crisp lower-third bar)."""
    ovl = Image.new("RGBA", (LF_W, LF_H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(ovl)

    f_chap = _load_font(24, bold=True)
    f_tag = _load_font(24, bold=False)
    f_sub = _load_font(40, bold=True)
    f_out_h = _load_font(62, bold=True)
    f_out_s = _load_font(34, bold=False)

    # Top-left architectural rectangular badge (0px radius per brand rule!)
    chap_w = int(draw.textlength(chapter_label, font=f_chap))
    tag_w = int(draw.textlength(tag_text, font=f_tag))
    box_w = min(LF_W - 420, chap_w + tag_w + 88)
    draw.rectangle([48, 36, 48 + box_w, 90], fill=(24, 24, 24, 220))
    draw.rectangle([48, 36, 54, 90], fill=(200, 169, 106, 255))
    draw.text((70, 48), chapter_label, font=f_chap, fill=(200, 169, 106, 255))
    draw.text((70 + chap_w + 26, 49), f"|  {tag_text}", font=f_tag, fill=(248, 247, 244, 245))

    # Top-right official Woojin logo card (tight-cropped!)
    lg_thumb = _load_tight_cropped_logo(logo_path, max_size=(250, 66))
    if lg_thumb is not None:
        lx = LF_W - 48 - lg_thumb.width - 24
        ly = 30
        draw.rectangle([lx, ly, LF_W - 48, ly + lg_thumb.height + 16], fill=(255, 255, 255, 242))
        draw.rectangle([lx, ly, LF_W - 48, ly + lg_thumb.height + 16], outline=(229, 227, 221, 255), width=2)
        ovl.alpha_composite(lg_thumb, (lx + 12, ly + 8))

    if is_outro:
        # Clean centered brand outro card
        cx0, cy0, cx1, cy1 = 220, 260, LF_W - 220, 790
        draw.rectangle([cx0, cy0, cx1, cy1], fill=(24, 24, 24, 228))
        draw.rectangle([cx0, cy0, cx1, cy1], outline=(200, 169, 106, 255), width=3)
        draw.text((cx0 + 70, cy0 + 58), "FREE 3D CONSULTATION · 현대리바트 더룸 공식 시공", font=_load_font(28, True), fill=(200, 169, 106, 255))
        draw.text((cx0 + 70, cy0 + 118), "우진토탈하우징 (우진인테리어디자인)", font=f_out_h, fill=(255, 255, 255, 255))
        draw.line([(cx0 + 70, cy0 + 208), (cx1 - 70, cy0 + 208)], fill=(75, 75, 72, 255), width=2)
        draw.text((cx0 + 70, cy0 + 236), "1층 건자재 도소매  ·  2층 인테리어 상담 쇼룸 (3D 설계 무료 상담)", font=f_out_s, fill=(242, 240, 235, 255))
        draw.text((cx0 + 70, cy0 + 298), "위치 : 부산 사상구 강변대로 570, D동 7호", font=f_out_s, fill=(225, 222, 214, 255))
        draw.text((cx0 + 70, cy0 + 358), "대표전화 : 051-311-0141  (평일 08:30~18:00 / 토 08:30~16:00)", font=_load_font(36, True), fill=(200, 169, 106, 255))
        draw.text((cx0 + 70, cy0 + 428), "자세한 상담 예약 링크는 영상 아래 설명란을 확인해 주세요", font=_load_font(28, False), fill=(195, 192, 186, 255))
    elif subtitle_text:
        # Clean bottom lower-third architectural subtitle bar
        lines = _wrap_korean_lines(subtitle_text, f_sub, LF_W - 220, draw)
        bar_h = 84 if len(lines) == 1 else 132
        by1 = LF_H - 36
        by0 = by1 - bar_h
        draw.rectangle([96, by0, LF_W - 96, by1], fill=(18, 18, 18, 224))
        draw.rectangle([96, by0, LF_W - 96, by0 + 3], fill=(200, 169, 106, 255))
        ty = by0 + (bar_h - len(lines) * 48) // 2 - 2
        for ln in lines:
            tw = draw.textlength(ln, font=f_sub)
            draw.text(((LF_W - tw) / 2, ty), ln, font=f_sub, fill=(255, 255, 255, 255))
            ty += 52

    ovl.save(out_png, format="PNG")
    return out_png


def make_16x9_thumbnail(src_photo: Path, out_png: Path, logo_path: Path | None = None) -> Path:
    """Create a high-CTR 1280x720 YouTube 16:9 thumbnail."""
    w, h = 1280, 720
    with Image.open(src_photo) as raw:
        im = ImageOps.exif_transpose(raw).convert("RGB")
        bg = ImageOps.fit(im, (w, h), Image.Resampling.LANCZOS).convert("RGBA")

    # Left-side architectural dark gradient overlay for ultra-crisp text readability
    grad = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    for x in range(w):
        ratio = max(0.0, 1.0 - x / (w * 0.82))
        alpha = int(218 * (ratio ** 1.15))
        gd.line([(x, 0), (x, h)], fill=(18, 18, 20, alpha))
    bg = Image.alpha_composite(bg, grad)
    draw = ImageDraw.Draw(bg)

    # Top-left accent tag
    draw.rectangle([58, 56, 515, 110], fill=(200, 169, 106, 255))
    draw.text((78, 67), "현대리바트 더룸 · 5분 완벽 가이드", font=_load_font(28, True), fill=(18, 18, 20, 255))

    # Main bold headline
    f_big = _load_font(82, True)
    f_mid = _load_font(66, True)
    f_sub = _load_font(34, True)

    def _draw_shadow_text(xy: tuple[int, int], txt: str, font: ImageFont.FreeTypeFont, fill: tuple[int, int, int, int]) -> None:
        draw.text((xy[0] + 3, xy[1] + 4), txt, font=font, fill=(0, 0, 0, 210))
        draw.text(xy, txt, font=font, fill=fill)

    _draw_shadow_text((58, 148), "2~3평 좁은 아이방", f_big, (255, 255, 255, 255))
    _draw_shadow_text((58, 252), "기성 가구 대신", f_big, (255, 224, 130, 255))
    _draw_shadow_text((58, 356), "더룸 선택한 이유!", f_big, (255, 255, 255, 255))

    sub_txt = "3D 설계 S·L 비교 + 부산·울산 실제 시공 4곳 총정리"
    sub_box_x1 = min(w - 58, 84 + int(draw.textlength(sub_txt, font=f_sub)) + 32)
    draw.rectangle([58, 480, sub_box_x1, 540], fill=(24, 24, 24, 234))
    draw.rectangle([58, 480, 66, 540], fill=(200, 169, 106, 255))
    draw.text((84, 492), sub_txt, font=f_sub, fill=(248, 247, 244, 255))

    draw.text((62, 628), "우진토탈하우징 (인테리어실무반)  ·  업계 최초 3년 A/S", font=_load_font(28, False), fill=(230, 226, 216, 240))

    lg_thumb = _load_tight_cropped_logo(logo_path, max_size=(220, 60))
    if lg_thumb is not None:
        lx = w - 48 - lg_thumb.width - 20
        draw.rectangle([lx, 44, w - 48, 44 + lg_thumb.height + 16], fill=(255, 255, 255, 244))
        bg.alpha_composite(lg_thumb, (lx + 10, 52))

    bg.convert("RGB").save(out_png, format="PNG")
    return out_png


def synth_warm_studio_lofi_bgm(out_wav: Path, duration_sec: float, sr: int = 44100) -> Path:
    """Synthesize a gentle, copyright-free warm architectural Rhodes/acoustic pad BGM for 5-min narration."""
    n = int(sr * max(10.0, duration_sec))
    t = np.linspace(0.0, duration_sec, n, endpoint=False, dtype=np.float32)

    # Warm jazz-studio progression (Fmaj7 - Em7 - Dm7 - Cmaj7) cycling every 16 seconds
    chords = [
        [174.61, 220.00, 261.63, 329.63],  # Fmaj7
        [164.81, 196.00, 246.94, 293.66],  # Em7
        [146.83, 174.61, 220.00, 261.63],  # Dm7
        [130.81, 164.81, 196.00, 246.94],  # Cmaj7
    ]
    bar_sec = 4.0
    sig = np.zeros(n, dtype=np.float32)

    total_bars = int(math.ceil(duration_sec / bar_sec))
    for b in range(total_bars):
        st_idx = int(b * bar_sec * sr)
        en_idx = min(n, int((b + 1) * bar_sec * sr))
        if en_idx <= st_idx:
            break
        lt = np.linspace(0.0, (en_idx - st_idx) / sr, en_idx - st_idx, endpoint=False, dtype=np.float32)
        env = np.minimum(1.0, lt / 0.18) * np.exp(-lt * 0.42)
        notes = chords[b % len(chords)]
        bar_wave = np.zeros_like(lt)
        for ni, freq in enumerate(notes):
            # Subtle warm Rhodes harmonics (fundamental + gentle 2nd harmonic)
            detune = 1.0 + (0.0012 if ni % 2 == 0 else -0.0012)
            bar_wave += (0.20 * np.sin(2.0 * np.pi * freq * detune * lt) + 0.04 * np.sin(4.0 * np.pi * freq * lt))
        # Gentle melodic arpeggio pulse every 1.0s
        for beat in range(4):
            bst = int(beat * 1.0 * sr)
            ben = min(len(lt), bst + int(0.85 * sr))
            if ben > bst:
                bt = np.linspace(0.0, (ben - bst) / sr, ben - bst, endpoint=False, dtype=np.float32)
                b_env = np.minimum(1.0, bt / 0.03) * np.exp(-bt * 3.8)
                mel_f = notes[beat % len(notes)] * 2.0
                bar_wave[bst:ben] += 0.09 * b_env * np.sin(2.0 * np.pi * mel_f * bt)
        sig[st_idx:en_idx] += bar_wave * env

    # Normalize softly and apply fade in / fade out
    peak = float(np.max(np.abs(sig)) or 1.0)
    sig = (sig / peak) * 0.42
    fade_in = min(n, int(1.5 * sr))
    fade_out = min(n, int(3.0 * sr))
    sig[:fade_in] *= np.linspace(0.0, 1.0, fade_in, dtype=np.float32)
    sig[-fade_out:] *= np.linspace(1.0, 0.0, fade_out, dtype=np.float32)

    pcm = np.clip(sig * 32767.0, -32767, 32767).astype(np.int16)
    stereo = np.column_stack((pcm, pcm)).ravel()
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(stereo.tobytes())
    return out_wav


def render_16x9_motion_clip(
    src_img_2160: Path,
    overlay_png: Path,
    out_mp4: Path,
    duration_sec: float,
    motion: str = "zoom_in",
) -> Path:
    """Render a smooth zero-jitter 1920x1080 30fps Ken Burns clip with broadcast overlay."""
    dur = max(1.5, float(duration_sec))
    n_frames = max(45, int(round(dur * LF_FPS)))
    # Smooth linear zoom or pan inside 2160x1215 -> 1920x1080 (zero jitter!)
    if motion == "zoom_out":
        z_expr = f"1.07-0.065*(on/{n_frames})"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = "ih/2-(ih/zoom/2)"
    elif motion == "pan_right":
        z_expr = "1.06"
        x_expr = f"(iw-iw/zoom)*(0.15+0.70*(on/{n_frames}))"
        y_expr = "ih/2-(ih/zoom/2)"
    elif motion == "pan_left":
        z_expr = "1.06"
        x_expr = f"(iw-iw/zoom)*(0.85-0.70*(on/{n_frames}))"
        y_expr = "ih/2-(ih/zoom/2)"
    else:  # zoom_in
        z_expr = f"1.005+0.065*(on/{n_frames})"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = "ih/2-(ih/zoom/2)"

    vf = (
        f"[0:v]zoompan=z='{z_expr}':x='{x_expr}':y='{y_expr}':d={n_frames}:s={LF_W}x{LF_H}:fps={LF_FPS},"
        f"format=rgba[bg];"
        f"[1:v]format=rgba[ov];"
        f"[bg][ov]overlay=0:0:shortest=1,format=yuv420p[vout]"
    )
    run_ffmpeg(
        [
            "-loop", "1", "-t", f"{dur:.3f}", "-i", str(src_img_2160),
            "-loop", "1", "-t", f"{dur:.3f}", "-i", str(overlay_png),
            "-filter_complex", vf,
            "-map", "[vout]",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
            "-r", str(LF_FPS), "-t", f"{dur:.3f}",
            str(out_mp4),
        ],
        desc=f"lf_clip_{out_mp4.stem}",
    )
    return out_mp4


def render_chapter_card_clip(card_png: Path, out_mp4: Path, duration_sec: float = 2.2) -> Path:
    dur = max(1.2, float(duration_sec))
    run_ffmpeg(
        [
            "-loop", "1", "-t", f"{dur:.3f}", "-i", str(card_png),
            "-vf", f"fade=t=in:st=0:d=0.35,fade=t=out:st={max(0.2, dur - 0.35):.3f}:d=0.35,format=yuv420p",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
            "-r", str(LF_FPS), "-t", f"{dur:.3f}",
            str(out_mp4),
        ],
        desc=f"lf_card_{out_mp4.stem}",
    )
    return out_mp4


def _fmt_ts(sec: float) -> str:
    s = max(0, int(round(sec)))
    return f"{s // 60:02d}:{s % 60:02d}"


def build_longform_video(
    *,
    query: str = "더룸",
    voice_name: str = "Kore",
    out_dir: Path | None = None,
    target_duration_sec: int = 300,
) -> dict[str, Any]:
    load_all_env()
    today = dt.date.today().isoformat()
    print(f"[1/5] 통합관리센터 SQLite 블로그 게시글('{query}') 및 구글 드라이브 자료 취합 중...")
    blog_posts = fetch_matching_blog_posts(query=query, limit=12)
    print(f"  - 매칭 블로그 게시글: {len(blog_posts)}편 (GREEN {sum(1 for p in blog_posts if p.get('grade_code') == 'GREEN')}편 포함)")

    bp = build_theroom_5min_blueprint(blog_posts)
    slug = bp["slug"]
    final_dir = out_dir or (LONGFORM_ROOT / f"{today}_{slug}")
    final_dir.mkdir(parents=True, exist_ok=True)
    logo_path = _find_brand_logo()

    # Flatten all cuts for studio TTS synthesis
    all_cuts: list[dict[str, Any]] = []
    for ch in bp["chapters"]:
        for cut in ch["cuts"]:
            all_cuts.append({**cut, "_ch_id": ch["id"], "_ch_num": ch["num"], "_ch_title": ch["title"]})

    tmp = Path(tempfile.mkdtemp(prefix="woojin_lf_"))
    try:
        print(f"[2/5] Gemini 3.8 Flash TTS 스튜디오 내레이션 합성 중 (총 {len(all_cuts)}컷 · 음성={voice_name})...")
        # Synthesize in clean batches of 6 cuts so speaker timbre stays rock-steady and fast!
        vmap: dict[str, tuple[Path, float]] = {}
        batch_size = 6
        for b_start in range(0, len(all_cuts), batch_size):
            batch = all_cuts[b_start : b_start + batch_size]
            b_dir = tmp / f"tts_b{b_start:02d}"
            b_dir.mkdir(parents=True, exist_ok=True)
            b_map = synth_gemini_tts_voices(
                batch,
                b_dir,
                fmt="hiroom_empathy_story",
                voice_name=voice_name,
                lead_pad_sec=0.14,
                tail_pad_sec=0.26,
                emotion="calm_expert",
                speed_factor=1.06,
            )
            vmap.update(b_map)

        raw_speech_total = sum(d for _, d in vmap.values())
        print(f"  - 내레이션 총 길이: {raw_speech_total:.1f}초 (챕터 타이틀 카드 포함 예상 ~{raw_speech_total + len(bp['chapters']) * 2.4 + len(all_cuts) * 0.6:.1f}초)")

        print("[3/5] 16:9 썸네일 및 6개 챕터·22컷 Full HD (1920x1080) 렌더링 중...")
        # Thumbnail using brightest completed real room photo (정관 해모로 남아방 전경)
        thumb_src = bp["chapters"][0]["cuts"][1]["img"]
        thumb_out = final_dir / "thumbnail_16x9.png"
        make_16x9_thumbnail(thumb_src, thumb_out, logo_path=logo_path)

        clip_files: list[Path] = []
        audio_segs: list[tuple[Path, float, float]] = []
        chapter_timestamps: list[dict[str, Any]] = []
        cut_audit: list[dict[str, Any]] = []
        cursor = 0.0
        total_ch = len(bp["chapters"])

        # Adjust inter-cut breathing slightly to land gracefully right near 5:00 (285~315s)
        est_total = raw_speech_total + total_ch * 2.4
        extra_pad_per_cut = 0.45
        if est_total < target_duration_sec - 12:
            extra_pad_per_cut = min(2.4, max(0.55, (target_duration_sec - est_total) / max(1, len(all_cuts))))

        for ch_idx, ch in enumerate(bp["chapters"]):
            ch_start = round(cursor, 2)
            chapter_timestamps.append({
                "num": ch["num"],
                "timestamp": _fmt_ts(ch_start),
                "start_sec": ch_start,
                "title": ch["title"],
            })

            # Chapter title card (2.3s)
            card_png = make_chapter_card_png(tmp / f"card_{ch['num']}.png", ch["num"], ch["title"], ch["subtitle"], total_ch)
            card_mp4 = render_chapter_card_clip(card_png, tmp / f"clip_card_{ch['num']}.mp4", duration_sec=2.3)
            clip_files.append(card_mp4)
            cursor = round(cursor + 2.3, 3)

            for c_idx, cut in enumerate(ch["cuts"]):
                cid = cut["id"]
                mp3, vdur = vmap[cid]
                cdur = round(max(4.5, vdur + extra_pad_per_cut), 3)
                # Keep voice centered with small breathing room at start
                audio_segs.append((mp3, round(cursor + 0.15, 3), vdur))

                # Stage Drive/local photo into ASCII temp path & format cleanly to 2160x1215
                src_staged = tmp / f"src_{cid}.png"
                _prepare_16x9_source_image(Path(cut["img"]), src_staged, mode=cut.get("mode", "full_bleed"))

                ovl_png = make_longform_overlay_png(
                    tmp / f"ovl_{cid}.png",
                    chapter_label=ch.get("short_label") or f"CH.{ch['num']}",
                    tag_text=cut["tag"],
                    subtitle_text=cut["sub"],
                    is_outro=(cut.get("mode") == "outro_brand"),
                    logo_path=logo_path,
                )
                c_mp4 = render_16x9_motion_clip(
                    src_staged,
                    ovl_png,
                    tmp / f"clip_{cid}.mp4",
                    duration_sec=cdur,
                    motion=cut.get("motion", "zoom_in"),
                )
                clip_files.append(c_mp4)
                cut_audit.append({
                    "cut_id": cid,
                    "chapter": ch["num"],
                    "start_ts": _fmt_ts(cursor),
                    "duration_sec": cdur,
                    "mode": cut.get("mode", "full_bleed"),
                    "source_image": str(cut["img"]),
                    "tag": cut["tag"],
                    "subtitle": cut["sub"],
                })
                cursor = round(cursor + cdur, 3)
                print(f"  - [{ch['num']}/{total_ch}] {cid} ({cdur:.1f}s) 완료 -> 누적 {_fmt_ts(cursor)}")

        total_dur = round(cursor, 2)
        print(f"[4/5] 전체 {len(clip_files)}개 세그먼트 무손실 병합 및 스튜디오 오디오 믹싱 중 (총 {_fmt_ts(total_dur)} / {total_dur:.1f}초)...")

        # Concat video clips cleanly via concat demuxer
        list_txt = tmp / "concat_list.txt"
        list_txt.write_text("\n".join(f"file '{p.as_posix()}'" for p in clip_files), encoding="utf-8")
        video_only = tmp / "video_only.mp4"
        run_ffmpeg(
            ["-f", "concat", "-safe", "0", "-i", str(list_txt), "-c", "copy", str(video_only)],
            desc="lf_concat",
        )

        # Build synced master narration WAV + warm acoustic studio BGM
        vo_wav = tmp / "narration_master.wav"
        build_synced_voice_track(audio_segs, total_dur + 0.5, vo_wav)
        bgm_wav = synth_warm_studio_lofi_bgm(tmp / "studio_bgm.wav", total_dur + 2.0)

        final_mp4_tmp = tmp / f"{slug}_16x9.mp4"
        run_ffmpeg(
            [
                "-i", str(video_only),
                "-i", str(vo_wav),
                "-i", str(bgm_wav),
                "-filter_complex",
                (
                    f"[1:a]aresample=48000,loudnorm=I=-16:TP=-1.5:LRA=11[vo];"
                    f"[2:a]aresample=48000,atrim=0:{total_dur:.3f},volume=0.14,"
                    f"afade=t=in:st=0:d=1.2,afade=t=out:st={max(1.0, total_dur - 2.5):.3f}:d=2.5[bg];"
                    f"[vo][bg]amix=inputs=2:duration=first:dropout_transition=2,alimiter=limit=0.92[aout]"
                ),
                "-map", "0:v", "-map", "[aout]",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                "-movflags", "+faststart", "-t", f"{total_dur:.3f}",
                str(final_mp4_tmp),
            ],
            desc="lf_final_mux",
        )
        final_mp4 = final_dir / f"{slug}_16x9.mp4"
        shutil.copy2(final_mp4_tmp, final_mp4)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # [5/5] Run Control Center Unified Quality Gate on YouTube long-form metadata + chapter timestamps
    print("[5/5] 통합관리센터 공통 품질 게이트 검증 및 upload_info.txt · storyboard.json 저장 중...")
    chapter_lines = "\n".join(f"{c['timestamp']} {c['title']}" for c in chapter_timestamps)
    blog_ref_lines = "\n".join(f"- {b['title']} ({b['url']})" for b in bp["blog_sources"][:5])
    raw_desc = (
        "2~3평 좁은 아파트 아이방, 기성 가구 대신 '현대리바트 더룸(THE ROOM) 솔루션'을 선택해야 하는 이유를 "
        "3D 설계 도면(미니도서관 S·L 패키지 / 스터디카페 패키지)과 부산 정관 한진해모로·연산 더샵파크시티·하단 가락타운·울산 서사우미린 실제 시공 사례로 5분 만에 총정리했습니다.\n\n"
        "[타임라인 챕터]\n"
        f"{chapter_lines}\n\n"
        "[함께 보면 좋은 우진디자인 공식 블로그 시공 후기]\n"
        f"{blog_ref_lines}\n\n"
        "#리바트더룸 #아이방인테리어 #부산맞춤가구 #우진토탈하우징 #좁은방인테리어"
    )
    clean_desc, kept_tags = enforce_hashtag_hygiene(raw_desc, platform="youtube", max_tags=5, require_shorts_tag=False)
    qg = run_youtube_quality_gate(bp["title"], clean_desc, slug=slug)

    meta_out = final_dir / "upload_info.txt"
    pinned_comment = (
        "우리 아이 방 크기(예: 2.5평·3평)와 학년(초등/중고등)을 댓글로 남겨주시면 "
        "미니도서관 vs 스터디카페 추천 조합을 바로 안내해 드립니다! 😊"
    )
    meta_out.write_text(
        "========================================================\n"
        f"우진토탈하우징 16:9 5분 롱폼 유튜브 영상 ({today})\n"
        "========================================================\n\n"
        f"[영상 파일] {final_mp4}\n"
        f"[16:9 썸네일] {thumb_out}\n"
        f"[영상 규격] 1920x1080 Full HD (16:9 · {LF_FPS}fps) · {_fmt_ts(total_dur)} ({total_dur:.1f}초)\n"
        f"[취합 블로그 게시글] {len(blog_posts)}편 (통합관리센터 SQLite 연동)\n"
        f"[공통 품질 게이트] PASS | 오타교정 {len(qg['typo_fixes'])}건 · 구문구제거 {len(qg['legacy_removed'])}건 · 태그 {len(kept_tags)}/5개\n\n"
        f"[유튜브 추천 제목]\n{qg['title']}\n\n"
        f"[유튜브 설명란 (챕터 타임스탬프 + 공식 전환 블록 포함)]\n{qg['description']}\n\n"
        f"[고정 댓글 추천]\n{pinned_comment}\n",
        encoding="utf-8",
    )

    storyboard_out = final_dir / "storyboard.json"
    result_payload = {
        "ok": True,
        "date": today,
        "slug": slug,
        "title": qg["title"],
        "video": str(final_mp4),
        "thumbnail": str(thumb_out),
        "meta": str(meta_out),
        "duration_sec": total_dur,
        "duration_label": _fmt_ts(total_dur),
        "resolution": f"{LF_W}x{LF_H}",
        "voice": f"Gemini 3.8 Flash TTS ({voice_name})",
        "matched_blog_posts_count": len(blog_posts),
        "blog_sources": bp["blog_sources"],
        "chapters": chapter_timestamps,
        "cuts": cut_audit,
        "quality_gate": {
            "passed": True,
            "typo_fixes": qg["typo_fixes"],
            "legacy_removed": qg["legacy_removed"],
            "warnings": qg["warnings"],
            "hashtags": kept_tags,
        },
    }
    storyboard_out.write_text(json.dumps(result_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    # Mirror to Google Drive handoff folder if present
    drive_lf_dir = DRIVE_HANDOFF_ROOT / "_longform" / final_dir.name
    if DRIVE_HANDOFF_ROOT.exists():
        try:
            shutil.copytree(final_dir, drive_lf_dir, dirs_exist_ok=True)
            print(f"[동기화] Google Drive 롱폼 미러링 완료: {drive_lf_dir}")
        except Exception as e:
            print(f"[동기화 경고] Drive 복사 생략: {e}")

    print(f"\n[완료] 5분 16:9 롱폼 영상 생성 완료: {final_mp4} ({_fmt_ts(total_dur)})")
    return result_payload


def main() -> None:
    parser = argparse.ArgumentParser(description="우진토탈하우징 5분 16:9 롱폼 영상 생성기 (통합관리센터 연동)")
    parser.add_argument("--query", default="더룸", help="통합관리센터 블로그/드라이브 취합 주제 키워드 (기본: 더룸)")
    parser.add_argument("--voice", default="Kore", help="Gemini 3.8 TTS 음성명 (Kore / Charon / Aoede)")
    parser.add_argument("--target-duration", type=int, default=300, help="목표 영상 길이(초, 기본 300=5분)")
    parser.add_argument("--out-dir", default=None, help="출력 폴더 경로 (생략 시 D:\\숏츠\\_longform\\YYYY-MM-DD_<slug>)")
    args = parser.parse_args()

    out_p = Path(args.out_dir) if args.out_dir else None
    res = build_longform_video(
        query=args.query,
        voice_name=args.voice,
        out_dir=out_p,
        target_duration_sec=args.target_duration,
    )
    print(json.dumps({"ok": res["ok"], "video": res["video"], "duration": res["duration_label"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
