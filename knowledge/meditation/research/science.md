# Meditation science notes for the scriptwriter

> **Checked 2026-12-25** by two independent reviewers against the papers (17 key sources). Corrections:
> - [kimnewman2019] took US psychology students screened by questionnaire (32 with GAD-level, 34 with depression-level symptoms, 30 controls; 89 analysed), not diagnosed patients.
> - [butz2020] one of the three small experiments (N = 30) was in people with a major depressive episode.
> - [mindfulagents2026] the 0.94 against 0.40 sessions a day come from two weeks of free practice after a two-week course; the better version also had a reflection chat first. The ratings 5.72 to 7.76, 6.73 to 7.91 and 7.89 to 8.51 come from separate comparisons, not one rise. Using the listener's name was mostly welcome; the complaint was about an unnatural pause around it.

Collected 2026-12-25. Source ids in [brackets] match `science_sources.json`.

How to read this:
- **Strength** is one of: strong / moderate / weak / single study. It rates the evidence for the finding, not for our product.
- **Do** is the instruction for the script. Where a "Do" goes beyond what the study tested, it is marked *(our inference)*.
- g, d and SMD are effect sizes: about 0.2 small, 0.5 medium, 0.8 large. "SOL" is the time taken to fall asleep.
- In the sources file, `read: full` means the full text was opened and the parts used here were read, not every page; `abstract` means only the abstract was read.
- Sample lines are our own wording, not taken from sources.

## 0. Quick tables

### 0.1 Listener state to technique

The techniques are evidence-based to the degree shown. The mapping from app state to technique is our inference: no study compared techniques across these seven states.

| State | Lead technique | Avoid | Findings |
|---|---|---|---|
| Can't stop thinking | Absorbing, specific imagery, or a new neutral image every ~8 s; optional "park tomorrow's tasks" at the start | "Clear your mind", "stop thinking", long silences early | 1.4, 1.5, 1.6, 5.3 |
| Anxious | Outside anchor first (sound, weight of the blanket), choices, natural breath; slow breathing only as an offer | Compulsory breath focus, breath holds, "deep breaths", promising calm | 2.6, 5.1, 5.2, 5.4 |
| Sad | Self-kindness and loving-kindness phrases, warm tone | Forced positivity, analysing the cause | 1.11, 1.12 |
| Wired body | Tense and release (light), then heaviness and warmth | Starting with stillness; tensing injured areas | 1.2, 1.3 |
| Want to focus | Awake breath counting or noticing, about 10 min, clear ending | Sleep, heavy or drifting language | 3.2, 7.4 |
| Commute | Eyes open, sound and contact points, short; passengers only | Closing eyes, trance, drowsiness, long exhales with holds | 5.6, 3.3 |
| New to meditation | One anchor, short explanations, normalise wandering, 5-10 min | Jargon, long gaps with no guidance, paced breathing at 6/min from the first breath | 3.1, 2.5, 5.4 |

### 0.2 Timing numbers that were actually used or measured

| What | Number | Source |
|---|---|---|
| Whole-session word rate, sleep hypnosis tape | 932 words in 13 min = about 72 words/min including pauses | [cordi2014] |
| Same study, ordinary narration | 1,712 words in 13 min = about 132 words/min | [cordi2014] |
| Heaviness/warmth phrase | about 5 s to say, then 3 s pause, each phrase 4 times | [va_autogenic] |
| Random-image task | one word every 8 s | [beaudoin2016] |
| Slow breathing | 10 s cycle: 4 s in, 6 s out (6 breaths/min) | [you2021]; [laborde2021] used 10 s cycles with ratios 0.8-1.2 |
| Beginner-friendly slower breathing | about 9 breaths/min felt as relaxing as about 6 | [moebus2026] |

Word budget at about 72 words/min (arithmetic from the first row, pauses included; the tape was not in English, so treat as a starting point): 3 min = 215, 5 min = 360, 10 min = 720, 15 min = 1,080, 20 min = 1,430. Later phases should fall below the average and early phases above it *(our inference)*.

