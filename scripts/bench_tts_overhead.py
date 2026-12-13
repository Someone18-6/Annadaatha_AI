"""Measures the BACKEND's own overhead around IndicF5 (not the model): how many /health round trips a spoken chunk costs and how much time they add.
Runs anywhere: it starts a small stand-in IndicF5 server (real HTTP, fixed synthesis time, configurable /health delay), so the numbers isolate our code path.
    python scripts/bench_tts_overhead.py [--n 30] [--health-ms 40] [--synth-ms 150]
"before" = INDICF5_HEALTH_TTL=0 (the old behaviour: /health asked again for every check); "after" = the default TTL."""
import argparse, io, json, os, statistics, struct, sys, threading, time, wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, default=30); ap.add_argument("--health-ms", type=float, default=40); ap.add_argument("--synth-ms", type=float, default=150)
A = ap.parse_args(); COUNT = {"health": 0, "synth": 0}

def wav(seconds=0.6, rate=24000):
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes(b"".join(struct.pack("<h", int(9000 * ((i // 60) % 2 * 2 - 1))) for i in range(int(seconds * rate))))
    return b.getvalue()
WAV = wav()

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        COUNT["health"] += 1; time.sleep(A.health_ms / 1000)
        raw = json.dumps({"ok": True, "model_loaded": True, "languages": {l: {"available": True} for l in ("hi", "te", "ta", "kn", "ml")}}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(raw))); self.end_headers(); self.wfile.write(raw)
    def do_POST(self):
        COUNT["synth"] += 1; self.rfile.read(int(self.headers.get("Content-Length", "0"))); time.sleep(A.synth_ms / 1000)
        self.send_response(200); self.send_header("Content-Type", "audio/wav"); self.send_header("Content-Length", str(len(WAV))); self.end_headers(); self.wfile.write(WAV)

srv = ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
os.environ.update(TTS_ENGINE="indicf5_local", INDICF5_URL=f"http://127.0.0.1:{srv.server_address[1]}", TTS_DISK_CACHE="false", LOG_LEVEL="WARNING")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))
from app import tts  # noqa: E402

def run(label, ttl):
    tts.HEALTH_TTL = ttl; tts.HEALTH_FAIL_TTL = min(ttl, 2); tts._health.update(v=None, t=0.0); tts._cache.clear(); COUNT.update(health=0, synth=0); ms = []
    for i in range(A.n):
        t = time.perf_counter(); tts.synthesize_ex(f"{label} వాక్యం సంఖ్య {i}", "te"); ms.append((time.perf_counter() - t) * 1000)
    ms.sort(); p95 = ms[min(len(ms) - 1, int(round(0.95 * (len(ms) - 1))))]
    r = {"label": label, "n": A.n, "health_calls_per_chunk": round(COUNT["health"] / A.n, 2), "median_ms": round(statistics.median(ms), 1), "p95_ms": round(p95, 1),
         "overhead_median_ms": round(statistics.median(ms) - A.synth_ms, 1)}
    print(json.dumps(r)); return r

print(json.dumps({"stand_in_engine": True, "synth_ms": A.synth_ms, "health_ms": A.health_ms, "note": "measures backend overhead only; real IndicF5 speed must be measured with scripts/bench_tts.py on your machine"}))
b = run("before (no health cache)", 0.0); a = run("after (health cached)", 10.0)
print(json.dumps({"saved_median_ms_per_chunk": round(b["median_ms"] - a["median_ms"], 1), "health_calls_removed_per_chunk": round(b["health_calls_per_chunk"] - a["health_calls_per_chunk"], 2)}))
