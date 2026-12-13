"""REAL text-to-speech benchmark against the RUNNING backend (and through it IndicF5 / the fallback engine), per language, on your hardware.
    python scripts/bench_tts.py --api http://localhost:8080 [--langs hi,te,ta,kn,ml,en] [--repeat 3] [--save out_wavs/]
For each language it measures, with the clip cache bypassed (unique text each time):
  * time-to-first-audio  = time until the FIRST chunk of a typical answer is back (what the farmer waits for), median and p95
  * full-answer time, audio seconds produced and the real-time factor (synthesis time / audio length; below 1.0 = faster than speech)
  * which engine served it, queue and model time from the X-TTS-* headers, and failures / fallbacks
and then the cached replay time. Audio QUALITY cannot be scored by a script: use --save and listen to every language (pronunciation, clarity, clipped endings),
especially before lowering INDICF5_NFE_STEP. Writes TTS_BENCHMARK.md. Uses only the standard library."""
import argparse, json, os, statistics, sys, time, urllib.request, urllib.error
ap = argparse.ArgumentParser(); ap.add_argument("--api", default="http://localhost:8080"); ap.add_argument("--langs", default="hi,te,ta,kn,ml,en"); ap.add_argument("--repeat", type=int, default=3); ap.add_argument("--save", default=None)
A = ap.parse_args(); API = A.api.rstrip("/")
# A realistic two-sentence answer per language (first sentence = first chunk). {n} makes every request unique so the cache cannot answer.
TEXT = {"en": ["Yellow leaves in paddy often come from a nutrient shortage. Check number {n}: are the older leaves or the newer leaves turning yellow first?"],
        "hi": ["धान की पत्तियाँ अक्सर पोषक तत्वों की कमी से पीली होती हैं। जाँच {n}: पहले पुरानी पत्तियाँ पीली हो रही हैं या नई?"],
        "te": ["వరి ఆకులు తరచుగా పోషకాల లోపం వల్ల పసుపు రంగులోకి మారుతాయి. పరిశీలన {n}: ముందు పాత ఆకులా లేక కొత్త ఆకులా పసుపు అవుతున్నాయి?"],
        "ta": ["நெல் இலைகள் பெரும்பாலும் ஊட்டச்சத்து குறைவால் மஞ்சளாகின்றன. சோதனை {n}: முதலில் பழைய இலைகளா புதிய இலைகளா மஞ்சளாகின்றன?"],
        "kn": ["ಭತ್ತದ ಎಲೆಗಳು ಹೆಚ್ಚಾಗಿ ಪೋಷಕಾಂಶದ ಕೊರತೆಯಿಂದ ಹಳದಿಯಾಗುತ್ತವೆ. ಪರಿಶೀಲನೆ {n}: ಮೊದಲು ಹಳೆಯ ಎಲೆಗಳೇ ಅಥವಾ ಹೊಸ ಎಲೆಗಳೇ ಹಳದಿಯಾಗುತ್ತಿವೆ?"],
        "ml": ["നെല്ലിന്റെ ഇലകൾ പലപ്പോഴും പോഷകക്കുറവ് കാരണം മഞ്ഞയാകുന്നു. പരിശോധന {n}: ആദ്യം പഴയ ഇലകളാണോ പുതിയ ഇലകളാണോ മഞ്ഞയാകുന്നത്?"]}

def post(path, body, timeout=600):
    req = urllib.request.Request(API + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}); t = time.perf_counter()
    with urllib.request.urlopen(req, timeout=timeout) as r: data = r.read(); return data, dict(r.headers), (time.perf_counter() - t) * 1000
def pct(xs, p): xs = sorted(xs); return xs[min(len(xs) - 1, int(round(p * (len(xs) - 1))))]

try: status = json.load(urllib.request.urlopen(API + "/api/tts/status", timeout=20))
except Exception as e: sys.exit(f"backend not reachable at {API}: {e}")
print(json.dumps({"engine": status.get("engine"), "model_loaded": status.get("model_loaded"), "threads": status.get("threads"), "indicf5": (status.get("indicf5_service") or {}).get("settings")}), file=sys.stderr)
rows = []
for lang in [l.strip() for l in A.langs.split(",") if l.strip() in TEXT]:
    info = (status.get("languages") or {}).get(lang, {}); first, full, rtfs, model, queue, fails = [], [], [], [], [], 0; last_chunks = None
    for i in range(A.repeat):
        text = TEXT[lang][0].format(n=int(time.time() * 1000) % 100000 + i)
        try:
            chunks = json.loads(post("/api/tts/plan", {"text": text, "language": lang})[0])["chunks"]; t_first = t_all = audio = 0.0
            for j, ch in enumerate(chunks):
                wav, h, ms = post("/api/tts", {"text": ch, "language": lang}); t_all += ms; audio += float(h.get("X-Audio-Seconds") or 0)
                if j == 0: t_first = ms
                if h.get("X-TTS-Model-Ms"): model.append(float(h["X-TTS-Model-Ms"]))
                if h.get("X-TTS-Queue-Ms"): queue.append(float(h["X-TTS-Queue-Ms"]))
                if A.save: os.makedirs(A.save, exist_ok=True); open(os.path.join(A.save, f"{lang}_{i}_{j}.wav"), "wb").write(wav)
            first.append(t_first); full.append(t_all); last_chunks = chunks
            if audio: rtfs.append(t_all / 1000 / audio)
        except (urllib.error.URLError, urllib.error.HTTPError, OSError, ValueError) as e:
            fails += 1; print(f"{lang}: request failed: {e}", file=sys.stderr)
    cached = None
    if last_chunks:
        try: cached = round(post("/api/tts", {"text": last_chunks[0], "language": lang})[2])
        except Exception: pass
    row = {"lang": lang, "engine": info.get("engine") or status.get("engine"), "available": info.get("available"), "runs": len(first), "failed": fails,
           "first_audio_median_ms": round(statistics.median(first)) if first else None, "first_audio_p95_ms": round(pct(first, 0.95)) if len(first) >= 5 else None,
           "full_answer_median_ms": round(statistics.median(full)) if full else None, "median_rtf": round(statistics.median(rtfs), 2) if rtfs else None,
           "model_median_ms": round(statistics.median(model)) if model else None, "queue_median_ms": round(statistics.median(queue)) if queue else None, "cached_replay_ms": cached}
    rows.append(row); print(json.dumps(row, ensure_ascii=False), file=sys.stderr)
cols = list(rows[0]) if rows else []
md = ["# TTS benchmark (running backend, real engine, this machine)", "", f"API {API}, engine `{status.get('engine')}`, repeats {A.repeat}. p95 is shown only for 5 or more runs. RTF below 1.0 means faster than real time.",
      "IndicF5 serves hi/te/ta/kn/ml; it has no English, so `en` is whatever fallback voice is configured. Listen to the saved clips: this table says nothing about pronunciation quality.", "",
      "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)] + ["| " + " | ".join("" if r[c] is None else str(r[c]) for c in cols) + " |" for r in rows]
open("TTS_BENCHMARK.md", "w", encoding="utf-8").write("\n".join(md) + "\n"); print("\n".join(md))
