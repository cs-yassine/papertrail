"""Scores the Phase 0.5 contradiction spike from the owner's hand labels.

Reads ``docs/spike-labels.csv`` (generated with every claim's top-5 cross-paper neighbours;
the owner fills ``role`` and ``label``) and prints the numbers the go/no-go thresholds in
``docs/spike-contradictions.md`` are judged on. It reports only: the owner compares the numbers
with the thresholds and writes the verdict.

Metrics (definitions fixed here, before labelling):
- **recall, one-way**: counterpart anchors with a CONTRADICTS row in their *own* top-5.
- **recall, symmetric union**: also counts an anchor if it appears as the neighbour on a
  CONTRADICTS row of another labelled anchor. That is what a candidate generator taking the
  union of both directions would find, limited to rows that were labelled.
- **distinct CONTRADICTS pairs**: unordered claim pairs labelled CONTRADICTS on any anchor's
  rows (controls included); a pair labelled from both sides counts once.
- **rank distribution**: for each one-way hit, the best (lowest) rank of a CONTRADICTS row.
- **lowest cosine** of any CONTRADICTS row: the evidence for ``LINK_MIN_SIM``.
- **controls**: control anchors with at least one CONTRADICTS row (false-positive feel).
"""

from __future__ import annotations

import argparse
import csv
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, cast

Role = Literal["counterpart", "control"]
Label = Literal["CONTRADICTS", "SUPPORTS", "NEITHER"]
ROLES: frozenset[str] = frozenset({"counterpart", "control"})
LABELS: frozenset[str] = frozenset({"CONTRADICTS", "SUPPORTS", "NEITHER"})
DEFAULT_LABELS = Path("docs/spike-labels.csv")


class LabelSheetError(ValueError):
    """The labels sheet is inconsistent; the message names every offending row."""


@dataclass(frozen=True)
class Row:
    anchor_id: str
    role: Role
    rank: int
    neighbour_id: str
    score: float
    label: Label


@dataclass(frozen=True)
class SpikeMetrics:
    counterparts: int
    controls: int
    recall_one_way: int
    recall_symmetric: int
    distinct_contradicts_pairs: int
    best_rank_counts: dict[int, int]
    lowest_contradicts_cosine: float | None
    controls_with_contradicts: int
    label_counts: dict[str, int]


def parse_rows(records: Iterable[dict[str, str]]) -> list[Row]:
    """Keep the anchor rows (``role`` set) and check them; unlabelled claims are skipped."""
    rows: list[Row] = []
    errors: list[str] = []
    for line, rec in enumerate(records, start=2):  # line 1 is the header
        role, label = rec["role"].strip(), rec["label"].strip().upper()
        where = f"line {line} ({rec['anchor_id']} -> {rec['neighbour_id']})"
        if not role:
            if label:
                errors.append(f"{where}: label without a role")
            continue
        if role not in ROLES:
            errors.append(f"{where}: role {role!r} is not one of {sorted(ROLES)}")
            continue
        if label not in LABELS:
            errors.append(f"{where}: label {label!r} is not one of {sorted(LABELS)}")
            continue
        rows.append(
            Row(
                anchor_id=rec["anchor_id"],
                role=cast(Role, role),
                rank=int(rec["rank"]),
                neighbour_id=rec["neighbour_id"],
                score=float(rec["score"]),
                label=cast(Label, label),
            )
        )
    roles: dict[str, set[str]] = {}
    for row in rows:
        roles.setdefault(row.anchor_id, set()).add(row.role)
    errors += [f"{a}: rows mix roles {sorted(r)}" for a, r in roles.items() if len(r) > 1]
    if errors:
        raise LabelSheetError("\n".join(errors))
    return rows


def compute(rows: Sequence[Row]) -> SpikeMetrics:
    role_of = {row.anchor_id: row.role for row in rows}
    counterparts = {a for a, r in role_of.items() if r == "counterpart"}
    controls = {a for a, r in role_of.items() if r == "control"}
    contradicts = [row for row in rows if row.label == "CONTRADICTS"]

    best_rank: dict[str, int] = {}
    for row in contradicts:
        if row.anchor_id in counterparts:
            best_rank[row.anchor_id] = min(row.rank, best_rank.get(row.anchor_id, row.rank))
    reverse_hits = {row.neighbour_id for row in contradicts} & counterparts

    return SpikeMetrics(
        counterparts=len(counterparts),
        controls=len(controls),
        recall_one_way=len(best_rank),
        recall_symmetric=len(set(best_rank) | reverse_hits),
        distinct_contradicts_pairs=len(
            {frozenset((row.anchor_id, row.neighbour_id)) for row in contradicts}
        ),
        best_rank_counts=dict(sorted(Counter(best_rank.values()).items())),
        lowest_contradicts_cosine=min((row.score for row in contradicts), default=None),
        controls_with_contradicts=len({row.anchor_id for row in contradicts} & controls),
        label_counts=dict(Counter(row.label for row in rows)),
    )


def render(m: SpikeMetrics) -> str:
    cosine = "n/a" if m.lowest_contradicts_cosine is None else f"{m.lowest_contradicts_cosine:.3f}"
    ranks = ", ".join(f"rank {k}: {v}" for k, v in m.best_rank_counts.items()) or "none"
    labels = ", ".join(f"{k} {m.label_counts.get(k, 0)}" for k in sorted(LABELS))
    return "\n".join(
        [
            f"Anchors labelled: {m.counterparts} counterpart, {m.controls} control ({labels} rows)",
            f"Recall, one-way (the threshold's definition): {m.recall_one_way} of "
            f"{m.counterparts} counterpart anchors",
            f"Recall, symmetric union (evidence only): {m.recall_symmetric} of {m.counterparts}",
            f"Distinct real CONTRADICTS pairs: {m.distinct_contradicts_pairs}",
            f"Best rank of the counterpart, per one-way hit: {ranks}",
            f"Lowest cosine of a CONTRADICTS row: {cosine}",
            f"Controls with a CONTRADICTS row: {m.controls_with_contradicts} of {m.controls}",
            "",
            "Compare with the thresholds in docs/spike-contradictions.md; the verdict is the "
            "project owner's to write.",
        ]
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--labels", type=Path, default=DEFAULT_LABELS)
    args = parser.parse_args()
    with args.labels.open(encoding="utf-8", newline="") as f:
        rows = parse_rows(csv.DictReader(f))
    if not rows:
        raise SystemExit(f"no anchor rows in {args.labels}: set `role` and `label` first")
    print(render(compute(rows)))


if __name__ == "__main__":
    main()
