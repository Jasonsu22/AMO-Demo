"""Find the speed setting at which each meditation voice reaches a calm tempo, and save it.

    .venv/bin/python scripts/calibrate_reading.py doubao     # or aliyun; after changing amo/voices.py

Every voice has its own natural tempo: at one and the same setting they differ by up to 100 %."""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from amo.reading import PACE_FILE, PARTS, SLOWEST, TARGET, trim  # noqa: E402
from amo.registry import build_voice  # noqa: E402
from amo.voices import VOICES  # noqa: E402

LINES = {"zh": ["今天的事，先放在门外。", "被子的重量，落在肩膀上。", "就这样，躺着就好。"],
         "en": ["The day can wait outside the door.", "Feel the weight of the blanket on your shoulders.",
                "There is nothing left to do tonight."]}
PAUSE = 2.0


def units(lines: list[str], lang: str) -> int:
    return sum(sum("\u4e00" <= c <= "\u9fff" for c in x) if lang == "zh" else len(x.split()) for x in lines)


def measure(engine: str, voice: str, lang: str) -> tuple[str, str, float, int]:
    tts, speed, per_min = build_voice(engine, voice, reading=True).med_tts, 0.96, 0
    hint = PARTS["main"][0 if engine == "doubao" else 1 if lang == "zh" else 2]
    for _ in range(3):
        x = trim(tts.read(LINES[lang], PAUSE, hint, speed, lang), tts.sample_rate)
        per_min = units(LINES[lang], lang) / ((len(x) / tts.sample_rate - 2 * PAUSE) / 60)
        if abs(per_min / TARGET[lang] - 1) < 0.06:
            break
        speed = min(1.0, max(SLOWEST, speed * (TARGET[lang] / per_min) ** 0.9))
    return tts.voice, lang, round(speed, 2), round(per_min)


if __name__ == "__main__":
    engine = sys.argv[1] if len(sys.argv) > 1 else ""
    if engine not in ("doubao", "aliyun"):
        sys.exit(__doc__)
    paces = json.loads(PACE_FILE.read_text()) if PACE_FILE.exists() else {}
    jobs = [(engine, v.id, lang) for v in VOICES[engine] for lang in LINES]
    done = []
    with ThreadPoolExecutor(6) as pool:
        for voice, lang, speed, per_min in pool.map(lambda a: measure(*a), jobs):
            paces.setdefault(voice, {})[lang] = speed
            done.append((voice, lang))
            print(f"{voice:45} {lang}  speed {speed:.2f}  {per_min} a minute", flush=True)
    if PACE_FILE.exists():  # another run may have finished meanwhile
        paces = {**json.loads(PACE_FILE.read_text()), **{k: paces[k] for k in {v for v, _ in done}}}
    PACE_FILE.write_text(json.dumps(paces, indent=1, sort_keys=True) + "\n")
