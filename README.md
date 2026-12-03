# PaperTrail

> **PaperTrail answers questions about AI research with citations to specific
> claims in specific papers, an explicit confidence state, and honest
> refusals — and when papers disagree, it shows you both sides.**

A contradiction-aware GraphRAG research agent over ~300 arXiv papers (cs.CL +
cs.LG) on three contested topics: RAG vs long-context, chain-of-thought
faithfulness, and emergent abilities. Claims — not chunks — are stored in
Neo4j with `SUPPORTS`/`CONTRADICTS` edges between papers; a bounded LangGraph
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
2. **Contradiction as a first-class edge.** Claims from different papers are
   linked `SUPPORTS` or `CONTRADICTS` at ingestion; at query time the opposing
   side is always pulled into context and shown to the user.
3. **Evaluation gates every change.** A frozen gold set, deterministic
   citation metrics and a committed naive-RAG baseline; every improvement is
   reported as a measured delta against it, negative results included.

## Design docs

- [`docs/plan-p0-p3.md`](docs/plan-p0-p3.md) — implementation plan for phases 0–3
- [`docs/spike-contradictions.md`](docs/spike-contradictions.md) — the go/no-go
  experiment: does claim extraction + nearest-neighbour search surface real
  contradictions? (data collected; verdict pending hand-labelling)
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
