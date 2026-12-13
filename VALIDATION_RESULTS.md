# Validation results (deployment machine)

Run: 2026-12-11 11:33, API http://localhost:8080, steps: tests, frontend, compose, indicf5, voice, stt, tts, greeting, e2e, chat

**6 passed, 18 failed, 0 used a fallback voice, 1 skipped.**

| Step | Result |
|---|---|
| backend tests (pytest, incl. HTTP layer) | FAILED |
| frontend: npm ci | PASS |
| frontend: vitest | FAILED |
| frontend: TypeScript check + production build | PASS |
| docker compose up --build | FAILED |
| IndicF5 service reachable | FAILED |
| speech generation [en] | FAILED |
| speech generation [hi] | FAILED |
| speech generation [te] | FAILED |
| speech generation [ta] | FAILED |
| speech generation [kn] | FAILED |
| speech generation [ml] | FAILED |
| IndicF5 error handling | SKIPPED |
| STT benchmark baseline vs tuned (see STT_BENCHMARK.md) | FAILED |
| TTS benchmark per language (see TTS_BENCHMARK.md, clips in validation_audio/) | PASS |
| generate 12 static clips (6 greetings + 6 closings) | PASS |
| static clips on disk | PASS |
| greeting clips served by the frontend | FAILED |
| end-to-end text flow [en] | FAILED |
| end-to-end text flow [hi] | FAILED |
| end-to-end text flow [te] | FAILED |
| end-to-end text flow [ta] | FAILED |
| end-to-end text flow [kn] | FAILED |
| end-to-end text flow [ml] | FAILED |
| chat stage latency (see CHAT_BENCHMARK.md) | PASS |

## Details

### backend tests (pytest, incl. HTTP layer): FAILED
```
exit 1, 0 s
C:\Users\sreem\AppData\Local\Programs\Python\Python310\python.exe: No module named pytest
```

### frontend: npm ci: PASS
```
exit 0, 40 s
Run `npm audit` for details.

npm warn deprecated whatwg-encoding@3.1.1: Use @exodus/bytes instead for a more spec-conformant and faster implementation
npm warn install-scripts 1 package has install scripts not yet covered by allowScripts:
npm warn install-scripts   esbuild@0.21.5 (postinstall: node install.js)
npm warn install-scripts
npm warn install-scripts Run `npm install-scripts ls` to review, or `npm install-scripts approve <pkg>` to allow.
npm notice
npm notice New major version of npm available! 11.20.0 -> 12.2.3
npm notice Changelog: https://github.com/npm/cli/releases/tag/v12.2.3
npm notice To update run: npm install -g npm@12.2.3
npm notice
```

### frontend: vitest: FAILED
```
exit 1, 8 s

[90m [2m❯[22m Assertion.<anonymous> node_modules/@vitest/expect/dist/index.js:[2m1509:21[22m[39m
[90m [2m❯[22m Assertion.<anonymous> node_modules/@vitest/expect/dist/index.js:[2m972:17[22m[39m
[90m [2m❯[22m Assertion.methodWrapper node_modules/chai/index.js:[2m1686:25[22m[39m
[90m [2m❯[22m node_modules/@vitest/expect/dist/index.js:[2m1849:31[22m[39m
[90m [2m❯[22m node_modules/@testing-library/react/dist/act-compat.js:[2m62:15[22m[39m
[90m [2m❯[22m node_modules/react/cjs/react.development.js:[2m2552:13[22m[39m

[31mThis error originated in "[1msrc/pages/Home.test.tsx[22m" test file. It doesn't mean the error was thrown inside the file itself, but while it was running.[39m
[31mThe latest test that might've caused the error is "[1muncertain transcript -> review; edit + confirm sends the EDITED text in the ORIGINAL selected language even if the dropdown changed[22m". It might mean one of the following:
- The error was thrown, while Vitest was running this test.
- If the error occurred after the test had been completed, this was the last documented test before it was thrown.[39m
```

### frontend: TypeScript check + production build: PASS
```
exit 0, 5 s
> annadaatha-frontend@1.0.0 build
> tsc --noEmit && vite build

[36mvite v5.4.21 [32mbuilding for production...[36m[39m
transforming...
[32m✓[39m 47 modules transformed.
rendering chunks...
computing gzip size...
[2mdist/[22m[32mindex.html                 [39m[1m[2m  1.28 kB[22m[1m[22m[2m │ gzip:  0.68 kB[22m
[2mdist/[22m[35massets/index-BaZqNrMd.css  [39m[1m[2m 16.75 kB[22m[1m[22m[2m │ gzip:  4.21 kB[22m
[2mdist/[22m[36massets/index-BaF6Ipvm.js   [39m[1m[2m206.05 kB[22m[1m[22m[2m │ gzip: 72.02 kB[22m
[32m✓ built in 1.49s[39m
```

