"""Meditation engine (Feature 2).

Session shape (matches the Demo doc flow: chat -> meditation, airbag "breathes" -> airbag slows
and stops, only soft music -> fade out):

  settle  (LLM, personalised from tonight's chat)
  breath  (template cues, inhale/exhale timed to the airbag, rhythm slows down, then silent cycles)
  body    (LLM body scan)
  drift   (LLM, few words, long pauses)
  music   (music only, then fade)

Phases are generated lazily: playback starts after the first phase is ready while the rest is
written in the background. If the LLM fails, a fixed fallback script is used (预录兜底)."""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator

import numpy as np

from .audio import clean_for_tts, compress_silence, silence
from .config import ROOT, SETTINGS
from .prompts import BREATH_CUES, MEDITATION_PHASES, MEDITATION_SYSTEM
from .providers.base import complete

FALLBACK_DIR = ROOT / "assets" / "fallback"
_LINE = re.compile(r"^(.*?)\s*[\[【(（]\s*(?:pause|停顿|停)?\s*[:：]?\s*(\d+(?:\.\d+)?)\s*(?:s|秒|sec)?\s*[\]】)）]\s*$",
                   re.I)


@dataclass
class Segment:
    phase: str  # settle | breath | body | drift | music
    text: str = ""  # spoken text ('' = silence only)
    gap_after: float = 0.0  # silence after speech, seconds
    breath: str | None = None  # inhale | exhale | None (drives the airbag)
    duration: float = 0.0  # for breath segments: total length of the phase


@dataclass
class MeditationPlan:
    lang: str = "zh"
    minutes: float = 10.0
    inhale: float = 4.0
    exhale: float = 6.0
    recap: str = ""
    log: list[dict] = field(default_factory=list)  # per-phase generation stats (for A/B)


def parse_lines(text: str, phase: str, default_gap: float) -> list[Segment]:
    segs = []
    for raw in text.splitlines():
        raw = raw.strip().lstrip("-•*0123456789.、) ").strip()
        if not raw:
            continue
        m = _LINE.match(raw)
        if m:
            words, gap = m.group(1).strip(), float(m.group(2))
        else:
            words, gap = raw, default_gap
        words = clean_for_tts(words)
        if words:
            segs.append(Segment(phase, words, min(max(gap, 1.0), 12.0)))
    return segs


def fallback_lines(lang: str, phase: str) -> list[Segment]:
    p = FALLBACK_DIR / f"{lang}_{phase}.txt"
    gap = {"settle": 4, "body": 6, "drift": 9}[phase]
    return parse_lines(p.read_text(encoding="utf-8"), phase, gap) if p.exists() else []


