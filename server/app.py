"""Browser demo: the web page plays the pillow (mic + speaker), this server plays the cloud.

Run:  .venv/bin/python -m uvicorn server.app:app --port 8765
Open: http://localhost:8765

WebSocket /ws protocol
  client -> server  JSON {"type":"config","stack":"local"}            choose engines
                    binary  int16 PCM, 16 kHz mono                      one utterance (push-to-talk)
                    JSON {"type":"text","text":"..."}                   typed message
                    JSON {"type":"meditate","minutes":3,"lang":"auto"}  start meditation
                    JSON {"type":"stop"}                                stop meditation
  server -> client  JSON events (asr, token, sentence, done, med_seg, med_done, error)
                    binary  [uint32 sample_rate][int16 PCM]             audio for the last event
"""
from __future__ import annotations

import asyncio
import json
import struct
import sys
import threading
from pathlib import Path

import numpy as np
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from amo import live  # noqa: E402
from amo.live_aliyun import AliyunLiveSession  # noqa: E402
from amo.live_local import LocalLiveSession  # noqa: E402
from amo import meditation as med  # noqa: E402
from amo import store  # noqa: E402
from amo.audio import to_pcm16  # noqa: E402
from amo.pipeline import Conversation, chat_turn  # noqa: E402
from amo.registry import available, build, parse, prewarm  # noqa: E402

app = FastAPI(title="AMO pillow voice demo")
ACTIVE_MED: set = set()  # running meditations; the last one out frees the meditation voice
app.mount("/static", StaticFiles(directory=ROOT / "server" / "static"), name="static")
app.mount("/assets", StaticFiles(directory=ROOT / "assets"), name="assets")
(ROOT / "bench" / "results").mkdir(parents=True, exist_ok=True)
app.mount("/results", StaticFiles(directory=ROOT / "bench" / "results", html=True), name="results")


@app.on_event("startup")
async def warm_local():
    """Load local models in the background so the first local turn is fast.
    Set AMO_NO_WARM=1 to skip (UI work, or online-only demos)."""
    import os
    if os.environ.get("AMO_NO_WARM"):
        return

    def load():
        try:
            s = build("local")
            s.asr.load(); s.llm.load(); s.tts.load()  # meditation voice loads on demand
            # one full practice turn (long system prompt + TTS) so turn 1 isn't cold
            silence = np.zeros(16000, dtype=np.float32)
            s.asr.transcribe(silence)
            for _ in chat_turn(s, None, text="今天有点累。", log=False):
                pass
            print("[warm] local models ready", flush=True)
        except Exception as e:  # demo still works with online stacks
            print("[warm] local load failed:", e, flush=True)
    threading.Thread(target=load, daemon=True).start()


