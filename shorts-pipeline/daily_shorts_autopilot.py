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
                ref_txt = json.loads(drive_prof.read_text(encoding="utf-8")).get("ref_text", "")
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
    synth_soft_click,
    synth_soft_lofi_tips_bgm,
    synth_uncut_voices,
)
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
    run_ffmpeg,
    stage_file_ascii,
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
}


def load_env() -> None:
    for p in [HERE / ".env", REPO_ROOT / ".env"]:
        if p.exists():
            load_dotenv(p, override=False)


def classify_short_format(title: str, description: str, duration: float) -> str:
    txt = f"{title} {description}".lower()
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
    """Fetch live public Shorts stats (views, likes, comments, upload date) from @인실반 via yt-dlp."""
    r = subprocess.run(
        [
            sys.executable, "-m", "yt_dlp",
            "--flat-playlist", "--dump-single-json",
            "--playlist-end", str(max_items),
            CHANNEL_SHORTS_URL,
        ],
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=True,
    )
    pl = json.loads(r.stdout)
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


def parse_project_md(md_path: Path) -> dict[str, Any] | None:
    raw = md_path.read_text(encoding="utf-8")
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
    after_imgs = sorted([p for p in img_dir.iterdir() if p.suffix.lower() in (".webp", ".jpg", ".png") and not p.name.startswith("before")])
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
        "images": [str(p) for p in after_imgs],
        "body": body[:1200],
    }


def pick_next_project(winning_format: str, produced: list[dict[str, Any]]) -> dict[str, Any]:
    done_pairs = {(p.get("slug"), p.get("format")) for p in produced}
    done_slugs = {p.get("slug") for p in produced}
    # Pre-seed already manually uploaded sites so daily autopilot explores fresh projects first!
    already_featured_recently = {
        "gijang-jeonggwan-pastella-bathroom-remodeling",
        "ulsan-daun2-umirin-34py-interior",
        "haeundae-jwadong-sk-view-24py-remodeling",
    }

    candidates = []
    for md in sorted(PROJECTS_MD_DIR.glob("*.md")):
        proj = parse_project_md(md)
        if proj:
            candidates.append(proj)

    # Priority 1: never-used site (and not in recently manually done) with most photos
    fresh = [c for c in candidates if c["slug"] not in done_slugs and c["slug"] not in already_featured_recently]
    if fresh:
        fresh.sort(key=lambda c: (c["completedDate"], len(c["images"])), reverse=True)
        return fresh[0]
    # Priority 2: any site not yet paired with winning_format
    unpaired = [c for c in candidates if (c["slug"], winning_format) not in done_pairs]
    if unpaired:
        unpaired.sort(key=lambda c: len(c["images"]), reverse=True)
        return unpaired[0]
    return candidates[0]


def generate_plan_with_gemini(project: dict[str, Any], fmt: str, n_cuts: int) -> dict[str, Any]:
    load_env()
    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"), http_options=types.HttpOptions(timeout=45_000))
    prompt = f"""당신은 우진토탈하우징(@인실반) 숏폼 총괄 PD입니다.
아래 실제 시공 현장 정보를 바탕으로 '{FORMAT_LABELS[fmt]}' 스타일의 숏폼 기획안(총 {n_cuts}컷)과 유튜브/인스타 복붙용 메타데이터를 순수 JSON으로 작성하세요.

[현장 정보]
- 제목: {project['title']}
- 지역/면적: {project['location']} {project['area']}
- 요약: {project['summary']}
- 주요 시공 포인트: {json.dumps(project['highlights'], ensure_ascii=False)}
- 적용 자재: {json.dumps(project['materials'], ensure_ascii=False)}

[출력 JSON 스키마]
{{
  "yt_title": "구독·조회수 유도형 유튜브 쇼츠 제목 (65자 이내, #shorts 포함)",
  "yt_description": "상세 시공 포인트 + 자재 리스트 + 구독 유도 + 우진토탈하우징(부산 사상구 강변대로 570 / 051-311-0141) + 해시태그 (#shorts 포함)",
  "pinned_comment": "댓글 토론 및 구독 유도용 고정 댓글 1문장",
  "cover_line1": "커버 첫째 줄 (8~12자)",
  "cover_line2": "커버 둘째 줄 (8~12자)",
  "headline_line1": "레터박스 1줄 헤드라인 (10자 이내)",
  "headline_line2": "레터박스 2줄 헤드라인 (11자 이내, 호기심 유발)",
  "cuts": [
    {{
      "category": "공간/품목 (예: 주방, 바닥재, 욕실, 거실, 중문)",
      "spec_line": "브랜드 | 핵심 자재·시공 스펙 (18자 이내)",
      "badge": "번호 배지 (예: 1. 이태리 포세린 타일)",
      "sub": "1줄 화면 자막 (16자 이내)",
      "voice": "실제 말투·자연스러운 띄어쓰기 구어체 대사 (16~26자, 문장 완결)"
    }}
  ]
}}"""
    for mdl in ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.5-flash"]:
        try:
            resp = client.models.generate_content(
                model=mdl, contents=prompt,
                config=types.GenerateContentConfig(temperature=0.55, response_mime_type="application/json"),
            )
            s = resp.text.strip()
            i, j = s.find("{"), s.rfind("}")
            return json.loads(s[i : j + 1])
        except Exception as e:
            print(f"[Gemini] {mdl} err: {str(e)[:100]}")
    raise RuntimeError("Gemini 기획 생성 실패")


