"""
우진토탈하우징 유튜브 숏츠(9:16, 1080x1920) 로컬 자동 제작 파이프라인
- 3단계 음성 엔진 지원:
  * Stage 1 (기본·로컬 GPU): Qwen3-TTS 문단 통합 생성 + 원속도(1.0x) + 한국어 발음 정규화 + 완결 문장 참조
  * Stage 2 (로컬 파인튜닝): GPT-SoVITS v4 API (`--voice-engine gptsovits`)
  * Stage 3 (방송급 클라우드): ElevenLabs Multilingual v2 (`--voice-engine elevenlabs`)
- 최근 트렌드 쇼츠 자동 학습 (`trend_learner.py` -> `trend_playbook.json` 자동 반영)
- 공식 WOOJIN INTERIOR DESIGN 로고 + 감정 캐릭터 리액션 스티커(`happy/sad/idea/point`) 자동 합성
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import tempfile
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from bgm_synth import generate_ambient_bgm
from elevenlabs_voice import get_elevenlabs_key, synthesize_elevenlabs
from gemini_assets import (
    generate_nano_banana_image,
    generate_script_and_metadata,
    try_generate_veo_clip,
)
from media_utils import (
    build_synced_voice_track,
    concat_video_clips,
    finalize_shorts_video,
    get_ffmpeg_exe,
    make_ai_label_overlay,
    make_trend_header_overlay,
    probe_media_info,
    render_brand_outro,
    render_ken_burns_clip,
    render_split_video_clip,
    render_thumbnail,
    render_video_clip,
    stage_file_ascii,
    synthesize_tts,
    write_subtitles,
)
from sfx_synth import generate_sfx_pack
from voice_clone import (
    DEFAULT_STAFF_INBOX,
    QwenVoiceCloner,
    find_latest_staff_sample,
    load_staff_profile,
    normalize_korean_for_tts,
    register_staff_voice,
)
from voice_finetune.gptsovits_client import is_gptsovits_running, synthesize_gptsovits

BRAND_DIR = Path(__file__).resolve().parent / "brand_assets"


def load_env_files() -> None:
    here = Path(__file__).resolve().parent
    for candidate in [here / ".env", here.parent / ".env"]:
        if candidate.exists():
            load_dotenv(candidate, override=False)


def auto_find_folder(root: Path, keywords: list[str], max_depth: int = 3) -> Path | None:
    if not root.exists():
        return None
    kws = [k.lower() for k in keywords if k]

    def _walk(cur: Path, depth: int) -> Path | None:
        if depth > max_depth:
            return None
        try:
            entries = sorted(cur.iterdir(), key=lambda p: p.name)
        except OSError:
            return None
        for p in entries:
            if p.is_dir() and any(kw in p.name.lower() for kw in kws):
                return p
        for p in entries:
            if p.is_dir():
                found = _walk(p, depth + 1)
                if found:
                    return found
        return None

    return _walk(root, 0)


def resolve_source_dirs(cfg: dict[str, Any], cli_video_dir: str | None, cli_photo_dir: str | None) -> tuple[Path, Path]:
    keywords = cfg.get("search_keywords", ["정관", "파스텔라"])
    if cli_video_dir:
        video_dir = Path(cli_video_dir)
    elif cfg.get("video_dir") and Path(cfg["video_dir"]).exists():
        video_dir = Path(cfg["video_dir"])
    else:
        found = auto_find_folder(Path(r"D:\숏츠"), keywords, max_depth=2)
        if not found:
            raise FileNotFoundError(f"D:\\숏츠 에서 {keywords} 관련 영상 폴더를 찾지 못했습니다.")
        video_dir = found

    if cli_photo_dir:
        photo_dir = Path(cli_photo_dir)
    elif cfg.get("photo_dir") and Path(cfg["photo_dir"]).exists():
        photo_dir = Path(cfg["photo_dir"])
    else:
        found = None
        for gd_root in [Path(r"G:\내 드라이브"), Path(r"G:\My Drive")]:
            found = auto_find_folder(gd_root, keywords, max_depth=3)
            if found:
                break
        if not found:
            raise FileNotFoundError(f"G:\\내 드라이브 에서 {keywords} 관련 사진 폴더를 찾지 못했습니다.")
        photo_dir = found

    return video_dir, photo_dir


def resolve_character_asset(name: str | None) -> Path | None:
    if not name:
        return None
    mapping = {
        "happy": BRAND_DIR / "char_happy.png",
        "sad": BRAND_DIR / "char_sad.png",
        "idea": BRAND_DIR / "char_idea.png",
        "point": BRAND_DIR / "char_point.png",
        "point2": BRAND_DIR / "char_point2.png",
        "real": BRAND_DIR / "host_real.png",
        "cap": BRAND_DIR / "avatar_cap.png",
    }
    p = mapping.get(name.lower())
    return p if (p and p.exists()) else None


def make_fallback_split_thumbnail_bg(top_photo: Path, bottom_photo: Path, out_path: Path) -> Path:
    from PIL import Image, ImageOps

    w, h = 1080, 1920
    half = h // 2
    im_top = ImageOps.fit(ImageOps.exif_transpose(Image.open(top_photo)).convert("RGB"), (w, half))
    im_bot = ImageOps.fit(ImageOps.exif_transpose(Image.open(bottom_photo)).convert("RGB"), (w, h - half))
    canvas = Image.new("RGB", (w, h))
    canvas.paste(im_top, (0, 0))
    canvas.paste(im_bot, (0, half))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, format="PNG")
    return out_path


def write_upload_info(
    out_txt: Path,
    script_data: dict[str, Any],
    project: dict[str, Any],
    total_sec: float,
    voice_label: str,
) -> None:
    hashtags = " ".join(script_data.get("hashtags", []))
    lines = [
        "========================================================",
        "유튜브 숏츠 업로드용 메타데이터 (2026 트렌드 + 브랜드 에디션)",
        "========================================================",
        "",
        "[추천 제목]",
        script_data.get("youtube_title", project["recommended_title"]),
        "",
        "[영상 스펙]",
        f"{total_sec:.1f}초 | 9:16 (1080x1920, 30fps) | 음성: {voice_label}",
        "",
        "[설명란 (복붙용)]",
        script_data.get("youtube_description", ""),
        "",
        "[해시태그]",
        hashtags,
        "",
        "[씬별 대본 타임라인]",
    ]
    for s in script_data.get("scenes", []):
        st = s.get("start_sec", 0.0)
        en = s.get("end_sec", 0.0)
        ch = f" [{s['character']}]" if s.get("character") else ""
        lines.append(f"- {st:05.2f}s ~ {en:05.2f}s [{s.get('badge', s['id'])}]{ch} {s.get('narration', '')}")
    lines.append("")
    lines.append("[브랜드 아웃트로]")
    lines.append(project["brand_outro_line"])
    out_txt.write_text("\n".join(lines) + "\n", encoding="utf-8")


def setup_voice_engine(args: argparse.Namespace, project: dict[str, Any]) -> tuple[str, Any, dict[str, Any] | None]:
    """
    3-Stage Voice Engine Priority:
    - elevenlabs (Stage 3): when --voice-engine elevenlabs or (auto + ELEVENLABS_API_KEY & VOICE_ID set)
    - gptsovits  (Stage 2): when --voice-engine gptsovits  or (auto + local GPT-SoVITS v4 server active)
    - clone      (Stage 1): local RTX GPU Qwen3-TTS (paragraph-aligned, 1.0x native, Hangul normalized)
    - edge       (Fallback): Microsoft edge-tts
    """
    mode = args.voice_engine or project.get("voice_engine", "auto")
    prof_name = args.voice_profile or project.get("voice_profile", "staff_main")

    # Ensure staff profile is loaded/created if available
    profile = register_staff_voice(Path(args.staff_voice), profile_name=prof_name) if args.staff_voice else load_staff_profile(prof_name)
    if profile is None and mode in ("auto", "clone", "gptsovits"):
        sample = find_latest_staff_sample(DEFAULT_STAFF_INBOX)
        if sample:
            profile = register_staff_voice(sample, profile_name=prof_name)

    # Stage 3: ElevenLabs
    if mode == "elevenlabs" or (mode == "auto" and get_elevenlabs_key() and os.getenv("ELEVENLABS_VOICE_ID")):
        return "elevenlabs", None, profile

    # Stage 2: GPT-SoVITS v4 local API
    if mode == "gptsovits" or (mode == "auto" and profile is not None and is_gptsovits_running()):
        if profile is None:
            raise RuntimeError("GPT-SoVITS v4 사용을 위해 직원 참조 프로필(staff_main)이 필요합니다.")
        return "gptsovits", None, profile

    # Stage 1: Qwen3-TTS local RTX GPU
    if mode in ("auto", "clone") and profile is not None:
        try:
            cloner = QwenVoiceCloner(model_id=args.qwen_model)
            return "clone", cloner, profile
        except Exception as e:
            if mode == "clone":
                raise
            print(f"[경고] Qwen3-TTS 로드 실패({e}) -> edge-tts로 폴백합니다.")

    return "edge", None, None


def run_pipeline(args: argparse.Namespace) -> None:
    load_env_files()
    cfg_path = Path(args.config).resolve()
    project = json.loads(cfg_path.read_text(encoding="utf-8"))

    print(f"[1/7] 환경 점검: FFmpeg = {get_ffmpeg_exe()}")
    video_dir, photo_dir = resolve_source_dirs(project, args.video_dir, args.photo_dir)
    out_dir = Path(args.out_dir or project["output_dir"])
    ai_dir = out_dir / "ai_assets"
    out_dir.mkdir(parents=True, exist_ok=True)
    ai_dir.mkdir(parents=True, exist_ok=True)
    print(f"      영상 폴더: {video_dir}")
    print(f"      사진 폴더: {photo_dir}")
    print(f"      출력 폴더: {out_dir}")

    # Step 2: Script & upload info via Gemini API (injects trend_playbook.json automatically!)
    storyboard_path = out_dir / "storyboard.json"
    if args.reuse_script and storyboard_path.exists():
        print("[2/7] 기존 storyboard.json 재사용")
        script_data = json.loads(storyboard_path.read_text(encoding="utf-8"))
    else:
        print("[2/7] Gemini API로 최신 트렌드 플레이북 기반 대본·자막 생성 중...")
        script_data = generate_script_and_metadata(project)
        print(f"      사용 모델: {script_data.get('_model_used')}")

    script_by_id = {s["id"]: s for s in script_data["scenes"]}

    tmp_root = Path(tempfile.mkdtemp(prefix="woojin_shorts_"))
    stage_dir = tmp_root / "src"
    clips_dir = tmp_root / "clips"
    audio_dir = tmp_root / "audio"
    ovl_dir = tmp_root / "overlays"
    sfx_dir = tmp_root / "sfx"
    for d in (stage_dir, clips_dir, audio_dir, ovl_dir, sfx_dir):
        d.mkdir(parents=True, exist_ok=True)

    try:
        # Step 3: AI assets + Branded Thumbnail
        print("[3/7] AI 에셋 및 브랜드 썸네일 준비 중...")
        ai_cfg = project.get("ai_assets", {})
        bridge_img_path = ai_dir / "bridge_black_hotel_mood.png"
        thumb_bg_path = ai_dir / "thumbnail_bg.png"

        ok_bridge, msg_bridge = generate_nano_banana_image(ai_cfg.get("bridge_prompt", ""), bridge_img_path, aspect_ratio="9:16")
        print(f"      AI 브릿지 컷: {msg_bridge}")
        ok_thumb, msg_thumb = generate_nano_banana_image(ai_cfg.get("thumbnail_prompt", ""), thumb_bg_path, aspect_ratio="9:16")
        print(f"      AI 썸네일 배경: {msg_thumb}")

        thumb_is_ai = ok_thumb
        if not ok_thumb:
            make_fallback_split_thumbnail_bg(photo_dir / project["fallback_thumb_top"], photo_dir / project["fallback_thumb_bottom"], thumb_bg_path)
            thumb_is_ai = False

        thumb_mascot = resolve_character_asset(project.get("thumbnail_mascot", "point"))
        thumb_out = out_dir / "thumbnail.png"
        render_thumbnail(
            bg_image=thumb_bg_path,
            out_png=thumb_out,
            top_text=script_data.get("thumbnail_top_text", "같은 집 욕실 맞나요?"),
            main_text=script_data.get("thumbnail_main_text", "3층 옐로우 VS 2층 올블랙"),
            sub_text=script_data.get("thumbnail_sub_text", "정관파스텔라 46평 · 45° 졸리컷 조적욕조"),
            is_ai_bg=thumb_is_ai,
            mascot_png=thumb_mascot,
        )
        print(f"      브랜드 캐릭터 썸네일 생성 완료: {thumb_out}")

        veo_clip_path = ai_dir / "bridge_veo.mp4"
        veo_ok = False
        if args.try_veo and ai_cfg.get("veo_prompt"):
            veo_ok, veo_msg = try_generate_veo_clip(ai_cfg["veo_prompt"], veo_clip_path)
            print(f"      Veo API: {veo_msg}")

        # Step 4: Voice synthesis (Stage 3 ElevenLabs -> Stage 2 GPT-SoVITS -> Stage 1 Pro-Tuned Qwen3-TTS -> edge-tts)
        engine, cloner, staff_profile = setup_voice_engine(args, project)
        sfx_pack = generate_sfx_pack(sfx_dir)
        ai_label_png = make_ai_label_overlay(ovl_dir / "ai_label.png", "*AI 연출 예시")

        scene_items = []
        for sc in project["scenes"]:
            sid = sc["id"]
            gen = script_by_id.get(sid, {})
            scene_items.append({
                **sc,
                "narration": gen.get("narration", sc.get("must_mention", "")),
                "subtitle_lines": gen.get("subtitle_lines", [sc.get("must_mention", "")[:14]]),
                "badge": gen.get("badge", sc.get("section", "")),
            })

        audio_map: dict[str, tuple[Path, float]] = {}
        if engine == "elevenlabs":
            voice_label = "Stage 3: ElevenLabs 직원 보이스 클론 (Multilingual v2)"
            print(f"[4/7] {voice_label} 합성 중...")
            for it in scene_items:
                mp3 = audio_dir / f"{it['id']}.mp3"
                dur = synthesize_elevenlabs(normalize_korean_for_tts(it["narration"]), mp3)
                audio_map[it["id"]] = (mp3, dur)
        elif engine == "gptsovits" and staff_profile:
            voice_label = f"Stage 2: GPT-SoVITS v4 파인튜닝 ({staff_profile['name']})"
            print(f"[4/7] {voice_label} 합성 중...")
            for it in scene_items:
                mp3 = audio_dir / f"{it['id']}.mp3"
                dur = synthesize_gptsovits(
                    normalize_korean_for_tts(it["narration"]),
                    mp3,
                    ref_wav=staff_profile["ref_wav"],
                    ref_text=staff_profile["ref_text"],
                    speed_factor=1.0,
                )
                audio_map[it["id"]] = (mp3, dur)
        elif engine == "clone" and cloner and staff_profile:
            use_para = bool(project.get("paragraph_grouping", True))
            voice_label = f"Stage 1 고도화: Qwen3-TTS 문단통합·원속도1.0x ({staff_profile['name']})"
            print(f"[4/7] {voice_label} 합성 중...")
            if use_para:
                # Group scenes into cohesive 3~4 sentence paragraphs for natural human breathing & intonation!
                groups: list[list[dict[str, Any]]] = []
                cur_g: list[dict[str, Any]] = []
                for it in scene_items:
                    cur_g.append(it)
                    if len(cur_g) >= 3 or it["id"] in {"s02", "s08", "s14"}:
                        groups.append(cur_g)
                        cur_g = []
                if cur_g:
                    groups.append(cur_g)

                for gi, grp in enumerate(groups):
                    pairs = [(g["id"], g["narration"]) for g in grp]
                    aligned = cloner.synthesize_paragraph_aligned(
                        pairs,
                        out_dir=audio_dir,
                        ref_wav=staff_profile["ref_wav"],
                        ref_text=staff_profile["ref_text"],
                        group_name=f"para_{gi:02d}",
                    )
                    for sid, mp3, dur in aligned:
                        audio_map[sid] = (mp3, dur)
            else:
                for it in scene_items:
                    mp3 = audio_dir / f"{it['id']}.mp3"
                    dur = cloner.synthesize_to_mp3(
                        it["narration"],
                        mp3,
                        ref_wav=staff_profile["ref_wav"],
                        ref_text=staff_profile["ref_text"],
                        speed_factor=float(project.get("clone_speed", 1.0)),
                    )
                    audio_map[it["id"]] = (mp3, dur)
        else:
            voice = args.voice or project.get("tts_voice", "ko-KR-InJoonNeural")
            rate = args.rate or project.get("tts_rate", "+20%")
            voice_label = f"edge-tts ({voice}, {rate})"
            print(f"[4/7] {voice_label} 합성 중...")
            for it in scene_items:
                mp3 = audio_dir / f"{it['id']}.mp3"
                dur = synthesize_tts(it["narration"], mp3, voice=voice, rate=rate)
                audio_map[it["id"]] = (mp3, dur)

        # Build exact synced timeline
        timeline_scenes: list[dict[str, Any]] = []
        audio_segments: list[tuple[Path, float, float]] = []
        sfx_events: list[tuple[Path, float, float]] = []
        subtitle_entries: list[dict[str, Any]] = []
        cursor = 0.0

        for idx, it in enumerate(scene_items):
            sid = it["id"]
            mp3_path, vo_dur = audio_map[sid]
            clip_dur = round(max(1.2, vo_dur + 0.06), 3)
            start_sec = round(cursor, 3)
            end_sec = round(cursor + clip_dur, 3)

            audio_segments.append((mp3_path, start_sec, clip_dur))
            sfx_name = it.get("sfx")
            if sfx_name and sfx_name in sfx_pack:
                vol = 0.28 if sfx_name == "whoosh" else (0.26 if sfx_name == "impact" else 0.22)
                sfx_events.append((sfx_pack[sfx_name], start_sec, vol))

            subtitle_entries.append({
                "id": sid,
                "start": start_sec + 0.02,
                "end": end_sec - 0.03,
                "lines": it["subtitle_lines"],
                "is_hook": idx < 2,
            })
            timeline_scenes.append({
                **it,
                "start_sec": start_sec,
                "end_sec": end_sec,
                "duration_sec": clip_dur,
            })
            cursor = end_sec
            print(f"      {sid}: {start_sec:05.2f}s~{end_sec:05.2f}s ({clip_dur:.2f}s) | {it['narration']}")

        outro_dur = float(project.get("outro_sec", 2.8))
        total_dur = round(cursor + outro_dur, 3)
        print(f"      콘텐츠 길이: {cursor:.2f}s + 아웃트로 {outro_dur:.1f}s = 총 {total_dur:.2f}s")

        script_data["scenes"] = timeline_scenes
        script_data["total_duration_sec"] = total_dur
        script_data["voice_used"] = voice_label
        storyboard_path.write_text(json.dumps(script_data, ensure_ascii=False, indent=2), encoding="utf-8")
        write_upload_info(out_dir / "upload_info.txt", script_data, project, total_dur, voice_label)

        # Step 5: Render each scene clip with top header + optional emotion character sticker
        print("[5/7] 스플릿 오프닝 · 감정 캐릭터 리액션 · 씬별 9:16 클립 렌더링 중...")
        header_eyebrow = project.get("header_eyebrow", "부산 기장 정관파스텔라 46평")
        header_title = project.get("header_title", "3F 옐로우 VS 2F 올블랙")
        rendered_clips: list[Path] = []

        for idx, sc in enumerate(timeline_scenes):
            sid = sc["id"]
            clip_out = clips_dir / f"clip_{idx:02d}_{sid}.mp4"
            stype = sc["type"]
            dur = sc["duration_sec"]

            split_lbls = tuple(sc["split_labels"]) if sc.get("split_labels") else None
            char_png = resolve_character_asset(sc.get("character"))
            header_png = make_trend_header_overlay(
                out_png=ovl_dir / f"hdr_{sid}.png",
                header_eyebrow=header_eyebrow,
                header_title=header_title,
                section_badge=sc["badge"],
                split_labels=split_lbls,
                character_png=char_png,
            )

            if stype == "split_video":
                top_staged = stage_file_ascii(video_dir / sc["top_file"], stage_dir, f"sp_t_{sid}")
                bot_staged = stage_file_ascii(video_dir / sc["bottom_file"], stage_dir, f"sp_b_{sid}")
                render_split_video_clip(
                    top_video=top_staged,
                    bot_video=bot_staged,
                    out_mp4=clip_out,
                    top_start=float(sc.get("top_start", 2.0)),
                    bot_start=float(sc.get("bottom_start", 33.5)),
                    duration_sec=dur,
                    header_png=header_png,
                    speed=float(sc.get("speed", 1.2)),
                )
            elif stype == "video":
                staged = stage_file_ascii(video_dir / sc["file"], stage_dir, f"vid_{sid}")
                render_video_clip(staged, clip_out, float(sc.get("start", 0.0)), dur, header_png=header_png, speed=float(sc.get("speed", 1.0)))
            elif stype == "photo":
                staged = stage_file_ascii(photo_dir / sc["file"], stage_dir, f"img_{sid}")
                render_ken_burns_clip(staged, clip_out, dur, motion=sc.get("motion", "zoom_in"), work_dir=stage_dir, header_png=header_png)
            elif stype == "ai_bridge":
                if veo_ok and veo_clip_path.exists():
                    staged = stage_file_ascii(veo_clip_path, stage_dir, f"veo_{sid}")
                    render_video_clip(staged, clip_out, 0.0, dur, header_png=header_png, ai_overlay_png=ai_label_png)
                elif bridge_img_path.exists():
                    staged = stage_file_ascii(bridge_img_path, stage_dir, f"ai_{sid}")
                    render_ken_burns_clip(staged, clip_out, dur, motion=sc.get("motion", "zoom_in"), work_dir=stage_dir, header_png=header_png, ai_overlay_png=ai_label_png)
                else:
                    staged = stage_file_ascii(photo_dir / sc["fallback_file"], stage_dir, f"fb_{sid}")
                    render_ken_burns_clip(staged, clip_out, dur, motion="zoom_in", work_dir=stage_dir, header_png=header_png)
            else:
                raise ValueError(f"지원하지 않는 씬 타입: {stype}")

            rendered_clips.append(clip_out)

        # Render Official Brand Logo Outro
        outro_mp4 = clips_dir / "clip_99_outro.mp4"
        brand = project.get("brand", {})
        logo_file = BRAND_DIR / "logo.png"
        render_brand_outro(
            out_mp4=outro_mp4,
            work_dir=ovl_dir,
            duration_sec=outro_dur,
            brand_title=brand.get("title", "우진토탈하우징"),
            brand_sub=brand.get("sub", "우진인테리어디자인"),
            line1=brand.get("line1", "1층 건자재 도소매 · 2층 인테리어 상담 쇼룸"),
            line2=brand.get("line2", "부산 사상구 강변대로 570"),
            phone=brand.get("phone", "051-311-0141"),
            logo_png=logo_file if logo_file.exists() else None,
        )
        rendered_clips.append(outro_mp4)

        print("[6/7] 팝인 키워드 자막 · 고도화 직원 음성 · SFX · BGM 합성 중...")
        concat_mp4 = tmp_root / "concat_video.mp4"
        concat_video_clips(rendered_clips, concat_mp4, tmp_root)

        tmp_srt = tmp_root / "subtitles.srt"
        tmp_ass = tmp_root / "subtitles.ass"
        write_subtitles(subtitle_entries, tmp_srt, tmp_ass)
        shutil.copy2(tmp_srt, out_dir / "subtitles.srt")
        shutil.copy2(tmp_ass, out_dir / "subtitles.ass")

        voice_wav = tmp_root / "voice_master.wav"
        build_synced_voice_track(audio_segments, total_dur, voice_wav, sfx_events=sfx_events)

        if args.bgm and Path(args.bgm).exists():
            bgm_wav = stage_file_ascii(Path(args.bgm), stage_dir, "custom_bgm")
        else:
            bgm_wav = generate_ambient_bgm(tmp_root / "ambient_bgm.wav", duration_sec=total_dur + 2.0)

        print("[7/7] 최종 1080x1920 숏츠 마스터 렌더링 중...")
        tmp_final = tmp_root / "shorts_final.mp4"
        finalize_shorts_video(
            concat_video=concat_mp4,
            voice_wav=voice_wav,
            bgm_wav=bgm_wav,
            ass_path=tmp_ass,
            out_mp4=tmp_final,
            total_duration=total_dur,
            bgm_volume=float(project.get("bgm_volume", 0.13)),
        )

        final_dst = out_dir / "shorts_완성본.mp4"
        shutil.copy2(tmp_final, final_dst)
        info = probe_media_info(final_dst)
        size_mb = final_dst.stat().st_size / (1024 * 1024)
        print(f"\n[완료] 1·2·3단계 고도화 + 브랜드 캐릭터 숏츠 렌더링 성공!")
        print(f"  - 영상: {final_dst} ({size_mb:.1f} MB, {info['duration']:.2f}s)")
        print(f"  - 음성: {voice_label}")
        print(f"  - 썸네일: {thumb_out}")
        print(f"  - 업로드 정보: {out_dir / 'upload_info.txt'}")
    finally:
        if not args.keep_tmp:
            shutil.rmtree(tmp_root, ignore_errors=True)
        else:
            print(f"  - 임시 작업 폴더 유지됨: {tmp_root}")


def main() -> None:
    parser = argparse.ArgumentParser(description="우진토탈하우징 유튜브 숏츠 자동 생성 파이프라인")
    parser.add_argument("--config", required=True, help="프로젝트 JSON 설정 파일 경로")
    parser.add_argument("--video-dir", default=None, help="로컬 영상 폴더 경로")
    parser.add_argument("--photo-dir", default=None, help="구글 드라이브 사진 폴더 경로")
    parser.add_argument("--out-dir", default=None, help="출력 폴더 경로")
    parser.add_argument("--bgm", default=None, help="사용자 지정 BGM 오디오 파일 경로")
    parser.add_argument("--voice-engine", choices=["auto", "clone", "gptsovits", "elevenlabs", "edge"], default=None)
    parser.add_argument("--voice-profile", default=None, help="등록된 직원 음성 프로필 이름 (기본: staff_main)")
    parser.add_argument("--staff-voice", default=None, help="직원 음성 원본 파일 경로")
    parser.add_argument("--qwen-model", default=None, help="Qwen3-TTS 모델 ID")
    parser.add_argument("--voice", default=None, help="edge-tts 폴백 음성")
    parser.add_argument("--rate", default=None, help="edge-tts 폴백 속도")
    parser.add_argument("--reuse-script", action="store_true", help="기존 storyboard.json 대본 재사용")
    parser.add_argument("--try-veo", action="store_true", help="Veo API 영상 생성 시도")
    parser.add_argument("--keep-tmp", action="store_true", help="임시 작업 폴더 유지")
    args = parser.parse_args()
    run_pipeline(args)


if __name__ == "__main__":
    main()
