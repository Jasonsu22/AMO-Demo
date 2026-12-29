"""Voice lists are consistent and a chosen voice reaches the engine. No keys, GPU or cost.
Run: .venv/bin/python tests/test_voices.py"""
import os, sys, tempfile
from pathlib import Path

tmp = tempfile.TemporaryDirectory()
os.environ.update(AMO_DB=f"{tmp.name}/t.db", DASHSCOPE_API_KEY="x", VOLC_SPEECH_API_KEY="x", ARK_API_KEY="y")
sys.path.insert(0, str(Path(__file__).parent.parent))
from amo.live import LiveSession
from amo.live_aliyun import AliyunLiveSession
from amo.providers.local import LocalTTS
from amo.registry import build_voice, get_tts
from amo.voices import VOICES, catalog, pick

for engine, voices in VOICES.items():
    assert len({v.id for v in voices}) == len(voices) == len({v.zh for v in voices}), f"duplicate in {engine}"
    assert pick(engine, voices[-1].id) is voices[-1] and pick(engine, "no-such-voice") is voices[0] and pick(engine, None) is voices[0]
assert all(v["preview"] for e, vs in catalog().items() if e != "xiaozhi" for v in vs), "a voice has no preview clip"  # XiaoZhi: chosen at xiaozhi.me
assert all(v.read for v in VOICES["aliyun"]), "Aliyun voices need a reading voice"

last = VOICES["doubao"][-1].id
assert LiveSession("s", None, None, last).speaker == build_voice("doubao", last).med_tts.voice == last
assert AliyunLiveSession("s", None, None, "wulong").speaker == "wulong"
assert build_voice("aliyun", "wulong").med_tts.voice == pick("aliyun", "wulong").read

LocalTTS.load = lambda self: setattr(self, "_m", self._m or object()) or self  # no real model
live, reading = build_voice("local", "ryan"), build_voice("local", "serena", reading=True)
assert live.tts.voice == "ryan" and reading.med_tts.voice == "serena" and get_tts("local").voice == "Vivian"
assert build_voice("xiaozhi", "xiaozhi", reading=True).med_tts.voice == pick("xiaozhi", None).read in {v.id for v in VOICES["doubao"]}
assert live.tts._m is get_tts("local")._m, "copies must share the weights"
assert live.med_tts is live.tts and get_tts("local-med") is not get_tts("local"), "a call must not load the meditation voice"
reading.med_tts.unload()
assert get_tts("local-med")._m is None and reading.med_tts._m is None and get_tts("local")._m is not None
print("ALL OK")
