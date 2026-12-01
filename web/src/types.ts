export type Meta = {
  kind: 'fact' | 'aggregate' | 'prose' | 'insufficient' | 'refusal' | 'clarify'
  intent: string
  scheme_id: string | null
  field: string | null
  confidence: number
  verification?: string
}

export type Source = {
  name: string
  url: string
  snapshot_date: string | null
}

export type Message = {
  id: string
  role: 'user' | 'assistant'
  question?: string
  body: string
  meta?: Meta
  source?: Source
  streaming?: boolean
  error?: string
}
