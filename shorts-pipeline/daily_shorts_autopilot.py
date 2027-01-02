r"""
우진토탈하우징(@인실반) 매일 유튜브 쇼츠 조회수·반응 분석 + 1위 포맷 자동 생성 오토파일럿
- 1단계 (analyze):
    * yt-dlp로 @인실반 (UCf65LLL4mbrToK67peWgi2g) 최신 쇼츠 조회수·좋아요·댓글·게시일 수집
    * 어제 대비 일간 조회수 증가량 및 참여율 점수 산출 -> 현재 반응 1위 포맷 자동 판정
    * 미사용 현장(`src/content/projects/*.md` + `public/images/projects/<slug>/`) 자동 선정
    * 일일 리포트 저장: `D:\숏츠\_daily_reports\YYYY-MM-DD\daily_report.md`
- 2단계 (generate):
    * 판정된 1위 포맷(`material_lookbook` / `viral_story_letterbox` / `insilvan_vlog` / `fast_list_tips` / `luxury_hometour`)으로
      미사용 현장의 새 쇼츠 1편 + 커버 + 복붙 업로드 메타(`upload_info.txt`)를 자동 렌더링!
    * 출력: `D:\숏츠\_daily_reports\YYYY-MM-DD\<slug>_<style>\`
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from google import genai
from google.genai import types
from PIL import Image, ImageOps

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
PROJECTS_MD_DIR = REPO_ROOT / "src" / "content" / "projects"
PUBLIC_IMG_DIR = REPO_ROOT / "public" / "images" / "projects"

DRIVE_HANDOFF_ROOT = Path(r"G:\내 드라이브\woojinhome\_shorts_handoff")
if Path(r"D:\숏츠").exists():
    REPORTS_ROOT = Path(r"D:\숏츠\_daily_reports")
elif DRIVE_HANDOFF_ROOT.exists():
    REPORTS_ROOT = DRIVE_HANDOFF_ROOT / "_daily_reports"
else:
    REPORTS_ROOT = HERE / "output" / "_daily_reports"

HISTORY_PATH = REPORTS_ROOT / "youtube_stats_history.json"
PRODUCED_PATH = REPORTS_ROOT / "produced_history.json"
YT_QUEUE_PATH = REPORTS_ROOT / "yt_upload_queue.json"
REACTIONS_LEDGER_PATH = REPORTS_ROOT / "viewer_reactions_ledger.json"
CHANNEL_SHORTS_URL = "https://www.youtube.com/channel/UCf65LLL4mbrToK67peWgi2g/shorts"


def ensure_local_voices_from_drive() -> None:
    """Auto-sync staff_main & insil_van_sig reference WAVs from Google Drive on a new PC/laptop."""
    voices_dir = HERE / "voices"
    sync_specs = [
        (
            "insil_van_sig",
            DRIVE_HANDOFF_ROOT / "인실반_시그니처음성" / "insil_van_sig_ref.wav",
            "안녕 인실반 친구들! 지난편에 이어 구축아파트 변신 삼편! 렛츠고! 거실 벽면은 목작업 후에 필름으로 마감해서 무몰딩, 무걸레받이가 가능했어!",
        ),
        (
            "staff_main",
            DRIVE_HANDOFF_ROOT / "직원음성" / "staff_main_ref.wav",
            None,
        ),
        (
            "ceo_main",
            DRIVE_HANDOFF_ROOT / "직원음성" / "ceo_main_ref.wav",
            None,
        ),
        (
            "sister_songseokri",
            DRIVE_HANDOFF_ROOT / "직원음성" / "sister_songseokri_ref.wav",
            None,
        ),
    ]
    for pname, drive_wav, default_txt in sync_specs:
        pdir = voices_dir / pname
        ref_wav = pdir / "ref.wav"
        prof_json = pdir / "profile.json"
        if ref_wav.exists() and prof_json.exists():
            continue
        if not drive_wav.exists():
            continue
        pdir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(drive_wav, ref_wav)
        ref_txt = default_txt or ""
        drive_prof = DRIVE_HANDOFF_ROOT / "직원음성" / f"{pname}_profile.json"
        if not ref_txt and drive_prof.exists():
            try:
                ref_txt = json.loads(drive_prof.read_text(encoding="utf-8-sig")).get("ref_text", "")
            except Exception:
                pass
        prof_json.write_text(
            json.dumps({"name": pname, "ref_wav": str(ref_wav), "ref_text": ref_txt}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"[Voice Sync] Google Drive에서 '{pname}' 음성 프로필 자동 동기화 완료")

sys.path.insert(0, str(HERE))
from build_material_lookbook import (
    make_lookbook_overlay,
    prepare_warm_editorial_photo,
    render_lookbook_cut,
    synth_urban_jazz_lookbook_bgm,
)
from build_ulsan_extra_styles import (
    make_style3_overlay,
    make_style4_overlay,
    mux_final,
    render_style3_cover,
    render_style4_cover,
    synth_punchy_story_bgm,
    synth_qwen_single_pass_voices,
    synth_soft_click,
    synth_soft_lofi_tips_bgm,
    synth_uncut_voices,
)
from gemini_tts import synth_gemini_tts_voices
from hometour_renderer import (
    make_hometour_overlay,
    render_hometour_cover,
    synth_luxury_hotel_bgm,
    xfade_concat,
)
from media_utils import (
    FPS,
    HEIGHT,
    WIDTH,
    build_synced_voice_track,
    concat_video_clips,
    get_ffmpeg_exe,
    render_ken_burns_clip,
    render_subpixel_motion_clip,
    run_ffmpeg,
    stage_file_ascii,
    verify_zero_jitter,
)
from kinetic_whip_renderer import (
    make_kinetic_overlay,
    render_kinetic_cover,
    render_kinetic_whip_sequence,
    synth_trendy_house_bgm,
)
from split_reveal_renderer import (
    make_split_reveal_overlay,
    render_split_reveal_cover,
    render_split_reveal_cut,
    synth_architectural_reveal_bgm,
)
from reels_renderer import (
    make_insilvan_v2_overlay,
    render_reels_cover,
    synth_cute_vlog_bgm,
    synth_snap_sfx,
)
from sfx_synth import generate_sfx_pack
from voice_clone import QwenVoiceCloner

FORMAT_LABELS = {
    "material_lookbook": "자재 모음 룩북 (12초 무음성·어반 재즈 비트 싱크)",
    "viral_story_letterbox": "3번 썰·레터박스 쇼츠 (상하 블랙·직원 목소리·토론 유도)",
    "insilvan_vlog": "1번 인실반 브이로그 (@insil_van 목소리·손글씨·친근한 반말)",
    "fast_list_tips": "4번 초고속 꿀템 리스트 (파스텔 번호 배지·저장률 폭발)",
    "luxury_hometour": "5번 무자막 하이엔드 홈투어 (로파이 호텔 라운지·크로스페이드)",
    "kinetic_whip_cinema": "7번 키네틱 휩팬 시네마 (스피드램프 모션블러·124BPM 비트·박스 0%)",
    "hiroom_empathy_story": "8번 히로움형 소비자 공감·문제제기 스토리 (훅→현실반전→3단계체크→해법)",
    "formatB_3d_hybrid": "9번 3D 시공 단면 하이브리드 (Blender 5.3.1 OPTIX + Gemini Omni V2V 초실사)",
}


def load_env() -> None:
    for p in [HERE / ".env", REPO_ROOT / ".env", REPO_ROOT / "woojin-blog-studio" / ".env"]:
        if p.exists():
            load_dotenv(p, override=False)


def classify_short_format(title: str, description: str, duration: float) -> str:
    txt = f"{title} {description}".lower()
    if "벽 속" in txt or "히든도어" in txt or "마이너스 걸레받이" in txt or "3d" in txt:
        return "formatB_3d_hybrid"
    if "후회" in txt or "체크리스트" in txt or "문 열면" in txt or "호구" in txt or "절대" in txt:
        return "hiroom_empathy_story"
    if "자재 모음" in txt or "캡처" in txt or duration <= 16.0:
        return "material_lookbook"
    if "꾸몄더니" in txt or "어느 쪽" in txt or "썰" in txt or "건설사 옵션" in txt:
        return "viral_story_letterbox"
    if "top" in txt or "꿀템" in txt or "가지" in txt:
        return "fast_list_tips"
    if "홈투어" in txt or "home tour" in txt:
        return "luxury_hometour"
    if "아이방" in txt or "해결했어" in txt or "인실반 친구들" in txt:
        return "insilvan_vlog"
    return "insilvan_vlog"


def fetch_channel_shorts_stats(max_items: int = 12) -> list[dict[str, Any]]:
    """Fetch live public Shorts stats (views, likes, comments, upload date) from @인실반 via yt-dlp.
    Gracefully falls back to cached HISTORY_PATH when yt-dlp is unavailable or blocked.
    """
    try:
        r = subprocess.run(
            [
                sys.executable, "-m", "yt_dlp",
                "--flat-playlist", "--dump-single-json",
                "--playlist-end", str(max_items),
                CHANNEL_SHORTS_URL,
            ],
            capture_output=True, text=True, encoding="utf-8", errors="replace", check=True, timeout=45,
        )
        pl = json.loads(r.stdout)
    except Exception as exc:
        print(f"  [통계 수집 폴백] yt-dlp 미설치 또는 조회 불가 ({str(exc)[:120]}) → 최근 저장된 캐시로 계속 진행합니다.")
        if HISTORY_PATH.exists():
            try:
                hist = json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
                if isinstance(hist, dict) and hist:
                    latest_key = sorted(hist.keys())[-1]
                    cached = hist.get(latest_key) or []
                    if isinstance(cached, list):
                        return cached
            except Exception:
                pass
        return []
    entries = pl.get("entries") or []
    results: list[dict[str, Any]] = []
    for e in entries[:max_items]:
        vid = e.get("id")
        if not vid:
            continue
        url = f"https://www.youtube.com/shorts/{vid}"
        try:
            r2 = subprocess.run(
                [sys.executable, "-m", "yt_dlp", "--skip-download", "--dump-single-json", url],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30,
            )
            if r2.returncode != 0:
                raise RuntimeError(r2.stderr[:120])
            info = json.loads(r2.stdout)
            views = int(info.get("view_count") or 0)
            likes = int(info.get("like_count") or 0)
            comments = int(info.get("comment_count") or 0)
            dur = float(info.get("duration") or 0.0)
            title = info.get("title") or e.get("title") or vid
            desc = info.get("description") or ""
            up_date = info.get("upload_date") or ""
        except Exception:
            views = int(e.get("view_count") or 0)
            likes, comments, dur = 0, 0, float(e.get("duration") or 0.0)
            title = e.get("title") or vid
            desc, up_date = "", ""

        fmt = classify_short_format(title, desc, dur)
        # Age in days (minimum 0.5 to avoid div-by-zero for brand-new uploads)
        age_days = 1.0
        if len(up_date) == 8:
            try:
                d_up = dt.date(int(up_date[:4]), int(up_date[4:6]), int(up_date[6:8]))
                age_days = max(0.5, float((dt.date.today() - d_up).days) or 0.5)
            except Exception:
                pass
        eng_score = round((views / age_days) + likes * 12.0 + comments * 35.0, 1)
        results.append({
            "id": vid,
            "url": url,
            "title": title,
            "upload_date": up_date,
            "duration_sec": round(dur, 1),
            "views": views,
            "likes": likes,
            "comments": comments,
            "format": fmt,
            "score": eng_score,
        })
    return results


ROOM_TAXONOMY: dict[str, dict[str, Any]] = {
    "bathroom": {
        "label": "욕실",
        "strong": [
            "욕실", "화장실", "안전손잡이", "그랩바", "논슬립", "세면대", "양변기", "변기",
            "샤워", "젠다이", "욕조", "조적욕조", "파티션", "수건장", "욕실장", "휴젠트",
            "위생도기", "아메리칸스탠다드", "졸리컷", "매립수전", "하프파티션",
        ],
        "weak": ["베이지 타일", "포세린", "거울", "방수"],
    },
    "kitchen": {
        "label": "주방",
        "strong": [
            "주방", "싱크대", "싱크볼", "냉장고장", "후드", "인덕션", "아일랜드",
            "상부장", "하부장", "홈바", "카페장", "팬트리", "ㄱ자", "ㄷ자", "주방 수전",
            "식탁", "다이닝", "사각싱크볼", "거위목",
        ],
        "weak": ["pet", "수납장", "화이트 주방"],
    },
    "entrance": {
        "label": "현관·중문",
        "strong": ["현관", "중문", "3연동", "삼연동", "신발장", "원슬라이딩", "초슬림", "현관문", "전실"],
        "weak": ["슬라이딩", "외풍 차단"],
    },
    "balcony": {
        "label": "발코니·터닝도어",
        "strong": ["터닝도어", "발코니", "베란다", "보일러실", "세탁실", "다용도실", "테라스", "탄성코트"],
        "weak": ["출입부", "결로"],
    },
    "living_window": {
        "label": "거실·창호",
        "strong": [
            "거실", "창호", "샤시", "이중창", "우물천장", "실링팬", "아트월", "강마루",
            "장판", "거실창", "시스템에어컨", "무몰딩", "무걸레받이", "간접등", "라인조명",
        ],
        "weak": ["도배", "바닥재", "채광", "전경", "단열"],
    },
    "bedroom_kids": {
        "label": "방·맞춤가구",
        "strong": [
            "안방", "침실", "아이방", "자녀방", "학생방", "공부방", "서재", "드레스룸",
            "붙박이장", "리바트 더룸", "책상", "책장", "옷장", "수납침대", "작은방", "복층", "계단실",
        ],
        "weak": ["맞춤가구", "방문", "히든도어"],
    },
    "commercial_public": {
        "label": "상업·관공서",
        "strong": [
            "카운터", "라운지", "회의실", "강당", "강의실", "로비", "사무실", "오피스",
            "안내데스크", "관공서", "미술관", "공공기관", "방염", "준불연",
        ],
        "weak": ["보닥필름", "인테리어 필름"],
    },
}

ALL_FEATURE_KEYWORDS: list[str] = sorted(
    {kw for spec in ROOM_TAXONOMY.values() for kw in spec["strong"]},
    key=len,
    reverse=True,
)


def classify_space_room(text: str) -> tuple[str, int, set[str]]:
    """Classify Korean interior caption/script into fine-grained space room + matched feature keywords."""
    low = (text or "").lower()
    best_room = "other"
    best_score = 0
    matched_kws: set[str] = set()
    for room_key, spec in ROOM_TAXONOMY.items():
        score = 0
        for kw in spec["strong"]:
            if kw.lower() in low:
                score += 10
                matched_kws.add(kw)
        for kw in spec["weak"]:
            if kw.lower() in low:
                score += 2
        if score > best_score:
            best_score = score
            best_room = room_key
    return best_room, best_score, matched_kws


def _parse_yaml_image_block(fm: str, block_key: str) -> list[dict[str, str]]:
    """Parse gallery / beforeImages YAML item lists ({src, alt, section}) from frontmatter."""
    m = re.search(rf"^{block_key}:\s*\r?\n((?:[ \t]+.*\r?\n?)*)", fm, flags=re.MULTILINE)
    if not m:
        return []
    items: list[dict[str, str]] = []
    cur: dict[str, str] | None = None
    for ln in m.group(1).splitlines():
        if not ln.strip():
            continue
        if re.match(r"^[ \t]*-\s+", ln):
            if cur:
                items.append(cur)
            cur = {}
            rest = re.sub(r"^[ \t]*-\s+", "", ln).strip()
            if ":" in rest:
                k, v = rest.split(":", 1)
                cur[k.strip()] = v.strip().strip('"').strip("'")
        elif cur is not None and ":" in ln:
            k, v = ln.strip().split(":", 1)
            cur[k.strip()] = v.strip().strip('"').strip("'")
    if cur:
        items.append(cur)
    return items


def parse_project_md(md_path: Path) -> dict[str, Any] | None:
    raw = md_path.read_text(encoding="utf-8-sig")
    m = re.match(r"^---\s*\r?\n(.*?)\r?\n---\s*\r?\n(.*)$", raw, flags=re.DOTALL)
    if not m:
        return None
    fm, body = m.group(1), m.group(2)

    def get_scalar(key: str) -> str:
        mm = re.search(rf"^{key}:\s*\"?(.*?)\"?\s*$", fm, flags=re.MULTILINE)
        return mm.group(1).strip() if mm else ""

    def get_list(key: str) -> list[str]:
        mm = re.search(rf"^{key}:\s*\r?\n((?:\s+-\s+.*\r?\n?)+)", fm, flags=re.MULTILINE)
        if not mm:
            return []
        return [re.sub(r'^\s*-\s*"?(.*?)"?\s*$', r"\1", ln).strip() for ln in mm.group(1).splitlines() if ln.strip().startswith("-")]

    slug = md_path.stem
    img_dir = PUBLIC_IMG_DIR / slug
    if not img_dir.exists():
        return None

    public_root = REPO_ROOT / "public"
    catalog: list[dict[str, Any]] = []
    seen_paths: set[str] = set()

    def _add_photo(p: Path, kind: str, alt: str, section: str) -> None:
        if not p.exists():
            return
        rp = str(p.resolve())
        if rp in seen_paths:
            return
        seen_paths.add(rp)
        # Classify primarily from the photo's own `alt` so multi-room section titles
        # (e.g., "창호 · 터닝도어 · 3연동 중문") never override what is actually in this photo!
        room, conf, kws = classify_space_room(alt or p.stem)
        if conf < 10 and section:
            room, conf, sec_kws = classify_space_room(f"{alt} {section} {p.stem}")
            kws = kws | sec_kws
        catalog.append({
            "id": f"P{len(catalog):02d}",
            "path": str(p),
            "filename": p.name,
            "kind": kind,
            "section": section,
            "alt": alt or p.stem,
            "room": room,
            "room_label": ROOM_TAXONOMY.get(room, {}).get("label", "기타 공간"),
            "room_conf": conf,
            "keywords": sorted(kws),
        })

    # 1) Cover image
    cov_src = get_scalar("coverImage")
    cov_alt = get_scalar("coverAlt")
    if cov_src:
        _add_photo(public_root / cov_src.lstrip("/"), "cover", cov_alt, "대표 전경")

    # 2) Rich gallery entries (preserving exact room/alt/section!)
    for item in _parse_yaml_image_block(fm, "gallery"):
        src = item.get("src", "")
        if src:
            _add_photo(public_root / src.lstrip("/"), "after", item.get("alt", ""), item.get("section", ""))

    # 3) Any uncataloged after images in directory
    for p in sorted(img_dir.iterdir()):
        if p.suffix.lower() in (".webp", ".jpg", ".png") and not p.name.startswith("before"):
            _add_photo(p, "after", p.stem, "")

    # 4) Before images (tagged explicitly so they are only used when narration mentions 시공 전/비포!)
    for item in _parse_yaml_image_block(fm, "beforeImages"):
        src = item.get("src", "")
        if src:
            _add_photo(public_root / src.lstrip("/"), "before", item.get("alt", ""), "시공 전(BEFORE)")

    after_imgs = [c["path"] for c in catalog if c["kind"] != "before"]
    if len(after_imgs) < 5:
        return None

    return {
        "slug": slug,
        "title": get_scalar("title"),
        "location": get_scalar("location"),
        "area": get_scalar("area"),
        "completedDate": get_scalar("completedDate"),
        "summary": get_scalar("summary"),
        "highlights": get_list("highlights"),
        "materials": get_list("materials"),
        "images": after_imgs,
        "photo_catalog": catalog,
        "body": body[:1200],
    }


VOICE_FORMATS = ["viral_story_letterbox", "hiroom_empathy_story", "kinetic_whip_cinema", "fast_list_tips", "insilvan_vlog"]
VISUAL_FORMATS = ["material_lookbook", "luxury_hometour"]
SPECIAL_3D_FORMATS = ["formatB_3d_hybrid"]
STUDIO_RANDOM_FORMATS = VOICE_FORMATS + VISUAL_FORMATS  # 숏츠 제작 스튜디오 자동 생산 가능 7대 포맷 풀
ALL_AUTOPILOT_FORMATS = VOICE_FORMATS + VISUAL_FORMATS + SPECIAL_3D_FORMATS

STUDIO_FORMAT_DEFAULTS: dict[str, dict[str, str]] = {
    "formatB_3d_hybrid": {"emotion": "luxury_architect", "pace": "standard"},
    "insilvan_vlog": {"emotion": "bright_vlog", "pace": "snappy"},
    "viral_story_letterbox": {"emotion": "punchy_hook", "pace": "snappy"},
    "fast_list_tips": {"emotion": "bright_vlog", "pace": "turbo"},
    "luxury_hometour": {"emotion": "luxury_architect", "pace": "slow_luxury"},
    "kinetic_whip_cinema": {"emotion": "punchy_hook", "pace": "snappy"},
    "hiroom_empathy_story": {"emotion": "empathy_advice", "pace": "standard"},
    "material_lookbook": {"emotion": "auto", "pace": "turbo"},
}
# 3대 채널 적합도 분류 (Single Source of Truth — 스튜디오 UI · 오토파일럿 · 자동 업로드 공통 적용)
#   - "instagram" (📸 인스타 적합 · 3종): 감성·비주얼·무자막·브이로그·무한루프 (릴스 저장·공유 특화)
#   - "youtube"   (📺 유튜브 적합 · 4종): 썰·경고·리스트·스펙 브리핑 (쇼츠 검색·댓글·상담 전환 특화)
#   - "both"      (🔥 둘 다 적합 · 5종): 3D 단면·물리 ASMR·12초 자재룩북·키네틱 휩팬 (양 플랫폼 동시 폭발)
FORMAT_PLATFORM_FIT: dict[str, str] = {
    # 📸 인스타 적합 (3종)
    "insilvan_vlog": "instagram",
    "luxury_hometour": "instagram",
    "before_after_detail_loop": "instagram",
    # 📺 유튜브 적합 (6종)
    "viral_story_letterbox": "youtube",
    "fast_list_tips": "youtube",
    "hiroom_empathy_story": "youtube",
    "magazine_editorial": "youtube",
    "regret_top2_hook": "youtube",
    "pro_trade_step_breakdown": "youtube",
    # 🔥 유튜브+인스타 모두 적합 (7종)
    "blender3d_real_100x": "both",
    "formatB_3d_hybrid": "both",
    "volka_15s_3d_asmr": "both",
    "blueprint_3d_loop": "both",
    "physics_ab_3d_loop": "both",
    "material_lookbook": "both",
    "kinetic_whip_cinema": "both",
    "luxury_detail_macro_16s": "both",
}
PLATFORM_FIT_LABELS: dict[str, str] = {
    "instagram": "📸 인스타 적합",
    "youtube": "📺 유튜브 적합",
    "both": "🔥 유튜브+인스타 모두 적합",
}
INSTAGRAM_ALLOWED_FORMATS = {k for k, v in FORMAT_PLATFORM_FIT.items() if v in ("instagram", "both")}


def get_format_platform_fit(fmt: str) -> str:
    return FORMAT_PLATFORM_FIT.get(fmt, "youtube")


def channel_targets_label(fmt: str) -> str:
    fit = get_format_platform_fit(fmt)
    if fit == "instagram":
        return "📸 인스타 적합 (인스타 릴스 우선 + 유튜브 쇼츠 병행 가능)"
    if fit == "both":
        return "🔥 유튜브+인스타 모두 적합 (유튜브 예약 + 인스타 +2~4h 교차 발행)"
    return "📺 유튜브 적합 (유튜브 쇼츠 전용 · 인스타 제외)"


def pick_studio_random_slots(
    count: int,
    produced: list[dict[str, Any]],
    voice_engine: str = "auto",
    gemini_voice: str | None = None,
    voice_profile: str | None = None,
    platform_target: str = "balanced",
    rng: random.Random | None = None,
) -> list[dict[str, Any]]:
    """
    숏츠 제작 스튜디오 랜덤 편성 슬롯 추출기 (3대 채널 적합도 자동 적용):
    - `platform_target="balanced"` (기본 · 3편 생성 시):
        📸 인스타 적합 1편 + 📺 유튜브 적합 1편 + 🔥 모두 적합 1편을 반드시 1개씩 균형 추출!
        (유튜브 일 3편 이하 · 인스타 일 최대 2편 이하로 SNS 안전 운영 규칙 v2026.12에 완벽 부합)
    - `platform_target="instagram"`: 📸 인스타 적합 풀 우선, 초과 시 🔥 모두 적합에서 보충 (📺 유튜브 전용 제외)
    - `platform_target="youtube"`: 📺 유튜브 적합 풀 우선, 초과 시 🔥 모두 적합에서 보충 (📸 인스타 전용 제외)
    - `platform_target="both"`: 🔥 모두 적합 풀 우선, 초과 시 나머지 풀에서 보충
    - `platform_target="all"`: 자동 생산 가능 7대 포맷 전체에서 중복 없이 랜덤 추출
    """
    r = rng or random.SystemRandom()
    n = max(1, min(count, len(STUDIO_RANDOM_FORMATS)))
    recent_fmts = {p.get("format") for p in produced[-3:] if p.get("format")}

    def _ordered_bucket(candidates: list[str]) -> list[str]:
        fresh = [f for f in candidates if f not in recent_fmts]
        older = [f for f in candidates if f in recent_fmts]
        r.shuffle(fresh)
        r.shuffle(older)
        return fresh + older

    ig_pool = _ordered_bucket([f for f in STUDIO_RANDOM_FORMATS if get_format_platform_fit(f) == "instagram"])
    yt_pool = _ordered_bucket([f for f in STUDIO_RANDOM_FORMATS if get_format_platform_fit(f) == "youtube"])
    both_pool = _ordered_bucket([f for f in STUDIO_RANDOM_FORMATS if get_format_platform_fit(f) == "both"])

    pt = (platform_target or "balanced").strip().lower()
    chosen_formats: list[str] = []
    if pt == "balanced":
        # Guarantee 1 instagram + 1 youtube + 1 both when count >= 3
        buckets = [ig_pool, yt_pool, both_pool]
        for b in buckets:
            if len(chosen_formats) < n and b:
                chosen_formats.append(b[0])
        if len(chosen_formats) < n:
            rem = _ordered_bucket([f for f in STUDIO_RANDOM_FORMATS if f not in chosen_formats])
            chosen_formats.extend(rem[: n - len(chosen_formats)])
    elif pt == "instagram":
        primary = ig_pool + both_pool
        chosen_formats = primary[:n]
    elif pt == "youtube":
        primary = yt_pool + both_pool
        chosen_formats = primary[:n]
    elif pt == "both":
        primary = both_pool + ig_pool + yt_pool
        chosen_formats = primary[:n]
    else:
        chosen_formats = _ordered_bucket(list(STUDIO_RANDOM_FORMATS))[:n]

    r.shuffle(chosen_formats)

    slots: list[dict[str, Any]] = []
    voice_turn = 0
    for fmt in chosen_formats:
        fdef = STUDIO_FORMAT_DEFAULTS.get(fmt, {"emotion": "auto", "pace": "standard"})
        pfit = get_format_platform_fit(fmt)
        plabel = PLATFORM_FIT_LABELS.get(pfit, "📺 유튜브 적합")
        if fmt in VISUAL_FORMATS:
            slots.append({
                "format": fmt,
                "platform_fit": pfit,
                "platform_label": plabel,
                "voice_engine": "none",
                "gemini_voice": None,
                "voice_profile": None,
                "voice_label": "무음성·전용 BGM",
                "file_suffix": "",
                "video_pace": fdef["pace"],
                "voice_emotion": fdef["emotion"],
            })
            continue

        if voice_engine == "gemini":
            gv = gemini_voice or "Kore"
            slots.append({
                "format": fmt,
                "platform_fit": pfit,
                "platform_label": plabel,
                "voice_engine": "gemini",
                "gemini_voice": gv,
                "voice_profile": None,
                "voice_label": f"B안 Gemini 3.8 ({gv})",
                "file_suffix": "_B안_gemini38",
                "video_pace": fdef["pace"],
                "voice_emotion": fdef["emotion"],
            })
        elif voice_engine == "qwen":
            prof = voice_profile or "ceo_main"
            slots.append({
                "format": fmt,
                "platform_fit": pfit,
                "platform_label": plabel,
                "voice_engine": "qwen",
                "gemini_voice": None,
                "voice_profile": prof,
                "voice_label": f"C-1안 대표님 목소리 ({prof})" if prof == "ceo_main" else f"로컬 음성 ({prof})",
                "file_suffix": "_C-1안_대표님음성" if prof == "ceo_main" else f"_{prof}",
                "video_pace": fdef["pace"],
                "voice_emotion": fdef["emotion"],
            })
        else:
            if voice_turn % 2 == 0:
                gv = gemini_voice or r.choice(["Kore", "Kore", "Charon", "Aoede"])
                slots.append({
                    "format": fmt,
                    "platform_fit": pfit,
                    "platform_label": plabel,
                    "voice_engine": "gemini",
                    "gemini_voice": gv,
                    "voice_profile": None,
                    "voice_label": f"B안 Gemini 3.8 ({gv})",
                    "file_suffix": "_B안_gemini38",
                    "video_pace": fdef["pace"],
                    "voice_emotion": fdef["emotion"],
                })
            else:
                prof = voice_profile or "ceo_main"
                slots.append({
                    "format": fmt,
                    "platform_fit": pfit,
                    "platform_label": plabel,
                    "voice_engine": "qwen",
                    "gemini_voice": None,
                    "voice_profile": prof,
                    "voice_label": f"C-1안 대표님 목소리 ({prof})",
                    "file_suffix": "_C-1안_대표님음성",
                    "video_pace": fdef["pace"],
                    "voice_emotion": fdef["emotion"],
                })
            voice_turn += 1
    return slots


# Proven benchmark views fallback (used only as tie-breaker when a format has 0 live @인실반 uploads yet)
FORMAT_BENCHMARK_VIEWS: dict[str, int] = {
    "formatB_3d_hybrid": 12_700_000,
    "viral_story_letterbox": 1_050_000,
    "fast_list_tips": 580_000,
    "insilvan_vlog": 569_000,
    "luxury_hometour": 250_000,
    "hiroom_empathy_story": 59_054,
    "material_lookbook": 1_318,
    "kinetic_whip_cinema": 1_200,
}


def pick_daily_slots(
    fmt_ranking: list[dict[str, Any]],
    count: int,
    produced: list[dict[str, Any]],
    voice_engine: str = "auto",
    gemini_voice: str | None = None,
    voice_profile: str | None = None,
    platform_target: str = "all",
    pin_3d_simulation: bool = True,
) -> list[dict[str, Any]]:
    """
    Build `count` (default 3/day) views-ranked diverse format + dual-voice slots:
    - When `pin_3d_simulation=True` (default), ALWAYS pins 1 daily slot to
      `formatB_3d_hybrid` (3D 시뮬레이션 시공방법) as mandatory Slot #1.
    - Fills remaining slots strictly ordered by LIVE @인실반 views & engagement
      (max_views -> avg_views -> avg_score -> proven benchmark views tie-breaker).
    - Guarantees distinct formats within the same day.
    - Supports `platform_target` ("all" | "balanced" | "youtube" | "instagram" | "both").
    - Pairs B안 (Gemini 3.8 Kore/Charon) & C-1안 (대표님 ceo_main) cleanly in `auto` mode.
    """
    rank_map: dict[str, dict[str, Any]] = {}
    for r in fmt_ranking:
        f = str(r.get("format") or "")
        if f:
            rank_map[f] = r

    # Also merge persisted live viewer reactions ledger if newer/richer
    if REACTIONS_LEDGER_PATH.exists():
        try:
            ledger = json.loads(REACTIONS_LEDGER_PATH.read_text(encoding="utf-8-sig"))
            for fp in (ledger.get("formatPerformance") or []):
                f = str(fp.get("format") or "")
                if not f:
                    continue
                cur = rank_map.get(f) or {}
                cur_max = int((cur.get("top_video") or {}).get("views", 0) or cur.get("max_views", 0) or 0)
                led_max = int(fp.get("maxViews", 0) or 0)
                if led_max > cur_max or not cur:
                    rank_map[f] = {
                        "format": f,
                        "max_views": max(cur_max, led_max),
                        "avg_views": max(float(cur.get("avg_views", 0) or 0), float(fp.get("avgViews", 0) or 0)),
                        "avg_score": max(float(cur.get("avg_score", 0) or 0), float(fp.get("engagementScore", 0) or 0)),
                    }
        except Exception:
            pass

    def _views_sort_key(f: str) -> tuple[int, int, float, float, int]:
        info = rank_map.get(f) or {}
        top_v = int((info.get("top_video") or {}).get("views", 0) or info.get("max_views", 0) or 0)
        avg_v = float(info.get("avg_views", top_v) or 0.0)
        avg_s = float(info.get("avg_score", 0.0) or 0.0)
        has_live = 1 if top_v > 0 else 0
        bench = int(FORMAT_BENCHMARK_VIEWS.get(f, 0))
        # Real @인실반 views first (descending), then avg_views, engagement score, then benchmark views
        return (-has_live, -top_v, -avg_v, -avg_s, -bench)

    ordered_all = sorted(STUDIO_RANDOM_FORMATS, key=_views_sort_key)
    n = max(1, min(count, len(ordered_all) + (1 if pin_3d_simulation else 0)))
    pt = (platform_target or "all").strip().lower()

    chosen_formats: list[str] = []
    if pin_3d_simulation and n >= 1:
        # Mandatory daily fixed slot: 3D simulation construction method (1 video/day)
        chosen_formats.append("formatB_3d_hybrid")

    if pt == "balanced" and n >= 3:
        for bucket_fit in ("instagram", "youtube", "both"):
            if len(chosen_formats) >= n:
                break
            cand = next((f for f in ordered_all if get_format_platform_fit(f) == bucket_fit and f not in chosen_formats), None)
            if cand:
                chosen_formats.append(cand)
        for f in ordered_all:
            if len(chosen_formats) >= n:
                break
            if f not in chosen_formats:
                chosen_formats.append(f)
        # Keep Slot #1 pinned as 3D simulation (if enabled), and sort remaining by live views descending!
        if pin_3d_simulation and chosen_formats and chosen_formats[0] == "formatB_3d_hybrid":
            chosen_formats = [chosen_formats[0]] + sorted(chosen_formats[1:], key=_views_sort_key)
        else:
            chosen_formats.sort(key=_views_sort_key)
    elif pt == "instagram":
        for f in ordered_all:
            if len(chosen_formats) >= n:
                break
            if get_format_platform_fit(f) in ("instagram", "both") and f not in chosen_formats:
                chosen_formats.append(f)
    elif pt == "youtube":
        for f in ordered_all:
            if len(chosen_formats) >= n:
                break
            if get_format_platform_fit(f) in ("youtube", "both") and f not in chosen_formats:
                chosen_formats.append(f)
    elif pt == "both":
        for f in ordered_all:
            if len(chosen_formats) >= n:
                break
            if get_format_platform_fit(f) == "both" and f not in chosen_formats:
                chosen_formats.append(f)
    else:
        for f in ordered_all:
            if len(chosen_formats) >= n:
                break
            if f not in chosen_formats:
                chosen_formats.append(f)

    for f in ordered_all:
        if len(chosen_formats) >= n:
            break
        if f not in chosen_formats:
            chosen_formats.append(f)

    slots: list[dict[str, Any]] = []
    voice_turn = 0
    for rank_idx, fmt in enumerate(chosen_formats[:n], start=1):
        fdef = STUDIO_FORMAT_DEFAULTS.get(fmt, {"emotion": "auto", "pace": "standard"})
        pfit = get_format_platform_fit(fmt)
        plabel = PLATFORM_FIT_LABELS.get(pfit, "📺 유튜브 적합")
        info = rank_map.get(fmt) or {}
        live_top_views = int((info.get("top_video") or {}).get("views", 0) or info.get("max_views", 0) or 0)
        live_avg_score = round(float(info.get("avg_score", 0.0) or 0.0), 1)
        base_slot = {
            "format": fmt,
            "views_rank": rank_idx,
            "live_top_views": live_top_views,
            "live_avg_score": live_avg_score,
            "platform_fit": pfit,
            "platform_label": plabel,
            "video_pace": fdef["pace"],
            "voice_emotion": fdef["emotion"],
        }
        if fmt in VISUAL_FORMATS:
            slots.append({
                **base_slot,
                "voice_engine": "none",
                "gemini_voice": None,
                "voice_profile": None,
                "voice_label": "무음성·전용 BGM",
                "file_suffix": "",
            })
            continue

        if voice_engine == "gemini":
            slots.append({
                **base_slot,
                "voice_engine": "gemini",
                "gemini_voice": gemini_voice or "Kore",
                "voice_profile": None,
                "voice_label": f"B안 Gemini 3.8 ({gemini_voice or 'Kore'})",
                "file_suffix": "_B안_gemini38",
            })
        elif voice_engine == "qwen":
            prof = voice_profile or "ceo_main"
            slots.append({
                **base_slot,
                "voice_engine": "qwen",
                "gemini_voice": None,
                "voice_profile": prof,
                "voice_label": f"C-1안 대표님 목소리 ({prof})" if prof == "ceo_main" else f"로컬 음성 ({prof})",
                "file_suffix": "_C-1안_대표님음성" if prof == "ceo_main" else f"_{prof}",
            })
        else:
            # Dual-voice default ("auto"): alternate B안 (Gemini 3.8 Kore) & C-1안 (대표님 ceo_main)
            if voice_turn % 2 == 0:
                slots.append({
                    **base_slot,
                    "voice_engine": "gemini",
                    "gemini_voice": gemini_voice or "Kore",
                    "voice_profile": None,
                    "voice_label": f"B안 Gemini 3.8 ({gemini_voice or 'Kore'})",
                    "file_suffix": "_B안_gemini38",
                })
            else:
                prof = voice_profile or "ceo_main"
                slots.append({
                    **base_slot,
                    "voice_engine": "qwen",
                    "gemini_voice": None,
                    "voice_profile": prof,
                    "voice_label": f"C-1안 대표님 목소리 ({prof})",
                    "file_suffix": "_C-1안_대표님음성",
                })
            voice_turn += 1
    return slots


def estimate_project_quality_score(proj: dict[str, Any]) -> tuple[int, str]:
    """
    Estimate relative project budget & visual quality score so daily autopilot
    prioritizes high-ticket, full-remodeling, large-pyeong, premium-material sites.
    Returns (score, reason_summary).
    """
    title = str(proj.get("title") or "")
    area = str(proj.get("area") or "")
    summary = str(proj.get("summary") or "")
    body = str(proj.get("body") or "")
    highlights = " ".join(str(x) for x in (proj.get("highlights") or []))
    materials = " ".join(str(x) for x in (proj.get("materials") or []))
    full_txt = f"{title} {area} {summary} {highlights} {materials} {body}"

    score = 0
    tags: list[str] = []

    # 1) Area / pyeong tier (larger pyeong = higher total estimate)
    py_val = 0
    m_py = re.search(r"(\d+)\s*(?:평|py)", f"{area} {title}", re.IGNORECASE)
    if m_py:
        py_val = int(m_py.group(1))
    else:
        m_sqm = re.search(r"(\d+)\s*(?:㎡|m2)", area, re.IGNORECASE)
        if m_sqm:
            py_val = int(round(int(m_sqm.group(1)) / 3.3058))

    if py_val >= 45:
        score += 45
        tags.append(f"대형{py_val}평")
    elif py_val >= 38:
        score += 36
        tags.append(f"중대형{py_val}평")
    elif py_val >= 32:
        score += 28
        tags.append(f"{py_val}평")
    elif py_val >= 25:
        score += 18
        tags.append(f"{py_val}평")
    elif py_val > 0:
        score += 10
        tags.append(f"{py_val}평")

    # 2) Scope tier (full remodeling / duplex / townhouse > commercial/public > partial)
    if any(k in full_txt for k in ("전체 리모델링", "전체리모델링", "올수리", "풀리모델링", "복층", "타운하우스", "단독주택")):
        score += 35
        tags.append("전체올수리")
    elif any(k in full_txt for k in ("관공서", "공공기관", "아트센터", "미술관", "상가", "사무실")):
        score += 25
        tags.append("공공/상업")
    elif any(k in full_txt for k in ("부분", "욕실", "주방", "아이방", "맞춤가구")):
        score += 12
        tags.append("부분시공")

    # 3) High-ticket premium materials & construction methods
    premium_specs = [
        ("포세린", ("포세린", "600각")),
        ("조적", ("조적욕조", "조적 파티션", "조적파티션")),
        ("무몰딩/히든", ("무몰딩", "히든도어", "9mm문선", "마이너스 걸레받이")),
        ("시스템에어컨", ("시스템에어컨",)),
        ("창호/샷시", ("샷시", "샤시", "창호", "슈퍼세이브")),
        ("리바트주방", ("리바트", "대면형 주방", "아일랜드")),
        ("맞춤가구", ("맞춤가구", "더룸", "드레스룸")),
        ("프리미엄마감", ("보닥월", "디아망", "에디톤", "졸리컷", "매립수전")),
    ]
    prem_hits = 0
    for lbl, keys in premium_specs:
        if any(k in full_txt for k in keys):
            prem_hits += 1
            if len(tags) < 5:
                tags.append(lbl)
    score += min(35, prem_hits * 5)

    # 4) Visual richness (after photos + before photos)
    img_cnt = len(proj.get("images") or [])
    score += min(30, img_cnt)
    has_before = any(c.get("kind") == "before" for c in (proj.get("photo_catalog") or []))
    if has_before:
        score += 8
        tags.append("비포포함")

    return score, "·".join(tags[:5]) or "표준현장"


def pick_next_project(
    winning_format: str,
    produced: list[dict[str, Any]],
    exclude_slugs: set[str] | None = None,
    *,
    randomized: bool = True,
    prioritize_high_budget: bool = True,
    rng: random.Random | None = None,
) -> dict[str, Any]:
    excl = exclude_slugs or set()
    r = rng or random.SystemRandom()
    done_pairs = {(p.get("slug"), p.get("format")) for p in produced}
    done_slugs = {p.get("slug") for p in produced} | excl

    # Dynamically merge ALL live recently-uploaded/queued sites (studio.db + queues + registry + stats)
    # so daily autopilot NEVER repeats a site already uploaded manually or automatically within 21 days!
    live_recent_slugs: set[str] = set()
    try:
        from sns_safety_guard import get_recently_uploaded_slugs
        live_recent_map = get_recently_uploaded_slugs(platform="youtube", cooldown_days=21)
        live_recent_slugs = set(live_recent_map.keys())
    except Exception:
        live_recent_slugs = set()

    already_featured_recently = live_recent_slugs | {
        "gijang-jeonggwan-pastella-bathroom-remodeling",
        "ulsan-daun2-umirin-34py-interior",
        "haeundae-jwadong-sk-view-24py-remodeling",
    }

    candidates = []
    for md in sorted(PROJECTS_MD_DIR.glob("*.md")):
        proj = parse_project_md(md)
        if proj:
            candidates.append(proj)

    def _quality_sort_key(c: dict[str, Any]) -> tuple[int, str, int]:
        if prioritize_high_budget:
            q_score, _ = estimate_project_quality_score(c)
            return (q_score, str(c.get("completedDate") or ""), len(c.get("images") or []))
        return (0, str(c.get("completedDate") or ""), len(c.get("images") or []))

    # Priority 1: never-used site AND not uploaded on live channel within 21-day cooldown
    fresh = [c for c in candidates if c["slug"] not in done_slugs and c["slug"] not in already_featured_recently]
    if fresh:
        if randomized:
            return r.choice(fresh)
        fresh.sort(key=_quality_sort_key, reverse=True)
        return fresh[0]
    # Priority 2: any site NOT in 21-day live cooldown and not used today and not paired with winning_format
    unpaired = [
        c for c in candidates
        if c["slug"] not in excl
        and c["slug"] not in already_featured_recently
        and (c["slug"], winning_format) not in done_pairs
    ]
    if unpaired:
        if randomized:
            return r.choice(unpaired)
        unpaired.sort(key=_quality_sort_key, reverse=True)
        return unpaired[0]
    # Priority 3: any site NOT in 21-day live cooldown and not used today
    cool_avail = [c for c in candidates if c["slug"] not in excl and c["slug"] not in already_featured_recently]
    if cool_avail:
        if randomized:
            return r.choice(cool_avail)
        cool_avail.sort(key=_quality_sort_key, reverse=True)
        return cool_avail[0]
    avail = [c for c in candidates if c["slug"] not in excl]
    if avail:
        if randomized:
            return r.choice(avail)
        avail.sort(key=_quality_sort_key, reverse=True)
        return avail[0]
    return candidates[0]


def verify_and_bind_cut_photos(
    cuts_data: list[dict[str, Any]],
    catalog: list[dict[str, Any]],
) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    """
    Deterministic Photo-to-Script Semantic Verification & Auto-Rebinder:
    - Guarantees bathroom narration (안전손잡이/논슬립/욕실) ALWAYS binds to a bathroom photo,
      kitchen narration (싱크대/ㄱ자 주방) ALWAYS binds to a kitchen photo, etc.
    - Prevents Before photos from leaking into After narration cuts and maximizes visual variety.
    """
    by_id = {p["id"]: p for p in catalog}
    after_pool = [p for p in catalog if p["kind"] != "before"]
    used_ids: dict[str, int] = {}
    bound: list[tuple[dict[str, Any], dict[str, Any]]] = []

    for idx, c in enumerate(cuts_data):
        cut_text = " ".join(str(c.get(k, "")) for k in ("category", "room_tag", "badge", "spec_line", "sub", "voice"))
        cut_room, cut_conf, cut_kws = classify_space_room(cut_text)
        is_before_cut = any(tok in cut_text for tok in ("시공 전", "철거 전", "체리 몰딩", "기존 주방", "비포", "BEFORE", "낡은"))
        gemini_pid = str(c.get("photo_id", "")).strip().upper()
        gemini_p = by_id.get(gemini_pid)

        best_p = None
        best_score = -10**9
        for p in catalog:
            score = 0.0
            # 1) Before vs After strict separation
            if p["kind"] == "before":
                score += 65.0 if is_before_cut else -220.0
            elif is_before_cut and idx == 0:
                score -= 10.0

            # 2) Space/room hard semantic alignment
            if cut_room != "other" and cut_conf >= 10:
                if p["room"] == cut_room:
                    score += 140.0
                elif p["room"] != "other":
                    # Hard penalty for cross-room mismatch (e.g., bathroom narration on kitchen photo!)
                    score -= 240.0
                else:
                    score -= 30.0
            elif idx == 0 and p["kind"] == "cover":
                score += 35.0

            # 3) Fine-grained feature keyword overlap (weight photo's own `alt` 5x higher than section!)
            alt_low = p["alt"].lower()
            sec_low = p["section"].lower()
            alt_overlap = sum(1 for kw in cut_kws if kw.lower() in alt_low)
            sec_only_overlap = sum(1 for kw in cut_kws if kw.lower() not in alt_low and kw.lower() in sec_low)
            score += alt_overlap * 32.0 + sec_only_overlap * 6.0

            # 4) Tie-break bonus for Gemini's explicit selection (only if no room conflict)
            if gemini_p is not None and p["id"] == gemini_p["id"]:
                score += 18.0

            # 5) Diversity penalty so we show all key rooms rather than repeating 1 photo
            reuse_cnt = used_ids.get(p["id"], 0)
            score -= reuse_cnt * 42.0

            if score > best_score:
                best_score = score
                best_p = p

        if best_p is None:
            best_p = after_pool[idx % len(after_pool)]

        if gemini_p is not None and gemini_p["id"] != best_p["id"]:
            print(
                f"  [Photo Match 자동 교정] 컷 #{idx+1} ({ROOM_TAXONOMY.get(cut_room, {}).get('label', '일반')}: '{c.get('sub', '')[:18]}') "
                f"{gemini_p['id']}({gemini_p['room_label']}:{gemini_p['filename']}) -> {best_p['id']}({best_p['room_label']}:{best_p['filename']})"
            )
        else:
            print(
                f"  [Photo Match 확인] 컷 #{idx+1} ({ROOM_TAXONOMY.get(cut_room, {}).get('label', '일반')}: '{c.get('sub', '')[:18]}') "
                f"-> {best_p['id']}({best_p['room_label']}:{best_p['filename']})"
            )

        used_ids[best_p["id"]] = used_ids.get(best_p["id"], 0) + 1
        bound.append((c, best_p))
    return bound


def generate_plan_with_gemini(project: dict[str, Any], fmt: str, n_cuts: int) -> dict[str, Any]:
    load_env()
    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"), http_options=types.HttpOptions(timeout=45_000))
    catalog = project.get("photo_catalog") or []
    photo_lines = "\n".join(
        f"- {p['id']} | [{p['kind'].upper()} / {p['room_label']}] ({p['filename']}) {p['section']} — {p['alt']}"
        for p in catalog
    )
    hiroom_extra = ""
    if fmt == "formatB_3d_hybrid":
        hiroom_extra = """
