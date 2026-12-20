"""Turn taking of local live talk: real voice detection on recordings, fake engines (no GPU).
Run: .venv/bin/python tests/test_live_local.py"""
import asyncio, os, sys, tempfile, time
from pathlib import Path

tmp = tempfile.TemporaryDirectory()
os.environ["AMO_DB"] = f"{tmp.name}/t.db"
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np
from amo import store
from amo.audio import read_wav, to_pcm16
from amo.live_local import LocalLiveSession
from amo.providers.base import ASRResult
from amo.registry import Stack


class ASR:
    name = "fake"
    def transcribe(self, a): time.sleep(.15); return ASRResult(f"heard {len(a) / 16000:.1f} s", .15)

class LLM:
    name, asked = "fake", []
    def stream(self, messages, **kw):
        LLM.asked.append(messages[-1]["content"].split("\n")[0]); time.sleep(.2)
        for s in ("First sentence here. ", "Second sentence here."):
            for w in s.split(" "): yield w + " "; time.sleep(.01)

class TalkingTTS:  # a real voice, for the self-hearing test
    name, sample_rate, n = "fake", 24000, 0
    def stream(self, text, style=None, lang="auto"):
        TalkingTTS.n += 1; x = speech(("en3", "zh3", "en5", "mix3")[TalkingTTS.n % 4])
        x = np.interp(np.arange(int(len(x) * 1.5)) / 1.5, np.arange(len(x)), x).astype(np.float32)
        for i in range(0, len(x), 9600): time.sleep(.12); yield x[i:i + 9600]

class OneTakeTTS:  # speaks while the text is written, like the local voice
    name, sample_rate = "fake", 24000
    def say(self, feed, style=None, lang="auto"):
        n = 0
        while not feed.closed or n < 10:
            if len(feed.text) < 5: feed.wait(len(feed.text)); continue
            time.sleep(.06); n += 1; yield np.full(9600, .2, np.float32)
    def stream(self, text, style=None, lang="auto"): yield np.full(24000, .2, np.float32)

class TTS:
    name, sample_rate = "fake", 24000
    def stream(self, text, style=None, lang="auto"):
        for _ in range(8): time.sleep(.06); yield np.full(6000, .2, np.float32)  # 2 s per sentence


def speech(name, a=0.0, b=1.0):
    x = read_wav(ROOT / f"tests/audio/{name}.wav")[0]; h = np.flatnonzero(np.abs(x) > .02); x = x[h[0]:h[-1]]
    return x[int(len(x) * a):int(len(x) * b)]


def echo_at(played, t):
    """What the speaker puts into the microphone during the 20 ms from t: direct sound plus room."""
    f = np.zeros(320, np.float32); at = t + np.arange(320) / 16000
    for late, gain in ((.08, 1), (.093, .4), (.111, -.3), (.142, .2)):
        for s0, x in played[-40:]:
            k = (at - late - s0) * 24000
            if k[-1] >= 0 and k[0] < len(x): f += gain * np.interp(k, np.arange(len(x)), x, 0, 0).astype(np.float32)
    return f


async def call(script, tts=TTS, echo=0.0):
    log, t0 = [], time.monotonic(); mic = asyncio.Queue(); sid = store.new_session()
    played, until = [], [0.0]
    async def ev(e):
        t = time.monotonic(); log.append((t, e["type"], e))
        if e["type"] == "interrupt":  # the page silences its speaker at once
            played[:] = [(s0, x[:max(0, int((t - s0) * 24000))]) for s0, x in played if s0 < t]; until[0] = 0.0
    async def au(b):
        t = time.monotonic(); log.append((t, "audio", len(b) / 48000)); s0 = max(until[0], t + .15)
        played.append((s0, np.frombuffer(b, "<i2").astype(np.float32) / 32768)); until[0] = s0 + len(b) / 48000
    s = LocalLiveSession(sid, ev, au, Stack("fake", ASR(), LLM(), tts()))
    async def microphone():  # real-time, never stops
        due = time.monotonic()
        while True:
            f = mic.get_nowait() if not mic.empty() else bytes(640)
            if echo:
                f = to_pcm16(np.frombuffer(f, "<i2") / 32768 + echo * echo_at(played, due) + np.random.default_rng(int(due * 50)).normal(0, .0005, 320))
            s.feed(f); due += .02; await asyncio.sleep(max(0, due - time.monotonic()))
    async def say(*parts):
        pcm = to_pcm16(np.concatenate([p if isinstance(p, np.ndarray) else np.zeros(int(p * 16000), np.float32) for p in parts]))
        for i in range(0, len(pcm), 640): mic.put_nowait(pcm[i:i + 640].ljust(640, b"\0"))
        while not mic.empty(): await asyncio.sleep(.005)
        return time.monotonic()
    async def wait(kind, n, limit=8):
        t = time.monotonic()
        while sum(k == kind for _, k, _ in log) < n:
            assert time.monotonic() - t < limit, f"no {kind} #{n}: {[k for _, k, _ in log if k != 'audio']}"
            await asyncio.sleep(.005)
        return [t for t, k, _ in log if k == kind][n - 1]
    async def drive():
        await wait("ready", 1); m = asyncio.create_task(microphone())
        try: await asyncio.sleep(2.6); await script(say, wait, log)
        finally: m.cancel(); s.hang_up()
    d = asyncio.create_task(drive()); await asyncio.wait_for(s.run(), 120); await d
    assert not [e for _, k, e in log if k == "error"], log
    return log, [(t["role"], t["text"]) for t in store.session_turns(sid)][1:]

