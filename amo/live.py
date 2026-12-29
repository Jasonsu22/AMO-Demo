"""Live talk: hands-free, full-duplex voice with Doubao realtime voice 3.0 (Seeduplex).

Browser mic --(int16 16 kHz)--> LiveSession --(20 ms frames, real-time pace)--> Doubao
Browser speaker <--(int16 24 kHz + events)-- LiveSession <--(JSON events)------ Doubao

The model listens while it speaks and decides itself when to reply. Both transcripts are
logged like any other chat turn, so meditation and the diary can use them.
Observed on the real service (2026-12-20), where it differs from the docs: user transcript
"delta"s carry the whole sentence so far (and revise it), "completed" has `text` rather than
`transcript`, and audio deltas have no question_id (only output_audio.started does).
Protocol: https://docs.volcengine.com/docs/doubao-voice/end-to-end-real-time-voice-full-duplex-version"""
from __future__ import annotations

import asyncio
import base64
import json
import re
import time
import uuid
from typing import Awaitable, Callable

import numpy as np

from . import store
from .audio import detect_lang
from .config import SETTINGS
from .net import open_socket
from .prompts import LIVE_GREETING, LIVE_SYSTEM
from .turns import BLOCK, VoiceDetector
from .voices import pick

FRAME = 640  # 20 ms of 16 kHz int16 mono, the size the service asks for
FRAME_S = 0.02
MAX_BACKLOG = FRAME * 15  # 300 ms: after a hiccup drop old audio instead of lagging behind
OUT_RATE = 24000
LABEL = "live:doubao"


def in_plain_words(error: str) -> str:
    """What a listener can do something about; everything else stays as the service said it."""
    if re.search(r"arrearage|overdue|insufficient.{0,12}balance|欠费", error, re.I):
        return "这家服务的账户欠费了，充值以后才能用。可以先换另一家的声音。"
    return error


def problem() -> str:
    """'' when live talk with Doubao can start, otherwise what is missing (shown to the user)."""
    v = SETTINGS.volc
    if not v.speech_api_key:
        return "还没有配置豆包语音 API Key（.env 里的 VOLC_SPEECH_API_KEY）· speech API key missing"
    if v.speech_api_key == v.ark_api_key:
        return "VOLC_SPEECH_API_KEY 目前是方舟的 Key，需要豆包语音控制台的 Key · that is the Ark key, not a speech key"
    return ""