[3D 시뮬레이션 시공방법 · 단면 원리 브리핑 구조 (1일 1편 필수 고정 포맷)]
- 컷 1 (시공 원리 훅): 겉에서 안 보이는 핵심 시공 공법/마감 차이를 3초 안에 제시 (예: "벽 속 방수·졸리컷·무몰딩 마감, 실제로는 이렇게 시공됩니다!")
- 컷 2~5 (단계별 정석 시공방법 해부): 철거/하지 작업 → 방수·단열·프레임 매립 → 정밀 치수(45도 졸리컷·9mm 문선·마이너스 걸레받이 등) → 최종 마감 순으로 현장 실제 사진과 자재에 맞춰 전문가 톤으로 설명
- 컷 6 (내구성·AS 결론 & 저장 유도): 정석 공법이 10년 뒤 하자·누수·들뜸을 막는 이유 1줄 정리 + 저장/상담 유도
"""
    elif fmt == "hiroom_empathy_story":
        hiroom_extra = """
[히로움형 소비자 공감·문제제기 스토리텔링 전개 구조 (필수 적용)]
- 컷 1 (공감 훅): 소비자가 인테리어 비용 쓰고 가장 많이 후회하거나 속기 쉬운 현실 문제 제기 (예: "겉만 새집처럼 바꿨는데 1년 만에 후회하는 이유?!")
- 컷 2 (현실 반전): 실제로 놓치기 쉬운 시공 디테일·마감 함정 짚어주기
- 컷 3~5 (3단계 체크포인트): 견적·미팅 단계에서 소비자가 반드시 확인해야 할 핵심 기준 3가지를 이 현장의 실제 정품 자재·시공 사례로 설명
- 컷 6 (실전 해법 & 저장 유도): 실패 없는 정석 시공 기준 한 줄 정리 + "인테리어 앞두셨다면 저장해 두고 미팅 때 꼭 확인하세요!" 댓글 유도
"""
    prompt = f"""당신은 우진토탈하우징(@인실반) 숏폼 총괄 PD입니다.
