// Types and calls for the demo API (src/papertrail/api/schemas.py).

export type Confidence = 'grounded' | 'hedged' | 'refused'

export interface Citation {
  n: number
  claim_id: string
  text: string
  paper_title: string
  year: string
  arxiv_id: string
  section: string
  topic: string | null
  stance: string | null
}

export interface AskResponse {
  request_id: string
  question: string
  answer: string
  citations: Citation[]
  confidence: Confidence
  is_conflicted: boolean
  positions: Record<string, [string, string]>
  cost_list_price_usd: number | null
  latency_ms: number
  llm_calls: number
  answerer: 'fake' | 'v05' | 'agent'
}

export interface ApiError {
  kind: string
  message: string
  request_id: string
}

export const API_URL: string = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'

export class AskFailed extends Error {
  readonly detail: ApiError
  constructor(detail: ApiError) {
    super(detail.message)
    this.detail = detail
  }
}

export async function ask(question: string): Promise<AskResponse> {
  let res: Response
  try {
    res = await fetch(`${API_URL}/ask`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question }),
    })
  } catch {
    throw new AskFailed({ kind: 'unreachable', message: 'The API is not reachable.', request_id: '' })
  }
  const body: unknown = await res.json().catch(() => null)
  if (!res.ok) {
    const err = (body as { error?: ApiError } | null)?.error
    throw new AskFailed(err ?? { kind: 'http', message: `HTTP ${res.status}`, request_id: '' })
  }
  return body as AskResponse
}
