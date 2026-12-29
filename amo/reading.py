"""Reading a meditation aloud: a paragraph at a time, slowly, at an even volume.

What the research says (knowledge/meditation/research): the calm of the voice matters more than the
cleverness of the script; a calm but natural speed, slowed by the quiet between lines and not by stretching the voice; no line may be louder than the ones before."""
from __future__ import annotations

import json
import re
from functools import lru_cache

import numpy as np

from .config import ROOT
from .providers.base import synth

PACE_FILE = ROOT / "assets" / "voices" / "pace.json"  # made by scripts/calibrate_reading.py
TARGET = {"zh": 230, "en": 145}  # Chinese characters or English words a minute, pauses not counted
SLOWEST = 0.92  # the voice keeps its natural speed; a listener found slowed voices odd. The pauses make the calm
LEVEL = -21.0  # loudness of the voiced parts, dB
# How each part of a session sounds: hint for Doubao, hints for Aliyun (100 characters at most, a
# Chinese one counts double), pause between lines (s), change of speed and of loudness (dB)
PARTS = {
    "open": ("深夜，坐在床边对快睡着的人说话，声音很轻、很近，带一点气声，语速自然从容，每句句尾自然放低，情绪平稳。",
             "请用普通话说。深夜枕边低语，气声轻柔，语速从容，句尾放低，情绪平稳。",
             "Speak English. Low bedside voice, soft and breathy, natural unhurried pace, falling endings.", 2.0, 1.0, 0.0),
    "main": ("深夜，坐在床边对快睡着的人说话，声音很轻、很近，带一点气声，语速自然从容，每句句尾自然放低，情绪平稳。",
             "请用普通话说。深夜枕边低语，气声轻柔，语速从容，句尾放低，情绪平稳。",
             "Speak English. Low bedside voice, soft and breathy, natural unhurried pace, falling endings.", 2.6, 1.0, -0.5),
    "drift": ("几乎是耳语，声音比刚才更轻、更低，像怕吵醒身边的人，句尾慢慢消失。",
              "请用普通话说。近乎耳语，更轻更低，像怕吵醒身边的人，句尾渐弱。",
              "Speak English. Almost a whisper, lower, as if someone sleeps nearby. Fade out.", 3.4, 1.0, -2.0),
}
PARTS["breath"] = PARTS["main"]
# Someone awake (on the way, focusing) needs a clear voice, not a whisper
AWAKE = ("用平静、清楚、温和的声音说，语速从容，像坐在旁边的朋友，不要耳语，也不要兴奋。",
         "请用普通话说。平静清楚温和，语速从容，像身边的朋友，不要耳语。",
         "Speak English. Calm, clear and warm, unhurried, like a friend nearby. No whisper.")


@lru_cache(maxsize=1)
def _paces() -> dict:
    return json.loads(PACE_FILE.read_text()) if PACE_FILE.exists() else {}


def pace_of(voice: str, lang: str) -> float:
    """The speed setting at which this voice reaches TARGET (every voice starts from its own tempo)."""
    return _paces().get(voice, {}).get(lang, 0.95)


def level(x: np.ndarray, sr: int, target: float) -> np.ndarray:
    """Even loudness, measured on the voiced parts only, and soft edges."""
    n = max(1, int(0.05 * sr))
    if len(x) < n:
        return x
    rms = np.sqrt(np.mean(x[: len(x) // n * n].reshape(-1, n) ** 2, axis=1) + 1e-12)
    voiced = rms[rms > max(rms.max() * 0.1, 1e-4)]
    if not len(voiced):
        return x
    y = x * (10 ** (target / 20) / np.sqrt(np.mean(voiced**2)))
    y = y * min(1.0, 0.7 / max(float(np.abs(y).max()), 1e-9))
    a, b = min(int(0.03 * sr), len(y)), min(int(0.12 * sr), len(y))
    y[:a] *= np.linspace(0, 1, a)
    y[-b:] *= np.linspace(1, 0, b)
    return y.astype(np.float32)


def trim(x: np.ndarray, sr: int, thresh_db: float = -50.0) -> np.ndarray:
    n = int(0.02 * sr)
    loud = np.flatnonzero(20 * np.log10(np.sqrt(np.mean(x[: len(x) // n * n].reshape(-1, n) ** 2, axis=1)) + 1e-9) > thresh_db)
    return x[max(0, loud[0] - 2) * n : (loud[-1] + 8) * n] if len(loud) else x[:0]


def _steady(tts, lines: list[str], pause: float, hint: str, speed: float, lang: str) -> np.ndarray:
    """A recording of a believable length. Once in a while a service returns half a minute of hiss for two
    words, or nothing; that must never reach someone who is falling asleep."""
    text = " ".join(lines)
    units = len(re.findall(r"[\u4e00-\u9fff]", text)) + 2 * len(re.findall(r"[A-Za-z0-9']+", text))
    quiet = pause * (len(lines) - 1)
    longest, shortest = 3.5 + 0.95 * units + 1.7 * quiet, 0.09 * units + 0.6 * quiet
    trouble: Exception | None = None
    for i in range(4):
        try:
            x = trim(tts.read(lines, pause, hint, min(1.0, speed + 0.04 * i), lang, limit_s=longest + 3), tts.sample_rate)
            if shortest <= len(x) / tts.sample_rate <= longest:
                return x
            trouble = RuntimeError(f"{len(x) / tts.sample_rate:.1f} s of sound for {text[:20]!r}")
        except Exception as e:
            trouble = e
        print(f"[reading] try {i + 1}: {type(trouble).__name__}: {str(trouble)[:120]}", flush=True)
    raise trouble or RuntimeError("no sound")


def read(tts, lines: list[str], part: str = "main", lang: str = "zh", slow: bool = False, awake: bool = False) -> np.ndarray:
    zh, ali_zh, ali_en, pause, speed, gain = PARTS.get(part, PARTS["main"])
    if awake:
        (zh, ali_zh, ali_en), speed, gain, pause = AWAKE, 1.08, 0.0, 1.2
    if slow:  # "slower" means more quiet between the sentences, never a dragged voice
        pause *= 1.6
    if hasattr(tts, "read"):
        hint = zh if tts.name.startswith("volc") else ali_zh if lang == "zh" else ali_en
        speed *= pace_of(tts.voice, lang)
        audio = _steady(tts, lines, pause, hint, min(1.0, max(SLOWEST, speed)), lang)
    else:  # local: one line at a time, joined with the same pauses
        from .audio import compress_silence
        from .config import SETTINGS

        audio = np.zeros(0, np.float32)
        for line in lines:
            x = compress_silence(synth(tts, line, style=SETTINGS.meditation_style, lang=lang), tts.sample_rate)
            audio = np.concatenate([audio, *([np.zeros(int(pause * tts.sample_rate), np.float32)] if len(audio) else []),
                                    level(x, tts.sample_rate, LEVEL)])
    return level(trim(audio, tts.sample_rate), tts.sample_rate, LEVEL + gain)
