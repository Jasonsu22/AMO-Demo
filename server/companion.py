"""HTTP routes behind the app (server/static/index.html + connect.js)."""
from __future__ import annotations

import asyncio
import json
import threading
from collections import OrderedDict

import numpy as np
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, Response, StreamingResponse

from amo import guidance, live, reading, safety, store, xiaozhi
from amo.audio import detect_lang, to_float32, wav_bytes
from amo.config import SETTINGS
from amo.live_aliyun import AliyunLiveSession
from amo.meditation import choose_lang, recap_from_turns
from amo.registry import build_voice
from amo.voices import VOICES, catalog, pick


def from_us(headers) -> bool:
    """A proxy may rename Host and keep the real name in X-Forwarded-Host. Other websites cannot set either."""
    ours = {headers.get("host")} | ({headers.get("x-forwarded-host")} if SETTINGS.is_online else set())
    return headers.get("origin", "").split("://", 1)[-1] in ours


def own_page(request: Request) -> None:
    """Other websites must not be able to spend the user's credit through localhost."""
    origin = request.headers.get("origin")
    if origin and not from_us(request.headers):
        raise HTTPException(403, "other origin")


router = APIRouter(prefix="/api", dependencies=[Depends(own_page)])
CACHE_BYTES = 150_000_000  # about 50 minutes of speech, so a replay costs nothing
_spoken: OrderedDict[tuple, bytes] = OrderedDict()
_one_local = threading.Lock()  # one local model: side by side every line would only come later
_unload: threading.Timer | None = None


def _engine(body: dict) -> str:
    if body.get("engine") not in VOICES:
        raise HTTPException(400, "unknown engine")
    return body["engine"]


def _words(body: dict, limit: int) -> str:
    text = str(body.get("text") or "").strip()[:limit]
    if not text:
        raise HTTPException(400, "no text")
    return text


async def _run(fn, *args):
    """Engine trouble becomes a message the app can show."""
    try:
        return await asyncio.to_thread(fn, *args)
    except HTTPException:
        raise
    except Exception as e:
        print(f"[app] {fn.__name__}: {type(e).__name__}: {e}", flush=True)
        raise HTTPException(502, live.in_plain_words(f"{type(e).__name__}: {e}")[:300])


@router.get("/engines")
async def engines():
    problems = {"doubao": live.problem(), "aliyun": AliyunLiveSession.problem(), "local": "", "xiaozhi": xiaozhi.XiaozhiLiveSession.problem()}
    return {e: {"problem": problems[e], "voices": v} for e, v in catalog().items()}


@router.post("/xiaozhi")
async def xiaozhi_status(body: dict):
    """The code to type in at xiaozhi.me, or that it has been done. {"confirm": true} waits for it."""
    if SETTINGS.is_online:
        raise HTTPException(404, "only on your own computer")
    d = xiaozhi.device
    try:
        done = await (d.confirm() if body.get("confirm") else d.check())
    except Exception as e:
        raise HTTPException(502, f"连不上小智：{type(e).__name__}")
    return {"active": done, "code": d.wait.get("code") or "", "console": xiaozhi.CONSOLE}


@router.post("/session")
async def session():
    return {"session": store.new_session(device="app")}


@router.post("/reply")
async def reply(body: dict):
    engine, text, sid = _engine(body), _words(body, 500), str(body.get("session") or "")
    if safety.in_danger(text):
        raise HTTPException(409, "crisis")
    if not store.session_exists(sid):
        sid = store.new_session(device="app")
    llm = build_voice(engine, None).llm
    answer = await _run(guidance.reply, llm, sid, text, str(body.get("role") or ""), bool(body.get("remember")))
    return {"session": sid, "text": answer}


