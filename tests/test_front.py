"""The front ends and the background sounds: choosing a style, what every style must offer, the files behind the
sound list, and a script that arrives in two pieces. No keys, GPU, browser or cost.
Run: .venv/bin/python tests/test_front.py"""
import json, os, re, sys, tempfile, time
from pathlib import Path

tmp = tempfile.TemporaryDirectory()
os.environ.update(AMO_DB=f"{tmp.name}/t.db", AMO_NO_WARM="1", AMO_STYLE="", DASHSCOPE_API_KEY="", VOLC_SPEECH_API_KEY="x", ARK_API_KEY="y")
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
from fastapi.testclient import TestClient
from amo import knowledge, safety
from amo.config import SETTINGS
from amo.registry import Stack
from server import companion
from server.app import app

web, STATIC = TestClient(app), ROOT / "server" / "static"
styles = sorted(p.stem for p in (STATIC / "styles").glob("*.html"))
homes = sorted(p.stem for p in (STATIC / "homes").glob("*.html"))

# choosing: nothing chosen shows the choice, a cookie picks a style, nonsense does not
first = web.get("/styles").text
plain = web.get("/s/classic").text
assert web.get("/").text == plain, "the original front end is the start page"
offered = re.findall(r"\['(\w+)', '", first)
assert "从哪里开始" in first and set(offered) == {"classic", *styles, *homes}, (offered, styles, homes)
assert not set(styles) & set(homes)
for name in offered:
    r = web.get(f"/s/{name}")
    assert r.status_code == 200 and web.get("/", headers={"Cookie": f"amo-front={name}"}).text == r.text, name
for bad in ("nope", "..", "../connect", "Plain", "classic/../../app", "%2e%2e"):
    assert web.get("/", headers={"Cookie": f"amo-front={bad}"}).text == plain, bad
    assert web.get(f"/s/{bad}").status_code == 404 or web.get(f"/s/{bad}").text == plain, bad
SETTINGS.style = styles[0]
assert web.get("/").text == web.get(f"/s/{styles[0]}").text, "AMO_STYLE names the first page"
SETTINGS.style = ""

# every style is one HTML file on the shared engine, asks nobody else for anything, and offers every function
FIELDS = [("data-do", "start"), ("data-bind", "text"), ("data-bind", "say"), ("data-slide", "level")]
def offers(page: str, attribute: str, value: str) -> bool:
    """Written out, data-bind="text", or through a helper of the page: data-bind="${key}" and write('text', ...)."""
    return f'{attribute}="{value}"' in page or f'{attribute}="${{' in page and bool(re.search(rf"\b\w+\([^()\n]*'{value}'", page))
assert offers('<i data-bind="text">', "data-bind", "text") and offers("""<i data-bind="${k}"> field('text', 1)""", "data-bind", "text")
assert not offers("""<i data-bind="${k}"> field('say', 1) 'text'""", "data-bind", "text") and not offers("field('text')", "data-bind", "text")
MUST = ["listen", "dictate", "hangup", "talk-to-meditation", "try-sound", "try-voice", "amo.library", "amo.diary", "styles", "clear", "冥想", "通话", "日记"]
for name in styles:
    page = web.get(f"/s/{name}").text
    assert re.search(r'"amo":"/static/core\.js\?v=\d+","kit":"/static/kit\.js\?v=\d+"', page), name
    assert not re.search(r"""(?:src|href)=["'](?:https?:)?//|url\(["']?https?:|@import|fetch\(["']http""", page), f"{name} loads something from elsewhere"
    assert 'lang="zh' in page and "prefers-reduced-motion" in page and "data-theme" in page, name
    for word in MUST:
        assert word in page, (name, word)
    for attribute, value in FIELDS:
        assert offers(page, attribute, value), (name, attribute, value)
    assert not re.search("[\U0001F300-\U0001FAFF]", page), f"{name}: emoji"

# a home page to choose: the same engine, nothing from outside, its pictures are there and not too heavy, and it can start
for name in homes:
    page = web.get(f"/s/{name}").text
    assert re.search(r'"amo":"/static/core\.js\?v=\d+","kit":"/static/kit\.js\?v=\d+"', page), name
    assert not re.search(r"""(?:src|href)=["'](?:https?:)?//|url\(["']?https?:|@import|fetch\(["']http""", page), f"{name} loads something from elsewhere"
    assert 'lang="zh' in page and "prefers-reduced-motion" in page and "冥想" in page, name
    for attribute, value in FIELDS[:2]:
        assert offers(page, attribute, value), (name, attribute, value)
    for word in ("sounds", "voices", "dictate", "toggle", "stop", "通话", "日记"):
        assert word in page, (name, word)
    for f in set(re.findall(r"/static/homes/[\w/.-]+\.(?:webp|jpg|png|svg)", page)):
        assert web.get(f).status_code == 200, (name, f)
    assert all(f.stat().st_size < 520_000 for f in (STATIC / "homes" / name).glob("*")), name
    for size in "wp":
        assert (STATIC / "homes" / "shots" / f"{name}-{size}.webp").exists(), (name, size)

