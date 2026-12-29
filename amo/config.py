"""Settings, read from environment / .env. One place for every model name."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default) or default


@dataclass
class LocalModels:
    llm: str = _env("LOCAL_LLM", "mlx-community/Qwen3.5-4B-MLX-4bit")
    # 0.6B matched the 1.7B on our test set, is 2x faster and 1.3 GB lighter.
    asr: str = _env("LOCAL_ASR", "mlx-community/Qwen3-ASR-0.6B-8bit")
    # Memory (GB) macOS must not page out; without it the first turn after idle stutters.
    wired_gb: float = float(_env("LOCAL_WIRED_GB", "12"))
    tts: str = _env("LOCAL_TTS", "mlx-community/Qwen3-TTS-12Hz-1.7B-CustomVoice-4bit")  # chat: fastest
    tts_med: str = _env("LOCAL_TTS_MED", "mlx-community/Qwen3-TTS-12Hz-1.7B-CustomVoice-8bit")  # meditation: steadier pace
    tts_voice: str = _env("LOCAL_TTS_VOICE", "Vivian")


@dataclass
class OnlineModels:
    api_key: str = _env("DASHSCOPE_API_KEY", "")
    region: str = _env("DASHSCOPE_REGION", "cn")  # cn (Beijing) | intl (Singapore)
    llm_chat: str = _env("ONLINE_LLM_CHAT", "qwen3.8-flash")
    llm_long: str = _env("ONLINE_LLM_LONG", "qwen4-max")
    asr: str = _env("ONLINE_ASR", "qwen3-asr-flash")
    tts: str = _env("ONLINE_TTS", "qwen-audio-3.1-tts-flash")
    tts_voice: str = _env("ONLINE_TTS_VOICE", "longanlingxin_v3.1")

    # Live talk (Qwen-Audio-Live). Aliyun recommends the workspace address
    # wss://<WorkspaceId>.cn-beijing.maas.aliyuncs.com/api-ws/v1/live; this older one needs no id.
    live_url: str = _env("ONLINE_LIVE_URL", "wss://dashscope.aliyuncs.com/api-ws/v1/realtime")
    live_model: str = _env("ONLINE_LIVE_MODEL", "qwen-audio-4.0-realtime-preview")

    @property
    def base_url(self) -> str:
        return (
            "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"
            if self.region == "intl"
            else "https://dashscope.aliyuncs.com/compatible-mode/v1"
        )

    @property
    def ws_api_url(self) -> str:
        return (
            "wss://dashscope-intl.aliyuncs.com/api-ws/v1/inference"
            if self.region == "intl"
            else "wss://dashscope.aliyuncs.com/api-ws/v1/inference"
        )

    @property
    def http_api_url(self) -> str:
        return (
            "https://dashscope-intl.aliyuncs.com/api/v1"
            if self.region == "intl"
            else "https://dashscope.aliyuncs.com/api/v1"
        )


@dataclass
class VolcModels:
    """Volcengine: Ark (Doubao LLM, OpenAI-compatible) + 豆包语音 (ASR / TTS)."""
    ark_api_key: str = _env("ARK_API_KEY", "")
    ark_base_url: str = _env("ARK_BASE_URL", "https://ark.cn-beijing.volces.com/api/v3")
    llm_chat: str = _env("VOLC_LLM_CHAT", "doubao-seed-2-1-lite-260915")
    llm_long: str = _env("VOLC_LLM_LONG", "doubao-seed-2-1-pro-260915")
    speech_api_key: str = _env("VOLC_SPEECH_API_KEY", "")
    speech_app_id: str = _env("VOLC_SPEECH_APP_ID", "")
    speech_access_key: str = _env("VOLC_SPEECH_ACCESS_KEY", "")
    asr_resource: str = _env("VOLC_ASR_RESOURCE", "volc.seedasr.sauc.duration")
    tts_resource: str = _env("VOLC_TTS_RESOURCE", "seed-tts-2.0")
    tts_voice: str = _env("VOLC_TTS_VOICE", "zh_female_vv_uranus_bigtts")
    # e.g. en0: send only Volcengine traffic around a VPN (see amo/net.py). Off by default.
    direct_iface: str = _env("VOLC_DIRECT_IFACE", "")
    # Live talk (豆包端到端实时语音 3.0 / Seeduplex, full duplex); uses speech_api_key
    live_url: str = _env("VOLC_LIVE_URL", "wss://openspeech.bytedance.com/api/v3/duplex/realtime/dialogue")
    live_model: str = _env("VOLC_LIVE_MODEL", "1.2.6.1")
    live_speed: int = int(_env("VOLC_LIVE_SPEED", "-10"))  # -50 (half speed) .. 100
    live_idle_s: float = float(_env("VOLC_LIVE_IDLE_S", "180"))  # hang up after this much silence


@dataclass
class Settings:
    local: LocalModels = field(default_factory=LocalModels)
    online: OnlineModels = field(default_factory=OnlineModels)
    volc: VolcModels = field(default_factory=VolcModels)
    db_path: Path = Path(_env("AMO_DB", str(ROOT / "data" / "amo.db")))
    # An online copy: no local models, and a password in front (server/gate.py)
    is_online: bool = _env("AMO_ONLINE", "") == "1"
    password: str = _env("AMO_PASSWORD", "")
    is_open: bool = _env("AMO_OPEN", "") == "1"  # on purpose without a password: anyone can use it at the owner's cost
    xiaozhi_device: str = _env("XIAOZHI_DEVICE", "")  # online copy: made by scripts/xiaozhi_online.py; a secret
    style: str = _env("AMO_STYLE", "")  # the front end people see first: a file name in server/static/homes or styles
    # Voice styles (natural-language instructions for instruct-capable TTS)
    chat_style: str = _env(
        "CHAT_STYLE",
        "Speak warmly and gently, like a caring friend.",
    )
    meditation_style: str = _env(
        "MEDITATION_STYLE",
        "Speak softly and calmly, in a gentle, soothing tone, like a bedtime meditation guide.",
    )


SETTINGS = Settings()
