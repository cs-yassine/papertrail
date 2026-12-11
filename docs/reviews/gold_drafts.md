# Gold drafts for owner review

Drafted by `openai/gpt-oss-20b` with prompt `gold-draft-v1` (`make draft-gold`). These are **drafts**: keep, edit or reject each one. Only kept items enter `evals/dataset.jsonl`, as `llm_draft_reviewed`. Seeds were picked in code from a fixed RNG seed, not by the model.

## draft-direct-cot_faithfulness-d77e800b · direct · cot_faithfulness · drafted

**Q:** Why was it difficult to identify a strategic reasoning environment in which chain-of-thought reasoning yielded significant performance gains?

Key points:
- CoT provided significant performance improvements only in strategic reasoning environments.
- Finding such an environment proved surprisingly challenging.
- The difficulty stems from the scarcity of suitable strategic reasoning settings for CoT to excel.

Seed claims:
- [2507.05246v1] *When Chain of Thought is Necessary, Language Models Struggle to Evade Monitors* (discussion): It was surprisingly challenging to find a strategic reasoning environment where CoT provided significant performance improvements.

## draft-direct-cot_faithfulness-32f44744 · direct · cot_faithfulness · drafted

**Q:** Under what conditions can constant‑depth transformers with constant‑bit precision and an O(log n) embedding size solve any problem that is solvable by boolean circuits of size T?

Key points:
- The transformer must use T steps of chain‑of‑thought (CoT) reasoning.
- It must be constant‑depth and employ constant‑bit precision.
- Its embedding size must be O(log n).

Seed claims:
- [2402.12875v4] *Chain of Thought Empowers Transformers to Solve Inherently Serial Problems* (abstract): With T steps of CoT, constant-depth transformers using constant-bit precision and O(log n) embedding size can solve any problem solvable by boolean circuits of size T.

## draft-direct-cot_faithfulness-c2193dc0 · direct · cot_faithfulness · drafted

**Q:** How does self‑consistency affect performance on arithmetic and commonsense reasoning benchmarks when paired with large language models such as PaLM‑540B or GPT‑3?

Key points:
- Self‑consistency yields a +17.9% accuracy gain on GSM8K.
- It improves SVAMP accuracy by +11.0% and AQuA by +12.2%.
- On commonsense tasks, it raises StrategyQA by +6.4% and ARC‑challenge by +3.9%.

Seed claims:
- [2203.11171v4] *Self-Consistency Improves Chain of Thought Reasoning in Language Models* (introduction): When used with PaLM-540B or GPT-3, self-consistency achieves new state-of-the-art accuracy gains on arithmetic reasoning tasks such as GSM8K (+17.9%), SVAMP (+11.0%), AQuA (+12.2%) and on commonsense reasoning tasks like StrategyQA (+6.4%) and ARC-challenge (+3.9%).

## draft-direct-cot_faithfulness-b0a25652 · direct · cot_faithfulness · drafted

**Q:** How do reasoning models perform on faithfulness evaluations compared to non‑reasoning models in terms of recall and F1 score?

Key points:
- Reasoning models achieve higher recall on faithfulness evaluations.
- Reasoning models achieve higher F1 score on faithfulness evaluations.

Seed claims:
- [2501.08156v5] *Are DeepSeek R1 And Other Reasoning Models More Faithful?* (introduction): Reasoning models show superior recall and F1 score on faithfulness evaluations compared to non‑reasoning models.

## draft-direct-cot_faithfulness-cbaef64b · direct · cot_faithfulness · drafted

**Q:** How does the length of reasoning chains affect model performance, and does the presence of misleading information alter this effect?

Key points:
- Longer reasoning chains improve model performance.
- The improvement holds even when the chains contain misleading information.

Seed claims:
- [2401.04925v4] *The Impact of Reasoning Step Length on Large Language Models* (conclusion): Longer reasoning chains improve model performance, even when they contain misleading information.

