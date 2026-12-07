# ADR-0001: The unit of retrieval is the claim, not the chunk

**Status:** accepted
**Date:** 2026-12-07
**Phase:** P2

## Context
PaperTrail answers questions where papers disagree. A text chunk mixes several assertions,
so a `CONTRADICTS` edge between two chunks cannot say *which* statements conflict, and a
citation to a chunk cannot be scored against a gold answer.

## Decision
Ingestion extracts atomic, self-contained claims (`extract-v1`, one LLM call per section chunk)
and stores each as a `(:Claim)` node linked to its `(:Paper)` by `HAS_CLAIM`. Retrieval,
`SUPPORTS`/`CONTRADICTS` edges, citations and gold items all point at claims.

## Consequences
- Contradictions and citations are precise, and citation precision is measurable per claim.
- Extraction costs an LLM call per section chunk (measured in `docs/costs.md`) and can miss or
  distort what a paper says. Only the hand review of sampled claims checks that.
- Context around a claim is lost; the paper's abstract remains on the `Paper` node.
- The spike showed the cost of this: disagreements stated only in hedged or methodological
  terms produce no claim-level contradiction (CoT faithfulness, `docs/spike-contradictions.md`).
