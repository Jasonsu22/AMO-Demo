"""HTTP routes behind the app (server/static/index.html + connect.js)."""
from __future__ import annotations

import asyncio
import threading
from collections import OrderedDict

import numpy as np
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, Response

from amo import guidance, live, store
from amo.audio import compress_silence, detect_lang, to_float32, wav_bytes
from amo.config import SETTINGS
from amo.live_aliyun import AliyunLiveSession
from amo.meditation import choose_lang, recap_from_turns
from amo.providers.base import synth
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
        raise HTTPException(502, f"{type(e).__name__}: {e}"[:300])


@router.get("/engines")
async def engines():
    problems = {"doubao": live.problem(), "aliyun": AliyunLiveSession.problem(), "local": ""}
    return {e: {"problem": problems[e], "voices": v} for e, v in catalog().items()}


@router.post("/session")
async def session():
    return {"session": store.new_session(device="app")}


@router.post("/reply")
async def reply(body: dict):
    engine, text, sid = _engine(body), _words(body, 500), str(body.get("session") or "")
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
    turns = store.session_turns(str(body.get("session") or ""))
    lang = body.get("lang")
    if lang not in ("zh", "en"):
        lang = choose_lang(turns)
    lines = await _run(guidance.write_script, build_voice(engine, None).llm, answers, lang, recap_from_turns(turns))
    return {"lang": lang, "lines": lines}


def _free_meditation_voice():
    from amo.registry import get_tts
    from .app import ACTIVE_MED

    with _one_local:
        if not ACTIVE_MED:
            get_tts("local-med").unload()


def _speak(engine: str, voice: str, text: str) -> bytes:
    global _unload
    key = (engine, voice, text)
    if wav := _spoken.get(key):
        return wav

    def say() -> bytes:
        tts = build_voice(engine, voice, reading=True).med_tts
        audio = synth(tts, text, style=SETTINGS.meditation_style, lang=detect_lang(text))
        if not len(audio):
            raise RuntimeError("no sound")
        return wav_bytes(compress_silence(audio, tts.sample_rate), tts.sample_rate)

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
    return Response(await _run(_speak, engine, pick(engine, body.get("voice")).id, _words(body, 400)), media_type="audio/wav")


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
