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
  it('splits grouped citations into one chip each', () => {
    expect(segments('X [2, 6]. Y [1,4]', new Set([1, 2, 4, 6]))).toEqual([
      { kind: 'text', text: 'X ' },
      { kind: 'cite', n: 2 },
      { kind: 'cite', n: 6 },
      { kind: 'text', text: '. Y ' },
      { kind: 'cite', n: 1 },
      { kind: 'cite', n: 4 },
    ])
  })
  it('leaves a group as text when any number in it is not cited', () => {
    expect(segments('X [2, 9]', new Set([2]))).toEqual([{ kind: 'text', text: 'X [2, 9]' }])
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
