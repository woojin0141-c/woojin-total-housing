r"""
울산 다운2지구 우미린더시그니처 34평 — 아이방 인테리어 전용 브이로그 릴스 빌더
핵심 고도화:
  1) 100% 미사용 아이방 전용 세로 영상 9종 선별 (창가 우드 책상 · 맞춤 옷장 · 리바트 더룸 L자 책상 ·
     숨은 거울 수납장 · 칸막이 서랍 · 자석 메모 보드 · 아치형 수납 침대)
  2) 실제 사람 말투 · 띄어쓰기 · 숨쉬는 구간(Human Breath & Phrasing Engine):
     - 문장을 자연스러운 한국어 어절/호흡 절(clause) 단위로 분리해 Qwen3-TTS 원속도(1.00x, atempo 왜곡 0%) 합성
     - 절과 절 사이에 실제 사람의 자연스러운 호흡 간격(comma 0.14s / subtle studio breath inhale 0.24s) 삽입
     - 문장 끝 자연 감쇠(-52dB, 0.11s) + 씬 끝 0.26s 여유 쿠션으로 다음 대본 넘어갈 때 잘림 0%
  3) @insil_van 공식 디자인 DNA + HLG 노출 정밀 보정(B_hlg_direct)
"""
from __future__ import annotations

import json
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
    build_synced_voice_track,
    concat_video_clips,
    pick_font,
    probe_media_info,
    render_video_clip,
    run_ffmpeg,
    stage_file_ascii,
)
from reels_renderer import (
    _draw_outlined_centered,
    make_insilvan_v2_overlay,
    render_reels_cover,
    synth_cute_vlog_bgm,
    synth_snap_sfx,
)
from voice_clone import QwenVoiceCloner, load_staff_profile, normalize_korean_for_tts

HERE = Path(__file__).resolve().parent
VIDEO_DIR = Path(r"D:\숏츠\울산우미린더시그니처\울산")
OUT_DIR = Path(r"D:\숏츠\_output\울산우미린더시그니처")


# ---------------------------------------------------------------------------
# Subtle Natural Human Studio Breath / Pause Generator
# ---------------------------------------------------------------------------
def synth_subtle_breath_wav(out_wav: Path, duration_sec: float = 0.24, sr: int = 48000, seed: int = 7) -> Path:
    """
    Create a very gentle, realistic studio-mic human inhale micro-breath (-36 dB filtered soft air)
    embedded inside a natural 0.24s breath pause so multi-clause narration breathes like a real person!
    """
    n = int(round(duration_sec * sr))
    rng = random.Random(seed)
    buf = [0.0] * n
    # Soft shaped band-limited pink/air whisper in the middle 55% of the pause
    lp1, lp2, hp = 0.0, 0.0, 0.0
    prev_x = 0.0
    for i in range(n):
        t = i / sr
        frac = t / max(1e-6, duration_sec)
        if 0.22 <= frac <= 0.78:
            local = (frac - 0.22) / 0.56
            env = math.sin(math.pi * local) ** 1.6
            w = rng.random() * 2.0 - 1.0
            # Gentle bandpass (~900Hz - 3200Hz soft vocal-tract inhale air)
            lp1 += 0.22 * (w - lp1)
            lp2 += 0.22 * (lp1 - lp2)
            hp = 0.90 * (hp + lp2 - prev_x)
            prev_x = lp2
            buf[i] = 0.016 * env * hp  # ~ -36 dB: felt naturally, never intrusive!
        else:
            buf[i] = 0.0

    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for v in buf:
            s16 = int(max(-0.95, min(0.95, v)) * 32767)
            frames += struct.pack("<hh", s16, s16)
        wf.writeframes(frames)
    return out_wav


def synth_silence_wav(out_wav: Path, duration_sec: float, sr: int = 48000) -> Path:
    n = max(1, int(round(duration_sec * sr)))
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(b"\x00\x00\x00\x00" * n)
    return out_wav


