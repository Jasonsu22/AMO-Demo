"""Live talk with XiaoZhi (小智), the official cloud service at xiaozhi.me.

XiaoZhi hears, thinks and speaks in the cloud; Amo is one of its "devices", like the small ESP32 boxes it was made for.
What it can do beyond talking is offered to it as tools (MCP): start a meditation, play a sound, write the diary, hang up.

Browser mic --(int16 16 kHz)--> XiaozhiLiveSession --(Opus, 60 ms)--> XiaoZhi
Browser speaker <--(int16 24 kHz + events)-------- <--(Opus + JSON)--

Every device has an identity of its own (data/xiaozhi.json, never in git) and is added once to the owner's account with
a six-digit code, on the page /xiaozhi. An online copy has another identity, given to it as XIAOZHI_DEVICE
(scripts/xiaozhi_online.py): one device can hold only one call, a second one cuts off the first. Its character and voice are set in the console at xiaozhi.me.
Protocol: github.com/78/xiaozhi-esp32 (docs/websocket.md, docs/mcp-protocol.md); registration as in py-xiaozhi (MIT)."""
from __future__ import annotations

import asyncio
import base64
import ctypes
import ctypes.util
import hashlib
import hmac
import importlib.util
import json
import os
import secrets
import time
import uuid
from pathlib import Path

import httpx
import numpy as np

from . import store
from .audio import detect_lang
from .config import ROOT, SETTINGS
from .live import OUT_RATE, LiveSession

OTA = os.environ.get("XIAOZHI_OTA_URL", "https://api.tenclass.net/xiaozhi/ota/")
CONSOLE = "https://xiaozhi.me/"
APP, VERSION = "amo-pillow", "1.0.0"
FRAME_MS = 60
OPENING = "你好小智"  # said for the user when the call begins, so that XiaoZhi speaks first
NOT_YET = "小智还没有激活，一次就好"
BUSY = "小智正在陪另一个人说话，过一会儿再来，或者先换豆包"


# ---- Opus, through the system library (brew install opus) or the one inside the package av (online copy)
def _packaged() -> list[str]:
    spec = importlib.util.find_spec("av")
    home = Path(spec.origin).parent if spec and spec.origin else None
    return [str(p) for p in [*home.parent.glob("av.libs/libopus*"), *home.glob(".dylibs/libopus*")]] if home else []


class Opus:
    _lib = None

    @classmethod
    def lib(cls):
        if cls._lib is None:
            for name in (ctypes.util.find_library("opus"), "/opt/homebrew/lib/libopus.dylib", "/usr/local/lib/libopus.dylib", "libopus.so.0", *_packaged()):
                try:
                    lib = ctypes.CDLL(name) if name else None
                except OSError:
                    lib = None
                if lib:
                    break
            else:
                raise RuntimeError("缺少 Opus 音频库，请运行 brew install opus")
            lib.opus_encoder_create.restype = lib.opus_decoder_create.restype = ctypes.c_void_p
            lib.opus_encoder_destroy.argtypes = lib.opus_decoder_destroy.argtypes = [ctypes.c_void_p]
            lib.opus_encode.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_int32]
            lib.opus_decode.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int32, ctypes.c_char_p, ctypes.c_int, ctypes.c_int]
            cls._lib = lib
        return cls._lib


