// Types and calls for the demo API (src/papertrail/api/schemas.py).
import { sseEvents } from './sse'

export type Confidence = 'grounded' | 'hedged' | 'refused'

export type Engine = 'fake' | 'v05' | 'agent'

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
  degraded: boolean // no verified answer: claims quoted verbatim instead
  is_conflicted: boolean
  positions: Record<string, [string, string]>
  cost_list_price_usd: number | null
  latency_ms: number
  llm_calls: number
  answerer: Engine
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

/** The engines this server runs, the default first. Empty when it cannot be reached. */
export async function engines(): Promise<Engine[]> {
  try {
    const res = await fetch(`${API_URL}/health`)
    return res.ok ? ((await res.json()) as { engines: Engine[] }).engines : []
  } catch {
    return []
  }
}

const interrupted = () =>
  new AskFailed({
    kind: 'interrupted',
    message: 'The connection was lost before the answer arrived. Ask again.',
    request_id: '',
  })

/** Asks one question. `onStage` hears each stage as it starts; the answer arrives whole, after
 * every check has passed. `engine` null means the server's default. */
export async function ask(
  question: string,
  engine: Engine | null,
  onStage: (stage: string) => void,
): Promise<AskResponse> {
  let res: Response
  try {
    res = await fetch(`${API_URL}/ask`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
      body: JSON.stringify({ question, engine }),
    })
  } catch {
    throw new AskFailed({ kind: 'unreachable', message: 'The API is not reachable.', request_id: '' })
  }
  if (!res.ok || !res.body) {
    const body: unknown = await res.json().catch(() => null)
    const err = (body as { error?: ApiError } | null)?.error
    throw new AskFailed(err ?? { kind: 'http', message: `HTTP ${res.status}`, request_id: '' })
  }
  try {
    for await (const { event, data } of sseEvents(res.body)) {
      const body: unknown = JSON.parse(data)
      if (event === 'status') onStage((body as { stage: string }).stage)
      else if (event === 'answer') return body as AskResponse
      else if (event === 'error') throw new AskFailed((body as { error: ApiError }).error)
    }
  } catch (e) {
    throw e instanceof AskFailed ? e : interrupted() // the socket broke mid-stream
  }
  throw interrupted()
}
