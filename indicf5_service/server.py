"""Annadaatha IndicF5 service (Windows host): language-aware, authenticated, one inference at a time.

Run it inside the Python environment where IndicF5 / f5_tts already works:
    C:\\AI4Bharat-TTS\\.venv\\Scripts\\python.exe indicf5_service\\server.py
It REPLACES the single-reference `indicf5_http_server.py` on the same port. Nothing is installed, downloaded or regenerated.

API (version 2; the Annadaatha backend speaks exactly this):
    GET  /health                      no token  -> {"ok", "model_loaded", "api_version"}             (liveness only, nothing sensitive)
                                      + token   -> readiness per language, reference details, settings, counters
    POST /synthesize  (Bearer token)  {"text": str, "language": "hi|te|ta|kn|ml", "speed": 0.5..2.0 (optional, default 1.0)}
                                      -> 200 audio/wav   headers X-Engine: indicf5, X-Language, X-Reference-Language, X-Infer-Ms, X-Queue-Ms, X-Audio-Seconds
                                      -> JSON {"error", "code"} with 400 bad_json | 401 unauthorized | 413 too_large | 422 language_required / unsupported_language /
                                         text_empty / text_too_long / invalid_speed | 503 reference_missing / reference_invalid / model_loading / model_failed / busy |
                                         500 inference_failed
`language` is REQUIRED. There is no default language and no default reference: a language without its own validated reference is refused (503), never spoken
with another language's reference. English is not an IndicF5 language and is refused (422).

References: one folder per language under INDICF5_REF_DIR (default C:\\AI4Bharat-TTS\\tts_refs):
    <lang>\\ref.wav       the speaker saying one sentence in THAT language (3-15 s, clear, not silent)
    <lang>\\ref.txt       the EXACT words spoken in ref.wav, in that language's own script
    <lang>\\LICENSE.txt   who recorded it and the consent / licence that allows it to be used for voice cloning
Install them with `python indicf5_service\\setup_reference.py` (it validates and can check the transcript against the audio).

The token is read from INDICF5_API_TOKEN, else from the file INDICF5_TOKEN_FILE (default C:\\AI4Bharat-TTS\\indicf5_api_token.txt). It is never printed or returned."""
from __future__ import annotations
import hashlib, hmac, io, json, os, sys, threading, time, wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

API_VERSION = 2
LANGS = ("hi", "te", "ta", "kn", "ml")
LANG_NAME = {"hi": "Hindi", "te": "Telugu", "ta": "Tamil", "kn": "Kannada", "ml": "Malayalam"}
SCRIPT = {"hi": (0x0900, 0x097F), "te": (0x0C00, 0x0C7F), "ta": (0x0B80, 0x0BFF), "kn": (0x0C80, 0x0CFF), "ml": (0x0D00, 0x0D7F)}
MAX_CHARS = 1500; MAX_BODY = 200_000
REF_MIN_S, REF_MAX_S = 3.0, 15.0            # shorter gives the model too little voice; longer is cut by the library and wastes CPU on every request
SPEED_MIN, SPEED_MAX = 0.5, 2.0

def env_path(name: str, default: str) -> Path: return Path(os.getenv(name, default))

def load_token() -> str:
    tok = os.getenv("INDICF5_API_TOKEN", "").strip()
    if not tok:
        f = env_path("INDICF5_TOKEN_FILE", r"C:\AI4Bharat-TTS\indicf5_api_token.txt")
        try: tok = f.read_text(encoding="utf-8-sig").strip()
        except OSError: tok = ""
    return tok

