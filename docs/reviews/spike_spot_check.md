# Spike label spot-check (owner)

Claude labelled the spike's candidate pairs (`docs/spike-labels-claude-round3.csv`). The GO verdict
rests on those model labels. This sheet asks you to label a subset **yourself**, then compare.

**How:** for each row, read both claims and write one label in the last column:
- **CONTRADICTS**: both claims cannot be true as stated.
- **SUPPORTS**: same finding, or one directly implies the other.
- **NEITHER**: anything else (different topic or conditions, compatible, a hedged doubt such as
  "may" or "suggests", or one claim just restating or citing the other).

Claude's labels are deliberately **not shown**, and the rows are shuffled. Label first, then compare
by the two IDs against the CSV. The sample, per the spot-check card:
- the 10 distinct pairs Claude labelled CONTRADICTS (3 of its 13 rows were the same pair in the
  other direction);
- the deciding row is one of them (recall was exactly 8/8, so this row alone decides it);
- 3 random faithfulness pairs (Lanham vs Bentham), seed 0.

That is **13 rows**, not the card's 14, because the deciding row is one of the 10. The card's bar,
12 of 14, allows 2 disagreements; the same tolerance here is **at least 11 of 13**. Agreement means
your label equals Claude's.

| # | claim A | claim B | cosine | note | your label |
|---|---|---|---|---|---|
| 1 | `2310.03025v2::11` A 4K‑context LLM with simple retrieval‑augmentation can achieve performance comparable to a 16K long‑context LLM while being more inference‑efficient | `2407.16833v2::10` When sufficiently resourced, long‑context LLMs consistently outperform RAG in almost all experimental settings | 0.828 |  |SUPPORTS |
| 2 | `2307.13702v1::4` As models become larger and more capable, they tend to produce less faithful reasoning on most tasks studied | `2402.14897v3::18` Higher accuracy of one large language model compared to another does not automatically mean its chain‑of‑thought explanations are less faithful. | 0.778 |  |NEITHER |
| 3 | `2206.07682v2::2` Emergent abilities cannot be predicted simply by extrapolating the performance of smaller models. | `2304.15004v2::10` The authors hypothesize that emergent abilities are a mirage caused primarily by the researcher’s choice of nonlinear or discontinuous metrics and secondarily by having too few test examples to accurately estimate smaller models’ performance | 0.850 |  |NEITHER |
| 4 | `2402.14897v3::18` Higher accuracy of one large language model compared to another does not automatically mean its chain‑of‑thought explanations are less faithful. | `2307.13702v1::6` We find great variation in how much large language models use chain-of-thought reasoning on different tasks, not using it at all for some tasks while relying on it heavily for others. | 0.764 |  |NEITHER |
| 5 | `2310.03025v2::0` A retrieval-augmented large language model with a 4K context window achieves comparable performance to a fine-tuned model with a 16K context window using positional interpolation on long-context tasks, while requiring much less computation. | `2407.16833v2::14` Long-context LLMs (LC) demonstrate superior performance in long-context understanding compared to Retrieval Augmented Generation (RAG). | 0.851 |  |CONTRADICTS |
| 6 | `2206.07682v2::14` Emergent abilities are unpredictable in several ways and can include emergent risks | `2304.15004v2::10` The authors hypothesize that emergent abilities are a mirage caused primarily by the researcher’s choice of nonlinear or discontinuous metrics and secondarily by having too few test examples to accurately estimate smaller models’ performance | 0.800 |  |NEITHER |
| 7 | `2310.03025v2::11` A 4K‑context LLM with simple retrieval‑augmentation can achieve performance comparable to a 16K long‑context LLM while being more inference‑efficient | `2407.16833v2::14` Long-context LLMs (LC) demonstrate superior performance in long-context understanding compared to Retrieval Augmented Generation (RAG). | 0.899 |  |CONTRADICTS |
| 8 | `2310.03025v2::11` A 4K‑context LLM with simple retrieval‑augmentation can achieve performance comparable to a 16K long‑context LLM while being more inference‑efficient | `2407.16833v2::8` Long-context LLMs (LC) surpass RAG in long-context understanding, while RAG is significantly more cost‑efficient | 0.851 |  |CONTRADICTS |
| 9 | `2402.14897v3::18` Higher accuracy of one large language model compared to another does not automatically mean its chain‑of‑thought explanations are less faithful. | `2307.13702v1::9` We find that smaller models often generate more faithful reasoning than larger, more capable models, and that models produce less faithful reasoning on easier versions of addition tasks. | 0.784 |  |NEITHER |
| 10 | `2304.15004v2::12` A meta‑analysis of published benchmarks shows that emergent abilities only appear for specific metrics and disappear when the metric is changed, indicating the phenomenon is metric‑dependent rather than intrinsic to model families | `2206.07682v2::12` Emergent abilities are a recently discovered consequence of scaling up language models | 0.861 | deciding row |NEITHER |
| 11 | `2206.07682v2::2` Emergent abilities cannot be predicted simply by extrapolating the performance of smaller models. | `2304.15004v2::6` Evidence from all three analyses suggests that alleged emergent abilities disappear when using different metrics or better statistical methods, indicating they may not be a fundamental property of scaling AI models | 0.807 |  |NEITHER |
| 12 | `2407.16833v2::10` When sufficiently resourced, long‑context LLMs consistently outperform RAG in almost all experimental settings | `2310.03025v2::12` The best model, Llama2‑70B‑32k‑ret, outperforms GPT‑3.5‑turbo‑16k and Davinci003 in average score across a suite of downstream tasks with informative queries after both context‑window extension and retrieval‑augmentation | 0.783 |  |NEITHER |
| 13 | `2206.07682v2::14` Emergent abilities are unpredictable in several ways and can include emergent risks | `2304.15004v2::12` A meta‑analysis of published benchmarks shows that emergent abilities only appear for specific metrics and disappear when the metric is changed, indicating the phenomenon is metric‑dependent rather than intrinsic to model families | 0.802 |  |NEITHER |

**Owner agreement:** 6 / 13 on the third pass (the labels above), computed 2026-12-08 against `docs/spike-labels-claude-round3.csv`; below the bar of 11. Earlier passes: 4 / 13 (rushed) and 3 / 13. The second and third passes were made after the owner had seen earlier results and Claude's comments on specific rows, so they are not blind.
Below 11/13 → a ❓ QUESTION before any live adjudication.
