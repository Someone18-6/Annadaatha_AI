"""The language-aware IndicF5 service and the backend's use of it, over REAL HTTP on localhost.
[STAND-IN MODEL] torch / IndicF5 are not needed: the model is replaced by a tone generator that records which reference it was given. Everything else is the
shipped code: the HTTP server, authentication, validation, reference checks, the one-at-a-time queue, and backend/app/tts.py talking to it.
What this can NOT show: that the real model loads, speaks a language intelligibly, or how long it takes. That is scripts/validate_deployment.py on the real machine."""
import importlib.util, io, json, math, os, struct, threading, time, urllib.error, urllib.request, wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pytest
os.environ.setdefault("KNOWLEDGE_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "knowledge"))
from app import tts

spec = importlib.util.spec_from_file_location("indicf5_server", Path(__file__).resolve().parent.parent / "indicf5_service" / "server.py")
S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
TOKEN = "test-token-0123456789-abcdefghij"
SENT = {"hi": "किसान अपने खेत में सुबह जल्दी काम शुरू करता है।", "te": "రైతు ఉదయాన్నే తన పొలంలో పని మొదలుపెడతాడు.", "ta": "விவசாயி காலையில் தன் வயலில் வேலை தொடங்குகிறார்.",
        "kn": "ರೈತ ಬೆಳಿಗ್ಗೆ ತನ್ನ ಹೊಲದಲ್ಲಿ ಕೆಲಸ ಪ್ರಾರಂಭಿಸುತ್ತಾನೆ.", "ml": "കർഷകൻ രാവിലെ തന്റെ വയലിൽ ജോലി തുടങ്ങുന്നു."}

def tone(seconds=5.0, rate=24000, amp=9000) -> bytes:
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes(b"".join(struct.pack("<h", int(amp * math.sin(2 * math.pi * 220 * i / rate))) for i in range(int(seconds * rate))))
    return b.getvalue()

class FakeEngine:
    name = "indicf5"
    def __init__(self): self.state, self.error, self.calls, self.active, self.max_active, self.delay, self.fail = "ready", None, [], 0, 0, 0.0, False
    def info(self): return {"device": "test", "threads": 1, "nfe_step": "library default"}
    def synthesize(self, text, ref_wav, ref_text, speed):
        self.active += 1; self.max_active = max(self.max_active, self.active)
        try:
            time.sleep(self.delay)
            if self.fail: raise RuntimeError("simulated inference failure")
            self.calls.append({"text": text, "ref_lang": ref_wav.parent.name, "ref_text": ref_text, "speed": speed}); return tone(0.6), 0.6
        finally: self.active -= 1

def write_ref(root: Path, lang: str, text=None, seconds=5.0, amp=9000, licence="Recorded by the test suite; synthetic tone, free to use."):
    d = root / lang; d.mkdir(parents=True, exist_ok=True)
    (d / "ref.wav").write_bytes(tone(seconds, amp=amp)); (d / "ref.txt").write_text(text if text is not None else SENT[lang], encoding="utf-8"); (d / "LICENSE.txt").write_text(licence, encoding="utf-8")

@pytest.fixture()
def svc(tmp_path):
    for l in S.LANGS: write_ref(tmp_path, l)
    eng = FakeEngine(); service = S.Service(eng, tmp_path, TOKEN, max_queue=6, cache_max=8); srv = S.make_server(service, "127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    service.url = f"http://127.0.0.1:{srv.server_address[1]}"; service.eng = eng; service.refs = tmp_path
    yield service
    srv.shutdown(); srv.server_close()

def call(svc, path="/synthesize", body=None, token=TOKEN, raw=None, method=None):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None); h = {"Content-Type": "application/json"}
    if token: h["Authorization"] = "Bearer " + token
    req = urllib.request.Request(svc.url + path, data=data, headers=h, method=method or ("POST" if data is not None else "GET"))
    try:
        with urllib.request.urlopen(req, timeout=20) as r: return r.status, r.read(), dict(r.headers)
    except urllib.error.HTTPError as e: return e.code, e.read(), dict(e.headers)
def err(resp): return json.loads(resp[1])["code"]

class TestService:
    def test_liveness_needs_no_token_and_reveals_nothing(self, svc):
        code, body, _ = call(svc, "/health", token=None); j = json.loads(body)
        assert code == 200 and j == {"ok": True, "service": "annadaatha-indicf5", "api_version": 2, "model_loaded": True}
    def test_readiness_with_token_lists_every_language_and_never_the_token(self, svc):
        code, body, _ = call(svc, "/health"); j = json.loads(body)
        assert code == 200 and j["ready_languages"] == ["hi", "te", "ta", "kn", "ml"] and j["languages"]["en"]["available"] is False and TOKEN not in body.decode()
        assert j["languages"]["te"]["reference"]["seconds"] == 5.0 and j["languages"]["te"]["reference"]["channels"] == 1
    def test_wrong_or_missing_token_is_refused(self, svc):
        assert call(svc, "/health", token="wrong-token-wrong-token-wrong")[0] == 401
        for tok in (None, "wrong-token-wrong-token-wrong", TOKEN[:-1]): assert call(svc, body={"text": SENT["te"], "language": "te"}, token=tok)[0] == 401
        assert svc.eng.calls == []
    @pytest.mark.parametrize("lang", S.LANGS)
    def test_each_language_uses_its_own_reference_and_returns_wav(self, svc, lang):
        code, body, h = call(svc, body={"text": SENT[lang], "language": lang})
        assert code == 200 and h["Content-Type"] == "audio/wav" and body[:4] == b"RIFF" and h["X-Engine"] == "indicf5" and h["X-Language"] == lang and h["X-Reference-Language"] == lang
        with wave.open(io.BytesIO(body)) as w: assert w.getnframes() / w.getframerate() > 0.3
        assert svc.eng.calls[-1] == {"text": SENT[lang], "ref_lang": lang, "ref_text": SENT[lang], "speed": 1.0}
    def test_language_is_required_and_there_is_no_default(self, svc):
        assert err(call(svc, body={"text": "नमस्ते"})) == "language_required" and err(call(svc, body={"text": "x", "language": ""})) == "language_required" and svc.eng.calls == []
    def test_english_and_unknown_languages_are_refused_not_spoken_with_another_voice(self, svc):
        for l in ("en", "pa", "mr", "xx"): r = call(svc, body={"text": "hello", "language": l}); assert r[0] == 422 and err(r) == "unsupported_language"
        assert svc.eng.calls == []
    def test_text_and_speed_validation(self, svc):
        assert err(call(svc, body={"text": "   ", "language": "te"})) == "text_empty" and err(call(svc, body={"language": "te"})) == "text_empty"
        assert err(call(svc, body={"text": "అ" * 1501, "language": "te"})) == "text_too_long"
        for sp in ("fast", 0, 0.49, 2.01, -1, True, None, [1]): r = call(svc, body={"text": SENT["te"], "language": "te", "speed": sp}); assert r[0] == 422 and err(r) == "invalid_speed", sp
        assert call(svc, body={"text": SENT["te"], "language": "te", "speed": 1.25})[0] == 200 and svc.eng.calls[-1]["speed"] == 1.25
        assert call(svc, raw=b"{not json")[0] == 400 and call(svc, raw=b'["a"]')[0] == 400 and call(svc, "/nope", body={})[0] == 404
    def test_long_input_at_the_limit_is_accepted(self, svc): assert call(svc, body={"text": "అ" * 1500, "language": "te"})[0] == 200
    def test_missing_reference_is_reported_and_never_replaced_by_another_language(self, svc):
        (svc.refs / "kn" / "ref.wav").unlink(); r = call(svc, body={"text": SENT["kn"], "language": "kn"})
        assert r[0] == 503 and err(r) == "reference_missing" and "ref.wav" in json.loads(r[1])["error"] and svc.eng.calls == []
        h = json.loads(call(svc, "/health")[1]); assert h["languages"]["kn"]["available"] is False and "kn" not in h["ready_languages"] and h["languages"]["te"]["available"]
    def test_a_reference_in_the_wrong_language_or_bad_format_is_rejected(self, svc):
        punjabi = "ਭਹੰਪੀ ਵਿੱਚ ਸਮਾਰਕਾਂ ਦੇ ਭਵਨ ਨਿਰਮਾਣ ਕਲਾ ਦੇ ਵੇਰਵੇ ਗੁੰਝਲਦਾਰ ਹਨ।"
        for lang, kw, word in [("hi", {"text": punjabi}, "script"), ("te", {"seconds": 20.0}, "must be"), ("ta", {"seconds": 1.0}, "must be"), ("kn", {"amp": 0}, "silent"), ("ml", {"licence": "ok"}, "consent"), ("hi", {"text": ""}, "exact words")]:
            write_ref(svc.refs, lang, **kw); r = call(svc, body={"text": SENT[lang], "language": lang}); assert r[0] == 503 and err(r) == "reference_invalid" and word in json.loads(r[1])["error"], (lang, r[1])
        assert svc.eng.calls == []
    def test_inference_failure_is_an_answer_and_the_server_keeps_working(self, svc):
        svc.eng.fail = True; r = call(svc, body={"text": SENT["te"], "language": "te"}); assert r[0] == 500 and err(r) == "inference_failed" and "simulated" not in r[1].decode()
        svc.eng.fail = False; assert call(svc, body={"text": SENT["te"], "language": "te"})[0] == 200 and json.loads(call(svc, "/health")[1])["stats"]["errors"] == 1
    def test_only_one_inference_runs_at_a_time(self, svc):
        svc.eng.delay = 0.08
        with ThreadPoolExecutor(6) as ex: res = list(ex.map(lambda i: call(svc, body={"text": f"{SENT['te']} {i}", "language": "te"})[0], range(6)))
        assert res == [200] * 6 and svc.eng.max_active == 1
    def test_overload_is_refused_cleanly_instead_of_queueing_forever(self, svc):
        svc.max_queue = 2; svc.eng.delay = 0.25
        with ThreadPoolExecutor(8) as ex: res = list(ex.map(lambda i: call(svc, body={"text": f"{SENT['hi']} {i}", "language": "hi"}), range(8)))
        codes = [r[0] for r in res]; assert 200 in codes and 503 in codes and all(err(r) == "busy" for r in res if r[0] == 503) and svc.eng.max_active == 1
    def test_repeated_request_is_served_from_the_clip_cache(self, svc):
        a = call(svc, body={"text": SENT["ml"], "language": "ml"}); b = call(svc, body={"text": SENT["ml"], "language": "ml"})
        assert a[2]["X-Cache"] == "miss" and b[2]["X-Cache"] == "hit" and a[1] == b[1] and len(svc.eng.calls) == 1
        write_ref(svc.refs, "ml", text=SENT["ml"] + " കൃഷി."); assert call(svc, body={"text": SENT["ml"], "language": "ml"})[2]["X-Cache"] == "miss"       # a changed reference is a different voice
    def test_while_the_model_loads_or_after_it_failed_requests_get_a_clear_503(self, svc):
        svc.eng.state = "loading"; r = call(svc, body={"text": SENT["te"], "language": "te"}); assert r[0] == 503 and err(r) == "model_loading"
        h = json.loads(call(svc, "/health")[1]); assert h["model_loaded"] is False and h["ready"] is False and h["languages"]["te"]["code"] == "model_loading"
        svc.eng.state = "failed"; assert err(call(svc, body={"text": SENT["te"], "language": "te"})) == "model_failed"
    def test_token_is_never_logged(self, svc, capsys):
        call(svc, body={"text": SENT["te"], "language": "te"}); call(svc, "/health"); call(svc, body={"text": "x", "language": "te"}, token="bad-token-bad-token-bad-token")
        out = capsys.readouterr(); assert TOKEN not in out.out + out.err
    def test_token_file_is_used_when_the_variable_is_not_set(self, tmp_path, monkeypatch):
        f = tmp_path / "tok.txt"; f.write_text("﻿" + TOKEN + "\n", encoding="utf-8"); monkeypatch.delenv("INDICF5_API_TOKEN", raising=False); monkeypatch.setenv("INDICF5_TOKEN_FILE", str(f))
        assert S.load_token() == TOKEN

@pytest.fixture()
def backend(svc, monkeypatch):
    """backend/app/tts.py pointed at the test service, with no Mithi installed (as on a machine where only IndicF5 is set up)."""
    monkeypatch.setattr(tts, "ENGINE", "indicf5_local"); monkeypatch.setattr(tts, "INDICF5_URL", svc.url); monkeypatch.setattr(tts, "INDICF5_TOKEN", TOKEN)
    monkeypatch.setattr(tts, "HEALTH_TTL", 0.0); monkeypatch.setattr(tts, "HEALTH_FAIL_TTL", 0.0); monkeypatch.setattr(tts, "DISK_ON", False)
    monkeypatch.setattr(tts, "_mithi_problem", lambda: "Mithi model files are not installed"); tts._cache.clear(); tts._health.update(v=None, t=0.0); tts._probe.clear()
    return svc
def with_mithi(monkeypatch):
    made = []; monkeypatch.setattr(tts, "_mithi_problem", lambda: ""); monkeypatch.setattr(tts, "_mithi", lambda text, lang, session=None: made.append((lang, text)) or tone(0.7)); return made

class TestBackendWithService:
    @pytest.mark.parametrize("lang", S.LANGS)
    def test_language_reaches_the_service_and_the_clip_is_labelled_indicf5(self, backend, lang):
        wav, info = tts.synthesize_ex(SENT[lang], lang)
        assert info["engine"] == "indicf5_local" and not info.get("fallback") and tts.validate_wav(wav, strict=True)["ok"] and backend.eng.calls[-1]["ref_lang"] == lang and backend.eng.calls[-1]["text"] == SENT[lang]
        again, info2 = tts.synthesize_ex(SENT[lang], lang); assert again == wav and info2 == {"cache": "memory", "engine": "indicf5_local"} and len(backend.eng.calls) == 1
    def test_english_is_never_sent_to_indicf5(self, backend, monkeypatch):
        st = tts.availability()["en"]; assert st["available"] is False and st["engine"] == "device" and "no English" in st["reason"]
        with pytest.raises(RuntimeError): tts.synthesize_ex("Hello farmer", "en")
        made = with_mithi(monkeypatch); _, info = tts.synthesize_ex("Hello farmer", "en"); assert info["engine"] == "mithi_fallback" and made == [("en", "Hello farmer")] and backend.eng.calls == []
    def test_missing_reference_is_an_honest_fallback_with_the_reason(self, backend, monkeypatch):
        (backend.refs / "ta" / "ref.txt").unlink(); st = tts.availability()["ta"]
        assert st["available"] is False and "ref.txt" in st["reason"] and tts.availability()["te"]["engine"] == "indicf5_local"            # no Mithi: no natural voice, and it says why
        made = with_mithi(monkeypatch); _, info = tts.synthesize_ex(SENT["ta"], "ta")
        assert info["engine"] == "mithi_fallback" and "ref.txt" in info["fallback"] and made and backend.eng.calls == []
    def test_fallback_clip_is_never_replayed_as_indicf5(self, backend, monkeypatch):
        made = with_mithi(monkeypatch); backend.eng.fail = True
        _, a = tts.synthesize_ex(SENT["te"], "te"); assert a["engine"] == "mithi_fallback" and "500" in a["fallback"] and len(made) == 1
        backend.eng.fail = False; wav, b = tts.synthesize_ex(SENT["te"], "te")                        # IndicF5 works again: the SAME text must be synthesised by IndicF5, not served from the fallback's clip
        assert b["engine"] == "indicf5_local" and b["cache"] == "miss" and backend.eng.calls[-1]["text"] == SENT["te"]
        _, c = tts.synthesize_ex(SENT["te"], "te"); assert c == {"cache": "memory", "engine": "indicf5_local"} and len(made) == 1
    def test_wrong_token_is_reported_not_hidden(self, backend, monkeypatch):
        monkeypatch.setattr(tts, "INDICF5_TOKEN", "wrong-token-wrong-token-wrong"); st = tts.status()
        assert st["indicf5_service"]["ok"] is False and st["languages"]["te"]["available"] is False and "IndicF5" in st["languages"]["te"]["reason"] and backend.eng.calls == []
    def test_service_down_falls_back_and_says_so(self, backend, monkeypatch):
        monkeypatch.setattr(tts, "INDICF5_URL", "http://127.0.0.1:9"); assert tts.availability()["hi"]["available"] is False
        made = with_mithi(monkeypatch); _, info = tts.synthesize_ex(SENT["hi"], "hi"); assert info["engine"] == "mithi_fallback" and "unavailable" in info["fallback"] and made
    def test_old_single_reference_server_is_never_used_for_any_language(self, monkeypatch, backend):
        """The server that is running today: /health has no languages, /synthesize ignores `language` and speaks with ONE hard-coded reference."""
        posts = []
        def old(method="GET", payload=None, timeout=3):
            if method == "POST": posts.append(payload); return tone(0.6)
            return {"status": "ok", "ok": True, "model_loaded": True}
        monkeypatch.setattr(tts, "_indicf5_remote", old); tts._health.update(v=None)
        st = tts.availability(); assert all(not st[l]["available"] and "older single-reference version" in st[l]["reason"] for l in S.LANGS)
        made = with_mithi(monkeypatch); _, info = tts.synthesize_ex(SENT["te"], "te"); assert info["engine"] == "mithi_fallback" and posts == [] and made
    def test_speed_setting_is_validated_before_it_is_sent(self, backend, monkeypatch):
        monkeypatch.setenv("INDICF5_SPEED", "1.2"); tts.synthesize_ex(SENT["kn"], "kn"); assert backend.eng.calls[-1]["speed"] == 1.2
        monkeypatch.setenv("INDICF5_SPEED", "9"); tts.synthesize_ex(SENT["kn"] + " ಮತ್ತೆ", "kn"); assert backend.eng.calls[-1]["speed"] == 1.0
