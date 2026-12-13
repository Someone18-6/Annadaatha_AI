"""REAL speech-recognition benchmark on YOUR recordings and YOUR hardware: latency (median / p95, per stage) AND accuracy (WER / CER) for several decoding profiles,
so a speed-up is never accepted blindly at the cost of accuracy.

    python scripts/bench_stt.py                                  # profiles baseline + tuned, model from WHISPER_MODEL (default base)
    python scripts/bench_stt.py --models base,small --profiles baseline,tuned,greedy,hotwords --repeat 3 --threads 4
    python scripts/bench_stt.py --noise 10                       # also test every clip with added noise at 10 dB SNR (a rough stand-in for outdoor recordings)

Recordings: audio_samples/<lang>/<name>.<wav|m4a|webm|mp3|ogg> with the exact spoken sentence in <name>.txt (see audio_samples/README.txt). Farmers speaking naturally,
crop names, mixed English/Indian-language sentences, outdoor noise and different accents should all be in that folder: the benchmark is only as realistic as the clips.
Profiles:  baseline = the decoding used before this change (beam 5, full temperature ladder, timestamps on, no level normalisation)
           tuned    = the new defaults (beam 5, short temperature ladder, no timestamps, quiet audio lifted)
           greedy   = tuned + beam 1 (fastest; check the accuracy column before using it)
           hotwords = tuned + crop names of the language as decoder hints
           prompt   = tuned + the farming sentence as initial prompt
Needs faster-whisper (pip install -r backend/requirements.txt). Nothing is mocked. Writes STT_BENCHMARK.md and STT_BENCHMARK.json next to this repo's README."""
import argparse, glob, json, os, statistics, sys, time, unicodedata
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
ap = argparse.ArgumentParser(); ap.add_argument("--models", default=os.getenv("WHISPER_MODEL", "base")); ap.add_argument("--profiles", default="baseline,tuned")
ap.add_argument("--repeat", type=int, default=2); ap.add_argument("--threads", default=os.getenv("WHISPER_THREADS", "0")); ap.add_argument("--noise", type=float, default=None, help="add white noise at this SNR in dB")
ap.add_argument("--samples", default=os.path.join(ROOT, "audio_samples")); A = ap.parse_args()
os.environ["WHISPER_THREADS"] = str(A.threads); os.environ.setdefault("LOG_LEVEL", "WARNING"); os.environ.setdefault("KNOWLEDGE_DIR", os.path.join(ROOT, "backend", "knowledge"))
sys.path.insert(0, os.path.join(ROOT, "backend"))
from app import speech  # noqa: E402

PROFILES = {"baseline": dict(TEMPERATURES=(0.0, 0.2, 0.4, 0.6, 0.8, 1.0), NO_TIMESTAMPS=False, NORMALIZE=False, BEAM=5, HOTWORDS=False, USE_PROMPT=False),
            "tuned": dict(TEMPERATURES=(0.0, 0.4), NO_TIMESTAMPS=True, NORMALIZE=True, BEAM=5, HOTWORDS=False, USE_PROMPT=False),
            "greedy": dict(TEMPERATURES=(0.0, 0.4), NO_TIMESTAMPS=True, NORMALIZE=True, BEAM=1, HOTWORDS=False, USE_PROMPT=False),
            "hotwords": dict(TEMPERATURES=(0.0, 0.4), NO_TIMESTAMPS=True, NORMALIZE=True, BEAM=5, HOTWORDS=True, USE_PROMPT=False),
            "prompt": dict(TEMPERATURES=(0.0, 0.4), NO_TIMESTAMPS=True, NORMALIZE=True, BEAM=5, HOTWORDS=False, USE_PROMPT=True)}

def clean(s: str) -> str:
    s = unicodedata.normalize("NFC", s).lower().replace("‌", "").replace("‍", "")
    return " ".join("".join(ch if (unicodedata.category(ch)[0] in "LMN" or ch.isspace()) else " " for ch in s).split())
def edit(a, b) -> int:
    d = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        p, d[0] = d[0], i
        for j, y in enumerate(b, 1): p, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, p + (x != y))
    return d[len(b)]
def rss_mb():
    """Resident memory of this process in MB (psutil if installed, else the Unix peak from `resource`; None on Windows without psutil: pip install psutil)."""
    try:
        import psutil; return round(psutil.Process().memory_info().rss / 1e6)
    except Exception: pass
    try:
        import resource; v = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss; return round(v / (1e6 if sys.platform == "darwin" else 1e3))
    except Exception: return None
def pct(xs, p): xs = sorted(xs); return xs[min(len(xs) - 1, int(round(p * (len(xs) - 1))))]

clips = []
for f in sorted(glob.glob(os.path.join(A.samples, "*", "*"))):
    if f.endswith((".txt", ".gitkeep")) or not os.path.isfile(os.path.splitext(f)[0] + ".txt"): continue
    clips.append((os.path.basename(os.path.dirname(f)), f, clean(open(os.path.splitext(f)[0] + ".txt", encoding="utf-8-sig").read())))
if not clips: sys.exit(f"no recordings with a .txt reference found under {A.samples}/<lang>/")
print(f"{len(clips)} clips, languages: {sorted({c[0] for c in clips})}", file=sys.stderr)

