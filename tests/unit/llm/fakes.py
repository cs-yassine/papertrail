"""Test doubles for the LLM layer: a scripted transport, a fake clock and a runtime builder.

The fake replaces only the network call (``Transport``). Everything else — cache, rate
limiter, budget ledger, retries, escalation, fallbacks — is the real code, so these tests
exercise the guarded pipeline rather than a mock of it.
"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from langchain_core.messages import BaseMessage

from papertrail.config import Settings
from papertrail.domain.budget import Budget, Usage
from papertrail.llm.cache import CacheMode, LLMCache
from papertrail.llm.callbacks import ListRecorder
from papertrail.llm.client import LLMRuntime
from papertrail.llm.ratelimit import Limits, RateLimiter
from papertrail.llm.spec import ModelSpec, RawCompletion

LARGE, SMALL, JUDGE, FALLBACK = "fake-large", "fake-small", "fake-judge", "fake-fallback"


@dataclass(frozen=True)
class Reply:
    content: str = '{"ok": true}'
    finish_reason: str | None = "stop"
    input_tokens: int = 10
    output_tokens: int = 5
    reasoning_tokens: int = 0
    headers: Mapping[str, str] = field(default_factory=dict)


class FakeTransport:
    """Pops one scripted outcome per call, per model. Unscripted calls fail the test loudly."""

    def __init__(self, script: Mapping[str, Sequence[Reply | Exception]]) -> None:
        self._script = {model: list(items) for model, items in script.items()}
        self.calls: list[tuple[ModelSpec, list[BaseMessage]]] = []

    def calls_to(self, model: str) -> list[ModelSpec]:
        return [spec for spec, _ in self.calls if spec.model == model]

    async def complete(self, spec: ModelSpec, messages: Sequence[BaseMessage]) -> RawCompletion:
        self.calls.append((spec, list(messages)))
        await asyncio.sleep(0)  # like a real network call, let other tasks run meanwhile
        queue = self._script.get(spec.model)
        if not queue:
            raise AssertionError(f"unscripted call to {spec.model}")
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return RawCompletion(
            content=item.content,
            finish_reason=item.finish_reason,
            usage=Usage(
                input_tokens=item.input_tokens,
                output_tokens=item.output_tokens,
                reasoning_tokens=item.reasoning_tokens,
            ),
            served_by=spec.model,
            headers=item.headers,
        )


class FakeClock:
    """Time only moves when someone sleeps; every sleep is recorded."""

    def __init__(self, start: float = 1_800_000_000.0) -> None:
        self.t = start
        self.slept: list[float] = []

    def now(self) -> float:
        return self.t

    async def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.t += seconds


def make_settings(**overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "groq_api_key": "dummy-groq-key",
        "model_large": LARGE,
        "model_small": SMALL,
        "model_judge": JUDGE,
        "model_fallback": FALLBACK,
        "embedding_model": "dummy/embedder",
        "neo4j_uri": "bolt://localhost:7687",
        "neo4j_user": "neo4j",
        "neo4j_password": "dummy-password",
        **overrides,
    }
    return Settings(_env_file=None, **values)


def make_runtime(
    tmp_path: Path,
    transport: FakeTransport,
    *,
    clock: FakeClock | None = None,
    cache_mode: CacheMode = CacheMode.OFF,
    limits: Limits | None = None,
    **settings_overrides: Any,
) -> tuple[LLMRuntime, ListRecorder, FakeClock]:
    clock = clock or FakeClock()
    settings = make_settings(**settings_overrides)
    recorder = ListRecorder()
    runtime = LLMRuntime(
        settings=settings,
        transport=transport,
        cache=LLMCache(tmp_path / "cache.sqlite", cache_mode),
        limiter=RateLimiter(
            tmp_path / "ratelimit.sqlite",
            limits or Limits(rpm=1000, rpd=100_000, tpm=1_000_000, tpd=10_000_000),
            clock,
            settings.ratelimit_max_inline_wait_s,
        ),
        recorder=recorder,
        clock=clock,
    )
    return runtime, recorder, clock


def roomy_budget() -> Budget:
    return Budget(
        max_input_tokens=1_000_000,
        max_output_tokens=1_000_000,
        max_llm_calls=1_000,
        max_cost_usd=1_000.0,
    )
