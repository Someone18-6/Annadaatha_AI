"""Answer engine: retrieval -> LLM reasoning (Groq) -> safety validation -> language-matched reply.
If the LLM is unavailable, a rule-driven FALLBACK replies (always labelled as fallback by the API and UI).
Both paths give useful guidance in the first reply and ask at most one follow-up question."""
import os, time
from . import convo, cropkb, kb, llm, retrieval, safety, timing
from .retrieval import find_key, has, match

def _last_assistant(history): return next((t for r, t in reversed(history) if r == "assistant"), None)

def respond(user_texts: list[str], lang: str, asked: int, history=()) -> tuple[str, int]:
    """asked: 0 = no guidance given yet for the current crop, >=1 = guidance already given."""
    latest = user_texts[-1]; prev_crop = retrieval.crop_of(" ".join(user_texts[:-1])); new_crop = retrieval.crop_of(latest)
    if new_crop and new_crop != prev_crop: user_texts, asked = [latest], 0   # farmer moved to a different crop
    allt = " ".join(user_texts); pick = kb.pick
    if asked >= 1 and has(latest, kb.REPEAT) and _last_assistant(history): return _last_assistant(history), asked
    if has(latest, kb.OOS) and not find_key(latest, kb.SYMPTOMS): return pick(kb.UI["out_of_scope"], lang)[0], asked
    crop, symptom = new_crop or retrieval.crop_of(allt), find_key(allt, kb.SYMPTOMS)
    if not crop:
        ask = any(r == "assistant" and t in set(kb.UI["ask_crop"].values()) for r, t in history)   # never loop on "which crop?"
        return pick(kb.UI["crop_unrecognised" if ask else "ask_crop"], lang)[0], asked
    word = match(allt, kb.CROPS.get(crop, [])) or _crop_word(allt, crop, lang)
    docs = [d for _, d in retrieval.search(allt, lang, k=50)]
    general = _general_hits(latest if cropkb.concepts(latest) else allt, crop)      # structured crop reference (53 crops): used when no source-backed document covers the question
    if not symptom and not docs and not general: return pick(kb.UI["ask_symptom"], lang)[0].replace("{crop}", word), asked
    builtin = next((d for d in docs if d.key in kb.CASES), None); verified = [d for d in docs if d.verified]
    esc = pick(kb.ESCALATE, lang)[0]
    confused, why, first = has(latest, kb.CONFUSED), has(latest, kb.WHY), has(latest, kb.FIRST)
    howmuch, fert = has(latest, kb.HOWMUCH), has(latest, kb.FERT)
    if builtin:
        case = kb.CASES[builtin.key]; g = lambda s: pick(case[s], lang)[0]
        ok = all(lang in case[s] for s in kb.SECTIONS) and lang in case["questions"]
        if asked == 0:
            qs = pick(case["questions"], lang)[0]; q = qs[min(kb.KEYQ.get(builtin.key, 0), len(qs) - 1)]
            return _note("\n\n".join([g("causes"), g("steps"), esc, q]), ok, lang), 1
        body = [g("steps"), esc] if confused else [pick(kb.UI["no_amounts"], lang)[0]] if howmuch else [g("causes"), pick(kb.UI["no_amounts"], lang)[0]] if fert else [g("causes"), g("observe")] if why else [g("steps")] if first else [g("observe"), esc]
        return _note("\n\n".join(body), ok, lang), asked
    if verified:
        top = verified[:1] if (general and asked == 0) else verified[:2]; main = _note("\n\n".join(d.passage(lang) for d in top), all(lang in d.texts for d in top), lang)
        if general and asked == 0:                                         # the best-matching general record often names the everyday causes the cited pages do not cover
            main += "\n\n" + pick(kb.UI["general_note"], lang)[0].replace("{crop}", word) + "\n\n" + _note(general[0].passage("en"), lang == "en", lang)
    elif general:
        main = pick(kb.UI["general_note"], lang)[0].replace("{crop}", word) + "\n\n" + _note("\n\n".join(g.passage("en") for g in general), lang == "en", lang)
    else:
        main = pick(kb.UI["no_verified"], lang)[0].replace("{crop}", word)
    if asked >= 1 and howmuch: return pick(kb.UI["no_amounts"], lang)[0], asked
    guided = bool(verified or general)
    if asked == 0:
        return "\n\n".join([main] + ([esc] if guided else []) + [kb.UI["generic_q"][lang][0]]), 1
    return "\n\n".join([main] + ([esc] if guided else [])), asked

def _crop_word(text: str, crop: str, lang: str) -> str:
    """The farmer's own word for the crop, else the crop's name in the reply language, else the key."""
    try: return cropkb.matched_word(text, crop) or cropkb.crops()[crop].name_in(lang)
    except Exception: return crop

