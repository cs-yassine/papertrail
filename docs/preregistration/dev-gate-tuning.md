# Pre-registration: tuning the gate on the dev set

**Date:** 2026-12-28, before any gate or writer ran on `evals/dev_gate.jsonl`.
**Decided by:** Claude Code, on the owner's instruction to finish the phase.

**Data:** the 36 dev questions and their labels (`docs/evaluation.md`). The gold set is not used.
**Command:** `make tune-thresholds`. The writer runs on MODEL_SMALL, because MODEL_LARGE is kept for
eval rows. The critique is off: refusals happen before it.

## Settings compared
1. `grade-v1`: today's gate, relevant or not per claim.
2. Gate off: only the writer can refuse.
3. `grade-v2`: a score from 0 to 3 per claim, kept at or above 1, 2 or 3.
4. A cut on the question's top similarity score, with no model call. Reported at the gate only and
   not eligible: it is the evidence for ADR-0007.

## Rule for the gate
- **False answer:** a trap or off-topic question is answered. **False refusal:** a question whose
  retrieved claims answer it, at least partly, is refused. Answerable questions whose claims were
  not retrieved are reported apart and count for neither.
- Among settings with 0 false answers: fewest false refusals, then fewest requests, then the order
  `grade-v1`, off, `grade-v2` at 2, 1, 3.
- `grade-v1` stays unless the winner has at least 2 fewer false refusals.

## Rule for the writer
- A new writer prompt is tried only if the writer causes at least 2 false refusals under the
  selected gate. At most one new version. It is adopted by the same rule: 0 false answers and at
  least 2 fewer false refusals.

## Rule for the critique and the revision
- Changed only if the dev set, run once with the critique on, shows the fault. At most one new
  version of each prompt.

## What follows
- If anything is adopted, one gold row `agent-v2` with its own pre-registration and `agent-v1`'s
  bar. If nothing is, there is no new gold row and the result is reported as null.

## Amendment, 2026-12-28 (after `grade-v1` ran, before any other setting finished)
`grade-v1`: 0 false answers and 3 false refusals, all by the writer. To save requests, a `grade-v2`
cut now stops once the rule can no longer pick it: at its first false answer, or when it has more
than 1 false refusal. This cannot change which setting is selected; the stopped settings have no
full counts. Gate off still runs in full. The new writer prompt, `agent-synth-v2`, was written
after reading those 3 refusals and before it ran on anything.

## Amendment, 2027-01-01 (after the sweep and one critique run, before `revise-v2` ran)
- **Gate and writer:** the rule kept `grade-v1` and `agent-synth-v1`. Nothing was adopted.
- **Critique run:** of 18 answers, 4 were revised and 2 of those were rejected again and degraded.
  One revision replaced an unsupported claim with a statement that the papers do not claim it. The
  gold row showed the same fault (ADR-0023), which was known when this was read.
- **`revise-v2`** may only remove or soften, never state an absence. The critique prompt is
  unchanged. The original rule gave no bar for a revision prompt, so it is set here, with the same
  margin of 2: adopted only if both degraded answers are recovered, no other answer degrades, and no
  revised answer states an absence as its repair.

## Outcome, 2027-01-01
`revise-v2` recovered neither degraded answer and repeated the stated absence, so it was not adopted.
No setting or prompt changed, and there is no `agent-v2` row.
