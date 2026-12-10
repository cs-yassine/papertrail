# ADR-0016: Two strengths of disagreement, CONTRADICTS and DISPUTES, defined by one guide

**Status:** accepted; edges not written in v0.5 (ADR-0017)
**Date:** 2026-12-08
**Phase:** P3a

## Context
The owner spot-checked Claude's spike labels (`docs/spike-contradictions.md`). Agreement was
6/13, against a bar of ≥ 11/13. On the owner's labels the pre-registered spike rule is NO-GO:
recall 3 of 12, 3 distinct pairs. The owner's own three passes also disagreed with each other
(4, 3 and 6 out of 13), so the strict rule ("both cannot be true as stated; hedged doubt is
NEITHER") cannot be applied consistently by anyone. It also discards hedged disagreement, which is
how most scientific disagreement is written. Emergence and CoT faithfulness end up with no
conflict at all.

## Decision
The owner chose (D8, 2026-12-08) to add a second relation, **DISPUTES**:
- **DISPUTES:** one claim argues against, questions or substantially qualifies the other's
  finding on the same question, but a hedge or a stated condition lets both stand.
- **CONTRADICTS:** keeps the strict rule.

Both are disagreement. Retrieval follows both, and the product shows both as "papers disagree"
with the strength visible. The definitions live in `docs/labelling-guide.md`, which the owner
owns. The adjudicator prompt (`adjudicate-v2`) quotes them word for word, a unit test keeps the
two identical, and human labelling and reviews use the same text. DISPUTES edges are written like
the other typed edges: one canonical direction, queried undirected.

## Consequences
- The spike's GO no longer stands as recorded. Before any live adjudication, a blind relabel on
  fresh pairs has to pass a bar pre-registered in the guide.
- One more edge type for the ledger, the reader, the snapshot and the review sheets to carry.
  Cheap before linking; it would have meant re-adjudicating after linking at 100 papers.
- More edges, and a softer category that is easier to over-apply. The owner review of linked
  pairs (G5) samples DISPUTES as well as CONTRADICTS.
- Evaluation must say which strength counts. P5 defines "conflict surfaced" over CONTRADICTS
  or DISPUTES pairs, and reports the two separately.
- The spike's metrics stay as they were (strict rule, historical). They are not re-scored under
  the new definitions.

## Amendment (2026-12-10)
The first blind relabel scored 9/12, below the bar of 10. All three misses were "artifact"
claims set against claims that only define or presuppose the phenomenon. The owner added a rule
that only an asserted finding can be disputed or contradicted, and the prompt became
`adjudicate-v3`. A second blind round on new pairs re-tests it against the same bar.

## Amendment (2026-12-10, later): no edges in v0.5
Round 2 (`adjudicate-v3`) scored 6/12. Round 3 (`adjudicate-v4`, the worked examples as
few-shot) was pre-registered as final and scored 4/12. The owner chose not to write
claim-to-claim edges in v0.5 (ADR-0017). DISPUTES stays defined, in the guide and the code, for
a later re-test.
