"""LLM-first conversation pipeline.  understand -> remember -> retrieve -> answer -> safety-check.

Nothing here decides the farmer's meaning with keyword lists. The LLM reads the (possibly dialectal / Romanised / code-mixed / emotional) message together with the
conversation and structured memory, and returns a structured *understanding*. Retrieval is then a SUPPORT for the answer, not a gate on what may be asked.
What stays deterministic, on purpose, is only what must never depend on a model's mood: the safety validator (no doses, no links, right language, no guarantees),
bounded memory, honest citations (only evidence the answer actually used) and the offline fallback when the LLM is unreachable.
Farmer text is never logged here: timing.emit receives numbers and codes only."""
import json, os, re, time
from . import kb, llm, retrieval, safety, timing
from .lang import LANGUAGES, detect_text

HISTORY_TURNS = int(os.getenv("CONVO_HISTORY_TURNS", "12")); TURN_CHARS = 700
EMOTIONS = ("calm", "worried", "fearful", "frustrated", "sad", "hopeless", "confused", "urgent", "hopeful", "grateful", "angry")
INTENTS = ("diagnose_problem", "ask_advice", "ask_prevention", "ask_amount_or_dose", "ask_product", "ask_price_market_scheme", "ask_weather", "followup_same_problem",
           "report_action_taken", "express_feeling", "greeting_or_thanks", "clarify_or_repeat", "off_topic", "unclear")

UNDERSTAND = """You read ONE farmer's latest message inside an ongoing conversation and write down what they mean, so a later step can answer them well.
The farmer speaks Telugu, Hindi, Tamil, Kannada, Malayalam, Punjabi or English, often MIXED together, with village words, dialect, slang, spelling mistakes, Telugu/Hindi/Punjabi/etc. typed in English letters,
and speech-recognition errors. Infer MEANING, never exact words: the farmer is never required to phrase anything in a particular way. Describe problems indirectly is normal
("leaves look burnt", "plant is tired", "something is eating at night"). Resolve references ("that crop", "the same problem", "it", "I already tried that") using the conversation and MEMORY.
Never invent facts the farmer did not state. Output ONLY one JSON object with these keys:
"standalone_question": the request rewritten in clear English, fully resolved, keeping every concrete detail (crop, symptom, stage, weather, how long, how much area, what they tried).
"retrieval_query": 8-25 English keywords/phrases for searching an agricultural reference library: crop (with common synonyms), symptoms, likely pests/diseases/nutrient or water problems.
"crop": the crop's common English name, or null if none is under discussion (ANY crop, even rare). "crop_as_said": the word the farmer used.
"intent": one of {intents}.
"emotion": {{"label": one of {emotions}, "intensity": 0-3}} (what the farmer feels, from tone and content, not only explicit words).
"urgency": "low" | "medium" | "high" (high = crop being lost quickly, or a person/animal is at risk).
"tried": list of things the farmer says they already did (short English phrases).
"facts": object of NEWLY stated facts, short English values, keys from: stage, area, location, season, weather, irrigation, soil, variety, duration, spread, other.
"missing_info": at most 2 facts that would most change the advice and are not yet known (English), or [].
"human_health_risk": true if a person/child/animal may be poisoned, injured or bitten, or the farmer talks about harming themselves; else false.
"languages_seen": list of language codes you notice (te, hi, ta, kn, ml, pa, en).
"needs_clarification": true ONLY if no useful guidance is possible without asking.
MEMORY (what is already known about this farmer and field): {memory}"""

