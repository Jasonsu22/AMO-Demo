# Craft, voice and engineering notes for bedtime meditations

Collected 2026-12-25. Source ids (in brackets) are listed in `craft_sources.json`. The clinical science is in a separate file.

How to read the reliability marks
- **Official**: vendor documentation read in full on 2026-12-25. Not tested by us unless stated.
- **Study**: peer-reviewed paper.
- **Practice**: experienced teacher, professional standard or working product.
- **Blog**: one author's opinion or test. Treat numbers as starting points.
- **Ours**: read or measured in this repository, or our own arithmetic or proposal. Proposals need a listening test.

## 0. Things in our own code that these findings touch (Ours)

1. The app throws away the writer's pauses. `guidance.write_script` parses `[pause N]` but returns only the words; `pace()` in `server/static/connect.js` then spreads the remaining time evenly, the same gap after every line. This is the direct cause of "the same pause after every line".
2. `audio.compress_silence` shortens any silence over 0.8 s to 0.6 s. It will destroy SSML breaks and natural pauses inside a paragraph. Skip it, or raise `max_gap`, whenever the engine makes the pauses. Its -40 dB threshold may also clip breathy line endings.
3. `pace()` estimates 0.27 s per Chinese character (222 per minute), which is normal conversation speed (see 2.2), not meditation speed.
4. In `playLines`, with the fade option on, the background starts to fade at 55 % of the session and reaches zero as the voice ends. Sources recommend the opposite order (see 5.4).
5. The note in `amo/providers/volc.py` that 2.0 voices have no SSML is out of date (see 4.2).
6. `assets/music/ambient.wav` measures -16.7 LUFS. At the export gain of 0.18 it sits near -31.6 LUFS (see 5.2).

## 1. Writing the script

### 1.1 Invite and describe; do not order or promise
- Finding: teachers prefer noticing-phrases with an option attached over commands, stay with physical sensation words (warm, cool, heavy, light, tingling, still), and never promise a result. The teaching standard MBI-TAC also asks for plain everyday words, sensory verbs and few words, and warns against wording that makes people strive. [fargo] [mbitac-zh] [emotiv-zh] [scienceinsights]
- For us: describe or offer, then stop. Say that feeling nothing is fine too. Never state that the listener is now relaxed or asleep. Use an option word ("if you like", "maybe", 可以, 也许) in roughly one line in four, not in each line (the ratio is ours).
- Conflict to know about: MBI-TAC advises against telling people that they will relax, and against guidance slow enough to make people drowsy. It is written for waking practice. For sleep, keep the wording rules and ignore the drowsiness rule.
- Reliability: Practice (strong agreement).

### 1.2 Keep attention lightly held, then let it go
- Finding: Calm's head of sleep stories describes a slope that only goes down: no conflict, no stakes, each part calmer than the last. Too dull and worries return; too interesting and people stay awake. Headspace says a good sleepcast does not steer the listener step by step; it shows a scene, as a slow camera would. [calm-art] [cnn-sleep]
- For us: one place, one thread, no surprises. In the second half switch from instructions to description.
- Reliability: Practice.

### 1.3 Concrete, slightly unexpected detail beats stock images
- Finding: the same writers want unusual but simple nouns and verbs, several senses, and small things to notice (a sound, a change of light). Headspace hires poets and one writer visits places to collect details. [calm-art] [cnn-sleep]
- For us: ask the model for 2 or 3 small physical details tied to tonight's answers or to the bed itself (the cool side of the pillow, the weight of the quilt, a tap dripping in the next room). Give it a list of worn-out images to avoid (6.3).
- Reliability: Practice. The list of worn-out images is our judgement; no source counts them.

### 1.4 Soft words, no threatening ones
- Finding: Calm "softens" the language, dropping hard-sounding or spiky words and anything that may trigger fear. A toy called Spike became Snug. Aeroplanes, spiders and snakes are avoided. Headspace listeners rejected a balloon ride over wild animals because of heights and lions. Water and birdsong can also be wrong for some people. [cnn-sleep] [reviewed-headspace] [emotiv-zh]
- For us: ban heights, deep water, falling, animals that bite, darkness closing in, being lost, stairs that go down for long, clocks and tomorrow's tasks, unless the listener chose them.
- Reliability: Practice.

