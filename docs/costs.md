# Free-tier limits and token budgets — measured, not assumed

> Every number here was read from a live provider console, with the date it was read.
> Nothing in this file is copied from documentation, blog posts, or an LLM's recollection.
> Provider free tiers change without notice — **re-read the consoles before sizing any large job.**

---

## Groq — read from console.groq.com (Settings → Limits) on 2026-09-24

Chat completion models, free tier:

| Model ID | RPM | RPD | TPM | TPD | Usable here |
|---|---|---|---|---|---|
| `openai/gpt-oss-120b` | 30 | 1K | 8K | 200K | **Yes — MODEL_LARGE** |
| `openai/gpt-oss-20b` | 30 | 1K | 8K | 200K | **Yes — MODEL_SMALL** |
| `qwen/qwen3.8-27b` | 30 | 1K | 8K | 200K | **Yes — MODEL_JUDGE + fallback** |
| `openai/gpt-oss-safeguard-20b` | 30 | 1K | 8K | 200K | No — safety-tuned variant |
| `allam-2-7b` | 30 | 7K | 6K | 500K | No — Arabic-focused 7B; wrong fit for English claim extraction despite the generous TPD |
| `meta-llama/llama-prompt-guard-2-22m` | 30 | 14.4K | 15K | 500K | No — prompt-injection classifier, not a chat model |
| `meta-llama/llama-prompt-guard-2-86m` | 30 | 14.4K | 15K | 500K | No — same |

Speech and TTS models are listed in the console but unused by this project.

### What these numbers mean for the build

**Quotas are per model, not pooled.** Each row has its own daily bucket. Routing small tasks
to `gpt-oss-20b` and large tasks to `gpt-oss-120b` therefore buys throughput, not just cost:
**~600K tokens/day across the three usable models.** `llm/ratelimit.py` must key its counters
by `(provider, model)` for this to hold. This is now the project's entire LLM capacity — see
the Gemini section below.

**8K TPM is the binding constraint, not TPD.** 200K ÷ 8K ≈ 25 minutes of continuous
full-rate use exhausts a day's quota. Consequences:

- Ingestion is bursty by nature: roughly half an hour of work per day per bucket, then a
  clean stop until reset. Jobs must resume, not restart.
- `max_concurrency=4` (spec §5.3) buys nothing. At ~3–5K tokens per extraction call, TPM
  allows about 2 calls/minute regardless of concurrency. Set concurrency to 1–2.
- The rate limiter must **wait** on TPM rather than retry into it; retries spend quota and
  return 429s.

**gpt-oss models are reasoning models.** Hidden reasoning tokens count against
`max_completion_tokens` and against TPD. This is the empty-completion failure mode from
`docs/incidents.md`: a `max_tokens` sized for a non-reasoning model yields empty content with
`finish_reason="length"`. Sizing comes from `make audit-budgets`, never from instinct.

**TPD reset time: UNKNOWN.** Observe whether it resets at midnight UTC or on a rolling
window, and record it here — `scripts/ingest.py`'s resume hint depends on it.

```
Observed reset behaviour:  (fill in after the first exhaustion)
```

**Partly observed 2026-12-03 (P1 audit headers), TPD itself still not observed.** After 20
requests to `gpt-oss-120b` the server reported `remaining_requests=980`, with
`x-ratelimit-reset-requests` at ~1728 s. That is 20 × 86.4 s, and 86.4 s = 1 day / 1000. So
**the request day bucket refills one request every 86.4 s (rolling)**, not at midnight. The
`*-tokens` headers describe the **minute** bucket (6238 of 8K left, reset in 13 s), not TPD.
Groq exposes no TPD header, so TPD reset is still only knowable by exhausting it.

**8K TPM confirmed the hard way, 2026-09-25 (Phase 0.5 spike).** Firing 8 extraction
calls back-to-back with no pacing (average ~950 total tokens/call, so cumulative ~7.6K
within well under a minute) tripped a 429 on the 9th call. This is exactly the warning
above, now observed directly rather than inferred from the console's published numbers:
**TPM binds even when individual calls are small**, because it's cumulative-per-minute,
not a per-call ceiling. Adding a fixed ~25s pause between live calls (skipped entirely on
cache hits) let the remaining calls complete with zero further 429s. `llm/ratelimit.py`
must do this properly (sliding window, not a fixed sleep) — the fixed pause was a
spike-only shortcut, not a design worth carrying into P1.

### Console re-read, 2026-12-03 (after the 10-week gap): unchanged

Read by the project owner from console.groq.com → Settings → Limits:

| Model ID | RPM | RPD | TPM | TPD |
|---|---|---|---|---|
| `openai/gpt-oss-120b` | 30 | 1K | 8K | 200K |
| `openai/gpt-oss-20b` | 30 | 1K | 8K | 200K |
| `qwen/qwen3.8-27b` | 30 | 1K | 8K | 200K |

Identical to the 2026-09-24 reading. **8K TPM per model still binds**; everything above about
bursty, resumable ingestion and concurrency 1–2 stands. Only these three rows were re-read;
the other models in the first table were not re-checked.

### Console re-read, 2026-12-23: requests cut to 100 per day, 10 per minute

Read by the project owner from console.groq.com → Settings → Limits (screenshot). **This
replaces the two readings above.**

| Model ID | RPM | RPD | TPM | TPD |
|---|---|---|---|---|
| `openai/gpt-oss-120b` | **10** (was 30) | **100** (was 1K) | 8K | 200K |
| `openai/gpt-oss-20b` | **10** (was 30) | **100** (was 1K) | 8K | 200K |
| `qwen/qwen3.8-27b` | **10** (was 30) | **100** (was 1K) | 8K | 200K |

