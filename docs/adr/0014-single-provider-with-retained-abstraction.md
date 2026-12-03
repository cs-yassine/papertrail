# ADR-0014: Single provider, fallback to a second Groq model, abstraction retained

**Status:** accepted
**Date:** 2026-12-03
**Phase:** P1

## Context
The spec's fallback design assumed two providers (Groq + Gemini). Gemini's free tier is
unavailable without billing (`docs/costs.md`, 2026-09-24), so every model the system can call is
on Groq. The 2026-12-03 console re-read shows each routed model with its own 30 RPM / 1K RPD /
8K TPM / 200K TPD bucket, and Groq's public docs list `qwen/qwen3.8-27b` as a **Preview** model.

## Decision
`RunnableWithFallbacks` spans **models on the same provider**: a task may fall back from
`gpt-oss-20b` to `qwen/qwen3.8-27b` (MODEL_FALLBACK), enabled per task in `config.py`
(ADJUDICATE yes, EXTRACTION never). `served_by` / `adjudicated_by` record which model answered.
The router keeps the provider seam and is unit-tested against a `FakeChatModel`, but no second
provider is wired or added speculatively.

## Consequences
- **Protects against:** one model's bucket running out (separate per-model quotas) and one model
  being deprecated or returning empty output.
- **Does not protect against:** a Groq outage, a Groq account or key problem, or Groq changing
  its free tier — every fallback fails together. Fallback also buys no extra TPM for EXTRACTION,
  which is pinned and waits instead.
- **Preview risk:** MODEL_FALLBACK and MODEL_JUDGE are the same Preview model, which Groq says
  "may be discontinued at short notice" (the Qwen line already changed once: `qwen3.6-27b` shut
  down 2026-09-14). If it goes, both the fallback and the eval judge go; re-pinning the judge
  breaks comparability with earlier eval runs.
- The second-provider seam is **proven by unit tests, not exercised live**. A real second
  provider (candidates in `docs/costs.md`) is added only when a measurement shows Groq alone
  cannot build the corpus.
- The README's limitations section states this plainly.
