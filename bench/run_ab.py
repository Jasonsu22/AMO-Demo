"""A/B(/C) benchmark: the same tests on every engine stack.

    .venv/bin/python bench/run_ab.py                       # every stack that has credentials
    .venv/bin/python bench/run_ab.py --stacks local,volc   # pick stacks
    .venv/bin/python bench/run_ab.py --sections asr,tts    # pick sections

Sections
  asr   accuracy (CER for zh/mixed, WER for en) and latency on bench/testset.json audio
  llm   chat replies to each test sentence: first-token latency, speed, language match, length
  tts   first-audio latency, real-time factor, intelligibility (re-transcribed by ONE fixed ASR)
        -> WAVs for the blind listening test
  e2e   full voice turn: end of user speech -> first reply audio (the <1.5 s target)
  med   meditation phase generation: time, usable lines, format errors; renders a sample
  judge LLM-as-judge scores of the chat replies (uses every available online LLM as judge)

Writes bench/results/<timestamp>/{results.json, report.md, listen.html, audio/...} and
points bench/results/latest at it (served by the demo at /results/latest/)."""
from __future__ import annotations

import argparse
import json
import random
import re
import shutil
import statistics as st
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

import jiwer  # noqa: E402
import numpy as np  # noqa: E402

from amo.audio import detect_lang, read_wav, resample, write_wav  # noqa: E402
from amo.config import SETTINGS  # noqa: E402
from amo.pipeline import chat_turn  # noqa: E402
from amo.prompts import CHAT_SYSTEM, JUDGE_SYSTEM  # noqa: E402
from amo.registry import available, build, get_asr, prewarm  # noqa: E402

PUNCT = re.compile(r"[\s\.,!?;:'\"，。！？；：、“”‘’（）()\-…—]+")


def norm(s: str) -> str:
    return PUNCT.sub("", s.lower())


def error_rate(ref: str, hyp: str, lang: str) -> float:
    if lang == "en":
        r = re.sub(r"[^\w\s']", " ", ref.lower()).split()
        h = re.sub(r"[^\w\s']", " ", hyp.lower()).split()
        return jiwer.wer(" ".join(r), " ".join(h) or "∅")
    # character error rate; english words in mixed sentences count per letter
    return jiwer.cer(norm(ref), norm(hyp) or "∅")


def mean(xs):
    xs = [x for x in xs if x is not None]
    return round(st.mean(xs), 3) if xs else None


def p90(xs):
    xs = sorted(x for x in xs if x is not None)
    return round(xs[min(len(xs) - 1, int(0.9 * len(xs)))], 3) if xs else None


# ------------------------------------------------------------------ sections

def run_asr(stack, ts):
    rows = []
    for u in ts["utterances"]:
        audio, _ = read_wav(HERE / u["wav"])
        r = stack.asr.transcribe(audio)
        rows.append({"id": u["id"], "lang": u["lang"], "ref": u["text"], "hyp": r.text, "sec": round(r.seconds, 3),
                     "err": round(error_rate(u["text"], r.text, u["lang"]), 3)})
    by = {lg: mean([x["err"] for x in rows if x["lang"] == lg]) for lg in ("zh", "en", "mix")}
    return {"rows": rows, "summary": {"err_zh_cer": by["zh"], "err_en_wer": by["en"], "err_mix_cer": by["mix"],
                                      "latency_mean_s": mean([x["sec"] for x in rows]),
                                      "latency_p90_s": p90([x["sec"] for x in rows])}}


def run_llm(stack, ts):
    rows = []
    for u in ts["utterances"]:
        msgs = [{"role": "system", "content": CHAT_SYSTEM}, {"role": "user", "content": u["text"]}]
        t0 = time.perf_counter(); first = None; out = ""
        for d in stack.llm.stream(msgs, max_tokens=160, temperature=0.7):
            first = first or time.perf_counter() - t0
            out += d
        total = time.perf_counter() - t0
        rl = detect_lang(out)
        ok = (rl == "en") == (u["lang"] == "en")
        rows.append({"id": u["id"], "lang": u["lang"], "prompt": u["text"], "reply": out.strip(),
                     "first_token_s": round(first or total, 3), "total_s": round(total, 3),
                     "chars": len(out.strip()), "lang_match": ok,
                     "has_markup": bool(re.search(r"[*#\-•]\s|\d\.\s|[\U0001F300-\U0001FAFF]", out))})
    return {"rows": rows, "summary": {
        "first_token_mean_s": mean([r["first_token_s"] for r in rows]),
        "first_token_p90_s": p90([r["first_token_s"] for r in rows]),
        "reply_total_mean_s": mean([r["total_s"] for r in rows]),
        "reply_chars_mean": mean([r["chars"] for r in rows]),
        "lang_match_rate": round(sum(r["lang_match"] for r in rows) / len(rows), 3),
        "markup_rate": round(sum(r["has_markup"] for r in rows) / len(rows), 3)}}