### docker compose up --build: FAILED
```
exit 1, 33 s
 Network annadaatha_default Created 
 Container annadaatha-backend-1 Creating 
 Container annadaatha-backend-1 Created 
 Container annadaatha-frontend-1 Creating 
 Container annadaatha-frontend-1 Created 
 Container annadaatha-backend-1 Starting 
 Container annadaatha-backend-1 Started 
 Container annadaatha-backend-1 Waiting 
 Container annadaatha-backend-1 Healthy 
 Container annadaatha-frontend-1 Starting 
 Container annadaatha-frontend-1 Error response from daemon: failed to set up container networking: driver failed programming external connectivity on endpoint annadaatha-frontend-1 (f65f3b23bb93618839810bf6a5f74753a317529b6be5f7a646a4ae48a6ccb9ca): Bind for 0.0.0.0:8081 failed: port is already allocated 
Error response from daemon: failed to set up container networking: driver failed programming external connectivity on endpoint annadaatha-frontend-1 (f65f3b23bb93618839810bf6a5f74753a317529b6be5f7a646a4ae48a6ccb9ca): Bind for 0.0.0.0:8081 failed: port is already allocated
```

### IndicF5 service reachable: FAILED
```
URLError: <urlopen error [WinError 10061] No connection could be made because the target machine actively refused it>
```

### speech generation [en]: FAILED
```
no audio: OSError: [Errno 22] Invalid argument: 'C:\\Users\\sreem\\Downloads\\annadaatha-indicf5-language-aware\\annadaatha\\validation_audio\\voice_en_?.wav' | status says: 
```

### speech generation [hi]: FAILED
```
no audio: OSError: [Errno 22] Invalid argument: 'C:\\Users\\sreem\\Downloads\\annadaatha-indicf5-language-aware\\annadaatha\\validation_audio\\voice_hi_?.wav' | status says: 
```

### speech generation [te]: FAILED
```
no audio: OSError: [Errno 22] Invalid argument: 'C:\\Users\\sreem\\Downloads\\annadaatha-indicf5-language-aware\\annadaatha\\validation_audio\\voice_te_?.wav' | status says: 
```

### speech generation [ta]: FAILED
```
no audio: OSError: [Errno 22] Invalid argument: 'C:\\Users\\sreem\\Downloads\\annadaatha-indicf5-language-aware\\annadaatha\\validation_audio\\voice_ta_?.wav' | status says: 
```

### speech generation [kn]: FAILED
```
no audio: OSError: [Errno 22] Invalid argument: 'C:\\Users\\sreem\\Downloads\\annadaatha-indicf5-language-aware\\annadaatha\\validation_audio\\voice_kn_?.wav' | status says: 
```

### speech generation [ml]: FAILED
```
no audio: OSError: [Errno 22] Invalid argument: 'C:\\Users\\sreem\\Downloads\\annadaatha-indicf5-language-aware\\annadaatha\\validation_audio\\voice_ml_?.wav' | status says: 
```

### IndicF5 error handling: SKIPPED
```
set INDICF5_API_TOKEN in this shell (same value as .env) to test the service's error answers directly
```

### STT benchmark baseline vs tuned (see STT_BENCHMARK.md): FAILED
```
exit 1, 1 s
5 clips, languages: ['te']
WARNING: no recordings for ['en', 'hi', 'ta', 'kn', 'ml']: these languages are NOT tested by this run
Traceback (most recent call last):
  File "C:\Users\sreem\Downloads\annadaatha-indicf5-language-aware\annadaatha\scripts\bench_stt.py", line 80, in <module>
    r = speech.transcribe(data if data is not None else open(f, "rb").read(), ".wav" if data is not None else os.path.splitext(f)[1], lang)
  File "C:\Users\sreem\Downloads\annadaatha-indicf5-language-aware\annadaatha\scripts\..\backend\app\speech.py", line 208, in transcribe
    try: return _transcribe(data, suffix, language, prompt) if prompt else _transcribe(data, suffix, language)
  File "C:\Users\sreem\Downloads\annadaatha-indicf5-language-aware\annadaatha\scripts\..\backend\app\speech.py", line 212, in _transcribe
    t0 = time.perf_counter(); model = get_model(); t_model = round((time.perf_counter() - t0) * 1000)
  File "C:\Users\sreem\Downloads\annadaatha-indicf5-language-aware\annadaatha\scripts\..\backend\app\speech.py", line 76, in get_model
    from faster_whisper import WhisperModel
ModuleNotFoundError: No module named 'faster_whisper'
```