### 1.5 Structure
- Finding: the common shape is settle, anchor in the body or breath, main part, close. Budgets used by an open-source generator: opening 10-15 %, main 70-80 %, close 10-15 %. A developer with a working app uses 15-50 words for the close. [scienceinsights] [fargo] [calm-gh] [ksred]
- For us (proposal):

| Length | Parts | English words | Chinese characters |
|---|---|---|---|
| 3 min | settle, one breath or body anchor, good night | 120-160 | 200-270 |
| 5 min | settle, breath, short body scan, good night | 200-260 | 330-430 |
| 10 min | settle, breath, body scan, one image, drift | 400-550 | 650-850 |
| 20 min | same as 10, slower, long drift | 750-1000 | 1100-1500 |

- Reliability: shape is Practice; the budgets are ours, built from section 2.

### 1.6 Do one technique properly
- For us: under 6 minutes choose one technique (breath, or body, or image). Do not fit all of them in. This is our inference from the time budgets: a body region needs 10-20 s (2.4), so ten regions need 2-3 minutes.
- Reliability: Ours.

### 1.7 Body scan wording
- Finding: start and end with the whole body; let go of one part before moving to the next; vary narrow and wide areas; allow "no feeling"; mention once or twice that wandering is normal. A scan becomes dull when the listener can predict each next sentence. [mbitac-zh] [fargo]
- For us: vary the sentence shape from part to part; do not repeat one formula with the body part swapped. Group small parts.
- Reliability: Practice.

### 1.8 Repetition
- Finding: writers use parallel sentences and refrains on purpose, close to poetry. Headspace, on the other hand, reshuffles details nightly so that the brain does not follow a known pattern. [calm-art] [cnn-sleep] [reviewed-headspace]
- For us: inside one session, repeat one short refrain 3-4 times, a little shorter each time. Across nights, keep the structure and change the details.
- Reliability: Practice.

### 1.9 Endings for sleep
- Finding: Insight Timer recommends a closing bell except for sleep tracks. Listener and vendor accounts agree on what wakes people: a brighter voice, thanks, a chime, "wiggle your fingers", music that stops. One listener was woken by a reader's loud closing remark. [insight-timer] [stillee] [sixtyandme]
- For us: no return to the room, no "open your eyes", no thanks, no summary, no wish for tomorrow, no app sound or bright screen at the end. The last spoken line is the quietest and shortest, then background only.
- Reliability: Practice plus anecdotes; strong agreement.

### 1.10 Openings
- Finding: beginners need a little more guidance than silence at the start. Never mention how long the session is or how much is left. [fargo] [ksred] [xebia]
- For us: name one thing from tonight in one short line, without repeating private details, and move to the body by the third line. No welcome speech, no product name.
- Reliability: Practice and Blog.

### 1.11 What makes a script feel cheap
- Too many words, instructions stacked with no gap, promised outcomes, reading a formula word for word. [fargo]
- Too many adjectives; accent or nasal voice; background noises such as a doorbell. [sixtyandme]
- Announcing or explaining the technique, giving medical claims, naming the background sound. [calm-gh]
- For us: run a check on each script before speech (see 3.6).
- Reliability: Practice and anecdotes.

## 2. Pacing

### 2.1 English speed
| Source | Figure | Kind |
|---|---|---|
| Vois | 80-100 words/min, slower for body scans | Blog |
| Emotiv | 100-120 while guiding, against 140-160 in conversation | Blog |
| Headspace, head of content | about 60 % of average speaking speed | Practice |
| Choosing Therapy 10-min script | 352 words, 12 marked pauses of 10-20 s: about 35 words/min overall | counted by us |
| ksred app | 200 words for 5 min, 1,800 for 30 min: 40-60 overall | Practice |
| Huberman 10-min rest protocol | 987 words: about 99 overall | counted by us from a transcript |
| Vesper sleep scripts | 98-169 words/min overall | counted by us; dense, and AI-written |

