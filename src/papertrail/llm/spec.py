"""Value types shared by the LLM modules: what to call, what came back, and the transport seam.

``Transport`` is the only place a provider is touched. Production uses ``GroqTransport``;
unit tests use a scripted fake, so the whole guarded pipeline runs with no network.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import NamedTuple, Protocol

from langchain_core.messages import BaseMessage

from papertrail.domain.budget import Usage


class ModelKey(NamedTuple):
    """Rate-limit bucket identity: each (provider, model) has its own quota."""

    provider: str
    model: str


@dataclass(frozen=True)
class ModelSpec:
    """Everything that changes a model's output. All of it goes into the cache key."""

    model: str
    max_tokens: int
    reasoning_effort: str
    temperature: float
    provider: str = "groq"

    @property
    def key(self) -> ModelKey:
        return ModelKey(self.provider, self.model)


@dataclass(frozen=True)
class RawCompletion:
    """One provider response, before any classification."""

    content: str
    finish_reason: str | None
    usage: Usage
    served_by: str
    headers: Mapping[str, str] = field(default_factory=dict)


class RateLimitedError(Exception):
    """A 429 from the provider. Internal to ``llm/``: the client turns it into a wait or a
    ``QuotaExhaustedError``; it never reaches callers."""

    def __init__(self, retry_after_s: float | None, headers: Mapping[str, str]) -> None:
        self.retry_after_s = retry_after_s
        self.headers = dict(headers)
        super().__init__(f"rate limited (retry-after={retry_after_s})")


class Transport(Protocol):
    """Makes exactly one provider call. No retries, no caching, no budgeting."""

    async def complete(self, spec: ModelSpec, messages: Sequence[BaseMessage]) -> RawCompletion: ...
