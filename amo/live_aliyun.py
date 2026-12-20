"""Live talk with Aliyun Qwen-Audio-Live (qwen-audio-4.0-realtime-preview, full duplex).

How it differs from Doubao (observed on the real service, 2026-12-20):
- the reply is one continuous real-time stream, silence included; when the user cuts in the
  model itself goes quiet, so nothing has to be cancelled
- it murmurs along ("嗯，辛苦了") while the user is still talking
- the user's words arrive in one piece, after the reply has started
- nothing marks the start of speech or the end of a reply; parts of one reply share `start_ms`
Docs: https://help.aliyun.com/zh/model-studio/qwen-audio-live"""
from __future__ import annotations

import asyncio
import base64
import json
import time
from dataclasses import dataclass

import numpy as np

from . import store
from .audio import detect_lang
from .config import SETTINGS
from .live import LiveSession
from .prompts import LIVE_OPENING, LIVE_SYSTEM_QWEN

LOUD = 150  # int16 peak; the stream's silence is (almost) digital zero
MURMUR_MS = 1000  # speech starting this long before the user finished is not an answer
REPLY_OVER_S = 1.5  # no more words for this long: the reply is complete
USER_TEXT_S = 5.0  # longest wait for the text of something the user said


@dataclass
class Segment:
    start_ms: float
    text: str = ""
    delay_s: float | None = None  # from the end of the user's speech to its first sound


class AliyunLiveSession(LiveSession):
    LABEL = "live:aliyun"
    ENGINE = "aliyun"
    MIC_EVENT = "session.input_audio.append"

    def __init__(self, *args):
        super().__init__(*args)
        self.segments: list[Segment] = []  # spoken, but not yet known to be complete answers
        self.last_words = 0.0
        self.quiet_pieces, self.held = 9, b""
        self.voiced = 0
        self.onsets: list[float] = []  # when sound began, since the user's last speech
        self.text_due = 0.0  # the user spoke; their words should arrive before this time

    @staticmethod
    def problem() -> str:
        return "" if SETTINGS.online.api_key else "还没有配置 DASHSCOPE_API_KEY · Aliyun API key missing"

    _socket = staticmethod(lambda url: None)  # the Volcengine route setting does not apply

    def _endpoint(self) -> tuple[str, dict]:
        o = SETTINGS.online
        return f"{o.live_url}?model=qwen-audio-3.1-live", {"Authorization": f"Bearer {o.api_key}"}

    async def _open(self, ws) -> None:
        o = SETTINGS.online
        await self._send(ws, "session.update", session={
            "model": o.live_model, "modalities": ["text", "audio"], "voice": self.speaker,
            "instructions": LIVE_SYSTEM_QWEN + self.role_note, "turn_detection": {"type": "duplex"}, "delegation": {"type": "client"}})
        await self._expect(ws, "session.updated")
        await self.send_event({"type": "ready", "greeting": "", "voice": self.speaker})
        await self._send(ws, "session.item.create", item={
            "role": "user", "type": "message", "content": [{"type": "input_text", "text": LIVE_OPENING}]})

    def _on_voice(self, now: float) -> None:
        """Our own detection, because the service does not announce that the user speaks."""
        if now - self.voice_end > 0.7:
            self.voiced = 0
            self._note_delay()  # what comes next answers the new speech
            self.onsets.clear()
        self.voiced += 1
        if self.voiced >= 4:  # ~0.13 s of voice
            self.last_activity, self.text_due = now, now + USER_TEXT_S
            if self.voiced == 4:
                asyncio.get_running_loop().create_task(self.send_event({"type": "user_start"}))
        super()._on_voice(now)

    def _note_delay(self) -> None:
        """Normally the first sound after the user stopped. If it was already speaking by then and
        went on for a while, it began to answer during the last words: no delay at all."""
        end = self.voice_end
        onset = next((t for t in self.onsets if t >= end), None)
        if (onset is None or onset > end + 2.5) and any(end - MURMUR_MS / 1000 < t < end for t in self.onsets):
            onset = end
        if self.segments and self.segments[-1].delay_s is None and self.voice_end and onset and onset < self.voice_end + 12:
            self.segments[-1].delay_s = round(max(0.0, onset - self.voice_end), 3)

    async def _receive(self, ws) -> None:
        ticker = asyncio.create_task(self._close_replies())
        try:
            async for raw in ws:
                ev = json.loads(raw)
                kind = ev.get("type", "")
                if kind == "session.output_audio.delta":
                    await self._play(base64.b64decode(ev.get("delta") or ""))
                elif kind == "session.output_transcript.delta":
                    at = ev.get("start_ms") or 0
                    if not self.segments or self.segments[-1].start_ms != at:
                        self.segments.append(Segment(at))
                    part = self.segments[-1]
                    part.text += ev.get("delta") or ""
                    self.last_words = self.last_activity = time.monotonic()
                    await self.send_event({"type": "bot_partial", "id": at, "text": part.text.strip()})
                elif kind == "session.input_transcript.delta":
                    await self._user_said((ev.get("delta") or "").strip(), ev.get("start_ms") or 0, ev.get("end_ms") or 0)
                elif kind == "error":
                    raise RuntimeError(self._error_text(ev))
                elif kind == "session.closed":
                    return
        finally:
            ticker.cancel()
            await self._finish(self.segments)

    async def _play(self, pcm: bytes) -> None:
        """Forward only sound (plus a little before and after). Playing the silence as well would
        turn every network hiccup into extra delay for the rest of the call."""
        if not pcm or int(np.abs(np.frombuffer(pcm, "<i2").astype(np.int32)).max()) <= LOUD:
            self.quiet_pieces += 1
            if self.quiet_pieces <= 2:
                await self.send_audio(pcm)
            else:
                self.held = pcm[-4800:]  # 0.1 s, so a soft beginning is not clipped
            return
        now = time.monotonic()
        if self.quiet_pieces > 2:
            pcm, self.held = self.held + pcm, b""
            self.onsets.append(now)
        self.quiet_pieces, self.last_activity = 0, now
        await self.send_audio(pcm)

    async def _user_said(self, text: str, start_ms: float, end_ms: float) -> None:
        self.text_due = 0.0
        if not text:
            return
        before = [s for s in self.segments if s.start_ms < start_ms]  # the answer they reacted to or cut off
        murmurs = [s for s in self.segments if start_ms <= s.start_ms < end_ms - MURMUR_MS]
        await self._finish(before)
        for s in murmurs:
            self.segments.remove(s)
            await self.send_event({"type": "bot_aside", "id": s.start_ms})
        store.add_turn(self.session_id, "user", text, detect_lang(text), self.LABEL)
        await self.send_event({"type": "user_final", "text": text})

    async def _close_replies(self) -> None:
        while True:
            await asyncio.sleep(0.2)
            now = time.monotonic()
            if now - self.last_words > REPLY_OVER_S and now > self.text_due:
                self._note_delay()
                await self._finish(self.segments)

    async def _finish(self, segments: list[Segment]) -> None:
        for s in list(segments):
            self.segments.remove(s)
            if text := s.text.strip():
                store.add_turn(self.session_id, "assistant", text, detect_lang(text), self.LABEL,
                               {"first_audio_s": s.delay_s})
                await self.send_event({"type": "bot_final", "id": s.start_ms, "text": text, "first_audio_s": s.delay_s})
