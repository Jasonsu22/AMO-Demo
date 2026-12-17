"""Provider interfaces. Every engine (local MLX or online DashScope) implements one of these,
so the pipeline, meditation engine and A/B benchmark never care which one is running."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator, Protocol

import numpy as np


@dataclass
class ASRResult:
    text: str
    seconds: float  # wall time spent in the ASR call


class ASR(Protocol):
    name: str

    def transcribe(self, audio16k: np.ndarray) -> ASRResult: ...


class LLM(Protocol):
    name: str

    def stream(
        self, messages: list[dict], max_tokens: int = 300, temperature: float = 0.7, long: bool = False
    ) -> Iterator[str]:
        """Yield text deltas. `long=True` selects the quality model (diary, meditation)."""
        ...


class TTS(Protocol):
    name: str
    sample_rate: int

    def stream(self, text: str, style: str | None = None, lang: str = "auto") -> Iterator[np.ndarray]:
        """Yield float32 mono chunks at self.sample_rate as soon as they are ready."""
        ...


def synth(tts: TTS, text: str, style: str | None = None, lang: str = "auto") -> np.ndarray:
    chunks = list(tts.stream(text, style=style, lang=lang))
    return np.concatenate(chunks) if chunks else np.zeros(0, dtype=np.float32)


def complete(llm: LLM, messages: list[dict], **kw) -> str:
    return "".join(llm.stream(messages, **kw))
