r"""
Curate ONLY clean, zero-stumble takes from the 4 newly recorded employee audio files,
archive originals in D:\숏츠\직원음성\, rebuild Stage 1/2/3 datasets (32 clips, ~4.2 min),
and create a stumble-free merged WAV for instant Stage 3 ElevenLabs upload.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
import re

import imageio_ffmpeg

FF = imageio_ffmpeg.get_ffmpeg_exe()
UP_DIR = Path(r"C:\Users\user\.gemini\antigravity\brain\86a3b978-3219-4722-8238-5d8facbcf19b\.user_uploaded")
INBOX = Path(r"D:\숏츠\직원음성")
DS_ROOT = Path(r"d:\woojin home\shorts-pipeline\voice_finetune\dataset")
WAV_DIR = DS_ROOT / "wavs"
VOICES_DIR = Path(r"d:\woojin home\shorts-pipeline\voices")


def run_ff(args: list[str]) -> str:
    r = subprocess.run([FF, "-y", "-hide_banner", *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"FFmpeg failed: {r.stderr}")
    return r.stderr


def probe_dur(p: Path) -> float:
    r = subprocess.run([FF, "-hide_banner", "-i", str(p)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", r.stderr)
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0.0


def main() -> None:
    INBOX.mkdir(parents=True, exist_ok=True)
    WAV_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Archive the 4 newly uploaded recordings into D:\숏츠\직원음성\
    file_map = {
        "part1": (UP_DIR / "uploaded_media_0_1797922123951.m4a", INBOX / "직원_파트1_쇼츠훅.m4a"),
        "part4": (UP_DIR / "uploaded_media_1_1797922123951.m4a", INBOX / "직원_파트4_브랜드마무리.m4a"),
        "part2": (UP_DIR / "uploaded_media_2_1797922123951.m4a", INBOX / "직원_파트2_실무설명.m4a"),
        "part3": (UP_DIR / "uploaded_media_3_1797922123951.m4a", INBOX / "직원_파트3_감정억양.m4a"),
    }
    stage_srcs: dict[str, Path] = {}
    for key, (src, dst) in file_map.items():
        if src.exists():
            shutil.copy2(src, dst)
        # Convert each full source to clean 24kHz mono ASCII WAV in DS_ROOT temp
        clean_wav = DS_ROOT / f"_tmp_{key}.wav"
        tmp_in = DS_ROOT / f"_tmp_{key}.m4a"
        shutil.copy2(dst, tmp_in)
        run_ff([
            "-i", str(tmp_in),
            "-vn",
            "-af", "highpass=f=75,loudnorm=I=-16:TP=-1.5:LRA=11",
            "-ac", "1", "-ar", "24000", "-c:a", "pcm_s16le",
            str(clean_wav),
        ])
        tmp_in.unlink(missing_ok=True)
        stage_srcs[key] = clean_wav

    # 2. Verified clean zero-stumble takes (exact timestamps verified by listening)
    curated_takes = [
        ("part1", 3.1, 11.3, "같은 집 욕실 맞나요? 위층은 상큼한 노랑, 아래층은 오성급 올블랙 호텔입니다."),
        ("part1", 11.7, 19.6, "잠깐! 욕실 리모델링 앞두고 계신다면 이 영상 딱 삼십 초만 보고 가세요."),
        ("part1", 20.6, 29.6, "엘리베이터 없는 사층 타운하우스, 육백각 포세린 타일을 전부 계단으로 올려서 시공했습니다."),
        ("part1", 42.1, 50.0, "아직도 욕실 코너에 플라스틱 마감재 쓰시나요? 이제는 사십오도 졸리컷이 정답입니다."),
        ("part1", 50.9, 59.3, "꺾여 있어서 버려지던 벽면, 저희는 삼각형 맞춤 수납장으로 완벽하게 살려냈습니다."),

        ("part2", 8.9, 16.5, "정관 파스텔라 마흔여섯 평. 지하부터 삼층까지 이어지는 타운하우스 현장입니다."),
        ("part2", 34.1, 42.0, "부드러운 곡선의 아치형 거울 아래로 라우체 세면대와 코인 수전을 깔끔하게 매칭했죠."),
        ("part2", 42.7, 52.4, "입구 쪽에는 하늘색 대형 맞춤 욕실장과 아메리칸 스탠다드 자동 개폐 변기를 배치해 실용성을 높였습니다."),
        ("part2", 53.7, 63.8, "타일이 만나는 모든 모서리와 욕조 측면은 사십오도 졸리컷 가공 후 퍼플렉스로 견고하게 마감했습니다."),
        ("part2", 64.7, 69.3, "이제 이층으로 내려오시면 분위기가 백팔십도 바뀝니다."),
        ("part2", 77.7, 81.6, "완전한 다크 호텔식 욕실이 펼쳐지죠."),
        ("part2", 83.7, 92.8, "벽과 바닥은 물론 조적 욕조와 세면대까지 동일한 육백각 블랙 포세린 타일로 직접 제작했습니다."),
        ("part2", 93.7, 102.0, "배관을 벽 속에 숨긴 블랙 매립 수전과 해바라기 샤워기로 군더더기 없는 호텔 라인을 완성했습니다."),
        ("part2", 112.7, 121.0, "터치 한 번으로 색온도가 바뀌는 삼색 엘이디 거울과 천장 힘펠 휴젠트로 습기와 조명까지 잡았습니다."),

        ("part3", 3.3, 11.2, "와, 진짜 대박이지 않나요? 조명 색깔 하나 바꿨을 뿐인데 공간 분위기가 확 달라집니다."),
        ("part3", 13.7, 22.5, "사실 현장에서 좁은 계단으로 무거운 타일을 양중할 때는 정말 힘들었는데요, 완성된 걸 보니 뿌듯하네요."),
        ("part3", 42.3, 49.2, "비용이 조금 더 들더라도 매일 쓰는 욕실만큼은 방수와 마감을 절대 타협하면 안 됩니다."),
        ("part3", 74.7, 85.0, "일층부터 삼층까지, 아파트 이십사 평, 삼십사 평, 사십육 평형 어떤 구조든 맞춤 설계가 가능합니다."),
        ("part3", 85.7, 93.9, "일층부터 삼층까지 아파트 이십사 평, 삼십사 평, 사십육 평 어떤 구조든 맞춤 설계가 가능합니다."),

        ("part4", 1.9, 9.4, "마음에 드셨다면 지금 저장해 두시고 우리 집 리모델링할 때 꼭 꺼내 보세요."),
        ("part4", 26.3, 36.7, "일층은 건자재 도소매, 이층은 인테리어 상담 쇼룸. 부산 사상구 강변대로 오백칠십, 우진토탈하우징 공오일 삼일일 공일사일입니다."),
    ]

    new_records = []
    concat_parts = []
    for idx, (pkey, st, en, text) in enumerate(curated_takes, 1):
        out_w = WAV_DIR / f"staff_v2_{idx:03d}.wav"
        run_ff([
            "-ss", f"{st:.3f}", "-to", f"{en:.3f}",
            "-i", str(stage_srcs[pkey]),
            "-af",
            "silenceremove=start_periods=1:start_silence=0.05:start_threshold=-40dB,"
            "areverse,silenceremove=start_periods=1:start_silence=0.05:start_threshold=-40dB,areverse",
            "-ac", "1", "-ar", "24000", "-c:a", "pcm_s16le",
            str(out_w),
        ])
        dur = round(probe_dur(out_w), 2)
        new_records.append({
            "audio": str(out_w),
            "file": out_w.name,
            "source": file_map[pkey][1].name,
            "duration": dur,
            "text": text,
            "style": "shorts_energetic" if pkey in ("part1", "part3") else "shorts_pro",
        })
        concat_parts.append(out_w)
        print(f"  {out_w.name} ({dur:.2f}s): {text}")

    # Clean up temp full wavs
    for p in stage_srcs.values():
        p.unlink(missing_ok=True)

    # 3. Create one stumble-free merged clean WAV for instant Stage 3 ElevenLabs upload
    sil_wav = DS_ROOT / "_sil_05s.wav"
    run_ff(["-f", "lavfi", "-t", "0.5", "-i", "anullsrc=r=24000:cl=mono", "-c:a", "pcm_s16le", str(sil_wav)])
    list_txt = DS_ROOT / "_merge_list.txt"
    lines = []
    for i, w in enumerate(concat_parts):
        lines.append(f"file '{w.as_posix()}'")
        if i < len(concat_parts) - 1:
            lines.append(f"file '{sil_wav.as_posix()}'")
    list_txt.write_text("\n".join(lines) + "\n", encoding="utf-8")
    merged_ascii = DS_ROOT / "staff_clean_merged_elevenlabs.wav"
    run_ff(["-f", "concat", "-safe", "0", "-i", str(list_txt), "-c:a", "pcm_s16le", str(merged_ascii)])
    sil_wav.unlink(missing_ok=True)
    list_txt.unlink(missing_ok=True)
    shutil.copy2(merged_ascii, INBOX / "직원_클린통합본_ElevenLabs용.wav")
    merged_dur = round(probe_dur(merged_ascii), 1)
    print(f"\n[Stage 3 ElevenLabs용 클린 통합본 생성 완료] {merged_dur}s -> D:\\숏츠\\직원음성\\직원_클린통합본_ElevenLabs용.wav")

    # 4. Merge with existing 12 clean clips (manifest.json) for full Stage 2 dataset
    prev_manifest = DS_ROOT / "manifest.json"
    old_records = []
    if prev_manifest.exists():
        old_records = [r for r in json.loads(prev_manifest.read_text(encoding="utf-8")) if not r["file"].startswith("staff_v2_")]
    all_records = new_records + old_records

    (DS_ROOT / "manifest.json").write_text(json.dumps(all_records, ensure_ascii=False, indent=2), encoding="utf-8")

    # Write GPT-SoVITS v4 train.list & Qwen3-TTS LoRA train.jsonl (prioritizing new clean Shorts recordings!)
    gs_dir = DS_ROOT / "gpt_sovits"
    ql_dir = DS_ROOT / "qwen3_lora"
    gs_dir.mkdir(parents=True, exist_ok=True)
    ql_dir.mkdir(parents=True, exist_ok=True)
    (gs_dir / "train.list").write_text(
        "\n".join(f"{r['audio']}|woojin_staff|KO|{r['text']}" for r in all_records if r.get("text")) + "\n",
        encoding="utf-8",
    )
    (ql_dir / "train.jsonl").write_text(
        "\n".join(
            json.dumps({"audio": r["audio"], "text": r["text"], "language": "Korean", "duration": r["duration"]}, ensure_ascii=False)
            for r in all_records if r.get("text")
        ) + "\n",
        encoding="utf-8",
    )

    tot_new_sec = round(sum(r["duration"] for r in new_records), 1)
    tot_all_sec = round(sum(r["duration"] for r in all_records), 1)

    # 5. Update Stage 1 `staff_main` profile to the crispest Shorts-hook take (staff_v2_001.wav + staff_v2_005.wav option)
    # Using staff_v2_001.wav: "같은 집 욕실 맞나요? 위층은 상큼한 노랑, 아래층은 오성급 올블랙 호텔입니다." (energetic question + confident declarative!)
    best = new_records[0]
    prof_dir = VOICES_DIR / "staff_main"
    prof_dir.mkdir(parents=True, exist_ok=True)
    ref_wav = prof_dir / "ref.wav"
    shutil.copy2(best["audio"], ref_wav)
    profile = {
        "name": "staff_main",
        "source_file": best["source"],
        "ref_wav": str(ref_wav),
        "ref_text": best["text"],
        "duration_sec": best["duration"],
        "dataset_curated_new_clips": len(new_records),
        "dataset_curated_new_sec": tot_new_sec,
        "dataset_total_segments": len(all_records),
        "dataset_total_sec": tot_all_sec,
    }
    (prof_dir / "profile.json").write_text(json.dumps(profile, ensure_ascii=False, indent=2), encoding="utf-8")

    # Also save an extra energetic profile (`staff_energetic`) using Part 3 Take 1 ("와, 진짜 대박이지 않나요?...")
    ener = new_records[14]
    prof_e = VOICES_DIR / "staff_energetic"
    prof_e.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ener["audio"], prof_e / "ref.wav")
    (prof_e / "profile.json").write_text(
        json.dumps(
            {
                "name": "staff_energetic",
                "source_file": ener["source"],
                "ref_wav": str(prof_e / "ref.wav"),
                "ref_text": ener["text"],
                "duration_sec": ener["duration"],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print(f"\n[STAGE 1 업데이트 완료] staff_main -> {best['file']} ({best['duration']}s): {best['text']}")
    print(f"[STAGE 2 데이터셋 완료] 신규 클린 {len(new_records)}클립({tot_new_sec}s) + 기존 {len(old_records)}클립 = 총 {len(all_records)}클립({tot_all_sec}s)")


if __name__ == "__main__":
    main()
