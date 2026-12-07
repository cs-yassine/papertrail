# ADR-0013: The extraction prompt and model freeze together with the gold set

**Status:** accepted
**Date:** 2026-12-07
**Phase:** P2

## Context
Gold items (P5) are keyed by claim `content_hash` (ADR-0003). Any change to the extraction
prompt or model re-extracts claims under new hashes, which silently orphans gold items and
moves every eval number for reasons that are not retrieval or agent changes (decision (a)2).

## Decision
`EXTRACTION_PROMPT_VERSION` (now `extract-v1`) and the pinned EXTRACTION model freeze when
the gold set freezes in P5. After that, changing either requires an ADR **and** a
`scripts/rekey_gold.py` run mapping every superseded claim to its replacement. Items below
`REKEY_MIN_SIMILARITY` are repaired by hand. Until P5 the stub only proposes, and never writes.

## Consequences
- Eval deltas after P5 measure retrieval and agent changes, not extraction drift.
- Improving extraction after the freeze costs a re-key and a hand repair of unmatched items.
  That is deliberate friction.
- The re-key threshold is a guess until a real re-extraction happens. The dry run prints every
  similarity so it can be checked then.
