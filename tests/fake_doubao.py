"""Stand-in for Doubao realtime voice 3.0, for testing live talk without a key or cost.
Enforces the documented rules: API key header, 640-byte frames at real-time pace, session.close.

    .venv/bin/python tests/fake_doubao.py 8799      # then VOLC_LIVE_URL=ws://127.0.0.1:8799
It 'hears' a turn after 0.4 s of sound followed by 0.4 s of quiet."""
import asyncio, base64, json, sys, time
import numpy as np
from websockets.asyncio.server import serve

KEY = "fake-speech-key"
REPLIES = ["听起来好辛苦，先慢慢放松一下吧。", "I'm here with you. Let's rest now.", "晚安，好好睡。"]
stats = {}


def deny(conn, request):
    if request.headers.get("X-Api-Key") != KEY:
        return conn.respond(401, '{"error":"Invalid X-Api-Key"}')


async def handler(ws):
    s = stats.setdefault("sessions", [])
    me = {"frames": 0, "bad_size": 0, "closed_politely": False, "cut_replies": 0}
    s.append(me)
    n, speaking, loud, quiet, reply = 0, None, 0, 0, None

    async def out(kind, **f):
        await ws.send(json.dumps({"type": kind, "event_id": "e", **f}, ensure_ascii=False))

    async def say(text, q, with_text=True):
        await out("response.output_audio.started", question_id=q)
        if with_text:
            for i in range(0, len(text), 6):
                await out("response.output_text.delta", question_id=q, delta=text[i:i + 6])
            await out("response.output_text.done", question_id=q, text=text)
        t = np.arange(4800) / 24000
        tone = (6000 * np.sin(2 * np.pi * 330 * t)).astype("<i2").tobytes()
        for _ in range(15):  # 3 s of audio, sent about 4x faster than real time
            await out("response.output_audio.delta", delta=base64.b64encode(tone).decode())
            await asyncio.sleep(0.05)
        await out("response.output_audio.done", question_id=q)
        await out("response.done", question_id=q)

    async for raw in ws:
        ev = json.loads(raw)
        k = ev["type"]
        if k == "session.create":
            me["create"] = ev["session"]
            await out("session.created", session={"id": "d1"})
        elif k == "speech_text_buffer.commit":
            reply = asyncio.create_task(say(ev["text"], "q0", with_text=False))
        elif k == "input_audio_buffer.append":
            pcm = base64.b64decode(ev["audio"])
            me["frames"] += 1
            me["bad_size"] += len(pcm) != 640
            me.setdefault("t0", time.monotonic())
            me["t1"] = time.monotonic()
            x = np.frombuffer(pcm, "<i2").astype(float)
            hot = np.sqrt((x * x).mean()) > 300
            loud, quiet = (loud + 1, 0) if hot else (loud, quiet + 1)
            if loud == 5 and speaking is None:
                speaking = True
                if reply and not reply.done():
                    reply.cancel(); me["cut_replies"] += 1
                await out("conversation.item.input_audio_transcription.started", item_id="i")
                if me["cut_replies"]:  # audio already in flight when the user cut in: must not be played
                    await out("response.output_audio.delta", delta=base64.b64encode(b"\x01\x00" * 111).decode())
            if speaking and loud == 20 and hot:
                await out("conversation.item.input_audio_transcription.delta", item_id="i", delta="今天的")
                await out("conversation.item.input_audio_transcription.delta", item_id="i", delta="今天的 meeting，")
            if speaking and quiet == 20:
                n += 1
                await out("conversation.item.input_audio_transcription.completed", item_id="i", text=f"今天的 meeting 好累 {n}")
                reply = asyncio.create_task(say(REPLIES[(n - 1) % 3], f"q{n}"))
                speaking, loud = None, 0
            elif quiet > 20:
                loud = 0
        elif k == "session.close":
            me["closed_politely"] = True
            await out("session.closed")
            return


def start(port):
    return serve(handler, "127.0.0.1", port, process_request=deny, max_size=None)


async def main():
    async with start(int(sys.argv[1]) if len(sys.argv) > 1 else 8799):
        await asyncio.Future()

if __name__ == "__main__":
    asyncio.run(main())