def run_tts(stack, ts, outdir, judge_asr):
    rows = []
    for s in ts["tts_sentences"]:
        style = SETTINGS.meditation_style if s["style"] == "meditation" else SETTINGS.chat_style
        tts = stack.med_tts if s["style"] == "meditation" else stack.tts
        t0 = time.perf_counter(); first = None; chunks = []
        for c in tts.stream(s["text"], style=style, lang=s["lang"]):
            if len(c):
                first = first or time.perf_counter() - t0
                chunks.append(c)
        total = time.perf_counter() - t0
        audio = np.concatenate(chunks) if chunks else np.zeros(1, np.float32)
        dur = len(audio) / tts.sample_rate
        rel = f"audio/tts_{s['id']}__{slug(stack.label)}.wav"
        write_wav(outdir / rel, audio, tts.sample_rate)
        back = judge_asr.transcribe(resample(audio, tts.sample_rate, 16000)).text
        lang = "en" if s["lang"] == "en" else "zh"
        rows.append({"id": s["id"], "style": s["style"], "text": s["text"], "wav": rel,
                     "first_audio_s": round(first or total, 3), "synth_s": round(total, 3),
                     "audio_s": round(dur, 2), "rtf": round(total / dur, 3) if dur else None,
                     "chars_per_s": round(len(norm(s["text"])) / dur, 2) if dur else None,
                     "asr_back": back, "intelligibility_err": round(error_rate(s["text"], back, lang), 3)})
    return {"rows": rows, "summary": {
        "first_audio_mean_s": mean([r["first_audio_s"] for r in rows]),
        "rtf_mean": mean([r["rtf"] for r in rows]),
        "intelligibility_err_mean": mean([r["intelligibility_err"] for r in rows]),
        "meditation_chars_per_s": mean([r["chars_per_s"] for r in rows if r["style"] == "meditation"]),
        "chat_chars_per_s": mean([r["chars_per_s"] for r in rows if r["style"] == "chat"])}}


def run_e2e(stack, ts):
    rows = []
    for u in [x for x in ts["utterances"] if x["id"][-1] in "123"]:
        audio, _ = read_wav(HERE / u["wav"])
        for j in prewarm(stack):  # the demo does this while the user is still talking
            j.join()
        tm = {}
        for ev in chat_turn(stack, None, audio16k=audio, log=False):
            if ev.type == "done":
                tm = ev.timings
        rows.append({"id": u["id"], "lang": u["lang"], **{k: tm.get(k) for k in (
            "asr_s", "llm_first_token_s", "first_sentence_s", "first_audio_s", "total_s", "error")}})
    fa = [r["first_audio_s"] for r in rows]
    return {"rows": rows, "summary": {"first_audio_mean_s": mean(fa), "first_audio_p90_s": p90(fa),
                                      "under_1_5s_rate": round(sum(1 for x in fa if x and x < 1.5) / len(fa), 3)}}


def run_med(stack, ts, outdir):
    from amo import meditation as med
    rows = []
    for lang in ("zh", "en"):
        plan = med.MeditationPlan(lang=lang, minutes=8, recap=(
            "加班很累，担心明天的汇报" if lang == "zh" else "long day at work, worried about tomorrow's presentation"))
        t0 = time.perf_counter()
        segs = med.write_phase(stack.llm, plan, "settle", 6)
        body = med.write_phase(stack.llm, plan, "body", 10)
        gen_s = time.perf_counter() - t0
        pieces = list(med.render(stack.med_tts, iter(segs[:5]), lang))
        sr = stack.med_tts.sample_rate
        mix = med.mixdown(pieces, med.load_music(sr), sr, fade_s=4)
        rel = f"audio/med_{lang}__{slug(stack.label)}.wav"
        write_wav(outdir / rel, mix, sr)
        rows.append({"lang": lang, "gen_s": round(gen_s, 2), "settle_lines": len(segs), "body_lines": len(body),
                     "fallback_used": any(p["fallback"] for p in plan.log),
                     "pause_mean_s": mean([s.gap_after for s in segs + body]),
                     "render_s": round(sum(p.tts_s for p in pieces), 2),
                     "sample_audio_s": round(len(mix) / sr, 1), "wav": rel,
                     "script": [f"{s.text} [{s.gap_after:g}s]" for s in segs + body]})
    return {"rows": rows, "summary": {"two_phase_gen_mean_s": mean([r["gen_s"] for r in rows]),
                                      "fallback_rate": mean([1.0 if r["fallback_used"] else 0.0 for r in rows])}}


