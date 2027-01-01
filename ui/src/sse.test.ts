import { afterEach, describe, expect, it, vi } from 'vitest'
import { ask, AskFailed } from './api'
import { sseEvents, type SseEvent } from './sse'

function stream(...chunks: (string | Uint8Array)[]): ReadableStream<Uint8Array> {
  return new ReadableStream({
    start(c) {
      for (const x of chunks) c.enqueue(typeof x === 'string' ? new TextEncoder().encode(x) : x)
      c.close()
    },
  })
}

async function collect(...chunks: (string | Uint8Array)[]): Promise<SseEvent[]> {
  const out: SseEvent[] = []
  for await (const e of sseEvents(stream(...chunks))) out.push(e)
  return out
}

describe('sseEvents', () => {
  it('joins events split across chunks, even inside a character', async () => {
    const bytes = new TextEncoder().encode('event: status\ndata: {"stage":"é"}\n\n')
    const cut = bytes.indexOf(0xc3) + 1
    expect(await collect(bytes.slice(0, cut), bytes.slice(cut))).toEqual([
      { event: 'status', data: '{"stage":"é"}' },
    ])
  })
  it('reads several events from one chunk and skips keep-alives', async () => {
    const got = await collect('event: a\ndata: 1\n\n: ping\n\nevent: b\ndata: 2\n\n')
    expect(got.map((e) => e.event)).toEqual(['a', 'b'])
  })
  it('drops an event the stream cut off', async () => {
    expect(await collect('event: answer\ndata: {"answer":"half')).toEqual([])
  })
})

describe('ask', () => {
  afterEach(() => vi.unstubAllGlobals())

  function serve(body: string, type = 'text/event-stream', status = 200) {
    const fetch = vi.fn(async () => new Response(body, { status, headers: { 'Content-Type': type } }))
    vi.stubGlobal('fetch', fetch)
    return fetch
  }
  const failure = (p: Promise<unknown>) =>
    p.then(
      () => null,
      (e: unknown) => (e instanceof AskFailed ? e.detail.kind : 'other'),
    )

  it('reports stages in order, then resolves with the answer', async () => {
    const fetch = serve(
      'event: status\ndata: {"stage":"retrieve"}\n\nevent: status\ndata: {"stage":"synthesize"}\n\n' +
        'event: answer\ndata: {"answer":"Yes [1]."}\n\n',
    )
    const stages: string[] = []
    const got = await ask('q', 'agent', (s) => stages.push(s))
    expect(stages).toEqual(['retrieve', 'synthesize'])
    expect(got.answer).toBe('Yes [1].')
    const init = (fetch.mock.calls as unknown as [string, RequestInit][])[0][1]
    expect(JSON.parse(String(init.body))).toEqual({ question: 'q', engine: 'agent' })
  })
  it('fails with the structured error of an error event', async () => {
    serve('event: error\ndata: {"error":{"kind":"quota_exhausted","message":"m","request_id":"r"}}\n\n')
    expect(await failure(ask('q', null, () => {}))).toBe('quota_exhausted')
  })
  it('fails when the stream ends with neither an answer nor an error', async () => {
    serve('event: status\ndata: {"stage":"retrieve"}\n\n')
    expect(await failure(ask('q', null, () => {}))).toBe('interrupted')
  })
  it('fails with the structured error of a refused request', async () => {
    serve('{"error":{"kind":"rate_limited","message":"m","request_id":"r"}}', 'application/json', 429)
    expect(await failure(ask('q', null, () => {}))).toBe('rate_limited')
  })
})
