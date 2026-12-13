# Annadaatha AI on your Windows machine: IndicF5 per-language setup, start, and real validation

Status of this document: the code below was written and tested with a stand-in for the model (33 real-HTTP tests). **Nothing in it has been run on your machine,
no IndicF5 audio has been generated or listened to, and no language is confirmed working.** The steps produce that evidence.

## What was wrong (found by reading the code against your description)
1. **Two different IndicF5 servers.** The backend calls `POST /synthesize` with `{text, language}` and decides per language from `languages` in `/health`.
   The server you run (`C:\AI4Bharat-TTS\indicf5_http_server.py`) has no `language` field, no `languages` in `/health`, and one hard-coded reference. Result: the
   backend saw IndicF5 as "reachable" but not available for any language and used Mithi (or the device voice) for everything, without saying so anywhere.
2. **No engine label on audio.** `/api/tts` did not say which engine made a clip, so the UI could not show it.
3. **A fallback clip could be replayed as IndicF5.** When IndicF5 failed mid-request, the Mithi clip was cached under the IndicF5 cache key.
4. **No usable reference for any of the five languages.** Only two prompt files exist, and their names suggest Marathi and Punjabi, neither of which is one of your languages.

## What changed
* `indicf5_service/server.py` (replaces the old server on port 8765): `language` is required; each language uses only its own validated reference
  (`C:\AI4Bharat-TTS\tts_refs\<lang>\ref.wav`, `ref.txt`, `LICENSE.txt`); references are checked for length (3-15 s), silence, sample rate, transcript script and a consent
  statement; `speed` 0.5-2.0; one inference at a time with a bounded queue; inference errors return JSON and the server keeps running; `/health` without a token is
  liveness only, with the token it gives per-language readiness; the token is read from `C:\AI4Bharat-TTS\indicf5_api_token.txt` and never printed. The model loads in
  the background, so `/health` answers during loading.
* `indicf5_service/setup_reference.py`: inspects a recording, checks a transcript against the audio (with faster-whisper if installed), installs a reference.
* Backend: sends `speed`; reports the real engine per clip (`X-TTS-Engine`, `X-TTS-Fallback`); fallback clips have their own cache key; an old-style server is
  detected and named in `/api/tts/status`; IndicF5 error codes are logged. Mithi stays as the fallback and is always labelled.
* Frontend: a status line under the conversation shows the voice actually heard: "Voice: IndicF5", "Fallback voice: Mithi (IndicF5 was not used: reason)" or "Device voice".

## Step 1: find out what the two existing recordings really are
```powershell
cd "C:\Users\reem\Desktop\annadaata validation pass"
C:\AI4Bharat-TTS\.venv\Scripts\python.exe indicf5_service\setup_reference.py --describe C:\AI4Bharat-TTS\model\prompts\PAN_F_HAPPY_00001.wav --check
C:\AI4Bharat-TTS\.venv\Scripts\python.exe indicf5_service\setup_reference.py --describe C:\AI4Bharat-TTS\model\prompts\MAR_F_HAPPY_00001.wav --check
```
(`--check` needs `faster-whisper` in that venv; without it you get the format only.) Public copies of the IndicF5 usage example pair `PAN_F_HAPPY_00001.wav` with a
Punjabi (Gurmukhi) transcript. If that is what you hear, it cannot be the Hindi, Telugu, Tamil, Kannada or Malayalam reference: the service rejects a transcript
that is not in the language's own script, and a Marathi clip would be the wrong language for Hindi even though the script is the same.

## Step 2: provide one reference per language (this is the missing piece, and only you can supply it)
For each of hi, te, ta, kn, ml you need: a clean 5-10 second recording of one speaker saying one sentence in that language, the exact words in that language's
script, and the speaker's consent (or a licence that permits voice cloning). A phone recording in a quiet room, saved as WAV, is enough.
```powershell
C:\AI4Bharat-TTS\.venv\Scripts\python.exe indicf5_service\setup_reference.py --lang te --wav C:\path\telugu.wav --text "<exact Telugu words>" --consent "Recorded by <name> on <date>; the speaker agrees to its use as a synthetic voice in Annadaatha AI." --check
C:\AI4Bharat-TTS\.venv\Scripts\python.exe indicf5_service\setup_reference.py --list
```
Do not copy a transcript from somewhere else or guess it. If you want to use prompt files published with IndicF5 for these languages, read the model's terms on its
Hugging Face page first and write the licence into `--consent`.

## Step 3: start the service (stop the old `indicf5_http_server.py` first; same port)
```powershell
cd "C:\Users\reem\Desktop\annadaata validation pass"
powershell -ExecutionPolicy Bypass -File indicf5_service\start_indicf5.ps1
```
Expect one line per language (`reference te: OK 6.2 s` or `NOT USABLE - <reason>`), then `model and vocoder ready`, then `warm-up <lang>: ok in N ms`.

## Step 4: the application (this folder's Compose project only)
`.env` in this folder must contain `TTS_ENGINE=indicf5_local`, `INDICF5_URL=http://host.docker.internal:8765` and your `INDICF5_API_TOKEN`.
```powershell
cd "C:\Users\reem\Desktop\annadaata validation pass"
docker compose ps                      # confirm you are looking at THIS project's containers
docker compose up -d --build           # rebuilds and restarts only this project's backend and frontend; volumes and the database are kept
```
Never run `docker compose down -v` (it deletes the database volume), and do not pass `-p` with another project's name. UI: http://localhost:8080

## Step 5: real validation with evidence
```powershell
$env:INDICF5_API_TOKEN = (Get-Content C:\AI4Bharat-TTS\indicf5_api_token.txt -Raw).Trim()      # only for this shell; lets the script test the service's error answers
C:\AI4Bharat-TTS\.venv\Scripts\python.exe scripts\validate_deployment.py --only indicf5,voice,e2e --api http://localhost:8080 --indicf5 http://localhost:8765
```
`voice` sends one sentence per language through the backend to IndicF5 and saves each clip in `validation_audio\voice_<lang>_<engine>.wav`. A language is PASS only if
the WAV is valid and the backend reports `indicf5_local`; a fallback voice is reported as FALLBACK with the reason. It also checks empty text, invalid language,
missing language, invalid speed, over-long text and a wrong token against the service. Then:
* listen to every clip and fill the listening sheet at the end of `VALIDATION_RESULTS.md`;
* in the browser: pick each language, ask a question, press Listen, and read the status line ("Voice: IndicF5");
* stop the service and run `--only fallback`; the status line must then say fallback or device voice;
* `docker compose restart backend`, then `docker compose restart frontend`, and repeat one language each time;
* full run (tests, frontend build, STT, greeting clips): `scripts\validate_deployment.py` with no `--only`.

## English
IndicF5 has no English. English is spoken by Mithi if its model files are installed in this project, otherwise by the device (browser) voice; the status line says which.
