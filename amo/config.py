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
    # Already on this Mac (8-bit Qwen3-ASR-1.7B); falls back to HF repo id if missing.
    asr: str = _env(
        "LOCAL_ASR",
        str(Path.home() / ".OminiX/models/qwen3-asr-1.7b")
        if (Path.home() / ".OminiX/models/qwen3-asr-1.7b").exists()
        else "mlx-community/Qwen3-ASR-0.6B-8bit",
    )
    tts: str = _env("LOCAL_TTS", "mlx-community/Qwen3-TTS-12Hz-1.7B-CustomVoice-4bit")  # chat: fastest
    tts_med: str = _env("LOCAL_TTS_MED", "mlx-community/Qwen3-TTS-12Hz-1.7B-CustomVoice-8bit")  # meditation: steadier pace
    tts_voice: str = _env("LOCAL_TTS_VOICE", "Vivian")


@dataclass
class OnlineModels:
    api_key: str = _env("DASHSCOPE_API_KEY", "")
    region: str = _env("DASHSCOPE_REGION", "cn")  # cn (Beijing) | intl (Singapore)
    llm_chat: str = _env("ONLINE_LLM_CHAT", "qwen3.8-flash")
    llm_long: str = _env("ONLINE_LLM_LONG", "qwen3.7-plus")
    asr: str = _env("ONLINE_ASR", "qwen3-asr-flash")
    tts: str = _env("ONLINE_TTS", "qwen3-tts-flash")
    tts_voice: str = _env("ONLINE_TTS_VOICE", "Serena")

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
    asr_resource: str = _env("VOLC_ASR_RESOURCE", "volc.bigasr.auc_turbo")
    tts_resource: str = _env("VOLC_TTS_RESOURCE", "seed-tts-2.0")
    tts_voice: str = _env("VOLC_TTS_VOICE", "zh_female_vv_uranus_bigtts")


@dataclass
class Settings:
    local: LocalModels = field(default_factory=LocalModels)
    online: OnlineModels = field(default_factory=OnlineModels)
    volc: VolcModels = field(default_factory=VolcModels)
    db_path: Path = ROOT / "data" / "amo.db"
    # Voice styles (natural-language instructions for instruct-capable TTS)
    chat_style: str = _env(
        "CHAT_STYLE",
        "Speak warmly and gently, like a caring friend at bedtime, at a relaxed pace.",
    )
    meditation_style: str = _env(
        "MEDITATION_STYLE",
        "Speak softly and calmly, in a gentle, soothing tone, like a bedtime meditation guide.",
    )


SETTINGS = Settings()
