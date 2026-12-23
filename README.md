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
answerer, an eval harness with a frozen 40-item gold set, and a demo UI. Not built yet: the
agent loop with self-critique, a dedicated relevance gate, streaming, deployment
([what's next](#whats-next)).

![Demo: a question about RAG vs long context, answered with citation chips; clicking a chip highlights the cited claim in the evidence panel, grouped by position](docs/screenshots/demo.gif)

| A contested question: both positions, side by side | An out-of-domain question: refused, not an error |
|---|---|
| ![Emergent abilities: answer with citation chips and evidence grouped by position](docs/screenshots/01-emergent-abilities.png) | ![Out-of-domain question answered with "not covered by this corpus"](docs/screenshots/04-out-of-domain.png) |

More: [RAG vs long context](docs/screenshots/02-rag-long-context.png) ·
[CoT faithfulness](docs/screenshots/03-cot-faithfulness.png). All four are from the real
answerer on the real graph.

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

40-item gold set, frozen 2026-12-18 (sha256 `852e7c7c…`). All three systems are committed runs:
[`baseline.json`](evals/results/baseline.json),
[`v05-retrieval.json`](evals/results/v05-retrieval.json),
[`v05.1-retrieval.json`](evals/results/v05.1-retrieval.json). Produced by
`make eval-report LABELS="baseline v05-retrieval v05.1-retrieval"`.

| metric | baseline (naive RAG) | v0.5 (hybrid + stance retrieval) | v0.5.1 (+ query rewriting) |
|---|---|---|---|
| hit@5 | 0.500 | 0.588 | 0.588 |
| citation precision | 0.427 | 0.384 | 0.429 |
| citation recall | 0.441 | 0.493 | 0.551 |
| correctness (judge) | 0.625 | 0.675 | 0.738 |
| correct refusal | 1.000 | 1.000 | 1.000 |
| false answer | 0.000 | 0.000 | 0.000 |
| false refusal | 0.088 | 0.176 | 0.088 |
| conflict surfaced | 0.000 | 0.875 | 0.750 |
| conflict false alarm | 0.031 | 0.094 | 0.125 |
| latency p50 / p95 (s) | 0.62 / 4.24 | 1.00 / 40.55 | not measured (cached) |
| LLM calls per query | 1 | 1 | 2 |
| list-price-equivalent $ per query | 0.00033 | 0.00051 | not measured (cached) |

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
  diagnosed on the gold paraphrase items; settings were chosen on a separate 11-item dev set.

## What didn't work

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
- **Refusal comes from the synthesis call**, not from a dedicated relevance gate. The gate
  arrives with the agent (Phase 8).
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

With 10 papers the answers cover less than the screenshots above; `make ingest N=100`
builds the full corpus over several days of free quota.

## What's next

- **Agent with self-critique** (Phases 7–8): a bounded LangGraph loop — rewrite, plan,
  retrieve, grade, expand, synthesize, critique — with a dedicated relevance gate. It
  replaces the answerer behind the same API and is reported as a new row.
- **Streaming UI** (Phase 9): status events while the agent works, the answer only after
  critique passes.
- **MCP server and tracing** (Phase 10), then **CI eval gate and deployment** on free tiers
  (Phase 11).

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
