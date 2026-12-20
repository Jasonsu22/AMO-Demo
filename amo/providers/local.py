"""Local engines on Apple Silicon (MLX): Qwen3-ASR, Qwen3.5 LLM, Qwen3-TTS.

All MLX work runs on ONE dedicated thread. Generators are created and advanced on that
thread, so a local LLM and a local TTS can interleave safely (LLM token, TTS chunk, ...)
without two threads touching Metal at once."""
from __future__ import annotations

import queue
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from typing import Callable, Iterator

import numpy as np

from ..config import SETTINGS
from .base import ASRResult

_MLX = ThreadPoolExecutor(max_workers=1, thread_name_prefix="mlx")
_SENTINEL = object()
_LOAD_LOCK = threading.RLock()  # the warm-up thread and a first request may race to load


@lru_cache(maxsize=None)
def _pin_memory():
    """Keep model weights resident between turns. Otherwise macOS pages them out while the
    demo idles and the next reply stalls for seconds while they are read back."""
    import mlx.core as mx

    cap = mx.device_info()["max_recommended_working_set_size"]
    on_mlx(lambda: (mx.set_wired_limit(int(min(SETTINGS.local.wired_gb * 2**30, 0.9 * cap))),
                    mx.set_cache_limit(512 * 2**20)))


def on_mlx(fn: Callable, *a, **kw):
    return _MLX.submit(fn, *a, **kw).result()


def mlx_iter(factory: Callable[[], Iterator]) -> Iterator:
    """Run generator `factory()` on the MLX thread, one step per submit."""
    holder: dict = {}

    def make():
        holder["g"] = factory()

    on_mlx(make)

    def step():
        try:
            return next(holder["g"])
        except StopIteration:
            return _SENTINEL

    try:
        while True:
            item = on_mlx(step)
            if item is _SENTINEL:
                return
            yield item
    finally:  # interrupted: release the generator on the thread that owns it
        on_mlx(holder["g"].close)


class LocalASR:
    def __init__(self, model: str | None = None):
        self.model_id = model or SETTINGS.local.asr
        self.name = f"local:{self.model_id.rstrip('/').split('/')[-1]}"
        self._m = None

    def load(self):
        with _LOAD_LOCK:
            if self._m is None:
                from mlx_audio.stt import load

                _pin_memory()
                self._m = on_mlx(load, self.model_id)
        return self

    def transcribe(self, audio16k: np.ndarray) -> ASRResult:
        self.load()
        import mlx.core as mx

        t = time.perf_counter()
        r = on_mlx(lambda: self._m.generate(mx.array(audio16k.astype(np.float32))))
        return ASRResult(text=(r.text or "").strip(), seconds=time.perf_counter() - t)


class LocalLLM:
    def __init__(self, model: str | None = None):
        self.model_id = model or SETTINGS.local.llm
        self.name = f"local:{self.model_id.split('/')[-1]}"
        self._m = self._tok = None

    def load(self):
        with _LOAD_LOCK:
            if self._m is None:
                from mlx_lm import load

                _pin_memory()
                self._m, self._tok = on_mlx(load, self.model_id)
                # warm-up: first call compiles kernels (~3.5 s otherwise)
                list(self.stream([{"role": "user", "content": "hi"}], max_tokens=2))
        return self

    def _prompt(self, messages: list[dict]) -> str:
        try:
            return self._tok.apply_chat_template(
                messages, add_generation_prompt=True, enable_thinking=False, tokenize=False
            )
        except TypeError:
            return self._tok.apply_chat_template(messages, add_generation_prompt=True, tokenize=False)

    def stream(self, messages, max_tokens=300, temperature=0.7, long=False) -> Iterator[str]:
        if self._m is None:
            self.load()
        from mlx_lm import stream_generate
        from mlx_lm.sample_utils import make_sampler

        prompt = self._prompt(messages)
        sampler = make_sampler(temp=temperature, top_p=0.9)

        def gen():
            for r in stream_generate(self._m, self._tok, prompt, max_tokens=max_tokens, sampler=sampler):
                yield r.text

        for piece in mlx_iter(gen):
            if piece:
                yield piece


class LocalTTS:
    def __init__(self, model: str | None = None, voice: str | None = None):
        self.model_id = model or SETTINGS.local.tts
        self.voice = voice or SETTINGS.local.tts_voice
        self.name = f"local:{self.model_id.split('/')[-1]}/{self.voice}"
        self.sample_rate = 24000
        self._m = None

    def load(self):
        with _LOAD_LOCK:
            if self._m is None:
                from mlx_audio.tts.utils import load_model

                _pin_memory()
                self._m = on_mlx(load_model, self.model_id)
                self.sample_rate = self._m.sample_rate
                list(self.stream("你好。"))  # warm-up
        return self

    def unload(self):
        """Free the weights (the 3 GB meditation voice is only needed during a session)."""
        import mlx.core as mx

        with _LOAD_LOCK:
            self._m = None
            on_mlx(mx.clear_cache)

    def stream(self, text: str, style: str | None = None, lang: str = "auto") -> Iterator[np.ndarray]:
        if self._m is None:
            self.load()
        if not text.strip():
            return
        lang_code = {"zh": "chinese", "en": "english"}.get(lang, "auto")

        def gen():
            for r in self._m.generate(
                text.replace("\n", " "),
                voice=self.voice,
                instruct=style,
                lang_code=lang_code,
                stream=True,
                streaming_interval=0.4,
            ):
                yield np.array(r.audio, dtype=np.float32)

        yield from mlx_iter(gen)


def threaded(it: Iterator) -> Iterator:
    """Drain an iterator on a helper thread (lets online + local stages overlap)."""
    q: queue.Queue = queue.Queue()  # unbounded: an abandoned consumer must not block the producer

    stop = threading.Event()

    def run():
        try:
            for x in it:
                if stop.is_set():
                    it.close()
                    break
                q.put(x)
        except BaseException as e:  # surface errors to the consumer
            q.put(e)
        q.put(_SENTINEL)

    threading.Thread(target=run, daemon=True).start()
    try:
        while True:
            x = q.get()
            if x is _SENTINEL:
                return
            if isinstance(x, BaseException):
                raise x
            yield x
    finally:
        stop.set()
