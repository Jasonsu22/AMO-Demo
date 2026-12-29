"""XiaoZhi in an online copy: only with an identity of its own, one call at a time, nothing stored. No keys or network.
Run: .venv/bin/python tests/test_xiaozhi_online.py"""
import asyncio, base64, json, os, subprocess, sys, tempfile
from pathlib import Path

tmp = tempfile.TemporaryDirectory()
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
WHO = {"mac": "02:00:00:00:00:01", "client": "c", "key": "k" * 64, "serial": "SN-TEST"}
os.environ.update(AMO_DB=f"{tmp.name}/t.db", AMO_ONLINE="1", AMO_OPEN="1", DASHSCOPE_API_KEY="", VOLC_SPEECH_API_KEY="x", ARK_API_KEY="y",
                  XIAOZHI_DEVICE_FILE=f"{tmp.name}/x.json", XIAOZHI_OTA_URL="http://127.0.0.1:9/", XIAOZHI_DEVICE=base64.b64encode(json.dumps(WHO).encode()).decode())
from fastapi.testclient import TestClient
from amo import store, xiaozhi as xz
from amo.registry import build_voice
from server.app import app

web = TestClient(app, base_url="https://amo.example")
e = web.get("/api/engines")
assert list(e.json()) == ["doubao", "aliyun", "xiaozhi"] and not e.json()["xiaozhi"]["problem"] and WHO["key"] not in e.text and WHO["mac"] not in e.text
assert web.get("/xiaozhi").status_code == 404 and web.post("/api/xiaozhi", json={}).status_code == 404, "nobody online may add or see the device"
assert build_voice("xiaozhi", "xiaozhi", reading=True).med_tts.voice == "zh_female_xiaohe_uranus_bigtts"
assert xz.device.d["mac"] == WHO["mac"] and not xz.device.path.exists(), "nothing is stored"


async def calls():
    log = {"a": [], "b": [], "c": []}
    async def quiet(b): pass
    def make(k):
        async def ev(e): log[k].append(e)
        return xz.XiaozhiLiveSession(store.new_session(), ev, quiet)
    gate = asyncio.Event()
    async def check(): await gate.wait(); raise ValueError
    xz.device.check = check
    a = asyncio.create_task(make("a").run()); await asyncio.sleep(.05)
    await make("b").run()
    assert [e["type"] for e in log["b"]] == ["error", "ended"] and log["b"][0]["text"] == xz.BUSY, log["b"]
    gate.set(); await asyncio.wait_for(a, 5)
    assert any(e["type"] == "error" and "连不上小智" in e["text"] for e in log["a"]) and log["a"][-1]["type"] == "ended", log["a"]
    await asyncio.wait_for(make("c").run(), 5)
    assert all(e.get("text") != xz.BUSY for e in log["c"]), "free again after the first call"


asyncio.run(calls())
env = {**os.environ, "XIAOZHI_DEVICE": ""}
have = subprocess.run([sys.executable, "-c", "from amo.voices import VOICES; print(*VOICES)"], cwd=ROOT, env=env, capture_output=True, text=True).stdout.split()
assert have == ["doubao", "aliyun"], have
print("ALL OK")
