r"""
Stage 3: ElevenLabs Voice Clone API 연동 모듈 (방송·성우급 한국어 자연스러움)
- .env 에 ELEVENLABS_API_KEY 를 입력하면 즉시 작동
- create_elevenlabs_voice(): 직원 녹음 파일들(D:\숏츠\직원음성\*.m4a)을 업로드해 Instant Voice Clone 생성
- synthesize_elevenlabs(): Multilingual v2 / Flash v2.5 로 자연스러운 한국어 쇼츠 내레이션 합성
"""
from __future__ import annotations

import os
from pathlib import Path

import requests

from media_utils import probe_media_info, run_ffmpeg

BASE_URL = "https://api.elevenlabs.io/v1"


def get_elevenlabs_key() -> str | None:
    return os.getenv("ELEVENLABS_API_KEY") or None


def create_elevenlabs_voice(
    name: str,
    sample_files: list[Path],
    api_key: str | None = None,
    description: str = "우진토탈하우징 공식 직원 내레이션 음성",
) -> str:
    """Upload one or more employee recordings to ElevenLabs Instant Voice Cloning and return voice_id."""
    key = api_key or get_elevenlabs_key()
    if not key:
        raise RuntimeError("ELEVENLABS_API_KEY가 .env에 설정되어 있지 않습니다.")
    files_payload = []
    opened = []
    try:
        for fp in sample_files:
            f = open(fp, "rb")
            opened.append(f)
            files_payload.append(("files", (fp.name, f, "application/octet-stream")))
        resp = requests.post(
            f"{BASE_URL}/voices/add",
            headers={"xi-api-key": key},
            data={"name": name, "description": description, "remove_background_noise": "true"},
            files=files_payload,
            timeout=60,
        )
        resp.raise_for_status()
        vid = resp.json()["voice_id"]
        print(f"[ElevenLabs] 직원 보이스 클론 등록 완료! voice_id={vid}")
        return vid
    finally:
        for f in opened:
            f.close()


def synthesize_elevenlabs(
    text: str,
    out_mp3: Path,
    voice_id: str | None = None,
    api_key: str | None = None,
    model_id: str = "eleven_multilingual_v2",
    stability: float = 0.44,
    similarity_boost: float = 0.84,
    style: float = 0.32,
) -> float:
    """Synthesize Korean narration using ElevenLabs Voice Clone API and return exact duration."""
    key = api_key or get_elevenlabs_key()
    vid = voice_id or os.getenv("ELEVENLABS_VOICE_ID")
    if not key or not vid:
        raise RuntimeError(
            "ElevenLabs 사용을 위해 .env에 ELEVENLABS_API_KEY와 ELEVENLABS_VOICE_ID를 설정하거나 "
            "`python shorts-pipeline\\train_voice.py --upload-elevenlabs`를 먼저 실행해 주세요."
        )

    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    raw_mp3 = out_mp3.with_name(out_mp3.stem + "_el_raw.mp3")
    resp = requests.post(
        f"{BASE_URL}/text-to-speech/{vid}",
        headers={
            "xi-api-key": key,
            "Accept": "audio/mpeg",
            "Content-Type": "application/json",
        },
        json={
            "text": text,
            "model_id": model_id,
            "voice_settings": {
                "stability": stability,
                "similarity_boost": similarity_boost,
                "style": style,
                "use_speaker_boost": True,
            },
        },
        timeout=60,
    )
    resp.raise_for_status()
    raw_mp3.write_bytes(resp.content)

    # Clean leading/trailing silence without any atempo distortion
    run_ffmpeg(
        [
            "-i", str(raw_mp3),
            "-af",
            "silenceremove=start_periods=1:start_silence=0.04:start_threshold=-42dB,"
            "areverse,silenceremove=start_periods=1:start_silence=0.04:start_threshold=-42dB,areverse",
            "-c:a", "libmp3lame",
            "-q:a", "2",
            str(out_mp3),
        ],
        desc=f"el_trim({out_mp3.name})",
    )
    raw_mp3.unlink(missing_ok=True)
    return max(0.8, probe_media_info(out_mp3)["duration"])
