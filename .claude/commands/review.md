---
description: Pre-merge review of the current branch against CLAUDE.md's watch list
argument-hint: "[base branch, default main]"
---

Review the current branch against the base branch `$ARGUMENTS` (use `main` if that is empty)
before it is merged. Read the full diff
(`git diff <base>...HEAD` plus uncommitted changes) and CLAUDE.md first. Report findings as a list,
most severe first, each with `file:line`, what is wrong, and the concrete failure it would cause.
Say "none found" for a check that came up clean — do not skip checks silently.

## Mechanical checks (run them, quote the output)

1. **Provider SDKs outside `llm/`** — `git grep -nE "^\s*(import|from) (groq|openai|google\.generativeai|google\.genai|anthropic)\b" -- src ':!src/papertrail/llm'`
   Must be empty. Also look for direct `httpx`/`requests` calls to a provider URL.
2. **Framework types in `domain/`** — `git grep -nE "^\s*(import|from) (langchain|langgraph|neo4j|httpx|fastapi)" -- src/papertrail/domain`
   Must be empty (the import-lint test enforces this; do not weaken it).
3. **Hardcoded model names** — `git grep -nE "gpt-oss|qwen|llama|gemini|mixtral" -- src tests ':!src/papertrail/config.py'`
   Model IDs come only from `config.py` env vars.
4. **Silenced checks** — `git grep -nE "type: ?ignore|noqa|pytest\.mark\.skip\b" -- src tests` on lines the diff added.
5. **Leftovers** — `git grep -nE "TODO|FIXME|XXX" -- src tests` on lines the diff added; new modules without a docstring.
6. **Secrets** — no key, token or password value in the diff, a test, a log line or a fixture.
7. Run `make check` and `make test`; paste the summary lines.

## Judgement checks (read the code)

8. **Over-mocked tests** — for each new or changed test ask "what bug would this fail to catch?".
   A test that asserts only that a mock was called, or that mocks the unit under test, is a finding.
   Integration tests assert persisted rows, not HTTP status codes.
9. **Unbounded loops** — every loop, retry and recursion has a counter or cap that lives in code
   (from `config.py`), not in a comment or a prompt. Check the no-progress guard on agent loops.
10. **Magic numbers** — thresholds, limits, timeouts and token sizes belong in `config.py`.
11. **Over-abstraction** — a base class, registry or factory with fewer than three real
    implementations is a finding (YAGNI).
12. **LLM boundaries** — every LLM call goes through `llm/client.py` and the budget check, and
    returns a Pydantic model via `llm/structured.py`. No ad-hoc JSON parsing. Empty completions
    raise, never fall through as a default.
13. **Rate limits** — on 429 the code waits (honours `retry-after`) rather than retrying into the
    limit and burning quota.
14. **Made-up numbers** — any metric, token count, cost or latency in code comments, docs, the
    README or the commit message must trace to a run. Flag every one that does not.
15. **Zero cost** — nothing added that needs a paid account, a card on file, a hosted embedding or
    reranker API, GPU, or `min-instances >= 1`.
16. **Scope** — changes outside the phase's blast radius; a decision that needs an ADR but has none.

End with a one-line verdict: ready to merge, or the findings that block it.
