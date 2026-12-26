# Pre-registration: eval row agent-v1-no-gate-no-critique (gate and critique both off)

Written **before** the run, but **after** the two single-switch rows were read. It is a follow-up,
not part of the original plan. The owner set the bar on 2026-12-26. It does not change after the
run.

## Why a follow-up
`agent-v1-no-gate` did not isolate the gate. With every card counted as relevant, the code rule that
both positions must be cited fired on ordinary questions, and it caused 11 of the 14 degraded
answers (ADR-0023). That rule runs inside the critique step, so switching the critique off as well
removes it.

## Question
What is the gate's filter worth? This row and `agent-v1-no-critique` differ only by `AGENT_GATE`.

## What runs
- Command: `AGENT_GATE=false AGENT_CRITIQUE=false make eval-full SYSTEM=agent
  LABEL=agent-v1-no-gate-no-critique`, from main.
- Dataset: the frozen dataset (`evals/dataset.jsonl`, sha256 `852e7c7c…`), 40 items.
- Prompts, models, retrieval and the judge are unchanged.

## Method: agent-v1-no-gate's replies are replayed
- `LLM_CACHE_PATH` points to a new file holding a copy of every reply available to the
  `agent-v1-no-gate` run. Its first drafts become this row's answers.
- **Validity check:** no generator call should be new, so `cached_calls` must equal `llm_calls` for
  every item. If not, the row is reported as an inexact replay.
- Only judge calls are new: at most 17, for the answers whose first draft was not already judged.
- Latency and list-price cost are **not measurements** and will not be quoted.

## Success bar (in counts)
| metric | bar | critique off | agent-v1 | v05.1 |
|---|---|---|---|---|
| conflict surfaced | ≥ 6 / 8 | 7 / 8 | 8 / 8 | 6 / 8 |
| overall correctness | ≥ 0.7250 | 0.7000 | 0.6875 | 0.7375 |

Both must hold. If they do, the gate's filter costs more than it earns on this set. 0.7250 is one
full question above `agent-v1-no-critique`.

## Stated up front
- **False answers (0) and false refusals (5 / 34) are already known**, so they are not conditions.
  Every refusal happens before the critique, and these are `agent-v1-no-gate`'s drafts.
- The gate switch also removes the expansion and the hedged route, so the comparison is with the
  gate and what depends on it.
- The per-item scores of all earlier rows were read before this bar was set, including those of the
  12 first drafts that `agent-v1-no-gate` accepted. The other first drafts were not read or judged.
- This is one run on 40 items. A change of one or two items is within noise.
- These are gold items. The row measures a part; it is not used to tune prompts or thresholds.

## Reporting
- Per-slice deltas against `agent-v1-no-critique`, `agent-v1` and `v05.1-retrieval`, whatever the
  result.
- Also reported: system failures (excluded and counted) and `items_with_cached_calls`.
