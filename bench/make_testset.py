"""Build the spoken test set (bench/audio/*.wav + bench/testset.json).

Speech is generated with macOS `say` (Apple voices) so neither Qwen nor Doubao voices are
used to make the test input — keeps the ASR comparison fair. Replace/extend with real
recordings from the team (same file names, edit testset.json) for a more honest test.

Usage: .venv/bin/python bench/make_testset.py"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

UTTERANCES = [
    # id, lang, voice, text
    ("zh1", "zh", "Tingting", "今天加班到很晚，老板又临时改需求，我真的好累。"),
    ("zh2", "zh", "Tingting", "我有点担心明天的汇报，躺在床上一直睡不着。"),
    ("zh3", "zh", "Flo (Chinese (China mainland))", "今天和好朋友吃了火锅，聊得很开心。"),
    ("zh4", "zh", "Tingting", "最近总是半夜醒来，然后就很难再睡着了。"),
    ("zh5", "zh", "Flo (Chinese (China mainland))", "我想睡了，可以给我放一段冥想吗？"),
    ("en1", "en", "Samantha", "I had a really long day at work and I feel completely drained."),
    ("en2", "en", "Samantha", "I keep thinking about my presentation tomorrow and I can't relax."),
    ("en3", "en", "Flo (English (US))", "Today I went for a walk by the river and it was so peaceful."),
    ("en4", "en", "Samantha", "My roommate was noisy again, and I'm a little annoyed."),
    ("en5", "en", "Flo (English (US))", "I'm ready to sleep now. Can you guide me through a meditation?"),
    ("mix1", "mix", "Tingting", "今天的 meeting 开了三个小时，我的 manager 一直在 push 我们。"),
    ("mix2", "mix", "Tingting", "明天有个 deadline，我有点 stressed，睡不着。"),
    ("mix3", "mix", "Flo (Chinese (China mainland))", "我今天去了 gym，然后又点了 bubble tea，有点小开心。"),
    ("mix4", "mix", "Tingting", "我跟 roommate 吵了一架，现在 mood 很差。"),
    ("mix5", "mix", "Flo (Chinese (China mainland))", "可以陪我做一个 breathing exercise 吗？"),
]

# Sentences for the TTS comparison (same text for every engine)
TTS_SENTENCES = [
    ("chat_zh", "zh", "chat", "今天辛苦了。先把烦恼放一放，抱紧我，慢慢放松下来吧。"),
    ("chat_en", "en", "chat", "You did enough today. Let's put the worries down, and just rest for a while."),
    ("chat_mix", "zh", "chat", "那个 meeting 一定很累吧，现在不用想 deadline 了，好好休息。"),
    ("med_zh", "zh", "meditation", "慢慢地吸气，感受空气流进身体。再缓缓地呼出来，让肩膀轻轻沉下去。"),
    ("med_en", "en", "meditation", "Breathe in slowly, and feel the air fill your body. Now breathe out, and let your shoulders soften."),
]


def main():
    out = HERE / "audio"
    out.mkdir(exist_ok=True)
    items = []
    for uid, lang, voice, text in UTTERANCES:
        aiff, wav = out / f"{uid}.aiff", out / f"{uid}.wav"
        subprocess.run(["say", "-v", voice, "-o", str(aiff), text], check=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(aiff), "-ar", "16000", "-ac", "1", str(wav)],
                       check=True)
        aiff.unlink()
        items.append({"id": uid, "lang": lang, "voice": voice, "text": text, "wav": f"audio/{uid}.wav"})
    data = {"utterances": items,
            "tts_sentences": [{"id": i, "lang": l, "style": s, "text": t} for i, l, s, t in TTS_SENTENCES]}
    (HERE / "testset.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {len(items)} utterances to {out}")


if __name__ == "__main__":
    main()
