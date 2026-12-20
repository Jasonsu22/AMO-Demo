"""Let every voice say the same line, check the words, and save it as the preview clip.

    .venv/bin/python scripts/make_voice_previews.py [doubao|aliyun|local ...]
Online voices cost a few cents in total; existing clips are replaced."""
from __future__ import annotations

import asyncio
import base64
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from amo.audio import compress_silence, resample, write_wav  # noqa: E402
from amo.config import SETTINGS  # noqa: E402
from amo.voices import PREVIEWS, VOICES  # noqa: E402

LINE = "晚安，今天辛苦了。Good night, I'm right here with you."


def doubao(voice: str) -> np.ndarray:
    from amo.providers.base import synth
    from amo.providers.volc import VolcTTS

    return synth(VolcTTS(voice=voice), LINE, style=SETTINGS.chat_style)


def local(voice: str) -> np.ndarray:
    from amo.providers.local import LocalTTS, TextFeed

    local.tts = getattr(local, "tts", None) or LocalTTS().load()
    local.tts.voice = voice
    feed = TextFeed()
    feed.put(LINE)
    feed.close()
    return np.concatenate(list(local.tts.say(feed, style=SETTINGS.chat_style)))


def aliyun(voice: str) -> np.ndarray:
    """The live voices exist only in live calls, so ask for the line in one."""
    from amo.live_aliyun import AliyunLiveSession
    from websockets.asyncio.client import connect

    async def call() -> np.ndarray:
        s = AliyunLiveSession("", None, None)
        url, headers = s._endpoint()
        async with connect(url, additional_headers=headers, max_size=None, open_timeout=20, close_timeout=2) as ws:
            await s._send(ws, "session.update", session={
                "model": SETTINGS.online.live_model, "modalities": ["text", "audio"], "voice": voice,
                "instructions": "你是朗读者。用温柔、轻声、缓慢的语气，一字不差地读出用户给的句子，不要多说任何话。",
                "turn_detection": {"type": "duplex"}, "delegation": {"type": "client"}})
            await s._expect(ws, "session.updated")
            await s._send(ws, "session.item.create", item={"role": "user", "type": "message",
                          "content": [{"type": "input_text", "text": f"请读出：{LINE}"}]})
            sound, quiet = [], 0
            loop = asyncio.get_running_loop()
            due = stop = loop.time()
            while loop.time() < stop + 20 and not (sound and quiet > 12):
                await s._send(ws, "session.input_audio.append", audio=base64.b64encode(bytes(640)).decode())
                due += 0.02
                while (left := due - loop.time()) > 0:
                    try:
                        ev = json.loads(await asyncio.wait_for(ws.recv(), left))
                    except TimeoutError:
                        break
                    if ev["type"] == "error":
                        raise RuntimeError(ev["error"])
                    if ev["type"] == "session.output_audio.delta":
                        x = np.frombuffer(base64.b64decode(ev["delta"]), "<i2").astype(np.float32) / 32768
                        loud = len(x) and np.abs(x).max() > 0.005
                        quiet = 0 if loud else quiet + 1
                        if loud or sound:
                            sound.append(x)
            await s._send(ws, "session.close")
            return np.concatenate(sound)

    return asyncio.run(call())


def pitch(x: np.ndarray, sr: int = 24000) -> float:
    found = []
    for i in range(0, len(x) - 1200, 480):
        w = x[i : i + 1200] * np.hanning(1200)
        if np.sqrt((w * w).mean()) < 0.01:
            continue
        a = np.fft.irfft(np.abs(np.fft.rfft(w, 4096)) ** 2)[:1200]
        k = sr // 450 + int(np.argmax(a[sr // 450 : sr // 70]))
        if a[k] > 0.45 * a[0]:
            found.append(sr / k)
    return float(np.median(found)) if found else 0.0


def main() -> None:
    from amo.providers.local import LocalASR

    PREVIEWS.mkdir(parents=True, exist_ok=True)
    asr = LocalASR().load()
    for engine in sys.argv[1:] or list(VOICES):
        for v in VOICES[engine]:
            try:
                for _ in range(4):  # generated speech varies; keep the first take with every word right
                    x = compress_silence({"doubao": doubao, "local": local, "aliyun": aliyun}[engine](v.id), 24000, 0.7, 0.5)
                    half = len(x) // 2
                    heard = [asr.transcribe(resample(p, 24000, 16000)).text for p in (x[: half + 12000], x)]
                    if "晚安" in heard[0] and "辛苦" in heard[0] and "right here with you" in heard[1].lower():
                        break
                else:
                    raise RuntimeError(f"words wrong in 4 takes: {heard}")
                x = x * min(4.0, 0.08 / (np.sqrt((x[np.abs(x) > 0.01] ** 2).mean()) + 1e-6))  # similar loudness
                x = np.clip(x, -0.98, 0.98)
                with tempfile.TemporaryDirectory() as d:
                    write_wav(f"{d}/a.wav", x, 24000)
                    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f"{d}/a.wav", "-c:a", "aac", "-b:a", "64k",
                                    str(PREVIEWS / f"{engine}_{v.id}.m4a")], check=True)
                print(f"{engine:7s}{v.id:40s}{len(x) / 24000:4.1f}s {pitch(x):4.0f} Hz | {' … '.join(heard)}", flush=True)
            except Exception as e:
                print(f"{engine:7s}{v.id:40s}FAILED {type(e).__name__}: {str(e)[:160]}", flush=True)


if __name__ == "__main__":
    main()