### TTS benchmark per language (see TTS_BENCHMARK.md, clips in validation_audio/): PASS
```
exit 0, 502 s
| ta | mithi | True | 5 | 0 | 30 | 5082 | 14232 |  |  |  | 16 |
| kn | mithi | True | 5 | 0 | 9 | 7698 | 15828 |  |  |  | 21 |
| ml | mithi | True | 5 | 0 | 16 | 4410 | 10696 |  |  |  | 7 |
| en | mithi | True | 5 | 0 | 20 | 5579 | 8746 |  |  |  | 22 |

{"engine": "mithi", "model_loaded": true, "threads": null, "indicf5": null}
{"lang": "hi", "engine": "mithi", "available": true, "runs": 5, "failed": 0, "first_audio_median_ms": 9, "first_audio_p95_ms": 13817, "full_answer_median_ms": 15082, "median_rtf": null, "model_median_ms": null, "queue_median_ms": null, "cached_replay_ms": 17}
{"lang": "te", "engine": "mithi", "available": true, "runs": 5, "failed": 0, "first_audio_median_ms": 23, "first_audio_p95_ms": 10172, "full_answer_median_ms": 30667, "median_rtf": null, "model_median_ms": null, "queue_median_ms": null, "cached_replay_ms": 33}
{"lang": "ta", "engine": "mithi", "available": true, "runs": 5, "failed": 0, "first_audio_median_ms": 30, "first_audio_p95_ms": 5082, "full_answer_median_ms": 14232, "median_rtf": null, "model_median_ms": null, "queue_median_ms": null, "cached_replay_ms": 16}
{"lang": "kn", "engine": "mithi", "available": true, "runs": 5, "failed": 0, "first_audio_median_ms": 9, "first_audio_p95_ms": 7698, "full_answer_median_ms": 15828, "median_rtf": null, "model_median_ms": null, "queue_median_ms": null, "cached_replay_ms": 21}
{"lang": "ml", "engine": "mithi", "available": true, "runs": 5, "failed": 0, "first_audio_median_ms": 16, "first_audio_p95_ms": 4410, "full_answer_median_ms": 10696, "median_rtf": null, "model_median_ms": null, "queue_median_ms": null, "cached_replay_ms": 7}
{"lang": "en", "engine": "mithi", "available": true, "runs": 5, "failed": 0, "first_audio_median_ms": 20, "first_audio_p95_ms": 5579, "full_answer_median_ms": 8746, "median_rtf": null, "model_median_ms": null, "queue_median_ms": null, "cached_replay_ms": 22}
```

### generate 12 static clips (6 greetings + 6 closings): PASS
```
exit 0, 101 s
ok   welcome-hi.wav  6.6s
ok   welcome-te.wav  8.1s
ok   welcome-ta.wav  7.9s
ok   welcome-kn.wav  8.1s
ok   welcome-ml.wav  7.6s
ok   closing-en.wav  1.6s
ok   closing-hi.wav  1.5s
ok   closing-te.wav  1.5s
ok   closing-ta.wav  1.5s
ok   closing-kn.wav  1.6s
ok   closing-ml.wav  1.6s
12 clips written to C:\Users\sreem\Downloads\annadaatha-indicf5-language-aware\annadaatha\scripts\..\frontend\public\audio, 0 failed
```

### static clips on disk: PASS
```
closing-en.wav, closing-hi.wav, closing-kn.wav, closing-ml.wav, closing-ta.wav, closing-te.wav, welcome-en.wav, welcome-hi.wav, welcome-kn.wav, welcome-ml.wav, welcome-ta.wav, welcome-te.wav
```

### greeting clips served by the frontend: FAILED
```
en:NOT A WAV (rebuild the frontend image) hi:NOT A WAV (rebuild the frontend image) te:NOT A WAV (rebuild the frontend image) ta:NOT A WAV (rebuild the frontend image) kn:NOT A WAV (rebuild the frontend image) ml:NOT A WAV (rebuild the frontend image) | if not ok: docker compose build frontend && docker compose up -d
```

