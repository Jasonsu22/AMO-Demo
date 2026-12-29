"""The app's routes with stand-in engines. No keys, GPU or cost.
Run: .venv/bin/python tests/test_app.py"""
import io, json, os, random, sys, tempfile, wave
from pathlib import Path

tmp = tempfile.TemporaryDirectory()
os.environ.update(AMO_DB=f"{tmp.name}/t.db", AMO_NO_WARM="1", DASHSCOPE_API_KEY="", VOLC_SPEECH_API_KEY="x", ARK_API_KEY="y")
sys.path.insert(0, str(Path(__file__).parent.parent))
import numpy as np
from fastapi.testclient import TestClient
from amo import knowledge, reading, safety, session, store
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

page = web.get("/s/classic").text  # the designer's page
assert "connect.js?v=" in page and "connect.css?v=" in page and 'id="v-call"' in page
assert "airbag" in web.get("/pillow").text.lower()
e = web.get("/api/engines").json()
assert list(e) == ["doubao", "aliyun", "local", "xiaozhi"] and e["aliyun"]["problem"] and not e["local"]["problem"] and e["doubao"]["voices"]

# every role offered by the design is known to the engines
design = page.split("const ROLES=[", 1)[1].split("]", 1)[0].replace("'", "").split(",")
assert design == list(ROLES), design

assert "look.js?v=" in page and "look.css?v=" in page

# a session: planned, checked and timed. Private answers the app did not ask for are ignored
SCRIPT = """# open
小可，躺着就好。 | 明天汇报的事，先放一放。 {settle}
后背贴着床单。 {body}
# main
""" + "\n".join(f"想象屋里第{i}样东西，安静地放在那里。 {{image}}" for i in range(12)) + """
这会治愈你的失眠。 {image}
窗边有一点点光 , 落在木地板上。 {image}
# drift
躺着休息，已经够了。 {drift}
睁开眼睛，感谢你的聆听。 {drift}
"""
LLM.text = SCRIPT
r = post("script", engine="doubao", answers={"name": "小可", "len": 5, "why": "脑子停不下来" + "x" * 900, "secret": "S3", "goals": ["睡个好觉"]}, lang="zh").json()
said = "\n".join(x["t"] for x in r["segs"])
assert r["technique"] == "scene" and r["purpose"] == "sleep" and r["scene"], r
assert "治愈" not in said and "感谢" not in said and r["segs"][-1]["t"] == "晚安。" and "光, 落" in said, said
cues = [x for x in r["segs"] if x.get("breath") in ("in", "out")]
assert len(cues) == 6 and all(x["len"] <= 6 for x in cues) and all(x.get("rest") or x.get("len") for x in r["segs"])
rests = [x["rest"] for x in r["segs"] if x["part"] == "drift"]
assert min(rests) >= 8 and r["segs"][0]["rest"] < 7, "quiet must grow towards sleep"
asked = str(LLM.asked[-1])
assert "小可" in asked and "S3" not in asked and "x" * 201 not in asked
LLM.text = "好"
assert post("script", engine="doubao", answers={"len": 5}).status_code == 502, "too short must fail, so the app uses its own script"
assert post("script", engine="nope", answers={}).status_code == 400
assert post("script", engine="doubao", answers={"note": "我在开车，有点困"}).status_code == 409, "never at the wheel"
for road in ("script", "reply"):
    assert post(road, engine="doubao", answers={"why": "I want to end it all"}, text="I want to end it all").json()["detail"] == "crisis"

# danger and driving, in people's own words
for t in "想去死|我想结束这一切|不如死了算了|我想跳楼|我想伤害自己|活够了|我是个累赘，消失了大家都会更好|难受得想死|I don't want to live anymore|I wish I was dead|I've been cutting myself|I am going to take my own life".split("|"):
    assert safety.in_danger(t), t
for t in "今天热得想死|想死你了|我想结束这段关系|想睡觉|I want to sleep|I cut my finger|外婆上个月走了，今晚特别想她".split("|"):
    assert not safety.in_danger(t), t
for t in "我在开车好累|正开着车呢，好烦|我正在高速上，有点困|开车好累，还有两小时才到|I drive home now, stressed|I'm driving and tense".split("|"):
    assert safety.at_the_wheel(t), t
for t in "My boss is driving me crazy|明天要开车回老家，有点紧张|今天老公开车接我回家|我不会开车|I was driving all day|刚开车回到家|坐大巴在高速上".split("|"):
    assert not safety.at_the_wheel(t), t

