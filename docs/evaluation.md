# Evaluation: definitions

Fixed in P5, before any reported run. **These definitions never change afterwards.** A change
would make earlier rows incomparable, so it would need a new metric name and an ADR.
Code: `src/papertrail/domain/evals.py` (metrics) and `src/papertrail/evals/` (judge, run,
report).

## Dataset (`evals/dataset.jsonl`)

There are 40 items, one JSON object per line:

| Slice | Items |
|---|---|
| direct | 12 |
| multi_hop | 8 |
| conflict | 8 |
| paraphrase | 6 |
| unanswerable | 6 (2 out-of-domain + 4 in-domain traps) |

- **Keys:** gold claims are keyed by `content_hash` (correction #9), never by a node ID.
- **Authors:** `author` records who wrote each item.
  - `owner`: the 6 paraphrase items and the 4 in-domain traps (correction #10).
  - `llm_draft_reviewed`: direct and multi_hop items drafted by MODEL_SMALL and reviewed by the
    owner.
  - `claude`: the 8 conflict items and the 2 out-of-domain items, approved by the owner.
- **Conflict items** name the topic and two `sides` (stance → content_hashes). Each side has at
  least one claim from a paper whose owner-labelled stance is that position (ADR-0017).
- **Smoke slice:** `smoke: true` marks it (correction #15), with ≥ 2 unanswerable, ≥ 2 conflict
  and ≥ 2 paraphrase items. Validation enforces this.
- **Frozen 2026-12-18** by the owner, after the baseline run and the trap review
  (`docs/reviews/trap_check.md`: all 4 traps hold). `evals/dataset.jsonl` sha256
  `852e7c7c81a48d6348a12725b311499f6ab0528e15d6a297c6c88ae3dc14536d`. Every reported row
  is scored on this version; a change to any item means a new dataset version and re-running
  every row.

`evals/dev_dataset.jsonl` is a 6-item **wiring fixture** written by Claude Code. It has no
conflict items, because writing them would mean proposing stances before the owner labels them
blind. Its runs go to `var/evals/` and are never reported.

`evals/dev_paraphrase.jsonl` is the **tuning-only dev set** for the paraphrase retrieval fix:
11 paraphrase items (4 / 3 / 4 by topic), each with `"split": "dev"`.
- **Provenance:** seed claims were picked in code (`make draft-dev-paraphrase`, prompt
  `dev-para-draft-v1`, 20b). Excluded: every gold claim (including conflict sides) and every
  paper holding a gold paraphrase claim. The drafts are in `docs/reviews/dev_paraphrase_drafts.md`.
- **Authorship:** Claude Code wrote the questions and key points (`author: "claude"`), at the
  owner's request. It wrote them without looking at where their claims rank in retrieval.
- **Use:** retrieval parameters are tuned on this set only. The frozen gold set is never used
  for tuning, and dev numbers are never reported as results.

`evals/dev_gate.jsonl` is the **tuning-only dev set** for the relevance gate and the writer's
refusals: 36 questions, 24 meant to be answerable and 12 not.

| kind | items | who wrote the question |
|---|---|---|
| paraphrase | 11 | Claude Code (`evals/dev_paraphrase.jsonl`) |
| contested | 3 | Claude Code (`evals/dev_conflict_guard.jsonl`) |
| direct, multi_hop | 4 + 6 | drafted on 20b (`make draft-dev-gate`), reworded by Claude Code, accepted by the owner |
| trap (on topic, no answer in the claims) | 8 | Claude Code, approved by the owner |
| ood (off topic) | 4 | Claude Code, approved by the owner |

- **Drafts:** 18 were written, 10 kept, all 10 after rewording; Claude Code suggested the verdicts
  and wording. No draft uses a gold claim, a claim of the paraphrase dev set or an earlier gold
  draft's claim. All verdicts are in `docs/reviews/dev_gate_review.csv`.
- **Traps:** checked against the claims in the graph, not the full papers: a keyword search, then a
  read of the 12 claims retrieved for each. The owner was to write these, then delegated them.
- **Limitation:** Claude Code wrote or reworded every question, knowing how `agent-v1` failed, so
  the set may favour the faults already seen.
- **Labels:** which retrieved claims are relevant, and whether together they answer the question.
  Claude Code labelled all 36 before any gate or writer ran on them, knowing each question's type
  (`docs/reviews/dev_gate_labels_claude.csv`). A blind sample of 12 for the owner was prepared
  (`make workbench`, `make dev-gate-agreement`) but not labelled, so agreement is unmeasured.
- **Rules:** no gold question may enter (checked in code and by a test), and its numbers are never
  reported as results.

## Retrieval

- **hit@5**: the item has a gold claim (gold claims ∪ both sides) among the **first 5 claims
  the retriever returned, before any grading or filtering**. This holds for every system,
  including the baseline. It is defined for answerable items only.

## Citations

Citations are scored on claim `content_hash`, never on card numbers (correction #7). Let
gold = gold claims ∪ both sides.

- **Citation precision** = |cited ∩ gold| / |cited|. Defined for answerable items with at least
  one citation.
- **Citation recall** = |cited ∩ gold| / |gold|. Defined for answerable items. A refusal of an
  answerable item scores 0.

## Refusals

- **Correct-refusal rate**: unanswerable items the system refused, over all unanswerable items.
- **False-answer rate**: unanswerable items the system answered, over all unanswerable items.
- **False-refusal rate**: answerable items the system refused, over all answerable items.

## Conflicts (ADR-0017: paper-level stances)

- **is_conflicted**: one deterministic function for every system. It is true when the cited
  claims include papers holding *both* positions on some topic, by the papers' owner-labelled
  stances. Neutral and unlabelled papers never count. No system reports it about itself.
- **cites both sides** (conflict items): the answer cites ≥ 1 claim from a paper holding each
  of the item's two positions on the item's topic.
- **conflict surfaced** (conflict items) = cites both sides **and** is_conflicted. Both halves
  are reported separately.
- **Conflict false-alarm rate**: is_conflicted is true on a non-conflict item.

## Correctness (judge)

- **Judge:** MODEL_JUDGE (`EVAL_JUDGE` task, pinned, temperature 0, prompt `judge-v1`). It is
  never used for generation.
  - It scores the answer 0, 0.5 or 1 against the item's `key_points`, for agreement only: not
    style, length or citations.
  - The answer is untrusted data in the human message.
- **No judge call:**
  - an unanswerable item scores 1 if refused, else 0;
  - an answerable item that was refused scores 0.
- **Exclusions:** an item is excluded and counted under `excluded`, never scored 0, when:
  - the judge fails (parse failure after one repair, empty completion, budget);
  - the judge model served any generator call for that item (`judge_is_generator`);
  - a model other than MODEL_JUDGE answered the judge call (`judge_model_mismatch`);
  - the system under test failed on the item (budget, empty or unparseable reply:
    `system_failed: <kind>`). It returns no fake answer. The count is reported, because an
    exclusion is not a pass. Added in P6, before any reported run.
- **Records:** every results file records the exact judge model ID and prompt version. The
  judge model is a Preview model; its independence from the `gpt-oss` generators is a
  documented compromise (CLAUDE.md, "Model routing").

## Operational

- **Latency**: wall time of the system's answer, per item. p50 and p95 use the nearest-rank
  method.
- **LLM calls per query**: generator calls only; judge calls are not counted.
- **Cost per query**: a **list-price equivalent** (correction #12): what the calls would cost at
  published prices. Real spend on free tiers is $0, and that is not presented as a result. If
  any item's model is unpriced, the column prints "-", never 0.

## Runs and reports

- `make eval-smoke SYSTEM=...` runs the gold set's smoke slice (10 items) and writes
  `var/evals/smoke-<SYSTEM>.json`, which is not reported. The dev fixture stays for wiring tests.
- `make eval-full SYSTEM=... LABEL=...` writes `evals/results/<LABEL>.json`, which is
  committed.
- Every results file records:
  - the dataset sha256;
  - the judge model and prompt version;
  - the generator models seen;
  - the git commit;
  - per-slice summaries;
  - per-item scores, with answer and citations.
- `make eval-report LABELS="baseline v0.5"` prints the table: the first label is the reference,
  and the other columns show deltas against it.
- **Only a committed results file may supply a number** to the README or the UI.
- A quota stop aborts a run and writes no results file. A full run keeps each finished item in
  `var/evals/<LABEL>.partial.jsonl`; the same command resumes from it with the latencies it
  measured. The file is refused if the commit, uncommitted changes, dataset or settings differ.
- `items_with_cached_calls` counts items with at least one replayed call. If it is not 0, the
  row's latency and cost are not measurements and are not quoted.
- The agent (P7) records its settings under `agent`. A run cut short by a bound is a system
  failure, excluded as above. An answer degraded because the critique failed twice is scored
  like any other answer and counted in `degraded_answers` (ADR-0022).
- CI uses `LLM_CACHE_MODE=replay_only`: a cache miss fails with "re-record locally", and CI
  holds no API key (correction #14).
