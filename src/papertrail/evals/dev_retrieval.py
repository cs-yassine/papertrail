"""Retrieval-only tuning on the DEV paraphrase set (`make dev-retrieval`; ADR-0020). Pure.

No LLM call and no gold item is involved: the gold set stays frozen and untouched.

- **Metric:** dev gold-in-context recall, the share of dev items with at least one gold claim
  anywhere in the retriever's final output (what the answerer sees), plus the mean rank of the
  first gold claim found and the mean number of cards (input tokens).
- **Conflict guard (applied first):** for each guard question, the final context must hold
  claims from BOTH positions of its topic, and at least as many stance-pinned cards as the
  current config gives. A config failing any guard question is rejected.
- **Selection rule (pre-registered in ADR-0020 before the sweep ran):** among configs that pass
  the guard, the highest dev recall; ties go to the fewest cards; then to the config closest to
  the current one.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True, order=True)
class SweepConfig:
    leg_k: int
    direct_max: int
    max_docs: int
    mode: Literal["off", "replace", "add"] = "off"  # retrieval_rewrite (ADR-0021)

    def distance(self, other: SweepConfig) -> int:
        return (
            abs(self.leg_k - other.leg_k)
            + abs(self.direct_max - other.direct_max)
            + abs(self.max_docs - other.max_docs)
        )


def grid(
    leg_ks: Iterable[int],
    direct_maxes: Iterable[int],
    max_docs: Iterable[int],
    stance_max: int,
) -> list[SweepConfig]:
    """Valid configs only: the cut fits the two legs, and the budget fits the cut plus every
    pinned stance card (otherwise truncate cuts direct hits and ``direct_max`` means nothing).
    """
    out = [
        SweepConfig(lk, dm, md)
        for lk in leg_ks
        for dm in direct_maxes
        for md in max_docs
        if dm <= 2 * lk and md >= dm + stance_max
    ]
    return sorted(set(out))


@dataclass(frozen=True)
class ItemOutcome:
    item_id: str
    first_gold_rank: int | None  # 1-based rank in the final context, None if absent
    n_cards: int


def outcome(item_id: str, gold: Iterable[str], final: Sequence[str]) -> ItemOutcome:
    wanted = set(gold)
    ranks = [i for i, h in enumerate(final, start=1) if h in wanted]
    return ItemOutcome(item_id, ranks[0] if ranks else None, len(final))


@dataclass(frozen=True)
class GuardOutcome:
    question: str
    positions_present: frozenset[str]
    positions_wanted: frozenset[str]
    n_stance: int


def guard_passes(got: Sequence[GuardOutcome], reference: Sequence[GuardOutcome]) -> bool:
    """Both positions present for every guard question, and no fewer stance cards than now."""
    ref = {g.question: g.n_stance for g in reference}
    return all(
        g.positions_wanted <= g.positions_present and g.n_stance >= ref.get(g.question, 0)
        for g in got
    )


@dataclass(frozen=True)
class SweepRow:
    config: SweepConfig
    items: tuple[ItemOutcome, ...]
    guard_ok: bool
    fixture_ok: bool = True  # no wiring-fixture item loses the gold it has today (ADR-0021)

    @property
    def recall(self) -> float:
        if not self.items:
            return 0.0
        return sum(1 for i in self.items if i.first_gold_rank is not None) / len(self.items)

    @property
    def found(self) -> int:
        return sum(1 for i in self.items if i.first_gold_rank is not None)

    @property
    def mean_rank(self) -> float | None:
        ranks = [i.first_gold_rank for i in self.items if i.first_gold_rank is not None]
        return sum(ranks) / len(ranks) if ranks else None

    @property
    def mean_cards(self) -> float:
        return sum(i.n_cards for i in self.items) / len(self.items) if self.items else 0.0


def select(rows: Sequence[SweepRow], current: SweepConfig) -> SweepRow | None:
    """The pre-registered rule: guard (and fixture) first, then recall, then fewest cards,
    then closest to current; a tie between rewrite modes goes to ``add`` (ADR-0021)."""
    passing = [r for r in rows if r.guard_ok and r.fixture_ok]
    if not passing:
        return None
    return min(
        passing,
        key=lambda r: (
            -r.found,
            r.mean_cards,
            r.config.distance(current),
            r.config.mode != "add",
            r.config,
        ),
    )


def fixture_keeps_gold(got: Sequence[ItemOutcome], reference: Sequence[ItemOutcome]) -> bool:
    """Every item that has a gold claim in context today still has one."""
    now = {i.item_id: i.first_gold_rank is not None for i in reference}
    return all(i.first_gold_rank is not None or not now.get(i.item_id, False) for i in got)
