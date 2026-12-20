"""Aliyun live talk against a stand-in that streams like the real one (continuous sound with
silence, late user text, murmurs). Run: .venv/bin/python tests/test_live_aliyun.py"""
import asyncio, base64, json, os, sys, tempfile, time
from pathlib import Path

tmp = tempfile.TemporaryDirectory()
os.environ.update(AMO_DB=f"{tmp.name}/t.db", DASHSCOPE_API_KEY="fake", ONLINE_LIVE_URL="ws://127.0.0.1:8796")
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np
from websockets.asyncio.server import serve
from amo import store
from amo.audio import read_wav, to_pcm16
from amo.live_aliyun import AliyunLiveSession

x = read_wav(ROOT / "tests/audio/zh1.wav")[0]; h = np.flatnonzero(np.abs(x) > .02); SPEECH = to_pcm16(x[h[0]:h[-1]])
TONE = (6000 * np.sin(np.arange(3840) / 12)).astype("<i2").tobytes()
seen = {"frames": 0, "bad": 0, "closed": False}


async def service(ws):
    if ws.request.headers.get("Authorization") != "Bearer fake": return
    t0 = time.monotonic(); ms = lambda: int((time.monotonic() - t0) * 1000); talk_until = [0.0]
    async def out(k, **f): await ws.send(json.dumps({"type": k, **f}, ensure_ascii=False))
    async def sound():
        while True:
            await out("session.output_audio.delta", delta=base64.b64encode(TONE if time.monotonic() < talk_until[0] else bytes(7680)).decode()); await asyncio.sleep(.16)
    async def say(text, secs, at):
        talk_until[0] = time.monotonic() + secs
        for i in range(0, len(text), 4): await out("session.output_transcript.delta", delta=text[i:i + 4], start_ms=at, end_ms=at); await asyncio.sleep(.05)
    await out("session.created", session={}); jobs = []; began = None; loud = quiet = n = 0
    async for raw in ws:
        e = json.loads(raw); k = e["type"]
        if k == "session.update": seen["session"] = e["session"]; await out("session.updated", session={}); jobs.append(asyncio.create_task(sound()))
        elif k == "session.item.create": await say("我在呢。", .8, ms())
        elif k == "session.input_audio.append":
            p = base64.b64decode(e["audio"]); seen["frames"] += 1; seen["bad"] += len(p) != 640
            hot = np.abs(np.frombuffer(p, "<i2")).max() > 600
            if hot:
                quiet = 0; loud += 1
                if began is None and loud > 3: began = ms(); talk_until[0] = 0  # goes quiet by itself
                if loud == 60: jobs.append(asyncio.create_task(say("嗯，辛苦了。", .5, ms())))
            elif began is not None:
                quiet += 1
                if quiet == 40:
                    n += 1; b, end = began, ms() - 800; began, loud = None, 0
                    async def answer(n=n, b=b, end=end, at=ms()):
                        t = asyncio.create_task(say(f"这是第{n}个完整的回答，先慢慢放松。", 2.5, at)); await asyncio.sleep(.1)
                        await out("session.input_transcript.delta", delta=f"用户的第{n}句话", start_ms=b, end_ms=end); await t
                    jobs.append(asyncio.create_task(answer()))
        elif k == "session.close": seen["closed"] = True; [j.cancel() for j in jobs]; await out("session.closed"); return


async def main():
    async with serve(service, "127.0.0.1", 8796, max_size=None):
        log, sid, mic = [], store.new_session(), asyncio.Queue()
        async def ev(e): log.append((time.monotonic(), e["type"], e))
        async def au(b): log.append((time.monotonic(), "audio", int(np.abs(np.frombuffer(b, "<i2").astype(int)).max() if b else 0)))
        s = AliyunLiveSession(sid, ev, au); cnt = lambda k: sum(a == k for _, a, _ in log)
        async def until(f):
            t = time.monotonic()
            while not f(): assert time.monotonic() - t < 15, [k for _, k, _ in log if k != "audio"]; await asyncio.sleep(.01)
        async def microphone():
            due = time.monotonic()
            while True: s.feed(mic.get_nowait() if not mic.empty() else bytes(640)); due += .02; await asyncio.sleep(max(0, due - time.monotonic()))
        def say(): [mic.put_nowait(SPEECH[i:i + 640].ljust(640, b"\0")) for i in range(0, len(SPEECH), 640)]
        async def drive():
            await until(lambda: cnt("ready")); m = asyncio.create_task(microphone())
            await until(lambda: cnt("bot_final") == 1); say(); await until(lambda: cnt("bot_final") == 2)
            say(); await until(lambda: cnt("user_final") == 2); await asyncio.sleep(1); say()  # cut into the answer
            await until(lambda: cnt("bot_final") == 4); m.cancel(); s.hang_up()
        d = asyncio.create_task(drive()); await asyncio.wait_for(s.run(), 60); await d
    rows = [(t["role"], t["text"]) for t in store.session_turns(sid)]
    for r in rows: print("  ", *r)
    print("events:", [k for i, (_, k, _) in enumerate(log) if k != "audio" and (i == 0 or log[i - 1][1] != k)])
    quiet = sum(v < 150 for _, k, v in log if k == "audio"); total = cnt("audio")
    print(f"sound pieces forwarded {total}, of them silent {quiet}; murmurs hidden {cnt('bot_aside')}; reply delays {[e['first_audio_s'] for _, k, e in log if k == 'bot_final']}; frames wrong {seen['bad']}; polite close {seen['closed']}")
    assert [r for r, _ in rows] == ["assistant"] + ["user", "assistant"] * 3 and not any("嗯" in t for _, t in rows)
    assert cnt("user_start") == 3 and cnt("bot_aside") == 3 and quiet < total / 3 and not seen["bad"] and seen["closed"]
    assert all(.6 < e["first_audio_s"] < 1.4 for _, k, e in log if k == "bot_final" and e["text"].startswith("这是")), "reply delay"
    print("ALL OK")

asyncio.run(main())
