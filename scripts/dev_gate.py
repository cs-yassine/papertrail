"""Assemble the gate's dev set and fetch the cards the owner labels (`make dev-gate`).

    uv run python -m scripts.dev_gate            # what is ready; writes the set when complete
    uv run python -m scripts.dev_gate --cards    # + retrieve cards (one 20b REWRITE per question)

Reads ``evals/dev_paraphrase.jsonl``, ``evals/dev_conflict_guard.jsonl`` and the review sheets.
``evals/dev_gate.jsonl`` is written only when all 36 items are ready and none is a gold question.
Cards go to ``docs/reviews/dev_gate_cards.jsonl`` for `make workbench`. They come from the real
retriever, before any gate. A question that already has cards keeps them, so labels stay valid.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
from collections.abc import Sequence
from pathlib import Path

from neo4j import AsyncGraphDatabase

from papertrail.config import Settings, get_settings
from papertrail.domain.failures import QuotaExhaustedError
from papertrail.evals.dev_gate import (
    KIND_COUNTS,
    CardSet,
    DevGateItem,
    GateCard,
    assemble,
    problems,
)
from papertrail.evals.run import eval_runtime
from papertrail.llm.router import default_runtime
from papertrail.retrieval.hybrid import retriever_from_settings
from papertrail.review.gate_cards import CARDS, load_cards
from scripts.draft_dev_gate import OUT_CSV as REVIEW
from scripts.draft_dev_gate import OUT_JSONL as DRAFTS
from scripts.draft_dev_gate import read_jsonl

UNANSWERABLE = Path("docs/reviews/dev_gate_unanswerable.csv")


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def to_fetch(items: Sequence[DevGateItem], have: dict[str, CardSet]) -> list[DevGateItem]:
    """Items with no cards yet, or whose question was reworded since."""
    return [i for i in items if i.id not in have or have[i.id].question != i.question]


async def fetch(items: Sequence[DevGateItem], have: dict[str, CardSet], s: Settings) -> None:
    runtime, calls = eval_runtime(default_runtime())
    driver = AsyncGraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
    try:
        retriever = retriever_from_settings(s, driver, runtime)
        for item in to_fetch(items, have):
            docs = await retriever.ainvoke(item.question)
            cards = tuple(
                GateCard(
                    content_hash=d.metadata["content_hash"],
                    text=d.page_content,
                    paper_title=d.metadata["paper_title"],
                    year=d.metadata["year"],
                )
                for d in docs
            )
            query = docs[0].metadata["rewritten_query"] if docs else None
            have[item.id] = CardSet(
                item_id=item.id, question=item.question, rewritten_query=query, cards=cards
            )
    except QuotaExhaustedError as exc:
        print(f"Quota stop: {exc}. Resume: make dev-gate CARDS=1 (nothing is spent twice)")
    finally:
        await driver.close()
    keep = [have[i.id] for i in items if i.id in have]
    CARDS.write_text("".join(c.model_dump_json() + "\n" for c in keep), encoding="utf-8")
    live = sum(not c.cached for c in calls.calls)
    print(f"cards: {len(keep)} of {len(items)} questions · {live} live calls · wrote {CARDS}")


async def main(cards: bool) -> None:
    s = get_settings()
    items = assemble(
        read_jsonl(s.dev_paraphrase_path),
        read_jsonl(s.dev_guard_path),
        read_csv(REVIEW),
        read_jsonl(DRAFTS),
        read_csv(UNANSWERABLE),
    )
    found = problems(items, [g["question"] for g in read_jsonl(s.eval_dataset_path)])
    if found:
        print(f"{len(items)} of {sum(KIND_COUNTS.values())} items ready. Not written yet:")
        for p in found:
            print(f"  - {p}")
    else:
        lines = [json.dumps(i.model_dump(mode="json"), ensure_ascii=False) for i in items]
        s.dev_gate_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"wrote {s.dev_gate_path} ({len(items)} items)")
    if cards:
        await fetch(items, load_cards(), s)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cards", action="store_true", help="retrieve cards for labelling")
    asyncio.run(main(parser.parse_args().cards))