class LiveSession:
    """One call. `send_event(dict)` and `send_audio(bytes)` deliver to the browser.
    Subclasses change the service by overriding _endpoint, _open, _receive and MIC_EVENT."""

    LABEL = LABEL
    ENGINE = "doubao"
    MIC_EVENT = "input_audio_buffer.append"
    problem = staticmethod(problem)
    role_note = ""  # who the companion is, added to the instructions

    def __init__(self, session_id: str, send_event: Callable[[dict], Awaitable], send_audio: Callable[[bytes], Awaitable],
                 speaker: str | None = None):
        self.session_id, self.send_event, self.send_audio = session_id, send_event, send_audio
        self.speaker = pick(self.ENGINE, speaker).id
        self.mic = bytearray()
        self.stop = asyncio.Event()
        self.reason = "hangup"
        self.last_activity = time.monotonic()
        self.user_text = self.bot_text = ""
        self.question = ""  # id of the reply whose audio is arriving
        self.stale: set[str] = set()  # replies the user talked over: drop their late audio
        self.turn_end: float | None = None
        self.voice_end = 0.0  # when the user last made a sound
        self._voice, self._unheard = None, bytearray()
        self.first_audio_s: float | None = None

    # ---- called by the web socket handler
    def feed(self, pcm16: bytes) -> None:
        self.mic += pcm16
        if len(self.mic) > MAX_BACKLOG:
            del self.mic[: (len(self.mic) - MAX_BACKLOG) // 2 * 2]
        self._unheard += pcm16
        while self._voice and len(self._unheard) >= BLOCK * 2:
            block = np.frombuffer(bytes(self._unheard[: BLOCK * 2]), "<i2").astype(np.float32) / 32768
            del self._unheard[: BLOCK * 2]
            if self._voice(block) > 0.4:
                self._on_voice(time.monotonic())

    def _on_voice(self, now: float) -> None:
        self.voice_end = now

    def hang_up(self, reason: str = "hangup") -> None:
        if not self.stop.is_set():
            self.reason = reason
            self.stop.set()

    # ---- the call
    async def run(self) -> None:
        from websockets.asyncio.client import connect
        from websockets.exceptions import ConnectionClosed, InvalidStatus

        if missing := self.problem():
            await self.send_event({"type": "error", "text": missing})
            return
        url, headers = self._endpoint()
        self._voice = await asyncio.to_thread(VoiceDetector)
        try:
            async with connect(url, additional_headers=headers, sock=await asyncio.to_thread(self._socket, url),
                               open_timeout=15, close_timeout=3, max_size=None) as ws:
                await self._open(ws)
                self.mic.clear()  # whatever was said before the call connected is too old to pace
                receiver = asyncio.create_task(self._receive(ws))
                jobs = [receiver, asyncio.create_task(self._pace_mic(ws)), asyncio.create_task(self._watch_idle()),
                        asyncio.create_task(self.stop.wait())]
                try:
                    done, _ = await asyncio.wait(jobs, return_when=asyncio.FIRST_COMPLETED)
                    for j in jobs[1:]:
                        j.cancel()
                    if not receiver.done():  # polite close: wait for session.closed
                        self.stop.set()
                        await self._bye(ws)
                        await asyncio.wait({receiver}, timeout=3)
                    for j in done:
                        if j.exception():
                            raise j.exception()
                finally:
                    for j in jobs:
                        j.cancel()
        except InvalidStatus as e:
            body = (e.response.body or b"").decode(errors="replace")[:200]
            await self.send_event({"type": "error", "text": f"HTTP {e.response.status_code}: {body}"})
        except ConnectionClosed as e:
            await self.send_event({"type": "error", "text": f"连接已断开 · connection closed ({e.code if hasattr(e, 'code') else e})"})
        except (OSError, TimeoutError, RuntimeError) as e:
            await self.send_event({"type": "error", "text": f"{e or type(e).__name__}"})
        finally:
            self._log_reply()
            await self.send_event({"type": "ended", "reason": self.reason})

    # ---- what is specific to Doubao
    _socket = staticmethod(open_socket)

    def _endpoint(self) -> tuple[str, dict]:
        return SETTINGS.volc.live_url, {"X-Api-Key": SETTINGS.volc.speech_api_key}

    async def _open(self, ws) -> None:
        v = SETTINGS.volc
        await self._send(ws, "session.create", session={
            "model": v.live_model, "instructions": LIVE_SYSTEM + self.role_note,
            "audio": {"input": {"format": {"type": "pcm", "rate": 16000}},
                      "output": {"format": {"type": "pcm_s16le", "rate": OUT_RATE},
                                 "voice": self.speaker, "speed": v.live_speed}}},
            extension={"asr": {}, "tts": {}, "dialog": {}})
        await self._expect(ws, "session.created")
        await self.send_event({"type": "ready", "greeting": LIVE_GREETING, "voice": self.speaker})
        store.add_turn(self.session_id, "assistant", LIVE_GREETING, detect_lang(LIVE_GREETING), self.LABEL)
        await self._send(ws, "speech_text_buffer.commit", text=LIVE_GREETING)

    async def _bye(self, ws) -> None:
        await self._send(ws, "session.close")

    async def _expect(self, ws, kind: str) -> None:
        while True:
            ev = json.loads(await asyncio.wait_for(ws.recv(), 15))
            if ev.get("type") == "error":
                raise RuntimeError(self._error_text(ev))
            if ev.get("type") == kind:
                return

    @staticmethod
    async def _send(ws, kind: str, **fields) -> None:
        await ws.send(json.dumps({"type": kind, "event_id": uuid.uuid4().hex, **fields}, ensure_ascii=False))

    async def _pace_mic(self, ws) -> None:
        """One 20 ms frame every 20 ms against an absolute clock (no drift); silence when the
        browser has nothing, because the service needs a steady stream."""
        loop = asyncio.get_running_loop()
        due = loop.time()
        while True:
            if len(self.mic) >= FRAME:
                frame = bytes(self.mic[:FRAME])
                del self.mic[:FRAME]
            else:
                frame = bytes(FRAME)
            await self._send(ws, self.MIC_EVENT, audio=base64.b64encode(frame).decode())
            due += FRAME_S
            now = loop.time()
            if now - due > 0.2:  # long stall: do not burst to catch up
                due = now
            await asyncio.sleep(max(0.0, due - now))

    async def _watch_idle(self) -> None:
        limit = SETTINGS.volc.live_idle_s
        while (left := self.last_activity + limit - time.monotonic()) > 0:
            await asyncio.sleep(left)
        self.hang_up("idle")  # probably asleep; stop streaming (and paying for) silence

    async def _receive(self, ws) -> None:
        async for raw in ws:
            ev = json.loads(raw)
            kind = ev.get("type", "")
            qid = ev.get("question_id") or ""
            if kind == "response.output_audio.started":
                self.question = qid
            elif kind == "response.output_audio.delta":
                if (qid or self.question) in self.stale:
                    continue
                self.last_activity = time.monotonic()
                if self.turn_end is not None:
                    self.first_audio_s = round(time.monotonic() - self.turn_end, 3)
                    self.turn_end = None
                await self.send_audio(base64.b64decode(ev.get("delta") or ""))
            elif kind == "conversation.item.input_audio_transcription.started":
                self.last_activity = time.monotonic()
                self.user_text = ""
                if self.question:
                    self.stale.add(self.question)
                self._log_reply()
                await self.send_event({"type": "interrupt"})
            elif kind == "conversation.item.input_audio_transcription.delta":
                self.last_activity = time.monotonic()
                self.user_text = ev.get("delta") or self.user_text
                await self.send_event({"type": "user_partial", "text": self.user_text})
            elif kind == "conversation.item.input_audio_transcription.completed":
                text = (ev.get("text") or ev.get("transcript") or self.user_text).strip()
                now = time.monotonic()
                self.user_text, self.first_audio_s = "", None
                self.turn_end = self.voice_end if now - self.voice_end < 5 else now
                if text:
                    store.add_turn(self.session_id, "user", text, detect_lang(text), self.LABEL)
                await self.send_event({"type": "user_final", "text": text})
            elif kind == "response.output_text.delta":
                if qid and qid in self.stale:
                    continue
                self.bot_text += ev.get("delta") or ""
                await self.send_event({"type": "bot_partial", "text": self.bot_text})
            elif kind == "response.output_text.done":
                if not (qid and qid in self.stale):
                    self.bot_text = ev.get("text") or self.bot_text
            elif kind in ("response.output_audio.done", "response.done"):
                if self.bot_text:
                    await self.send_event({"type": "bot_final", "text": self.bot_text, "first_audio_s": self.first_audio_s})
                    self._log_reply()
            elif kind == "error":
                raise RuntimeError(self._error_text(ev))
            elif kind == "session.closed":
                return

    def _log_reply(self) -> None:
        text, self.bot_text = self.bot_text.strip(), ""
        if text and text != LIVE_GREETING:
            store.add_turn(self.session_id, "assistant", text, detect_lang(text), self.LABEL,
                           {"first_audio_s": self.first_audio_s})

    @staticmethod
    def _error_text(ev: dict) -> str:
        err = ev.get("error") if isinstance(ev.get("error"), dict) else ev
        return in_plain_words(f"{err.get('message') or json.dumps(ev, ensure_ascii=False)[:200]} ({err.get('code') or err.get('status_code') or '?'})")
