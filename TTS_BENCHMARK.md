# TTS benchmark (running backend, real engine, this machine)

API http://localhost:8080, engine `mithi`, repeats 5. p95 is shown only for 5 or more runs. RTF below 1.0 means faster than real time.
IndicF5 serves hi/te/ta/kn/ml; it has no English, so `en` is whatever fallback voice is configured. Listen to the saved clips: this table says nothing about pronunciation quality.

| lang | engine | available | runs | failed | first_audio_median_ms | first_audio_p95_ms | full_answer_median_ms | median_rtf | model_median_ms | queue_median_ms | cached_replay_ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| hi | mithi | True | 5 | 0 | 9 | 13817 | 15082 |  |  |  | 17 |
| te | mithi | True | 5 | 0 | 23 | 10172 | 30667 |  |  |  | 33 |
| ta | mithi | True | 5 | 0 | 30 | 5082 | 14232 |  |  |  | 16 |
| kn | mithi | True | 5 | 0 | 9 | 7698 | 15828 |  |  |  | 21 |
| ml | mithi | True | 5 | 0 | 16 | 4410 | 10696 |  |  |  | 7 |
| en | mithi | True | 5 | 0 | 20 | 5579 | 8746 |  |  |  | 22 |
