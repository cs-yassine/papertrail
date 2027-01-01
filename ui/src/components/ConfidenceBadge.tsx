import type { Confidence } from '../api'

type State = Confidence | 'degraded'

// Shape, not colour, carries the state: a refusal must never look like an error.
const LABEL: Record<State, string> = {
  grounded: 'Grounded',
  hedged: 'Hedged: limited evidence',
  refused: 'Not covered by this corpus',
  degraded: 'Not verified: claims quoted as they are',
}

function Shape({ state }: { state: State }) {
  const common = { width: 12, height: 12, viewBox: '0 0 12 12', 'aria-hidden': true }
  if (state === 'grounded')
    return <svg {...common}><rect x="1" y="1" width="10" height="10" className="fill-accent" /></svg>
  if (state === 'hedged')
    return <svg {...common}><polygon points="6,1 11,11 1,11" className="fill-accent" /></svg>
  if (state === 'degraded')
    return (
      <svg {...common}>
        <polygon points="6,1.5 10.5,10.5 1.5,10.5" className="fill-none stroke-accent" strokeWidth="1.5" />
      </svg>
    )
  return (
    <svg {...common}>
      <rect x="1.5" y="1.5" width="9" height="9" className="fill-none stroke-muted" strokeWidth="1.5" />
    </svg>
  )
}

interface Props {
  confidence: Confidence
  degraded: boolean
}

export function ConfidenceBadge({ confidence, degraded }: Props) {
  const state = degraded ? 'degraded' : confidence
  return (
    <span className="inline-flex items-center gap-1.5 text-xs text-muted">
      <Shape state={state} />
      {LABEL[state]}
    </span>
  )
}
