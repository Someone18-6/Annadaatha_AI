# Annadaatha AI 🌾

**Voice-First Multilingual Agronomy Advisor & Interactive Visual Farm Planner for Smallholder Farmers in India**

Annadaatha AI enables small and marginal farmers to ask crop, soil, pest, irrigation, and multi-crop land-planning questions by speaking naturally in **7 Indian languages**—**English, Hindi (हिंदी), Telugu (తెలుగు), Tamil (தமிழ்), Kannada (ಕನ್ನಡ), Malayalam (മലയാളം), and Punjabi (ਪੰਜਾਬੀ)**—and receive immediate, safety-checked spoken guidance paired with an interactive **2D Multi-Crop Plot Planner** and **Animated Field Walkthroughs**.

---

## Why Annadaatha AI?

* **Built for Real Field Conditions:** Smallholder farmers face time-sensitive decisions around leaf yellowing, pest outbreaks, drainage, and crop selection, where typing regional scripts or reading dense English extension manuals is a major barrier.
* **Voice First, Visual Clarity on Demand:** Every answer starts speaking immediately in the farmer's selected language, while an optional visual drawer below the message renders a **proportional 2D farm plot blueprint** (for land dimensions and multi-crop planning) or **step-by-step animated field scenes** (for safe spraying, leaf inspection, and water management) with synced voice narration.
* **Safety-First Agricultural Guardrails:** Rather than guessing chemical dosages or product brands, Annadaatha AI enforces deterministic post-LLM safety rules that block chemical measurements and escalate high-risk cases to local **Krishi Vigyan Kendras (KVK)** and agriculture officers.

---

## System Architecture: What We Built on Top of APIs

Annadaatha AI combines fast cloud speech and LLM APIs with a custom agronomy reasoning, safety, and resilience layer:

```text
Farmer Voice / Text (7 Languages: en, hi, te, ta, kn, ml, pa)
       │
       ▼
[1. Multilingual Speech-to-Text Layer] (`backend/app/speech.py`)
   ├── Primary: Cloud Indic ASR (Sarvam AI) forced to selected language
   ├── Fallback: Local on-container Faster-Whisper model
   └── Human-in-the-Loop Review (`VoiceStatus.tsx`) on low confidence / script mismatch
       │
       ▼
[2. Two-Stage Reasoning & Bounded Crop Memory] (`backend/app/convo.py`)
   ├── Stage 1 (Understand): Extracts intent, emotion/urgency, field facts (area, soil, stage),
   │   and actions already tried; isolates memory automatically when switching crops
   └── Stage 2 (Answer + Visual Planner): Generates spoken regional-script reply + structured
       `visual` payload (`plot_plan` 2D zones or `field_steps` animated walkthrough)
       │
       ▼
[3. Curated Agronomy Retrieval & Deterministic Safety Blocker] (`retrieval.py`, `safety.py`)
   ├── Semantic + keyword retrieval over verified extension passages & 53-crop reference
   ├── Regex/unit validator blocks pesticide/fertilizer doses, mixing ratios, links & guarantees
   └── Automatic safe rewrite + KVK escalation if any rule is triggered
       │
       ▼
[4. Incremental Sentence-Chunked Neural TTS & Visual Guide] (`tts.py`, `VisualGuide.tsx`)
   ├── Dual-Engine Neural TTS: Microsoft Edge Indian Neural Voices + Sarvam AI (`pa-IN`)
   ├── Splits at native Indic punctuation (`।`, `॥`, `.`) with disk WAV caching
   └── Interactive 2D Plot Blueprint & Animated SVG Field Scenes with synced audio narration
```

---

## Multi-Tier Resilience & Fallback Design

| Failure Scenario | Automatic System Fallback |
| :--- | :--- |
| **Cloud LLM unreachable or rate-limited** | Drops cleanly into the deterministic offline rule and knowledge-base guide (`engine.py` + `kb.py` + `cropkb.py`) in the farmer's selected language. |
| **Cloud Speech-to-Text unavailable** | Falls back to local on-container **Faster-Whisper** (`speech.py`), plus full text input and localized sample prompt chips. |
| **Cloud TTS latency or network drop** | Uses cached disk WAVs (`tts_cache`), pre-generated static clips, or the device's native Web Speech API while keeping full text and visuals on screen. |
| **Unsafe chemical dose or script leak** | Deterministic safety validator (`safety.py`) rejects the output, forces a constrained rewrite, and strips leaked foreign subword tokens (`_clean_reply`). |

---

## Key Features

* **7-Language Native Voice I/O:** Full support for English (`en-IN`), Hindi (`hi-IN`), Telugu (`te-IN`), Tamil (`ta-IN`), Kannada (`kn-IN`), Malayalam (`ml-IN`), and Punjabi (`pa-IN`) with automatic script validation.
* **Interactive 2D Multi-Crop Plot Planner:** When a farmer shares plot dimensions or land area (e.g., `100 × 200 ft`, `1 acre`, `guntha`), Annadaatha AI generates an Integrated Farming System (IFS) layout dividing the land into proportional main crop, irrigated vegetable, border trap-crop, and compost zones with clickable placement tips and voice narration.
* **Animated Field Action Walkthroughs:** Generates 3–4 localized visual action steps (protective gear and downwind nozzle angle, leaf underside inspection, root drainage, soil care) synced with live voice playback.
* **Spoken Conversation Closing Loop:** Confirms whether the farmer's question was answered via localized Yes/No voice or tap actions before concluding with *"Annadaatha Sukhi Bhava"* in the selected language.

---

## Quick Start (Docker Compose)

### 1. Configure Environment
Create a `.env` file in the project root with your API keys:

```env
GROQ_API_KEY=your_groq_api_key
SARVAM_API_KEY=your_sarvam_api_key
TTS_ENGINE=edge
```

### 2. Build and Start Services

```bash
docker compose up -d --build
```

The web interface and API proxy run on **`http://localhost:8081`**.

### 3. Verify All 7 Neural TTS Voices

```powershell
foreach ($l in "en","hi","te","ta","kn","ml","pa") {
  $body = @{language=$l} | ConvertTo-Json
  Invoke-RestMethod -Method Post -Uri http://localhost:8081/api/tts/probe -ContentType "application/json" -Body $body | ConvertTo-Json -Compress
}
```

Check status at `http://localhost:8081/api/tts/status` to confirm `"verified": "verified"` across all seven languages.

### 4. Optional Public Preview URL (Cloudflare Quick Tunnel)

```bash
cloudflared tunnel --url http://localhost:8081
```