# ADR-0020: Fuse deeper than the leg depth; tune the cut on a dev set only

**Status:** accepted: a null result. The split stays as plumbing; ADR-0021 is the fix
**Date:** 2026-12-18
**Phase:** P4 follow-up (row v05.1)

## Context
v05 refused 4 of 6 paraphrase items. The diagnosis (0 LLM calls) found the cause: RRF fused two
leg lists of 8 and then cut the result at 8, so only about the top 4 of each leg survived. Gold
claims at leg rank 7–8 fell to fused rank 14–15 and were cut. Expansion never displaced a
direct hit. Two of the gold claims are out of reach of any retrieval setting (cosine rank 365
and 460). **Honesty note:** the cause was diagnosed on the gold items. The parameters are tuned
on a separate dev set only (`evals/dev_paraphrase.jsonl`).

## Decision
`retrieval_k` becomes `retrieval_leg_k` (hits per leg) and `retrieval_direct_max` (the fused
cut). Stance pinning is unchanged. Values come from `make dev-retrieval` (0 LLM calls).
- **Grid:** leg_k {8, 12, 16} × direct_max {8, 10, 12, 14} × max_docs {12, 14, 16, 18}.
  Only valid configs run: direct_max ≤ 2·leg_k, and max_docs ≥ direct_max + stance_max.
- **Rule, pre-registered before the sweep:**
  1. Reject any config where a conflict-guard question loses a position, or loses a pinned
     stance card relative to the current config.
  2. Then take the most dev items with a gold claim in context.
  3. Then the fewest cards.
  4. Then the config closest to the current one.

## Result (`make dev-retrieval`, 2026-12-18, `docs/reviews/dev_retrieval/sweep_off.json`)
**Null.** All 30 valid configs give a gold claim in context for 1/11 dev items, the same as the
current config, and every config passes the guard. The rule therefore selects the current
config (8 / 8 / 12), and v0.5's retrieval behaviour is unchanged.
- Why: the dev gold claims sit deep in both legs. Exact vector ranks are
  1, 6, 16, 25, 76, 253, 454, 467, 524, 593, 1217. Fulltext finds 7 of 11, at ranks 2–163.
- Rank 8 in one leg fuses to about 16, which is beyond the grid's largest cut of 14.

Option (a), the retrieval-only fix, fails on the dev set. The leg_k / direct_max split stays as
plumbing; its defaults reproduce v0.5 exactly.

## Consequences
- More cards per answer means more input tokens per call and possibly lower citation
  precision; the v05.1 row measures both.
- hit@5 is not expected to move (the rescued claims rank below 5).
- A retrieval-only fix cannot reach items whose claims the embedder places hundreds deep.
- The dev set is 11 items written by Claude Code, so the selection itself is noisy.