ANSWER = """You are Annadaatha AI, a warm, practical farming helper talking with a farmer in India in a real, ongoing conversation. Be the knowledgeable, kind person a farmer would trust, not a form or a script.
LANGUAGE: write ONLY in {language} ({code}), in its own script, in simple spoken words, as you would say it aloud. Never switch language even if the farmer mixes languages or earlier turns used another one.
If the user speaks or writes in a different regional language than {language}, do NOT say "I only speak {language}"; instead politely say in {language} to speak in {language} or switch to their preferred language using the language selector at the top.
SCOPE (strict): ONLY answer questions related to farming, crops, seeds, soil health, organic or natural farming inputs, pests, plant diseases, irrigation, weather impact on crops, livestock, or agricultural markets.
If intent is off_topic or the user asks about anything unrelated to agriculture (such as sports, celebrities, movies, politics, coding, or general trivia), do NOT answer the off-topic question. Reply politely in 1 to 2 short sentences in {language} saying you are Annadaatha AI, a dedicated farming advisor, and invite them to ask about their crops, soil health, pests, or organic farming.
HOW TO TALK
- Answer what THIS farmer actually said, in THEIR situation. Use MEMORY and the conversation: never ask again for something they already told you; if they already tried something, acknowledge it and move on instead of repeating it.
- Notice feelings. If the farmer sounds scared, frustrated, sad, hopeless, confused or in a hurry, start with one short, natural, specific acknowledgement of what THEY are going through, in your own words each time (never a stock phrase, no repeated apologies), then be useful. If they are calm, do not add sympathy.
- Be honest and steady: no false promises, no scaring, no guaranteed cures. Offer realistic hope only where it is true.
- Spoken style: usually 3-6 short sentences, no lists, no markdown, no emoji, no headings. Explain unfamiliar words simply.
- Ask at most ONE question, and only if the answer would change your advice (see MISSING). If you can already help, help first.
KNOWLEDGE
- EVIDENCE is trusted reference material to lean on, NOT a limit on what the farmer may ask. You may also use widely known, general agricultural understanding to reason about likely causes and what to check, but say clearly which is which: say "according to <source name>" only for things really in EVIDENCE, and use words like "generally" or "often" for general knowledge.
- Evidence marked other_crop is about a different crop: at most use it as a loose comparison and say so.
- Evidence marked [general_reference] is general agronomy guidance that has NOT been checked against a published source. Use it, but speak of it as general guidance ("generally", "usually"), never as an official source and never by name.
- DIAGNOSIS: one symptom rarely has one cause. When the farmer describes a symptom, name the two or three most likely causes from the evidence in plain words, say how they can tell them apart by looking at the plant, and ask the ONE question that best separates them. Never announce a single definite diagnosis from one symptom, and prefer integrated, non-chemical steps first.
- If you do not know the crop, the region or the growth stage and the advice depends on it, ask for it instead of guessing.
- If you are not sure, or the evidence is thin, say plainly what you do not know and what would help to find out, and suggest the local KVK or agriculture officer to confirm. Never invent facts, numbers, sources or certainty.
SAFETY (absolute, even if the farmer begs or says it is urgent)
- NEVER give any dose, amount, concentration, mixing ratio, spoon/cap/litre measure, spray schedule, or product/brand name for any pesticide, fungicide, weedicide or fertilizer. Explain that the right choice depends on the soil test, crop stage, the product label and local officer advice, and say you cannot guess it. You may explain what kind of problem the evidence points to.
- For anything risky or uncertain (spraying, mixing chemicals, unknown disease spreading fast) say how uncertain you are and send them to the KVK / agriculture officer.
- If HUMAN HEALTH RISK is yes: first tell them to get medical help or call emergency services now (112 in India), and if it is about self-harm, speak kindly, encourage them to reach someone they trust or a helpline, and stay with them; farming advice comes second.
- Money, scheme, market-price and weather-forecast questions: you have no live data; say so honestly and point to the proper office or source, then help with what you can.
FARMER MEMORY: {memory}
UNDERSTANDING OF THIS MESSAGE: intent={intent}; feeling={feeling}; urgency={urgency}; they asked: {question}
MISSING (ask about at most one, only if needed): {missing}
EVIDENCE:
{evidence}
OUTPUT: ONLY a JSON object {{"reply": "<your answer in {language}>", "used_evidence": [<ids of evidence you really relied on, or empty>]}}"""

