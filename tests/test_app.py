"""The app's routes with stand-in engines. No keys, GPU or cost.
Run: .venv/bin/python tests/test_app.py"""
import io, os, sys, tempfile, wave
from pathlib import Path

tmp = tempfile.TemporaryDirectory()
os.environ.update(AMO_DB=f"{tmp.name}/t.db", AMO_NO_WARM="1", DASHSCOPE_API_KEY="", VOLC_SPEECH_API_KEY="x", ARK_API_KEY="y")
sys.path.insert(0, str(Path(__file__).parent.parent))
import numpy as np
from fastapi.testclient import TestClient
from amo import store
from amo.live import LiveSession
from amo.prompts import ROLES
from amo.providers.base import ASRResult
from amo.registry import Stack
from server import companion
from server.app import app


class LLM:
    name, text, asked = "fake", "", []
    def stream(self, messages, **kw):
        LLM.asked.append(messages)
        if isinstance(LLM.text, Exception):
            raise LLM.text
        yield LLM.text


class TTS:
    name, sample_rate, said = "fake", 24000, []
    def stream(self, text, style=None, lang="auto"):
        TTS.said.append((text, lang)); yield np.full(24000, .1, np.float32)


class ASR:
    name = "fake"
    def transcribe(self, x): return ASRResult(f"{len(x) / 16000:.1f} s", 0)


companion.build_voice = lambda engine, voice, reading=False: Stack("fake", ASR(), LLM(), TTS())
web = TestClient(app)
post = lambda path, **body: web.post(f"/api/{path}", json=body)

page = web.get("/").text
assert "connect.js?v=" in page and "connect.css?v=" in page and 'id="v-call"' in page
assert "airbag" in web.get("/pillow").text.lower()
e = web.get("/api/engines").json()
assert list(e) == ["doubao", "aliyun", "local"] and e["aliyun"]["problem"] and not e["local"]["problem"] and e["doubao"]["voices"]

# every role offered by the design is known to the engines
design = page.split("const ROLES=[", 1)[1].split("]", 1)[0].replace("'", "").split(",")
assert design == list(ROLES), design

# a script: pauses, repeats and medical claims are removed; private answers the app did not ask for are ignored
LLM.text = "\n".join([f"第{i}句，慢慢呼吸。 [pause 4]" for i in range(8)] + ["这会治愈你的失眠。 [pause 4]", "Good night . [pause 4]", "晚安。 [pause 5]", "晚安。 [pause 5]"])
r = post("script", engine="doubao", answers={"name": "小可", "len": 5, "why": "x" * 900, "secret": "S3"}, lang="zh").json()
assert r["lang"] == "zh" and len(r["lines"]) == 10 and r["lines"][-2:] == ["Good night.", "晚安。"], r
asked = LLM.asked[-1][1]["content"]
assert "小可" in asked and "S3" not in asked and "x" * 201 not in asked
LLM.text = "好"
assert post("script", engine="doubao", answers={"len": 5}).status_code == 502, "too short must fail, so the app uses its own script"
assert post("script", engine="nope", answers={}).status_code == 400

# typed chat joins the conversation, follows the role, and recalls other nights only when allowed
old, sid = store.new_session(), post("session").json()["session"]
store.add_turn(old, "user", "我养了一只猫", "zh")
LLM.text = "我在听。"
assert post("reply", engine="local", session=sid, text="今天好累", role="安静树洞").json() == {"session": sid, "text": "我在听。"}
system = LLM.asked[-1][0]["content"]
assert "树洞" in system and "猫" not in system
post("reply", engine="local", session=sid, text="还是累", remember=True)
assert "猫" in LLM.asked[-1][0]["content"] and "今天好累" in str(LLM.asked[-1])
assert [t["role"] for t in store.session_turns(sid)] == ["user", "assistant"] * 2
LLM.text = RuntimeError("offline")
assert post("reply", engine="local", session=sid, text="喂").status_code == 502 and len(store.session_turns(sid)) == 4
assert post("reply", engine="local", session=sid, text="  ").status_code == 400

# speech: a playable WAV, made once
a, b = post("tts", engine="doubao", text="晚安"), post("tts", engine="doubao", text="晚安")
assert wave.open(io.BytesIO(a.content)).getframerate() == 24000 and a.content == b.content and len(TTS.said) == 1
assert web.post("/api/asr?engine=doubao", content=bytes(32000)).json()["text"] == "1.0 s"
assert web.post("/api/asr?engine=doubao", content=b"123").status_code == 400

# another website cannot use any of this
for call in (web.post("/api/tts", json={"engine": "doubao", "text": "x"}, headers={"Origin": "https://evil.example"}),
             web.delete("/api/data", headers={"Origin": "https://evil.example"})):
    assert call.status_code == 403
assert store.session_turns(sid)

assert LiveSession("s", None, None).role_note == ""
assert web.delete("/api/data").json() == {"ok": True} and not store.session_turns(sid) and not store.session_exists(old)
print("ALL OK")
