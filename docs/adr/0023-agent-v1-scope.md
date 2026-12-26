# ADR-0023: What agent-v1 contains, and what it leaves out

**Status:** accepted (owner's decisions, 2026-12-23)
**Date:** 2026-12-23
**Phase:** P7

## Context
The spec's graph has more parts than the 120b quota can evaluate in one go. On 2026-12-18 Groq
reported no 120b requests left after 68 calls; the cause is unknown, so the row is planned for
about 68 requests a day.

## Decision
- **CRITIQUE runs on MODEL_SMALL** (`CRITIQUE_MODEL_ROLE=small`), not MODEL_LARGE as in the
  routing table. This keeps the row at 40 to 80 calls on 120b.
- **No PLAN node.** First-pass retrieval is exactly v05.1's, so the row measures the gate, the
  expansion and the critique, not a second retrieval change.
- **The gate and the critique ship working, each with a switch** (`AGENT_GATE`,
  `AGENT_CRITIQUE`). `agent-v1` runs with both on. Tuning, the switched-off rows and ADR-0007
  (why the gate is an LLM judgement) belong to P8.
- **The gate judges relevance only**, in one call for all cards. After an expansion it judges
  only the new cards.
- **Opposite-stance cards are pinned against the gate**, but only while a relevant card holds
  the other position. This covers the cards stance expansion added, and every card of a side the
  gate left empty, however it was found. Pinned cards never count as relevant: if they did,
  nothing could be refused.
- **The writer may still refuse** when cards are relevant but do not answer the question. This
  protects the zero false answers.
- Code checks what code can prove before any critique call: unknown card numbers, no inline
  citation, one side missing when relevant cards hold both.

## Consequences
- The critic is smaller than the writer it checks, and both are `gpt-oss`. It may miss faults
  a stronger or unrelated model would catch.
- One retrieval query per question: questions with several parts get no decomposition.
- A pinned card can bring a claim the gate found irrelevant into the context.
- **Honesty note:** the per-item gold results of the v05.1 row had been read before these
  prompts were written. The prompts were adjusted once, before any gold item was run: the first
  audit (5 non-gold questions, 20b) showed critique reasons that quoted the faulty words without
  saying what was wrong with them.
  One code rule was corrected after the 20b smoke run on 10 gold items: pinning had covered only
  the cards stance expansion added, narrower than the approved plan, and `conflict-emergence-01`
  lost one side to the gate. No prompt or threshold was changed because of a gold item.

## Gold row (`evals/results/agent-v1.json`, 2026-12-25 and 26, commit `d9bfb98`)
**The bar in `docs/preregistration/agent-v1.md` was not met.** False answers 0 and conflict
surfaced 8/8 hold. False refusals 5/34 (bar 3) and correctness 0.6875 (bar 0.7375) do not. There
were no exclusions, no system failures and no cached calls; one answer was degraded.

| slice | correctness v05.1 → agent-v1 | false refusals v05.1 → agent-v1 |
|---|---|---|
| direct (12) | 0.833 → 0.833 | 0 → 1 |
| multi-hop (8) | 0.688 → 0.438 | 2 → 2 |
| conflict (8) | 0.562 → 0.562 | 0 → 0 |
| paraphrase (6) | 0.583 → 0.583 | 1 → 2 |
| unanswerable (6) | 1.000 → 1.000 | - |

Read from the run's stored replies, per question:
- **Refusals:** the gate found nothing relevant for `direct-cot_faithfulness-6882a92a` and
  `paraphrase-03`. The writer refused `paraphrase-01` and both multi-hop items, although the gate
  had passed 1, 5 and 2 cards.
- **`multi_hop-cot_faithfulness-226f0960` (1 → 0):** the critic objected, correctly, that the cited
  claim does not say faithfulness varies with size. The revision then said so explicitly, which
  the judge scored as contradicting the gold answer.
- **`multi_hop-emergent_abilities-05ec94e5` (1 → 0):** the gate and the critic both passed. The
  writer added the opposing equal-scaling position, which the judge scored as a contradiction.
- **`conflict-faith-01` (0.5 → 0):** rejected twice by the critic, so it was degraded. It still
  counts as surfacing the conflict, because the quoted claims come from both sides.
  `conflict-emergence-02` went from 0.5 to 1, so the slice did not move.

The demo default stays `v05`. These are gold items: they explain the row and must not be used to
tune prompts or thresholds. P8 tunes on dev sets.