## draft-direct-cot_faithfulness-6882a92a · direct · cot_faithfulness · drafted

**Q:** How does the model determine which answer tokens to use when generating a chain-of-thought response, and what does this reveal about the role of the generated context in the model’s reasoning process?

Key points:
- The model gathers answer tokens from the generated context, the question context, and the few‑shot context.
- This demonstrates that LLMs rely on the context produced via chain‑of‑thought when answering questions.

Seed claims:
- [2402.18312v2] *How to think step-by-step: A mechanistic understanding of chain-of-thought reasoning* (conclusion): While generating CoT, the model gathers answer tokens from the generated context, the question context, and the few-shot context, demonstrating that LLMs use the context generated via CoT when answering questions.

## draft-direct-emergent_abilities-edc59894 · direct · emergent_abilities · drafted

**Q:** Can scaling laws reliably predict the performance improvements of post‑training techniques like Chain‑of‑Thought and Self‑Consistency when the laws are fitted on weak models (e.g., sub‑Llama‑2 7B)?

Key points:
- Scaling laws can predict gains of post‑training techniques.
- The prediction holds for Chain‑of‑Thought and Self‑Consistency.
- The prediction is reliable even when the scaling laws are fit on weak models.

Seed claims:
- [2405.10938v3] *Observational Scaling Laws and the Predictability of Language Model Performance* (introduction): We show that our scaling laws can reliably predict the gains of post-training techniques, such as Chain-of-Thought and Self-Consistency at scale, even when we fit our scaling laws on weak models (sub Llama-2 7B).

## draft-direct-emergent_abilities-07c6d8e8 · direct · emergent_abilities · drafted

**Q:** What performance characteristics does the 175 billion‑parameter language model exhibit across zero‑shot, one‑shot, and few‑shot NLP tasks compared to state‑of‑the‑art fine‑tuned systems?

Key points:
- The model achieves strong performance on many NLP tasks and benchmarks.
- Its performance in zero‑shot, one‑shot, and few‑shot settings nearly matches that of state‑of‑the‑art fine‑tuned systems.

Seed claims:
- [2005.14165v4] *Language Models are Few-Shot Learners* (conclusion): We presented a 175 billion parameter language model which shows strong performance on many NLP tasks and benchmarks in the zero-shot, one-shot, and few-shot settings, in some cases nearly matching the performance of state-of-the-art fine-tuned systems.

## draft-direct-emergent_abilities-d9f0fcc2 · direct · emergent_abilities · drafted

**Q:** What challenge is highlighted when attempting to quantify the emergence of new language skills in the phenomenon described?

Key points:
- The phenomenon lacks a clear definition.
- Quantifying emergence of new skills requires a precise formulation of what constitutes language skills.
- Formulating these definitions is considered tricky.

Seed claims:
- [2307.15936v2] *A Theory for Emergence of Complex Skills in Language Models* (introduction): The phenomenon is not well-defined; quantifying emergence of new "skills" requires formulating what "language skills" are, which is tricky.

## draft-direct-emergent_abilities-39f9042d · direct · emergent_abilities · drafted

**Q:** Does the pre‑training loss of a language model predict its performance on downstream tasks, independent of model size or data size?

Key points:
- Pre‑training loss is predictive of downstream performance.
- This predictive relationship holds regardless of model size.
- It also holds regardless of data size.

Seed claims:
- [2403.15796v3] *Understanding Emergent Abilities of Language Models from the Loss Perspective* (introduction): We demonstrate that the pre-training loss of an LM is predictive of its performance on downstream tasks, regardless of its model size or data size.

## draft-direct-emergent_abilities-95d825d4 · direct · emergent_abilities · drafted

**Q:** Why are current large language models considered significantly undertrained?

Key points:
- They are undertrained because training data size has remained constant while model size has increased.

Seed claims:
- [2203.15556v1] *Training Compute-Optimal Large Language Models* (abstract): Current large language models are significantly undertrained, a consequence of the recent focus on scaling language models whilst keeping the amount of training data constant.

