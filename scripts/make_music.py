"""Generate a royalty-free, seamlessly looping ambient pad (assets/music/ambient.wav).

Stand-in for the "预置在抱枕本地的现成曲目" until the team licenses real tracks.
Usage: .venv/bin/python scripts/make_music.py"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from amo.audio import write_wav  # noqa: E402
from amo.config import ROOT  # noqa: E402

SR = 24000
SECONDS = 64  # loop length; every partial completes whole cycles -> seamless loop


def pad() -> np.ndarray:
    t = np.arange(SR * SECONDS) / SR
    out = np.zeros_like(t)
    # slow chord changes: Cmaj9 -> Am7 -> Fmaj7 -> G6 (16 s each), soft sine partials
    chords = [[130.81, 196.0, 246.94, 293.66], [110.0, 164.81, 196.0, 261.63],
              [87.31, 130.81, 164.81, 220.0], [98.0, 146.83, 196.0, 246.94]]
    seg = SECONDS / len(chords)
    for i, chord in enumerate(chords):
        center = (i + 0.5) * seg
        # raised-cosine envelope, overlapping neighbours, wrapped for a seamless loop
        d = np.minimum(np.abs(t - center), SECONDS - np.abs(t - center))
        env = np.where(d < seg, 0.5 * (1 + np.cos(np.pi * d / seg)), 0.0)
        for j, f in enumerate(chord):
            f = round(f * SECONDS) / SECONDS  # integer cycles per loop
            vib = 0.002 * np.sin(2 * np.pi * (1 / 8) * t + j)
            out += env * (0.22 / (j + 1) ** 0.5) * np.sin(2 * np.pi * f * t * (1 + vib))
    # gentle "ocean" noise breathing every 16 s
    rng = np.random.default_rng(7)
    noise = np.convolve(rng.standard_normal(len(t)), np.ones(400) / 400, mode="same")
    swell = 0.5 * (1 - np.cos(2 * np.pi * t / 16))
    out += 0.6 * noise * swell
    out /= np.max(np.abs(out)) + 1e-9
    return (0.6 * out).astype(np.float32)


if __name__ == "__main__":
    p = ROOT / "assets" / "music" / "ambient.wav"
    write_wav(p, pad(), SR)
    print("wrote", p)