Chinese: no measured rate for Chinese meditation was found. The relaxing tape ran at about 54% of the ordinary narration rate (72/132). A workable starting point is 55% of the chosen TTS voice's normal characters per minute, counted over the whole session *(our inference; test by ear)*.

## 1. What works at bedtime

### 1.1 Mindfulness helps sleep, but is not better than proven treatments
- **Found:** 18 trials, 1,654 people. Against neutral active controls: ES 0.33 (95% CI 0.17-0.48) after the programme and 0.54 (0.24-0.84) at follow-up. Against established sleep treatments: no difference, 0.03 (-0.43 to 0.49) [rusch2019]. In a component analysis of 241 insomnia trials (31,452 people), mindfulness and acceptance components were linked to more remission: incremental odds ratio 1.49 (1.10-2.03) [furukawa2024]. The American Academy of Sleep Medicine made no recommendation on mindfulness alone because too few studies qualified [edinger2021].
- **Do:** Use noticing and allowing as the default attitude. Never claim to treat insomnia.
- **Strength:** moderate (for programmes lasting weeks; weak for one session).

### 1.2 Relaxation: helpful on average, but may not help chronic insomnia
- **Found:** Progressive muscle relaxation: 31 trials, 2,277 people, sleep quality SMD -1.74 (-2.14 to -1.34), anxiety SMD -1.11 (-1.69 to -0.53), with very high inconsistency between studies (I2 = 92.1%) [donato2026]. But in the insomnia component analysis, relaxation was possibly counterproductive: iOR 0.81 (0.64-1.02) [furukawa2024]. The sleep academy still gives relaxation a conditional "suggest", based on 5 studies, low-quality evidence and modest benefit [edinger2021].
- **Do:** Offer relaxation as pleasant rest, not as a task to succeed at. Say "resting like this is enough" rather than "this will make you sleep". Good fit for a tense body.
- **Strength:** moderate for general sleep quality; conflicting for chronic insomnia.

### 1.3 Heaviness and warmth phrases (autogenic training)
- **Found:** Meta-analysis of 60 studies (35 randomised) found medium effects against controls; functional sleep disorders and anxiety were among the conditions that improved. It was not better than other psychological treatments [stetter2002]. Official VA handout: order is heaviness, warmth, heartbeat, breath, belly, cool forehead; each phrase 4 times, about 5 s to say, 3 s pause, in a passive attitude [va_autogenic].
- **Do:** Second half of a wired-body session: right arm, left arm, both arms, right leg, left leg, both legs, heavy; then warm. Repeat phrases on purpose with a steady short pause. Skip the heartbeat step for anxious listeners *(our inference)*. The handout says the method is contraindicated in psychotic disorders.
- **Strength:** moderate for the method; the timing is official guidance, not tested.

### 1.4 Absorbing, specific imagery beats "just distract yourself"
- **Found:** 41 people with insomnia, one night. Imagining an interesting, engaging scene gave shorter SOL and less frequent, less distressing pre-sleep thoughts than no instruction. General "distract yourself" advice did not clearly help or harm. The authors' explanation: the image takes up enough mental space [harveypayne2002].
- **Do:** For busy minds choose one concrete scene and fill it: what is underfoot, the light, temperature, a small slow action. Ask for detail every line or two. Pleasant and calm, no plot tension. Not a list of generic beaches.
- **Strength:** single study (often cited).

### 1.5 Random unrelated images ("cognitive shuffle")
- **Found:** 154 students (137 female) with racing minds at bedtime. A recorded concrete word every 8 s, picturing each until the next. Pre-sleep arousal, sleep effort and sleep quality improved from baseline (p < .001), about as much as structured problem-solving done earlier in the evening. There was no untreated group, so part of the change may be time or expectation [beaudoin2016].
- **Do:** Offer as a segment for "can't stop thinking": 15-40 neutral, concrete, easily pictured, unrelated nouns, one every ~8 s, with no story and no emotional items. In Chinese use two-character picture words (e.g. 雨伞, 茶杯, 石桥). Explain in one sentence, then only the words.
- **Strength:** weak (conference abstract only; no full peer-reviewed trial found).

