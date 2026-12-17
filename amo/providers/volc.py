"""Volcengine engines: Ark (Doubao LLM, OpenAI-compatible) + 豆包语音 (ASR, Seed-TTS 2.0).

Credentials (.env):
  ARK_API_KEY             Ark console -> API Key (activate the models in 开通管理)
  VOLC_SPEECH_API_KEY     豆包语音 new console API key   (or the old pair below)
  VOLC_SPEECH_APP_ID / VOLC_SPEECH_ACCESS_KEY

ASR : 录音文件识别极速版 (flash) — one POST per utterance, same shape as the other stacks
LLM : doubao-seed-2-1-lite (chat) / doubao-seed-2-1-pro (diary, meditation), thinking disabled
TTS : seed-tts-2.0 HTTP unidirectional streaming; style via `context_texts`, pace via speech_rate.
      No SSML for 2.0 voices — pauses come from our own silence scheduler."""
from __future__ import annotations

import base64
import json
import time
import uuid
from typing import Iterator

import numpy as np

from ..audio import wav_bytes
from ..config import SETTINGS
from .base import ASRResult

SPEECH = "https://openspeech.bytedance.com/api/v3"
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


class VolcASR:
    def __init__(self, resource: str | None = None):
        self.resource = resource or V.asr_resource
        self.name = f"volc:{self.resource}"
        import requests

        self._s = requests.Session()

    def transcribe(self, audio16k: np.ndarray) -> ASRResult:
        body = {"user": {"uid": "amo-demo"},
                "audio": {"data": base64.b64encode(wav_bytes(audio16k, 16000)).decode()},
                "request": {"model_name": "bigmodel", "enable_itn": True, "enable_punc": True}}
        h = _speech_headers(self.resource) | {"X-Api-Sequence": "-1"}
        t = time.perf_counter()
        r = self._s.post(f"{SPEECH}/auc/bigmodel/recognize/flash", headers=h, json=body, timeout=30)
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
            self._c = OpenAI(api_key=V.ark_api_key, base_url=V.ark_base_url)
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
        import requests

        self._s = requests.Session()

    def stream(self, text: str, style: str | None = None, lang: str = "auto") -> Iterator[np.ndarray]:
        if not text.strip():
            return
        kind = "meditation" if style and style == SETTINGS.meditation_style else "chat"
        body = {"user": {"uid": "amo-demo"}, "req_params": {
            "text": text, "speaker": self.voice,
            "audio_params": {"format": "pcm", "sample_rate": self.sample_rate,
                             "speech_rate": -25 if kind == "meditation" else -10},
            "additions": json.dumps({"context_texts": [STYLE_ZH[kind]]}, ensure_ascii=False)}}
        r = self._s.post(f"{SPEECH}/tts/unidirectional", headers=_speech_headers(self.resource),
                         json=body, stream=True, timeout=60)
        if r.status_code != 200:
            raise RuntimeError(f"Volc TTS HTTP {r.status_code}: {r.text[:300]}")
        dec, buf, rest = json.JSONDecoder(), "", b""
        for raw in r.iter_content(chunk_size=None):
            buf += raw.decode("utf-8", errors="ignore")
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
                    return
                if code not in (0, None):
                    raise RuntimeError(f"Volc TTS error {obj}")
                if obj.get("data"):
                    data = rest + base64.b64decode(obj["data"])
                    cut = len(data) - len(data) % 2
                    rest = data[cut:]
                    if cut:
                        yield np.frombuffer(data[:cut], dtype="<i2").astype(np.float32) / 32768.0
