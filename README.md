# AMO 睡眠抱枕 — Voice Demo

Demo of the two voice features from the Feishu doc "AMO 睡眠抱枕 Demo 方案":

1. **Bedtime chat + morning diary (语音交互 + 每日复盘日记):** bilingual (中文 / English / mixed) voice chat. Every turn is logged to SQLite, and an LLM writes the diary for that night.
2. **Meditation guidance (冥想引导语):** a script personalised from tonight's chat and spoken in a calm voice. Breathing cues are timed to the airbag rhythm (inhale 4 s, exhale 6 s, gradually slowing), with background music and a fade-out at the end.

Talking is always live and hands-free. There are three engines, each with its own voices:

| Engine | Live talk | Meditation and diary |
|---|---|---|
| 豆包 Doubao | realtime voice 3.0 (Seeduplex), full duplex | doubao-seed-2.1-pro, seed-tts-2.0 |
| 阿里云 Aliyun | qwen-audio-4.0-realtime-preview, full duplex, murmurs along | qwen3.7-plus, qwen3-tts-flash |
| 本地 Local (this Mac, MLX) | Qwen3-ASR 0.6B + Qwen3.5-4B + Qwen3-TTS 1.7B with automatic turn taking | Qwen3.5-4B, Qwen3-TTS 1.7B 8-bit |

## Quick start

You need a Mac with Apple silicon (16 GB of memory at the very least; developed and tested on an M5 with 24 GB), about 12 GB of free disk space, and headphones for the first try. On other computers only the online engines work, and that has not been tested.

### 1. Install

```bash
brew install uv git          # if you do not have them yet; Homebrew: https://brew.sh
git clone https://github.com/Jasonsu22/AMO-Demo.git
cd AMO-Demo
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
cp .env.example .env
```

### 2. Choose your engines

You only need **one** of the three. Local needs no account, so it is the easiest way to start.

| Engine | What you need | Cost |
|---|---|---|
| 本地 Local | the models from step 3 | free, offline |
| 阿里云 Aliyun | `DASHSCOPE_API_KEY` | per second of call, silence included |
| 豆包 Doubao | `VOLC_SPEECH_API_KEY` and `ARK_API_KEY` | per use, after a free quota |

**Aliyun**

