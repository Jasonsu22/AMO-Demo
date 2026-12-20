"""Audio + text helpers shared by the pipeline, meditation engine and benchmark."""
from __future__ import annotations

import io
import re
import wave
from pathlib import Path

import numpy as np

# ---------------------------------------------------------------- audio


def to_float32(x) -> np.ndarray:
    a = np.asarray(x)
    if a.dtype == np.int16:
        return a.astype(np.float32) / 32768.0
    return a.astype(np.float32).reshape(-1)


def to_pcm16(x: np.ndarray) -> bytes:
    a = np.clip(to_float32(x), -1.0, 1.0)
    return (a * 32767.0).astype("<i2").tobytes()


def resample(x: np.ndarray, sr_in: int, sr_out: int) -> np.ndarray:
    """Linear-interpolation resampler (good enough for speech in a demo)."""
    if sr_in == sr_out or len(x) == 0:
        return x.astype(np.float32)
    n_out = int(round(len(x) * sr_out / sr_in))
    t_in = np.linspace(0.0, 1.0, num=len(x), endpoint=False)
    t_out = np.linspace(0.0, 1.0, num=n_out, endpoint=False)
    return np.interp(t_out, t_in, x).astype(np.float32)


def silence(seconds: float, sr: int) -> np.ndarray:
    return np.zeros(int(max(0.0, seconds) * sr), dtype=np.float32)


def read_wav(path: str | Path, target_sr: int | None = 16000) -> tuple[np.ndarray, int]:
    import soundfile as sf

    data, sr = sf.read(str(path), dtype="float32", always_2d=True)
    mono = data.mean(axis=1)
    if target_sr and sr != target_sr:
        mono, sr = resample(mono, sr, target_sr), target_sr
    return mono, sr


def write_wav(path: str | Path, x: np.ndarray, sr: int) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(to_pcm16(x))


def wav_bytes(x: np.ndarray, sr: int) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(to_pcm16(x))
    return buf.getvalue()


def trim_stream(chunks, sr: int, max_gap: float = 0.35, tail: float = 0.15,
                thresh_db: float = -40.0, frame: float = 0.02):
    """Streaming silence cap: drop leading silence, shorten long pauses, end with `tail` s.
    Keeps speech flowing when a sentence arrives as several separately synthesised pieces."""
    n, thr = int(frame * sr), 10 ** (thresh_db / 20)
    cap = int(max_gap / frame)
    buf, started, quiet = np.zeros(0, np.float32), False, []
    for c in chunks:
        buf = np.concatenate([buf, c])
        out = []
        while len(buf) >= n:
            f, buf = buf[:n], buf[n:]
            if np.sqrt(np.mean(f * f)) > thr:
                out += quiet + [f]
                quiet, started = [], True
            else:
                quiet.append(f)
                if len(quiet) > (cap if started else 3):  # drop the middle of the pause: keep the
                    del quiet[-4 if started else 0]       # word's decay and the next soft onset
        if out:
            yield np.concatenate(out)
    if started:
        yield np.concatenate([*quiet, buf, np.zeros(int(tail * sr), np.float32)])[: int(tail * sr)]


def compress_silence(x: np.ndarray, sr: int, max_gap: float = 0.8, keep: float = 0.6,
                     thresh_db: float = -40.0, frame: float = 0.02) -> np.ndarray:
    """Shorten silences longer than max_gap to `keep` seconds and trim both ends.
    Our scheduler owns the long pauses, so TTS-made pauses are kept short and predictable."""
    if len(x) == 0:
        return x
    n = max(1, int(frame * sr))
    frames = len(x) // n
    if frames == 0:
        return x
    rms = np.sqrt(np.mean(x[: frames * n].reshape(frames, n) ** 2, axis=1) + 1e-12)
    loud = 20 * np.log10(rms) > thresh_db
    if not loud.any():
        return x[:0]
    first, last = np.argmax(loud), len(loud) - 1 - np.argmax(loud[::-1])
    out, run = [], 0
    for i in range(first, last + 1):
        if loud[i]:
            if run:
                gap = run * frame
                k = int((keep if gap > max_gap else gap) / frame)
                out.append(x[(i - k) * n : i * n])
                run = 0
            out.append(x[i * n : (i + 1) * n])
        else:
            run += 1
    return np.concatenate(out).astype(np.float32)


def fade(x: np.ndarray, sr: int, fade_in: float = 0.0, fade_out: float = 0.0) -> np.ndarray:
    y = x.copy()
    n_in, n_out = int(fade_in * sr), int(fade_out * sr)
    if n_in:
        y[:n_in] *= np.linspace(0, 1, min(n_in, len(y)))[: len(y[:n_in])]
    if n_out:
        y[-n_out:] *= np.linspace(1, 0, min(n_out, len(y)))[: len(y[-n_out:])]
    return y


# ---------------------------------------------------------------- text

_CJK = re.compile(r"[一-鿿]")
_LATIN_WORD = re.compile(r"[A-Za-z]+")


def detect_lang(text: str) -> str:
    """'zh', 'en' or 'mix' — used for logging and picking reply/meditation language."""
    cjk = len(_CJK.findall(text))
    latin = len(_LATIN_WORD.findall(text))
    if cjk and latin:
        return "mix" if latin >= 2 else "zh"
    return "zh" if cjk else "en"


# Hard sentence ends, and soft ones we may cut at for the FIRST sentence (latency).
_HARD = "。！？!?；;\n"
_SOFT = "，,、：:"


class SentenceSplitter:
    """Feed streamed LLM tokens, get speakable sentences as soon as they complete.

    The first chunk may be cut at a comma once it is long enough, so TTS can start
    earlier (same trick as xiaozhi-esp32-server)."""

    def __init__(self, first_min_chars: int = 6, min_chars: int = 2):
        self.buf = ""
        self.first = True
        self.first_min_chars = first_min_chars
        self.min_chars = min_chars

    def feed(self, delta: str) -> list[str]:
        self.buf += delta
        out: list[str] = []
        while True:
            cut = self._find_cut()
            if cut < 0:
                break
            piece, self.buf = self.buf[: cut + 1], self.buf[cut + 1 :]
            piece = piece.strip()
            if len(piece) >= self.min_chars:
                out.append(piece)
                self.first = False
        return out

    def _find_cut(self) -> int:
        for i, ch in enumerate(self.buf):
            if ch in _HARD:
                # English '.'/'!' handled via _HARD '!?'; '.' needs a following space
                return i
            if ch == "." and i + 1 < len(self.buf) and self.buf[i + 1] in " \n":
                return i
            if self.first and ch in _SOFT and len(self.buf[:i].strip()) >= self.first_min_chars:
                return i
        return -1

    def flush(self) -> list[str]:
        rest, self.buf = self.buf.strip(), ""
        return [rest] if rest else []


def clean_for_tts(text: str) -> str:
    text = re.sub(r"\[[^\]]*\]", " ", text)  # drop [pause] style markers
    text = re.sub(r"[*#_`~>]+", "", text)  # markdown
    text = re.sub(r"[\U0001F300-\U0001FAFF☀-➿]", "", text)  # emoji
    return re.sub(r"\s+", " ", text).strip()
