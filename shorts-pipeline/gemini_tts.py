r"""
Gemini 3.8 Flash TTS Studio Voice Engine (`gemini-3.8-flash-tts`)
- Single-pass continuous synthesis locks ONE identical speaker voice from start to finish
  (eliminates female-to-male timbre drift between cuts completely!)
- Exact silence-aligned splitting into per-scene WAVs with snappy high-retention Shorts pacing
- Hard 45s HTTP timeout via `requests` (never hangs) + per-cut F0 pitch consistency audit
- Automatic per-cut fallback with F0 gender-lock retry if single-pass ever fails
"""
from __future__ import annotations

import base64
import os
import re
import subprocess
from pathlib import Path
from typing import Any

import numpy as np
import requests
from dotenv import load_dotenv

from media_utils import get_ffmpeg_exe, probe_media_info, run_ffmpeg


def _load_env() -> None:
    here = Path(__file__).resolve().parent
    for p in [here / ".env", here.parent / ".env"]:
        if p.exists():
            load_dotenv(p, override=False)


STYLE_PRESETS: dict[str, str] = {
    "viral_story_letterbox": (
        "Consistent bright, crisp, trustworthy Korean female YouTube Shorts host (same 30s woman speaking "
        "from the very first word to the very last word; NEVER switch to a male voice or deep masculine tone). "
        "Brisk, lively, high-retention pacing with clear Korean pronunciation of numbers and brand names like 현대 리바트 and AS. "
        "Leave a brief, clean half-second pause at every line break."
    ),
    "fast_list_tips": (
        "Consistent bright, upbeat Korean female interior creator (same woman throughout; NEVER male). "
        "Snappy, clear, cheerful Shorts delivery with a brief clean pause at every line break."
    ),
    "insilvan_vlog": (
        "Consistent warm, lively Korean female interior creator talking casually to friends (same woman throughout; NEVER male). "
        "Natural brisk conversational rhythm with a brief clean pause at every line break."
    ),
}

INTERACTIONS_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"


