# P3a hand review: 10 sampled extract-v2 claims (owner)

Sampled from the N=30 graph after the extract-v2 re-extraction on 2026-12-08: 518 active claims,
all `extract-v2`, gpt-oss-120b. Command: `uv run python scripts/sample_claims.py --n 10 --seed 1`.
The seed differs from the P2 review (seed 0), so this is a new sample.

**Bar (pre-registered in `docs/costs.md` before the run):** pass = **at most 1 of 10** with a
cited-work error or a dropped-hedge error. Otherwise, `extract-v3` comes before scaling to 100.

Write one verdict per row:
- **ok**: atomic, self-contained, faithful to the paper.
- **attribution**: the claim restates other work as this paper's own. A paper's own position
  *about* other work is fine.
- **hedge dropped**: the paper hedges ("may", "suggests", "likely"), but the claim states it flatly.
- **condition dropped**: a condition or scope the paper states is missing. This is new in v2.
  It doesn't count toward the bar, but it is reported.
- or a short reason it is not a good claim (not atomic, needs context, not in the paper, trivial).

These verdicts are the owner's. Claude has not filled this sheet.

Sample of 10 active claims (seed 1, of 518 total)

| # | paper | section | kind | claim | verdict (owner) |
|---|---|---|---|---|---|
| 1 | 2410.05983v1 | introduction | finding | Using stronger retrievers is not a mitigation mechanism and can even make performance degradation more severe. |OK |
| 2 | 2307.03172v3 | introduction | finding | Using 50 documents instead of 20 retrieved documents only marginally improves performance (∼ 1.5% for GPT-3.5-Turbo and ∼ 1% for claude-1.3). |Condition dropped |
| 3 | 2304.15004v2 | introduction | finding | We make, test and confirm three predictions based on our alternative hypotheses using the InstructGPT / GPT‑3 model family. |Attribution |
| 4 | 2406.15319v3 | introduction | finding | LongRAG achieves an EM of 62.7% on NQ and 64.3% on HotpotQA when using off‑the‑shelf retrievers and long‑context LMs. |Condition dropped |
| 5 | 2005.11401v4 | abstract | method | We explore a general-purpose fine-tuning recipe for retrieval-augmented generation (RAG) that combines pre-trained parametric and non-parametric memory for language generation. |OK |
| 6 | 2205.11916v4 | abstract | method | Adding the phrase "Let's think step by step" before each answer enables large language models to act as decent zero-shot reasoners. |Condition dropped |
| 7 | 2309.01809v2 | abstract | finding | Our findings suggest that purported emergent abilities are not truly emergent, but result from a combination of in-context learning, model memory, and linguistic knowledge. |Attribution |
| 8 | 2307.13702v1 | introduction | finding | We find no accuracy gain from CoT when we replace the CoT with uninformative filler text (all periods), suggesting that the extra test-time compute alone is not responsible for performance-improving computation. |Condition dropped |
| 9 | 2005.11401v4 | discussion | method | We illustrated how the retrieval index can be hot-swapped to update the model without requiring any retraining. |OK |
| 10 | 2206.04615v3 | discussion | finding | Innovations in training, prompting, and inference strategy have shown improved performance relative to scale. |Attribution |

## Tally (2026-12-10, from the owner's verdicts above)

- **ok:** 3 (rows 1, 5, 9).
- **attribution:** 3 (rows 3, 7, 10). This counts toward the bar.
- **condition dropped:** 4 (rows 2, 4, 6, 8). Reported; it does not count toward the bar.
- **hedge dropped:** 0.

**As filled, 3 of 10 count toward the bar (≤ 1), so G4 fails**, and the pre-registered
consequence is `extract-v3` before scaling.

**Open question from Claude, not a verdict.** Rows 3 and 7 are written in the paper's own
voice: "We make, test and confirm three predictions …" and "Our findings suggest …". The sheet's
definition counts a paper's own position as fine. If the owner meant something else for these
two, such as "needs context" for row 3 (the P2 review gave the same claim that verdict), the
count is 1 of 10 and G4 passes. The owner decides; the tally is updated only on the owner's word.

