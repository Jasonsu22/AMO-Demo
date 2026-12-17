# AMO 睡眠抱枕 — Voice Demo Plan (Feature 1 + Feature 2)

Scope from the Feishu doc "AMO 睡眠抱枕 Demo 方案" (modified Dec 14):

- **Feature 1, voice chat and daily diary (语音交互 + 每日复盘日记):** ESP32-S3 records the user's voice. The cloud runs ASR → LLM → TTS. Every turn is stored. Next morning an LLM writes a diary that is pushed to the mini-program. Target: first audio in under 1.5 s, started by a button or a wake word, in a gentle companion style.
- **Feature 2, meditation guidance (冥想引导语):** the LLM writes a guided meditation from tonight's chat, and TTS reads it in a calm voice. Background music plays locally. Pre-recorded generic scripts are used if the network is down. Each session is 8–15 min, slow and paced to the airbag "breathing".
- **New requirement:** the voice must speak both **Chinese and English**, including mixed sentences.
- **Two approaches:** (A) online APIs, (B) local open-source models on the Mac (M5, 24 GB).

The decision due at the **Dec 21 team meeting**, "self-host the voice models or call an API" (语音模型自部署还是调 API), is what this plan answers.

---

## 1. What we reuse from xiaozhi (小智)

| Repo | Use |
|---|---|
| `78/xiaozhi-esp32` (MIT) | Firmware for the pillow's ESP32-S3. Set the OTA URL to our own server (`http://<mac-ip>:8003/xiaozhi/ota/`) instead of the vendor cloud. |
| `xinnan-tech/xiaozhi-esp32-server` (MIT, Python) | **Our backend base.** It already has the device protocol (WebSocket, Opus 16 kHz up / 24 kHz down), Silero VAD, a pluggable ASR/LLM/TTS chain, and streaming TTS that cuts the reply into sentences. Adding a provider means adding one file. |
| `main/digital-human` web page, or `py-xiaozhi` | **Lets us demo on the Mac with no hardware.** A browser or desktop client acts as the pillow. |
| Server `plugins_func` (`play_music.py` pattern) | Where the `start_meditation` plugin goes. |

Already supported by the server:

- Local: SenseVoice ASR (zh/en), Ollama and LM Studio LLMs, the `custom` HTTP TTS.
- Online: Aliyun Bailian (ASR, Qwen through the OpenAI-compatible endpoint, CosyVoice streaming), Doubao, Edge TTS, MiniMax.

**Gaps we build ourselves:**

1. Saving each turn to a DB. Server-only mode keeps chat in memory, and the manager stack, which needs Java + MySQL + Redis, is too heavy for us. We add a small hook that writes each turn to SQLite or Postgres.
2. A morning diary job and the push to the mini-program.
3. A meditation engine: a script format with pause and breath tags, a scheduler that adds the silences, and background music mixed on the server.
4. A local Qwen3-TTS / Qwen3-ASR provider (MLX).

**Risks:**

- The project changes every day, so we pin a commit.
- The firmware needs ESP-IDF 6.x.
- The server says it is not security-audited, so it is fine for the demo but not for production.
- The official free server forbids commercial use, so we self-host.

## 2. Approach A: online APIs (one Aliyun Bailian / DashScope key)

| Stage | Chat (Feature 1) | Meditation (Feature 2) |
|---|---|---|
| ASR | `fun-asr-realtime`, streaming, recommended by Aliyun for mixed zh/en, ~¥1.2/h | – |
| LLM | `qwen3.8-flash` or `qwen3.7-flash`, thinking off, streamed | `qwen3.7-plus` writes the script and the diary |
| TTS | `qwen-audio-3.1-tts-flash`, streaming, with an instruction such as "soft, slow, gentle" | The same voice, or `cosyvoice-v3.5`. SSML `<break>` (max 10 s) and `rate` 0.5–2. We add longer silences ourselves. |
| One voice for zh and en | Clone or design **one** voice (CosyVoice v3.5 or qwen-audio-3.1) and use it for both features | |

- Estimated first audio: about 1.0–1.2 s (ASR end ~0.3 s + first LLM sentence ~0.4 s + first TTS chunk ~0.2 s). This still needs to be measured.
- Optional "fast mode" to compare: `qwen3.8-omni-flash-realtime`, which goes speech to speech. We keep the separate ASR → LLM → TTS chain as the main path because it gives us transcripts for the diary and exact control over meditation pacing.
- Fallbacks: Volcengine Doubao (ASR, LLM and TTS 2.0) inside China. International: the Aliyun Singapore endpoint, or OpenAI plus ElevenLabs.
- Cost at 10–20 testers is a few hundred ¥ per month, which matches the doc.

## 3. Approach B: local models on the Mac (tested on this M5)