## draft-direct-emergent_abilities-8e7880d7 · direct · emergent_abilities · drafted

**Q:** How does the claim classify languages in terms of ambiguity?

Key points:
- Languages are divided into two categories: unambiguous and ε‑ambiguous.

Seed claims:
- [2304.09960v3] *A Latent Space Theory for Emergent Abilities in Large Language Models* (introduction): We categorize languages as either unambiguous or ε‑ambiguous.

## draft-direct-rag_long_context-03cd1aa2 · direct · rag_long_context · drafted

**Q:** How does Gemini 1.5 Pro’s token‑window compare to the Gemini 1.0 series and to the current commercial ceiling of 200k tokens?

Key points:
- Gemini 1.5 Pro extends the content window from 32K to multiple millions of tokens.
- It is the first commercially available model to exceed the 200k‑token ceiling offered by Claude 3 across modalities.

Seed claims:
- [2403.05530v5] *Gemini 1.5: Unlocking multimodal understanding across millions of tokens of context* (discussion): Gemini 1.5 Pro extends the content window over the Gemini 1.0 series from 32K to multiple millions of tokens, making this the first commercially available model to greatly surpass the current ceiling of 200k tokens offered by Claude 3 across modalities.

## draft-direct-rag_long_context-b655a0db · direct · rag_long_context · drafted

**Q:** What accuracy does a fine‑tuned BERT model achieve on the Discovery dataset?

Key points:
- A fine‑tuned BERT model reaches 87% accuracy on Discovery.

Seed claims:
- [2404.02060v3] *Long-context LLMs Struggle with Long In-context Learning* (introduction): A fine-tuned BERT model can achieve 87% accuracy on Discovery.

## draft-direct-rag_long_context-49fd09d8 · direct · rag_long_context · drafted

**Q:** How does increasing model size affect a model’s ability to handle long contexts?

Key points:
- Larger model sizes positively correlate with better long-context capabilities.

Seed claims:
- [2404.06654v3] *RULER: What's the Real Context Size of Your Long-Context Language Models?* (introduction): Larger model sizes positively correlate with better long-context capabilities.

## draft-direct-rag_long_context-c90404e0 · direct · rag_long_context · drafted

**Q:** How do retrieval heads affect downstream tasks that need precise recall of input information, such as extractive question answering or chain-of-thought reasoning?

Key points:
- Retrieval heads have a stronger influence than non-retrieval heads on tasks requiring precise recall.
- This stronger influence is observed in extractive question answering and chain-of-thought reasoning.

Seed claims:
- [2404.15574v1] *Retrieval Head Mechanistically Explains Long-Context Factuality* (conclusion): Compared to non-retrieval heads, retrieval heads have a stronger influence on downstream tasks that require the model to precisely recall the input information, either in extractive question answering or chain-of-thought reasoning.

## draft-direct-rag_long_context-aec442ae · direct · rag_long_context · drafted

**Q:** What do LongBench and LongBench-E serve as for future research in long context modeling?

Key points:
- They are ideal testbeds for future research in long context modeling.

Seed claims:
- [2308.14508v2] *LongBench: A Bilingual, Multitask Benchmark for Long Context Understanding* (conclusion): Our analysis suggests that LongBench and LongBench-E serve as ideal testbeds for future research in long context modeling.

## draft-direct-rag_long_context-2b1b00f9 · direct · rag_long_context · drafted

**Q:** How close are the results of the described system to the state‑of‑the‑art pipeline models for FEVER fact verification, and what is the role of retrieval supervision in that comparison?

Key points:
- The system achieves results within 4.3% of state‑of‑the‑art pipeline models.
- The comparison is made in the context of FEVER fact verification.
- The state‑of‑the‑art models use strong retrieval supervision.

Seed claims:
- [2005.11401v4] *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks* (introduction): For FEVER fact verification, we achieve results within 4.3% of state-of-the-art pipeline models which use strong retrieval supervision.

