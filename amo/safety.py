"""Two things that must never slip through to a meditation: someone in danger, and someone at the wheel.

Word lists only. They are deliberately broad for danger (a care message too many does no harm) and
look for "right now" for driving (a trip tomorrow is a normal worry at bedtime). The browser has the
same danger list in connect.js (atRisk); keep both in step."""
from __future__ import annotations

import re

DANGER = re.compile(
    r"自杀|自尽|轻生|寻死|(?<!热得)(?<!笑得)(?<!馋得)(?<!困得)想死(?!你|他|她|我了)|想去死|去死算了|死了算了|不如死|死掉算|不想活|活够了|活不下去|活着没意思|活着没意义|没有活下去|"
    r"结束(我的|自己的?)?(生命|一切|这一切|自己)|了结(自己|一切)|跳楼|跳河|割腕|割自己|伤害自己|弄伤自己|自残|自伤|遗书|"
    r"(我|自己)(是|就是)个?累赘|消失了?(大家|他们|所有人|别人).{0,6}(更好|轻松)|再也不想醒|不想再醒|"
    r"suicid|kill(ing)? myself|end(ing)? my (own )?life|tak(e|ing) my (own )?life|want(ed)? to die|wanna die|"
    r"(don'?t|do not) want to (live|be alive|be here anymore|wake up)|end(ing)? it all|thinking about ending it|"
    r"wish i (was|were) dead|better off (dead|without me)|(hurt|harm|cut)(t?ing)? myself|self[- ]?harm|no reason to live", re.I)

_NOW = re.compile(
    r"(?<!不)(?<!老公)(?<!老婆)(?<!爸爸)(?<!妈妈)(?<!司机)(?<!朋友)(?<!他)(?<!她)(正|还|就|我|边|现)?在(开车|驾驶|开着车)|开着车|正开车|边开车|"
    r"开车.{0,8}(还有|还要).{0,8}(才到|到家|小时|公里)|(在|上了?)高速(公路)?(上|路上|呢|了|，|,|$)|"
    r"\bi'?m driving\b(?! me)|\bi am driving\b|\bi drive (home |to work )?(now|right now)|\bwhile (i'?m |i am )?driving\b|\bbehind the wheel\b|\bdriving (home|to work|back) (now|right now)\b|\bstuck in traffic\b", re.I)
_NOT_NOW = re.compile(r"明天|明早|后天|下周|周末|昨天|刚才?开|开完|开了一天|不会|不敢|不能|学(开)?车|考驾照|没在开|不在开|不开车|大巴|坐.{0,4}车|打车|接我|"
                      r"tomorrow|yesterday|next week|not driving|was driving|after driving|driving me|passenger|on the bus", re.I)


def in_danger(*texts: str) -> bool:
    return any(DANGER.search(t or "") for t in texts)


def at_the_wheel(text: str) -> bool:
    return bool(_NOW.search(text or "")) and not _NOT_NOW.search(text or "")