| Stage | Model | Size | Status |
|---|---|---|---|
| VAD | silero-vad | ~2 MB | from the xiaozhi server |
| ASR | `mlx-community/Qwen3-ASR-0.6B-8bit` (zh/en code-switch). Light fallback: SenseVoice-Small (sherpa-onnx, ~230 MB) | 1.0 GB | to test |
| LLM | `mlx-community/Qwen3.5-4B-MLX-4bit` via `mlx_lm.server` (OpenAI-compatible) | 3.1 GB | **tested ✅** |
| TTS | `mlx-community/Qwen3-TTS-12Hz-1.7B-CustomVoice-4bit`, voice `Vivian`, `--instruct` for a calm, slow style | 2.3 GB | **tested ✅** |

**Measured results on this Mac** (`local/bench_llm.py`; samples are in `out/tts/`):

- **Qwen3.5-4B:** about **110 ms to the first token** and about **42 tok/s**, using 2.7 GB of memory. Chinese, English and mixed replies are warm and short. A 3-minute meditation script in zh or en takes about 12 s, and it follows the `[pause 4s]` markers.
  - Thinking must be **off** (`enable_thinking=False`).
  - The first call takes about 3.6 s to warm up, so the server must load the model once at startup.
- **Qwen3-TTS 1.7B:** **faster than real time**. 17.7 s of Chinese audio took 11 s, 13.2 s of English took 5 s, and 8 s of mixed speech took 3 s. The `instruct` style produces natural 0.7–1.5 s pauses between phrases. *Listen to `out/tts/q3_*.wav` to judge the voice.*
- Estimated first audio for chat: about 1.0–1.5 s, which is borderline. Qwen3-TTS has to stream by sentence, so the first sentence must be kept short.
- New disk use: about 6.5 GB.

## 4. How the two features run (the same for A and B)

```
Pillow (ESP32-S3 / web simulator) ──Opus/WebSocket──► xiaozhi-server (on the Mac)
   VAD → ASR → LLM (companion prompt, zh/en) → TTS ─► audio back
                     │
                     └─► conversation DB (session_id, ts, role, lang, text)
Morning job (8:00): yesterday's turns → LLM (qwen-plus / local 4B) → diary JSON → mini-program API
Meditation: user says "我想睡了 / I'm ready to sleep" → start_meditation plugin
   → LLM writes a script from tonight's chat (JSON segments: text, breath phase, pause)
   → TTS each segment → scheduler adds silences to match the breath rhythm (inhale 4 s / exhale 6 s)
     + mixes in background music, then fades out → hands off to the airbag / sleep-detection stage
```

The meditation script format, written by the LLM and checked before use:

```json
{"lang":"zh","segments":[{"text":"慢慢地吸气……","breath":"inhale","pause_after_s":4},
                         {"text":"然后轻轻地呼出。","breath":"exhale","pause_after_s":6}]}
```

Why this design:

- The whole script is generated ahead and buffered, so the long pauses never stall playback. Speech generation is only needed for the first segment before playback starts.
- `breath` events can later drive the airbag pump.
- If the network or LLM fails, the engine plays pre-recorded generic scripts (预录通用引导语兜底).

## 5. Build plan for this repo

| Step | Deliverable | Time |
|---|---|---|
| 1 | `local/`: a Qwen3-ASR test plus a latency harness that measures end of speech to first audio for zh, en and mixed speech, comparing A and B | 1–2 d |
| 2 | Pin and run xiaozhi-esp32-server from source on the Mac. Talk to it from the browser `digital-human` client using the online Bailian providers (approach A) | 1–2 d |
| 3 | Add local providers: `mlx_lm.server` through the `openai` LLM type, plus a Qwen3-TTS provider via the `mlx_audio.server` `/v1/audio/speech` endpoint or a custom file (approach B). Use a config switch `MODE=online/local` | 2 d |
| 4 | A conversation-logging hook into SQLite, and `diary.py` that builds the morning diary JSON | 1–2 d |
| 5 | The meditation engine: prompt, JSON validation, segment TTS, silence scheduler, music mixing, fade out, and pre-recorded fallback | 3–4 d |
| 6 | A side-by-side A/B listening test and latency table for the Dec 21 decision, then flash a real ESP32-S3 board | 2 d |

## 6. Open questions (need answers from Jason / the team)

1. ~~"TTA"~~ **Confirmed (Dec 16): it means TTS.** The speaking voice must handle Chinese, English and mixed sentences, in both chat and meditation.
2. **Aliyun Bailian (DashScope) API key:** does the team have one? Mainland (Beijing) or international (Singapore)? This decides which model names and prices apply.
3. **Voice:** use a stock voice (for example Vivian) for the demo, or clone one now? The doc says to use an existing voice for the first version.
4. **Hardware:** is there an ESP32-S3 xiaozhi board on hand yet? Until there is, we demo with the browser simulator.
5. **Mini-program:** does it exist yet? Otherwise the diary will show on a simple web page for now.
6. **Mac disk:** only about 14 GB is free. The local approach needs about 7 GB more for ASR and an optional 9B model.
