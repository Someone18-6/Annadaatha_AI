# Annadaatha AI — Indic Speech Performance Upgrade

## Objective

Improve speech-to-text (STT) speed and accuracy, and text-to-speech (TTS) speed, for **Telugu, Tamil, Kannada and Malayalam**.

This is a focused engineering task, not a product redesign. Preserve the existing voice-first farmer-assistant experience and all working functionality.

## Current measured problems

### Kannada STT
- 9.78 seconds of audio took **86,487 ms** total.
- 7.26 seconds of audio took **121,648 ms** total.
- Both requests used two Whisper passes (`script_retry=true`).
- Reported configuration: Whisper small, CPU inference, 4 threads.

### TTS
- Kannada: 79 characters took **23,699 ms** to synthesize 5.8 seconds of audio (RTF 4.09).
- Malayalam: 50 characters took **7,752 ms** to synthesize 3.73 seconds of audio (RTF 2.08).

Groq chat generation has been around 1–2 seconds, so speech processing appears to be the main bottleneck.

These are observed measurements, not assumptions about the root cause. Verify the current code and runtime configuration before changing anything.

## Phase 1 — Diagnose and benchmark STT

1. Trace the complete microphone-to-transcript path and verify that real recorded audio reaches the backend.
2. Measure first-pass Whisper inference and retry inference separately.
3. Determine why `script_retry` runs, how much time it adds, and whether its decision logic is appropriate for each language.
4. Inspect model size, CPU thread settings, Docker CPU/memory limits, VAD, decoding and model initialization.
5. Benchmark the current Whisper setup against suitable multilingual Indic ASR alternatives. Evaluate IndicConformer only if its access, hardware and memory requirements are practical.
6. Compare latency, transcription accuracy, memory use and stability using real audio.
7. Do not remove retry logic or change thresholds without evidence.

## Phase 2 — Diagnose and benchmark TTS

1. Trace TTS initialization, queueing, inference, chunking, caching and first-audio delivery.
2. Measure uncached first-audio latency separately from cached playback.
3. Investigate why Kannada and Malayalam synthesis have the observed RTFs.
4. Benchmark suitable faster Indic TTS alternatives for all four languages.
5. Compare latency, pronunciation, naturalness, memory consumption and reliability.
6. Evaluate streaming or sentence-level chunking so playback can begin before the full response is synthesized.
7. Do not make the startup greeting slower. Preserve working English and Hindi voices.

## Phase 3 — Validate real-world speech accuracy

Test natural farmer speech, including:
- Regional accents and dialects.
- Code-mixed speech and informal vocabulary.
- Slang, incomplete sentences and follow-up questions.
- Background noise and variable microphone quality.
- Different speaking speeds and emotional speech.

Use the existing Telugu recordings and matching transcripts in `audio_samples/te`. Do not claim that Telugu recordings validate Tamil, Kannada or Malayalam. Identify the additional recordings needed for those languages and provide a practical test plan.

## Phase 4 — Preserve product behavior

- All six existing languages remain equally supported: English, Hindi, Telugu, Tamil, Kannada and Malayalam.
- Manual language selection must override automatic detection.
- Never silently switch the user's selected language.
- Keep selected language, detected language, transcription language, answer language and TTS language distinct.
- Show the transcript and answer, and automatically speak the answer in the intended language.
- Support natural farmer questions and conversational follow-ups; do not use fixed demo inputs or outputs.
- Preserve existing agricultural safety rules, including avoiding unverified chemical or fertilizer dosages and referring uncertain cases to a KVK/agricultural officer.

## Phase 5 — Safe implementation

Start with a diagnosis and benchmark report. Then recommend the smallest safe changes with measured benefits.

Before editing:
- Inspect `git status` and identify existing user changes.
- Preserve the user's uncommitted changes in `backend/app/tts.py` and `.env.example`.
- Do not edit `.env`, expose secrets, commit, push, reset, stash or overwrite unrelated work.
- Do not replace working components without benchmark evidence.
- Do not trade major accuracy losses for speed.

After approval/implementation:
- Make focused changes only.
- Add or update regression tests for language selection, transcription and TTS.
- Run relevant backend and frontend tests.
- Report any tests that could not be run and why.

## Required final report

Provide:
1. Verified root cause(s) of STT latency.
2. Verified root cause(s) of TTS latency.
3. A comparison of tested models/configurations with measured latency, accuracy and memory use.
4. Your recommended architecture for Telugu, Tamil, Kannada and Malayalam.
5. Exact files changed and a short explanation of each change.
6. Before/after timings using comparable recordings and settings.
7. Tests run and their results.
8. Remaining limitations and any additional recordings required.

**Success means:** farmers can speak naturally, the system understands their words accurately, text appears promptly, and the spoken answer starts without a long delay. Do not claim an improvement unless measurements demonstrate it.
