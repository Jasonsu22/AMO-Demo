"""Aliyun Bailian / DashScope engines (one DASHSCOPE_API_KEY).

ASR : qwen3-asr-flash via OpenAI-compatible chat (base64 WAV; handles zh/en code-switching)
LLM : qwen3.8-flash (chat) / qwen3.7-plus (diary, meditation), thinking disabled
TTS : qwen-audio-3.1-tts-flash (or the older qwen3-tts-flash; the qwen-audio family works with
      natural-language `instruction` for style), via dashscope 2.x HTTP SSE streaming."""
from __future__ import annotations

import base64
import time
from typing import Iterator
from xml.sax.saxutils import escape

import numpy as np

from ..audio import wav_bytes
from ..config import SETTINGS
from .base import ASRResult


def _need_key():
    if not SETTINGS.online.api_key:
        raise RuntimeError("DASHSCOPE_API_KEY is not set (put it in .env)")


def _oai():
    from openai import OpenAI

    _need_key()
    return OpenAI(api_key=SETTINGS.online.api_key, base_url=SETTINGS.online.base_url, timeout=30, max_retries=1)  # 30 s without a word: try again


class AliyunASR:
    def __init__(self, model: str | None = None):
        self.model = model or SETTINGS.online.asr
        self.name = f"aliyun:{self.model}"
        self._c = None

    def transcribe(self, audio16k: np.ndarray) -> ASRResult:
        self._c = self._c or _oai()
        b64 = base64.b64encode(wav_bytes(audio16k, 16000)).decode()
        t = time.perf_counter()
        r = self._c.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": [
                {"type": "input_audio", "input_audio": {"data": f"data:audio/wav;base64,{b64}"}}]}],
            extra_body={"asr_options": {"enable_itn": True}},  # no `language`: mixed zh/en
        )
        return ASRResult((r.choices[0].message.content or "").strip(), time.perf_counter() - t)


class AliyunLLM:
    def __init__(self, chat_model: str | None = None, long_model: str | None = None):
        self.chat_model = chat_model or SETTINGS.online.llm_chat
        self.long_model = long_model or SETTINGS.online.llm_long
        self.name = f"aliyun:{self.chat_model}"
        self._c = None

    def stream(self, messages, max_tokens=300, temperature=0.7, long=False) -> Iterator[str]:
        self._c = self._c or _oai()
        resp = self._c.chat.completions.create(
            model=self.long_model if long else self.chat_model,
            messages=messages, stream=True, max_tokens=max_tokens, temperature=temperature,
            extra_body={"enable_thinking": False},
        )
        for ch in resp:
            if ch.choices and ch.choices[0].delta and ch.choices[0].delta.content:
                yield ch.choices[0].delta.content


class AliyunTTS:
    sample_rate = 24000

    def __init__(self, model: str | None = None, voice: str | None = None):
        self.model = model or SETTINGS.online.tts
        self.voice = voice or SETTINGS.online.tts_voice
        self.name = f"aliyun:{self.model}/{self.voice}"
        self._c = None

    def _client(self):
        if self._c is None:
            import dashscope

            _need_key()
            self._c = dashscope.Client(
                api_key=SETTINGS.online.api_key,
                region="ap-southeast-1" if SETTINGS.online.region == "intl" else "cn-beijing",
            )
        return self._c

    def stream(self, text: str, style: str | None = None, lang: str = "auto") -> Iterator[np.ndarray]:
        if not text.strip():
            return
        kw: dict = {"language_type": {"zh": "Chinese", "en": "English"}.get(lang, "Auto")}
        if self.model.startswith("qwen-audio"):  # instruction-steerable family
            kw.update(format="pcm", sample_rate=self.sample_rate)
            if style:
                kw["extra_input"] = {"instruction": style}
        rest = b""
        for ch in self._client().audio.tts.http.stream(text, model=self.model, voice=self.voice, **kw):
            data = getattr(ch, "audio", None)
            if data:
                data = rest + data
                cut = len(data) - (len(data) % 2)
                rest = data[cut:]
                if cut:
                    yield np.frombuffer(data[:cut], dtype="<i2").astype(np.float32) / 32768.0
            if getattr(ch, "is_final", False):
                break

    def read(self, lines: list[str], pause: float, hint: str, speed: float, lang: str = "auto", limit_s: float = 60) -> np.ndarray:
        """Lines of one paragraph with real pauses. Only the qwen-audio models can do this, and take a
        style: the older qwen3-tts-flash reads everything at talking speed (and stops on 2027-03-01)."""
        ssml = f'<break time="{round(pause * 1000)}ms"/>'.join(escape(x) for x in lines)
        data = b""
        for ch in self._client().audio.tts.http.stream(
                f"<speak>{ssml}</speak>", model=self.model, voice=self.voice, format="pcm", sample_rate=self.sample_rate,
                extra_input={"instruction": hint, "rate": round(speed, 2), "seed": 7, "enable_ssml": True}):
            data += getattr(ch, "audio", None) or b""
            if len(data) > limit_s * self.sample_rate * 2:
                raise RuntimeError("the voice ran away")
        return np.frombuffer(data[: len(data) // 2 * 2], dtype="<i2").astype(np.float32) / 32768.0
