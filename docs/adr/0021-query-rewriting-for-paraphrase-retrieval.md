# ADR-0021: Rewrite the question into paper vocabulary before retrieval (one 20b call)

**Status:** accepted (dev bar met 2026-12-18; pre-registered gold bar met 2026-12-23)
**Date:** 2026-12-18
**Phase:** P4 follow-up (row v05.1)

## Context
The retrieval-only fix is a pre-registered null: 1/11 dev items get a gold claim into the
context under all 30 configs (ADR-0020). The cause is vocabulary. Lay questions sit far from
the technical claims: dev gold vector ranks run 1…1217, and fulltext finds 7/11, at ranks
2–163. **Honesty note:** the cause was diagnosed on the gold items; everything is tuned on the
dev set only.

## Decision
- A REWRITE call on MODEL_SMALL (`rewrite-v1`, no fallback) restates the question in paper
  vocabulary. `retrieval_rewrite` selects how the rewrite is used:
  - `replace`: both legs search with the rewrite;
  - `add`: four RRF legs, the original and the rewrite;
  - `off`: v0.5 unchanged (the default).
- A rewrite failure falls back to the original query and is recorded. Quota stops propagate.
- **Pre-registered before the dev run.** `make dev-retrieval REWRITE=1` rewrites each dev and
  guard question once with `rewrite-v1`. There is no prompt iteration against the dev set.
- **Adopt only if** the best config:
  1. reaches ≥ 3/11 dev items with gold in context;
  2. passes the conflict guard;
  3. loses no gold on the answerable items of `evals/dev_dataset.jsonl`.
  Otherwise there is no v05.1 row, and the result is written up as a negative.
- **Choice among passing configs:** ADR-0020's rule (most items found → fewest cards → closest
  to current), with a tie between modes going to `add`.

## Result (`make dev-retrieval REWRITE=1`, 2026-12-18, `docs/reviews/dev_retrieval/sweep_rewrite.{json,txt}`)
- **Bar met, at its minimum: 3/11** dev items with gold in context (reference 1/11).
- **Selected:** `add` at leg_k 8 / direct_max 8 / max_docs 12, the v0.5 depths with mean 11.6
  cards. Newly found: dev-para-03 (rank 3) and dev-para-07 (rank 5); dev-para-04 is still rank 1.
- **Checks:** conflict guard ok; the wiring fixture keeps all 4 answerable items.
- **`replace` fails the fixture** in every config: it loses gold the original question finds.
- **REWRITE cost:** 18 calls on gpt-oss-20b, 0 failures, 4,839 in / 1,176 out tokens. Output
  p95 is 92 tokens, so the 2,000 `max_tokens` default has ample headroom (ADR-0010).
- **Caveat:** +2 items on 11 Claude-written dev items is a small, noisy margin. The gold row is
  the real test.

## Gold row (`evals/results/v05.1-retrieval.json`, 2026-12-23, commit `0c132f2`)
All four conditions of `docs/preregistration/v05.1.md` hold: false refusals 3/34, false answers
0, conflict surfaced 6/8 (exactly the bar), correctness 0.7375. Paraphrase hit@5 is unchanged
(0.167). Latency and cost are not usable: 32 of 40 items replayed from cache after a quota stop.

## Consequences
- Two LLM calls per v05 query instead of one, plus the rewrite's latency, on the 20b bucket.
  The v05.1 row reports both.
- The rewrite can add terms the question did not imply. `add` keeps the original-query hits as
  a hedge.
- Retrieval now depends on an LLM call, so the demo path depends on 20b quota.
