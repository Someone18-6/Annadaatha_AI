# IndicConformer vs faster-whisper: isolated benchmark

Place this folder at `bench/indic_conformer/` in your project. It does not touch the app: nothing imports it and no existing file is modified.
It only reads `audio_samples/<lang>/` and, for the Whisper side, reuses the app's own settings through `backend/app/speech.py` (read-only).

## Before anything is downloaded
```powershell
python bench/indic_conformer/bench_stt.py --plan          # prints the resource plan and this machine's CPU/RAM; downloads nothing
python bench/indic_conformer/bench_stt.py --selftest      # checks the harness with FAKE engines; its numbers mean nothing
```

## Recordings (real human speech, not TTS)
```
audio_samples/te/te_001.wav     the recording
audio_samples/te/te_001.txt     exact sentence spoken, in the language's own script
audio_samples/te/te_001.tags    optional: natural,pause,agri,accent,codemix,noisy,short
audio_samples/te/te_001.terms   optional: one agricultural term per line, in the script you expect in the transcript
```
Same layout for ta, kn, ml, hi, en (the conformer does not cover English; it is skipped there).

## Run (each engine in its own process, so its RAM figure is its own)
The conformer model is gated: accept its terms on the model page, then set the token for this shell only:
```powershell
$env:HF_TOKEN = "hf_..."          # never commit or print this
pip install torch torchaudio transformers "onnxruntime==1.20.1" "onnx==1.20.1"   # CPU only: do NOT also install onnxruntime-gpu
python bench/indic_conformer/bench_stt.py --engine whisper --whisper-model small
python bench/indic_conformer/bench_stt.py --engine conformer_ctc  --revision <commit hash from the model page>
python bench/indic_conformer/bench_stt.py --engine conformer_rnnt --revision <commit hash from the model page>
python bench/indic_conformer/bench_stt.py --report        # -> bench/indic_conformer/results/REPORT.md
```
Use a virtual environment (not the app's Docker image) for the pip line above. `--revision` pins the model's remote code (`trust_remote_code=True` runs Python from the repo): read that code first.
Add `--threads N` to give every engine the same CPU threads. `--repeat 3` (default): the first call is reported separately from the warm median.

## What the numbers mean
Latency is model inference only on already-decoded 16 kHz audio (decode shared and excluded; the app's Whisper script-retry pass is not included). CER/WER ignore punctuation and zero-width marks but keep Indic vowel signs.
A handful of clips per language shows direction, not an accuracy percentage. Read the "worst clips" transcripts in the report.
