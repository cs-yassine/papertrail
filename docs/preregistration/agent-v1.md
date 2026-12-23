# Pre-registration: eval row agent-v1 (bounded agent, ADR-0006, 0022, 0023)

Written **before** the run. The owner accepted the bar on 2026-12-23. It does not change after
the run.

## What runs
- Command: `make eval-full SYSTEM=agent LABEL=agent-v1`, from main, with a new, empty
  `LLM_CACHE_PATH` so that no earlier reply can be replayed into the row.
- Dataset: the frozen dataset (`evals/dataset.jsonl`, sha256 `852e7c7c…`), 40 items.
- What changed from v05.1: relevance gate, one expansion, hedge route, critique with one
  revision, degraded answers, stance tags on the cards.
- What is unchanged: retrieval settings, `rewrite-v1`, the writer's model and rules, the judge.
- Deadline 600 s per question (30 s when serving).
- **Two daily windows are expected**: ~136 requests on 20b against 100 per day (`docs/costs.md`).
  The second window resumes the same run: same commit, same settings, finished items kept. It
  uses another new, empty `LLM_CACHE_PATH`, so the item the quota interrupted is answered again
  in full and its latency and cost are real.

## Success bar (in counts; every line equals v05.1, so "no worse on anything")
| metric | bar | v05.1 | v05 | baseline |
|---|---|---|---|---|
| false answers | = 0 | 0 | 0 | 0 |
| false refusals | ≤ 3 / 34 answerable | 3 / 34 | 6 / 34 | 3 / 34 |
| conflict surfaced | ≥ 6 / 8 | 6 / 8 | 7 / 8 | 0 / 8 |
| overall correctness | ≥ 0.7375 | 0.7375 | 0.675 | 0.625 |

All four must hold.

## Expected, stated up front
- The gate can only remove cards, so false refusals are the main risk.
- Expansion is the only new source of evidence. hit@5 is read before grading and first-pass
  retrieval is unchanged, so hit@5 should equal v05.1's up to rewrite variation.
- Citation precision is where the gate should help, if it helps.
- More calls per question: higher latency and list-price cost.

## Reporting
- Per-slice deltas against baseline, v05 and v05.1, whatever the result.
- Also reported: degraded answers, system failures (excluded and counted), and
  `items_with_cached_calls`. Latency and cost are quoted only if that count is 0.
