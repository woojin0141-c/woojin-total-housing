"""
Stage 2: GPT-SoVITS v4 로컬 API 연동 클라이언트
GPT-SoVITS v4 API 서버(기본 http://127.0.0.1:9880)가 실행 중이면
파인튜닝된 회사 직원 음성 모델로 초고품질 한국어 내레이션을 합성합니다.
"""
from __future__ import annotations

import os
from pathlib import Path

import requests

from media_utils import probe_media_info, run_ffmpeg

DEFAULT_GPTSOVITS_URL = os.getenv("GPTSOVITS_API_URL", "http://127.0.0.1:9880")


def is_gptsovits_running(base_url: str = DEFAULT_GPTSOVITS_URL) -> bool:
    try:
        r = requests.get(f"{base_url}/", timeout=2)
        return r.status_code < 500
    except Exception:
        return False


def synthesize_gptsovits(
    text: str,
    out_mp3: Path,
    ref_wav: str,
    ref_text: str,
    base_url: str = DEFAULT_GPTSOVITS_URL,
    speed_factor: float = 1.0,
) -> float:
    """Call local GPT-SoVITS v4 api_v2.py /tts endpoint and save trimmed MP3."""
    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    raw_wav = out_mp3.with_name(out_mp3.stem + "_gs_raw.wav")
    payload = {
        "text": text,
        "text_lang": "ko",
        "ref_audio_path": ref_wav,
        "prompt_text": ref_text,
        "prompt_lang": "ko",
        "text_split_method": "cut5",
        "speed_factor": speed_factor,
        "media_type": "wav",
    }
    resp = requests.post(f"{base_url}/tts", json=payload, timeout=90)
    resp.raise_for_status()
    raw_wav.write_bytes(resp.content)

    run_ffmpeg(
        [
            "-i", str(raw_wav),
            "-af",
            "silenceremove=start_periods=1:start_silence=0.04:start_threshold=-42dB,"
            "areverse,silenceremove=start_periods=1:start_silence=0.04:start_threshold=-42dB,areverse",
            "-c:a", "libmp3lame",
            "-q:a", "2",
            str(out_mp3),
        ],
        desc=f"gs_trim({out_mp3.name})",
    )
    raw_wav.unlink(missing_ok=True)
    return max(0.8, probe_media_info(out_mp3)["duration"])