### 1.6 Writing tomorrow's to-do list for 5 minutes
- **Found:** 57 healthy adults aged 18-30, sleep lab. Writing upcoming tasks: SOL 15.82 min; writing completed tasks: 25.09 min (d = 0.63, p = .02). More items went with faster sleep, r = -.39 [scullin2018].
- **Do:** The app could invite the list on paper *before* the session. Inside the audio, use one short "set tomorrow down" moment, not a long review. Doing it mentally in bed was not tested. Never ask the listener to review the day's achievements as a sleep aid.
- **Strength:** single study.

### 1.7 A recorded body scan can shorten SOL
- **Found:** 232 adolescents, 15-min breath-based body scan mp3 versus constructive worry versus control. In those with SOL of 30 min or more who practised 3+ days a week, the body scan reduced SOL compared with both others (p = .001). Worry and arousal did not change [bartel2018].
- **Do:** A 15-min pre-recorded body scan is a defensible default for slow sleepers. Encourage repeating the same session several nights.
- **Strength:** single study, subgroup result.

### 1.8 Yoga nidra / NSDR: small effects, well tolerated
- **Found:** 362 people, online, 2 months: 11-min version beat waitlist with very small effects (d = 0.08-0.16) and beat music only on depression (d = 0.13) [moszeik2025]. In 22 adults with insomnia, a 30-min session lowered breathing rate by 1.4 breaths/min during and 2.1 after, but did not change SOL, brain alpha power or heart rate variability [sharpe2023].
- **Do:** The usual yoga nidra order (settle, move attention round the body, breath, opposites, image) is common practice knowledge, not something these papers tested; use it as one possible structure. Do not promise it replaces sleep or shortens SOL.
- **Strength:** weak.

### 1.9 "Sleep deeper" suggestion works for some, may backfire for others
- **Found:** 13-min tape, then a 90-min nap, young women. In highly suggestible listeners deep sleep rose to 181% of the control condition (n = 14, p = .013). In low-suggestible listeners it *fell* to 66% (n = 15, p = .006) [cordi2014]. Repeated for night sleep in 43 people: more deep sleep in highly hypnotisable listeners only [cordi2020].
- **Tape structure:** about 4 min of stepwise induction (10 steps), then one metaphor (a fish swimming slowly deeper), repeated reassurance that deeper is safe, permission to fall asleep at any time, and no waking-up at the end.
- **Do:** One continuous going-down metaphor, one safety line, no counting back up in sleep sessions. Offer it as a style the listener can pick, not the default. Avoid water-depth words for people who may fear it; the authors note that words such as "plunge" may frighten some [beck2021]. Safer versions: sinking into a mattress, a lift, a lantern dimming.
- **Strength:** moderate for highly suggestible listeners (one lab, healthy young adults); not established for others.

### 1.10 Relaxing words still count after sleep starts
- **Found:** 50 healthy people. Softly spoken relaxing words played during non-dream sleep: 54.8 vs 48.3 min of deep sleep in the playing window (d = 0.31, p = .033), and better rated sleep [beck2021].
- **Do:** Final minutes: single soft words or very short phrases ("easy", "soft", 松, 轻轻地), sparse, never a question or new instruction, no sudden loudness.
- **Strength:** single study (words were timed to sleep stage in a lab, which an app cannot do).

### 1.11 Self-kindness for low mood
- **Found:** Nine German studies, 956 people: self-compassion correlated with sleep quality, r = 0.303. In three small experiments, brief exercises (including a 20-min loving-kindness meditation and 5-min practices) improved rated sleep versus mostly waitlist groups, g = 0.484 (0.148-0.821) [butz2020]. Loving-kindness meditation raised positive emotions with medium effects in 24 studies, 1,759 people; loving-kindness did better than compassion-for-suffering content [zeng2015].
- **Do:** For "sad": name the feeling once, allow it, then short kind wishes, first toward someone easy to love, then oneself. Keep to wishes ("may I rest") rather than claims ("I am happy"). Do not dwell on suffering.
- **Strength:** weak to moderate (rated outcomes, weak controls; not tested in people selected for sadness at bedtime).

