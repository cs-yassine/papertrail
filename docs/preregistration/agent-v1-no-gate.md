# Pre-registration: eval row agent-v1-no-gate (agent-v1 with the relevance gate switched off)

Written **before** the run. The owner set the bar on 2026-12-26. It does not change after the
run.

## Question
Is the agent better without its relevance gate? With it off, every retrieved card counts as
relevant and only the writer can refuse.

## What runs
- Command: `AGENT_GATE=false make eval-full SYSTEM=agent LABEL=agent-v1-no-gate`, from main.
- Dataset: the frozen dataset (`evals/dataset.jsonl`, sha256 `852e7c7c…`), 40 items.
- The only setting that differs from `agent-v1` is `AGENT_GATE`. Prompts, models, retrieval and
  the judge are unchanged.

## Method: agent-v1's replies are replayed
- `LLM_CACHE_PATH` points to a new file holding a copy of every reply stored by the `agent-v1` run
  (both windows). A call whose model, settings and messages are identical gets the same reply
  again. Any other call goes to the model.
- So the row differs from `agent-v1` only where the switch changes something, not through
  run-to-run variation. It is not an independent second sample of the agent.
- **Checked before the run (2026-12-26):** replaying `agent-v1` with its own settings, in a mode that
  cannot call a model, gave the committed row's answers, citations and scores for all 40 items.
- Latency and list-price cost are **not measurements** and will not be quoted.
- The 40 rewrites are replayed, so first-pass retrieval is the same as `agent-v1`'s. Most writer,
  critique and judge calls are new, because the writer sees more cards.
- Expected new requests: 40 to 50 on 120b, 40 to 50 on 20b, at most 40 on the judge. The limit is
  100 per day per model.

## Success bar (in counts)
| metric | bar | agent-v1 | v05.1 |
|---|---|---|---|
| false answers | = 0 | 0 | 0 |
| false refusals | ≤ 3 / 34 answerable | 5 / 34 | 3 / 34 |
| conflict surfaced | ≥ 6 / 8 | 8 / 8 | 6 / 8 |
| overall correctness | ≥ 0.7375 | 0.6875 | 0.7375 |

All four must hold. This is `agent-v1`'s own bar. If they do, the gate costs more than it
earns on this set.

## Stated up front
- The switch removes more than the gate's filter. With every card relevant, the one expansion never
  runs unless retrieval returns fewer than two cards, and the hedged route is not taken.
- The critique stays on, so this row is not v05.1: it also has stance tags on the cards and one
  possible revision.
- Without the gate, zero false answers rests on the writer alone, as in v05.1.
- `agent-v1`'s per-item results were read before this bar was set (ADR-0023).
- This is one run on 40 items. A change of one or two items is within noise.
- These are gold items. The row measures a part; it is not used to tune prompts or thresholds.

## Reporting
- Per-slice deltas against `agent-v1` and `v05.1-retrieval`, whatever the result.
- Also reported: degraded answers, system failures (excluded and counted) and
  `items_with_cached_calls`.
