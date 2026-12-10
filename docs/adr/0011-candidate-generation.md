# ADR-0011: Candidate generation, the pair ledger, and the linking-cost levers

**Status:** accepted; not run in v0.5 (claim relations off, ADR-0017)
**Date:** 2026-12-07
**Phase:** P3a

## Context
Linking makes one ADJUDICATE call per claim. On the free tier that is days of quota at 100
papers, so the calls must not repeat, must survive a quota stop, and must be sized before the
corpus grows. The spike showed that top-k neighbours are asymmetric: one paper's claim can
list the other's while the reverse does not.

## Decision
- **Candidates:** a claim's neighbours from the `claim_embedding` vector index, filtered as
  follows:
  - other papers only, active only (overfetched by `LINK_OVERFETCH` and post-filtered,
    correction #11);
  - raw cosine ≥ `LINK_MIN_SIM` (Neo4j's score is `(1 + cos)/2` and is converted back);
  - the top `LINK_CANDIDATES_K` by cosine;
  - **then** minus pairs already in the ledger.
- **Every run recomputes candidates for every active claim.** No "anchor done" state is kept,
  so a paper ingested later is still asked about from the older side.
- **Ledger in the graph:** one canonical `ADJUDICATED` edge per unordered pair (lower content
  hash first, corrections #8 and #9). It holds the verdict and a status:
  - `adjudicated`: final;
  - `adjudication_failed`: retried on the next run, never treated as NEITHER.
  Typed edges are written in the same direction and queried undirected.
- **Shown to the model:** candidates in hash order under neutral numbers, never by score.
- **Lever policy:** applied once, at the N=30 checkpoint (`make project-linking`):
  - if projected days exceed `LINK_MAX_PROJECTED_DAYS` (3; owner, D4) at
    `LINK_QUOTA_UTILISATION` (0.8), apply in order L1 (k 5→3; skipped if request-bound),
    L2 (raise `LINK_MIN_SIM` by 0.02, never above `LINK_MIN_SIM_CEILING`), L3 (60 papers);
  - still over after L3 → ask the owner.
- **Ceiling:** it starts at the spike's lowest real-contradiction cosine (0.783) and moves down
  if the N=30 link finds a real pair below it.

## Consequences
- A re-run over an unchanged graph makes no call and writes nothing. Resuming after a quota
  stop is just running it again.
- Subtracting the ledger after the k cut means a claim's pairs beyond its top-k are never
  asked, even after its top-k is exhausted. That is the recall cost of a bounded spend.
- The ledger shares the graph with the typed edges, so readers must name relation types and
  never traverse `ADJUDICATED` (`retrieval.relations` is the one sanctioned reader).
- Which levers fired, with the before/after projections, is recorded in `docs/costs.md` at
  the checkpoint run.
