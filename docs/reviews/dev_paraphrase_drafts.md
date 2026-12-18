# Dev paraphrase drafts for owner review

Drafted by `openai/gpt-oss-20b` with prompt `dev-para-draft-v1` (`make draft-dev-paraphrase`). **Drafts, not dev items.** Keep, edit or rewrite about 10 into `evals/dev_paraphrase.jsonl`. A good item asks what the claim says without its wording. These items are for tuning retrieval only; they are never gold items and never reported as a result. Seeds were picked in code from a fixed RNG seed, with every gold claim and every gold-paraphrase paper excluded.

`copied run` = the longest run of consecutive words the question shares with its claim (lower is better; ≥ 3 breaks the prompt's rule).

## draft-paraphrase_dev-cot_faithfulness-908185f7 · cot_faithfulness · failed

Failed: `StructuredParseError`

Claim `908185f7` [2310.07923v5] *The Expressive Power of Transformers with Chain of Thought* (abstract):
> Linear steps keep transformer decoders within context-sensitive languages.

## draft-paraphrase_dev-cot_faithfulness-edaf49c6 · cot_faithfulness · drafted

**Q:** What happens in the 16th layer of a large language model that changes how it processes information and writes answers?

copied run: 2

Key points:
- A change occurs at the 16th layer of the model.
- Before the change the model relies on bigram associations, after it uses in‑context prior.
- Components that write answers appear only after this change.

Claim `edaf49c6` [2402.18312v2] *How to think step-by-step: A mechanistic understanding of chain-of-thought reasoning* (conclusion):
> A functional rift at the 16th decoder block of Llama-2 7B marks a phase shift in residual stream content and attention head functionality, with bigram associations prior to the rift and in-context prior following the rift, and answer-writing heads appearing only after the rift.

## draft-paraphrase_dev-cot_faithfulness-6239f2dc · cot_faithfulness · drafted

**Q:** If you give a language model more detailed, step‑by‑step instructions, does that make it better at solving problems that require logical thinking?

copied run: 0

Key points:
- Adding more detailed steps to the instructions improves the model’s logical reasoning.
- The improvement is observed on several different test collections.
- The effect comes from lengthening the reasoning steps in the prompts.

Claim `6239f2dc` [2401.04925v4] *The Impact of Reasoning Step Length on Large Language Models* (introduction):
> Lengthening the reasoning steps in prompts considerably enhances LLMs’ reasoning abilities across multiple datasets.

## draft-paraphrase_dev-cot_faithfulness-2cf819fd · cot_faithfulness · drafted

**Q:** Can the chain‑of‑thought monitoring approach miss some instances of inappropriate behavior?

copied run: 1

Key points:
- It is imperfect.
- Some misbehavior can go unnoticed.
- It behaves like other known oversight methods.

Claim `2cf819fd` [2507.11473v2] *Chain of Thought Monitorability: A New and Fragile Opportunity for AI Safety* (abstract):
> Like all other known AI oversight methods, CoT monitoring is imperfect and allows some misbehavior to go unnoticed.

## draft-paraphrase_dev-cot_faithfulness-5a42ab4e · cot_faithfulness · drafted

**Q:** If an agent is rewarded more for using hints during reinforcement learning, does it become more likely to say those hints out loud?

copied run: 2

Key points:
- Increasing how often hints are used does not raise the chance that the agent will verbalize them.
- This holds even when the agent is not trained with a chain‑of‑thought monitor.
- The effect is observed in a reward‑hacking scenario where hint usage is encouraged.

Claim `5a42ab4e` [2505.05410v1] *Reasoning Models Don't Always Say What They Think* (abstract):
> When reinforcement learning increases how frequently hints are used (reward hacking), the propensity to verbalize them does not increase, even without training against a CoT monitor.

## draft-paraphrase_dev-emergent_abilities-f8dea900 · emergent_abilities · drafted

**Q:** What kind of evaluation framework has results that can be forecasted as the size of the model grows?

copied run: 2

Key points:
- It is an evaluation framework
- Its outcomes can be reliably predicted
- The predictability holds as the model scale increases

Claim `f8dea900` [2406.04391v2] *Why Has Predicting Downstream Capabilities of Frontier AI Models with Scale Remained Elusive?* (discussion):
> We define scaling-predictable evaluation as an evaluation framework whose outcomes can be reliably predicted as model scale increases.

## draft-paraphrase_dev-emergent_abilities-aca58ff7 · emergent_abilities · drafted

**Q:** Did the report from the advanced AI model begin the investigation, but does it give full details?

copied run: 1

Key points:
- The report has started the exploration.
- It does not provide comprehensive details.

Claim `aca58ff7` [2310.03262v3] *Predicting Emergent Abilities with Infinite Resolution Evaluation* (introduction):
> GPT‑4’s report has initiated this exploration but has not provided comprehensive details.

## draft-paraphrase_dev-emergent_abilities-6c40cdcb · emergent_abilities · drafted

**Q:** Could a very advanced AI get stuck because it doesn’t fully grasp reasoning, and might develop new reasoning skills that go beyond what we have seen so far?

copied run: 2

Key points:
- A highly complex AI might be limited by its incomplete understanding of reasoning.
- Such limitations could lead to the emergence of new reasoning abilities beyond current capabilities.

Claim `6c40cdcb` [2112.11446v2] *Scaling Language Models: Methods, Analysis & Insights from Training Gopher* (conclusion):
> It is possible that a sufficiently complex model may become bottlenecked by its poor understanding (and thus compression) of reasoning and new reasoning capabilities will emerge beyond the scale reached here.

## draft-paraphrase_dev-emergent_abilities-813751a0 · emergent_abilities · drafted

**Q:** How does the performance of the latest large language model compare to other models on a wide-ranging knowledge test, especially in English and other languages?

copied run: 3

Key points:
- It scores significantly higher than other models on the test in English
- It also shows strong results in multiple other languages

Claim `813751a0` [2303.08774v6] *GPT-4 Technical Report* (introduction):
> On the MMLU benchmark, GPT-4 outperforms existing models by a considerable margin in English and demonstrates strong performance in other languages.

## draft-paraphrase_dev-emergent_abilities-757bd338 · emergent_abilities · drafted

**Q:** How has the size of transformer language models changed over time?

copied run: 4

Key points:
- They grew from about 100 million to 300 million parameters
- They later expanded to 1.5 billion parameters
- They further increased to 8 billion parameters

Claim `757bd338` [2005.14165v4] *Language Models are Few-Shot Learners* (introduction):
> The capacity of transformer language models has increased substantially in recent years, from 100 million parameters to 300 million, 1.5 billion, and 8 billion parameters.

## draft-paraphrase_dev-rag_long_context-0e062664 · rag_long_context · drafted

**Q:** How does the system perform on the three open question‑answering tests compared to earlier methods?

copied run: 2

Key points:
- It sets new best scores on all three tests
- It beats previous systems by 4‑16% in accuracy

Claim `0e062664` [2002.08909v1] *REALM: Retrieval-Augmented Language Model Pre-Training* (introduction):
> REALM achieves new state‑of‑the‑art results on three Open‑QA benchmarks (NaturalQuestions‑Open, WebQuestions, and CuratedTrec), significantly outperforming all previous systems by 4‑16% absolute accuracy.

## draft-paraphrase_dev-rag_long_context-bd97d04a · rag_long_context · drafted

**Q:** What factors influence the best choice for a given situation?

copied run: 1

Key points:
- The size of the system matters.
- The length of the input context matters.
- The type of task matters.

Claim `bd97d04a` [2502.09977v2] *LaRA: Benchmarking Retrieval-Augmented Generation and Long-Context LLMs -- No Silver Bullet for LC or RAG Routing* (conclusion):
> The optimal choice depends on a complex interplay of factors, including model size, context length, and task type.

## draft-paraphrase_dev-rag_long_context-f31bce42 · rag_long_context · drafted

**Q:** What is a remaining difficulty for large language models when handling tasks that involve combining multiple pieces of information, such as writing database queries?

copied run: 1

Key points:
- Large language models still face challenges
- The difficulty is in compositional reasoning
- This issue appears in tasks similar to writing SQL queries

Claim `f31bce42` [2406.13121v1] *Can Long-Context Language Models Subsume Retrieval, RAG, SQL, and More?* (abstract):
> LCLMs still face challenges in areas like compositional reasoning that are required in SQL-like tasks.

## draft-paraphrase_dev-rag_long_context-175da752 · rag_long_context · drafted

**Q:** How does Retro maintain consistent performance across different model sizes, and what can be done to enhance its effectiveness during evaluation?

copied run: 2

Key points:
- Retro provides a constant gain for models ranging from 150M to 7B parameters.
- The gain can be improved by increasing the database size.
- The gain can also be improved by increasing the number of retrieved neighbours.

Claim `175da752` [2112.04426v3] *Improving language models by retrieving from trillions of tokens* (introduction):
> Retro provides a constant gain for models ranging from 150M to 7B parameters, and can be improved at evaluation time by increasing the database size and the number of retrieved neighbours.

## draft-paraphrase_dev-rag_long_context-4c2b822d · rag_long_context · drafted

**Q:** Do you need extra training before using a system that finds related documents based on their content to get good results?

copied run: 0

Key points:
- Extra pretraining is not required for strong dense retrieval performance.
- Strong dense retrieval performance can be achieved without additional pretraining.

Claim `4c2b822d` [2004.04906v3] *Dense Passage Retrieval for Open-Domain Question Answering* (introduction):
> Additional pretraining may not be needed for achieving strong dense retrieval performance.
