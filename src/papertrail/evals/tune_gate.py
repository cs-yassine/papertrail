"""Choosing a gate setting on the dev set: counts, frontier and the rule. Pure, no LLM.

A question belongs to one of three groups, by its kind and its label:

- ``refuse``: a trap or an out-of-domain question. Answering it is a false answer.
- ``answer``: meant to be answerable, and the retrieved claims answer it at least partly.
  Refusing it is a false refusal, of the gate or of the writer.
- ``no_evidence``: meant to be answerable, but retrieval missed. Refusing it is right for the
  gate and the writer, so it is reported and never counted against a setting.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

from papertrail.evals.dev_gate import CardSet, DevGateItem, GateLabel

Group = Literal["refuse", "answer", "no_evidence"]
RefusedBy = Literal["gate", "writer"]


def group_of(item: DevGateItem, label: GateLabel) -> Group:
    if not item.answerable:
        return "refuse"
    return "no_evidence" if label.answers == "no" else "answer"


@dataclass(frozen=True)
class Outcome:
    """What one setting did with one question."""

    item_id: str
    refused_by: RefusedBy | None  # None: it answered
    calls: int  # requests it needs, cached or not


@dataclass(frozen=True)
class Tally:
    setting: str
    false_answers: int
    gate_refusals: int  # false refusals, by who refused
    writer_refusals: int
    calls: int
    answered_without_evidence: int

    @property
    def false_refusals(self) -> int:
        return self.gate_refusals + self.writer_refusals


def tally(setting: str, outcomes: Iterable[Outcome], groups: Mapping[str, Group]) -> Tally:
    rows = [(groups[o.item_id], o) for o in outcomes]
    if len({o.item_id for _, o in rows}) != len(groups):
        raise ValueError(f"{setting}: {len(rows)} outcomes for {len(groups)} questions")

    def count(group: Group, refused_by: RefusedBy | None) -> int:
        return sum(g == group and o.refused_by == refused_by for g, o in rows)

    return Tally(
        setting=setting,
        false_answers=count("refuse", None),
        gate_refusals=count("answer", "gate"),
        writer_refusals=count("answer", "writer"),
        calls=sum(o.calls for _, o in rows),
        answered_without_evidence=count("no_evidence", None),
    )


def select(tallies: Sequence[Tally], current: str, min_gain: int) -> str:
    """The rule of docs/preregistration/dev-gate-tuning.md. ``tallies``: closest to today first.

    No false answers, then fewest false refusals, fewest requests, closest to today. The current
    setting stays unless the winner saves at least ``min_gain`` false refusals.
    """
    today = next(t for t in tallies if t.setting == current)
    safe = [t for t in tallies if t.false_answers == 0]
    if not safe:
        return current
    best = min(safe, key=lambda t: (t.false_refusals, t.calls))  # min keeps the first of ties
    return best.setting if today.false_refusals - best.false_refusals >= min_gain else current


def ruled_out(
    outcomes: Iterable[Outcome], groups: Mapping[str, Group], today: Tally, min_gain: int
) -> bool:
    """True once ``select`` can no longer pick this setting, whatever the other questions do."""
    seen = [(groups[o.item_id], o.refused_by) for o in outcomes]
    false_answers = sum(g == "refuse" and by is None for g, by in seen)
    false_refusals = sum(g == "answer" and by is not None for g, by in seen)
    return false_answers > 0 or today.false_refusals - false_refusals < min_gain


@dataclass(frozen=True)
class Cut:
    """Refuse when the closest claim is less similar than ``threshold``."""

    threshold: float
    false_answers: int
    false_refusals: int


def similarity_cuts(top: Mapping[str, float], groups: Mapping[str, Group]) -> list[Cut]:
    """Every cut that changes a decision, from refusing nothing to refusing everything."""
    judged = [(top[i], g) for i, g in groups.items() if g != "no_evidence"]
    levels = sorted({score for score, _ in judged})
    cuts = [*levels, levels[-1] + 1e-6] if levels else []
    return [
        Cut(
            threshold=t,
            false_answers=sum(s >= t and g == "refuse" for s, g in judged),
            false_refusals=sum(s < t and g == "answer" for s, g in judged),
        )
        for t in cuts
    ]


@dataclass(frozen=True)
class CardQuality:
    """The gate's card decisions on the first retrieval, against the labels."""

    kept_relevant: int
    kept: int
    relevant: int


def card_quality(
    sets: Iterable[CardSet],
    kept: Mapping[str, frozenset[str]],
    labels: Mapping[str, GateLabel],
) -> CardQuality:
    hits = total = wanted = 0
    for s in sets:
        shown = {c.content_hash for c in s.cards}
        chosen, right = kept[s.item_id] & shown, labels[s.item_id].relevant & shown
        hits, total, wanted = hits + len(chosen & right), total + len(chosen), wanted + len(right)
    return CardQuality(hits, total, wanted)
