"""An online copy: password in front of everything, no local engine. No keys or cost.
Run: .venv/bin/python tests/test_online.py"""
import os, sys, tempfile, time
from pathlib import Path

tmp = tempfile.TemporaryDirectory()
PW = "test-" + os.urandom(8).hex()
os.environ.update(AMO_DB=f"{tmp.name}/t.db", AMO_ONLINE="1", AMO_PASSWORD=PW, DASHSCOPE_API_KEY="", VOLC_SPEECH_API_KEY="x", ARK_API_KEY="y")
sys.path.insert(0, str(Path(__file__).parent.parent))
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from server.app import app
from server.gate import COOKIE, Gate


def refused(client, headers=None):
    try:
        with client.websocket_connect("/ws/live?engine=nope", headers=headers or {}) as s:
            s.receive_text()
    except WebSocketDisconnect as e:
        return e.code == 1008
    return False


web = TestClient(app, base_url="https://amo.example")
assert web.get("/healthz").text == "ok"
for road in ("/", "/styles", "/s/classic", "/static/core.js", "/assets/bgm/catalog.json"):
    r = web.get(road)
    assert "从哪里开始" not in r.text and "connect.js" not in r.text and "WORKLET" not in r.text and "moonlight" not in r.text, road
assert "password" in web.get("/").text
for path in ("/api/engines", "/api/diaries", "/api/night", "/static/connect.js", "/assets/music/ambient.wav", "/docs", "/openapi.json", "/pillow", "/login/../api/diaries"):
    assert web.get(path).status_code == 401, path
assert web.delete("/api/data").status_code == 401 and web.post("/api/tts", json={}).status_code == 401
for bad in ("", "x", "9999999999.", "9999999999.00", "²." + "0" * 64, "9999999999.é"):
    assert web.get("/api/diaries", headers={"Cookie": f"{COOKIE}={bad}".encode()}).status_code == 401, bad
assert refused(web)

t = time.time()
assert web.post("/login", data={"password": "wrong"}).status_code == 401 and time.time() - t > .9
assert web.post("/login", content=b"password=" + b"x" * 5000).status_code == 413
r = web.post("/login", data={"password": PW}, follow_redirects=False)
cookie = r.headers["set-cookie"].lower()
assert r.status_code == 303 and "httponly" in cookie and "secure" in cookie and "samesite=lax" in cookie and PW not in cookie

assert "从哪里开始" in web.get("/styles").text and "connect.js?v=" in web.get("/").text
e = web.get("/api/engines").json()
assert list(e) == ["doubao", "aliyun"], e
assert web.post("/api/tts", json={"engine": "local", "text": "x"}).status_code == 400
# behind a proxy that renames Host, our own page still works and others still do not
proxy = {"Host": "localhost:8765", "X-Forwarded-Host": "amo.example"}
own = web.post("/api/session", headers={**proxy, "Origin": "https://amo.example"})
assert own.status_code == 200, own.text
assert web.post("/api/session", headers={**proxy, "Origin": "https://evil.example"}).status_code == 403
assert refused(web, {"Origin": "https://evil.example"})

for weak in ("", "short"):
    try:
        Gate(None, weak); raise SystemExit("a weak password was accepted")
    except RuntimeError:
        pass
print("ALL OK")