### 1.12 Quiet background music helps, more than speech for some
- **Found:** 200 people in China, online loving-kindness course: adding soft music raised calm and warm feelings and did not make concentrating harder; harmony alone and harmony plus melody did equally well [tang2024]. 27 women, nap study: music improved rated sleep compared with a spoken text; more deep sleep appeared only in low-suggestible listeners [cordi2019].
- **Do:** Keep a soft, slow bed under the voice, and let it continue alone after the last words. For people who do not respond to spoken suggestion, offer "less talking, more sound".
- **Strength:** weak to moderate.

## 2. Breathing

### 2.1 About 6 breaths a minute is the best-studied slow pace, and it feels relaxing
- **Found:** 42 students, 5-min blocks. About 6 and about 9 breaths/min both gave higher relaxation scores (37.9 and 38.1 of 50) than about 12 (34.3) [moebus2026].
- **Do:** Start near the listener's own rhythm, then about 9/min (3 s in, 4 s out), then, if comfortable, about 6/min (4 s in, 6 s out).
- **Strength:** moderate for physiology; single study for the 6 versus 9 comparison.

### 2.2 Longer exhale: feels better, but the ratio is not magic
- **Found:** For: 30 people felt more relaxed with short-in/long-out than the reverse, at both 6 and 12 breaths/min [vandiest2014]; 64 athletes had higher vagal activity when the exhale was longer [laborde2021]. Against: two controlled experiments (26 and 16 trained students) found no difference between 1:1 and 1:2 [meehan2024]; a 12-week trial of 100 adults found no significant difference between longer and equal exhale (d = 0.2) [birdee2023].
- **Do:** Prefer a slightly longer exhale. Never insist on it. Equal counts are fine for beginners. Never cue inhale longer than exhale at bedtime.
- **Strength:** conflicting; the comfort benefit is weak to moderate.

### 2.3 Cyclic sighing
- **Found:** 5 min a day for a month, remote trial. Sighing improved positive mood more than mindfulness and lowered breathing rate more (p < .05). Anxiety fell about equally in all groups. Instructions: slow breath in, a second small top-up breath, then a long full breath out; nose in, mouth out; sitting or lying. No group's sleep changed. 10% of all participants reported something negative [balban2023].
- **Do:** Use 2-4 sighs as an opening release, not 5 minutes while drifting off (inference). It improved mood, not sleep, so do not sell it as a sleep aid.
- **Strength:** single study.

### 2.4 Pre-sleep slow breathing can help sleep
- **Found:** 14 people with self-reported insomnia practised 20 min of 6/min breathing before bed: shorter SOL, fewer awakenings, higher sleep efficiency on sleep recordings [tsai2015]. 64 young adults, 15 min each evening for 30 days: better sleep quality than social media use [laborde2019].
- **Do:** A breathing-led session of 15-20 min is reasonable for regular users. For everyone else keep paced breathing to 2-5 min and then release it.
- **Strength:** weak (small samples, weak comparisons).

### 2.5 Slow breathing can feel stressful at first
- **Found:** 61 people did 5 min at 4 s in, 6 s out. Vagal activity rose, yet they felt *more* stressed (d = 0.92 versus rest), more aroused and less pleasant. The authors suggest breath discomfort and lack of practice [you2021]. In the 42-student study, higher anxiety and depression scores went with more stress after paced breathing; prior practice increased the benefit; complaints included dizziness and an uncomfortably long exhale [moebus2026].
- **Do:** Never open a beginner or anxious session with 4-6 pacing. Include an exit line: "If counting feels like work, let it go and breathe your own way" / "如果数拍子让你不舒服,就放下它,按自己的节奏呼吸".
- **Strength:** moderate (two studies agree).

### 2.6 No holds, no force, no fast breathing
- **Found:** A 0.4 s pause between breaths added nothing [laborde2021]. Fast-only breathing marked the less effective interventions in a review of 58 studies (72 interventions, 54 effective), as did sessions under 5 min and no human guidance [bentley2023]. NHS guidance: breathe gently, only as deep as is comfortable, never forced; counting to 5 is optional and may not be reachable at first; at least 5 min [nhs_breathing].
- **Do:** No 4-7-8, no box breathing holds. Replace "take a deep breath" with "let the next breath come a little slower" / "让下一次呼吸慢一点点". Say "soft", not "deep".
- **Strength:** moderate for avoiding fast breathing; holds are a precaution, not a proven harm.