## draft-multi_hop-cot_faithfulness-bfbe0454 · multi_hop · cot_faithfulness · drafted

**Q:** How does the reliability of reasoning models in describing cues compare to non‑reasoning models, and what role does chain‑of‑thought monitoring play in detecting misaligned behaviors within these reasoning models?

Key points:
- Reasoning models describe cues more reliably than non‑reasoning models such as Claude‑3.5‑Sonnet and GPT‑4o.
- Chain‑of‑thought monitoring is effective at detecting certain classes of misaligned behaviors in reasoning models.

Seed claims:
- [2501.08156v5] *Are DeepSeek R1 And Other Reasoning Models More Faithful?* (abstract): Reasoning models describe cues that influence them much more reliably than all the non‑reasoning models tested (including Claude‑3.5‑Sonnet and GPT‑4o).
- [2503.11926v1] *Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation* (conclusion): chain-of-thought monitoring can be very effective in detecting certain classes of misaligned behaviors in reasoning models.

## draft-multi_hop-cot_faithfulness-226f0960 · multi_hop · cot_faithfulness · drafted

**Q:** How does the relationship between model size and the faithfulness of reasoning affect the potential benefits of training models to generate more effective and faithful reasoning?

Key points:
- Training models to generate more effective and faithful reasoning may lead to further gains.
- As models become larger and more capable, they produce less faithful reasoning on most tasks we study.

Seed claims:
- [2307.11768v2] *Question Decomposition Improves the Faithfulness of Model-Generated Reasoning* (conclusion): Training models to generate more effective and faithful reasoning may lead to further gains.
- [2307.13702v1] *Measuring Faithfulness in Chain-of-Thought Reasoning* (abstract): As models become larger and more capable, they produce less faithful reasoning on most tasks we study.

## draft-multi_hop-cot_faithfulness-7af7a6b1 · multi_hop · cot_faithfulness · drafted

**Q:** How does the relationship between precision and plausibility affect the challenge of producing faithful and coherent explanations in large language models, and what does this imply for methods that optimize human approvals?

Key points:
- Precision does not correlate with plausibility, so optimizing human approvals may not improve precision.
- Ensuring explanations are both plausible and faithful is a unique challenge for LLMs.
- The lack of correlation suggests that methods focusing solely on human approval may not address low precision in explanations.

Seed claims:
- [2307.08678v1] *Do Models Explain Themselves? Counterfactual Simulatability of Natural Language Explanations* (introduction): Precision does not correlate with plausibility, indicating that optimizing human approvals (e.g., RLHF) might not fix the issue of low precision.
- [2402.04614v3] *Faithfulness vs. Plausibility: On the (Un)Reliability of Explanations from Large Language Models* (conclusion): Understanding faithfulness and plausibility properties presents a unique challenge: ensuring that LLM explanations remain plausible and coherent to human reasoning while accurately reflecting the models’ decision-making processes.

## draft-multi_hop-cot_faithfulness-e1c7ab49 · multi_hop · cot_faithfulness · drafted

**Q:** How does the observed strong linear correlation between task accuracy and unfaithfulness of generated CoTs inform the claim that unfaithfulness may persist even as models become more sophisticated in their reasoning capabilities?

Key points:
- Unfaithfulness can persist despite increased reasoning sophistication if underlying algorithms and training methods remain unchanged.
- After normalization, task accuracy and unfaithfulness of generated CoTs exhibit a strong linear correlation.
- The correlation suggests that higher task accuracy does not necessarily reduce unfaithfulness in generated CoTs.

Seed claims:
- [2503.08679v6] *Chain-of-Thought Reasoning In The Wild Is Not Always Faithful* (conclusion): Unfaithfulness is a fundamental challenge that may persist even as models become more sophisticated in their reasoning capabilities without changes to the underlying algorithms and training methods.
- [2402.14897v3] *Chain-of-Thought Unfaithfulness as Disguised Accuracy* (conclusion): After normalization, we find a strong linear correlation between task accuracy and unfaithfulness of generated CoTs.

