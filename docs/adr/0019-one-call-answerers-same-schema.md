# ADR-0019: Both v0.5 rows are one-call answerers with the same output schema

**Status:** accepted
**Date:** 2026-12-10
**Phase:** P6

## Context
The delta table's first two rows compare naive RAG against the v0.5 answerer. If only v0.5 may
answer "not covered by this corpus", the baseline answers every unanswerable item, so the
refusal rows measure who was *allowed* to refuse, not retrieval. The agent's relevance gate
(P8) does not exist yet.

## Decision
Both systems make one structured SYNTHESIZE call returning `{answer, used_ids, confidence}`,
where confidence is grounded, hedged or refused (owner decision D-a). The baseline's prompt
is minimal; v0.5 adds hybrid + stance retrieval, cards grouped by position, and stance rules:
positions presented side by side, no "X contradicts Y", no "consensus" from paper counts.
`is_conflicted` is never model output; it comes from the cited papers' stances. A failed
synthesis returns an error and is excluded from scoring and counted, never scored as an answer.

## Consequences
The delta isolates retrieval and prompt rules. The cost: refusal in v0.5 is the synthesis
model's judgement over its context, not a dedicated gate, and the README must say so. Prompt
compliance (wording rules) is only tested on the prompt text; the judge's conflict key_points
measure the live behaviour. The two rows share one prompt slot, so a prompt change in either
is a new prompt version and a new row.