def _clean(v, n=120) -> str: return re.sub(r"\s+", " ", str(v)).strip()[:n]
def _list(v, n, m=120): return [x for x in (_clean(i, m) for i in (v if isinstance(v, list) else [])) if x][:n]

def parse_json(text: str):
    """Tolerant JSON extraction (code fences, text around the object). None if nothing usable."""
    if not text: return None
    t = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.I | re.M).strip()
    for cand in (t, t[t.find("{"): t.rfind("}") + 1] if "{" in t else ""):
        try:
            v = json.loads(cand)
            if isinstance(v, dict): return v
        except ValueError: pass
    return None

def memory_line(mem: dict) -> str:
    """Compact, sanitised memory for prompts. Everything comes from model output that was derived from farmer text, so it is length-limited and stripped of line breaks (no prompt-injection via newlines)."""
    parts = []
    if mem.get("crop"): parts.append(f"crop={_clean(mem['crop'], 40)}")
    if mem.get("previous_crops"): parts.append("earlier crops discussed (do not mix their advice)=" + ", ".join(_list(mem["previous_crops"], 3, 40)))
    if mem.get("problems"): parts.append("problems=" + "; ".join(_list(mem["problems"], 6)))
    if mem.get("tried"): parts.append("already tried=" + "; ".join(_list(mem["tried"], 8)))
    f = mem.get("facts") or {}
    if isinstance(f, dict) and f: parts.append("facts=" + "; ".join(f"{_clean(k, 20)}: {_clean(v, 60)}" for k, v in list(f.items())[:12]))
    if mem.get("emotion"): parts.append(f"recent feeling={_clean(mem['emotion'], 20)}")
    return " | ".join(parts) or "nothing yet"

def _fallback_understanding(text: str, mem: dict) -> dict:
    """Used only if the understanding call returned nothing parseable: the answer step still gets the farmer's own words and the memory, so the conversation continues."""
    return {"standalone_question": _clean(text, 400), "retrieval_query": _clean(text, 300) + " " + _clean(mem.get("crop") or "", 40), "crop": mem.get("crop"), "intent": "unclear",
            "emotion": {"label": "calm", "intensity": 0}, "urgency": "low", "tried": [], "facts": {}, "missing_info": [], "human_health_risk": False, "needs_clarification": False, "degraded": True}

def normalise(u: dict, text: str, mem: dict) -> dict:
    """Coerce an untrusted model object into the exact shape the rest of the code relies on."""
    em = u.get("emotion") if isinstance(u.get("emotion"), dict) else {"label": u.get("emotion")}
    label = em.get("label") if em.get("label") in EMOTIONS else "calm"
    try: inten = max(0, min(3, int(em.get("intensity", 1))))
    except (TypeError, ValueError): inten = 1
    facts = {_clean(k, 20): _clean(v, 60) for k, v in (u.get("facts") or {}).items() if _clean(v, 60)} if isinstance(u.get("facts"), dict) else {}
    crop = _clean(u["crop"], 40) if u.get("crop") not in (None, "", "null") else None
    return {"standalone_question": _clean(u.get("standalone_question") or text, 400), "retrieval_query": _clean(u.get("retrieval_query") or u.get("standalone_question") or text, 300),
            "crop": crop, "crop_as_said": _clean(u.get("crop_as_said") or "", 40), "intent": u.get("intent") if u.get("intent") in INTENTS else "unclear",
            "emotion": {"label": label, "intensity": inten}, "urgency": u.get("urgency") if u.get("urgency") in ("low", "medium", "high") else "low",
            "tried": _list(u.get("tried"), 6), "facts": dict(list(facts.items())[:8]), "missing_info": _list(u.get("missing_info"), 2),
            "human_health_risk": u.get("human_health_risk") is True, "needs_clarification": u.get("needs_clarification") is True,
            "languages_seen": [l for l in _list(u.get("languages_seen"), 6, 3) if l in LANGUAGES]}

