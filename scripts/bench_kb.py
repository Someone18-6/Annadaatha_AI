"""Repeatable benchmark of the crop knowledge retrieval: latency (median / p95) and accuracy, for all 53 crops, six languages and seven crop categories.
    python scripts/bench_kb.py            # prints a JSON report; add --md to print a markdown table
No model, no network: this measures OUR retrieval code on the machine it runs on. LLM, STT and TTS latency are measured by the other bench_* scripts on the deployment hardware.
Accuracy here means: (1) crop identification = the crop named in a farmer-style sentence is the crop found, per language; (2) topic hit@k = a record of the expected topic
is in the top k for a labelled question. It does NOT measure whether the agronomy text is correct."""
import json, os, statistics, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend")); os.environ.setdefault("KNOWLEDGE_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend", "knowledge"))
from app import cropkb, retrieval  # noqa: E402

# A farmer-style carrier sentence per language; {} is replaced by the crop's own name in that language.
CARRIER = {"en": "my {} crop has a problem, the leaves look bad", "hi": "मेरी {} की फसल में समस्या है, पत्ते खराब दिख रहे हैं", "te": "నా {} పంటలో సమస్య ఉంది, ఆకులు బాగాలేవు",
           "ta": "என் {} பயிரில் பிரச்சனை உள்ளது, இலைகள் சரியில்லை", "kn": "ನನ್ನ {} ಬೆಳೆಯಲ್ಲಿ ಸಮಸ್ಯೆ ಇದೆ, ಎಲೆಗಳು ಚೆನ್ನಾಗಿಲ್ಲ", "ml": "എന്റെ {} കൃഷിയിൽ പ്രശ്നമുണ്ട്, ഇലകൾ മോശമാണ്"}
# topic questions, applied to EVERY crop (so every category is covered by the same test)
TOPIC_Q = [("when should I sow or plant {}", ("season", "planting")), ("how much water does {} need and when to irrigate", ("water",)), ("which insects attack {} and what are the signs", ("pest", "ipm")),
           ("what diseases affect {}", ("disease", "ipm")), ("when is {} ready to harvest", ("harvest",)), ("how do I store {} after harvest", ("postharvest",)),
           ("how to control weeds in {}", ("weeds",)), ("why is my {} yield low", ("lowyield",)), ("what soil is good for {}", ("soil",)), ("what fertilizer and nutrients does {} need", ("nutrient", "deficiency"))]

def pct(xs, p): xs = sorted(xs); return xs[min(len(xs) - 1, int(round(p * (len(xs) - 1))))]
def summary(ms): return {"n": len(ms), "median_ms": round(statistics.median(ms), 3), "p95_ms": round(pct(ms, 0.95), 3), "max_ms": round(max(ms), 3)}

t = time.perf_counter(); cropkb.reload(); load_ms = round((time.perf_counter() - t) * 1000, 1)
t = time.perf_counter(); retrieval.reload(); retrieval.search_semantic("warm up", None); idx_ms = round((time.perf_counter() - t) * 1000, 1)
crops = cropkb.crops(); report = {"machine": {"cpus": os.cpu_count(), "python": sys.version.split()[0]}, "kb": cropkb.stats(), "load_ms": load_ms, "sourced_index_ms": idx_ms}

ident = {l: [0, 0] for l in CARRIER}; ident_ms = []; misses = []
for key, c in crops.items():
    for lang, tpl in CARRIER.items():
        for name in c.names.get(lang, []):
            q = tpl.format(name.rstrip("$")); t = time.perf_counter(); got = cropkb.identify(q); ident_ms.append((time.perf_counter() - t) * 1000)
            ident[lang][1] += 1
            if got[:1] == [key]: ident[lang][0] += 1
            else: misses.append((key, lang, name, got))
report["crop_identification"] = {"by_language": {l: {"correct": a, "total": b, "accuracy": round(a / b, 4) if b else None} for l, (a, b) in ident.items()}, "latency": summary(ident_ms), "misses": misses[:15]}

by_cat = {}; search_ms = []; sem_ms = []; topic_miss = []
for key, c in crops.items():
    for tpl, want in TOPIC_Q:
        q = tpl.format(c.display); t = time.perf_counter(); hits = cropkb.search(q, k=4); search_ms.append((time.perf_counter() - t) * 1000)
        t = time.perf_counter(); retrieval.search_semantic(q, c.display); sem_ms.append((time.perf_counter() - t) * 1000)
        ok1 = bool(hits) and hits[0]["doc"].crop == key and hits[0]["doc"].topic in want; ok3 = any(h["doc"].crop == key and h["doc"].topic in want for h in hits[:3])
        d = by_cat.setdefault(c.category, {"n": 0, "hit@1": 0, "hit@3": 0, "wrong_crop": 0}); d["n"] += 1; d["hit@1"] += ok1; d["hit@3"] += ok3; d["wrong_crop"] += any(h["doc"].crop != key for h in hits)
        if not ok3: topic_miss.append((key, tpl.format("X"), [h["doc"].topic for h in hits[:3]]))
for d in by_cat.values(): d["hit@1"] = round(d["hit@1"] / d["n"], 3); d["hit@3"] = round(d["hit@3"] / d["n"], 3)
tot = sum(d["n"] for d in by_cat.values())
report["topic_retrieval"] = {"questions": tot, "by_category": by_cat, "overall_hit@1": round(sum(d["hit@1"] * d["n"] for d in by_cat.values()) / tot, 3), "overall_hit@3": round(sum(d["hit@3"] * d["n"] for d in by_cat.values()) / tot, 3),
                             "crop_reference_latency": summary(search_ms), "full_retrieval_latency (sourced + general)": summary(sem_ms), "misses": topic_miss[:12]}
if "--md" in sys.argv:
    print("| Category | Questions | hit@1 | hit@3 | wrong-crop results |\n|---|---|---|---|---|")
    for cat, d in by_cat.items(): print(f"| {cropkb.CATEGORIES[cat]} | {d['n']} | {d['hit@1']} | {d['hit@3']} | {d['wrong_crop']} |")
else: print(json.dumps(report, ensure_ascii=False, indent=1))