아래 실제 시공 현장 정보와 **실제 보유 사진 목록**을 바탕으로 '{FORMAT_LABELS[fmt]}' 스타일의 숏폼 기획안(총 {n_cuts}컷)과 유튜브/인스타 복붙용 메타데이터를 순수 JSON으로 작성하세요.
{hiroom_extra}

[현장 정보]
- 제목: {project['title']}
- 지역/면적: {project['location']} {project['area']}
- 요약: {project['summary']}
- 주요 시공 포인트: {json.dumps(project['highlights'], ensure_ascii=False)}
- 적용 자재: {json.dumps(project['materials'], ensure_ascii=False)}

[실제 보유 사진 목록 (각 컷마다 반드시 가장 정확히 일치하는 photo_id를 1개 선택)]
{photo_lines}

[초엄격 화면-대사 정합성 규칙 (필수 준수)]
1. 모든 컷은 반드시 위 목록의 실제 `photo_id`(예: "P01", "P07")를 지정해야 합니다.
2. **화면과 대사가 절대 어긋나면 안 됩니다!**
   - 예: 욕실·안전손잡이·그랩바·논슬립 타일·젠다이·세면대 대사는 반드시 `[욕실]` 사진(`photo_id`)에만 작성하세요. 절대 주방이나 거실 사진에 욕실 대사를 쓰지 마세요!
   - 예: 주방·싱크대·싱크볼·냉장고장 대사는 반드시 `[주방]` 사진에만, 현관·3연동 중문은 `[현관·중문]` 사진에만, 터닝도어·발코니는 `[발코니·터닝도어]` 사진에만, 단열 창호·거실은 `[거실·창호]` 사진에만 작성하세요.
