# Annadaatha AI 🌾

**Voice-First Multilingual Agronomy Advisor & Interactive Visual Farm Planner for Smallholder Farmers in India**

Annadaatha AI enables small and marginal farmers to ask crop, soil, pest, irrigation, and multi-crop land-planning questions by speaking naturally in **7 Indian languages** — **English, Hindi (हिंदी), Telugu (తెలుగు), Tamil (தமிழ்), Kannada (ಕನ್ನಡ), Malayalam (മലയാളം), and Punjabi (ਪੰਜਾਬੀ)** — and receive immediate, safety-checked spoken guidance paired with an interactive **N-Crop Multi-Crop Plot Planner** (with botanical crop figures) and **60fps Animated Field Videos** (with `.webm` export).

---

## Why Annadaatha AI?

- **Built for Real Field Conditions:** Smallholder farmers face time-sensitive decisions around leaf yellowing, pest outbreaks, drainage, and crop selection, where typing regional scripts or reading dense English extension manuals is a major barrier.

- **Goal-First Crop Discovery & Visual Clarity on Demand:** When a farmer shares land dimensions or is unsure what to plant, Annadaatha AI asks about their return and crop goals with one-tap localized follow-up chips. It renders a **proportional N-crop plot blueprint** (2 to 10+ zones with custom botanical crop figures), or plays a **dynamic 60fps animated field video** with synced voice narration and `.webm` clip download.

- **Safety-First Agricultural Guardrails:** Rather than guessing chemical dosages or product brands, Annadaatha AI enforces deterministic post-LLM safety rules that block chemical measurements and escalate high-risk cases to local **Krishi Vigyan Kendras (KVK)** and agriculture officers.

---

## System Architecture: What We Built on Top of APIs

Annadaatha AI combines fast cloud speech and LLM APIs with a custom agronomy reasoning, safety, and resilience layer.

```text
Farmer Voice / Text / Tap Chips (7 Languages: en, hi, te, ta, kn, ml, pa)
        │
        ▼
[1. Multilingual Speech-to-Text Layer] (backend/app/speech.py)
  ├── Primary: Cloud Indic ASR (Sarvam AI) forced to selected language
  ├── Fallback: Local on-container Faster-Whisper model
  └── Human-in-the-Loop Review (VoiceStatus.tsx) on low confidence / script mismatch
        │
        ▼
[2. Two-Stage Reasoning & Bounded Crop Memory] (backend/app/convo.py)
  ├── Stage 1 (Understand): Extracts intent, emotion/urgency, field facts (area, soil, stage,
  │   crop_goal), and actions already tried; isolates memory automatically when switching crops
  └── Stage 2 (Answer + Dynamic Visuals + Chips): Generates spoken regional-script reply,
      localized follow_ups, and structured visual (plot_plan or video_guide)
        │
        ▼
[3. Curated Agronomy Retrieval & Deterministic Safety Blocker] (retrieval.py, safety.py, engine.py)
  ├── Semantic + keyword retrieval over verified extension passages & 53-crop reference
  ├── Regex/unit validator blocks pesticide/fertilizer doses, mixing ratios, links & guarantees
  └── Automatic safe rewrite, KVK escalation & offline plot-planning fallback
        │
        ▼
[4. Incremental Sentence-Chunked Neural TTS & Visual Player] (tts.py, VisualGuide.tsx)
  ├── Dual-Engine Neural TTS: Microsoft Edge Indian Neural Voices + Sarvam AI (pa-IN)
  ├── Splits at native Indic punctuation (।, ॥, .) with disk WAV caching
  └── 60fps Canvas Video Player (with .webm export) & N-Crop Plot Blueprint (with botanical SVGs)
```

---

## Multi-Tier Resilience & Fallback Design

| Failure Scenario | Automatic System Fallback |
|---|---|
| Cloud LLM unreachable or rate-limited | Drops cleanly into deterministic offline rules, plot planning, and knowledge-base guidance (`engine.py`, `kb.py`, `cropkb.py`) in the farmer's selected language. |
| Cloud Speech-to-Text unavailable | Falls back to local on-container Faster-Whisper (`speech.py`), alongside full text input and localized follow-up chips. |
| Cloud TTS latency or network drop | Uses cached disk WAVs (`tts_cache`), pre-generated static clips, or the device's native Web Speech API while keeping full text and visuals on screen. |
| Unsafe chemical dose or script leak | Deterministic safety validation (`safety.py`) rejects unsafe output, forces a constrained rewrite, and cleans leaked foreign subword tokens (`_clean_reply`). |

