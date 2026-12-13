import logging, os, re, threading, time
from fastapi import FastAPI, UploadFile, File, Form, Header, HTTPException
from pydantic import BaseModel, Field
from fastapi.responses import Response
from . import closing, db, engine, kb, llm, retrieval, speech, timing, tts
from .lang import LANGUAGES, SPEECH_TAGS, resolve_language

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"), format="%(message)s")   # timing lines are JSON, one per line
log = logging.getLogger("annadata")
app = FastAPI(title="Annadaatha AI")
MAX_UPLOAD = int(float(os.getenv("MAX_UPLOAD_MB", "15")) * 1024 * 1024)
_EXT = {".webm", ".mp4", ".m4a", ".ogg", ".oga", ".wav", ".mp3", ".aac", ".flac", ".opus"}
if os.getenv("CORS_ORIGINS"):      # normally unnecessary: nginx serves the UI and proxies /api on the same origin. Needed only for a separately hosted frontend.
    from fastapi.middleware.cors import CORSMiddleware
    app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in os.environ["CORS_ORIGINS"].split(",") if o.strip()], allow_methods=["GET", "POST", "DELETE"], allow_headers=["Content-Type", "X-Client-Id"])

_LEAKED_SCRIPT_RE = re.compile(
    r"[\u0400-\u04ff\u0600-\u06ff\u0e00-\u0e7f"
    r"\u1100-\u11ff\u2e80-\u2eff\u3000-\u30ff\u3130-\u318f\u31f0-\u31ff"
    r"\u3400-\u4dbf\u4e00-\u9fff\ua960-\ua97f\uac00-\ud7ff\uf900-\ufaff]+"
    r"[\u0900-\u0903\u093a-\u094f\u0951-\u0957\u0962-\u0963"
    r"\u0b82\u0bbe-\u0bcd\u0bd7"
    r"\u0c00-\u0c04\u0c3e-\u0c56\u0c62-\u0c63"
    r"\u0c81-\u0c83\u0cbc\u0cbe-\u0cd6\u0ce2-\u0ce3"
    r"\u0d00-\u0d03\u0d3b-\u0d4e\u0d57\u0d62-\u0d63]*"
)

def _clean_reply(text: str) -> str:
    """Strip leaked Hangul/CJK/foreign subword tokens and any orphaned Indic vowel marks."""
    if not text:
        return text
    cleaned = _LEAKED_SCRIPT_RE.sub("", text)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    cleaned = re.sub(r" +([,.;:!?।॥])", r"\1", cleaned)
    return cleaned.strip() or text

def _safe(fn, default=None):
    """Optional diagnostic fields must never turn an endpoint into HTTP 500."""
    try: return fn()
    except Exception as e:
        log.warning("diagnostic field failed: %s", type(e).__name__); return default

def _owner(x_client_id: str | None):
    if x_client_id and not db.valid_owner(x_client_id): raise HTTPException(422, "Invalid client id")
    return x_client_id

@app.on_event("startup")

def _preload():
    """Load Whisper in the background; pre-initialize Mithi only when it is the selected primary engine."""
    if os.getenv("WHISPER_PRELOAD", "true") != "false":
        threading.Thread(
            target=speech.preload,
            daemon=True
        ).start()

    if os.getenv("TTS_PRELOAD", "false") == "true":
        threading.Thread(
            target=tts.preload,
            daemon=True
        ).start()
    elif os.getenv("TTS_BACKGROUND_INIT", "true") == "true" and tts.ENGINE == "mithi":
        threading.Thread(
            target=tts._ensure_mithi_loaded,
            daemon=True
        ).start()

    if os.getenv("TTS_PREWARM_STATIC", "true") == "true":      # closing question / signature closing into the clip cache (background, yields to real requests, free after the first run)
        threading.Thread(target=lambda: _safe(tts.prewarm_static), daemon=True).start()
    threading.Thread(target=lambda: _safe(retrieval.stats), daemon=True).start()      # build the knowledge indexes now, not inside the first farmer's request


class ChatIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    conversation_id: str | None = None
    detected_language: str | None = None  # from /api/transcribe, if the message was spoken
    language: str | None = None           # language the farmer explicitly selected (None / 'auto' = detect)

@app.get("/api/health")
def health():
    return {"status": "ok", "speech": _safe(speech.status, {"error": "unavailable"}), "llm": {"configured": _safe(llm.configured, False)}, "knowledge": _safe(retrieval.stats, {"error": "unavailable"}),
            "tts": _safe(lambda: {"engine": tts.ENGINE, "model_loaded": tts.status()["model_loaded"]}, {"error": "unavailable"})}

@app.get("/api/llm/check")
def llm_check():
    """Makes one tiny REAL request to the configured LLM so the demo setup can be verified. Never returns the key."""
    if not llm.configured(): return {"configured": False, "ok": False, "error": "GROQ_API_KEY is not set"}
    import time as _t; t = _t.perf_counter()
    try:
        out = llm.complete([{"role": "user", "content": "Reply with the single word: ok"}])
        return {"configured": True, "ok": True, "model": llm.model(), "latency_ms": round((_t.perf_counter() - t) * 1000), "sample": out[:40]}
    except Exception as e:
        return {"configured": True, "ok": False, "model": llm.model(), "error": str(e) or type(e).__name__}