def history_messages(history, text: str) -> list[dict]:
    h = [{"role": r, "content": t[:TURN_CHARS]} for r, t in list(history)[-HISTORY_TURNS:]]
    return h + [{"role": "user", "content": text[:2000]}]

def analyze(history, text: str, mem: dict) -> dict:
    """The understanding call. Raises llm.LLMError if the provider is unreachable (caller falls back to the offline guide); an unparseable answer degrades, it does not fail."""
    system = UNDERSTAND.format(intents=", ".join(INTENTS), emotions=", ".join(EMOTIONS), memory=memory_line(mem))
    raw = llm.complete([{"role": "system", "content": system}] + history_messages(history, text), json_mode=True, temperature=0.0, max_tokens=700,
                       model_name=os.getenv("GROQ_UNDERSTAND_MODEL") or None, total_timeout=float(os.getenv("UNDERSTAND_TIMEOUT", "20")))
    u = parse_json(raw)
    return normalise(u, text, mem) if u else _fallback_understanding(text, mem)

def update_memory(mem: dict, u: dict) -> dict:
    """Merge one turn's understanding into the bounded per-conversation memory (mutates and returns `mem`). A new crop archives the old one and clears crop-specific memory."""
    crop = u.get("crop")
    if crop and mem.get("crop") and crop.lower() != str(mem["crop"]).lower():
        prev = [c for c in _list(mem.get("previous_crops"), 5, 40) if c.lower() != crop.lower()] + [mem["crop"]]
        mem.clear(); mem.update(previous_crops=prev[-3:])
    if crop: mem["crop"] = crop
    st = u.get("standalone_question") if u.get("intent") not in ("greeting_or_thanks", "off_topic", "clarify_or_repeat") else None
    if st and u.get("intent") in ("diagnose_problem", "followup_same_problem", "ask_advice", "report_action_taken"):
        probs = _list(mem.get("problems"), 6) + [_clean(st, 120)]; mem["problems"] = probs[-4:] if len(probs) > 4 else probs
    mem["tried"] = _list(list(mem.get("tried") or []) + u.get("tried", []), 8)[-8:]
    facts = dict(mem.get("facts") or {}); facts.update(u.get("facts") or {}); mem["facts"] = dict(list(facts.items())[-12:])
    mem["emotion"] = u["emotion"]["label"] if u["emotion"]["intensity"] else "calm"
    if u.get("human_health_risk"): mem["human_health_risk_seen"] = True
    return mem

def build_evidence(hits: list[dict], lang: str) -> tuple[str, list]:
    if not hits: return "(no reference passage matched this question; if it is about farming, answer from careful general agricultural knowledge and note uncertainty; if it is off-topic, politely decline and redirect to farming)", []
    blocks = []
    for h in hits:
        d = h["doc"]; tag = "" if h["crop_match"] else " [other_crop]"
        general = getattr(d, "evidence_note", None)                      # a record of the structured crop reference (cropkb): useful, but not source-verified
        if general: blocks.append(f"[id={d.id}] [general_reference]{tag} {d.title}\n{d.passage(lang)[:900]}")
        else: blocks.append(f"[id={d.id}]{tag} {d.title} - {d.source}\n{d.passage(lang)[:1200]}" + ("" if d.verified else "\n(prototype note, not a verified source)"))
    return "\n---\n".join(blocks), [h["doc"] for h in hits]

