"""Measures what CAN be measured without model weights or network: retrieval, rule-based answer, DB turn, WAV validation, concurrent DB writers.
It does NOT measure Whisper, Groq, Mithi or the browser. Usage: python scripts/measure_offline.py"""
import os, statistics, sys, tempfile, threading, time
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
os.environ["DB_PATH"] = tempfile.mktemp(suffix=".db"); os.environ["KNOWLEDGE_DIR"] = os.path.join(ROOT, "backend", "knowledge"); os.environ.pop("GROQ_API_KEY", None)
sys.path.insert(0, os.path.join(ROOT, "backend")); sys.path.insert(0, os.path.join(ROOT, "backend"))
import importlib.util
spec = importlib.util.spec_from_file_location("t", os.path.join(ROOT, "backend", "test_audit_fixes.py")); t = importlib.util.module_from_spec(spec); spec.loader.exec_module(t)
from app import db, retrieval, tts
def bench(fn, n=200):
    xs = []
    for _ in range(n): s = time.perf_counter(); fn(); xs.append((time.perf_counter() - s) * 1000)
    xs.sort(); return {"n": n, "median_ms": round(statistics.median(xs), 3), "p95_ms": round(xs[int(n * .95) - 1], 3)}
t0 = time.perf_counter(); retrieval.reload(); print("knowledge load (ms):", round((time.perf_counter() - t0) * 1000, 1), retrieval.stats()["documents"], "documents")
for l in ("en", "te", "ta"): print(f"retrieval.search [{l}]:", bench(lambda: retrieval.search(t.PADDY[l], l, k=50)))
print("full offline chat turn (DB + context + rule-based answer), te:", bench(lambda: t.chat_turn("farmer-bench-01", None, t.PADDY["te"], "te"), 100))
w = t.wav16(3.0); print("tts.validate_wav strict, 3 s of 24 kHz audio:", bench(lambda: tts.validate_wav(w, strict=True), 50))
errs = []
def worker(n):
    try:
        for i in range(25): t.chat_turn(f"farmer-bench-{n:02d}", None, t.PADDY["en"], "en")
    except Exception as e: errs.append(repr(e))
s = time.perf_counter(); th = [threading.Thread(target=worker, args=(n,)) for n in range(8)]; [x.start() for x in th]; [x.join() for x in th]
print(f"8 concurrent farmers x 25 turns: {round(time.perf_counter() - s, 2)} s, errors: {len(errs)}")
