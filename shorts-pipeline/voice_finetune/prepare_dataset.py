"""
Slice & inspect both employee voice recordings (직원_녹음목소리.m4a, 직원_녹음2.m4a)
on natural silences, transcribe every complete sentence via Gemini, and build:
- Best clean complete-sentence reference clip for Stage 1 (Qwen3-TTS)
- Full sliced+transcribed dataset for Stage 2 (GPT-SoVITS v4 & Qwen3-TTS LoRA)
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types
import imageio_ffmpeg

load_dotenv(r"d:\woojin home\.env")
FF = imageio_ffmpeg.get_ffmpeg_exe()
INBOX = Path(r"D:\숏츠\직원음성")
DS_ROOT = Path(r"d:\woojin home\shorts-pipeline\voice_finetune\dataset")
WAV_DIR = DS_ROOT / "wavs"
WAV_DIR.mkdir(parents=True, exist_ok=True)


def run_ff(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run([FF, "-y", "-hide_banner", *args], capture_output=True, text=True, encoding="utf-8", errors="replace")


def detect_speech_segments(wav_path: Path, min_sil: float = 0.35, thresh: str = "-35dB") -> list[tuple[float, float]]:
    r = run_ff(["-i", str(wav_path), "-af", f"silencedetect=noise={thresh}:d={min_sil}", "-f", "null", "-"])
    txt = r.stderr
    m_dur = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", txt)
    total = int(m_dur.group(1)) * 3600 + int(m_dur.group(2)) * 60 + float(m_dur.group(3)) if m_dur else 50.0

    starts = [float(x) for x in re.findall(r"silence_start:\s*([\d.]+)", txt)]
    ends = [float(x) for x in re.findall(r"silence_end:\s*([\d.]+)", txt)]

    # Build speech intervals between silences
    intervals: list[tuple[float, float]] = []
    cur = 0.0
    for i, s_st in enumerate(starts):
        if s_st - cur > 0.4:
            intervals.append((cur, s_st))
        cur = ends[i] if i < len(ends) else total
    if total - cur > 0.4:
        intervals.append((cur, total))

    # Merge tiny adjacent segments into natural 4~10s complete chunks
    merged: list[tuple[float, float]] = []
    for st, en in intervals:
        if not merged:
            merged.append((st, en))
        else:
            prev_st, prev_en = merged[-1]
            if (en - prev_st) <= 9.8:
                merged[-1] = (prev_st, en)
            else:
                merged.append((st, en))
    return [(max(0.0, s - 0.08), min(total, e + 0.12)) for s, e in merged if (e - s) >= 2.0]


def transcribe_wav(client: genai.Client, wav_path: Path) -> str:
    data = wav_path.read_bytes()
    prompt = "이 한국어 음성의 대사를 문장부호 포함하여 들리는 그대로 정확하게 받아적으세요. 순수 대사만 출력하세요."
    for mdl in ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.5-flash"]:
        try:
            resp = client.models.generate_content(
                model=mdl,
                contents=[types.Part.from_bytes(data=data, mime_type="audio/wav"), prompt],
            )
            t = (resp.text or "").strip().strip('"').strip("'")
            if t:
                return t
        except Exception as e:
            print(f"  [retry {mdl}] {e}")
    return ""


def main() -> None:
    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"), http_options=types.HttpOptions(timeout=45_000))
    sources = sorted([p for p in INBOX.iterdir() if p.suffix.lower() in {".m4a", ".wav", ".mp3"}])
    if not sources:
        raise SystemExit(f"No audio files in {INBOX}")

    records = []
    seg_idx = 0
    for src in sources:
        tmp_wav = DS_ROOT / f"_full_{seg_idx}.wav"
        # Clean 24kHz mono with gentle highpass + loudnorm (no harsh metallic afftdn!)
        shutil.copy2(src, DS_ROOT / f"_src_{seg_idx}{src.suffix.lower()}")
        run_ff([
            "-i", str(DS_ROOT / f"_src_{seg_idx}{src.suffix.lower()}"),
            "-vn", "-af", "highpass=f=75,loudnorm=I=-16:TP=-1.5:LRA=11",
            "-ac", "1", "-ar", "24000", "-c:a", "pcm_s16le", str(tmp_wav),
        ])
        (DS_ROOT / f"_src_{seg_idx}{src.suffix.lower()}").unlink(missing_ok=True)
        segs = detect_speech_segments(tmp_wav)
        print(f"[Dataset] {src.name}: detected {len(segs)} complete segments")
        for st, en in segs:
            seg_idx += 1
            out_w = WAV_DIR / f"staff_{seg_idx:03d}.wav"
            run_ff(["-ss", f"{st:.3f}", "-to", f"{en:.3f}", "-i", str(tmp_wav), "-c:a", "pcm_s16le", str(out_w)])
            dur = round(en - st, 2)
            text = transcribe_wav(client, out_w)
            print(f"  {out_w.name} ({dur:.2f}s): {text}")
            records.append({"audio": str(out_w), "file": out_w.name, "source": src.name, "duration": dur, "text": text})
        tmp_wav.unlink(missing_ok=True)

    # Save Stage 2 datasets: GPT-SoVITS .list & Qwen3-TTS LoRA .jsonl
    gptsovits_dir = DS_ROOT / "gpt_sovits"
    qwen_dir = DS_ROOT / "qwen3_lora"
    gptsovits_dir.mkdir(parents=True, exist_ok=True)
    qwen_dir.mkdir(parents=True, exist_ok=True)

    # GPT-SoVITS format: wav_path|speaker_name|KO|text
    list_lines = [f"{r['audio']}|woojin_staff|KO|{r['text']}" for r in records if r["text"]]
    (gptsovits_dir / "train.list").write_text("\n".join(list_lines) + "\n", encoding="utf-8")

    # Qwen3-TTS LoRA JSONL format
    jsonl_lines = [
        json.dumps({"audio": r["audio"], "text": r["text"], "language": "Korean", "duration": r["duration"]}, ensure_ascii=False)
        for r in records if r["text"]
    ]
    (qwen_dir / "train.jsonl").write_text("\n".join(jsonl_lines) + "\n", encoding="utf-8")
    (DS_ROOT / "manifest.json").write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")

    # Pick the BEST 6.0~9.5s complete-sentence clip (ends with ., ?, !, 요, 다) for Stage 1 Qwen3-TTS zero-shot!
    def _score(r: dict) -> float:
        t = r["text"]
        if not t:
            return -100.0
        dur = r["duration"]
        score = 10.0 - abs(dur - 7.8)
        if t[-1] in ".?!요다":
            score += 5.0
        if "AI" in t or "인공지능" in t:
            score -= 1.0  # Prefer natural conversational sentence over meta-reading if available
        return score

    best = max(records, key=_score)
    prof_dir = Path(r"d:\woojin home\shorts-pipeline\voices\staff_main")
    prof_dir.mkdir(parents=True, exist_ok=True)
    ref_wav = prof_dir / "ref.wav"
    shutil.copy2(best["audio"], ref_wav)
    profile = {
        "name": "staff_main",
        "source_file": best["source"],
        "ref_wav": str(ref_wav),
        "ref_text": best["text"],
        "duration_sec": best["duration"],
        "dataset_total_segments": len(records),
        "dataset_total_sec": round(sum(r["duration"] for r in records), 2),
    }
    (prof_dir / "profile.json").write_text(json.dumps(profile, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n[BEST STAGE-1 REF SELECTED] {best['file']} ({best['duration']}s): {best['text']}")
    print(f"[STAGE-2 DATASET READY] {len(records)} clips, total {profile['dataset_total_sec']}s -> {DS_ROOT}")


if __name__ == "__main__":
    main()
