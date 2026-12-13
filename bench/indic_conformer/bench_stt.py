"""ISOLATED speech-to-text benchmark: faster-whisper (as the app runs it) vs AI4Bharat IndicConformer (CTC and RNNT) on IDENTICAL audio.
Nothing here is imported by the app, nothing in the app is changed, and nothing is downloaded until you run an engine for real.

Layout of your recordings (same as audio_samples/README.txt, plus two optional files):
    audio_samples/te/te_001.wav     the recording (real human speech, not TTS)
    audio_samples/te/te_001.txt     exact sentence spoken, in the language's own script
    audio_samples/te/te_001.tags    optional, one line, comma separated: natural,pause,agri,accent,codemix,noisy,short
    audio_samples/te/te_001.terms   optional, one agricultural term per line, in the script you expect in the transcript (crop / pest / fertiliser names)

Steps (each engine runs in its OWN process so its peak RAM is its own):
    python bench/indic_conformer/bench_stt.py --plan                                  # what would be downloaded, this machine's CPU/RAM. No download.
    python bench/indic_conformer/bench_stt.py --engine whisper   --whisper-model small
    python bench/indic_conformer/bench_stt.py --engine conformer_ctc  --revision <commit hash from the model page>
    python bench/indic_conformer/bench_stt.py --engine conformer_rnnt --revision <commit hash>
    python bench/indic_conformer/bench_stt.py --report                                # merges results/*.json -> results/REPORT.md
    python bench/indic_conformer/bench_stt.py --selftest                              # checks this harness with FAKE engines; its numbers mean nothing

The conformer needs HF_TOKEN in the environment (the model is gated: accept its terms on the model page first). The token is never printed or stored.
Language is ALWAYS the one in the folder name, passed to the model (manual selection, never auto-detect), for both engines.
Latency = model inference only on already-decoded 16 kHz mono audio (decode is shared and excluded). The app's Whisper script-retry second pass is NOT included, so Whisper is not penalised here."""
import argparse, glob, json, os, re, statistics, sys, time, unicodedata

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(HERE, "results"); REPO = "ai4bharat/indic-conformer-600m-multilingual"
LANGS = ["te", "ta", "kn", "ml", "hi", "en"]
CONFORMER_LANGS = {"te", "ta", "kn", "ml", "hi"}          # the model card lists 22 Indian languages; English is NOT among them

# ------------------------------------------------------------------ metrics
def norm(s: str) -> str:
    s = unicodedata.normalize("NFC", s or "").lower()
    s = re.sub(r"[​‌‍]", "", s)            # zero-width marks differ between engines without changing the text
    s = "".join(" " if unicodedata.category(ch)[0] in "PSC" else ch for ch in s)   # punctuation/symbols are not scored. NOT re \w: it treats Indic vowel signs and viramas (Mn/Mc) as punctuation and would hide real errors
    return re.sub(r"\s+", " ", s).strip()

def edit(a, b) -> int:
    d = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        p, d[0] = d[0], i
        for j, y in enumerate(b, 1): p, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, p + (x != y))
    return d[-1]

def cer(ref, hyp): r = norm(ref).replace(" ", ""); return edit(r, norm(hyp).replace(" ", "")) / max(len(r), 1)
def wer(ref, hyp): r = norm(ref).split(); return edit(r, norm(hyp).split()) / max(len(r), 1)
def term_recall(terms, hyp): h = norm(hyp); return sum(norm(t) in h for t in terms) / len(terms) if terms else None

# ------------------------------------------------------------------ data
def clips(langs, samples):
    out = []
    for lang in langs:
        for f in sorted(glob.glob(os.path.join(samples, lang, "*"))):
            base, ext = os.path.splitext(f)
            if ext.lower() not in (".wav", ".webm", ".m4a", ".mp3", ".ogg", ".flac") or not os.path.exists(base + ".txt"): continue
            rd = lambda e: open(base + e, encoding="utf-8").read() if os.path.exists(base + e) else ""
            out.append({"lang": lang, "clip": os.path.basename(f), "path": f, "ref": rd(".txt").strip(),
                        "tags": [t.strip() for t in rd(".tags").split(",") if t.strip()], "terms": [t.strip() for t in rd(".terms").splitlines() if t.strip()]})
    return out

