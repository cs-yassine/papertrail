"""Draft DEV paraphrase questions for owner review (`make draft-dev-paraphrase`).

    uv run python -m scripts.draft_dev_paraphrase --dry-run   # pick and print seeds; no LLM call
    uv run python -m scripts.draft_dev_paraphrase             # one call per seed (20b, cached)

Writes ``docs/reviews/dev_paraphrase_drafts.jsonl`` and ``.md``. These are drafts: the owner
keeps, edits or rewrites about 10 into ``evals/dev_paraphrase.jsonl``, the tuning-only dev set.
The frozen gold set is read only to exclude its claims and papers. See
``papertrail.evals.dev_draft``. Every number printed comes from this run.
"""

from __future__ import annotations

import argparse
import asyncio
import json
from collections import Counter
from dataclasses import replace
from pathlib import Path

from neo4j import AsyncGraphDatabase

from papertrail.config import get_settings
from papertrail.domain.tasks import Task
from papertrail.evals.dev_draft import (
    DEV_DRAFT_PROMPT,
    DEV_DRAFT_PROMPT_VERSION,
    gold_exclusions,
    longest_shared_run,
    pick_dev_paraphrase,
)
from papertrail.evals.gold_draft import DraftRow, draft_all, load_seed_claims, status_counts
from papertrail.llm.callbacks import ListRecorder, LoggingRecorder, TeeRecorder
from papertrail.llm.router import default_runtime, model_for
from scripts.draft_gold import call_budget

OUT_JSONL = Path("docs/reviews/dev_paraphrase_drafts.jsonl")
OUT_MD = Path("docs/reviews/dev_paraphrase_drafts.md")


def render_md(rows: list[DraftRow], model: str) -> str:
    lines = [
        "# Dev paraphrase drafts for owner review",
        "",
        f"Drafted by `{model}` with prompt `{DEV_DRAFT_PROMPT_VERSION}` "
        "(`make draft-dev-paraphrase`). **Drafts, not dev items.** Keep, edit or rewrite about "
        "10 into `evals/dev_paraphrase.jsonl`. A good item asks what the claim says without "
        "its wording. These items are for tuning retrieval only; they are never gold items and "
        "never reported as a result. Seeds were picked in code from a fixed RNG seed, with "
        "every gold claim and every gold-paraphrase paper excluded.",
        "",
        "`copied run` = the longest run of consecutive words the question shares with its "
        "claim (lower is better; ≥ 3 breaks the prompt's rule).",
        "",
    ]
    for r in rows:
        lines += [f"## {r.draft_id} · {r.topic} · {r.status}", ""]
        if r.status == "drafted":
            run = longest_shared_run(r.question, r.seeds[0]["text"])
            lines += [f"**Q:** {r.question}", "", f"copied run: {run}", "", "Key points:"]
            lines += [f"- {k}" for k in r.key_points]
            lines.append("")
        elif r.error:
            lines += [f"Failed: `{r.error}`", ""]
        s = r.seeds[0]
        lines += [
            f"Claim `{s['content_hash'][:8]}` [{s['arxiv_id']}] *{s['title']}* ({s['section']}):",
            f"> {s['text']}",
            "",
        ]
    return "\n".join(lines)


async def main(dry_run: bool) -> None:
    s = get_settings()
    driver = AsyncGraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
    try:
        claims = await load_seed_claims(driver, s.neo4j_database)
    finally:
        await driver.close()
    with s.eval_dataset_path.open(encoding="utf-8") as f:
        gold = [json.loads(line) for line in f if line.strip()]
    hashes, papers = gold_exclusions(gold, {c.content_hash: c.arxiv_id for c in claims})
    seeds = pick_dev_paraphrase(
        claims,
        per_topic=s.dev_draft_per_topic,
        rng_seed=s.dev_draft_seed,
        exclude_hashes=hashes,
        exclude_papers=papers,
    )
    model = model_for(Task.GOLD_DRAFT, s)
    print(f"DEV PARAPHRASE DRAFT: {model} (no fallback) · {len(claims)} active claims with a topic")
    print(f"  excluded: {len(hashes)} gold claims, {len(papers)} gold-paraphrase papers")
    for topic, n in sorted(Counter(sd.topic for sd in seeds).items()):
        print(f"  {topic}: {n} seeds")
    if dry_run:
        for sd in seeds:
            print(f"  {sd.draft_id}: {sd.claims[0].arxiv_id}")
        return

    calls = ListRecorder()
    runtime = replace(default_runtime(), recorder=TeeRecorder((LoggingRecorder(), calls)))
    run = await draft_all(
        seeds,
        runtime,
        calls,
        call_budget(s),
        prompt=DEV_DRAFT_PROMPT,
        prompt_version=DEV_DRAFT_PROMPT_VERSION,
    )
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
            "Resume: make draft-dev-paraphrase (cached drafts cost nothing)"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="print the seeds; no LLM call")
    asyncio.run(main(parser.parse_args().dry_run))