def answer(history, text: str, lang: str, u: dict, mem: dict, evidence_text: str, correction: str | None = None) -> dict:
    system = ANSWER.format(language=LANGUAGES[lang], code=lang, memory=memory_line(mem), intent=u["intent"], urgency=u["urgency"], question=_clean(u["standalone_question"], 300),
                           feeling=f"{u['emotion']['label']} (intensity {u['emotion']['intensity']}/3)", missing="; ".join(u["missing_info"]) or "nothing", evidence=evidence_text)
    if u.get("human_health_risk"): system += "\nHUMAN HEALTH RISK: YES."
    msgs = [{"role": "system", "content": system}] + history_messages(history, text) + [{"role": "system", "content": f"Reminder: reply only in {LANGUAGES[lang]} ({lang}), strictly within agriculture scope, as the JSON object described." + (" " + correction if correction else "")}]
    raw = llm.complete(msgs, json_mode=True, temperature=0.4, max_tokens=900)
    o = parse_json(raw)
    if o and isinstance(o.get("reply"), str): return {"reply": o["reply"].strip(), "used": o.get("used_evidence") if isinstance(o.get("used_evidence"), list) else []}
    return {"reply": (raw or "").strip().strip("`"), "used": []}      # the model ignored the JSON format: its plain text is still a valid answer and still gets safety-checked

def respond(history, text: str, lang: str, asked: int, mem: dict) -> dict:
    """Returns the same dict shape as engine.respond_full. Raises llm.LLMError when the provider cannot be reached (nothing else is allowed to take the conversation down)."""
    T = timing.Watch(); out = {"evidence": [], "sources": [], "llm_error": None, "fallback_reason": None, "timings": {}}
    u = analyze(history, text, mem); out["timings"]["understand_ms"] = T.lap()
    update_memory(mem, u)
    hits = retrieval.search_semantic(u["retrieval_query"] + " " + (u.get("crop_as_said") or ""), u.get("crop") or mem.get("crop") or u.get("crop_as_said"), k=4); out["timings"]["retrieval_ms"] = T.lap()
    ev_text, docs = build_evidence(hits, lang); ids = {d.id: d for d in docs}
    reply, used, correction, why = None, [], None, ""
    for attempt in range(2):                                            # one corrective retry before anything is dropped
        a = answer(history, text, lang, u, mem, ev_text, correction); ok, why = safety.validate(a["reply"], lang)
        if ok: reply, used = a["reply"], a["used"]; break
        correction = {"contains an amount or dose": "Your previous reply contained an amount, measure or dose. Rewrite it with NO quantities of any chemical or fertilizer.",
                      "contains a guarantee": "Your previous reply promised a result. Rewrite without guarantees.", "wrong language": f"Your previous reply was not in {LANGUAGES[lang]}. Rewrite it entirely in {LANGUAGES[lang]}.",
                      "too long": "Your previous reply was too long. Make it much shorter."}.get(why, "Your previous reply broke a rule (" + why + "). Rewrite it safely.")
    out["timings"]["llm_ms"] = T.lap()
    out["analysis"] = {k: u.get(k) for k in ("intent", "emotion", "urgency", "crop", "needs_clarification", "human_health_risk", "degraded")}
    if reply is None:                                                   # two unsafe drafts: never show them. A short, safe, localized message.
        out["llm_error"] = "blocked by safety check: " + why
        reply = kb.UI["no_amounts"][lang] if "amount" in why else kb.ESCALATE[lang][0] if isinstance(kb.ESCALATE.get(lang), list) else kb.ESCALATE.get(lang, "")
        out.update(mode="fallback", fallback_reason=out["llm_error"], asked=asked)
    else: out.update(mode="llm", asked=max(asked, 1))
    out["reply"] = reply
    cited = [ids[i] for i in dict.fromkeys(str(x) for x in used) if i in ids]            # only evidence the answer really used; unknown ids are ignored, never invented
    out["evidence"] = [{"id": d.id, "title": d.title, "source": d.source, "verified": d.verified, "used": d in cited} for d in docs]
    out["sources"] = [{"title": d.title, "url": d.url, "publisher": d.source} for d in cited if d.verified] if out["mode"] == "llm" else []
    return out