- **Requests per day now bind first** for any job of short calls. At ~900 tokens a call, 100
  requests use under half of the 200K daily tokens.
- **When it changed:** after 2026-12-11. Our ledger has 113 to 134 calls on 120b on 12-07, 12-10
  and 12-11, which the new cap would not have allowed. The date itself is not known.
- **The 2026-12-18 stop is only partly explained:** Groq reported no requests left after 68
  calls on our ledger, still fewer than 100.
- `RATELIMIT_RPM` and `RATELIMIT_RPD` default to the new values, so our limiter stops first.
- **Consequence for serving the agent:** at ~3.4 calls on 20b per question, one day allows about
  30 questions.

### Public-docs check, 2026-12-03 — NOT a console reading

> The one exception to this file's "console only" rule, and labelled as such: after a 10-week
> gap, Groq's public docs were read to see what changed before the console re-check. Nothing
> here replaces the console table above; the free-tier limits still need
> console.groq.com → Settings → Limits. Pages read: `/docs/models`, `/docs/rate-limits`,
> `/docs/deprecations`, `/docs/reasoning` (none shows a "last updated" date).

- **All three routed models are still listed; no deprecation entry for any of them.**
  `openai/gpt-oss-120b` and `openai/gpt-oss-20b` are **Production**.
- **`qwen/qwen3.8-27b` is a Preview model.** Groq says preview models "may be discontinued
  at short notice". The Qwen line already churned once: `qwen/qwen3.6-27b` was shut down on
  2026-09-14 with `qwen3.8-27b` as its replacement. This is the riskiest pin in the routing
  table, because the same model is MODEL_JUDGE (must stay fixed across eval runs) and
  MODEL_FALLBACK. Feeds D3 / the fallback ADR.
- **Limits: resolved by the console re-read above.** The public rate-limits table (30 RPM /
  1K RPD / 8K TPM / 200K TPD, labelled *Developer* plan) and the models page (250K TPM /
  1K RPM) disagreed; the account's own Limits page shows 8K TPM, so the 250K figure does not
  apply to this account.
- **Reasoning parameters (for `llm/client.py` in P1):**
  - `gpt-oss-120b`, `gpt-oss-20b`: `reasoning_effort` ∈ {low, medium, high}. They take
    `include_reasoning`, not `reasoning_format`.
  - `qwen3.8-27b`: `reasoning_effort` ∈ {none, default, low, medium, high}; per the docs,
    `default` returns no reasoning tokens on Groq. Running the judge with reasoning off
    would largely remove the empty-completion risk for EVAL_JUDGE. To be confirmed by
    `make audit-budgets`, not assumed.

---

## Google AI Studio (Gemini) — UNAVAILABLE, checked 2026-09-24

AI Studio reports for project `paperTrail`:

> *"L'accès à l'API de ce projet est limité. Veuillez configurer la facturation pour continuer."*
> (API access for this project is limited. Configure billing to continue.)

**No free-tier API access without a billing account, so Gemini is out under Rule 0.**
Usage history is empty, so this is not a quota the project burned through — the free tier is
simply not offered here. Possibly regional; not worth chasing, since a second Google account
would likely behave the same.

Recorded because the dead end is as useful as the limits: it explains why the system runs on
one provider, and it is the reason the judge is what it is.

**If Groq's ~600K/day proves too tight in P2, candidate free second providers, in order:**
Cerebras · GitHub Models (free with a GitHub account) · Cloudflare Workers AI.
**Do not add one speculatively.** Add it when a measurement says the corpus cannot be built
without it.

---

## Chosen routing

Set in `.env`; read by `config.py`. No model name appears anywhere else in the codebase.

```
MODEL_LARGE     = openai/gpt-oss-120b    # extraction, synthesize, critique
MODEL_SMALL     = openai/gpt-oss-20b     # rewrite, plan, grade, adjudicate
MODEL_JUDGE     = qwen/qwen3.8-27b       # pinned, temp 0, never used for generation
MODEL_FALLBACK  = qwen/qwen3.8-27b       # third bucket when 120b or 20b exhausts
```

### Judge independence — a documented compromise

The eval judge must not grade its own output. With Gemini unavailable, generator and judge
both live on Groq, so independence rests on `qwen3.8-27b` being a different vendor and a
different training lineage from the `gpt-oss` family rather than a different provider.
That is weaker than cross-provider independence.

Consequences, all non-optional:

- `MODEL_JUDGE` is **never** used for generation, and `MODEL_FALLBACK` must never resolve to
  the judge model **during an eval run**. If the fallback fires mid-eval, the affected items
  are excluded and counted separately — never silently scored.
- Every call logs `served_by`. Eval runs assert generator ≠ judge per item.
- The README's limitations section states this plainly. It is a real constraint of building
  for free, not something to gloss.

### Extraction is pinned (decision (a)3)

Originally about not mixing Groq and Gemini mid-ingest. With one provider it means:
extraction runs on `MODEL_LARGE` only and **waits out quota rather than falling back**, so
the corpus is extracted by a single model with consistent claim granularity.
`extracted_by` is recorded on every claim regardless. Adjudication *may* fall back to
`MODEL_FALLBACK` and records `adjudicated_by`.

---

## Token budgets — mostly NOT YET MEASURED; EXTRACTION has preliminary spike data

Full sizing is filled by `make audit-budgets` in Phase 1. Until then every figure below is
an estimate and must be labelled as such wherever it appears.