if A.noise is not None:                                           # same clips with noise mixed in, decoded audio -> WAV bytes
    import io, wave
    import numpy as np
    from faster_whisper.audio import decode_audio
    rng = np.random.default_rng(0); noisy = []
    for lang, f, ref in clips:
        a = decode_audio(f, sampling_rate=16000); p = float((a ** 2).mean()) or 1e-9
        a = np.clip(a + rng.normal(0, (p / (10 ** (A.noise / 10))) ** 0.5, a.shape).astype("float32"), -1, 1)
        b = io.BytesIO(); w = wave.open(b, "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes((a * 32767).astype("<i2").tobytes()); w.close()
        noisy.append((lang, f + f" (+noise {A.noise:g} dB SNR)", ref, b.getvalue()))
missing_langs = [l for l in ("en", "hi", "te", "ta", "kn", "ml") if l not in {c[0] for c in clips}]
if missing_langs: print(f"WARNING: no recordings for {missing_langs}: these languages are NOT tested by this run", file=sys.stderr)
rows, report = [], {"languages_without_recordings": missing_langs, "clips": len(clips), "threads": A.threads, "cpus": os.cpu_count(), "runs": []}
for model in [m.strip() for m in A.models.split(",") if m.strip()]:
    os.environ["WHISPER_MODEL"] = model; speech._model = None; t = time.perf_counter(); speech.preload(); load_s = round(time.perf_counter() - t, 1)
    for name in [p.strip() for p in A.profiles.split(",") if p.strip()]:
        for k, v in PROFILES[name].items(): setattr(speech, k, v)
        speech._hot_cache.clear()
        for cond, items in [("clean", [(l, f, r, None) for l, f, r in clips])] + ([("noisy", noisy)] if A.noise is not None else []):
            per = []; cpu0, wall0 = time.process_time(), time.perf_counter()
            for lang, f, ref, data in items:
                best = None
                for _ in range(max(1, A.repeat)):                 # the best of N repeats is the machine's steady-state time for this clip
                    r = speech.transcribe(data if data is not None else open(f, "rb").read(), ".wav" if data is not None else os.path.splitext(f)[1], lang)
                    if best is None or r["timings"].get("total_ms", 1e9) < best["timings"].get("total_ms", 1e9): best = r
                hyp = clean(best["text"]); t = best.get("timings", {})
                per.append({"lang": lang, "file": os.path.basename(f), "cer": edit(ref, hyp) / max(len(ref), 1), "wer": edit(ref.split(), hyp.split()) / max(len(ref.split()), 1), "uncertain": best["uncertain"],
                            "reason": best.get("reason"), "conf": best.get("transcript_confidence"), "total_ms": t.get("total_ms"), "decode_ms": t.get("decode_ms"), "preprocess_ms": t.get("preprocess_ms"),
                            "whisper_ms": t.get("whisper_ms"), "passes": t.get("passes"), "audio_s": t.get("audio_s"), "rtf": t.get("rtf"), "hyp": best["text"]})
            cores = round((time.process_time() - cpu0) / max(time.perf_counter() - wall0, 1e-9), 2); mem = rss_mb()      # average CPU cores busy during this run; process memory with the model loaded
            for lang in sorted({p["lang"] for p in per}) + ["ALL"]:
                xs = [p for p in per if lang == "ALL" or p["lang"] == lang]; ms = [p["total_ms"] for p in xs if p["total_ms"] is not None]
                if not ms: continue
                row = {"model": model, "profile": name, "audio": cond, "lang": lang, "clips": len(xs), "median_ms": round(statistics.median(ms)), "p95_ms": round(pct(ms, 0.95)) if len(ms) >= 5 else None,
                       "median_decode_ms": round(statistics.median(p["decode_ms"] or 0 for p in xs)), "median_whisper_ms": round(statistics.median(p["whisper_ms"] or 0 for p in xs)),
                       "median_rtf": round(statistics.median(p["rtf"] for p in xs if p["rtf"] is not None), 2) if any(p["rtf"] is not None for p in xs) else None,
                       "mean_wer": round(statistics.mean(p["wer"] for p in xs), 3), "mean_cer": round(statistics.mean(p["cer"] for p in xs), 3),
                       "sent_for_review": sum(p["uncertain"] for p in xs), "rejected": sum(1 for p in xs if p["reason"]), "cpu_cores_used": cores if lang == "ALL" else None, "ram_mb": mem if lang == "ALL" else None}
                rows.append(row); print(json.dumps(row), file=sys.stderr)
            report["runs"].append({"model": model, "profile": name, "audio": cond, "model_load_s": load_s, "clips": per})
cols = ["model", "profile", "audio", "lang", "clips", "median_ms", "p95_ms", "median_decode_ms", "median_whisper_ms", "median_rtf", "mean_wer", "mean_cer", "sent_for_review", "rejected", "cpu_cores_used", "ram_mb"]
md = ["# STT benchmark (real recordings, real model, this machine)", "", f"CPUs: {os.cpu_count()}, WHISPER_THREADS={A.threads}, repeats per clip: {A.repeat} (best kept). p95 is only shown for 5 or more clips.",
      ("**Languages with NO recordings, therefore NOT tested: " + ", ".join(missing_langs) + "**") if missing_langs else "All six languages have recordings.",
      "WER/CER are against the .txt reference after removing punctuation; lower is better. A profile is only an improvement if it is faster AND its WER/CER is not worse.", "",
      "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)] + ["| " + " | ".join("" if r[c] is None else str(r[c]) for c in cols) + " |" for r in rows]
open(os.path.join(ROOT, "STT_BENCHMARK.md"), "w", encoding="utf-8").write("\n".join(md) + "\n"); json.dump(report, open(os.path.join(ROOT, "STT_BENCHMARK.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("\n".join(md))
