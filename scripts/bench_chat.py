"""REAL end-to-end text benchmark against the running backend: understanding, retrieval, LLM and total latency, plus fallback rate, for questions in all six
languages and all seven crop categories.     python scripts/bench_chat.py --api http://localhost:8080 [--repeat 2]
Reads the stage timings the server reports for each answer (understand_ms, retrieval_ms, llm_ms, total_ms). LLM FIRST-TOKEN time is written to the server log
(`stage: llm`, first_token_ms / first_content_ms): collect it with `docker compose logs backend | python scripts/latency_report.py`. Needs GROQ_API_KEY on the server
for the AI path; without it every answer is the offline guide and `mode` shows that. Writes CHAT_BENCHMARK.md. Standard library only."""
import argparse, json, statistics, sys, time, urllib.request
ap = argparse.ArgumentParser(); ap.add_argument("--api", default="http://localhost:8080"); ap.add_argument("--repeat", type=int, default=1); A = ap.parse_args(); API = A.api.rstrip("/")
Q = [  # (category, language, question)
 ("cereals", "en", "My paddy leaves are turning yellow. What could be wrong?"), ("cereals", "hi", "गेहूं की पत्तियों पर पीली धारियाँ दिख रही हैं, क्या करूँ?"), ("cereals", "te", "మొక్కజొన్న ఆకుల్లో రంధ్రాలు ఉన్నాయి, సుడిలో పురుగు కనిపిస్తోంది"),
 ("cereals", "kn", "ರಾಗಿ ಬೆಳೆ ಯಾವಾಗ ಬಿತ್ತನೆ ಮಾಡಬೇಕು?"), ("pulses", "hi", "चने की फसल सूख रही है, पौधे मुरझा रहे हैं"), ("pulses", "te", "కంది పంటలో పూత రాలిపోతోంది"), ("pulses", "ta", "உளுந்து இலைகள் மஞ்சள் நிறமாக மாறுகின்றன"),
 ("oilseeds", "en", "Why is my groundnut crop not developing pods?"), ("oilseeds", "hi", "सरसों में माहू लग गया है"), ("oilseeds", "kn", "ಸೂರ್ಯಕಾಂತಿಯಲ್ಲಿ ಕಾಳು ಕಟ್ಟುತ್ತಿಲ್ಲ"),
 ("cash", "en", "Why are my cotton flowers falling?"), ("cash", "te", "పత్తిలో గులాబీ రంగు పురుగు ఉంది"), ("cash", "ta", "கரும்பு மறுதாம்பு பயிரை எப்படி பராமரிப்பது?"), ("cash", "hi", "गन्ने की पत्तियाँ सूख रही हैं और अंदर से लाल है"),
 ("plantation", "en", "My chilli plants have curled leaves."), ("plantation", "ml", "കുരുമുളക് വള്ളി പെട്ടെന്ന് വാടുന്നു"), ("plantation", "kn", "ಅಡಿಕೆ ಕಾಯಿ ಕೊಳೆಯುತ್ತಿದೆ"), ("plantation", "ml", "തെങ്ങിൽ മച്ചിങ്ങ കൊഴിയുന്നു"), ("plantation", "ta", "மஞ்சள் பயிர் கிழங்கு அழுகுகிறது"),
 ("fruits", "en", "My mango tree is flowering but fruits are falling."), ("fruits", "ta", "வாழை இலைகள் ஓரத்தில் மஞ்சளாகி காய்கின்றன"), ("fruits", "te", "దానిమ్మ కాయలు పగులుతున్నాయి"), ("fruits", "hi", "नींबू के फल गिर रहे हैं"), ("fruits", "ml", "പപ്പായ ഇലകൾ ചുരുളുന്നു"),
 ("vegetables", "en", "How do I manage pests in my tomato crop?"), ("vegetables", "hi", "बैंगन में फल छेदक लग गया है"), ("vegetables", "te", "బెండ ఆకుల ఈనెలు పసుపు రంగులో ఉన్నాయి"), ("vegetables", "kn", "ಈರುಳ್ಳಿ ಸಂಗ್ರಹಣೆ ಹೇಗೆ ಮಾಡಬೇಕು?"), ("vegetables", "ml", "പാവൽ കായകൾ മഞ്ഞളിച്ച് കൊഴിയുന്നു"), ("vegetables", "ta", "முட்டைக்கோஸ் இலைகளில் துளைகள்")]
def pct(xs, p): xs = sorted(xs); return xs[min(len(xs) - 1, int(round(p * (len(xs) - 1))))]
rows = []
for cat, lang, q in Q * A.repeat:
    req = urllib.request.Request(API + "/api/chat", data=json.dumps({"text": q, "language": lang}).encode(), headers={"Content-Type": "application/json"}); t = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=120) as r: j = json.load(r)
        tm = j.get("timings") or {}; rows.append({"cat": cat, "lang": lang, "mode": j.get("mode"), "wall_ms": (time.perf_counter() - t) * 1000, "evidence": len(j.get("evidence") or []), "sources": len(j.get("sources") or []),
                                                  "reply_lang_ok": j.get("response_language") == lang, **{k: tm.get(k) for k in ("understand_ms", "retrieval_ms", "llm_ms", "total_ms")}})
    except Exception as e: rows.append({"cat": cat, "lang": lang, "mode": "ERROR", "error": str(e)[:80]})
ok = [r for r in rows if r["mode"] != "ERROR"]
def line(name, xs):
    out = [name, str(len(xs))]
    for k in ("understand_ms", "retrieval_ms", "llm_ms", "total_ms", "wall_ms"):
        v = [r[k] for r in xs if r.get(k) is not None]; out.append(f"{round(statistics.median(v))} / {round(pct(v, 0.95)) if len(v) >= 5 else '-'}" if v else "-")
    out += [f"{sum(r['mode'] == 'llm' for r in xs)}/{len(xs)}", f"{sum(r['mode'] in ('fallback', 'guide') for r in xs)}/{len(xs)}", f"{sum(r['evidence'] > 0 for r in xs)}/{len(xs)}"]; return "| " + " | ".join(out) + " |"
md = ["# Chat benchmark (running backend)", "", f"API {API}; {len(rows)} requests, {len(rows) - len(ok)} errors. Cells are median / p95 in ms (p95 only for 5 or more samples).", "",
      "| group | n | understand | retrieval | llm (answer) | server total | wall clock | AI answers | fallback/guide | had evidence |", "|---|---|---|---|---|---|---|---|---|---|", line("ALL", ok)]
md += [line("category: " + c, [r for r in ok if r["cat"] == c]) for c in dict.fromkeys(r["cat"] for r in ok)] + [line("language: " + l, [r for r in ok if r["lang"] == l]) for l in dict.fromkeys(r["lang"] for r in ok)]
open("CHAT_BENCHMARK.md", "w", encoding="utf-8").write("\n".join(md) + "\n"); print("\n".join(md))
