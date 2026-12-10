# PaperTrail

> **PaperTrail answers questions about AI research with citations to specific
> claims in specific papers, an explicit confidence state, and honest
> refusals — and when papers disagree, it shows you both sides.**

A contradiction-aware GraphRAG research agent over ~300 arXiv papers (cs.CL +
cs.LG) on three contested topics: RAG vs long-context, chain-of-thought
faithfulness, and emergent abilities. Claims — not chunks — are stored in
Neo4j and linked through shared concepts, with the contested paper pairs marked
(see the negative result below for why there are no claim-to-claim edges); a bounded LangGraph
agent retrieves, grades, optionally expands one hop, synthesizes an answer
with citations to specific claims, and states its own confidence honestly,
including refusing when the evidence doesn't support an answer.

**Status: in active development — v0.5 (ingestion + hybrid retrieval +
baseline eval) in progress.** Done so far: the project scaffold (CI with lint,
strict typing, an import-boundary test and a Neo4j integration test) and the
data collection for a contradiction spike on 10 papers. Not built yet: the LLM
layer, ingestion, retrieval, evals and the agent. No result in this README is
claimed until a committed eval run produces it.

## What makes it different

1. **Claims, not chunks.** The retrieval unit is an atomic, self-contained
   claim extracted from a paper, so a citation points at one assertion rather
   than a passage.
2. **Both sides of a contested question.** The corpus is built around pairs of
   papers that disagree, curated by hand. When a question touches one of them,
   claims from both papers are retrieved and shown side by side. (Claim-level
   `CONTRADICTS` edges were the original plan; see the negative result below.)
3. **Evaluation gates every change.** A frozen gold set, deterministic
   citation metrics and a committed naive-RAG baseline; every improvement is
   reported as a measured delta against it, negative results included.

## Design docs

- [`docs/plan-p0-p3.md`](docs/plan-p0-p3.md) — implementation plan for phases 0–3
- [`docs/spike-contradictions.md`](docs/spike-contradictions.md) — the go/no-go
  experiment: does claim extraction + nearest-neighbour search surface real
  contradictions? (NO-GO on the owner's labels; see the negative result below)
- [`docs/costs.md`](docs/costs.md) — free-tier limits as read in the provider
  consoles, and why the system is single-provider
- [`CLAUDE.md`](CLAUDE.md) — the operating manual: non-negotiable rules,
  corrections to the original spec, and the zero-cost constraint

## Non-goals (v1)

- **No auth.** The API is public, read-only, and rate-limited — not a
  multi-tenant product.
- **No tool has side effects.** Nothing the agent does can mutate external
  state, which bounds the blast radius of anything going wrong, including a
  prompt injection in retrieved claim text.
- **Not built to scale past this corpus.** ~100–300 papers, one Neo4j
  instance, free-tier LLM quotas. Throughput is measured, not assumed, and
  the project accepts multi-day ingestion rather than paying for capacity.
- **Zero cost, not "cheap."** See `CLAUDE.md` Rule 0. Every design choice
  that trades latency or manual effort for staying free is deliberate.

## A known limitation, stated plainly, not glossed over

The system runs on **one LLM provider (Groq)** — Google AI Studio's free
tier is unavailable for this project (billing required for any access; see
`docs/costs.md`). This means the eval judge (`qwen/qwen3.8-27b`) and the
answer generators (`gpt-oss-120b`/`gpt-oss-20b`) share a provider. Judge
independence therefore rests on `qwen3.8-27b` being a different vendor and
training lineage from the `gpt-oss` family, not on a different provider
entirely — a real, weaker guarantee than cross-provider independence would
have been. Every eval run asserts generator ≠ judge per item and excludes
any item where a fallback made them the same.

## A negative result: LLM-labelled claim contradictions

The original design linked claims from different papers with LLM-judged
`SUPPORTS` / `CONTRADICTS` edges. Before any edge was written, the judgement
was tested against the project owner on pairs the owner had never seen, with
the pass bar (10 of 12) fixed before labelling:

| Round | Prompt change | Agreement with the owner |
|---|---|---|
| 1 | definitions from a shared labelling guide | 9/12 |
| 2 | + "only an asserted finding can be disputed" | 6/12 |
| 3 (pre-registered as final) | + the owner's worked examples | 4/12 |

Over 35 pairs: 19 agreed. When the model called a disagreement, the owner
agreed 1 time in 7. Each prompt change moved the errors rather than removing
them, and the owner's own labels were not fully consistent either. So v0.5
ships **no claim-to-claim edges**: "papers disagree" comes from the hand-curated
contested pairs instead ([ADR-0017](docs/adr/0017-no-claim-relation-edges-in-v05.md),
[labelling guide](docs/labelling-guide.md)). The adjudicator code stays,
switched off, for a future re-test.

## Development

See `CLAUDE.md` for the full operating manual (non-negotiable rules, the
per-phase workflow, and the free-tier constraints that shape the whole
design). In short:

```
make dev        # install dependencies, set up pre-commit
make check      # ruff + mypy --strict
make test       # unit tests (no network, no docker)
make test-int   # integration tests against dockerized Neo4j
```

Every other `make` target listed in `CLAUDE.md`'s Commands section exists as
a stub in this phase and fails loudly with which phase implements it,
rather than doing nothing silently.