def decode(path):
    from faster_whisper.audio import decode_audio       # the same decoder the app uses -> both engines hear exactly the same samples
    return decode_audio(path, sampling_rate=16000)

# ------------------------------------------------------------------ engines
class Whisper:
    name = "whisper"
    def __init__(self, a): self.a = a
    def load(self):
        os.environ["WHISPER_MODEL"] = self.a.whisper_model
        if self.a.threads: os.environ["WHISPER_THREADS"] = str(self.a.threads)
        sys.path.insert(0, os.path.join(ROOT, "backend")); from app import speech       # the app's OWN settings: beam, VAD filter, int8, language forced
        self.speech = speech; self.model = speech.get_model()
    def transcribe(self, audio, lang):
        if lang not in ("en", "hi", "te", "ta", "kn", "ml"): raise ValueError(lang)
        return self.speech._run(self.model, audio, lang)[0]
    def info(self): return {"model": self.a.whisper_model, "beam": int(os.getenv("WHISPER_BEAM", "5")), "vad_filter": True}

class Conformer:
    def __init__(self, a, mode): self.a, self.mode, self.name = a, mode, f"conformer_{mode}"
    def load(self):
        import torch; from transformers import AutoModel
        if self.a.threads: torch.set_num_threads(self.a.threads)
        self.torch = torch
        # trust_remote_code runs Python from the model repo: pin --revision to a commit you have read.
        self.model = AutoModel.from_pretrained(self.a.repo, trust_remote_code=True, revision=self.a.revision or None, token=os.getenv("HF_TOKEN") or None)
    def transcribe(self, audio, lang):
        if lang not in CONFORMER_LANGS: raise ValueError(f"{lang} not supported by IndicConformer")
        wav = self.torch.from_numpy(audio).float().unsqueeze(0)        # (1, samples) mono 16 kHz, as in the model card
        with self.torch.inference_mode(): out = self.model(wav, lang, self.mode)
        return out if isinstance(out, str) else (out[0] if out else "")
    def info(self): return {"repo": self.a.repo, "revision": self.a.revision, "decode": self.mode, "threads": self.a.threads or "default"}

class Fake:                                                          # --selftest only
    def __init__(self, name, latency, err): self.name, self.latency, self.err = name, latency, err
    def load(self): time.sleep(0.01)
    def transcribe(self, audio, lang): time.sleep(self.latency); return self.ref[: len(self.ref) - self.err] if self.err else self.ref
    def info(self): return {"fake": True}

def rss_mb():
    try:
        import psutil; return round(psutil.Process().memory_info().rss / 2**20)
    except Exception: pass
    try:
        import resource; return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)     # peak, KiB on Linux
    except Exception: return None