def write_phase(llm, plan: MeditationPlan, phase: str, n_lines: int) -> list[Segment]:
    language = "Simplified Chinese" if plan.lang == "zh" else "English"
    user = MEDITATION_PHASES[phase].format(n=n_lines, recap=plan.recap or "a long day")
    msgs = [{"role": "system", "content": MEDITATION_SYSTEM.format(language=language)},
            {"role": "user", "content": user}]
    t = time.perf_counter()
    default_gap = {"settle": 4, "body": 6, "drift": 9}[phase]
    try:
        text = complete(llm, msgs, max_tokens=60 * n_lines, temperature=0.7, long=True)
        segs = parse_lines(text, phase, default_gap)
        ok = len(segs) >= max(2, n_lines // 3)
    except Exception as e:  # network down, quota, etc.
        text, segs, ok = f"ERROR {e}", [], False
    plan.log.append({"phase": phase, "llm_s": round(time.perf_counter() - t, 2), "lines": len(segs),
                     "fallback": not ok, "raw": text[:2000]})
    return segs if ok else fallback_lines(plan.lang, phase)


def breath_segments(plan: MeditationPlan, guided: int, silent: int) -> list[Segment]:
    cues = BREATH_CUES[plan.lang]
    out = [Segment("breath", cues["intro"], 2.0)]
    total = guided + silent
    for i in range(total):
        k = i / max(total - 1, 1)  # rhythm slows ~25% across the phase
        inh, exh = plan.inhale * (1 + 0.25 * k), plan.exhale * (1 + 0.25 * k)
        spoken = i < guided
        out.append(Segment("breath", cues["inhale"][i % 3] if spoken else "", 0, "inhale", inh))
        out.append(Segment("breath", cues["exhale"][i % 3] if spoken else "", 0, "exhale", exh))
        if i == guided - 1:
            out.append(Segment("breath", cues["outro"], 1.5))
    return out


def plan_segments(llm, plan: MeditationPlan) -> Iterator[Segment]:
    """Yields segments in play order; LLM phases are written just-in-time."""
    cycle = (plan.inhale + plan.exhale) * 1.12
    total = plan.minutes * 60
    # rough budget: settle ~15%, body ~25%, drift ~15%, music tail ~10%, rest = breathing
    n_settle, n_body, n_drift = (6, 10, 6) if plan.minutes >= 6 else (4, 6, 4)
    yield from write_phase(llm, plan, "settle", n_settle)
    breath_budget = max(total * 0.35, 4 * cycle)
    cycles = int(breath_budget // cycle)
    guided = min(cycles, 6)
    yield from breath_segments(plan, guided, cycles - guided)
    yield from write_phase(llm, plan, "body", n_body)
    yield from write_phase(llm, plan, "drift", n_drift)
    yield Segment("music", "", gap_after=max(30.0, total * 0.1))


@dataclass
class RenderedSegment:
    seg: Segment
    audio: np.ndarray  # speech only (may be empty)
    sample_rate: int
    gap_after: float  # silence to leave after the speech
    tts_s: float


def render(tts, segments: Iterator[Segment], lang: str) -> Iterator[RenderedSegment]:
    from .providers.base import synth

    cache: dict[str, np.ndarray] = {}
    for seg in segments:
        t = time.perf_counter()
        audio = np.zeros(0, dtype=np.float32)
        if seg.text:
            if seg.breath and seg.text in cache:
                audio = cache[seg.text]
            else:
                audio = compress_silence(synth(tts, seg.text, style=SETTINGS.meditation_style, lang=lang),
                                         tts.sample_rate)
                if seg.breath:
                    cache[seg.text] = audio
        dur = len(audio) / tts.sample_rate
        gap = max(seg.duration - dur, 0.3) if seg.breath else seg.gap_after
        yield RenderedSegment(seg, audio, tts.sample_rate, gap, time.perf_counter() - t)


def mixdown(pieces: list[RenderedSegment], music: np.ndarray | None, sr: int,
            music_gain: float = 0.18, fade_s: float = 20.0) -> np.ndarray:
    """Full-session WAV (voice + silences + looping music, final fade) for export / listening."""
    voice = np.concatenate([np.concatenate([p.audio, silence(p.gap_after, sr)]) for p in pieces]
                           or [np.zeros(1, np.float32)])
    if music is not None and len(music):
        reps = int(np.ceil(len(voice) / len(music)))
        bed = np.tile(music, reps)[: len(voice)] * music_gain
        voice = voice + bed
    n = min(int(fade_s * sr), len(voice))
    voice[-n:] *= np.linspace(1, 0, n)
    return np.clip(voice, -1, 1).astype(np.float32)


def load_music(sr: int) -> np.ndarray | None:
    from .audio import read_wav

    p = ROOT / "assets" / "music" / "ambient.wav"
    if not p.exists():
        return None
    return read_wav(p, target_sr=sr)[0]


def recap_from_turns(turns: list[dict], limit: int = 300) -> str:
    said = " / ".join(t["text"] for t in turns if t["role"] == "user")
    return said[-limit:]


def choose_lang(turns: list[dict]) -> str:
    from .audio import detect_lang

    langs = [detect_lang(t["text"]) for t in turns if t["role"] == "user"]
    if not langs:
        return "zh"
    return "en" if langs.count("en") > len(langs) / 2 else "zh"


def fallback_audio(lang: str) -> Path | None:
    p = FALLBACK_DIR / f"{lang}_full.wav"
    return p if p.exists() else None


__all__ = ["MeditationPlan", "Segment", "plan_segments", "render", "mixdown", "load_music",
           "recap_from_turns", "choose_lang", "fallback_audio", "Path"]