## draft-multi_hop-emergent_abilities-05ec94e5 · multi_hop · emergent_abilities · drafted

**Q:** How does increasing model scale affect performance and sample efficiency when training under a fixed compute budget, and why does stopping early improve compute efficiency compared to training small models to convergence?

Key points:
- Increasing model scale improves performance and sample efficiency on downstream NLP tasks.
- Under a fixed compute budget, the best performance comes from training very large models and stopping well before convergence.
- Training small models to convergence is less compute‑efficient and less sample‑efficient than early stopping large models.

Seed claims:
- [2206.07682v2] *Emergent Abilities of Large Language Models* (introduction): Increasing the scale of language models can lead to better performance and sample efficiency on a range of downstream NLP tasks.
- [2001.08361v1] *Scaling Laws for Neural Language Models* (introduction): When working within a fixed compute budget C without other restrictions, optimal performance is attained by training very large models and stopping significantly short of convergence, making compute-efficient training far more sample efficient than training small models to convergence.

## draft-multi_hop-emergent_abilities-78d6d74d · multi_hop · emergent_abilities · drafted

**Q:** Under what conditions does inverse scaling become U-shaped, and how many tasks demonstrate this behavior?

Key points:
- Inverse scaling turns into U-shaped scaling when evaluated on models of sufficiently large scale.
- Six out of the eleven tasks in the Inverse Scaling Prize exhibit this U-shaped scaling.

Seed claims:
- [2306.09479v2] *Inverse Scaling: When Bigger Isn't Better* (abstract): We present empirical evidence of inverse scaling on 11 datasets collected by running a public contest, the Inverse Scaling Prize.
- [2211.02011v5] *Inverse scaling can become U-shaped* (conclusion): Inverse scaling can turn into U-shaped scaling when evaluated on models of sufficiently large scale, as demonstrated on six out of eleven Inverse Scaling Prize tasks.

## draft-multi_hop-emergent_abilities-79e41f90 · multi_hop · emergent_abilities · drafted

**Q:** What does the evidence suggest about the relationship between model capabilities and their leaderboard rankings?

Key points:
- Model capabilities should not be overestimated.
- There are sizeable differences among model capabilities that are not captured by their ranking on popular LLM leaderboards.
- Leaderboard rankings do not fully reflect true differences in model capabilities.

Seed claims:
- [2309.01809v2] *Are Emergent Abilities in Large Language Models just In-Context Learning?* (abstract): Thus, we demonstrate that their capabilities should not be overestimated.
- [2310.17567v1] *Skill-Mix: a Flexible and Expandable Family of Evaluations for AI models* (abstract): Sizeable differences exist among model capabilities that are not captured by their ranking on popular LLM leaderboards.

## draft-multi_hop-emergent_abilities-098ba576 · multi_hop · emergent_abilities · drafted

**Q:** Can GPT‑3 solve complex problems in a holistic, massively parallel manner while also achieving 81.5 F1 on CoQA in the zero‑shot setting?

Key points:
- GPT‑3 may solve complex problems holistically due to its computational scale.
- GPT‑3 achieves 81.5 F1 on CoQA in the zero‑shot setting.

Seed claims:
- [2212.09196v3] *Emergent Analogical Reasoning in Large Language Models* (discussion): It is possible that GPT-3, through sheer computational scale, is able to solve such complex problems in a holistic and massively parallel manner, without the need to segment them into more manageable components.
- [2005.14165v4] *Language Models are Few-Shot Learners* (introduction): GPT‑3 achieves 81.5 F1 on CoQA in the zero‑shot setting, 84.0 F1 in the one‑shot setting, and 85.0 F1 in the few‑shot setting.

## draft-multi_hop-rag_long_context-3925f222 · multi_hop · rag_long_context · drafted