### 2.7 How to time breathing cues for TTS (our inference from 2.1-2.6)
- Speak the cue in the first second of the phase and leave the rest silent. Example 4 s in / 6 s out: "In..." (1 s) + 3 s silence, "and out..." (1 s) + 5 s silence.
- Voice 3-4 full cycles, then say "keep going like this" and leave 3-6 unvoiced cycles (30-60 s).
- Do not put other sentences inside a paced cycle. End pacing clearly before the next phase.
- Pauses here must be exact. Everywhere else they should vary.

## 3. Session design

### 3.1 10 minutes is enough for most people; longer is for experienced listeners
- **Found:** 372 adults, one session. 10 and 20 min did not differ on mindfulness or mood. The 20-min version had the *same words* with more silence added. Only people already high in mindfulness (about 23%) had a larger anxiety drop with 20 min. Meditation did not beat the control recording on anxiety (many started at the lowest score) [palmer2023].
- **Do:** Default 10 min. When a session is lengthened, extra silence suits experienced users; for beginners add light guidance instead *(our inference)*.
- **Strength:** single study, large; daytime, instructed to sit upright.

### 3.2 A 10-min recording is enough for a focus effect in novices
- **Found:** Novices who heard a 10-min breath-noticing recording were more accurate on a conflict task (study 1) and faster on an attention task (study 2) than those who heard a control recording; people high in neuroticism benefited less [norris2018].
- **Do:** "Want to focus": 5-10 min, upright, alert tone, finish with a clear return and one intention. Do not reuse sleep language.
- **Strength:** single paper, two small studies.

### 3.3 Under 5 min is often too short for breathing work
- **Found:** Breathing sessions under 5 min were linked to ineffective results; beyond 5 min, longer was not better (p = .81) [bentley2023].
- **Do:** For a 3-min session do one thing only (sighs plus settling, or eyes-open sound noticing). Do not compress a full arc.
- **Strength:** moderate.

### 3.4 Order of phases
- **Found:** No study compared phase orders. The tested recordings share a pattern: settle, narrow attention, one main technique repeated, then loosen. The sleep tape spent about 4 of 13 min on induction and never woke the listener [cordi2014]. The VA muscle script starts with breaths, works from arms to face, shoulders, belly, thighs, feet, then ends with a whole-body wave and a 5-to-1 return to alertness, which belongs in daytime use only [va_pmr].
- **Do** *(our inference)*: arrive and permission (10%), body or breath settling (20%), one main technique (50%), thin out (15%), last words then sound only (5%). One main technique per session.
- **Strength:** weak.

### 3.5 Talking versus silence
- **Found:** Measured: about 72 words/min overall in the sleep tape [cordi2014]; 5 s speech to 3 s pause in autogenic phrases [va_autogenic]; 1 word per 8 s in the image task [beaudoin2016]. No study tested pause length as a variable.
- **Do** *(our inference)*: vary pauses by job: 1-2 s between linked sentences; 3-5 s after a simple noticing cue; 6-10 s after a request to imagine or feel something; 15-30 s or more only after saying that quiet is coming. Pauses grow toward the end. Tell beginners before a long silence so they do not think the audio stopped.
- **Strength:** weak.

### 3.6 Muscle tension timing
- **Found:** The VA script ties release to the breath: tense, notice, breathe in while holding, let go on a slow breath out, then compare the difference. It gives no seconds and warns against tensing injured areas and straining [va_pmr].
- **Do:** One breath of gentle tension (about 5 s), then at least twice as long for release *(our inference)*. 5-7 muscle groups in 10 min. Always add "skip any area that hurts" / "哪里不舒服就跳过". Tensing first, then no more effort for the rest of the session.
- **Strength:** official guidance.

## 4. Voice

