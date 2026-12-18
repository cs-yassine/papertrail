"""The dev sweep's pure parts: the valid grid, scoring, the conflict guard and the
pre-registered selection rule (ADR-0020).

Would fail to catch: retrieval behaviour on the real graph (that is what the sweep measures).
"""

from __future__ import annotations

from papertrail.evals.dev_retrieval import (
    GuardOutcome,
    ItemOutcome,
    SweepConfig,
    SweepRow,
    fixture_keeps_gold,
    grid,
    guard_passes,
    outcome,
    select,
)

NOW = SweepConfig(8, 8, 12)
BOTH = frozenset({"a", "b"})


def test_grid_keeps_only_cuts_the_legs_and_budget_can_hold() -> None:
    configs = grid([4, 8], [8, 10], [10, 12, 13], stance_max=3)
    assert SweepConfig(4, 10, 13) not in configs  # 10 > 2 x 4
    assert SweepConfig(8, 10, 12) not in configs  # 12 < 10 + 3 pinned: truncate would cut direct
    assert SweepConfig(8, 10, 13) in configs
    assert configs == sorted(configs)


def test_outcome_takes_the_first_gold_rank_in_the_final_context() -> None:
    assert outcome("i", {"g2", "g1"}, ["x", "g2", "g1"]) == ItemOutcome("i", 2, 3)
    assert outcome("i", {"g"}, ["x"]).first_gold_rank is None


def _guard(present: frozenset[str], n_stance: int, q: str = "q") -> GuardOutcome:
    return GuardOutcome(q, present, BOTH, n_stance)


def test_guard_needs_both_positions_and_no_fewer_stance_cards() -> None:
    ref = [_guard(BOTH, 3)]
    assert guard_passes([_guard(BOTH, 3)], ref)
    assert not guard_passes([_guard(frozenset({"a"}), 3)], ref)  # one side lost
    assert not guard_passes([_guard(BOTH, 2)], ref)  # a pinned card lost


def _row(cfg: SweepConfig, found: int, cards: int, guard_ok: bool = True) -> SweepRow:
    items = [ItemOutcome(f"i{n}", 1 if n < found else None, cards) for n in range(4)]
    return SweepRow(cfg, tuple(items), guard_ok)


def test_select_applies_guard_then_recall_then_fewest_cards_then_closest() -> None:
    best_but_unsafe = _row(SweepConfig(16, 14, 18), found=4, cards=18, guard_ok=False)
    big = _row(SweepConfig(16, 14, 18), found=3, cards=18)
    small = _row(SweepConfig(8, 14, 17), found=3, cards=17)
    far = _row(SweepConfig(16, 12, 17), found=3, cards=17)
    current = _row(NOW, found=1, cards=12)
    rows = [best_but_unsafe, big, small, far, current]
    chosen = select(rows, NOW)
    assert chosen is not None and chosen.config == SweepConfig(8, 14, 17)
    assert select([best_but_unsafe], NOW) is None
    assert small.recall == 0.75 and small.mean_rank == 1.0


def test_rewrite_rows_need_the_fixture_and_ties_between_modes_go_to_add() -> None:
    replace = _row(SweepConfig(8, 8, 12, "replace"), found=3, cards=12)
    add = _row(SweepConfig(8, 8, 12, "add"), found=3, cards=12)
    lost = SweepRow(SweepConfig(8, 8, 12, "add"), add.items, guard_ok=True, fixture_ok=False)
    chosen = select([replace, add], NOW)
    assert chosen is not None and chosen.config.mode == "add"
    assert select([lost], NOW) is None


def test_fixture_fails_only_when_an_item_loses_gold_it_had() -> None:
    ref = [ItemOutcome("a", 1, 12), ItemOutcome("b", None, 12)]
    assert fixture_keeps_gold([ItemOutcome("a", 5, 12), ItemOutcome("b", None, 12)], ref)
    assert not fixture_keeps_gold([ItemOutcome("a", None, 12), ItemOutcome("b", 2, 12)], ref)
