"""Draft direct and multi_hop questions for the gate's dev set (`make draft-dev-gate`).

    uv run python -m scripts.draft_dev_gate --dry-run   # pick and print seeds; no LLM call
    uv run python -m scripts.draft_dev_gate             # one call per seed (20b, cached)

Writes ``docs/reviews/dev_gate_drafts.jsonl`` and ``docs/reviews/dev_gate_review.csv``. The owner
fills ``verdict`` (keep, edit or reject) in the CSV, and may change the question or key points;
only kept items enter the tuning-only dev set. An existing CSV is never overwritten, because it
may hold the owner's verdicts. Seeds never use a gold claim, a claim of the dev paraphrase set or
the seed of an earlier gold draft. Every number printed comes from this run.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
from collections.abc import Iterable, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

from neo4j import AsyncGraphDatabase

from papertrail.config import get_settings
from papertrail.domain.tasks import Task
from papertrail.evals.dev_draft import gold_exclusions, longest_shared_run
from papertrail.evals.gold_draft import (
    DraftRow,
    draft_all,
    load_seed_claims,
    pick_seeds,
    status_counts,
)
from papertrail.llm.callbacks import ListRecorder, LoggingRecorder, TeeRecorder
from papertrail.llm.router import default_runtime, model_for
from scripts.draft_gold import OUT_JSONL as GOLD_DRAFTS
from scripts.draft_gold import call_budget

OUT_JSONL = Path("docs/reviews/dev_gate_drafts.jsonl")
OUT_CSV = Path("docs/reviews/dev_gate_review.csv")
FIELDS = (
    "draft_id",
    "slice",
    "topic",
    "verdict",
    "question",
    "key_points",
    "note",
    "copied_run",
    "claim_1",
    "claim_2",
)


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def excluded_claims(items: Iterable[dict[str, Any]]) -> frozenset[str]:
    """Every claim a gold item, a dev item or an earlier draft already uses."""
    hashes, _ = gold_exclusions(items, {})
    return hashes


def review_rows(rows: Sequence[DraftRow]) -> list[dict[str, str]]:
    """One CSV row per usable draft, its claims beside the question; ``verdict`` stays empty."""
    out = []
    for r in rows:
        if r.status != "drafted":
            continue
        claims = [f"[{s['arxiv_id']}] {s['text']}" for s in r.seeds]
        out.append(
            {
                "draft_id": r.draft_id,
                "slice": r.slice,
                "topic": r.topic,
                "verdict": "",
                "question": r.question,
                "key_points": " | ".join(r.key_points),
                "note": "",
                "copied_run": str(max(longest_shared_run(r.question, s["text"]) for s in r.seeds)),
                "claim_1": claims[0],
                "claim_2": claims[1] if len(claims) > 1 else "",
            }
        )
    return out


def write_review(path: Path, rows: Sequence[dict[str, str]]) -> bool:
    """Write the review sheet, or return False and leave an existing one untouched."""
    if path.exists():
        return False
    with path.open("w", encoding="utf-8-sig", newline="") as f:  # the BOM is for Excel
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    return True


async def main(dry_run: bool) -> None:
    s = get_settings()
    driver = AsyncGraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
    try:
        claims = await load_seed_claims(driver, s.neo4j_database)
    finally:
        await driver.close()
    used = [s.eval_dataset_path, s.dev_paraphrase_path, GOLD_DRAFTS]
    exclude = excluded_claims(item for path in used for item in read_jsonl(path))
    seeds = pick_seeds(
        claims,
        direct_per_topic=s.dev_gate_direct_per_topic,
        multi_hop_per_topic=s.dev_gate_multi_hop_per_topic,
        max_concept_papers=s.gold_draft_max_concept_papers,
        rng_seed=s.dev_gate_seed,
        exclude=exclude,
    )
    print(f"DEV GATE DRAFT: {model_for(Task.GOLD_DRAFT, s)} · {len(exclude)} claims excluded")
    for sd in seeds:
        print(f"  {sd.slice:9} {sd.topic}: " + " | ".join(c.arxiv_id for c in sd.claims))
    if dry_run:
        return

    calls = ListRecorder()
    runtime = replace(default_runtime(), recorder=TeeRecorder((LoggingRecorder(), calls)))
    run = await draft_all(seeds, runtime, calls, call_budget(s))
    OUT_JSONL.write_text(
        "".join(json.dumps(r.model_dump(), ensure_ascii=False) + "\n" for r in run.rows),
        encoding="utf-8",
    )
    live = [c for c in calls.calls if not c.cached]
    print("\nThis run:")
    print(f"  drafts: {dict(status_counts(run.rows)) or '-'}")
    print(f"  LLM calls: {len(calls.calls)} ({len(live)} live)")
    print(f"  served by: {sorted({c.served_by for c in calls.calls}) or '-'}")
    if run.quota_stop is not None:
        print(
            f"\nQuota stop: {run.quota_stop}. {run.not_reached} seeds not drafted; no review "
            "sheet yet. Resume: make draft-dev-gate (cached drafts cost nothing)"
        )
        return
    wrote = write_review(OUT_CSV, review_rows(run.rows))
    print(f"  {'wrote' if wrote else 'kept the existing'} {OUT_CSV}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="print the seeds; no LLM call")
    asyncio.run(main(parser.parse_args().dry_run))
