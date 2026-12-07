# ADR-0004: Claims are never deleted; re-extraction supersedes them

**Status:** accepted
**Date:** 2026-12-07
**Phase:** P2

## Context
Changing the extraction prompt re-extracts papers and produces new claims. Deleting the old
ones would destroy the history gold items and contradiction edges point at, and would make
a bad prompt change unrecoverable.

## Decision
Every claim has `status` (`active` | `superseded`) and `extraction_prompt_version`. When a
paper is written under a new version, its claims are MERGEd and stamped with that version,
and then only claims **not** stamped with it are marked `superseded`, in the same transaction.
A claim whose text did not change is the same node (same hash), so it stays `active`. Nothing
is ever deleted.

## Consequences
- Supersede is keyed on prompt version, not on write order, so a surviving claim can never be
  superseded by mistake (integration test: v1 → v2 with one unchanged claim).
- Every reader must filter `status='active'`. P4 puts that filter in one place in the retriever.
- The graph grows with each prompt version. That is acceptable at ~100 papers.