**EXTRACTION has one preliminary data point from the Phase 0.5 spike (2026-09-25, 10
calls, `gpt-oss-120b`, `reasoning_effort=low`, `max_completion_tokens=2000`,
`temperature=0`). This is not the P1 audit** — one model, one reasoning-effort setting,
one prompt version, n=10 (too small for a real p95), and critically: **input was
abstract+conclusion only** (9 of 10 papers; 1 of 10 abstract-only fallback — see below),
**not the full title/intro/conclusion sections P2's real pipeline will send.** Treat this
as a measured lower bound on EXTRACTION's cost, not a sizing decision.

| Task | Measured avg completion (reasoning+visible output) | Measured avg reasoning | Reasoning share of completion | Empty completions | `reasoning_effort` used |
|---|---|---|---|---|---|
| EXTRACTION (spike, n=10, abstract+conclusion) | 468 tokens | 199 tokens | 42.5% | **0 / 10** | `low` |
| ADJUDICATE (P1 audit, n=10, 5 candidates, `gpt-oss-20b`) | 228 p50 / 350 p95 | 147 p95 | — | **0 / 10** | `low` |
| GRADE (P7 audit, n=7, `gpt-oss-20b`) | 345 p95 | 308 p95 | — | **0 / 7** | `low` |
| REWRITE (P4 follow-up, n=18, `gpt-oss-20b`, ADR-0021) | 92 p95 | — | — | **0 / 18** | `low` |
| PLAN | not built (ADR-0023) | | | | |
| SYNTHESIZE (P6 audit, n=5 per answerer, `gpt-oss-120b`) | baseline 114 p50 / 145 p95; v05 192 p50 / 292 p95 | baseline 78 p95; v05 106 p95 | — | **0 / 10** | `low` |
| CRITIQUE (P7 audit, n=5, `gpt-oss-20b`) | 544 p95 | 435 p95 | — | **0 / 5** | `low` |

**`max_completion_tokens=2000` at `reasoning_effort=low` yielded zero empty completions
across all 10 calls** — the highest single completion observed was 598 tokens (reasoning
209 + visible ~389), leaving comfortable headroom under 2000. This is the first real
evidence against the Lore failure mode for this specific (model, effort, section-length)
combination — it says nothing about `medium`/`high` effort, other tasks, or longer inputs.

⚠ The spec's `BUDGET_MAX_OUTPUT_TOKENS=1800` per request was sized for non-reasoning models.
It is re-derived under "Agent envelope" below (P7).

### P1 audit — `make audit-budgets`, run live 2026-12-03

Setup: the real `llm/` stack (budgeted, cached, rate-limited); `reasoning_effort=low`,
`max_tokens=2000`, `temperature=0`; **draft** prompts (`audit-draft-1`). Extraction ran on
`gpt-oss-120b` over the spike's 10 papers (abstract + conclusion, one call per paper).
Adjudication ran on `gpt-oss-20b` over 10 anchors, each with its top-5 spike neighbours, and
then the first 3 of those. n=10 per row, so **p95 is effectively the max**: treat it as
indicative, not a tail estimate. Output tokens **include** reasoning.

| Variant | items | calls (repairs) | p50 out | p95 out | p95 reasoning | mean in | mean out | empty | parse fail | p95 × 2.0 |
|---|---|---|---|---|---|---|---|---|---|---|
| extraction | 10 | 10 (0) | 321 | 604 | 274 | 811 | 392 | 0 | 0 | 1300 |
| extraction + concepts | 10 | 10 (0) | 462 | 625 | 252 | 901 | 459 | 0 | 0 | 1300 |
| adjudicate, 5 candidates | 10 | 11 (1) | 228 | 350 | 147 | 551 | 249 | 0 | 0 | 700 |
| adjudicate, 3 candidates | 10 | 10 (0) | 181 | 278 | 126 | 466 | 190 | 0 | 0 | 600 |

- **Zero empty completions in 41 live calls** at 2000 / `low`. The highest single output was
  625 tokens, so 2000 leaves ~3× headroom.
- **One repair** (adjudicate@5) recovered on its first retry. No parse failures survived.
- **Concepts cost:** +67 output and +90 input tokens per paper on average (1204 → 1361
  in+out, +13%).
  Claims per paper went **down**, from 5.6 to 4.5. This is noted for P2's prompt work and is
  not a reason to split (ADR-0012).
- **5 → 3 candidates** cut adjudication by ~25% per anchor (in+out ≈ 880 → 656, counting the
  one repair), not the ~40% estimated below: the fixed prompt and the anchor are a large share
  of each call. At 5 candidates, ~800 anchors ≈ 0.7M tokens ≈ 3.5 days of one 200K bucket.
  That is still an extrapolation from n=10 with a draft prompt.
- **Extraction, 100 papers at this rate:** ~120K tokens (no concepts) or ~136K (with
  concepts), so 0.60–0.68 of one day's TPD and ≥15–17 min of TPM-paced calls. Still a
  **lower bound**: one abstract+conclusion call per paper, not P2's per-section calls.
- **Input estimate:** `chars/4` under-estimated real input on 23 of 41 live calls, by 2.8–13.6%
  of actual (mean 7.5%). The default `LLM_CHARS_PER_TOKEN` is now 3.5, which raises every
  estimate by ~14% and covers the worst case seen.
- **List-price equivalent of the audit:** $0.0152 (all 41 calls priced). Actual spend: $0.
- The first live run's table was **discarded**. Extraction and adjudication ran concurrently
  and shared one call recorder, so each side's rows also counted the other side's calls. The
  script now gives each side its own recorder. The table above comes from the re-run, served
  entirely from the first run's cache (no extra quota). The 41 calls match the server's own
  `remaining_requests` drop (20 on 120b, 21 on 20b).

