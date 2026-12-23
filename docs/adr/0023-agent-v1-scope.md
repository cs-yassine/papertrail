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