def run_judge(results, judges):
    """Each available online LLM scores every stack's replies (blind, shuffled labels)."""
    stacks = [s for s in results if "llm" in results[s]]
    if len(stacks) < 1 or not judges:
        return None
    scores = {s: [] for s in stacks}
    per_judge = {}
    for jname, jllm in judges.items():
        per_judge[jname] = {s: [] for s in stacks}
        n = len(results[stacks[0]]["llm"]["rows"])
        for i in range(n):
            prompt = results[stacks[0]]["llm"]["rows"][i]["prompt"]
            order = stacks[:]
            random.Random(i).shuffle(order)
            labels = "ABCDEFG"[: len(order)]
            cands = "\n".join(f"{lab}: {results[s]['llm']['rows'][i]['reply']}" for lab, s in zip(labels, order))
            sys_prompt = JUDGE_SYSTEM.replace('"B": {...}', ", ".join(f'"{lab}": {{...}}' for lab in labels))
            msg = [{"role": "system", "content": sys_prompt},
                   {"role": "user", "content": f"User said: {prompt}\n\nCandidates:\n{cands}"}]
            try:
                txt = "".join(jllm.stream(msg, max_tokens=400, temperature=0.0, long=True))
                js = json.loads(re.search(r"\{.*\}", txt, re.S).group(0))
                for lab, s in zip(labels, order):
                    sc = js.get(lab, {})
                    v = mean([float(sc.get(k, 0)) for k in ("warmth", "fit", "language", "spoken")])
                    scores[s].append(v); per_judge[jname][s].append(v)
            except Exception as e:  # skip unparseable judgement
                print("judge error", jname, e)
    per_judge = {j: d for j, d in per_judge.items() if any(d.values())}  # drop judges that never answered
    if not per_judge:
        return None
    return {"overall_1to5": {s: mean(v) for s, v in scores.items()},
            "by_judge": {j: {s: mean(v) for s, v in d.items()} for j, d in per_judge.items()}}


# ------------------------------------------------------------------ report

def slug(s: str) -> str:
    return re.sub(r"[^a-zA-Z0-9]+", "-", s).strip("-")


def write_report(outdir, results, judge, meta):
    L = [f"# Voice stack A/B report — {meta['time']}", "",
         f"Stacks: {', '.join(results)} · machine: {meta['machine']}", "",
         "Lower is better for latency / error rates; higher is better for judge scores. "
         "Latencies for online stacks include the network from this Mac.", ""]

    def table(title, section, keys):
        L.extend([f"## {title}", "", "| metric | " + " | ".join(results) + " |",
                  "|---|" + "---|" * len(results)])
        for k in keys:
            L.append(f"| {k} | " + " | ".join(str(results[s].get(section, {}).get("summary", {}).get(k, "–"))
                                             for s in results) + " |")
        L.append("")

    table("End-to-end voice turn (speech end → first reply audio)", "e2e",
          ["first_audio_mean_s", "first_audio_p90_s", "under_1_5s_rate"])
    table("ASR", "asr", ["err_zh_cer", "err_en_wer", "err_mix_cer", "latency_mean_s", "latency_p90_s"])
    table("LLM (chat)", "llm", ["first_token_mean_s", "first_token_p90_s", "reply_total_mean_s",
                                "reply_chars_mean", "lang_match_rate", "markup_rate"])
    table("TTS", "tts", ["first_audio_mean_s", "rtf_mean", "intelligibility_err_mean",
                         "chat_chars_per_s", "meditation_chars_per_s"])
    table("Meditation script", "med", ["two_phase_gen_mean_s", "fallback_rate"])
    if judge:
        L.extend(["## LLM-as-judge (1–5, mean of warmth / fit / language / spoken)", "",
                  "| judge | " + " | ".join(results) + " |", "|---|" + "---|" * len(results),
                  "| **overall** | " + " | ".join(str(judge["overall_1to5"].get(s)) for s in results) + " |"])
        for j, d in judge["by_judge"].items():
            L.append(f"| {j} | " + " | ".join(str(d.get(s)) for s in results) + " |")
        L.extend(["", "_Judges may favour their own vendor's style; compare the per-judge rows._", ""])
    L.extend(["## Sample replies", ""])
    first = next(iter(results.values()))
    for i, row in enumerate(first.get("llm", {}).get("rows", [])[:15]):
        L.append(f"**{row['id']}** · {row['prompt']}")
        for s in results:
            rr = results[s].get("llm", {}).get("rows", [])
            if i < len(rr):
                L.append(f"- *{s}* ({rr[i]['first_token_s']}s): {rr[i]['reply']}")
        L.append("")
    L.extend(["## ASR transcripts", "", "| id | ref | " + " | ".join(results) + " |",
              "|---|---|" + "---|" * len(results)])
    for i, row in enumerate(first.get("asr", {}).get("rows", [])):
        cells = []
        for s in results:
            rr = results[s].get("asr", {}).get("rows", [])
            cells.append(f"{rr[i]['hyp']} ({rr[i]['err']})" if i < len(rr) else "–")
        L.append(f"| {row['id']} | {row['ref']} | " + " | ".join(cells) + " |")
    L.extend(["", "Listen and vote blind: open `listen.html` (or /results/latest/listen.html in the demo)."])
    (outdir / "report.md").write_text("\n".join(L), encoding="utf-8")