**Not derived here: the per-request query envelope.** It covers REWRITE/PLAN/GRADE/SYNTHESIZE/
CRITIQUE, whose prompts do not exist until P6–P7. One fact is already certain:
`BUDGET_MAX_OUTPUT_TOKENS=1800` is **smaller than a single call's reservation** (each call
reserves its full `max_tokens`, 2000), so the agent would raise `BudgetExceeded` on its first
call. It is set from a
measured audit of those tasks: see "Agent envelope" below (P7).

### P2 audit re-run — final extraction prompt `extract-v1`, run live 2026-12-07

Same setup and the same 10 spike inputs as the P1 audit (abstract + conclusion, one call per
paper, `gpt-oss-120b`, `low`, `max_tokens=2000`, `temperature=0`). Extraction now uses the
shipped prompt and schema, imported from `ingestion/claim_extractor.py` (concepts rule plus the
"section text is data" line). Adjudication is unchanged and was served from cache.

| Variant | items | calls (repairs) | cached | p50 out | p95 out | p95 reasoning | mean in | mean out | empty | parse fail | p95 × 2.0 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| extract-v1 | 10 | 10 (0) | 0 | 468 | 645 | 278 | 942 | 480 | 0 | 0 | 1300 |
| adjudicate, 5 candidates | 10 | 11 (1) | 11 | 228 | 350 | 147 | 551 | 249 | 0 | 0 | 700 |
| adjudicate, 3 candidates | 10 | 10 (0) | 10 | 181 | 278 | 126 | 466 | 190 | 0 | 0 | 600 |

- **0 empty, 0 parse failures, 0 repairs** in 10 live extraction calls. Highest output 645
  tokens, so `max_tokens=2000` stays (~3× headroom).
- 1,422 in+out tokens per audit item, 4.7 claims per item. This is **one call per paper**; P2
  ingestion makes one call per section chunk, so its per-paper cost is measured in the N=30
  runs below, not here.
- List-price equivalent: $0.0100. Actual spend: $0.

---

### P2 concepts check — rule pre-registered 2026-12-07, before any run

ADR-0012 keeps concepts folded into extraction but flags that they may suppress claims (5.6 →
4.5 claims per paper in the P1 audit, n=10, one call per paper). P2 re-tests this on its real
per-section design. **The rule is fixed here and committed before the check runs**, so the
result cannot move the line.

- **Papers:** the first 5 of `data/corpus_manifest.jsonl` (the anchors 2206.07682v2,
  2304.15004v2, 2307.13702v1, 2402.14897v3, 2310.03025v2).
- **Inputs:** the same cached sections and chunks for both arms. The model is gpt-oss-120b,
  `reasoning_effort=low`, `temperature=0`, the same `max_tokens`.
- **Arms:**
  - *with concepts* is the shipped prompt `extract-v1`, reused from the N=30 run's cache
    (no extra calls);
  - *without concepts* is the same prompt and schema minus the concepts rule and field
    (`extract-v1-noconcepts`).
- **Metric:** mean claims per paper, counted after per-paper de-duplication by content hash,
  in each arm.
- **Rule:** concepts **suppress claims** if the with-concepts mean is **more than 15% lower**
  than the without-concepts mean, i.e. `with < 0.85 × without`.
  - If they suppress claims: stop before scaling and post a question, since ADR-0012 may need
    revisiting.
  - If not: concepts stay folded in.
- **Caveat stated in advance:** n=5 papers with a nondeterministic model. A result near the
  line is weak evidence either way. It is reported as measured, not re-run until it lands on
  one side.

**Result, run 2026-12-07 (`python -m scripts.concepts_check`, after the N=30 ingest):**

| Paper | units | with concepts | without concepts |
|---|---|---|---|
| 2206.07682v2 | 3 | 15 | 14 |
| 2304.15004v2 | 3 | 19 | 21 |
| 2307.13702v1 | 3 | 15 | 16 |
| 2402.14897v3 | 3 | 16 | 20 |
| 2310.03025v2 | 3 | 12 | 12 |
| **mean** | | **15.40** | **16.60** |

