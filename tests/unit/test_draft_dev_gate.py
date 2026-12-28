"""Dev gate drafting: no seed may reuse a claim the gold or dev sets hold, and a re-run must never
overwrite the owner's verdicts.

What these do not catch: whether a draft is a good question. That is the owner's review.
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from scripts.draft_dev_gate import excluded_claims, review_rows, write_review

from papertrail.evals.gold_draft import DraftRow, pick_seeds
from tests.unit.test_gold_draft import claim


def _row(status: str, **kw: Any) -> DraftRow:
    seeds = [{"arxiv_id": "p1", "text": "Longer chains help."}, {"arxiv_id": "p2", "text": "B."}]
    base: dict[str, Any] = {
        "draft_id": f"d-{status}",
        "slice": "multi_hop",
        "topic": "t1",
        "status": status,
        "gold_claims": ["a", "b"],
        "seeds": seeds,
    }
    return DraftRow(**(base | kw))


def test_exclusions_cover_gold_claims_conflict_sides_and_earlier_drafts() -> None:
    items: list[dict[str, Any]] = [
        {"slice": "direct", "gold_claims": ["g"]},
        {"slice": "conflict", "gold_claims": [], "sides": {"x": ["s1"], "y": ["s2"]}},
        {"slice": "multi_hop", "gold_claims": ["d1", "d2"], "status": "drafted"},
    ]
    assert excluded_claims(items) == {"g", "s1", "s2", "d1", "d2"}


def test_no_seed_uses_an_excluded_claim_in_either_slice() -> None:
    claims = [claim(f"c{i}", f"p{i}", concepts=("rare",)) for i in range(6)]

    def picked(exclude: frozenset[str]) -> set[str]:
        seeds = pick_seeds(
            claims,
            direct_per_topic=2,
            multi_hop_per_topic=2,
            max_concept_papers=6,
            rng_seed=0,
            exclude=exclude,
        )
        assert {s.slice for s in seeds} == {"direct", "multi_hop"}
        return {c.content_hash for s in seeds for c in s.claims}

    barred = frozenset({"c0", "c1"})
    assert picked(frozenset()) & barred  # they would be picked otherwise
    assert not picked(barred) & barred


def test_only_usable_drafts_reach_the_sheet_with_an_empty_verdict() -> None:
    drafted = _row("drafted", question="Do longer chains help?", key_points=["Yes.", "More."])
    rows = review_rows([drafted, _row("unusable"), _row("failed", error="X")])
    assert [r["draft_id"] for r in rows] == ["d-drafted"]
    assert rows[0]["verdict"] == "" and rows[0]["key_points"] == "Yes. | More."
    assert rows[0]["claim_2"] == "[p2] B." and rows[0]["copied_run"] == "3"


def test_an_existing_review_sheet_is_never_overwritten(tmp_path: Path) -> None:
    path = tmp_path / "review.csv"
    rows = review_rows([_row("drafted", question="Q?", key_points=["K"])])
    assert write_review(path, rows)
    labelled = path.read_text(encoding="utf-8-sig").replace("t1,,", "t1,keep,")
    path.write_text(labelled, encoding="utf-8-sig")
    assert not write_review(path, rows)
    with path.open(encoding="utf-8-sig", newline="") as f:
        assert [r["verdict"] for r in csv.DictReader(f)] == ["keep"]
