"""Build engine stacks by name. A stack spec is either a preset name or per-stage picks:

    "local" | "aliyun" | "volc"
    "asr=local,llm=volc,tts=aliyun"      (mix-and-match)

Providers are created once and reused (local models stay loaded)."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

PRESETS = ("local", "aliyun", "volc")


@dataclass
class Stack:
    label: str
    asr: object
    llm: object
    tts: object
    med_tts: object = None  # voice engine for meditation (defaults to tts)

    def __post_init__(self):
        self.med_tts = self.med_tts or self.tts


@lru_cache(maxsize=None)
def get_asr(vendor: str):
    if vendor == "local":
        from .providers.local import LocalASR
        return LocalASR()
    if vendor == "aliyun":
        from .providers.aliyun import AliyunASR
        return AliyunASR()
    if vendor == "volc":
        from .providers.volc import VolcASR
        return VolcASR()
    raise ValueError(f"unknown ASR vendor {vendor}")


@lru_cache(maxsize=None)
def get_llm(vendor: str):
    if vendor == "local":
        from .providers.local import LocalLLM
        return LocalLLM()
    if vendor == "aliyun":
        from .providers.aliyun import AliyunLLM
        return AliyunLLM()
    if vendor == "volc":
        from .providers.volc import VolcLLM
        return VolcLLM()
    raise ValueError(f"unknown LLM vendor {vendor}")


@lru_cache(maxsize=None)
def get_tts(vendor: str):
    if vendor == "local":
        from .providers.local import LocalTTS
        return LocalTTS()
    if vendor == "local-med":
        from .config import SETTINGS
        from .providers.local import LocalTTS
        return LocalTTS(model=SETTINGS.local.tts_med)
    if vendor == "aliyun":
        from .providers.aliyun import AliyunTTS
        return AliyunTTS()
    if vendor == "volc":
        from .providers.volc import VolcTTS
        return VolcTTS()
    raise ValueError(f"unknown TTS vendor {vendor}")


def parse(spec: str) -> dict[str, str]:
    spec = spec.strip()
    if spec in PRESETS:
        return {"asr": spec, "llm": spec, "tts": spec}
    picks = dict(p.split("=", 1) for p in spec.split(",") if "=" in p)
    for k in ("asr", "llm", "tts"):
        picks.setdefault(k, "local")
    return picks


def build_voice(engine: str, voice: str | None, reading: bool = False) -> Stack:
    """The engines behind a live choice (doubao | aliyun | local), speaking in the chosen voice.
    `reading` prepares the meditation voice, which for local is a separate 3 GB model."""
    from .voices import pick

    if engine == "xiaozhi":  # it can only talk
        engine, voice = "doubao", pick("xiaozhi", None).read
    v = pick(engine, voice)
    s = build("volc" if engine == "doubao" else engine)
    if engine == "local":
        if reading:
            return Stack(s.label, s.asr, s.llm, s.tts, s.med_tts.with_voice(v.id))
        return Stack(s.label, s.asr, s.llm, s.tts.with_voice(v.id))
    if engine == "aliyun":
        from .providers.aliyun import AliyunTTS
        return Stack(s.label, s.asr, s.llm, AliyunTTS(voice=v.read))
    from .providers.volc import VolcTTS
    return Stack(s.label, s.asr, s.llm, VolcTTS(voice=v.id))


def build(spec: str) -> Stack:
    p = parse(spec)
    label = p["asr"] if len(set(p.values())) == 1 else f"asr={p['asr']},llm={p['llm']},tts={p['tts']}"
    med = get_tts("local-med") if p["tts"] == "local" else get_tts(p["tts"])
    return Stack(label, get_asr(p["asr"]), get_llm(p["llm"]), get_tts(p["tts"]), med)


def available() -> dict[str, bool]:
    """Which vendors have credentials configured."""
    from .config import SETTINGS
    return {
        "local": True,
        "aliyun": bool(SETTINGS.online.api_key),
        "volc": bool(SETTINGS.volc.ark_api_key and (SETTINGS.volc.speech_api_key or SETTINGS.volc.speech_access_key)),
    }
