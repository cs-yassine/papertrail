import { useEffect, useState } from 'react'

// Stage names come from the server: the agent's node names, plus "queued".
const LABEL: Record<string, string> = {
  queued: 'Waiting for the question before yours',
  rewrite: "Rephrasing the question in the papers' terms",
  retrieve: 'Searching the papers',
  grade: 'Checking which claims are relevant',
  expand: 'Looking for related claims',
  synthesize: 'Writing an answer from the claims',
  critique: 'Checking the answer against its claims',
  revise: 'Rewriting what the claims did not support',
  refuse: 'No answer in these papers',
  degrade: 'Not verified: collecting the closest claims',
}

/** The stages so far, the current one last, and how long the question has been running. */
export function StatusLine({ stages }: { stages: string[] }) {
  const [seconds, setSeconds] = useState(0)
  useEffect(() => {
    const t0 = Date.now()
    const timer = setInterval(() => setSeconds(Math.floor((Date.now() - t0) / 1000)), 250)
    return () => clearInterval(timer)
  }, [])
  const shown = stages.length ? stages : ['']  // nothing heard from the server yet
  return (
    <div role="status" className="rounded-lg border border-line bg-card px-4 py-3 text-sm">
      <ol className="space-y-1">
        {shown.map((s, i) => {
          const current = i === shown.length - 1
          return (
            <li key={i} className={`flex items-baseline gap-2 ${current ? 'text-ink' : 'text-muted'}`}>
              <span aria-hidden className="w-3 font-mono text-xs text-accent">
                {current ? '›' : '✓'}
              </span>
              <span className={current ? 'animate-pulse' : ''}>{LABEL[s] ?? 'Working'}</span>
              {current && (
                <span aria-hidden className="ml-auto font-mono text-[11px] text-muted">
                  {seconds} s
                </span>
              )}
            </li>
          )
        })}
      </ol>
    </div>
  )
}
