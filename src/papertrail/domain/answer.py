"""The synthesis output and its citation map (pure).

The model cites context cards by number. Numbers are only meaningful inside one prompt, so
every answer keeps an explicit card number → content_hash map (correction #7), and citations
are scored and shown by content_hash.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, Field

Confidence = Literal["grounded", "hedged", "refused"]


class AnswerDraft(BaseModel):
    """What the synthesis call must return."""

    answer: str = Field(min_length=1)
    used_ids: list[int] = Field(default_factory=list)  # card numbers, as shown in the context
    confidence: Confidence


@dataclass(frozen=True)
class Card:
    n: int
    content_hash: str
    text: str
    paper_title: str
    year: str
    arxiv_id: str
    section: str
    topic: str | None
    stance: str | None
    via: str = "direct"


@dataclass(frozen=True)
class Resolved:
    cited: tuple[str, ...]  # content_hash, in the order the model cited them
    dropped: tuple[int, ...]  # cited numbers that match no card


def resolve_citations(draft: AnswerDraft, cards: Sequence[Card]) -> Resolved:
    """Map card numbers to hashes. A refusal cites nothing; unknown numbers are dropped."""
    if draft.confidence == "refused":
        return Resolved((), ())
    by_n = {c.n: c.content_hash for c in cards}
    cited = tuple(dict.fromkeys(by_n[n] for n in draft.used_ids if n in by_n))
    dropped = tuple(n for n in draft.used_ids if n not in by_n)
    return Resolved(cited, dropped)
