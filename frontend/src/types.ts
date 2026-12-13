export interface Source { label: string; url?: string }
export interface Msg {
  id: string; role: 'user' | 'assistant'; text: string
  language?: string; sources?: Source[]; followUps?: string[]; viaVoice?: boolean
  /** Language the answer was written in (what TTS must use). Same as `language` for assistant messages from /api/chat. */
  responseLanguage?: string
  /** Sentence chunks planned by the backend (`speech_chunks`) for incremental playback. */
  speechChunks?: string[]
  /** How the server produced the answer: 'llm' (AI + sources) | 'fallback' (AI unavailable, rule-based) | 'guide' | 'repeat'. Fallback answers are labelled in the UI. */
  mode?: string
  /** Conversation closing state sent by the server: 'ask' / 'clarify' = "was your question answered?" (show Yes / No), 'closed' = signature closing, 'continue' = keep helping. */
  closing?: 'ask' | 'clarify' | 'closed' | 'continue'
  /** The signature closing line in the reply language ("Annadaatha Sukhi Bhava"), present when closing === 'closed'. */
  signature?: string
  /** Localized words the Yes / No buttons send. */
  closingWords?: { yes: string; no: string }
}
export interface ConversationSummary { id: string; title: string; when?: string }
export type Page = 'home' | 'history' | 'about'

/** What /api/transcribe returned, with the language concepts kept apart. */
export interface Transcript {
  text: string
  /** The language the farmer selected and that was forced into Whisper (echoed by the server). */
  selectedLanguage?: string | null
  /** Whisper's own prediction. Diagnostic only: it must never replace the selection. */
  detectedLanguage?: string | null
  languageForced: boolean
  /** How sure Whisper was of its own words (0..1). NOT a language confidence. Null when unknown. */
  transcriptConfidence: number | null
  /** Probability of the detected language (automatic mode only). */
  languageConfidence: number | null
  /** Another supported language the audio seemed to be in (hint only). */
  languageMismatch: string | null
  /** The server's verdict: ask the farmer to check the text before it is used. */
  uncertain: boolean
  /** Set when the recording was an answer to "did I answer your question?": the spoken yes / no the server recognised. */
  closingAnswer?: 'yes' | 'no' | null
  reason?: string | null
  message?: string | null
  /** Why the server asked for review: low_transcript_confidence | high_no_speech_probability | script_retry ... */
  uncertainReasons?: string[]
}

/** The transcript under review. Carries the language the farmer SELECTED when recording, so confirming can never change it. */
export interface Review {
  text: string
  selectedLanguage: string
  detectedLanguage?: string | null
  transcriptConfidence?: number | null
  languageMismatch?: string | null
}
