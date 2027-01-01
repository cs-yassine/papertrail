import { useEffect, useRef, useState } from 'react'
import { ask, AskFailed, engines, type AskResponse, type Engine } from './api'
import { AnswerBubble } from './components/AnswerBubble'
import { EvidencePanel } from './components/EvidencePanel'
import { StatusLine } from './components/StatusLine'

const EXAMPLES = [
  'Are emergent abilities in LLMs real?',
  'Does retrieval still help with long context windows?',
  'Does chain-of-thought reflect how the model actually reasons?',
  'What is the best recipe for sourdough bread?',
]

type Turn =
  | { kind: 'answer'; response: AskResponse }
  | { kind: 'error'; question: string; message: string; requestId: string }

export default function App() {
  const [turns, setTurns] = useState<Turn[]>([])
  const [selected, setSelected] = useState<number | null>(null) // index into turns
  const [active, setActive] = useState<number | null>(null) // citation number
  const [question, setQuestion] = useState('')
  const [asking, setAsking] = useState<{ question: string; stages: string[] } | null>(null)
  const [available, setAvailable] = useState<Engine[]>([])
  const [useAgent, setUseAgent] = useState(false)
  const busy = asking !== null
  // The agent is an opt-in only where it is not already the server's default.
  const agentOptIn = available.includes('agent') && available[0] !== 'agent'

  useEffect(() => {
    void engines().then(setAvailable)
  }, [])

  // Keep the newest question, its stages and then its answer in view.
  const end = useRef<HTMLDivElement>(null)
  useEffect(() => {
    end.current?.scrollIntoView({ block: 'nearest' })
  }, [asking, turns])

  async function submit(q: string) {
    const text = q.trim()
    if (!text || busy) return
    setAsking({ question: text, stages: [] })
    setQuestion('')
    const onStage = (stage: string) =>
      setAsking((a) => a && { ...a, stages: [...a.stages, stage] })
    let turn: Turn
    try {
      turn = { kind: 'answer', response: await ask(text, agentOptIn && useAgent ? 'agent' : null, onStage) }
    } catch (e) {
      const d = e instanceof AskFailed ? e.detail : { message: 'Unexpected error.', request_id: '' }
      turn = { kind: 'error', question: text, message: d.message, requestId: d.request_id }
    }
    // busy blocks a second submit, so turns.length is the new turn's index
    setTurns((t) => [...t, turn])
    setSelected(turns.length)
    setActive(null)
    setAsking(null)
  }

  const current = selected !== null ? turns[selected] : undefined
  const response = current?.kind === 'answer' ? current.response : null
  const fake = turns.some((t) => t.kind === 'answer' && t.response.answerer === 'fake')

  return (
    <div className="flex h-screen flex-col">
      {fake && (
        <div className="bg-ink px-4 py-1.5 text-center font-mono text-xs text-paper">
          FIXTURE ANSWERS: development only, not model output
        </div>
      )}
      <header className="flex items-baseline justify-between border-b border-line px-6 py-4">
        <div>
          <h1 className="text-lg font-semibold">
            Paper<span className="text-accent">Trail</span>
          </h1>
          <p className="text-xs text-muted">
            Answers about AI research, citing specific claims in specific papers. On contested
            questions it shows both sides.
          </p>
        </div>
        <p className="max-w-sm text-right text-[11px] text-muted">
          Topics and paper positions are curated by the author. Answers cite claims extracted from
          the papers.
        </p>
      </header>

      <main className="grid min-h-0 flex-1 grid-cols-1 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <section className="flex min-h-0 flex-col border-r border-line">
          <div className="flex-1 space-y-5 overflow-y-auto px-6 py-5">
            {turns.length === 0 && !busy && (
              <div className="space-y-2">
                <p className="text-sm text-muted">Try one of these:</p>
                {EXAMPLES.map((q) => (
                  <button
                    key={q}
                    type="button"
                    onClick={() => submit(q)}
                    className="block w-full rounded-lg border border-line bg-card px-4 py-2.5 text-left text-sm hover:border-accent"
                  >
                    {q}
                  </button>
                ))}
              </div>
            )}
            {turns.map((t, i) => (
              <div key={i} className="space-y-2" onClick={() => setSelected(i)}>
                <p className="ml-auto w-fit max-w-[85%] rounded-lg bg-accent-soft px-4 py-2 text-sm">
                  {t.kind === 'answer' ? t.response.question : t.question}
                </p>
                {t.kind === 'answer' ? (
                  <div className={selected === i ? '' : 'opacity-70'}>
                    <AnswerBubble
                      response={t.response}
                      active={selected === i ? active : null}
                      onCite={(n) => {
                        setSelected(i)
                        setActive(n)
                      }}
                    />
                  </div>
                ) : (
                  <div className="rounded-lg border border-line bg-card px-4 py-3 text-sm text-muted">
                    {t.message}
                    {t.requestId && <span className="ml-2 font-mono text-[11px]">({t.requestId})</span>}
                  </div>
                )}
              </div>
            ))}
            {asking && (
              <div className="space-y-2">
                <p className="ml-auto w-fit max-w-[85%] rounded-lg bg-accent-soft px-4 py-2 text-sm">
                  {asking.question}
                </p>
                <StatusLine stages={asking.stages} />
              </div>
            )}
            <div ref={end} />
          </div>
          {agentOptIn && (
            <label className="flex items-baseline gap-2 border-t border-line px-6 pt-3 text-xs text-muted">
              <input
                type="checkbox"
                checked={useAgent}
                disabled={busy}
                onChange={(e) => setUseAgent(e.target.checked)}
                className="accent-accent"
              />
              <span>
                <span className="text-ink">Use the agent (experimental).</span> It checks its answer
                before showing it, but is slower and scored lower on our evaluation: correctness
                0.688 against 0.738.
              </span>
            </label>
          )}
          <form
            className={`flex gap-2 px-6 py-4 ${agentOptIn ? '' : 'border-t border-line'}`}
            onSubmit={(e) => {
              e.preventDefault()
              void submit(question)
            }}
          >
            <input
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              maxLength={500}
              placeholder="Ask about RAG vs long context, CoT faithfulness or emergent abilities"
              className="flex-1 rounded-lg border border-line bg-card px-4 py-2 text-sm outline-none focus:border-accent"
            />
            <button
              type="submit"
              disabled={busy || !question.trim()}
              className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white disabled:opacity-40"
            >
              Ask
            </button>
          </form>
        </section>

        <aside className="min-h-0 overflow-y-auto bg-paper px-6 py-5">
          <h2 className="mb-3 text-xs font-semibold uppercase tracking-wide text-muted">Evidence</h2>
          <EvidencePanel response={response} active={active} onSelect={setActive} />
        </aside>
      </main>
    </div>
  )
}