[vois] [emotiv-zh] [reviewed-headspace] [choosing-therapy] [ksred] [huberman] [vesper]
- For us: speak at 80-100 words/min; aim for 40-55 words/min overall. Always separate the two numbers; sources often mix them.
- Reliability: Blog to Practice; the ranges agree reasonably well.

### 2.2 Chinese speed
- Finding: no source gave a rate for Chinese meditation. A 2026 paper puts average spoken Mandarin at about 3.8 syllables/s (228 characters/min), and its artificial "slow" voice, 2.42 syllables/s (145/min), was slower than natural speech. [mandarin-rate]
- **Tried on 2026-12-25 and withdrawn:** at 150 characters/min, with the voices stretched to 0.62, a real listener found it far too slow and odd. The same listener: keep the voice at its natural speed and add pauses between the sentences instead. Now about 230, never below 0.92, with 2-3.5 s between sentences.
- For us (derived): 60 % of 228 is about 137. Test 130-160 characters/min while speaking and 60-90 overall. Do not go below about 130: stretched speech starts to sound odd; add silence instead.
- Reliability: the measured rates are Study; the target is ours.

### 2.3 Share of silence
- Finding: one app gives beginners 50 % silence, intermediate 60 %, experienced 70 %, with single pauses kept between 5 and 60 s and the longest in the middle. New guides nearly always talk too much. [ksred] [scienceinsights] [fargo]
- For us: about 45-50 % silence in the first third, 55-60 % in the middle, 70 % or more in the last third. For sleep, let pauses keep growing to the end instead of shrinking again as in a waking session.
- Reliability: Practice; the rising curve for sleep is our adaptation, in line with narrators who slow down as they go. [cnn-sleep]

### 2.4 Pause after each kind of line
| Line | Sources say | Start with |
|---|---|---|
| Continuing sentence, same thought | - | 0.8-1.5 s |
| Welcome, acknowledging | - | 2-3 s |
| Simple instruction (settle, soften) | 6-10 s after a noticing cue | 4-7 s |
| Body part | 10-15 s (meidouya), 15-20 s (ScienceInsights) per region | 8-12 s, up to 15 s in a long session |
| Question or "notice..." | 6-10 s | 7-10 s |
| Image | time for the picture to form | 8-12 s |
| Permission to sleep, drift lines | 30-90 s in the exploring phase of waking sessions | 12-25 s |
| Breath cue | set by the breath, not by the line | see 2.5 |

[scienceinsights] [meidouya-scan] [emotiv-zh] [choosing-therapy]
- For us: let the writer mark a pause TYPE (`beat`, `settle`, `body`, `image`, `drift`) and let code turn it into seconds, scaled by session part and length, with +/-15 % variation. Then stretch or shrink only the pauses to hit the total time, never the speech. An open-source generator does the last step and corrects only when it is more than 3 s off. [calm-gh]
- Note: `parse_lines` caps pauses at 12 s; raise it to about 30 s for the drift part.
- Reliability: ranges are Blog to Practice; the right-hand column is ours.

### 2.5 Guided breathing
- Finding: a working project moved breathing out of the TTS text. It plays short pre-made cue clips on a fixed grid, 0.5 s between phases and 2.0 s between rounds, 6 rounds of 5 s in and 7 s out before a sleep track. Its first round uses a full cue, later rounds a shorter one. The earlier method, inserting breathing into finished speech, caused repeated bugs. [vesper]
- For us: the airbag route in `meditation.py` already works this way; the web app does not. Use the same method there: cue starts exactly at the phase start, cue must be shorter than about 40 % of the phase, full cue for 1-2 rounds, one-word cue for 2-3, then silent rounds. Never place the words "breathe in" and "breathe out" in one line with an ordinary gap. Tell the listener once that their own pace is fine.
- Reliability: Practice (one project); the 40 % rule is ours. Rates belong to the clinical file.

