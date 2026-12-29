"""XiaoZhi against a stand-in for its cloud: adding the device, a call, cutting in, and tools that act in Amo.
Needs the Opus library, no key or account. Run: .venv/bin/python tests/test_xiaozhi.py"""
import asyncio, hashlib, hmac, json, os, sys, tempfile, threading, time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

tmp = tempfile.TemporaryDirectory()
os.environ.update(AMO_DB=f"{tmp.name}/t.db", XIAOZHI_OTA_URL="http://127.0.0.1:8787/ota/")
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np
from websockets.asyncio.server import serve
from amo import store, xiaozhi as xz

cloud = {"typed": False, "asked": [], "key": "", "paths": []}


class Registry(BaseHTTPRequestHandler):
    def do_POST(self):
        b = json.loads(self.rfile.read(int(self.headers["Content-Length"]))); cloud["paths"].append(self.path); a, code = {}, 200
        if self.path.endswith("activate"):
            p = b["Payload"]; good = p["hmac"] == hmac.new(cloud["key"].encode(), b"riddle", hashlib.sha256).hexdigest() and p["serial_number"] == self.headers["Serial-Number"]
            code = 200 if good and cloud["typed"] else 202 if good else 400
        else:
            cloud["key"] = b["application"]["elf_sha256"]; cloud["body"] = json.dumps(b); a = {"websocket": {"url": "ws://127.0.0.1:8788", "token": "ticket"}}
            if not cloud["typed"]: a["activation"] = {"code": "123456", "challenge": "riddle", "message": ""}
        self.send_response(code); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(json.dumps(a).encode())
    def log_message(self, *a): pass


async def service(ws):
    h = ws.request.headers; assert h["Authorization"] == "Bearer ticket" and h["Device-Id"] == xz.device.d["mac"]
    enc, dec = xz.Encoder(24000), xz.Decoder(16000); tone = (6000 * np.sin(np.arange(1440) / 9)).astype("<i2").tobytes()
    out = lambda **m: ws.send(json.dumps({"session_id": "s1", **m}, ensure_ascii=False)); cloud["mic"] = []; jobs = []
    async def say(text, packets):
        await out(type="tts", state="start"); await out(type="tts", state="sentence_start", text=text)
        for _ in range(packets): await ws.send(enc(tone)); await asyncio.sleep(.03)
        await out(type="tts", state="stop")
    async def play():  # the user speaks by our watch
        await asyncio.sleep(1.2); await out(type="stt", text="今天好累。"); long = asyncio.create_task(say("辛苦了，慢慢说。", 60)); await asyncio.sleep(.5)
        await out(type="stt", text="带我做个冥想吧"); long.cancel(); await out(type="tts", state="stop")
        await out(type="mcp", payload={"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": {"name": "amo.start_meditation", "arguments": {"about": "今天好累", "minutes": 5}}}); await asyncio.sleep(.2)
        await out(type="tts", state="sentence_start", text="% amo.start_meditation..."); await say("好，马上开始。", 10)
    async for raw in ws:
        if isinstance(raw, bytes): cloud["mic"].append(len(dec(raw))); continue
        e = json.loads(raw); cloud["asked"].append(e)
        if e["type"] == "hello":
            await out(type="hello", transport="websocket", audio_params={"sample_rate": 24000})
            for i, m in enumerate(("initialize", "tools/list", "nonsense")): await out(type="mcp", payload={"jsonrpc": "2.0", "id": i + 1, "method": m, "params": {}})
            await out(type="mcp", payload={"jsonrpc": "2.0", "method": "notifications/initialized"})
        elif e.get("state") == "detect": await out(type="stt", text="你好小智"); await say("嗨，我在。", 8)
        elif e.get("state") == "start": assert e["session_id"] == "s1" and e["mode"] == "realtime"; jobs.append(asyncio.create_task(play()))


async def main():
    web = HTTPServer(("127.0.0.1", 8787), Registry); threading.Thread(target=web.serve_forever, daemon=True).start()
    d = xz.device = xz.Device(Path(tmp.name) / "xiaozhi.json")
    assert xz.XiaozhiLiveSession.problem() == xz.NOT_YET
    assert not await d.check() and d.wait["code"] == "123456" and not await d.confirm()
    assert (d.path.stat().st_mode & 0o777) == 0o600 and os.uname().nodename not in cloud["body"]
    mac = d.d["mac"]; cloud["typed"] = True
    assert await d.confirm() and not xz.XiaozhiLiveSession.problem()
    assert xz.Device(d.path).d["mac"] == mac and xz.Device(d.path).active, "the same device after a restart"
    async with serve(service, "127.0.0.1", 8788):
        log, sid = [], store.new_session()
        async def ev(e): log.append((time.monotonic(), e))
        async def au(b): log.append((time.monotonic(), {"type": "audio", "n": len(b), "loud": int(np.abs(np.frombuffer(b, "<i2").astype(int)).max())}))
        s = xz.XiaozhiLiveSession(sid, ev, au); call = asyncio.create_task(s.run())
        for _ in range(400):
            s.feed(bytes(640)); await asyncio.sleep(.02)
            if call.done(): break
        await asyncio.wait_for(call, 5)
    kinds = [e["type"] for _, e in log]; at = lambda f: next(t for t, e in log if f(e))
    assert kinds[0] == "ready" and kinds[-1] == "ended" and log[-1][1]["reason"] == "done" and "error" not in kinds, log[-3:]
    assert [e["text"] for _, e in log if e["type"] == "user_final"] == ["今天好累。", "带我做个冥想吧"], "the opening line is not the user's"
    assert [e["text"] for _, e in log if e["type"] == "bot_final"] == ["嗨，我在。", "辛苦了，慢慢说。", "好，马上开始。"]
    assert "interrupt" in kinds and max(e["loud"] for _, e in log if e["type"] == "audio") > 3000 and {e["n"] for _, e in log if e["type"] == "audio"} == {2880}
    act = next(e for _, e in log if e["type"] == "action"); assert act == {"type": "action", "do": "meditation", "text": "今天好累", "minutes": 5} and kinds.count("action") == 1
    assert at(lambda e: e["type"] == "action") - at(lambda e: e.get("text") == "好，马上开始。") >= .55, "not before the sentence has been heard"
    answers = {e["payload"]["id"]: e["payload"] for e in cloud["asked"] if e["type"] == "mcp"}
    assert answers[1]["result"]["serverInfo"] and len(answers[2]["result"]["tools"]) == 4 and "error" in answers[3] and not answers[9]["result"]["isError"]
    assert "夜雨" in json.dumps(answers[2], ensure_ascii=False) and set(cloud["mic"]) == {1920}
    assert [t["role"] for t in store.session_turns(sid)] == ["assistant", "user", "assistant", "user", "assistant"]
    assert xz.use_tool("amo.play_sound", {"name": "不存在"})[0] is None
    for t in xz.sounds(): assert xz.use_tool("amo.play_sound", {"name": t})[0]["id"] == xz.sounds()[t]
    print("ALL OK")
asyncio.run(main())
