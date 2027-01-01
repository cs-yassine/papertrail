# PaperTrail

> **Answers questions about AI research with citations to specific claims in specific papers —
> and on contested questions, shows both sides.**

PaperTrail is a GraphRAG research assistant over 100 arXiv papers (cs.CL + cs.LG) on three
contested topics: RAG vs long context, chain-of-thought faithfulness, and emergent abilities.
Papers are broken into atomic claims stored in Neo4j. Retrieval is hybrid (vector + fulltext,
fused with RRF) and expands along shared concepts and across the positions papers take. One
structured LLM call writes the answer, cites claims by number, states its confidence, and
says "not covered by this corpus" when nothing retrieved answers the question.

**Status: v0.5.** Working end to end on a local graph: ingestion, hybrid retrieval, a one-call
answerer, an eval harness with a frozen 40-item gold set, and a demo UI that shows each step while it
works. A bounded agent with a relevance gate and self-critique is built and measured, but it **missed
its success bar**, so the demo uses the one-call answerer by default and offers the agent as a
labelled, experimental switch ([results](#results)). An
[MCP server](#use-it-from-claude-desktop-mcp) offers the same graph to an assistant, and
[tracing](#tracing-optional) is optional. The live app runs locally; there is no hosted version
([why](docs/adr/0024-local-live-app-and-streaming.md)).

![Demo: a question about RAG vs long context, answered with citation chips; clicking a chip highlights the cited claim in the evidence panel, grouped by position](docs/screenshots/demo.gif)

| A contested question: both positions, side by side | An out-of-domain question: refused, not an error |
|---|---|
| ![Emergent abilities: answer with citation chips and evidence grouped by position](docs/screenshots/01-emergent-abilities.png) | ![Out-of-domain question answered with "not covered by this corpus"](docs/screenshots/04-out-of-domain.png) |

More: [RAG vs long context](docs/screenshots/02-rag-long-context.png) ·
[CoT faithfulness](docs/screenshots/03-cot-faithfulness.png). All four are from the real
answerer on the real graph, taken before the step-by-step status was added.

## What makes it different

1. **Claims, not chunks.** The retrieval unit is an atomic claim extracted from a paper
   (1,674 active claims across the 100 papers), so a citation points at one assertion, not a
   passage.
2. **Both sides of a contested question.** Each paper carries a position on its topic
   (e.g. emergent abilities are *real* vs a *measurement artifact*), labelled by the author.
   When retrieval spans both positions, the answer reports each one with its own citations
   and does not pick a winner, and the UI groups the evidence by position.
3. **Evaluation gates every change.** A frozen gold set, deterministic citation metrics, an
   LLM judge for correctness, and a committed naive-RAG baseline. Every system is reported as
   a delta against it, regressions included.

## Results

40-item gold set, frozen 2026-12-18 (sha256 `852e7c7c…`). All four systems are committed runs:
[`baseline.json`](evals/results/baseline.json),
[`v05-retrieval.json`](evals/results/v05-retrieval.json),
[`v05.1-retrieval.json`](evals/results/v05.1-retrieval.json),
[`agent-v1.json`](evals/results/agent-v1.json). Produced by
`make eval-report LABELS="baseline v05-retrieval v05.1-retrieval agent-v1"`.

| metric | baseline (naive RAG) | v0.5 (hybrid + stance retrieval) | v0.5.1 (+ query rewriting) | agent-v1 (+ gate, expansion, critique) |
|---|---|---|---|---|
| hit@5 | 0.500 | 0.588 | 0.588 | 0.588 |
| citation precision | 0.427 | 0.384 | 0.429 | 0.445 |
| citation recall | 0.441 | 0.493 | 0.551 | 0.544 |
| correctness (judge) | 0.625 | 0.675 | 0.738 | 0.688 |
| correct refusal | 1.000 | 1.000 | 1.000 | 1.000 |
| false answer | 0.000 | 0.000 | 0.000 | 0.000 |
| false refusal | 0.088 | 0.176 | 0.088 | 0.147 |
| conflict surfaced | 0.000 | 0.875 | 0.750 | 1.000 |
| conflict false alarm | 0.031 | 0.094 | 0.125 | 0.094 |
| latency p50 / p95 (s) | 0.62 / 4.24 | 1.00 / 40.55 | not measured (cached) | 14.06 / 55.53 |
| LLM calls per query | 1 | 1 | 2 | 4.1 |
| list-price-equivalent $ per query | 0.00033 | 0.00051 | not measured (cached) | 0.00089 |

Latencies were measured during a batch run under the free-tier 8K tokens-per-minute limit
and include rate-limit waiting: in the slowest v0.5 items the model call itself took under
1.2 s and almost all of the rest was waiting for the limiter. The single questions in the
screenshots took 0.9–3.4 s each.

The v0.5.1 run has no usable latency or cost: a first attempt stopped on the free-tier quota,
and the re-run replayed 32 of 40 items from the response cache at zero cost. On the 8 items
with live calls, the mean list-price equivalent was $0.00050, against $0.00046 for the same
items in v0.5.

**Reading it honestly.** The baseline is vector top-8 into one LLM call; v0.5 changes only
retrieval and the prompt, with the same single call. The clear gain is on contested
questions: v0.5 cites both sides in 7 of 8 conflict items (baseline: 0), and conflict-slice
correctness rises from 0.125 to 0.562. Direct questions retrieve better (hit@5 0.750 → 0.917).
The cost of that: **paraphrased questions regress** — correctness 0.583 → 0.250, because
v0.5 refused 4 of 6, and in each of those retrieval found none of the gold claims. It
refuses rather than guessing, so false answers stay at 0, but the false-refusal rate doubles.
Pulling in both positions also raises conflict false alarms (1 → 3 of 32 items) and lowers
citation precision. Per-slice numbers are in the result files; metric definitions are fixed
in [`docs/evaluation.md`](docs/evaluation.md). Real spend is $0: the cost row is the
list-price equivalent of the tokens used, not a bill.

**v0.5.1: query rewriting.** One extra `gpt-oss-20b` call restates the question in the papers'
vocabulary, and retrieval searches with both versions
([ADR-0021](docs/adr/0021-query-rewriting-for-paraphrase-retrieval.md)). The
[success bar](docs/preregistration/v05.1.md) was committed before the run, and **it was met**:
false refusals 3/34 (bar ≤ 4), false answers 0, conflict surfaced 6/8 (bar ≥ 6, no margin),
correctness 0.738 (bar ≥ 0.625). Paraphrase correctness returns to the baseline's level
(0.250 → 0.583) but not above it. What that hides:
- Paraphrase hit@5 is still 0.167: the gold claims are not ranked in the top 5. Two refused
  items became correct answers, one of them by citing a claim that is not in the gold set.
- A third refusal became an answer that scored 0: it says accuracy improves but not by how
  much, which was the question. False refusal counts that as an improvement.
- One conflict item no longer surfaces both sides, and conflict false alarms go from 3 to 4 of 32.
- With one run on 40 items, a change of one or two items is within noise. The cause was
  diagnosed on the gold paraphrase items; settings were chosen on a separate
  11-item dev set, written by Claude Code.

**agent-v1: a bounded agent, and a miss.** The agent adds a relevance gate, one graph expansion,
a hedged route and a critique with one revision
([ADR-0023](docs/adr/0023-agent-v1-scope.md)). Its [success bar](docs/preregistration/agent-v1.md)
was "no worse than v0.5.1 on anything", and **it was not met**: two of four conditions failed.

| condition | bar | agent-v1 | held |
|---|---|---|---|
| false answers | 0 | 0 | yes |
| conflict surfaced | ≥ 6 / 8 | 8 / 8 | yes |
| false refusals | ≤ 3 / 34 | 5 / 34 | **no** |
| correctness | ≥ 0.7375 | 0.6875 | **no** |

- **Better:** every conflict item now cites both sides.
- **Worse:** all of the net correctness loss is in multi-hop questions (0.688 → 0.438, two of 8
  items). The other slices' correctness is unchanged.
- The two new false refusals scored 0 in v0.5.1 as well, so they cost no correctness. Of the five,
  the gate caused two; in the other three the writer refused after the gate had found relevant
  cards.
- The critique can hurt. In one multi-hop item it was right that a claim did not support the
  sentence, but the revision then contradicted the expected answer. In one conflict item it
  rejected the draft twice, and the reader got quoted claims instead of an answer.
- It makes 4.1 calls per question instead of 2, at a list-price equivalent of $0.00089. Latency
  is measured with no cached reply, but includes waiting for a limit of 10 requests a minute.
- This is one run on 40 items, and a change of one or two items is within noise.

**What each part costs: three rows with parts switched off.** Each replays agent-v1's stored
replies, so only the switched part changes; latency and cost are not measured. Each had its own
bar, committed before the run ([critique](docs/preregistration/agent-v1-no-critique.md),
[gate](docs/preregistration/agent-v1-no-gate.md),
[both](docs/preregistration/agent-v1-no-gate-no-critique.md)). **Only the last one was met.**

| | v0.5.1 | agent-v1 | critique off | gate off | both off |
|---|---|---|---|---|---|
| correctness | 0.738 | 0.688 | 0.700 (bar 0.7125) | 0.5375 (bar 0.7375) | 0.738 (bar 0.7250) |
| false answers | 0 | 0 | 0 | 0 | 0 |
| false refusals (of 34) | 3 | 5 | 5 | 5 (bar 3) | 5 |
| conflict surfaced (of 8) | 6 | 8 | 7 | 8 | 6 (bar 6) |
| conflict false alarms (of 32) | 4 | 3 | 2 | 15 | 2 |
| degraded answers | - | 1 | 0 | 14 | 0 |

- The critique roughly breaks even: without it two answers score half a point more and one scores
  half a point less.
- The gate-off row does not isolate the gate. A code rule makes the answer cite both positions when
  the relevant claims hold both, and without the gate every claim counts as relevant. That rule
  caused 11 of the 14 degraded answers. We did not foresee this when setting the bar.
- The both-off row was added after reading the other two, to remove that rule. It scores the same as
  v0.5.1, not better: **on this set the gate and the critique add no correctness.** What they add is
  both sides cited on 8 of 8 conflict items instead of 6.
- Every agent row refuses the same five questions, so the writer refuses them with or without the
  gate. This corrects the split above.
- No row gave a false answer, so six unanswerable questions cannot show whether the gate protects
  against them.
- Files: [`agent-v1-no-critique.json`](evals/results/agent-v1-no-critique.json),
  [`agent-v1-no-gate.json`](evals/results/agent-v1-no-gate.json),
  [`agent-v1-no-gate-no-critique.json`](evals/results/agent-v1-no-gate-no-critique.json).

**Tuning on a dev set: nothing was adopted.** 36 questions outside the gold set, 20 to answer, 12 to
refuse and 4 whose evidence retrieval missed ([how it was made](docs/evaluation.md)). The
[rule](docs/preregistration/dev-gate-tuning.md) was committed first: no false answers, and at least 2
fewer false refusals than today. `gpt-oss-20b` wrote the answers here, not the 120b of the gold rows.

| on the dev set | false answers (of 12) | false refusals (of 20) |
|---|---|---|
| best similarity cut with no false answer, no model call | 0 | 18 |
| no gate, the writer alone | 1 | 0 |
| **today's gate** | **0** | **3**, all by the writer |
| today's gate + a writer prompt that answers from one claim | 0 | 2 |

- **Similarity cannot replace the gate.** On-topic questions with no answer score as high as real
  ones ([ADR-0007](docs/adr/0007-relevance-gate-is-an-llm-judgement.md)).
- **The gate does protect against false answers**, which the gold set was too small to show: without
  it, one trap was answered. That is one case in 12.
- **The false refusals come from the writer, not the gate.** The new writer prompt fixed 1 of 3, short
  of the bar. Scoring claims 0 to 3 instead of yes or no met it at no cut-off.
- **The critique rejected 2 of 18 dev answers twice**, so they were degraded. A stricter revision
  prompt recovered neither.
- So there is no new gold row, and the demo keeps the one-call answerer. Evidence:
  [`dev_gate_sweep.json`](docs/reviews/dev_gate_sweep.json),
  [`dev_gate_critique.json`](docs/reviews/dev_gate_critique.json).

## What didn't work

- **Tuning the agent's gate, writer and revision prompts** (above): six alternatives to today's
  agent, none of which met the rule set beforehand.

- **LLM-judged claim contradictions.** The original design linked claims with
  `SUPPORTS` / `CONTRADICTS` edges judged by an LLM. Tested blind against the author before
  any edge was written, it failed three pre-registered rounds (9/12, 6/12, 4/12 against a
  10/12 bar; 19/35 overall). Claim-pair disagreement was not a reliable labelling target on
  this corpus, even for the author. So v0.5 has no claim-to-claim edges, and disagreement
  lives at the paper-position level instead
  ([ADR-0017](docs/adr/0017-no-claim-relation-edges-in-v05.md),
  [spike](docs/spike-contradictions.md), [labelling guide](docs/labelling-guide.md)). At the
  paper level, the author's blind labels agreed with hidden model proposals on 92 of 100
  papers. That is agreement between two labellers, not accuracy.
- **Paraphrase retrieval** (above): questions worded differently from the source claims miss
  in retrieval for every system (hit@5 0.167). Fusing deeper did nothing on the dev set (1 of 11
  items under all 30 settings, [ADR-0020](docs/adr/0020-fuse-deeper-than-the-leg-depth.md)).
  Query rewriting recovers answers, but not hit@5.

## Limitations

- **Positions are curated by the author.** Every paper's stance was labelled by hand, and
  the corpus was chosen around contested topics. Two positions are thin: *long context
  suffices* has 3 papers and *largely faithful* has 2, so answers for those sides rest on
  few sources.
- **Evidence is grouped by the paper's position, not the claim's.** A side can include a
  definitional claim from a paper holding that position.
- **No hosted demo.** The free model quota is 100 requests a day per model, too little for the public and
  the evals together, so trying it means running it locally.
- **Refusal comes from the synthesis call** in the demo by default, not from a dedicated relevance gate. The
  agent has one, but is not the default because it missed its bar.
- **Extraction can misattribute.** A claim can state a view the paper cites rather than its
  own finding (one known case, in 2409.01666).
- **100 papers, free-tier models.** Generation uses `gpt-oss-120b`, the judge
  `qwen/qwen3.8-27b` (a preview model), all on Groq's free tier. Google AI Studio's free tier
  was unavailable (billing required), so the judge and the generator share a provider.
  Judge independence rests on a different vendor and training lineage, which is weaker than
  a different provider. Every eval asserts generator ≠ judge per item.
- **Gold-set authorship.** The 6 paraphrase items and 4 in-domain traps were written by the
  author. The 12 direct and 8 multi-hop items were drafted by `gpt-oss-20b` from graph claims
  and reviewed by the author (9 of the 30 drafts reused 5 or more consecutive words from
  their source claim). The 8 conflict items and 2 out-of-domain items were written by
  Claude Code and approved by the author.

## Quickstart

Needs [uv](https://docs.astral.sh/uv/), Node (tested on 22), Docker, and a free
[Groq API key](https://console.groq.com/keys). No paid service is involved.

The graph is not in the repo (it holds text extracted from the papers), so the quickstart
builds a small one from the first 10 papers in the manifest. Verified from a clean clone
on 2026-12-18: 10 papers, 168 claims, 34 LLM calls and 56,993 tokens on `gpt-oss-120b`,
about a quarter of one day's free quota for that model. Every LLM response is cached, and
an interrupted run resumes.

```
git clone https://github.com/cs-yassine/papertrail.git
cd papertrail
cp .env.example .env
```

In `.env`, set `GROQ_API_KEY`, and the models from
[`docs/costs.md`](docs/costs.md#chosen-routing):

```
MODEL_LARGE=openai/gpt-oss-120b
MODEL_SMALL=openai/gpt-oss-20b
MODEL_JUDGE=qwen/qwen3.8-27b
MODEL_FALLBACK=qwen/qwen3.8-27b
EMBEDDING_MODEL=BAAI/bge-small-en-v1.5
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=localtestpass123
LLM_LIST_PRICES_PER_MTOK={"openai/gpt-oss-120b": [0.33, 0.71], "openai/gpt-oss-20b": [0.17, 0.36], "qwen/qwen3.8-27b": [0.80, 4.00]}
```

The last line only feeds the list-price-equivalent cost shown in the UI and the eval
reports ($ per million input / output tokens); without it the cost shows as "unpriced".

Then:

```
make dev              # install dependencies
make ingest N=10      # starts Neo4j, fetches and extracts 10 papers
make link             # concepts (no claim-to-claim edges, ADR-0017)
make apply-stances    # the author's paper positions, from the manifest
make demo             # API on :8000, UI on http://localhost:5173
```

The page shows each step as it happens, then the finished answer. `POST /ask` does the same for any
client that accepts `text/event-stream`, and returns plain JSON otherwise. An answer is sent only once
it is final: a draft the agent's critique may still reject never leaves the server.

With 10 papers the answers cover less than the screenshots above; `make ingest N=100`
builds the full corpus over several days of free quota.

## Use it from Claude Desktop (MCP)

A local [MCP](https://modelcontextprotocol.io) server gives an assistant three read-only tools over the
graph you built above:

| Tool | Returns |
|---|---|
| `search_claims(query)` | up to 12 claims, each with its paper and that paper's position |
| `get_paper(arxiv_id)` | one paper and its claims |
| `find_positions(topic)` | both sides of a contested topic: the papers on each side and their claims closest to the question. The author curated the sides |

In Claude Desktop, open Settings → Developer → Edit Config, add this with your own path, and restart the
app. Neo4j must be running (`docker compose up -d neo4j`).

```json
{
  "mcpServers": {
    "papertrail": {
      "command": "uv",
      "args": [
        "--directory", "C:\\path\\to\\papertrail",
        "run", "--no-sync", "python", "-m", "papertrail.mcp_server"
      ]
    }
  }
}
```

- The tools call no language model, so they use no Groq quota. `search_claims` therefore skips the query
  rewriting the demo uses, and its results can differ from the demo's.
- The first search is slow, because it loads the embedding model: 17 s on the author's laptop.
- If the app cannot find `uv`, give its full path as `command`.
- Claim text comes from papers, so every reply marks it as data, not instructions.
- This exact command was tested with the official MCP Python client against the full graph. It has not been
  tried inside Claude Desktop itself yet.

## Tracing (optional)

Set `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` in `.env` to see each question as a tree in
[Langfuse](https://langfuse.com): the question, its stages, and every model call with its model, tokens,
latency, list-price-equivalent cost and prompt version. The free plan needs no card. Set `LANGFUSE_HOST` if
your project is not in the EU region.

- **Off without keys.** Nothing is sent, and Langfuse is not even loaded.
- **Metadata only.** Your question and the answer are sent only with `LANGFUSE_CAPTURE_TEXT=true`. Prompts,
  claim text and keys are never sent.
- **It cannot break an answer.** Sending happens in the background and errors are ignored. Tests cover
  tracing that is off, failing, hanging and never answered.
- The tree was checked with a local stand-in for Langfuse's server, not yet in a real Langfuse project.

Details: [ADR-0025](docs/adr/0025-mcp-tools-and-optional-tracing.md).

## What's next

- **CI eval gate** (Phase 11), and perhaps a static page that replays recorded answers, labelled as
  recorded.

## Development

[`CLAUDE.md`](CLAUDE.md) is the operating manual: non-negotiable rules, corrections to the
original spec, and the zero-cost constraint. Decisions are in [`docs/adr/`](docs/adr/),
free-tier limits and measured token use in [`docs/costs.md`](docs/costs.md).

```
make check      # ruff + mypy --strict
make test       # unit tests (no network, no docker)
make test-int   # integration tests against dockerized Neo4j
make eval-smoke # 10-item stratified smoke slice
```

**Non-goals for v1:** no auth (public, read-only, rate-limited API); no tool with side
effects, which bounds the blast radius of a prompt injection in retrieved claim text; not
built to scale past this corpus; zero cost, not "cheap".
