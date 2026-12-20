"""Local engines on Apple Silicon (MLX): Qwen3-ASR, Qwen3.5 LLM, Qwen3-TTS.

All MLX work runs on ONE dedicated thread. Generators are created and advanced on that
thread, so a local LLM and a local TTS can interleave safely (LLM token, TTS chunk, ...)
without two threads touching Metal at once."""
from __future__ import annotations

import copy
import queue
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from typing import Callable, Iterator

import numpy as np

from ..audio import clean_for_tts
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
        try:
            on_mlx(holder["g"].close)
        except RuntimeError:  # the program is exiting
            pass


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
        self._read: tuple[list[int], list] | None = None  # (tokens, model state after reading them)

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

    def prime(self, messages: list[dict]) -> None:
        """Read a conversation in advance; the next stream() that continues it only has to read
        what is new. (The state of this model family cannot be rewound, so it is copied.)"""
        import mlx.core as mx
        from mlx_lm.models.cache import make_prompt_cache

        self.load()
        a, b = (self._tok.encode(self._prompt([*messages, {"role": "user", "content": x}]), add_special_tokens=False)
                for x in ("a", "我"))
        n = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), 0)

        def read():
            old = self._read
            if old and old[0] == a[: len(old[0])][:n] and len(old[0]) <= n:
                tokens, cache = list(old[0]), old[1]
            else:
                tokens, cache = [], make_prompt_cache(self._m)
            for i in range(len(tokens), n, 512):
                self._m(mx.array([a[i : min(i + 512, n)]]), cache=cache)
                mx.eval([c.state for c in cache])
            self._read = (a[:n], cache)

        if n:
            on_mlx(read)

    def stream(self, messages, max_tokens=300, temperature=0.7, long=False) -> Iterator[str]:
        if self._m is None:
            self.load()
        from mlx_lm import stream_generate
        from mlx_lm.sample_utils import make_sampler

        prompt = self._prompt(messages)
        sampler = make_sampler(temp=temperature, top_p=0.9)

        def gen():
            tokens, extra = self._tok.encode(prompt, add_special_tokens=False), {}
            if self._read and len(self._read[0]) < len(tokens) and tokens[: len(self._read[0])] == self._read[0]:
                tokens, extra = tokens[len(self._read[0]) :], {"prompt_cache": copy.deepcopy(self._read[1])}
            for r in stream_generate(self._m, self._tok, tokens, max_tokens=max_tokens, sampler=sampler, **extra):
                yield r.text

        for piece in mlx_iter(gen):
            if piece:
                yield piece


class TextFeed:
    """Text that is still being written, for a voice that starts speaking meanwhile."""

    def __init__(self):
        self.text, self.closed, self._change = "", False, threading.Condition()

    def put(self, delta: str) -> None:
        with self._change:
            self.text += delta
            self._change.notify_all()

    def close(self) -> None:
        with self._change:
            self.closed = True
            self._change.notify_all()

    def wait(self, seen: int) -> None:
        with self._change:
            self._change.wait_for(lambda: self.closed or len(self.text) > seen, timeout=30)


