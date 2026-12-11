"""Build ``evals/dataset.jsonl`` from the owner-reviewed sheets (P5 step 2).

    uv run python -m scripts.build_gold            # write the dataset, validate it
    uv run python -m scripts.build_gold --check    # validate only, write nothing

Inputs, all under ``docs/reviews/``:

- ``gold_drafts.jsonl`` + ``gold_review.csv``: model drafts and the owner's verdict on each.
  ``keep`` and ``edit`` rows become ``llm_draft_reviewed`` items with the owner's wording; gold
  claims are the draft's seed claims.
- ``gold_owner_items.csv``: the owner's paraphrase items and in-domain traps (correction #10).
  A paraphrase takes its gold claims, key points and topic from the reviewed item it rewords.
- ``gold_claude_items.jsonl`` + ``gold_claude_review.csv``: conflict and out-of-domain items
  written by Claude Code, each approved by the owner.

The smoke slice (correction #15) is chosen by rule, not by hand: per slice, items are taken
round-robin across topics in id order, ``SMOKE_PER_SLICE`` of them, and the rotation carries
on from one slice to the next so the smoke slice covers every topic. Every gold claim must be
an active claim in the graph. Freezing is the owner's call and is not done here.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from neo4j import AsyncGraphDatabase

from papertrail.config import get_settings
from papertrail.domain.evals import GoldItem, Slice, validate_dataset

REVIEWS = Path("docs/reviews")
KEEP = {"keep", "edit"}
SMOKE_PER_SLICE: dict[Slice, int] = {
    "direct": 2,
    "multi_hop": 1,
    "conflict": 2,
    "paraphrase": 2,
    "unanswerable": 3,
}


def _csv(name: str) -> list[dict[str, str]]:
    with (REVIEWS / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _jsonl(name: str) -> list[dict[str, Any]]:
    lines = (REVIEWS / name).read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def _points(cell: str) -> tuple[str, ...]:
    return tuple(p.strip() for p in cell.split("|") if p.strip())


def reviewed_drafts() -> dict[str, dict[str, Any]]:
    drafts = {d["draft_id"]: d for d in _jsonl("gold_drafts.jsonl")}
    out: dict[str, dict[str, Any]] = {}
    for row in _csv("gold_review.csv"):
        if row["verdict"].strip() not in KEEP:
            continue
        d = drafts[row["draft_id"]]
        out[row["draft_id"]] = {
            "id": row["draft_id"].removeprefix("draft-"),
            "slice": d["slice"],
            "question": row["question"].strip(),
            "topic": d["topic"],
            "gold_claims": d["gold_claims"],
            "key_points": _points(row["key_points"]),
            "author": "llm_draft_reviewed",
        }
    return out


def owner_items(drafts: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    n: dict[str, int] = defaultdict(int)
    for row in _csv("gold_owner_items.csv"):
        slice_ = row["slice"].strip()
        n[slice_] += 1
        item: dict[str, Any] = {
            "slice": slice_,
            "question": row["question"].strip(),
            "topic": row["topic"].strip() or None,
            "author": "owner",
        }
        if slice_ == "paraphrase":
            source = drafts[row["based_on"].strip()]  # KeyError: based on a rejected draft
            item |= {
                "id": f"paraphrase-{n[slice_]:02d}",
                "topic": source["topic"],
                "gold_claims": source["gold_claims"],
                "key_points": source["key_points"],
            }
        else:
            item["id"] = f"trap-{n[slice_]:02d}"
        out.append(item)
    return out


def claude_items() -> list[dict[str, Any]]:
    approved = {r["item_id"] for r in _csv("gold_claude_review.csv") if r["verdict"] in KEEP}
    return [i for i in _jsonl("gold_claude_items.jsonl") if i["id"] in approved]


def mark_smoke(items: list[dict[str, Any]]) -> None:
    by_slice: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for i in sorted(items, key=lambda i: i["id"]):
        by_slice[i["slice"]].append(i)
    start = 0  # topic rotation carries across slices, so the smoke slice covers all topics
    for slice_, want in SMOKE_PER_SLICE.items():
        by_topic: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for i in by_slice[slice_]:
            by_topic[i.get("topic") or ""].append(i)
        queues = [by_topic[t] for t in sorted(by_topic)]
        if queues:
            k = start % len(queues)
            queues = queues[k:] + queues[:k]
        start += want
        picked = 0
        while picked < want and any(queues):
            for q in queues:
                if q and picked < want:
                    q.pop(0)["smoke"] = True
                    picked += 1


async def inactive_hashes(hashes: Iterable[str]) -> set[str]:
    s = get_settings()
    driver = AsyncGraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
    try:
        async with driver.session(database=s.neo4j_database, default_access_mode="READ") as ses:
            result = await ses.run(
                "MATCH (c:Claim {status: 'active'}) WHERE c.content_hash IN $h "
                "RETURN c.content_hash AS h",
                h=sorted(set(hashes)),
            )
            found = {r["h"] async for r in result}
    finally:
        await driver.close()
    return set(hashes) - found


def build() -> list[GoldItem]:
    drafts = reviewed_drafts()
    raw = list(drafts.values()) + owner_items(drafts) + claude_items()
    mark_smoke(raw)
    order = {s: n for n, s in enumerate(SMOKE_PER_SLICE)}
    raw.sort(key=lambda i: (order[i["slice"]], i["id"]))
    return [GoldItem.model_validate(i) for i in raw]


async def main(check: bool) -> None:
    items = build()
    problems = validate_dataset(items)
    missing = await inactive_hashes(h for i in items for h in i.gold_set())
    problems += [f"gold claim not active in the graph: {h}" for h in sorted(missing)]
    counts: dict[tuple[str, str], int] = defaultdict(int)
    for i in items:
        counts[(i.slice, i.author)] += 1
    print(f"{len(items)} items, {sum(i.smoke for i in items)} smoke")
    for (slice_, author), n in sorted(counts.items()):
        print(f"  {slice_:12} {author:18} {n}")
    if problems:
        raise SystemExit("INVALID:\n  " + "\n  ".join(problems))
    print("valid: slice counts, smoke strata, every gold claim active")
    if not check:
        path = get_settings().eval_dataset_path
        path.write_text(
            "".join(i.model_dump_json(exclude_defaults=True) + "\n" for i in items),
            encoding="utf-8",
        )
        print(f"wrote {path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="validate only; write nothing")
    asyncio.run(main(parser.parse_args().check))
