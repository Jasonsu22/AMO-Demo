"""Volcengine engines: Ark (Doubao LLM, OpenAI-compatible) + 豆包语音 (ASR, Seed-TTS 2.0).

Credentials (.env):
  ARK_API_KEY             Ark console -> API Key (activate the models in 开通管理)
  VOLC_SPEECH_API_KEY     豆包语音 new console API key   (or the old pair below)
  VOLC_SPEECH_APP_ID / VOLC_SPEECH_ACCESS_KEY

ASR : 流式语音识别 2.0 (WebSocket). 录音文件识别极速版 still works via VOLC_ASR_RESOURCE=volc.bigasr.auc_turbo
      on accounts that have it
LLM : doubao-seed-2-1-lite (chat) / doubao-seed-2-1-pro (diary, meditation), thinking disabled
TTS : seed-tts-2.0 HTTP unidirectional streaming; style via `context_texts`, pace via speech_rate.
      Meditations are read a paragraph at a time, with SSML pauses (see VolcTTS.read)."""
from __future__ import annotations

import base64
import codecs
import gzip
import json
import struct
import threading
import time
import uuid
from typing import Iterator
from xml.sax.saxutils import escape

import numpy as np

from ..audio import to_pcm16, wav_bytes
from ..config import SETTINGS
from ..net import http_client, open_socket
from .base import ASRResult

SPEECH = "https://openspeech.bytedance.com/api/v3"
ASR_WS = "wss://openspeech.bytedance.com/api/v3/sauc/bigmodel_nostream"  # one final result per utterance
V = SETTINGS.volc

# Doubao's context_texts instruction works best in Chinese.
STYLE_ZH = {
    "meditation": "用非常轻柔、缓慢、平静的语气说，像睡前冥想引导，句与句之间留出停顿。",
    "chat": "用温柔、关心的语气，语速放松地说，像睡前陪伴的好朋友。",
}


def _speech_headers(resource: str) -> dict:
    h = {"X-Api-Resource-Id": resource, "X-Api-Request-Id": str(uuid.uuid4())}
    if V.speech_api_key:
        h["X-Api-Key"] = V.speech_api_key
    elif V.speech_app_id and V.speech_access_key:
        h.update({"X-Api-App-Key": V.speech_app_id, "X-Api-App-Id": V.speech_app_id,
                  "X-Api-Access-Key": V.speech_access_key})
    else:
        raise RuntimeError("Volcengine speech credentials missing: set VOLC_SPEECH_API_KEY in .env")
    return h


def _frame(kind: int, flags: int, payload: bytes, serialization: int) -> bytes:
    """4-byte header (version/size, type/flags, serialization/gzip, reserved) + size + gzip body."""
    body = gzip.compress(payload)
    return bytes([0x11, kind << 4 | flags, serialization << 4 | 1, 0]) + struct.pack(">I", len(body)) + body


def _parse_frame(b: bytes) -> tuple[dict, bool]:
    kind, flags, gz, p = b[1] >> 4, b[1] & 0xF, b[2] & 0xF, (b[0] & 0xF) * 4
    unzip = lambda x: gzip.decompress(x) if gz and x else x  # noqa: E731
    if kind == 15:
        code, n = struct.unpack(">II", b[p : p + 8])
        raise RuntimeError(f"Volc ASR error {code}: {unzip(b[p + 8 : p + 8 + n]).decode(errors='replace')[:300]}")
    if flags & 1:  # sequence number present
        p += 4
    n = struct.unpack(">I", b[p : p + 4])[0]
    return json.loads(unzip(b[p + 4 : p + 4 + n]) or b"{}"), bool(flags & 2)


class VolcASR:
    def __init__(self, resource: str | None = None):
        self.resource = resource or V.asr_resource
        self.name = f"volc:{self.resource}"

    def transcribe(self, audio16k: np.ndarray) -> ASRResult:
        return self._stream(audio16k) if ".sauc." in self.resource else self._flash(audio16k)

    def _connect(self):
        from websockets.sync.client import connect

        h = _speech_headers(self.resource) | {"X-Api-Connect-Id": str(uuid.uuid4()), "X-Api-Sequence": "-1"}
        return connect(ASR_WS, additional_headers=h, open_timeout=15, close_timeout=1, max_size=None,
                       sock=open_socket(ASR_WS))

    def _stream(self, audio16k: np.ndarray) -> ASRResult:
        from websockets.exceptions import InvalidStatus

        t = time.perf_counter()
        try:
            text = self._recognize(self._connect(), audio16k)
        except InvalidStatus as e:
            detail = (e.response.body or b"").decode(errors="replace")[:300]
            raise RuntimeError(f"Volc ASR HTTP {e.response.status_code}: {detail}") from None
        return ASRResult(text.strip(), time.perf_counter() - t)

    @staticmethod
    def _recognize(ws, audio16k: np.ndarray) -> str:
        pcm = to_pcm16(audio16k)
        step = 6400  # 200 ms of 16 kHz int16
        start = {"user": {"uid": "amo-demo"},
                 "audio": {"format": "pcm", "codec": "raw", "rate": 16000, "bits": 16, "channel": 1},
                 "request": {"model_name": "bigmodel", "enable_itn": True, "enable_punc": True}}
        text, last = "", False
        try:
            ws.send(_frame(1, 0, json.dumps(start).encode(), 1))
            for i in range(0, max(len(pcm), 1), step):
                ws.send(_frame(2, 2 if i + step >= len(pcm) else 0, pcm[i : i + step], 0))
            while not last:
                msg, last = _parse_frame(ws.recv(timeout=30))
                text = (msg.get("result") or {}).get("text") or text
            return text
        finally:  # the closing handshake is another round trip; do not make the user wait for it
            threading.Thread(target=ws.close, daemon=True).start()

    def _flash(self, audio16k: np.ndarray) -> ASRResult:
        body = {"user": {"uid": "amo-demo"},
                "audio": {"data": base64.b64encode(wav_bytes(audio16k, 16000)).decode()},
                "request": {"model_name": "bigmodel", "enable_itn": True, "enable_punc": True}}
        h = _speech_headers(self.resource) | {"X-Api-Sequence": "-1"}
        t = time.perf_counter()
        r = http_client().post(f"{SPEECH}/auc/bigmodel/recognize/flash", headers=h, json=body, timeout=30)
        code = r.headers.get("X-Api-Status-Code", "")
        if code == "20000003":  # silence
            return ASRResult("", time.perf_counter() - t)
        if code != "20000000":
            raise RuntimeError(f"Volc ASR {code}: {r.headers.get('X-Api-Message')} {r.text[:200]}")
        return ASRResult(r.json().get("result", {}).get("text", "").strip(), time.perf_counter() - t)


