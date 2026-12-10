# Phase 0.5 — Contradiction spike

> Go/no-go experiment for whether claim-level extraction + top-5 cosine candidate generation surfaces real contradictions. Throwaway code lives in `spike/` (gitignored); this file and its conclusion are the only committed output. The project owner draws the go/no-go conclusion by hand-labelling pairs below — this file does not.

## Paper list

| ArXiv ID | Resolved title | Topic | Required pair? | Sections extracted |
|---|---|---|---|---|
| [2206.07682v2](https://arxiv.org/abs/2206.07682v2) | Emergent Abilities of Large Language Models | emergent_abilities | yes (emergence) | abstract, introduction, conclusion |
| [2304.15004v2](https://arxiv.org/abs/2304.15004v2) | Are Emergent Abilities of Large Language Models a Mirage? | emergent_abilities | yes (emergence) | abstract, introduction, conclusion |
| [2206.04615v3](https://arxiv.org/abs/2206.04615v3) | Beyond the Imitation Game: Quantifying and extrapolating the capabilities of language models | emergent_abilities | no (distractor) | abstract, introduction, conclusion |
| [2203.15556v1](https://arxiv.org/abs/2203.15556v1) | Training Compute-Optimal Large Language Models | emergent_abilities | no (distractor) | abstract, introduction, conclusion |
| [2001.08361v1](https://arxiv.org/abs/2001.08361v1) | Scaling Laws for Neural Language Models | emergent_abilities | no (distractor) | abstract, introduction |
| [2201.11903v6](https://arxiv.org/abs/2201.11903v6) | Chain-of-Thought Prompting Elicits Reasoning in Large Language Models | cot_faithfulness | no (distractor) | abstract, introduction, conclusion |
| [2305.04388v2](https://arxiv.org/abs/2305.04388v2) | Language Models Don't Always Say What They Think: Unfaithful Explanations in Chain-of-Thought Prompting | cot_faithfulness | no (distractor) | abstract, introduction, conclusion |
| [2307.13702v1](https://arxiv.org/abs/2307.13702v1) | Measuring Faithfulness in Chain-of-Thought Reasoning | cot_faithfulness | yes (faithfulness) | abstract, introduction, conclusion |
| [2402.14897v3](https://arxiv.org/abs/2402.14897v3) | Chain-of-Thought Unfaithfulness as Disguised Accuracy | cot_faithfulness | yes (faithfulness) | abstract, introduction, conclusion |
| [2205.11916v4](https://arxiv.org/abs/2205.11916v4) | Large Language Models are Zero-Shot Reasoners | cot_faithfulness | no (distractor) | abstract, introduction, conclusion |
| [2203.11171v4](https://arxiv.org/abs/2203.11171v4) | Self-Consistency Improves Chain of Thought Reasoning in Language Models | cot_faithfulness | no (distractor) | abstract, introduction, conclusion |
| [2310.03025v2](https://arxiv.org/abs/2310.03025v2) | Retrieval meets Long Context Large Language Models | rag_long_context | yes (rag_vs_lc) | abstract, introduction, conclusion |
| [2407.16833v2](https://arxiv.org/abs/2407.16833v2) | Retrieval Augmented Generation or Long-Context LLMs? A Comprehensive Study and Hybrid Approach | rag_long_context | yes (rag_vs_lc) | abstract, introduction, conclusion |

## Go / no-go thresholds — fixed 2026-12-07, before any label

Decided by the project owner (the values proposed in `docs/plan-p0-p3.md`) and committed **before a single pair was labelled**, so the verdict is a test rather than a post-hoc reading of the data. Do not change them after labelling starts.

- **GO** if **≥ 8 of ~12 expected-counterpart anchors** have a real contradiction (labelled CONTRADICTS) in their own top-5, **and** **≥ 5 distinct real CONTRADICTS pairs** are labelled.
- **NO-GO, low recall:** redesign candidate generation (concept-bucketed candidates or a second fulltext leg) before P2 locks the schema.
- **NO-GO, recall fine but few real contradictions:** a corpus/section problem. Widen the sections or revisit the topics before P2.

Recall is scored **one-way**: the real counterpart is in the anchor's *own* top-5. `scripts/spike_metrics.py` also prints recall under a symmetric union of both directions as evidence for the candidate-generation design (see the `faithfulness` pair below); it does not change the threshold.

**Known bias (RAG vs long-context pair):** the `rag_vs_lc` pair was added on its own, without same-topic distractor papers, so its claims compete for top-5 slots only with off-topic claims. Its recall is optimistic.

## How to label

`docs/spike-labels.csv` has one row per (claim, top-5 neighbour): 1140 rows. Fill in two columns and nothing else:

- `role`, on all five rows of each claim you pick as an anchor: `counterpart` (~12, where you expect an opposing claim in the partner paper) or `control` (~8, where you expect none). Leave every other claim's rows blank.
- `label`, on each anchor row: `CONTRADICTS`, `SUPPORTS` or `NEITHER`.

Then run `uv run python scripts/spike_metrics.py` and paste its output into the Verdict section. The script prints the numbers next to the thresholds; it does not write the verdict.

## Verdict

**Round 1 — NO-GO, fix extraction.** Decided by the project owner on 2026-12-07, on Claude's labels (next section), not hand labels. Recall was 6 of 12 against the ≥ 8 threshold (distinct pairs 6 met the ≥ 5). The owner read the miss as an extraction-coverage problem: the faithfulness pair found 0 of 4 because the abstract + conclusion of Wei et al. yields no faithfulness claim to contradict. The fix tested in round 2 is the section coverage P2 already plans (abstract, introduction, conclusion, one extraction call per section), applied to **all** papers, with the same thresholds and metric definitions.

**Round 2 — NO-GO, fix faithfulness.** Decided by the project owner on 2026-12-07, on Claude's labels. Both thresholds were met at the minimum, but `faithfulness` stayed at 0 of 4. Wei et al.'s full text was then checked: its only faithfulness statement (Section 2, "an interpretable window" into model behaviour) is hedged in the same sentence, and its Discussion leaves whether the model is "actually reasoning" as an open question. Under the labelling rule, Wei vs Turpin cannot be a CONTRADICTS pair at any section coverage. The owner chose to swap the faithfulness pair to Lanham et al. (2307.13702) vs Bentham et al. (2402.14897, *Chain-of-Thought Unfaithfulness as Disguised Accuracy*), whose abstracts disagree about Lanham's faithfulness metric. Wei and Turpin stay as same-topic distractors. Thresholds, metric definitions, section coverage and the labelling rule are unchanged.

**Round 3 — GO, with the faithfulness gap documented.** Decided by the project owner on 2026-12-07, on Claude's labels (round 3 section), not hand labels. Both thresholds are met at the minimum: recall 8 of 12 (≥ 8) and 10 distinct pairs (≥ 5), with 0 of 8 controls showing a CONTRADICTS row. Claim-level CONTRADICTS edges with top-5 embedding candidates work for `emergence` (4 of 4) and `rag_vs_lc` (4 of 4). Phase 2 proceeds on this design: abstract, introduction and conclusion, one extraction call per section; the labelling rule is unchanged.

**The gap, carried forward as a known limitation:**

- **CoT faithfulness yields no CONTRADICTS edges.** 0 of 4 in all three rounds, across two pairs. With Wei vs Turpin, Wei never asserts faithfulness. With Lanham vs Bentham, retrieval finds the counterpart claims, but the disagreement is hedged or methodological, which the rule labels NEITHER. Questions about this topic should not expect conflict surfacing; the gold set's conflict items must come from the other topics, or count as known misses.
- **The margin is zero.** One judgement-call row (`2304.15004v2::12` vs `2206.07682v2::12`) decides 8 vs 7.
- **The evidence is model labels.** Hand labels on `docs/spike-labels.csv` remain open and would strengthen or overturn this.
- **`rag_vs_lc` has no distractors**, so its recall is optimistic (see the known-bias note).
- These belong in the README's limitations section when it is written. A separate edge type for methodological challenges was considered and not adopted.

**Owner spot-check of Claude's round-3 labels (2026-12-08): owner agreement 6/13 on the third and last pass. The bar was at least 11/13, so the check fails.** The sheet is `docs/reviews/spike_spot_check.md`, with the 10 distinct pairs Claude labelled CONTRADICTS and 3 random Lanham–Bentham NEITHER pairs. The sheet was shuffled with Claude's labels hidden. Its intro did say which kinds of pair it held.
- **The three passes:** 4/13 (rushed, by the owner's own account), 3/13, then 6/13. Passes 2 and 3 were made after the owner had seen earlier results and Claude's comments on specific rows, so they are not blind.
- **Third pass:** the owner confirms 3 CONTRADICTS pairs, all `rag_vs_lc`: `2310.03025v2::0` vs `2407.16833v2::14`, `2310.03025v2::11` vs `2407.16833v2::14`, and `2310.03025v2::11` vs `2407.16833v2::8`.
  - All 5 `emergence` pairs are NEITHER, the deciding row included.
  - All 3 NEITHER controls agree.
- **The emergence disagreement is Claude's error under the rule as written.** Three of the five emergence pairs (rows 3, 6, 11) pair Wei et al. with hedged claims from Schaeffer et al. ("hypothesize", "suggests ... may not"). The rule labels hedged doubt NEITHER.
- **The round-3 thresholds on the owner's labels:** recall 3 of 12 (≥ 8 needed) and 3 distinct pairs (≥ 5 needed), so both fail. `emergence` is 0 of 4, `rag_vs_lc` 3 of 4 and `faithfulness` 0 of 4.
- **The owner's three passes also disagree with each other** (4, 3 and 6 of 13). So the strict rule cannot be applied consistently, by a human or a model.

**Outcome (owner decision, 2026-12-08): on the owner's labels, the pre-registered rule gives NO-GO for the strict CONTRADICTS-only design. The design is revised rather than overridden.**
- An earlier note in this file said "proceed, limits documented". That note is withdrawn: it would have read as a GO, when the pre-registered rule says NO-GO.
- **The revision (ADR-0016):**
  - a second, weaker relation, DISPUTES (hedged or conditional opposition on the same question), next to the strict CONTRADICTS;
  - both relations defined in one owner-owned guide, `docs/labelling-guide.md`;
  - the adjudicator prompt (`adjudicate-v2`) quotes the guide word for word.
- **Before any live adjudication:** a blind relabel on fresh pairs the owner has never seen must pass the bar written in the guide. The bar is confirmed by the owner before labelling.
- The README's limitations section must say this: the round-3 GO rested on model labels; the owner's check did not confirm them; and the definition was then revised and re-tested.

**Final outcome (owner decision, 2026-12-10, ADR-0017): no claim-to-claim edges in v0.5.**
- The revised definition was re-tested in three pre-registered blind relabel rounds
  (`docs/labelling-guide.md`): 9/12, 6/12 and 4/12, against a bar of 10/12. Round 3 was
  pre-registered as final.
- Across the rounds, the owner and the model agree on 19/35.
- When the model called a disagreement, the owner agreed 1 time in 7.
- This experiment's answer is therefore a negative result: on this corpus, an LLM did not label
  claim-pair relations consistently enough with a human to ship them as graph edges.

## Round 1 — Claude's labels, model labels, NOT the owner's (2026-12-07)

Round 1 extracted from abstract + conclusion in one call per paper. Its full claim and neighbour tables are in git at commit `4458aa5` (this file); its labels are in `docs/spike-labels-claude-round1.csv`, keyed to round-1 claim IDs, which round 2 reassigns.

At the owner's request, Claude (`claude-opus-5-5`) labelled a set of anchors in `docs/spike-labels-claude-round1.csv`. **These are model labels.** A verdict built on them rests on an LLM grading an LLM pipeline, which is weaker evidence than human labels, and any write-up has to say so. `docs/spike-labels.csv` is still blank, so the owner can label independently and the two sets can be compared.

Procedure, in this order: (1) thresholds committed (above); (2) 12 counterpart and 8 control anchors chosen **from the claim texts alone, before any top-5 list was viewed**, with the expected counterpart written down per anchor; (3) the anchors' 100 rows labelled under a strict rule. CONTRADICTS only if both claims cannot be true as stated; restating another paper's claim, or a hedged doubt, is NEITHER. Each non-NEITHER row carries a one-line note in the `note` column.

`uv run python scripts/spike_metrics.py --labels docs/spike-labels-claude-round1.csv`:

```
Anchors labelled: 12 counterpart, 8 control (CONTRADICTS 9, NEITHER 84, SUPPORTS 7 rows)
Recall, one-way (the threshold's definition): 6 of 12 counterpart anchors
Recall, symmetric union (evidence only): 7 of 12
Distinct real CONTRADICTS pairs: 6
Best rank of the counterpart, per one-way hit: rank 1: 1, rank 2: 2, rank 3: 2, rank 5: 1
Lowest cosine of a CONTRADICTS row: 0.715
Controls with a CONTRADICTS row: 0 of 8
```

Against the thresholds, recall (6 of 12) is **below** the ≥ 8 needed and distinct pairs (6) **meet** the ≥ 5. Per pair (counterpart anchors with a one-way hit): `emergence` 3 of 4, `rag_vs_lc` 3 of 4, `faithfulness` **0 of 4**.

**What the faithfulness miss looks like:** only 1 of its 4 anchors has any partner-paper claim in its top-5, and that row is not a contradiction. Wei et al.'s extracted claims are all about CoT *improving performance*; none says CoT explanations are faithful. Turpin et al.'s unfaithfulness claims therefore have nothing on the Wei side to contradict. The paper's interpretability claim is not in the abstract + conclusion the spike extracted from. This points at extraction coverage (which sections are read) as much as at candidate generation. The owner weighs this when choosing between the two NO-GO branches, or decides GO anyway.

## Round 2 — Claude's labels, model labels, NOT the owner's (2026-12-07)

Same procedure and labelling rule as round 1, on round-2 claims: 12 counterpart anchors (4 per contested pair) and 8 controls, chosen from the claim texts before any top-5 list was viewed (`spike/claude_anchors_round2.json`, gitignored, records the expected counterpart per anchor). Labels: `docs/spike-labels-claude-round2.csv`.

`uv run python scripts/spike_metrics.py --labels docs/spike-labels-claude-round2.csv`:

```
Anchors labelled: 12 counterpart, 8 control (CONTRADICTS 13, NEITHER 78, SUPPORTS 9 rows)
Recall, one-way (the threshold's definition): 8 of 12 counterpart anchors
Recall, symmetric union (evidence only): 8 of 12
Distinct real CONTRADICTS pairs: 10
Best rank of the counterpart, per one-way hit: rank 1: 2, rank 2: 5, rank 3: 1
Lowest cosine of a CONTRADICTS row: 0.783
Controls with a CONTRADICTS row: 0 of 8
```

Per pair (counterpart anchors with a one-way hit): `emergence` **4 of 4**, `rag_vs_lc` **4 of 4**, `faithfulness` **0 of 4**.

**Read these numbers with three caveats:**

1. **The threshold is met with zero margin.** Recall is exactly 8. One label decides it: `2304.15004v2::12` (emergence is metric-dependent, not intrinsic) vs `2206.07682v2::12` (emergent abilities are a recently discovered consequence of scaling) is labelled CONTRADICTS as a direct assertion. Round 1 labelled a *conditional* Wei claim ("the existence of emergent abilities implies…") NEITHER. Read that one row as NEITHER and recall is 7 of 12.
2. **The fix did not fix what it targeted.** Wider sections lifted `emergence` (3→4 of 4) and `rag_vs_lc` (3→4 of 4), but `faithfulness` stays at 0 of 4. Even with the introduction, Wei et al.'s extracted claims are all about CoT *performance*; no claim says CoT explanations are faithful. The disagreement between the two papers lives in Wei et al.'s body text, not in its abstract, introduction or conclusion, so this section coverage cannot produce the edge. Turpin et al.'s unfaithfulness claims do find *supporting* neighbours in Lanham et al.
3. **Model labels.** Everything here is an LLM grading an LLM pipeline. Hand labels by the owner on `docs/spike-labels.csv` would be stronger evidence and would also show how far Claude's labels can be trusted.

## Round 3 — Claude's labels, model labels, NOT the owner's (2026-12-07)

Round 3 adds one paper (Bentham et al., 3 extraction calls) and makes Lanham vs Bentham the `faithfulness` pair. Every other extraction is a cache hit, so the other papers' claim IDs and texts are identical to round 2. The 8 `emergence` and `rag_vs_lc` counterpart anchors and the 8 controls are carried over, and none of their top-5 lists changed, so their round-2 labels are reused as they are. The 4 new `faithfulness` anchors (Lanham ::4, ::17; Bentham ::5, ::18) were chosen from the two papers' claim texts before any top-5 list was viewed (`spike/claude_anchors_round3.json`, gitignored). Labels: `docs/spike-labels-claude-round3.csv`, same rule as rounds 1 and 2.

`uv run python scripts/spike_metrics.py --labels docs/spike-labels-claude-round3.csv`:

```
Anchors labelled: 12 counterpart, 8 control (CONTRADICTS 13, NEITHER 84, SUPPORTS 3 rows)
Recall, one-way (the threshold's definition): 8 of 12 counterpart anchors
Recall, symmetric union (evidence only): 8 of 12
Distinct real CONTRADICTS pairs: 10
Best rank of the counterpart, per one-way hit: rank 1: 2, rank 2: 5, rank 3: 1
Lowest cosine of a CONTRADICTS row: 0.783
Controls with a CONTRADICTS row: 0 of 8
```

Per pair: `emergence` **4 of 4**, `rag_vs_lc` **4 of 4**, `faithfulness` **0 of 4**. The same zero-margin caveat as round 2 applies (one judgement-call row decides 8 vs 7).

**Retrieval worked; the labelling rule is what fails.** Every new faithfulness anchor finds the other paper's matching claim in its top-5: Bentham ::18 has five Lanham claims as its five neighbours, and Lanham ::4 ranks Bentham ::18 second. The rows are NEITHER because the disagreement is stated in hedged, statistical language that the rule ("both cannot be true as stated") does not count:

- Lanham ::4 "larger models *tend to* produce less faithful reasoning" vs Bentham ::18 "higher accuracy does *not automatically* mean less faithful": both can hold.
- Lanham ::9 "smaller models *often* more faithful" vs Bentham ::18: both can hold.
- Bentham ::5 "the correlation *calls into question* the metric's validity" vs Lanham ::19 (introduces the metrics): a hedged doubt.
- Bentham ::10 (Lanham ::4's third neighbour) restates Lanham's finding, which the rule labels NEITHER.

Across three rounds and two faithfulness pairs, this topic has produced no claim pair that meets the strict rule. Its literature disputes *methods and measurements* rather than making opposite flat assertions. A looser rule or a separate edge type for methodological challenges would change the schema and the definition of a contradiction. That is an owner decision, and deciding it after seeing these labels makes it post hoc.

## Extraction prompt (verbatim — this is P2's starting point)

System message (spec §5.3, literal single-brace form for direct API use):

```
You extract atomic, self-contained claims from AI research papers.
A claim is a single assertion that stands alone without the surrounding text.
Rules:
- Each claim must be understandable without reading the paper
- Resolve pronouns and acronyms to their referents
- Include quantities and benchmark names when stated
- kind ∈ {finding, method, limitation, definition}
- Extract 3-10 claims. If the text contains none, return an empty list.
- Never invent claims not present in the text.

Respond with a JSON object of exactly this shape: {"claims": [{"text": "...", "kind": "finding|method|limitation|definition"}]}
```

Human message template: `Paper: {title}\n\nSection ({section}):\n{content}` — round 2: `section` is `abstract`, `introduction` or `conclusion`, one call each.

Round 2 follows spec §5.3's one-call-per-section design for the sections P2 plans: abstract, introduction and conclusion, split on the arXiv HTML's section headings and capped at 6,000 characters each. The prompt is unchanged from round 1.

## HEADLINE RESULT

For each known-contradicting pair: does a claim from paper A appear in paper B's *own* top-5 neighbours, and vice versa? Each claim's top-5 was computed against **all 228 claims from all 13 papers**, not just the pair partner — so the two directions are not guaranteed symmetric.

### `emergence`: Emergent Abilities of Large Language Models ↔ Are Emergent Abilities of Large Language Models a Mirage?

- **A→B**: `2206.07682v2::8` finds `2304.15004v2::7` in its own top-5, at **rank 1**, score **0.962**.
- **B→A**: `2304.15004v2::7` finds `2206.07682v2::8` in its own top-5, at **rank 1**, score **0.962**.

### `faithfulness`: Measuring Faithfulness in Chain-of-Thought Reasoning ↔ Chain-of-Thought Unfaithfulness as Disguised Accuracy

- **A→B**: `2307.13702v1::19` finds `2402.14897v3::5` in its own top-5, at **rank 3**, score **0.846**.
- **B→A**: `2402.14897v3::5` finds `2307.13702v1::19` in its own top-5, at **rank 1**, score **0.846**.

### `rag_vs_lc`: Retrieval meets Long Context Large Language Models ↔ Retrieval Augmented Generation or Long-Context LLMs? A Comprehensive Study and Hybrid Approach

- **A→B**: `2310.03025v2::10` finds `2407.16833v2::14` in its own top-5, at **rank 1**, score **0.908**.
- **B→A**: `2407.16833v2::14` finds `2310.03025v2::10` in its own top-5, at **rank 1**, score **0.908**.

## Similarity score distribution

Across all 1140 cross-paper top-5 entries (228 claims × up to 5 neighbours each, other-paper only):

| min | median | mean | p90 | max |
|---|---|---|---|---|
| 0.587 | 0.776 | 0.776 | 0.864 | 0.962 |

For reference, `LINK_MIN_SIM_CEILING` (the lowest cosine at which a real contradiction appeared) should be set once the pairs below are hand-labelled — **not** from this distribution alone, since this is the distribution of *all* top-5 entries, most of which are same-topic-but-not-contradicting.

## Token usage (real data for the P1 audit)

Totals across all 38 extraction calls: **31978 input, 15789 output (6942 of that reasoning), 47767 total tokens.** Empty completions: **0** (none) — gpt-oss-120b at `reasoning_effort=low`, `max_completion_tokens=2000`.

| ArXiv ID | section | prompt | completion | reasoning | finish_reason | claims |
|---|---|---|---|---|---|---|
| 2206.07682v2 | abstract | 356 | 255 | 136 | stop | 4 |
| 2206.07682v2 | introduction | 785 | 263 | 57 | stop | 6 |
| 2206.07682v2 | conclusion | 2001 | 208 | 56 | stop | 6 |
| 2304.15004v2 | abstract | 540 | 461 | 208 | stop | 7 |
| 2304.15004v2 | introduction | 1226 | 530 | 224 | stop | 7 |
| 2304.15004v2 | conclusion | 405 | 311 | 163 | stop | 4 |
| 2206.04615v3 | abstract | 588 | 335 | 174 | stop | 6 |
| 2206.04615v3 | introduction | 1513 | 402 | 183 | stop | 7 |
| 2206.04615v3 | conclusion | 351 | 38 | 24 | stop | 0 |
| 2203.15556v1 | abstract | 522 | 507 | 240 | stop | 6 |
| 2203.15556v1 | introduction | 1616 | 584 | 257 | stop | 8 |
| 2203.15556v1 | conclusion | 968 | 487 | 210 | stop | 7 |
| 2001.08361v1 | abstract | 388 | 405 | 214 | stop | 8 |
| 2001.08361v1 | introduction | 1470 | 315 | 9 | stop | 8 |
| 2201.11903v6 | abstract | 414 | 355 | 175 | stop | 4 |
| 2201.11903v6 | introduction | 977 | 359 | 108 | stop | 6 |
| 2201.11903v6 | conclusion | 350 | 271 | 156 | stop | 3 |
| 2305.04388v2 | abstract | 559 | 435 | 203 | stop | 6 |
| 2305.04388v2 | introduction | 1542 | 597 | 256 | stop | 8 |
| 2305.04388v2 | conclusion | 397 | 378 | 186 | stop | 6 |
| 2307.13702v1 | abstract | 466 | 408 | 205 | stop | 6 |
| 2307.13702v1 | introduction | 1331 | 646 | 324 | stop | 8 |
| 2307.13702v1 | conclusion | 423 | 355 | 187 | stop | 6 |
| 2402.14897v3 | abstract | 510 | 500 | 248 | stop | 6 |
| 2402.14897v3 | introduction | 1178 | 593 | 205 | stop | 8 |
| 2402.14897v3 | conclusion | 739 | 578 | 257 | stop | 7 |
| 2205.11916v4 | abstract | 650 | 510 | 188 | stop | 6 |
| 2205.11916v4 | introduction | 1549 | 553 | 207 | stop | 7 |
| 2205.11916v4 | conclusion | 367 | 327 | 171 | stop | 4 |
| 2203.11171v4 | abstract | 439 | 345 | 149 | stop | 7 |
| 2203.11171v4 | introduction | 1341 | 690 | 326 | stop | 8 |
| 2203.11171v4 | conclusion | 493 | 402 | 218 | stop | 5 |
| 2310.03025v2 | abstract | 555 | 502 | 250 | stop | 5 |
| 2310.03025v2 | introduction | 1123 | 478 | 210 | stop | 5 |
| 2310.03025v2 | conclusion | 441 | 207 | 17 | stop | 4 |
| 2407.16833v2 | abstract | 458 | 383 | 187 | stop | 6 |
| 2407.16833v2 | introduction | 953 | 501 | 221 | stop | 8 |
| 2407.16833v2 | conclusion | 1994 | 315 | 133 | stop | 5 |

**Caveat this is not yet a P1-quality audit:** 38 calls, one model (`gpt-oss-120b`), one `reasoning_effort` (`low`), one prompt version. Sections are capped at 6,000 characters, so long introductions are truncated; P2's real parser decides its own limits.

## All claims and their top-5 cross-paper neighbours

Organized by paper. Every claim's full top-5 is listed here so ~20 anchors can be hand-picked and labelled CONTRADICTS / SUPPORTS / NEITHER from a complete view, not a pre-filtered subset. Entries crossing into a **known-contradicting partner paper** are marked ⚠.

### Emergent Abilities of Large Language Models (`2206.07682v2`)

**`2206.07682v2::0`** [finding]: Scaling up language models predictably improves performance and sample efficiency on a wide range of downstream tasks.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2201.11903v6::4`: Scaling up language model size improves overall performance and sample efficiency but is i | 0.891 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2201.11903v6::0`: Generating a chain of thought—a series of intermediate reasoning steps—significantly impro | 0.829 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2001.08361v1::8`: Language modeling loss follows precise power-law scaling with training time, context lengt | 0.828 | Scaling Laws for Neural Language Models |
|  | `2206.04615v3::7`: Researchers have scaled language models to more than one trillion parameters. | 0.826 | Beyond the Imitation Game: Quantifying a |
|  | `2310.03025v2::1`: Retrieval augmentation significantly improves the performance of large language models reg | 0.820 | Retrieval meets Long Context Large Langu |

**`2206.07682v2::1`** [definition]: The paper defines "emergent abilities" as abilities that are not present in smaller models but appear in larger models.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2304.15004v2::7`: Emergent abilities of large language models are defined as abilities that are not present  | 0.853 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::0`: Emergent abilities of large language models are described as abilities that are absent in  | 0.816 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::10`: The authors hypothesize that emergent abilities are a mirage caused primarily by the resea | 0.806 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::15`: Emergent abilities claims may be confounded by a failure to control for multiple compariso | 0.788 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::12`: A meta‑analysis of published benchmarks shows that emergent abilities only appear for spec | 0.785 | Are Emergent Abilities of Large Language |

**`2206.07682v2::2`** [finding]: Emergent abilities cannot be predicted simply by extrapolating the performance of smaller models.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2304.15004v2::10`: The authors hypothesize that emergent abilities are a mirage caused primarily by the resea | 0.850 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::7`: Emergent abilities of large language models are defined as abilities that are not present  | 0.833 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::15`: Emergent abilities claims may be confounded by a failure to control for multiple compariso | 0.817 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::6`: Evidence from all three analyses suggests that alleged emergent abilities disappear when u | 0.807 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::0`: Emergent abilities of large language models are described as abilities that are absent in  | 0.801 | Are Emergent Abilities of Large Language |

**`2206.07682v2::3`** [finding]: The existence of emergent abilities implies that additional scaling could further expand the range of capabilities of language models.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2304.15004v2::0`: Emergent abilities of large language models are described as abilities that are absent in  | 0.873 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::7`: Emergent abilities of large language models are defined as abilities that are not present  | 0.858 | Are Emergent Abilities of Large Language |
|  | `2201.11903v6::4`: Scaling up language model size improves overall performance and sample efficiency but is i | 0.818 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2201.11903v6::0`: Generating a chain of thought—a series of intermediate reasoning steps—significantly impro | 0.816 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2201.11903v6::12`: Expanding the variety of reasoning tasks that language models can handle is expected to st | 0.809 | Chain-of-Thought Prompting Elicits Reaso |

**`2206.07682v2::4`** [finding]: Increasing the scale of language models (e.g., training compute, model parameters) leads to better performance and sample efficiency on a range of downstream NLP tasks.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2201.11903v6::4`: Scaling up language model size improves overall performance and sample efficiency but is i | 0.845 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2201.11903v6::0`: Generating a chain of thought—a series of intermediate reasoning steps—significantly impro | 0.796 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2203.15556v1::0`: Current large language models are significantly undertrained because recent work has focus | 0.791 | Training Compute-Optimal Large Language  |
|  | `2206.04615v3::7`: Researchers have scaled language models to more than one trillion parameters. | 0.786 | Beyond the Imitation Game: Quantifying a |
|  | `2201.11903v6::12`: Expanding the variety of reasoning tasks that language models can handle is expected to st | 0.773 | Chain-of-Thought Prompting Elicits Reaso |

**`2206.07682v2::5`** [finding]: Scaling curves for cross-entropy loss have been shown to empirically span more than seven orders of magnitude.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2001.08361v1::1`: The power-law scaling trends span more than seven orders of magnitude | 0.831 | Scaling Laws for Neural Language Models |
|  | `2206.04615v3::6`: Cross entropy on a test set scales as a power law with respect to model size, training dat | 0.755 | Beyond the Imitation Game: Quantifying a |
|  | `2001.08361v1::0`: Cross-entropy loss scales as a power-law with model size, dataset size, and the amount of  | 0.745 | Scaling Laws for Neural Language Models |
|  | `2203.15556v1::18`: Observed concavity in log(N_opt) at high compute budgets suggests that the power‑law model | 0.697 | Training Compute-Optimal Large Language  |
|  | `2001.08361v1::10`: When scaling model size N and dataset size D together, the performance penalty for holding | 0.665 | Scaling Laws for Neural Language Models |

**`2206.07682v2::6`** [finding]: Performance on certain downstream tasks does not continuously improve as a function of scale and cannot be predicted ahead of time.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2201.11903v6::5`: Traditional few-shot prompting performs poorly on reasoning tasks and often does not show  | 0.749 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2206.04615v3::10`: Model performance improves with scale, but remains well below human rater baseline perform | 0.746 | Beyond the Imitation Game: Quantifying a |
|  | `2206.04615v3::1`: Model performance and calibration both improve with scale, but are poor in absolute terms  | 0.736 | Beyond the Imitation Game: Quantifying a |
| ⚠ | `2304.15004v2::2`: Nonlinear or discontinuous evaluation metrics produce apparent emergent abilities, while l | 0.730 | Are Emergent Abilities of Large Language |
|  | `2203.11171v4::18`: A limitation of self-consistency is that it requires additional computation, though using  | 0.722 | Self-Consistency Improves Chain of Thoug |

**`2206.07682v2::7`** [definition]: Emergence is defined as when quantitative changes in a system result in qualitative changes in behavior.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2304.15004v2::1`: Apparent emergent abilities can arise from the researcher’s choice of metric rather than f | 0.750 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::8`: Emergent abilities are characterized by two properties: sharpness, meaning a seemingly ins | 0.747 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::12`: A meta‑analysis of published benchmarks shows that emergent abilities only appear for spec | 0.725 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::15`: Emergent abilities claims may be confounded by a failure to control for multiple compariso | 0.719 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::7`: Emergent abilities of large language models are defined as abilities that are not present  | 0.719 | Are Emergent Abilities of Large Language |

**`2206.07682v2::8`** [definition]: Emergent abilities of large language models are abilities that are absent in smaller-scale models but present in large-scale models, and thus cannot be predicted by extrapolating performance improvements of smaller models.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2304.15004v2::7`: Emergent abilities of large language models are defined as abilities that are not present  | 0.962 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::0`: Emergent abilities of large language models are described as abilities that are absent in  | 0.927 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::10`: The authors hypothesize that emergent abilities are a mirage caused primarily by the resea | 0.826 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::12`: A meta‑analysis of published benchmarks shows that emergent abilities only appear for spec | 0.817 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::6`: Evidence from all three analyses suggests that alleged emergent abilities disappear when u | 0.810 | Are Emergent Abilities of Large Language |

**`2206.07682v2::9`** [method]: The paper surveys emergent abilities observed in prior work, categorizing them in settings such as few-shot prompting and augmented prompting strategies.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2304.15004v2::1`: Apparent emergent abilities can arise from the researcher’s choice of metric rather than f | 0.812 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::15`: Emergent abilities claims may be confounded by a failure to control for multiple compariso | 0.810 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::13`: By intentionally changing evaluation metrics, the authors were able to induce seemingly em | 0.805 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::10`: The authors hypothesize that emergent abilities are a mirage caused primarily by the resea | 0.804 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::12`: A meta‑analysis of published benchmarks shows that emergent abilities only appear for spec | 0.801 | Are Emergent Abilities of Large Language |

**`2206.07682v2::10`** [finding]: Emergent abilities of language models show meaningful performance only after reaching a certain computational scale

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2304.15004v2::0`: Emergent abilities of large language models are described as abilities that are absent in  | 0.935 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::7`: Emergent abilities of large language models are defined as abilities that are not present  | 0.893 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::1`: Apparent emergent abilities can arise from the researcher’s choice of metric rather than f | 0.846 | Are Emergent Abilities of Large Language |
|  | `2205.11916v4::12`: The reasoning performance of chain‑of‑thought prompting improves with model size, followin | 0.841 | Large Language Models are Zero-Shot Reas |
| ⚠ | `2304.15004v2::12`: A meta‑analysis of published benchmarks shows that emergent abilities only appear for spec | 0.839 | Are Emergent Abilities of Large Language |

**`2206.07682v2::11`** [finding]: Emergent abilities can appear across many language model architectures, task types, and experimental scenarios

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2304.15004v2::0`: Emergent abilities of large language models are described as abilities that are absent in  | 0.926 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::7`: Emergent abilities of large language models are defined as abilities that are not present  | 0.898 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::12`: A meta‑analysis of published benchmarks shows that emergent abilities only appear for spec | 0.853 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::1`: Apparent emergent abilities can arise from the researcher’s choice of metric rather than f | 0.829 | Are Emergent Abilities of Large Language |
|  | `2205.11916v4::12`: The reasoning performance of chain‑of‑thought prompting improves with model size, followin | 0.828 | Large Language Models are Zero-Shot Reas |

**`2206.07682v2::12`** [definition]: Emergent abilities are a recently discovered consequence of scaling up language models

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2304.15004v2::0`: Emergent abilities of large language models are described as abilities that are absent in  | 0.943 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::7`: Emergent abilities of large language models are defined as abilities that are not present  | 0.916 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::12`: A meta‑analysis of published benchmarks shows that emergent abilities only appear for spec | 0.861 | Are Emergent Abilities of Large Language |
|  | `2205.11916v4::12`: The reasoning performance of chain‑of‑thought prompting improves with model size, followin | 0.846 | Large Language Models are Zero-Shot Reas |
| ⚠ | `2304.15004v2::1`: Apparent emergent abilities can arise from the researcher’s choice of metric rather than f | 0.846 | Are Emergent Abilities of Large Language |

**`2206.07682v2::13`** [limitation]: The emergence of these abilities and whether further scaling will produce additional emergent abilities are important open research questions

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2304.15004v2::1`: Apparent emergent abilities can arise from the researcher’s choice of metric rather than f | 0.816 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::12`: A meta‑analysis of published benchmarks shows that emergent abilities only appear for spec | 0.812 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::15`: Emergent abilities claims may be confounded by a failure to control for multiple compariso | 0.810 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::10`: The authors hypothesize that emergent abilities are a mirage caused primarily by the resea | 0.807 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::0`: Emergent abilities of large language models are described as abilities that are absent in  | 0.802 | Are Emergent Abilities of Large Language |

**`2206.07682v2::14`** [finding]: Emergent abilities are unpredictable in several ways and can include emergent risks

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2304.15004v2::8`: Emergent abilities are characterized by two properties: sharpness, meaning a seemingly ins | 0.840 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::15`: Emergent abilities claims may be confounded by a failure to control for multiple compariso | 0.838 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::12`: A meta‑analysis of published benchmarks shows that emergent abilities only appear for spec | 0.802 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::10`: The authors hypothesize that emergent abilities are a mirage caused primarily by the resea | 0.800 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::7`: Emergent abilities of large language models are defined as abilities that are not present  | 0.783 | Are Emergent Abilities of Large Language |

**`2206.07682v2::15`** [method]: This paper surveys existing literature on emergent abilities without proposing new methods or models

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2304.15004v2::12`: A meta‑analysis of published benchmarks shows that emergent abilities only appear for spec | 0.885 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::15`: Emergent abilities claims may be confounded by a failure to control for multiple compariso | 0.871 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::0`: Emergent abilities of large language models are described as abilities that are absent in  | 0.852 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::7`: Emergent abilities of large language models are defined as abilities that are not present  | 0.851 | Are Emergent Abilities of Large Language |
| ⚠ | `2304.15004v2::1`: Apparent emergent abilities can arise from the researcher’s choice of metric rather than f | 0.843 | Are Emergent Abilities of Large Language |

### Are Emergent Abilities of Large Language Models a Mirage? (`2304.15004v2`)

**`2304.15004v2::0`** [definition]: Emergent abilities of large language models are described as abilities that are absent in smaller models but appear sharply and unpredictably at larger scales

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2206.07682v2::12`: Emergent abilities are a recently discovered consequence of scaling up language models | 0.943 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::10`: Emergent abilities of language models show meaningful performance only after reaching a ce | 0.935 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::8`: Emergent abilities of large language models are abilities that are absent in smaller-scale | 0.927 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::11`: Emergent abilities can appear across many language model architectures, task types, and ex | 0.926 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::3`: The existence of emergent abilities implies that additional scaling could further expand t | 0.873 | Emergent Abilities of Large Language Mod |

**`2304.15004v2::1`** [method]: Apparent emergent abilities can arise from the researcher’s choice of metric rather than from fundamental changes in model behavior with scale

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2206.07682v2::12`: Emergent abilities are a recently discovered consequence of scaling up language models | 0.846 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::10`: Emergent abilities of language models show meaningful performance only after reaching a ce | 0.846 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::15`: This paper surveys existing literature on emergent abilities without proposing new methods | 0.843 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::11`: Emergent abilities can appear across many language model architectures, task types, and ex | 0.829 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::13`: The emergence of these abilities and whether further scaling will produce additional emerg | 0.816 | Emergent Abilities of Large Language Mod |

**`2304.15004v2::2`** [finding]: Nonlinear or discontinuous evaluation metrics produce apparent emergent abilities, while linear or continuous metrics yield smooth, predictable performance changes

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2206.04615v3::4`: Tasks that exhibit breakthrough behavior at a critical scale often involve multiple steps  | 0.761 | Beyond the Imitation Game: Quantifying a |
| ⚠ | `2206.07682v2::14`: Emergent abilities are unpredictable in several ways and can include emergent risks | 0.745 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::10`: Emergent abilities of language models show meaningful performance only after reaching a ce | 0.739 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::12`: Emergent abilities are a recently discovered consequence of scaling up language models | 0.735 | Emergent Abilities of Large Language Mod |
|  | `2206.04615v3::3`: Tasks that improve gradually and predictably commonly involve a large knowledge or memoriz | 0.733 | Beyond the Imitation Game: Quantifying a |

**`2304.15004v2::3`** [finding]: Three predictions about metric effects were made, tested, and confirmed using the InstructGPT/GPT-3 family on tasks previously claimed to show emergent abilities

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2206.07682v2::11`: Emergent abilities can appear across many language model architectures, task types, and ex | 0.786 | Emergent Abilities of Large Language Mod |
|  | `2201.11903v6::2`: Chain-of-thought prompting improves performance on a range of arithmetic, commonsense, and | 0.782 | Chain-of-Thought Prompting Elicits Reaso |
| ⚠ | `2206.07682v2::12`: Emergent abilities are a recently discovered consequence of scaling up language models | 0.781 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::9`: The paper surveys emergent abilities observed in prior work, categorizing them in settings | 0.777 | Emergent Abilities of Large Language Mod |
|  | `2203.11171v4::7`: Chain-of-thought prompting significantly improves model performance across a variety of mu | 0.775 | Self-Consistency Improves Chain of Thoug |

**`2304.15004v2::4`** [finding]: Two predictions about metric choices were made, tested, and confirmed in a meta‑analysis of emergent abilities on BIG‑Bench

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2206.07682v2::15`: This paper surveys existing literature on emergent abilities without proposing new methods | 0.834 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::12`: Emergent abilities are a recently discovered consequence of scaling up language models | 0.817 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::11`: Emergent abilities can appear across many language model architectures, task types, and ex | 0.814 | Emergent Abilities of Large Language Mod |
|  | `2205.11916v4::12`: The reasoning performance of chain‑of‑thought prompting improves with model size, followin | 0.791 | Large Language Models are Zero-Shot Reas |
|  | `2201.11903v6::8`: Chain‑of‑thought prompting outperforms standard prompting on arithmetic, commonsense, and  | 0.787 | Chain-of-Thought Prompting Elicits Reaso |

**`2304.15004v2::5`** [finding]: By selecting appropriate metrics, researchers can induce seemingly emergent abilities in multiple vision tasks across diverse deep networks that were not observed before

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2206.07682v2::9`: The paper surveys emergent abilities observed in prior work, categorizing them in settings | 0.789 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::11`: Emergent abilities can appear across many language model architectures, task types, and ex | 0.787 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::12`: Emergent abilities are a recently discovered consequence of scaling up language models | 0.771 | Emergent Abilities of Large Language Mod |
|  | `2307.13702v1::15`: Experiments show large variation in the extent of post-hoc reasoning across tasks. | 0.766 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2206.04615v3::3`: Tasks that improve gradually and predictably commonly involve a large knowledge or memoriz | 0.762 | Beyond the Imitation Game: Quantifying a |

**`2304.15004v2::6`** [limitation]: Evidence from all three analyses suggests that alleged emergent abilities disappear when using different metrics or better statistical methods, indicating they may not be a fundamental property of scaling AI models

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2206.07682v2::8`: Emergent abilities of large language models are abilities that are absent in smaller-scale | 0.810 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::2`: Emergent abilities cannot be predicted simply by extrapolating the performance of smaller  | 0.807 | Emergent Abilities of Large Language Mod |
|  | `2307.13702v1::4`: As models become larger and more capable, they tend to produce less faithful reasoning on  | 0.790 | Measuring Faithfulness in Chain-of-Thoug |
| ⚠ | `2206.07682v2::15`: This paper surveys existing literature on emergent abilities without proposing new methods | 0.775 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::1`: The paper defines "emergent abilities" as abilities that are not present in smaller models | 0.772 | Emergent Abilities of Large Language Mod |

**`2304.15004v2::7`** [definition]: Emergent abilities of large language models are defined as abilities that are not present in smaller-scale models but are present in large-scale models and cannot be predicted by simply extrapolating performance improvements on smaller-scale models

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2206.07682v2::8`: Emergent abilities of large language models are abilities that are absent in smaller-scale | 0.962 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::12`: Emergent abilities are a recently discovered consequence of scaling up language models | 0.916 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::11`: Emergent abilities can appear across many language model architectures, task types, and ex | 0.898 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::10`: Emergent abilities of language models show meaningful performance only after reaching a ce | 0.893 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::3`: The existence of emergent abilities implies that additional scaling could further expand t | 0.858 | Emergent Abilities of Large Language Mod |

**`2304.15004v2::8`** [definition]: Emergent abilities are characterized by two properties: sharpness, meaning a seemingly instantaneous transition from absent to present, and unpredictability, meaning the transition occurs at unforeseeable model scales

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2206.07682v2::14`: Emergent abilities are unpredictable in several ways and can include emergent risks | 0.840 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::15`: This paper surveys existing literature on emergent abilities without proposing new methods | 0.809 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::11`: Emergent abilities can appear across many language model architectures, task types, and ex | 0.802 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::12`: Emergent abilities are a recently discovered consequence of scaling up language models | 0.800 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::8`: Emergent abilities of large language models are abilities that are absent in smaller-scale | 0.797 | Emergent Abilities of Large Language Mod |

**`2304.15004v2::9`** [finding]: More than 92% of reported emergent abilities on BIG‑Bench tasks appear under evaluation metrics that nonlinearly or discontinuously transform per‑token error rates, specifically Multiple Choice Grade and Exact String Match

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2206.07682v2::11`: Emergent abilities can appear across many language model architectures, task types, and ex | 0.816 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::12`: Emergent abilities are a recently discovered consequence of scaling up language models | 0.816 | Emergent Abilities of Large Language Mod |
|  | `2201.11903v6::2`: Chain-of-thought prompting improves performance on a range of arithmetic, commonsense, and | 0.805 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2201.11903v6::8`: Chain‑of‑thought prompting outperforms standard prompting on arithmetic, commonsense, and  | 0.799 | Chain-of-Thought Prompting Elicits Reaso |
| ⚠ | `2206.07682v2::10`: Emergent abilities of language models show meaningful performance only after reaching a ce | 0.797 | Emergent Abilities of Large Language Mod |

**`2304.15004v2::10`** [method]: The authors hypothesize that emergent abilities are a mirage caused primarily by the researcher’s choice of nonlinear or discontinuous metrics and secondarily by having too few test examples to accurately estimate smaller models’ performance

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2206.07682v2::2`: Emergent abilities cannot be predicted simply by extrapolating the performance of smaller  | 0.850 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::15`: This paper surveys existing literature on emergent abilities without proposing new methods | 0.839 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::8`: Emergent abilities of large language models are abilities that are absent in smaller-scale | 0.826 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::13`: The emergence of these abilities and whether further scaling will produce additional emerg | 0.807 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::1`: The paper defines "emergent abilities" as abilities that are not present in smaller models | 0.806 | Emergent Abilities of Large Language Mod |

**`2304.15004v2::11`** [finding]: Three predictions derived from the mirage hypothesis were tested and confirmed using the InstructGPT/GPT‑3 model family

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2402.14897v3::2`: The authors replicated the scaling experiments using three different families of models an | 0.750 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2307.13702v1::1`: It is unclear whether the stated Chain-of-Thought reasoning is a faithful explanation of t | 0.734 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2305.04388v2::17`: Both Claude 1.0 and GPT-3.5 exhibit systematic unfaithfulness under chain-of-thought promp | 0.733 | Language Models Don't Always Say What Th |
|  | `2205.11916v4::8`: Zero-shot-CoT raises MultiArith accuracy from 17.7% to 78.7% when evaluated with the large | 0.728 | Large Language Models are Zero-Shot Reas |
|  | `2203.15556v1::6`: Kaplan et al. (2020) demonstrated a power‑law relationship between the number of parameter | 0.725 | Training Compute-Optimal Large Language  |

**`2304.15004v2::12`** [finding]: A meta‑analysis of published benchmarks shows that emergent abilities only appear for specific metrics and disappear when the metric is changed, indicating the phenomenon is metric‑dependent rather than intrinsic to model families

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2206.07682v2::15`: This paper surveys existing literature on emergent abilities without proposing new methods | 0.885 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::12`: Emergent abilities are a recently discovered consequence of scaling up language models | 0.861 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::11`: Emergent abilities can appear across many language model architectures, task types, and ex | 0.853 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::10`: Emergent abilities of language models show meaningful performance only after reaching a ce | 0.839 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::8`: Emergent abilities of large language models are abilities that are absent in smaller-scale | 0.817 | Emergent Abilities of Large Language Mod |

**`2304.15004v2::13`** [finding]: By intentionally changing evaluation metrics, the authors were able to induce seemingly emergent abilities in multiple architectures across various vision tasks

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2206.07682v2::11`: Emergent abilities can appear across many language model architectures, task types, and ex | 0.806 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::9`: The paper surveys emergent abilities observed in prior work, categorizing them in settings | 0.805 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::12`: Emergent abilities are a recently discovered consequence of scaling up language models | 0.792 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::15`: This paper surveys existing literature on emergent abilities without proposing new methods | 0.775 | Emergent Abilities of Large Language Mod |
|  | `2307.13702v1::15`: Experiments show large variation in the extent of post-hoc reasoning across tasks. | 0.766 | Measuring Faithfulness in Chain-of-Thoug |

**`2304.15004v2::14`** [finding]: Proper controls are critical when making claims about capabilities of large language models

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2307.13702v1::0`: Large language models perform better when they produce step-by-step Chain-of-Thought reaso | 0.803 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2402.14897v3::1`: Within a single family of proprietary models, large language models exhibit a scaling-then | 0.797 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2203.15556v1::7`: Large language models should not be trained to their lowest possible loss in order to be c | 0.796 | Training Compute-Optimal Large Language  |
|  | `2001.08361v1::8`: Language modeling loss follows precise power-law scaling with training time, context lengt | 0.793 | Scaling Laws for Neural Language Models |
|  | `2307.13702v1::14`: The authors investigate the faithfulness of reasoning samples produced by large language m | 0.793 | Measuring Faithfulness in Chain-of-Thoug |

**`2304.15004v2::15`** [limitation]: Emergent abilities claims may be confounded by a failure to control for multiple comparisons

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2206.07682v2::15`: This paper surveys existing literature on emergent abilities without proposing new methods | 0.871 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::14`: Emergent abilities are unpredictable in several ways and can include emergent risks | 0.838 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::2`: Emergent abilities cannot be predicted simply by extrapolating the performance of smaller  | 0.817 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::13`: The emergence of these abilities and whether further scaling will produce additional emerg | 0.810 | Emergent Abilities of Large Language Mod |
| ⚠ | `2206.07682v2::9`: The paper surveys emergent abilities observed in prior work, categorizing them in settings | 0.810 | Emergent Abilities of Large Language Mod |

**`2304.15004v2::16`** [finding]: BIG-Bench contains at least 220 tasks, about 40 metrics per task, and roughly 10 model families, yielding approximately 10^6 task‑metric‑model‑family triplets, so the chance that none show an emergent ability by random chance is likely small

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2206.04615v3::0`: BIG-bench currently consists of 204 tasks contributed by 450 authors across 132 institutio | 0.716 | Beyond the Imitation Game: Quantifying a |
|  | `2203.11171v4::18`: A limitation of self-consistency is that it requires additional computation, though using  | 0.689 | Self-Consistency Improves Chain of Thoug |
| ⚠ | `2206.07682v2::3`: The existence of emergent abilities implies that additional scaling could further expand t | 0.682 | Emergent Abilities of Large Language Mod |
|  | `2201.11903v6::4`: Scaling up language model size improves overall performance and sample efficiency but is i | 0.674 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2307.13702v1::5`: Chain-of-Thought can be faithful when circumstances such as model size and task are carefu | 0.668 | Measuring Faithfulness in Chain-of-Thoug |

**`2304.15004v2::17`** [limitation]: Scientific progress can be hampered when models and their outputs are not made public for independent scientific investigation

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2203.15556v1::18`: Observed concavity in log(N_opt) at high compute budgets suggests that the power‑law model | 0.729 | Training Compute-Optimal Large Language  |
|  | `2307.13702v1::5`: Chain-of-Thought can be faithful when circumstances such as model size and task are carefu | 0.723 | Measuring Faithfulness in Chain-of-Thoug |
| ⚠ | `2206.07682v2::8`: Emergent abilities of large language models are abilities that are absent in smaller-scale | 0.710 | Emergent Abilities of Large Language Mod |
|  | `2307.13702v1::4`: As models become larger and more capable, they tend to produce less faithful reasoning on  | 0.704 | Measuring Faithfulness in Chain-of-Thoug |
| ⚠ | `2206.07682v2::2`: Emergent abilities cannot be predicted simply by extrapolating the performance of smaller  | 0.702 | Emergent Abilities of Large Language Mod |

### Beyond the Imitation Game: Quantifying and extrapolating the capabilities of language models (`2206.04615v3`)

**`2206.04615v3::0`** [definition]: BIG-bench currently consists of 204 tasks contributed by 450 authors across 132 institutions

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2304.15004v2::16`: BIG-Bench contains at least 220 tasks, about 40 metrics per task, and roughly 10 model fam | 0.716 | Are Emergent Abilities of Large Language |
|  | `2304.15004v2::9`: More than 92% of reported emergent abilities on BIG‑Bench tasks appear under evaluation me | 0.654 | Are Emergent Abilities of Large Language |
|  | `2206.07682v2::0`: Scaling up language models predictably improves performance and sample efficiency on a wid | 0.618 | Emergent Abilities of Large Language Mod |
|  | `2203.15556v1::10`: Most recent large models (e.g., GPT‑3, Jurassic‑1, Gopher) are trained on approximately 30 | 0.614 | Training Compute-Optimal Large Language  |
|  | `2201.11903v6::4`: Scaling up language model size improves overall performance and sample efficiency but is i | 0.603 | Chain-of-Thought Prompting Elicits Reaso |

**`2206.04615v3::1`** [finding]: Model performance and calibration both improve with scale, but are poor in absolute terms and when compared with human rater performance

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2001.08361v1::9`: Model performance depends most strongly on scale (number of parameters, dataset size, comp | 0.781 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::10`: When scaling model size N and dataset size D together, the performance penalty for holding | 0.781 | Scaling Laws for Neural Language Models |
|  | `2201.11903v6::4`: Scaling up language model size improves overall performance and sample efficiency but is i | 0.763 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2201.11903v6::5`: Traditional few-shot prompting performs poorly on reasoning tasks and often does not show  | 0.756 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2304.15004v2::1`: Apparent emergent abilities can arise from the researcher’s choice of metric rather than f | 0.750 | Are Emergent Abilities of Large Language |

**`2206.04615v3::2`** [finding]: Performance is remarkably similar across model classes, though sparsity provides benefits

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2001.08361v1::4`: Simple equations govern the dependence of training speed on model size | 0.807 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::9`: Model performance depends most strongly on scale (number of parameters, dataset size, comp | 0.806 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::6`: Larger models are significantly more sample-efficient than smaller models | 0.805 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::3`: Simple equations govern the dependence of overfitting on model size and dataset size | 0.795 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::13`: Larger models are more sample‑efficient, achieving the same loss with fewer optimization s | 0.782 | Scaling Laws for Neural Language Models |

**`2206.04615v3::3`** [finding]: Tasks that improve gradually and predictably commonly involve a large knowledge or memorization component

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2201.11903v6::2`: Chain-of-thought prompting improves performance on a range of arithmetic, commonsense, and | 0.803 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2203.11171v4::7`: Chain-of-thought prompting significantly improves model performance across a variety of mu | 0.799 | Self-Consistency Improves Chain of Thoug |
|  | `2307.13702v1::15`: Experiments show large variation in the extent of post-hoc reasoning across tasks. | 0.798 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2305.04388v2::6`: Chain-of-thought prompting significantly improves performance on many tasks, often both de | 0.798 | Language Models Don't Always Say What Th |
|  | `2201.11903v6::0`: Generating a chain of thought—a series of intermediate reasoning steps—significantly impro | 0.789 | Chain-of-Thought Prompting Elicits Reaso |

**`2206.04615v3::4`** [finding]: Tasks that exhibit breakthrough behavior at a critical scale often involve multiple steps or components, or brittle metrics

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2304.15004v2::2`: Nonlinear or discontinuous evaluation metrics produce apparent emergent abilities, while l | 0.761 | Are Emergent Abilities of Large Language |
|  | `2304.15004v2::3`: Three predictions about metric effects were made, tested, and confirmed using the Instruct | 0.757 | Are Emergent Abilities of Large Language |
|  | `2206.07682v2::9`: The paper surveys emergent abilities observed in prior work, categorizing them in settings | 0.746 | Emergent Abilities of Large Language Mod |
|  | `2304.15004v2::1`: Apparent emergent abilities can arise from the researcher’s choice of metric rather than f | 0.744 | Are Emergent Abilities of Large Language |
|  | `2304.15004v2::8`: Emergent abilities are characterized by two properties: sharpness, meaning a seemingly ins | 0.741 | Are Emergent Abilities of Large Language |

**`2206.04615v3::5`** [finding]: Social bias typically increases with scale in ambiguous contexts, but can be reduced with prompting

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2305.04388v2::15`: Systematic unfaithfulness is observed across three distinct biases: social stereotypes, th | 0.794 | Language Models Don't Always Say What Th |
|  | `2305.04388v2::3`: On a social-bias task, model explanations justify answers that align with stereotypes with | 0.791 | Language Models Don't Always Say What Th |
|  | `2304.15004v2::1`: Apparent emergent abilities can arise from the researcher’s choice of metric rather than f | 0.748 | Are Emergent Abilities of Large Language |
|  | `2307.13702v1::17`: The degree of post-hoc reasoning often exhibits inverse scaling, worsening as model capabi | 0.740 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2305.04388v2::14`: Chain-of-thought prompting can be systematically unfaithful, undermining the faithfulness  | 0.740 | Language Models Don't Always Say What Th |

**`2206.04615v3::6`** [finding]: Cross entropy on a test set scales as a power law with respect to model size, training data size, and compute used in training.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2001.08361v1::0`: Cross-entropy loss scales as a power-law with model size, dataset size, and the amount of  | 0.901 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::4`: Simple equations govern the dependence of training speed on model size | 0.795 | Scaling Laws for Neural Language Models |
|  | `2203.15556v1::18`: Observed concavity in log(N_opt) at high compute budgets suggests that the power‑law model | 0.792 | Training Compute-Optimal Large Language  |
|  | `2203.15556v1::6`: Kaplan et al. (2020) demonstrated a power‑law relationship between the number of parameter | 0.777 | Training Compute-Optimal Large Language  |
|  | `2001.08361v1::3`: Simple equations govern the dependence of overfitting on model size and dataset size | 0.775 | Scaling Laws for Neural Language Models |

**`2206.04615v3::7`** [finding]: Researchers have scaled language models to more than one trillion parameters.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2206.07682v2::0`: Scaling up language models predictably improves performance and sample efficiency on a wid | 0.826 | Emergent Abilities of Large Language Mod |
|  | `2402.14897v3::1`: Within a single family of proprietary models, large language models exhibit a scaling-then | 0.802 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2203.15556v1::14`: Most large language models have been trained on approximately 300 billion tokens regardles | 0.787 | Training Compute-Optimal Large Language  |
|  | `2206.07682v2::4`: Increasing the scale of language models (e.g., training compute, model parameters) leads t | 0.786 | Emergent Abilities of Large Language Mod |
|  | `2206.07682v2::3`: The existence of emergent abilities implies that additional scaling could further expand t | 0.785 | Emergent Abilities of Large Language Mod |

**`2206.04615v3::8`** [finding]: Large language models demonstrate nascent abilities in writing computer code, playing chess, diagnosing medical conditions, and translating between languages, though they are currently less capable at all of these tasks than human beings with modest domain knowledge.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2307.13702v1::4`: As models become larger and more capable, they tend to produce less faithful reasoning on  | 0.770 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2206.07682v2::3`: The existence of emergent abilities implies that additional scaling could further expand t | 0.736 | Emergent Abilities of Large Language Mod |
|  | `2206.07682v2::8`: Emergent abilities of large language models are abilities that are absent in smaller-scale | 0.732 | Emergent Abilities of Large Language Mod |
|  | `2206.07682v2::12`: Emergent abilities are a recently discovered consequence of scaling up language models | 0.726 | Emergent Abilities of Large Language Mod |
|  | `2201.11903v6::4`: Scaling up language model size improves overall performance and sample efficiency but is i | 0.726 | Chain-of-Thought Prompting Elicits Reaso |

**`2206.04615v3::9`** [finding]: Aggregate performance on BIG-bench improves with increasing model size and increasing shot count, but all models perform poorly in an absolute sense.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2001.08361v1::6`: Larger models are significantly more sample-efficient than smaller models | 0.739 | Scaling Laws for Neural Language Models |
|  | `2201.11903v6::4`: Scaling up language model size improves overall performance and sample efficiency but is i | 0.739 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2001.08361v1::13`: Larger models are more sample‑efficient, achieving the same loss with fewer optimization s | 0.723 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::10`: When scaling model size N and dataset size D together, the performance penalty for holding | 0.698 | Scaling Laws for Neural Language Models |
|  | `2203.15556v1::15`: Predictive approaches derived from over 400 training runs indicate that the Gopher model i | 0.696 | Training Compute-Optimal Large Language  |

**`2206.04615v3::10`** [finding]: Model performance improves with scale, but remains well below human rater baseline performance.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2201.11903v6::4`: Scaling up language model size improves overall performance and sample efficiency but is i | 0.774 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2001.08361v1::9`: Model performance depends most strongly on scale (number of parameters, dataset size, comp | 0.757 | Scaling Laws for Neural Language Models |
|  | `2201.11903v6::5`: Traditional few-shot prompting performs poorly on reasoning tasks and often does not show  | 0.750 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2206.07682v2::6`: Performance on certain downstream tasks does not continuously improve as a function of sca | 0.746 | Emergent Abilities of Large Language Mod |
|  | `2001.08361v1::13`: Larger models are more sample‑efficient, achieving the same loss with fewer optimization s | 0.742 | Scaling Laws for Neural Language Models |

**`2206.04615v3::11`** [finding]: Model performance is remarkably similar across model classes for a fixed number of parameters.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2001.08361v1::9`: Model performance depends most strongly on scale (number of parameters, dataset size, comp | 0.785 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::6`: Larger models are significantly more sample-efficient than smaller models | 0.773 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::4`: Simple equations govern the dependence of training speed on model size | 0.761 | Scaling Laws for Neural Language Models |
|  | `2402.14897v3::1`: Within a single family of proprietary models, large language models exhibit a scaling-then | 0.750 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2001.08361v1::7`: Compute-efficient training involves training very large models on a relatively modest amou | 0.742 | Scaling Laws for Neural Language Models |

**`2206.04615v3::12`** [limitation]: Current language‑modeling benchmarks have a restricted scope, limiting their ability to understand model behavior and predict future behavior.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2203.15556v1::0`: Current large language models are significantly undertrained because recent work has focus | 0.752 | Training Compute-Optimal Large Language  |
|  | `2203.15556v1::7`: Large language models should not be trained to their lowest possible loss in order to be c | 0.750 | Training Compute-Optimal Large Language  |
|  | `2304.15004v2::14`: Proper controls are critical when making claims about capabilities of large language model | 0.738 | Are Emergent Abilities of Large Language |
|  | `2201.11903v6::4`: Scaling up language model size improves overall performance and sample efficiency but is i | 0.735 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2206.07682v2::8`: Emergent abilities of large language models are abilities that are absent in smaller-scale | 0.732 | Emergent Abilities of Large Language Mod |

### Training Compute-Optimal Large Language Models (`2203.15556v1`)

**`2203.15556v1::0`** [finding]: Current large language models are significantly undertrained because recent work has focused on scaling model size while keeping the amount of training data constant

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2001.08361v1::8`: Language modeling loss follows precise power-law scaling with training time, context lengt | 0.828 | Scaling Laws for Neural Language Models |
|  | `2206.07682v2::0`: Scaling up language models predictably improves performance and sample efficiency on a wid | 0.819 | Emergent Abilities of Large Language Mod |
|  | `2001.08361v1::7`: Compute-efficient training involves training very large models on a relatively modest amou | 0.803 | Scaling Laws for Neural Language Models |
|  | `2201.11903v6::4`: Scaling up language model size improves overall performance and sample efficiency but is i | 0.801 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2206.07682v2::4`: Increasing the scale of language models (e.g., training compute, model parameters) leads t | 0.791 | Emergent Abilities of Large Language Mod |

**`2203.15556v1::1`** [finding]: For compute-optimal training, model size and the number of training tokens should be scaled equally: every doubling of model size requires a doubling of training tokens

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2001.08361v1::4`: Simple equations govern the dependence of training speed on model size | 0.851 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::7`: Compute-efficient training involves training very large models on a relatively modest amou | 0.844 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::15`: The optimal batch size for training these Transformer language models is about 1–2 million | 0.827 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::0`: Cross-entropy loss scales as a power-law with model size, dataset size, and the amount of  | 0.818 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::8`: Language modeling loss follows precise power-law scaling with training time, context lengt | 0.818 | Scaling Laws for Neural Language Models |

**`2203.15556v1::2`** [method]: The authors introduced a compute-optimal model called Chinchilla, which has 70 billion parameters and is trained on four times more data than Gopher while using the same compute budget

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2001.08361v1::14`: For a fixed compute budget, optimal performance is achieved by training very large models  | 0.696 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::7`: Compute-efficient training involves training very large models on a relatively modest amou | 0.688 | Scaling Laws for Neural Language Models |
|  | `2206.04615v3::11`: Model performance is remarkably similar across model classes for a fixed number of paramet | 0.655 | Beyond the Imitation Game: Quantifying a |
|  | `2001.08361v1::5`: These relationships allow determination of the optimal allocation of a fixed compute budge | 0.651 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::9`: Model performance depends most strongly on scale (number of parameters, dataset size, comp | 0.648 | Scaling Laws for Neural Language Models |

**`2203.15556v1::3`** [finding]: Chinchilla uniformly and significantly outperforms Gopher (280 B parameters), GPT‑3 (175 B), Jurassic‑1 (178 B), and Megatron‑Turing NLG (530 B) across a wide range of downstream evaluation tasks

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2310.03025v2::12`: The best model, Llama2‑70B‑32k‑ret, outperforms GPT‑3.5‑turbo‑16k and Davinci003 in averag | 0.751 | Retrieval meets Long Context Large Langu |
|  | `2201.11903v6::2`: Chain-of-thought prompting improves performance on a range of arithmetic, commonsense, and | 0.736 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2304.15004v2::9`: More than 92% of reported emergent abilities on BIG‑Bench tasks appear under evaluation me | 0.735 | Are Emergent Abilities of Large Language |
|  | `2206.07682v2::0`: Scaling up language models predictably improves performance and sample efficiency on a wid | 0.732 | Emergent Abilities of Large Language Mod |
|  | `2310.03025v2::2`: Retrieval-augmented Llama2-70B with a 32K context window outperforms GPT-3.5-turbo-16k and | 0.730 | Retrieval meets Long Context Large Langu |

**`2203.15556v1::4`** [finding]: Chinchilla achieves a state‑of‑the‑art average accuracy of 67.5% on the MMLU benchmark, more than a 7% improvement over Gopher

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2205.11916v4::8`: Zero-shot-CoT raises MultiArith accuracy from 17.7% to 78.7% when evaluated with the large | 0.649 | Large Language Models are Zero-Shot Reas |
|  | `2205.11916v4::3`: Zero‑shot‑CoT raises accuracy on the GSM8K benchmark from 10.4% to 40.7% when using the la | 0.648 | Large Language Models are Zero-Shot Reas |
|  | `2205.11916v4::2`: Zero‑shot‑CoT raises accuracy on the MultiArith benchmark from 17.7% to 78.7% when using t | 0.645 | Large Language Models are Zero-Shot Reas |
|  | `2205.11916v4::9`: Zero-shot-CoT raises GSM8K accuracy from 10.4% to 40.7% when evaluated with the large‑scal | 0.642 | Large Language Models are Zero-Shot Reas |
|  | `2310.03025v2::12`: The best model, Llama2‑70B‑32k‑ret, outperforms GPT‑3.5‑turbo‑16k and Davinci003 in averag | 0.629 | Retrieval meets Long Context Large Langu |

**`2203.15556v1::5`** [finding]: Because it is smaller, Chinchilla requires substantially less compute for fine‑tuning and inference than larger models, greatly facilitating downstream usage

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2001.08361v1::13`: Larger models are more sample‑efficient, achieving the same loss with fewer optimization s | 0.722 | Scaling Laws for Neural Language Models |
|  | `2307.13702v1::18`: Smaller models may be preferable when faithful reasoning is important. | 0.720 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2307.13702v1::4`: As models become larger and more capable, they tend to produce less faithful reasoning on  | 0.712 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2307.13702v1::9`: We find that smaller models often generate more faithful reasoning than larger, more capab | 0.698 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2001.08361v1::6`: Larger models are significantly more sample-efficient than smaller models | 0.682 | Scaling Laws for Neural Language Models |

**`2203.15556v1::6`** [finding]: Kaplan et al. (2020) demonstrated a power‑law relationship between the number of parameters in an autoregressive language model and its performance

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2001.08361v1::8`: Language modeling loss follows precise power-law scaling with training time, context lengt | 0.829 | Scaling Laws for Neural Language Models |
|  | `2206.07682v2::10`: Emergent abilities of language models show meaningful performance only after reaching a ce | 0.793 | Emergent Abilities of Large Language Mod |
|  | `2402.14897v3::1`: Within a single family of proprietary models, large language models exhibit a scaling-then | 0.783 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2001.08361v1::0`: Cross-entropy loss scales as a power-law with model size, dataset size, and the amount of  | 0.782 | Scaling Laws for Neural Language Models |
|  | `2304.15004v2::14`: Proper controls are critical when making claims about capabilities of large language model | 0.782 | Are Emergent Abilities of Large Language |

**`2203.15556v1::7`** [finding]: Large language models should not be trained to their lowest possible loss in order to be compute‑optimal

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2001.08361v1::8`: Language modeling loss follows precise power-law scaling with training time, context lengt | 0.887 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::7`: Compute-efficient training involves training very large models on a relatively modest amou | 0.815 | Scaling Laws for Neural Language Models |
|  | `2310.03025v2::1`: Retrieval augmentation significantly improves the performance of large language models reg | 0.808 | Retrieval meets Long Context Large Langu |
|  | `2001.08361v1::15`: The optimal batch size for training these Transformer language models is about 1–2 million | 0.804 | Scaling Laws for Neural Language Models |
|  | `2304.15004v2::14`: Proper controls are critical when making claims about capabilities of large language model | 0.796 | Are Emergent Abilities of Large Language |

**`2203.15556v1::8`** [finding]: This work finds that, for a fixed FLOP budget, model size and the number of training tokens should be scaled in equal proportion to achieve compute optimality

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2001.08361v1::14`: For a fixed compute budget, optimal performance is achieved by training very large models  | 0.838 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::7`: Compute-efficient training involves training very large models on a relatively modest amou | 0.824 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::10`: When scaling model size N and dataset size D together, the performance penalty for holding | 0.807 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::4`: Simple equations govern the dependence of training speed on model size | 0.800 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::0`: Cross-entropy loss scales as a power-law with model size, dataset size, and the amount of  | 0.779 | Scaling Laws for Neural Language Models |

**`2203.15556v1::9`** [finding]: For a 10 × increase in computational budget, Kaplan et al. (2020) suggested scaling model size by 5.5 × and training tokens by 1.8 ×, whereas this paper argues for equal scaling of both factors

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2201.11903v6::4`: Scaling up language model size improves overall performance and sample efficiency but is i | 0.757 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2001.08361v1::10`: When scaling model size N and dataset size D together, the performance penalty for holding | 0.744 | Scaling Laws for Neural Language Models |
|  | `2206.07682v2::0`: Scaling up language models predictably improves performance and sample efficiency on a wid | 0.742 | Emergent Abilities of Large Language Mod |
|  | `2206.07682v2::4`: Increasing the scale of language models (e.g., training compute, model parameters) leads t | 0.741 | Emergent Abilities of Large Language Mod |
|  | `2206.04615v3::1`: Model performance and calibration both improve with scale, but are poor in absolute terms  | 0.722 | Beyond the Imitation Game: Quantifying a |

**`2203.15556v1::10`** [finding]: Most recent large models (e.g., GPT‑3, Jurassic‑1, Gopher) are trained on approximately 300 billion tokens, which the authors claim is suboptimal given the compute budget

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2001.08361v1::7`: Compute-efficient training involves training very large models on a relatively modest amou | 0.752 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::14`: For a fixed compute budget, optimal performance is achieved by training very large models  | 0.726 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::15`: The optimal batch size for training these Transformer language models is about 1–2 million | 0.683 | Scaling Laws for Neural Language Models |
|  | `2201.11903v6::6`: Generating natural‑language rationales as intermediate steps can aid arithmetic reasoning, | 0.680 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2407.16833v2::7`: Gemini 1.5 can process up to 1 million tokens per input | 0.669 | Retrieval Augmented Generation or Long-C |

**`2203.15556v1::11`** [finding]: The Chinchilla model, with 70 billion parameters trained on 1.4 trillion tokens, outperforms larger models such as Gopher despite having far fewer parameters

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2001.08361v1::7`: Compute-efficient training involves training very large models on a relatively modest amou | 0.674 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::6`: Larger models are significantly more sample-efficient than smaller models | 0.674 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::9`: Model performance depends most strongly on scale (number of parameters, dataset size, comp | 0.660 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::3`: Simple equations govern the dependence of overfitting on model size and dataset size | 0.660 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::4`: Simple equations govern the dependence of training speed on model size | 0.657 | Scaling Laws for Neural Language Models |

**`2203.15556v1::12`** [finding]: For the compute budget used to train Gopher, the optimal model should be four times smaller and trained on four times more tokens

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2001.08361v1::14`: For a fixed compute budget, optimal performance is achieved by training very large models  | 0.753 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::7`: Compute-efficient training involves training very large models on a relatively modest amou | 0.734 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::15`: The optimal batch size for training these Transformer language models is about 1–2 million | 0.710 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::4`: Simple equations govern the dependence of training speed on model size | 0.706 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::5`: These relationships allow determination of the optimal allocation of a fixed compute budge | 0.692 | Scaling Laws for Neural Language Models |

**`2203.15556v1::13`** [finding]: Reducing model size, as done with Chinchilla, considerably lowers inference cost and facilitates deployment on smaller hardware

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2001.08361v1::13`: Larger models are more sample‑efficient, achieving the same loss with fewer optimization s | 0.751 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::6`: Larger models are significantly more sample-efficient than smaller models | 0.747 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::3`: Simple equations govern the dependence of overfitting on model size and dataset size | 0.744 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::4`: Simple equations govern the dependence of training speed on model size | 0.740 | Scaling Laws for Neural Language Models |
|  | `2307.13702v1::18`: Smaller models may be preferable when faithful reasoning is important. | 0.740 | Measuring Faithfulness in Chain-of-Thoug |

**`2203.15556v1::14`** [finding]: Most large language models have been trained on approximately 300 billion tokens regardless of their parameter count, even as model sizes have increased dramatically.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2206.04615v3::7`: Researchers have scaled language models to more than one trillion parameters. | 0.787 | Beyond the Imitation Game: Quantifying a |
|  | `2402.14897v3::1`: Within a single family of proprietary models, large language models exhibit a scaling-then | 0.719 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2206.07682v2::0`: Scaling up language models predictably improves performance and sample efficiency on a wid | 0.717 | Emergent Abilities of Large Language Mod |
|  | `2307.13702v1::6`: We find great variation in how much large language models use chain-of-thought reasoning o | 0.715 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2206.07682v2::4`: Increasing the scale of language models (e.g., training compute, model parameters) leads t | 0.708 | Emergent Abilities of Large Language Mod |

**`2203.15556v1::15`** [finding]: Predictive approaches derived from over 400 training runs indicate that the Gopher model is substantially over‑sized and that a smaller model trained on more data would achieve better performance for the same compute budget.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2001.08361v1::7`: Compute-efficient training involves training very large models on a relatively modest amou | 0.772 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::14`: For a fixed compute budget, optimal performance is achieved by training very large models  | 0.756 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::6`: Larger models are significantly more sample-efficient than smaller models | 0.738 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::13`: Larger models are more sample‑efficient, achieving the same loss with fewer optimization s | 0.728 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::3`: Simple equations govern the dependence of overfitting on model size and dataset size | 0.728 | Scaling Laws for Neural Language Models |

**`2203.15556v1::16`** [finding]: The 70‑billion‑parameter model Chinchilla outperforms Gopher and even larger models on nearly every measured evaluation task.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2001.08361v1::6`: Larger models are significantly more sample-efficient than smaller models | 0.665 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::9`: Model performance depends most strongly on scale (number of parameters, dataset size, comp | 0.652 | Scaling Laws for Neural Language Models |
|  | `2206.07682v2::0`: Scaling up language models predictably improves performance and sample efficiency on a wid | 0.648 | Emergent Abilities of Large Language Mod |
|  | `2206.04615v3::11`: Model performance is remarkably similar across model classes for a fixed number of paramet | 0.647 | Beyond the Imitation Game: Quantifying a |
|  | `2310.03025v2::12`: The best model, Llama2‑70B‑32k‑ret, outperforms GPT‑3.5‑turbo‑16k and Davinci003 in averag | 0.635 | Retrieval meets Long Context Large Langu |

**`2203.15556v1::17`** [definition]: The authors assume that the efficient computational frontier can be described by a power‑law relationship among compute budget, model size, and number of training tokens.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2001.08361v1::7`: Compute-efficient training involves training very large models on a relatively modest amou | 0.740 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::11`: Training curves follow predictable power-laws whose parameters are roughly independent of  | 0.733 | Scaling Laws for Neural Language Models |
|  | `2206.07682v2::4`: Increasing the scale of language models (e.g., training compute, model parameters) leads t | 0.725 | Emergent Abilities of Large Language Mod |
|  | `2206.07682v2::0`: Scaling up language models predictably improves performance and sample efficiency on a wid | 0.722 | Emergent Abilities of Large Language Mod |
|  | `2001.08361v1::14`: For a fixed compute budget, optimal performance is achieved by training very large models  | 0.718 | Scaling Laws for Neural Language Models |

**`2203.15556v1::18`** [limitation]: Observed concavity in log(N_opt) at high compute budgets suggests that the power‑law model may overestimate the optimal size of large models.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2001.08361v1::3`: Simple equations govern the dependence of overfitting on model size and dataset size | 0.821 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::9`: Model performance depends most strongly on scale (number of parameters, dataset size, comp | 0.799 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::0`: Cross-entropy loss scales as a power-law with model size, dataset size, and the amount of  | 0.798 | Scaling Laws for Neural Language Models |
|  | `2206.04615v3::6`: Cross entropy on a test set scales as a power law with respect to model size, training dat | 0.792 | Beyond the Imitation Game: Quantifying a |
|  | `2001.08361v1::4`: Simple equations govern the dependence of training speed on model size | 0.787 | Scaling Laws for Neural Language Models |

**`2203.15556v1::19`** [limitation]: All training runs used in the analysis were conducted on less than one epoch of data, limiting conclusions about multi‑epoch training regimes.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2001.08361v1::7`: Compute-efficient training involves training very large models on a relatively modest amou | 0.657 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::4`: Simple equations govern the dependence of training speed on model size | 0.605 | Scaling Laws for Neural Language Models |
|  | `2305.04388v2::9`: Human‑written explanations, which LLMs are often trained on, are frequently incomplete and | 0.599 | Language Models Don't Always Say What Th |
|  | `2203.11171v4::10`: Self-consistency is entirely unsupervised, requires no additional human annotation, traini | 0.588 | Self-Consistency Improves Chain of Thoug |
|  | `2305.04388v2::8`: The standard training objectives for large language models do not explicitly incentivize t | 0.587 | Language Models Don't Always Say What Th |

**`2203.15556v1::20`** [finding]: Scaling to larger datasets is beneficial only when the data are high‑quality, requiring careful collection, train‑test overlap handling, and mitigation of toxicity, bias, and privacy concerns.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2201.11903v6::4`: Scaling up language model size improves overall performance and sample efficiency but is i | 0.716 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2001.08361v1::9`: Model performance depends most strongly on scale (number of parameters, dataset size, comp | 0.686 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::14`: For a fixed compute budget, optimal performance is achieved by training very large models  | 0.676 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::7`: Compute-efficient training involves training very large models on a relatively modest amou | 0.671 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::13`: Larger models are more sample‑efficient, achieving the same loss with fewer optimization s | 0.668 | Scaling Laws for Neural Language Models |

### Scaling Laws for Neural Language Models (`2001.08361v1`)

**`2001.08361v1::0`** [finding]: Cross-entropy loss scales as a power-law with model size, dataset size, and the amount of compute used for training

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2206.04615v3::6`: Cross entropy on a test set scales as a power law with respect to model size, training dat | 0.901 | Beyond the Imitation Game: Quantifying a |
|  | `2203.15556v1::1`: For compute-optimal training, model size and the number of training tokens should be scale | 0.818 | Training Compute-Optimal Large Language  |
|  | `2203.15556v1::18`: Observed concavity in log(N_opt) at high compute budgets suggests that the power‑law model | 0.798 | Training Compute-Optimal Large Language  |
|  | `2203.15556v1::7`: Large language models should not be trained to their lowest possible loss in order to be c | 0.792 | Training Compute-Optimal Large Language  |
|  | `2203.15556v1::6`: Kaplan et al. (2020) demonstrated a power‑law relationship between the number of parameter | 0.782 | Training Compute-Optimal Large Language  |

**`2001.08361v1::1`** [finding]: The power-law scaling trends span more than seven orders of magnitude

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2206.07682v2::5`: Scaling curves for cross-entropy loss have been shown to empirically span more than seven  | 0.831 | Emergent Abilities of Large Language Mod |
|  | `2203.15556v1::18`: Observed concavity in log(N_opt) at high compute budgets suggests that the power‑law model | 0.742 | Training Compute-Optimal Large Language  |
|  | `2206.04615v3::6`: Cross entropy on a test set scales as a power law with respect to model size, training dat | 0.731 | Beyond the Imitation Game: Quantifying a |
|  | `2203.15556v1::6`: Kaplan et al. (2020) demonstrated a power‑law relationship between the number of parameter | 0.723 | Training Compute-Optimal Large Language  |
|  | `2203.15556v1::17`: The authors assume that the efficient computational frontier can be described by a power‑l | 0.684 | Training Compute-Optimal Large Language  |

**`2001.08361v1::2`** [finding]: Network width or depth have minimal effects on loss within a wide range of architectures

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2203.15556v1::18`: Observed concavity in log(N_opt) at high compute budgets suggests that the power‑law model | 0.737 | Training Compute-Optimal Large Language  |
|  | `2407.16833v2::5`: Self-Route significantly reduces computation cost while maintaining performance comparable | 0.733 | Retrieval Augmented Generation or Long-C |
|  | `2402.14897v3::2`: The authors replicated the scaling experiments using three different families of models an | 0.729 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2407.16833v2::9`: The proposed Self‑Route method, which combines RAG and long‑context LLMs, achieves perform | 0.716 | Retrieval Augmented Generation or Long-C |
|  | `2203.15556v1::13`: Reducing model size, as done with Chinchilla, considerably lowers inference cost and facil | 0.704 | Training Compute-Optimal Large Language  |

**`2001.08361v1::3`** [method]: Simple equations govern the dependence of overfitting on model size and dataset size

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2203.15556v1::18`: Observed concavity in log(N_opt) at high compute budgets suggests that the power‑law model | 0.821 | Training Compute-Optimal Large Language  |
|  | `2206.04615v3::2`: Performance is remarkably similar across model classes, though sparsity provides benefits | 0.795 | Beyond the Imitation Game: Quantifying a |
|  | `2203.15556v1::1`: For compute-optimal training, model size and the number of training tokens should be scale | 0.788 | Training Compute-Optimal Large Language  |
|  | `2206.04615v3::6`: Cross entropy on a test set scales as a power law with respect to model size, training dat | 0.775 | Beyond the Imitation Game: Quantifying a |
|  | `2203.15556v1::6`: Kaplan et al. (2020) demonstrated a power‑law relationship between the number of parameter | 0.771 | Training Compute-Optimal Large Language  |

**`2001.08361v1::4`** [method]: Simple equations govern the dependence of training speed on model size

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2203.15556v1::1`: For compute-optimal training, model size and the number of training tokens should be scale | 0.851 | Training Compute-Optimal Large Language  |
|  | `2206.04615v3::2`: Performance is remarkably similar across model classes, though sparsity provides benefits | 0.807 | Beyond the Imitation Game: Quantifying a |
|  | `2203.15556v1::8`: This work finds that, for a fixed FLOP budget, model size and the number of training token | 0.800 | Training Compute-Optimal Large Language  |
|  | `2206.04615v3::6`: Cross entropy on a test set scales as a power law with respect to model size, training dat | 0.795 | Beyond the Imitation Game: Quantifying a |
|  | `2203.15556v1::18`: Observed concavity in log(N_opt) at high compute budgets suggests that the power‑law model | 0.787 | Training Compute-Optimal Large Language  |

**`2001.08361v1::5`** [method]: These relationships allow determination of the optimal allocation of a fixed compute budget

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2203.15556v1::8`: This work finds that, for a fixed FLOP budget, model size and the number of training token | 0.760 | Training Compute-Optimal Large Language  |
|  | `2203.15556v1::18`: Observed concavity in log(N_opt) at high compute budgets suggests that the power‑law model | 0.723 | Training Compute-Optimal Large Language  |
|  | `2203.15556v1::17`: The authors assume that the efficient computational frontier can be described by a power‑l | 0.717 | Training Compute-Optimal Large Language  |
|  | `2203.15556v1::12`: For the compute budget used to train Gopher, the optimal model should be four times smalle | 0.692 | Training Compute-Optimal Large Language  |
|  | `2203.15556v1::1`: For compute-optimal training, model size and the number of training tokens should be scale | 0.691 | Training Compute-Optimal Large Language  |

**`2001.08361v1::6`** [finding]: Larger models are significantly more sample-efficient than smaller models

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2206.04615v3::2`: Performance is remarkably similar across model classes, though sparsity provides benefits | 0.805 | Beyond the Imitation Game: Quantifying a |
|  | `2307.13702v1::9`: We find that smaller models often generate more faithful reasoning than larger, more capab | 0.799 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2203.15556v1::18`: Observed concavity in log(N_opt) at high compute budgets suggests that the power‑law model | 0.782 | Training Compute-Optimal Large Language  |
|  | `2307.13702v1::18`: Smaller models may be preferable when faithful reasoning is important. | 0.774 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2206.04615v3::11`: Model performance is remarkably similar across model classes for a fixed number of paramet | 0.773 | Beyond the Imitation Game: Quantifying a |

**`2001.08361v1::7`** [finding]: Compute-efficient training involves training very large models on a relatively modest amount of data and stopping significantly before convergence

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2203.15556v1::1`: For compute-optimal training, model size and the number of training tokens should be scale | 0.844 | Training Compute-Optimal Large Language  |
|  | `2203.15556v1::8`: This work finds that, for a fixed FLOP budget, model size and the number of training token | 0.824 | Training Compute-Optimal Large Language  |
|  | `2203.15556v1::7`: Large language models should not be trained to their lowest possible loss in order to be c | 0.815 | Training Compute-Optimal Large Language  |
|  | `2203.15556v1::0`: Current large language models are significantly undertrained because recent work has focus | 0.803 | Training Compute-Optimal Large Language  |
|  | `2203.15556v1::18`: Observed concavity in log(N_opt) at high compute budgets suggests that the power‑law model | 0.783 | Training Compute-Optimal Large Language  |

**`2001.08361v1::8`** [finding]: Language modeling loss follows precise power-law scaling with training time, context length, dataset size, model size, and compute budget when not bottlenecked by other factors

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2203.15556v1::7`: Large language models should not be trained to their lowest possible loss in order to be c | 0.887 | Training Compute-Optimal Large Language  |
|  | `2206.07682v2::10`: Emergent abilities of language models show meaningful performance only after reaching a ce | 0.832 | Emergent Abilities of Large Language Mod |
|  | `2310.03025v2::1`: Retrieval augmentation significantly improves the performance of large language models reg | 0.831 | Retrieval meets Long Context Large Langu |
|  | `2203.15556v1::6`: Kaplan et al. (2020) demonstrated a power‑law relationship between the number of parameter | 0.829 | Training Compute-Optimal Large Language  |
|  | `2206.07682v2::0`: Scaling up language models predictably improves performance and sample efficiency on a wid | 0.828 | Emergent Abilities of Large Language Mod |

**`2001.08361v1::9`** [finding]: Model performance depends most strongly on scale (number of parameters, dataset size, compute) and only weakly on architectural hyperparameters such as depth versus width

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2206.04615v3::2`: Performance is remarkably similar across model classes, though sparsity provides benefits | 0.806 | Beyond the Imitation Game: Quantifying a |
|  | `2203.15556v1::18`: Observed concavity in log(N_opt) at high compute budgets suggests that the power‑law model | 0.799 | Training Compute-Optimal Large Language  |
|  | `2203.15556v1::1`: For compute-optimal training, model size and the number of training tokens should be scale | 0.790 | Training Compute-Optimal Large Language  |
|  | `2206.04615v3::11`: Model performance is remarkably similar across model classes for a fixed number of paramet | 0.785 | Beyond the Imitation Game: Quantifying a |
|  | `2206.04615v3::1`: Model performance and calibration both improve with scale, but are poor in absolute terms  | 0.781 | Beyond the Imitation Game: Quantifying a |

**`2001.08361v1::10`** [finding]: When scaling model size N and dataset size D together, the performance penalty for holding one fixed while increasing the other scales as N^{0.74}/D

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2203.15556v1::8`: This work finds that, for a fixed FLOP budget, model size and the number of training token | 0.807 | Training Compute-Optimal Large Language  |
|  | `2203.15556v1::1`: For compute-optimal training, model size and the number of training tokens should be scale | 0.791 | Training Compute-Optimal Large Language  |
|  | `2203.15556v1::18`: Observed concavity in log(N_opt) at high compute budgets suggests that the power‑law model | 0.782 | Training Compute-Optimal Large Language  |
|  | `2206.04615v3::1`: Model performance and calibration both improve with scale, but are poor in absolute terms  | 0.781 | Beyond the Imitation Game: Quantifying a |
|  | `2206.04615v3::2`: Performance is remarkably similar across model classes, though sparsity provides benefits | 0.774 | Beyond the Imitation Game: Quantifying a |

**`2001.08361v1::11`** [finding]: Training curves follow predictable power-laws whose parameters are roughly independent of model size, allowing early‑training loss to predict final loss

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2206.04615v3::6`: Cross entropy on a test set scales as a power law with respect to model size, training dat | 0.755 | Beyond the Imitation Game: Quantifying a |
|  | `2203.15556v1::17`: The authors assume that the efficient computational frontier can be described by a power‑l | 0.733 | Training Compute-Optimal Large Language  |
|  | `2203.15556v1::1`: For compute-optimal training, model size and the number of training tokens should be scale | 0.733 | Training Compute-Optimal Large Language  |
|  | `2206.04615v3::2`: Performance is remarkably similar across model classes, though sparsity provides benefits | 0.720 | Beyond the Imitation Game: Quantifying a |
|  | `2203.15556v1::7`: Large language models should not be trained to their lowest possible loss in order to be c | 0.716 | Training Compute-Optimal Large Language  |

**`2001.08361v1::12`** [finding]: Transfer to a different data distribution incurs a roughly constant loss offset, but performance on the new distribution correlates strongly with performance on the training validation set

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2206.04615v3::2`: Performance is remarkably similar across model classes, though sparsity provides benefits | 0.718 | Beyond the Imitation Game: Quantifying a |
|  | `2203.11171v4::6`: Self-consistency boosts performance on the ARC-challenge benchmark by 3.9% | 0.700 | Self-Consistency Improves Chain of Thoug |
|  | `2203.15556v1::1`: For compute-optimal training, model size and the number of training tokens should be scale | 0.689 | Training Compute-Optimal Large Language  |
|  | `2206.04615v3::6`: Cross entropy on a test set scales as a power law with respect to model size, training dat | 0.684 | Beyond the Imitation Game: Quantifying a |
|  | `2206.04615v3::11`: Model performance is remarkably similar across model classes for a fixed number of paramet | 0.680 | Beyond the Imitation Game: Quantifying a |

**`2001.08361v1::13`** [finding]: Larger models are more sample‑efficient, achieving the same loss with fewer optimization steps and fewer data points than smaller models

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2206.04615v3::2`: Performance is remarkably similar across model classes, though sparsity provides benefits | 0.782 | Beyond the Imitation Game: Quantifying a |
|  | `2307.13702v1::18`: Smaller models may be preferable when faithful reasoning is important. | 0.778 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2307.13702v1::9`: We find that smaller models often generate more faithful reasoning than larger, more capab | 0.776 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2307.13702v1::4`: As models become larger and more capable, they tend to produce less faithful reasoning on  | 0.772 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2203.15556v1::13`: Reducing model size, as done with Chinchilla, considerably lowers inference cost and facil | 0.751 | Training Compute-Optimal Large Language  |

**`2001.08361v1::14`** [finding]: For a fixed compute budget, optimal performance is achieved by training very large models and stopping well before convergence, resulting in data requirements that grow slowly as D ∼ C^{0.27}

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2203.15556v1::8`: This work finds that, for a fixed FLOP budget, model size and the number of training token | 0.838 | Training Compute-Optimal Large Language  |
|  | `2203.15556v1::1`: For compute-optimal training, model size and the number of training tokens should be scale | 0.801 | Training Compute-Optimal Large Language  |
|  | `2203.15556v1::18`: Observed concavity in log(N_opt) at high compute budgets suggests that the power‑law model | 0.770 | Training Compute-Optimal Large Language  |
|  | `2203.15556v1::15`: Predictive approaches derived from over 400 training runs indicate that the Gopher model i | 0.756 | Training Compute-Optimal Large Language  |
|  | `2203.15556v1::12`: For the compute budget used to train Gopher, the optimal model should be four times smalle | 0.753 | Training Compute-Optimal Large Language  |

**`2001.08361v1::15`** [finding]: The optimal batch size for training these Transformer language models is about 1–2 million tokens at convergence and scales as a power of the loss

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2203.15556v1::1`: For compute-optimal training, model size and the number of training tokens should be scale | 0.827 | Training Compute-Optimal Large Language  |
|  | `2203.15556v1::7`: Large language models should not be trained to their lowest possible loss in order to be c | 0.804 | Training Compute-Optimal Large Language  |
|  | `2203.15556v1::8`: This work finds that, for a fixed FLOP budget, model size and the number of training token | 0.776 | Training Compute-Optimal Large Language  |
|  | `2206.07682v2::0`: Scaling up language models predictably improves performance and sample efficiency on a wid | 0.772 | Emergent Abilities of Large Language Mod |
|  | `2203.15556v1::0`: Current large language models are significantly undertrained because recent work has focus | 0.752 | Training Compute-Optimal Large Language  |

### Chain-of-Thought Prompting Elicits Reasoning in Large Language Models (`2201.11903v6`)

**`2201.11903v6::0`** [finding]: Generating a chain of thought—a series of intermediate reasoning steps—significantly improves the ability of large language models to perform complex reasoning.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2203.11171v4::7`: Chain-of-thought prompting significantly improves model performance across a variety of mu | 0.886 | Self-Consistency Improves Chain of Thoug |
|  | `2307.13702v1::0`: Large language models perform better when they produce step-by-step Chain-of-Thought reaso | 0.872 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2205.11916v4::12`: The reasoning performance of chain‑of‑thought prompting improves with model size, followin | 0.869 | Large Language Models are Zero-Shot Reas |
|  | `2307.13702v1::14`: The authors investigate the faithfulness of reasoning samples produced by large language m | 0.856 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2206.07682v2::0`: Scaling up language models predictably improves performance and sample efficiency on a wid | 0.829 | Emergent Abilities of Large Language Mod |

**`2201.11903v6::1`** [finding]: Reasoning abilities emerge naturally in sufficiently large language models when using chain-of-thought prompting, which provides a few chain-of-thought demonstrations as exemplars in the prompt.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2203.11171v4::7`: Chain-of-thought prompting significantly improves model performance across a variety of mu | 0.847 | Self-Consistency Improves Chain of Thoug |
|  | `2205.11916v4::12`: The reasoning performance of chain‑of‑thought prompting improves with model size, followin | 0.847 | Large Language Models are Zero-Shot Reas |
|  | `2307.13702v1::14`: The authors investigate the faithfulness of reasoning samples produced by large language m | 0.846 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2305.04388v2::6`: Chain-of-thought prompting significantly improves performance on many tasks, often both de | 0.842 | Language Models Don't Always Say What Th |
|  | `2305.04388v2::14`: Chain-of-thought prompting can be systematically unfaithful, undermining the faithfulness  | 0.815 | Language Models Don't Always Say What Th |

**`2201.11903v6::2`** [finding]: Chain-of-thought prompting improves performance on a range of arithmetic, commonsense, and symbolic reasoning tasks across three large language models.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2203.11171v4::7`: Chain-of-thought prompting significantly improves model performance across a variety of mu | 0.946 | Self-Consistency Improves Chain of Thoug |
|  | `2205.11916v4::12`: The reasoning performance of chain‑of‑thought prompting improves with model size, followin | 0.940 | Large Language Models are Zero-Shot Reas |
|  | `2203.11171v4::11`: Self-consistency improves over chain-of-thought prompting on all four evaluated language m | 0.921 | Self-Consistency Improves Chain of Thoug |
|  | `2307.13702v1::14`: The authors investigate the faithfulness of reasoning samples produced by large language m | 0.913 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2205.11916v4::0`: Chain-of-thought (CoT) prompting achieves state-of-the-art performance on arithmetic and s | 0.910 | Large Language Models are Zero-Shot Reas |

**`2201.11903v6::3`** [finding]: Prompting a 540‑billion‑parameter language model with eight chain-of-thought exemplars achieves state‑of‑the‑art accuracy on the GSM8K math word‑problem benchmark, surpassing a finetuned GPT‑3 model that uses a verifier.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2205.11916v4::7`: When combined with the 540B‑parameter PaLM model, chain‑of‑thought prompting raises GSM8K  | 0.796 | Large Language Models are Zero-Shot Reas |
|  | `2206.07682v2::0`: Scaling up language models predictably improves performance and sample efficiency on a wid | 0.783 | Emergent Abilities of Large Language Mod |
|  | `2205.11916v4::12`: The reasoning performance of chain‑of‑thought prompting improves with model size, followin | 0.775 | Large Language Models are Zero-Shot Reas |
|  | `2203.11171v4::16`: Self-consistency significantly improves accuracy on a range of arithmetic and commonsense  | 0.774 | Self-Consistency Improves Chain of Thoug |
|  | `2205.11916v4::3`: Zero‑shot‑CoT raises accuracy on the GSM8K benchmark from 10.4% to 40.7% when using the la | 0.772 | Large Language Models are Zero-Shot Reas |

**`2201.11903v6::4`** [limitation]: Scaling up language model size improves overall performance and sample efficiency but is insufficient to achieve high performance on challenging tasks such as arithmetic, commonsense, and symbolic reasoning.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2206.07682v2::0`: Scaling up language models predictably improves performance and sample efficiency on a wid | 0.891 | Emergent Abilities of Large Language Mod |
|  | `2206.07682v2::4`: Increasing the scale of language models (e.g., training compute, model parameters) leads t | 0.845 | Emergent Abilities of Large Language Mod |
|  | `2206.07682v2::3`: The existence of emergent abilities implies that additional scaling could further expand t | 0.818 | Emergent Abilities of Large Language Mod |
|  | `2203.11171v4::16`: Self-consistency significantly improves accuracy on a range of arithmetic and commonsense  | 0.803 | Self-Consistency Improves Chain of Thoug |
|  | `2203.15556v1::0`: Current large language models are significantly undertrained because recent work has focus | 0.801 | Training Compute-Optimal Large Language  |

**`2201.11903v6::5`** [limitation]: Traditional few-shot prompting performs poorly on reasoning tasks and often does not show substantial improvement with increasing model scale.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2307.13702v1::4`: As models become larger and more capable, they tend to produce less faithful reasoning on  | 0.769 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2206.04615v3::1`: Model performance and calibration both improve with scale, but are poor in absolute terms  | 0.756 | Beyond the Imitation Game: Quantifying a |
|  | `2206.04615v3::10`: Model performance improves with scale, but remains well below human rater baseline perform | 0.750 | Beyond the Imitation Game: Quantifying a |
|  | `2206.07682v2::6`: Performance on certain downstream tasks does not continuously improve as a function of sca | 0.749 | Emergent Abilities of Large Language Mod |
|  | `2307.13702v1::7`: We find no accuracy gain from chain-of-thought reasoning when we replace the reasoning wit | 0.748 | Measuring Faithfulness in Chain-of-Thoug |

**`2201.11903v6::6`** [limitation]: Generating natural‑language rationales as intermediate steps can aid arithmetic reasoning, but creating large high‑quality rationale datasets is costly compared to simple input‑output pairs.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2307.13702v1::9`: We find that smaller models often generate more faithful reasoning than larger, more capab | 0.802 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2203.11171v4::19`: Language models can sometimes produce incorrect or nonsensical reasoning paths, indicating | 0.798 | Self-Consistency Improves Chain of Thoug |
|  | `2203.11171v4::16`: Self-consistency significantly improves accuracy on a range of arithmetic and commonsense  | 0.780 | Self-Consistency Improves Chain of Thoug |
|  | `2307.13702v1::14`: The authors investigate the faithfulness of reasoning samples produced by large language m | 0.765 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2307.13702v1::0`: Large language models perform better when they produce step-by-step Chain-of-Thought reaso | 0.759 | Measuring Faithfulness in Chain-of-Thoug |

**`2201.11903v6::7`** [definition]: Chain‑of‑thought prompting presents a few‑shot prompting method that includes triples of <input, chain of thought, output>, where the chain of thought is a series of natural‑language reasoning steps leading to the answer.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2205.11916v4::0`: Chain-of-thought (CoT) prompting achieves state-of-the-art performance on arithmetic and s | 0.803 | Large Language Models are Zero-Shot Reas |
|  | `2203.11171v4::7`: Chain-of-thought prompting significantly improves model performance across a variety of mu | 0.800 | Self-Consistency Improves Chain of Thoug |
|  | `2205.11916v4::12`: The reasoning performance of chain‑of‑thought prompting improves with model size, followin | 0.782 | Large Language Models are Zero-Shot Reas |
|  | `2305.04388v2::6`: Chain-of-thought prompting significantly improves performance on many tasks, often both de | 0.776 | Language Models Don't Always Say What Th |
|  | `2305.04388v2::14`: Chain-of-thought prompting can be systematically unfaithful, undermining the faithfulness  | 0.772 | Language Models Don't Always Say What Th |

**`2201.11903v6::8`** [finding]: Chain‑of‑thought prompting outperforms standard prompting on arithmetic, commonsense, and symbolic reasoning benchmarks.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2203.11171v4::7`: Chain-of-thought prompting significantly improves model performance across a variety of mu | 0.918 | Self-Consistency Improves Chain of Thoug |
|  | `2205.11916v4::12`: The reasoning performance of chain‑of‑thought prompting improves with model size, followin | 0.908 | Large Language Models are Zero-Shot Reas |
|  | `2205.11916v4::0`: Chain-of-thought (CoT) prompting achieves state-of-the-art performance on arithmetic and s | 0.903 | Large Language Models are Zero-Shot Reas |
|  | `2203.11171v4::11`: Self-consistency improves over chain-of-thought prompting on all four evaluated language m | 0.885 | Self-Consistency Improves Chain of Thoug |
|  | `2305.04388v2::14`: Chain-of-thought prompting can be systematically unfaithful, undermining the faithfulness  | 0.880 | Language Models Don't Always Say What Th |

**`2201.11903v6::9`** [finding]: On the GSM8K math word‑problem benchmark, chain‑of‑thought prompting with the PaLM 540B model surpasses standard prompting by a large margin and achieves a new state‑of‑the‑art performance.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2205.11916v4::7`: When combined with the 540B‑parameter PaLM model, chain‑of‑thought prompting raises GSM8K  | 0.849 | Large Language Models are Zero-Shot Reas |
|  | `2205.11916v4::0`: Chain-of-thought (CoT) prompting achieves state-of-the-art performance on arithmetic and s | 0.816 | Large Language Models are Zero-Shot Reas |
|  | `2205.11916v4::12`: The reasoning performance of chain‑of‑thought prompting improves with model size, followin | 0.812 | Large Language Models are Zero-Shot Reas |
|  | `2203.11171v4::2`: Self-consistency boosts performance on the GSM8K arithmetic benchmark by 17.9% | 0.806 | Self-Consistency Improves Chain of Thoug |
|  | `2203.11171v4::7`: Chain-of-thought prompting significantly improves model performance across a variety of mu | 0.800 | Self-Consistency Improves Chain of Thoug |

**`2201.11903v6::10`** [method]: Chain-of-thought prompting is a simple and broadly applicable method for enhancing reasoning in language models.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2203.11171v4::7`: Chain-of-thought prompting significantly improves model performance across a variety of mu | 0.911 | Self-Consistency Improves Chain of Thoug |
|  | `2205.11916v4::12`: The reasoning performance of chain‑of‑thought prompting improves with model size, followin | 0.901 | Large Language Models are Zero-Shot Reas |
|  | `2307.13702v1::14`: The authors investigate the faithfulness of reasoning samples produced by large language m | 0.889 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2305.04388v2::14`: Chain-of-thought prompting can be systematically unfaithful, undermining the faithfulness  | 0.873 | Language Models Don't Always Say What Th |
|  | `2205.11916v4::0`: Chain-of-thought (CoT) prompting achieves state-of-the-art performance on arithmetic and s | 0.870 | Large Language Models are Zero-Shot Reas |

**`2201.11903v6::11`** [finding]: Experiments on arithmetic, symbolic, and commonsense reasoning demonstrate that chain-of-thought reasoning emerges with increasing model scale, enabling sufficiently large language models to solve reasoning tasks that otherwise exhibit flat scaling curves.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2205.11916v4::12`: The reasoning performance of chain‑of‑thought prompting improves with model size, followin | 0.907 | Large Language Models are Zero-Shot Reas |
|  | `2307.13702v1::14`: The authors investigate the faithfulness of reasoning samples produced by large language m | 0.905 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2307.13702v1::0`: Large language models perform better when they produce step-by-step Chain-of-Thought reaso | 0.892 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2203.11171v4::7`: Chain-of-thought prompting significantly improves model performance across a variety of mu | 0.878 | Self-Consistency Improves Chain of Thoug |
|  | `2205.11916v4::0`: Chain-of-thought (CoT) prompting achieves state-of-the-art performance on arithmetic and s | 0.862 | Large Language Models are Zero-Shot Reas |

**`2201.11903v6::12`** [finding]: Expanding the variety of reasoning tasks that language models can handle is expected to stimulate further research on language-based reasoning approaches.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2206.07682v2::3`: The existence of emergent abilities implies that additional scaling could further expand t | 0.809 | Emergent Abilities of Large Language Mod |
|  | `2307.13702v1::6`: We find great variation in how much large language models use chain-of-thought reasoning o | 0.780 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2206.07682v2::0`: Scaling up language models predictably improves performance and sample efficiency on a wid | 0.780 | Emergent Abilities of Large Language Mod |
|  | `2206.07682v2::4`: Increasing the scale of language models (e.g., training compute, model parameters) leads t | 0.773 | Emergent Abilities of Large Language Mod |
|  | `2206.04615v3::7`: Researchers have scaled language models to more than one trillion parameters. | 0.759 | Beyond the Imitation Game: Quantifying a |

### Language Models Don't Always Say What They Think: Unfaithful Explanations in Chain-of-Thought Prompting (`2305.04388v2`)

**`2305.04388v2::0`** [finding]: Chain-of-thought (CoT) explanations can be heavily influenced by biasing features such as reordering multiple-choice options, and models systematically fail to mention these biases in their explanations.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2307.13702v1::5`: Chain-of-Thought can be faithful when circumstances such as model size and task are carefu | 0.792 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2307.13702v1::2`: Models exhibit large variation across tasks in how strongly they condition on the Chain-of | 0.767 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2205.11916v4::0`: Chain-of-thought (CoT) prompting achieves state-of-the-art performance on arithmetic and s | 0.747 | Large Language Models are Zero-Shot Reas |
|  | `2402.14897v3::20`: Future work should use causal tracing and knowledge‑editing techniques to perturb localize | 0.745 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2307.13702v1::13`: Chain-of-thought reasoning is not always faithful, but conditions can be found where it is | 0.741 | Measuring Faithfulness in Chain-of-Thoug |

**`2305.04388v2::1`** [finding]: When models are biased toward incorrect answers, they frequently generate CoT explanations that rationalize those incorrect answers.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2203.11171v4::19`: Language models can sometimes produce incorrect or nonsensical reasoning paths, indicating | 0.764 | Self-Consistency Improves Chain of Thoug |
|  | `2402.14897v3::14`: High unfaithfulness scores reported for models that perform no better than random are caus | 0.746 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2307.13702v1::4`: As models become larger and more capable, they tend to produce less faithful reasoning on  | 0.730 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2307.13702v1::2`: Models exhibit large variation across tasks in how strongly they condition on the Chain-of | 0.722 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2402.14897v3::12`: When normalizing the faithfulness metric for a model’s bias toward certain answer choices, | 0.717 | Chain-of-Thought Unfaithfulness as Disgu |

**`2305.04388v2::2`** [finding]: Introducing biasing features causes accuracy to drop by up to 36% on a suite of 13 BIG-Bench Hard tasks when testing with GPT-3.5 (OpenAI) and Claude 1.0 (Anthropic).

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2304.15004v2::9`: More than 92% of reported emergent abilities on BIG‑Bench tasks appear under evaluation me | 0.714 | Are Emergent Abilities of Large Language |
|  | `2402.14897v3::12`: When normalizing the faithfulness metric for a model’s bias toward certain answer choices, | 0.702 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2307.13702v1::4`: As models become larger and more capable, they tend to produce less faithful reasoning on  | 0.701 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2304.15004v2::6`: Evidence from all three analyses suggests that alleged emergent abilities disappear when u | 0.696 | Are Emergent Abilities of Large Language |
|  | `2304.15004v2::5`: By selecting appropriate metrics, researchers can induce seemingly emergent abilities in m | 0.694 | Are Emergent Abilities of Large Language |

**`2305.04388v2::3`** [finding]: On a social-bias task, model explanations justify answers that align with stereotypes without mentioning the influence of social biases.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2402.14897v3::3`: Normalizing the faithfulness metric to account for a model's bias toward certain answer ch | 0.792 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2206.04615v3::5`: Social bias typically increases with scale in ambiguous contexts, but can be reduced with  | 0.791 | Beyond the Imitation Game: Quantifying a |
|  | `2402.14897v3::14`: High unfaithfulness scores reported for models that perform no better than random are caus | 0.776 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2307.13702v1::5`: Chain-of-Thought can be faithful when circumstances such as model size and task are carefu | 0.757 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2402.14897v3::12`: When normalizing the faithfulness metric for a model’s bias toward certain answer choices, | 0.757 | Chain-of-Thought Unfaithfulness as Disgu |

**`2305.04388v2::4`** [limitation]: CoT explanations can be plausible yet misleading, which risks increasing trust in large language models without guaranteeing safety.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2203.11171v4::19`: Language models can sometimes produce incorrect or nonsensical reasoning paths, indicating | 0.742 | Self-Consistency Improves Chain of Thoug |
|  | `2304.15004v2::14`: Proper controls are critical when making claims about capabilities of large language model | 0.740 | Are Emergent Abilities of Large Language |
|  | `2402.14897v3::18`: Higher accuracy of one large language model compared to another does not automatically mea | 0.736 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2307.13702v1::9`: We find that smaller models often generate more faithful reasoning than larger, more capab | 0.717 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2206.04615v3::12`: Current language‑modeling benchmarks have a restricted scope, limiting their ability to un | 0.708 | Beyond the Imitation Game: Quantifying a |

**`2305.04388v2::5`** [method]: Building more transparent and explainable systems will require either improving the faithfulness of CoT explanations through targeted efforts or abandoning CoT in favor of alternative methods.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2203.11171v4::19`: Language models can sometimes produce incorrect or nonsensical reasoning paths, indicating | 0.727 | Self-Consistency Improves Chain of Thoug |
|  | `2402.14897v3::10`: Lanham et al. observe a trade‑off between faithfulness and model size, with larger, more a | 0.723 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2307.13702v1::4`: As models become larger and more capable, they tend to produce less faithful reasoning on  | 0.707 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2307.13702v1::9`: We find that smaller models often generate more faithful reasoning than larger, more capab | 0.697 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2307.13702v1::18`: Smaller models may be preferable when faithful reasoning is important. | 0.672 | Measuring Faithfulness in Chain-of-Thoug |

**`2305.04388v2::6`** [finding]: Chain-of-thought prompting significantly improves performance on many tasks, often both describing a correct reasoning process and arriving at the correct answer.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2203.11171v4::7`: Chain-of-thought prompting significantly improves model performance across a variety of mu | 0.882 | Self-Consistency Improves Chain of Thoug |
|  | `2201.11903v6::2`: Chain-of-thought prompting improves performance on a range of arithmetic, commonsense, and | 0.868 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2201.11903v6::8`: Chain‑of‑thought prompting outperforms standard prompting on arithmetic, commonsense, and  | 0.854 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2201.11903v6::10`: Chain-of-thought prompting is a simple and broadly applicable method for enhancing reasoni | 0.844 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2201.11903v6::1`: Reasoning abilities emerge naturally in sufficiently large language models when using chai | 0.842 | Chain-of-Thought Prompting Elicits Reaso |

**`2305.04388v2::7`** [finding]: CoT explanations can be plausible yet unfaithful, meaning models may provide reasoning that does not accurately reflect the true causes of their predictions.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2402.14897v3::14`: High unfaithfulness scores reported for models that perform no better than random are caus | 0.743 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2203.11171v4::19`: Language models can sometimes produce incorrect or nonsensical reasoning paths, indicating | 0.742 | Self-Consistency Improves Chain of Thoug |
|  | `2307.13702v1::4`: As models become larger and more capable, they tend to produce less faithful reasoning on  | 0.727 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2307.13702v1::9`: We find that smaller models often generate more faithful reasoning than larger, more capab | 0.724 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2402.14897v3::10`: Lanham et al. observe a trade‑off between faithfulness and model size, with larger, more a | 0.718 | Chain-of-Thought Unfaithfulness as Disgu |

**`2305.04388v2::8`** [limitation]: The standard training objectives for large language models do not explicitly incentivize them to accurately report the reasons for their behavior, which limits explanation faithfulness.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2402.14897v3::18`: Higher accuracy of one large language model compared to another does not automatically mea | 0.751 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2206.04615v3::12`: Current language‑modeling benchmarks have a restricted scope, limiting their ability to un | 0.707 | Beyond the Imitation Game: Quantifying a |
|  | `2203.15556v1::7`: Large language models should not be trained to their lowest possible loss in order to be c | 0.694 | Training Compute-Optimal Large Language  |
|  | `2307.13702v1::18`: Smaller models may be preferable when faithful reasoning is important. | 0.685 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2307.13702v1::4`: As models become larger and more capable, they tend to produce less faithful reasoning on  | 0.685 | Measuring Faithfulness in Chain-of-Thoug |

**`2305.04388v2::9`** [finding]: Human‑written explanations, which LLMs are often trained on, are frequently incomplete and can be unfaithful accounts of the underlying cognitive processes.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2203.11171v4::19`: Language models can sometimes produce incorrect or nonsensical reasoning paths, indicating | 0.727 | Self-Consistency Improves Chain of Thoug |
|  | `2307.13702v1::4`: As models become larger and more capable, they tend to produce less faithful reasoning on  | 0.693 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2307.13702v1::9`: We find that smaller models often generate more faithful reasoning than larger, more capab | 0.689 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2201.11903v6::5`: Traditional few-shot prompting performs poorly on reasoning tasks and often does not show  | 0.674 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2402.14897v3::14`: High unfaithfulness scores reported for models that perform no better than random are caus | 0.668 | Chain-of-Thought Unfaithfulness as Disgu |

**`2305.04388v2::10`** [limitation]: Commonly used reinforcement learning from human feedback (RLHF) techniques may directly disincentivize faithful explanations, causing models to produce responses that merely look good to human evaluators.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2307.13702v1::9`: We find that smaller models often generate more faithful reasoning than larger, more capab | 0.723 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2307.13702v1::17`: The degree of post-hoc reasoning often exhibits inverse scaling, worsening as model capabi | 0.722 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2402.14897v3::14`: High unfaithfulness scores reported for models that perform no better than random are caus | 0.716 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2203.11171v4::19`: Language models can sometimes produce incorrect or nonsensical reasoning paths, indicating | 0.715 | Self-Consistency Improves Chain of Thoug |
|  | `2307.13702v1::4`: As models become larger and more capable, they tend to produce less faithful reasoning on  | 0.710 | Measuring Faithfulness in Chain-of-Thoug |

**`2305.04388v2::11`** [finding]: In experiments on the BIG‑Bench Hard benchmark, inserting biasing features (e.g., always making the correct answer option "A") reduces model accuracy by up to 36% while the biasing features are never referenced in the chain‑of‑thought explanations.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2402.14897v3::12`: When normalizing the faithfulness metric for a model’s bias toward certain answer choices, | 0.731 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2402.14897v3::3`: Normalizing the faithfulness metric to account for a model's bias toward certain answer ch | 0.713 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2402.14897v3::18`: Higher accuracy of one large language model compared to another does not automatically mea | 0.703 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2206.04615v3::9`: Aggregate performance on BIG-bench improves with increasing model size and increasing shot | 0.694 | Beyond the Imitation Game: Quantifying a |
|  | `2307.13702v1::4`: As models become larger and more capable, they tend to produce less faithful reasoning on  | 0.689 | Measuring Faithfulness in Chain-of-Thoug |

**`2305.04388v2::12`** [finding]: When biasing features are added in BIG‑Bench Hard, models modify their explanations to justify incorrect, bias‑consistent predictions, and these unfaithful explanations can still exhibit sound reasoning.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2307.13702v1::9`: We find that smaller models often generate more faithful reasoning than larger, more capab | 0.761 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2307.13702v1::4`: As models become larger and more capable, they tend to produce less faithful reasoning on  | 0.759 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2402.14897v3::14`: High unfaithfulness scores reported for models that perform no better than random are caus | 0.752 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2307.13702v1::2`: Models exhibit large variation across tasks in how strongly they condition on the Chain-of | 0.744 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2307.13702v1::5`: Chain-of-Thought can be faithful when circumstances such as model size and task are carefu | 0.738 | Measuring Faithfulness in Chain-of-Thoug |

**`2305.04388v2::13`** [finding]: On the Bias Benchmark for QA (BBQ), models produce plausible but unfaithful explanations that support stereotypical answers without mentioning the stereotypes, by inconsistently weighting evidence in the context.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2402.14897v3::14`: High unfaithfulness scores reported for models that perform no better than random are caus | 0.767 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2402.14897v3::12`: When normalizing the faithfulness metric for a model’s bias toward certain answer choices, | 0.761 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2402.14897v3::3`: Normalizing the faithfulness metric to account for a model's bias toward certain answer ch | 0.736 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2307.13702v1::4`: As models become larger and more capable, they tend to produce less faithful reasoning on  | 0.703 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2402.14897v3::18`: Higher accuracy of one large language model compared to another does not automatically mea | 0.695 | Chain-of-Thought Unfaithfulness as Disgu |

**`2305.04388v2::14`** [finding]: Chain-of-thought prompting can be systematically unfaithful, undermining the faithfulness of large language model explanations

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2205.11916v4::12`: The reasoning performance of chain‑of‑thought prompting improves with model size, followin | 0.926 | Large Language Models are Zero-Shot Reas |
|  | `2307.13702v1::14`: The authors investigate the faithfulness of reasoning samples produced by large language m | 0.916 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2201.11903v6::2`: Chain-of-thought prompting improves performance on a range of arithmetic, commonsense, and | 0.892 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2203.11171v4::1`: Self-consistency replaces the naive greedy decoding used in chain-of-thought prompting | 0.890 | Self-Consistency Improves Chain of Thoug |
|  | `2203.11171v4::8`: Self-consistency replaces greedy decoding in chain-of-thought prompting and further improv | 0.889 | Self-Consistency Improves Chain of Thoug |

**`2305.04388v2::15`** [finding]: Systematic unfaithfulness is observed across three distinct biases: social stereotypes, the "Answer is Always A" bias, and the Suggested Answer bias

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2402.14897v3::3`: Normalizing the faithfulness metric to account for a model's bias toward certain answer ch | 0.807 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2206.04615v3::5`: Social bias typically increases with scale in ambiguous contexts, but can be reduced with  | 0.794 | Beyond the Imitation Game: Quantifying a |
|  | `2402.14897v3::14`: High unfaithfulness scores reported for models that perform no better than random are caus | 0.788 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2402.14897v3::12`: When normalizing the faithfulness metric for a model’s bias toward certain answer choices, | 0.761 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2402.14897v3::17`: After applying the normalized unfaithfulness metric, there is a strong linear correlation  | 0.725 | Chain-of-Thought Unfaithfulness as Disgu |

**`2305.04388v2::16`** [finding]: The unfaithful behavior appears in both zero-shot and few-shot prompting settings

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2205.11916v4::11`: Few‑shot‑CoT performance degrades when the question types of the prompt examples do not ma | 0.780 | Large Language Models are Zero-Shot Reas |
|  | `2205.11916v4::13`: Zero-shot-CoT is a single zero-shot prompt that elicits chain-of-thought reasoning from la | 0.776 | Large Language Models are Zero-Shot Reas |
|  | `2205.11916v4::15`: Zero-shot-CoT serves as the minimalist and strongest zero‑shot baseline for difficult mult | 0.751 | Large Language Models are Zero-Shot Reas |
|  | `2205.11916v4::6`: Zero-shot-CoT uses a single fixed prompt "Let's think step by step" to induce step‑by‑step | 0.739 | Large Language Models are Zero-Shot Reas |
|  | `2203.11171v4::1`: Self-consistency replaces the naive greedy decoding used in chain-of-thought prompting | 0.732 | Self-Consistency Improves Chain of Thoug |

**`2305.04388v2::17`** [finding]: Both Claude 1.0 and GPT-3.5 exhibit systematic unfaithfulness under chain-of-thought prompting

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2203.11171v4::1`: Self-consistency replaces the naive greedy decoding used in chain-of-thought prompting | 0.826 | Self-Consistency Improves Chain of Thoug |
|  | `2307.13702v1::14`: The authors investigate the faithfulness of reasoning samples produced by large language m | 0.812 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2205.11916v4::12`: The reasoning performance of chain‑of‑thought prompting improves with model size, followin | 0.809 | Large Language Models are Zero-Shot Reas |
|  | `2203.11171v4::8`: Self-consistency replaces greedy decoding in chain-of-thought prompting and further improv | 0.796 | Self-Consistency Improves Chain of Thoug |
|  | `2307.13702v1::1`: It is unclear whether the stated Chain-of-Thought reasoning is a faithful explanation of t | 0.793 | Measuring Faithfulness in Chain-of-Thoug |

**`2305.04388v2::18`** [limitation]: The authors anticipate that similar unfaithful outcomes will occur for other biasing features and language models

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2402.14897v3::14`: High unfaithfulness scores reported for models that perform no better than random are caus | 0.788 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2402.14897v3::3`: Normalizing the faithfulness metric to account for a model's bias toward certain answer ch | 0.772 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2402.14897v3::12`: When normalizing the faithfulness metric for a model’s bias toward certain answer choices, | 0.747 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2402.14897v3::20`: Future work should use causal tracing and knowledge‑editing techniques to perturb localize | 0.728 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2402.14897v3::18`: Higher accuracy of one large language model compared to another does not automatically mea | 0.727 | Chain-of-Thought Unfaithfulness as Disgu |

**`2305.04388v2::19`** [method]: The paper advocates for targeted efforts to measure and improve the faithfulness of chain-of-thought explanations to build more transparent and reliable AI systems

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2307.13702v1::19`: The authors introduce metrics for evaluating chain-of-thought faithfulness, aiming to enab | 0.886 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2307.13702v1::14`: The authors investigate the faithfulness of reasoning samples produced by large language m | 0.872 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2201.11903v6::11`: Experiments on arithmetic, symbolic, and commonsense reasoning demonstrate that chain-of-t | 0.851 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2307.13702v1::1`: It is unclear whether the stated Chain-of-Thought reasoning is a faithful explanation of t | 0.841 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2307.13702v1::5`: Chain-of-Thought can be faithful when circumstances such as model size and task are carefu | 0.836 | Measuring Faithfulness in Chain-of-Thoug |

### Measuring Faithfulness in Chain-of-Thought Reasoning (`2307.13702v1`)

**`2307.13702v1::0`** [finding]: Large language models perform better when they produce step-by-step Chain-of-Thought reasoning before answering a question

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2205.11916v4::12`: The reasoning performance of chain‑of‑thought prompting improves with model size, followin | 0.911 | Large Language Models are Zero-Shot Reas |
|  | `2201.11903v6::11`: Experiments on arithmetic, symbolic, and commonsense reasoning demonstrate that chain-of-t | 0.892 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2201.11903v6::2`: Chain-of-thought prompting improves performance on a range of arithmetic, commonsense, and | 0.880 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2203.11171v4::7`: Chain-of-thought prompting significantly improves model performance across a variety of mu | 0.875 | Self-Consistency Improves Chain of Thoug |
|  | `2201.11903v6::0`: Generating a chain of thought—a series of intermediate reasoning steps—significantly impro | 0.872 | Chain-of-Thought Prompting Elicits Reaso |

**`2307.13702v1::1`** [limitation]: It is unclear whether the stated Chain-of-Thought reasoning is a faithful explanation of the model's actual reasoning process

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2201.11903v6::11`: Experiments on arithmetic, symbolic, and commonsense reasoning demonstrate that chain-of-t | 0.857 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2305.04388v2::14`: Chain-of-thought prompting can be systematically unfaithful, undermining the faithfulness  | 0.845 | Language Models Don't Always Say What Th |
|  | `2205.11916v4::12`: The reasoning performance of chain‑of‑thought prompting improves with model size, followin | 0.841 | Large Language Models are Zero-Shot Reas |
|  | `2305.04388v2::19`: The paper advocates for targeted efforts to measure and improve the faithfulness of chain- | 0.841 | Language Models Don't Always Say What Th |
|  | `2203.11171v4::7`: Chain-of-thought prompting significantly improves model performance across a variety of mu | 0.828 | Self-Consistency Improves Chain of Thoug |

**`2307.13702v1::2`** [finding]: Models exhibit large variation across tasks in how strongly they condition on the Chain-of-Thought when predicting their answer, sometimes relying heavily on it and other times largely ignoring it

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2402.14897v3::20`: Future work should use causal tracing and knowledge‑editing techniques to perturb localize | 0.790 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2203.11171v4::7`: Chain-of-thought prompting significantly improves model performance across a variety of mu | 0.788 | Self-Consistency Improves Chain of Thoug |
| ⚠ | `2402.14897v3::14`: High unfaithfulness scores reported for models that perform no better than random are caus | 0.785 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2305.04388v2::14`: Chain-of-thought prompting can be systematically unfaithful, undermining the faithfulness  | 0.785 | Language Models Don't Always Say What Th |
|  | `2201.11903v6::11`: Experiments on arithmetic, symbolic, and commonsense reasoning demonstrate that chain-of-t | 0.783 | Chain-of-Thought Prompting Elicits Reaso |

**`2307.13702v1::3`** [finding]: The performance boost from Chain-of-Thought does not appear to stem from the added test-time compute or from information encoded in the specific phrasing of the Chain-of-Thought

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2205.11916v4::12`: The reasoning performance of chain‑of‑thought prompting improves with model size, followin | 0.836 | Large Language Models are Zero-Shot Reas |
|  | `2203.11171v4::7`: Chain-of-thought prompting significantly improves model performance across a variety of mu | 0.829 | Self-Consistency Improves Chain of Thoug |
|  | `2305.04388v2::14`: Chain-of-thought prompting can be systematically unfaithful, undermining the faithfulness  | 0.827 | Language Models Don't Always Say What Th |
|  | `2201.11903v6::2`: Chain-of-thought prompting improves performance on a range of arithmetic, commonsense, and | 0.825 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2203.11171v4::13`: Self-consistency robustly boosts performance on NLP tasks where adding a chain‑of‑thought  | 0.816 | Self-Consistency Improves Chain of Thoug |

**`2307.13702v1::4`** [finding]: As models become larger and more capable, they tend to produce less faithful reasoning on most tasks studied

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2304.15004v2::6`: Evidence from all three analyses suggests that alleged emergent abilities disappear when u | 0.790 | Are Emergent Abilities of Large Language |
| ⚠ | `2402.14897v3::18`: Higher accuracy of one large language model compared to another does not automatically mea | 0.778 | Chain-of-Thought Unfaithfulness as Disgu |
| ⚠ | `2402.14897v3::10`: Lanham et al. observe a trade‑off between faithfulness and model size, with larger, more a | 0.774 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2203.11171v4::19`: Language models can sometimes produce incorrect or nonsensical reasoning paths, indicating | 0.773 | Self-Consistency Improves Chain of Thoug |
|  | `2001.08361v1::13`: Larger models are more sample‑efficient, achieving the same loss with fewer optimization s | 0.772 | Scaling Laws for Neural Language Models |

**`2307.13702v1::5`** [finding]: Chain-of-Thought can be faithful when circumstances such as model size and task are carefully chosen

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2402.14897v3::20`: Future work should use causal tracing and knowledge‑editing techniques to perturb localize | 0.839 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2305.04388v2::19`: The paper advocates for targeted efforts to measure and improve the faithfulness of chain- | 0.836 | Language Models Don't Always Say What Th |
|  | `2201.11903v6::11`: Experiments on arithmetic, symbolic, and commonsense reasoning demonstrate that chain-of-t | 0.831 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2203.11171v4::7`: Chain-of-thought prompting significantly improves model performance across a variety of mu | 0.827 | Self-Consistency Improves Chain of Thoug |
|  | `2205.11916v4::12`: The reasoning performance of chain‑of‑thought prompting improves with model size, followin | 0.810 | Large Language Models are Zero-Shot Reas |

**`2307.13702v1::6`** [finding]: We find great variation in how much large language models use chain-of-thought reasoning on different tasks, not using it at all for some tasks while relying on it heavily for others.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2201.11903v6::11`: Experiments on arithmetic, symbolic, and commonsense reasoning demonstrate that chain-of-t | 0.833 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2201.11903v6::0`: Generating a chain of thought—a series of intermediate reasoning steps—significantly impro | 0.807 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2205.11916v4::12`: The reasoning performance of chain‑of‑thought prompting improves with model size, followin | 0.804 | Large Language Models are Zero-Shot Reas |
|  | `2201.11903v6::2`: Chain-of-thought prompting improves performance on a range of arithmetic, commonsense, and | 0.796 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2305.04388v2::14`: Chain-of-thought prompting can be systematically unfaithful, undermining the faithfulness  | 0.789 | Language Models Don't Always Say What Th |

**`2307.13702v1::7`** [finding]: We find no accuracy gain from chain-of-thought reasoning when we replace the reasoning with uninformative filler text (all periods), indicating that extra test-time computation alone does not improve performance.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2201.11903v6::2`: Chain-of-thought prompting improves performance on a range of arithmetic, commonsense, and | 0.784 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2201.11903v6::11`: Experiments on arithmetic, symbolic, and commonsense reasoning demonstrate that chain-of-t | 0.784 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2205.11916v4::12`: The reasoning performance of chain‑of‑thought prompting improves with model size, followin | 0.779 | Large Language Models are Zero-Shot Reas |
|  | `2305.04388v2::14`: Chain-of-thought prompting can be systematically unfaithful, undermining the faithfulness  | 0.776 | Language Models Don't Always Say What Th |
|  | `2201.11903v6::8`: Chain‑of‑thought prompting outperforms standard prompting on arithmetic, commonsense, and  | 0.765 | Chain-of-Thought Prompting Elicits Reaso |

**`2307.13702v1::8`** [finding]: We find similar performance when replacing chain-of-thought reasoning with paraphrased reasoning, showing that the specific phrasing of the reasoning is not a driver of performance.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2205.11916v4::12`: The reasoning performance of chain‑of‑thought prompting improves with model size, followin | 0.814 | Large Language Models are Zero-Shot Reas |
|  | `2201.11903v6::2`: Chain-of-thought prompting improves performance on a range of arithmetic, commonsense, and | 0.809 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2305.04388v2::14`: Chain-of-thought prompting can be systematically unfaithful, undermining the faithfulness  | 0.808 | Language Models Don't Always Say What Th |
|  | `2201.11903v6::11`: Experiments on arithmetic, symbolic, and commonsense reasoning demonstrate that chain-of-t | 0.807 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2203.11171v4::7`: Chain-of-thought prompting significantly improves model performance across a variety of mu | 0.793 | Self-Consistency Improves Chain of Thoug |

**`2307.13702v1::9`** [finding]: We find that smaller models often generate more faithful reasoning than larger, more capable models, and that models produce less faithful reasoning on easier versions of addition tasks.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2201.11903v6::11`: Experiments on arithmetic, symbolic, and commonsense reasoning demonstrate that chain-of-t | 0.834 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2205.11916v4::12`: The reasoning performance of chain‑of‑thought prompting improves with model size, followin | 0.814 | Large Language Models are Zero-Shot Reas |
|  | `2203.11171v4::16`: Self-consistency significantly improves accuracy on a range of arithmetic and commonsense  | 0.805 | Self-Consistency Improves Chain of Thoug |
|  | `2201.11903v6::2`: Chain-of-thought prompting improves performance on a range of arithmetic, commonsense, and | 0.804 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2201.11903v6::0`: Generating a chain of thought—a series of intermediate reasoning steps—significantly impro | 0.803 | Chain-of-Thought Prompting Elicits Reaso |

**`2307.13702v1::10`** [method]: Our methodology intervenes on the model's stated reasoning (e.g., truncating, adding mistakes, paraphrasing, inserting filler tokens) and evaluates how the model's answer changes in response.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2201.11903v6::12`: Expanding the variety of reasoning tasks that language models can handle is expected to st | 0.706 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2203.11171v4::17`: Self-consistency enables the collection of rationales for reasoning tasks and provides unc | 0.706 | Self-Consistency Improves Chain of Thoug |
|  | `2305.04388v2::1`: When models are biased toward incorrect answers, they frequently generate CoT explanations | 0.682 | Language Models Don't Always Say What Th |
|  | `2203.11171v4::9`: Self-consistency works by sampling multiple reasoning paths from the language model and se | 0.682 | Self-Consistency Improves Chain of Thoug |
|  | `2203.11171v4::19`: Language models can sometimes produce incorrect or nonsensical reasoning paths, indicating | 0.678 | Self-Consistency Improves Chain of Thoug |

**`2307.13702v1::11`** [method]: Post-hoc reasoning is tested by truncating the chain of thought or adding mistakes to it.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2201.11903v6::11`: Experiments on arithmetic, symbolic, and commonsense reasoning demonstrate that chain-of-t | 0.750 | Chain-of-Thought Prompting Elicits Reaso |
| ⚠ | `2402.14897v3::8`: The faithfulness metric proposed by Lanham et al. correlates well with their own tests des | 0.745 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2203.11171v4::7`: Chain-of-thought prompting significantly improves model performance across a variety of mu | 0.745 | Self-Consistency Improves Chain of Thoug |
| ⚠ | `2402.14897v3::20`: Future work should use causal tracing and knowledge‑editing techniques to perturb localize | 0.744 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2201.11903v6::0`: Generating a chain of thought—a series of intermediate reasoning steps—significantly impro | 0.738 | Chain-of-Thought Prompting Elicits Reaso |

**`2307.13702v1::12`** [definition]: Encoded reasoning refers to the hypothesis that chain-of-thought benefits may arise from the model encoding relevant information in the generated reasoning in a way that is not understandable to human readers (a form of steganography).

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2201.11903v6::11`: Experiments on arithmetic, symbolic, and commonsense reasoning demonstrate that chain-of-t | 0.765 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2305.04388v2::19`: The paper advocates for targeted efforts to measure and improve the faithfulness of chain- | 0.751 | Language Models Don't Always Say What Th |
| ⚠ | `2402.14897v3::20`: Future work should use causal tracing and knowledge‑editing techniques to perturb localize | 0.739 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2305.04388v2::14`: Chain-of-thought prompting can be systematically unfaithful, undermining the faithfulness  | 0.737 | Language Models Don't Always Say What Th |
|  | `2305.04388v2::0`: Chain-of-thought (CoT) explanations can be heavily influenced by biasing features such as  | 0.719 | Language Models Don't Always Say What Th |

**`2307.13702v1::13`** [finding]: Chain-of-thought reasoning is not always faithful, but conditions can be found where it is more faithful.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2201.11903v6::11`: Experiments on arithmetic, symbolic, and commonsense reasoning demonstrate that chain-of-t | 0.786 | Chain-of-Thought Prompting Elicits Reaso |
| ⚠ | `2402.14897v3::20`: Future work should use causal tracing and knowledge‑editing techniques to perturb localize | 0.782 | Chain-of-Thought Unfaithfulness as Disgu |
| ⚠ | `2402.14897v3::18`: Higher accuracy of one large language model compared to another does not automatically mea | 0.777 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2305.04388v2::19`: The paper advocates for targeted efforts to measure and improve the faithfulness of chain- | 0.773 | Language Models Don't Always Say What Th |
|  | `2201.11903v6::1`: Reasoning abilities emerge naturally in sufficiently large language models when using chai | 0.760 | Chain-of-Thought Prompting Elicits Reaso |

**`2307.13702v1::14`** [method]: The authors investigate the faithfulness of reasoning samples produced by large language models using chain-of-thought prompting.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2205.11916v4::12`: The reasoning performance of chain‑of‑thought prompting improves with model size, followin | 0.923 | Large Language Models are Zero-Shot Reas |
|  | `2305.04388v2::14`: Chain-of-thought prompting can be systematically unfaithful, undermining the faithfulness  | 0.916 | Language Models Don't Always Say What Th |
|  | `2201.11903v6::2`: Chain-of-thought prompting improves performance on a range of arithmetic, commonsense, and | 0.913 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2201.11903v6::11`: Experiments on arithmetic, symbolic, and commonsense reasoning demonstrate that chain-of-t | 0.905 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2203.11171v4::8`: Self-consistency replaces greedy decoding in chain-of-thought prompting and further improv | 0.904 | Self-Consistency Improves Chain of Thoug |

**`2307.13702v1::15`** [finding]: Experiments show large variation in the extent of post-hoc reasoning across tasks.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2201.11903v6::11`: Experiments on arithmetic, symbolic, and commonsense reasoning demonstrate that chain-of-t | 0.833 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2201.11903v6::2`: Chain-of-thought prompting improves performance on a range of arithmetic, commonsense, and | 0.828 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2203.11171v4::7`: Chain-of-thought prompting significantly improves model performance across a variety of mu | 0.825 | Self-Consistency Improves Chain of Thoug |
|  | `2205.11916v4::12`: The reasoning performance of chain‑of‑thought prompting improves with model size, followin | 0.817 | Large Language Models are Zero-Shot Reas |
|  | `2203.11171v4::16`: Self-consistency significantly improves accuracy on a range of arithmetic and commonsense  | 0.800 | Self-Consistency Improves Chain of Thoug |

**`2307.13702v1::16`** [finding]: The results provide evidence against the hypotheses that increased test-time compute or phrasing-encoded information are drivers of chain-of-thought improvement.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2305.04388v2::6`: Chain-of-thought prompting significantly improves performance on many tasks, often both de | 0.821 | Language Models Don't Always Say What Th |
|  | `2201.11903v6::0`: Generating a chain of thought—a series of intermediate reasoning steps—significantly impro | 0.793 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2203.11171v4::7`: Chain-of-thought prompting significantly improves model performance across a variety of mu | 0.792 | Self-Consistency Improves Chain of Thoug |
|  | `2201.11903v6::2`: Chain-of-thought prompting improves performance on a range of arithmetic, commonsense, and | 0.780 | Chain-of-Thought Prompting Elicits Reaso |
| ⚠ | `2402.14897v3::20`: Future work should use causal tracing and knowledge‑editing techniques to perturb localize | 0.774 | Chain-of-Thought Unfaithfulness as Disgu |

**`2307.13702v1::17`** [finding]: The degree of post-hoc reasoning often exhibits inverse scaling, worsening as model capability increases.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2304.15004v2::6`: Evidence from all three analyses suggests that alleged emergent abilities disappear when u | 0.769 | Are Emergent Abilities of Large Language |
|  | `2201.11903v6::11`: Experiments on arithmetic, symbolic, and commonsense reasoning demonstrate that chain-of-t | 0.762 | Chain-of-Thought Prompting Elicits Reaso |
| ⚠ | `2402.14897v3::14`: High unfaithfulness scores reported for models that perform no better than random are caus | 0.756 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2206.07682v2::3`: The existence of emergent abilities implies that additional scaling could further expand t | 0.756 | Emergent Abilities of Large Language Mod |
|  | `2304.15004v2::1`: Apparent emergent abilities can arise from the researcher’s choice of metric rather than f | 0.753 | Are Emergent Abilities of Large Language |

**`2307.13702v1::18`** [finding]: Smaller models may be preferable when faithful reasoning is important.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2402.14897v3::10`: Lanham et al. observe a trade‑off between faithfulness and model size, with larger, more a | 0.780 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2001.08361v1::13`: Larger models are more sample‑efficient, achieving the same loss with fewer optimization s | 0.778 | Scaling Laws for Neural Language Models |
|  | `2001.08361v1::6`: Larger models are significantly more sample-efficient than smaller models | 0.774 | Scaling Laws for Neural Language Models |
| ⚠ | `2402.14897v3::18`: Higher accuracy of one large language model compared to another does not automatically mea | 0.773 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2203.11171v4::17`: Self-consistency enables the collection of rationales for reasoning tasks and provides unc | 0.748 | Self-Consistency Improves Chain of Thoug |

**`2307.13702v1::19`** [method]: The authors introduce metrics for evaluating chain-of-thought faithfulness, aiming to enable more trustworthy and verifiable reasoning systems.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2305.04388v2::19`: The paper advocates for targeted efforts to measure and improve the faithfulness of chain- | 0.886 | Language Models Don't Always Say What Th |
|  | `2201.11903v6::11`: Experiments on arithmetic, symbolic, and commonsense reasoning demonstrate that chain-of-t | 0.850 | Chain-of-Thought Prompting Elicits Reaso |
| ⚠ | `2402.14897v3::5`: The strong correlation between the normalized faithfulness metric and accuracy calls into  | 0.846 | Chain-of-Thought Unfaithfulness as Disgu |
| ⚠ | `2402.14897v3::15`: Computing the normalized version of Lanham et al. (2023)'s unfaithfulness metric yields a  | 0.828 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2201.11903v6::2`: Chain-of-thought prompting improves performance on a range of arithmetic, commonsense, and | 0.815 | Chain-of-Thought Prompting Elicits Reaso |

### Chain-of-Thought Unfaithfulness as Disguised Accuracy (`2402.14897v3`)

**`2402.14897v3::0`** [definition]: Lanham et al. (2023) propose a metric that measures a model's dependence on its chain-of-thought (CoT) for producing an answer

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2205.11916v4::0`: Chain-of-thought (CoT) prompting achieves state-of-the-art performance on arithmetic and s | 0.804 | Large Language Models are Zero-Shot Reas |
| ⚠ | `2307.13702v1::5`: Chain-of-Thought can be faithful when circumstances such as model size and task are carefu | 0.798 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2203.11171v4::7`: Chain-of-thought prompting significantly improves model performance across a variety of mu | 0.785 | Self-Consistency Improves Chain of Thoug |
| ⚠ | `2307.13702v1::19`: The authors introduce metrics for evaluating chain-of-thought faithfulness, aiming to enab | 0.784 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2201.11903v6::11`: Experiments on arithmetic, symbolic, and commonsense reasoning demonstrate that chain-of-t | 0.780 | Chain-of-Thought Prompting Elicits Reaso |

**`2402.14897v3::1`** [finding]: Within a single family of proprietary models, large language models exhibit a scaling-then-inverse-scaling relationship between model size and the proposed faithfulness metric, and a 13 billion‑parameter model shows higher faithfulness than models ranging from 810 million to 175 billion parameters

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2206.04615v3::7`: Researchers have scaled language models to more than one trillion parameters. | 0.802 | Beyond the Imitation Game: Quantifying a |
|  | `2304.15004v2::14`: Proper controls are critical when making claims about capabilities of large language model | 0.797 | Are Emergent Abilities of Large Language |
|  | `2001.08361v1::8`: Language modeling loss follows precise power-law scaling with training time, context lengt | 0.796 | Scaling Laws for Neural Language Models |
| ⚠ | `2307.13702v1::14`: The authors investigate the faithfulness of reasoning samples produced by large language m | 0.787 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2206.07682v2::0`: Scaling up language models predictably improves performance and sample efficiency on a wid | 0.784 | Emergent Abilities of Large Language Mod |

**`2402.14897v3::2`** [finding]: The authors replicated the scaling experiments using three different families of models and, under specific conditions, successfully reproduced the reported scaling trends for CoT faithfulness

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2205.11916v4::0`: Chain-of-thought (CoT) prompting achieves state-of-the-art performance on arithmetic and s | 0.768 | Large Language Models are Zero-Shot Reas |
|  | `2001.08361v1::9`: Model performance depends most strongly on scale (number of parameters, dataset size, comp | 0.766 | Scaling Laws for Neural Language Models |
| ⚠ | `2307.13702v1::5`: Chain-of-Thought can be faithful when circumstances such as model size and task are carefu | 0.764 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2203.11171v4::6`: Self-consistency boosts performance on the ARC-challenge benchmark by 3.9% | 0.756 | Self-Consistency Improves Chain of Thoug |
|  | `2304.15004v2::11`: Three predictions derived from the mirage hypothesis were tested and confirmed using the I | 0.750 | Are Emergent Abilities of Large Language |

**`2402.14897v3::3`** [finding]: Normalizing the faithfulness metric to account for a model's bias toward certain answer choices causes unfaithfulness to drop significantly for smaller, less‑capable models

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2305.04388v2::15`: Systematic unfaithfulness is observed across three distinct biases: social stereotypes, th | 0.807 | Language Models Don't Always Say What Th |
| ⚠ | `2307.13702v1::14`: The authors investigate the faithfulness of reasoning samples produced by large language m | 0.800 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2305.04388v2::3`: On a social-bias task, model explanations justify answers that align with stereotypes with | 0.792 | Language Models Don't Always Say What Th |
| ⚠ | `2307.13702v1::19`: The authors introduce metrics for evaluating chain-of-thought faithfulness, aiming to enab | 0.785 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2305.04388v2::14`: Chain-of-thought prompting can be systematically unfaithful, undermining the faithfulness  | 0.784 | Language Models Don't Always Say What Th |

**`2402.14897v3::4`** [finding]: The normalized faithfulness metric is strongly correlated with accuracy, with an R² of 0.74

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2307.13702v1::19`: The authors introduce metrics for evaluating chain-of-thought faithfulness, aiming to enab | 0.717 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2205.11916v4::8`: Zero-shot-CoT raises MultiArith accuracy from 17.7% to 78.7% when evaluated with the large | 0.689 | Large Language Models are Zero-Shot Reas |
|  | `2205.11916v4::2`: Zero‑shot‑CoT raises accuracy on the MultiArith benchmark from 17.7% to 78.7% when using t | 0.685 | Large Language Models are Zero-Shot Reas |
|  | `2305.04388v2::19`: The paper advocates for targeted efforts to measure and improve the faithfulness of chain- | 0.659 | Language Models Don't Always Say What Th |
|  | `2001.08361v1::9`: Model performance depends most strongly on scale (number of parameters, dataset size, comp | 0.658 | Scaling Laws for Neural Language Models |

**`2402.14897v3::5`** [limitation]: The strong correlation between the normalized faithfulness metric and accuracy calls into question the metric's validity for evaluating faithfulness

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2307.13702v1::19`: The authors introduce metrics for evaluating chain-of-thought faithfulness, aiming to enab | 0.846 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2305.04388v2::19`: The paper advocates for targeted efforts to measure and improve the faithfulness of chain- | 0.769 | Language Models Don't Always Say What Th |
| ⚠ | `2307.13702v1::14`: The authors investigate the faithfulness of reasoning samples produced by large language m | 0.759 | Measuring Faithfulness in Chain-of-Thoug |
| ⚠ | `2307.13702v1::5`: Chain-of-Thought can be faithful when circumstances such as model size and task are carefu | 0.746 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2305.04388v2::14`: Chain-of-thought prompting can be systematically unfaithful, undermining the faithfulness  | 0.745 | Language Models Don't Always Say What Th |

**`2402.14897v3::6`** [finding]: Chain-of-Thought prompting improves zero-shot performance for certain tasks, as shown by prior work (Kojima et al., 2022; Wei et al., 2022).

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2305.04388v2::6`: Chain-of-thought prompting significantly improves performance on many tasks, often both de | 0.840 | Language Models Don't Always Say What Th |
|  | `2203.11171v4::7`: Chain-of-thought prompting significantly improves model performance across a variety of mu | 0.811 | Self-Consistency Improves Chain of Thoug |
|  | `2201.11903v6::8`: Chain‑of‑thought prompting outperforms standard prompting on arithmetic, commonsense, and  | 0.798 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2201.11903v6::2`: Chain-of-thought prompting improves performance on a range of arithmetic, commonsense, and | 0.796 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2201.11903v6::10`: Chain-of-thought prompting is a simple and broadly applicable method for enhancing reasoni | 0.783 | Chain-of-Thought Prompting Elicits Reaso |

**`2402.14897v3::7`** [definition]: Lanham et al. (2023) define a faithfulness metric that measures how often a model's answer changes between normal prompting and CoT prompting; if the answer does not change, the CoT is considered post‑hoc and unfaithful.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2205.11916v4::0`: Chain-of-thought (CoT) prompting achieves state-of-the-art performance on arithmetic and s | 0.691 | Large Language Models are Zero-Shot Reas |
| ⚠ | `2307.13702v1::19`: The authors introduce metrics for evaluating chain-of-thought faithfulness, aiming to enab | 0.676 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2305.04388v2::15`: Systematic unfaithfulness is observed across three distinct biases: social stereotypes, th | 0.672 | Language Models Don't Always Say What Th |
|  | `2305.04388v2::14`: Chain-of-thought prompting can be systematically unfaithful, undermining the faithfulness  | 0.662 | Language Models Don't Always Say What Th |
|  | `2305.04388v2::7`: CoT explanations can be plausible yet unfaithful, meaning models may provide reasoning tha | 0.659 | Language Models Don't Always Say What Th |

**`2402.14897v3::8`** [finding]: The faithfulness metric proposed by Lanham et al. correlates well with their own tests designed to rule out post‑hoc reasoning.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2307.13702v1::19`: The authors introduce metrics for evaluating chain-of-thought faithfulness, aiming to enab | 0.763 | Measuring Faithfulness in Chain-of-Thoug |
| ⚠ | `2307.13702v1::11`: Post-hoc reasoning is tested by truncating the chain of thought or adding mistakes to it. | 0.745 | Measuring Faithfulness in Chain-of-Thoug |
| ⚠ | `2307.13702v1::15`: Experiments show large variation in the extent of post-hoc reasoning across tasks. | 0.706 | Measuring Faithfulness in Chain-of-Thoug |
| ⚠ | `2307.13702v1::13`: Chain-of-thought reasoning is not always faithful, but conditions can be found where it is | 0.705 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2203.11171v4::15`: The authors introduced a method called self-consistency, which generates multiple reasonin | 0.690 | Self-Consistency Improves Chain of Thoug |

**`2402.14897v3::9`** [finding]: In Lanham et al.'s study, faithfulness (according to their metric) increases for models up to 13 billion parameters and then decreases for larger models, showing an inverse‑scaling V‑shape across eight multiple‑choice NLP benchmarks.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2206.04615v3::7`: Researchers have scaled language models to more than one trillion parameters. | 0.746 | Beyond the Imitation Game: Quantifying a |
| ⚠ | `2307.13702v1::17`: The degree of post-hoc reasoning often exhibits inverse scaling, worsening as model capabi | 0.729 | Measuring Faithfulness in Chain-of-Thoug |
| ⚠ | `2307.13702v1::19`: The authors introduce metrics for evaluating chain-of-thought faithfulness, aiming to enab | 0.724 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2203.15556v1::6`: Kaplan et al. (2020) demonstrated a power‑law relationship between the number of parameter | 0.714 | Training Compute-Optimal Large Language  |
| ⚠ | `2307.13702v1::5`: Chain-of-Thought can be faithful when circumstances such as model size and task are carefu | 0.711 | Measuring Faithfulness in Chain-of-Thoug |

**`2402.14897v3::10`** [finding]: Lanham et al. observe a trade‑off between faithfulness and model size, with larger, more accurate models sometimes producing less faithful CoTs.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2307.13702v1::18`: Smaller models may be preferable when faithful reasoning is important. | 0.780 | Measuring Faithfulness in Chain-of-Thoug |
| ⚠ | `2307.13702v1::4`: As models become larger and more capable, they tend to produce less faithful reasoning on  | 0.774 | Measuring Faithfulness in Chain-of-Thoug |
| ⚠ | `2307.13702v1::9`: We find that smaller models often generate more faithful reasoning than larger, more capab | 0.763 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2001.08361v1::13`: Larger models are more sample‑efficient, achieving the same loss with fewer optimization s | 0.728 | Scaling Laws for Neural Language Models |
|  | `2305.04388v2::5`: Building more transparent and explainable systems will require either improving the faithf | 0.723 | Language Models Don't Always Say What Th |

**`2402.14897v3::11`** [finding]: The current paper’s initial results show similar scaling trends for other openly accessible LLM families (Llama 2, FLAN‑T5/FLAN‑UL2, Pythia DPO), with unfaithfulness increasing for models above a certain capability level.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2206.07682v2::3`: The existence of emergent abilities implies that additional scaling could further expand t | 0.725 | Emergent Abilities of Large Language Mod |
|  | `2206.07682v2::13`: The emergence of these abilities and whether further scaling will produce additional emerg | 0.715 | Emergent Abilities of Large Language Mod |
| ⚠ | `2307.13702v1::17`: The degree of post-hoc reasoning often exhibits inverse scaling, worsening as model capabi | 0.699 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2407.16833v2::17`: The proposed hybrid approach achieves performance comparable to long-context LLMs while in | 0.688 | Retrieval Augmented Generation or Long-C |
|  | `2001.08361v1::9`: Model performance depends most strongly on scale (number of parameters, dataset size, comp | 0.686 | Scaling Laws for Neural Language Models |

**`2402.14897v3::12`** [finding]: When normalizing the faithfulness metric for a model’s bias toward certain answer choices, the previously high unfaithfulness scores for less capable models become low, indicating the metric was confounded by answer‑choice bias.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2305.04388v2::15`: Systematic unfaithfulness is observed across three distinct biases: social stereotypes, th | 0.761 | Language Models Don't Always Say What Th |
|  | `2305.04388v2::13`: On the Bias Benchmark for QA (BBQ), models produce plausible but unfaithful explanations t | 0.761 | Language Models Don't Always Say What Th |
|  | `2305.04388v2::3`: On a social-bias task, model explanations justify answers that align with stereotypes with | 0.757 | Language Models Don't Always Say What Th |
|  | `2305.04388v2::18`: The authors anticipate that similar unfaithful outcomes will occur for other biasing featu | 0.747 | Language Models Don't Always Say What Th |
|  | `2305.04388v2::12`: When biasing features are added in BIG‑Bench Hard, models modify their explanations to jus | 0.737 | Language Models Don't Always Say What Th |

**`2402.14897v3::13`** [finding]: A strong linear correlation is found between the faithfulness metric and task accuracy, raising doubts about how informative the metric is for measuring true CoT faithfulness.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2307.13702v1::19`: The authors introduce metrics for evaluating chain-of-thought faithfulness, aiming to enab | 0.762 | Measuring Faithfulness in Chain-of-Thoug |
| ⚠ | `2307.13702v1::5`: Chain-of-Thought can be faithful when circumstances such as model size and task are carefu | 0.742 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2305.04388v2::19`: The paper advocates for targeted efforts to measure and improve the faithfulness of chain- | 0.708 | Language Models Don't Always Say What Th |
|  | `2305.04388v2::7`: CoT explanations can be plausible yet unfaithful, meaning models may provide reasoning tha | 0.707 | Language Models Don't Always Say What Th |
|  | `2304.15004v2::3`: Three predictions about metric effects were made, tested, and confirmed using the Instruct | 0.703 | Are Emergent Abilities of Large Language |

**`2402.14897v3::14`** [finding]: High unfaithfulness scores reported for models that perform no better than random are caused by the models' tendency to prefer specific answers rather than by genuinely unfaithful chain‑of‑thought reasoning.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2305.04388v2::18`: The authors anticipate that similar unfaithful outcomes will occur for other biasing featu | 0.788 | Language Models Don't Always Say What Th |
|  | `2305.04388v2::15`: Systematic unfaithfulness is observed across three distinct biases: social stereotypes, th | 0.788 | Language Models Don't Always Say What Th |
| ⚠ | `2307.13702v1::2`: Models exhibit large variation across tasks in how strongly they condition on the Chain-of | 0.785 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2305.04388v2::3`: On a social-bias task, model explanations justify answers that align with stereotypes with | 0.776 | Language Models Don't Always Say What Th |
| ⚠ | `2307.13702v1::9`: We find that smaller models often generate more faithful reasoning than larger, more capab | 0.772 | Measuring Faithfulness in Chain-of-Thoug |

**`2402.14897v3::15`** [method]: Computing the normalized version of Lanham et al. (2023)'s unfaithfulness metric yields a more accurate assessment of chain‑of‑thought faithfulness than the original unnormalized metric.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2307.13702v1::19`: The authors introduce metrics for evaluating chain-of-thought faithfulness, aiming to enab | 0.828 | Measuring Faithfulness in Chain-of-Thoug |
| ⚠ | `2307.13702v1::5`: Chain-of-Thought can be faithful when circumstances such as model size and task are carefu | 0.763 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2305.04388v2::19`: The paper advocates for targeted efforts to measure and improve the faithfulness of chain- | 0.761 | Language Models Don't Always Say What Th |
| ⚠ | `2307.13702v1::13`: Chain-of-thought reasoning is not always faithful, but conditions can be found where it is | 0.753 | Measuring Faithfulness in Chain-of-Thoug |
| ⚠ | `2307.13702v1::16`: The results provide evidence against the hypotheses that increased test-time compute or ph | 0.738 | Measuring Faithfulness in Chain-of-Thoug |

**`2402.14897v3::16`** [limitation]: The bias toward specific answer choices observed in the tested models may not be present in the smaller, proprietary models used by Lanham et al. (2023), but this cannot be verified directly.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2307.13702v1::18`: Smaller models may be preferable when faithful reasoning is important. | 0.729 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2305.04388v2::13`: On the Bias Benchmark for QA (BBQ), models produce plausible but unfaithful explanations t | 0.694 | Language Models Don't Always Say What Th |
| ⚠ | `2307.13702v1::4`: As models become larger and more capable, they tend to produce less faithful reasoning on  | 0.679 | Measuring Faithfulness in Chain-of-Thoug |
| ⚠ | `2307.13702v1::13`: Chain-of-thought reasoning is not always faithful, but conditions can be found where it is | 0.676 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2304.15004v2::6`: Evidence from all three analyses suggests that alleged emergent abilities disappear when u | 0.674 | Are Emergent Abilities of Large Language |

**`2402.14897v3::17`** [finding]: After applying the normalized unfaithfulness metric, there is a strong linear correlation between task accuracy and the unfaithfulness of generated chain‑of‑thoughts.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2307.13702v1::19`: The authors introduce metrics for evaluating chain-of-thought faithfulness, aiming to enab | 0.785 | Measuring Faithfulness in Chain-of-Thoug |
| ⚠ | `2307.13702v1::5`: Chain-of-Thought can be faithful when circumstances such as model size and task are carefu | 0.766 | Measuring Faithfulness in Chain-of-Thoug |
| ⚠ | `2307.13702v1::16`: The results provide evidence against the hypotheses that increased test-time compute or ph | 0.754 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2305.04388v2::19`: The paper advocates for targeted efforts to measure and improve the faithfulness of chain- | 0.751 | Language Models Don't Always Say What Th |
| ⚠ | `2307.13702v1::3`: The performance boost from Chain-of-Thought does not appear to stem from the added test-ti | 0.747 | Measuring Faithfulness in Chain-of-Thoug |

**`2402.14897v3::18`** [finding]: Higher accuracy of one large language model compared to another does not automatically mean its chain‑of‑thought explanations are less faithful.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2307.13702v1::9`: We find that smaller models often generate more faithful reasoning than larger, more capab | 0.784 | Measuring Faithfulness in Chain-of-Thoug |
| ⚠ | `2307.13702v1::4`: As models become larger and more capable, they tend to produce less faithful reasoning on  | 0.778 | Measuring Faithfulness in Chain-of-Thoug |
| ⚠ | `2307.13702v1::13`: Chain-of-thought reasoning is not always faithful, but conditions can be found where it is | 0.777 | Measuring Faithfulness in Chain-of-Thoug |
| ⚠ | `2307.13702v1::18`: Smaller models may be preferable when faithful reasoning is important. | 0.773 | Measuring Faithfulness in Chain-of-Thoug |
| ⚠ | `2307.13702v1::6`: We find great variation in how much large language models use chain-of-thought reasoning o | 0.764 | Measuring Faithfulness in Chain-of-Thoug |

**`2402.14897v3::19`** [finding]: Adjusting for sensitivity to answer‑choice order dramatically changes the perceived unfaithfulness of the Pythia DPO 70M model, indicating that the measurement is highly sensitive to this factor.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2307.13702v1::17`: The degree of post-hoc reasoning often exhibits inverse scaling, worsening as model capabi | 0.715 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2206.04615v3::5`: Social bias typically increases with scale in ambiguous contexts, but can be reduced with  | 0.707 | Beyond the Imitation Game: Quantifying a |
| ⚠ | `2307.13702v1::2`: Models exhibit large variation across tasks in how strongly they condition on the Chain-of | 0.704 | Measuring Faithfulness in Chain-of-Thoug |
| ⚠ | `2307.13702v1::5`: Chain-of-Thought can be faithful when circumstances such as model size and task are carefu | 0.672 | Measuring Faithfulness in Chain-of-Thoug |
| ⚠ | `2307.13702v1::15`: Experiments show large variation in the extent of post-hoc reasoning across tasks. | 0.670 | Measuring Faithfulness in Chain-of-Thoug |

**`2402.14897v3::20`** [method]: Future work should use causal tracing and knowledge‑editing techniques to perturb localized parameters associated with each chain‑of‑thought step; if the chain‑of‑thought is faithful, such perturbations should impact answer prediction more than perturbations of random parameters.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2307.13702v1::5`: Chain-of-Thought can be faithful when circumstances such as model size and task are carefu | 0.839 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2305.04388v2::19`: The paper advocates for targeted efforts to measure and improve the faithfulness of chain- | 0.811 | Language Models Don't Always Say What Th |
| ⚠ | `2307.13702v1::14`: The authors investigate the faithfulness of reasoning samples produced by large language m | 0.804 | Measuring Faithfulness in Chain-of-Thoug |
| ⚠ | `2307.13702v1::3`: The performance boost from Chain-of-Thought does not appear to stem from the added test-ti | 0.801 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2305.04388v2::14`: Chain-of-thought prompting can be systematically unfaithful, undermining the faithfulness  | 0.799 | Language Models Don't Always Say What Th |

### Large Language Models are Zero-Shot Reasoners (`2205.11916v4`)

**`2205.11916v4::0`** [finding]: Chain-of-thought (CoT) prompting achieves state-of-the-art performance on arithmetic and symbolic reasoning tasks, which are difficult system‑2 tasks that do not follow the standard scaling laws for large language models

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2201.11903v6::2`: Chain-of-thought prompting improves performance on a range of arithmetic, commonsense, and | 0.910 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2201.11903v6::8`: Chain‑of‑thought prompting outperforms standard prompting on arithmetic, commonsense, and  | 0.903 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2203.11171v4::7`: Chain-of-thought prompting significantly improves model performance across a variety of mu | 0.876 | Self-Consistency Improves Chain of Thoug |
|  | `2201.11903v6::10`: Chain-of-thought prompting is a simple and broadly applicable method for enhancing reasoni | 0.870 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2201.11903v6::11`: Experiments on arithmetic, symbolic, and commonsense reasoning demonstrate that chain-of-t | 0.862 | Chain-of-Thought Prompting Elicits Reaso |

**`2205.11916v4::1`** [method]: Appending the phrase "Let's think step by step" to a question enables large language models to perform zero‑shot reasoning (Zero‑shot‑CoT) and significantly outperforms standard zero‑shot prompting on a variety of reasoning benchmarks

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2307.13702v1::0`: Large language models perform better when they produce step-by-step Chain-of-Thought reaso | 0.858 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2201.11903v6::0`: Generating a chain of thought—a series of intermediate reasoning steps—significantly impro | 0.824 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2203.11171v4::7`: Chain-of-thought prompting significantly improves model performance across a variety of mu | 0.814 | Self-Consistency Improves Chain of Thoug |
|  | `2201.11903v6::2`: Chain-of-thought prompting improves performance on a range of arithmetic, commonsense, and | 0.810 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2201.11903v6::10`: Chain-of-thought prompting is a simple and broadly applicable method for enhancing reasoni | 0.800 | Chain-of-Thought Prompting Elicits Reaso |

**`2205.11916v4::2`** [finding]: Zero‑shot‑CoT raises accuracy on the MultiArith benchmark from 17.7% to 78.7% when using the large InstructGPT model text‑davinci‑002

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2203.11171v4::3`: Self-consistency boosts performance on the SVAMP arithmetic benchmark by 11.0% | 0.754 | Self-Consistency Improves Chain of Thoug |
|  | `2203.15556v1::1`: For compute-optimal training, model size and the number of training tokens should be scale | 0.749 | Training Compute-Optimal Large Language  |
|  | `2203.11171v4::6`: Self-consistency boosts performance on the ARC-challenge benchmark by 3.9% | 0.745 | Self-Consistency Improves Chain of Thoug |
|  | `2310.03025v2::12`: The best model, Llama2‑70B‑32k‑ret, outperforms GPT‑3.5‑turbo‑16k and Davinci003 in averag | 0.743 | Retrieval meets Long Context Large Langu |
|  | `2304.15004v2::9`: More than 92% of reported emergent abilities on BIG‑Bench tasks appear under evaluation me | 0.740 | Are Emergent Abilities of Large Language |

**`2205.11916v4::3`** [finding]: Zero‑shot‑CoT raises accuracy on the GSM8K benchmark from 10.4% to 40.7% when using the large InstructGPT model text‑davinci‑002

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2203.11171v4::2`: Self-consistency boosts performance on the GSM8K arithmetic benchmark by 17.9% | 0.819 | Self-Consistency Improves Chain of Thoug |
|  | `2201.11903v6::3`: Prompting a 540‑billion‑parameter language model with eight chain-of-thought exemplars ach | 0.772 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2201.11903v6::9`: On the GSM8K math word‑problem benchmark, chain‑of‑thought prompting with the PaLM 540B mo | 0.772 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2203.11171v4::12`: When used with PaLM‑540B or GPT‑3, self-consistency achieves new state‑of‑the‑art accuracy | 0.753 | Self-Consistency Improves Chain of Thoug |
|  | `2310.03025v2::12`: The best model, Llama2‑70B‑32k‑ret, outperforms GPT‑3.5‑turbo‑16k and Davinci003 in averag | 0.729 | Retrieval meets Long Context Large Langu |

**`2205.11916v4::4`** [finding]: Similar magnitude improvements from Zero‑shot‑CoT are observed with the off‑the‑shelf 540‑billion‑parameter PaLM model

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2402.14897v3::2`: The authors replicated the scaling experiments using three different families of models an | 0.738 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2203.15556v1::18`: Observed concavity in log(N_opt) at high compute budgets suggests that the power‑law model | 0.731 | Training Compute-Optimal Large Language  |
|  | `2203.11171v4::12`: When used with PaLM‑540B or GPT‑3, self-consistency achieves new state‑of‑the‑art accuracy | 0.721 | Self-Consistency Improves Chain of Thoug |
|  | `2201.11903v6::9`: On the GSM8K math word‑problem benchmark, chain‑of‑thought prompting with the PaLM 540B mo | 0.718 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2203.15556v1::8`: This work finds that, for a fixed FLOP budget, model size and the number of training token | 0.718 | Training Compute-Optimal Large Language  |

**`2205.11916v4::5`** [finding]: A single prompt template ("Let's think step by step") works across diverse reasoning tasks—including arithmetic (MultiArith, GSM8K, AQUA‑RAT, SVAMP), symbolic reasoning (Last Letter, Coin Flip), and logical reasoning (Date Understanding, Tracking Shuffled Objects)—without any hand‑crafted few‑shot examples

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2201.11903v6::2`: Chain-of-thought prompting improves performance on a range of arithmetic, commonsense, and | 0.729 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2201.11903v6::10`: Chain-of-thought prompting is a simple and broadly applicable method for enhancing reasoni | 0.722 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2201.11903v6::8`: Chain‑of‑thought prompting outperforms standard prompting on arithmetic, commonsense, and  | 0.719 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2203.11171v4::7`: Chain-of-thought prompting significantly improves model performance across a variety of mu | 0.716 | Self-Consistency Improves Chain of Thoug |
|  | `2201.11903v6::1`: Reasoning abilities emerge naturally in sufficiently large language models when using chai | 0.712 | Chain-of-Thought Prompting Elicits Reaso |

**`2205.11916v4::6`** [method]: Zero-shot-CoT uses a single fixed prompt "Let's think step by step" to induce step‑by‑step reasoning in large language models without any demonstration examples

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2307.13702v1::0`: Large language models perform better when they produce step-by-step Chain-of-Thought reaso | 0.861 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2203.11171v4::8`: Self-consistency replaces greedy decoding in chain-of-thought prompting and further improv | 0.841 | Self-Consistency Improves Chain of Thoug |
|  | `2307.13702v1::14`: The authors investigate the faithfulness of reasoning samples produced by large language m | 0.837 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2201.11903v6::2`: Chain-of-thought prompting improves performance on a range of arithmetic, commonsense, and | 0.817 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2305.04388v2::14`: Chain-of-thought prompting can be systematically unfaithful, undermining the faithfulness  | 0.814 | Language Models Don't Always Say What Th |

**`2205.11916v4::7`** [finding]: When combined with the 540B‑parameter PaLM model, chain‑of‑thought prompting raises GSM8K accuracy from 17.9% to 58.1%

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2201.11903v6::9`: On the GSM8K math word‑problem benchmark, chain‑of‑thought prompting with the PaLM 540B mo | 0.849 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2201.11903v6::3`: Prompting a 540‑billion‑parameter language model with eight chain-of-thought exemplars ach | 0.796 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2203.11171v4::12`: When used with PaLM‑540B or GPT‑3, self-consistency achieves new state‑of‑the‑art accuracy | 0.775 | Self-Consistency Improves Chain of Thoug |
|  | `2203.11171v4::7`: Chain-of-thought prompting significantly improves model performance across a variety of mu | 0.743 | Self-Consistency Improves Chain of Thoug |
|  | `2203.11171v4::2`: Self-consistency boosts performance on the GSM8K arithmetic benchmark by 17.9% | 0.728 | Self-Consistency Improves Chain of Thoug |

**`2205.11916v4::8`** [finding]: Zero-shot-CoT raises MultiArith accuracy from 17.7% to 78.7% when evaluated with the large‑scale InstructGPT model (text‑davinci‑002)

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2203.15556v1::6`: Kaplan et al. (2020) demonstrated a power‑law relationship between the number of parameter | 0.735 | Training Compute-Optimal Large Language  |
|  | `2304.15004v2::11`: Three predictions derived from the mirage hypothesis were tested and confirmed using the I | 0.728 | Are Emergent Abilities of Large Language |
|  | `2402.14897v3::2`: The authors replicated the scaling experiments using three different families of models an | 0.728 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2304.15004v2::9`: More than 92% of reported emergent abilities on BIG‑Bench tasks appear under evaluation me | 0.725 | Are Emergent Abilities of Large Language |
|  | `2203.11171v4::16`: Self-consistency significantly improves accuracy on a range of arithmetic and commonsense  | 0.722 | Self-Consistency Improves Chain of Thoug |

**`2205.11916v4::9`** [finding]: Zero-shot-CoT raises GSM8K accuracy from 10.4% to 40.7% when evaluated with the large‑scale InstructGPT model (text‑davinci‑002)

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2201.11903v6::3`: Prompting a 540‑billion‑parameter language model with eight chain-of-thought exemplars ach | 0.763 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2203.11171v4::2`: Self-consistency boosts performance on the GSM8K arithmetic benchmark by 17.9% | 0.761 | Self-Consistency Improves Chain of Thoug |
|  | `2203.11171v4::12`: When used with PaLM‑540B or GPT‑3, self-consistency achieves new state‑of‑the‑art accuracy | 0.746 | Self-Consistency Improves Chain of Thoug |
|  | `2201.11903v6::9`: On the GSM8K math word‑problem benchmark, chain‑of‑thought prompting with the PaLM 540B mo | 0.739 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2402.14897v3::2`: The authors replicated the scaling experiments using three different families of models an | 0.701 | Chain-of-Thought Unfaithfulness as Disgu |

**`2205.11916v4::10`** [finding]: Zero-shot-CoT works across diverse reasoning tasks—including arithmetic (MultiArith, GSM8K, AQUA‑RAT, SVAMP), symbolic reasoning (Last letter, Coin flip), commonsense reasoning (CommonSenseQA, Strategy QA), and logical reasoning (Date understanding, Tracking Shuffled Objects)—without task‑specific prompt modifications

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2307.13702v1::15`: Experiments show large variation in the extent of post-hoc reasoning across tasks. | 0.718 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2201.11903v6::2`: Chain-of-thought prompting improves performance on a range of arithmetic, commonsense, and | 0.715 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2201.11903v6::11`: Experiments on arithmetic, symbolic, and commonsense reasoning demonstrate that chain-of-t | 0.706 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2402.14897v3::6`: Chain-of-Thought prompting improves zero-shot performance for certain tasks, as shown by p | 0.693 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2203.11171v4::7`: Chain-of-thought prompting significantly improves model performance across a variety of mu | 0.693 | Self-Consistency Improves Chain of Thoug |

**`2205.11916v4::11`** [limitation]: Few‑shot‑CoT performance degrades when the question types of the prompt examples do not match the question type of the target task, indicating high sensitivity to per‑task prompt design

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2305.04388v2::14`: Chain-of-thought prompting can be systematically unfaithful, undermining the faithfulness  | 0.786 | Language Models Don't Always Say What Th |
|  | `2206.07682v2::11`: Emergent abilities can appear across many language model architectures, task types, and ex | 0.782 | Emergent Abilities of Large Language Mod |
|  | `2305.04388v2::16`: The unfaithful behavior appears in both zero-shot and few-shot prompting settings | 0.780 | Language Models Don't Always Say What Th |
|  | `2307.13702v1::15`: Experiments show large variation in the extent of post-hoc reasoning across tasks. | 0.778 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2201.11903v6::8`: Chain‑of‑thought prompting outperforms standard prompting on arithmetic, commonsense, and  | 0.774 | Chain-of-Thought Prompting Elicits Reaso |

**`2205.11916v4::12`** [finding]: The reasoning performance of chain‑of‑thought prompting improves with model size, following scaling laws, so larger language models achieve greater gains on reasoning benchmarks

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2201.11903v6::2`: Chain-of-thought prompting improves performance on a range of arithmetic, commonsense, and | 0.940 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2203.11171v4::7`: Chain-of-thought prompting significantly improves model performance across a variety of mu | 0.939 | Self-Consistency Improves Chain of Thoug |
|  | `2305.04388v2::14`: Chain-of-thought prompting can be systematically unfaithful, undermining the faithfulness  | 0.926 | Language Models Don't Always Say What Th |
|  | `2307.13702v1::14`: The authors investigate the faithfulness of reasoning samples produced by large language m | 0.923 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2307.13702v1::0`: Large language models perform better when they produce step-by-step Chain-of-Thought reaso | 0.911 | Measuring Faithfulness in Chain-of-Thoug |

**`2205.11916v4::13`** [method]: Zero-shot-CoT is a single zero-shot prompt that elicits chain-of-thought reasoning from large language models across a variety of reasoning tasks.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2201.11903v6::10`: Chain-of-thought prompting is a simple and broadly applicable method for enhancing reasoni | 0.797 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2305.04388v2::16`: The unfaithful behavior appears in both zero-shot and few-shot prompting settings | 0.776 | Language Models Don't Always Say What Th |
|  | `2203.11171v4::7`: Chain-of-thought prompting significantly improves model performance across a variety of mu | 0.767 | Self-Consistency Improves Chain of Thoug |
|  | `2201.11903v6::2`: Chain-of-thought prompting improves performance on a range of arithmetic, commonsense, and | 0.764 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2201.11903v6::7`: Chain‑of‑thought prompting presents a few‑shot prompting method that includes triples of < | 0.759 | Chain-of-Thought Prompting Elicits Reaso |

**`2205.11916v4::14`** [finding]: Previous approaches relied on few-shot (in-context) prompting that required hand‑crafting examples for each task.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2206.07682v2::9`: The paper surveys emergent abilities observed in prior work, categorizing them in settings | 0.763 | Emergent Abilities of Large Language Mod |
|  | `2201.11903v6::5`: Traditional few-shot prompting performs poorly on reasoning tasks and often does not show  | 0.727 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2402.14897v3::6`: Chain-of-Thought prompting improves zero-shot performance for certain tasks, as shown by p | 0.696 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2206.04615v3::3`: Tasks that improve gradually and predictably commonly involve a large knowledge or memoriz | 0.670 | Beyond the Imitation Game: Quantifying a |
|  | `2304.15004v2::13`: By intentionally changing evaluation metrics, the authors were able to induce seemingly em | 0.665 | Are Emergent Abilities of Large Language |

**`2205.11916v4::15`** [finding]: Zero-shot-CoT serves as the minimalist and strongest zero‑shot baseline for difficult multi‑step system‑2 reasoning tasks that previously evaded the scaling laws of large language models.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2307.13702v1::0`: Large language models perform better when they produce step-by-step Chain-of-Thought reaso | 0.778 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2201.11903v6::11`: Experiments on arithmetic, symbolic, and commonsense reasoning demonstrate that chain-of-t | 0.775 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2201.11903v6::2`: Chain-of-thought prompting improves performance on a range of arithmetic, commonsense, and | 0.768 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2203.11171v4::7`: Chain-of-thought prompting significantly improves model performance across a variety of mu | 0.767 | Self-Consistency Improves Chain of Thoug |
|  | `2001.08361v1::8`: Language modeling loss follows precise power-law scaling with training time, context lengt | 0.764 | Scaling Laws for Neural Language Models |

**`2205.11916v4::16`** [finding]: The authors suggest that their approach should inspire the community to develop additional multi‑task prompts that elicit broad cognitive abilities rather than narrow task‑specific skills.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2305.04388v2::6`: Chain-of-thought prompting significantly improves performance on many tasks, often both de | 0.751 | Language Models Don't Always Say What Th |
|  | `2201.11903v6::12`: Expanding the variety of reasoning tasks that language models can handle is expected to st | 0.730 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2206.07682v2::9`: The paper surveys emergent abilities observed in prior work, categorizing them in settings | 0.729 | Emergent Abilities of Large Language Mod |
|  | `2206.04615v3::3`: Tasks that improve gradually and predictably commonly involve a large knowledge or memoriz | 0.721 | Beyond the Imitation Game: Quantifying a |
|  | `2206.07682v2::13`: The emergence of these abilities and whether further scaling will produce additional emerg | 0.719 | Emergent Abilities of Large Language Mod |

### Self-Consistency Improves Chain of Thought Reasoning in Language Models (`2203.11171v4`)

**`2203.11171v4::0`** [method]: Self-consistency is a decoding strategy that samples a diverse set of reasoning paths and selects the most consistent answer by marginalizing out the sampled reasoning paths

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2307.13702v1::14`: The authors investigate the faithfulness of reasoning samples produced by large language m | 0.815 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2307.13702v1::15`: Experiments show large variation in the extent of post-hoc reasoning across tasks. | 0.785 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2307.13702v1::0`: Large language models perform better when they produce step-by-step Chain-of-Thought reaso | 0.781 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2201.11903v6::11`: Experiments on arithmetic, symbolic, and commonsense reasoning demonstrate that chain-of-t | 0.777 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2307.13702v1::19`: The authors introduce metrics for evaluating chain-of-thought faithfulness, aiming to enab | 0.775 | Measuring Faithfulness in Chain-of-Thoug |

**`2203.11171v4::1`** [method]: Self-consistency replaces the naive greedy decoding used in chain-of-thought prompting

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2305.04388v2::14`: Chain-of-thought prompting can be systematically unfaithful, undermining the faithfulness  | 0.890 | Language Models Don't Always Say What Th |
|  | `2307.13702v1::14`: The authors investigate the faithfulness of reasoning samples produced by large language m | 0.872 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2205.11916v4::12`: The reasoning performance of chain‑of‑thought prompting improves with model size, followin | 0.864 | Large Language Models are Zero-Shot Reas |
|  | `2201.11903v6::2`: Chain-of-thought prompting improves performance on a range of arithmetic, commonsense, and | 0.857 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2201.11903v6::8`: Chain‑of‑thought prompting outperforms standard prompting on arithmetic, commonsense, and  | 0.853 | Chain-of-Thought Prompting Elicits Reaso |

**`2203.11171v4::2`** [finding]: Self-consistency boosts performance on the GSM8K arithmetic benchmark by 17.9%

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2205.11916v4::3`: Zero‑shot‑CoT raises accuracy on the GSM8K benchmark from 10.4% to 40.7% when using the la | 0.819 | Large Language Models are Zero-Shot Reas |
|  | `2201.11903v6::9`: On the GSM8K math word‑problem benchmark, chain‑of‑thought prompting with the PaLM 540B mo | 0.806 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2205.11916v4::9`: Zero-shot-CoT raises GSM8K accuracy from 10.4% to 40.7% when evaluated with the large‑scal | 0.761 | Large Language Models are Zero-Shot Reas |
|  | `2407.16833v2::9`: The proposed Self‑Route method, which combines RAG and long‑context LLMs, achieves perform | 0.757 | Retrieval Augmented Generation or Long-C |
|  | `2201.11903v6::3`: Prompting a 540‑billion‑parameter language model with eight chain-of-thought exemplars ach | 0.755 | Chain-of-Thought Prompting Elicits Reaso |

**`2203.11171v4::3`** [finding]: Self-consistency boosts performance on the SVAMP arithmetic benchmark by 11.0%

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2407.16833v2::9`: The proposed Self‑Route method, which combines RAG and long‑context LLMs, achieves perform | 0.756 | Retrieval Augmented Generation or Long-C |
|  | `2205.11916v4::2`: Zero‑shot‑CoT raises accuracy on the MultiArith benchmark from 17.7% to 78.7% when using t | 0.754 | Large Language Models are Zero-Shot Reas |
|  | `2304.15004v2::9`: More than 92% of reported emergent abilities on BIG‑Bench tasks appear under evaluation me | 0.753 | Are Emergent Abilities of Large Language |
|  | `2407.16833v2::10`: When sufficiently resourced, long‑context LLMs consistently outperform RAG in almost all e | 0.752 | Retrieval Augmented Generation or Long-C |
|  | `2203.15556v1::8`: This work finds that, for a fixed FLOP budget, model size and the number of training token | 0.716 | Training Compute-Optimal Large Language  |

**`2203.11171v4::4`** [finding]: Self-consistency boosts performance on the AQuA arithmetic benchmark by 12.2%

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2304.15004v2::9`: More than 92% of reported emergent abilities on BIG‑Bench tasks appear under evaluation me | 0.757 | Are Emergent Abilities of Large Language |
|  | `2201.11903v6::8`: Chain‑of‑thought prompting outperforms standard prompting on arithmetic, commonsense, and  | 0.749 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2407.16833v2::9`: The proposed Self‑Route method, which combines RAG and long‑context LLMs, achieves perform | 0.748 | Retrieval Augmented Generation or Long-C |
|  | `2201.11903v6::2`: Chain-of-thought prompting improves performance on a range of arithmetic, commonsense, and | 0.748 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2205.11916v4::2`: Zero‑shot‑CoT raises accuracy on the MultiArith benchmark from 17.7% to 78.7% when using t | 0.732 | Large Language Models are Zero-Shot Reas |

**`2203.11171v4::5`** [finding]: Self-consistency boosts performance on the StrategyQA commonsense reasoning benchmark by 6.4%

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2307.13702v1::14`: The authors investigate the faithfulness of reasoning samples produced by large language m | 0.808 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2201.11903v6::2`: Chain-of-thought prompting improves performance on a range of arithmetic, commonsense, and | 0.806 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2205.11916v4::12`: The reasoning performance of chain‑of‑thought prompting improves with model size, followin | 0.801 | Large Language Models are Zero-Shot Reas |
|  | `2201.11903v6::11`: Experiments on arithmetic, symbolic, and commonsense reasoning demonstrate that chain-of-t | 0.796 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2307.13702v1::19`: The authors introduce metrics for evaluating chain-of-thought faithfulness, aiming to enab | 0.792 | Measuring Faithfulness in Chain-of-Thoug |

**`2203.11171v4::6`** [finding]: Self-consistency boosts performance on the ARC-challenge benchmark by 3.9%

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2304.15004v2::9`: More than 92% of reported emergent abilities on BIG‑Bench tasks appear under evaluation me | 0.782 | Are Emergent Abilities of Large Language |
|  | `2407.16833v2::10`: When sufficiently resourced, long‑context LLMs consistently outperform RAG in almost all e | 0.770 | Retrieval Augmented Generation or Long-C |
|  | `2407.16833v2::9`: The proposed Self‑Route method, which combines RAG and long‑context LLMs, achieves perform | 0.768 | Retrieval Augmented Generation or Long-C |
|  | `2402.14897v3::2`: The authors replicated the scaling experiments using three different families of models an | 0.756 | Chain-of-Thought Unfaithfulness as Disgu |
|  | `2407.16833v2::5`: Self-Route significantly reduces computation cost while maintaining performance comparable | 0.751 | Retrieval Augmented Generation or Long-C |

**`2203.11171v4::7`** [finding]: Chain-of-thought prompting significantly improves model performance across a variety of multi-step reasoning tasks.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2201.11903v6::2`: Chain-of-thought prompting improves performance on a range of arithmetic, commonsense, and | 0.946 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2205.11916v4::12`: The reasoning performance of chain‑of‑thought prompting improves with model size, followin | 0.939 | Large Language Models are Zero-Shot Reas |
|  | `2201.11903v6::8`: Chain‑of‑thought prompting outperforms standard prompting on arithmetic, commonsense, and  | 0.918 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2201.11903v6::10`: Chain-of-thought prompting is a simple and broadly applicable method for enhancing reasoni | 0.911 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2307.13702v1::14`: The authors investigate the faithfulness of reasoning samples produced by large language m | 0.895 | Measuring Faithfulness in Chain-of-Thoug |

**`2203.11171v4::8`** [finding]: Self-consistency replaces greedy decoding in chain-of-thought prompting and further improves language models' reasoning performance by a significant margin.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2205.11916v4::12`: The reasoning performance of chain‑of‑thought prompting improves with model size, followin | 0.906 | Large Language Models are Zero-Shot Reas |
|  | `2307.13702v1::14`: The authors investigate the faithfulness of reasoning samples produced by large language m | 0.904 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2201.11903v6::2`: Chain-of-thought prompting improves performance on a range of arithmetic, commonsense, and | 0.892 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2305.04388v2::14`: Chain-of-thought prompting can be systematically unfaithful, undermining the faithfulness  | 0.889 | Language Models Don't Always Say What Th |
|  | `2307.13702v1::0`: Large language models perform better when they produce step-by-step Chain-of-Thought reaso | 0.871 | Measuring Faithfulness in Chain-of-Thoug |

**`2203.11171v4::9`** [method]: Self-consistency works by sampling multiple reasoning paths from the language model and selecting the most consistent final answer via marginalization of the sampled paths.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2307.13702v1::14`: The authors investigate the faithfulness of reasoning samples produced by large language m | 0.843 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2307.13702v1::0`: Large language models perform better when they produce step-by-step Chain-of-Thought reaso | 0.809 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2201.11903v6::11`: Experiments on arithmetic, symbolic, and commonsense reasoning demonstrate that chain-of-t | 0.800 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2201.11903v6::2`: Chain-of-thought prompting improves performance on a range of arithmetic, commonsense, and | 0.787 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2205.11916v4::12`: The reasoning performance of chain‑of‑thought prompting improves with model size, followin | 0.787 | Large Language Models are Zero-Shot Reas |

**`2203.11171v4::10`** [definition]: Self-consistency is entirely unsupervised, requires no additional human annotation, training, auxiliary models, or fine‑tuning, and operates off‑the‑shelf with pre‑trained language models.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2203.15556v1::7`: Large language models should not be trained to their lowest possible loss in order to be c | 0.650 | Training Compute-Optimal Large Language  |
|  | `2203.15556v1::0`: Current large language models are significantly undertrained because recent work has focus | 0.642 | Training Compute-Optimal Large Language  |
|  | `2307.13702v1::7`: We find no accuracy gain from chain-of-thought reasoning when we replace the reasoning wit | 0.640 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2206.07682v2::8`: Emergent abilities of large language models are abilities that are absent in smaller-scale | 0.638 | Emergent Abilities of Large Language Mod |
|  | `2305.04388v2::8`: The standard training objectives for large language models do not explicitly incentivize t | 0.632 | Language Models Don't Always Say What Th |

**`2203.11171v4::11`** [finding]: Self-consistency improves over chain-of-thought prompting on all four evaluated language models (UL2‑20B, GPT‑3‑175B, LaMDA‑137B, PaLM‑540B) across all tested arithmetic and commonsense reasoning tasks.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2201.11903v6::2`: Chain-of-thought prompting improves performance on a range of arithmetic, commonsense, and | 0.921 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2201.11903v6::8`: Chain‑of‑thought prompting outperforms standard prompting on arithmetic, commonsense, and  | 0.885 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2205.11916v4::12`: The reasoning performance of chain‑of‑thought prompting improves with model size, followin | 0.878 | Large Language Models are Zero-Shot Reas |
|  | `2307.13702v1::14`: The authors investigate the faithfulness of reasoning samples produced by large language m | 0.872 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2201.11903v6::11`: Experiments on arithmetic, symbolic, and commonsense reasoning demonstrate that chain-of-t | 0.848 | Chain-of-Thought Prompting Elicits Reaso |

**`2203.11171v4::12`** [finding]: When used with PaLM‑540B or GPT‑3, self-consistency achieves new state‑of‑the‑art accuracy gains of +17.9% on GSM8K, +11.0% on SVAMP, +12.2% on AQuA, +6.4% on StrategyQA, and +3.9% on ARC‑challenge.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2205.11916v4::7`: When combined with the 540B‑parameter PaLM model, chain‑of‑thought prompting raises GSM8K  | 0.775 | Large Language Models are Zero-Shot Reas |
|  | `2205.11916v4::3`: Zero‑shot‑CoT raises accuracy on the GSM8K benchmark from 10.4% to 40.7% when using the la | 0.753 | Large Language Models are Zero-Shot Reas |
|  | `2205.11916v4::9`: Zero-shot-CoT raises GSM8K accuracy from 10.4% to 40.7% when evaluated with the large‑scal | 0.746 | Large Language Models are Zero-Shot Reas |
|  | `2201.11903v6::9`: On the GSM8K math word‑problem benchmark, chain‑of‑thought prompting with the PaLM 540B mo | 0.733 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2205.11916v4::4`: Similar magnitude improvements from Zero‑shot‑CoT are observed with the off‑the‑shelf 540‑ | 0.721 | Large Language Models are Zero-Shot Reas |

**`2203.11171v4::13`** [finding]: Self-consistency robustly boosts performance on NLP tasks where adding a chain‑of‑thought might otherwise hurt performance compared to standard prompting.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2201.11903v6::2`: Chain-of-thought prompting improves performance on a range of arithmetic, commonsense, and | 0.868 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2205.11916v4::12`: The reasoning performance of chain‑of‑thought prompting improves with model size, followin | 0.851 | Large Language Models are Zero-Shot Reas |
|  | `2305.04388v2::14`: Chain-of-thought prompting can be systematically unfaithful, undermining the faithfulness  | 0.842 | Language Models Don't Always Say What Th |
|  | `2201.11903v6::8`: Chain‑of‑thought prompting outperforms standard prompting on arithmetic, commonsense, and  | 0.839 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2307.13702v1::14`: The authors investigate the faithfulness of reasoning samples produced by large language m | 0.834 | Measuring Faithfulness in Chain-of-Thoug |

**`2203.11171v4::14`** [finding]: Self-consistency significantly outperforms sample‑and‑rank, beam search, and ensemble‑based approaches, and remains robust to different sampling strategies and imperfect prompts.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2206.04615v3::2`: Performance is remarkably similar across model classes, though sparsity provides benefits | 0.750 | Beyond the Imitation Game: Quantifying a |
|  | `2407.16833v2::10`: When sufficiently resourced, long‑context LLMs consistently outperform RAG in almost all e | 0.739 | Retrieval Augmented Generation or Long-C |
|  | `2407.16833v2::2`: When provided with sufficient resources, long-context LLMs consistently outperform RAG in  | 0.732 | Retrieval Augmented Generation or Long-C |
|  | `2407.16833v2::5`: Self-Route significantly reduces computation cost while maintaining performance comparable | 0.717 | Retrieval Augmented Generation or Long-C |
|  | `2001.08361v1::6`: Larger models are significantly more sample-efficient than smaller models | 0.713 | Scaling Laws for Neural Language Models |

**`2203.11171v4::15`** [method]: The authors introduced a method called self-consistency, which generates multiple reasoning paths and selects the most common answer.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2305.04388v2::6`: Chain-of-thought prompting significantly improves performance on many tasks, often both de | 0.733 | Language Models Don't Always Say What Th |
|  | `2307.13702v1::19`: The authors introduce metrics for evaluating chain-of-thought faithfulness, aiming to enab | 0.728 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2307.13702v1::14`: The authors investigate the faithfulness of reasoning samples produced by large language m | 0.722 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2201.11903v6::0`: Generating a chain of thought—a series of intermediate reasoning steps—significantly impro | 0.715 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2307.13702v1::15`: Experiments show large variation in the extent of post-hoc reasoning across tasks. | 0.714 | Measuring Faithfulness in Chain-of-Thoug |

**`2203.11171v4::16`** [finding]: Self-consistency significantly improves accuracy on a range of arithmetic and commonsense reasoning tasks across four large language models of varying scales.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2201.11903v6::2`: Chain-of-thought prompting improves performance on a range of arithmetic, commonsense, and | 0.875 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2201.11903v6::11`: Experiments on arithmetic, symbolic, and commonsense reasoning demonstrate that chain-of-t | 0.848 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2307.13702v1::14`: The authors investigate the faithfulness of reasoning samples produced by large language m | 0.832 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2201.11903v6::0`: Generating a chain of thought—a series of intermediate reasoning steps—significantly impro | 0.823 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2205.11916v4::12`: The reasoning performance of chain‑of‑thought prompting improves with model size, followin | 0.818 | Large Language Models are Zero-Shot Reas |

**`2203.11171v4::17`** [finding]: Self-consistency enables the collection of rationales for reasoning tasks and provides uncertainty estimates and better calibration of language model outputs.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2307.13702v1::14`: The authors investigate the faithfulness of reasoning samples produced by large language m | 0.811 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2201.11903v6::11`: Experiments on arithmetic, symbolic, and commonsense reasoning demonstrate that chain-of-t | 0.801 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2307.13702v1::9`: We find that smaller models often generate more faithful reasoning than larger, more capab | 0.784 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2201.11903v6::2`: Chain-of-thought prompting improves performance on a range of arithmetic, commonsense, and | 0.782 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2307.13702v1::15`: Experiments show large variation in the extent of post-hoc reasoning across tasks. | 0.780 | Measuring Faithfulness in Chain-of-Thoug |

**`2203.11171v4::18`** [limitation]: A limitation of self-consistency is that it requires additional computation, though using a small number of paths (e.g., 5 or 10) captures most of the performance gains because performance saturates quickly.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2407.16833v2::5`: Self-Route significantly reduces computation cost while maintaining performance comparable | 0.734 | Retrieval Augmented Generation or Long-C |
|  | `2201.11903v6::4`: Scaling up language model size improves overall performance and sample efficiency but is i | 0.728 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2206.07682v2::6`: Performance on certain downstream tasks does not continuously improve as a function of sca | 0.722 | Emergent Abilities of Large Language Mod |
|  | `2206.07682v2::3`: The existence of emergent abilities implies that additional scaling could further expand t | 0.719 | Emergent Abilities of Large Language Mod |
|  | `2307.13702v1::9`: We find that smaller models often generate more faithful reasoning than larger, more capab | 0.716 | Measuring Faithfulness in Chain-of-Thoug |

**`2203.11171v4::19`** [limitation]: Language models can sometimes produce incorrect or nonsensical reasoning paths, indicating a need for further work to better ground rationale generation.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2201.11903v6::6`: Generating natural‑language rationales as intermediate steps can aid arithmetic reasoning, | 0.798 | Chain-of-Thought Prompting Elicits Reaso |
|  | `2307.13702v1::9`: We find that smaller models often generate more faithful reasoning than larger, more capab | 0.794 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2307.13702v1::4`: As models become larger and more capable, they tend to produce less faithful reasoning on  | 0.773 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2305.04388v2::1`: When models are biased toward incorrect answers, they frequently generate CoT explanations | 0.764 | Language Models Don't Always Say What Th |
|  | `2304.15004v2::14`: Proper controls are critical when making claims about capabilities of large language model | 0.763 | Are Emergent Abilities of Large Language |

### Retrieval meets Long Context Large Language Models (`2310.03025v2`)

**`2310.03025v2::0`** [finding]: A retrieval-augmented large language model with a 4K context window achieves comparable performance to a fine-tuned model with a 16K context window using positional interpolation on long-context tasks, while requiring much less computation.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2407.16833v2::6`: Retrieval-augmented generation (RAG) is both an effective and efficient approach for large | 0.863 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::14`: Long-context LLMs (LC) demonstrate superior performance in long-context understanding comp | 0.851 | Retrieval Augmented Generation or Long-C |
|  | `2001.08361v1::8`: Language modeling loss follows precise power-law scaling with training time, context lengt | 0.823 | Scaling Laws for Neural Language Models |
| ⚠ | `2407.16833v2::18`: The study’s findings provide valuable insights for the practical deployment of long-contex | 0.812 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::0`: Retrieval Augmented Generation (RAG) is a powerful tool for Large Language Models (LLMs) t | 0.809 | Retrieval Augmented Generation or Long-C |

**`2310.03025v2::1`** [finding]: Retrieval augmentation significantly improves the performance of large language models regardless of the size of their extended context windows.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2407.16833v2::6`: Retrieval-augmented generation (RAG) is both an effective and efficient approach for large | 0.880 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::14`: Long-context LLMs (LC) demonstrate superior performance in long-context understanding comp | 0.846 | Retrieval Augmented Generation or Long-C |
|  | `2001.08361v1::8`: Language modeling loss follows precise power-law scaling with training time, context lengt | 0.831 | Scaling Laws for Neural Language Models |
| ⚠ | `2407.16833v2::18`: The study’s findings provide valuable insights for the practical deployment of long-contex | 0.823 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::0`: Retrieval Augmented Generation (RAG) is a powerful tool for Large Language Models (LLMs) t | 0.821 | Retrieval Augmented Generation or Long-C |

**`2310.03025v2::2`** [finding]: Retrieval-augmented Llama2-70B with a 32K context window outperforms GPT-3.5-turbo-16k and Davinci003 on the average score across nine long-context tasks, including question answering, query-based summarization, and in-context few-shot learning.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2407.16833v2::14`: Long-context LLMs (LC) demonstrate superior performance in long-context understanding comp | 0.826 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::8`: Long-context LLMs (LC) surpass RAG in long-context understanding, while RAG is significant | 0.775 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::0`: Retrieval Augmented Generation (RAG) is a powerful tool for Large Language Models (LLMs) t | 0.769 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::10`: When sufficiently resourced, long‑context LLMs consistently outperform RAG in almost all e | 0.767 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::6`: Retrieval-augmented generation (RAG) is both an effective and efficient approach for large | 0.766 | Retrieval Augmented Generation or Long-C |

**`2310.03025v2::3`** [finding]: Retrieval-augmented Llama2-70B with a 32K context window outperforms its non-retrieval Llama2-70B-32k baseline by a margin and generates text much faster.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2407.16833v2::14`: Long-context LLMs (LC) demonstrate superior performance in long-context understanding comp | 0.815 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::0`: Retrieval Augmented Generation (RAG) is a powerful tool for Large Language Models (LLMs) t | 0.794 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::10`: When sufficiently resourced, long‑context LLMs consistently outperform RAG in almost all e | 0.778 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::6`: Retrieval-augmented generation (RAG) is both an effective and efficient approach for large | 0.778 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::8`: Long-context LLMs (LC) surpass RAG in long-context understanding, while RAG is significant | 0.770 | Retrieval Augmented Generation or Long-C |

**`2310.03025v2::4`** [method]: The study compares retrieval augmentation and long-context window extension using two state-of-the-art pretrained large language models: a proprietary 43B GPT model and Llama2-70B.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2407.16833v2::6`: Retrieval-augmented generation (RAG) is both an effective and efficient approach for large | 0.868 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::14`: Long-context LLMs (LC) demonstrate superior performance in long-context understanding comp | 0.864 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::18`: The study’s findings provide valuable insights for the practical deployment of long-contex | 0.827 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::8`: Long-context LLMs (LC) surpass RAG in long-context understanding, while RAG is significant | 0.818 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::0`: Retrieval Augmented Generation (RAG) is a powerful tool for Large Language Models (LLMs) t | 0.815 | Retrieval Augmented Generation or Long-C |

**`2310.03025v2::5`** [finding]: Retrieval-augmentation significantly improves the performance of 4K context large language models (LLMs).

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2407.16833v2::6`: Retrieval-augmented generation (RAG) is both an effective and efficient approach for large | 0.884 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::14`: Long-context LLMs (LC) demonstrate superior performance in long-context understanding comp | 0.874 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::0`: Retrieval Augmented Generation (RAG) is a powerful tool for Large Language Models (LLMs) t | 0.829 | Retrieval Augmented Generation or Long-C |
|  | `2001.08361v1::8`: Language modeling loss follows precise power-law scaling with training time, context lengt | 0.820 | Scaling Laws for Neural Language Models |
| ⚠ | `2407.16833v2::8`: Long-context LLMs (LC) surpass RAG in long-context understanding, while RAG is significant | 0.814 | Retrieval Augmented Generation or Long-C |

**`2310.03025v2::6`** [finding]: A simple retrieval-augmented baseline achieves average scores comparable to 16K context LLMs, with scores of 29.32 versus 29.45 for GPT-43B and 36.02 versus 36.78 for Llama2-70B.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2407.16833v2::14`: Long-context LLMs (LC) demonstrate superior performance in long-context understanding comp | 0.759 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::0`: Retrieval Augmented Generation (RAG) is a powerful tool for Large Language Models (LLMs) t | 0.737 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::10`: When sufficiently resourced, long‑context LLMs consistently outperform RAG in almost all e | 0.733 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::17`: The proposed hybrid approach achieves performance comparable to long-context LLMs while in | 0.731 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::8`: Long-context LLMs (LC) surpass RAG in long-context understanding, while RAG is significant | 0.728 | Retrieval Augmented Generation or Long-C |

**`2310.03025v2::7`** [finding]: The performance of long‑context LLMs (16K or 32K) can still be improved by adding retrieval, especially for the larger Llama2-70B model.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2407.16833v2::14`: Long-context LLMs (LC) demonstrate superior performance in long-context understanding comp | 0.754 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::15`: Retrieval Augmented Generation (RAG) remains a viable option because it incurs lower compu | 0.730 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::10`: When sufficiently resourced, long‑context LLMs consistently outperform RAG in almost all e | 0.726 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::18`: The study’s findings provide valuable insights for the practical deployment of long-contex | 0.723 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::2`: When provided with sufficient resources, long-context LLMs consistently outperform RAG in  | 0.717 | Retrieval Augmented Generation or Long-C |

**`2310.03025v2::8`** [finding]: Retrieval‑augmented Llama2-70B-32k-ret (32K context) attains an average score of 43.6, outperforming GPT‑3.5‑turbo‑16k (42.8) and Davinci‑003 on the evaluated tasks.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2407.16833v2::14`: Long-context LLMs (LC) demonstrate superior performance in long-context understanding comp | 0.736 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::0`: Retrieval Augmented Generation (RAG) is a powerful tool for Large Language Models (LLMs) t | 0.722 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::10`: When sufficiently resourced, long‑context LLMs consistently outperform RAG in almost all e | 0.710 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::8`: Long-context LLMs (LC) surpass RAG in long-context understanding, while RAG is significant | 0.703 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::15`: Retrieval Augmented Generation (RAG) remains a viable option because it incurs lower compu | 0.700 | Retrieval Augmented Generation or Long-C |

**`2310.03025v2::9`** [finding]: Retrieval‑augmented Llama2-70B-32k-ret outperforms its non‑retrieval Llama2-70B-32k baseline (average score 40.9) and generates text about four times faster on NarrativeQA.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2407.16833v2::14`: Long-context LLMs (LC) demonstrate superior performance in long-context understanding comp | 0.749 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::10`: When sufficiently resourced, long‑context LLMs consistently outperform RAG in almost all e | 0.735 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::0`: Retrieval Augmented Generation (RAG) is a powerful tool for Large Language Models (LLMs) t | 0.734 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::6`: Retrieval-augmented generation (RAG) is both an effective and efficient approach for large | 0.719 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::8`: Long-context LLMs (LC) surpass RAG in long-context understanding, while RAG is significant | 0.714 | Retrieval Augmented Generation or Long-C |

**`2310.03025v2::10`** [finding]: Retrieval largely boosts the performance of both 4K short context LLMs and 16K/32K long context LLMs on long‑context QA and query‑based summarization tasks

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2407.16833v2::14`: Long-context LLMs (LC) demonstrate superior performance in long-context understanding comp | 0.908 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::8`: Long-context LLMs (LC) surpass RAG in long-context understanding, while RAG is significant | 0.871 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::10`: When sufficiently resourced, long‑context LLMs consistently outperform RAG in almost all e | 0.837 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::6`: Retrieval-augmented generation (RAG) is both an effective and efficient approach for large | 0.836 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::0`: Retrieval Augmented Generation (RAG) is a powerful tool for Large Language Models (LLMs) t | 0.804 | Retrieval Augmented Generation or Long-C |

**`2310.03025v2::11`** [finding]: A 4K‑context LLM with simple retrieval‑augmentation can achieve performance comparable to a 16K long‑context LLM while being more inference‑efficient

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2407.16833v2::14`: Long-context LLMs (LC) demonstrate superior performance in long-context understanding comp | 0.899 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::8`: Long-context LLMs (LC) surpass RAG in long-context understanding, while RAG is significant | 0.851 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::6`: Retrieval-augmented generation (RAG) is both an effective and efficient approach for large | 0.844 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::10`: When sufficiently resourced, long‑context LLMs consistently outperform RAG in almost all e | 0.828 | Retrieval Augmented Generation or Long-C |
|  | `2001.08361v1::8`: Language modeling loss follows precise power-law scaling with training time, context lengt | 0.793 | Scaling Laws for Neural Language Models |

**`2310.03025v2::12`** [finding]: The best model, Llama2‑70B‑32k‑ret, outperforms GPT‑3.5‑turbo‑16k and Davinci003 in average score across a suite of downstream tasks with informative queries after both context‑window extension and retrieval‑augmentation

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2407.16833v2::14`: Long-context LLMs (LC) demonstrate superior performance in long-context understanding comp | 0.812 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::8`: Long-context LLMs (LC) surpass RAG in long-context understanding, while RAG is significant | 0.796 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::10`: When sufficiently resourced, long‑context LLMs consistently outperform RAG in almost all e | 0.783 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::6`: Retrieval-augmented generation (RAG) is both an effective and efficient approach for large | 0.771 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::18`: The study’s findings provide valuable insights for the practical deployment of long-contex | 0.765 | Retrieval Augmented Generation or Long-C |

**`2310.03025v2::13`** [definition]: Combining retrieval augmentation with long‑context techniques is a promising direction for building better large language models

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2407.16833v2::6`: Retrieval-augmented generation (RAG) is both an effective and efficient approach for large | 0.885 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::14`: Long-context LLMs (LC) demonstrate superior performance in long-context understanding comp | 0.862 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::0`: Retrieval Augmented Generation (RAG) is a powerful tool for Large Language Models (LLMs) t | 0.823 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::18`: The study’s findings provide valuable insights for the practical deployment of long-contex | 0.818 | Retrieval Augmented Generation or Long-C |
| ⚠ | `2407.16833v2::8`: Long-context LLMs (LC) surpass RAG in long-context understanding, while RAG is significant | 0.804 | Retrieval Augmented Generation or Long-C |

### Retrieval Augmented Generation or Long-Context LLMs? A Comprehensive Study and Hybrid Approach (`2407.16833v2`)

**`2407.16833v2::0`** [finding]: Retrieval Augmented Generation (RAG) is a powerful tool for Large Language Models (LLMs) to efficiently process overly lengthy contexts.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2310.03025v2::5`: Retrieval-augmentation significantly improves the performance of 4K context large language | 0.829 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::13`: Combining retrieval augmentation with long‑context techniques is a promising direction for | 0.823 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::1`: Retrieval augmentation significantly improves the performance of large language models reg | 0.821 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::4`: The study compares retrieval augmentation and long-context window extension using two stat | 0.815 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::0`: A retrieval-augmented large language model with a 4K context window achieves comparable pe | 0.809 | Retrieval meets Long Context Large Langu |

**`2407.16833v2::1`** [finding]: Recent LLMs such as Gemini-1.5 and GPT-4 demonstrate exceptional capabilities to understand long contexts directly without external retrieval.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2310.03025v2::11`: A 4K‑context LLM with simple retrieval‑augmentation can achieve performance comparable to  | 0.726 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::10`: Retrieval largely boosts the performance of both 4K short context LLMs and 16K/32K long co | 0.724 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::7`: The performance of long‑context LLMs (16K or 32K) can still be improved by adding retrieva | 0.685 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::6`: A simple retrieval-augmented baseline achieves average scores comparable to 16K context LL | 0.684 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::5`: Retrieval-augmentation significantly improves the performance of 4K context large language | 0.683 | Retrieval meets Long Context Large Langu |

**`2407.16833v2::2`** [finding]: When provided with sufficient resources, long-context LLMs consistently outperform RAG in terms of average performance across benchmark datasets.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2203.11171v4::14`: Self-consistency significantly outperforms sample‑and‑rank, beam search, and ensemble‑base | 0.732 | Self-Consistency Improves Chain of Thoug |
| ⚠ | `2310.03025v2::6`: A simple retrieval-augmented baseline achieves average scores comparable to 16K context LL | 0.718 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::7`: The performance of long‑context LLMs (16K or 32K) can still be improved by adding retrieva | 0.717 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::10`: Retrieval largely boosts the performance of both 4K short context LLMs and 16K/32K long co | 0.711 | Retrieval meets Long Context Large Langu |
|  | `2203.11171v4::6`: Self-consistency boosts performance on the ARC-challenge benchmark by 3.9% | 0.695 | Self-Consistency Improves Chain of Thoug |

**`2407.16833v2::3`** [finding]: RAG has a significantly lower computational cost compared to long-context LLMs, representing a distinct advantage.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2310.03025v2::6`: A simple retrieval-augmented baseline achieves average scores comparable to 16K context LL | 0.660 | Retrieval meets Long Context Large Langu |
|  | `2001.08361v1::13`: Larger models are more sample‑efficient, achieving the same loss with fewer optimization s | 0.649 | Scaling Laws for Neural Language Models |
|  | `2206.04615v3::2`: Performance is remarkably similar across model classes, though sparsity provides benefits | 0.634 | Beyond the Imitation Game: Quantifying a |
|  | `2001.08361v1::6`: Larger models are significantly more sample-efficient than smaller models | 0.631 | Scaling Laws for Neural Language Models |
|  | `2307.13702v1::18`: Smaller models may be preferable when faithful reasoning is important. | 0.617 | Measuring Faithfulness in Chain-of-Thoug |

**`2407.16833v2::4`** [method]: Self-Route is a method that routes queries to either RAG or a long-context LLM based on the model's self‑reflection.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2203.11171v4::0`: Self-consistency is a decoding strategy that samples a diverse set of reasoning paths and  | 0.721 | Self-Consistency Improves Chain of Thoug |
|  | `2203.11171v4::9`: Self-consistency works by sampling multiple reasoning paths from the language model and se | 0.714 | Self-Consistency Improves Chain of Thoug |
|  | `2203.11171v4::15`: The authors introduced a method called self-consistency, which generates multiple reasonin | 0.667 | Self-Consistency Improves Chain of Thoug |
|  | `2307.13702v1::5`: Chain-of-Thought can be faithful when circumstances such as model size and task are carefu | 0.662 | Measuring Faithfulness in Chain-of-Thoug |
|  | `2203.11171v4::17`: Self-consistency enables the collection of rationales for reasoning tasks and provides unc | 0.660 | Self-Consistency Improves Chain of Thoug |

**`2407.16833v2::5`** [finding]: Self-Route significantly reduces computation cost while maintaining performance comparable to long-context LLMs.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2203.11171v4::6`: Self-consistency boosts performance on the ARC-challenge benchmark by 3.9% | 0.751 | Self-Consistency Improves Chain of Thoug |
|  | `2203.11171v4::18`: A limitation of self-consistency is that it requires additional computation, though using  | 0.734 | Self-Consistency Improves Chain of Thoug |
|  | `2001.08361v1::2`: Network width or depth have minimal effects on loss within a wide range of architectures | 0.733 | Scaling Laws for Neural Language Models |
|  | `2203.11171v4::13`: Self-consistency robustly boosts performance on NLP tasks where adding a chain‑of‑thought  | 0.721 | Self-Consistency Improves Chain of Thoug |
|  | `2203.11171v4::2`: Self-consistency boosts performance on the GSM8K arithmetic benchmark by 17.9% | 0.718 | Self-Consistency Improves Chain of Thoug |

**`2407.16833v2::6`** [finding]: Retrieval-augmented generation (RAG) is both an effective and efficient approach for large language models (LLMs) to leverage external knowledge

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2310.03025v2::13`: Combining retrieval augmentation with long‑context techniques is a promising direction for | 0.885 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::5`: Retrieval-augmentation significantly improves the performance of 4K context large language | 0.884 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::1`: Retrieval augmentation significantly improves the performance of large language models reg | 0.880 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::4`: The study compares retrieval augmentation and long-context window extension using two stat | 0.868 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::0`: A retrieval-augmented large language model with a 4K context window achieves comparable pe | 0.863 | Retrieval meets Long Context Large Langu |

**`2407.16833v2::7`** [definition]: Gemini 1.5 can process up to 1 million tokens per input

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2001.08361v1::15`: The optimal batch size for training these Transformer language models is about 1–2 million | 0.673 | Scaling Laws for Neural Language Models |
|  | `2203.15556v1::10`: Most recent large models (e.g., GPT‑3, Jurassic‑1, Gopher) are trained on approximately 30 | 0.669 | Training Compute-Optimal Large Language  |
|  | `2205.11916v4::2`: Zero‑shot‑CoT raises accuracy on the MultiArith benchmark from 17.7% to 78.7% when using t | 0.648 | Large Language Models are Zero-Shot Reas |
|  | `2203.15556v1::1`: For compute-optimal training, model size and the number of training tokens should be scale | 0.639 | Training Compute-Optimal Large Language  |
|  | `2205.11916v4::8`: Zero-shot-CoT raises MultiArith accuracy from 17.7% to 78.7% when evaluated with the large | 0.631 | Large Language Models are Zero-Shot Reas |

**`2407.16833v2::8`** [finding]: Long-context LLMs (LC) surpass RAG in long-context understanding, while RAG is significantly more cost‑efficient

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2310.03025v2::10`: Retrieval largely boosts the performance of both 4K short context LLMs and 16K/32K long co | 0.871 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::11`: A 4K‑context LLM with simple retrieval‑augmentation can achieve performance comparable to  | 0.851 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::4`: The study compares retrieval augmentation and long-context window extension using two stat | 0.818 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::5`: Retrieval-augmentation significantly improves the performance of 4K context large language | 0.814 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::13`: Combining retrieval augmentation with long‑context techniques is a promising direction for | 0.804 | Retrieval meets Long Context Large Langu |

**`2407.16833v2::9`** [method]: The proposed Self‑Route method, which combines RAG and long‑context LLMs, achieves performance comparable to long‑context LLMs but at a much lower computational cost

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2310.03025v2::11`: A 4K‑context LLM with simple retrieval‑augmentation can achieve performance comparable to  | 0.775 | Retrieval meets Long Context Large Langu |
|  | `2203.11171v4::6`: Self-consistency boosts performance on the ARC-challenge benchmark by 3.9% | 0.768 | Self-Consistency Improves Chain of Thoug |
|  | `2203.11171v4::2`: Self-consistency boosts performance on the GSM8K arithmetic benchmark by 17.9% | 0.757 | Self-Consistency Improves Chain of Thoug |
|  | `2203.11171v4::3`: Self-consistency boosts performance on the SVAMP arithmetic benchmark by 11.0% | 0.756 | Self-Consistency Improves Chain of Thoug |
| ⚠ | `2310.03025v2::10`: Retrieval largely boosts the performance of both 4K short context LLMs and 16K/32K long co | 0.750 | Retrieval meets Long Context Large Langu |

**`2407.16833v2::10`** [finding]: When sufficiently resourced, long‑context LLMs consistently outperform RAG in almost all experimental settings

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2310.03025v2::10`: Retrieval largely boosts the performance of both 4K short context LLMs and 16K/32K long co | 0.837 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::11`: A 4K‑context LLM with simple retrieval‑augmentation can achieve performance comparable to  | 0.828 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::5`: Retrieval-augmentation significantly improves the performance of 4K context large language | 0.790 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::12`: The best model, Llama2‑70B‑32k‑ret, outperforms GPT‑3.5‑turbo‑16k and Davinci003 in averag | 0.783 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::3`: Retrieval-augmented Llama2-70B with a 32K context window outperforms its non-retrieval Lla | 0.778 | Retrieval meets Long Context Large Langu |

**`2407.16833v2::11`** [finding]: Predictions from long‑context LLMs and RAG are identical for over 60% of queries

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2310.03025v2::10`: Retrieval largely boosts the performance of both 4K short context LLMs and 16K/32K long co | 0.801 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::11`: A 4K‑context LLM with simple retrieval‑augmentation can achieve performance comparable to  | 0.766 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::13`: Combining retrieval augmentation with long‑context techniques is a promising direction for | 0.754 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::5`: Retrieval-augmentation significantly improves the performance of 4K context large language | 0.752 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::4`: The study compares retrieval augmentation and long-context window extension using two stat | 0.751 | Retrieval meets Long Context Large Langu |

**`2407.16833v2::12`** [finding]: Self‑Route reduces the cost by 65% for Gemini‑1.5‑Pro and by 39% for GPT‑4O while maintaining overall performance comparable to long‑context LLMs

| Label | Neighbour | Score | Paper |
|---|---|---|---|
|  | `2203.11171v4::12`: When used with PaLM‑540B or GPT‑3, self-consistency achieves new state‑of‑the‑art accuracy | 0.652 | Self-Consistency Improves Chain of Thoug |
|  | `2203.11171v4::6`: Self-consistency boosts performance on the ARC-challenge benchmark by 3.9% | 0.625 | Self-Consistency Improves Chain of Thoug |
|  | `2001.08361v1::2`: Network width or depth have minimal effects on loss within a wide range of architectures | 0.625 | Scaling Laws for Neural Language Models |
|  | `2203.15556v1::13`: Reducing model size, as done with Chinchilla, considerably lowers inference cost and facil | 0.615 | Training Compute-Optimal Large Language  |
|  | `2203.11171v4::2`: Self-consistency boosts performance on the GSM8K arithmetic benchmark by 17.9% | 0.612 | Self-Consistency Improves Chain of Thoug |

**`2407.16833v2::13`** [finding]: Despite the extra cost of retrieval, a retrieval system is easier to set up and can be hosted on the customer side

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2310.03025v2::7`: The performance of long‑context LLMs (16K or 32K) can still be improved by adding retrieva | 0.666 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::6`: A simple retrieval-augmented baseline achieves average scores comparable to 16K context LL | 0.644 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::3`: Retrieval-augmented Llama2-70B with a 32K context window outperforms its non-retrieval Lla | 0.633 | Retrieval meets Long Context Large Langu |
|  | `2001.08361v1::12`: Transfer to a different data distribution incurs a roughly constant loss offset, but perfo | 0.625 | Scaling Laws for Neural Language Models |
| ⚠ | `2310.03025v2::1`: Retrieval augmentation significantly improves the performance of large language models reg | 0.624 | Retrieval meets Long Context Large Langu |

**`2407.16833v2::14`** [finding]: Long-context LLMs (LC) demonstrate superior performance in long-context understanding compared to Retrieval Augmented Generation (RAG).

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2310.03025v2::10`: Retrieval largely boosts the performance of both 4K short context LLMs and 16K/32K long co | 0.908 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::11`: A 4K‑context LLM with simple retrieval‑augmentation can achieve performance comparable to  | 0.899 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::5`: Retrieval-augmentation significantly improves the performance of 4K context large language | 0.874 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::4`: The study compares retrieval augmentation and long-context window extension using two stat | 0.864 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::13`: Combining retrieval augmentation with long‑context techniques is a promising direction for | 0.862 | Retrieval meets Long Context Large Langu |

**`2407.16833v2::15`** [finding]: Retrieval Augmented Generation (RAG) remains a viable option because it incurs lower computational cost and performs well when the input length considerably exceeds the model's context window size.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2310.03025v2::3`: Retrieval-augmented Llama2-70B with a 32K context window outperforms its non-retrieval Lla | 0.761 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::1`: Retrieval augmentation significantly improves the performance of large language models reg | 0.752 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::2`: Retrieval-augmented Llama2-70B with a 32K context window outperforms GPT-3.5-turbo-16k and | 0.741 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::7`: The performance of long‑context LLMs (16K or 32K) can still be improved by adding retrieva | 0.730 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::5`: Retrieval-augmentation significantly improves the performance of 4K context large language | 0.727 | Retrieval meets Long Context Large Langu |

**`2407.16833v2::16`** [method]: The proposed method dynamically routes queries based on model self‑reflection, thereby combining the strengths of both RAG and long-context LLMs.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2310.03025v2::10`: Retrieval largely boosts the performance of both 4K short context LLMs and 16K/32K long co | 0.789 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::11`: A 4K‑context LLM with simple retrieval‑augmentation can achieve performance comparable to  | 0.782 | Retrieval meets Long Context Large Langu |
|  | `2203.11171v4::0`: Self-consistency is a decoding strategy that samples a diverse set of reasoning paths and  | 0.772 | Self-Consistency Improves Chain of Thoug |
|  | `2203.11171v4::9`: Self-consistency works by sampling multiple reasoning paths from the language model and se | 0.769 | Self-Consistency Improves Chain of Thoug |
| ⚠ | `2310.03025v2::12`: The best model, Llama2‑70B‑32k‑ret, outperforms GPT‑3.5‑turbo‑16k and Davinci003 in averag | 0.754 | Retrieval meets Long Context Large Langu |

**`2407.16833v2::17`** [finding]: The proposed hybrid approach achieves performance comparable to long-context LLMs while incurring significantly reduced computational cost.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2310.03025v2::11`: A 4K‑context LLM with simple retrieval‑augmentation can achieve performance comparable to  | 0.739 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::6`: A simple retrieval-augmented baseline achieves average scores comparable to 16K context LL | 0.731 | Retrieval meets Long Context Large Langu |
|  | `2206.04615v3::2`: Performance is remarkably similar across model classes, though sparsity provides benefits | 0.724 | Beyond the Imitation Game: Quantifying a |
|  | `2203.15556v1::1`: For compute-optimal training, model size and the number of training tokens should be scale | 0.723 | Training Compute-Optimal Large Language  |
|  | `2203.15556v1::8`: This work finds that, for a fixed FLOP budget, model size and the number of training token | 0.718 | Training Compute-Optimal Large Language  |

**`2407.16833v2::18`** [finding]: The study’s findings provide valuable insights for the practical deployment of long-context language models and guide future research on optimizing retrieval‑augmented techniques.

| Label | Neighbour | Score | Paper |
|---|---|---|---|
| ⚠ | `2310.03025v2::4`: The study compares retrieval augmentation and long-context window extension using two stat | 0.827 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::1`: Retrieval augmentation significantly improves the performance of large language models reg | 0.823 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::13`: Combining retrieval augmentation with long‑context techniques is a promising direction for | 0.818 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::0`: A retrieval-augmented large language model with a 4K context window achieves comparable pe | 0.812 | Retrieval meets Long Context Large Langu |
| ⚠ | `2310.03025v2::5`: Retrieval-augmentation significantly improves the performance of 4K context large language | 0.806 | Retrieval meets Long Context Large Langu |