---

## 7-Language Neural Voice Coverage

| Code | Language | Primary TTS Engine | Status |
|---|---|---|---|
| `en` | English | Microsoft Edge Neural | Verified |
| `hi` | Hindi (हिंदी) | Microsoft Edge Neural | Verified |
| `te` | Telugu (తెలుగు) | Microsoft Edge Neural | Verified |
| `ta` | Tamil (தமிழ்) | Microsoft Edge Neural | Verified |
| `kn` | Kannada (ಕನ್ನಡ) | Microsoft Edge Neural | Verified |
| `ml` | Malayalam (മലയാളം) | Microsoft Edge Neural | Verified |
| `pa` | Punjabi (ਪੰਜਾਬੀ) | Sarvam AI Neural | Verified |

---

## Key Features

### 1. Seven-Language Native Voice I/O

- Supports English, Hindi, Telugu, Tamil, Kannada, Malayalam, and Punjabi.
- Voice-based farmer queries and spoken responses.
- Automatic script validation to reduce incorrect-language output.
- Selected-language enforcement for speech recognition and response generation.

### 2. Goal-First Crop Discovery & N-Crop Plot Planner

When a farmer shares land dimensions or is unsure what to plant (e.g., `100 × 200 ft`, `5 acres`, or `guntha`), Annadaatha AI offers localized crop-goal chips, including:

- Quick-return vegetables.
- Cash crops such as cotton and jute.
- Staple grains and pulses.
- Spices and flowers.
- Fruit orchards.
- Mixed cropping plans.

The system renders proportional crop zones (2 to 10+ zones) with custom botanical crop figures and voice narration.

### 3. Dynamic 60fps Animated Field Videos

Generates crop- and question-aware animated scenes using an HTML5 `<canvas>`.

Features include:

- Play and pause controls.
- Timeline scrubbing.
- Synchronized voice narration.
- `.webm` video export.

### 4. Spoken Conversation Closing Loop

Annadaatha AI confirms whether the farmer's question was answered through localized Yes/No voice or tap actions before concluding with **"Annadaatha Sukhi Bhava"** in the selected language.

### 5. Safety-First Agronomy Guidance

- Deterministic post-LLM safety validation.
- Blocks unsafe chemical measurements and mixing ratios.
- Avoids unsupported pesticide and fertilizer dosage recommendations.
- Escalates high-risk agricultural situations to local KVKs and agriculture officers.
- Provides safer alternatives and verified agricultural guidance.

---

## Quick Start (Docker Compose)

### Prerequisites

- Docker Desktop with Docker Compose.
- Groq API key.
- Sarvam AI API key.

### 1. Configure Environment

Create a `.env` file in the project root:

```env
GROQ_API_KEY=your_groq_api_key
SARVAM_API_KEY=your_sarvam_api_key
TTS_ENGINE=edge
```

**Important:** Never commit real API keys to GitHub. Keep `.env` private and provide only a sanitized `.env.example` in the repository.

### 2. Build and Start Services

```bash
docker compose up -d --build
```

The web interface and API proxy run at:

**http://localhost:8081**

### 3. Verify All 7 Neural TTS Voices

Run the following PowerShell command:

```powershell
foreach ($l in "en","hi","te","ta","kn","ml","pa") {
    $body = @{language=$l} | ConvertTo-Json

    Invoke-RestMethod `
        -Method Post `
        -Uri "http://localhost:8081/api/tts/probe" `
        -ContentType "application/json" `
        -Body $body |
        ConvertTo-Json -Compress
}
```

Check the TTS service status:

**http://localhost:8081/api/tts/status**

Confirm that all seven languages report:

```json
{
  "verified": "verified"
}
```

### 4. Optional: Create a Public Preview URL

To expose your local application temporarily using Cloudflare Quick Tunnel:

```bash
cloudflared tunnel --url http://localhost:8081
```

Cloudflare will generate a temporary public URL that can be shared for demonstrations.

---

## Project Vision 🌱

Annadaatha AI aims to make reliable agricultural knowledge accessible to every farmer, regardless of language, literacy level, or technical experience.

By combining multilingual voice interaction, grounded agronomy reasoning, deterministic safety checks, and interactive visual farm planning, we want to help farmers make more informed decisions about their land and crops.

**It is your voice, your farm, your future. 🌾**

---

*Built with the vision of making agricultural intelligence accessible, understandable, and actionable for every farmer in India.*