### 4.1 Slower, lower and quieter as the session goes on
- **Found:** 48 highly anxious young women, one muscle-relaxation session. A voice that dropped in tone, volume and rate through the session was the only condition with reduced muscle tension (EMG) and was rated more helpful than a conversational voice. Rated tension, anxiety and heart rate fell in all groups, including no treatment [knowltonlarkin2006].
- **Do:** Change TTS settings by phase: near-normal at the start, then step down speed, volume and pitch slightly at each phase. No single flat setting for the whole file.
- **Strength:** single study (the only controlled test of delivery found).

### 4.2 What hypnosis voices sound like
- **Found:** 32 hypnotherapists: compared with their normal speech, hypnosis delivery had less voiced time (more pause or breath), lower intensity and less low-frequency energy. Pitch and formants helped a classifier tell them apart. It describes practice; it did not test whether it relaxes people better [grataloup2026].
- **Do:** Aim for softer, slightly airy delivery with more gaps, not merely a deep voice.
- **Strength:** single study, descriptive.

### 4.3 A good modern TTS voice is accepted as well as a human one; a poor one is not
- **Found:** Older cloud voices: 471 listeners rated the best human voice above all TTS voices; clarity was fine (5.35 of 7) but expressiveness (3.69) and naturalness (3.48) were low and both predicted overall quality. When 94 people tuned gender, accent, pitch, speed and break time themselves, the result matched the best human voice in audio-only use; choices varied widely with no clear favourite [shi2023]. Newer voices trained on human speech: 93 listeners found no loss in acceptance versus a human recording, and far better acceptance than old TTS (d about 1.5) [diel2025].
- **Do:** Spend effort on the voice before the wording. Let users set voice, speed and pause length and remember it.
- **Strength:** moderate for acceptance (ratings of 30 s and 2 min clips; no sleep outcomes).

### 4.4 Match the voice to the setting
- **Found:** Same texts, 50 listeners: excited voices were judged much eerier than calm ones (d = 1.71) and less acceptable (d = 1.36). Calm voices had lower pitch (d = 2.22) and less pitch variation (d = 1.13) [diel2025].
- **Do:** Choose low-variation, calm voices. Avoid exclamation marks, questions and lively words, which push TTS pitch up.
- **Strength:** single study.

### 4.5 Name insertion can break the spell
- **Found:** In a four-week trial of AI meditations, a listener said an odd pause around their name reminded them it was AI [mindfulagents2026].
- **Do:** Personalise through content, not by inserting a name in mid-sentence.
- **Strength:** weak (one comment).

## 5. What backfires

### 5.1 Relaxation can raise anxiety
- **Found:** 96 people (32 with generalised anxiety disorder, 34 with depression, 30 healthy). Fear of a sudden mood drop explained why anxious and, partly, depressed people became anxious during relaxation [kimnewman2019].
- **Do:** For anxious listeners: go gradually, keep some alertness, allow "a part of you can stay on watch". Never "let go completely", "surrender" or "you are now deeply relaxed". Offer a way back: feel the mattress, open the eyes.
- **Strength:** moderate for the phenomenon; the wording is our inference.

### 5.2 Unpleasant effects of meditation are common enough to plan for
- **Found:** US survey, 434 people with meditation experience: 32.3% reported some adverse effect, 10.6% some impairment, 1.2% impairment of a month or more. Anxiety, re-experiencing trauma and emotional sensitivity were most common; childhood adversity raised risk. They were just as glad to have meditated [goldberg2022]. NHS advice for relaxation audio: stop and speak to a professional if it increases distress [torbay_relax].
- **Do:** One line of permission near the start: move, open the eyes, change anchor or stop at any time. In a body scan, allow skipping areas; do not linger on chest, throat, pelvis for anxious listeners *(our inference)*. If a user mentions trauma or crisis, do not script a meditation as treatment.
- **Strength:** moderate.

