# Labelling guide: how two claims relate

**Owner:** Yassine. **Status:** confirmed by the owner, 2026-12-08. Claude drafted it. The
owner read the definitions and confirmed all 9 worked examples, and set the relabel bar.

This guide is the single definition of "papers disagree" (ADR-0016). Three things use the same
definitions:
- the adjudicator prompt, which quotes the block between the markers below word for word (a unit
  test fails if they drift apart);
- every human labelling and review pass;
- evaluation.

To change a definition, edit it here, copy it into the prompt, and bump the prompt version.

## Definitions

<!-- definitions:start -->
- Two claims are about the same question when both answer the same comparison, effect or property (for example: does retrieval on a short context match a long-context model on long-context tasks?). Claims about different questions are neither, however similar their words.
- contradicts: same question, opposite answers, neither claim hedged, and the two cannot both be true as stated.
- disputes: same question, and one claim argues against, questions or substantially qualifies the other's finding, but both could be true as stated: one of them is hedged (may, might, suggests, likely, hypothesize), or a stated condition or scope limits the opposition.
- supports: same question, same answer: the candidate states the same finding as the anchor, or directly implies it.
- neither: anything else: a different question, compatible claims, different conditions or scope with no opposition between the findings, or one claim merely restating or citing the other.
- A claim with several parts is judged on the part that answers the shared question. If one part opposes the other claim and another part agrees with it, the opposition decides.
- Only a claim that asserts a finding can be disputed or contradicted. A claim that only defines, names or presupposes a phenomenon (or proposes research on it) states no finding about it, so a claim that the phenomenon is an artifact or not real is neither with it.
- When unsure between contradicts and disputes, answer disputes. When unsure whether there is any opposition or support at all, answer neither.
<!-- definitions:end -->

**How to apply them, in order:**
1. Same question? If not, the answer is **neither**.
2. Same answer? Then **supports**, but only if one states or implies the other. Merely
   compatible claims are **neither**.
3. Opposite answers? Then **contradicts** if both are flat and cannot both hold, and
   **disputes** if a hedge or a stated condition lets both hold.

Relations are judged per claim pair, not per paper. The same two papers can support each other
on one question and contradict each other on another (examples 1 and 7).

## Worked examples (drafted by Claude, confirmed by the owner)

These are rows from the spike spot-check (`docs/reviews/spike_spot_check.md`). Because they
appear here, they can no longer serve as a blind test. The blind relabel uses pairs the owner has
never seen (see "Relabel protocol").

| # | claim A | claim B | label | why | owner |
|---|---|---|---|---|---|
| 1 | `2310.03025v2::11` A 4K-context LLM with simple retrieval-augmentation can achieve performance comparable to a 16K long-context LLM while being more inference-efficient | `2407.16833v2::14` Long-context LLMs (LC) demonstrate superior performance in long-context understanding compared to RAG. | **contradicts** | Same question (RAG on a short context vs a long-context model), opposite answers, neither claim hedged. | ok |
| 2 | `2310.03025v2::11` (as above) | `2407.16833v2::8` Long-context LLMs (LC) surpass RAG in long-context understanding, while RAG is significantly more cost-efficient | **contradicts** | A claim with two parts. The performance part opposes A flatly; the cost part agrees with A. The opposition decides. | ok |
| 3 | `2310.03025v2::11` (as above) | `2407.16833v2::10` When sufficiently resourced, long-context LLMs consistently outperform RAG in almost all experimental settings | **disputes** | Opposite answers, but B states a condition ("when sufficiently resourced") that A's 4K setting need not meet, so both can be true. | ok |
| 4 | `2206.07682v2::2` Emergent abilities cannot be predicted simply by extrapolating the performance of smaller models. | `2304.15004v2::10` The authors hypothesize that emergent abilities are a mirage caused primarily by the researcher's choice of nonlinear or discontinuous metrics … | **disputes** | B argues against A's finding, but as a hypothesis (hedged). | ok |
| 5 | `2304.15004v2::12` A meta-analysis of published benchmarks shows that emergent abilities only appear for specific metrics and disappear when the metric is changed, indicating the phenomenon is metric-dependent rather than intrinsic to model families | `2206.07682v2::12` Emergent abilities are a recently discovered consequence of scaling up language models | **disputes** | A is flat and opposes B's framing. But "a consequence of scaling" and "appears only under some metrics" can both hold, so the opposition is a substantial qualification, not a contradiction. This was the spike's deciding row. | ok |
| 6 | `2307.13702v1::4` As models become larger and more capable, they tend to produce less faithful reasoning on most tasks studied | `2402.14897v3::18` Higher accuracy of one large language model compared to another does not automatically mean its chain-of-thought explanations are less faithful. | **disputes** | B questions the inference behind A's finding (that capability means less faithfulness) without stating the opposite. This is the faithfulness disagreement the strict rule could not record. | ok |
| 7 | `2310.03025v2::0` A retrieval-augmented LLM with a 4K context window achieves comparable performance to a fine-tuned model with a 16K context window … while requiring much less computation. | `2407.16833v2::0` Retrieval Augmented Generation (RAG) is a powerful tool for LLMs to efficiently process overly lengthy contexts. | **supports** | Same question on efficiency, same answer. The same two papers contradict each other in example 1. | ok |
| 8 | `2407.16833v2::10` When sufficiently resourced, long-context LLMs consistently outperform RAG … | `2310.03025v2::12` The best model, Llama2-70B-32k-ret, outperforms GPT-3.5-turbo-16k and Davinci003 in average score … | **neither** | B ranks specific models, which is a different question from RAG vs long context. | ok |
| 9 | `2402.14897v3::18` (as in 6) | `2307.13702v1::6` We find great variation in how much LLMs use chain-of-thought reasoning on different tasks … | **neither** | Different question: whether faithfulness tracks accuracy, vs how much models rely on CoT per task. | ok |
## Relabel protocol (D8): fresh pairs and bar set by the owner on 2026-12-08, before any labelling