audio_after = lambda log, t: next((x - t for x, k, _ in log if k == "audio" and x > t), None)


async def main():
    async def plain(say, wait, log):
        for i, n in enumerate(("zh1", "en1", "mix2"), 1):
            end = await say(speech(n)); await wait("bot_final", i); print(f"  {n}: first sound {audio_after(log, end):.2f}s after speech"); assert .65 < audio_after(log, end) < 1.35
            await asyncio.sleep(3.2)
    log, rows = await call(plain); assert [r for r, _ in rows] == ["user", "assistant"] * 3, rows
    print("plain turns ok")

    async def pause(say, wait, log):
        await say(speech("en2", 0, .5), .6, speech("en2", .5, 1)); await wait("bot_final", 1); await asyncio.sleep(.3)
    log, rows = await call(pause); n = [k for _, k, _ in log].count("interrupt")
    print("0.6 s pause mid-sentence -> turns:", n, rows[0]); assert n == 1 and len(rows) == 2

    async def cut(say, wait, log):
        await say(speech("zh2")); await wait("bot_partial", 1); await asyncio.sleep(1.6); k = sum(x == "interrupt" for _, x, _ in log); t = time.monotonic()
        asyncio.create_task(say(speech("en1"))); d = await wait("interrupt", k + 1) - t; print(f"  cut in: told to stop after {d:.2f}s"); assert d < .5
        stop = time.monotonic(); await wait("user_final", 2); assert not [1 for x, kk, _ in log if kk == "audio" and stop + .05 < x < stop + 1.5], "old reply kept talking"; await wait("bot_final", 2); await asyncio.sleep(.2)
    log, rows = await call(cut); print("interrupted reply keeps only what was heard:", rows[1]); assert rows[1] == ("assistant", "First sentence here.")

    log, rows = await call(cut, OneTakeTTS); print("same with a one-take voice:", rows[1]); assert rows[1] == ("assistant", "First sentence here.")
    log, rows = await call(plain, OneTakeTTS); assert [r for r, _ in rows] == ["user", "assistant"] * 3 and rows[1][1].split() == "First sentence here. Second sentence here.".split(), rows
    LLM.asked.clear()
    async def early(say, wait, log):  # the pillow starts, but the user was only thinking
        await say(speech("zh1", 0, .5)); await wait("bot_partial", 1); await say(speech("zh1", .5, 1)); await wait("user_final", 2); await wait("bot_final", 1); await asyncio.sleep(.2)
    log, rows = await call(early); print("answered too early -> second question includes the first part:", LLM.asked[-1]); assert LLM.asked[-1].count("heard") == 2

    async def noise(say, wait, log):
        rng = np.random.default_rng(1)
        await say(rng.normal(0, .02, 32000).astype(np.float32), .5, np.r_[rng.normal(0, .3, 800)].astype(np.float32), 1.5)
    log, rows = await call(noise); print("noise and a click -> turns:", len(rows)); assert not rows

    async def echoing(say, wait, log):
        cnt = lambda k: sum(x == k for _, x, _ in log)
        for n in ("zh1", "en1", "mix2"):
            f = cnt("bot_final"); await say(speech(n)); await wait("bot_final", f + 1, 20); await asyncio.sleep(9)
        k = cnt("interrupt"); await say(speech("zh2")); p = cnt("bot_partial"); await wait("bot_partial", p + 1); await asyncio.sleep(2.2)
        t = time.monotonic(); asyncio.create_task(say(speech("en2"))); d = await wait("interrupt", k + 2, 6) - t; log.append((t, "cut_in", d)); await asyncio.sleep(1)
    extra = 0  # without any echo cancellation it may, rarely, take its own voice for the user's
    for level, (log, rows) in zip((.03, .1, .25), await asyncio.gather(*(call(echoing, TalkingTTS, e) for e in (.03, .1, .25)))):
        n = sum(k == "interrupt" for _, k, _ in log); d = [x for _, k, x in log if k == "cut_in"][0]
        print(f"  speaker leaking into the mic at {level:.0%}, no echo cancellation: {n} turns heard (5 spoken), cut-in over it {d:.2f}s"); assert n >= 5 and d < 1; extra += n - 5
    assert extra <= 1, f"it interrupted itself {extra} times"
    print("ALL OK")

asyncio.run(main())
