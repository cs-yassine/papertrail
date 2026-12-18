import { useEffect, useRef } from 'react'
import type { AskResponse, Citation } from '../api'
import { groupBySide, humanize } from '../answer'

interface Props {
  response: AskResponse | null
  active: number | null
  onSelect: (n: number) => void
}

export function EvidencePanel({ response, active, onSelect }: Props) {
  if (response === null)
    return <Empty text="Ask a question. The claims an answer cites appear here." />
  if (response.citations.length === 0)
    return <Empty text="This answer cites no claims: nothing in the corpus covers the question." />
  const sides = groupBySide(response.citations, response.positions, response.is_conflicted)
  return (
    <div className="space-y-5">
      {response.is_conflicted && (
        <div className="rounded-lg border border-accent/30 bg-accent-soft px-4 py-3 text-sm text-ink">
          Papers take different positions on this question. Both are shown.
        </div>
      )}
      {sides.map((side) => (
        <section key={side.position ?? 'other'}>
          {sides.length > 1 && (
            <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted">
              {side.position ? `Papers holding: ${humanize(side.position)}` : 'Other evidence'}
            </h3>
          )}
          <div className="space-y-2">
            {side.citations.map((c) => (
              <ClaimCard key={c.n} citation={c} active={active === c.n} onSelect={onSelect} />
            ))}
          </div>
        </section>
      ))}
    </div>
  )
}

function ClaimCard({
  citation: c,
  active,
  onSelect,
}: {
  citation: Citation
  active: boolean
  onSelect: (n: number) => void
}) {
  const ref = useRef<HTMLElement>(null)
  useEffect(() => {
    if (active) ref.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
  }, [active])
  const id = c.arxiv_id.replace(/v\d+$/, '')
  return (
    <article
      ref={ref}
      onClick={() => onSelect(c.n)}
      className={`cursor-pointer rounded-lg border bg-card px-4 py-3 transition-shadow ${
        active ? 'border-accent shadow-[0_0_0_2px_var(--color-accent)]' : 'border-line hover:border-accent/50'
      }`}
    >
      <div className="flex gap-3">
        <span className="h-fit rounded bg-accent-soft px-1.5 font-mono text-xs text-accent">{c.n}</span>
        <div className="min-w-0">
          <p className="text-sm leading-relaxed">{c.text}</p>
          <p className="mt-2 text-xs text-muted">
            {c.paper_title} · <span className="font-mono">{c.year}</span> · {c.section} ·{' '}
            <a
              href={`https://arxiv.org/abs/${id}`}
              target="_blank"
              rel="noreferrer"
              onClick={(e) => e.stopPropagation()}
              className="font-mono text-accent hover:underline"
            >
              arXiv:{id}
            </a>
          </p>
        </div>
      </div>
    </article>
  )
}

function Empty({ text }: { text: string }) {
  return <p className="rounded-lg border border-dashed border-line px-4 py-6 text-sm text-muted">{text}</p>
}
