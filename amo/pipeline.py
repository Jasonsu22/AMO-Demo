"""One chat turn: (audio | text) -> ASR -> streaming LLM -> sentence split -> streaming TTS.

Yields events so the web demo can play audio as it arrives and the benchmark can time
every stage. Timings are measured from the moment the user's speech ended (t0)."""
from __future__ import annotations

import queue
import threading
import time
from dataclasses import dataclass, field
from typing import Iterator

import numpy as np

from . import store
from .audio import SentenceSplitter, clean_for_tts, detect_lang, trim_stream
from .config import SETTINGS
from .prompts import CHAT_SYSTEM, REPLY_HINT
from .providers.local import TextFeed, threaded
from .registry import Stack


@dataclass
class Event:
    type: str  # asr | token | sentence | audio | done | error
    text: str = ""
    audio: np.ndarray | None = None
    sample_rate: int = 0
    timings: dict = field(default_factory=dict)


@dataclass
class Conversation:
    session_id: str
    history: list[dict] = field(default_factory=list)
    max_turns: int = 10
    role_note: str = ""

    def messages(self, user_text: str) -> list[dict]:
        return [{"role": "system", "content": CHAT_SYSTEM + self.role_note}, *self.history[-2 * self.max_turns :],
                {"role": "user", "content": user_text}]


def chat_turn(stack: Stack, conv: Conversation | None, *, audio16k: np.ndarray | None = None,
              text: str | None = None, log: bool = True, max_tokens: int = 100) -> Iterator[Event]:
    t0 = time.perf_counter()
    tm: dict = {"stack": stack.label}
    el = lambda: round(time.perf_counter() - t0, 3)  # noqa: E731

    # 1) ASR
    if audio16k is not None:
        r = stack.asr.transcribe(audio16k)
        text = r.text
        tm["asr_s"] = round(r.seconds, 3)
        tm["user_audio_s"] = round(len(audio16k) / 16000, 2)
    text = (text or "").strip()
    yield Event("asr", text=text, timings={"t": el()})
    if not text:
        yield Event("done", timings={**tm, "error": "empty transcript"})
        return
    lang = detect_lang(text)

    # 2) LLM (on a helper thread so it keeps generating while TTS runs)
    prompt = f"{text}\n{REPLY_HINT[lang]}"
    messages = conv.messages(prompt) if conv else [{"role": "system", "content": CHAT_SYSTEM},
                                                   {"role": "user", "content": prompt}]
    splitter = SentenceSplitter()
    reply = ""
    tts_rate = stack.tts.sample_rate
    audio_total = 0

    def speak(sentence: str) -> Iterator[Event]:
        nonlocal audio_total
        clean = clean_for_tts(sentence)
        if not clean:
            return
        yield Event("sentence", text=sentence, timings={"t": el()})
        tm.setdefault("first_sentence_s", el())
        for chunk in trim_stream(stack.tts.stream(clean, style=SETTINGS.chat_style, lang=detect_lang(clean)), tts_rate):
            if not len(chunk):
                continue
            tm.setdefault("first_audio_s", el())
            audio_total += len(chunk)
            yield Event("audio", audio=chunk, sample_rate=tts_rate)

    def in_one_take() -> Iterator[Event]:
        """For voices that can speak a reply while it is being written (steadier tone)."""
        nonlocal reply, audio_total
        feed, written, stop, failed = TextFeed(), queue.Queue(), threading.Event(), []

        def write():
            source = stack.llm.stream(messages, max_tokens=max_tokens, temperature=0.7)
            try:
                for delta in source:
                    if stop.is_set():
                        source.close()
                        break
                    tm.setdefault("llm_first_token_s", el())
                    written.put(delta)
                    feed.put(delta)
                tm["llm_done_s"] = el()
            except Exception as e:
                failed.append(e)
            finally:
                feed.close()

        def new_words() -> Iterator[Event]:
            nonlocal reply
            while not written.empty():
                delta = written.get()
                reply += delta
                yield Event("token", text=delta)

        writer = threading.Thread(target=write, daemon=True)
        writer.start()
        voice = stack.tts.say(feed, style=SETTINGS.chat_style, lang=lang)
        try:
            for chunk in trim_stream(voice, tts_rate):
                yield from new_words()
                if len(chunk):
                    tm.setdefault("first_sentence_s", el())
                    tm.setdefault("first_audio_s", el())
                    audio_total += len(chunk)
                    yield Event("audio", audio=chunk, sample_rate=tts_rate)
            writer.join()
            yield from new_words()
            if failed:
                raise failed[0]
        finally:
            stop.set()
            voice.close()

    def in_sentences() -> Iterator[Event]:
        nonlocal reply
        for delta in threaded(stack.llm.stream(messages, max_tokens=max_tokens, temperature=0.7)):
            tm.setdefault("llm_first_token_s", el())
            reply += delta
            yield Event("token", text=delta)
            for s in splitter.feed(delta):
                yield from speak(s)
        tm["llm_done_s"] = el()
        for s in splitter.flush():
            yield from speak(s)

    try:
        yield from (in_one_take() if hasattr(stack.tts, "say") else in_sentences())
    except Exception as e:  # keep the demo alive; report the failing stage
        tm["error"] = f"{type(e).__name__}: {e}"
        yield Event("error", text=tm["error"])

    tm["total_s"] = el()
    tm["reply_audio_s"] = round(audio_total / tts_rate, 2) if tts_rate else 0
    if conv is not None:
        conv.history += [{"role": "user", "content": text}, {"role": "assistant", "content": reply}]
        if log:
            store.add_turn(conv.session_id, "user", text, lang, stack.label)
            store.add_turn(conv.session_id, "assistant", reply, detect_lang(reply), stack.label, tm)
    yield Event("done", text=reply.strip(), timings=tm)
