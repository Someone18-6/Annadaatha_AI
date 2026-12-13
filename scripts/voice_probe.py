"""MEASURE the voice pipeline stage by stage on YOUR recordings, against the running stack. Standard library only. No model settings are changed.

    python scripts/voice_probe.py --base http://localhost:8080 --repeat 3

Needs real recordings: audio_samples/<lang>/<name>.<wav|webm|m4a|mp3|ogg> (see audio_samples/README.txt). For every clip it calls, in the same order as the browser:
  1. POST /api/transcribe   (language forced to the folder name, exactly like the app)   -> wall ms, plus the server's own model/decode/whisper split and number of passes
  2. POST /api/chat         (only if a transcript came back)                              -> wall ms, plus understand / retrieval / llm split from the server
Run once with --repeat 3 so the first (possibly cold) call is reported separately from the warm ones.
Not measured here: the browser's silence wait (SILENCE_MS in useVoice.ts, logged by the browser as vad_silence_ms) and TTS. Transcript text is printed only with --show-text.
Output: a table on screen and voice_probe_report.json (numbers only)."""
import argparse, glob, json, mimetypes, os, statistics, sys, time, urllib.error, urllib.request, uuid

ap = argparse.ArgumentParser()
ap.add_argument("--base", default="http://localhost:8080"); ap.add_argument("--repeat", type=int, default=3); ap.add_argument("--langs", default="en,hi,te,ta,kn,ml")
ap.add_argument("--show-text", action="store_true"); ap.add_argument("--no-chat", action="store_true")
A = ap.parse_args(); BASE = A.base.rstrip("/")
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")

def post(path, data, ctype, headers=None, timeout=180):
    r = urllib.request.Request(BASE + path, data=data, headers={"Content-Type": ctype, **(headers or {})}, method="POST"); t = time.perf_counter()
    try:
        with urllib.request.urlopen(r, timeout=timeout) as x: body = x.read(); code = x.status
    except urllib.error.HTTPError as e: body, code = e.read(), e.code
    except Exception as e: body, code = str(e).encode(), 0
    ms = round((time.perf_counter() - t) * 1000)
    try: return code, json.loads(body), ms
    except ValueError: return code, {"detail": body[:120].decode("utf-8", "ignore")}, ms

def multipart(fields, fname, fbytes):
    b = uuid.uuid4().hex; out = b""
    for k, v in fields.items(): out += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    out += f'--{b}\r\nContent-Disposition: form-data; name="audio"; filename="{fname}"\r\nContent-Type: {mimetypes.guess_type(fname)[0] or "application/octet-stream"}\r\n\r\n'.encode() + fbytes + f"\r\n--{b}--\r\n".encode()
    return out, f"multipart/form-data; boundary={b}"

def med(xs): xs = [x for x in xs if isinstance(x, (int, float))]; return round(statistics.median(xs)) if xs else None

rows = []
for lang in A.langs.split(","):
    for f in sorted(glob.glob(os.path.join(ROOT, "audio_samples", lang, "*"))):
        if f.endswith((".txt", ".gitkeep")): continue
        data = open(f, "rb").read(); cid = "probe" + uuid.uuid4().hex[:10]; conv = None
        for i in range(A.repeat):
            body, ct = multipart({"language": lang}, os.path.basename(f), data)
            code, j, wall = post("/api/transcribe", body, ct); tm = j.get("timings") or {}
            row = {"lang": lang, "clip": os.path.basename(f), "run": i + 1, "stt_http": code, "stt_wall_ms": wall, "audio_s": (j.get("diagnostics") or {}).get("audio_seconds"),
                   "model_ms": tm.get("model_ms"), "decode_ms": tm.get("decode_ms"), "whisper_ms": tm.get("whisper_ms"), "passes": tm.get("passes"), "server_stt_ms": tm.get("total_ms"),
                   "uncertain": j.get("uncertain"), "uncertain_reasons": j.get("uncertain_reasons"), "reason": j.get("reason"), "chars": len(j.get("text") or "")}
            row["upload_and_overhead_ms"] = None if tm.get("total_ms") is None else wall - tm["total_ms"]
            if A.show_text: row["text"] = j.get("text")
            if j.get("text") and not A.no_chat:
                code, c, cw = post("/api/chat", json.dumps({"text": j["text"], "conversation_id": conv, "language": lang, "detected_language": j.get("detected_language")}).encode(), "application/json", {"X-Client-Id": cid})
                conv = c.get("conversation_id") or conv; ct_ = c.get("timings") or {}
                row.update(chat_http=code, chat_wall_ms=cw, understand_ms=ct_.get("understand_ms"), retrieval_ms=ct_.get("retrieval_ms"), llm_ms=ct_.get("llm_ms"), chat_mode=c.get("mode"), llm_error=c.get("llm_error"))
            rows.append(row)
if not rows: sys.exit("No recordings found in audio_samples/<lang>/ . Record some first (scripts/sample_recorder.html).")
json.dump(rows, open(os.path.join(ROOT, "voice_probe_report.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

cols = ("stt_wall_ms", "whisper_ms", "decode_ms", "upload_and_overhead_ms", "chat_wall_ms", "understand_ms", "llm_ms")
print(f"{'lang':<5}{'runs':>5}{'first':>8}{'warm med':>10}" + "".join(f"{c.replace('_ms',''):>14}" for c in cols[1:]) + f"{'passes>1':>10}{'uncertain':>10}")
for lang in A.langs.split(","):
    rs = [r for r in rows if r["lang"] == lang]
    if not rs: continue
    firsts = [r["stt_wall_ms"] for r in rs if r["run"] == 1]; warm = [r for r in rs if r["run"] > 1] or rs
    print(f"{lang:<5}{len(rs):>5}{med(firsts):>8}{med([r['stt_wall_ms'] for r in warm]):>10}" + "".join(f"{str(med([r.get(c) for r in warm])):>14}" for c in cols[1:])
          + f"{sum((r['passes'] or 1) > 1 for r in rs):>7}/{len(rs):<2}{sum(bool(r['uncertain']) for r in rs):>7}/{len(rs):<2}")
print("\nstt_wall = what the browser waits for /api/transcribe; whisper/decode = server compute; upload_and_overhead = stt_wall - server total (network, upload, queueing).")
print("chat_wall = /api/chat; understand + llm = the two serial LLM calls inside it. 'uncertain' = clips that would stop at the review screen instead of answering.")
print("Report (numbers only): voice_probe_report.json")