def synthesize_human_breath_scene(
    cloner: QwenVoiceCloner,
    prof: dict[str, Any],
    sid: str,
    clauses: list[dict[str, Any]],
    audio_dir: Path,
    end_pad_sec: float = 0.26,
    seed_base: int = 10,
) -> tuple[Path, float]:
    """
    Synthesize each natural spoken Korean clause at native 1.00x (ZERO atempo warping!)
    and stitch clauses with authentic human phrasing pauses:
      - pause == 'comma'  -> clean 0.14s micro-pause
      - pause == 'breath' -> 0.24s natural subtle human inhale breath gap
      - end of scene      -> 0.26s clean silent cushion (0% trailing clipping!)
    """
    parts: list[Path] = []
    for ci, cl in enumerate(clauses):
        spoken = normalize_korean_for_tts(cl["spoken"]).strip()
        raw_wav = audio_dir / f"{sid}_c{ci}_raw.wav"
        clean_wav = audio_dir / f"{sid}_c{ci}_clean.wav"
        cloner._generate_raw_wav(spoken, raw_wav, prof["ref_wav"], prof["ref_text"])

        # Native 1.00x: trim ONLY dead leading silence (-46dB) and preserve 0.13s natural voice tail (-54dB)
        af = (
            "silenceremove=start_periods=1:start_silence=0.02:start_threshold=-46dB,"
            "areverse,silenceremove=start_periods=1:start_silence=0.13:start_threshold=-54dB,areverse,"
            "highpass=f=85,aresample=48000,aformat=channel_layouts=stereo,"
            "loudnorm=I=-15:TP=-1.5:LRA=9"
        )
        run_ffmpeg(["-i", str(raw_wav), "-af", af, "-c:a", "pcm_s16le", str(clean_wav)], desc=f"clause_{sid}_{ci}")
        raw_wav.unlink(missing_ok=True)
        parts.append(clean_wav)

        # Insert calibrated human pause / breath between clauses (NOT after last clause — handled by end_pad_sec)
        if ci < len(clauses) - 1:
            ptype = cl.get("pause", "comma")
            if ptype == "breath":
                gap = synth_subtle_breath_wav(audio_dir / f"{sid}_b{ci}.wav", duration_sec=0.28, seed=seed_base + ci)
            else:
                gap = synth_silence_wav(audio_dir / f"{sid}_p{ci}.wav", duration_sec=0.16)
            parts.append(gap)

    # Clean end-of-scene breathing buffer
    parts.append(synth_silence_wav(audio_dir / f"{sid}_end.wav", duration_sec=end_pad_sec))

    # Concatenate WAV segments seamlessly into final scene MP3
    lst = audio_dir / f"{sid}_concat.txt"
    lst.write_text("\n".join(f"file '{p.as_posix()}'" for p in parts) + "\n", encoding="utf-8")
    out_mp3 = audio_dir / f"{sid}.mp3"
    run_ffmpeg(
        ["-f", "concat", "-safe", "0", "-i", str(lst), "-ar", "48000", "-ac", "2", "-c:a", "libmp3lame", "-q:a", "2", str(out_mp3)],
        desc=f"stitch_{sid}",
    )
    dur = probe_media_info(out_mp3)["duration"]
    return out_mp3, dur


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 9 brand-new / fresh Kids' Room focused scenes with natural spoken Korean spacing & breath clauses!
    scenes: list[dict[str, Any]] = [
        {
            "id": "k01",
            "file": "KakaoTalk_20261208_102116263.mp4",
            "start": 0.5,
            "speed": 1.15,
            "stamp": "KIDS ROOM",
            "sfx": "snap",
            "subtitle_lines": ["좁은 아이방, 침대랑 책상 넣으면", "꽉 막혀 보여서 고민이지?"],
            "clauses": [
                {"spoken": "안녕 인실반 친구들!", "pause": "breath"},
                {"spoken": "두세 평 좁은 아이방, 침대랑 책상 넣으면 꽉 막혀 보이지?", "pause": "scene"},
            ],
        },
        {
            "id": "k02",
            "file": "KakaoTalk_20261208_101857533.mp4",
            "start": 2.0,
            "speed": 1.25,
            "stamp": "STUDY DESK",
            "sfx": None,
            "subtitle_lines": ["창가 쪽으로 긴 우드 책상을", "답답함 없이 쭉 이어 줬어!"],
            "clauses": [
                {"spoken": "이번 울산 우미린 현장은,", "pause": "comma"},
                {"spoken": "창가 쪽으로 긴 우드 책상을 답답함 없이 쭉 이어 줬어!", "pause": "scene"},
            ],
        },
        {
            "id": "k03",
            "file": "KakaoTalk_20261208_102053338.mp4",
            "start": 0.8,
            "speed": 1.20,
            "stamp": "",
            "sfx": "pop",
            "subtitle_lines": ["천장까지 꽉 채운 맞춤 옷장!", "안쪽 수납칸도 진짜 알차지?"],
            "clauses": [
                {"spoken": "옆에는 천장까지 채운 맞춤 옷장,", "pause": "breath"},
                {"spoken": "문 열어 보면, 수납칸이 진짜 알차지?", "pause": "scene"},
            ],
        },
        {
            "id": "k04",
            "file": "KakaoTalk_20261208_102141036.mp4",
            "start": 1.0,
            "speed": 1.20,
            "stamp": "THE ROOM",
            "sfx": "snap",
            "subtitle_lines": ["리바트 더룸 3D 맞춤가구로", "L자 책상·책장을 하나로!"],
            "clauses": [
                {"spoken": "그리고 두 번째 아이방은, 리바트 더룸 쓰리디 맞춤 가구로", "pause": "breath"},
                {"spoken": "엘자 책상이랑 위쪽 책장을 하나로 짰어!", "pause": "scene"},
            ],
        },
        {
            "id": "k05",
            "file": "KakaoTalk_20261208_102133202.mp4",
            "start": 1.0,
            "speed": 1.20,
            "stamp": "SECRET MIRROR",
            "sfx": "pop",
            "subtitle_lines": ["책상 속 거울을 쓱 밀면", "숨은 수납장이 딱 나와!"],
            "clauses": [
                {"spoken": "여기 디테일 봐 봐.", "pause": "comma"},
                {"spoken": "책상 속 거울을 쓱 밀면, 숨은 수납장이 딱 나와!", "pause": "scene"},
            ],
        },
        {
            "id": "k06",
            "file": "KakaoTalk_20261208_102154696.mp4",
            "start": 6.0,
            "speed": 1.25,
            "stamp": "HIDDEN DRAWER",
            "sfx": None,
            "subtitle_lines": ["옷장 안쪽 칸막이 서랍까지", "아이 소품 정리 끝판왕!"],
            "clauses": [
                {"spoken": "옷장 안쪽에는,", "pause": "breath"},
                {"spoken": "소품이랑 양말 정리하기 딱 좋은, 칸막이 서랍까지!", "pause": "scene"},
            ],
        },
        {
            "id": "k07",
            "file": "KakaoTalk_20261208_102218235.mp4",
            "start": 2.5,
            "speed": 1.25,
            "stamp": "MEMO BOARD",
            "sfx": "pop",
            "subtitle_lines": ["문 안쪽에 숨어 있는", "귀여운 자석 메모 보드까지!"],
            "clauses": [
                {"spoken": "심지어 문 안쪽엔,", "pause": "comma"},
                {"spoken": "시간표 붙이는, 자석 메모 보드도 숨어 있어.", "pause": "scene"},
            ],
        },
        {
            "id": "k08",
            "file": "KakaoTalk_20261208_102210897.mp4",
            "start": 1.2,
            "speed": 1.20,
            "stamp": "ARCH BED",
            "sfx": "snap",
            "subtitle_lines": ["부드러운 아치형 수납 침대와", "벽면 선반까지 톤 완벽 매치!"],
            "clauses": [
                {"spoken": "마지막으로, 부드러운 아치형 수납 침대랑", "pause": "breath"},
                {"spoken": "벽면 선반까지, 톤 맞춰서 완벽 세팅!", "pause": "scene"},
            ],
        },
        {
            "id": "k09",
            "file": "KakaoTalk_20261208_102233842.mp4",
            "start": 0.5,
            "speed": 1.15,
            "stamp": "",
            "sfx": "pop",
            "subtitle_lines": ["좁은 아이방 고민이라면 저장!", "댓글에 '아이방' 남겨줘 🙌"],
            "clauses": [
                {"spoken": "좁은 아이방 때문에 고민이라면,", "pause": "breath"},
                {"spoken": "저장해 두고 댓글에 아이방 남겨 줘! 견적 정보 바로 보내 줄게!", "pause": "scene"},
            ],
        },
    ]

    tmp = Path(tempfile.mkdtemp(prefix="woojin_kids_"))
    stage, clips, aud, ovl, sfx_dir = [tmp / d for d in ("src", "clips", "aud", "ovl", "sfx")]
    for d in (stage, clips, aud, ovl, sfx_dir):
        d.mkdir(parents=True, exist_ok=True)

    try:
        # 1) Render fresh Kids' Room cover from HLG-corrected frame of V23 (L-desk + upper cabinets + LED)
        cov_src = tmp / "kids_cover_raw.jpg"
        staged_cov = stage_file_ascii(VIDEO_DIR / "KakaoTalk_20261208_102141036.mp4", stage, "cov_src")
        run_ffmpeg([
            "-ss", "1.5", "-i", str(staged_cov),
            "-vf", "zscale=p=bt709:m=bt709:r=tv,format=yuv420p,eq=brightness=-0.025:contrast=1.09:gamma=0.91:saturation=1.08",
            "-frames:v", "1", "-q:v", "2", str(cov_src),
        ], desc="extract_kids_cover")
        cover_out = OUT_DIR / "cover_아이방_리바트더룸.png"
        render_reels_cover(cov_src, cover_out, line1="좁은 아이방 인테리어", line2="이렇게 해결했어!")
        print(f"[Kids 1/5] 아이방 시그니처 커버 생성 완료: {cover_out}")

        # 2) Synthesize natural 1.00x human-breath narration via Qwen3-TTS (`insil_van_sig`)
        print("[Kids 2/5] 실제 말투 · 어절 띄어쓰기 · 숨쉬는 구간(1.00x 원속도) 음성 합성 중...")
        prof = load_staff_profile("insil_van_sig")
        if prof is None:
            raise FileNotFoundError("insil_van_sig 프로필이 없습니다.")
        cloner = QwenVoiceCloner()

        snap_wav = synth_snap_sfx(sfx_dir / "snap.wav", kind="snap")
        pop_wav = synth_snap_sfx(sfx_dir / "pop.wav", kind="pop")
        sfx_map = {"snap": snap_wav, "pop": pop_wav}

        cursor = 0.0
        audio_segs, sfx_events, timeline = [], [], []
        for idx, sc in enumerate(scenes):
            mp3, vdur = synthesize_human_breath_scene(
                cloner, prof, sc["id"], sc["clauses"], aud, end_pad_sec=0.30, seed_base=100 + idx * 7
            )
            cdur = round(max(2.0, vdur + 0.06), 3)
            st, en = round(cursor, 3), round(cursor + cdur, 3)
            audio_segs.append((mp3, st, cdur))
            if sc.get("sfx") in sfx_map:
                sfx_events.append((sfx_map[sc["sfx"]], st, 0.22))
            full_spoken = " / ".join(c["spoken"] for c in sc["clauses"])
            timeline.append({**sc, "start_sec": st, "end_sec": en, "duration_sec": cdur, "voice_dur_sec": round(vdur, 3)})
            cursor = en
            print(f"            {sc['id']}: {st:05.2f}s~{en:05.2f}s ({cdur:.2f}s) | {full_spoken}")

        total_dur = round(cursor, 3)
        (OUT_DIR / "kidsroom_timeline.json").write_text(
            json.dumps({"total_duration_sec": total_dur, "scenes": timeline}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        # 3) Write copy-paste caption file
        cap_path = OUT_DIR / "caption_아이방_리바트더룸.txt"
        cap_path.write_text(
            "========================================================\n"
            "울산 우미린 34평 아이방 인테리어 전용 릴스·쇼츠 캡션\n"
            "========================================================\n\n"
            f"[커버 이미지]   {cover_out}\n"
            f"[BGM 포함판]   {OUT_DIR / '아이방_리바트더룸_브이로그.mp4'}\n"
            f"[무BGM판]      {OUT_DIR / '아이방_리바트더룸_브이로그_nobgm.mp4'}\n"
            f"[영상 길이]     {total_dur:.1f}초 (9:16, 1080x1920 | 원속도 1.00x 실제 호흡 버전)\n\n"
            "[인스타·유튜브 복붙용 본문]\n"
            "안녕 인실반 친구들! 🙌\n"
            "2~3평 좁은 아이방, 침대랑 책상만 넣어도 꽉 막혀 보여서 고민 많지?\n\n"
            "이번 울산 다운2지구 우미린더시그니처 34평 현장에서는\n"
            "✔️ 창가 쪽 긴 우드 책상 + 천장 끝까지 꽉 채운 맞춤 옷장\n"
            "✔️ 리바트 더룸 3D 맞춤가구 (L자 책상 · 상부 책장 · 옷장 일체형)\n"
            "✔️ 쓱 밀면 나오는 숨은 거울 수납장 & 옷장 속 칸막이 서랍\n"
            "✔️ 문 안쪽 자석 메모 보드 & 부드러운 아치형 수납 침대까지!\n\n"
            "좁은 방도 동선과 수납을 동시에 잡을 수 있어 ✨\n"
            "아이방 인테리어 앞두고 있다면 저장해 두고, 댓글에 '아이방' 남겨주면 자재·견적 안내 보내줄게! 💌\n\n"
            "@insil_van\n\n"
            "#아이방인테리어 #좁은아이방 #리바트더룸 #초등학생방인테리어 #아치형침대 #아이방꾸미기 #울산인테리어 #부산인테리어 #우진디자인 #인실반\n",
            encoding="utf-8",
        )

        # 4) Render 9 fresh HLG-corrected kids' room clips with official @insil_van logo/subtitle layout
        print("[Kids 3/5] HLG 노출 보정 + 공식 로고 배지 + 손글씨 자막 9컷 렌더링 중...")
        rendered = []
        for idx, sc in enumerate(timeline):
            sid = sc["id"]
            c_out = clips / f"k_{idx:02d}_{sid}.mp4"
            ovl_p = make_insilvan_v2_overlay(ovl / f"ovl_{sid}.png", sc["subtitle_lines"], stamp=sc.get("stamp", ""))
            staged = stage_file_ascii(VIDEO_DIR / sc["file"], stage, f"kv_{sid}")
            src_dur = probe_media_info(staged)["duration"]
            start_t = float(sc.get("start", 0.0))
            spd = float(sc.get("speed", 1.20))
            if src_dur - start_t - 0.1 < sc["duration_sec"] * spd:
                start_t = 0.0
                if src_dur - 0.1 < sc["duration_sec"] * spd:
                    spd = max(0.85, (src_dur - 0.1) / sc["duration_sec"])
            render_video_clip(staged, c_out, start_t, sc["duration_sec"], header_png=ovl_p, speed=spd)
            rendered.append(c_out)

        # 5) Master BGM + No-BGM versions
        print("[Kids 4/5] 마림바 브이로그 BGM판 + 무BGM판 마스터링 중...")
        concat_mp4 = tmp / "concat.mp4"
        concat_video_clips(rendered, concat_mp4, tmp)
        vo_wav = tmp / "voice.wav"
        build_synced_voice_track(audio_segs, total_dur, vo_wav, sfx_events=sfx_events)
        bgm_wav = synth_cute_vlog_bgm(tmp / "bgm.wav", duration_sec=total_dur + 2.0)

        for is_bgm, dst_name in [
            (True, "아이방_리바트더룸_브이로그.mp4"),
            (False, "아이방_리바트더룸_브이로그_nobgm.mp4"),
        ]:
            tmp_out = tmp / dst_name
            if is_bgm:
                fc = (
                    f"[1:a]aresample=48000,volume=1.0[vo];"
                    f"[2:a]aresample=48000,aloop=loop=-1:size=2e+09,atrim=0:{total_dur:.3f},"
                    f"volume=0.21,afade=t=in:st=0:d=0.4,afade=t=out:st={max(0.5, total_dur - 1.2):.3f}:d=1.2[bgm];"
                    f"[vo][bgm]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[aout]"
                )
                args = ["-i", str(concat_mp4), "-i", str(vo_wav), "-i", str(bgm_wav), "-filter_complex", fc]
            else:
                fc = "[1:a]aresample=48000,volume=1.0,alimiter=limit=0.95[aout]"
                args = ["-i", str(concat_mp4), "-i", str(vo_wav), "-filter_complex", fc]
            run_ffmpeg([
                *args, "-map", "0:v", "-map", "[aout]",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                "-movflags", "+faststart", "-t", f"{total_dur:.3f}", str(tmp_out),
            ], desc=f"mux_{dst_name}")
            shutil.copy2(tmp_out, OUT_DIR / dst_name)

        mb = (OUT_DIR / "아이방_리바트더룸_브이로그.mp4").stat().st_size / (1024 * 1024)
        print(f"\n[Kids 5/5 완료] 아이방 전용 릴스 (실제 호흡·띄어쓰기 1.00x) 렌더링 성공!")
        print(f"  - BGM판 : {OUT_DIR / '아이방_리바트더룸_브이로그.mp4'} ({mb:.1f} MB, {total_dur:.2f}s)")
        print(f"  - 무BGM : {OUT_DIR / '아이방_리바트더룸_브이로그_nobgm.mp4'}")
        print(f"  - 커버  : {cover_out}")
        print(f"  - 캡션  : {cap_path}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
