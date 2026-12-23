"""The agent's state: domain types only, so every node is a function of plain data.

- ``card_claims`` is the explicit card number → ``content_hash`` map (correction #7). Citations
  are resolved through it. Expansion only appends to it, so a number never changes meaning.
- ``retrieved`` is set once, before grading: hit@5 is defined on it (docs/evaluation.md).
- The budget is deliberately not here. The ledger in ``llm/budget.py`` is its only copy.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from papertrail.domain.answer import AnswerDraft, Card, Confidence


class Turn(BaseModel):
    """One earlier question and answer of the session, read from ``query_log``."""

    model_config = ConfigDict(frozen=True)

    question: str
    answer: str


class AgentState(BaseModel):
    question: str
    history: tuple[Turn, ...] = ()

    # rewrite
    standalone_question: str | None = None  # set only when history changed what is being asked
    rewritten_query: str | None = None
    rewrite_error: str | None = None

    # evidence
    cards: tuple[Card, ...] = ()
    card_claims: dict[int, str] = Field(default_factory=dict)
    retrieved: tuple[str, ...] = ()
    graded: tuple[int, ...] = ()  # card numbers the gate has judged
    relevant: tuple[int, ...] = ()  # card numbers it kept
    expansions_used: int = 0

    # writing
    draft: AnswerDraft | None = None
    verdict: Literal["grounded", "ungrounded"] | None = None
    reasons: tuple[str, ...] = ()
    revision_changed: bool = True
    revisions_used: int = 0

    # outcome
    answer: str | None = None
    confidence: Confidence | None = None
    cited: tuple[str, ...] = ()  # content_hash
    degraded: bool = False

    # bounds
    steps: int = 0
    entries: tuple[str, ...] = ()  # one fingerprint per node entry (no-progress guard)

    @property
    def asked(self) -> str:
        """The question to retrieve for and to answer."""
        return self.standalone_question or self.question
