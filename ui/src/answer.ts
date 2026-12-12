// Pure helpers for rendering an answer: citation chips and stance grouping.
import type { Citation } from './api'

export type Segment = { kind: 'text'; text: string } | { kind: 'cite'; n: number }

/** Split answer text into prose and citation chips, for [n] and grouped [n, m, ...] forms.
 * A bracket becomes chips only when every number in it is a real citation; otherwise it stays
 * text, so a chip never points at nothing. */
export function segments(answer: string, cited: ReadonlySet<number>): Segment[] {
  const out: Segment[] = []
  const re = /\[(\d+(?:\s*,\s*\d+)*)\]/g
  let last = 0
  for (const m of answer.matchAll(re)) {
    const ns = m[1].split(',').map((x) => Number(x.trim()))
    if (!ns.every((n) => cited.has(n))) continue
    if (m.index > last) out.push({ kind: 'text', text: answer.slice(last, m.index) })
    for (const n of ns) out.push({ kind: 'cite', n })
    last = m.index + m[0].length
  }
  if (last < answer.length) out.push({ kind: 'text', text: answer.slice(last) })
  return out
}

export interface Side {
  position: string | null // null: evidence from papers taking no position
  citations: Citation[]
}

/** Group citations under the two positions of the conflicted topic, in declared order,
 * then everything else. Without a conflict, one ungrouped list. */
export function groupBySide(
  citations: Citation[],
  positions: Record<string, [string, string]>,
  conflicted: boolean,
): Side[] {
  if (!conflicted) return [{ position: null, citations }]
  const topic = Object.keys(positions).find((t) => {
    const stances = new Set(citations.filter((c) => c.topic === t).map((c) => c.stance))
    return positions[t].every((p) => stances.has(p))
  })
  if (topic === undefined) return [{ position: null, citations }]
  const sides: Side[] = positions[topic].map((p) => ({
    position: p,
    citations: citations.filter((c) => c.topic === topic && c.stance === p),
  }))
  const rest = citations.filter((c) => !(c.topic === topic && positions[topic].includes(c.stance ?? '')))
  if (rest.length) sides.push({ position: null, citations: rest })
  return sides
}

/** 'retrieval_still_helps' -> 'Retrieval still helps' */
export function humanize(id: string): string {
  const s = id.replaceAll('_', ' ')
  return s.charAt(0).toUpperCase() + s.slice(1)
}
