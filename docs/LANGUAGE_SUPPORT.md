# Six-language verification matrix

Rule: a language is **not** called supported until its whole speech -> answer -> speech path has been run on real audio. Nothing below claims that. Legend: ✅ verified at the stated level · ◐ partially (mock / text only) · ⬜ NOT verified · ❌ known gap.

| Stage | en | hi | te | ta | kn | ml | Level of evidence |
|---|---|---|---|---|---|---|---|
| Greeting text (new, te/hi as supplied) | ✅ | ✅ | ✅ | ◐ | ◐ | ◐ | script test; ta/kn/ml/en wording **unreviewed by native speakers** |
| Greeting audio | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | needs browser voice or Mithi. Chrome/Windows has en + hi device voices only (your notes); te/ta/kn/ml need Mithi |
| Localized error/guidance strings | ◐ | ◐ | ◐ | ◐ | ◐ | ◐ | coverage + script tests; wording unreviewed |
| Microphone recording | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | no browser |
| Transcription (forced language) | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | no model/audio; logic MOCK-tested incl. wrong-script rejection + retry |
| Agricultural terms in ASR | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | prompt biasing exists but is **off** and unmeasured |
| Transcript correction (review box) | ◐ | ◐ | ◐ | ◐ | ◐ | ◐ | component test written, not run |
| Understanding + retrieval (paddy/yellow etc.) | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | REAL logic: crop+symptom recognised in each script |
| Answer in the same language | ◐ | ◐ | ◐ | ◐ | ◐ | ◐ | rule-based guide verified per language; **LLM path not run** (no key) |
| Follow-up memory ("what should I do first") | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | REAL logic, persisted via SQLite, 6 languages |
| No dose/amount in answers | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | validator + tests |
| Spoken answer (TTS) | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | never claimed verified: backend marks a voice verified only after a real, non-silent synthesis; `playback_reported` only after a browser finished playing it |
| Error handling | ◐ | ◐ | ◐ | ◐ | ◐ | ◐ | MOCK |

Known limitations: Whisper `base` for Dravidian languages is probably weak; Telugu/Tamil/Kannada/Malayalam all have **no Chrome device voice**, so they rely on Mithi (slow on CPU). The app never substitutes an English/Hindi voice: it shows text and says so.
Fallback if a voice is missing: text-only with an on-screen notice (existing behaviour, tested).