# ------------------------------------------------------------------ run one engine
def run(a):
    eng = {"whisper": lambda: Whisper(a), "conformer_ctc": lambda: Conformer(a, "ctc"), "conformer_rnnt": lambda: Conformer(a, "rnnt")}[a.engine]()
    cs = clips(a.langs.split(","), a.samples)
    if not cs: sys.exit("No recordings with a .txt reference found under audio_samples/<lang>/ . This benchmark needs real recordings.")
    rss0 = rss_mb(); t = time.perf_counter(); eng.load(); load_ms = round((time.perf_counter() - t) * 1000); rows = []
    for c in cs:
        if eng.name.startswith("conformer") and c["lang"] not in CONFORMER_LANGS: continue
        audio = decode(c["path"]); dur = len(audio) / 16000
        ts, hyp, err = [], "", None
        for i in range(a.repeat):
            t = time.perf_counter()
            try: hyp = eng.transcribe(audio, c["lang"])
            except Exception as e: err = f"{type(e).__name__}: {str(e)[:120]}"; break
            ts.append(round((time.perf_counter() - t) * 1000))
        rows.append({**{k: c[k] for k in ("lang", "clip", "tags")}, "audio_s": round(dur, 2), "first_ms": ts[0] if ts else None, "warm_ms": round(statistics.median(ts[1:] or ts)) if ts else None,
                     "cer": round(cer(c["ref"], hyp), 4) if ts else None, "wer": round(wer(c["ref"], hyp), 4) if ts else None, "term_recall": term_recall(c["terms"], hyp) if ts else None,
                     "empty": ts != [] and not norm(hyp), "error": err, "hyp": hyp, "ref": c["ref"]})
        print(f"{eng.name:<15}{c['lang']} {c['clip']:<18}{dur:5.1f}s  warm {rows[-1]['warm_ms']} ms  CER {rows[-1]['cer']}")
    os.makedirs(OUT, exist_ok=True)
    json.dump({"engine": eng.name, "selftest": a.selftest, "info": eng.info(), "machine": machine(), "load_ms": load_ms, "rss_mb_before_load": rss0, "rss_mb_after": rss_mb(), "repeat": a.repeat, "rows": rows},
              open(os.path.join(OUT, f"{eng.name}{'.selftest' if a.selftest else ''}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"saved results/{eng.name}.json  (load {load_ms} ms, rss {rss_mb()} MB)")

def machine():
    m = {"cpus": os.cpu_count()}
    try: m["ram_gb"] = round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30, 1)
    except Exception: pass
    return m

# ------------------------------------------------------------------ report
def med(xs): xs = [x for x in xs if x is not None]; return round(statistics.median(xs)) if xs else None
def mean(xs, p=3): xs = [x for x in xs if x is not None]; return round(statistics.mean(xs), p) if xs else None

def report(a):
    suffix = ".selftest.json" if a.selftest else ".json"
    res = {}
    for f in glob.glob(os.path.join(OUT, "*.json")):
        if f.endswith(".selftest.json") != a.selftest: continue
        d = json.load(open(f, encoding="utf-8")); res[d["engine"]] = d
    if len(res) < 2: sys.exit("Need results from at least two engines in results/ (run --engine for each).")
    keys = [set((r["lang"], r["clip"]) for r in d["rows"] if r["warm_ms"] is not None) for d in res.values()]
    common = set.intersection(*keys); L = []
    L += ["# STT benchmark: identical clips only" + ("  (SELFTEST WITH FAKE ENGINES: NUMBERS ARE MEANINGLESS)" if a.selftest else ""), "",
          f"Clips scored by every engine: {len(common)}. Latency = model inference only, median of warm repeats; RTF = latency / audio length. Machine: {next(iter(res.values()))['machine']}.", ""]
    L += ["| engine | model load ms | RAM MB after run | config |", "|---|---|---|---|"] + [f"| {n} | {d['load_ms']} | {d['rss_mb_after']} | {d['info']} |" for n, d in res.items()] + [""]
    langs = sorted({l for l, _ in common}, key=LANGS.index)
    def sel(d, lang=None, tag=None): return [r for r in d["rows"] if (r["lang"], r["clip"]) in common and (lang is None or r["lang"] == lang) and (tag is None or tag in r["tags"])]
    def table(title, groups):
        L.extend([f"## {title}", "", "| group | engine | clips | warm latency ms (median) | RTF | CER | WER | agri-term recall | empty | errors |", "|---|---|---|---|---|---|---|---|---|---|"])
        for g, kw in groups:
            for n, d in res.items():
                rs = sel(d, **kw)
                if not rs: continue
                rtf = mean([r["warm_ms"] / 1000 / r["audio_s"] for r in rs if r["audio_s"]], 2)
                L.append(f"| {g} | {n} | {len(rs)} | {med([r['warm_ms'] for r in rs])} | {rtf} | {mean([r['cer'] for r in rs])} | {mean([r['wer'] for r in rs])} | {mean([r['term_recall'] for r in rs])} | {sum(r['empty'] for r in rs)} | {sum(bool(r['error']) for r in rs)} |")
        L.append("")
    table("By language", [(l, {"lang": l}) for l in langs])
    tags = sorted({t for d in res.values() for r in sel(d) for t in r["tags"]})
    if tags: table("By condition (tags you set)", [(t, {"tag": t}) for t in tags])
    L += ["## Worst clips per engine (by CER): read the transcripts, do not trust the averages", ""]
    for n, d in res.items():
        for r in sorted(sel(d), key=lambda r: -(r["cer"] or 0))[:3]: L += [f"- **{n}** {r['lang']}/{r['clip']} CER {r['cer']}  \n  ref: {r['ref']}  \n  hyp: {r['hyp']}"]
    L += ["", "Small samples (a handful of clips per language) cannot support an accuracy percentage; read the differences as direction, not as a ranking, until there are many speakers."]
    open(os.path.join(OUT, "REPORT.selftest.md" if a.selftest else "REPORT.md"), "w", encoding="utf-8").write("\n".join(L) + "\n"); print("\n".join(L))

# ------------------------------------------------------------------ plan + selftest
def plan(a):
    print(f"""RESOURCE PLAN (nothing is downloaded by --plan)
This machine: {machine()}.  Your Docker image is python:3.11-slim with faster-whisper only (no torch unless WITH_MITHI/WITH_TTS pulled it in).
IndicConformer, from the model card ({REPO}): gated (accept terms, HF_TOKEN), MIT licence, trust_remote_code=True (executes repo code), 600M parameters, 22 Indian languages (no English),
  language is a REQUIRED argument (no auto-detect), decode mode 'ctc' or 'rnnt', 16 kHz mono input, needs: transformers, torchaudio, onnxruntime==1.20.1, onnx==1.20.1.
  Install the CPU wheel only (the card also lists onnxruntime-gpu; do not install both).  The model's file sizes are hidden by the gate: read them on the model page after accepting.
Third-party figures (NOT verified, from a community int8 copy): fp32 encoder ~2.4 GB on disk / ~2.6 GB resident; int8 ~0.62 GB on disk / ~1.1 GB peak resident.
Whisper for comparison: the app's current model (WHISPER_MODEL, default base, .env may say small).""")

def selftest(a):
    import numpy as np, tempfile, wave
    d = tempfile.mkdtemp(); a.samples = d; a.repeat = 2; global OUT; OUT = os.path.join(d, "results")
    for lang, ref in (("te", "నా వరి ఆకులు పసుపు రంగులోకి మారుతున్నాయి"), ("ta", "என் நெல் இலைகள் மஞ்சளாக மாறுகின்றன")):
        os.makedirs(os.path.join(d, lang))
        with wave.open(os.path.join(d, lang, f"{lang}_001.wav"), "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes((np.sin(np.arange(48000) / 20) * 3000).astype("int16").tobytes())
        open(os.path.join(d, lang, f"{lang}_001.txt"), "w", encoding="utf-8").write(ref); open(os.path.join(d, lang, f"{lang}_001.tags"), "w").write("natural,pause")
        open(os.path.join(d, lang, f"{lang}_001.terms"), "w", encoding="utf-8").write(ref.split()[1] + "\n")
    global decode; decode = lambda p: np.zeros(48000, dtype="float32")
    refs = {c["lang"]: c["ref"] for c in clips(["te", "ta"], d)}
    for name, lat, err in (("whisper", 0.02, 3), ("conformer_ctc", 0.01, 1)):
        f = Fake(name, lat, err); a.engine = name
        class P(Fake):
            def transcribe(s, audio, lang): s.ref = refs[lang]; return Fake.transcribe(s, audio, lang)
        p = P(name, lat, err)
        globals()["Whisper"] = globals()["Conformer"] = lambda *x, _p=p: _p
        run(a)
    report(a)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", choices=["whisper", "conformer_ctc", "conformer_rnnt"]); ap.add_argument("--langs", default=",".join(LANGS)); ap.add_argument("--samples", default=os.path.join(ROOT, "audio_samples"))
    ap.add_argument("--repeat", type=int, default=3); ap.add_argument("--threads", type=int, default=0, help="same CPU threads for every engine (0 = library default)")
    ap.add_argument("--whisper-model", default=os.getenv("WHISPER_MODEL", "small")); ap.add_argument("--repo", default=REPO); ap.add_argument("--revision", default="")
    ap.add_argument("--plan", action="store_true"); ap.add_argument("--report", action="store_true"); ap.add_argument("--selftest", action="store_true")
    A = ap.parse_args()
    if A.plan: plan(A)
    elif A.selftest: A.langs = "te,ta"; selftest(A)
    elif A.report: report(A)
    elif A.engine: run(A)
    else: ap.print_help()
