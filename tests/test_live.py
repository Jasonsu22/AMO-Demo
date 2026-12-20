"""Live talk against the fake service. Run: .venv/bin/python tests/test_live.py"""
import asyncio, os, sys, tempfile, time
from pathlib import Path

tmp = tempfile.TemporaryDirectory()
os.environ.update(AMO_DB=f"{tmp.name}/t.db", VOLC_SPEECH_API_KEY="fake-speech-key", VOLC_LIVE_URL="ws://127.0.0.1:8798", VOLC_LIVE_IDLE_S="180")
sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent)]
import numpy as np
import fake_doubao
from amo import live, store
from amo.config import SETTINGS

VOICE = (4000 * np.sin(np.arange(320) / 5)).astype("<i2").tobytes()


async def call(script, idle=180.0, key="fake-speech-key"):
    SETTINGS.volc.live_idle_s, SETTINGS.volc.speech_api_key = idle, key
    sid, log, t0 = store.new_session(), [], time.monotonic()
    async def ev(e): log.append((time.monotonic() - t0, e["type"], e))
    async def au(b): log.append((time.monotonic() - t0, "audio", len(b)))
    s = live.LiveSession(sid, ev, au)
    async def wait(kind, n=1):
        while sum(k == kind for _, k, _ in log) < n: await asyncio.sleep(.01)
    async def talk(sec):
        for _ in range(int(sec / .1)):  # jittery browser: 100 ms lumps
            s.feed(VOICE * 5); await asyncio.sleep(.1)
    async def drive(): await script(s, wait, talk, log)
    d = asyncio.create_task(drive()); await asyncio.wait_for(s.run(), 40); d.cancel()
    return log, store.session_turns(sid), time.monotonic() - t0


async def main():
    async with fake_doubao.start(8798):
        async def normal(s, wait, talk, log):
            await wait("ready"); await wait("audio", 3)
            await talk(.8); await wait("user_final", 1); await wait("bot_final", 1)
            await talk(.8); await wait("user_final", 2); await wait("audio", 25)
            await talk(.8)  # talk over reply 2
            await wait("user_final", 3); await wait("bot_final", 2); s.hang_up()
        log, turns, dur = await call(normal)
        me = fake_doubao.stats["sessions"][-1]
        rate = (me["frames"] - 1) / (me["t1"] - me["t0"])
        print("events:", [k for i, (_, k, _) in enumerate(log) if k != "audio" and (i == 0 or log[i - 1][1] != k)])
        print(f"frames/s {rate:.2f} (want 50), bad sizes {me['bad_size']}, polite close {me['closed_politely']}, replies cut {me['cut_replies']}")
        for t in turns: print("  db", t["role"], "|", t["text"], "|", t["stack"], t["timings"])
        assert abs(rate - 50) < 1 and not me["bad_size"] and me["closed_politely"] and me["cut_replies"] >= 1
        assert [t["role"] for t in turns] == ["assistant", "user", "assistant", "user", "assistant", "user", "assistant"]
        assert not [1 for _, k, n in log if k == "audio" and n == 222], "late audio of an interrupted reply was played"
        assert [e["text"] for _, k, e in log if k == "user_partial"][:2] == ["今天的", "今天的 meeting，"]
        assert me["create"]["model"] == "1.2.6.1" and me["create"]["audio"]["output"]["format"]["type"] == "pcm_s16le"

        async def nothing(s, wait, talk, log): await asyncio.sleep(99)
        log, _, dur = await call(nothing, idle=4)
        print("idle hang-up:", log[-1][2], f"{dur:.1f}s"); assert log[-1][2]["reason"] == "idle" and fake_doubao.stats["sessions"][-1]["closed_politely"]
        log, _, _ = await call(nothing, key="wrong"); print("bad key:", [e for _, _, e in log]); assert log[0][1] == "error"
        log, _, _ = await call(nothing, key=SETTINGS.volc.ark_api_key); print("ark key:", log[0][2]["text"][:60]); assert log[0][1] == "error"
        SETTINGS.volc.live_url = "ws://127.0.0.1:1"; log, _, _ = await call(nothing); print("unreachable:", log[0][2]); assert log[0][1] == "error"
    print("ALL OK")

asyncio.run(main())
