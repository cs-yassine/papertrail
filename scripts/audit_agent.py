"""Live token audit of the whole agent (`make audit-agent`): the source of its budget envelope.

Runs the real agent, with the eval's settings, on the non-gold questions of
``scripts/audit_synthesis.py`` and prints, per prompt: input, output and reasoning tokens, and
the envelope derived from them by the rule in docs/costs.md ("Agent envelope"). A prompt no
question triggered (a revision, say) is estimated from the prompt it extends and marked.
Paths, answers and critique reasons go to ``var/audit_agent.json`` for reading by eye.

Use ``MODEL_LARGE`` to audit on a cheaper model first. Responses are cached.
"""

from __future__ import annotations

import asyncio
import io
import json
import math
import sys
import uuid
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from neo4j import AsyncGraphDatabase

from papertrail import catalog
from papertrail.agent.harness import AgentHarness, AnswerEvent, StatusEvent
from papertrail.agent.nodes.deps import AgentDeps
from papertrail.agent.prompts.templates import (
    CRITIQUE_PROMPT_VERSION,
    GRADE_PROMPT_VERSION,
    REVISE_PROMPT_VERSION,
    SYNTH_PROMPT_VERSION,
)
from papertrail.agent.repo import SqliteQueryRepo
from papertrail.config import get_settings
from papertrail.evals.run import eval_runtime, load_dataset
from papertrail.llm.router import default_runtime
from papertrail.retrieval.hybrid import retriever_from_settings
from papertrail.retrieval.rewrite import REWRITE_PROMPT_VERSION
from scripts.audit_synthesis import QUESTIONS

OUT = Path("var/audit_agent.json")
# The calls of the longest path, in order, and what stands in for a prompt with no data.
LONGEST = (
    REWRITE_PROMPT_VERSION,
    GRADE_PROMPT_VERSION,
    GRADE_PROMPT_VERSION,
    SYNTH_PROMPT_VERSION,
    CRITIQUE_PROMPT_VERSION,
    REVISE_PROMPT_VERSION,
    CRITIQUE_PROMPT_VERSION,
)
STAND_IN = {REVISE_PROMPT_VERSION: (SYNTH_PROMPT_VERSION, CRITIQUE_PROMPT_VERSION)}
REPAIR_INPUT_FACTOR = 1.5  # docs/costs.md: room for repairs, which resend the whole prompt


def p95(values: Sequence[int]) -> int:
    ordered = sorted(values)
    return ordered[max(math.ceil(0.95 * len(ordered)) - 1, 0)] if ordered else 0


async def main() -> None:
    s = get_settings()
    gold = {i.question.strip().lower() for i in load_dataset(s.eval_dataset_path)}
    if leaked := [q for q in QUESTIONS if q.strip().lower() in gold]:
        raise SystemExit(f"audit questions must not be gold items: {leaked}")
    runtime, calls = eval_runtime(default_runtime())
    driver = AsyncGraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
    details: list[dict[str, Any]] = []
    try:
        deps = AgentDeps(
            runtime, retriever_from_settings(s, driver, runtime), catalog.load_topics(s.topics_path)
        )
        harness = AgentHarness(
            deps, SqliteQueryRepo(s.sqlite_path), deadline_s=s.eval_agent_deadline_s, strict=True
        )
        for q in QUESTIONS:
            events: list[StatusEvent | AnswerEvent] = []
            start = runtime.clock.now()
            got = await harness.run(q, uuid.uuid4().hex, on_event=events.append)
            path = [e.node for e in events if isinstance(e, StatusEvent)]
            st = got.state
            details.append(
                {
                    "question": q,
                    "path": path,
                    "seconds": round(runtime.clock.now() - start, 1),
                    "cards": len(st.cards),
                    "relevant": list(st.relevant),
                    "confidence": st.confidence,
                    "conflicted": got.is_conflicted,
                    "failure": got.failure,
                    "reasons": list(st.reasons),
                    "draft": st.draft.model_dump() if st.draft else None,
                    "answer": st.answer,
                }
            )
            print(f"- {q}\n    {' > '.join(path)} | {st.confidence} | {got.failure or 'ok'}")
    finally:
        await driver.close()
    OUT.write_text(json.dumps(details, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    columns = "prompt | model | calls (cached) | p95 in | max in | p95 out | max out | p95 reas."
    print(f"\n| {columns} | total |")
    print("|---|---|---|---|---|---|---|---|---|")
    sizes: dict[str, tuple[int, int]] = {}
    for version in dict.fromkeys(c.prompt_version for c in calls.calls):
        made = [c for c in calls.calls if c.prompt_version == version]
        inp = [c.usage.input_tokens for c in made]
        out = [c.usage.output_tokens for c in made]
        sizes[version] = (p95(inp), p95(out))
        cells = [
            version,
            ", ".join(sorted({c.served_by for c in made})),
            f"{len(made)} ({sum(c.cached for c in made)})",
            *map(str, (p95(inp), max(inp), p95(out), max(out))),
            str(p95([c.usage.reasoning_tokens for c in made])),
            str(sum(inp) + sum(out)),
        ]
        print(f"| {' | '.join(cells)} |")
    for version, parts in STAND_IN.items():
        if version not in sizes:
            known = [sizes.get(p, (0, 0)) for p in parts]
            sizes[version] = (sum(k[0] for k in known), max(k[1] for k in known))
            print(f"\n{version} never ran: estimated from {' + '.join(parts)}")
    path_sizes = [sizes.get(v, (0, 0)) for v in LONGEST]
    reserve = max(s.llm_max_tokens.values())
    escalated = int(reserve * s.llm_reasoning_escalation_factor)
    tokens_in = math.ceil(sum(i for i, _ in path_sizes) * REPAIR_INPUT_FACTOR)
    # Everything before the last call, one call that spent its whole reservation on reasoning,
    # and that call's escalation, which must still fit as a reservation.
    tokens_out = sum(o for _, o in path_sizes[:-1]) + reserve + escalated
    print(f"\nenvelope needed: {tokens_in} in / {tokens_out} out")
    print(f"configured:      {s.budget_max_input_tokens} in / {s.budget_max_output_tokens} out")
    live = [c for c in calls.calls if not c.cached]
    total = sum(c.usage.input_tokens + c.usage.output_tokens for c in calls.calls)
    print(f"tokens per question: {total // len(QUESTIONS)}")
    print(f"live calls: {len(live)} of {len(calls.calls)}")


if __name__ == "__main__":
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    asyncio.run(main())
