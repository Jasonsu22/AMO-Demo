"""Browser demo: the web page plays the pillow (mic + speaker), this server plays the cloud.

The app:          index.html is the designer's file, connect.js joins it to the engines, companion.py answers it
The earlier page: http://localhost:8765/pillow

Run:  .venv/bin/python -m uvicorn server.app:app --port 8765
Open: http://localhost:8765

WebSocket /ws/live?engine=&voice=&session=   a live call (see ws_live)
WebSocket /ws   meditation
  client -> server  {"type":"meditate","minutes":3,"lang":"auto","engine":"local","voice":"vivian"}, {"type":"stop"}
  server -> client  JSON events (hello, med_start, med_seg, med_done, error)
                    binary  [uint32 sample_rate][int16 PCM]             audio for the last med_seg
"""
from __future__ import annotations

import asyncio
import json
import re
import struct
import sys
import threading
from pathlib import Path

import numpy as np
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from amo import live  # noqa: E402
from amo.live_aliyun import AliyunLiveSession  # noqa: E402
from amo.live_local import LocalLiveSession  # noqa: E402
from amo import xiaozhi  # noqa: E402
from amo import meditation as med  # noqa: E402
from amo import store  # noqa: E402
from amo.audio import to_pcm16  # noqa: E402
from amo.pipeline import chat_turn  # noqa: E402
from amo.registry import build, build_voice  # noqa: E402
from amo.prompts import ROLES  # noqa: E402
from amo.voices import VOICES, catalog  # noqa: E402
from amo.config import SETTINGS  # noqa: E402
from server.companion import from_us, router  # noqa: E402
from server.gate import Gate  # noqa: E402

app = FastAPI(title="AMO pillow voice demo")
app.include_router(router)
if SETTINGS.is_online and not SETTINGS.is_open:
    app.add_middleware(Gate, password=SETTINGS.password)
ENGINE_STACK = {"doubao": "volc", "aliyun": "aliyun"} | ({} if SETTINGS.is_online else {"local": "local"}) | ({"xiaozhi": "volc"} if "xiaozhi" in VOICES else {})  # for writing and reading; XiaoZhi only talks
ACTIVE_MED: set = set()  # running meditations; the last one out frees the meditation voice
STATIC = ROOT / "server" / "static"
app.mount("/static", StaticFiles(directory=STATIC), name="static")
app.mount("/assets", StaticFiles(directory=ROOT / "assets"), name="assets")


@app.on_event("startup")
async def warm_local():
    """Load local models in the background so the first local turn is fast.
    Set AMO_NO_WARM=1 to skip (UI work, or online-only demos)."""
    import os
    if SETTINGS.is_online or os.environ.get("AMO_NO_WARM"):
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


@app.get("/healthz")
async def healthz():
    return PlainTextResponse("ok")


def page(path: Path) -> HTMLResponse:
    """An HTML file. Its own scripts get their date in the address, so a browser never keeps an old copy."""
    def dated(m: re.Match) -> str:
        own = STATIC / m[1]
        return f"/static/{m[1]}?v={int(own.stat().st_mtime)}" if own.exists() else m[0]
    return HTMLResponse(re.sub(r"/static/([\w./-]+\.(?:js|css))(?=\")", dated, path.read_text(encoding="utf-8")), headers={"Cache-Control": "no-cache"})


def style_file(name: str | None) -> Path | None:
    """The page of a front-end style; "classic" is the designer's page with connect.js and look.js."""
    if name == "classic":
        return STATIC / "index.html"
    if not name or not re.fullmatch(r"[a-z]+", name):
        return None
    return next((f for d in ("homes", "styles") if (f := STATIC / d / f"{name}.html").exists()), None)  # homes: home pages to choose from


@app.get("/")
async def index(request: Request):
    """The app, with the front end chosen on /styles (kept in a cookie), or the one named by AMO_STYLE, or else the original one."""
    return page(style_file(request.cookies.get("amo-front")) or style_file(SETTINGS.style) or style_file("classic"))


