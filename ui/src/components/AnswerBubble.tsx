import type { AskResponse } from '../api'
import { segments } from '../answer'
import { ConfidenceBadge } from './ConfidenceBadge'

interface Props {
  response: AskResponse
  active: number | null
  onCite: (n: number) => void
}

export function AnswerBubble({ response, active, onCite }: Props) {
  const cited = new Set(response.citations.map((c) => c.n))
  return (
    <div className="rounded-lg border border-line bg-card px-4 py-3">
      <div className="space-y-2 leading-relaxed">
        {/* A degraded answer is one quoted claim per line; a written one is a single line. */}
        {response.answer.split('\n').map((line, l) => (
          <p key={l}>
            {segments(line, cited).map((s, i) =>
              s.kind === 'text' ? (
                <span key={i}>{s.text}</span>
              ) : (
                <button
                  key={i}
                  type="button"
                  onClick={() => onCite(s.n)}
                  aria-label={`Show citation ${s.n}`}
                  className={`mx-0.5 rounded px-1 font-mono text-xs align-baseline transition-colors ${
                    active === s.n ? 'bg-accent text-white' : 'bg-accent-soft text-accent hover:bg-accent hover:text-white'
                  }`}
                >
                  {s.n}
                </button>
              ),
            )}
          </p>
        ))}
      </div>
      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-line pt-2">
        <ConfidenceBadge confidence={response.confidence} degraded={response.degraded} />
        <MetricsFooter response={response} />
      </div>
    </div>
  )
}

function MetricsFooter({ response }: { response: AskResponse }) {
  const cost =
    response.cost_list_price_usd === null ? 'unpriced' : `$${response.cost_list_price_usd.toFixed(4)}`
  return (
    <span className="font-mono text-[11px] text-muted">
      {response.answerer === 'agent' && 'agent · '}
      {(response.latency_ms / 1000).toFixed(1)} s · {response.llm_calls} LLM call
      {response.llm_calls === 1 ? '' : 's'} · {cost} list-price equivalent
    </span>
  )
}