3. `[BEFORE]` 사진은 "시공 전/체리 몰딩/기존 노후 상태"를 설명하는 오프닝 컷에만 제한적으로 쓰고, 시공 완료 소개 컷에는 `[AFTER]`/`[COVER]` 사진만 사용하세요.
4. 가급적 중복 `photo_id` 없이 거실·창호 → 터닝도어/중문 → 주방 → 욕실 등 핵심 공간을 자연스러운 동선 순서대로 골고루 보여주세요.
5. `yt_description`과 모든 대사·자막에 오탈자(예: "중문으로풍과" 같은 띄어쓰기/글자 누락)가 없도록 자연스러운 한국어로 검수하세요.

[브랜드·AS 신뢰 중심 카피라이팅 규칙 (필수 준수)]
1. **불필요한 공업용 소재 약어 금지**: 일반 고객이 공감하지 못하는 기술 약어(`PET 마감`, `PP`, `PB`, `E0 등급` 등)는 음성 대사와 자막에서 절대 빼세요!
2. **정품 브랜드명과 AS 신뢰 강조**: 주방·붙박이장·맞춤가구는 소재명 대신 **'현대리바트 가구 / 리바트 주방'** 등 공식 브랜드 시공 사실을 우선 부각하세요. 창호·도배·필름도 **브랜드 정품 창호(현대L&C / LX 등)** 강점을 살리세요.
3. **부모님 집·구축 리모델링 설득 포인트**: 부모님 댁이나 구축 전체 수리 현장에서는 **"부모님들은 추후 AS 문제 때문에 믿을 수 있는 리바트 가구·브랜드 창호를 꼭 선호하신다"**는 현실적인 고객 심리를 대사 중 1~2컷에 자연스럽게 녹여 신뢰감을 높이세요.
4. **초압축 속도감 & 시청 유지율(이탈 방지) 규칙**:
   - 영상이 늘어지면 이탈자가 급증하므로, **전체 영상이 22~30초 안에 속도감 있게 끝나도록** 각 컷 대사를 **14~20자 내외(짧고 임팩트 있는 1문장)**로 압축하세요!
   - 불필요한 군더더기 서술어(`~설치해 드렸어요`, `~완벽하게 막아줍니다`, `마지막으로 ~까지 완벽하네요`)를 빼고, 핵심 팩트와 훅만 경쾌하게 전달하세요. 영어 약어(`PET`, `PVC` 등) 금지!

