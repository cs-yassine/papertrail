# ADR-0007: The relevance gate is an LLM judgement, not a similarity cut

**Status:** accepted
**Date:** 2027-01-01
**Phase:** P8

## Context
The agent must refuse a question the corpus does not answer. The cheapest test is a cut on vector
similarity: refuse when the closest claim is too far away. It needs no model call. The gate asks a
small model which retrieved claims are relevant, for one request per question, or two after an
expansion. This records why the gate is worth it, measured on the 36-question dev set
(`docs/evaluation.md`, `make tune-thresholds`, evidence in `docs/reviews/dev_gate_sweep.json`).

## Decision
**Keep `grade-v1`, an LLM judgement of relevance only.** No similarity threshold decides a refusal.

| on dev (20 to answer, 12 to refuse) | false answers | false refusals |
|---|---|---|
| best similarity cut with no false answer (0.893) | 0 | 18 |
| a similarity cut with no false refusal (0.732) | 8 | 0 |
| no gate, the writer alone | 1 | 0 |
| **`grade-v1`, then the writer** | **0** | **3, all by the writer** |

- **Similarity does not separate the groups.** The closest claim scores 0.732 to 0.904 for questions
  to answer and 0.515 to 0.879 for questions to refuse. On-topic traps reach 0.879: they use the
  corpus's own vocabulary, which is what similarity measures.
- **The gate alone refused all 12** and refused none of the 20. It kept 126 of 427 claims, 77 of the
  92 labelled relevant.
- **Without the gate one trap was answered:** the writer turned a claim about automated monitoring
  into a statement about people.
- **A scored gate (`grade-v2`, 0 to 3) did not help.** At 2 and at 3 it left the same writer
  refusals; at 1 it answered the same trap. Each was stopped once it could not win, so it has no
  full counts. It stays in the code, off.
- **A writer prompt that answers from one claim (`agent-synth-v2`) was not adopted.** It saved 1
  false refusal; the rule set beforehand asked for 2.

## Consequences
- One to two extra small-model requests per question, and a gate that can change with its model.
- The gate is not what causes the false refusals: on dev the writer causes all 3, and on gold every
  agent row refuses the same five questions with or without it (ADR-0023).
- **Limits:** one false answer in 12 is thin evidence, though it agrees with the similarity result.
  The writer here was MODEL_SMALL, not the MODEL_LARGE of the eval rows. Who wrote and labelled the
  dev set is in `docs/evaluation.md`.
- The ranges quoted in `CLAUDE.md` (0.827 to 0.911 and 0.798 to 0.855) predate this repository and
  have no run in this repository. The numbers above replace them.
