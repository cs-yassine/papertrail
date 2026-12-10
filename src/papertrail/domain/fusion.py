"""Reciprocal-rank fusion and the retrieval document budget (pure; ADR-0018).

- ``rrf`` merges ranked lists of claim hashes: score = Σ 1 / (k + rank), rank from 1. Each
  fused item records which legs found it, so the debug view can say vector, fulltext or both.
- ``truncate`` keeps the document budget. Opposite-stance claims are **pinned**: they are how
  the answer shows both sides of a contested topic, so the budget cuts direct and concept
  hits first and never a pinned one.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class Fused:
    key: str
    score: float
    legs: tuple[str, ...]  # sorted names of the legs that ranked this key

    @property
    def leg(self) -> str:
        return self.legs[0] if len(self.legs) == 1 else "both"


def rrf(rankings: Mapping[str, Sequence[str]], k: int) -> list[Fused]:
    """Fuse ``leg name → ranked keys``. Ties break by key, so the order is deterministic."""
    if k <= 0:
        raise ValueError(f"rrf k must be positive, got {k}")
    scores: dict[str, float] = {}
    legs: dict[str, set[str]] = {}
    for leg, keys in rankings.items():
        for rank, key in enumerate(dict.fromkeys(keys), start=1):
            scores[key] = scores.get(key, 0.0) + 1.0 / (k + rank)
            legs.setdefault(key, set()).add(leg)
    order = sorted(scores, key=lambda key: (-scores[key], key))
    return [Fused(key, scores[key], tuple(sorted(legs[key]))) for key in order]


def truncate[T](ranked: Sequence[T], pinned: Sequence[T], max_docs: int) -> list[T]:
    """``ranked`` cut so that ranked + every pinned item fit in ``max_docs``, pinned last.

    If the pinned items alone exceed the budget, all of them are still kept: they are the
    other side of the argument, and dropping one would silently show a single side.
    """
    room = max(0, max_docs - len(pinned))
    return [*ranked[:room], *pinned]
