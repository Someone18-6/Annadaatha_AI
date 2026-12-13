# Annadaatha AI: custom IndicF5 on Windows + Docker Desktop

## What changed

- Added `indicf5_service/server.py`: a small authenticated HTTP service that loads the custom `model.safetensors` from the existing Windows `C:\AI4Bharat-TTS\model` directory and Vocos from the existing Windows `.venv`.
- Added `indicf5_service/start_indicf5.ps1` and reference-audio setup instructions.
- Added `TTS_ENGINE=indicf5_local` support to the backend. Docker calls the Windows service through `host.docker.internal`; it does not download or load a second 1.4 GB model.
- Mithi remains the fallback when a language has no configured IndicF5 reference, or when the Windows IndicF5 service fails. English remains Mithi/browser voice.
- Existing `/api/tts`, `/api/tts/status`, `/api/tts/probe`, and frontend endpoints are unchanged.

## Install steps

1. Extract this project over/alongside the existing Annadaatha project. Do not replace your current `.env` with `.env.example`.
2. On Windows, create `C:\AI4Bharat-TTS\tts_refs\{hi,te,ta,kn,ml}\` and add `ref.wav`, exact-script `ref.txt`, and `LICENSE.txt` for each language you are authorized to use. See `indicf5_service/README.md`. Until a language has all three files, the backend uses Mithi for that language.
3. Generate a token in PowerShell:

   ```powershell
   [Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
   ```

4. Add these lines to the existing Annadaatha project-root `.env` (use your generated token):

   ```dotenv
   TTS_ENGINE=indicf5_local
   INDICF5_URL=http://host.docker.internal:8765
   INDICF5_API_TOKEN=PASTE_THE_GENERATED_TOKEN
   INDICF5_TIMEOUT=240
   ```

5. In PowerShell, start the Windows service and paste the same token when prompted:

   ```powershell
   .\indicf5_service\start_indicf5.ps1
   ```

   Keep this terminal open. Wait for `[IndicF5] Model and vocoder ready.`

6. In a second PowerShell window at the Annadaatha project root:

   ```powershell
   docker compose up -d --build backend
   docker compose ps
   ```

7. Check `http://localhost:8080/api/tts/status`. It should report `engine: indicf5_local`, `indicf5_service.ok: true`, and per-language availability. Run `/api/tts/probe` for each configured language or test in the app.

## Notes

- The model's successful Telugu test is evidence for Telugu only. Do not mark the other four languages as verified until their own consented reference clips are configured and real audio probes succeed.
- The Windows service requires the existing tested Python environment and model files. It loads the model once; don't start multiple copies.
- Keep Windows Firewall enabled and do not expose port 8765 to the public internet. The service requires a bearer token.
- Do not commit or share `.env`, `.git`, reference recordings, or credentials.
