# ADR-0018: Retrieval expands by concept and opposite paper stance; stance hits are pinned

**Status:** accepted
**Date:** 2026-12-10
**Phase:** P4

## Context
The spec's one-hop expansion followed SUPPORTS/CONTRADICTS edges and always kept CONTRADICTS
neighbours. ADR-0017 removed those edges from v0.5, so "show both sides" needs another route.
Disagreement now lives at paper level, as owner-labelled stances on the contested topics.

## Decision
After vector + fulltext + RRF, `HybridGraphRetriever` adds two capped legs:
- **concept:** up to `RETRIEVAL_CONCEPT_MAX` active claims from *other* papers sharing a Concept
  with the direct hits;
- **stance:** when a direct hit's paper holds one position on a topic, up to
  `RETRIEVAL_STANCE_MAX` claims closest to the query from papers holding the other position.

Stance claims are pinned: `RETRIEVAL_MAX_DOCS` cuts direct and concept hits, never them.
Retrieval never traverses a relation edge or ADJUDICATED; a unit test scans the Cypher.

## Consequences
- Both sides come from the owner's curated labels, not an LLM verdict we could not validate.
  Neutral or unlabelled papers trigger nothing.
- Until stances are written, the stance leg fires only in tests.
- "Opposite" is paper-level. A pinned claim comes from a paper on the other side, but it need
  not contradict the specific hit, and the synthesizer must not say it does.
- The `score` column mixes scales:
  - RRF for direct hits;
  - shared-concept count for concept hits;
  - cosine for stance hits.

  Read it together with `via`. It is never compared across legs.
- Pinning can exceed `RETRIEVAL_MAX_DOCS` when `RETRIEVAL_STANCE_MAX` > max_docs. Both are in
  config and checked together.
