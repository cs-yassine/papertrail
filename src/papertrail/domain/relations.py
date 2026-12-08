"""Claim-to-claim relations and the adjudicator's output shape (ADR-0005, ADR-0011).

A pair of claims is identified by its two ``content_hash`` values in canonical order, lower
hash first (corrections #8 and #9). Hashes survive re-extraction when the text does; UUIDs
would not. Edges are written in that one direction and queried undirected.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field


class Relation(StrEnum):
    """Definitions: ``docs/labelling-guide.md`` (ADR-0016). DISPUTES is the weaker disagreement."""

    SUPPORTS = "supports"
    CONTRADICTS = "contradicts"
    DISPUTES = "disputes"
    NEITHER = "neither"


DISAGREEMENTS = frozenset({Relation.CONTRADICTS, Relation.DISPUTES})


class PairVerdict(BaseModel):
    """One verdict per candidate. ``candidate`` is the 1-based label shown in the prompt."""

    candidate: int = Field(ge=1)
    relation: Relation
    rationale: str = Field(min_length=1)


class AdjudicationBatch(BaseModel):
    """The adjudication call's schema: one verdict for each candidate it was shown."""

    verdicts: list[PairVerdict]


def canonical_pair(a_hash: str, b_hash: str) -> tuple[str, str]:
    """The pair's one stored orientation. Order-invariant; a claim never pairs with itself."""
    if a_hash == b_hash:
        raise ValueError("a claim cannot be paired with itself")
    return (a_hash, b_hash) if a_hash < b_hash else (b_hash, a_hash)