def write_listen(outdir, results):
    """Blind listening page: per sentence, clips from every stack in random order."""
    items = []
    for sec in ("tts", "med"):
        first = next(iter(results.values())).get(sec, {}).get("rows", [])
        for i, row in enumerate(first):
            clips = []
            for s in results:
                rr = results[s].get(sec, {}).get("rows", [])
                if i < len(rr):
                    clips.append({"stack": s, "wav": rr[i]["wav"]})
            items.append({"id": row.get("id", f"med_{row.get('lang')}"),
                          "text": row.get("text") or " / ".join(row.get("script", [])[:3]), "clips": clips})
    html = (HERE / "listen_template.html").read_text(encoding="utf-8")
    (outdir / "listen.html").write_text(html.replace("__ITEMS__", json.dumps(items, ensure_ascii=False)),
                                        encoding="utf-8")


# ------------------------------------------------------------------ main

def main():
    ap = argparse.ArgumentParser()
    av = [k for k, v in available().items() if v]
    ap.add_argument("--stacks", default=",".join(av))
    ap.add_argument("--sections", default="asr,llm,tts,e2e,med,judge")
    a = ap.parse_args()
    stacks = [s.strip() for s in a.stacks.split(";" if ";" in a.stacks else ",") if s.strip()]
    sections = set(a.sections.split(","))
    ts = json.loads((HERE / "testset.json").read_text(encoding="utf-8"))
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    outdir = HERE / "results" / stamp
    (outdir / "audio").mkdir(parents=True, exist_ok=True)
    judge_asr = get_asr("local").load()  # one fixed ASR judges every TTS (fair)

    results: dict = {}
    for spec in stacks:
        stack = build(spec)
        print(f"\n=== {stack.label} ===", flush=True)
        for comp in (stack.asr, stack.llm, stack.tts, stack.med_tts):
            if hasattr(comp, "load"):
                comp.load()
        res = results.setdefault(stack.label, {"models": {"asr": stack.asr.name, "llm": stack.llm.name,
                                                          "tts": stack.tts.name, "med_tts": stack.med_tts.name}})
        for sec, fn in (("asr", lambda: run_asr(stack, ts)), ("llm", lambda: run_llm(stack, ts)),
                        ("tts", lambda: run_tts(stack, ts, outdir, judge_asr)), ("e2e", lambda: run_e2e(stack, ts)),
                        ("med", lambda: run_med(stack, ts, outdir))):
            if sec not in sections:
                continue
            t = time.perf_counter()
            try:
                res[sec] = fn()
                print(f"  {sec:4s} {time.perf_counter()-t:6.1f}s  {res[sec]['summary']}", flush=True)
            except Exception as e:
                res[sec] = {"error": f"{type(e).__name__}: {e}", "summary": {}}
                print(f"  {sec:4s} FAILED {e}", flush=True)
                traceback.print_exc()

    judge = None
    if "judge" in sections and "llm" in sections:
        judges = {}
        if available()["aliyun"]:
            judges[f"aliyun:{SETTINGS.online.llm_long}"] = build("aliyun").llm
        if available()["volc"]:
            judges[f"volc:{SETTINGS.volc.llm_long}"] = build("volc").llm
        judge = run_judge(results, judges)

    import platform
    meta = {"time": stamp, "machine": f"{platform.machine()} {platform.mac_ver()[0]}"}
    (outdir / "results.json").write_text(json.dumps({"meta": meta, "results": results, "judge": judge},
                                                    ensure_ascii=False, indent=2), encoding="utf-8")
    write_report(outdir, results, judge, meta)
    write_listen(outdir, results)
    latest = HERE / "results" / "latest"
    if latest.is_symlink() or latest.exists():
        latest.unlink() if latest.is_symlink() else shutil.rmtree(latest)
    latest.symlink_to(stamp)
    print(f"\nreport: {outdir/'report.md'}")


if __name__ == "__main__":
    main()