@app.get("/api/languages")
def languages():
    return [{"code": k, "name": v, "speech_tag": SPEECH_TAGS[k]} for k, v in LANGUAGES.items()]

@app.post("/api/transcribe")
def transcribe(audio: UploadFile = File(...), language: str | None = Form(None), expect: str | None = Form(None)):
    """Sync on purpose: runs in a worker thread so a slow transcription never blocks other requests (TTS chunks, health)."""
    if language in ("", "auto"): language = None
    if language is not None and language not in LANGUAGES: raise HTTPException(422, "Unsupported language")
    data = audio.file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD: raise HTTPException(413, "That recording is too large. Please record a shorter question.")
    if len(data) < 500: return speech.empty_result("empty", language)      # friendly 200, not an error: nothing was recorded
    ext = os.path.splitext(audio.filename or "")[1].lower(); ext = ext if ext in _EXT else ".webm"      # the client-supplied name never reaches the file system
    try:
        if expect == "yes_no" and language:                                  # recorded while "did I answer your question?" is open: a spoken yes / no
            hint = closing.HINT[language] if closing.USE_HINT else None
            return closing.apply_to_transcript(speech.transcribe(data, ext, language, prompt=hint) if hint else speech.transcribe(data, ext, language))
        return speech.transcribe(data, ext, language)
    except speech.Busy:
        raise HTTPException(503, "The speech service is busy. Please try again in a moment.")
    except speech.AudioError:
        raise HTTPException(422, "I could not read that recording. Please try again.")
    except ValueError as e:     # last safety net: an empty-sequence error from the model means "no speech", never a server error
        if "empty sequence" in str(e): return speech.empty_result("no_speech", language)
        log.exception("transcribe failed"); raise HTTPException(503, "Speech model unavailable (download or load failed). Please type your message.")
    except ImportError:
        raise HTTPException(503, "Speech model not installed. Please type your message.")
    except Exception:
        log.exception("transcribe failed")
        raise HTTPException(503, "Speech model unavailable (download or load failed). Please type your message.")

@app.post("/api/chat")
def chat(body: ChatIn, x_client_id: str | None = Header(default=None)):
    owner = _owner(x_client_id)
    text = body.text.strip()
    if not text: raise HTTPException(422, "Empty message")
    if body.language not in (None, "", "auto") and body.language not in LANGUAGES: raise HTTPException(422, "Unsupported language")
    sel = body.language if body.language in LANGUAGES else None
    res = resolve_language(sel, text, body.detected_language); lang, source, conflict, conf = res["language"], res["source"], res["mismatch"], res["confidence"]; T = timing.Watch()
    # Manual selection ALWAYS wins (Phase 1). If the text looks like another language we only report `language_mismatch`; the UI asks, nothing switches by itself.
    c = db.conn()
    try:
        conv = db.get_or_create(c, body.conversation_id, lang or "en", owner)
        if not lang:
            reply = kb.UI["confirm"][conv["lang"] if conv["lang"] in LANGUAGES else "en"]
            return {"conversation_id": conv["id"], "reply": reply, "language": None, "uncertain": True}
        hist = db.history(c, conv["id"])
        ctx = engine.update_context(db.get_context(conv), text)
        answered = bool(conv["asked"]) and any(r == "assistant" for r, _ in hist)
        end = closing.step(ctx, text, lang, answered)                    # "did I answer your question?" -> yes: signature closing / no: keep helping / unsure: clarify. No LLM call.
        if end:
            out = {"reply": end["reply"], "asked": conv["asked"], "mode": "closing", "evidence": [], "sources": [], "llm_error": None, "fallback_reason": None, "timings": {},
                   "closing": end["state"], "speech_chunks": end["speech_chunks"], "signature": end["signature"]}
        else:
            out = engine.respond_full(hist, text, lang, conv["asked"], ctx); closing.after_answer(ctx, out, text, lang, answered)
            out["reply"] = _clean_reply(out["reply"])
            if out.get("speech_chunks"):
                out["speech_chunks"] = [_clean_reply(ch) for ch in out["speech_chunks"] if _clean_reply(ch)]
        reply, asked = out["reply"], out["asked"]
        db.set_context(c, conv["id"], ctx)
        db.add(c, conv["id"], "user", text, lang); db.add(c, conv["id"], "assistant", reply, lang)
        c.execute("UPDATE conversations SET lang=?, asked=? WHERE id=?", (lang, asked, conv["id"]))
        c.commit()
        timing.emit("chat", lang=lang, mode=out["mode"], **out.get("timings", {}), total_ms=T.ms())
        return {"conversation_id": conv["id"], "reply": reply, "language": lang, "speech_tag": SPEECH_TAGS[lang],
                "confidence": conf, "uncertain": False, "language_changed": lang != conv["lang"],
                "language_source": source, "selected_language": sel, "detected_language": res["detected"], "response_language": lang, "language_mismatch": conflict, "context": ctx, "speech_chunks": out.get("speech_chunks") or tts.split_for_speech(reply),
                "closing": out.get("closing"), "signature": out.get("signature"), "closing_words": {"yes": closing.YES_WORD[lang], "no": closing.NO_WORD[lang]} if out.get("closing") in ("ask", "clarify") else None,
                "timings": {**out.get("timings", {}), "total_ms": T.ms()}, "mode": out["mode"], "evidence": out["evidence"], "sources": out["sources"], "llm_error": out["llm_error"], "fallback_reason": out["fallback_reason"], "analysis": out.get("analysis")}
    finally:
        c.close()

