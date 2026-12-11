"""Draft direct and multi_hop gold items for the owner to review (`make draft-gold`).

    uv run python -m scripts.draft_gold --dry-run    # pick and print the seeds; no LLM call
    uv run python -m scripts.draft_gold              # one GOLD_DRAFT call per seed (live, cached)
    uv run python -m scripts.draft_gold --limit 5    # at most 5 seeds

Writes ``docs/reviews/gold_drafts.jsonl`` (one row per seed) and ``docs/reviews/gold_drafts.md``
(the same, for reading). These are drafts, not gold items: the owner keeps, edits or rejects
each one, and only kept items enter ``evals/dataset.jsonl``. See
``papertrail.evals.gold_draft`` for how seeds are picked. Every number printed comes from this
run.
"""

from __future__ import annotations

import argparse
import asyncio
import json
from collections import Counter
from dataclasses import replace
from pathlib import Path

from neo4j import AsyncGraphDatabase

from papertrail.config import Settings, get_settings
from papertrail.domain.budget import Budget
from papertrail.domain.tasks import Task
from papertrail.evals.gold_draft import (
    GOLD_DRAFT_PROMPT_VERSION,
    DraftRow,
    Seed,
    draft_all,
    load_seed_claims,
    pick_seeds,
    status_counts,
)
from papertrail.llm.callbacks import ListRecorder, LoggingRecorder, TeeRecorder
from papertrail.llm.router import default_runtime, model_for

OUT_JSONL = Path("docs/reviews/gold_drafts.jsonl")
OUT_MD = Path("docs/reviews/gold_drafts.md")


def call_budget(s: Settings) -> Budget:
    return Budget(
        max_input_tokens=s.gold_draft_max_input_tokens,
        max_output_tokens=s.gold_draft_max_output_tokens,
        max_llm_calls=s.gold_draft_max_llm_calls,
        max_cost_usd=s.gold_draft_max_cost_usd,
    )


def render_md(rows: list[DraftRow], model: str) -> str:
    lines = [
        "# Gold drafts for owner review",
        "",
        f"Drafted by `{model}` with prompt `{GOLD_DRAFT_PROMPT_VERSION}` "
        "(`make draft-gold`). These are **drafts**: keep, edit or reject each one. Only kept "
        "items enter `evals/dataset.jsonl`, as `llm_draft_reviewed`. Seeds were picked in code "
        "from a fixed RNG seed, not by the model.",
        "",
    ]
    for r in rows:
        lines += [f"## {r.draft_id} · {r.slice} · {r.topic} · {r.status}", ""]
        if r.status == "drafted":
            lines += [f"**Q:** {r.question}", "", "Key points:"]
            lines += [f"- {k}" for k in r.key_points]
            lines.append("")
        elif r.error:
            lines += [f"Failed: `{r.error}`", ""]
        lines.append("Seed claims:")
        for s in r.seeds:
            lines.append(f"- [{s['arxiv_id']}] *{s['title']}* ({s['section']}): {s['text']}")
        lines.append("")
    return "\n".join(lines)


def print_seeds(seeds: list[Seed]) -> None:
    by = Counter((s.slice, s.topic) for s in seeds)
    print("Seeds:")
    for (slice_, topic), n in sorted(by.items()):
        print(f"  {slice_:9} {topic}: {n}")


async def main(dry_run: bool, limit: int | None) -> None:
    s = get_settings()
    driver = AsyncGraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
    try:
        claims = await load_seed_claims(driver, s.neo4j_database)
    finally:
        await driver.close()
    seeds = pick_seeds(
        claims,
        direct_per_topic=s.gold_draft_direct_per_topic,
        multi_hop_per_topic=s.gold_draft_multi_hop_per_topic,
        max_concept_papers=s.gold_draft_max_concept_papers,
        rng_seed=s.gold_draft_seed,
    )
    if limit is not None:
        seeds = seeds[:limit]
    model = model_for(Task.GOLD_DRAFT, s)
    print(f"GOLD_DRAFT: {model} (no fallback) · {len(claims)} active claims with a topic")
    print_seeds(seeds)
    if dry_run:
        for seed in seeds:
            print(f"  {seed.draft_id}: " + " | ".join(c.arxiv_id for c in seed.claims))
        return

    calls = ListRecorder()
    runtime = replace(default_runtime(), recorder=TeeRecorder((LoggingRecorder(), calls)))
    run = await draft_all(seeds, runtime, calls, call_budget(s))

    OUT_JSONL.write_text(
        "".join(json.dumps(r.model_dump(), ensure_ascii=False) + "\n" for r in run.rows),
        encoding="utf-8",
    )
    OUT_MD.write_text(render_md(run.rows, model), encoding="utf-8")
    live = [c for c in calls.calls if not c.cached]
    tin = sum(c.usage.input_tokens for c in live)
    tout = sum(c.usage.output_tokens for c in live)
    print("\nThis run:")
    print(f"  drafts: {dict(status_counts(run.rows)) or '-'}")
    print(f"  LLM calls: {len(calls.calls)} ({len(live)} live), tokens {tin} in / {tout} out")
    print(f"  served by: {sorted({c.served_by for c in calls.calls}) or '-'}")
    print(f"  wrote {OUT_JSONL} and {OUT_MD}")
    if run.quota_stop is not None:
        print(
            f"\nQuota stop: {run.quota_stop}. {run.not_reached} seeds not drafted. "
            "Resume: make draft-gold (cached drafts cost nothing)"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="print the seeds; no LLM call")
    parser.add_argument("--limit", type=int, default=None, help="draft at most this many seeds")
    args = parser.parse_args()
    asyncio.run(main(args.dry_run, args.limit))
