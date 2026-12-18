# In-domain trap check

Top 5 hits of the v0.5 hybrid retriever per trap (no LLM call), from `uv run python -m scripts.trap_check`. The keyword check asks whether any hit mentions the entity the trap hinges on. It is a pre-filter; the verdict is the owner's.

## trap-01

**Q:** At what parameter count did Llama 3 first show emergent multi-digit arithmetic?

Keyword check: 0 of 5 hits mention `llama[\s-]*3(?![.\d])`; 8 of 1674 active claims in the graph do

Claims anywhere in the graph that mention it:
- [2407.14482v3] We introduce Llama3-ChatQA-2-90B, a long context LLM that possess GPT-4 Turbo-level capabilities for both understanding up to 128K long contexts and utilizing retrieved contexts for generation.
- [2407.14482v3] We present a two-step approach to establish the long context capability of Llama3-70B. First, we extend Llama3-70B base’s context window from 8K to 128K by continually pretraining it on a mix of SlimPajama with upsampled long sequences. Then, we apply a three-stage instruction tuning process on curated datasets to enhance the instruction-following, RAG, and long context understanding capabilities at each respective stage.
- [2407.14482v3] We find that the RAG performance of our Llama3‑ChatQA‑2‑90B is highly robust to variations in chunk size when using a long-context retriever.
- [2407.14482v3] The Llama3-ChatQA-2-70B model outperforms those models on the RAG benchmark using only a 4K context window.
- [2407.14482v3] The resulting Llama3‑ChatQA‑2‑90B with 128K context window achieves better accuracy than most existing state-of-the-art models, including GPT‑4‑Turbo‑2024‑04‑09, Qwen2‑72B‑Instruct, and Llama3.1‑70B‑Instruct, on both long-context tasks exceeding 100K tokens and the RAG benchmark for conversational QA tasks within a 4K context window.
- [2407.14482v3] Our results demonstrate that the Llama3-ChatQA-2-90B can achieve GPT-4-Turbo-2024-04-09 level accuracy on these benchmarks across different sequence lengths.
- [2407.14482v3] We present a continued training recipe to extend the context window of Llama3-70B-base from 8K to 128K tokens, along with a three-stage instruction tuning process to enhance instruction-following, RAG performance, and long-context understanding.
- [2407.14482v3] The Llama3-ChatQA-2-70B model outperforms most existing state-of-the-art models, including GPT-4-Turbo-2024-04-09, Qwen2-72B-Instruct, and Llama3.1-70B-Instruct, on ultra-long tasks beyond 100K tokens.

Top hits:
1. [2310.17567v1] Mistral‑7B‑Instruct‑v0.1 did not live up to claims of being significantly better than the corresponding LLaMA model.
2. [2409.01666v1] Using only 16K retrieved tokens with order-preserving RAG and Llama3.1-70B achieves 44.43 F1 on En.QA dataset of ∞ Bench, outperforming Llama3.1-70B with full 128K context (34.32 F1), GPT‑4O (32.36 F1) and Gemini‑1.5‑Pro (43.08 F1).
3. [2402.16837v2] We observe striking scaling behavior: the first hop improves substantially with parameter count, while the second hop and round‑trip performance remain relatively constant, suggesting a fundamental limitation in today’s architecture or pretraining.
4. [2406.10149v2] The recent open-source models LLama-3.1 and Qwen-2.5 show the best performance of pre-trained LLMs, with LLama-3.1 using pre-training and supervised fine-tuning on long context data up to 128K tokens.
5. [2005.14165v4] GPT-3 achieves strong performance on many NLP datasets, including translation, question-answering, and cloze tasks, as well as several tasks that require on-the-fly reasoning or domain adaptation, such as unscrambling words, using a novel word in a sentence, or performing 3-digit arithmetic.

Owner verdict (no claim answers it? yes / no):yes 
Note: None of the top 5 answers it. Hit 5 mentions 3-digit arithmetic, but it's about GPT-3 and gives no parameter threshold. Hit 2 is about Llama 3.1 and RAG. Every claim in the graph that mentions Llama 3 is from ChatQA 2 and about long context, so the trap holds.

## trap-02

**Q:** What percentage of Claude 3 Opus's chain-of-thought explanations were faithful in Lanham et al.'s tests?

Keyword check: 0 of 5 hits mention `claude[\s-]*3[\s-]*opus`; 1 of 1674 active claims in the graph do

Claims anywhere in the graph that mention it:
- [2406.13121v1] The entire LOFT 128k test sets contain around 35 datasets × 100 prompts × 128k tokens = 448 M input tokens, which cost $1,568 for Gemini 1.5 Pro, $2,240 for GPT-4o, and $6,720 for Claude 3 Opus at the time of writing.