class Encoder:
    def __init__(self, rate: int = 16000):
        err = ctypes.c_int()
        self.p = Opus.lib().opus_encoder_create(rate, 1, 2048, ctypes.byref(err))  # 2048: tuned for speech
        if err.value:
            raise RuntimeError(f"opus encoder {err.value}")

    def __call__(self, pcm: bytes) -> bytes:
        out = ctypes.create_string_buffer(4000)
        n = Opus.lib().opus_encode(self.p, pcm, len(pcm) // 2, out, len(out))
        if n < 0:
            raise RuntimeError(f"opus encode {n}")
        return out.raw[:n]

    def __del__(self):
        if getattr(self, "p", None):
            Opus.lib().opus_encoder_destroy(self.p)


class Decoder:
    def __init__(self, rate: int = OUT_RATE):
        err = ctypes.c_int()
        self.most = rate * 120 // 1000  # the longest Opus packet
        self.p = Opus.lib().opus_decoder_create(rate, 1, ctypes.byref(err))
        if err.value:
            raise RuntimeError(f"opus decoder {err.value}")

    def __call__(self, packet: bytes) -> bytes:
        out = ctypes.create_string_buffer(self.most * 2)
        n = Opus.lib().opus_decode(self.p, packet, len(packet), out, self.most, 0)
        return out.raw[: n * 2] if n > 0 else b""  # one broken packet is a click, not the end of the call

    def __del__(self):
        if getattr(self, "p", None):
            Opus.lib().opus_decoder_destroy(self.p)


# ---- the device
class Device:
    """Who this Amo is for XiaoZhi. Made of random numbers: nothing about the computer is sent."""

    def __init__(self, path=None, given: str = ""):
        self.given = bool(given)  # an online copy: its disk is wiped whenever it sleeps, so nothing is stored there
        self.path = Path(path or os.environ.get("XIAOZHI_DEVICE_FILE") or ROOT / "data" / "xiaozhi.json")
        self.d = json.loads(self.path.read_text()) if self.path.exists() and not given else {}
        if given:
            self.d = {**json.loads(base64.b64decode(given)), "active": True}
        self.wait: dict = {}  # {code, challenge, message} while it waits to be added to an account

    @property
    def active(self) -> bool:
        return bool(self.d.get("active") and (self.d.get("url") or self.given))

    def _save(self) -> None:
        if self.given:
            return
        self.path.parent.mkdir(exist_ok=True)
        with open(os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
            json.dump(self.d, f, indent=1)

    def _create(self) -> None:
        if self.d.get("mac"):
            return
        raw = bytearray(secrets.token_bytes(6))
        raw[0] = raw[0] & 0xFC | 0x02  # a made-up address, marked as such
        mac = raw.hex()
        self.d = {"mac": ":".join(mac[i : i + 2] for i in range(0, 12, 2)), "client": str(uuid.uuid4()), "key": secrets.token_hex(32),
                  "serial": f"SN-{hashlib.md5(mac.encode()).hexdigest()[:8].upper()}-{mac}", "active": False}
        self._save()

    def _headers(self) -> dict:
        return {"Device-Id": self.d["mac"], "Client-Id": self.d["client"], "Serial-Number": self.d["serial"], "Activation-Version": "2",
                "User-Agent": f"bread-compact-wifi/{APP}-{VERSION}", "Accept-Language": "zh-CN"}

    async def check(self) -> bool:
        """Ask the service who we are: a fresh ticket for calls, or a code when we are not in an account yet."""
        self._create()
        body = {"version": 2, "language": "zh-CN", "mac_address": self.d["mac"], "uuid": self.d["client"],
                "application": {"name": APP, "version": VERSION, "elf_sha256": self.d["key"]},
                "board": {"type": "bread-compact-wifi", "name": APP, "ip": "127.0.0.1", "mac": self.d["mac"]}, "protocol": {"features": {"mcp": True}}}
        async with httpx.AsyncClient(timeout=10) as web:
            r = await web.post(OTA, headers=self._headers(), json=body)
        r.raise_for_status()
        a = r.json()
        ws = a.get("websocket") or {}
        if ws.get("url"):
            self.d.update(url=ws["url"], token=ws.get("token") or "")
        self.wait = a.get("activation") or {}
        self.d["active"] = not self.wait
        self._save()
        return self.active

    async def confirm(self) -> bool:
        """Has the code been typed in at xiaozhi.me? The service may take ten seconds to answer."""
        if self.active:
            return True
        challenge = self.wait.get("challenge") or ""
        if not challenge:
            return await self.check()
        proof = hmac.new(self.d["key"].encode(), challenge.encode(), hashlib.sha256).hexdigest()
        async with httpx.AsyncClient(timeout=20) as web:
            r = await web.post(OTA.rstrip("/") + "/activate", headers=self._headers(),
                               json={"Payload": {"algorithm": "hmac-sha256", "serial_number": self.d["serial"], "challenge": challenge, "hmac": proof}})
        return await self.check() if r.status_code == 200 else False


device = Device(given=SETTINGS.xiaozhi_device)

# ---- what XiaoZhi can do in Amo
_n = lambda default, lo, hi: {"type": "integer", "default": default, "minimum": lo, "maximum": hi}
TOOLS = [
    {"name": "amo.start_meditation", "description": "用户想做冥想、想让你带着放松或哄睡时调用（如“带我做个冥想”“我睡不着，放一段吧”）。Amo 会按用户的情况写一段冥想并念出来，通话随后结束。"
     "about - 用一句话写下用户今晚的情况，用用户自己的话；minutes - 分钟数。调用后只轻声说一句，如“好，躺舒服，马上开始”，不要自己带冥想。",
     "inputSchema": {"type": "object", "properties": {"about": {"type": "string"}, "minutes": _n(10, 3, 30)}, "required": ["about"]}},
    {"name": "amo.play_sound", "description": "用户只想听音乐、雨声、海浪等声音、不要人说话时调用，通话随后结束。name 只能是：{sounds}。minutes - 多少分钟后停，0 表示一直放。调用后只说一句晚安。",
     "inputSchema": {"type": "object", "properties": {"name": {"type": "string"}, "minutes": _n(30, 0, 180)}, "required": ["name"]}},
    {"name": "amo.write_diary", "description": "用户想把今晚聊的写成日记时调用，通话随后结束。调用后只简短答应一句。", "inputSchema": {"type": "object", "properties": {}, "required": []}},
    {"name": "amo.hang_up", "description": "用户说晚安、再见、不聊了、要睡了时调用。先轻声道晚安。", "inputSchema": {"type": "object", "properties": {}, "required": []}},
]


def sounds() -> dict[str, str]:
    return {s["zh"]: s["id"] for s in json.loads((ROOT / "assets/bgm/catalog.json").read_text(encoding="utf-8"))}


def use_tool(name: str, args: dict) -> tuple[dict | None, str]:
    """(what the page is to do once XiaoZhi has finished its sentence, the answer for XiaoZhi)"""
    def number(default, lo, hi):
        try:
            return min(hi, max(lo, int(float(args.get("minutes", default)))))
        except (TypeError, ValueError):
            return default
    if name == "amo.start_meditation":
        return {"do": "meditation", "text": str(args.get("about") or "")[:300], "minutes": number(10, 3, 30)}, "好了，你说完这句就开始。"
    if name == "amo.play_sound":
        have, wish = sounds(), str(args.get("name") or "").strip()
        found = have.get(wish) or next((i for zh, i in have.items() if wish and (wish in zh or zh in wish)), None)
        if not found:
            return None, f"没有这个声音。可以选：{'、'.join(have)}"
        return {"do": "sound", "id": found, "minutes": number(30, 0, 180)}, "好了，你说完这句就开始放。"
    if name == "amo.write_diary":
        return {"do": "diary"}, "好了，挂断后就写。"
    if name == "amo.hang_up":
        return {"do": "end"}, "好了，你说完晚安就挂断。"
    raise KeyError(name)


class XiaozhiLiveSession(LiveSession):
    LABEL = "live:xiaozhi"
    ENGINE = "xiaozhi"
    calling = 0  # online: calls now

    def __init__(self, *args):
        super().__init__(*args)
        self.sid = ""
        self.speaking = False
        self.skip_heard = True  # the opening line comes back as if the user had said it
        self.todo: dict | None = None
        self.sound_until = 0.0  # when the browser will have played what it got
        self.sentences: list[str] = []

    @staticmethod
    def problem() -> str:
        return "" if device.active else NOT_YET

    _socket = staticmethod(lambda url: None)

    async def run(self) -> None:
        if not device.given:
            return await self._call()
        if XiaozhiLiveSession.calling:
            return await self._refuse(BUSY, "busy")
        XiaozhiLiveSession.calling += 1
        try:
            await self._call()
        finally:
            XiaozhiLiveSession.calling -= 1

    async def _call(self) -> None:
        if device.active:
            try:
                await device.check()  # tickets expire
            except (httpx.HTTPError, ValueError) as e:
                print(f"[xiaozhi] no fresh ticket, using the last one: {type(e).__name__}", flush=True)
            if not device.d.get("url"):
                return await self._refuse("暂时连不上小智，请过一会儿再试", "error")
        await super().run()

    async def _refuse(self, why: str, reason: str) -> None:
        await self.send_event({"type": "error", "text": why})
        await self.send_event({"type": "ended", "reason": reason})

    def _endpoint(self) -> tuple[str, dict]:
        token = device.d.get("token") or ""
        return device.d["url"], {"Protocol-Version": "1", "Device-Id": device.d["mac"], "Client-Id": device.d["client"],
                                 **({"Authorization": token if " " in token else f"Bearer {token}"} if token else {})}

    async def _open(self, ws) -> None:
        self.encode, self.decode = Encoder(), Decoder()
        await ws.send(json.dumps({"type": "hello", "version": 1, "features": {"mcp": True}, "transport": "websocket",
                                  "audio_params": {"format": "opus", "sample_rate": 16000, "channels": 1, "frame_duration": FRAME_MS}}))
        while True:
            raw = await asyncio.wait_for(ws.recv(), 12)
            if isinstance(raw, str) and (hello := json.loads(raw)).get("type") == "hello":
                break
        self.sid = hello.get("session_id") or ""
        await self.send_event({"type": "ready", "greeting": "", "voice": self.speaker})
        await self._say(ws, "listen", state="detect", text=OPENING)
        await self._say(ws, "listen", state="start", mode="realtime")  # one can cut in; the browser takes the echo out

    async def _say(self, ws, kind: str, **fields) -> None:
        await ws.send(json.dumps({"session_id": self.sid, "type": kind, **fields}, ensure_ascii=False))

    async def _bye(self, ws) -> None:
        await ws.close()

    async def _pace_mic(self, ws) -> None:
        """One packet every 60 ms against an absolute clock; silence when the browser has nothing."""
        size, loop = 16 * FRAME_MS * 2, asyncio.get_running_loop()
        due = loop.time()
        while True:
            pcm = bytes(self.mic[:size])
            del self.mic[:size]
            await ws.send(self.encode(pcm + bytes(size - len(pcm))))
            due += FRAME_MS / 1000
            if (now := loop.time()) - due > 0.3:
                due = now
            await asyncio.sleep(max(0.0, due - now))

    async def _receive(self, ws) -> None:
        async for raw in ws:
            if isinstance(raw, bytes):
                if pcm := self.decode(raw):
                    now = self.last_activity = time.monotonic()
                    if self.turn_end is not None:
                        self.first_audio_s, self.turn_end = round(now - self.turn_end, 3), None
                    self.sound_until = max(now, self.sound_until) + len(pcm) / 2 / OUT_RATE
                    await self.send_audio(pcm)
                continue
            ev = json.loads(raw)
            kind, text = ev.get("type"), (ev.get("text") or "").strip()
            if kind == "stt" and text:
                await self._heard(text)
            elif kind == "tts":
                await self._speaks(ev.get("state"), text)
            elif kind == "mcp":
                await self._tool(ws, ev.get("payload") or {})
            elif kind == "alert":
                raise RuntimeError(ev.get("message") or "小智现在不能通话")
            elif kind == "goodbye":
                return

    async def _heard(self, text: str) -> None:
        now = self.last_activity = time.monotonic()
        first, self.skip_heard = self.skip_heard, False
        if first and text.strip("，。！？,.!? ") == OPENING:
            return
        if self.speaking or self.sound_until > now:  # they cut in
            self.sound_until = now
            await self._reply_over()
            await self.send_event({"type": "interrupt"})
        self.first_audio_s, self.turn_end = None, self.voice_end if now - self.voice_end < 5 else now
        store.add_turn(self.session_id, "user", text, detect_lang(text), self.LABEL)
        await self.send_event({"type": "user_final", "text": text})

    async def _speaks(self, state: str | None, text: str) -> None:
        if state == "start":
            self.speaking = True
        elif state == "sentence_start" and text and not text.startswith("%"):  # "% amo.hang_up...": only a note about a tool
            self.sentences.append(text)
            self.bot_text = "".join(self.sentences) if detect_lang(text) != "en" else " ".join(self.sentences)
            await self.send_event({"type": "bot_partial", "text": self.bot_text})
        elif state == "stop":
            self.speaking = False
            await self._reply_over()
            if self.todo:
                asyncio.create_task(self._act())

    async def _reply_over(self) -> None:
        self.sentences = []
        if self.bot_text:
            await self.send_event({"type": "bot_final", "text": self.bot_text, "first_audio_s": self.first_audio_s})
            self._log_reply()

    async def _tool(self, ws, ask: dict) -> None:
        """JSON-RPC: the service asks what Amo can do, and later to do it."""
        rid, method, params = ask.get("id"), ask.get("method", ""), ask.get("params") or {}
        if rid is None or not method:  # a notification
            return
        if method == "initialize":
            result = {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}}, "serverInfo": {"name": APP, "version": VERSION}}
        elif method == "tools/list":
            names = "、".join(sounds())
            result = {"tools": [{**t, "description": t["description"].replace("{sounds}", names)} for t in TOOLS]}
        elif method == "tools/call":
            try:
                todo, answer = use_tool(params.get("name") or "", params.get("arguments") or {})
            except KeyError as e:
                await self._say(ws, "mcp", payload={"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Unknown tool: {e}"}})
                return
            if todo:
                self.todo = todo
                asyncio.create_task(self._act(after=12))  # in case it says nothing more
            result = {"content": [{"type": "text", "text": answer}], "isError": todo is None}
        else:
            await self._say(ws, "mcp", payload={"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Unknown method: {method}"}})
            return
        await self._say(ws, "mcp", payload={"jsonrpc": "2.0", "id": rid, "result": result})

    async def _act(self, after: float = 0) -> None:
        """Do what was asked, once the last sentence has been heard to its end."""
        mine = self.todo
        await asyncio.sleep(after)
        while (left := self.sound_until - time.monotonic()) > 0 or self.speaking and after:
            await asyncio.sleep(max(left, 0.1))
        if mine and mine is self.todo and not self.stop.is_set():
            self.todo = None
            await self.send_event({"type": "action", **mine})
            await asyncio.sleep(1.5)  # the page hangs up by itself; if it is gone, we do
            self.hang_up("done")