[출력 JSON 스키마]
{{
  "yt_title": "구독·조회수 유도형 유튜브 쇼츠 제목 (65자 이내, #shorts 포함)",
  "yt_description": "초반 125자 내 핵심 시공 키워드 배치 + 자재 리스트 + 구독 유도 + 우진토탈하우징(부산 사상구 강변대로 570 / 051-311-0141) + 해시태그 3~5개 엄격 제한(#shorts 포함 최대 5개, 매 게시물 표현·태그 변주 필수)",
  "pinned_comment": "댓글 토론 및 구독 유도용 고정 댓글 1문장",
  "cover_photo_id": "커버에 가장 적합한 대표 AFTER/COVER photo_id (예: P00)",
  "cover_line1": "커버 첫째 줄 (8~12자)",
  "cover_line2": "커버 둘째 줄 (8~12자)",
  "headline_line1": "레터박스 1줄 헤드라인 (10자 이내)",
  "headline_line2": "레터박스 2줄 헤드라인 (11자 이내, 호기심 유발)",
  "cuts": [
    {{
      "photo_id": "위 사진 목록의 정확한 ID (예: P01)",
      "room_tag": "해당 사진의 공간명 (예: 거실·창호, 발코니·터닝도어, 현관·중문, 주방, 욕실)",
      "category": "공간/품목 (예: 주방, 창호, 욕실, 거실, 중문)",
      "spec_line": "브랜드 | 핵심 자재·시공 스펙 (18자 이내)",
      "badge": "번호 배지 (예: 1. 고기밀 단열 창호)",
      "sub": "1줄 화면 자막 (16자 이내, 해당 photo_id 사진 속 내용만)",
      "voice": "해당 photo_id 사진에 보이는 시공 핵심만 짧고 임팩트 있게 전달하는 14~20자 구어체 대사 (완결 문장, 속도감 중시)"
    }}
  ]
}}"""
    for mdl in ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.5-flash"]:
        try:
            resp = client.models.generate_content(
                model=mdl, contents=prompt,
                config=types.GenerateContentConfig(temperature=0.45, response_mime_type="application/json"),
            )
            s = resp.text.strip()
            i, j = s.find("{"), s.rfind("}")
            return json.loads(s[i : j + 1])
        except Exception as e:
            print(f"[Gemini] {mdl} err: {str(e)[:100]}")
    raise RuntimeError("Gemini 기획 생성 실패")


PACE_FACTORS: dict[str, float] = {
    "slow_luxury": 0.90,
    "standard": 1.00,
    "snappy": 1.12,
    "turbo": 1.22,
}


def render_daily_short(
    project: dict[str, Any],
    fmt: str,
    out_dir: Path,
    voice_engine: str = "qwen",
    gemini_voice: str | None = None,
    file_suffix: str = "",
    voice_profile: str | None = None,
    preset_plan: dict[str, Any] | None = None,
    cloner: QwenVoiceCloner | None = None,
    single_pass: bool = True,
    video_pace: str = "standard",
    voice_emotion: str = "auto",
) -> dict[str, Any]:
    """Render 1 complete ready-to-upload Short in the winning format with strict photo-to-script semantic binding."""
    pace_factor = PACE_FACTORS.get(video_pace, 1.00)
    emotion_arg = None if (not voice_emotion or voice_emotion == "auto") else voice_emotion
    out_dir.mkdir(parents=True, exist_ok=True)
    imgs = [Path(p) for p in project["images"]]
    catalog = project.get("photo_catalog") or []
    by_id = {p["id"]: p for p in catalog}
    slug = project["slug"]
    m_py = re.search(r"(\d+평형?)", project["area"])
    area_short = m_py.group(1) if m_py else (project["area"].split("(")[-1].replace(")", "").strip() or project["area"])
    cut_audit_lines: list[str] = []

    def _pick_cover(plan_obj: dict[str, Any]) -> Path:
        cid = str(plan_obj.get("cover_photo_id", "")).strip().upper()
        if cid in by_id and by_id[cid]["kind"] != "before":
            return Path(by_id[cid]["path"])
        return imgs[0]

    if fmt == "material_lookbook":
        n_cuts = min(10, len(imgs))
        plan = generate_plan_with_gemini(project, fmt, n_cuts)
        cuts_data = plan["cuts"][:n_cuts]
        bound = verify_and_bind_cut_photos(cuts_data, catalog) if catalog else [(c, {"id": f"P{i:02d}", "path": str(imgs[i % len(imgs)]), "filename": imgs[i % len(imgs)].name, "room_label": "일반"}) for i, c in enumerate(cuts_data)]
        cover_src = _pick_cover(plan)
        scenes = [
            {"kind": "opening", "img": cover_src, "dur": 1.30, "line1": plan.get("cover_line1", f"{area_short} 리모델링"), "line2": "인테리어 자재 모음", "sub": "캡처준비!"}
        ]
        for idx, (c, p_meta) in enumerate(bound):
            cut_audit_lines.append(f"  - 컷 {idx+1}: [{p_meta['id']} / {p_meta['room_label']} / {p_meta['filename']}] <- {c.get('category', '')} | {c.get('spec_line', c.get('sub', ''))}")
            scenes.append({
                "kind": "item",
                "img": Path(p_meta["path"]),
                "dur": 1.00,
                "category": c.get("category", "시공 포인트"),
                "spec_lines": [c.get("spec_line", c.get("sub", ""))],
            })
        scenes.append({
            "kind": "ending",
            "img": Path(bound[-1][1]["path"]) if bound else imgs[-1],
            "dur": 1.40,
            "line1": "자세한 내용은 캡션을 참고해주세요",
            "sub": f"{project['location']} {area_short} · 우진토탈하우징",
        })
        tmp = Path(tempfile.mkdtemp(prefix="daily_lb_"))
        try:
            cov_bg = prepare_warm_editorial_photo(scenes[0]["img"], tmp / "cov_bg.png")
            cov_ovl = make_lookbook_overlay(tmp / "cov_ovl.png", scenes[0])
            bg_im = ImageOps.fit(Image.open(cov_bg).convert("RGB"), (WIDTH, HEIGHT), Image.Resampling.LANCZOS).convert("RGBA")
            cover_out = out_dir / "cover.png"
            Image.alpha_composite(bg_im, Image.open(cov_ovl).convert("RGBA")).convert("RGB").save(cover_out, format="PNG")

            rendered, total_dur = [], 0.0
            for i, sc in enumerate(scenes):
                ovl = make_lookbook_overlay(tmp / f"o_{i:02d}.png", sc)
                c_mp4 = tmp / f"c_{i:02d}.mp4"
                render_lookbook_cut(sc["img"], ovl, sc["dur"], c_mp4, tmp, i)
                rendered.append(c_mp4)
                total_dur += sc["dur"]
            concat_mp4 = tmp / "concat.mp4"
            concat_video_clips(rendered, concat_mp4, tmp)
            bgm_wav = synth_urban_jazz_lookbook_bgm(tmp / "bgm.wav", total_dur + 0.8, bpm=120.0)
            video_out = out_dir / f"{slug}_자재모음.mp4"
            nobgm_out = out_dir / f"{slug}_자재모음_nobgm.mp4"
            run_ffmpeg([
                "-i", str(concat_mp4), "-i", str(bgm_wav),
                "-filter_complex", f"[1:a]aresample=48000,atrim=0:{total_dur:.3f},volume=0.88,afade=t=in:st=0:d=0.15,afade=t=out:st={max(0.5, total_dur-0.8):.3f}:d=0.8[aout]",
                "-map", "0:v", "-map", "[aout]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                "-movflags", "+faststart", "-t", f"{total_dur:.3f}", str(tmp / "final.mp4"),
            ], desc="daily_lb_mux")
            shutil.copy2(tmp / "final.mp4", video_out)
            shutil.copy2(concat_mp4, nobgm_out)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    elif fmt == "luxury_hometour":
        n_cuts = min(7, len(imgs))
        plan = generate_plan_with_gemini(project, fmt, n_cuts)
        cuts_data = plan["cuts"][:n_cuts]
        bound = verify_and_bind_cut_photos(cuts_data, catalog) if catalog else [(c, {"id": f"P{i:02d}", "path": str(imgs[i % len(imgs)]), "filename": imgs[i % len(imgs)].name, "room_label": "일반"}) for i, c in enumerate(cuts_data)]
        cover_src = _pick_cover(plan)
        tmp = Path(tempfile.mkdtemp(prefix="daily_ht_"))
        try:
            cover_out = out_dir / "cover.png"
            render_hometour_cover(cover_src, cover_out, place_label=f"WOOJIN · {area_short}")
            rendered = []
            for i, (c, p_meta) in enumerate(bound):
                ch = "" if i == 0 else (c.get("category", "") or p_meta["room_label"]).upper()
                cut_audit_lines.append(f"  - 컷 {i+1}: [{p_meta['id']} / {p_meta['room_label']} / {p_meta['filename']}] <- {ch or 'OPENING'}")
                ovl = make_hometour_overlay(tmp / f"o_{i:02d}.png", is_opening=(i == 0), chapter_label=ch, subtitle_place=f"WOOJIN · {area_short}")
                c_mp4 = tmp / f"c_{i:02d}.mp4"
                staged = stage_file_ascii(Path(p_meta["path"]), tmp, f"img_{i}")
                ht_dur = round(3.3 / pace_factor, 2)
                render_ken_burns_clip(staged, c_mp4, ht_dur, motion="zoom_in" if i % 2 == 0 else "zoom_out", work_dir=tmp, header_png=ovl)
                rendered.append((c_mp4, ht_dur))
            merged = tmp / "merged.mp4"
            total_dur = xfade_concat(rendered, merged, fade_sec=0.50)
            bgm_wav = synth_luxury_hotel_bgm(tmp / "bgm.wav", total_dur + 1.5)
            video_out = out_dir / f"{slug}_홈투어.mp4"
            run_ffmpeg([
                "-i", str(merged), "-i", str(bgm_wav),
                "-filter_complex", f"[1:a]aresample=48000,atrim=0:{total_dur:.3f},volume=0.85,afade=t=in:st=0:d=0.6,afade=t=out:st={max(0.5, total_dur-1.5):.3f}:d=1.5[aout]",
                "-map", "0:v", "-map", "[aout]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                "-movflags", "+faststart", "-t", f"{total_dur:.3f}", str(tmp / "final.mp4"),
            ], desc="daily_ht_mux")
            shutil.copy2(tmp / "final.mp4", video_out)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    elif fmt == "kinetic_whip_cinema":
        # Format #7: Zero-Box Fullscreen Speed-Ramp Whip-Pan Motion-Blur Cinema (0~1.35s 3-cut flash teaser + snappy cuts!)
        n_cuts = min(6, len(imgs))
        plan = preset_plan if preset_plan is not None else generate_plan_with_gemini(project, fmt, n_cuts)
        cuts_data = plan["cuts"][:n_cuts]
        bound = verify_and_bind_cut_photos(cuts_data, catalog) if catalog else [(c, {"id": f"P{i:02d}", "path": str(imgs[i % len(imgs)]), "filename": imgs[i % len(imgs)].name, "room_label": "일반"}) for i, c in enumerate(cuts_data)]
        seen_paths: set[str] = set()
        unused_pool = [p for p in catalog if p["kind"] != "before"]
        dedup_bound: list[tuple[dict[str, Any], dict[str, Any]]] = []
        for c, pm in bound:
            if pm["path"] in seen_paths:
                alt = next((p for p in unused_pool if p["path"] not in seen_paths), pm)
                pm = alt
            seen_paths.add(pm["path"])
            dedup_bound.append((c, pm))
        bound = dedup_bound
        cover_src = _pick_cover(plan)
        tmp = Path(tempfile.mkdtemp(prefix="daily_kw_"))
        voice_audit = {}
        try:
            voice_prof = voice_profile or "ceo_main"
            scenes = []
            for i, (c, p_meta) in enumerate(bound):
                cut_audit_lines.append(
                    f"  - 컷 {i+1}: [{p_meta['id']} / {p_meta['room_label']} / {p_meta['filename']}] <- 자막: \"{c.get('sub', '')}\" | 대사: \"{c.get('voice', '')}\""
                )
                scenes.append({"id": f"s{i:02d}", "img": Path(p_meta["path"]), "photo_meta": p_meta, "voice": c.get("voice", c.get("sub", "")), **c})

            if voice_engine == "gemini":
                print(f"  [Voice Engine] Gemini 3.8 Flash TTS ({gemini_voice or 'Kore'} | 감정={voice_emotion} | 속도={video_pace} {pace_factor:.2f}x) 고속 합성 중...")
                vmap = synth_gemini_tts_voices(
                    scenes, tmp, fmt=fmt, voice_name=gemini_voice,
                    lead_pad_sec=0.04, tail_pad_sec=0.10,
                    emotion=emotion_arg, speed_factor=pace_factor,
                )
            else:
                active_cloner = cloner or QwenVoiceCloner()
                print(f"  [Voice Engine] Qwen3-TTS 원패스 화자 고정 ({voice_prof}) 합성 중...")
                vmap, voice_audit = synth_qwen_single_pass_voices(
                    active_cloner, scenes, voice_prof, tmp, lead_pad_sec=0.04, tail_pad_sec=0.10, verify_asr=True
                )

            sfx_pack = generate_sfx_pack(tmp / "sfx")
            click_wav = synth_soft_click(tmp / "click.wav")
            whoosh_wav = sfx_pack.get("whoosh", click_wav)
            impact_wav = sfx_pack.get("impact", click_wav)

            loc_parts = [p for p in project["location"].replace("부산광역시", "부산").replace("경상남도", "경남").replace("울산광역시", "울산").split() if p]
            short_loc = " ".join(loc_parts[:2]) if loc_parts else project["location"]
            bldg_tag = "구축" if ("구축" in project["title"] or "구축" in project["summary"]) else ("신축" if ("신축" in project["title"] or "신축" in project["summary"]) else "")
            site_tag = f"{short_loc} {area_short} {bldg_tag}".strip()
            hl1 = (plan.get("cover_line1") or f"{area_short} {bldg_tag} 대변신").strip()
            hl2 = (plan.get("cover_line2") or "이렇게 바뀝니다!").strip()

            cover_out = out_dir / (f"cover{file_suffix}.png" if file_suffix else "cover.png")
            render_kinetic_cover(cover_src, cover_out, hl1, hl2, site_tag=site_tag)

            before_cat = [p for p in catalog if p["kind"] == "before"]
            teaser_imgs = []
            if before_cat:
                teaser_imgs.append((Path(before_cat[0]["path"]), True, "BEFORE"))
            for p in [x for x in catalog if x["kind"] != "before"][:3]:
                if len(teaser_imgs) >= 3:
                    break
                teaser_imgs.append((Path(p["path"]), False, p["room_label"]))
            while len(teaser_imgs) < 3:
                teaser_imgs.append((cover_src, False, "AFTER"))

            seq_cuts: list[dict[str, Any]] = []
            audio_segs, sfx_events = [], []
            cursor = 0.0
            for ti, (t_img, t_bef, t_tag) in enumerate(teaser_imgs):
                tdur = 0.45
                ov_p = tmp / f"t_ov_{ti}.png"
                make_kinetic_overlay(
                    ov_p,
                    subtitle="",
                    tag_text=t_tag,
                    is_before=t_bef,
                    is_teaser=True,
                    hook_title=f"{hl1}\n{hl2}",
                )
                seq_cuts.append({
                    "img": stage_file_ascii(t_img, tmp, f"timg_{ti}"),
                    "overlay_png": ov_p,
                    "duration": tdur,
                    "transition": "flash" if ti < 2 else "whip_zoom",
                    "is_before": t_bef,
                    "motion": "push" if ti % 2 == 0 else "pull",
                })
                sfx_events.append((click_wav if ti < 2 else impact_wav, round(cursor, 3), 0.28))
                cursor = round(cursor + tdur, 3)

            whip_cycle = ["whip_left", "whip_zoom", "whip_right", "whip_up", "whip_left", "whip_zoom"]
            mot_cycle = ["push", "drift_right", "pull", "drift_left", "push", "pull"]
            extra_afters = [Path(p["path"]) for p in catalog if p["kind"] != "before" and p["path"] not in seen_paths]
            extra_idx = 0
            for i, sc in enumerate(scenes):
                mp3, vdur = vmap[sc["id"]]
                cdur = round(max(1.8, vdur + 0.03), 3)
                st = round(cursor, 3)
                audio_segs.append((mp3, st, cdur))
                ov_p = tmp / f"m_ov_{i:02d}.png"
                is_b = (sc.get("photo_meta") or {}).get("kind") == "before"
                r_tag = "BEFORE" if is_b else (sc.get("room_tag") or sc.get("photo_meta", {}).get("room_label", "AFTER"))
                make_kinetic_overlay(ov_p, subtitle=sc.get("sub", ""), tag_text=r_tag, is_before=is_b)
                staged_main = stage_file_ascii(sc["img"], tmp, f"mimg_{i}")

                # Never let a single still image linger > 3.2s! Split long voice cuts with a dynamic mid-sentence whip-zoom!
                if cdur > 3.2:
                    d1 = round(cdur * 0.50, 3)
                    d2 = round(cdur - d1, 3)
                    # Pick a fresh second angle of the EXACT SAME room only (never pull an unrelated room photo!)
                    b_img = staged_main
                    sc_room = (sc.get("photo_meta") or {}).get("room")
                    same_room_alt = next(
                        (Path(p["path"]) for p in catalog if p["kind"] != "before" and p["room"] == sc_room and p["path"] != str(sc["img"])),
                        None,
                    )
                    if same_room_alt is not None:
                        b_img = stage_file_ascii(same_room_alt, tmp, f"mimg_{i}_b")
                    elif is_b:
                        b_img = stage_file_ascii(cover_src, tmp, f"mimg_{i}_b")
                    ov_p2 = tmp / f"m_ov_{i:02d}_b.png"
                    spec_short = (sc.get("spec_line") or sc.get("sub") or "").split("|")[-1].strip()
                    make_kinetic_overlay(ov_p2, subtitle=spec_short or sc.get("sub", ""), tag_text=("AFTER" if is_b else r_tag), is_before=False)
                    sfx_events.append((whoosh_wav, round(st + d1 - 0.16, 3), 0.22))
                    if i < len(scenes) - 1:
                        sfx_events.append((whoosh_wav, round(st + cdur - 0.18, 3), 0.25))
                    seq_cuts.append({
                        "img": staged_main,
                        "overlay_png": ov_p,
                        "duration": d1,
                        "transition": "whip_zoom",
                        "is_before": is_b,
                        "motion": mot_cycle[i % len(mot_cycle)],
                    })
                    seq_cuts.append({
                        "img": b_img,
                        "overlay_png": ov_p2,
                        "duration": d2,
                        "transition": whip_cycle[i % len(whip_cycle)] if i < len(scenes) - 1 else "cut",
                        "is_before": False,
                        "motion": "pull" if mot_cycle[i % len(mot_cycle)] == "push" else "push",
                    })
                else:
                    if i < len(scenes) - 1:
                        sfx_events.append((whoosh_wav, round(st + cdur - 0.18, 3), 0.25))
                    seq_cuts.append({
                        "img": staged_main,
                        "overlay_png": ov_p,
                        "duration": cdur,
                        "transition": whip_cycle[i % len(whip_cycle)] if i < len(scenes) - 1 else "cut",
                        "is_before": is_b,
                        "motion": mot_cycle[i % len(mot_cycle)],
                    })
                cursor = round(cursor + cdur, 3)

            concat_mp4 = tmp / "kinetic_seq.mp4"
            total_dur = render_kinetic_whip_sequence(seq_cuts, concat_mp4, fps=FPS, crf=15)
            vo_wav = tmp / "voice.wav"
            build_synced_voice_track(audio_segs, total_dur, vo_wav, sfx_events=sfx_events)
            bgm_wav = synth_trendy_house_bgm(tmp / "bgm.wav", total_dur + 1.5, bpm=124.0)
            video_out = out_dir / f"{slug}_{fmt}{file_suffix}.mp4"
            mux_final(concat_mp4, vo_wav, bgm_wav, tmp / "final.mp4", total_dur, bgm_vol=0.26)
            shutil.copy2(tmp / "final.mp4", video_out)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    else:
        # Voice-driven formats: viral_story_letterbox / insilvan_vlog / fast_list_tips
        n_cuts = min(7, len(imgs))
        plan = preset_plan if preset_plan is not None else generate_plan_with_gemini(project, fmt, n_cuts)
        cuts_data = plan["cuts"][:n_cuts]
        bound = verify_and_bind_cut_photos(cuts_data, catalog) if catalog else [(c, {"id": f"P{i:02d}", "path": str(imgs[i % len(imgs)]), "filename": imgs[i % len(imgs)].name, "room_label": "일반"}) for i, c in enumerate(cuts_data)]
        cover_src = _pick_cover(plan)
        tmp = Path(tempfile.mkdtemp(prefix="daily_vo_"))
        voice_audit: dict[str, Any] = {}
        try:
            voice_prof = voice_profile or ("staff_main" if fmt == "viral_story_letterbox" else "insil_van_sig")
            scenes = []
            for i, (c, p_meta) in enumerate(bound):
                cut_audit_lines.append(
                    f"  - 컷 {i+1}: [{p_meta['id']} / {p_meta['room_label']} / {p_meta['filename']}] <- 자막: \"{c.get('sub', '')}\" | 대사: \"{c.get('voice', '')}\""
                )
                scenes.append({"id": f"s{i:02d}", "img": Path(p_meta["path"]), "photo_meta": p_meta, "voice": c.get("voice", c.get("sub", "")), **c})
            if voice_engine == "gemini":
                print(f"  [Voice Engine] Gemini 3.8 Flash TTS ({gemini_voice or 'Kore'} | 감정={voice_emotion} | 속도={video_pace} {pace_factor:.2f}x) 고속 합성 중...")
                vmap = synth_gemini_tts_voices(
                    scenes, tmp, fmt=fmt, voice_name=gemini_voice,
                    lead_pad_sec=0.06, tail_pad_sec=0.16,
                    emotion=emotion_arg, speed_factor=pace_factor,
                )
            else:
                active_cloner = cloner or QwenVoiceCloner()
                if single_pass:
                    print(f"  [Voice Engine] Qwen3-TTS 원패스 화자 고정 ({voice_prof}) 합성 중...")
                    vmap, voice_audit = synth_qwen_single_pass_voices(
                        active_cloner, scenes, voice_prof, tmp, lead_pad_sec=0.06, tail_pad_sec=0.16, verify_asr=True
                    )
                else:
                    vmap = synth_uncut_voices(active_cloner, scenes, voice_prof, tmp, voice_speed=1.00, lead_pad_sec=0.08, tail_pad_sec=0.20, verify_asr=True)
            sfx_pack = generate_sfx_pack(tmp / "sfx")
            click_wav = synth_soft_click(tmp / "click.wav")
            snap_wav = synth_snap_sfx(tmp / "snap.wav", kind="snap")

            cover_out = out_dir / (f"cover{file_suffix}.png" if file_suffix else "cover.png")
            before_catalog = [p for p in catalog if p["kind"] == "before"]
            primary_before = Path(before_catalog[0]["path"]) if before_catalog else None

            # Clean dynamic top-left site tag for headers (never hardcoded to another site!)
            loc_parts = [p for p in project["location"].replace("부산광역시", "부산").replace("경상남도", "경남").replace("울산광역시", "울산").split() if p]
            short_loc = " ".join(loc_parts[:2]) if loc_parts else project["location"]
            bldg_tag = "구축" if ("구축" in project["title"] or "구축" in project["summary"]) else ("신축" if ("신축" in project["title"] or "신축" in project["summary"]) else "")
            site_tag = f"{short_loc} · {area_short} {bldg_tag}".strip(" ·")
            hl1 = (plan.get("headline_line1") or f"{area_short} {bldg_tag} 리모델링,".replace("  ", " ")).strip()
            hl2 = (plan.get("headline_line2") or "이렇게 바꿨더니?!").strip()

            if fmt == "before_after_split_reveal":
                render_split_reveal_cover(
                    cover_src,
                    cover_out,
                    plan.get("cover_line1", hl1),
                    plan.get("cover_line2", hl2),
                    site_label=site_tag,
                    before_img=primary_before,
                )
            else:
                render_reels_cover(cover_src, cover_out, plan.get("cover_line1", project["area"]), plan.get("cover_line2", "리모델링 완성!"))

            # For Format #7 split_reveal, pair real Before photos on matching rooms (and opening) for golden curtain wipe
            used_before_paths: set[str] = set()
            cursor, audio_segs, sfx_events, rendered = 0.0, [], [], []
            for i, sc in enumerate(scenes):
                mp3, vdur = vmap[sc["id"]]
                cdur = round(max(2.1 if fmt == "before_after_split_reveal" else 1.7, vdur + 0.04), 3)
                st, en = round(cursor, 3), round(cursor + cdur, 3)
                audio_segs.append((mp3, st, cdur))
                if fmt == "fast_list_tips" and i >= 1:
                    sfx_events.append((click_wav, st, 0.22))
                elif fmt == "insilvan_vlog" and i in (0, 2, 4):
                    sfx_events.append((snap_wav, st, 0.22))
                elif fmt == "viral_story_letterbox" and i in (0, 2, 4, 6):
                    sfx_events.append((sfx_pack["impact"] if i == 0 else click_wav, st, 0.22))

                ovl_p = tmp / f"ovl_{i:02d}.png"
                if fmt == "before_after_split_reveal":
                    spec_txt = sc.get("spec_line") or f"{site_tag} · 직영 시공"
                    brand_lbl = "현대리바트" if "리바트" in (spec_txt + sc.get("voice", "")) else (
                        "현대L&C" if ("보닥" in spec_txt or "창호" in spec_txt or "현대" in spec_txt) else "우진 직영"
                    )
                    make_split_reveal_overlay(
                        ovl_p,
                        cut_index=i,
                        total_cuts=len(scenes),
                        site_label=site_tag,
                        room_tag=sc.get("room_tag") or sc.get("photo_meta", {}).get("room_label", "시공 포인트"),
                        headline=sc.get("sub", ""),
                        spec_note=spec_txt,
                        brand_badge=brand_lbl,
                    )
                elif fmt == "fast_list_tips":
                    make_style4_overlay(ovl_p, sc.get("badge", f"{i+1}. {sc.get('category', '')}"), sc.get("sub", ""))
                elif fmt == "hiroom_empathy_story":
                    make_style3_overlay(ovl_p, sc.get("sub", ""), site_tag=f"소비자 필독 체크 · {site_tag}", headline_line1=hl1, headline_line2=hl2)
                elif fmt == "viral_story_letterbox":
                    make_style3_overlay(ovl_p, sc.get("sub", ""), site_tag=site_tag, headline_line1=hl1, headline_line2=hl2)
                else:
                    make_insilvan_v2_overlay(ovl_p, [sc.get("sub", "")], stamp=sc.get("category", "").upper() if i in (0, 2, 4) else "")

                staged = stage_file_ascii(sc["img"], tmp, f"img_{i}")
                c_mp4 = tmp / f"c_{i:02d}.mp4"
                mot = "zoom_in" if i % 2 == 0 else "zoom_out"
                if fmt == "before_after_split_reveal":
                    # Find a real Before photo matching this cut's room (or opening before->cover wipe!)
                    pair_before: Path | None = None
                    sc_after = staged
                    sc_meta = sc.get("photo_meta") or {}
                    if sc_meta.get("kind") == "before":
                        # If Gemini picked a Before photo for cut 0, wipe it into cover/matching After photo!
                        pair_before = staged
                        alt_after = next((Path(p["path"]) for p in catalog if p["kind"] != "before" and p["room"] == sc_meta.get("room")), cover_src)
                        sc_after = stage_file_ascii(alt_after, tmp, f"img_{i}_aft")
                        used_before_paths.add(str(sc_meta.get("path", "")))
                    else:
                        cand_b = next(
                            (p for p in before_catalog if p["path"] not in used_before_paths and p["room"] == sc_meta.get("room")),
                            before_catalog[0] if (i == 0 and before_catalog and before_catalog[0]["path"] not in used_before_paths) else None,
                        )
                        if cand_b is not None:
                            pair_before = stage_file_ascii(Path(cand_b["path"]), tmp, f"img_{i}_bef")
                            used_before_paths.add(cand_b["path"])
                    if pair_before is not None:
                        sfx_events.append((sfx_pack.get("whoosh", click_wav), round(st + cdur * 0.16, 3), 0.24))
                    elif i >= 1:
                        sfx_events.append((click_wav, st, 0.18))
                    render_split_reveal_cut(
                        after_img=sc_after,
                        out_mp4=c_mp4,
                        duration_sec=cdur,
                        overlay_png=ovl_p,
                        before_img=pair_before,
                        motion=mot,
                        fps=FPS,
                    )
                elif fmt in ("viral_story_letterbox", "hiroom_empathy_story"):
                    render_subpixel_motion_clip(
                        src_img=staged,
                        out_mp4=c_mp4,
                        duration_sec=cdur,
                        motion=mot,
                        out_w=WIDTH,
                        out_h=880,
                        zoom_amount=0.075,
                        fit_crop=True,
                        pad_to=(WIDTH, HEIGHT),
                        pad_y=520,
                        header_png=ovl_p,
                        crf=15,
                    )
                else:
                    render_ken_burns_clip(staged, c_mp4, cdur, motion=mot, work_dir=tmp, header_png=ovl_p, zoom_amount=0.075)
                rendered.append(c_mp4)
                cursor = en

            total_dur = round(cursor, 3)
            concat_mp4 = tmp / "concat.mp4"
            concat_video_clips(rendered, concat_mp4, tmp)
            vo_wav = tmp / "voice.wav"
            build_synced_voice_track(audio_segs, total_dur, vo_wav, sfx_events=sfx_events)
            if fmt == "before_after_split_reveal":
                bgm_wav = synth_architectural_reveal_bgm(tmp / "bgm.wav", total_dur + 1.5, bpm=106.0)
            elif fmt == "viral_story_letterbox":
                bgm_wav = synth_punchy_story_bgm(tmp / "bgm.wav", total_dur + 1.5)
            elif fmt == "fast_list_tips":
                bgm_wav = synth_soft_lofi_tips_bgm(tmp / "bgm.wav", total_dur + 1.5)
            else:
                bgm_wav = synth_cute_vlog_bgm(tmp / "bgm.wav", total_dur + 1.5)

            video_out = out_dir / f"{slug}_{fmt}{file_suffix}.mp4"
            mux_final(concat_mp4, vo_wav, bgm_wav, tmp / "final.mp4", total_dur, bgm_vol=0.22)
            shutil.copy2(tmp / "final.mp4", video_out)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    # Automated mathematical Zero-Jitter quality check on the rendered MP4
    jitter_audit = verify_zero_jitter(video_out)
    print(f"  [Zero-Jitter 검수] ok={jitter_audit['ok']} | max_osc={jitter_audit['max_osc']} (기준 <= {jitter_audit['threshold_osc']})")

    # Enforce SNS Safety Rules v2026.12 hashtag hygiene (<= 5 hashtags max, including #shorts)
    # and run the unified Woojin quality gate (7 typos, legacy Dongnae strip, UTM footer, SEO warnings).
    from sns_safety_guard import enforce_hashtag_hygiene, run_youtube_quality_gate
    raw_title = plan.get("yt_title", project["title"])
    raw_desc = plan.get("yt_description", project["summary"])
    clean_desc, kept_hashtags = enforce_hashtag_hygiene(raw_desc, platform="youtube", max_tags=5, require_shorts_tag=True)
    qg = run_youtube_quality_gate(raw_title, clean_desc, slug=slug)
    clean_title = qg["title"]
    clean_desc = qg["description"]
    plan["yt_title"] = clean_title
    plan["yt_description"] = clean_desc

    # Save copy-paste metadata + cut-by-cut photo-script audit log
    audit_block = "\n[컷별 화면-대사 정합성 검수]\n" + "\n".join(cut_audit_lines) + "\n" if cut_audit_lines else ""
    jitter_line = f"[무흔들림(Zero-Jitter) 검수] {'PASS' if jitter_audit['ok'] else 'CHECK'} (max_osc={jitter_audit['max_osc']})\n"
    safety_line = f"[안전 규칙 v2026.12 검수] 해시태그 {len(kept_hashtags)}개(상한 5개) · 공식 API 비공개 예약(6~24h) 전용\n"
    qg_line = (
        f"[공통 품질 게이트 검수] PASS | 오타교정 {len(qg['typo_fixes'])}건"
        f"{(' (' + ', '.join(qg['typo_fixes']) + ')') if qg['typo_fixes'] else ''} · "
        f"구문구제거 {len(qg['legacy_removed'])}건 · 경고 {len(qg['warnings'])}건"
        f"{(' [' + ' / '.join(qg['warnings']) + ']') if qg['warnings'] else ''}\n"
    )
    meta_out = out_dir / (f"upload_info{file_suffix}.txt" if file_suffix else "upload_info.txt")
    pfit = get_format_platform_fit(fmt)
    plabel = PLATFORM_FIT_LABELS.get(pfit, "📺 유튜브 적합")
    meta_out.write_text(
        "========================================================\n"
        f"우진토탈하우징 일일 자동 생성 쇼츠 ({FORMAT_LABELS[fmt]})\n"
        "========================================================\n\n"
        f"[영상 파일] {video_out}\n"
        f"[커버 파일] {cover_out}\n"
        f"[영상 길이] {total_dur:.1f}초\n"
        f"[채널 적합도] {plabel} ({pfit})\n"
        f"[배포 채널] {channel_targets_label(fmt)}\n"
        f"{jitter_line}"
        f"{safety_line}"
        f"{qg_line}\n"
        f"[유튜브 추천 제목]\n{clean_title}\n\n"
        f"[유튜브 설명란 / 인스타 캡션]\n{clean_desc}\n\n"
        f"[구독 유도 고정 댓글]\n{plan.get('pinned_comment', '')}\n"
        f"{audit_block}",
        encoding="utf-8",
    )
    return {
        "slug": slug,
        "title": project["title"],
        "format": fmt,
        "platform_fit": pfit,
        "platform_label": plabel,
        "video": str(video_out),
        "cover": str(cover_out),
        "meta": str(meta_out),
        "duration_sec": round(total_dur, 1),
        "voice_audit": locals().get("voice_audit", {}),
        "jitter_audit": jitter_audit,
    }


def _load_yt_queue(queue_path: Path = YT_QUEUE_PATH) -> list[dict[str, Any]]:
    if not queue_path.exists():
        return []
    try:
        raw = json.loads(queue_path.read_text(encoding="utf-8-sig"))
        return raw if isinstance(raw, list) else []
    except Exception:
        return []


def _save_yt_queue(items: list[dict[str, Any]], queue_path: Path = YT_QUEUE_PATH) -> None:
    queue_path.parent.mkdir(parents=True, exist_ok=True)
    queue_path.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")


def enqueue_youtube_upload(
    *,
    video_file: Path,
    meta_file: Path,
    slug: str,
    fmt: str,
    title: str,
    slot_index: int,
    scheduled_upload_kst: dt.datetime,
    publish_at_kst: dt.datetime,
    contains_synthetic_media: bool = True,
    queue_path: Path = YT_QUEUE_PATH,
    allow_duplicate: bool = False,
) -> dict[str, Any]:
    """Queue a YouTube Data API v3 upload with >= 3h spacing and unified duplicate upload blocking (Rule #1)."""
    from sns_safety_guard import KST, check_duplicate_upload

    q = _load_yt_queue(queue_path)
    video_str = str(video_file)
    for existing in q:
        if existing.get("video") == video_str and existing.get("status") in ("pending", "done"):
            return existing

    dup_res = (
        {"blocked": False, "reason": ""}
        if allow_duplicate
        else check_duplicate_upload(
            platform="youtube",
            slug=slug,
            video_path=video_file,
            title=title,
            yt_queue_path=queue_path,
        )
    )
    now_kst_iso = dt.datetime.now(KST).isoformat()
    entry = {
        "id": f"ytq_{dt.datetime.now().strftime('%Y%m%d%H%M%S')}_{slot_index}_{slug[:18]}",
        "slug": slug,
        "format": fmt,
        "title": title,
        "video": video_str,
        "meta": str(meta_file),
        "slot_index": slot_index,
        "contains_synthetic_media": bool(contains_synthetic_media),
        "scheduled_upload_kst": scheduled_upload_kst.isoformat(),
        "scheduled_upload_utc": scheduled_upload_kst.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "publish_at_kst": publish_at_kst.isoformat(),
        "publish_at_utc": publish_at_kst.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "status": "blocked_duplicate" if dup_res.get("blocked") else "pending",
        "block_reason": dup_res.get("reason", "") if dup_res.get("blocked") else "",
        "blocked_at": now_kst_iso if dup_res.get("blocked") else "",
        "created_at": now_kst_iso,
    }
    q.append(entry)
    _save_yt_queue(q, queue_path)
    return entry


def process_youtube_upload_queue(
    *,
    queue_path: Path = YT_QUEUE_PATH,
    produced_path: Path = PRODUCED_PATH,
    now_utc: dt.datetime | None = None,
) -> list[dict[str, Any]]:
    """
    Dispatch due items from `yt_upload_queue.json` strictly via official YouTube Data API v3.
    Enforces Rule #1: min 3h spacing between consecutive uploads, private + 6~24h publishAt,
    and updates `produced_history.json` with the live `video_id` & `url` upon completion.
    """
    from sns_safety_guard import (
        DEFAULT_STATE_PATH,
        KST,
        SafetyBlockError,
        check_duplicate_upload,
        load_safety_state,
        precheck_youtube_upload,
        save_safety_state,
    )
    from youtube_uploader import parse_meta_txt, upload_video

    q = _load_yt_queue(queue_path)
    if not q:
        return []
    now = now_utc or dt.datetime.now(dt.timezone.utc)
    processed: list[dict[str, Any]] = []
    dirty = False

    for entry in q:
        if entry.get("status") != "pending":
            continue
        due_raw = entry.get("scheduled_upload_utc") or entry.get("scheduled_upload_kst")
        if not due_raw:
            continue
        try:
            due_dt = dt.datetime.fromisoformat(str(due_raw).replace("Z", "+00:00")).astimezone(dt.timezone.utc)
        except Exception:
            continue
        if now < due_dt:
            continue

        video_p = Path(entry["video"])
        meta_p = Path(entry.get("meta") or "")
        if not video_p.exists():
            entry["status"] = "failed"
            entry["error"] = f"영상 파일 없음: {video_p}"
            dirty = True
            processed.append({"id": entry.get("id"), "status": "failed", "error": entry["error"]})
            continue

        # 0) Unified duplicate guard BEFORE hitting YouTube API (catches sites uploaded manually while queued!)
        meta_d = parse_meta_txt(meta_p) if meta_p.exists() else {}
        eff_title = meta_d.get("title") or entry.get("title") or video_p.stem
        eff_desc = meta_d.get("description") or entry.get("title") or ""
        dup_chk = check_duplicate_upload(
            platform="youtube",
            slug=entry.get("slug") or "",
            video_path=video_p,
            title=eff_title,
            description=eff_desc,
            yt_queue_path=queue_path,
            produced_path=produced_path,
            exclude_queue_id=str(entry.get("id") or ""),
            now_utc=now,
        )
        if dup_chk["blocked"]:
            entry["status"] = "blocked_duplicate"
            entry["block_reason"] = dup_chk["reason"]
            entry["blocked_at"] = now.astimezone(KST).isoformat()
            dirty = True
            try:
                st_log = load_safety_state(DEFAULT_STATE_PATH)
                st_log.setdefault("audit_log", []).append({
                    "ts_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "platform": "youtube",
                    "event": "queue_duplicate_blocked",
                    "detail": f"id={entry.get('id')} slug={entry.get('slug')} | {dup_chk['reason']}"[:240],
                })
                save_safety_state(st_log, DEFAULT_STATE_PATH)
            except Exception:
                pass
            processed.append({"id": entry.get("id"), "status": "blocked_duplicate", "reason": dup_chk["reason"]})
            continue

        # Check Rule #1 safety gate first (spacing / quota / circuit breaker)
        try:
            st = load_safety_state(DEFAULT_STATE_PATH)
            precheck_youtube_upload(st, now_utc=now)
        except SafetyBlockError as se:
            # Spacing not yet reached or quota paused -> keep pending for next scheduler tick!
            entry["last_check_note"] = str(se)[:180]
            entry["last_checked_at"] = now.astimezone(KST).isoformat()
            dirty = True
            processed.append({"id": entry.get("id"), "status": "deferred", "reason": str(se)[:180]})
            break

        try:
            up_res = upload_video(
                video_file=video_p,
                title=eff_title,
                description=eff_desc,
                tags=meta_d.get("tags") or [],
                comment_text=meta_d.get("comment") or "",
                publish_at=entry.get("publish_at_utc"),
                slug=entry.get("slug") or "",
                slot_index=int(entry.get("slot_index") or 0),
                contains_synthetic_media=bool(entry.get("contains_synthetic_media", True)),
                has_paid_product_placement=False,
                exclude_queue_id=str(entry.get("id") or ""),
            )
            entry["status"] = "done"
            entry["uploaded_at"] = now.astimezone(KST).isoformat()
            entry["video_id"] = up_res.get("video_id", "")
            entry["url"] = up_res.get("url", "")
            entry["publish_at_utc"] = up_res.get("publish_at_utc", entry.get("publish_at_utc"))
            entry["publish_at_kst"] = up_res.get("publish_at_kst", entry.get("publish_at_kst"))
            dirty = True
            processed.append({"id": entry.get("id"), "status": "done", "video_id": entry["video_id"], "url": entry["url"]})

            # Back-propagate live YouTube video_id & URL into produced_history.json for viewer-reaction tracking!
            if produced_path.exists():
                try:
                    prod = json.loads(produced_path.read_text(encoding="utf-8-sig"))
                    if isinstance(prod, list):
                        for item in prod:
                            if item.get("video") == str(video_p):
                                item["upload"] = {
                                    "engine": "youtube_data_api_v3",
                                    "video_id": entry["video_id"],
                                    "url": entry["url"],
                                    "visibility": f"private -> scheduled {entry['publish_at_kst']}",
                                    "publish_at_utc": entry["publish_at_utc"],
                                    "publish_at_kst": entry["publish_at_kst"],
                                }
                        produced_path.write_text(json.dumps(prod, ensure_ascii=False, indent=2), encoding="utf-8")
                except Exception:
                    pass
            # Upload at most 1 queued YouTube video per tick to strictly guarantee >=3h spacing!
            break
        except Exception as exc:
            entry["last_check_note"] = str(exc)[:180]
            entry["last_checked_at"] = now.astimezone(KST).isoformat()
            if "연속 간격" not in str(exc) and "quota" not in str(exc).lower():
                entry["status"] = "failed"
                entry["error"] = str(exc)[:180]
            dirty = True
            processed.append({"id": entry.get("id"), "status": entry["status"], "error": str(exc)[:180]})
            break

    if dirty:
        _save_yt_queue(q, queue_path)
    return processed


def main() -> None:
    parser = argparse.ArgumentParser(description="우진토탈하우징 일일 유튜브 반응 분석 & 쇼츠 자동 생성기")
    parser.add_argument("--mode", choices=["analyze", "full"], default="full")
    parser.add_argument("--count", type=int, default=3, help="생성할 쇼츠 편수 (기본 3 — 매일 다양한 3포맷)")
    parser.add_argument(
        "--voice-engine",
        choices=["auto", "qwen", "gemini"],
        default="auto",
        help="음성 엔진 (auto=B안 Gemini 3.8 + C-1안 대표님 목소리 듀얼, qwen=로컬, gemini=Gemini 3.8)",
    )
    parser.add_argument("--voice-profile", default="ceo_main", help="로컬 Qwen3-TTS 음성 프로필 (기본 ceo_main=C-1안 대표님 목소리)")
    parser.add_argument("--gemini-voice", default="Kore", help="Gemini 3.8 TTS 음성명 또는 voice_... ID (기본 Kore=B안)")
    parser.add_argument("--auto-upload", action="store_true", help="생성 완료 후 공식 API(YouTube Data API v3 + Instagram Graph API)로 안전 비공개 예약(6~24h 지터) 발행")
    parser.add_argument("--upload-engine", choices=["api"], default="api", help="업로드 엔진 (규칙 v2026.12: 공식 API 전용, 브라우저 RPA 영구 금지)")
    parser.add_argument("--process-yt-queue", action="store_true", help="3시간 안전 간격이 도래한 유튜브 예약 업로드 큐 처리")
    parser.add_argument("--process-ig-queue", action="store_true", help="교차 시차(+2~4h)가 도래한 인스타 릴스 예약 큐 처리")
    parser.add_argument("--format", default=None, help="특정 포맷 강제 지정 (16대 전체 포맷 지원, 미구현 파생 포맷은 최적 엔진으로 자동 매핑)")
    parser.add_argument("--slug", default=None, help="특정 현장 slug 강제 지정 (예: busan-sasang-lucky-jurye-28py-remodeling)")
    parser.add_argument(
        "--selection-mode",
        choices=["studio_random", "ranking"],
        default="studio_random",
        help="3편 선정 방식 (기본 studio_random=숏츠 제작 스튜디오 랜덤 서로 다른 3개 현장 × 3개 포맷, ranking=유튜브 1위 순환)",
    )
    parser.add_argument(
        "--platform-target",
        choices=["balanced", "instagram", "youtube", "both", "all"],
        default="balanced",
        help="자동 생성 채널 적합도 편성 (기본 balanced=인스타1+유튜브1+모두1 균형, instagram/youtube/both/all)",
    )
    parser.add_argument("--video-pace", default=None, choices=list(PACE_FACTORS.keys()), help="영상 속도/호흡 템포 (생략 시 포맷 기본값 자동 적용)")
    parser.add_argument("--voice-emotion", default=None, help="목소리 감정/말투 (생략 시 포맷 기본값 자동 적용)")
    args = parser.parse_args()

    from sns_safety_guard import (
        DEFAULT_STATE_PATH,
        KST,
        compute_safe_youtube_publish_at,
        evaluate_youtube_early_warning,
        load_safety_state,
        save_safety_state,
    )
    from instagram_graph_uploader import IG_QUEUE_PATH, enqueue_instagram_reel, process_instagram_queue

    if args.process_yt_queue or args.process_ig_queue:
        if args.process_yt_queue:
            ytq_res = process_youtube_upload_queue()
            print(f"[유튜브 3시간 간격 업로드 큐 처리 완료] {len(ytq_res)}건 처리")
            for r in ytq_res:
                print(f"  - {r}")
        if args.process_ig_queue:
            q_res = process_instagram_queue()
            print(f"[인스타 교차 발행 큐 처리 완료] {len(q_res)}건 처리")
            for r in q_res:
                print(f"  - {r}")
        if args.mode == "analyze":
            return

    # Normalize extended 16-format IDs from Control Center into core render engines
    FORMAT_ALIAS_MAP = {
        "luxury_detail_macro_16s": "luxury_hometour",
        "before_after_detail_loop": "luxury_hometour",
        "volka_15s_3d_asmr": "luxury_hometour",
        "regret_top2_hook": "hiroom_empathy_story",
        "pro_trade_step_breakdown": "fast_list_tips",
        "magazine_editorial": "insilvan_vlog",
        "blueprint_3d_loop": "insilvan_vlog",
        "blender3d_real_100x": "insilvan_vlog",
        "physics_ab_3d_loop": "fast_list_tips",
    }
    if args.format and args.format not in ALL_AUTOPILOT_FORMATS:
        mapped_fmt = FORMAT_ALIAS_MAP.get(args.format, "insilvan_vlog")
        print(f"  [포맷 매핑] 요청 포맷 '{args.format}' → 실사 렌더 엔진 '{mapped_fmt}'으로 자동 적용")
        args.format = mapped_fmt

    today = dt.date.today().isoformat()
    ensure_local_voices_from_drive()
    day_dir = REPORTS_ROOT / today
    day_dir.mkdir(parents=True, exist_ok=True)

    # For direct single-site renders from Control Center (--slug + --format), skip slow yt-dlp scrape
    if args.mode == "full" and args.slug and args.format and int(args.count or 1) == 1:
        print(f"[1/3] 단건 지정 렌더링({args.slug} × {args.format}) — 실시간 통계 스크래핑 생략 후 바로 제작 시작")
        stats = []
        if HISTORY_PATH.exists():
            try:
                _h = json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
                if isinstance(_h, dict) and _h:
                    stats = _h.get(sorted(_h.keys())[-1]) or []
            except Exception:
                stats = []
    else:
        print(f"[1/3] @인실반 유튜브 쇼츠 실시간 조회수·반응 수집 중 ({today})...")
        stats = fetch_channel_shorts_stats(max_items=12)

    # Evaluate 48h 0-impression early warning (SNS Safety Rules v2026.12 Section 4)
    safety_state = load_safety_state(DEFAULT_STATE_PATH)
    yt_metrics_for_guard = []
    for s in stats:
        ud = str(s.get("upload_date") or "")
        if len(ud) == 8 and ud.isdigit():
            pub_iso = f"{ud[:4]}-{ud[4:6]}-{ud[6:8]}T00:00:00Z"
            yt_metrics_for_guard.append({
                "id": s.get("id"),
                "published_at_utc": pub_iso,
                "engaged_views": int(s.get("views", 0) or 0),
                "shorts_feed_impressions": int(s.get("views", 0) or 0),
            })
    early_warn = evaluate_youtube_early_warning(safety_state, yt_metrics_for_guard)
    save_safety_state(safety_state, DEFAULT_STATE_PATH)
    if early_warn.get("triggered"):
        print(f"  [조기 경보 발동] {early_warn['reason']}")

    prev_hist = json.loads(HISTORY_PATH.read_text(encoding="utf-8")) if HISTORY_PATH.exists() else {}
    prev_dates = sorted([k for k in prev_hist.keys() if k < today])
    prev_map = {x["id"]: x for x in prev_hist[prev_dates[-1]]} if prev_dates else {}

    for s in stats:
        old = prev_map.get(s["id"])
        s["views_delta"] = s["views"] - int(old["views"]) if old else 0
        s["likes_delta"] = s["likes"] - int(old["likes"]) if old else 0

    prev_hist[today] = stats
    HISTORY_PATH.write_text(json.dumps(prev_hist, ensure_ascii=False, indent=2), encoding="utf-8")

    # Rank formats by average engagement score + recent growth
    by_fmt: dict[str, list[dict[str, Any]]] = {}
    for s in stats:
        by_fmt.setdefault(s["format"], []).append(s)

    fmt_ranking = []
    for f, items in by_fmt.items():
        avg_score = round(sum(x["score"] + x["views_delta"] * 2.0 for x in items) / len(items), 1)
        avg_views = round(sum(int(x.get("views", 0) or 0) for x in items) / len(items), 1)
        top_v = max(items, key=lambda x: x["views"])
        fmt_ranking.append({
            "format": f,
            "label": FORMAT_LABELS.get(f, f),
            "count": len(items),
            "max_views": int(top_v.get("views", 0) or 0),
            "avg_views": avg_views,
            "avg_score": avg_score,
            "top_video": top_v,
        })
    fmt_ranking.sort(key=lambda x: (x["max_views"], x["avg_views"], x["avg_score"]), reverse=True)

    winner_fmt = fmt_ranking[0]["format"] if fmt_ranking else "insilvan_vlog"
    print(f"[2/3] 오늘의 조회수 1위 포맷: {winner_fmt} ({FORMAT_LABELS.get(winner_fmt)})")
    for r in fmt_ranking:
        print(
            f"      - {r['format']:22s} | 최고 조회수 {r['max_views']:5,d} | 평균 {r['avg_views']:6.1f} | "
            f"반응점수 {r['avg_score']:7.1f} ({r['top_video']['title'][:26]})"
        )

    produced = json.loads(PRODUCED_PATH.read_text(encoding="utf-8")) if PRODUCED_PATH.exists() else []
    generated_items = []
    if args.mode == "full":
        print("[#1 최우선 규칙] SNS Automation Safety Rules v2026.12 적용 (공식 API 전용 · 비공개 6~24h 지터 예약 · 3시간 간격 큐 · Circuit Breaker)")
        if args.selection_mode == "studio_random":
            daily_slots = pick_studio_random_slots(
                count=max(1, args.count),
                produced=produced,
                voice_engine=args.voice_engine,
                gemini_voice=args.gemini_voice if args.voice_engine == "gemini" else None,
                voice_profile=args.voice_profile,
                platform_target=args.platform_target,
            )
            mix_desc = ", ".join(f"{s['platform_label']}({s['format']})" for s in daily_slots)
            print(f"[스튜디오 랜덤 {len(daily_slots)}편 · {args.platform_target}] 편성 완료: {mix_desc}")
        else:
            daily_slots = pick_daily_slots(
                fmt_ranking,
                count=max(1, args.count),
                produced=produced,
                voice_engine=args.voice_engine,
                gemini_voice=args.gemini_voice,
                voice_profile=args.voice_profile,
                platform_target=args.platform_target,
            )
            rank_desc = ", ".join(
                f"{s.get('views_rank', i+1)}위 {s['format']}({s.get('live_top_views', 0):,}회·{s.get('platform_label', '')})"
                for i, s in enumerate(daily_slots)
            )
            print(f"[조회수순 랭킹 {len(daily_slots)}편 · {args.platform_target}] 편성 완료: {rank_desc}")
        used_today_slugs: set[str] = set()
        shared_cloner: QwenVoiceCloner | None = None
        ig_queued_today = 0
        last_ig_scheduled_kst: dt.datetime | None = None
        for idx, slot in enumerate(daily_slots):
            use_fmt = args.format if (args.format and idx == 0) else slot["format"]
            if args.slug and idx == 0:
                md_p = PROJECTS_MD_DIR / f"{args.slug}.md"
                proj = parse_project_md(md_p) if md_p.exists() else None
                if not proj:
                    raise FileNotFoundError(f"지정된 현장 프로젝트가 없습니다: {md_p}")
            else:
                proj = pick_next_project(
                    use_fmt,
                    produced,
                    exclude_slugs=used_today_slugs,
                    randomized=(args.selection_mode == "studio_random"),
                )
            used_today_slugs.add(proj["slug"])
            slot_pace = args.video_pace or slot.get("video_pace") or "standard"
            slot_emotion = args.voice_emotion or slot.get("voice_emotion") or "auto"
            print(
                f"[3/3] 자동 생성 ({idx+1}/{len(daily_slots)}): "
                f"[{proj['slug']}] × [{use_fmt}] × [{slot['voice_label']}] (속도={slot_pace}, 감정={slot_emotion}) 렌더링 중..."
            )
            if slot["voice_engine"] == "qwen" and shared_cloner is None:
                try:
                    shared_cloner = QwenVoiceCloner()
                except Exception as q_err:
                    fallback_voice = "Charon" if use_fmt in ("hiroom_empathy_story", "viral_story_letterbox", "magazine_editorial") else (args.gemini_voice or "Kore")
                    print(f"  [Voice Fallback] 로컬 Qwen3-TTS 미설치/불가 ({q_err}) -> Gemini 3.8 Flash TTS ({fallback_voice}) 자동 전환")
                    slot["voice_engine"] = "gemini"
                    slot["gemini_voice"] = fallback_voice
                    slot["voice_profile"] = None
                    slot["voice_label"] = f"B안 Gemini 3.8 ({fallback_voice} · 자동전환)"
                    slot["file_suffix"] = "_B안_gemini38"
            out_sub = day_dir / f"{proj['slug']}_{use_fmt}"
            res = render_daily_short(
                proj,
                use_fmt,
                out_sub,
                voice_engine=slot["voice_engine"] if slot["voice_engine"] != "none" else "gemini",
                gemini_voice=slot["gemini_voice"],
                voice_profile=slot["voice_profile"],
                file_suffix=slot["file_suffix"],
                cloner=shared_cloner if slot["voice_engine"] == "qwen" else None,
                single_pass=True,
                video_pace=slot_pace,
                voice_emotion=slot_emotion,
            )
            res["date"] = today
            res["voice_label"] = slot["voice_label"]
            res["selection_mode"] = args.selection_mode
            res["views_rank"] = slot.get("views_rank", idx + 1)
            res["live_top_views_basis"] = slot.get("live_top_views", 0)

            # Official API-Only Auto-Upload (Rule #1):
            #   - Slot 0 uploads immediately via YouTube Data API v3 (private + 6~24h jittered publishAt)
            #   - Slot 1+ are queued into yt_upload_queue.json with >= 3h 15m jittered spacing so consecutive
            #     YouTube API calls NEVER violate the 3~6h spacing guard, and APScheduler dispatches them cleanly!
            #   - Instagram Graph API deferred +2~4h queue for allowed formats ONLY (max 2/day, >=4.5h spacing)
            # If slot 0 already uploaded today (e.g. partial retry), queue instead of violating 3h spacing!
            from sns_safety_guard import precheck_youtube_upload, SafetyBlockError as _SafetyBlockError
            can_upload_now = (idx == 0)
            if args.auto_upload and can_upload_now:
                try:
                    _st_chk = load_safety_state(DEFAULT_STATE_PATH)
                    precheck_youtube_upload(_st_chk)
                except _SafetyBlockError:
                    can_upload_now = False

            if args.auto_upload:
                is_ai_media = slot["voice_engine"] != "none"
                now_kst_cur = dt.datetime.now(KST)
                yt_pub_kst = compute_safe_youtube_publish_at(slot_index=idx, now_kst=now_kst_cur)
                yt_pub_iso = yt_pub_kst.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                if can_upload_now:
                    try:
                        from youtube_uploader import parse_meta_txt, upload_video
                        meta_d = parse_meta_txt(Path(res["meta"]))
                        print(
                            f"  [유튜브 공식 API v3 비공개 예약 ({idx+1}/{len(daily_slots)})] "
                            f"공개 예정: {yt_pub_kst.strftime('%Y-%m-%d %H:%M KST')} (지터·사전검수 적용)"
                        )
                        up_res = upload_video(
                            video_file=Path(res["video"]),
                            title=meta_d.get("title") or res["title"],
                            description=meta_d.get("description") or res["title"],
                            tags=meta_d.get("tags") or [],
                            comment_text=meta_d.get("comment") or "",
                            publish_at=yt_pub_iso,
                            slug=proj["slug"],
                            slot_index=idx,
                            contains_synthetic_media=is_ai_media,
                            has_paid_product_placement=False,
                        )
                        res["upload"] = {
                            "engine": "youtube_data_api_v3",
                            "video_id": up_res.get("video_id", ""),
                            "url": up_res["url"],
                            "visibility": f"private -> scheduled {up_res['publish_at_kst']}",
                            "publish_at_utc": up_res["publish_at_utc"],
                            "publish_at_kst": up_res["publish_at_kst"],
                        }
                    except Exception as ue:
                        print(f"  [유튜브 공식 API 업로드 보류] {str(ue)[:180]}")
                        res["upload"] = {"engine": "skipped", "error": str(ue)[:180]}
                else:
                    # Enforce >= 3h 15m..3h 45m jittered spacing from the latest upload OR pending queue item!
                    from sns_safety_guard import apply_mandatory_jitter
                    rng_q = random.SystemRandom()
                    ref_kst = now_kst_cur
                    existing_ytq = _load_yt_queue(YT_QUEUE_PATH)
                    for qit in existing_ytq:
                        if qit.get("status") == "pending" and qit.get("scheduled_upload_kst"):
                            try:
                                q_dt = dt.datetime.fromisoformat(str(qit["scheduled_upload_kst"]).replace("Z", "+00:00")).astimezone(KST)
                                if q_dt > ref_kst:
                                    ref_kst = q_dt
                            except Exception:
                                pass
                    step_mult = 1 if ref_kst > now_kst_cur else max(1, idx)
                    sched_up_kst = apply_mandatory_jitter(ref_kst + dt.timedelta(hours=3.5 * step_mult), rng=rng_q)
                    if (sched_up_kst - ref_kst).total_seconds() < 3.15 * 3600:
                        sched_up_kst = apply_mandatory_jitter(ref_kst + dt.timedelta(hours=3.45), rng=rng_q)
                    # Ensure publishAt is at least 6.5h AFTER the scheduled upload call too!
                    pub_after_up = compute_safe_youtube_publish_at(slot_index=0, now_kst=sched_up_kst)
                    if pub_after_up > yt_pub_kst:
                        yt_pub_kst = pub_after_up
                    q_yt = enqueue_youtube_upload(
                        video_file=Path(res["video"]),
                        meta_file=Path(res["meta"]),
                        slug=proj["slug"],
                        fmt=use_fmt,
                        title=res["title"],
                        slot_index=idx,
                        scheduled_upload_kst=sched_up_kst,
                        publish_at_kst=yt_pub_kst,
                        contains_synthetic_media=is_ai_media,
                    )
                    if q_yt.get("status") == "blocked_duplicate":
                        print(f"  [유튜브 중복 업로드 차단 ({idx+1}/{len(daily_slots)})] {q_yt.get('block_reason', '')}")
                        res["upload"] = {
                            "engine": "blocked_duplicate",
                            "queue_id": q_yt["id"],
                            "status": "blocked_duplicate",
                            "error": q_yt.get("block_reason", ""),
                        }
                    else:
                        print(
                            f"  [유튜브 3시간 안전 간격 큐 등록 ({idx+1}/{len(daily_slots)})] "
                            f"API 업로드 예정: {q_yt['scheduled_upload_kst'][:16]} KST -> 공개 예정: {q_yt['publish_at_kst'][:16]} KST"
                        )
                        res["upload"] = {
                            "engine": "youtube_data_api_v3_queued",
                            "queue_id": q_yt["id"],
                            "status": "queued_3h_spacing",
                            "scheduled_upload_kst": q_yt["scheduled_upload_kst"],
                            "publish_at_utc": q_yt["publish_at_utc"],
                            "publish_at_kst": q_yt["publish_at_kst"],
                        }

                # Instagram Reels: strictly allowed formats (instagram / both), daily safe cap <= 2, min 4.5h spacing!
                if use_fmt in INSTAGRAM_ALLOWED_FORMATS and ig_queued_today < 2:
                    try:
                        from youtube_uploader import parse_meta_txt
                        meta_d = parse_meta_txt(Path(res["meta"]))
                        ig_caption = meta_d.get("description") or meta_d.get("title") or res["title"]
                        ig_ref_yt_kst = yt_pub_kst
                        if last_ig_scheduled_kst is not None:
                            # Ensure at least 4.5h spacing between Instagram Reels queued on the same day
                            min_next_ref = last_ig_scheduled_kst + dt.timedelta(hours=2, minutes=45)
                            if ig_ref_yt_kst < min_next_ref:
                                ig_ref_yt_kst = min_next_ref
                        q_entry = enqueue_instagram_reel(
                            video_file=Path(res["video"]),
                            caption_text=ig_caption,
                            slug=proj["slug"],
                            fmt=use_fmt,
                            youtube_publish_kst=ig_ref_yt_kst,
                            is_ai_generated=is_ai_media,
                        )
                        ig_queued_today += 1
                        try:
                            last_ig_scheduled_kst = dt.datetime.fromisoformat(q_entry["scheduled_ig_kst"])
                        except Exception:
                            last_ig_scheduled_kst = ig_ref_yt_kst + dt.timedelta(hours=3)
                        print(
                            f"  [인스타 교차 발행 예약 큐 등록 ({ig_queued_today}/2)] {PLATFORM_FIT_LABELS.get(get_format_platform_fit(use_fmt))}({use_fmt}) -> "
                            f"{q_entry['scheduled_ig_kst'][:16]} KST (유튜브 대비 +2~4h · 인스타 간 4~5h 간격)"
                        )
                        res["instagram_upload"] = {
                            "status": "queued_cross_offset",
                            "scheduled_ig_kst": q_entry["scheduled_ig_kst"],
                        }
                    except Exception as ige:
                        print(f"  [인스타 큐 등록 보류] {str(ige)[:180]}")
                        res["instagram_upload"] = {"error": str(ige)[:180]}
                elif use_fmt in INSTAGRAM_ALLOWED_FORMATS:
                    print(f"  [인스타 안전 상한 보호] 오늘 인스타 큐 2편 상한 도달 -> {use_fmt} 인스타 예약 생략 (유튜브만 발행)")

            produced.append(res)
            generated_items.append(res)
            # Persist incrementally after each slot so earlier rendered/uploaded videos are never lost!
            PRODUCED_PATH.write_text(json.dumps(produced, ensure_ascii=False, indent=2), encoding="utf-8")

        if args.auto_upload:
            q_done = process_instagram_queue()
            if q_done:
                print(f"  [인스타 대기 큐 자동 발행] {len(q_done)}건 처리 완료")
        PRODUCED_PATH.write_text(json.dumps(produced, ensure_ascii=False, indent=2), encoding="utf-8")

    # Write clean daily markdown report
    lines = [
        f"# 우진토탈하우징 일일 유튜브 쇼츠 성과 리포트 ({today})",
        "",
        f"## 1. 오늘의 반응 1위 포맷: **{FORMAT_LABELS.get(winner_fmt, winner_fmt)}**",
        "",
        f"- **안전 가드 상태 (v2026.12)**: YouTube=`{safety_state['youtube']['status']}` · Instagram=`{safety_state['instagram']['status']}` · 조기경보 연속 0노출=`{early_warn['consecutive_zero']}건`",
        "",
        "| 순위 | 포맷 | 영상 수 | 평균 반응 점수 | 대표 영상 (조회수) |",
        "| --- | --- | ---: | ---: | --- |",
    ]
    for rank, r in enumerate(fmt_ranking, 1):
        lines.append(f"| {rank} | {r['label']} | {r['count']} | {r['avg_score']} | [{r['top_video']['title'][:28]}]({r['top_video']['url']}) ({r['top_video']['views']:,}회) |")

    lines += [
        "",
        "## 2. 최신 쇼츠별 실시간 조회수·반응",
        "",
        "| 제목 | 포맷 | 조회수 (전일비) | 좋아요 | 댓글 | 게시일 |",
        "| --- | --- | ---: | ---: | ---: | --- |",
    ]
    for s in stats[:10]:
        delta = f" (+{s['views_delta']:,})" if s["views_delta"] > 0 else ""
        lines.append(f"| [{s['title'][:32]}]({s['url']}) | `{s['format']}` | {s['views']:,}{delta} | {s['likes']:,} | {s['comments']:,} | {s['upload_date']} |")

    if generated_items:
        lines += ["", f"## 3. 오늘 자동 생성된 신규 쇼츠 ({len(generated_items)}편)", ""]
        for g in generated_items:
            v_lbl = f" · {g['voice_label']}" if g.get("voice_label") else ""
            ch_lbl = channel_targets_label(g["format"])
            lines.append(f"- **{g['title']}** (`{FORMAT_LABELS.get(g['format'], g['format'])}{v_lbl}`, {g['duration_sec']}초) — **{ch_lbl}**")
            lines.append(f"  - 영상: `{g['video']}`")
            lines.append(f"  - 커버: `{g['cover']}`")
            lines.append(f"  - 복붙 메타: `{g['meta']}`")
            up = g.get("upload") or {}
            if up.get("url"):
                lines.append(f"  - 유튜브 공식 API 업로드: **{up.get('visibility', '')}** ({up.get('engine', '')}) · {up['url']}")
            elif up.get("error"):
                lines.append(f"  - 유튜브 공식 API 업로드 보류: `{up['error']}`")
            ig_up = g.get("instagram_upload") or {}
            if ig_up.get("url"):
                lines.append(f"  - 인스타 Graph API 발행: {ig_up['url']}")
            elif ig_up.get("scheduled_ig_kst"):
                lines.append(f"  - 인스타 교차 발행 예약(+2~4h): `{ig_up['scheduled_ig_kst'][:16]} KST`")
            elif ig_up.get("error"):
                lines.append(f"  - 인스타 업로드 보류: `{ig_up['error']}`")

    rep_md = day_dir / "daily_report.md"
    rep_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\n[완료] 일일 리포트 저장 완료: {rep_md}")

    # Mirror today's report, generated Shorts, AND root history/safety JSONs to Google Drive!
    drive_reports_root = DRIVE_HANDOFF_ROOT / "_daily_reports"
    drive_day = drive_reports_root / today
    if DRIVE_HANDOFF_ROOT.exists() and drive_day.resolve() != day_dir.resolve():
        try:
            shutil.copytree(day_dir, drive_day, dirs_exist_ok=True)
            for state_p in (HISTORY_PATH, PRODUCED_PATH, DEFAULT_STATE_PATH, YT_QUEUE_PATH, IG_QUEUE_PATH, REACTIONS_LEDGER_PATH):
                if state_p.exists():
                    shutil.copy2(state_p, drive_reports_root / state_p.name)
            print(f"[동기화] Google Drive 미러링 완료 (리포트 + 이력/안전상태 JSON): {drive_day}")
        except Exception as e:
            print(f"[동기화 경고] Drive 복사 생략: {e}")


if __name__ == "__main__":
    main()
