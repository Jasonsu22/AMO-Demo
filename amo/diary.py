"""Morning diary (Feature 1, second half): last night's turns -> LLM -> JSON entry -> DB.

Run every morning (cron / launchd / server button):
    .venv/bin/python -m amo.diary --night 2026-12-16 --stack volc"""
from __future__ import annotations

import argparse
import json
import re
import time

from . import store
from .audio import detect_lang
from .prompts import DIARY_SYSTEM
from .providers.base import complete


def _extract_json(text: str) -> dict:
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M)
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("no JSON object in diary output")
    return json.loads(m.group(0))


def write_diary(llm, turns: list[dict]) -> tuple[dict, float]:
    users = [t["text"] for t in turns if t["role"] == "user"]
    langs = [detect_lang(u) for u in users]
    language = "English" if langs and langs.count("en") > len(langs) / 2 else "Simplified Chinese"
    transcript = "\n".join(f"{'User' if t['role']=='user' else 'Pillow'}: {t['text']}" for t in turns)
    msgs = [{"role": "system", "content": DIARY_SYSTEM.format(language=language)},
            {"role": "user", "content": f"Conversation:\n{transcript[-6000:]}"}]
    t = time.perf_counter()
    last_err = None
    for _ in range(2):
        try:
            entry = _extract_json(complete(llm, msgs, max_tokens=700, temperature=0.4, long=True))
            return entry, time.perf_counter() - t
        except Exception as e:  # retry once on bad JSON
            last_err = e
    raise RuntimeError(f"diary generation failed: {last_err}")


def run(night: str, stack_spec: str) -> dict:
    from .registry import build

    turns = store.night_turns(night)
    if not turns:
        raise SystemExit(f"no conversation recorded for night {night}")
    stack = build(stack_spec)
    entry, secs = write_diary(stack.llm, turns)
    entry["_meta"] = {"llm": stack.llm.name, "seconds": round(secs, 2), "turns": len(turns)}
    sessions = sorted({t["session_id"] for t in turns})
    entry["_id"] = store.save_diary(night, entry, stack.label, sessions)
    # Mini-program push goes here (POST to the mini-program backend) once it exists.
    return entry


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--night", default=store.current_night())
    ap.add_argument("--stack", default="local")
    a = ap.parse_args()
    print(json.dumps(run(a.night, a.stack), ensure_ascii=False, indent=2))
