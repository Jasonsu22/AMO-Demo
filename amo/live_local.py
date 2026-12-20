"""Live talk with local engines (or any Stack): hands-free turn taking around ASR -> LLM -> TTS.

To answer quickly without cutting people off, the reply is drafted as soon as the user pauses
(DRAFT_AFTER) but held back until the pause is long enough to mean "your turn": SURE if the
sentence sounds finished, UNSURE otherwise. If the user goes on, the draft is dropped and the
whole turn is answered instead. Speaking during a reply stops it.

Same interface and browser events as live.LiveSession (Doubao)."""
from __future__ import annotations

import asyncio
import threading
import time
from collections import deque
from dataclasses import dataclass, field

import numpy as np

from . import store
from .audio import detect_lang, to_pcm16, trim_stream
from .config import SETTINGS
from .live import LiveSession
from .pipeline import Conversation, chat_turn
from .prompts import LIVE_GREETING
from .providers.local import _LOAD_LOCK
from .turns import BLOCK, RATE, EchoGuard, VoiceDetector, end_of_turn

BLOCK_S = BLOCK / RATE
DRAFT_AFTER, SURE, UNSURE = 0.2, 0.7, 1.1  # seconds of silence
START_BLOCKS = 3  # ~0.1 s of voice starts a turn ...
CUT_IN_BLOCKS = 8  # ... ~0.25 s while the pillow talks, so a cough or "嗯" does not stop it
MIN_HEARD_S = 1.0  # a reply cut off earlier than this counts as "the user was not finished"


@dataclass
class Reply:
    cancel: threading.Event = field(default_factory=threading.Event)
    hold_s: float = UNSURE  # silence needed before it may be spoken
    waiting: list = field(default_factory=list)  # events held back until released
    released: bool = False
    user_text: str | None = None
    text: str = ""
    sentences: list = field(default_factory=list)  # (text, starts at second)
    sent_s: float = 0.0
    started: float | None = None  # when the first sound was sent
    complete: bool = False
    first_audio_s: float | None = None

    def playing(self) -> bool:
        return self.released and (not self.complete or
                                  (self.started is not None and time.monotonic() < self.started + self.sent_s + 0.15))


