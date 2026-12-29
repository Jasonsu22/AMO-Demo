"""A small studio in numpy: instruments, rooms and nature sounds for Amo's background music.

Everything is written on a circular tape (Loop): what rings past the end comes in again at the
beginning, and all filters and rooms are circular too, so a piece repeats without a seam. Nothing is
sampled or downloaded; every sound is calculated here and free to use.

    tape = Loop(180, seed=3)
    tape.add(felt_piano("D4", 0.5), at=2.0, pan=-0.2, send=0.4)
    save("moonlight", tape.mix(hall(4.0)))
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import re
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.signal import lfilter

SR = 44100
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "assets" / "bgm"
PAD = 1  # seconds of the loop repeated before and after it in the file: decoders add a little silence
LUFS = -23.0  # every finished track has this loudness, so the app can treat them alike
TAU = 2 * np.pi

# ------------------------------------------------------------------ notes and small tools
_STEP = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def midi(note: str | float) -> float:
    """"Bb3" -> 58; numbers are already midi notes."""
    if not isinstance(note, str):
        return float(note)
    m = re.fullmatch(r"([A-G])([#b]*)(-?\d)", note)
    return _STEP[m[1]] + m[2].count("#") - m[2].count("b") + 12 * (int(m[3]) + 1)


def hz(note: str | float) -> float:
    return 440.0 * 2 ** ((midi(note) - 69) / 12)


def clock(seconds: float) -> np.ndarray:
    return np.arange(int(seconds * SR)) / SR


def swell(n: int, attack: float, release: float) -> np.ndarray:
    """Raised-cosine fade in and out over n samples."""
    e, a, r = np.ones(n), min(n, int(attack * SR)), min(n, int(release * SR))
    if a:
        e[:a] *= 0.5 - 0.5 * np.cos(np.pi * np.arange(a) / a)
    if r:
        e[n - r:] *= 0.5 + 0.5 * np.cos(np.pi * np.arange(r) / r)
    return e


def stereo(x: np.ndarray, pan: float = 0.0) -> np.ndarray:
    """Mono or stereo in, stereo out; pan -1 (left) to 1 (right), constant power."""
    a = (pan + 1) * np.pi / 4
    gain = np.array([np.cos(a), np.sin(a)]) * np.sqrt(2)
    return x[:, None] * gain if x.ndim == 1 else x * gain


def curve(x: np.ndarray, gain) -> np.ndarray:
    """Any filter as a gain curve over frequency, zero phase and circular. gain(f) -> factor."""
    f = np.fft.rfftfreq(len(x), 1 / SR)
    g = gain(np.maximum(f, 1e-3))
    return np.fft.irfft(np.fft.rfft(x, axis=0) * (g[:, None] if x.ndim == 2 else g), len(x), axis=0)


def lowpass(x: np.ndarray, f0: float, order: int = 2) -> np.ndarray:
    return curve(x, lambda f: 1 / np.sqrt(1 + (f / f0) ** (2 * order)))


def highpass(x: np.ndarray, f0: float, order: int = 2) -> np.ndarray:
    return curve(x, lambda f: 1 / np.sqrt(1 + (f0 / f) ** (2 * order)))


def peaks(*bumps: tuple[float, float, float]):
    """Gain curve with resonances (Hz, dB, width in octaves), for bodies and rooms."""
    def g(f):
        db = sum(d * np.exp(-0.5 * (np.log2(f / f0) / (w / 2)) ** 2) for f0, d, w in bumps)
        return 10 ** (db / 20)
    return g


def noise(n: int, slope: float = -3.0, rng: np.random.Generator | None = None, channels: int = 2) -> np.ndarray:
    """Noise that falls by `slope` dB per octave (0 white, -3 pink, -6 brown); repeats without a seam."""
    rng = rng or np.random.default_rng(0)
    f = np.maximum(np.fft.rfftfreq(n, 1 / SR), 20)
    mag = (f / 1000) ** (slope / 6.0206)
    mag[0] = 0
    out = [np.fft.irfft(mag * np.exp(1j * rng.uniform(0, TAU, len(f))), n) for _ in range(channels)]
    x = np.stack(out, 1) if channels > 1 else out[0]
    return x / np.sqrt(np.mean(x**2))


def drift(n: int, seconds: float, rng: np.random.Generator, low: float = 0.0, high: float = 1.0) -> np.ndarray:
    """A slow random movement between low and high; `seconds` is about the time from peak to peak."""
    k = max(3, int(round(n / SR / seconds * 2)))
    points = rng.uniform(0, 1, k)
    x = np.arange(n) / n * k
    i = x.astype(int) % k
    u = 0.5 - 0.5 * np.cos(np.pi * (x - x.astype(int)))
    return low + (high - low) * (points[i] * (1 - u) + points[(i + 1) % k] * u)


# ------------------------------------------------------------------ the circular tape
class Loop:
    def __init__(self, seconds: int, seed: int = 1):
        self.seconds, self.n = int(seconds), int(seconds) * SR  # whole seconds: exact at any sample rate
        self.dry, self.wet = np.zeros((self.n, 2)), np.zeros((self.n, 2))
        self.rng = np.random.default_rng(seed)

    def add(self, x: np.ndarray, at: float = 0.0, gain: float = 1.0, pan: float = 0.0, send: float = 0.3) -> None:
        """Put a sound on the tape at `at` seconds; `send` is how much of it goes to the room."""
        y, start = stereo(x, pan) * gain, int(round(at * SR)) % self.n
        while len(y):
            part = y[: self.n - start]
            self.dry[start : start + len(part)] += part
            if send:
                self.wet[start : start + len(part)] += part * send
            y, start = y[len(part):], 0

    def mix(self, room: np.ndarray | None = None, wet: float = 1.0) -> np.ndarray:
        if room is None:
            return self.dry
        return self.dry + wet * in_room(self.wet, room)


def in_room(x: np.ndarray, room: np.ndarray) -> np.ndarray:
    """Circular convolution with a stereo room response."""
    n = len(x)
    h = np.zeros((n, 2))
    h[: min(n, len(room))] = room[:n]
    return np.fft.irfft(np.fft.rfft(x, axis=0) * np.fft.rfft(h, axis=0), n, axis=0)


@lru_cache(maxsize=16)
def hall(t60: float = 3.5, bright: float = 0.5, delay: float = 0.025, seed: int = 11) -> np.ndarray:
    """A diffuse room: noise that dies away, highs sooner than lows. t60 = seconds until 60 dB down."""
    rng = np.random.default_rng(seed)
    n = int((t60 * 1.25 + delay) * SR)
    t, out = np.arange(n) / SR, np.zeros((n, 2))
    edges = [30, 120, 250, 500, 1000, 2000, 4000, 8000, 16000]
    f = np.maximum(np.fft.rfftfreq(n, 1 / SR), 1)
    for i, centre in enumerate(edges):
        mask = np.exp(-0.5 * (np.log2(f / centre) / 0.6) ** 2)
        life = t60 * (1.1 - (1 - bright) * 0.10 * i - 0.03 * i)
        for c in (0, 1):
            band = np.fft.irfft(np.fft.rfft(rng.standard_normal(n)) * mask, n)
            out[:, c] += band * np.exp(-6.91 * t / max(0.25, life)) * (0.9 ** max(0, i - 4))
    out = 0.88 * out + 0.12 * out.mean(1, keepdims=True)
    out *= (1 - np.exp(-t / 0.018))[:, None]  # builds up instead of clapping back
    out = np.roll(out, int(delay * SR), axis=0)
    out[: int(delay * SR)] = 0
    return out / np.sqrt((out**2).sum(0).mean())


# ------------------------------------------------------------------ instruments
@lru_cache(maxsize=512)
def _piano(m: float, bucket: int, seconds: float) -> np.ndarray:
    soft = 1 - bucket / 10  # 0 loud .. 1 barely touched
    f0, t = 440 * 2 ** ((m - 69) / 12), clock(seconds)
    rng = np.random.default_rng(int(m * 7 + bucket))
    stiff = 1.6e-4 * 2 ** ((m - 45) / 9)
    life = 9.0 * 2 ** (-(m - 40) / 17)  # low strings ring longer
    x = np.zeros(len(t))
    for k in range(1, 28):
        f = k * f0 * np.sqrt(1 + stiff * k * k)
        if f > 7000:
            break
        a = np.exp(-(k - 1) * (0.34 + 0.42 * soft)) * (0.35 + abs(np.sin(k * np.pi / 7.6)))
        a /= 1 + (f / (2600 - 1300 * soft)) ** 2  # felt between hammer and string
        slow, fast = life / (1 + 0.22 * (k - 1)), 0.16 * life / (1 + 0.35 * (k - 1)) + 0.08
        env = 0.62 * np.exp(-t / fast) + 0.38 * np.exp(-t / slow)
        for cents, w in ((-0.35, 0.55), (0.42, 0.45)):  # two strings, hardly out of tune
            x += a * w * env * np.sin(TAU * f * 2 ** (cents / 1200) * t + rng.uniform(-0.3, 0.3))
    x *= 1 - np.exp(-t / (0.004 + 0.006 * soft))
    thump = rng.standard_normal(int(0.09 * SR)) * np.exp(-np.arange(int(0.09 * SR)) / SR / 0.014)
    thump = lowpass(np.pad(thump, (0, 2048)), 260)
    x[: len(thump)] += thump[: len(x)] * 0.10 / (np.abs(thump).max() + 1e-9)
    x *= swell(len(x), 0, 0.6)
    return x / np.abs(x).max()


def felt_piano(note, velocity: float = 0.5, seconds: float = 9.0) -> np.ndarray:
    """Upright piano with the felt down: dark, close, long. velocity 0..1."""
    v = float(np.clip(velocity, 0.05, 1))
    return _piano(round(midi(note), 2), int(round(v * 10)), seconds) * (0.25 + 0.75 * v)


@lru_cache(maxsize=256)
def _keys(m: float, bucket: int, seconds: float) -> np.ndarray:
    v, f, t = bucket / 10, 440 * 2 ** ((m - 69) / 12), clock(seconds)
    life = 4.2 * 2 ** (-(m - 48) / 22)
    index = (0.35 + 1.1 * v) * np.exp(-t / (0.35 * life)) + 0.12
    body = np.sin(TAU * f * t + index * np.sin(TAU * f * t))
    tine = np.sin(TAU * f * 7.02 * t) * np.exp(-t / 0.09) * 0.05 * v
    x = (body * np.exp(-t / life) + tine) * (1 - np.exp(-t / 0.003))
    x = np.tanh(1.2 * x) * swell(len(x), 0, 0.4)
    return x / np.abs(x).max()


def electric_piano(note, velocity: float = 0.4, seconds: float = 7.0) -> np.ndarray:
    v = float(np.clip(velocity, 0.05, 1))
    return _keys(round(midi(note), 2), int(round(v * 10)), seconds) * (0.25 + 0.75 * v)


def ensemble(note, seconds: float, amp, cents: float = 30, attack: float = 2.5, release: float = 3.5, seed: int = 0, top: float = 9000) -> np.ndarray:
    """Many players on one note (every harmonic is a narrow band of noise). amp(k, f) -> strength of
    harmonic k at frequency f. Stereo. For strings, choirs, warm pads."""
    f0, m = hz(note), int(seconds * SR)
    rng, spec = np.random.default_rng(seed + int(midi(note) * 101)), np.zeros((2, m // 2 + 1), complex)
    k = 1
    while k * f0 < min(top, SR * 0.45):
        width = max((2 ** (cents / 1200) - 1) * f0 * k**0.9 / 2, 0.4) * m / SR
        centre = k * f0 * m / SR
        lo, hi = int(max(1, centre - 4 * width)), int(min(m // 2, centre + 4 * width + 2))
        bins = np.arange(lo, hi)
        g = np.exp(-0.5 * ((bins - centre) / width) ** 2)
        g *= amp(k, k * f0) / np.sqrt((g**2).sum() + 1e-12)
        common = rng.uniform(0, TAU, len(bins))
        for c in (0, 1):
            spec[c, lo:hi] += g * np.exp(1j * (common + rng.normal(0, 1.1, len(bins))))
        k += 1
    x = np.fft.irfft(spec, m, axis=1).T
    x /= np.sqrt(np.mean(x**2)) + 1e-12
    return x * 0.25 * swell(m, attack, release)[:, None]


def strings_tone(k: int, f: float) -> float:
    return k**-1.15 * float(peaks((280, 3, 1), (560, 2, 0.8), (1100, 1.5, 0.8))(np.array(f))) / (1 + (f / 2600) ** 3)


def warm_tone(k: int, f: float) -> float:
    return k**-1.7 / (1 + (f / 1200) ** 2)


def voice_tone(vowel: str = "u"):
    """Wordless singers. u is far and dark, a is open."""
    shape = {"u": ((330, 0), (760, -9), (2400, -26)), "o": ((450, 0), (820, -5), (2500, -24)), "a": ((740, 0), (1180, -4), (2700, -18))}[vowel]

    def amp(k: int, f: float) -> float:
        env = sum(10 ** (d / 20) * np.exp(-0.5 * ((f - c) / (95 + c * 0.10)) ** 2) for c, d in shape)
        return float((env + 0.035) * k**-0.55)
    return amp


def pluck(note, seconds: float = 5.0, ring: float = 4.0, bright: float = 0.4, position: float = 0.22, seed: int = 0) -> np.ndarray:
    """A plucked string (Karplus-Strong): ring = seconds to die away, bright 0..1, position along the string."""
    f, n = hz(note), int(seconds * SR)
    rng = np.random.default_rng(seed + int(midi(note) * 31))
    damp = 0.5 - 0.42 * bright  # share of the older sample in the loop: more is darker
    period = SR / f - damp
    whole, frac = int(period), period - int(period)
    loop = np.convolve([1 - damp, damp], [1 - frac, frac]) * 10 ** (-3 / (f * ring))
    burst = rng.standard_normal(int(SR / f) + 1)
    burst = np.convolve(burst, np.hanning(max(3, int(3 + 14 * (1 - bright)))), "same")
    x = np.zeros(n)
    x[: len(burst)] = burst - burst.mean()
    back = int(position * SR / f)
    if back:
        x[back:] -= 0.9 * x[:-back].copy()
    den = np.zeros(whole + len(loop))
    den[0], den[whole : whole + len(loop)] = 1, -loop
    y = lfilter([1.0], den, x)
    y = highpass(np.pad(y, (0, 1024)), 0.6 * f, 2)[:n] * swell(n, 0.001, 0.5)
    return y / np.abs(y).max()


def modes(freqs, amps, lives, seconds: float, split=0.0, attack: float = 0.004, seed: int = 0) -> np.ndarray:
    """A struck object: every mode is a dying sine. `split` (Hz, or one per mode) makes pairs that beat, as in bowls and bells."""
    t, rng, x = clock(seconds), np.random.default_rng(seed), 0.0
    splits = np.broadcast_to(split, (len(freqs),))
    for f, a, life, s in zip(freqs, amps, lives, splits):
        p = rng.uniform(0, TAU)
        y = np.sin(TAU * (f - s / 2) * t + p) + (np.sin(TAU * (f + s / 2) * t + p + 1.1) if s else 0)
        x = x + a * np.exp(-6.91 * t / life) * y
    x = x * (1 - np.exp(-t / attack)) * swell(len(t), 0, min(1.0, seconds / 6))
    return x / np.abs(x).max()


def singing_bowl(note, seconds: float = 30.0, seed: int = 0) -> np.ndarray:
    f = hz(note)
    r = [1, 2.74, 5.08, 7.95, 11.2]
    return modes([f * x for x in r], [1, 0.42, 0.16, 0.05, 0.015], [seconds, seconds * 0.55, seconds * 0.3, seconds * 0.17, seconds * 0.1], seconds, split=[0.55, 1.1, 1.7, 2.2, 3.0], attack=0.03, seed=seed)


def handpan(note, velocity: float = 0.5, seconds: float = 5.0) -> np.ndarray:
    f, v = hz(note), float(np.clip(velocity, 0.05, 1))
    x = modes([f, 2 * f * 1.001, 3 * f * 0.999, 4.02 * f, 5.4 * f], [1, 0.55 * (0.5 + v), 0.26 * (0.4 + v), 0.06, 0.03 * v], [4.6, 3.2, 2.2, 0.9, 0.3], seconds, split=[0.25, 0.4, 0.6, 0, 0], attack=0.003, seed=int(midi(note)))
    tap = np.random.default_rng(int(midi(note))).standard_normal(int(0.03 * SR)) * np.exp(-np.arange(int(0.03 * SR)) / SR / 0.004)
    x[: len(tap)] += lowpass(tap, 1800) * 0.05
    return x * (0.25 + 0.75 * v)


def glide(points: list[tuple[float, float]], n: int) -> np.ndarray:
    """Pitch over time in midi, from (second, note) points, eased between them."""
    t, out = np.arange(n) / SR, np.empty(n)
    ts, ps = zip(*points)
    i = np.clip(np.searchsorted(ts, t, "right") - 1, 0, len(ts) - 1)
    j = np.minimum(i + 1, len(ts) - 1)
    ts, ps = np.array(ts, float), np.array(ps, float)
    span = np.maximum(ts[j] - ts[i], 1e-6)
    u = np.clip((t - ts[i]) / span, 0, 1)
    out[:] = ps[i] + (ps[j] - ps[i]) * (0.5 - 0.5 * np.cos(np.pi * u))
    return out


# ------------------------------------------------------------------ finishing
def seam(x: np.ndarray) -> float:
    """Jump at the loop point, compared with the usual step between samples (about 1 is seamless)."""
    step = np.abs(np.diff(x, axis=0))
    return float((np.abs(x[0] - x[-1]) / (np.percentile(step, 99, axis=0) + 1e-9)).max())


def loudness(path: Path) -> tuple[float, float]:
    """Integrated loudness (LUFS) and true peak (dB) as measured by ffmpeg."""
    out = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    tail = out[out.rfind("Summary"):]
    return float(re.search(r"I:\s+(-?[\d.]+) LUFS", tail)[1]), float(re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", tail)[1])


def master(x: np.ndarray, low: float = 38, high: float = 11000, tilt: float = 0.0) -> np.ndarray:
    """Cuts rumble and glare, narrows the lows to the middle, optional tilt in dB per octave above 1 kHz."""
    x = curve(x, lambda f: 1 / np.sqrt(1 + (low / f) ** 4) / np.sqrt(1 + (f / high) ** 4) * 10 ** (tilt * np.maximum(0, np.log2(f / 1000)) / 20))
    mid, side = x.mean(1), (x[:, 0] - x[:, 1]) / 2
    side = highpass(side, 140, 1)
    return np.stack([mid + side, mid - side], 1)


def save(name: str, x: np.ndarray, info: dict | None = None, kbps: int = 64) -> dict:
    """Level, write <name>.m4a with the loop padded on both ends, and enter it in catalog.json.

    24 kHz is the rate at which the app mixes, and master() leaves next to nothing above 8 kHz anyway."""
    import soundfile as sf

    OUT.mkdir(parents=True, exist_ok=True)
    x = np.asarray(x, float)
    x = x / (np.abs(x).max() + 1e-12) * 0.5
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "a.wav"
        for _ in range(2):
            sf.write(wav, x, SR, subtype="FLOAT")
            lufs, peak = loudness(wav)
            gain = min(10 ** ((LUFS - lufs) / 20), 10 ** ((-2.0 - peak) / 20) * 1.6)
            x = x * gain
            hot = np.abs(x) > 0.6  # round off the rare peak instead of turning everything down
            x[hot] = np.sign(x[hot]) * (0.6 + 0.25 * np.tanh((np.abs(x[hot]) - 0.6) / 0.25))
        full = np.concatenate([x[-PAD * SR :], x, x[: PAD * SR]])
        sf.write(wav, full, SR, subtype="PCM_24")
        target = OUT / f"{name}.m4a"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-ar", "24000", "-c:a", "aac_at" if _apple() else "aac", "-b:a", f"{kbps}k", "-movflags", "+faststart", "-map_metadata", "-1", str(target)], check=True)
        lufs, peak = loudness(wav)
    entry = {"id": name, **(info or {}), "loop": len(x) // SR, "pad": PAD, "v": hashlib.sha1(target.read_bytes()).hexdigest()[:8]}  # v: a new address for a new file
    index = OUT / "catalog.json"
    with open(OUT / ".lock", "w") as lock:  # several pieces may be rendered at once
        fcntl.flock(lock, fcntl.LOCK_EX)
        book = json.loads(index.read_text(encoding="utf-8")) if index.exists() else []
        at = next((i for i, e in enumerate(book) if e["id"] == name), len(book))
        book[at : at + 1] = [entry]  # a piece that is rendered again keeps its place in the list
        index.write_text(json.dumps(book, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    report = {"id": name, "seconds": len(x) // SR, "lufs": lufs, "peak_db": peak, "seam": round(seam(x), 2), "kB": target.stat().st_size // 1024}
    print(report, flush=True)
    return report


@lru_cache(maxsize=1)
def _apple() -> bool:
    return " aac_at " in subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
