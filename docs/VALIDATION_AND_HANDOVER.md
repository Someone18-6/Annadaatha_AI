# Annadaatha AI: post-upgrade validation status and handover

Date: 2026-12-10. **The application is NOT confirmed finale-ready.** The real IndicF5 service, real Whisper, the browser, Docker Compose and the end-to-end voice flow have
not been run, because the deployment machine could not be reached from the session that did this work (the computer link reported "not connected"), and the sandbox
has no torch, faster-whisper, FastAPI, npm registry, Docker or audio output. Nothing below marked NOT DONE should be read as passing.

## Status against the seven requests

| # | Request | Status | What exists |
|---|---|---|---|
| 1 | Real STT benchmark, six languages, baseline vs optimized, CPU/RAM | **NOT DONE** (needs your machine and recordings) | `scripts/bench_stt.py` now also reports CPU cores used and RAM, and names the languages that have no recordings. Only Telugu has clips (5); en, hi, ta, kn, ml folders are empty |
| 2 | Real IndicF5 validation, listening, fallback | **NOT DONE** | `scripts/validate_deployment.py` checks model load, warm-up, per-language synthesis, latency and fallback; listening needs a person |
| 3 | Six greeting clips generated and verified in the browser | **NOT DONE** (no voice engine here) | `scripts/pregen_static_audio.py` writes them to `frontend/public/audio/`; the player code and its tests are in place |
| 4 | Spoken YES / NO for the closing | **DONE in code, tested on transcripts; NOT tested with real speech** | section below |
| 5 | Knowledge validation, source audit, coverage report | **DONE** | all 28 source documents audited against their full pages; `docs/CROP_COVERAGE.md` |
| 6 | Complete tests | **PARTLY**: backend logic tests run and pass; HTTP, frontend, Docker, real audio NOT RUN | runner provided |
| 7 | Handover | this document | |

## 4. Spoken closing
The Yes / No buttons remain. In addition, while "did I answer your question?" is open, the next recording is sent with `expect=yes_no`:
* a short transcript that is clearly NO is accepted at once (it only means "keep helping");
* a clear YES is accepted unless Whisper's own confidence is below `CLOSING_YES_MIN_CONF` (0.25); below that the normal review box appears, so a mumble never becomes "yes";
* anything longer than five words, or mentioning a crop or symptom, is treated as normal speech and can never close the conversation;
* an unclear word gets one clarifying question.
Spoken variants a recogniser writes were added (ఔను/అవునండి, हाँ जी, ஆமாங்க, ಹೌದ್ರಿ, അതേ, and the negative forms). Biasing Whisper with the yes/no words is available
(`CLOSING_STT_HINT=true`) but **off**, because a prompt can make a recogniser "hear" its prompt in noise; measure before enabling.
Not verified: whether Whisper `base` transcribes a one-word yes/no reliably in each language. Very short clips (under 0.3 s) are still rejected as too short. Record real yes/no clips per language to find out.

## 5. Knowledge audit
Every statement in all 28 source documents was compared with the full source page (11 new, 17 existing) through an automated page reader on 2026-12-10. This is a
machine reading of a stored copy of each page, not a human or agronomist review, and each file records that under `audit`.

| Document | Finding | Action |
|---|---|---|
| `tnau-cotton-whitefly` (existing) | "sooty mould" and "repeated pyrethroid sprays cause resurgence" are **not on the page** | both removed; "upward curling" also removed as unconfirmed |
| `tnau-rice-blast` (existing) | page does not say the neck breaks (breakage is described for nodal infection) | wording corrected |
| `tnau-brown-spot-nutrition` (existing) | page hedges: "seem to be the most important factors" | hedge restored |
| `tnau-chilli-yellow-mite`, `tnau-tomato-thrips` (new) | update dates I had recorded are not shown on the fetched pages | dates corrected / marked unclear |
| `tnau-tomato-thrips` (new) | page layout mixes thrips and spider mite; attribution of non-chemical measures to thrips is inferred | noted in the file |
| `tnau-groundnut-gypsum` (new) | page says "calciferous" soils | page's word restored |
| `tnau-paddy-nutrient-management` (existing) | supported, but only the first 100,000 of 122,876 characters were read | noted in the file |
| other 21 | all stored statements supported | publication dates added where found |

Verification status was not upgraded anywhere: the 53-crop reference stays "general reference, not source-verified".
Coverage (`docs/CROP_COVERAGE.md`): 7 of 53 crops have any source-backed document (rice, wheat, cotton, tomato, chilli, groundnut, mango), and only for a few pests,
diseases and deficiencies; 46 crops rest entirely on general text; 41 crops have no deficiency record.