# ------------------------------------------------------------------------------------------------------------------------------- reference validation
def wav_facts(path: Path) -> dict:
    """Format facts of a reference recording. soundfile when present (any WAV subtype), else the standard library (PCM only)."""
    try:
        import numpy as np, soundfile as sf
        data, rate = sf.read(str(path), dtype="float32", always_2d=True)
        return {"seconds": round(len(data) / float(rate), 2), "sample_rate": int(rate), "channels": int(data.shape[1]), "peak": round(float(np.abs(data).max()) if len(data) else 0.0, 4)}
    except ImportError:
        with wave.open(str(path), "rb") as w:
            n, rate, ch, width = w.getnframes(), w.getframerate(), w.getnchannels(), w.getsampwidth(); raw = w.readframes(n)
        peak = 0.0
        if width == 2 and raw:
            import array
            a = array.array("h"); a.frombytes(raw[: len(raw) // 2 * 2]); peak = max(abs(min(a)), abs(max(a))) / 32768.0
        return {"seconds": round(n / float(rate), 2), "sample_rate": rate, "channels": ch, "peak": round(peak, 4)}

def script_share(text: str, lang: str) -> float:
    """Share of the letters of `text` that are in the language's own script (digits, spaces and punctuation ignored)."""
    lo, hi = SCRIPT[lang]; letters = [c for c in text if c.isalpha() or 0x0900 <= ord(c) <= 0x0D7F]
    return sum(lo <= ord(c) <= hi for c in letters) / len(letters) if letters else 0.0

def check_reference(ref_dir: Path, lang: str) -> dict:
    """{'available', 'reason', 'reference': {...}} for one language. Every reason is something the operator can act on."""
    folder = ref_dir / lang; wav, txt, lic = folder / "ref.wav", folder / "ref.txt", folder / "LICENSE.txt"
    missing = [p.name for p in (wav, txt, lic) if not p.is_file()]
    if missing: return {"available": False, "code": "reference_missing", "reason": f"No {LANG_NAME[lang]} reference: missing {', '.join(missing)} in {folder}"}
    try: facts = wav_facts(wav)
    except Exception as e: return {"available": False, "code": "reference_invalid", "reason": f"{lang}/ref.wav cannot be read as audio ({type(e).__name__})"}
    text = txt.read_text(encoding="utf-8-sig").strip(); problems = []
    if not (REF_MIN_S <= facts["seconds"] <= REF_MAX_S): problems.append(f"ref.wav is {facts['seconds']} s; it must be {REF_MIN_S:g}-{REF_MAX_S:g} s")
    if facts["peak"] < 0.02: problems.append("ref.wav is silent or almost silent")
    if facts["sample_rate"] < 16000: problems.append(f"ref.wav sample rate {facts['sample_rate']} Hz is too low (16000 Hz or more)")
    if len(text) < 8: problems.append("ref.txt is empty or too short: it must hold the exact words spoken in ref.wav")
    elif script_share(text, lang) < 0.6: problems.append(f"ref.txt is not written in {LANG_NAME[lang]} script: the reference must be a {LANG_NAME[lang]} recording with its {LANG_NAME[lang]} transcript")
    if len(lic.read_text(encoding="utf-8-sig", errors="replace").strip()) < 20: problems.append("LICENSE.txt does not state the speaker's consent or the licence")
    info = {**facts, "transcript_chars": len(text), "fingerprint": hashlib.sha256(wav.read_bytes()[:1_000_000] + text.encode()).hexdigest()[:12]}
    if problems: return {"available": False, "code": "reference_invalid", "reason": "; ".join(problems), "reference": info}
    return {"available": True, "code": "", "reason": "", "reference": info}

# ------------------------------------------------------------------------------------------------------------------------------------------- the model
class IndicF5Engine:
    """The real model. Imported and loaded lazily so the HTTP layer can be tested without torch; `state` is loading | ready | failed."""
    name = "indicf5"
    def __init__(self, model_dir: Path):
        self.model_dir, self.state, self.error, self.device, self.threads = model_dir, "loading", None, None, None
        self._refs: dict = {}
    def load(self) -> None:
        try:
            import inspect
            import torch
            from safetensors.torch import load_file
            from f5_tts.model import DiT
            from f5_tts.infer.utils_infer import load_model, load_vocoder, preprocess_ref_audio_text, infer_process
            if os.getenv("INDICF5_THREADS"): torch.set_num_threads(max(1, int(os.environ["INDICF5_THREADS"])))
            self.torch, self._pre, self._infer, self._args = torch, preprocess_ref_audio_text, infer_process, set(inspect.signature(infer_process).parameters)
            self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu"); self.threads = torch.get_num_threads()
            weights, vocab = self.model_dir / "model.safetensors", self.model_dir / "checkpoints" / "vocab.txt"
            if not weights.is_file() or not vocab.is_file(): raise FileNotFoundError(f"model files not found: expected {weights} and {vocab}")
            print(f"[IndicF5] device {self.device}; building model...", flush=True)
            model = load_model(DiT, dict(dim=1024, depth=22, heads=16, ff_mult=2, text_dim=512, conv_layers=4), mel_spec_type="vocos", vocab_file=str(vocab), device="cpu")
            state = load_file(str(weights), device="cpu"); prefix = "ema_model._orig_mod."
            tensors = {k[len(prefix):]: v for k, v in state.items() if k.startswith(prefix)}
            if not tensors: raise RuntimeError("no EMA model tensors found in model.safetensors")
            model.load_state_dict(tensors, strict=True); self.model = model.to(self.device).eval()
            print("[IndicF5] loading Vocos vocoder...", flush=True)
            self.vocoder = load_vocoder(vocoder_name="vocos", is_local=False, device=self.device).to(self.device).eval()
            self.nfe = int(os.environ["INDICF5_NFE_STEP"]) if os.getenv("INDICF5_NFE_STEP") else None
            self.state = "ready"; print("[IndicF5] model and vocoder ready.", flush=True)
        except BaseException as e:                       # also SystemExit from a library: the HTTP server must stay up and SAY that the model failed
            self.state, self.error = "failed", f"{type(e).__name__}: {e}"[:300]; print(f"[IndicF5] MODEL LOAD FAILED: {self.error}", flush=True)
    def synthesize(self, text: str, ref_wav: Path, ref_text: str, speed: float) -> tuple[bytes, float]:
        """(WAV bytes, seconds). Caller holds the inference lock."""
        import numpy as np, soundfile as sf
        stamp = (str(ref_wav), ref_wav.stat().st_mtime_ns, ref_text); hit = self._refs.get(stamp)
        if not hit or (isinstance(hit[0], str) and not os.path.exists(hit[0])):        # preprocess a reference once, not on every request
            hit = self._refs[stamp] = self._pre(str(ref_wav), ref_text)
        kw = {"mel_spec_type": "vocos", "speed": speed, "device": self.device}
        if self.nfe: kw["nfe_step"] = self.nfe
        with self.torch.inference_mode():
            audio, rate, _ = self._infer(hit[0], hit[1], text, self.model, self.vocoder, **{k: v for k, v in kw.items() if k in self._args})
        audio = np.asarray(audio)
        audio = audio.astype(np.float32) / 32768.0 if audio.dtype == np.int16 else audio.astype(np.float32)      # the library may hand back int16
        if audio.size == 0 or not np.isfinite(audio).all(): raise RuntimeError("model returned empty or non-finite audio")
        out = io.BytesIO(); sf.write(out, audio, int(rate), format="WAV", subtype="PCM_16")
        return out.getvalue(), audio.size / float(rate)
    def info(self) -> dict: return {"device": str(self.device) if self.device else None, "threads": self.threads, "nfe_step": getattr(self, "nfe", None) or "library default"}

# -------------------------------------------------------------------------------------------------------------------------------------------- service
class Service:
    """Validation, queueing and bookkeeping around an engine. No HTTP in here, so it is testable directly."""
    def __init__(self, engine, ref_dir: Path, token: str, max_queue: int | None = None, cache_max: int | None = None):
        self.engine, self.ref_dir, self.token = engine, ref_dir, token
        self.lock = threading.Lock(); self.waiting = 0; self.count_lock = threading.Lock()
        self.max_queue = int(os.getenv("INDICF5_MAX_QUEUE", "6")) if max_queue is None else max_queue
        self.cache_max = int(os.getenv("INDICF5_CACHE", "64")) if cache_max is None else cache_max
        self.cache: dict = {}; self.warm: dict = {}; self.started = time.time()
        self.stats = {"requests": 0, "synthesized": 0, "cache_hits": 0, "rejected": 0, "errors": 0, "last_infer_ms": None, "last_error": None}
    def authorized(self, header: str) -> bool:
        return bool(self.token) and hmac.compare_digest(header.encode("utf-8", "replace"), ("Bearer " + self.token).encode())
    def languages(self) -> dict:
        out = {}
        for lang in LANGS:
            r = check_reference(self.ref_dir, lang)
            if r["available"] and self.engine.state != "ready":
                r = {**r, "available": False, "code": "model_loading" if self.engine.state == "loading" else "model_failed",
                     "reason": "IndicF5 model is still loading" if self.engine.state == "loading" else "IndicF5 model failed to load (see the service window)"}
            out[lang] = r
        out["en"] = {"available": False, "code": "unsupported_language", "reason": "IndicF5 has no English: English uses the fallback voice."}
        return out
    def health(self, full: bool) -> dict:
        base = {"ok": True, "service": "annadaatha-indicf5", "api_version": API_VERSION, "model_loaded": self.engine.state == "ready"}
        if not full: return base
        langs = self.languages()
        return {**base, "model_state": self.engine.state, "model_error": self.engine.error, "ready": any(v["available"] for v in langs.values()),
                "ready_languages": [l for l in LANGS if langs[l]["available"]], "languages": langs, "warm": sorted(self.warm), "settings": self.engine.info(),
                "limits": {"max_chars": MAX_CHARS, "speed": [SPEED_MIN, SPEED_MAX], "reference_seconds": [REF_MIN_S, REF_MAX_S], "max_queue": self.max_queue},
                "queue": self.waiting, "uptime_s": round(time.time() - self.started), "stats": dict(self.stats, cached_clips=len(self.cache))}
    def validate(self, body) -> tuple[int, dict] | tuple[None, tuple]:
        """(status, error json) for a bad request, or (None, (text, lang, speed))."""
        if not isinstance(body, dict): return 400, {"error": "request body must be a JSON object", "code": "bad_json"}
        lang = body.get("language")
        if not isinstance(lang, str) or not lang.strip(): return 422, {"error": "language is required (one of: " + ", ".join(LANGS) + ")", "code": "language_required"}
        lang = lang.strip().lower()
        if lang not in LANGS: return 422, {"error": f"unsupported language '{lang[:12]}': IndicF5 here serves " + ", ".join(LANGS), "code": "unsupported_language"}
        text = body.get("text")
        if not isinstance(text, str) or not text.strip(): return 422, {"error": "text must not be empty", "code": "text_empty"}
        text = text.strip()
        if len(text) > MAX_CHARS: return 422, {"error": f"text has {len(text)} characters; the limit is {MAX_CHARS}", "code": "text_too_long"}
        speed = body.get("speed", 1.0)
        if isinstance(speed, bool) or not isinstance(speed, (int, float)) or speed != speed or not (SPEED_MIN <= float(speed) <= SPEED_MAX):
            return 422, {"error": f"speed must be a number from {SPEED_MIN:g} to {SPEED_MAX:g}", "code": "invalid_speed"}
        return None, (text, lang, float(speed))
    def synthesize(self, text: str, lang: str, speed: float) -> tuple[int, dict | bytes, dict]:
        """(status, body, headers). Never raises."""
        self.stats["requests"] += 1
        if self.engine.state != "ready":
            self.stats["rejected"] += 1
            return 503, {"error": "IndicF5 model is still loading" if self.engine.state == "loading" else "IndicF5 model failed to load", "code": "model_loading" if self.engine.state == "loading" else "model_failed"}, {"Retry-After": "20"}
        ref = check_reference(self.ref_dir, lang)
        if not ref["available"]:
            self.stats["rejected"] += 1; return 503, {"error": ref["reason"], "code": ref["code"]}, {}
        folder = self.ref_dir / lang; ref_text = (folder / "ref.txt").read_text(encoding="utf-8-sig").strip()
        key = (lang, round(speed, 3), ref["reference"]["fingerprint"], text); hit = self.cache.get(key)
        head = {"X-Engine": self.engine.name, "X-Language": lang, "X-Reference-Language": lang, "X-Reference": ref["reference"]["fingerprint"]}
        if hit is not None:
            self.stats["cache_hits"] += 1; return 200, hit[0], {**head, "X-Cache": "hit", "X-Infer-Ms": "0", "X-Queue-Ms": "0", "X-Audio-Seconds": f"{hit[1]:.2f}"}
        with self.count_lock:
            if self.waiting >= self.max_queue:
                self.stats["rejected"] += 1; return 503, {"error": "IndicF5 is busy: too many requests are waiting", "code": "busy"}, {"Retry-After": "15"}
            self.waiting += 1
        t_q = time.perf_counter()
        try:
            with self.lock:                                  # ONE inference at a time: the model is not thread-safe and CPU threads would only fight each other
                queue_ms = round((time.perf_counter() - t_q) * 1000); t = time.perf_counter()
                wav, seconds = self.engine.synthesize(text, folder / "ref.wav", ref_text, speed)
                infer_ms = round((time.perf_counter() - t) * 1000)
            if wav[:4] != b"RIFF" or seconds < 0.15: raise RuntimeError("model returned no usable audio")
        except Exception as e:                               # an inference failure is an answer (500), never a dead server
            self.stats["errors"] += 1; self.stats["last_error"] = f"{lang}: {type(e).__name__}"
            print(f"[IndicF5] synthesis error lang={lang} chars={len(text)}: {type(e).__name__}: {str(e)[:200]}", flush=True)
            return 500, {"error": "IndicF5 synthesis failed", "code": "inference_failed", "type": type(e).__name__}, {}
        finally:
            with self.count_lock: self.waiting -= 1
        self.stats["synthesized"] += 1; self.stats["last_infer_ms"] = infer_ms; self.warm.setdefault(lang, infer_ms)
        if self.cache_max > 0:
            self.cache[key] = (wav, seconds)
            while len(self.cache) > self.cache_max: self.cache.pop(next(iter(self.cache)))
        print(f"[IndicF5] {lang} chars={len(text)} speed={speed:g} queue={queue_ms}ms infer={infer_ms}ms audio={seconds:.2f}s rtf={infer_ms / 1000 / max(seconds, 0.01):.2f}", flush=True)
        return 200, wav, {**head, "X-Cache": "miss", "X-Infer-Ms": str(infer_ms), "X-Queue-Ms": str(queue_ms), "X-Audio-Seconds": f"{seconds:.2f}"}
    def warm_up(self) -> None:
        """One short synthesis per READY language in the background, so the first farmer does not pay the cold first inference."""
        want = os.getenv("INDICF5_WARMUP", "all").strip().lower()
        if want in ("", "none", "false"): return
        words = {"hi": "नमस्ते।", "te": "నమస్తే.", "ta": "வணக்கம்.", "kn": "ನಮಸ್ಕಾರ.", "ml": "നമസ്കാരം."}
        for lang, st in self.languages().items():
            if lang not in LANGS or not st["available"] or (want != "all" and lang not in [x.strip() for x in want.split(",")]): continue
            t = time.perf_counter(); code, _, _ = self.synthesize(words[lang], lang, 1.0)
            print(f"[IndicF5] warm-up {lang}: {'ok' if code == 200 else 'FAILED ' + str(code)} in {round((time.perf_counter() - t) * 1000)} ms", flush=True)

def make_handler(svc: Service):
    class Handler(BaseHTTPRequestHandler):
        server_version = "AnnadaathaIndicF5/2.0"; protocol_version = "HTTP/1.1"
        def log_message(self, fmt, *args): print("[IndicF5 HTTP] " + fmt % args, flush=True)      # request line + status only: never headers, never the token
        def _send(self, code: int, body, headers: dict | None = None):
            raw = body if isinstance(body, (bytes, bytearray)) else json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_response(code); self.send_header("Content-Type", "audio/wav" if isinstance(body, (bytes, bytearray)) else "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw))); self.send_header("Cache-Control", "no-store")
            for k, v in (headers or {}).items(): self.send_header(k, v)
            self.end_headers(); self.wfile.write(raw)
        def do_GET(self):
            if self.path.split("?")[0] != "/health": return self._send(404, {"error": "not found", "code": "not_found"})
            auth = self.headers.get("Authorization", "")
            if auth and not svc.authorized(auth): return self._send(401, {"error": "unauthorized", "code": "unauthorized"})
            self._send(200, svc.health(full=bool(auth)))
        def do_POST(self):
            try:
                if self.path.split("?")[0] != "/synthesize": return self._send(404, {"error": "not found", "code": "not_found"})
                try: length = int(self.headers.get("Content-Length", "0"))
                except ValueError: length = -1
                if length < 0 or length > MAX_BODY:
                    self.close_connection = True; return self._send(413, {"error": "request body too large", "code": "too_large"})
                raw = self.rfile.read(length)               # always drain the body so the connection stays usable
                if not svc.authorized(self.headers.get("Authorization", "")): return self._send(401, {"error": "unauthorized", "code": "unauthorized"})
                try: body = json.loads(raw.decode("utf-8")) if raw else None
                except (ValueError, UnicodeDecodeError): return self._send(400, {"error": "request body is not valid JSON", "code": "bad_json"})
                status, val = svc.validate(body)
                if status: svc.stats["rejected"] += 1; return self._send(status, val)
                code, out, head = svc.synthesize(*val); self._send(code, out, head)
            except (BrokenPipeError, ConnectionResetError): pass                # the caller went away (cancelled request)
            except Exception as e:                           # last line of defence: answer, log the type, keep serving
                print(f"[IndicF5] handler error: {type(e).__name__}", flush=True)
                try: self._send(500, {"error": "internal error", "code": "internal", "type": type(e).__name__})
                except Exception: pass
    return Handler

def make_server(svc: Service, host: str, port: int) -> ThreadingHTTPServer:
    srv = ThreadingHTTPServer((host, port), make_handler(svc)); srv.daemon_threads = True; return srv

def main() -> None:
    token = load_token()
    if len(token) < 24: raise SystemExit("No usable API token. Set INDICF5_API_TOKEN, or put a random secret of 24+ characters in C:\\AI4Bharat-TTS\\indicf5_api_token.txt (INDICF5_TOKEN_FILE).")
    ref_dir = env_path("INDICF5_REF_DIR", r"C:\AI4Bharat-TTS\tts_refs"); host, port = os.getenv("INDICF5_HOST", "0.0.0.0"), int(os.getenv("INDICF5_PORT", "8765"))
    engine = IndicF5Engine(env_path("INDICF5_MODEL_DIR", r"C:\AI4Bharat-TTS\model")); svc = Service(engine, ref_dir, token)
    try: srv = make_server(svc, host, port)
    except OSError as e: raise SystemExit(f"Cannot listen on {host}:{port} ({e}). Is the old indicf5_http_server.py still running? Stop it first.")
    print(f"[IndicF5] listening on {host}:{port}; references: {ref_dir}", flush=True)
    for lang in LANGS:
        r = check_reference(ref_dir, lang); print(f"[IndicF5] reference {lang}: {'OK ' + str(r['reference']['seconds']) + ' s' if r['available'] else 'NOT USABLE - ' + r['reason']}", flush=True)
    def boot(): engine.load(); svc.warm_up()
    threading.Thread(target=boot, daemon=True).start()      # /health answers while the model loads
    try: srv.serve_forever()
    except KeyboardInterrupt: print("[IndicF5] stopping.", flush=True)
    finally: srv.server_close()

if __name__ == "__main__":
    main()
