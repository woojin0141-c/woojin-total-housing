"""
Cozy Year-End / Winter Jazz-Lounge Ambient BGM Synthesizer (pure Python, zero copyright).
Produces a warm December cafe / luxury hotel lobby holiday atmosphere:
- Warm Winter Jazz Rhodes electric piano chord progression (Fmaj9 -> D7b9 -> Gm9 -> C13 -> Fmaj9 -> Am7 -> Bbmaj9 -> C9sus4)
- Delicate crystalline celesta / music-box holiday bell arpeggio shimmering softly in stereo
- Subtle warm upright bass + delicate winter brush pulse
"""
from __future__ import annotations

import math
import random
import struct
import wave
from pathlib import Path


def _midi_to_freq(midi: float) -> float:
    return 440.0 * (2.0 ** ((midi - 69.0) / 12.0))


def generate_ambient_bgm(output_wav: Path, duration_sec: float, sample_rate: int = 44100) -> Path:
    """Generate a subtle, warm, cozy year-end holiday jazz-lounge stereo WAV track."""
    output_wav.parent.mkdir(parents=True, exist_ok=True)
    total_samples = int(duration_sec * sample_rate)

    # Classic warm cozy December / holiday jazz lounge 8-bar progression (3.2s per chord -> 25.6s rich loop!)
    chords = [
        [53, 57, 60, 64, 67],  # Fmaj9
        [50, 54, 57, 60, 63],  # D7b9 (warm holiday nostalgic pull)
        [55, 58, 62, 65, 69],  # Gm9
        [48, 52, 58, 62, 69],  # C13
        [53, 57, 60, 64, 67],  # Fmaj9
        [57, 60, 64, 67, 71],  # Am9
        [58, 62, 65, 69, 72],  # Bbmaj9 (lush winter lift)
        [48, 53, 55, 58, 62],  # C9sus4 (gentle warm resolution)
    ]
    chord_dur = 3.2
    fade_in = 1.4
    fade_out = 2.4

    # Delicate celesta / winter music-box bell motif (every 0.8s, gentle snowy sparkle!)
    # F major pentatonic + 7th warm holiday phrasing
    celesta_seq = [
        81, 84, 86, 84,   # A5 C6 D6 C6
        81, 79, 77, 81,   # A5 G5 F5 A5
        82, 86, 84, 81,   # Bb5 D6 C6 A5
        79, 81, 84, 79,   # G5 A5 C6 G5
        81, 84, 88, 86,   # A5 C6 E6 D6
        84, 81, 79, 77,   # C6 A5 G5 F5
        82, 81, 79, 77,   # Bb5 A5 G5 F5
        79, 81, 84, 81,   # G5 A5 C6 A5
    ]

    chord_freqs = [[_midi_to_freq(n) for n in c] for c in chords]
    celesta_freqs = [_midi_to_freq(n) for n in celesta_seq]

    two_pi = 2.0 * math.pi
    buf = bytearray(total_samples * 4)
    rng = random.Random(20261225)
    brush_lp_l = 0.0
    brush_lp_r = 0.0

    for i in range(total_samples):
        t = i / sample_rate

        # Global fade in/out
        env_global = 1.0
        if t < fade_in:
            env_global = t / fade_in
        elif t > duration_sec - fade_out:
            env_global = max(0.0, (duration_sec - t) / fade_out)

        # Warm electric piano / Rhodes chords with gentle tremolo & natural decay
        c_pos = (t / chord_dur) % len(chords)
        c_idx = int(c_pos)
        c_local = (c_pos - c_idx) * chord_dur
        if c_local < 0.06:
            c_env = c_local / 0.06
        elif c_local > chord_dur - 0.35:
            c_env = max(0.0, (chord_dur - c_local) / 0.35) * 0.72
        else:
            c_env = 0.68 + 0.32 * math.exp(-1.1 * (c_local - 0.06))

        # Cozy warm stereo Rhodes tremolo (subtle 2.2Hz pan sway)
        trem = 0.90 + 0.10 * math.sin(two_pi * 2.2 * t)

        pad_l = 0.0
        pad_r = 0.0
        freqs = chord_freqs[c_idx]
        for idx, f in enumerate(freqs):
            # Warm Rhodes tone: soft fundamental + sweet 2nd harmonic + tiny tine 3rd harmonic at attack
            tine = math.exp(-12.0 * c_local) * 0.09 * math.sin(two_pi * 3.0 * f * t)
            val = math.sin(two_pi * f * t) * 0.80 + math.sin(two_pi * 2.0 * f * t) * 0.16 + tine
            pan = 0.34 + 0.08 * idx  # Gentle stereo spread
            pad_l += val * (1.0 - pan)
            pad_r += val * pan
        pad_l *= (0.21 * c_env * trem)
        pad_r *= (0.21 * c_env * trem)

        # Warm walking upright bass (root on beat 1, fifth on beat 3)
        bass_step = 1.6
        b_local = t % bass_step
        is_fifth = int(t / bass_step) % 2 == 1
        bass_f = freqs[0] * (0.75 if is_fifth else 0.5)
        b_env = math.exp(-2.1 * b_local) * min(1.0, b_local / 0.03)
        bass = (math.sin(two_pi * bass_f * t) * 0.85 + math.sin(two_pi * 2.0 * bass_f * t) * 0.15) * 0.16 * b_env

        # Delicate winter celesta / music-box sparkle (every 0.8s, alternating stereo shimmer)
        cel_step = 0.8
        m_local = t % cel_step
        m_idx = int(t / cel_step) % len(celesta_freqs)
        mf = celesta_freqs[m_idx]
        m_env = math.exp(-4.8 * m_local) * min(1.0, m_local / 0.012)
        cel = (
            math.sin(two_pi * mf * t) * 0.78
            + math.sin(two_pi * 2.0 * mf * t) * 0.16 * math.exp(-8.0 * m_local)
            + math.sin(two_pi * 4.0 * mf * t) * 0.05 * math.exp(-15.0 * m_local)
        ) * 0.095 * m_env
        cel_pan = 0.32 if (m_idx % 2 == 0) else 0.68

        # Whisper-soft jazz brush / winter shimmer on off-beats (0.8s pulse)
        sh_local = (t + 0.4) % 0.8
        sh_env = math.exp(-16.0 * sh_local) * min(1.0, sh_local / 0.015)
        n_l = rng.uniform(-1.0, 1.0)
        n_r = rng.uniform(-1.0, 1.0)
        # Highpass-ish soft shimmer via difference of smoothed noise
        prev_l, prev_r = brush_lp_l, brush_lp_r
        brush_lp_l += 0.35 * (n_l - brush_lp_l)
        brush_lp_r += 0.35 * (n_r - brush_lp_r)
        shimmer_l = (brush_lp_l - prev_l) * 0.055 * sh_env
        shimmer_r = (brush_lp_r - prev_r) * 0.055 * sh_env

        sample_l = (pad_l + bass + cel * (1.0 - cel_pan) + shimmer_l) * env_global
        sample_r = (pad_r + bass + cel * cel_pan + shimmer_r) * env_global

        sl = int(max(-1.0, min(1.0, math.tanh(sample_l * 1.15))) * 24500)
        sr = int(max(-1.0, min(1.0, math.tanh(sample_r * 1.15))) * 24500)
        struct.pack_into("<hh", buf, i * 4, sl, sr)

    with wave.open(str(output_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(buf)

    return output_wav
