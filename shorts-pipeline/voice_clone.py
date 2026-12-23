"""
Stage 1 + Stage 2/3 Unified Employee Voice Engine:
- Stage 1 (Zero-Shot Pro Tuned, Local RTX GPU):
  * Clean complete-sentence reference clip (no mid-word cutoff, no harsh metallic denoising)
  * ZERO FFmpeg `atempo` distortion (native 1.0x Qwen3-TTS output)
  * `normalize_korean_for_tts()` converts numbers/units/English (600각, 3F, LED, 45도) to natural spoken Hangul
  * `synthesize_paragraph_aligned()` synthesizes cohesive multi-sentence paragraphs continuously
    so human breathing & prosody flow naturally, then splits cleanly on natural pauses for exact visual sync!
- Stage 2 (Local Fine-Tuned): GPT-SoVITS v4 API client (`voice_finetune/gptsovits_client.py`)
- Stage 3 (Studio Cloud API): ElevenLabs Multilingual v2 Voice Clone (`elevenlabs_voice.py`)
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from google import genai
from google.genai import types

from media_utils import get_ffmpeg_exe, probe_media_info, run_ffmpeg

VOICES_DIR = Path(__file__).resolve().parent / "voices"
DEFAULT_STAFF_INBOX = Path(r"D:\숏츠\직원음성")
AUDIO_EXTS = {".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".mp4", ".mov"}

DEFAULT_QWEN_MODELS = [
    "Qwen/Qwen3-TTS-12Hz-1.7B-Base",
    "Qwen/Qwen3-TTS-12Hz-0.6B-Base",
]


def _load_env() -> None:
    here = Path(__file__).resolve().parent
    for p in [here / ".env", here.parent / ".env"]:
        if p.exists():
            load_dotenv(p, override=False)


def normalize_korean_for_tts(text: str) -> str:
    """
    Convert interior specs/numbers/English abbreviations AND long compound Korean words
    into natural spoken Korean phrasing with clean spacing for TTS synthesis ONLY.
    """
    replacements = [
        (r"아메리칸스탠다드", "아메리칸 스탠다드"),
        (r"정관파스텔라", "정관 파스텔라"),
        (r"우진토탈하우징", "우진 토탈 하우징"),
        (r"우진인테리어디자인", "우진 인테리어 디자인"),
        (r"자동개폐", "자동 개폐"),
        (r"조적욕조", "조적 욕조"),
        (r"코인수전", "코인 수전"),
        (r"매립수전", "매립 수전"),
        (r"타일세면대", "타일 세면대"),
        (r"맞춤수납장", "맞춤 수납장"),
        (r"욕실장", "욕실장"),
        (r"600각", "육백각"),
        (r"46\.4평형?", "마흔여섯 평"),
        (r"46평", "마흔여섯 평"),
        (r"33평형?", "서른세 평"),
        (r"45도|45°", "사십오도"),
        (r"180도|180°", "백팔십도"),
        (r"5성급", "오성급"),
        (r"4개\s*층", "네 개 층"),
        (r"3색\s*LED", "삼색 엘이디"),
        (r"LED", "엘이디"),
        (r"3F|3층", "삼층"),
        (r"2F|2층", "이층"),
        (r"1F|1층", "일층"),
        (r"VS|vs", "대"),
        (r"AI", "에이아이"),
        (r"엘베", "엘리베이터"),
    ]
    out = text
    for pat, rep in replacements:
        out = re.sub(pat, rep, out)
    return out


def find_latest_staff_sample(inbox: Path = DEFAULT_STAFF_INBOX) -> Path | None:
    if not inbox.exists():
        return None
    files = [
        p for p in inbox.iterdir()
        if p.is_file() and p.suffix.lower() in AUDIO_EXTS and p.stat().st_size > 8_000
    ]
    return max(files, key=lambda p: p.stat().st_mtime) if files else None


def transcribe_reference_audio(wav_path: Path, api_key: str | None = None) -> str:
    _load_env()
    key = api_key or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY가 없어 참조 음성을 자동 전사할 수 없습니다.")
    client = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=40_000))
    data = wav_path.read_bytes()
    prompt = "이 한국어 음성의 발화 내용을 문장부호 포함하여 들리는 그대로 정확하게 받아적어 주세요. 순수 대사만 출력하세요."
    for mdl in ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.5-flash"]:
        try:
            resp = client.models.generate_content(
                model=mdl,
                contents=[types.Part.from_bytes(data=data, mime_type="audio/wav"), prompt],
            )
            txt = (resp.text or "").strip().strip('"').strip("'")
            if txt:
                return txt
        except Exception as e:
            print(f"[Voice Transcribe] {mdl} failed: {e}")
    raise RuntimeError("참조 음성 자동 전사에 실패했습니다.")


def prepare_clean_reference_wav(
    src_media: Path,
    dst_wav: Path,
    start_sec: float = 0.0,
    max_sec: float = 11.0,
) -> Path:
    """
    Extract clean 24kHz mono WAV with gentle highpass + loudness normalization
    (avoiding aggressive afftdn which introduces metallic artifacts) and snap end to silence.
    """
    dst_wav.parent.mkdir(parents=True, exist_ok=True)
    tmp_in = dst_wav.parent / f"_raw_input{src_media.suffix.lower()}"
    tmp_full = dst_wav.parent / "_full_clean.wav"
    shutil.copy2(src_media, tmp_in)
    try:
        run_ffmpeg(
            [
                "-ss", f"{start_sec:.2f}",
                "-t", f"{max_sec + 4.0:.2f}",
                "-i", str(tmp_in),
                "-vn",
                "-af", "highpass=f=75,loudnorm=I=-16:TP=-1.5:LRA=11",
                "-ac", "1", "-ar", "24000", "-c:a", "pcm_s16le",
                str(tmp_full),
            ],
            desc="extract_ref_clean",
        )
        # Snap end to a natural pause near max_sec (avoid cutting mid-sentence!)
        ff = get_ffmpeg_exe()
        det = subprocess.run(
            [ff, "-hide_banner", "-i", str(tmp_full), "-af", "silencedetect=noise=-35dB:d=0.30", "-f", "null", "-"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        sil_starts = [float(x) for x in re.findall(r"silence_start:\s*([\d.]+)", det.stderr)]
        candidates = [s for s in sil_starts if 5.0 <= s <= max_sec + 1.5]
        cut_end = candidates[-1] + 0.10 if candidates else min(max_sec, probe_media_info(tmp_full)["duration"])
        run_ffmpeg(
            ["-ss", "0", "-to", f"{cut_end:.3f}", "-i", str(tmp_full), "-c:a", "pcm_s16le", str(dst_wav)],
            desc="snap_ref_sentence",
        )
    finally:
        tmp_in.unlink(missing_ok=True)
        tmp_full.unlink(missing_ok=True)
    return dst_wav


def register_staff_voice(
    source_path: Path,
    profile_name: str = "staff_main",
    ref_text: str | None = None,
    start_sec: float = 0.0,
    max_sec: float = 11.0,
) -> dict[str, Any]:
    if not source_path.exists():
        raise FileNotFoundError(f"음성 샘플 파일을 찾을 수 없습니다: {source_path}")
    prof_dir = VOICES_DIR / profile_name
    prof_dir.mkdir(parents=True, exist_ok=True)
    ref_wav = prof_dir / "ref.wav"

    print(f"[Voice Train] 완결 문장 참조 오디오 추출 중: {source_path.name}")
    prepare_clean_reference_wav(source_path, ref_wav, start_sec=start_sec, max_sec=max_sec)
    dur = probe_media_info(ref_wav)["duration"]
    if dur < 2.5:
        raise ValueError(f"추출된 음성이 너무 짧습니다 ({dur:.1f}초).")

    if not ref_text:
        ref_text = transcribe_reference_audio(ref_wav)
    print(f"[Voice Train] 참조 대사 ({dur:.1f}초): {ref_text}")

    profile = {
        "name": profile_name,
        "source_file": str(source_path),
        "ref_wav": str(ref_wav),
        "ref_text": ref_text,
        "duration_sec": round(dur, 2),
    }
    (prof_dir / "profile.json").write_text(json.dumps(profile, ensure_ascii=False, indent=2), encoding="utf-8")
    return profile


def load_staff_profile(profile_name: str = "staff_main") -> dict[str, Any] | None:
    p = VOICES_DIR / profile_name / "profile.json"
    if not p.exists():
        return None
    data = json.loads(p.read_text(encoding="utf-8"))
    local_wav = VOICES_DIR / profile_name / "ref.wav"
    if local_wav.exists():
        data["ref_wav"] = str(local_wav)
    elif not Path(data.get("ref_wav", "")).exists():
        return None
    return data


def _find_best_split_points(wav_path: Path, sentences: list[str], total_dur: float) -> list[tuple[float, float]]:
    """
    Split a continuously synthesized multi-sentence paragraph WAV into exact per-scene slices
    by aligning expected proportional boundaries to the nearest detected inter-sentence silence!
    """
    n = len(sentences)
    if n <= 1:
        return [(0.0, total_dur)]

    ff = get_ffmpeg_exe()
    r = subprocess.run(
        [ff, "-hide_banner", "-i", str(wav_path), "-af", "silencedetect=noise=-34dB:d=0.14", "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    starts = [float(x) for x in re.findall(r"silence_start:\s*([\d.]+)", r.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end:\s*([\d.]+)", r.stderr)]
    mids = []
    for i, s in enumerate(starts):
        e = ends[i] if i < len(ends) else s + 0.15
        mid = 0.5 * (s + e)
        if 0.45 < mid < total_dur - 0.45:
            mids.append((mid, e - s))

    # Proportional expected boundaries based on Hangul/character count
    lens = [max(4, len(re.sub(r"\s+", "", s))) for s in sentences]
    tot_len = sum(lens)
    cum = 0
    cuts = [0.0]
    used_mids: set[float] = set()
    for i in range(n - 1):
        cum += lens[i]
        expected = total_dur * (cum / tot_len)
        # Snap to nearest natural pause within +/- 1.45s of expected boundary
        window = [(m, d) for (m, d) in mids if abs(m - expected) <= 1.45 and m > cuts[-1] + 0.65 and m not in used_mids]
        if window:
            # Prefer close + slightly longer pause
            best_m = min(window, key=lambda x: abs(x[0] - expected) - min(0.25, x[1] * 0.4))[0]
            cuts.append(best_m)
            used_mids.add(best_m)
        else:
            cuts.append(max(cuts[-1] + 0.7, expected))
    cuts.append(total_dur)

    return [(round(cuts[i], 3), round(cuts[i + 1], 3)) for i in range(n)]


class QwenVoiceCloner:
    """Reusable GPU-accelerated Qwen3-TTS zero-shot voice cloner (Stage 1 Pro Tuned)."""

    def __init__(self, model_id: str | None = None):
        import torch
        from qwen_tts import Qwen3TTSModel

        self.device = "cuda:0" if torch.cuda.is_available() else "cpu"
        if self.device.startswith("cuda"):
            major, _minor = torch.cuda.get_device_capability(0)
            if major >= 8:
                dtype = torch.bfloat16
                default_list = DEFAULT_QWEN_MODELS
            else:
                # Turing/Volta (e.g., Laptop GTX 1660 Ti sm_75): float32 + 0.6B avoids fp16 NaN overflow & fits 6GB VRAM
                dtype = torch.float32
                default_list = ["Qwen/Qwen3-TTS-12Hz-0.6B-Base", "Qwen/Qwen3-TTS-12Hz-1.7B-Base"]
        else:
            dtype = torch.float32
            default_list = ["Qwen/Qwen3-TTS-12Hz-0.6B-Base"]
        candidates = [model_id] if model_id else default_list
        last_err = None
        for mid in candidates:
            try:
                print(f"[Qwen3-TTS] 모델 로드 중: {mid} ({self.device}, {dtype})...")
                self.model = Qwen3TTSModel.from_pretrained(mid, device_map=self.device, dtype=dtype)
                self.model_id = mid
                break
            except Exception as e:
                last_err = e
                print(f"[Qwen3-TTS] {mid} 로드 실패 ({e}), 다음 모델 시도...")
        else:
            raise RuntimeError(f"Qwen3-TTS 모델 로드 실패: {last_err}")

        self._cached_prompt: Any = None
        self._cached_key: tuple[str, str] | None = None

    def _get_prompt(self, ref_wav: str, ref_text: str) -> Any:
        key = (ref_wav, ref_text)
        if self._cached_key == key and self._cached_prompt is not None:
            return self._cached_prompt
        if hasattr(self.model, "create_voice_clone_prompt"):
            self._cached_prompt = self.model.create_voice_clone_prompt(ref_audio=ref_wav, ref_text=ref_text)
            self._cached_key = key
            return self._cached_prompt
        return None

    def _generate_raw_wav(self, spoken_text: str, out_wav: Path, ref_wav: str, ref_text: str) -> float:
        import soundfile as sf

        prompt_items = self._get_prompt(ref_wav, ref_text)
        if prompt_items is not None:
            wavs, sr = self.model.generate_voice_clone(
                text=spoken_text,
                language="Korean",
                voice_clone_prompt=prompt_items,
            )
        else:
            wavs, sr = self.model.generate_voice_clone(
                text=spoken_text,
                language="Korean",
                ref_audio=ref_wav,
                ref_text=ref_text,
            )
        out_wav.parent.mkdir(parents=True, exist_ok=True)
        sf.write(str(out_wav), wavs[0], sr)
        return probe_media_info(out_wav)["duration"]

    def synthesize_to_mp3(
        self,
        text: str,
        out_mp3: Path,
        ref_wav: str,
        ref_text: str,
        speed_factor: float = 1.0,
    ) -> float:
        """Synthesize single text at native 1.0x (no metallic atempo distortion) with Hangul pronunciation normalization."""
        out_mp3.parent.mkdir(parents=True, exist_ok=True)
        raw_wav = out_mp3.with_name(out_mp3.stem + "_raw.wav")
        spoken = normalize_korean_for_tts(text)
        self._generate_raw_wav(spoken, raw_wav, ref_wav, ref_text)

        af = [
            "silenceremove=start_periods=1:start_silence=0.04:start_threshold=-42dB,"
            "areverse,silenceremove=start_periods=1:start_silence=0.04:start_threshold=-42dB,areverse"
        ]
        if abs(speed_factor - 1.0) > 0.015:
            af.insert(0, f"atempo={speed_factor:.3f}")
        run_ffmpeg(["-i", str(raw_wav), "-af", ",".join(af), "-c:a", "libmp3lame", "-q:a", "2", str(out_mp3)], desc="clone_mp3")
        raw_wav.unlink(missing_ok=True)
        return max(0.85, probe_media_info(out_mp3)["duration"])

    def synthesize_paragraph_aligned(
        self,
        scene_texts: list[tuple[str, str]],
        out_dir: Path,
        ref_wav: str,
        ref_text: str,
        group_name: str = "p0",
    ) -> list[tuple[str, Path, float]]:
        """
        Stage 1 Core Naturalness Upgrade:
        Synthesize 2~4 consecutive scenes as ONE continuous Korean paragraph so breathing,
        intonation arcs, and transitions sound 100% human, then split cleanly on natural pauses!
        """
        spoken_list = [normalize_korean_for_tts(txt) for _, txt in scene_texts]
        joined = " ".join(spoken_list)
        para_raw = out_dir / f"{group_name}_raw.wav"
        para_trim = out_dir / f"{group_name}_trim.wav"

        self._generate_raw_wav(joined, para_raw, ref_wav, ref_text)
        # Trim outer leading/trailing silence only
        run_ffmpeg(
            [
                "-i", str(para_raw),
                "-af",
                "silenceremove=start_periods=1:start_silence=0.05:start_threshold=-42dB,"
                "areverse,silenceremove=start_periods=1:start_silence=0.05:start_threshold=-42dB,areverse",
                "-c:a", "pcm_s16le",
                str(para_trim),
            ],
            desc=f"trim_para({group_name})",
        )
        para_raw.unlink(missing_ok=True)

        tot_dur = probe_media_info(para_trim)["duration"]
        bounds = _find_best_split_points(para_trim, spoken_list, tot_dur)

        results: list[tuple[str, Path, float]] = []
        for (sid, _raw_txt), (st, en) in zip(scene_texts, bounds):
            out_mp3 = out_dir / f"{sid}.mp3"
            dur = max(0.85, en - st)
            run_ffmpeg(
                [
                    "-ss", f"{st:.3f}", "-to", f"{en:.3f}",
                    "-i", str(para_trim),
                    "-c:a", "libmp3lame", "-q:a", "2",
                    str(out_mp3),
                ],
                desc=f"slice_{sid}",
            )
            real_dur = max(0.85, probe_media_info(out_mp3)["duration"])
            results.append((sid, out_mp3, real_dur))

        para_trim.unlink(missing_ok=True)
        return results
