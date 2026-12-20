"""The app's side of the engines: a meditation script from the user's answers, and typed chat.

The web app sends the answers its questions collected (mood, goal, reason, length...); the script
comes back as short spoken lines, which the app voices, spaces out and mixes."""
from __future__ import annotations

import json
import re

from . import store
from .audio import clean_for_tts, detect_lang
from .meditation import parse_lines
from .prompts import CHAT_SYSTEM, MEMORY_NOTE, REPLY_HINT, ROLES, SCRIPT_REQUEST, SCRIPT_SYSTEM
from .providers.base import complete

# No medical promises: such a line is dropped even if the model writes it.
CLAIMS = re.compile(r"治好|治愈|治疗|药物|诊断|\b(cure[sd]?|diagnos\w*|medication)\b", re.I)
MIN_LINES = 6
ANSWERS = {  # answer in the app -> how the model sees it
    "name": "name", "moods": "mood", "goals": "wants", "why": "reason", "note": "also said", "where": "listening from",
    "avoid": "must not mention", "fade": "will fall asleep while listening", "slow": "wants it slower",
    "newbie": "new to meditation", "travel": "wants an imaginary journey", "enc": "wants encouragement",
    "comf": "wants comfort"}


def line_count(minutes: float) -> int:
    """Enough lines to fill about half of the time; pauses fill the rest."""
    return round(min(60, max(10, minutes * 5)))


def brief(answers: dict) -> str:
    """Only known answers, shortened: this text comes from a browser."""
    out = {}
    for key, label in ANSWERS.items():
        v = answers.get(key)
        if isinstance(v, list):
            v = [str(x)[:40] for x in v[:8]]
        elif isinstance(v, str):
            v = v.strip()[:200]
        if v:
            out[label] = v
    return json.dumps(out, ensure_ascii=False)


def write_script(llm, answers: dict, lang: str, recap: str = "") -> list[str]:
    n = line_count(float(answers.get("len") or 5))
    msgs = [{"role": "system", "content": SCRIPT_SYSTEM.format(language="Simplified Chinese" if lang == "zh" else "English")},
            {"role": "user", "content": SCRIPT_REQUEST.format(n=n, answers=brief(answers), recap=recap or "-")}]
    text = complete(llm, msgs, max_tokens=60 * n + 200, temperature=0.7, long=True)
    lines: list[str] = []
    for seg in parse_lines(text, "script", 4):
        line = re.sub(r"\s+(?=[.,!?])", "", seg.text)
        if not CLAIMS.search(line) and line not in lines[-6:]:  # small models can get stuck on a line
            lines.append(line)
    lines = lines[: n + 10]
    if len(lines) < MIN_LINES:
        raise RuntimeError(f"script too short: {len(lines)} lines")
    return lines


def reply(llm, session_id: str, text: str, role: str = "", remember: bool = False) -> str:
    """Answer a typed message, in the same conversation as the calls; both sides are saved."""
    system = CHAT_SYSTEM + (f"\n- {ROLES[role]}" if ROLES.get(role) else "")
    if remember and (said := store.said_before(session_id)):
        system += "\n" + MEMORY_NOTE.format(said=" / ".join(said))
    lang = detect_lang(text)
    history = [{"role": t["role"], "content": t["text"]} for t in store.session_turns(session_id)[-16:]]
    answer = clean_for_tts(complete(llm, [{"role": "system", "content": system}, *history,
                                          {"role": "user", "content": f"{text}\n{REPLY_HINT.get(lang, '')}"}], max_tokens=160))
    if not answer:
        raise RuntimeError("empty reply")
    store.add_turn(session_id, "user", text, lang, "text")
    store.add_turn(session_id, "assistant", answer, detect_lang(answer), "text")
    return answer