1. After the extract-v2 re-extraction, sample **12 fresh pairs** the owner has never seen. They
   come from the candidate lists between the three contested paper pairs (2206.07682 ↔ 2304.15004,
   2310.03025 ↔ 2407.16833, 2307.13702 ↔ 2402.14897), excluding the 13 spot-check pairs, with seed 0. No LLM
   is used to pick them.
2. The owner labels them blind, using this guide. No label of any kind is shown.
3. `adjudicate-v2` labels the same pairs in a dry run: a few live calls on MODEL_SMALL.
4. **Bar (owner, 2026-12-08):** owner and `adjudicate-v2` agree on **at least 10 of 12** pairs, over three
   classes: *disagree* (contradicts or disputes), supports, neither. Agreement over all four
   labels is reported, but it is not a gate.
5. The 13 spot-check rows are relabelled under the guide and reported next to the result,
   marked as not blind.

Below the bar, the definitions get another revision before any linking. The result goes in
`docs/spike-contradictions.md`.

## Relabel result (2026-12-10): 9 of 12, BELOW the bar of 10

Owner labels `docs/reviews/relabel_blind.md`; model labels `var/relabel_model.json` (12 calls,
all served by gpt-oss-20b, 0 failed), scored with `scripts.relabel_pairs score`.
- Agreement: **9/12** on three classes and **9/12** on four labels.
- The model labelled no pair contradicts or disputes. The owner labelled 3 pairs disputes; the
  rest were 2 supports and 7 neither, and the model agreed on all 9 of those.
- All 3 differing rows (2, 3, 11) are emergence pairs. A Schaeffer et al. claim that emergent
  abilities "might likely be a mirage", or "arise from the researcher's choice of metric", sits
  against a Wei et al. claim that defines, names or builds on emergent abilities without
  asserting them as a finding. The owner read them as disputes. The model read them as
  different questions (a definition vs an origin claim), so neither.
- **The gap is in the definitions, not in one side's care.** They do not say whether a claim
  that a phenomenon is an artifact disputes a claim that only presupposes the phenomenon
  (defines it, names it, or plans research on it).
- Per the protocol above, the definitions get another revision before any linking.
- The 12 pairs contained no clear contradicts, so this test says little about that label.

**Decision (owner, 2026-12-10): rule (b).** Only a claim that asserts a finding can be disputed or
contradicted; a definition, a name or a presupposition is neither with an "it's an artifact"
claim. The rule is in the definitions above, and the prompt is now `adjudicate-v3`.
- Round 1 is **not** re-scored under the new rule: that would fit the rule to the data it came
  from.

## Relabel round 2 (protocol fixed 2026-12-10, before sampling)

- **Pairs:** 12 new pairs (drawn: 5 emergence, 6 faithfulness, 1 rag_vs_lc; rag_vs_lc had only 1 unused pair left), sampled with `scripts.relabel_pairs --round 2 sample`, seed 0.
  - It uses the same contested papers and equal shares.
  - It excludes the spot-check rows and every round-1 pair, using the same containment match.
  - If a topic has too few pairs left, its share goes to the others; the run prints the counts.