### 5.3 Trying hard to sleep, and pushing thoughts away
- **Found:** Under mental load, people told to fall asleep fast took *longer* than those told to sleep whenever they liked; with little load the reverse was true [ansfield1996]. Gently trying to stay awake (paradoxical intention): 10 trials, large improvement versus passive controls, moderate versus active, and less sleep performance anxiety, but study quality was limited [janssonfrojmark2022]. A review ties insomnia to thought-control strategies and covert monitoring, and finds suppression and distraction have mixed effects [lemyre2020].
- **Do:** Ban "fall asleep now", "you must relax", "clear your mind", "stop thinking", clock talk, and any check such as "are you asleep yet?". Use "there is nothing to do", "sleep can come when it comes" / "睡不着也没关系,躺着就是休息". For sleep-worriers offer "see if you can keep your eyes gently open a little longer".
- **Strength:** moderate.

### 5.4 The breath is not everyone's anchor
- **Found:** 82 people tried three 10-min practices: 49% preferred the breath, 30% a repeated phrase, 21% an image. Over half ended up preferring something other than their first guess [andersonfarb2018].
- **Do:** Offer an alternative in the first minute: "the breath, or the sound around you, whichever is easier". For anxious users lead with sound or touch and mention breath second. Let the app remember the choice.
- **Strength:** single study. That breath focus harms anxious people is clinical opinion supported indirectly by 2.5; no direct trial was found.

### 5.5 Wording that gives choice
- **Found:** University and teacher guidance recommends invitations, a choice of anchors and freedom over eyes and posture [bangor_audio]. This is expert guidance; no trial of invitational versus directive wording was found.
- **Do:** "If you like", "you might notice", "or not" in the first third; then simplify, because constant options keep the mind working *(our inference)*. Chinese: "可以", "愿意的话", "不用勉强", not "你必须", "一定要".
- **Strength:** weak (expert guidance).

### 5.6 Never while driving; eyes-open practice works
- **Found:** NHS services say not to play relaxation recordings while driving or operating machinery [torbay_relax]. 29 novices did 10-min audio practices with eyes open and reported more mindfulness than in the control condition [white2026]. On-the-go breath practice while walking, with visual and sound cues on smart glasses, also raised mindfulness versus control [tan2023].
- **Do:** Commute mode: confirm the listener is a passenger, then eyes open, soft gaze, sounds, feet on the floor, contact with seat; 3-10 min; keep them able to hear their stop; finish alert. No body heaviness, no sleep cues.
- **Strength:** official guidance for safety; weak for benefit.

## 6. AI-written sessions and how to judge them

### 6.1 Personalised AI sessions get used more
- **Found:** LLM sessions built on an expert framework and adapted to mood, goal, technique, length, guidance level and history: 62 people, 4 weeks, 0.94 versus 0.40 practice sessions a day compared with fixed LLM scripts (p = .002), and a larger mindfulness gain (p = .023). No significant difference between conditions in mood; the figures for anxiety and sleep quality showed no clear gain. In the lab study (N = 13), 84.6% ranked the fixed version last, calling it generic [mindfulagents2026].
- **Do:** Condition on mood, goal, technique, length, guidance level and history. Ask one short question before starting; users found long input tiring. Build from expert-checked templates rather than free writing.
- **Strength:** single study (preprint).

### 6.2 Experts disliked vague wellness language
- **Found:** Experts said a plain LLM coach used vague phrases and drifted from the method. Expert ratings rose from 5.72 to 7.76 of 10 after tuning on expert material and to 8.51 with the user's reflection and technique information [mindfulagents2026].
- **Do:** Every line must give a sensation, an image, an action or a rest. Delete lines that could fit any session.
- **Strength:** single study, 2 raters.

### 6.3 But tailoring alone did not change ratings
- **Found:** Tailored versus untailored ChatGPT-3.5 prompts made no significant difference in ratings; voice quality did [diel2025].
- **Do:** Personalisation must change the technique and pacing, not only adjectives. This conflicts partly with 6.1, which measured weeks of use rather than 30 s clips.
- **Strength:** single study.

### 6.4 One clinical test of an AI-written script
- **Found:** 80 children having burn dressings: an expert-reviewed AI-written guided imagery recording gave lower pain scores than usual care (2.5 vs 4.4) [leymun2027]. No comparison with a human-written script.
- **Do:** Keep a human expert review step.
- **Strength:** single study, different population.

