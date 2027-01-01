"""Request, response and stream-event bodies of the demo API. Every error has the same shape."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from papertrail.domain.answer import Confidence

AnswererKind = Literal["fake", "v05", "agent"]


class AskRequest(BaseModel):
    question: str  # length is checked against config in the handler
    engine: AnswererKind | None = None  # None: the server's default


class Citation(BaseModel):
    n: int  # the number the answer text cites as [n]
    claim_id: str  # content_hash
    text: str
    paper_title: str
    year: str
    arxiv_id: str
    section: str
    topic: str | None
    stance: str | None


class AskResponse(BaseModel):
    request_id: str
    question: str
    answer: str
    citations: list[Citation]
    confidence: Confidence
    degraded: bool  # no verified answer: claims quoted verbatim instead
    is_conflicted: bool  # from the cited papers' stances, never from the model
    positions: dict[str, tuple[str, str]]  # topic -> its two positions, for grouping
    cost_list_price_usd: float | None  # None when a serving model has no list price
    latency_ms: int
    llm_calls: int
    answerer: AnswererKind


class StatusUpdate(BaseModel):
    """One stage of the work has started. Only its name: never any draft text."""

    stage: str


class PaperClaim(BaseModel):
    claim_id: str
    text: str
    section: str
    kind: str


class PaperResponse(BaseModel):
    arxiv_id: str
    title: str
    year: str
    topic: str | None
    stance: str | None
    claims: list[PaperClaim]


class ErrorDetail(BaseModel):
    kind: str
    message: str
    request_id: str


class ErrorBody(BaseModel):
    error: ErrorDetail


class Health(BaseModel):
    status: Literal["ok"] = "ok"
    answerer: AnswererKind  # the default engine
    engines: list[AnswererKind]  # every engine a question may ask for
    fixture_answers: bool = Field(description="true when answers are hand-written fixtures")
