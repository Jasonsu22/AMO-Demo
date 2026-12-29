"""The app's side of the engines: a meditation script from the user's answers, and typed chat.

The web app sends the answers its questions collected (mood, goal, reason, length...); the script
comes back as short spoken paragraphs, which the app voices, spaces out and mixes."""
from __future__ import annotations

import json
import re

from . import safety, session, store
from .audio import clean_for_tts, detect_lang
from .prompts import CHAT_SYSTEM, MEMORY_NOTE, REPLY_HINT, ROLES
from .providers.base import complete

ANSWERS = {  # answer in the app -> how the model sees it
    "name": "name", "when": "time of day", "moods": "mood", "goals": "wants", "why": "reason", "note": "also said", "where": "listening from",
    "avoid": "must not mention", "fade": "will fall asleep while listening", "slow": "wants it slower",
    "newbie": "new to meditation", "travel": "wants an imaginary journey", "enc": "wants encouragement",
    "comf": "wants comfort"}


def brief(answers: dict) -> str:
    """Only known answers, shortened: this text comes from a browser."""
    out = {}
    for key, label in ANSWERS.items():
        v = answers.get(key)
        if key == "where":  # the plan says where they are; the app's default would be read out as a fact
            continue
        if isinstance(v, list):
            v = [str(x)[:40] for x in v[:8]]
        elif isinstance(v, str):
            v = v.strip()[:200]
        if v:
            out[label] = v
    return json.dumps(out, ensure_ascii=False)


def write_script(llm, answers: dict, lang: str, recap: str = "") -> tuple[session.Plan, list[dict]]:
    """A session for these answers: the plan, and its paragraphs with the quiet after each (amo/session.py)."""
    return session.write(llm, answers, brief(answers), lang, recap)


def write_script_parts(llm, answers: dict, lang: str, recap: str = ""):
    """The same, the opening first."""
    return session.write_parts(llm, answers, brief(answers), lang, recap)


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