@app.get("/api/conversations")
def list_conv(x_client_id: str | None = Header(default=None)):
    with db.session() as c: return db.list_conversations(c, _owner(x_client_id))

@app.get("/api/conversations/{cid}")
def get_conv(cid: str, x_client_id: str | None = Header(default=None)):
    with db.session() as c: conv = db.get_conversation(c, cid, _owner(x_client_id))
    if not conv: raise HTTPException(404, "Conversation not found")
    return conv

@app.delete("/api/conversations/{cid}")
def del_conv(cid: str, x_client_id: str | None = Header(default=None)):
    with db.session() as c: ok = db.delete_conversation(c, cid, _owner(x_client_id))
    if not ok: raise HTTPException(404, "Conversation not found")
    return {"deleted": cid}

class TtsIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    language: str
    session: str | None = Field(default=None, max_length=64)   # one id per spoken answer; lets the browser cancel chunks that have not started generating

class ProbeIn(BaseModel):
    language: str
    wait: bool = False          # True: block until the probe finishes (diagnostic scripts). False: start in the background and return the current state.

class CancelIn(BaseModel):
    session: str = Field(min_length=1, max_length=64)

@app.get("/api/tts/status")
def tts_status(): return _safe(tts.status, {"engine": tts.ENGINE, "error": "status unavailable", "languages": {}})

@app.post("/api/tts/probe")
def tts_probe(body: ProbeIn):
    """Real synthesis test for one language (see tts.probe). `languages[lang].verified` in /api/tts/status turns "verified" only after valid, non-silent audio was produced."""
    if body.language not in LANGUAGES: raise HTTPException(422, "Unsupported language")
    return tts.probe(body.language, force=True) if body.wait else tts.start_probe(body.language)

@app.post("/api/tts/cancel")
def tts_cancel(body: CancelIn):
    tts.cancel(body.session); return {"ok": True}

@app.post("/api/tts/plan")
def tts_plan(body: TtsIn):
    """How the frontend should chunk a reply for incremental playback (first chunk short)."""
    return {"chunks": tts.split_for_speech(body.text)}

@app.post("/api/tts")
def tts_speak(body: TtsIn):
    if body.language not in LANGUAGES: raise HTTPException(422, "Unsupported language")
    t = time.perf_counter()
    try:
        wav, info = tts.synthesize_ex(body.text, body.language, session=body.session)
        h = {"X-TTS-Ms": str(round((time.perf_counter() - t) * 1000)), "X-Audio-Seconds": str(round(tts.wav_seconds(wav), 2)), "X-TTS-Cache": str(info.get("cache", "")),
             **{f"X-TTS-{k.split('_')[0].title()}-Ms": str(v) for k, v in info.items() if k.endswith("_ms")}, "X-TTS-Engine": str(info.get("engine") or tts.ENGINE),      # what REALLY made this clip: indicf5_local | mithi_fallback | mithi | indicf5
             **({"X-TTS-Fallback": "".join(c if 32 <= ord(c) < 127 else "?" for c in str(info["fallback"]))[:160]} if info.get("fallback") else {}),
             "Access-Control-Expose-Headers": "X-TTS-Ms,X-TTS-Cache,X-TTS-Queue-Ms,X-TTS-Model-Ms,X-TTS-Init-Ms,X-TTS-Engine,X-TTS-Fallback,X-Audio-Seconds"}
        return Response(wav, media_type="audio/wav", headers=h)
    except tts.Cancelled:
        raise HTTPException(409, "cancelled")
    except RuntimeError as e:
        raise HTTPException(503, str(e))
    except Exception:
        log.exception("tts failed")
        raise HTTPException(503, "Natural voice failed. The device voice will be used instead.")

class ClientTimings(BaseModel):
    session: str | None = None; language: str | None = None
    record_end_to_transcript_ms: int | None = None; transcript_to_reply_ms: int | None = None
    reply_to_first_audio_ms: int | None = None; total_ms: int | None = None; voice: str | None = None
    text_visible_ms: int | None = None; tts_generation_ms: int | None = None; playback_ms: int | None = None   # voice = engine used: device | mithi | text

@app.post("/api/metrics")
def client_metrics(m: ClientTimings):
    """Browser-side timings (recording end -> transcript -> reply -> first audible playback), logged next to the server stages."""
    timing.emit("client", **m.model_dump())
    if m.voice == "server" and m.language and m.playback_ms is not None: tts.note_playback(m.language)    # a browser really finished playing server audio in this language
    return {"ok": True}