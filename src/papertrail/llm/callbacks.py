"""Per-call records: which model was asked, which one answered, tokens, latency, list-price cost.

Cost is a **list-price equivalent** (correction #12): real spend on free tiers is $0, so the
number answers "what would this have cost at published prices", and is labelled that way.
A model with no configured price is recorded as unpriced, never silently as $0.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Protocol

from papertrail.domain.budget import Usage
from papertrail.domain.tasks import Task

log = logging.getLogger(__name__)

PER_MILLION = 1_000_000


@dataclass(frozen=True)
class CallRecord:
    task: Task
    requested_model: str
    served_by: str
    usage: Usage
    latency_s: float
    list_cost_usd: float
    priced: bool
    cached: bool
    prompt_version: str


class CallRecorder(Protocol):
    def record(self, call: CallRecord) -> None: ...


def list_price_usd(
    model: str, usage: Usage, prices: Mapping[str, tuple[float, float]]
) -> tuple[float, bool]:
    """List-price equivalent of one call, and whether the model had a price at all."""
    price = prices.get(model)
    if price is None:
        return 0.0, False
    per_in, per_out = price
    return (usage.input_tokens * per_in + usage.output_tokens * per_out) / PER_MILLION, True


class LoggingRecorder:
    """Default recorder: one structured log line per call. Tracing (P10) plugs in here."""

    def record(self, call: CallRecord) -> None:
        log.info(
            "llm_call task=%s requested=%s served_by=%s in=%d out=%d reasoning=%d "
            "latency_s=%.2f list_cost_usd=%s cached=%s",
            call.task.value,
            call.requested_model,
            call.served_by,
            call.usage.input_tokens,
            call.usage.output_tokens,
            call.usage.reasoning_tokens,
            call.latency_s,
            f"{call.list_cost_usd:.6f}" if call.priced else "unpriced",
            call.cached,
        )


@dataclass
class ListRecorder:
    """Keeps every record in memory; used by tests and by the token audit script."""

    calls: list[CallRecord] = field(default_factory=list)

    def record(self, call: CallRecord) -> None:
        self.calls.append(call)


@dataclass
class TeeRecorder:
    """Sends every record to several recorders, e.g. the log and a run's own call list."""

    recorders: tuple[CallRecorder, ...]

    def record(self, call: CallRecord) -> None:
        for recorder in self.recorders:
            recorder.record(call)