@router.post("/script")
async def script(body: dict):
    engine, answers = _engine(body), body.get("answers")
    if not isinstance(answers, dict):
        raise HTTPException(400, "no answers")
    words = " ".join(str(answers.get(k) or "") for k in ("why", "note"))
    turns = store.session_turns(str(body.get("session") or ""))
    if safety.in_danger(words, *(t["text"] for t in turns[-12:] if t["role"] == "user")):
        raise HTTPException(409, "crisis")  # the app shows where to find a person to talk to
    if safety.at_the_wheel(words):
        raise HTTPException(409, "driving")
    lang = body.get("lang")
    if lang not in ("zh", "en"):  # follow the chat, or else the sentence they typed
        said = str(answers.get("why") or answers.get("note") or "")
        lang = choose_lang(turns or ([{"role": "user", "text": said}] if said.strip() else []))
    llm, recap = build_voice(engine, None).llm, recap_from_turns(turns)

    def shown(plan, segs) -> dict:
        return {"lang": lang, "segs": segs, "purpose": plan.purpose, "technique": plan.card["id"], "about": plan.card[lang], "scene": plan.scene, "bg": plan.bg}

    if not body.get("stream"):
        return shown(*await _run(guidance.write_script, llm, answers, lang, recap))

    def lines():  # one JSON object per line: the opening, so that the voice can begin, then the rest
        try:
            for plan, segs in guidance.write_script_parts(llm, answers, lang, recap):
                yield json.dumps(shown(plan, segs), ensure_ascii=False) + "\n"
        except Exception as e:
            print(f"[app] script: {type(e).__name__}: {e}", flush=True)
            yield json.dumps({"error": live.in_plain_words(f"{type(e).__name__}: {e}")[:300]}, ensure_ascii=False) + "\n"
    return StreamingResponse(lines(), media_type="application/x-ndjson")


def _free_meditation_voice():
    from amo.registry import get_tts
    from .app import ACTIVE_MED

    with _one_local:
        if not ACTIVE_MED:
            get_tts("local-med").unload()


def _speak(engine: str, voice: str, text: str, part: str = "main", slow: bool = False, awake: bool = False) -> bytes:
    """One paragraph (its lines separated by line breaks), read as a meditation."""
    global _unload
    key = (engine, voice, text, part, slow, awake)
    if wav := _spoken.get(key):
        return wav

    def say() -> bytes:
        tts = build_voice(engine, voice, reading=True).med_tts
        lines = [x.strip() for x in text.split("\n") if x.strip()]
        audio = reading.read(tts, lines, part, "en" if detect_lang(text) == "en" else "zh", slow, awake)
        if not len(audio):
            raise RuntimeError("no sound")
        return wav_bytes(audio, tts.sample_rate)

    if engine == "local":
        with _one_local:
            if _unload:
                _unload.cancel()
            wav = _spoken.get(key) or say()
            _unload = threading.Timer(120, _free_meditation_voice)  # 3 GB, only needed while making audio
            _unload.daemon = True
            _unload.start()
    else:
        wav = say()
    _spoken[key] = wav
    while sum(map(len, list(_spoken.values()))) > CACHE_BYTES:
        _spoken.popitem(last=False)
    return wav


@router.post("/tts")
async def tts(body: dict):
    engine = _engine(body)
    part = body.get("part") if body.get("part") in reading.PARTS else "main"
    return Response(await _run(_speak, engine, pick(engine, body.get("voice")).id, _words(body, 400), part, bool(body.get("slow")),
                               bool(body.get("awake"))), media_type="audio/wav")


@router.post("/asr")
async def asr(request: Request, engine: str):
    """Dictation. Body: int16 mono 16 kHz, at most a minute."""
    pcm = await request.body()
    _engine({"engine": engine})
    if not 3200 <= len(pcm) <= 2_000_000 or len(pcm) % 2:
        raise HTTPException(400, "bad audio")
    r = await _run(build_voice(engine, None).asr.transcribe, to_float32(np.frombuffer(pcm, dtype=np.int16)))
    return {"text": r.text}


@router.delete("/data")
async def clear():
    """Conversations and diaries on this computer."""
    store.clear()
    _spoken.clear()
    return JSONResponse({"ok": True})