## 6. Tests
| Suite | Result |
|---|---|
| Backend logic: `test_cropkb.py` (100), `test_convo.py` (52), `test_phase1_logic.py` (82), `test_audit_fixes.py` (55) | **289 passed, 0 failed** (sandbox) |
| Real `/api/chat` function, six languages, question, thanks, NO, YES, signature, continue (FastAPI replaced by a stand-in) | **31 / 31 checks passed** (sandbox) |
| `test_app.py`, `test_phase2.py` (FastAPI HTTP) | NOT RUN |
| Frontend Vitest, TypeScript build | NOT RUN |
| Docker Compose startup, end-to-end voice, real STT, real TTS | NOT RUN |

On test expectations: earlier I changed four tests in `test_convo.py` and two counts in `test_app.py`. Those were not regressions being papered over: the tests asserted
"banana and maize are unknown crops" and "there are 17 source documents", which the requested work made untrue. Each was kept with a crop that really is unknown, and
the count is now 28. If any HTTP or frontend test fails on your machine, treat it as a regression to fix in the code.

## 7. How to finish the validation on the deployment machine
```
# 0. unpack; copy your own .env into the project folder (none is shipped). Rotate the Hugging Face token and INDICF5_API_TOKEN that were in the earlier upload.
# 1. start IndicF5 where it already works (Windows host):
set INDICF5_API_TOKEN=<your token>
python indicf5_service\server.py            # expect "[IndicF5] warm-up <lang>: N ms" for hi te ta kn ml
# 2. start the application
docker compose up -d --build                 # UI on http://localhost:8080
# 3. add recordings for all six languages: audio_samples/<lang>/<name>.wav + <name>.txt (5 or more each, natural speech, some outdoors, plus spoken yes/no)
# 4. one command, real results into VALIDATION_RESULTS.md, STT_BENCHMARK.md, TTS_BENCHMARK.md, CHAT_BENCHMARK.md
pip install -r backend/requirements.txt pytest httpx psutil
python scripts/validate_deployment.py --api http://localhost:8080 --indicf5 http://localhost:8765
docker compose build frontend && docker compose up -d      # so the generated greeting clips are served
# 5. stop the IndicF5 service, then:
python scripts/validate_deployment.py --only fallback
# 6. listen to validation_audio/ and frontend/public/audio/, do the browser checks, fill the listening sheet at the end of VALIDATION_RESULTS.md
```
If `tuned` is not at least as accurate as `baseline` in STT_BENCHMARK.md, set `WHISPER_TEMPERATURES=0,0.2,0.4,0.6,0.8,1.0` and `WHISPER_WITHOUT_TIMESTAMPS=false`.

## Files changed in this validation pass
New: `scripts/validate_deployment.py`, `scripts/crop_coverage.py`, `docs/CROP_COVERAGE.md`, `docs/VALIDATION_AND_HANDOVER.md`.
Modified: `backend/app/closing.py`, `backend/app/speech.py`, `backend/app/main.py`, `backend/test_cropkb.py`, `scripts/bench_stt.py`,
all 28 `backend/knowledge/*.json` (audit record; 6 with text or date corrections), `frontend/src/api.ts`, `frontend/src/types.ts`, `frontend/src/pages/Home.tsx`,
`docs/FINALE_UPGRADE_REPORT.md` (pointer to this file), `README.md`.
(The files changed in the first upgrade are listed in `docs/FINALE_UPGRADE_REPORT.md`, section 9.)

## Remaining limitations
1. No real STT, TTS, browser, Docker or end-to-end voice result exists yet.
2. Recordings for five of six languages are missing, so "six-language STT" cannot be measured even on your machine until they are added.
3. Greeting clips are not generated; until they are, the greeting uses live synthesis.
4. The IndicF5 service edits have never run against the real model.
5. The crop reference is unverified general guidance; source-backed coverage is thin (7 crops).
6. The source audit was automated, on stored page copies, and one page was read only in part.
7. Offline answers in the five Indian languages show crop text in English; native answers need the LLM, and `GROQ_API_KEY` was empty in the uploaded `.env`.
8. Local-language word lists (crop names, yes/no, symptoms) are AI-written and need native-speaker review.

## Credentials
The delivered archive contains no `.env`. It was scanned for Hugging Face, Groq, OpenAI-style and bearer tokens: none found. Key names appear only
with empty values or placeholders (`.env.example`, `docker-compose.yml`, setup notes).
