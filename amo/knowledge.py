"""What the scriptwriter looks up: which technique suits this listener, and which scene.

The cards in knowledge/meditation/cards.json were distilled from the research notes next to them.
Lookup is by the answers in the app and by words in what the listener typed or said."""
from __future__ import annotations

import json
import random
import re
from functools import lru_cache

from .config import ROOT

CARDS = ROOT / "knowledge" / "meditation" / "cards.json"
FEARS = {  # what the app lets people avoid -> words that must not appear
    "怕黑": ["黑", "暗", "夜色", "dark", "shadow"],
    "怕水": ["海", "河", "湖", "水面", "潮", "溪", "池", "sea", "ocean", "river", "lake", "wave", "water"],
    "怕高": ["山顶", "悬崖", "高处", "楼顶", "飞起来", "飞翔", "高空", "飘起", "cliff", "summit", "height", "flying", "float"],
}


@lru_cache(maxsize=1)
def cards() -> dict:
    return json.loads(CARDS.read_text(encoding="utf-8"))


def words_of(answers: dict) -> str:
    return " ".join(str(answers.get(k) or "") for k in ("why", "note")).lower()


def has(word: str, text: str) -> bool:
    """English words only as whole words: "bus" is not in "busy"."""
    word = word.lower().strip()
    return bool(re.search(rf"(?<![a-z]){re.escape(word)}(?![a-z])", text)) if word.isascii() else word in text


_ON_THE_WAY = re.compile(r"(地铁|公交|高铁|火车|飞机|车)(上|里)|挤地铁|在路上|路上(呢|好)|下班路|上班路|通勤|"
                         r"\bon (the|a|my) (train|bus|subway|metro|plane|way)\b|\bcommut", re.I)
_OTHER_TIME = re.compile(r"明天|明早|后天|昨天|刚才|今天.{0,8}(了|过)|早上.{0,8}了|怕|tomorrow|yesterday|this morning|earlier|was on", re.I)


def technique(answers: dict) -> dict:
    """The card for this listener. Their own words weigh most, then the mood, then the goal."""
    deck = {c["id"]: c for c in cards()["techniques"]}
    text, moods, goals = words_of(answers), answers.get("moods") or [], answers.get("goals") or []
    where = answers.get("where") or ""
    resting = where in ("躺在床上", "午休小憩") or "睡个好觉" in goals or bool(answers.get("fade"))
    if where == "在路上" or (not resting and _ON_THE_WAY.search(text) and not _OTHER_TIME.search(text)):
        return deck["eyesopen"]
    if "集中注意力" in goals and not resting:
        return deck["count"]
    score = {}
    for i, c in enumerate(deck.values()):
        own = sum(has(w, text) for w in c["words"])
        score[c["id"]] = (3.0 * min(own, 2) + 2 * any(m in moods for m in c["moods"]) + 2.5 * any(g in goals for g in c["goals"])
                          - i * 0.01)
    # "Sleep well" says nothing about how they feel: any mood or word is a better guide than that.
    if any(m in moods for c in deck.values() for m in c["moods"] if c["id"] != "bodyscan") or max(score.values()) >= 3:
        score["bodyscan"] -= 2.4 * ("睡个好觉" in goals)
    if answers.get("travel"):
        score["scene"] += 6
    if any(has(w, text) for w in GRIEF):
        score["kind"] += 9
    score["eyesopen"] = -9  # only for people on the way, see above
    if resting or re.search(r"睡|sleep", text):
        score["count"] = -9
    best = max(score, key=score.get)
    return deck[best if score[best] > 0 else "bodyscan"]


GRIEF = ["去世", "过世", "离世", "不在了", "离开了我", "上个月走了", "前几天走了", "走了以后", "想念", "想她", "想他", "想外婆", "想奶奶", "想妈妈", "想爸爸",
         "想我妈", "想我爸", "passed away", "died", "grief", "grieving", "miss her", "miss him", "miss my"]


def forbidden(answers: dict, lang: str) -> list[str]:
    words = list(cards()["banned"][lang])
    for fear in answers.get("avoid") or []:
        words += FEARS.get(fear, [] if fear in ("不想听到某个词", "其他") else [str(fear)])
    return words


def sound(answers: dict) -> str:
    """The background they chose, unless it is the very thing they fear."""
    bg = str(answers.get("bg") or "")
    return "none" if bg == "sea" and "怕水" in (answers.get("avoid") or []) else bg


def scene(answers: dict, lang: str, bg: str = "", rng: random.Random | None = None) -> str:
    """One place that suits the background sound and keeps away from what they fear."""
    avoid = set(answers.get("avoid") or [])
    ok = [s for s in cards()["scenes"] if not avoid & set(s["tags"]) and not any(w in s["zh"] for f in avoid for w in FEARS.get(f, []))]
    fits = [s for s in ok if s["bg"] == bg and bg] or [s for s in ok if not s["bg"]] or ok
    return (rng or random).choice(fits)[lang]
