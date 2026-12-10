# ADR-0005: Contradictions are found and stored at write time, not at query time

**Status:** accepted; edge writing off in v0.5 per ADR-0017
**Date:** 2026-12-07
**Phase:** P3a

## Context
Answers must surface disagreement between papers. One option is to detect it per question,
at query time; the other is to adjudicate claim pairs once, at ingest, and store the result as
edges. Query-time detection would put an extra LLM call on every request, against free-tier
rate limits. It would also judge the same pairs again on every question, and its verdicts
could not be reviewed or measured.

## Decision
Claims are linked after ingest (`make link`). Each active claim's top-k most similar claims
from other papers are sent to ADJUDICATE in one call, and the verdict is stored:
`SUPPORTS`/`CONTRADICTS` as typed edges, and every verdict, NEITHER included, in the pair
ledger (ADR-0011). Retrieval reads the stored edges through `retrieval.relations`. It follows
typed edges only, and only between active claims.

## Consequences
- Each pair is paid for once, verdicts can be reviewed by hand (5 + 3 per gate), and the edges
  are reproducible from a snapshot.
- Contradictions outside a claim's top-k are never asked. Recall is bounded by candidate
  generation, which the spike measured and the levers can narrow (ADR-0011).
- A new prompt version does not re-judge old pairs on its own. That needs a new ledger version
  and is a deliberate, costed decision.
- Re-extraction supersedes claims, and edges on superseded claims go stale. They are ignored by
  the active-both-ends rule, not deleted (ADR-0004).