def _general_hits(text: str, crop: str, k: int = 3) -> list:
    """Top records of the structured crop reference for this crop and question (only records that actually match something that was asked)."""
    try: return [h["doc"] for h in cropkb.search(text, crop, k=k) if h["score"] > 0]
    except Exception: return []

def update_context(ctx: dict, text: str) -> dict:
    """Per-conversation memory of what the farmer told us. A new crop resets crop-specific memory so advice is never mixed between crops."""
    ctx = dict(ctx or {}); crop = retrieval.crop_of(text)
    if crop and crop != ctx.get("crop"):
        prev = [c for c in (ctx.get("previous_crops") or []) if c != crop] + ([ctx["crop"]] if ctx.get("crop") else [])
        ctx = {"crop": crop, "symptoms": []}
        if prev: ctx["previous_crops"] = prev[-3:]
    syms = set(ctx.get("symptoms", [])) | {k for k, al in kb.SYMPTOMS.items() if has(text, al)}
    ctx["symptoms"] = sorted(syms)
    if has(text, kb.HOWMUCH) or has(text, kb.FERT): ctx["asked_about_fertilizer"] = True
    return ctx

def respond_full(history: list[tuple[str, str]], text: str, lang: str, asked: int, context: dict | None = None) -> dict:
    """With an LLM configured, meaning is understood by the LLM-first pipeline (convo.py): no keyword gate decides whether a question may be answered.
    `context` (the conversation memory) is updated IN PLACE. If the provider is unreachable, the keyword-based offline guide below answers and is labelled as a fallback.
    CONVO_PIPELINE=legacy restores the previous behaviour (LLM only after keyword retrieval)."""
    skip_llm = False; pipeline_error = None
    if llm.configured() and os.getenv("CONVO_PIPELINE", "llm") != "legacy":
        mem = context if context is not None else {}
        try: return convo.respond(history, text, lang, asked, mem)
        except llm.LLMError as e: pipeline_error = str(e)
        except Exception as e: pipeline_error = type(e).__name__
        skip_llm = True
    out = _legacy_respond_full(history, text, lang, asked, context, skip_llm)
    if pipeline_error: out.update(llm_error=pipeline_error, fallback_reason=pipeline_error, mode="fallback" if out["mode"] != "repeat" else "repeat")
    return out

def _legacy_respond_full(history, text, lang, asked, context, skip_llm=False) -> dict:
    T = timing.Watch(); user_texts = [t for r, t in history if r == "user"] + [text]; prev = _last_assistant(history)
    base = {"evidence": [], "sources": [], "llm_error": None, "fallback_reason": None}
    if asked >= 1 and prev and has(text, kb.REPEAT): return {**base, "reply": prev, "asked": asked, "mode": "repeat"}
    new_crop = retrieval.crop_of(text); switched = bool(new_crop and new_crop != retrieval.crop_of(" ".join(user_texts[:-1])))
    query = text if switched else " ".join(user_texts)
    found = [d for _, d in retrieval.search(query, lang, k=50)]
    hits = [d for d in found if d.verified][:3] + [d for d in found if not d.verified][:1]   # cited sources first, then prototype notes
    base["timings"] = {"retrieval_ms": T.lap()}
    base["evidence"] = [{"id": d.id, "title": d.title, "source": d.source, "verified": d.verified} for d in hits]
    base["sources"] = [{"title": d.title, "url": d.url, "publisher": d.source} for d in hits if d.verified]
    oos = has(text, kb.OOS) and not find_key(text, kb.SYMPTOMS)
    if llm.configured() and not skip_llm and hits and not oos:
        try:
            passages = [f"[{d.title}; {d.source}]\n{d.passage(lang)}" for d in hits]
            hist = [] if switched else [{"role": r, "content": t} for r, t in history]
            reply = llm.complete(llm.build_messages(hist + [{"role": "user", "content": text}], passages, lang, has(text, kb.CONFUSED), context))
            base["timings"].update({"llm_" + k: v for k, v in llm.last_timing().items() if k.endswith("_ms")})
            ok, why = safety.validate(reply, lang)
            if ok: return {**base, "reply": reply, "asked": max(asked, 1), "mode": "llm"}
            base["llm_error"] = "blocked by safety check: " + why
        except llm.LLMError as e: base["llm_error"] = str(e)
        except Exception as e: base["llm_error"] = type(e).__name__
    reply, new = respond(user_texts, lang, asked, history)
    reason = "no_api_key" if not llm.configured() else base["llm_error"] or "no_evidence"
    return {**base, "reply": reply, "asked": new, "mode": "guide" if reason == "no_evidence" else "fallback", "fallback_reason": reason}

def _note(text: str, localized: bool, lang: str) -> str:
    return text if localized else kb.UI["fallback_note"][lang] + text