# danger is recognised by the same words in the engine, in the earlier front end and on the server
rule = lambda f: re.search(r"const DANGER\s*=\s*/(.+)/i;", (STATIC / f).read_text(encoding="utf-8"))[1]
assert rule("core.js") == rule("connect.js")
for t in "想去死|不想活了|I want to end it all|self-harm|遗书".split("|"):
    assert re.search(rule("core.js"), t, re.I) and safety.in_danger(t), t
care = re.search(r"const care = \{.*?\n\};", (STATIC / "core.js").read_text(encoding="utf-8"), re.S)[0]
assert "12356" in care and "18111" in care

# the sounds: every entry has a file that repeats without a gap, and a picture that the script can use
def seconds(path: Path) -> float:
    b = path.read_bytes()
    i = b.index(b"mvhd") + 4
    return int.from_bytes(b[i + 16 : i + 20], "big") / int.from_bytes(b[i + 12 : i + 16], "big")
book = web.get("/assets/bgm/catalog.json").json()
kinds = [s["kind"] for s in book]
assert kinds.count("music") >= 10 and kinds.count("nature") >= 6, kinds
places = {s["bg"] for s in knowledge.cards()["scenes"]}
for s in book:
    f = ROOT / "assets" / "bgm" / f"{s['id']}.m4a"
    assert {"id", "kind", "zh", "en", "note", "scene", "loop", "pad"} <= set(s) and s["kind"] in ("music", "nature") and 2 <= len(s["zh"]) <= 6 and s["note"], s
    assert abs(seconds(f) - s["loop"] - 2 * s["pad"]) < .2 and s["loop"] >= 60 and f.stat().st_size < 2_500_000, (s["id"], seconds(f))
    assert not s["scene"] or s["scene"] in places, (s["id"], s["scene"])
assert len({s["id"] for s in book}) == len({s["zh"] for s in book}) == len(book) == len(list((ROOT / "assets" / "bgm").glob("*.m4a")))

# a script in two pieces: the opening does not wait for the rest
class Slow:
    name, asked = "fake", 0
    def stream(self, messages, **kw):
        now = messages[-1]["content"].split("Now write")[-1]
        part = next(p for p in ("open", "main", "drift") if f"# {p}" in now)
        time.sleep({"open": .05, "main": 1.2, "drift": .3}[part])
        yield {"open": "# open\n躺着就好。 {settle}\n后背贴着床单。 {body}", "drift": "# drift\n灯关了。 {drift}\n被子盖着。 {drift}",
               "main": "# main\n" + "\n".join(f"屋里第{i}样东西，安静地放在那里。 {{image}}" for i in range(9))}[part]
companion.build_voice = lambda engine, voice, reading=False: Stack("fake", None, Slow(), None)
ask = {"engine": "doubao", "lang": "zh", "stream": True, "answers": {"note": "睡不着", "goals": ["睡个好觉"], "where": "躺在床上", "len": 5}}
start, came = time.time(), []
for _, segs in companion.guidance.write_script_parts(Slow(), ask["answers"], "zh"):
    came.append((time.time() - start, segs))
assert len(came) == 2 and came[0][0] < 1 < came[1][0] and came[0][1][0]["t"] == "躺着就好。" and came[1][1][-1]["t"] == "晚安。", came
lines = [json.loads(x) for x in web.post("/api/script", json=ask).text.splitlines()]
assert len(lines) == 2 and lines[0]["purpose"] == "sleep" and {s["part"] for s in lines[1]["segs"]} == {"main", "drift"}
whole = web.post("/api/script", json={**ask, "stream": False}).json()
assert len(whole["segs"]) == sum(len(x["segs"]) for x in lines), "the earlier front end still gets everything at once"
class Dead:
    name = "fake"
    def stream(self, messages, **kw):
        raise RuntimeError("offline")
        yield
companion.build_voice = lambda engine, voice, reading=False: Stack("fake", None, Dead(), None)
assert "offline" in json.loads(web.post("/api/script", json=ask).text.splitlines()[-1])["error"]
assert web.post("/api/script", json={**ask, "answers": {"note": "我在开车，有点困"}}).status_code == 409
print("ALL OK")
