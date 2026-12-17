"""Benchmark local Qwen (MLX) for the pillow's two LLM jobs:
1. companion chat turn (short reply, first-token latency matters)
2. meditation script generation (long output, throughput matters)

Usage: .venv/bin/python local/bench_llm.py mlx-community/Qwen3.5-4B-MLX-4bit
"""
import sys
import time

from mlx_lm import load, stream_generate
from mlx_lm.sample_utils import make_sampler

MODEL = sys.argv[1] if len(sys.argv) > 1 else "mlx-community/Qwen3.5-2B-MLX-4bit"

CHAT_SYSTEM = (
    "You are a gentle bedtime companion inside a plush pillow. Reply in the same "
    "language the user speaks (Chinese or English; mix if they mix). Keep replies to "
    "1-3 short spoken sentences, warm and calm, no lists, no emoji."
)
MED_SYSTEM = (
    "You write guided sleep meditations to be read aloud by TTS. Output plain spoken "
    "text only. Insert pause markers like [pause 4s] between phrases; follow a breathing "
    "rhythm of inhale 4s, exhale 6s. Speak slowly and softly."
)

CASES = [
    ("chat-zh", CHAT_SYSTEM, "今天加班到好晚，老板又临时改需求，感觉好累。", 120),
    ("chat-en", CHAT_SYSTEM, "I couldn't stop thinking about my presentation tomorrow.", 120),
    ("chat-mix", CHAT_SYSTEM, "今天的 meeting 好 stressful，我还是有点睡不着。", 120),
    ("meditation-zh", MED_SYSTEM,
     "用户今晚聊到：加班很累、担心明天的汇报。请写一段约 3 分钟的中文睡前冥想引导语。", 700),
    ("meditation-en", MED_SYSTEM,
     "Tonight the user talked about work stress and a presentation tomorrow. "
     "Write a ~3 minute English sleep meditation.", 700),
]


def main() -> None:
    t0 = time.perf_counter()
    model, tok = load(MODEL)
    print(f"# {MODEL}  load {time.perf_counter() - t0:.1f}s\n")
    sampler = make_sampler(temp=0.7, top_p=0.9)
    for name, system, user, max_tokens in CASES:
        msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        try:
            prompt = tok.apply_chat_template(msgs, add_generation_prompt=True,
                                             enable_thinking=False, tokenize=False)
        except TypeError:
            prompt = tok.apply_chat_template(msgs, add_generation_prompt=True, tokenize=False)
        start = time.perf_counter()
        ttft = None
        text = ""
        last = None
        for r in stream_generate(model, tok, prompt, max_tokens=max_tokens, sampler=sampler):
            if ttft is None:
                ttft = time.perf_counter() - start
            text += r.text
            last = r
        total = time.perf_counter() - start
        print(f"## {name}: TTFT {ttft*1000:.0f} ms | {last.generation_tokens} tok "
              f"| {last.generation_tps:.1f} tok/s | total {total:.1f}s | peak mem {last.peak_memory:.2f} GB")
        print(text.strip()[:600] + ("..." if len(text) > 600 else ""))
        print()


if __name__ == "__main__":
    main()
