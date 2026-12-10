# ADR-0015: extract-v2: extract only the paper's own claims, and keep its hedges

**Status:** accepted
**Date:** 2026-12-07
**Phase:** P3a

## Context
The review of 10 sampled `extract-v1` claims (`docs/reviews/p2_claims.md`) found 2 that restate
*cited* work under the citing paper, and 1 that dropped a hedge. The sharpest case is Lanham's
result stored on Bentham, the paper written to dispute it. Linking would turn such claims into
SUPPORTS/CONTRADICTS edges between the wrong papers. The faithfulness topic already loses its
contradictions to hedged language, so flattening hedges distorts stance the other way.

## Decision
Two rules are added to the extraction prompt, and the version is bumped to `extract-v2` (owner
decision, 2026-12-07, before scaling past 30 papers):
- extract only the paper's own claims, and skip statements it attributes to other work. The
  paper's own position *about* other work still counts;
- keep hedges exactly as written.

**Skip, not tag:** the schema is unchanged. Tagging cited claims would need a schema change and
a retrieval rule, and nothing downstream needs cited claims yet. Re-extraction goes through the
writer's version supersede (ADR-0004, ADR-0013); nothing is deleted.

## Consequences
- Re-extracting the 30 papers costs about one day of the extraction model's quota, done now
  rather than after 100 papers (about three days).
- Fewer claims per paper is expected. A floor (≥ 10, vs 15.8 on v1) and a review bar (≤ 1 of
  10 sampled claims with a cited-work or hedge error) were pre-registered in `docs/costs.md`
  before the run.
- Statements a paper makes only by citing (e.g. background consensus) are no longer in the
  graph. If retrieval later needs them, they come back as tagged claims, not as the citing
  paper's own.

## Amendment (2026-12-08, owner decision, before any v2 claim was written)
A third rule is added to `extract-v2`: keep any condition or scope stated with a finding
(model size, context length, budget, task, setting) exactly as written. DISPUTES (ADR-0016)
turns on stated conditions, and the P2 review already found one claim that "needs context".
The version stays `extract-v2` because no claim had been written under it: the graph held only
`extract-v1` claims when the rule was added. The 9-call v2 audit in `docs/costs.md` measured
the earlier text. The LLM cache is keyed by prompt hash, so none of those responses is reused.