### 2.6 Coming back after a long pause
- Finding: the voice can startle after a minute of quiet. [fargo]
- For us: after any pause over 10 s start with a soft word or a short phrase, fade the first 80-150 ms in, and keep that line 1-2 dB lower.
- Reliability: the risk is Practice; the numbers are ours.

## 3. AI-made meditation in practice

### 3.1 A calm voice matters more than a cleverer prompt
- Finding: in two experiments (143 people), a good trained AI voice scored like a human therapist and could not be told apart, while tailoring the script prompt made no significant difference. Excited-sounding voices reading the same calm text were rated far more eerie (d = 1.71) and less acceptable (d = 1.36). The calm voices had lower pitch and less pitch variation. [diel-2025]
- For us: fix the voice before polishing prompts. Choose lower, flatter voices. Measure pitch variation when comparing candidates.
- Limits: German sample, listening tests only, waking listeners, no sleep outcome.
- Reliability: Study.

### 3.2 Let code own long silences
- Finding: every project we read ended up here. ElevenLabs warns that many break tags in one request cause speed-ups and noises. Vesper found 22 finished files with 2-13.6 minutes of dead air where the script asked for at most about 45 s, often with the following speech missing. [elevenlabs-best] [vesper] [ksred] [calm-gh]
- For us: engine-made breaks only up to about 3 s inside a paragraph; longer gaps are inserted by our code. After synthesis check each clip: length within the expected range for its character count, and no silence longer than asked for plus 1.5 s.
- Reliability: Practice, several independent projects.

### 3.3 Never leave digital silence bare
- Finding: a developer thought his own session had crashed during gaps over 5 s until he added background sound. [xebia]
- For us: with "voice only", still add very low room tone in the gaps.
- Reliability: Blog.

### 3.4 Prompt lessons
- About as much text is needed for what not to do as for what to do. [xebia]
- Modular prompt pieces by length, level and goal worked better than one large prompt; about 20 files in one app. [ksred]
- Ask for structured output with separate speech and pause items, not brackets in prose. [calm-gh] [ksred]
- Asking the model for SSML directly made sessions shorter; plain break marks converted by code worked better. [xebia]
- Reliability: Blog and Practice, consistent.

### 3.5 Review
- Finding: authors who publish still listen to each session before release, and check with real practitioners on headphones and speakers. [xebia] [vois]
- For us: keep a fixed listening set of 6 scripts (zh/en, 3/5/10 min) and compare versions blind.

### 3.6 Automatic checks worth having (Ours, from the points above)
Reject or rewrite a script when: total words are over budget; a sentence is over 22 Chinese characters or 14 English words in the last third; three lines in a row start the same way (refrains excepted); a banned word or image appears; it mentions time left, waking, opening eyes (sleep goal) or a promised result; the last third has more words than the middle third.

## 4. Making the voice sound like a guide

### 4.1 Model status, read first
- **qwen3-tts-instruct-flash was retired on 2026-10-10** and can no longer be called. [bailian-retire]
- **qwen3-tts-flash, our current Bailian voice model, is scheduled to stop on 2027-03-01**; new customers cannot enable it after 2026-12-30. The same list includes qwen3-asr-flash, which `amo/providers/aliyun.py` also uses. The date may change. We could not read an official replacement; qwen-audio-3.x-tts is the family the guide recommends. [bailian-retire] [bailian-guide]
- **Doubao TTS 3.0** (November 2026) exists next to 2.0, with a new address, new voices and delivery tags. [volc-tts3] [volc-tags]
- Reliability: Official.

### 4.2 Doubao 2.0: parameters (resource `seed-tts-2.0`, `POST /api/v3/tts/unidirectional`)
| Parameter | Where | Range and notes |
|---|---|---|
| `speech_rate` | `audio_params` | -50 to 100; -50 = 0.5x, 100 = 2x. We use -25 |
| `loudness_rate` | `audio_params` | -50 to 100, same scale |
| `context_texts` | `additions` | list, only the first entry counts; free of charge; 2.0 voices only |
| `section_id` | `additions` | one UUID per session keeps context across requests; the server limits turns and time but gives no numbers; 2.0 voices |
| `silence_duration` | `additions` | 0-30000 ms, only after the end of the whole text |
| `post_process.pitch` | `additions` | -12 to 12 |
| `ssml` | `req_params` | replaces `text`; now documented for Chinese and English 2.0 voices |
| `enable_subtitle` | `audio_params` | word timings, Chinese and English |
| `emotion`, `emotion_scale` (1-5, default 4) | `audio_params` | only voices listed with emotions; values include `ASMR`, `tender`, `comfort`, `radio`. In the list, ASMR appears mainly on older voices. Unconfirmed for our 2.0 voices |
| `mute_cut_*` | `additions` | not supported on 2.0 |

