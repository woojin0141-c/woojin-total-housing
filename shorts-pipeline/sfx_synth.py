"""
Pure-Python crisp Shorts sound-effect (SFX) synthesizer:
- whoosh: smooth filtered-noise sweep for dramatic scene transitions (3F -> 2F contrast!)
- pop: subtle clean modern UI pop for high-retention spec highlights
- riser: short bright impact hit on opening split reveal
"""
from __future__ import annotations

import math
import random
import struct
import wave
from pathlib import Path


def _write_stereo_wav(path: Path, samples_l: list[float], samples_r: list[float], sr: int = 48000) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    n = len(samples_l)
    buf = bytearray(n * 4)
    for i in range(n):
        sl = int(max(-1.0, min(1.0, samples_l[i])) * 28000)
        sr_v = int(max(-1.0, min(1.0, samples_r[i])) * 28000)
        struct.pack_into("<hh", buf, i * 4, sl, sr_v)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(buf)
    return path


def generate_sfx_pack(out_dir: Path, sr: int = 48000) -> dict[str, Path]:
    """Generate clean copyright-free Shorts SFX files (whoosh.wav, pop.wav, impact.wav)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(42)

    # 1. Soft cinematic whoosh (0.38s) using sweeping 1-pole lowpass noise
    dur = 0.38
    n = int(dur * sr)
    wl, wr = [], []
    y_l = y_r = 0.0
    for i in range(n):
        u = i / n
        env = math.sin(math.pi * u) ** 1.6
        # Sweep cutoff from low -> mid -> low
        alpha = 0.03 + 0.28 * (math.sin(math.pi * u) ** 2)
        nl = rng.uniform(-1.0, 1.0)
        nr = rng.uniform(-1.0, 1.0)
        y_l += alpha * (nl - y_l)
        y_r += alpha * (nr - y_r)
        # Add subtle tonal body sweep 180Hz -> 420Hz -> 160Hz
        f = 160.0 + 260.0 * math.sin(math.pi * u)
        tone = math.sin(2.0 * math.pi * f * (i / sr)) * 0.12
        wl.append((y_l * 0.85 + tone) * env * 0.55)
        wr.append((y_r * 0.85 + tone) * env * 0.55)
    whoosh_p = _write_stereo_wav(out_dir / "sfx_whoosh.wav", wl, wr, sr)

    # 2. Clean modern UI pop (0.14s) for spec highlights
    dur = 0.14
    n = int(dur * sr)
    pl, pr = [], []
    phase = 0.0
    for i in range(n):
        t = i / sr
        env = math.exp(-34.0 * t) * min(1.0, t / 0.005)
        f = 520.0 + 480.0 * math.exp(-42.0 * t)
        phase += 2.0 * math.pi * f / sr
        v = math.sin(phase) * env * 0.45
        pl.append(v)
        pr.append(v)
    pop_p = _write_stereo_wav(out_dir / "sfx_pop.wav", pl, pr, sr)

    # 3. Subtle low-end architectural reveal hit (0.32s)
    dur = 0.32
    n = int(dur * sr)
    il, ir = [], []
    phase = 0.0
    for i in range(n):
        t = i / sr
        env = math.exp(-9.5 * t) * min(1.0, t / 0.008)
        f = 140.0 * math.exp(-8.0 * t) + 52.0
        phase += 2.0 * math.pi * f / sr
        v = math.sin(phase) * env * 0.55
        il.append(v)
        ir.append(v)
    impact_p = _write_stereo_wav(out_dir / "sfx_impact.wav", il, ir, sr)

    return {"whoosh": whoosh_p, "pop": pop_p, "impact": impact_p}