### 6.5 Scales we can use
- **Momentary relaxation:** Relaxation State Questionnaire, 10 items, 1-5, covering muscle tension, sleepiness, heartbeat and general relaxation; alpha 0.86 [steghaus2022]. Check licence terms before use.
- **Voice and script:** 7-point ratings for overall fit, clarity, expressiveness, naturalness [shi2023]; 0-100 eeriness and human-likeness, plus "would use" and "would recommend" [diel2025].
- **Bedtime:** Pre-Sleep Arousal Scale and Glasgow Sleep Effort Scale were used in the image-task study [beaudoin2016].
- **Script checklist** *(ours, from the findings above)*: one main technique; matches the state; word rate within budget; pauses vary by job; timed breathing is exact; an opt-out line; no banned phrases; imagery is concrete; ending fits purpose (no wake-up for sleep, clear return for daytime); words thin out.
- No validated scale or public dataset for rating meditation *scripts* was found.

## 7. Chinese-language and culturally familiar practice

### 7.1 Mindfulness for insomnia in Hong Kong adults: short-term only
- **Found:** 216 adults with chronic insomnia. An 8-week mindfulness course beat sleep education with exercise at 2 months (effect -0.360, -0.675 to -0.046) but not at 5 or 8 months [wong2017].
- **Do:** 正念 is acceptable vocabulary; do not promise lasting cure.
- **Strength:** single study, good size.

### 7.2 Muscle relaxation (渐进性肌肉放松) in Chinese patients
- **Found:** 51 isolated patients in China, 30 min a day for 5 days: lower anxiety and better sleep than routine care [liu2020].
- **Do:** 放松训练 is a plain term to use for this *(our inference)*. Shorter sessions need fewer muscle groups.
- **Strength:** single study, small, hospital setting.

### 7.3 Loving-kindness course run in China, short audio with music
- **Found:** The course in [tang2024] used about 5 min of practice after a brief explanation, delivered online, with two simple wishes (health and safety; happiness and joy) toward a friend.
- **Do:** Plain wishes such as "愿你平安,愿你安稳" work better than translated jargon *(our inference)*. Start with a friend, then oneself.
- **Strength:** single study.

### 7.4 Breath counting (数息)
- **Found:** Four studies, over 400 people: skill at counting breaths went with less mind wandering and better mood; four weeks of training improved mindfulness and reduced mind wandering [levinson2014]. These were daytime attention studies in English, not sleep studies.
- **Do:** A natural fit for "want to focus" and for Chinese listeners who know 数息: count each out-breath 1 to 10, start again when lost, no score. At bedtime keep it loose (count only to 5, losing count is welcome) *(our inference)*.
- **Strength:** moderate for attention; none found for sleep.

### 7.5 Chinese wording notes (our inference, not research)
- Short clauses of 4-10 characters, one action each. Verbs that sound natural lying down: 躺着, 靠着, 沉下去, 松开, 留意, 听见.
- Avoid literal translations such as "扫描你的身体" as a command, "带着觉知", "允许一切发生" repeated many times.
- Culturally familiar images: 屋檐雨声, 晒过的被子, 热茶, 夜里的小巷, 竹林的风. Pick one and stay with it.
- Avoid 丹田, 气, 入定 unless the listener asks for traditional practice.

## 8. Conflicts and gaps

- Relaxation: strong pooled gains for sleep quality [donato2026] against possible harm as a component of insomnia therapy [furukawa2024].
- Exhale ratio: [vandiest2014] and [laborde2021] against [meehan2024] and [birdee2023].
- Slow breathing: calms the body [moebus2026], can feel stressful to the untrained [you2021].
- Hypnotic "deeper sleep": opposite effects in high- and low-suggestible listeners [cordi2014].
- Personalisation: more use over weeks [mindfulagents2026], no rating gain in short clips [diel2025].
- Not found: any trial that varied pause length or silence share at bedtime; phase order; measured speech rate for Chinese meditation; TTS versus human voice on sleep; a trial of breath versus sound anchors in anxious people; a validated script rating scale; the relaxation section of a current Chinese insomnia guideline (documents were unreachable or did not contain it); trials of Chinese-language body scan audio at bedtime.