class LocalTTS:
    def __init__(self, model: str | None = None, voice: str | None = None):
        self.model_id = model or SETTINGS.local.tts
        self.voice = voice or SETTINGS.local.tts_voice
        self.name = f"local:{self.model_id.split('/')[-1]}/{self.voice}"
        self.sample_rate = 24000
        self._m = None
        self._owner: LocalTTS | None = None  # set on copies made by with_voice

    def load(self):
        with _LOAD_LOCK:
            if self._m is None:
                from mlx_audio.tts.utils import load_model

                _pin_memory()
                self._m = on_mlx(load_model, self.model_id)
                self.sample_rate = self._m.sample_rate
                list(self.stream("你好。"))  # warm-up
        return self

    def with_voice(self, voice: str) -> "LocalTTS":
        """The same model speaking as someone else; the weights are shared."""
        self.load()
        other = copy.copy(self)
        other.voice, other.name, other._owner = voice, f"{self.name.rsplit('/', 1)[0]}/{voice}", self
        return other

    def unload(self):
        """Free the weights (the 3 GB meditation voice is only needed during a session)."""
        if self._owner:
            self._m = None
            return self._owner.unload()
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
                max_tokens=self._limit(len(self._m.tokenizer.encode(text))),
            ):
                yield np.array(r.audio, dtype=np.float32)

        yield from mlx_iter(gen)

    @staticmethod
    def _limit(text_tokens: int) -> int:
        """Most 80 ms steps a text can need; now and then the model would go on for minutes."""
        return max(75, 10 * text_tokens)

    def say(self, feed: TextFeed, style: str | None = None, lang: str = "auto") -> Iterator[np.ndarray]:
        """Speak a reply in ONE take while it is being written. Separate takes per sentence each
        pick their own pitch and mood, which sounds like the speaker keeps changing.

        Uses the model's text-streaming mode (one text token per 80 ms step), which mlx-audio
        does not expose; the loop follows its _generate_with_instruct (mlx-audio 0.6.12)."""
        self.load()
        seen = 0
        for chunk in mlx_iter(lambda: self._take(feed, style, lang)):
            if chunk is None:  # caught up with the writer; let it use the GPU
                feed.wait(seen)
                seen = len(feed.text)
            else:
                yield chunk

    def _take(self, feed: TextFeed, style: str | None, lang: str):
        import mlx.core as mx

        m, talker, cfg = self._m, self._m.talker, self._m.config.talker_config
        fed: list[int] = []

        def unread() -> list[int]:
            closed, text = feed.closed, clean_for_tts(feed.text)
            ids = m.tokenizer.encode(text) if text else []
            return ids[len(fed) :] if closed else ids[len(fed) : -2]  # the last tokens may still change

        while not feed.closed and len(unread()) < 3:
            yield None
        ids = unread()
        if not ids:
            return
        embed = lambda t: talker.text_projection(talker.get_text_embeddings()(mx.array([t])))  # noqa: E731
        end_mark, pad = embed([m.config.tts_eos_token_id]), embed([m.config.tts_pad_token_id])
        # everything up to the text is the same as for a one-letter text; keep only that part
        whole, _, _ = m._prepare_generation_inputs(
            text="a", language={"zh": "chinese", "en": "english"}.get(lang, "auto"), speaker=self.voice, instruct=style)
        start = talker.get_input_embeddings()(mx.array([[cfg.codec_bos_id]]))
        x = mx.concatenate([whole[:, :-3], embed(ids[:1]) + start], axis=1)
        fed.append(ids[0])

        opts = m._resolve_generation_options(None, None, None, None, None)
        pick = {k: opts[k] for k in ("temperature", "top_k", "top_p")}
        eos, vocab = cfg.codec_eos_token_id, cfg.vocab_size
        special = [i for i in range(vocab - 1024, vocab) if i != eos]
        cache, code_cache = talker.make_cache(), talker.code_predictor.make_cache()
        decoder = m.speech_tokenizer.decoder
        decoder.reset_streaming_state()
        firsts, codes, ended, steps = [], [], False, 0

        def sound():
            wav = decoder.streaming_step(mx.transpose(mx.stack(codes, axis=1), (0, 2, 1))).squeeze(1)[0]
            codes.clear()
            return np.array(wav, dtype=np.float32)

        try:
            while not ended or steps < self._limit(len(fed)):
                logits, hidden = talker(x, cache=cache)
                first = m._sample_token(logits, **pick, repetition_penalty=opts["repetition_penalty"],
                                        generated_tokens=firsts or None,
                                        suppress_tokens=special if ended else [*special, eos])
                tokens = [first]
                for c in code_cache:
                    c.keys = c.values = None
                    c.offset = 0
                for i in range(cfg.num_code_groups - 1):
                    q = (mx.concatenate([hidden[:, -1:, :], talker.get_input_embeddings()(first)], axis=1) if i == 0
                         else talker.code_predictor.codec_embedding[i - 1](tokens[-1]))
                    guess, code_cache, _ = talker.code_predictor(q, cache=code_cache, generation_step=i)
                    tokens.append(m._sample_token(guess, **pick))
                spoken = talker.get_input_embeddings()(first)
                for i, code in enumerate(tokens[1:]):
                    spoken = spoken + talker.code_predictor.codec_embedding[i](code)
                mx.eval(spoken, first)
                if int(first[0, 0]) == eos:
                    break
                firsts.append(int(first[0, 0]))
                codes.append(mx.concatenate(tokens, axis=1))
                steps += 1
                if len(codes) >= 5:
                    yield sound()
                if ended:
                    x = pad + spoken
                    continue
                while not (ids := unread()) and not feed.closed:
                    yield None
                if ids:
                    fed.append(ids[0])
                    x = embed(ids[:1]) + spoken
                else:
                    ended = True
                    x = end_mark + spoken
            if codes:
                yield sound()
        finally:
            decoder.reset_streaming_state()
            mx.clear_cache()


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