@app.get("/")
async def index():
    return FileResponse(ROOT / "server" / "static" / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/api/status")
async def status():
    from amo.config import SETTINGS as S
    return {"available": available(), "models": {
        "local": {"asr": S.local.asr.split("/")[-1], "llm": S.local.llm, "tts": f"{S.local.tts} / {S.local.tts_voice}"},
        "aliyun": {"asr": S.online.asr, "llm": f"{S.online.llm_chat} | {S.online.llm_long}",
                   "tts": f"{S.online.tts} / {S.online.tts_voice}"},
        "volc": {"asr": S.volc.asr_resource, "llm": f"{S.volc.llm_chat} | {S.volc.llm_long}",
                 "tts": f"{S.volc.tts_resource} / {S.volc.tts_voice}"}}}


@app.get("/api/diaries")
async def diaries():
    return store.list_diaries()


@app.post("/api/diary")
async def make_diary(body: dict):
    from amo.diary import run
    night = body.get("night") or store.current_night()
    try:
        entry = await asyncio.to_thread(run, night, body.get("stack", "local"))
        return entry
    except SystemExit as e:
        return JSONResponse({"error": str(e)}, status_code=404)
    except Exception as e:
        return JSONResponse({"error": f"{type(e).__name__}: {e}"}, status_code=500)


@app.get("/api/night")
async def night(night: str | None = None):
    n = night or store.current_night()
    return {"night": n, "turns": store.night_turns(n)}


def audio_frame(chunk: np.ndarray, sr: int) -> bytes:
    return struct.pack("<I", sr) + to_pcm16(chunk)


def run_in_thread(gen_factory, loop: asyncio.AbstractEventLoop, q: asyncio.Queue, cancel: threading.Event):
    def worker():
        try:
            for item in gen_factory():
                if cancel.is_set():
                    break
                loop.call_soon_threadsafe(q.put_nowait, item)
        except Exception as e:
            loop.call_soon_threadsafe(q.put_nowait, ("error", f"{type(e).__name__}: {e}"))
        loop.call_soon_threadsafe(q.put_nowait, None)
    threading.Thread(target=worker, daemon=True).start()


def same_origin(sock: WebSocket) -> bool:
    """Browsers let any site open a socket to localhost; only accept our own page."""
    origin = sock.headers.get("origin")
    return not origin or origin.split("://", 1)[-1] == sock.headers.get("host")


@app.websocket("/ws/live")
async def ws_live(sock: WebSocket, session: str = "", engine: str = "doubao"):
    """Live talk (engine: doubao | aliyun | local). client -> binary int16 16 kHz mic audio, {"type":"stop"};
    server -> JSON events (see amo/live.py) and the same binary audio frames as /ws."""
    if not same_origin(sock):
        await sock.close(code=1008)
        return
    await sock.accept()
    sid = session if session and store.session_exists(session) else store.new_session(device="web-live", stack=f"live:{engine}")
    gone = False

    async def send(fn, data):
        nonlocal gone
        if not gone:
            try:
                await fn(data)
            except (WebSocketDisconnect, RuntimeError):
                gone = True
                call.hang_up("disconnected")

    if engine not in ("doubao", "aliyun", "local"):
        await sock.close(code=1008)
        return
    local = engine == "local"
    stack = build("local") if local else None
    header = struct.pack("<I", stack.tts.sample_rate if local else live.OUT_RATE)
    outlets = (lambda ev: send(sock.send_text, json.dumps(ev, ensure_ascii=False)),
               lambda pcm: send(sock.send_bytes, header + pcm))
    call = (LocalLiveSession(sid, *outlets, stack) if local
            else (AliyunLiveSession if engine == "aliyun" else live.LiveSession)(sid, *outlets))

    async def read_browser():
        while True:
            msg = await sock.receive()
            if msg["type"] == "websocket.disconnect":
                return call.hang_up("disconnected")
            if msg.get("bytes"):
                call.feed(msg["bytes"])
            elif json.loads(msg.get("text") or "{}").get("type") == "stop":
                call.hang_up()

    reader = asyncio.create_task(read_browser())
    try:
        await call.run()
    finally:
        reader.cancel()
    if not gone and call.reason != "disconnected":
        await sock.close()


@app.websocket("/ws")
async def ws(sock: WebSocket):
    if not same_origin(sock):
        await sock.close(code=1008)
        return
    await sock.accept()
    loop = asyncio.get_running_loop()
    state = {"stack": "local"}
    conv = Conversation(store.new_session(device="web-sim", stack=state["stack"]))
    med_cancel = threading.Event()
    chat = {"cancel": threading.Event()}
    send_lock = asyncio.Lock()

    async def send_json(obj):
        async with send_lock:
            await sock.send_text(json.dumps(obj, ensure_ascii=False))

    async def send_audio(chunk, sr):
        async with send_lock:
            await sock.send_bytes(audio_frame(chunk, sr))

    async def do_chat(audio16k=None, text=None):
        chat["cancel"].set()  # talking again interrupts the previous reply
        cancel = chat["cancel"] = threading.Event()
        try:
            stack = build(state["stack"])
        except Exception as e:
            await send_json({"type": "error", "text": str(e)}); return
        q: asyncio.Queue = asyncio.Queue()
        run_in_thread(lambda: chat_turn(stack, conv, audio16k=audio16k, text=text), loop, q, cancel)
        while (ev := await q.get()) is not None:
            if cancel.is_set():
                continue
            if isinstance(ev, tuple):
                await send_json({"type": "error", "text": ev[1]}); continue
            if ev.type == "audio":
                await send_audio(ev.audio, ev.sample_rate)
            else:
                await send_json({"type": ev.type, "text": ev.text, "timings": ev.timings})

    async def do_meditate(minutes: float, lang: str):
        med_cancel.clear()
        token = object()
        try:
            stack = build(state["stack"])
        except Exception as e:
            await send_json({"type": "error", "text": str(e)}); return
        turns = store.session_turns(conv.session_id) or store.night_turns(store.current_night())
        plan = med.MeditationPlan(lang=med.choose_lang(turns) if lang == "auto" else lang,
                                  minutes=minutes, recap=med.recap_from_turns(turns))
        await send_json({"type": "med_start", "lang": plan.lang, "minutes": minutes, "stack": stack.label})
        ACTIVE_MED.add(token)
        q: asyncio.Queue = asyncio.Queue()
        run_in_thread(lambda: med.render(stack.med_tts, med.plan_segments(stack.llm, plan), plan.lang),
                      loop, q, med_cancel)
        i = 0
        try:
            while (r := await q.get()) is not None:
                if isinstance(r, tuple):
                    await send_json({"type": "error", "text": r[1]}); continue
                s = r.seg
                await send_json({"type": "med_seg", "i": i, "phase": s.phase, "text": s.text, "breath": s.breath,
                                 "duration": s.duration, "gap_after": round(r.gap_after, 2),
                                 "speech_s": round(len(r.audio) / r.sample_rate, 2), "tts_s": round(r.tts_s, 2)})
                await send_audio(r.audio, r.sample_rate)
                i += 1
        finally:
            ACTIVE_MED.discard(token)
            if not ACTIVE_MED and stack.med_tts is not stack.tts and hasattr(stack.med_tts, "unload"):
                await asyncio.to_thread(stack.med_tts.unload)
        await send_json({"type": "med_done", "log": [{k: v for k, v in p.items() if k != "raw"} for p in plan.log],
                         "cancelled": med_cancel.is_set()})

    tasks: set[asyncio.Task] = set()

    def spawn(coro):
        t = asyncio.create_task(coro); tasks.add(t); t.add_done_callback(tasks.discard)

    try:
        await send_json({"type": "hello", "session": conv.session_id, "available": available(),
                         "live_problem": {"doubao": live.problem(), "aliyun": AliyunLiveSession.problem()}})
        while True:
            msg = await sock.receive()
            if msg.get("type") == "websocket.disconnect":
                break
            if msg.get("bytes") is not None:
                pcm = np.frombuffer(msg["bytes"], dtype="<i2").astype(np.float32) / 32768.0
                spawn(do_chat(audio16k=pcm))
                continue
            data = json.loads(msg.get("text") or "{}")
            kind = data.get("type")
            if kind == "config":
                parse(data.get("stack", "local"))  # validates
                state["stack"] = data.get("stack", "local")
                await send_json({"type": "config_ok", "stack": state["stack"]})
            elif kind == "text":
                spawn(do_chat(text=data.get("text", "")))
            elif kind == "meditate":
                spawn(do_meditate(float(data.get("minutes", 3)), data.get("lang", "auto")))
            elif kind == "warm":  # the user started talking: connect to online engines now
                spawn(asyncio.to_thread(lambda: prewarm(build(state["stack"]))))
            elif kind == "stop":
                med_cancel.set()
    except WebSocketDisconnect:
        pass
    finally:
        med_cancel.set()
        chat["cancel"].set()