# the right technique for the listener; nobody anxious or new is told how to breathe
kind = lambda **a: (lambda p: (p.card["id"], p.purpose, p.paced))(session.make_plan({"len": 10, **a}, "zh"))
BED, SEAT = dict(where="躺在床上", goals=["睡个好觉"]), dict(where="刚忙完，坐一会儿")
assert kind(moods=["焦虑"], goals=["睡个好觉"]) == ("outside", "sleep", False)
assert kind(moods=["紧绷"], goals=["放松解压"])[0] == "release" and kind(moods=["好累"], goals=["睡个好觉"]) == ("heavy", "sleep", True)
assert kind(goals=["睡个好觉"]) == ("bodyscan", "sleep", True) and kind(goals=["睡个好觉"], newbie=True)[2] is False
assert kind(note="第一次冥想，不太会", **BED)[2] is False and kind(note="明天考试，好紧张，睡不着", **BED)[2] is False
assert kind(goals=["抱抱自己"], note="和朋友吵架了")[0] == "kind" and kind(goals=["集中注意力"])[:2] == ("count", "awake")
assert kind(note="在地铁上，有点烦")[:2] == ("eyesopen", "awake") and kind(note="明天要面试，睡不着", **BED)[0] == "scene"
for t in "My mind is so busy, thinking about tomorrow's exam|my train is early tomorrow|明天要坐飞机，有点紧张|今天地铁上被人踩了，好烦".split("|"):
    assert kind(note=t, **BED)[0] != "eyesopen" and kind(note=t, **BED)[1] == "sleep", t
assert kind(note="I strained my back at training, business is slow", **SEAT)[0] != "eyesopen"
assert kind(note="help me calm down", **SEAT)[0] != "kind" and kind(note="外婆上个月走了，今晚特别想她", **BED)[0] == "kind"
assert kind(note="昨晚没睡好，下午还要开会", when="下午", **SEAT)[1] == "calm" and kind(note="想睡一会儿", where="午休小憩")[1] == "nap"
assert knowledge.sound({"bg": "sea", "avoid": ["怕水"]}) == "none"

# untidy model output, and halves that repeat each other
p = session.parse("**main**\n雨在屋檐外面。（image）\n3点的阳光照进来。 {Image: 8s}\n1、慢慢来 | 不着急 {pause 5}", ("main",))
assert [x["lines"] for x in p] == [["雨在屋檐外面。"], ["3点的阳光照进来。"], ["慢慢来。", "不着急。"]], p  # a sentence without its full stop sounds as if more were coming
assert [x["lines"] for x in session.parse("# main\n你听，| 他说“好”。| 嗯…… {body}\nThe pillow is soft {body}", ("main",))] == [["你听。", "他说“好”。", "嗯……"], ["The pillow is soft."]]
hold = session.make_plan({"moods": ["紧绷"], "len": 5}, "zh")
kept = session.check([{"part": "main", "kind": "hold", "lines": [f"第{i}处，收紧一点。"]} if i % 2 else {"part": "main", "kind": "body", "lines": ["松开。"]} for i in range(1, 9)], hold, [], {"main": 60})[0]
assert sum(x["lines"] == ["松开。"] for x in kept) == 4, "everything that is tensed is released"
twice = session.tidy([{"part": "open", "kind": "beat", "lines": ["不用急着原谅，也不用想明白。"]}, {"part": "main", "kind": "beat", "lines": ["不用急着原谅，也不用想明白。", "手搭在胸口。"]}], hold)
assert twice[1]["lines"] == ["手搭在胸口。"]
LLM.text = "# open\n先坐直一点。 {settle}\n数丢了，就从一开始。 {settle}\n# drift\n感觉一下两只脚。 {body}\n现在，翻开作业，从第一题开始。 {settle}"
r = post("script", engine="doubao", answers={"goals": ["集中注意力"], "note": "想专心写作业", "len": 5}, lang="zh").json()
assert max(x.get("len", 0) for x in r["segs"]) > 45 and "翻开作业" in r["segs"][-1]["t"], "room to count to ten, and a next step"

# a voice that runs away is made again and never handed on
class Hiss(TTS):
    voice, name, n = "x", "volc:test", 0
    def read(self, lines, pause, hint, speed, lang="auto", limit_s=60):
        Hiss.n += 1
        return np.full(24000 * (31 if Hiss.n < 3 else 1), .1, np.float32)
assert len(reading.read(Hiss(), ["吸气。"], "breath")) < 3 * 24000 and Hiss.n == 3
for fear in ("怕水", "怕黑", "怕高"):
    for seed in range(20):
        place = knowledge.scene({"avoid": [fear]}, "zh", "sea", random.Random(seed))
        assert not any(w in place for w in knowledge.FEARS[fear]), (fear, place)
sources = {x["id"] for f in ("science", "craft") for x in json.loads((knowledge.CARDS.parent / f"research/{f}_sources.json").read_text())}
assert all(set(c["sources"]) <= sources for c in knowledge.cards()["techniques"])

# reading: even volume, pauses between the lines, softer towards the end
loud = lambda x: 20 * np.log10(np.sqrt(np.mean(x[np.abs(x) > .005] ** 2)))
one, two = reading.read(TTS(), ["晚安。"], "main"), reading.read(TTS(), ["晚安。", "睡吧。"], "main")
assert len(two) > 2 * len(one) + 24000 and abs(loud(one) - loud(two)) < 1 and loud(reading.read(TTS(), ["晚安。"], "drift")) < loud(one) - 1
TTS.said.clear()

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
a, b = (post("tts", engine="doubao", text="晚安\n睡吧", part="drift") for _ in range(2))
assert wave.open(io.BytesIO(a.content)).getframerate() == 24000 and a.content == b.content and len(TTS.said) == 2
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