1. Open the [Bailian console](https://bailian.console.aliyun.com), region 华北2（北京）, and create an API key. The account needs credit.
2. Put it in `.env` after `DASHSCOPE_API_KEY=`.

**Doubao** (two different keys; they are not interchangeable)

1. In the [speech console](https://console.volcengine.com/speech/new/setting/activate) activate **端到端实时语音** (calls) and **语音合成2.0** (meditation). Both are pay per use; you do not have to buy a package.
2. Create a key on the [speech key page](https://console.volcengine.com/speech/new/setting/apikeys), copy it, then run the line below. It checks the key and saves it as `VOLC_SPEECH_API_KEY`:
   ```bash
   .venv/bin/python scripts/set_speech_key.py --clipboard
   ```
3. For the meditation and the diary, open the [Ark console](https://console.volcengine.com/ark), activate **Doubao-Seed-2.1-pro** under 开通管理, create a key under API Key 管理, and put it in `.env` after `ARK_API_KEY=`. A new activation can take a few minutes to work every time.

Never commit `.env` or paste keys into a chat. Git already ignores the file.

### 3. Download the models

```bash
.venv/bin/python scripts/download_models.py                  # all local models, about 9 GB
.venv/bin/python scripts/download_models.py --online-only    # only online engines: about 10 MB
```

| Model | Job | Size |
|---|---|---|
| Qwen3-ASR 0.6B (8-bit) | hearing | 1.0 GB |
| Qwen3.5-4B (4-bit) | thinking | 2.9 GB |
| Qwen3-TTS 1.7B (4-bit) | voice in calls | 2.2 GB |
| Qwen3-TTS 1.7B (8-bit) | voice in the meditation | 2.9 GB |
| Silero VAD, Smart Turn | noticing when you speak and stop | 10 MB |

They are stored in `~/.cache/huggingface`. If Hugging Face is slow or blocked, put `HF_ENDPOINT=https://hf-mirror.com` (a third-party mirror) in front of the command. To use other models, change the `LOCAL_...` lines in `.env`.

### 4. Run

One command starts everything. There is no separate front end to build or start: the Python server (the back end) also serves the web page (the front end).

```bash
.venv/bin/python -m uvicorn server.app:app --port 8765
```

| Part | Where | What it does |
|---|---|---|
| Front end | `server/static/` (`index.html`, `connect.js`, `connect.css`) | The app in your browser: screens, microphone, playing the voice |
| Back end | `server/app.py`, `server/companion.py`, `amo/` | Talks to Doubao, Aliyun or the local models, and saves chats and diaries in `data/amo.db` |

The page and the server talk only on your own computer: live calls over `/ws/live`, everything else over `/api/...`. Keys stay in `.env` on the server side and never reach the page.

Open **http://localhost:8765**. Wait for `[warm] local models ready` in the terminal before your first local call. Stop the demo with **Ctrl+C**. If you only use online engines, start it like this to save about 6 GB of memory:

```bash
AMO_NO_WARM=1 .venv/bin/python -m uvicorn server.app:app --port 8765
```

### 5. Use the app

1. Tap **进入 Amo**, then the voice button at the top right (豆包 · Vivi). Pick an engine, listen with ▶, and tap the voice you like.
2. **和Amo通话** starts a live call. Allow the microphone and just talk: there is no button to hold, and you can interrupt at any time. The words appear on screen, and after the call they are in **和Amo聊聊**, where you can also type.
3. **生成我的引导语** asks a few questions and makes a meditation from your answers and tonight's chat. It starts playing while the rest is still being made.
4. **我的 → 睡前日记** turns the night into a diary entry.

### If something does not work

| Problem | Try |
|---|---|
| The call does not start | Allow the microphone for `localhost` in the browser and in macOS System Settings → Privacy & Security → Microphone. Use `http://localhost:8765`, not an IP address. |
| An old page or missing buttons | Reload with Cmd+Shift+R. |
| An engine is faded | Its key is missing in `.env`. Restart the demo after changing `.env`. |
| Doubao: "Invalid X-Api-Key" | That is the Ark key. Calls need the key from the *speech* console. |
| Doubao: "has not activated the model" | Activate it under 开通管理, then wait a few minutes. |
| Aliyun: "Access denied … good standing" | The account is out of credit. |
| Online replies are slow | A VPN far from China adds a lot. Turn it off for a moment, or see `VOLC_DIRECT_IFACE` in `.env.example`. |
| Local is slow or stutters | Plug in the charger, turn off Low Power Mode, and close big apps. |
| It interrupts itself | Use headphones or turn the speakers down. |
| "address already in use" | The demo is already running, or use another `--port`. |

## Online copy (GitHub Codespaces)

GitHub Pages cannot run Amo, because it only serves static files. A private codespace can: it runs the server on GitHub with Doubao and Aliyun, without the local models. From the `online` branch, with the keys in `.env` and the [GitHub CLI](https://cli.github.com) signed in:

```bash
.venv/bin/python scripts/setup_codespace.py
```

It copies the keys into GitHub's encrypted Codespaces secrets, creates the codespace and prints the address and password. The address also asks for your GitHub sign-in, because the port is private.

- **It sleeps** after an hour without activity, and after 12 hours in any case. Wake it at [github.com/codespaces](https://github.com/codespaces), then open the address again.
- **From a phone:** open `https://<codespace name>.github.dev` (or tap AMO in the list), wait until it has loaded, then open the address.
- **Share it:** create an empty file `data/public` in the codespace, and every start makes the link public. The password still protects it, but everyone who has it shares the same chats and diaries. Without the file the link is private after each start.
- **Free use:** 60 hours a month on this machine size (120 core hours) and 15 GB of storage. Doubao and Aliyun charge their own usage as always.
- **Its data is separate.** Chats and diaries stay in the codespace, and GitHub deletes a codespace that has been stopped for 30 days.
- **Render:** the demo at https://amo-demo.onrender.com is a free Render web service on the `online` branch, and updates itself after each push. Build: `pip install -r requirements-online.txt && python scripts/download_models.py --online-only`. Start: `uvicorn server.app:app --host 0.0.0.0 --port $PORT`. Health check: `/healthz`. It sleeps after 15 quiet minutes, wakes when someone opens it, and forgets its chats and diaries each time. It has `AMO_OPEN=1`, so there is no password: anyone who finds it can use the API credit. Remove that variable to ask for `AMO_PASSWORD` again.
- **Elsewhere:** any server works with `AMO_ONLINE=1`, an `AMO_PASSWORD` of 12 or more characters, `requirements-online.txt` and https in front.

## What to say

There are no commands to learn. Talk about your day the way you would to a friend; Chinese, English or both in one sentence.

> **Pillow:** 我在呢。今天过得怎么样？
> **You:** 今天的 meeting 开了三个小时，好累。
> **Pillow:** 三个小时真的太长了，先让肩膀松下来。
> **You:** 我还有点担心明天的汇报。
> **Pillow:** 担心很正常。最让你放不下的是哪一部分？
> **You:** *(cutting in)* Actually, can we switch to English?
> **Pillow:** Of course. I'm right here. What's on your mind?
> **You:** I'm ready to sleep now.
> **Pillow:** Good night. Get comfortable, and let your breath slow down.

Replies are made up freshly each time, so yours will differ.

Then tap **把刚才说的，做成一段冥想** for a meditation written from that conversation, and open **我的 → 睡前日记** to turn the night into a diary entry.

## How it works

```
you talk ──► engine ──► it answers in the chosen voice        (live, hands-free)
                │
                └──► both sides are saved on this computer (data/amo.db)
                          ├──► 冥想 Meditation: a script about tonight, read in your voice
                          └──► 日记 Diary: title, mood, highlights, worries, a kind note
```

- **豆包 Doubao** and **阿里云 Aliyun** use one online model that listens while it talks. Aliyun also murmurs along ("嗯，辛苦了"). Your voice is sent to their servers in China during a call.
- **本地 Local** hears, thinks and speaks with separate models on your Mac. It prepares a reply as soon as you pause and speaks once you seem finished. Nothing leaves the computer.
- The meditation and the diary are written by the engine you have selected, from the saved text.

You can also write the diary from the command line (`local`, `aliyun` or `volc`):

```bash
.venv/bin/python -m amo.diary --stack local
```

## The app design

`server/static/index.html` is the designer's V5 file with only two lines added, which load `connect.css` and `connect.js`. For a new version, replace the file and add those two lines again. `connect.js` replaces the design's functions by name, so check it if functions were renamed.

Still for show in the design: 同频社区 (notes are only kept in your own browser), membership, and the nickname.

The earlier page, which shows the pillow's airbag moving with the meditation, is at http://localhost:8765/pillow.

## Voices

The lists are in `amo/voices.py`. After changing them, record the previews again (every voice says the same line, and the words are checked):

```bash
.venv/bin/python scripts/make_voice_previews.py local     # or doubao, aliyun
```

Recording previews needs `ffmpeg` (`brew install ffmpeg`).

## Tests

They need no keys and no GPU:

```bash
for t in tests/test_*.py; do .venv/bin/python $t; done
```

## Layout

```
amo/
  config.py       model names / keys (.env)
  providers/      local.py (MLX), aliyun.py, volc.py — same interface
  registry.py     build stacks ("local", "aliyun", "volc", or per-stage mix)
  pipeline.py     ASR → streaming LLM → sentence split → streaming TTS, timed
  meditation.py   phased script generation, breath template, renderer, mixdown, fallback
  guidance.py     meditation script from the app's questions, typed chat
  diary.py        night's turns → diary JSON
  live.py         live talk session (Doubao realtime voice, 20 ms pacing, interruption)
  live_aliyun.py  live talk with Aliyun Qwen-Audio-Live
  live_local.py   live talk with local engines (drafts replies during pauses, interruption)
  voices.py       the voices users can choose from
  turns.py        voice detection, end-of-turn, recognising our own echo (CPU)
  net.py          reused Volcengine connections
  store.py        SQLite: sessions, turns, diaries
  prompts.py      all prompts
server/
  app.py          live calls (/ws/live) and the pillow meditation (/ws)
  companion.py    the app's other routes: scripts, speech, dictation, typed chat
  static/index.html   the app design (V5), as it came from the designer
  static/connect.js   joins the design to the engines; connect.css styles what it adds
  static/pillow.html  the earlier page
tests/            live-talk tests: stand-in Doubao and Aliyun servers, local turn taking and echo (no key, no GPU)
assets/           voice previews, fallback meditation scripts (zh/en), generated ambient music
PLAN.md           research + plan
```

## Next steps (hardware)

Port to the real ESP32-S3: run xiaozhi-esp32-server and add our engines as custom providers, or point the firmware's OTA/WebSocket at a thin adapter around `amo.pipeline`. See PLAN.md §1.
