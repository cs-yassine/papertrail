# ADR-0012: Extraction stays pinned to MODEL_LARGE; concepts stay folded into the extraction call

**Status:** accepted
**Date:** 2026-12-03
**Phase:** P1

## Context
The P0–P3 plan left two extraction questions to the P1 audit. Which model is pinned? And do
claim concepts (for `(:Claim)-[:ABOUT]->(:Concept)`) come from the extraction call, or from a
separate one? The pre-agreed rule: keep concepts folded in if the with-concepts p95 fits inside
the extraction `max_tokens` and the per-paper budget.

## Decision
- **Pin:** EXTRACTION runs on MODEL_LARGE (`gpt-oss-120b`) only, waits out quota, and never falls back.
  The config validator enforces this (ADR-0014). The audit gave no reason to change it: 0 empty
  completions and 0 parse failures in 20 calls at `low` effort.
- **Concepts stay folded in.** The with-concepts p95 output was 625 tokens, against a
  `max_tokens` of 2000. They cost +13% tokens per paper (1204 → 1361 in+out). A separate
  concepts call would repeat the whole section's input tokens to save ~67 output tokens.

## Consequences
- `ClaimDraft` carries `concepts: list[str]` (1–3) in P2.
- **Watch item for P2:** with concepts, the draft prompt yielded 4.5 claims per paper instead
  of 5.6 (n=10). P2's prompt work checks that concepts do not suppress claims. If they do,
  revisit this ADR.
- At 100 papers this is ≈136K tokens (0.68 of one day's TPD) at the audit's
  one-call-per-paper rate. That is a lower bound until P2 measures its real per-section calls.