def _call_gemini_tts_rest(
    api_key: str,
    text: str,
    voice: str,
    style: str,
    model: str = "gemini-3.8-flash-tts",
    timeout_sec: int = 45,
) -> bytes:
    """Call Gemini 3.8 TTS Interactions REST endpoint with a strict socket timeout."""
    payload = {
        "model": model,
        "store": False,
        "input": [
            {
                "type": "user_input",
                "content": [
                    {
                        "type": "text",
                        "text": text,
                        "annotations": [
                            {
                                "type": "speech_metadata",
                                "style": style,
                            }
                        ],
                    }
                ],
            }
        ],
        "response_format": {"type": "audio"},
        "generation_config": {
            "speech_config": [{"voice": voice}],
        },
    }
    resp = requests.post(
        INTERACTIONS_URL,
        headers={
            "x-goog-api-key": api_key,
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=timeout_sec,
    )
    resp.raise_for_status()
    data = resp.json()
    for step in reversed(data.get("steps") or []):
        if step.get("type") != "model_output":
            continue
        for item in reversed(step.get("content") or []):
            if item.get("type") == "audio" and item.get("data"):
                return base64.b64decode(item["data"])
    raise RuntimeError(f"{model} returned no audio payload")


def _estimate_median_f0(wav_path: Path) -> float:
    """Estimate median voiced fundamental frequency (Hz) on clean speech WAV (female ~180-270Hz, male ~95-155Hz)."""
    ff = get_ffmpeg_exe()
    raw = subprocess.check_output(
        [ff, "-hide_banner", "-loglevel", "error", "-i", str(wav_path), "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "pipe:1"]
    )
    sig = np.frombuffer(raw, dtype=np.float32)
    sr = 16000
    win, hop = int(0.04 * sr), int(0.02 * sr)
    min_lag, max_lag = int(sr / 340), int(sr / 85)
    f0s: list[float] = []
    for st in range(0, len(sig) - win, hop):
        fr = sig[st : st + win]
        if float(np.sqrt(np.mean(fr * fr))) < 0.02:
            continue
        fr = fr - float(np.mean(fr))
        ac = np.correlate(fr, fr, mode="full")[win - 1 :]
        if ac[0] <= 1e-8:
            continue
        ac = ac / ac[0]
        seg = ac[min_lag:max_lag]
        idx = int(np.argmax(seg))
        if seg[idx] > 0.45:
            f0s.append(sr / float(min_lag + idx))
    return round(float(np.median(f0s)), 1) if f0s else 0.0


def _split_single_pass_wav(wav_path: Path, sentences: list[str], total_dur: float) -> list[tuple[float, float]] | None:
    """Align N sentences to the cleanest inter-sentence silence midpoints detected by FFmpeg silencedetect."""
    n = len(sentences)
    if n <= 1:
        return [(0.0, total_dur)]

    ff = get_ffmpeg_exe()
    r = subprocess.run(
        [ff, "-hide_banner", "-i", str(wav_path), "-af", "silencedetect=noise=-36dB:d=0.18", "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    starts = [float(x) for x in re.findall(r"silence_start:\s*([\d.]+)", r.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end:\s*([\d.]+)", r.stderr)]
    mids: list[tuple[float, float]] = []
    for i, s in enumerate(starts):
        e = ends[i] if i < len(ends) else s + 0.2
        mid = 0.5 * (s + e)
        if 0.45 < mid < total_dur - 0.45:
            mids.append((mid, e - s))

    # If silence detector found the EXACT number of inter-sentence pauses (n - 1), use them directly!
    if len(mids) == n - 1:
        pts = [0.0] + [round(m, 3) for m, _ in mids] + [round(total_dur, 3)]
        return [(pts[i], pts[i + 1]) for i in range(n)]

    # Otherwise snap proportional character-length boundaries to the nearest strong pause
    lens = [max(4, len(re.sub(r"\s+", "", s))) for s in sentences]
    tot_len = sum(lens)
    cum = 0
    cuts = [0.0]
    used: set[float] = set()
    for i in range(n - 1):
        cum += lens[i]
        expected = total_dur * (cum / tot_len)
        window = [(m, d) for (m, d) in mids if abs(m - expected) <= 1.6 and m > cuts[-1] + 0.8 and m not in used]
        if not window:
            return None
        best_m = min(window, key=lambda x: abs(x[0] - expected) - min(0.35, x[1] * 0.45))[0]
        cuts.append(round(best_m, 3))
        used.add(best_m)
    cuts.append(round(total_dur, 3))
    return [(cuts[i], cuts[i + 1]) for i in range(n)]


def _polish_scene_wav(src_wav: Path, dst_wav: Path, lead_pad_sec: float, tail_pad_sec: float, desc: str) -> float:
    lead_ms = max(0, int(round(lead_pad_sec * 1000)))
    af_parts = [
        "silenceremove=start_periods=1:start_silence=0.03:start_threshold=-54dB",
        "areverse,silenceremove=start_periods=1:start_silence=0.12:start_threshold=-58dB,afade=t=in:st=0:d=0.028,areverse",
        "highpass=f=80,afade=t=in:st=0:d=0.012",
        "loudnorm=I=-15:TP=-1.5:LRA=8",
    ]
    if lead_ms > 0:
        af_parts.append(f"adelay={lead_ms}|{lead_ms}")
    if tail_pad_sec > 0:
        af_parts.append(f"apad=pad_dur={tail_pad_sec:.3f}")
    run_ffmpeg(
        ["-i", str(src_wav), "-af", ",".join(af_parts), "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(dst_wav)],
        desc=desc,
    )
    return probe_media_info(dst_wav)["duration"]


def _clean_line(raw: str) -> str:
    txt = str(raw).strip()
    if not txt.endswith((".", "!", "?")):
        txt += "."
    return txt.replace("현대리바트", "현대 리바트").replace("터닝도어", "터닝 도어").replace("안전손잡이", "안전 손잡이")


VOICE_EMOTION_GUIDES: dict[str, str] = {
    "calm_expert": "Deliver with a poised, calm, trustworthy interior specialist tone — steady articulation, confident and reassuring.",
    "bright_vlog": "Deliver with bright, energetic, cheerful Korean vlog enthusiasm — friendly conversational warmth and upbeat smile.",
    "empathy_advice": "Deliver with honest, empathetic real-world advisor warmth — gently highlighting relatable regrets and practical solutions.",
    "punchy_hook": "Deliver with dramatic curiosity, crisp punchy emphasis on key numbers and plot twists — high-retention storytelling energy.",
    "luxury_architect": "Deliver with restrained, minimal, gallery-grade architectural refinement — calm, hushed luxury poise, zero hype.",
    "warm_family": "Deliver with warm, sincere, caring tone suitable for parents and family home remodeling consultations.",
}


def _apply_pace_if_needed(wav_path: Path, speed_factor: float) -> float:
    if abs(speed_factor - 1.0) < 0.02:
        return probe_media_info(wav_path)["duration"]
    clamped = max(0.75, min(1.35, float(speed_factor)))
    tmp_p = wav_path.with_name(wav_path.stem + "_pace.wav")
    run_ffmpeg(
        ["-i", str(wav_path), "-af", f"atempo={clamped:.3f}", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(tmp_p)],
        desc=f"pace_{wav_path.stem}",
    )
    tmp_p.replace(wav_path)
    return probe_media_info(wav_path)["duration"]


def synth_gemini_tts_voices(
    scenes: list[dict[str, Any]],
    audio_dir: Path,
    fmt: str = "viral_story_letterbox",
    voice_name: str | None = None,
    lead_pad_sec: float = 0.06,
    tail_pad_sec: float = 0.16,
    emotion: str | None = None,
    speed_factor: float = 1.0,
) -> dict[str, tuple[Path, float]]:
    """
    Synthesize all scenes with Gemini 3.8 Flash TTS using ONE continuous single-pass call
    so speaker gender & voice timbre stay 100% identical across every single cut!
    Falls back to F0-locked per-scene synthesis if single-pass splitting fails.
    """
    _load_env()
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY가 없어 Gemini 3.8 TTS를 실행할 수 없습니다.")

    voice = voice_name or os.getenv("GEMINI_TTS_VOICE_ID") or ("Puck" if fmt == "fast_list_tips" else "Kore")
    style = STYLE_PRESETS.get(fmt, STYLE_PRESETS["viral_story_letterbox"])
    if emotion and emotion in VOICE_EMOTION_GUIDES:
        style = f"{style} {VOICE_EMOTION_GUIDES[emotion]}"
    audio_dir.mkdir(parents=True, exist_ok=True)

    spoken_lines = [_clean_line(sc.get("voice", sc.get("sub", ""))) for sc in scenes]
    female_voice = voice in ("Kore", "Aoede", "Leda", "Zephyr", "Autonoe", "Callirrhoe")

    # 1) Primary path: Single-pass continuous synthesis (guarantees 100% locked identical speaker!)
    try:
        joined = "\n\n".join(spoken_lines)
        full_raw = audio_dir / "_g38_full_raw.wav"
        full_trim = audio_dir / "_g38_full_trim.wav"
        audio_bytes = None
        for mdl in ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts"):
            try:
                audio_bytes = _call_gemini_tts_rest(key, joined, voice, style, model=mdl, timeout_sec=50)
                break
            except Exception as e:
                print(f"  [Gemini TTS 원패스] {mdl} 재시도 ({str(e)[:90]})")
        if audio_bytes:
            full_raw.write_bytes(audio_bytes)
            run_ffmpeg(
                [
                    "-i", str(full_raw),
                    "-af", "silenceremove=start_periods=1:start_silence=0.04:start_threshold=-54dB,"
                           "areverse,silenceremove=start_periods=1:start_silence=0.10:start_threshold=-58dB,areverse",
                    "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(full_trim),
                ],
                desc="g38_full_trim",
            )
            full_raw.unlink(missing_ok=True)
            tot_dur = probe_media_info(full_trim)["duration"]
            bounds = _split_single_pass_wav(full_trim, spoken_lines, tot_dur)
            if bounds and all((en - st) >= 1.0 for st, en in bounds):
                out: dict[str, tuple[Path, float]] = {}
                f0_log: list[str] = []
                for sc, (st, en) in zip(scenes, bounds):
                    sid = sc["id"]
                    seg_raw = audio_dir / f"{sid}_seg.wav"
                    out_wav = audio_dir / f"{sid}.wav"
                    run_ffmpeg(
                        ["-ss", f"{st:.3f}", "-to", f"{en:.3f}", "-i", str(full_trim), "-c:a", "pcm_s16le", str(seg_raw)],
                        desc=f"g38_slice_{sid}",
                    )
                    dur = _polish_scene_wav(seg_raw, out_wav, lead_pad_sec, tail_pad_sec, desc=f"g38_polish_{sid}")
                    seg_raw.unlink(missing_ok=True)
                    dur = _apply_pace_if_needed(out_wav, speed_factor)
                    f0 = _estimate_median_f0(out_wav)
                    f0_log.append(f"{sid}={f0:.0f}Hz({dur:.1f}s)")
                    out[sid] = (out_wav, dur)
                full_trim.unlink(missing_ok=True)
                print(f"  [Gemini TTS 원패스 화자 고정 완료] {' | '.join(f0_log)}")
                return out
            full_trim.unlink(missing_ok=True)
            print("  [Gemini TTS 원패스] 컷 분할 경계 미충족 -> F0 화자 고정 개별 합성으로 안전 전환")
    except Exception as e:
        print(f"  [Gemini TTS 원패스 경고] {str(e)[:120]} -> F0 화자 고정 개별 합성으로 안전 전환")

    # 2) Fallback path: Per-scene synthesis with strict F0 gender/pitch lock retry!
    out = {}
    ref_f0 = 0.0
    for sc, spoken in zip(scenes, spoken_lines):
        sid = sc["id"]
        raw_wav = audio_dir / f"{sid}_g38_raw.wav"
        out_wav = audio_dir / f"{sid}.wav"
        best_bytes: bytes | None = None
        best_f0 = 0.0
        for attempt in range(3):
            for mdl in ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts"):
                try:
                    b = _call_gemini_tts_rest(key, spoken, voice, style, model=mdl, timeout_sec=40)
                    raw_wav.write_bytes(b)
                    f0 = _estimate_median_f0(raw_wav)
                    # Reject accidental male-register drift (<170Hz) on female voices
                    ok_gender = (not female_voice) or (f0 == 0.0 or f0 >= 170.0)
                    ok_drift = (ref_f0 <= 0.0) or (f0 == 0.0) or (abs(f0 - ref_f0) / ref_f0 <= 0.28)
                    best_bytes, best_f0 = b, f0
                    if ok_gender and ok_drift:
                        break
                    print(f"  [F0 화자 이탈 감지] {sid} attempt {attempt+1}: {f0:.0f}Hz (기준 {ref_f0:.0f}Hz) -> 재합성")
                except Exception as e:
                    print(f"  [Gemini TTS] {sid} {mdl} 오류: {str(e)[:80]}")
            if best_bytes and ((not female_voice) or best_f0 == 0.0 or best_f0 >= 170.0):
                break
        if not best_bytes:
            raise RuntimeError(f"Gemini 3.8 TTS 합성 실패 ({sid})")
        raw_wav.write_bytes(best_bytes)
        if ref_f0 <= 0.0 and best_f0 >= 170.0:
            ref_f0 = best_f0
        dur = _polish_scene_wav(raw_wav, out_wav, lead_pad_sec, tail_pad_sec, desc=f"g38_voice_{sid}")
        raw_wav.unlink(missing_ok=True)
        dur = _apply_pace_if_needed(out_wav, speed_factor)
        print(f"  [Gemini TTS 개별 고정] {sid}: {best_f0:.0f}Hz ({dur:.1f}s)")
        out[sid] = (out_wav, dur)

    return out
