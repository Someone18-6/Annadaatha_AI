export interface Source { label: string; url?: string }

export interface PlotZone {
  name: string
  share: number
  area: string
  tip: string
  kind: 'main' | 'veg' | 'border' | 'soil'
  crop_icon?: string
}

export interface VideoScene {
  heading: string
  caption: string
  plant_health: 'healthy' | 'yellowing' | 'spotted' | 'wilting' | 'pests'
  soil_state: 'moist' | 'dry' | 'waterlogged' | 'raised_bed'
  action: 'inspect' | 'drain' | 'irrigate' | 'spray' | 'soil_test' | 'compost' | 'prune' | 'harvest'
  badge: string
}

export type VisualGuideData =
  | {
      mode: 'plot_plan'
      title: string
      dimensions: string
      zones: PlotZone[]
    }
  | {
      mode: 'video_guide'
      title: string
      crop_name: string
      plant_form: 'grain' | 'bush' | 'tall' | 'root' | 'broadleaf'
      scenes: VideoScene[]
    }

export interface Msg {
  id: string; role: 'user' | 'assistant'; text: string
  language?: string; sources?: Source[]; followUps?: string[]; viaVoice?: boolean
  responseLanguage?: string
  speechChunks?: string[]
  mode?: string
  closing?: 'ask' | 'clarify' | 'closed' | 'continue'
  signature?: string
  closingWords?: { yes: string; no: string }
  visual?: VisualGuideData | null
}
export interface ConversationSummary { id: string; title: string; when?: string }
export type Page = 'home' | 'history' | 'about'

export interface Transcript {
  text: string
  selectedLanguage?: string | null
  detectedLanguage?: string | null
  languageForced: boolean
  transcriptConfidence: number | null
  languageConfidence: number | null
  languageMismatch: string | null
  uncertain: boolean
  closingAnswer?: 'yes' | 'no' | null
  reason?: string | null
  message?: string | null
  uncertainReasons?: string[]
}

export interface Review {
  text: string
  selectedLanguage: string
  detectedLanguage?: string | null
  transcriptConfidence?: number | null
  languageMismatch?: string | null
}