[volc-http] [volc-http-old] [volc-voices2]
- SSML: `<speak>` root, `<break time="2s"/>` with whole seconds 1-10 or 1-10000 ms, at most 10 s in one place, must be self-closed. Keep one request under 150 characters including tags or errors become likely. Voices whose names end in `_saturn_bigtts` do not support SSML. Our voices are `_uranus_`. [volc-ssml]
- Unclear: an older version of the API page says 2.0 voices do not support SSML, and the model table lists limited tag support for all versions. The current page says yes. **Send one test request before building on it.**
- `additions` must be sent as a JSON string, as we already do.
- Reliability: Official.

### 4.3 Style hint for Doubao: describe the sound, not the mood
- Finding: in one developer's listening tests, one-word hints did almost nothing; hints that describe voice quality, body and scene changed the reading clearly. Reaction differs strongly between voices: Vivi, Yunzhou (`zh_male_m191_uranus_bigtts`) and Liu Fei react well; Cancan hardly at all. [ax0x-test] [ax0x-runbook]
- The same author found that in a long text the hint mostly shapes the beginning and fades, so he synthesises in short pieces. [ax0x-runbook]
- For us: this pulls against "send whole paragraphs". Compromise: paragraphs of 2-4 lines (about 40-90 characters), the SAME hint word for word each time, and the same `section_id`. Test against single lines.
- Hints to try (our wording):
  - Opening: `深夜，坐在床边对快睡着的人说话，声音很轻、很近，带一点气声，语速慢，每句句尾自然放低，情绪平稳。`
  - Drift: `几乎是耳语，声音比刚才更轻、更低、更慢，像怕吵醒身边的人，句尾慢慢消失。`
  - Remove from the current hint: asking for pauses between sentences, since `compress_silence` removes them anyway.
- Expect variation between runs. For a fixed cue (breath words), generate several, keep the best, reuse it.
- Reliability: Blog (one careful author, 30 samples); that context carries emotion is Official. [volc-context]

### 4.4 Doubao 2.0 voices to audition
- All our listed 2.0 voices are marked as following instructions. Candidates not in our list: `zh_female_xinlingjitang_uranus_bigtts`, `zh_female_zhixingnv_uranus_bigtts`, `zh_female_tiexinnvsheng_uranus_bigtts`, `zh_male_m191_uranus_bigtts`.
- English: the Chinese voices can read English, but the list recommends native English voices. Audition `en_male_diyuwenrounan_uranus_bigtts` (Julian, audiobook), `en_female_pleasant-female_uranus_bigtts` (Elaine, audiobook), `en_female_joanne_uranus_bigtts` and `en_male_david_uranus_bigtts`. [volc-voices2]
- No voice in the list is labelled for meditation. Choose by ear.
- Reliability: names are Official; suitability unknown.

