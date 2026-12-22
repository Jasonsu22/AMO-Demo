"""An online copy opened on purpose with AMO_OPEN=1: no password, everything else as before. No keys or cost.
Run: .venv/bin/python tests/test_open.py"""
import os, sys, tempfile
from pathlib import Path

tmp = tempfile.TemporaryDirectory()
os.environ.update(AMO_DB=f"{tmp.name}/t.db", AMO_ONLINE="1", AMO_OPEN="1", AMO_PASSWORD="", DASHSCOPE_API_KEY="", VOLC_SPEECH_API_KEY="x", ARK_API_KEY="y")
sys.path.insert(0, str(Path(__file__).parent.parent))
from fastapi.testclient import TestClient
from server.app import app

web = TestClient(app, base_url="https://amo.example")
assert web.get("/healthz").text == "ok" and "connect.js?v=" in web.get("/").text
assert list(web.get("/api/engines").json()) == ["doubao", "aliyun"]
assert web.post("/api/session").status_code == 200
assert web.post("/api/session", headers={"Origin": "https://evil.example"}).status_code == 403
print("ALL OK")