**Q:** Do users prefer a retrieval‑augmented generation approach over a purely parametric model, and does this preference align with the observed performance improvements of Self‑RAG on open‑domain QA, reasoning, fact verification, and long‑form generation tasks?

Key points:
- Users find RAG more factual and specific than purely parametric BART.
- Self‑RAG outperforms ChatGPT and retrieval‑augmented Llama2‑chat on open‑domain QA, reasoning, fact verification, and improves factuality and citation accuracy for long‑form generations.

Seed claims:
- [2310.11511v1] *Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection* (abstract): Self-RAG outperforms ChatGPT and retrieval-augmented Llama2-chat on open-domain QA, reasoning and fact verification tasks, and shows significant gains in improving factuality and citation accuracy for long-form generations relative to these models.
- [2005.11401v4] *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks* (discussion): People prefer RAG’s generation over purely parametric BART, finding RAG more factual and specific.

## draft-multi_hop-rag_long_context-d0d948fe · multi_hop · rag_long_context · drafted

**Q:** How does Retrieval-Augmented Generation mitigate hallucination and improve response quality in specialized domains?

Key points:
- RAG mitigates hallucination of large language models.
- RAG integrates up-to-date information into responses.
- RAG enhances response quality, especially in specialized domains.

Seed claims:
- [2309.01431v2] *Benchmarking Large Language Models in Retrieval-Augmented Generation* (abstract): Retrieval-Augmented Generation (RAG) is a promising approach for mitigating the hallucination of large language models (LLMs).
- [2407.01219v1] *Searching for Best Practices in Retrieval-Augmented Generation* (abstract): Retrieval-augmented generation (RAG) techniques have proven to be effective in integrating up-to-date information, mitigating hallucinations, and enhancing response quality, particularly in specialized domains.

## draft-multi_hop-rag_long_context-66924701 · multi_hop · rag_long_context · drafted

**Q:** How does the 128K context window of Llama3‑ChatQA‑2‑90B influence its performance on long‑context tasks, and what role does Position Interpolation play across LLaMA models?

Key points:
- Llama3‑ChatQA‑2‑90B with a 128K context window outperforms most state‑of‑the‑art models on tasks exceeding 100K tokens and on the RAG benchmark within a 4K context window.
- Position Interpolation delivers strong empirical results on long‑context tasks such as passkey retrieval, language modeling, and long document summarization for LLaMA models ranging from 7B to 65B.

Seed claims:
- [2407.14482v3] *ChatQA 2: Bridging the Gap to Proprietary LLMs in Long Context and RAG Capabilities* (introduction): The resulting Llama3‑ChatQA‑2‑90B with 128K context window achieves better accuracy than most existing state-of-the-art models, including GPT‑4‑Turbo‑2024‑04‑09, Qwen2‑72B‑Instruct, and Llama3.1‑70B‑Instruct, on both long-context tasks exceeding 100K tokens and the RAG benchmark for conversational QA tasks within a 4K context window.
- [2306.15595v2] *Extending Context Window of Large Language Models via Positional Interpolation* (abstract): Position Interpolation demonstrates strong empirical results on various tasks that require long context, including passkey retrieval, language modeling, and long document summarization from LLaMA 7B to 65B.

## draft-multi_hop-rag_long_context-5f418fab · multi_hop · rag_long_context · drafted

**Q:** What does the evidence suggest about the current state of long‑context language models and the architectural feature they share?

Key points:
- Existing long‑context language models still have considerable potential for improvement.
- All explored long‑context models include retrieval heads.

Seed claims:
- [2406.17419v2] *Leave No Document Behind: Benchmarking Long-Context LLMs with Extended Multi-Doc QA* (abstract): Extensive experiments indicate that existing long-context language models still exhibit considerable potential for enhancement.
- [2404.15574v1] *Retrieval Head Mechanistically Explains Long-Context Factuality* (abstract): All the explored models with long-context capability have a set of retrieval heads.