class LocalLiveSession(LiveSession):
    ENGINE = "local"  # its voice comes with the stack

    def __init__(self, session_id, send_event, send_audio, stack, label: str = "live:local"):
        super().__init__(session_id, send_event, send_audio)
        self.stack, self.label = stack, label
        self.conv = Conversation(session_id)
        self.reply: Reply | None = None
        self.unanswered = ""  # words of a turn we answered too early; joined to the next one
        self.arrived = asyncio.Event()
        self.echo = EchoGuard()
        self.heard_until = 0.0  # when the sound sent so far will have been played

    def feed(self, pcm16: bytes) -> None:
        self.mic += pcm16
        self.arrived.set()

    async def run(self) -> None:
        self.loop = asyncio.get_running_loop()
        self.inbox: asyncio.Queue = asyncio.Queue()
        try:
            await asyncio.to_thread(self._load)
            await self.send_event({"type": "ready", "greeting": LIVE_GREETING, "voice": self.stack.tts.name})
            store.add_turn(self.session_id, "assistant", LIVE_GREETING, detect_lang(LIVE_GREETING), self.label)
            self.conv.history.append({"role": "assistant", "content": LIVE_GREETING})
            self.mic.clear()
            self._read_ahead()
            self._greet()
            jobs = [asyncio.create_task(c) for c in (self._listen(), self._deliver(), self._watch_idle(), self.stop.wait())]
            try:
                done, _ = await asyncio.wait(jobs, return_when=asyncio.FIRST_COMPLETED)
                for j in done:
                    j.result()
            finally:
                for j in jobs:
                    j.cancel()
        except Exception as e:
            await self.send_event({"type": "error", "text": f"{type(e).__name__}: {e}"})
        finally:
            self._finish_reply()
            await self.send_event({"type": "ended", "reason": self.reason})

    def _load(self) -> None:
        for engine in (self.stack.asr, self.stack.llm, self.stack.tts):
            if hasattr(engine, "load"):
                engine.load()
        with _LOAD_LOCK:  # importing transformers from two threads at once can fail
            self.voice = VoiceDetector()
            end_of_turn(np.zeros(RATE, np.float32))  # first call loads the model

    # ---- listening
    async def _listen(self) -> None:
        before: deque = deque(maxlen=20)  # ~0.6 s kept so the first syllable is not lost
        turn: list[np.ndarray] = []
        talking, hot, quiet, back, clean = False, 0, 0.0, 0, 0
        while True:
            await self.arrived.wait()
            self.arrived.clear()
            while len(self.mic) >= BLOCK * 2:
                block = np.frombuffer(bytes(self.mic[: BLOCK * 2]), "<i2").astype(np.float32) / 32768
                del self.mic[: BLOCK * 2]
                p = self.voice(block)
                if not talking:
                    before.append(block)
                    hot = hot + 1 if p > 0.5 else max(0, hot - 1)
                    playing = self.reply is not None and self.reply.playing()
                    busy = playing or time.monotonic() < self.heard_until + 0.5  # its echo is still fading
                    if hot < (CUT_IN_BLOCKS if busy else START_BLOCKS):
                        if self.reply and self.reply.released and not playing:
                            self._finish_reply()
                        continue
                    if time.monotonic() < self.heard_until + 1 and await asyncio.to_thread(
                            self.echo.is_echo, np.concatenate(list(before)[-16:]), time.monotonic()):
                        hot, clean = max(0, hot - 2), 0  # look again shortly
                        continue
                    clean += 1
                    if busy and clean < 2:
                        continue
                    clean = 0
                    talking, turn, quiet, back, hot = True, list(before), 0.0, 0, 0
                    before.clear()
                    self._finish_reply()
                    self.last_activity = self.voice_end = time.monotonic()
                    await self.send_event({"type": "interrupt"})
                    continue
                turn.append(block)
                if p > 0.4:
                    back += 1
                    if back >= 2 or self.reply is None:  # still talking: the draft is out of date
                        quiet, self.voice_end = 0.0, time.monotonic()
                        self.last_activity = self.voice_end
                        self._drop_draft()
                    continue
                back, quiet = 0, quiet + BLOCK_S
                if self.reply is None and quiet >= DRAFT_AFTER:
                    audio = np.concatenate(turn)
                    self.reply = Reply()
                    self.reply.hold_s = SURE if await asyncio.to_thread(end_of_turn, audio) > 0.5 else UNSURE
                    self._start(self._think, self.reply, audio)
                if self.reply and quiet >= self.reply.hold_s:
                    talking = False
                    self.voice.reset()
                    await self._release(self.reply)

    def _drop_draft(self) -> None:
        if self.reply and not self.reply.released:
            self.reply.cancel.set()
            self.reply = None

    # ---- thinking and speaking (worker threads post events to the inbox)
    def _start(self, fn, reply: Reply, *args) -> None:
        def work():
            try:
                for item in fn(reply, *args):
                    if reply.cancel.is_set():
                        return
                    self.loop.call_soon_threadsafe(self.inbox.put_nowait, (reply, *item))
            except Exception as e:
                self.loop.call_soon_threadsafe(self.inbox.put_nowait, (reply, "error", f"{type(e).__name__}: {e}"))
            self.loop.call_soon_threadsafe(self.inbox.put_nowait, (reply, "done", None))

        threading.Thread(target=work, daemon=True).start()

    def _think(self, reply: Reply, audio: np.ndarray):
        text = self.stack.asr.transcribe(audio).text.strip()
        yield "heard", text
        if not text or reply.cancel.is_set():
            return
        asked = f"{self.unanswered} {text}".strip()
        conv = Conversation(self.session_id, list(self.conv.history), role_note=self.role_note)
        events = chat_turn(self.stack, conv, text=asked, log=False)
        try:
            for ev in events:
                if ev.type == "token":
                    yield "token", ev.text
                elif ev.type == "sentence":
                    yield "sentence", ev.text
                elif ev.type == "audio":
                    yield "audio", ev.audio
                elif ev.type == "error":
                    yield "error", ev.text
        finally:
            events.close()

    def _greet(self) -> None:
        def speak(reply):
            yield "sentence", LIVE_GREETING
            for chunk in trim_stream(self.stack.tts.stream(LIVE_GREETING, style=SETTINGS.chat_style,
                                                           lang=detect_lang(LIVE_GREETING)), self.stack.tts.sample_rate):
                yield "audio", chunk

        self.reply = Reply(released=True)
        self._start(speak, self.reply)

    async def _deliver(self) -> None:
        while True:
            reply, kind, data = await self.inbox.get()
            if reply.cancel.is_set() or reply is not self.reply:
                continue
            if kind == "heard":
                await self.send_event({"type": "user_partial", "text": data})
            if reply.released:
                await self._emit(reply, kind, data)
            else:
                reply.waiting.append((kind, data))

    async def _release(self, reply: Reply) -> None:
        reply.released = True
        waiting, reply.waiting = reply.waiting, []
        for kind, data in waiting:
            await self._emit(reply, kind, data)

    async def _emit(self, reply: Reply, kind: str, data) -> None:
        if kind == "heard":
            reply.user_text = data
            if data:
                store.add_turn(self.session_id, "user", data, detect_lang(data), self.label)
            await self.send_event({"type": "user_final", "text": data})
        elif kind == "token":
            reply.text += data
            await self.send_event({"type": "bot_partial", "text": reply.text})
        elif kind == "sentence":
            reply.sentences.append((data, reply.sent_s))
        elif kind == "audio":
            if reply.started is None:
                reply.started = time.monotonic()
                if reply.user_text:
                    reply.first_audio_s = round(reply.started - self.voice_end, 3)
            reply.sent_s += len(data) / self.stack.tts.sample_rate
            self.last_activity = reply.started + reply.sent_s
            at = max(self.heard_until, time.monotonic() + 0.15)
            self.echo.played(data, self.stack.tts.sample_rate, at)
            self.heard_until = at + len(data) / self.stack.tts.sample_rate
            await self.send_audio(to_pcm16(data))
        elif kind == "error":
            await self.send_event({"type": "error", "text": data})
        elif kind == "done":
            reply.complete = True
            if reply.text:
                await self.send_event({"type": "bot_final", "text": reply.text.strip(), "first_audio_s": reply.first_audio_s})

    def _finish_reply(self) -> None:
        """The reply has been heard, or the user spoke over it: remember what was actually said."""
        reply, self.reply = self.reply, None
        if reply is None:
            return
        cut = reply.playing() or not reply.released
        reply.cancel.set()
        if cut:
            self.echo.stopped(time.monotonic())
            self.heard_until = min(self.heard_until, time.monotonic())
        if not reply.user_text:
            return
        heard_s = 0.0 if reply.started is None else (time.monotonic() - reply.started if cut else reply.sent_s + 1)
        said = reply.text.strip() if not cut else self._heard_part(reply, heard_s)
        if cut and heard_s < MIN_HEARD_S:
            self.unanswered = f"{self.unanswered} {reply.user_text}".strip()
            return
        self.conv.history += [{"role": "user", "content": f"{self.unanswered} {reply.user_text}".strip()},
                              {"role": "assistant", "content": said}]
        self.unanswered = ""
        store.add_turn(self.session_id, "assistant", said, detect_lang(said), self.label,
                       {"first_audio_s": reply.first_audio_s, "interrupted": cut})
        self._read_ahead()

    @staticmethod
    def _heard_part(reply: Reply, heard_s: float) -> str:
        """About how much of the text was spoken before the user cut in, up to a natural break."""
        if reply.sentences:
            return "".join(s for s, at in reply.sentences if at < heard_s)
        text = reply.text.strip()
        pace = 4 if detect_lang(text) != "en" else 13  # characters per second, while the length is unknown
        total = reply.sent_s if reply.complete else max(reply.sent_s, len(text) / pace)
        done = int(len(text) * min(1.0, heard_s / max(total, 0.1)))
        end = next((i + 1 for i in range(done, len(text)) if text[i] in "，。！？,.!?;；"), len(text))
        return text[:end]

    def _read_ahead(self) -> None:
        """Let the model read the conversation so far now, not after the user's next turn."""
        if hasattr(self.stack.llm, "prime"):
            self.conv.role_note = self.role_note
            messages = self.conv.messages("")[:-1]
            threading.Thread(target=lambda: self.stack.llm.prime(messages), daemon=True).start()
