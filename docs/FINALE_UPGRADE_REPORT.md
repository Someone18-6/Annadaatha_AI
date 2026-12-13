# Annadaatha AI: finale engineering and agricultural-intelligence upgrade

> Superseded in part by `docs/VALIDATION_AND_HANDOVER.md` (source audit results, spoken closing, coverage report, validation status).

**It is your voice, your farm, your future.** Product identity, architecture, the six greetings and the IndicF5 integration are unchanged.

Date: 2026-12-10. Work was done in a sandbox with **2 CPU cores, no GPU, no network for package installs, no faster-whisper, no torch, no IndicF5 weights, no FastAPI, no npm registry and no LLM key**.
That decides what could be measured. Every number below is labelled:

| Label | Meaning |
|---|---|
| **MEASURED** | Real code, run here, repeatable with the command given |
| **MEASURED (stand-in engine)** | Our code path is real; the speech engine behind it is a timed stand-in |
| **NOT MEASURED** | Needs your hardware, models or key. A script is provided; no number is claimed |

---

## 1. Audit: what was there, and the real bottlenecks

Capabilities kept as they were: forced-language Whisper with script validation and a review step for uncertain transcripts; the LLM-first pipeline (understand, remember, retrieve, answer, safety-check); the dose/amount/link/language validator; per-browser conversation ownership; chunked speech with a clip cache; the IndicF5 Windows-host service with Mithi and browser-voice fallbacks; 17 source-backed documents.