### end-to-end text flow [en]: FAILED
```
{"answer in language": true, "answer mode": "fallback", "asks if answered": false, "NO continues": false, "YES gives signature": false, "can continue after closing": true, "answer ms": 133}
```

### end-to-end text flow [hi]: FAILED
```
{"answer in language": true, "answer mode": "fallback", "asks if answered": false, "NO continues": false, "YES gives signature": false, "can continue after closing": true, "answer ms": 35}
```

### end-to-end text flow [te]: FAILED
```
{"answer in language": true, "answer mode": "fallback", "asks if answered": false, "NO continues": false, "YES gives signature": false, "can continue after closing": true, "answer ms": 165}
```

### end-to-end text flow [ta]: FAILED
```
{"answer in language": false, "answer mode": "fallback", "asks if answered": false, "NO continues": false, "YES gives signature": false, "can continue after closing": true, "answer ms": 21}
```

### end-to-end text flow [kn]: FAILED
```
{"answer in language": true, "answer mode": "fallback", "asks if answered": false, "NO continues": false, "YES gives signature": false, "can continue after closing": true, "answer ms": 12}
```

### end-to-end text flow [ml]: FAILED
```
{"answer in language": true, "answer mode": "fallback", "asks if answered": false, "NO continues": false, "YES gives signature": false, "can continue after closing": true, "answer ms": 20}
```

### chat stage latency (see CHAT_BENCHMARK.md): PASS
```
exit 0, 6 s
| category: pulses | 6 | - | 1 / 1 | - | 64 / 73 | 77 / 87 | 0/6 | 6/6 | 0/6 |
| category: oilseeds | 6 | - | 1 / 1 | - | 68 / 318 | 83 / 336 | 0/6 | 6/6 | 0/6 |
| category: cash | 8 | - | 1 / 20 | - | 65 / 133 | 85 / 148 | 0/8 | 8/8 | 2/8 |
| category: plantation | 10 | - | 1 / 1 | - | 48 / 463 | 61 / 477 | 0/10 | 10/10 | 0/10 |
| category: fruits | 10 | - | 1 / 1 | - | 76 / 264 | 98 / 283 | 0/10 | 10/10 | 0/10 |
| category: vegetables | 12 | - | 1 / 1 | - | 28 / 64 | 39 / 77 | 0/12 | 12/12 | 0/12 |
| language: en | 12 | - | 1 / 2 | - | 64 / 123 | 88 / 138 | 0/12 | 12/12 | 2/12 |
| language: hi | 12 | - | 1 / 2 | - | 63 / 126 | 76 / 139 | 0/12 | 12/12 | 2/12 |
| language: te | 10 | - | 1 / 20 | - | 64 / 208 | 77 / 230 | 0/10 | 10/10 | 2/10 |
| language: kn | 8 | - | 1 / 1 | - | 22 / 463 | 34 / 477 | 0/8 | 8/8 | 0/8 |
| language: ta | 10 | - | 1 / 1 | - | 62 / 229 | 78 / 249 | 0/10 | 10/10 | 0/10 |
| language: ml | 8 | - | 1 / 1 | - | 40 / 140 | 56 / 151 | 0/8 | 8/8 | 0/8 |
```

## Listening sheet (a person must fill this in; a language has NOT passed until its row is filled)

Play the files in `validation_audio/` and `frontend/public/audio/`, and the greeting and an answer in the browser.

| Language | Listener | Words understandable? | Pronunciation natural? | Clipped start/end or noise? | Greeting plays in browser at once? | Spoken YES closes, spoken NO continues? | Pass |
|---|---|---|---|---|---|---|---|
| en |  |  |  |  |  |  |  |
| hi |  |  |  |  |  |  |  |
| te |  |  |  |  |  |  |  |
| ta |  |  |  |  |  |  |  |
| kn |  |  |  |  |  |  |  |
| ml |  |  |  |  |  |  |  |

Browser checks (tick each): greeting text visible before any audio [ ]  ·  no request to /api/tts/status before the greeting plays (Network tab) [ ]  ·  switching language plays only the new greeting [ ]  ·  with autoplay blocked (fresh profile, no click) the 'tap Listen' notice appears and the button plays it [ ]