class VolcLLM:
    def __init__(self, chat_model: str | None = None, long_model: str | None = None):
        self.chat_model = chat_model or V.llm_chat
        self.long_model = long_model or V.llm_long
        self.name = f"volc:{self.chat_model}"
        self._c = None

    def stream(self, messages, max_tokens=300, temperature=0.7, long=False) -> Iterator[str]:
        if self._c is None:
            from openai import OpenAI

            if not V.ark_api_key:
                raise RuntimeError("ARK_API_KEY is not set (put it in .env)")
            self._c = OpenAI(api_key=V.ark_api_key, base_url=V.ark_base_url, http_client=http_client(), timeout=30, max_retries=1)
        resp = self._c.chat.completions.create(
            model=self.long_model if long else self.chat_model, messages=messages, stream=True,
            max_tokens=max_tokens, temperature=temperature, extra_body={"thinking": {"type": "disabled"}})
        for ch in resp:
            if ch.choices and ch.choices[0].delta and ch.choices[0].delta.content:
                yield ch.choices[0].delta.content


class VolcTTS:
    sample_rate = 24000

    def __init__(self, voice: str | None = None, resource: str | None = None):
        self.voice = voice or V.tts_voice
        self.resource = resource or V.tts_resource
        self.name = f"volc:{self.resource}/{self.voice}"

    def stream(self, text: str, style: str | None = None, lang: str = "auto") -> Iterator[np.ndarray]:
        if not text.strip():
            return
        kind = "meditation" if style and style == SETTINGS.meditation_style else "chat"
        yield from self._request({"text": text}, STYLE_ZH[kind], -25 if kind == "meditation" else -10)

    def read(self, lines: list[str], pause: float, hint: str, speed: float, lang: str = "auto", limit_s: float = 60) -> np.ndarray:
        """Lines of one paragraph in one breath: the tone stays the same and the pauses are real.
        One request takes at most 150 characters, tags included."""
        batches: list[str] = []
        for line in lines:
            joined = f'{batches[-1]}<break time="{round(pause * 1000)}ms"/>{escape(line)}' if batches else ""
            if joined and len(joined) <= 130:
                batches[-1] = joined
            else:
                batches.append(escape(line))
        parts = []
        for ssml in batches:
            if parts:
                parts.append(np.zeros(int(pause * self.sample_rate), np.float32))
            for chunk in self._request({"ssml": f"<speak>{ssml}</speak>"}, hint, round((speed - 1) * 100)):
                parts.append(chunk)
                if sum(map(len, parts)) > limit_s * self.sample_rate:  # now and then a request never stops and hisses
                    raise RuntimeError("the voice ran away")
        return np.concatenate(parts) if parts else np.zeros(0, np.float32)

    def _request(self, words: dict, hint: str, rate: int) -> Iterator[np.ndarray]:
        body = {"user": {"uid": "amo-demo"}, "req_params": {
            **words, "speaker": self.voice,
            "audio_params": {"format": "pcm", "sample_rate": self.sample_rate, "speech_rate": rate},
            "additions": json.dumps({"context_texts": [hint]}, ensure_ascii=False)}}
        with http_client().stream("POST", f"{SPEECH}/tts/unidirectional", json=body,
                                  headers=_speech_headers(self.resource)) as r:
            if r.status_code != 200:
                raise RuntimeError(f"Volc TTS HTTP {r.status_code}: {r.read().decode(errors='replace')[:300]}")
            yield from self._decode(r.iter_raw() if "content-encoding" not in r.headers else r.iter_bytes())

    @staticmethod
    def _decode(chunks: Iterator[bytes]) -> Iterator[np.ndarray]:
        dec, buf, rest, done = json.JSONDecoder(), "", b"", False
        text = codecs.getincrementaldecoder("utf-8")(errors="ignore")
        for raw in chunks:  # read to the end even after the final message, so the connection is reusable
            if done:
                continue
            buf += text.decode(raw)
            while True:  # responses are concatenated JSON objects (newline or not)
                buf = buf.lstrip()
                if not buf:
                    break
                try:
                    obj, end = dec.raw_decode(buf)
                except json.JSONDecodeError:
                    break
                buf = buf[end:]
                code = obj.get("code", 0)
                if code == 20000000:
                    done = True
                    break
                if code not in (0, None):
                    raise RuntimeError(f"Volc TTS error {obj}")
                if obj.get("data"):
                    data = rest + base64.b64decode(obj["data"])
                    cut = len(data) - len(data) % 2
                    rest = data[cut:]
                    if cut:
                        yield np.frombuffer(data[:cut], dtype="<i2").astype(np.float32) / 32768.0
