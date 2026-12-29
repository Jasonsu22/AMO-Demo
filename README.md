# AMO 睡眠抱枕 — Voice Demo

Demo of the two voice features from the Feishu doc "AMO 睡眠抱枕 Demo 方案":

1. **Bedtime chat + morning diary (语音交互 + 每日复盘日记):** bilingual (中文 / English / mixed) voice chat. Every turn is logged to SQLite, and an LLM writes the diary for that night.
2. **Meditation guidance (冥想引导语):** one sentence about how you feel becomes a personal session. The method is chosen from research notes to suit your state, a calm voice reads it slowly, breathing cues run on a clock, and it ends in quiet background sound. See [How meditations are made](#how-meditations-are-made).

Talking is always live and hands-free. There are three engines, each with its own voices:

| Engine | Live talk | Meditation and diary |
|---|---|---|
| 豆包 Doubao | realtime voice 3.0 (Seeduplex), full duplex | doubao-seed-2.1-pro, seed-tts-2.0 |
| 阿里云 Aliyun | qwen-audio-4.0-realtime-preview, full duplex, murmurs along | qwen4-max, qwen-audio-3.1-tts-flash |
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
| Front end | `server/static/` (`homes/*.html`, `core.js`, `kit.js`) | The app in your browser: screens, microphone, mixing voice and music. See [The front end](#the-front-end) |
| Back end | `server/app.py`, `server/companion.py`, `amo/` | Talks to Doubao, Aliyun or the local models, and saves chats and diaries in `data/amo.db` |

The page and the server talk only on your own computer: live calls over `/ws/live`, everything else over `/api/...`. Keys stay in `.env` on the server side and never reach the page.

Open **http://localhost:8765**. Wait for `[warm] local models ready` in the terminal before your first local call. Stop the demo with **Ctrl+C**. If you only use online engines, start it like this to save about 6 GB of memory:

```bash
AMO_NO_WARM=1 .venv/bin/python -m uvicorn server.app:app --port 8765
```

### 5. Use the app

http://localhost:8765 opens the original front end (`index.html`). The other designs are at http://localhost:8765/styles: tap **就用这个** on one to make it the start page in this browser.

1. **Meditation (冥想):** write or say one sentence, or nothing at all, choose how long, which background sound and whose voice, and start. The music plays at once; the voice joins after about 10 to 20 seconds. In the player you can change the sound and its volume, go back 15 seconds, save it, or ask for a shorter, longer or slower one.
2. **Call (通话):** allow the microphone and just talk: there is no button to hold, and you can interrupt at any time. Afterwards the words are in the chat (打字聊聊), where you can also type, and turn the talk into a meditation.
3. **Only sound (只听声音):** one music, one sound of nature, or both, for 15, 30 or 60 minutes or until you stop it.
4. **Diary (日记):** turns tonight's talk into a diary entry.

The page turns dark by itself from 20:00 to 6:00 (设置). The sound plays on with the phone locked.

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

Then tap **把刚才说的，做成一段冥想** for a meditation written from that conversation, and open **睡前日记** to turn the night into a diary entry.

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

## How meditations are made

```
one sentence ─► choose a method ─► write ─► check ─► read aloud ─► time and mix
               knowledge/          two calls  banned    a paragraph   quiet after each line
               meditation/         at once    phrases,  at a time     by its kind, growing
               cards.json                     worries   and slowly    towards sleep
```

- **Knowledge** (`knowledge/meditation/`): about 100 sources on sleep meditation, voice and script writing, distilled into `research/science.md` and `research/craft.md` and from there into the cards. `amo/knowledge.py` looks up the card: a busy mind gets one detailed scene, an anxious one sounds and touch before breath, a tense body gentle tension and release, and so on. To teach Amo something new, edit `cards.json`; no code is needed.
- **Writing** (`amo/session.py`): one method per session, a word budget for the length, no promises, no clichés, the worry mentioned once and then left alone. Someone who types that they are driving gets no meditation.
- **Voice** (`amo/reading.py`): the voice keeps its natural speed; the calm comes from pauses of 2 to 3.5 seconds between sentences and longer ones between paragraphs. Even volume, softer towards the end. Every voice has its own speed setting, measured by `scripts/calibrate_reading.py`; run it again after changing voices.
- **Timing** (`pace` in `core.js`): only the quiet is stretched to reach the chosen length. Breathing in and out takes 3.5 to 6 seconds, never held, and is left out for beginners and anxious listeners.
- **Mix** (`bake` in `core.js`): the browser makes one WAV file from the paragraphs and the background, which stays 13 to 17 dB below the voice and dips a little while it speaks. The opening is written and voiced first, so that the voice can begin while the rest is still being made.

It is a relaxation aid, not a treatment. The match between a state of mind and a method is our own reading of the research.

## The front end

Plain HTML, no build step and no libraries. All front ends share one engine and differ only in how they look and work:

| File in `server/static/` | What it is |
|---|---|
| `core.js` | The engine: making and mixing meditations, sounds, calls, dictation, chat, diary, library. No looks |
| `kit.js` | Drawing, pages, sheets, and what `data-do="…"` on a button means |
| `homes/*.html` | Nine home pages to choose from, one file each, with their pictures in a folder of the same name. So far they have the home page, the first minutes of listening and the panels for sound and voice; the other pages follow once one is chosen |
| `homes.html` | The page at `/styles` that shows them side by side; `homes/shots/` holds its pictures |
| `styles/*.html` | Six earlier, plain styles with all pages, one file each: a set of functions that return HTML, and a style sheet |
| `index.html`, `connect.*`, `look.*` | The earlier front end from the designer's V5 file, still there as "蘑菇" (`/s/classic`) |

Your choice is kept in a cookie. To set the style that new visitors see, put for example `AMO_STYLE=lantern` in `.env`. To add one, copy a file, change it, and add its name to the list in `homes.html`.

The pictures of the home pages were made with Aliyun's image models (wan2.7-image, qwen-image-3.0); everything that moves is code.

The earliest page, which shows the pillow's airbag moving with the meditation, is at http://localhost:8765/pillow.

## XiaoZhi (小智)

The fourth engine for calls is [XiaoZhi](https://xiaozhi.me), the cloud service made for small voice boxes. Amo is a device of its own in your account (`amo/xiaozhi.py`). Besides talking, XiaoZhi can act in Amo: start a meditation, play a sound, write the diary, hang up (`TOOLS`). It cannot read out a finished script, so Doubao writes and reads the meditations, in its voice 小何, which sounds the same as XiaoZhi's usual voice. If you choose another voice at xiaozhi.me, change `read` of 小智 in `amo/voices.py`.

1. `brew install opus`
2. Open http://localhost:8765/xiaozhi and type the six digits in at xiaozhi.me. Paste the character text from that page there and choose a voice.
3. In Amo choose the voice **小智**, then **和 Amo 通话**.

The identity is in `data/xiaozhi.json` (not in git, only on this computer), so the online copy offers XiaoZhi only if you give it an identity of its own: run `.venv/bin/python scripts/xiaozhi_online.py`, type the code in at xiaozhi.me, and paste the line it copies into the environment variables of the online copy. One device holds one call at a time, so there a second caller is told to wait. Everybody who can open the online copy then talks through your XiaoZhi account; remove that device at xiaozhi.me to end it.

## Background sounds

All of them are written in code, without samples or downloads, so they are free to use. `scripts/bgm/synth.py` is a small studio in numpy (strings, pipes, bowls, felt piano, choirs, rooms, loops without a seam); the pieces are in `keys.py`, `plucked.py` and `nature.py` next to it. To change or add one, edit its function and render it:

```bash
.venv/bin/python scripts/bgm/keys.py moonlight
```

This writes `assets/bgm/moonlight.m4a` and its entry in `catalog.json`, which the app's list is made from. Rendering needs `ffmpeg`. The `scene` of an entry picks a matching place for the meditation (`scenes` in `cards.json`), for example a night train under the train sound.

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
  knowledge.py    chooses the meditation method and scene from knowledge/meditation/cards.json
  session.py      plans, writes and checks a meditation, and sets the quiet between lines
  reading.py      reads it aloud: paragraph by paragraph, at the voice's natural speed and an even volume
  meditation.py   the earlier meditation with the airbag (/pillow)
  guidance.py     the app's answers → a session; typed chat
  diary.py        night's turns → diary JSON
  live.py         live talk session (Doubao realtime voice, 20 ms pacing, interruption)
  live_aliyun.py  live talk with Aliyun Qwen-Audio-Live
  xiaozhi.py      live talk with XiaoZhi: its device, Opus sound, and the tools it can use
  live_local.py   live talk with local engines (drafts replies during pauses, interruption)
  voices.py       the voices users can choose from
  turns.py        voice detection, end-of-turn, recognising our own echo (CPU)
  net.py          reused Volcengine connections
  store.py        SQLite: sessions, turns, diaries
  prompts.py      all prompts
server/
  app.py          live calls (/ws/live) and the pillow meditation (/ws)
  companion.py    the app's other routes: scripts, speech, dictation, typed chat
  static/core.js      the app's engine in the browser; kit.js draws the pages
  static/homes/       home pages to choose from, one HTML file each; homes.html shows them side by side
  static/styles/      six earlier styles
  static/index.html   the earlier front end (V5 design), with connect.* and look.*
  static/pillow.html  the earliest page
knowledge/meditation/  research notes with sources, and the cards made from them
tests/            live-talk tests: stand-in Doubao and Aliyun servers, local turn taking and echo (no key, no GPU)
assets/           background sounds (bgm/), voice previews, fallback meditation scripts (zh/en)
scripts/bgm/      the background sounds as code
PLAN.md           research + plan
```

## Next steps (hardware)

Port to the real ESP32-S3: run xiaozhi-esp32-server and add our engines as custom providers, or point the firmware's OTA/WebSocket at a thin adapter around `amo.pipeline`. See PLAN.md §1.
