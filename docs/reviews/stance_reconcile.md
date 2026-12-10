# Paper stances: owner labels vs hidden proposals (Phase 3b, stop B)

**Date:** 2026-12-10 · **Owner labels:** `docs/reviews/stances.csv`, 100 rows, written in the
review workbench.

## How the labels were made
- **Labeller:** the owner labelled all 100 manifest papers blind, from title and abstract,
  against the rules in `data/topics.yaml`.
- **Hidden proposals:** before any label existed, Claude Code wrote its own proposals from title
  and abstract only, each tagged high or low confidence, to `var/stance_proposals.json`.
  - That file is local and gitignored. Its sha256 at write time was
    `146513c11b17324ab5b1771e29163377c1651a6be54cc0a6b23b7340280af123`, and it was unchanged
    at the reveal.
  - The workbench never reads it; a test enforces this.
- **The labels are the owner's.** The proposals were revealed only after all 100 were done, and
  the owner kept every label. **No row changed after the reveal.**

## Agreement
| | Agree | Of |
|---|---|---|
| All papers | 92 | 100 |
| Proposals tagged high confidence | 79 | 82 |
| Papers the owner put on a side (not neutral) | 30 | 33 |

## The 8 disagreements (owner label kept in every case)
| Paper | Owner | Proposal (confidence) |
|---|---|---|
| 2307.03172v3 Lost in the Middle | neutral | retrieval_still_helps (low) |
| 2403.05530v5 Gemini 1.5 | neutral | long_context_suffices (low) |
| 2501.08156v5 Are DeepSeek R1 … More Faithful? | often_unfaithful | largely_faithful (low) |
| 2212.09196v3 Emergent Analogical Reasoning | neutral | real (high) |
| 2404.15758v1 Let's Think Dot by Dot | neutral | often_unfaithful (low) |
| 2304.09960v3 A Latent Space Theory for Emergent Abilities | neutral | real (low) |
| 2503.11926v1 Monitoring Reasoning Models for Misbehavior | largely_faithful | neutral (high) |
| 2308.14508v2 LongBench | long_context_suffices | neutral (high) |

## Papers per position (manifest, all 100)
| Topic | Position A | Position B | Neutral |
|---|---|---|---|
| emergent_abilities | real 6 | measurement_artifact 5 | 18 |
| rag_long_context | retrieval_still_helps 6 | **long_context_suffices 3** | 27 |
| cot_faithfulness | **largely_faithful 2** | often_unfaithful 11 | 22 |

Two positions fall below the planned floor of 4 papers (`STANCE_MIN_PER_POSITION`).
**Owner decision (2026-12-10): accepted for v0.5 as a stated limitation.** Conflict items on
those two sides draw on 2–3 papers, and the README's limitations section must say so.
