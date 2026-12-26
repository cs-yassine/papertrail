# Pre-registration: eval row agent-v1-no-critique (agent-v1 with the critique switched off)

Written **before** the run. The owner set the bar on 2026-12-26. It does not change after the
run.

## Question
Does the critique, with its one revision, earn what it costs? With it off, the first draft is the
answer.

## What runs
- Command: `AGENT_CRITIQUE=false make eval-full SYSTEM=agent LABEL=agent-v1-no-critique`, from main.
- Dataset: the frozen dataset (`evals/dataset.jsonl`, sha256 `852e7c7c…`), 40 items.
- The only setting that differs from `agent-v1` is `AGENT_CRITIQUE`. Prompts, models, retrieval and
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
- **Validity check:** no generator call should be new, so `cached_calls` must equal `llm_calls` for
  every item. If not, the row is reported as an inexact replay. Only judge calls are new, for the
  answers that change.

## Success bar (in counts)
| metric | bar | agent-v1 | v05.1 |
|---|---|---|---|
| false answers | = 0 | 0 | 0 |
| conflict surfaced | ≥ 7 / 8 | 8 / 8 | 6 / 8 |
| overall correctness | ≥ 0.7125 | 0.6875 | 0.7375 |

All three must hold. If they do, the critique costs more than it earns on this
set. 0.7125 is one full question above `agent-v1`.

## Stated up front
- **False refusals are not a condition.** Every refusal happens before the critique, so they stay at
  `agent-v1`'s 5 / 34 by construction.
- At most 8 answers can change: `agent-v1` stored 41 writer replies, and 33 of them are first
  drafts (40 questions, less 7 refused by the gate).
- The critique may also have prevented unsupported statements that correctness does not measure.
  Citation precision is reported next to it for that reason.
- `agent-v1`'s per-item results were read before this bar was set (ADR-0023).
- This is one run on 40 items. A change of one or two items is within noise.
- These are gold items. The row measures a part; it is not used to tune prompts or thresholds.

## Reporting
- Per-slice deltas against `agent-v1` and `v05.1-retrieval`, whatever the result.
- Also reported: degraded answers, system failures (excluded and counted) and
  `items_with_cached_calls`.
