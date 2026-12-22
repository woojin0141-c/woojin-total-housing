"""
Extract 100% clean isolated @insil_van signature voice from real viral @insil_van Reel
using Demucs GPU vocal separation, and register it as `voices/insil_van_sig/profile.json`
for Qwen3-TTS local GPU voice cloning!
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
VOICES_DIR = HERE / "voices" / "insil_van_sig"
REF_MP4 = Path(r"C:\Users\wooji\.gemini\antigravity\brain\3f12f9db-d4f0-4cc8-81f9-7bd410ac63ab\scratch\insil_van_refs\DIcw8SrhHRQ.mp4")

# Exact verified Korean transcript of DIcw8SrhHRQ 0.0s - 10.6s
REF_TEXT = (
    "안녕 인실반 친구들! 지난편에 이어 구축아파트 변신 삼편! 렛츠고! "
    "거실 벽면은 목작업 후에 필름으로 마감해서 무몰딩, 무걸레받이가 가능했어!"
)


def main() -> None:
    VOICES_DIR.mkdir(parents=True, exist_ok=True)
    tmp_dir = VOICES_DIR / "_demucs_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    full_wav = tmp_dir / "reel_full.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(REF_MP4), "-vn", "-ar", "44100", "-ac", "2", str(full_wav)],
        check=True,
    )

    print("[1/3] Running Demucs htdemucs --two-stems=vocals on GPU...")
    subprocess.run(
        [
            sys.executable, "-m", "demucs",
            "--two-stems=vocals",
            "-n", "htdemucs",
            "-o", str(tmp_dir),
            str(full_wav),
        ],
        check=True,
    )

    vocals_wav = tmp_dir / "htdemucs" / "reel_full" / "vocals.wav"
    if not vocals_wav.exists():
        raise FileNotFoundError(f"Demucs output missing: {vocals_wav}")

    print("[2/3] Slicing clean 10.2s reference clip (0.4s - 10.6s) at 24kHz mono...")
    ref_wav = VOICES_DIR / "ref.wav"
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-ss", "0.40", "-to", "10.60",
            "-i", str(vocals_wav),
            "-af", "highpass=f=100,loudnorm=I=-16:TP=-1.5:LRA=10",
            "-ac", "1", "-ar", "24000", "-c:a", "pcm_s16le",
            str(ref_wav),
        ],
        check=True,
    )

    # Also save a small MP3 preview to verify vocal cleanliness
    preview_mp3 = VOICES_DIR / "ref_preview.mp3"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(ref_wav), "-c:a", "libmp3lame", "-b:a", "128k", str(preview_mp3)],
        check=True,
    )

    # Also save full isolated vocal WAV to Google Drive backup for office PC reuse!
    drive_voice_dir = Path(r"G:\내 드라이브\woojinhome\_shorts_handoff\인실반_시그니처음성")
    if drive_voice_dir.parent.exists():
        drive_voice_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ref_wav, drive_voice_dir / "insil_van_sig_ref.wav")
        shutil.copy2(vocals_wav, drive_voice_dir / "insil_van_DIcw8SrhHRQ_vocals_full.wav")

    profile = {
        "name": "insil_van_sig",
        "source_reel": "https://www.instagram.com/reel/DIcw8SrhHRQ/",
        "ref_wav": str(ref_wav),
        "ref_text": REF_TEXT,
        "duration_sec": 10.2,
    }
    (VOICES_DIR / "profile.json").write_text(json.dumps(profile, ensure_ascii=False, indent=2), encoding="utf-8")
    shutil.rmtree(tmp_dir, ignore_errors=True)
    print(f"[3/3] DONE! Registered @insil_van signature voice profile at: {VOICES_DIR / 'profile.json'}")


if __name__ == "__main__":
    main()
