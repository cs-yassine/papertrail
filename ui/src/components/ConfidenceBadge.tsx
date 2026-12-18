import type { Confidence } from '../api'

// Shape, not colour, carries the state: a refusal must never look like an error.
const LABEL: Record<Confidence, string> = {
  grounded: 'Grounded',
  hedged: 'Hedged: one source',
  refused: 'Not covered by this corpus',
}

function Shape({ confidence }: { confidence: Confidence }) {
  const common = { width: 12, height: 12, viewBox: '0 0 12 12', 'aria-hidden': true }
  if (confidence === 'grounded')
    return <svg {...common}><rect x="1" y="1" width="10" height="10" className="fill-accent" /></svg>
  if (confidence === 'hedged')
    return <svg {...common}><polygon points="6,1 11,11 1,11" className="fill-accent" /></svg>
  return (
    <svg {...common}>
      <rect x="1.5" y="1.5" width="9" height="9" className="fill-none stroke-muted" strokeWidth="1.5" />
    </svg>
  )
}

export function ConfidenceBadge({ confidence }: { confidence: Confidence }) {
  return (
    <span className="inline-flex items-center gap-1.5 text-xs text-muted">
      <Shape confidence={confidence} />
      {LABEL[confidence]}
    </span>
  )
}