| # | Finding | Evidence | Action |
|---|---|---|---|
| 1 | **Knowledge covered 4 crops** (22 documents). Any other crop got "no verified information". | `docs/AUDIT_REPORT.md`, code | Structured crop reference: 53 crops, 1,225 records (section 3) |
| 2 | **Crop names collided**: retrieval took the first keyword hit, so `மக்காச்சோளம்` (maize) and `சோளம்` (sorghum), `मूंग`/`मूंगफली`, `ಕಡಲೆ`/`ಕಡಲೆಕಾಯಿ`, pepper/chilli could not be told apart as crops were added | reproduced | Longest-alias matcher with masking; collision test over every alias |
| 3 | **An unknown crop was treated as the farmer's crop**: with a crop name no table knew, other crops' documents were passed to the model as a crop match | reproduced (`dragon fruit` got paddy passages unflagged) | Unknown crop: every passage is flagged `other_crop`, capped at one |
| 4 | **IndicF5 `/health` was requested 3 times for every spoken chunk** (availability, cache key, engine choice), each a blocking HTTP call with a 2.5 s timeout. A slow answer while the service was busy was read as "IndicF5 down" and caused a needless fallback | measured, section 5 | One cached answer per 10 s; a failed probe during our own synthesis keeps the last good state |
| 5 | **IndicF5 service re-ran reference-audio preprocessing on every request**, had no warm-up, and gave no timing | code | Reference cached per language, background warm-up, timing headers and log line |
| 6 | **Whisper could decode a hard clip up to six times** (default temperature ladder 0 to 1.0) and predicted timestamps nobody used | code + faster-whisper behaviour | Ladder `0, 0.4`; timestamps off; both switchable |
| 7 | **Quiet recordings were cut by the voice-activity filter** before Whisper saw them (the filter is level-dependent, Whisper's features are not) | code | Capped gain normalisation and DC removal before VAD |
| 8 | **The greeting waited for the TTS status call and a live synthesis** | `Home.tsx`, `core.ts` | Pre-generated clip is played first; live path is the fallback |
| 9 | **The signature closing did not exist in the code** (no "Sukhi Bhava" string anywhere) | grep | Implemented in six languages, backend and UI (section 6) |
| 10 | The safety validator blocked every percentage, so "80% of pods are brown" sent the answer to the fallback | listed as known issue in the old audit | A percentage is a dose only when it is the strength of something applied |
| 11 | **The uploaded zip contained a real `.env`** with a Hugging Face token and the IndicF5 service token | file inspection (values not printed) | `.env` is excluded from the delivered archive. **Rotate both tokens.** |
| 12 | `GROQ_API_KEY` is empty in that `.env` | file inspection | Without a key every answer is the offline guide; the AI path could not be exercised here |

---

## 2. Architecture changes

```
farmer speech -> /api/transcribe -> [new: level normalisation] -> Whisper (forced language, [new: short retry ladder, no timestamps])
                                     -> script check -> confidence check -> review box if uncertain            (unchanged)
text -> /api/chat -> [new: closing.step: yes / no / unsure, no LLM call]
                  -> understand (LLM) -> memory -> retrieval -> answer (LLM) -> safety validator               (unchanged flow)
                                                   |
                         source documents (28, cited)  +  [new: crop reference for the SAME crop, labelled general]
reply -> speech chunks -> /api/tts -> clip cache -> IndicF5 service ([new: 1 health call, cached refs, warm-up]) -> Mithi -> browser voice
start screen -> [new: /audio/welcome-<lang>.wav played at once] -> fallback: the path above
```

New modules: `backend/app/cropkb.py` (registry, loader, crop identification, concept lexicon, BM25 over an inverted index), `backend/app/closing.py`.
Nothing was replaced. The crop reference is added to retrieval; `CROPKB_K=0` switches it off.

How the knowledge base scales: a crop is a text block, a record is a line (`backend/knowledge/crops/FORMAT.md`). Records are indexed by crop and by word, and a query is scored only against the identified crop's records, so cost does not grow with the number of crops. Nothing is put into the prompt except the 4 to 8 records retrieved for the question.

---

## 3. Agricultural knowledge

### Crops (53, all seven requested categories)

| Category | Crops |
|---|---|
| Cereals and millets (8) | rice, wheat, maize, sorghum, pearl millet, finger millet, barley, small millets (foxtail, little, kodo, barnyard, proso) |
| Pulses (7) | chickpea, pigeon pea, lentil, mung bean, urad, peas, cowpea |
| Oilseeds (6) | groundnut, mustard/rapeseed, soybean, sunflower, sesame, safflower |
| Cash and fibre (4) | cotton, sugarcane, jute, tea |
| Plantation and spice (9) | coconut, arecanut, coffee, rubber, pepper, cardamom, turmeric, ginger, chilli |
| Fruits (10) | mango, banana, citrus, guava, grapes, apple, papaya, pineapple, pomegranate, watermelon |
| Vegetables (9) | tomato, potato, onion, brinjal, cabbage, cauliflower, okra, gourds, leafy vegetables |

### Topics per crop
Every crop has all 16 core topics: where it is grown, climate, soil, season, seed and seed treatment, land preparation and planting, growth stages and duration, water, nutrients, weeds, integrated pest and disease management, weather risks, harvest and maturity, post-harvest and storage, common causes of low yield, sustainable practices. On top of that: 146 insect-pest records and 156 disease records (each with signs and non-chemical management), 25 nutrient-deficiency records, 25 disorder records and 25 crop-specific practices. Each crop also carries its scientific name, names in six languages plus Romanised spellings, and the institute to confirm with.

Crop-specific topics asked for: rice (nursery, transplanting, direct seeding, water), cotton (boll development, square/flower/boll shedding, sucking pests, bollworms including pink bollworm, IPM), sugarcane (planting methods, earthing up, ratoon management, maturity), groundnut (pegging and pod development, calcium, poor pod formation, harvest signs), mango (flowering, fruit setting, fruit drop, malformation, alternate bearing), tomato and chilli (nursery, flower drop, blossom end rot, cracking, leaf curl complex, pests, diseases). Topics that do not apply to a crop are left out.

### Sources and verification status: read this before using the content
There are two layers, and they are kept apart on purpose.

1. **Source documents, 28** (`backend/knowledge/*.json`), each with publisher, URL, date, region. The assistant may cite only these.
   * 17 existed (TNAU Agritech, ICAR Indian Farming, ICAR-IIWBR, HPAU).
   * **11 added** from pages found on 2026-12-10: TNAU Agritech (chilli thrips, chilli yellow mite, cotton spotted bollworm, cotton boll rot, groundnut gypsum, tomato thrips), National Horticulture Board (mango fruit drop), ICAR Indian Horticulture 2021 (mango disorders), ICAR Indian Farming April 2024 (gypsum in groundnut), ICAR-IIHR (tomato IPM with marigold), ICAR-NCIPM in Indian Horticulture 2023 (tomato IPM). These were written from the **search-result excerpt** of each page, not the full page; each file says so in `evidence_level`. Doses on those pages were deliberately not ingested.
2. **Structured crop reference, 1,225 records.** This is general agronomy guidance written for this project. **It is not copied from, or checked line by line against, a publication, and no agronomist has reviewed it.** Every record is `verified = false`; the model is told it is `[general_reference]` and must speak of it as "generally", never as a source; the offline answer opens with "not a confirmed diagnosis and has not been checked by an expert". The `authority` named on each crop is where to confirm, not where the text came from.

No pesticide or fertilizer dose, concentration, schedule or active-ingredient name is in any record (tests enforce it). Where a recommendation depends on a product or an amount, the record sends the farmer to the KVK or agriculture officer.

### Question understanding and diagnosis
* Crop: identified from the farmer's words in any of the six scripts or Romanised (longest name wins; Tamil and Hindi inflected forms such as `சோளத்தில்`, `गन्ने`, `आमों` match).
* Symptoms and topic: a multilingual concept lexicon (yellowing, curling, spots, drop, wilt, rot, holes, pods, water, fertilizer, sowing, harvest, storage, weeds, yield, weather and more) maps the farmer's words to the record types to rank first. With the LLM configured, the LLM also rewrites the message into an English query first, as before.
* One symptom returns several candidate causes (for "paddy leaves yellow": nitrogen, iron, zinc, potassium records). The answer prompt now requires naming the two or three likely causes, how to tell them apart in the field, and one separating question, and forbids a single definite diagnosis from one symptom.
* Unknown crop or missing crop: no crop-specific record is used; the assistant asks.

---

## 4. Speech recognition (priority 1)

Changes, all in `backend/app/speech.py`, each with an environment switch:

| Change | Default | Why | Risk to accuracy |
|---|---|---|---|
| Temperature ladder `0, 0.4` instead of six steps | on | Caps the worst-case passes on noisy clips; high-temperature retries mostly invent text | A clip that fails both passes stays low-confidence and goes to the review box, as before |
| `without_timestamps` | on | Fewer decoder steps; timestamps were never used | Low for clips under 30 s |
| Level normalisation (DC removal, capped gain to peak 0.7) before VAD | on | Quiet, far-from-phone speech was dropped as silence | None for normal-level audio (left untouched) |
| VAD parameters explicit (500 ms silence, 200 ms pad) | on | Stops clipped word starts and endings | Low |
| Crop names of the selected language as `hotwords` | **off** | May help rare farm vocabulary | Unmeasured, so off |
| Per-request timings: decode, preprocess, whisper, passes, audio seconds, real-time factor, gain | on | Requirement 1 | none |

Unchanged on purpose: manual language selection still overrides everything; the model stays `base` unless you set `WHISPER_MODEL`; beam stays 5; uncertain transcripts are never silently turned into a question. Model size, beam 1, threads and hotwords are exactly the things `scripts/bench_stt.py` compares, with WER and CER next to latency, so speed is not bought blindly.

**STT latency and accuracy, before and after: NOT MEASURED.** faster-whisper could not be installed here. Run on the deployment machine:

```
python scripts/bench_stt.py --models base,small --profiles baseline,tuned,greedy,hotwords --repeat 3
python scripts/bench_stt.py --noise 10        # same clips with noise at 10 dB SNR
```
`baseline` reproduces the old decoding exactly, so the output table is the before/after. Only 5 Telugu clips are in `audio_samples/`; the other five language folders are empty. Natural speech, crop names, mixed-language sentences, outdoor noise and different accents can only be tested when such recordings are added there.

---

## 5. Text to speech with IndicF5 (priority 2)

IndicF5 stays the primary engine. Its model card lists 11 languages: Assamese, Bengali, Gujarati, Hindi, Kannada, Malayalam, Marathi, Odia, Punjabi, Tamil, Telugu. **English is not among them**, so English continues to use the fallback voice, as the service already reports.

| Change | Where | Effect |
|---|---|---|
| One cached `/health` answer instead of three calls per chunk | `backend/app/tts.py` | **MEASURED (stand-in engine)** below |
| A slow health probe during our own synthesis is not treated as an outage | `tts.py` | Removes a spurious fallback path |
| Reference audio and text preprocessed once per language | `indicf5_service/server.py` | Removes per-request preprocessing. NOT MEASURED |
| Background warm-up synthesis per configured language at start | `server.py` | First farmer does not pay the cold first inference. NOT MEASURED |
| `torch.inference_mode`, optional `INDICF5_THREADS` | `server.py` | NOT MEASURED |
| `INDICF5_NFE_STEP` (unset by default, library default kept) | `server.py` | Synthesis time is roughly proportional to it. Lower it only after listening tests per language |
| Small in-service clip cache, timing headers `X-Infer-Ms`, `X-Queue-Ms`, log line with real-time factor | `server.py` | Measurement |
| Closing phrases pre-synthesised into the disk cache at start-up, yielding to real requests | `tts.py`, `main.py` | Signature closing is a cache hit |

The service's HTTP API, token check and model loading are untouched. **These service changes could not be executed here (no torch).** They are written to fail safe: optional arguments are passed only if the installed `infer_process` accepts them.

Backend overhead per spoken chunk, `python scripts/bench_tts_overhead.py` (30 to 40 chunks per row, stand-in synthesis fixed at 150 ms):

| `/health` response time | Before: median / p95 | After: median / p95 | Health calls per chunk | Saved per chunk |
|---|---|---|---|---|
| 5 ms | 172 / 173 ms | 153 / 161 ms | 3.0 to 0.03 | 19 ms |
| 20 ms | 218 / 222 ms | 153 / 153 ms | 3.0 to 0.03 | 65 ms |
| 40 ms | 279 / 283 ms | 153 / 155 ms | 3.0 to 0.03 | 126 ms |

**IndicF5 synthesis time, time-to-first-audio and audio quality per language: NOT MEASURED.** Run `python scripts/bench_tts.py --api http://localhost:8080 --repeat 5 --save out_wavs/` and listen to the saved clips for each language.

---

## 6. Greeting and closing (priorities 4 and 5)

**Greeting.** The six greeting texts are unchanged and still appear at once as static text. Audio: the player now tries `/audio/welcome-<lang>.wav` before anything else, with no LLM call and no TTS status call. A second `speak()` stops the first, so there is no duplicate playback. If the browser refuses autoplay, the existing localized "tap Listen to greeting" notice and button appear. If the clip is missing, the old live-synthesis path runs.
The clips are **not shipped**: I could not synthesise audio here. Generate them with your own voice setup: `python scripts/pregen_static_audio.py --api http://localhost:8080`, listen to each, rebuild the frontend.

**Closing.** When the farmer wraps up ("thanks", "that's all", and equivalents in six languages, or the LLM classifies the message as thanks), Annadaatha asks "Did I answer your question?" in the selected language with Yes / No buttons.
* Yes: a short confirmation, then the signature closing, spoken and shown large.
* No: "which part is still not clear?" and the conversation continues.
* Unsure: one clarifying yes/no question; a second unclear answer goes to the normal pipeline. A message with both yes and no words counts as no. A new farming question is never swallowed.

Signature closing, exactly as supplied: Annadaatha Sukhi Bhava · अन्नदाता सुखी भव · అన్నదాతా సుఖీ భవ · அன்னதாதா சுகீ பவ · ಅನ್ನದಾತಾ ಸುಖೀ ಭವ · അന്നദാതാ സുഖീ ഭവ.

---

## 7. Measurements

### Knowledge retrieval: MEASURED (this sandbox, 2 cores, Python 3.13) — `python scripts/bench_kb.py`

| Measure | Result |
|---|---|
| Crop reference load (53 crops, 1,225 records, index build) | 66 ms, once |
| Crop identification, 609 farmer-style sentences (every name of every crop in each language) | 609 / 609 correct (en 157, hi 98, te 99, ta 83, kn 88, ml 84); median 0.34 ms, p95 0.46 ms |
| Topic retrieval, 530 questions (10 topics for each of 53 crops) | hit@1 0.881, hit@3 1.000, 0 results from a wrong crop |
| by category, hit@1 | cereals 0.912, pulses 0.857, oilseeds 0.900, cash 0.875, plantation 0.889, fruits 0.870, vegetables 0.867 |
| Crop-reference search latency | median 0.42 ms, p95 0.83 ms |
| Full retrieval (source documents + crop reference) | median 4.3 ms, p95 8.0 ms |

These questions are templated, so this shows the index is consistent and fast, not that real farmer speech is understood. Previous state for comparison: 4 crops; retrieval about 2.2 ms median over 22 documents (`docs/PERFORMANCE_AUDIT.md`).

### Chat turn without the LLM: MEASURED
* 30 questions, 6 languages, 7 categories (`scripts/bench_chat.py` question set, run in-process): **30 / 30** identify the right crop and return a relevant, dose-free answer; median 1.9 ms, p95 3.6 ms.
* Existing offline script (`scripts/measure_offline.py`): full offline chat turn with database, median 5.6 ms, p95 8.1 ms (the earlier report gave 7.1 / 8.0 on a different machine, so the two are not comparable); 8 concurrent farmers x 25 turns, 1.43 s, 0 errors.

### Not measured here (script provided, nothing claimed)
| Quantity | How to measure on the deployment hardware |
|---|---|
| STT preprocessing, transcription, total, WER/CER, per language | `scripts/bench_stt.py` |
| Language-detection latency (the UI always forces the language, so detection is diagnostic) | set `WHISPER_DIAG_DETECT=true`; each transcribe result and log line then carries `detect_ms` |
| LLM first-token and total | `scripts/bench_chat.py`, and `docker compose logs backend \| python scripts/latency_report.py` |
| TTS time-to-first-audio, real-time factor, per language | `scripts/bench_tts.py` |
| Total voice-to-voice latency | browser metrics already posted to `/api/metrics`; `scripts/latency_report.py` |
| Memory and CPU | `docker stats` during the three benchmarks |
| Failure and fallback rates | `failed`, `rejected`, `sent_for_review`, `fallback/guide` columns of the three benchmarks |

---

## 8. Tests

| Suite | Result here |
|---|---|
| `backend/test_cropkb.py` (new, 89 tests): coverage of all 53 crops and topics, no doses or active ingredients, alias collisions, six-language farmer questions, closing in six languages, preprocessing, decode options, health caching, pre-warm | **89 passed** |
| `backend/test_convo.py` | **52 passed** (was 51; 4 tests rewritten because their premise, "banana and maize are unknown crops", is no longer true; they now use a crop that is really unknown) |
| `backend/test_phase1_logic.py`, `backend/test_audit_fixes.py` | **82 + 55 passed**, unchanged |
| Total backend, runnable here | **278 passed, 0 failed** |
| End-to-end through the real `/api/chat` function (question, wrap-up, no, yes, signature, continue) in six languages, FastAPI replaced by a stand-in | **31 / 31 checks passed** (one-off script, not shipped as a test) |
| `backend/test_app.py`, `backend/test_phase2.py` (HTTP layer) | **NOT RUN**: FastAPI is not installed here. Two count assertions were updated from 17 to 28 source documents |
| Frontend `npm test` (vitest) | **NOT RUN**: no npm registry. 5 tests added (static clip, signature text). `tsc` reports no errors beyond the missing React and Vite type packages |
| Real-audio tests (`backend/tests_real`) | **NOT RUN**: no Whisper |

Bugs found by the new tests and fixed during the work: the concept word "heat" matched inside "wheat"; a Malayalam word fragment for irrigation matched inside the word for "thank you" and blocked the closing; "spray 0.5% neem oil" passed the dose check; "red gram crop" resolved to chickpea.

---

## 9. Files changed

**New**
`backend/app/cropkb.py`, `backend/app/closing.py`, `backend/test_cropkb.py`,
`backend/knowledge/crops/01_cereals … 07_vegetables.crops.txt` and `FORMAT.md`, 11 `backend/knowledge/*.json` source documents,
`scripts/bench_kb.py`, `scripts/bench_stt.py`, `scripts/bench_tts.py`, `scripts/bench_tts_overhead.py`, `scripts/bench_chat.py`, `scripts/pregen_static_audio.py`,
`frontend/public/audio/README.md`, this report.

**Modified**
`backend/app/retrieval.py` (crop reference merged into search, unknown-crop flagging), `engine.py` (offline answers from the crop reference), `convo.py` (evidence labelling, diagnosis rules), `kb.py` (one localized header), `safety.py` (percentage rule), `speech.py` (preprocessing, decode options, timings), `tts.py` (health cache, pre-warm), `main.py` (closing, start-up warm-up),
`indicf5_service/server.py`, `docker-compose.yml`, `.env.example`, `backend/knowledge/README.md`, `backend/test_convo.py`, `backend/test_app.py`,
`frontend/src/speech/core.ts`, `hooks/useSpeaker.ts`, `pages/Home.tsx`, `api.ts`, `types.ts`, `messages.ts`, `speech/core.test.ts`, `messages.test.ts`.

---

## 10. Known limitations and unfinished work

1. **The crop reference is not source-verified and not expert-reviewed.** It is labelled as general guidance everywhere, but it should be reviewed by an agronomist, crop by crop, before field use. Region-specific advice (varieties, dates by district) is mostly absent by design.
2. **Local-language crop names and word lists are AI-written** and need native-speaker review. One name is knowingly missing (safflower in Malayalam). Turmeric in Telugu and Tamil is only recognised with a second word, because the bare word also means "yellow".
3. **Offline answers in Hindi, Telugu, Tamil, Kannada and Malayalam show the crop-reference text in English** under a localized note. Fully native answers come from the LLM path, which needs `GROQ_API_KEY`; that path was not exercised here.
4. **No STT or TTS speed or accuracy claim is made.** The speech changes are reasoned from the code and library behaviour and must be confirmed with the benchmarks. If `tuned` is not at least as accurate as `baseline` on your clips, set `WHISPER_TEMPERATURES=0,0.2,0.4,0.6,0.8,1.0` and `WHISPER_WITHOUT_TIMESTAMPS=false` to return to the old decoding.
5. **Recordings exist for Telugu only (5 clips).** Accents, noise, mixed-language speech and the other five languages are untested until clips are added.
6. **Greeting and closing clips are not generated.** Until `pregen_static_audio.py` is run, the greeting uses live synthesis as before.
7. **IndicF5 service edits are untested against the real model.** Start it once and check the log for the warm-up lines before a demo.
8. **The 11 new source documents were written from page excerpts**; re-read the pages.
9. The percentage rule is more permissive than before for shares of a field or crop; percentages of sprays, solutions and products are still blocked.
10. Streaming synthesis inside IndicF5 is not implemented; time-to-first-audio still relies on sentence chunking and caching.
11. HTTP-level and frontend tests must be run on a machine with the dependencies installed before release.
12. Secrets: rotate the Hugging Face token and the IndicF5 service token that were in the uploaded archive.