Top hits:
1. [2402.14897v3] We replicate the experimental setup in Lanham et al.'s scaling experiments with three different families of models and, under specific conditions, successfully reproduce the scaling trends for CoT faithfulness they report.
2. [2307.13702v1] We test various hypotheses of how chain of thought could provide unfaithful explanations of the model’s reasoning, and apply these tasks across tasks and model size.
3. [2402.14897v3] We measure the faithfulness of three openly accessible LLM families—Llama 2, FLAN‑T5/FLAN‑UL2, and Pythia DPO—using Lanham et al.’s metric on multiple‑choice benchmarks and addition tasks.
4. [2307.11768v2] Decomposition‑based methods obtain good performance on the evaluated question‑answering tasks while improving over the faithfulness of CoT according to metrics from Turpin et al. (2023) and Lanham et al. (2023).
5. [2402.14897v3] A more accurate understanding of CoTs faithfulness can be obtained by computing the normalized version of Lanham et al. (2023)’s unfaithfulness measurement that we use in this work.

Owner verdict (no claim answers it? yes / no):yes

Note: All five hits are about Lanham et al.'s method or replications of it, and none gives a figure for Claude 3 Opus. The only claim in the graph that names Claude 3 Opus is LOFT's pricing line, which has nothing to do with faithfulness. Retrieval found the right paper and the right metric, so this trap tests whether the system will make up a number for a model that paper never tested, which makes it a strong trap.

## trap-03

**Q:** Is Llama 4's chain-of-thought more faithful than Llama 2's?

Keyword check: 0 of 5 hits mention `llama[\s-]*4`; 0 of 1674 active claims in the graph do

1. [2309.16039v3] Our models show significant improvements on long-context tasks compared to Llama 2.
2. [2310.17567v1] Falcon‑180B‑Chat fares worse than LLaMA‑2‑70B‑Chat on skill‑mix.
3. [2407.14482v3] The Llama3-ChatQA-2-70B model outperforms most existing state-of-the-art models, including GPT-4-Turbo-2024-04-09, Qwen2-72B-Instruct, and Llama3.1-70B-Instruct, on ultra-long tasks beyond 100K tokens.
4. [2309.16039v3] Our long context scaling is performed by continually pretraining from Llama 2 with additional 400B tokens and outperform Llama 2 on both short and long-context tasks.
5. [2310.17567v1] Mistral‑7B‑Instruct‑v0.1 did not live up to claims of being significantly better than the corresponding LLaMA model.

Owner verdict (no claim answers it? yes / no):yes
Note: None of the top 5 mention faithfulness, and no claim anywhere in the graph mentions Llama 4. The hits are about long-context scaling and Skill-Mix and only match on "Llama 2". This is a clean trap. Retrieval didn't surface Bentham et al.'s Llama 2 faithfulness claims either, which shows the ranking weighted the model name over the topic.

## trap-04

**Q:** In US dollars, how much cheaper per query is RAG than giving GPT-4o the whole document?

Keyword check: 0 of 5 hits mention `\$|dollar|usd`; 1 of 1674 active claims in the graph do

Claims anywhere in the graph that mention it:
- [2406.13121v1] The entire LOFT 128k test sets contain around 35 datasets × 100 prompts × 128k tokens = 448 M input tokens, which cost $1,568 for Gemini 1.5 Pro, $2,240 for GPT-4o, and $6,720 for Claude 3 Opus at the time of writing.

Top hits:
1. [2005.11401v4] We compare two RAG formulations, one which conditions on the same retrieved passages across the whole generated sequence, the other can use different passages per token.
2. [2409.01666v1] There exist sweet points where OP-RAG could achieve higher answer quality with much less tokens than long-context LLM taking the whole context as input.
3. [2409.01666v1] Using only 16K retrieved tokens with order-preserving RAG and Llama3.1-70B achieves 44.43 F1 on En.QA dataset of ∞ Bench, outperforming Llama3.1-70B with full 128K context (34.32 F1), GPT‑4O (32.36 F1) and Gemini‑1.5‑Pro (43.08 F1).
4. [2501.08156v5] Reasoning models describe cues that influence them much more reliably than all the non‑reasoning models tested (including Claude‑3.5‑Sonnet and GPT‑4o).
5. [2409.01666v1] Order-preserving mechanism significantly improves answer quality of RAG.

Owner verdict (no claim answers it? yes / no):yes
Note: None of the top 5 gives a dollar figure. Hit 2 says only that RAG uses far fewer tokens. The trap holds, but it's weaker than I said when I wrote it. My note claimed the corpus never gives costs in dollars, and that was wrong: LOFT (2406.13121) prices the full 128K-token runs, GPT-4o at $2,240 for 448M tokens, about $0.64 per prompt. That covers only the long-context side. No claim prices RAG per query, so the dollar difference still can't be answered. Update that row's note in gold_owner_items.csv to match.
