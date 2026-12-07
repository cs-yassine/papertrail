"""The spike's go/no-go numbers: each metric's definition, pinned before labelling."""

from __future__ import annotations

import pytest
from scripts.spike_metrics import LabelSheetError, compute, parse_rows, render


def rec(
    anchor: str, rank: int, neighbour: str, score: float, role: str = "", label: str = ""
) -> dict[str, str]:
    return {
        "anchor_id": anchor,
        "role": role,
        "rank": str(rank),
        "neighbour_id": neighbour,
        "score": f"{score:.3f}",
        "label": label,
    }


SHEET = [
    # A: counterpart, its partner B::0 contradicts it at rank 2.
    rec("A::0", 1, "X::0", 0.85, "counterpart", "NEITHER"),
    rec("A::0", 2, "B::0", 0.80, "counterpart", "CONTRADICTS"),
    # B::0: counterpart, finds A::0 too -> the same pair from the other side counts once.
    rec("B::0", 1, "A::0", 0.80, "counterpart", "CONTRADICTS"),
    # C: counterpart whose partner is NOT in its own top-5, but C appears in D's top-5.
    rec("C::0", 1, "X::1", 0.77, "counterpart", "SUPPORTS"),
    # D: control with a CONTRADICTS row pointing at C -> symmetric hit for C, control FP.
    rec("D::0", 4, "C::0", 0.62, "control", "contradicts"),  # case-insensitive label
    # Unlabelled claim rows are ignored.
    rec("E::0", 1, "A::0", 0.90),
]


def test_metrics_follow_the_fixed_definitions() -> None:
    m = compute(parse_rows(SHEET))

    assert (m.counterparts, m.controls) == (3, 1)
    assert m.recall_one_way == 2  # A, B (C's counterpart is not in C's own top-5)
    assert m.recall_symmetric == 3  # + C, found from D's side
    assert m.distinct_contradicts_pairs == 2  # {A,B} once, {D,C}
    assert m.best_rank_counts == {1: 1, 2: 1}  # B at rank 1, A at rank 2
    assert m.lowest_contradicts_cosine == pytest.approx(0.62)
    assert m.controls_with_contradicts == 1
    assert "2 of 3 counterpart anchors" in render(m)


def test_no_contradictions_reports_without_crashing() -> None:
    m = compute(parse_rows([rec("A::0", 1, "B::0", 0.8, "counterpart", "NEITHER")]))
    assert (m.recall_one_way, m.distinct_contradicts_pairs) == (0, 0)
    assert m.lowest_contradicts_cosine is None
    assert "Lowest cosine of a CONTRADICTS row: n/a" in render(m)


@pytest.mark.parametrize(
    ("bad", "message"),
    [
        (rec("A::0", 1, "B::0", 0.8, "", "CONTRADICTS"), "label without a role"),
        (rec("A::0", 1, "B::0", 0.8, "anchor", "CONTRADICTS"), "role 'anchor'"),
        (rec("A::0", 1, "B::0", 0.8, "control", ""), "label ''"),
        (rec("A::0", 1, "B::0", 0.8, "control", "MAYBE"), "label 'MAYBE'"),
    ],
)
def test_inconsistent_rows_are_refused_not_skipped(bad: dict[str, str], message: str) -> None:
    with pytest.raises(LabelSheetError, match=message):
        parse_rows([bad])


def test_an_anchor_cannot_be_both_counterpart_and_control() -> None:
    sheet = [
        rec("A::0", 1, "B::0", 0.8, "counterpart", "NEITHER"),
        rec("A::0", 2, "C::0", 0.7, "control", "NEITHER"),
    ]
    with pytest.raises(LabelSheetError, match="mix roles"):
        parse_rows(sheet)