### 4.5 Doubao 3.0: the strongest upgrade candidate
- `POST https://voice.cn-beijing.volces.com/api/v3/text-to-speech/{voice_id}/streaming`, header `X-Api-Key`, `model_id` `doubao-seed-tts-3.0`, text up to 10,000 characters, answers as JSON lines. 2.0 voice names do not work. [volc-tts3]
- `voice_settings`: `speed` 0.5-2.0, `volume` 0.5-2.0, `pitch` -12 to 12, `instructions` (list), `fidelity_boost` (default true). `session_id` links requests; `silence_duration` as in 2.0. [volc-tts3]
- Tags in the text, such as `[soft]`, `[slow]`, `[very slow]`, `[quiet]`, `[very quiet]`, `[low pitch]`, `[reassuring]`, `[whispering]`, also in Chinese (`[轻柔发声]`, `[慢速]`, `[安抚]`, `[耳语]`). **Most of these need `fidelity_boost: false`**; with the default `true` only 36 tags work, and of the calm ones only `[whispering]`. English square brackets only. A tag holds until the next one or until the service splits a long text. [volc-tags]
- Voices: `multi_female_wenrouxiaoya_v3_uranus_bigtts`, `multi_female_wenroushunv_v3_uranus_bigtts`, `multi_female_xinlingjitang_v3_uranus_bigtts`, `multi_female_zhixingnv_v3_uranus_bigtts`, `multi_male_shenyeboke_v3_uranus_bigtts`, `multi_male_m191_v3_uranus_bigtts`. [volc-voices3]
- Untested: whether our key has access, the price, and the sound itself.
- Reliability: Official.

### 4.6 Bailian: move to qwen-audio-3.1-tts
| Parameter | Range and notes |
|---|---|
| `model` | `qwen-audio-3.1-tts-plus`, `-3.1-tts-flash`, `-3.0-tts-plus`, `-3.0-tts-flash` |
| `instruction` | natural language, all voices of this family; cut off at 100 characters, where a Chinese character counts as 2 (so about 45 Chinese characters). Name the language in it |
| `rate` | 0.5-2.0, default 1.0 |
| `pitch` | 0.5-2.0, default 1.0 |
| `volume` | 0-100, default 50 |
| `enable_ssml` | true to use SSML; `<break>` 50-10000 ms or 1-10 s |
| `seed` | 0-65535; same seed and text gives similar, not identical, results |
| `sample_rate` | default 22050; we already ask for 24000 |