def render_daily_short(project: dict[str, Any], fmt: str, out_dir: Path) -> dict[str, Any]:
    """Render 1 complete ready-to-upload Short in the winning format."""
    out_dir.mkdir(parents=True, exist_ok=True)
    imgs = [Path(p) for p in project["images"]]
    slug = project["slug"]
    area_short = project["area"].split("(")[-1].replace(")", "").strip() or project["area"]

    if fmt == "material_lookbook":
        n_cuts = min(10, len(imgs))
        plan = generate_plan_with_gemini(project, fmt, n_cuts)
        cuts_data = plan["cuts"][:n_cuts]
        scenes = [
            {"kind": "opening", "img": imgs[0], "dur": 1.30, "line1": plan.get("cover_line1", f"{area_short} 리모델링"), "line2": "인테리어 자재 모음", "sub": "캡처준비!"}
        ]
        for idx, c in enumerate(cuts_data):
            scenes.append({
                "kind": "item",
                "img": imgs[idx % len(imgs)],
                "dur": 1.00,
                "category": c.get("category", "시공 포인트"),
                "spec_lines": [c.get("spec_line", c.get("sub", ""))],
            })
        scenes.append({
            "kind": "ending",
            "img": imgs[-1],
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
        tmp = Path(tempfile.mkdtemp(prefix="daily_ht_"))
        try:
            cover_out = out_dir / "cover.png"
            render_hometour_cover(imgs[0], cover_out, place_label=f"WOOJIN · {area_short}")
            rendered = []
            for i in range(n_cuts):
                ch = "" if i == 0 else (plan["cuts"][i % len(plan["cuts"])].get("category", "")).upper()
                ovl = make_hometour_overlay(tmp / f"o_{i:02d}.png", is_opening=(i == 0), chapter_label=ch, subtitle_place=f"WOOJIN · {area_short}")
                c_mp4 = tmp / f"c_{i:02d}.mp4"
                staged = stage_file_ascii(imgs[i], tmp, f"img_{i}")
                render_ken_burns_clip(staged, c_mp4, 3.3, motion="zoom_in" if i % 2 == 0 else "zoom_out", work_dir=tmp, header_png=ovl)
                rendered.append((c_mp4, 3.3))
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

    else:
        # Voice-driven formats: viral_story_letterbox / insilvan_vlog / fast_list_tips
        n_cuts = min(7, len(imgs))
        plan = generate_plan_with_gemini(project, fmt, n_cuts)
        cuts_data = plan["cuts"][:n_cuts]
        cloner = QwenVoiceCloner()
        tmp = Path(tempfile.mkdtemp(prefix="daily_vo_"))
        try:
            voice_prof = "staff_main" if fmt == "viral_story_letterbox" else "insil_van_sig"
            scenes = [
                {"id": f"s{i:02d}", "img": imgs[i % len(imgs)], "voice": c.get("voice", c.get("sub", "")), **c}
                for i, c in enumerate(cuts_data)
            ]
            vmap = synth_uncut_voices(cloner, scenes, voice_prof, tmp, voice_speed=1.03, tail_pad_sec=0.22)
            sfx_pack = generate_sfx_pack(tmp / "sfx")
            click_wav = synth_soft_click(tmp / "click.wav")
            snap_wav = synth_snap_sfx(tmp / "snap.wav", kind="snap")

            cover_out = out_dir / "cover.png"
            render_reels_cover(imgs[0], cover_out, plan.get("cover_line1", project["area"]), plan.get("cover_line2", "리모델링 완성!"))

            cursor, audio_segs, sfx_events, rendered = 0.0, [], [], []
            for i, sc in enumerate(scenes):
                mp3, vdur = vmap[sc["id"]]
                cdur = round(max(2.0, vdur + 0.06), 3)
                st, en = round(cursor, 3), round(cursor + cdur, 3)
                audio_segs.append((mp3, st, cdur))
                if fmt == "fast_list_tips" and i >= 1:
                    sfx_events.append((click_wav, st, 0.22))
                elif fmt == "insilvan_vlog" and i in (0, 2, 4):
                    sfx_events.append((snap_wav, st, 0.22))
                elif fmt == "viral_story_letterbox" and i in (0, 3):
                    sfx_events.append((sfx_pack["impact"], st, 0.22))

                ovl_p = tmp / f"ovl_{i:02d}.png"
                if fmt == "fast_list_tips":
                    make_style4_overlay(ovl_p, sc.get("badge", f"{i+1}. {sc.get('category', '')}"), sc.get("sub", ""))
                elif fmt == "viral_story_letterbox":
                    make_style3_overlay(ovl_p, sc.get("sub", ""))
                else:
                    make_insilvan_v2_overlay(ovl_p, [sc.get("sub", "")], stamp=sc.get("category", "").upper() if i in (0, 2, 4) else "")

                staged = stage_file_ascii(sc["img"], tmp, f"img_{i}")
                c_mp4 = tmp / f"c_{i:02d}.mp4"
                render_ken_burns_clip(staged, c_mp4, cdur, motion="zoom_in" if i % 2 == 0 else "zoom_out", work_dir=tmp, header_png=ovl_p)
                rendered.append(c_mp4)
                cursor = en

            total_dur = round(cursor, 3)
            concat_mp4 = tmp / "concat.mp4"
            concat_video_clips(rendered, concat_mp4, tmp)
            vo_wav = tmp / "voice.wav"
            build_synced_voice_track(audio_segs, total_dur, vo_wav, sfx_events=sfx_events)
            if fmt == "viral_story_letterbox":
                bgm_wav = synth_punchy_story_bgm(tmp / "bgm.wav", total_dur + 1.5)
            elif fmt == "fast_list_tips":
                bgm_wav = synth_soft_lofi_tips_bgm(tmp / "bgm.wav", total_dur + 1.5)
            else:
                bgm_wav = synth_cute_vlog_bgm(tmp / "bgm.wav", total_dur + 1.5)

            video_out = out_dir / f"{slug}_{fmt}.mp4"
            mux_final(concat_mp4, vo_wav, bgm_wav, tmp / "final.mp4", total_dur, bgm_vol=0.21)
            shutil.copy2(tmp / "final.mp4", video_out)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    # Save copy-paste metadata
    meta_out = out_dir / "upload_info.txt"
    meta_out.write_text(
        "========================================================\n"
        f"우진토탈하우징 일일 자동 생성 쇼츠 ({FORMAT_LABELS[fmt]})\n"
        "========================================================\n\n"
        f"[영상 파일] {video_out}\n"
        f"[커버 파일] {cover_out}\n"
        f"[영상 길이] {total_dur:.1f}초\n\n"
        f"[유튜브 추천 제목]\n{plan.get('yt_title', project['title'])}\n\n"
        f"[유튜브 설명란 / 인스타 캡션]\n{plan.get('yt_description', project['summary'])}\n\n"
        f"[구독 유도 고정 댓글]\n{plan.get('pinned_comment', '')}\n",
        encoding="utf-8",
    )
    return {
        "slug": slug,
        "title": project["title"],
        "format": fmt,
        "video": str(video_out),
        "cover": str(cover_out),
        "meta": str(meta_out),
        "duration_sec": round(total_dur, 1),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="우진토탈하우징 일일 유튜브 반응 분석 & 쇼츠 자동 생성기")
    parser.add_argument("--mode", choices=["analyze", "full"], default="full")
    parser.add_argument("--count", type=int, default=1, help="생성할 쇼츠 편수 (기본 1)")
    args = parser.parse_args()

    today = dt.date.today().isoformat()
    ensure_local_voices_from_drive()
    day_dir = REPORTS_ROOT / today
    day_dir.mkdir(parents=True, exist_ok=True)

    print(f"[1/3] @인실반 유튜브 쇼츠 실시간 조회수·반응 수집 중 ({today})...")
    stats = fetch_channel_shorts_stats(max_items=12)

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
        top_v = max(items, key=lambda x: x["views"])
        fmt_ranking.append({"format": f, "label": FORMAT_LABELS.get(f, f), "count": len(items), "avg_score": avg_score, "top_video": top_v})
    fmt_ranking.sort(key=lambda x: x["avg_score"], reverse=True)

    winner_fmt = fmt_ranking[0]["format"] if fmt_ranking else "material_lookbook"
    print(f"[2/3] 오늘의 반응 1위 포맷: {winner_fmt} ({FORMAT_LABELS.get(winner_fmt)})")
    for r in fmt_ranking:
        print(f"      - {r['format']:22s} | 점수 {r['avg_score']:7.1f} | 최고 조회수 {r['top_video']['views']} ({r['top_video']['title'][:28]})")

    produced = json.loads(PRODUCED_PATH.read_text(encoding="utf-8")) if PRODUCED_PATH.exists() else []
    generated_items = []
    if args.mode == "full":
        for idx in range(max(1, args.count)):
            use_fmt = fmt_ranking[idx % len(fmt_ranking)]["format"] if fmt_ranking else winner_fmt
            proj = pick_next_project(use_fmt, produced)
            print(f"[3/3] 자동 생성 ({idx+1}/{args.count}): [{proj['slug']}] × [{use_fmt}] 렌더링 중...")
            out_sub = day_dir / f"{proj['slug']}_{use_fmt}"
            res = render_daily_short(proj, use_fmt, out_sub)
            res["date"] = today
            produced.append(res)
            generated_items.append(res)
        PRODUCED_PATH.write_text(json.dumps(produced, ensure_ascii=False, indent=2), encoding="utf-8")

    # Write clean daily markdown report
    lines = [
        f"# 우진토탈하우징 일일 유튜브 쇼츠 성과 리포트 ({today})",
        "",
        f"## 1. 오늘의 반응 1위 포맷: **{FORMAT_LABELS.get(winner_fmt, winner_fmt)}**",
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
        lines += ["", "## 3. 오늘 자동 생성된 신규 쇼츠 (업로드 대기)", ""]
        for g in generated_items:
            lines.append(f"- **{g['title']}** (`{FORMAT_LABELS.get(g['format'], g['format'])}`, {g['duration_sec']}초)")
            lines.append(f"  - 영상: `{g['video']}`")
            lines.append(f"  - 커버: `{g['cover']}`")
            lines.append(f"  - 복붙 메타: `{g['meta']}`")

    rep_md = day_dir / "daily_report.md"
    rep_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\n[완료] 일일 리포트 저장 완료: {rep_md}")

    # Mirror today's report & generated Short to Google Drive so Office PC / Laptop / Mobile stay in sync!
    drive_day = DRIVE_HANDOFF_ROOT / "_daily_reports" / today
    if DRIVE_HANDOFF_ROOT.exists() and drive_day.resolve() != day_dir.resolve():
        try:
            shutil.copytree(day_dir, drive_day, dirs_exist_ok=True)
            print(f"[동기화] Google Drive 미러링 완료: {drive_day}")
        except Exception as e:
            print(f"[동기화 경고] Drive 복사 생략: {e}")


if __name__ == "__main__":
    main()
