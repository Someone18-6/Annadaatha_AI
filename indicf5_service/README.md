# Windows-host IndicF5 service for Annadaatha AI

**Current instructions: `docs/RUN_ON_WINDOWS.md`.** The service is language-aware (API version 2): `POST /synthesize {text, language, speed}`, token from `C:\AI4Bharat-TTS\indicf5_api_token.txt`, references installed with `setup_reference.py`. The notes below are the original setup notes and remain valid for folder layout and networking.


This service loads the user's existing custom `model.safetensors` and Vocos once in the existing Windows `.venv`. Docker's backend calls it at `http://host.docker.internal:8765`; the large model is **not** copied into or loaded by Docker.

## 1. Reference audio (required per language)

Create these folders under `C:\AI4Bharat-TTS\tts_refs\`:

- `hi\ref.wav`, `hi\ref.txt`, `hi\LICENSE.txt`
- `te\ref.wav`, `te\ref.txt`, `te\LICENSE.txt`
- `ta\ref.wav`, `ta\ref.txt`, `ta\LICENSE.txt`
- `kn\ref.wav`, `kn\ref.txt`, `kn\LICENSE.txt`
- `ml\ref.wav`, `ml\ref.txt`, `ml\LICENSE.txt`

Use a clean 5-10 second mono recording and the **exact transcript** in the matching language/script. Use only a recording you made with the speaker's informed consent or audio with a licence permitting voice cloning; write the source and consent/licence details in `LICENSE.txt`. The app reports a language unavailable until all three files exist. Do not use the sample prompt recording unless you have permission for that speaker's voice.

## 2. Secure shared token

Generate a long random token in PowerShell:

```powershell
[Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
```

Put the same value in the Annadaatha root `.env` as `INDICF5_API_TOKEN=...`. When starting the service, paste the same value at its prompt. Do not commit or share `.env`.

## 3. Start the Windows service

Open PowerShell, activate the existing `C:\AI4Bharat-TTS\.venv`, then run:

```powershell
$env:INDICF5_API_TOKEN = 'paste-the-same-token-here'
.\indicf5_service\start_indicf5.ps1
```

Keep this terminal open while using Annadaatha AI. First launch loads the model and Vocos; wait for `Model and vocoder ready`.

## 4. Configure Docker backend

In the Annadaatha project root `.env`:

```dotenv
TTS_ENGINE=indicf5_local
INDICF5_URL=http://host.docker.internal:8765
INDICF5_API_TOKEN=the-same-token
INDICF5_TIMEOUT=240
```

Mithi remains the automatic fallback for languages without a configured IndicF5 reference and if the local IndicF5 request fails. English remains Mithi/browser voice.

Then rebuild/restart the backend:

```powershell
docker compose up -d --build backend
```

Check `http://localhost:8080/api/tts/status` (or use the UI's TTS status). The status reports which languages have reference files and whether the Windows service is reachable.

## Network note

The service listens on all host interfaces so Docker Desktop can reach it. Keep the Windows firewall enabled and do not create a public port-forward for 8765. The bearer token is required for both health and synthesis requests.
