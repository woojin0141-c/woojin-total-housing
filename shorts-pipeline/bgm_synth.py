"""
Pure-Python warm architectural ambient lo-fi BGM synthesizer.
Generates a clean, copyright-free, calm stereo WAV track suitable for
interior design YouTube Shorts narration background.
"""
from __future__ import annotations

import math
import struct
import wave
from pathlib import Path


def _midi_to_freq(midi: float) -> float:
    return 440.0 * (2.0 ** ((midi - 69.0) / 12.0))


def generate_ambient_bgm(output_wav: Path, duration_sec: float, sample_rate: int = 44100) -> Path:
    """Generate a smooth, warm Rhodes-like ambient chord progression WAV."""
    output_wav.parent.mkdir(parents=True, exist_ok=True)
    total_samples = int(duration_sec * sample_rate)

    # Warm modern architectural lo-fi chord progression (4 chords, 4 sec each -> 16s loop)
    # Fmaj9 -> Em7 -> Dm9 -> Cmaj9
    chords = [
        [53, 60, 64, 67, 72],  # Fmaj9
        [52, 59, 62, 67, 71],  # Em7
        [50, 57, 60, 64, 69],  # Dm9
        [48, 55, 59, 62, 67],  # Cmaj9
    ]
    chord_dur = 4.0
    fade_in = 1.5
    fade_out = 2.5

    # Precompute frequencies
    chord_freqs = [[_midi_to_freq(n) for n in c] for c in chords]
    # Gentle arpeggio bell accents (every 1.0 sec)
    arp_notes = [76, 79, 74, 72, 71, 74, 76, 79]
    arp_freqs = [_midi_to_freq(n) for n in arp_notes]

    two_pi = 2.0 * math.pi
    buf = bytearray(total_samples * 4)  # 16-bit stereo

    for i in range(total_samples):
        t = i / sample_rate
        # Global envelope
        env_global = 1.0
        if t < fade_in:
            env_global = t / fade_in
        elif t > duration_sec - fade_out:
            env_global = max(0.0, (duration_sec - t) / fade_out)

        # Current chord & smooth attack/release envelope
        c_pos = (t / chord_dur) % len(chords)
        c_idx = int(c_pos)
        c_local = (c_pos - c_idx) * chord_dur
        if c_local < 0.35:
            c_env = c_local / 0.35
        elif c_local > chord_dur - 0.55:
            c_env = max(0.0, (chord_dur - c_local) / 0.55)
        else:
            c_env = 1.0

        # Subtle slow breathing LFO
        lfo = 0.88 + 0.12 * math.sin(two_pi * 0.25 * t)

        pad_l = 0.0
        pad_r = 0.0
        freqs = chord_freqs[c_idx]
        for idx, f in enumerate(freqs):
            # Soft Rhodes-style fundamental + gentle 2nd harmonic
            val = math.sin(two_pi * f * t) * 0.78 + math.sin(two_pi * 2.0 * f * t) * 0.14
            # Slight stereo width by alternating voice pan
            pan = 0.38 if (idx % 2 == 0) else 0.62
            pad_l += val * (1.0 - pan)
            pad_r += val * pan
        pad_l *= (0.20 * c_env * lfo)
        pad_r *= (0.20 * c_env * lfo)

        # Soft plucked glass-bell shimmer every 2 seconds
        beat_period = 2.0
        b_local = t % beat_period
        b_idx = int(t / beat_period) % len(arp_freqs)
        b_env = math.exp(-3.2 * b_local) * min(1.0, b_local / 0.025)
        bell = math.sin(two_pi * arp_freqs[b_idx] * t) * 0.055 * b_env

        # Soft sub bass root note
        bass_f = freqs[0] * 0.5
        bass = math.sin(two_pi * bass_f * t) * 0.12 * c_env

        sample_l = (pad_l + bass + bell * 0.85) * env_global
        sample_r = (pad_r + bass + bell * 1.15) * env_global

        # Soft tanh saturation + scale to int16
        sl = int(max(-1.0, min(1.0, math.tanh(sample_l))) * 22000)
        sr = int(max(-1.0, min(1.0, math.tanh(sample_r))) * 22000)
        struct.pack_into("<hh", buf, i * 4, sl, sr)

    with wave.open(str(output_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(buf)

    return output_wav
