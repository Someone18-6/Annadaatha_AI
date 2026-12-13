# Annadaatha conversational intelligence (LLM-first pipeline)

## Where the old system was brittle (found by reading the code)
| Place | Problem |
|---|---|
| `engine.respond_full` | Retrieval was gated by crop/symptom keyword lists; no match meant the LLM was never called and a canned "which crop?" was returned. |
| `kb.OOS / REPEAT / CONFUSED / WHY / HOWMUCH / FERT` | Intent decided by word lists, so slang, Romanised text and misspellings fell through. |
| Answer prompt | "Use ONLY the EVIDENCE": crops/problems outside the 22-doc KB could not be answered. |
| `update_context` | Memory was keyword-derived (crop and symptom tags only); no "already tried", duration or emotion; a crop switch wiped everything. |
| Whole pipeline | No emotion or urgency handling; sympathy could only come from fixed strings. |

## New flow (`backend/app/convo.py`, default when a Groq key is set)
1. **Understand** (LLM, JSON): standalone question (resolves "that crop", "same problem"), English retrieval query, crop (any crop), intent, emotion + intensity, urgency, what was already tried, facts, missing info, human-health-risk flag. Works on any of the six languages, Romanised text and code-mixing because the model reads it, not a word list.
2. **Remember**: bounded, sanitised memory persisted per conversation (crop, problems, tried, facts, emotion). A crop switch archives the old crop and drops its attempts.
3. **Retrieve** (`retrieval.search_semantic`): scores every document from the clean English query (word + character-trigram TF-IDF, crop boost). Supporting evidence only; no match is allowed and the model is told so and must say it is using general knowledge. This is lexical, not neural embeddings.
4. **Answer** (LLM): a principles prompt (be warm in your own words, ask one natural follow-up when something is missing, admit uncertainty, refer to KVK for risk) with no scripted sentences. Reply language is pinned to the selected language.
5. **Safety check** (deterministic, `safety.py`): no doses or measures (digits, number words, spoons/caps/glasses, six languages), no guarantees, no links, correct language. Unsafe draft means one corrective retry, then a safe localized message. Citations list only evidence the answer actually used.

If the provider is unreachable the old keyword guide answers and the reply is labelled `mode: "fallback"` with a reason. `CONVO_PIPELINE=legacy` restores the previous behaviour.

## Evidence (honest)
* REAL code tests: retrieval, safety validator (all six languages), memory bounds and isolation, JSON parsing, DB.
* MOCK: `backend/test_convo.py` scripts the LLM. It proves what the model *receives* (no keyword gate, memory, emotion, evidence) and what happens with its output (retry, fallback, citations). It does **not** prove the model understands Telugu slang or sounds empathetic.
* NOT RUN: real conversations. The build sandbox cannot reach Groq. Run `GROQ_API_KEY=... python scripts/convo_eval.py` (7 unseen messy multi-turn conversations, all six languages) and rate the output in `eval/convo_results.json`.
* Test status: 188 passed (`test_phase1_logic.py`, `test_audit_fixes.py`, `test_convo.py`).

## Remaining limits
* Quality depends on the chosen model; smaller models may produce weaker Telugu/Tamil/Kannada/Malayalam.
* Two LLM calls per turn add latency (unmeasured here); `GROQ_UNDERSTAND_MODEL` can use a faster model for step 1.
* Retrieval is lexical over an English query; the KB is small (22 docs), so most answers will be general knowledge flagged as such.
* The dose validator is pattern-based and can miss unusual phrasings; it can also over-block.
* Voice transcription errors (esp. Telugu/Tamil) still reach the model; the model can ask for clarification but real-audio accuracy remains unverified.
