# ADR-0017: No claim-to-claim relation edges in v0.5; contested pairs at paper level

**Status:** accepted (supersedes the edge-writing parts of ADR-0005 and ADR-0016 for v0.5)
**Date:** 2026-12-10
**Phase:** P3a

## Context
The design rested on an LLM labelling claim pairs SUPPORTS / CONTRADICTS (and, from ADR-0016,
DISPUTES). Every attempt to check those labels against the owner failed its pre-registered bar:
- **The spike spot-check:** 6/13. The owner's own three passes also disagreed with each other.
- **The blind relabel** (`docs/labelling-guide.md`), always ≥ 10/12 on three classes:
  - round 1, `adjudicate-v2`: 9/12;
  - round 2, `adjudicate-v3`, after the presupposition rule: 6/12;
  - round 3, `adjudicate-v4`, the owner's worked examples as few-shot: 4/12. This round was
    pre-registered as final.

Overall: 19/35. When the model called a disagreement, the owner agreed 1 time in 7. When the
model called supports, the owner agreed 2 times in 8, and 0 of 6 in rounds 2–3. Each change
moved the errors rather than reducing them.

## Decision
The owner chose (2026-12-10) to ship v0.5 without claim-to-claim relation edges:
- `make link` writes concepts only. The relation pass is off unless
  `LINK_CLAIM_RELATIONS=true` (default false, test-enforced).
- The adjudicator, ledger, prompt and DISPUTES type stay in the code, tested, for a later attempt.
- "Papers disagree" is shown at the paper and topic level, from the owner-curated contested pairs
  in the manifest. That is human knowledge, not a model verdict.

## Consequences
- The headline "contradiction as a first-class claim edge" does not ship in v0.5. The README says
  so and reports the relabel rounds as a negative result.
- Retrieval (P4) cannot expand over SUPPORTS / CONTRADICTS. One-hop expansion goes through
  shared Concepts and the paper-level contested pairs instead.
- The P3 acceptance gates "≥ 15 CONTRADICTS edges" and "≥ 4/5 linked edges correct" (G5) are
  retired. The reason is recorded in `docs/costs.md` and `docs/plan-p0-p3.md`.
- "Conflict surfaced" is still scored as CLAUDE.md defines it, on gold CONTRADICTS pairs keyed
  by `content_hash`. Those pairs are written by hand in P5, so they cannot be drafted from graph
  edges.
- The real cost: the agent cannot point at a specific opposing claim that the graph vouches for.
  It can only show claims from both papers of a contested pair.
- **What would reopen it:** a stronger free model, or a second human labeller who reaches ≥ 10/12
  with the owner first. Either one is a new pre-registered test, not a re-score of these rounds.
