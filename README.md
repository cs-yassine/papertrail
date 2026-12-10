# PaperTrail

> **PaperTrail answers questions about AI research with citations to specific
> claims in specific papers — and on contested questions, it shows you both
> sides.**

A GraphRAG research agent over arXiv papers (cs.CL + cs.LG) on three contested
topics: RAG vs long context, chain-of-thought faithfulness, and emergent
abilities. Claims, not chunks, are stored in Neo4j and linked through shared
concepts. A bounded LangGraph agent will retrieve, grade, synthesize an answer
with claim-level citations, and refuse when the evidence doesn't support one.

## Status

**In development — v0.5 (ingestion + hybrid retrieval + baseline eval).**

Built and on `main`:
- **Guarded LLM core:** every call goes through one client with a rate limiter
  that waits instead of retrying, a per-call budget checked before the call,
  typed (Pydantic) outputs, an empty-completion check, and an on-disk cache.
- **Resumable ingestion:** 30 papers, with claims extracted per section by the
  `extract-v2` prompt (the paper's own claims, hedges kept). A re-run skips
  finished work and stops cleanly at the daily free-tier quota.
- **Concepts** linking claims across papers, and a **graph snapshot** that
  round-trips into a fresh database.

Next: scale to 100 papers with curated paper stances → hybrid retrieval →
evals → the naive-RAG baseline (v0.5). No result is claimed here until a
committed eval run produces it.

## What makes it different

1. **Claims, not chunks.** A citation points at one assertion, not a passage.
2. **Both sides of a contested question.** Each topic's positions, and which
   position each paper takes, are **curated by the author**. A question that
   touches one side retrieves the other side too.
3. **Evaluation gates every change**, against a frozen gold set and a
   committed baseline. Negative results are reported, like the one below.

## What didn't work

Linking individual claims with LLM-judged `SUPPORTS` / `CONTRADICTS` edges.
Claim-pair disagreement wasn't a reliable labelling target on this corpus,
even for the author (model–owner agreement 19/35), so disagreement moved to
the curated paper-stance level. Details: [ADR-0017](docs/adr/0017-no-claim-relation-edges-in-v05.md)
and the [labelling guide](docs/labelling-guide.md).

## Known limitations

- **One LLM provider (Groq, free tier).** The eval judge (`qwen/qwen3.8-27b`)
  and the generators (`gpt-oss-120b` / `gpt-oss-20b`) share a provider, so
  judge independence rests on a different model family, not a different
  provider. Evals (Phase 5) assert generator ≠ judge per item. See
  [`docs/costs.md`](docs/costs.md).
- **Zero cost, not "cheap"** ([`CLAUDE.md`](CLAUDE.md) Rule 0): ingestion
  takes days of free quota rather than paid capacity.
- **Read-only, no auth, no tool with side effects**: retrieved claim text is
  treated as untrusted data.

## Development

```
make dev        # install dependencies, set up pre-commit
make check      # ruff + mypy --strict
make test       # unit tests (no network, no docker)
make test-int   # integration tests against dockerized Neo4j
make ingest N=30 · make link · make snapshot-graph
```

The eval, API, UI and demo targets are stubs that fail loudly until their
phase lands. Design docs: [`docs/plan-p0-p3.md`](docs/plan-p0-p3.md),
[`docs/spike-contradictions.md`](docs/spike-contradictions.md),
[`docs/adr/`](docs/adr/), and [`CLAUDE.md`](CLAUDE.md) (the operating manual).
