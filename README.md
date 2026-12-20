# AMO 睡眠抱枕 — Voice Demo

Demo of the two voice features from the Feishu doc "AMO 睡眠抱枕 Demo 方案":

1. **Bedtime chat + morning diary (语音交互 + 每日复盘日记):** bilingual (中文 / English / mixed) voice chat. Every turn is logged to SQLite, and an LLM writes the diary for that night.
2. **Meditation guidance (冥想引导语):** a script personalised from tonight's chat and spoken in a calm voice. Breathing cues are timed to the airbag rhythm (inhale 4 s, exhale 6 s, gradually slowing), with background music and a fade-out at the end.

There are three swappable engine stacks, and an A/B(/C) benchmark compares them:

| Stack | ASR | LLM | TTS |
|---|---|---|---|
| `local` (this Mac, MLX) | Qwen3-ASR 0.6B 8-bit | Qwen3.5-4B 4-bit | Qwen3-TTS 1.7B CustomVoice 4-bit, voice Vivian |
| `aliyun` (Bailian / DashScope) | qwen3-asr-flash | qwen3.8-flash / qwen3.7-plus | qwen3-tts-flash, voice Serena |
| `volc` (Volcengine) | 流式语音识别 2.0 (seedasr) | doubao-seed-2.1-lite / pro | seed-tts-2.0, voice vv |

You can also mix vendors per stage, e.g. `asr=volc,llm=aliyun,tts=local`.

## Setup

```bash
cd ~/Projects/AMO-Pillow-Voice
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python mlx-lm mlx-audio fastapi "uvicorn[standard]" dashscope openai jiwer soundfile numpy python-dotenv httpx websockets onnxruntime transformers
cp .env.example .env      # then add your API keys (Aliyun, Volcengine)
.venv/bin/python scripts/make_music.py
```

The local models download on first use, about 6.5 GB in total.

## Run the demo

```bash
.venv/bin/python -m uvicorn server.app:app --port 8765
```

Open http://localhost:8765:

- Pick the engines at the top.
- Hold the button, or hold **Space**, to talk. You can also type.
- **Meditation:** pick a length and press Start. The circle shows what the airbag would do.
- **Diary:** writes the diary for tonight's conversation.

- **实时通话 Live:** hands-free talk. Tap the orb to start, just talk, and interrupt any time. It hangs up after 3 minutes of silence. Both sides are saved for the meditation and the diary. Use it on `localhost` (browsers block the mic on plain http elsewhere). Three engines:
  - **豆包 Doubao:** realtime voice 3.0 (Seeduplex), truly full duplex. Needs `VOLC_SPEECH_API_KEY` and the 端到端实时语音 service activated.
  - **阿里云 Aliyun:** Qwen-Audio-Live (`qwen-audio-4.0-realtime-preview`, voice 知夏), truly full duplex; it murmurs along while you talk. Needs `DASHSCOPE_API_KEY`; billed per second of call, silence included.
  - **本地 Local:** our local models with automatic turn taking; offline and free. The reply is drafted while you pause and spoken once the pause is long enough.

Under each push-to-talk reply you'll see:
- **server 1st audio**: from end of speech to the first audio sample on the server.
- **felt**: what the browser actually experienced.

You can also write the diary from the command line, e.g. as a morning cron job:

```bash
.venv/bin/python -m amo.diary --stack volc
```

## A/B benchmark

```bash
.venv/bin/python bench/make_testset.py                 # 15 test utterances (zh/en/mixed, macOS voices)
.venv/bin/python bench/run_ab.py                       # every stack with credentials
.venv/bin/python bench/run_ab.py --stacks local,volc --sections asr,tts
```

Each run writes `bench/results/<time>/`:

- `report.md`: all metrics side by side, sample replies and ASR transcripts.
- `listen.html`: a blind listening test. Clips are shuffled and the engine names hidden; the page tallies votes. Open it at http://localhost:8765/results/latest/listen.html.
- `results.json`: the raw numbers.

What it measures:

| Section | Metrics |
|---|---|
| e2e | end of user speech → first reply audio (target < 1.5 s); share of turns under 1.5 s |
| asr | CER for zh and mixed, WER for en; latency |
| llm | first-token latency, reply length, language match, markdown/emoji leakage |
| tts | first-audio latency, real-time factor (RTF), intelligibility (each clip re-transcribed by the same local ASR), speaking rate |
| med | meditation phase generation time, usable lines, fallback rate; sample renders |
| judge | every available online LLM scores every stack's replies blind (warmth, fit, language, spoken) |

For a more honest ASR test, replace the generated `bench/audio/*.wav` with real recordings from teammates (keep the file names) and update `bench/testset.json`.

## Layout

```
amo/
  config.py       model names / keys (.env)
  providers/      local.py (MLX), aliyun.py, volc.py — same interface
  registry.py     build stacks ("local", "aliyun", "volc", or per-stage mix)
  pipeline.py     ASR → streaming LLM → sentence split → streaming TTS, timed
  meditation.py   phased script generation, breath template, renderer, mixdown, fallback
  diary.py        night's turns → diary JSON
  live.py         live talk session (Doubao realtime voice, 20 ms pacing, interruption)
  live_aliyun.py  live talk with Aliyun Qwen-Audio-Live
  live_local.py   live talk with local engines (drafts replies during pauses, interruption)
  turns.py        voice detection, end-of-turn, recognising our own echo (CPU)
  net.py          reused Volcengine connections
  store.py        SQLite: sessions, turns, diaries
  prompts.py      all prompts
server/           FastAPI + WebSocket demo (the web page acts as the pillow)
bench/            test set, A/B runner, blind listening template
tests/            live-talk tests: stand-in Doubao and Aliyun servers, local turn taking and echo (no key, no GPU)
assets/           fallback meditation scripts (zh/en), generated ambient music
PLAN.md           research + plan
```

## Next steps (hardware)

Port to the real ESP32-S3: run xiaozhi-esp32-server and add our engines as custom providers, or point the firmware's OTA/WebSocket at a thin adapter around `amo.pipeline`. See PLAN.md §1.
