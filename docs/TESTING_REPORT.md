# Testing report (audit branch)

Sandbox: Python 3.13, Node 22. **Not available**: FastAPI, faster-whisper, torch/Mithi, Groq key, npm registry (vitest/jsdom/testing-library/vite), Docker, Chrome, microphone, any Telugu/Tamil/etc. recording.

## Executed, with results
| Suite | Result | Level |
|---|---|---|
| `backend/test_audit_fixes.py` (new) | **55 passed**, 4 consecutive runs, no flakes | REAL logic + MOCK Whisper/Mithi |
| `backend/test_phase1_logic.py` (existing, framework-free) | **82 passed** (together with the above: 137) | MOCK Whisper |
| Frontend `speech/core.test.ts` (existing, updated for no-probe + blocked autoplay) | **16 passed** | MOCK fetch/audio. Run through a **local vitest-compatible shim over `node:test`** (vitest cannot be installed offline); the shim was checked to fail on a false assertion |
| Frontend `messages.test.ts` (new) | **10 passed** (same shim) | REAL logic |
| `scripts/measure_offline.py` | ran (see `docs/offline_measurements.txt`) | REAL |
| TypeScript: `tsc --strict` on `core.ts, messages.ts, types.ts, lang.ts, api.ts` | 0 errors | static |
| esbuild syntax parse of **every** `.ts/.tsx` incl. tests | OK | syntax only |
| Original TTS status crash reproduced on the baseline code | reproduced -> fixed | REAL |
| Secret scan (`gsk_`, `hf_...`) | nothing committed (only a fake key in a test) | static |

## Written but NOT executed (need your machine: `npm ci && npm test`, `pytest`)
* `backend/test_app.py`, `backend/test_phase2.py`, `eval/run_eval.py`: import FastAPI. I reviewed them for assertions my changes could break (confidence 0.0 for empty results, `status()["languages"]`, WAV validation, disk cache) and found none, but **I did not run them**. A `conftest.py` now disables the new on-disk TTS cache in tests so they cannot share clips.
* `frontend/src/pages/Home.test.tsx`, `App.test.tsx` (updated: greeting is now a separate speak call; new greeting / duplicate-submission tests): syntax-checked only.
* No new HTTP-level tests for: X-Client-Id isolation, 413/503 mapping, `X-TTS-*` headers. The DB layer under them is tested.
* `npm run build` / `vite build`, `docker compose build/up`, `docker compose config`.

## Not tested at all
Real Whisper accuracy (any language, Telugu-vs-Tamil in particular); whether the script-retry or `WHISPER_INITIAL_PROMPT` helps on real audio; real Mithi speed/pronunciation; Groq answers and key errors; microphone/VAD behaviour in Chrome; autoplay behaviour; mobile layout; a clean-machine install; screen readers.
