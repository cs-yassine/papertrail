import { describe, expect, it } from 'vitest'
import type { Citation } from './api'
import { groupBySide, humanize, segments } from './answer'

const c = (n: number, topic: string | null, stance: string | null): Citation => ({
  n, claim_id: `h${n}`, text: 't', paper_title: 'p', year: '2024', arxiv_id: 'a', section: 's',
  topic, stance,
})
const POS: Record<string, [string, string]> = { e: ['real', 'artifact'] }

describe('segments', () => {
  it('turns only real citations into chips', () => {
    expect(segments('A [1] and [7] end', new Set([1]))).toEqual([
      { kind: 'text', text: 'A ' },
      { kind: 'cite', n: 1 },
      { kind: 'text', text: ' and [7] end' },
    ])
  })
})

describe('groupBySide', () => {
  it('groups a conflict under both positions in declared order, rest last', () => {
    const sides = groupBySide([c(1, 'e', 'artifact'), c(2, 'e', 'real'), c(3, 'e', 'neutral')], POS, true)
    expect(sides.map((s) => [s.position, s.citations.map((x) => x.n)])).toEqual([
      ['real', [2]], ['artifact', [1]], [null, [3]],
    ])
  })
  it('does not group when the answer is not conflicted', () => {
    expect(groupBySide([c(1, 'e', 'real')], POS, false)).toHaveLength(1)
  })
})

it('humanizes position ids', () => {
  expect(humanize('retrieval_still_helps')).toBe('Retrieval still helps')
})