Ratio 0.928 ≥ 0.85, so **under the pre-registered rule concepts do not suppress claims**, and
they stay folded into extraction (ADR-0012). With concepts gave fewer claims on 3 of 5
papers; the direction matches the P1 audit, but the size is inside the rule. The
with-concepts arm made 0 live calls (all served from the ingest's cache). The without arm
made 15 live calls, 18,979 tokens. Every call was served by `gpt-oss-120b`.

---

### P2 ingest at N=30 — measured 2026-12-07

Two live runs (`make ingest N=10`, then `N=30`), then a third run as the idempotence check.

| Run | written | skipped | live LLM calls | HTTP | embeddings | tokens (in / out / reasoning) |
|---|---|---|---|---|---|---|
| N=10 | 10 | 0 | 34 | 0 | 161 | 33,568 / 16,363 / 5,789 |
| N=30 | 20 | 10 | 66 | 0 | 312 | 69,301 / 31,880 / 11,808 |
| N=30 again | 0 | 30 | **0** | **0** | **0** | 0 |

(HTTP is 0 because the fetch-only run had already cached every page.)

- **Graph after both N=30 runs (identical):** 30 Paper, 473 Claim (473 active), 473 HAS_CLAIM.
  Every claim has `extracted_by = openai/gpt-oss-120b`, `extract-v1`, and a 384-dim embedding.
- **Per paper:** 100 live calls, 151,112 tokens for 30 papers = **3.3 calls and ~5.0K
  tokens per paper**. That is above the spike's ~3.7K, because the parser now reads whole
  sections in chunks rather than cutting each at 6,000 characters.
- **Claims per paper:** mean 15.8 (min 9, max 24). By section: introduction 189, abstract
  139, conclusion 118, discussion 27. By kind: finding 349, method 61, limitation 38,
  definition 25.
- **Failures:** 0 failed papers, 0 abstract-only papers, **0 dropped chunks**. An empty
  completion raises `EmptyCompletionError` and fails the paper, so none happened. 2 papers
  (2307.03172v3, 2310.03262v3) made one more call than they have extraction units, which is
  consistent with one repair each.
- **Quota:** gpt-oss-120b used about 184K tokens today (audit 14.2K + ingest 151.1K + concepts
  check 19.0K) with no 429 and no quota stop. So the TPD reset time is **still not
  observed**, and the clean quota stop is covered only by the unit test, not by a live run.
- **Kill and resume (on a throwaway Neo4j container, from cache):** the run was killed after
  13 papers (207 claims). The resumed run skipped those 13, wrote 17 with 0 live calls, and
  ended at 30 / 473 / 473, the same as the main graph, with 0 duplicate hashes and 0 orphan
  claims.
- **List-price equivalent:** not printed by the ingest report. Actual spend: $0.

**100-paper projection from these measurements:** ~5.0K tokens × 100 ≈ **504K tokens on
gpt-oss-120b alone** (EXTRACTION is pinned, so the other buckets don't help). That is
≈ **2.5 days of its 200K TPD**, and ≥ 63 min of TPM-paced calls. P3's scale-up should
expect at least three days of ingest, with resume between them.

---

### P3a bars — pre-registered 2026-12-07, before any extract-v2 or adjudication run

Fixed here and committed before the runs they judge, so no result can move them. The owner set
the D4 values in session on 2026-12-07.

- **extract-v2 yield floor:** mean claims per paper over the 30 manifest papers, after v2
  re-extraction, must be **≥ 10** (`EXTRACT_V2_MIN_CLAIMS_PER_PAPER`; v1 measured 15.8). Below
  it, stop and ask the owner before anything else runs.
- **extract-v2 quality (owner review):** 10 claims sampled with
  `scripts/sample_claims.py --n 10 --seed 1`. Pass = **at most 1 of 10** has a cited-work
  error (a claim the paper attributes to other work) or a dropped-hedge error. Otherwise,
  `extract-v3` comes before scaling to 100 papers.
- **Adjudicator precision (owner review):** 5 CONTRADICTS and 3 SUPPORTS pairs from the N=30
  link. Pass = **at least 4 of 5** CONTRADICTS correct under the spike's rule ("both cannot be
  true as stated"). Otherwise, fix `adjudicate-v1` before scaling. The 3 SUPPORTS are
  reported as-is.
- **Linking-cost trigger (D4, the owner's values):** levers fire if the projected linking time
  is above **`LINK_MAX_PROJECTED_DAYS=3`** days, assuming **`LINK_QUOTA_UTILISATION=0.8`** of
  each usable daily bucket.
- **L2 ceiling:** starts at **0.783**, the lowest cosine of a CONTRADICTS row in spike round 3
  (Claude's labels). If the N=30 link finds a real CONTRADICTS pair below it, the ceiling
  moves down to that cosine before levers are applied at 100 papers.

**Amendment, 2026-12-08 (D8, ADR-0016), before any adjudication run.**
The adjudicator moves to `adjudicate-v2`, which adds DISPUTES next to CONTRADICTS, and its
definitions are those of `docs/labelling-guide.md`. Proposed by Claude:
- **Definition gate (new, before any live adjudication), confirmed by the owner 2026-12-08,
  before any pair was labelled:** the blind relabel in the guide.
  The owner and `adjudicate-v2` agree on **at least 10 of 12** fresh pairs, over three classes:
  disagree (contradicts or disputes), supports, neither.
- **Adjudicator precision (replaces the bar above; set by the owner 2026-12-08, before any
  link run):** the owner reviews 5 disagreement edges (3 CONTRADICTS + 2 DISPUTES when both
  exist, otherwise filled from the other kind) and 3 SUPPORTS from the N=30 link, judged by
  the guide. Pass = **at least 4 of the 5 disagreement edges carry the right relation**
  (combined). Each wrong edge is reported with its kind. The SUPPORTS are reported as-is.
- **L2 ceiling:** unchanged in meaning. It is re-checked against the lowest real
  CONTRADICTS **or** DISPUTES cosine at N=30, since candidate generation has to find both.

**Outcome, 2026-12-10 (ADR-0017): the definition gate failed, and the gates after it are
retired for v0.5.**
- The relabel scored 9/12, then 6/12, then 4/12. Round 3 was pre-registered as final.
- The owner chose to ship v0.5 without claim-to-claim edges.
- So no adjudication pass runs, and neither the cost checkpoint (`make project-linking`) nor
  the levers fire.
- G5 (≥ 4/5 edges correct), the L2 ceiling re-check, and the 3b gate "≥ 15 disagreement
  edges" are retired, not passed.
- Adjudication quota actually spent on the relabel: 36 live calls on gpt-oss-20b, 43,828
  tokens (local limiter log, `var/ratelimit.sqlite`: 12 calls on 2026-12-08, 24 on 2026-12-10).

---

### First live quota stop — 2026-12-07, `make audit-budgets` on extract-v2

gpt-oss-120b had used about 197K tokens in the rolling day: the P2 audit (14.2K), the N=10 and
N=30 ingests (151.1K), the concepts check (19.0K), and 9 extract-v2 audit calls (about 12K). The
local limiter then refused the 10th audit call **before sending it**: `QuotaExhaustedError: TPD
200000 would be exceeded`. The script recorded it as a failed item and finished its report.
Nothing crashed, nothing was retried, and no 429 was received (the server still showed 981
requests and a fresh TPM window).

- **This is the first live test of the clean stop, and it passed.**
- The printed "resets at 2026-12-08 13:55 UTC" is the **local** limiter's rolling-24h estimate:
  the time the day's oldest recorded call leaves the window, from which capacity frees
  gradually. It is **not** a reset time reported by Groq.
- **Groq's own TPD reset behaviour is still not observed**, because the local limiter stops
  short of the server limit by design. It would show only if the server ever 429s first.
- extract-v2 audit on 9 of 10 items: p95 output 648 tokens, 0 empty, 0 parse failures. That is
  in line with v1 (p95 645), so `max_tokens=2000` stays. The 10th item is measured when the
  window frees.

---

### extract-v2 re-extraction at N=30 — measured 2026-12-08

`make ingest N=30` (log `var/ingest_v2_n30.log`). The rolling window was empty when it started
(19:10 UTC). The run made **no quota stop**.

- **Papers:** 30 written, 0 failed, 0 skipped. No refetch; the text came from the fetch cache.
- **Calls:** 101 live calls on gpt-oss-120b, all served by it.
- **Tokens:** 117,323 in / 56,830 out (21,529 reasoning) = **174,153 total**. The plan estimated
  ~150K. Per paper that is ~5.8K tokens and 3.4 calls, against 5.0K and 3.3 on v1. The three
  new rules make the system prompt longer and the claims wordier.
- **Yield:** **17.27 claims per paper** (min 9, max 29), against 15.8 on v1. The pre-registered
  floor of ≥ 10 is **met**.
- **Graph:** 967 claims. **518 active** (all `extract-v2`) and **449 superseded** (`extract-v1`).
  The other 24 v1 claims came back with identical text, so they kept their hash and stayed
  active under v2. Nothing was deleted.
- **Hedges:** active claims containing a hedge word (may, might, could, suggest, likely,
  hypothesize, appear, possibly, conceivably): **52 of 518**, against 23 of 449 among the
  superseded v1 claims. This is a regex count, not a review.
- **Cited work:** 5 active claims name "et al.". All 5 are the citing paper's own position or
  method about that work, which v2 allows. The owner review (G4) is the real check.
- **Contested claims survived** in all six anchor papers, with their conditions and hedges, e.g.
  2407.16833 "When resourced sufficiently, long-context LLMs consistently outperforms RAG …",
  and 2304.15004 "Emergent abilities may be a mirage …".
- **Re-key dry run** (`scripts/rekey_gold.py`): 214 of 449 superseded claims have no active
  match at cosine ≥ 0.9. No gold set exists yet, so nothing breaks. After P5, though, a prompt
  change like this one would mean repairing about half the gold items by hand.
- **Next quota reading:** 120b usage is 174K in the rolling window, so the next 120b-heavy job
  (the 3b ingest) waits ~24h.

### 3b ingest to N=100 — day 2 measured 2026-12-11

Day 1 (2026-12-10) stopped cleanly at 65/100 on the 120b TPD limit (`QuotaExhaustedError`,
"TPD 200000 would be exceeded", resume hint printed). Day 2 is one `make ingest N=100` run after
the reset, logged to `var/ingest_3b_day2.log`:

- **Papers:** 35 written, 65 skipped, 0 failed. 0 HTTP fetches (all sources were cached on day 1).
- **Calls:** 113 live, all served by `openai/gpt-oss-120b` (EXTRACTION stays pinned).
- **Tokens:** 126,013 in / 61,009 out (22,488 reasoning) = **187,022 total**, about 5.3K per
  paper and 3.2 calls. That is 94% of one day's 120b bucket, so 35 papers is about the most
  one day holds.
- **Yield:** 16.37 claims per written paper (min 5, max 32). 1 abstract-only paper
  (2402.10200v2, 5 claims). No paper dropped chunks.
- **Graph:** 100 Paper, 2,123 Claim (**1,674 active**), 2,123 HAS_CLAIM.
- **Re-run:** a second `make ingest N=100` skipped all 100, made 0 LLM calls, 0 HTTP requests,
  0 embeddings, and left the counts unchanged.
- **Concepts** (`make link`, `LINK_CLAIM_RELATIONS=false`, no LLM call): 2,834 Concept nodes and
  4,066 ABOUT edges from active claims (4,066 expected). 0 claim-to-claim edges.
- **Snapshot** (`make snapshot-graph`): 100 Paper, 2,123 Claim, 2,829 Concept, 2,123 HAS_CLAIM,
  5,154 ABOUT. The 5 missing Concept nodes have no ABOUT edge (the export walks
  Paper → Claim → Concept, so orphans are left out by design). The 5,154 ABOUT edges include
  edges from superseded claims. Imported into a fresh `neo4j:5` container: identical counts.

### P6 answer-prompt audit and baseline row — measured 2026-12-13

- **`make audit-synthesis`** (5 non-gold questions per answerer, `gpt-oss-120b`,
  `reasoning_effort=low`, `max_tokens` 2000; log `var/audit_synthesis_120b.log`):

  | system | p50 in | p95 in | p50 out | p95 out | p95 reasoning | errors | rec. max_tokens | tokens per 40-item row |
  |---|---|---|---|---|---|---|---|---|
  | baseline (`baseline-v1`) | 687 | 692 | 114 | 145 | 78 | 0 | 300 | 31,752 |
  | v05 (`answer-v05-v2`) | 1,126 | 1,166 | 192 | 292 | 106 | 0 | 600 | 53,040 |

  The recommended `max_tokens` (p95 out x 2.0) is below the configured 2000 for both, so
  SYNTHESIZE keeps 2000. 1 call per answer, 0 repairs. The audit itself: 10 calls, 10,599
  tokens on `gpt-oss-120b` (rate-limit ledger).
- **`make eval-full SYSTEM=baseline LABEL=baseline`** (40 items, `evals/results/baseline.json`),
  from the rate-limit ledger: `gpt-oss-120b` 40 calls, 34,284 tokens (projection was 31,752);
  `qwen/qwen3.8-27b` (judge) 31 successful calls, 24,540 tokens, plus 30 attempts recorded at
  0 tokens (a 429 or retriable error, then retried; the cause is not logged). 0 judge
  exclusions, 0 system failures. List-price equivalent $0.00033 per query; real spend $0.
- **`make eval-full SYSTEM=v05 LABEL=v05-retrieval`** (2026-12-18, frozen dataset,
  `evals/results/v05-retrieval.json`), from the rate-limit ledger: `gpt-oss-120b` 40 calls,
  53,942 tokens (projection was 53,040); `qwen/qwen3.8-27b` (judge) 27 successful calls,
  23,443 tokens, plus 22 attempts recorded at 0 tokens (retried). 0 judge exclusions, 0 system
  failures. The run was made at commit 1cdd77c; its `git_commit` field is null because the
  lookup failed at write time.

### Agent envelope — P7, measured 2026-12-23 with 120b as the writer

What one question may spend. `make audit-agent` runs the real agent on 5 non-gold questions and
prints this table and the derivation (log `var/audit_agent_120b.log`). With n this small, **p95
is the maximum**.

| prompt | model | calls | p95 in | p95 out | p95 reasoning | total tokens |
|---|---|---|---|---|---|---|
| `rewrite-v1` | 20b | 5 | 261 | 76 | 49 | 1,649 |
| `grade-v1` | 20b | 7 | 893 | 345 | 308 | 6,378 |
| `agent-synth-v1` | **120b** | 3 | 1,184 | 227 | 51 | 3,834 |
| `critique-v1` | 20b | 5 | 1,106 | 544 | 435 | 7,073 |
| `revise-v1` | **120b** | 2 | 1,366 | 402 | 235 | 3,351 |

**Derivation, from the longest legal path** (rewrite, grade, expand, grade, synthesize, critique,
revise, critique, degrade: 7 calls):

| bound | rule | needed | set to |
|---|---|---|---|
| calls | 7 on the path + 3 repairs | 10 | `BUDGET_MAX_LLM_CALLS=10` |
| output | p95 of the 6 calls before the last (1,939) + the last call's reservation (2,000) + its escalation if it comes back empty (4,000) | 7,939 | `BUDGET_MAX_OUTPUT_TOKENS=10000` |
| input | sum of p95 inputs on the path (6,809) x 1.5, because a repair resends its prompt | 10,214 | `BUDGET_MAX_INPUT_TOKENS=16000` |

- An earlier run with 20b as the writer needed 10,536 in and 7,657 out: the same envelope holds.
- The spec's 1,800 output tokens would have refused the **first** call, whose reservation alone
  is 2,000 (tested in `tests/unit/agent/test_paths.py`).
- `max_tokens` stays 2,000 for every task (ADR-0010): the largest output seen was 544.

**Projection for the 40-question `agent-v1` row**, from the totals above:

| bucket | requests | limit per day | tokens |
|---|---|---|---|
| 120b | 40 first drafts, at most 80 with revisions | 100 | ~51K, at most ~118K |
| 20b | **~136** (3.4 per question), at most 200 | 100 | ~121K |
| qwen (judge) | about one per answered item, plus retries (61 at most on a past row) | 100 | ~24K (past rows) |

**The row needs two daily windows, because of requests on 20b.** It stops cleanly at the cap and
resumes the next day.

**Measured, 2026-12-25 and 26** (local rate-limit ledger; 32 questions, then 8).
Run times: 2026-12-25 10:39–10:52 UTC and 2026-12-26 18:56–18:58 UTC.

| bucket | requests, first + second window | tokens |
|---|---|---|
| 120b | 38 + 3 = 41 | 43,871 |
| 20b | 100 + 24 = 124 | 91,975 |
| qwen (judge) | 31 + 2 = 33 | 23,415 |

The projection held, slightly on the high side. 20b's 100 requests a day was the limit that bound.

**Switched-off rows, measured 2026-12-26** (local ledger, 19:49–20:10 UTC). Both replay `agent-v1`'s
stored replies, so only new calls count. Judge figures include calls refused by the per-minute limit.

| row | 120b | 20b | qwen (judge) |
|---|---|---|---|
| `agent-v1-no-critique` | 0 | 0 | 14 (6 refused) |
| `agent-v1-no-gate` | 57 | 20 | 36 (7 refused) |
| `agent-v1-no-gate-no-critique` (20:33–20:39 UTC) | 0 | 0 | 29 (14 refused) |

Gate-off was projected at 40 to 50 requests on 120b and on 20b. It used more on 120b (17 revisions)
and fewer on 20b, because most drafts failed a code check before any critique call.

**Dev tuning, measured 2026-12-28 and 2027-01-01** (local ledger, 24-hour windows): 100 requests and
100,047 tokens, then 97 requests and 115,352 tokens, all on 20b. The first window includes 8
rewrites for the dev set's trap questions. Nothing ran on 120b or the judge. Requests ran out first:
both windows used about half of the day's tokens.

## Throughput projections

### Measured: extraction cost per paper (Phase 0.5 spike, 2026-09-25, n=10)

| Section fetched | n papers | Avg input | Avg completion | Avg claims/paper |
|---|---|---|---|---|
| Abstract + conclusion | 9 | 742 tokens | 477 tokens | 7.1 |
| Abstract only (fallback — ar5iv/arxiv.org/html both failed) | 1 | 389 tokens | 382 tokens | 7.0 |
| **All 10, mixed** | 10 | **707 tokens** | **468 tokens** | **7.1** |

**1 of 10 papers (`2001.08361`, Kaplan et al., "Scaling Laws for Neural Language
Models") fell back to abstract-only** — both `arxiv.org/html/{id}` and
`ar5iv.labs.arxiv.org/html/{id}` failed to return usable HTML for it. The other 9 got a
real conclusion section, not just the abstract. Total across all 10 calls: 7,070 input +
4,677 completion (1,989 of that reasoning) = **11,747 tokens, zero empty completions.**

**This measured ~1.15K tokens/call/paper is markedly lower than the spec's original
~3–5K/call estimate** — but it is **abstract+conclusion only, one call per paper**, not
P2's real design (spec §5.3 batches one call **per section** — title, intro, conclusion,
etc. — so a real paper likely costs *more* than one of these calls, not the same). Do not
carry the ~1.15K figure into a P2 sizing decision without re-measuring on real
per-section calls; it's a lower bound, not the number.

### Revised projections, using the measured (lower-bound) extraction cost

| Job | Volume | Tokens (measured basis) | Bucket | Projected wall clock |
|---|---|---|---|---|
| Extraction, 100 papers, **at the spike's measured rate** | ~100 calls | ~115–122K (100 × ~1.15–1.22K) | `gpt-oss-120b` @ 200K TPD, 8K TPM | **≥~17 min of TPM-paced calls, single day** — a big drop from the prior 2–3 day estimate, *if* P2's real per-paper cost holds near the spike's. It almost certainly won't, since P2 extracts more than abstract+conclusion. Treat as optimistic, not planned |
| Extraction, 100 papers, **at the spec's original per-call estimate (unmeasured, for contrast)** | ~100 calls | ~400–600K | `gpt-oss-120b` @ 200K/day | 2–3 days |
| Adjudication, ~800 anchors (still unmeasured — spike did not test ADJUDICATE) | ~800 calls | ~1M | `gpt-oss-20b` @ 200K/day | ~5 days |
| Adjudication, split 20b + qwen | ~800 calls | ~1M | 400K/day | 2–3 days |

**The honest takeaway is not "100 papers now takes 17 minutes."** It's that the spike's
abstract+conclusion, single-call-per-paper measurement undercounts P2's real design, so
the true number sits somewhere between the two extraction rows above — re-measure on
P2's actual per-section calls before trusting either one for a schedule.

Splitting adjudication across two buckets competes with judge availability, since qwen is
also `MODEL_JUDGE`. Adjudication is P3 and evals start in P5, so they do not overlap in
practice — but never run an eval on a day adjudication has drained the qwen bucket.

Levers if the measured rate confirms these, in order of preference:

1. Candidates per anchor 5 → 3 (cuts adjudication tokens ~40%)
2. Raise `LINK_MIN_SIM` so fewer pairs qualify
3. Cut the v0.5 corpus to 60 papers (~480 anchors)
4. Add a second free provider (see the Gemini section) — last resort, not first

**Measure P2's actual per-section extraction calls before sizing 100 papers for real.**
Replace the extraction rows above with P2's real numbers as soon as they exist, and
delete the word "estimate"/"measured (lower-bound)" once they do. Adjudication rows are
still entirely unmeasured — the spike only tested EXTRACTION.

---

## Other free-tier constraints

| Service | Limit | Mitigation |
|---|---|---|
| Neo4j AuraDB Free | Pauses after 3 days idle; **deleted after 30** | Local Docker Neo4j is the ingest target; Aura receives snapshots. Scheduled `/health/deep` ping keeps it awake |
| Cloud Run | 2M req, 180K vCPU-s, 360K GiB-s per month (US free-tier regions) | `--min-instances 0`. Warm-up ping before demos. **Never** min-instances ≥ 1 |
| GitHub Actions | Free for public repos | Repo stays public |
| Langfuse | Hobby tier | Tracing optional via env; an outage or quota exhaustion must never fail a request or CI run |

GCP billing alert set at $1: **[ ] not yet done**

---

## Cost column in the delta table

Free tiers make actual spend $0.00, so a "$/query" column of zeros says nothing. The callback
computes a **list-price equivalent** from published per-token rates and the column is labelled
as such. $0 is a consequence of the tier, not an engineering achievement, and the README says so.

The per-token rates are `LLM_LIST_PRICES_PER_MTOK` in `.env` ($ per million input / output
tokens). Both committed eval rows (2026-12-13 and 2026-12-18) used: `openai/gpt-oss-120b`
0.33 / 0.71, `openai/gpt-oss-20b` 0.17 / 0.36, `qwen/qwen3.8-27b` 0.80 / 4.00. Re-check the
provider's pricing page before reusing them; a change in rates is a change in the column.