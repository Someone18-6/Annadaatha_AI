# Performance audit

## Measured here (offline logic only; see `offline_measurements.txt`; reproduce with `python scripts/measure_offline.py`)
| Stage | Median | p95 |
|---|---|---|
| Knowledge load (22 docs) | 8 ms (once) | |
| Retrieval, any of en/te/ta | ~2.2 ms | ~2.4 ms |
| Full offline chat turn (DB + context + rule-based answer) | ~7.1 ms | ~8.0 ms |
| Strict WAV validation, 3 s of audio | ~6.2 ms | ~6.6 ms |
| 8 concurrent farmers x 25 turns on SQLite (WAL) | 1.18 s total, 0 errors | |

## NOT measured (no models/network here)
Startup time, Whisper load/latency, LLM latency, Mithi init/synthesis, first-audio, total interaction, CPU/RAM. **There are no before/after numbers for these, and none are claimed.**

## What changed that should affect the field numbers (hypotheses to confirm)
* Removed the probe synthesis that preceded the first real TTS chunk for an unverified server voice (a full extra synthesis in front of the answer).
* Disk clip cache: the second time any text/voice is requested (greeting after restart) costs ~0 s.
* Stage timings (`init_ms`, `queue_ms`, `model_ms`, `save_ms`) are now in the `tts` log line and `X-TTS-*` response headers, so the 37.9 s can be split into model load vs queueing vs inference: run `scripts/diag_tts.py` and `scripts/latency_report.py` on your machine and compare.
* Whisper concurrency is bounded (`STT_MAX_CONCURRENT`) and the LLM total time is capped (`LLM_TOTAL_TIMEOUT`).