- **Labelling:** the owner labels them blind with this guide (now with rule (b)).
  `adjudicate-v3` labels the same pairs and keeps its labels in `var/` until the owner is done.
- **Bar:** unchanged, **at least 10 of 12** on three classes.

## Relabel round 2 result (2026-12-10): 6 of 12, BELOW the bar of 10

Owner labels `docs/reviews/relabel_blind_r2.md`; model labels `var/relabel_model_r2.json`
(adjudicate-v3, 12 calls, all served by gpt-oss-20b, 0 failed).
- Agreement: **6/12** on three classes and **6/12** on four labels.
- **The errors run the other way from round 1.** The owner labelled 11 pairs neither and 1
  disputes. The model gave 4 of the owner's neither pairs supports (rows 2, 4, 8, 9) and 2
  contradicts (rows 7, 11). In round 1 the model labelled no pair as a disagreement.
- Some model verdicts are plainly wrong under the guide. Row 9, for example, reads "LLMs
  understand long contexts" as supporting "4K + retrieval ≈ 16K LC". Other verdicts are
  readings the definitions allow, such as rows 2 and 4 (normalization makes smaller models look
  more faithful) and row 7 (inverse scaling vs normalization).
- Over two rounds the owner and the model agree on 15 of 24. Moving the rule did not raise
  agreement: it moved the disagreements.
- Claude does not re-label or re-read the owner's rows. The owner's labels stand as given.
- Unused blind pairs left after rounds 1 and 2: emergence 16, faithfulness 7, rag_vs_lc 0. A third round would be the last one possible on this corpus.

## Relabel round 3: FINAL (protocol fixed 2026-12-10, owner decision, before any change or sample)

- **The one change:** the prompt (`adjudicate-v4`) gets this guide's 9 worked examples, with
  their labels and reasons, as examples in the human message.
  - The definitions are unchanged.
  - A unit test keeps the prompt's examples identical to the table above.
- **Pairs:** 12 new pairs (drawn: 6 emergence, 6 faithfulness), sampled with `scripts.relabel_pairs --round 3 sample`, seed 0.
  - It excludes the spot-check rows, the worked examples, and every round-1 and round-2 pair.
  - Only emergence and faithfulness have pairs left.
- **Bar:** unchanged, **at least 10 of 12** on three classes.
- **This round is final.** Its result is reported whatever it is, and no further rule or prompt
  change is tested on this corpus. If it fails, the owner chooses between (A) linking with
  disagreement edges marked model-judged, with the measured agreement in the README, recorded
  as an override, and (C) dropping DISPUTES.

## Relabel round 3 result (FINAL, 2026-12-10): 4 of 12, BELOW the bar of 10

Owner labels `docs/reviews/relabel_blind_r3.md`; model labels `var/relabel_model_r3.json`
(adjudicate-v4 with the worked examples, 12 calls, all served by gpt-oss-20b, 0 failed).
- Agreement: **4/12** on three classes. Row 6 was left unlabelled; with any label there, the
  most it could reach is 5/12.
- The owner labelled 10 pairs neither and 1 disputes (row 8). The model labelled 4 pairs
  disputes or contradicts, 2 supports and 5 neither, plus contradicts on the unlabelled row 6.
- **Rows 3 and 8 are nearly the same pair** (Lanham's inverse scaling against two near-identical
  Bentham normalization claims). The owner labelled them neither and disputes; the model
  labelled them contradicts and neither. Neither rater was consistent on them.

**Over all three rounds** (35 labelled pairs):
- Three-class agreement is **19/35**: 9, then 6, then 4.
- When the model said contradicts or disputes, the owner agreed **1 time in 7**.
- When the owner said disputes, the model agreed **1 time in 5**.
- The owner labelled 30 of 35 pairs neither or supports.

Per the pre-registered protocol, this was the final round. The result stands as reported, and no
further rule or prompt change is tested on this corpus. The owner now chooses (A) or (C).

## Decision after the final round (owner, 2026-12-10)

- The owner chose not to write claim-to-claim edges in v0.5 (ADR-0017).
- `make link` writes concepts only unless `LINK_CLAIM_RELATIONS=true`.
- This guide, its definitions and its worked examples stay as they are, for any later
  re-test. A re-test needs a new pre-registered protocol, on a new model or with a second human
  labeller, never a re-score of rounds 1–3.
