"""Live token audit for SYNTHESIZE (`make audit-synthesis`), before the first eval row.

Runs the real baseline and v0.5 answerers (the same builder, prompts, budgets and runtime the
eval uses) on ``QUESTIONS`` against the local graph, one SYNTHESIZE call per answer, and prints
per system: input, output and reasoning tokens (p50/p95/max), empty replies, parse failures,
system errors, and a recommended ``max_tokens`` = p95(output, reasoning included) x
LLM_AUDIT_SAFETY_FACTOR, plus the projected tokens for one 40-item row.

The questions are deliberately NOT gold items: an audit on gold questions would put their exact
prompts in the cache, and the eval run would then replay them instead of measuring them.
Responses are cached, so re-running this costs nothing.
"""

from __future__ import annotations

import asyncio
import io
import math
import sys
from collections.abc import Sequence

from neo4j import AsyncGraphDatabase

from papertrail.config import get_settings
from papertrail.domain.evals import GOLD_SLICE_COUNTS
from papertrail.domain.tasks import Task
from papertrail.evals.run import build_system, eval_runtime, load_dataset
from papertrail.llm.callbacks import CallRecord
from papertrail.llm.router import default_runtime, model_for

QUESTIONS = (
    "Is long context making RAG obsolete?",
    "Can we trust chain-of-thought explanations from language models?",
    "Do language models suddenly gain new skills at scale?",
    "How should retrieved passages be ordered for a long-context model?",
    "Does training against a chain-of-thought monitor make models hide their reasoning?",
)
SYSTEMS = ("baseline", "v05")


def _pct(values: Sequence[int], q: float) -> int:
    ordered = sorted(values)
    return ordered[max(math.ceil(q * len(ordered)) - 1, 0)] if ordered else 0


async def main() -> None:
    s = get_settings()
    gold = {i.question.strip().lower() for i in load_dataset(s.eval_dataset_path)}
    leaked = [q for q in QUESTIONS if q.strip().lower() in gold]
    if leaked:
        raise SystemExit(f"audit questions must not be gold items: {leaked}")
    print(
        f"SYNTHESIZE: {model_for(Task.SYNTHESIZE, s)} · max_tokens "
        f"{s.llm_max_tokens[Task.SYNTHESIZE]} · reasoning_effort "
        f"{s.llm_reasoning_effort[Task.SYNTHESIZE]}"
    )
    print(
        "| system | answers | calls (repairs) | cached | p50 in | p95 in | p50 out | p95 out | "
        "max out | p95 reasoning | errors | rec. max_tokens | tokens per 40-item row |"
    )
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    row_items = sum(GOLD_SLICE_COUNTS.values())
    driver = AsyncGraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
    try:
        for name in SYSTEMS:
            runtime, calls = eval_runtime(default_runtime())
            system = build_system(name, s, driver, runtime, calls)
            errors: list[str] = []
            for q in QUESTIONS:
                answer = await system.answer(q)
                if answer.error:
                    errors.append(answer.error)
                print(f"  {name}: {q[:50]}... {answer.confidence or answer.error}", file=sys.stderr)
            made: list[CallRecord] = [c for c in calls.calls if c.task == Task.SYNTHESIZE]
            inp = [c.usage.input_tokens for c in made]
            out = [c.usage.output_tokens for c in made]
            reasoning = [c.usage.reasoning_tokens for c in made]
            repairs = sum(c.prompt_version.endswith("+repair") for c in made)
            cached = sum(c.cached for c in made)
            rec = int(math.ceil(_pct(out, 0.95) * s.llm_audit_safety_factor / 100) * 100)
            per_answer = (sum(inp) + sum(out)) / max(len(QUESTIONS), 1)
            print(
                f"| {name} | {len(QUESTIONS)} | {len(made)} ({repairs}) | {cached} | "
                f"{_pct(inp, 0.5)} | {_pct(inp, 0.95)} | {_pct(out, 0.5)} | {_pct(out, 0.95)} | "
                f"{max(out, default=0)} | {_pct(reasoning, 0.95)} | {len(errors)} | {rec} | "
                f"{per_answer * row_items:.0f} |"
            )
            for e in errors:
                print(f"- {name}: {e}")
    finally:
        await driver.close()
    print(f"\nDaily bucket per model (TPD): {s.ratelimit_tpd}. The judge runs on its own bucket.")


if __name__ == "__main__":
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    asyncio.run(main())