@app.get("/s/{name}")
async def one_style(name: str):
    if not (file := style_file(name)):
        return PlainTextResponse("no such style", status_code=404)
    return page(file)


@app.get("/styles")
async def styles():
    """The home pages next to each other, to try and to choose."""
    return page(STATIC / "homes.html")


@app.get("/xiaozhi")
async def xiaozhi_page():
    """Adds this Amo to a XiaoZhi account, once."""
    if SETTINGS.is_online:
        return PlainTextResponse("only on your own computer", status_code=404)
    return page(STATIC / "xiaozhi.html")


@app.get("/pillow")
async def pillow():
    """The earlier page: shows the airbag moving with the meditation."""
    return FileResponse(ROOT / "server" / "static" / "pillow.html", headers={"Cache-Control": "no-cache"})


@app.get("/api/voices")
async def voices():
    return catalog()


@app.get("/api/diaries")
async def diaries():
    return store.list_diaries()


@app.post("/api/diary")
async def make_diary(body: dict):
    from amo.diary import run
    night = body.get("night") or store.current_night()
    try:
        entry = await asyncio.to_thread(run, night, ENGINE_STACK.get(body.get("engine"), "volc" if SETTINGS.is_online else "local"))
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
    return not sock.headers.get("origin") or from_us(sock.headers)


@app.websocket("/ws/live")
async def ws_live(sock: WebSocket, session: str = "", engine: str = "doubao", voice: str = "", role: str = ""):
    """Live talk (engine: doubao | aliyun | local | xiaozhi). client -> binary int16 16 kHz mic audio, {"type":"stop"};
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

    if engine not in ENGINE_STACK:
        await sock.close(code=1008)
        return
    local = engine == "local"
    stack = await asyncio.to_thread(build_voice, "local", voice) if local else None
    header = struct.pack("<I", stack.tts.sample_rate if local else live.OUT_RATE)
    outlets = (lambda ev: send(sock.send_text, json.dumps(ev, ensure_ascii=False)),
               lambda pcm: send(sock.send_bytes, header + pcm))
    call = (LocalLiveSession(sid, *outlets, stack) if local
            else {"aliyun": AliyunLiveSession, "xiaozhi": xiaozhi.XiaozhiLiveSession}.get(engine, live.LiveSession)(sid, *outlets, voice))
    call.role_note = ROLES.get(role, "")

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
    sid = store.new_session(device="web-sim")
    med_cancel = threading.Event()
    send_lock = asyncio.Lock()

    async def send_json(obj):
        async with send_lock:
            await sock.send_text(json.dumps(obj, ensure_ascii=False))

    async def send_audio(chunk, sr):
        async with send_lock:
            await sock.send_bytes(audio_frame(chunk, sr))

    async def do_meditate(minutes: float, lang: str, engine: str, voice: str | None):
        med_cancel.clear()
        token = object()
        try:
            stack = await asyncio.to_thread(build_voice, engine, voice, True)
        except Exception as e:
            await send_json({"type": "error", "text": str(e)}); return
        turns = store.session_turns(sid) or store.night_turns(store.current_night())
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
        await send_json({"type": "hello", "session": sid,
                         "live_problem": {"doubao": live.problem(), "aliyun": AliyunLiveSession.problem()}})
        while True:
            msg = await sock.receive()
            if msg.get("type") == "websocket.disconnect":
                break
            data = json.loads(msg.get("text") or "{}")
            if data.get("type") == "meditate" and data.get("engine") in ENGINE_STACK:
                spawn(do_meditate(float(data.get("minutes", 3)), data.get("lang", "auto"), data["engine"], data.get("voice")))
            elif data.get("type") == "stop":
                med_cancel.set()
    except WebSocketDisconnect:
        pass
    finally:
        med_cancel.set()
