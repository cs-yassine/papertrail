"""The tuning rule: false answers rule a setting out, small gains change nothing, and questions
retrieval failed are never held against the gate.

What these do not catch: a wrong label. The counts are only as good as docs/reviews/.
"""

from __future__ import annotations

import pytest

from papertrail.evals.dev_gate import CardSet, DevGateItem, GateCard, GateLabel
from papertrail.evals.tune_gate import (
    CardQuality,
    Group,
    Outcome,
    Tally,
    card_quality,
    group_of,
    ruled_out,
    select,
    similarity_cuts,
    tally,
)

GROUPS: dict[str, Group] = {"a1": "answer", "a2": "answer", "t": "refuse", "m": "no_evidence"}


def _t(name: str, false_answers: int, refusals: int, calls: int = 100) -> Tally:
    return Tally(name, false_answers, refusals, 0, calls, 0)


def test_groups_come_from_the_kind_and_the_label() -> None:
    def item(kind: str) -> DevGateItem:
        return DevGateItem.model_validate(
            {"id": "x", "kind": kind, "question": "Q?", "author": "claude"}
        )

    yes, partly = GateLabel("yes", frozenset({"h"})), GateLabel("partly", frozenset({"h"}))
    no = GateLabel("no", frozenset({"h"}))
    assert group_of(item("direct"), yes) == group_of(item("direct"), partly) == "answer"
    assert group_of(item("direct"), no) == "no_evidence"
    assert group_of(item("trap"), no) == group_of(item("ood"), yes) == "refuse"


def test_tally_splits_refusals_and_leaves_missed_retrieval_out() -> None:
    got = tally(
        "x",
        [
            Outcome("a1", "gate", 2),
            Outcome("a2", "writer", 3),
            Outcome("t", None, 3),
            Outcome("m", "gate", 2),
        ],
        GROUPS,
    )
    assert (got.false_answers, got.gate_refusals, got.writer_refusals) == (1, 1, 1)
    assert (got.false_refusals, got.calls, got.answered_without_evidence) == (2, 10, 0)


def test_a_partial_run_is_never_tallied() -> None:
    with pytest.raises(ValueError, match="1 outcomes for 4 questions"):
        tally("x", [Outcome("a1", None, 1)], GROUPS)


def test_a_false_answer_rules_a_setting_out_however_few_it_refuses() -> None:
    assert select([_t("now", 0, 6), _t("loose", 1, 0), _t("ok", 0, 4)], "now", 2) == "ok"
    assert select([_t("now", 1, 6), _t("loose", 1, 0)], "now", 2) == "now"  # none is safe


def test_the_current_setting_stays_unless_the_gain_is_large_enough() -> None:
    assert select([_t("now", 0, 5), _t("b", 0, 4)], "now", 2) == "now"
    assert select([_t("now", 0, 5), _t("b", 0, 3)], "now", 2) == "b"


def test_ruled_out_only_when_the_rule_could_no_longer_pick_it() -> None:
    today = _t("now", 0, 3)
    refusals = [Outcome("a1", "writer", 2), Outcome("a2", "gate", 2)]
    assert not ruled_out(refusals[:1], GROUPS, today, 2)  # 1 false refusal still saves 2
    assert ruled_out(refusals, GROUPS, today, 2)
    assert ruled_out([Outcome("t", None, 2)], GROUPS, today, 2)
    assert not ruled_out([Outcome("m", "gate", 2), Outcome("t", "gate", 2)], GROUPS, today, 2)


def test_ties_go_to_fewer_requests_then_to_the_setting_closest_to_today() -> None:
    now = _t("now", 0, 9)
    assert select([now, _t("b", 0, 3, 120), _t("c", 0, 3, 80)], "now", 2) == "c"
    assert select([now, _t("b", 0, 3, 80), _t("c", 0, 3, 80)], "now", 2) == "b"


def test_similarity_cuts_run_from_refusing_nothing_to_refusing_everything() -> None:
    top = {"a1": 0.9, "a2": 0.7, "t": 0.8, "m": 0.1}
    cuts = [(c.false_answers, c.false_refusals) for c in similarity_cuts(top, GROUPS)]
    # Lowest score first; the missed question at 0.1 makes no cut of its own.
    assert cuts == [(1, 0), (1, 1), (0, 1), (0, 2)]


def test_card_quality_ignores_cards_added_after_the_first_retrieval() -> None:
    shown = tuple(GateCard(content_hash=h, text=h, paper_title="P", year=2024) for h in "abc")
    sets = [CardSet(item_id="x", question="Q?", rewritten_query=None, cards=shown)]
    kept = {"x": frozenset({"a", "b", "expanded"})}
    labels = {"x": GateLabel("yes", frozenset({"a", "c"}))}
    assert card_quality(sets, kept, labels) == CardQuality(kept_relevant=1, kept=2, relevant=2)