[bailian-api] [bailian-guide] [bailian-ssml]
- Tags in the text, no extra setting: `[asmr]`, `[whispers]`, `[very slowly]`, `[empathetic]`, `[tired]`, and `[sighing]` as a sound. A tag holds until the next control tag or an automatic split. [bailian-guide]
- SSML `<speak>` also takes `rate`, `pitch`, `volume`, and `effect="lpfilter"` or `"eq"`. We can do these ourselves with more control. [bailian-ssml]
- Voices: `longanlingxin_v3.1` is the clearest candidate (3.1 plus and flash; the vendor's own sample text is a falling-asleep passage). On 3.1-flash also: `anruorou_v3.1` and `baianran_v3.1` (breathy), `xieshurou_v3.1` (soft, natural), `longyuan_v3.1` (warm, healing), `longwan_v3.1` (soft), `longjin_v3.1` (male, mild), `longsanshu_v3.1` (male, steady). English-only: `Emily_v3.1`, `Luna_v3.1`, `Brian_v3.1` and others. A voice works only with the model it is listed under. [bailian-voices]
- Serena and Andre belong to the Qwen3-TTS list; do not send them to qwen-audio models.
- Hint to try (within the limit): `请用普通话说。深夜枕边低语，气声轻柔，语速很慢，句尾放低，情绪平稳。`
- In our code: `AliyunTTS` already passes `instruction` for `qwen-audio*`; it does not pass `rate`, `pitch`, `volume` or `seed`. Check that the SDK accepts them.
- Our current model, qwen3-tts-flash, takes only text, voice and language: no rate, pitch or instruction, and 600 characters at most. It cannot be made to sound like a guide by parameters. [bailian-qwentts]
- Reliability: Official; sound untested.

### 4.7 Keeping one tone across pieces
- Finding: separate requests cause jumps in tone; ElevenLabs solves it by passing the previous request ids, Doubao with `section_id` or `session_id`. We found no such parameter in the Qwen-Audio-TTS HTTP API. [elevenlabs-stitch] [volc-http] [volc-tts3] [bailian-api]
- For us:
  1. Synthesise paragraphs of 2-4 lines, requests in order, never in parallel, with the same session id. The app now caches and prefetches single lines, so this changes the client too.
  2. Bailian: same instruction, same seed, whole paragraph with `<break>` inside, then cut at the breaks using word timestamps where our code needs its own gaps.
  3. Level each piece to the same loudness, and join with 10-20 ms fades.
  4. Change style only at a section boundary, with a gap of 4 s or more.
- Reliability: the parameters are Official; the paragraph size is ours.

### 4.8 Speed settings to test
- Doubao `speech_rate`: -15, -25, -35. Bailian `rate`: 0.75, 0.85. Measure characters/min on the result and pick the value that lands at 130-160. A slow style hint plus a slow rate add up; do not set both to the extreme. Prefer more silence to more stretching.
- Pitch: -1 or -2 (Doubao), 0.95 (Bailian) at most, only if the voice is too bright.
- Reliability: Ours.

### 4.9 Voice processing (Ours unless marked)
- Order: high-pass 70-80 Hz; gentle cut of 2-3 dB around 3-5 kHz if the voice is sharp; de-ess 5-8 kHz; light compression (2:1, no more than 3 dB); loudness; a little short room reverb (under 1 s, at most 8-10 % wet) or none.
- We found no trustworthy published settings for meditation voices, so treat these as ordinary audio practice and judge by ear.
- One project reduced reverb on its music from 4 s at 20 % to 2.5 s at 15 % because it turned muddy. [vesper]

### 4.10 Loudness
- Finding: AES advises -18 LUFS for speech online. Google uses -16 LUFS for stereo and -19 for mono, the same thing measured differently. [td1008] [google-loudness]
- For us: level every speech piece to -19 LUFS mono (within 1 dB), true peak below -3 dB. Then lower the drift part by 1-3 dB on purpose, smoothly. Never let any later line be louder than the first minute.
- Reliability: Practice standard; the taper is ours.

## 5. Background sound

### 5.1 How far below the voice
- Finding: W3C asks for background at least 20 dB below speech. A meditation guide says 15-20 dB. An open-source generator lowers music by 16 dB under speech and 10 dB in pauses (relative to the file, not the voice). [w3c-g56] [emotiv-zh] [calm-gh]
- For us: 18-20 dB below the voice while it speaks, 12-15 dB below in long pauses.
- Reliability: Standard plus Blog. W3C's reason is hearing difficulty, which also suits a pillow speaker at low volume.

### 5.2 Our export mix
- `ambient.wav` at gain 0.18 is about -31.6 LUFS: roughly 13 dB below a voice levelled to -19. For 15-20 dB use gain 0.14-0.08. The default slider value 0.35 on the older page puts the music near -26 LUFS. Raw engine loudness was not measured. (Ours, measured and calculated)

### 5.3 Ducking
- Finding: slow release avoids audible pumping between phrases. [mubert]
- For us: move no more than 4-6 dB, about 0.5-1 s down and 2-4 s up; do not duck in gaps shorter than about 4 s. Or use a constant low level, which is safer for sleep.
- Reliability: Blog; the times are ours.

### 5.4 Fades and the end
- Finding: the voice should end first, the background go on alone, then fade to silence. Sudden silence after steady sound is itself a disturbance. [stillee] [meidouya-noise]
- One project fades sleep music in over 120 s and out over 30 s. [vesper]
- For us: fade in 5-10 s before the first word; keep the level steady through the talk; after the last word hold for 1-3 minutes, then fade over 60 s or more. Do not start fading while the voice is still speaking. The mixdown now fades over 20 s.
- Reliability: Practice and Blog; the times are ours.

### 5.5 Avoid
- Melodies one can follow, chord changes, swells, loops with a gap or a level jump, bells, thunder, birds that call suddenly. Prefer steady sounds. [emotiv-zh] [meidouya-noise]
- Give a separate volume control for voice and background, as Headspace does. The same reviewer fell asleep faster with the voice alone. [sleepfoundation]
- Our `ambient.wav` is 64 s long and loops up to 19 times in 20 minutes: check the joint, and make it longer.

## 6. Chinese

### 6.1 Natural sentences, not translated ones
From Yu Kwang-chung's list of anglicised Chinese [yu-vocus] [yu-bilibili], applied to our texts (examples ours):

| Translated-sounding | Better |
|---|---|
| 当你吸气的时候，感受你的腹部的起伏 | 吸气，肚子轻轻鼓起来 |
| 允许你自己去放松你的肩膀 | 肩膀，松下来 |
| 将你的注意力带到你的双脚上 | 慢慢留意到脚 |
| 你会感受到一种深深的平静感 | （删去，不替听的人下结论） |
| 你的身体正在被床所支撑着 | 床稳稳地托着你 |
| 进行三次深呼吸 | 深深地呼吸三次 |
| 温柔地、慢慢地、轻轻地呼气 | 慢慢呼气 |

Rules for the writer: drop 你的 and 它 where the meaning is clear; avoid 当……的时候, 进行, 一种……感, 被, 所, 们; no strings of 的 or 地; no long modifier before a noun; let short phrases follow each other without 和 or 并且.
- MBI-TAC's Chinese edition notes that -ing invitations and dropping "your" are features of English guidance. In Chinese the same softness comes from 可以, 不妨, 也许, 就让…… and from leaving out the subject. [mbitac-zh]
- Reliability: the grammar points are Practice (a leading stylist, read through a summary and one essay); applying them to meditation is ours.

### 6.2 Sentence length and rhythm
- For us: 6-14 characters per phrase, at most 22 per line; end lines on open, falling sounds where possible (下来, 就好, 慢慢地); use 呢, 吧, 了 sparingly, 1 in 6 lines. Write numbers and breath counts as characters. Avoid clusters of sharp sibilants (丝丝、滋滋、嘶) that TTS makes harsh.
- Reliability: Ours, untested.

### 6.3 Worn-out phrases to ban (our list)
在这个喧嚣/快节奏的世界里；让我们一起；此时此刻（repeated）；一束温暖的光/金色的光；柔软的云朵；心灵的港湾；与自己和解；释放所有的疲惫和压力；宇宙的能量；一切都是最好的安排；你值得被爱；感恩；全然地；深深地祝福你；愿你在甜美的梦乡.
English: gentle wave of relaxation; warm golden light; let go of all your worries; safe space; journey; sacred; embrace; melt away; you are exactly where you need to be; drift off into a peaceful slumber.
- Several of these appear in Bailian's own sample texts, a sign of how common they are. [bailian-voices]
- Reliability: Ours. No source ranks clichés.

### 6.4 What Chinese guides say about listening at night
- A voice can keep some people awake because the brain follows the words. Advice: choose a slow, flat voice at low volume. Stay 10-15 s on each body part. Falling asleep in the middle is a good result. [meidouya-noise] [meidouya-scan]
- For us: offer "voice for the first half only".
- Reliability: Blog.

## 7. Suggested first tests (Ours)
1. Same 5-minute Chinese script: single lines (now) against paragraphs with `section_id`; and `speech_rate` -15, -25, -35.
2. Old style hint against the new one, with Vivi, 温柔妈妈, 深夜播客, 云舟.
3. Doubao 2.0 against 3.0 with `fidelity_boost: false` and `[soft][slow]`.
4. qwen3-tts-flash Serena against `qwen-audio-3.1-tts-plus` with `longanlingxin_v3.1` and an instruction.
5. Equal pauses against typed, growing pauses, with the same audio.
Measure characters/min, share of silence, loudness spread between pieces, pitch variation; then listen lying down, at low volume, on the pillow speaker.

## 8. Not found or not confirmed
- Any published speed for Chinese meditation, or production notes from 潮汐, 小睡眠 or Now冥想. The store pages and interviews we found do not describe script writing or recording.
- Reddit threads: search returned none and we did not get access. Listener complaints here come from articles and vendor blogs, so they show that a problem exists, not how common it is.
- Trustworthy EQ, de-esser, compression or reverb numbers for meditation voices.
- Limits (turns, minutes) of `section_id` and `session_id`.
- The replacement that Alibaba names for qwen3-tts-flash.
- Nothing about the engines was tested by calling them.
