"""One question as a tree in Langfuse: the question, its stages, and the model calls in each.

Off unless both Langfuse keys are set, and never load-bearing (ADR-0025):

- Every tracing step runs inside ``_safely``: an error is logged and the question carries on.
- Spans are queued in memory and exported by the SDK's own thread, so a slow or absent Langfuse
  cannot hold up a question. Only ``close``, at shutdown, can wait, and its wait is capped.

What is sent: stage and task names, models, tokens, timings, list-price-equivalent cost, prompt
versions, the request ID (the key of the local ``query_log`` row) and how the question ended. With
``LANGFUSE_CAPTURE_TEXT=true``, also the question and the final answer. Prompts, claim text and
error messages are never passed to this package, so they cannot be sent.

The open question lives in a contextvar. LangGraph runs each node in its own task with a copy of
the context; the copies all point at the same ``_Open``, so a stage entered in one is seen by all.
"""

from __future__ import annotations

import asyncio
import logging
import threading
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from papertrail.config import Settings
from papertrail.llm.callbacks import CallRecord

if TYPE_CHECKING:
    from opentelemetry.sdk.trace.export import SpanExporter

    from papertrail.observability.langfuse_client import LangfuseClient, Node

log = logging.getLogger(__name__)

Source = Literal["api", "eval"]
Fact = str | int | float | bool | None


def _safely(step: Callable[[], None]) -> None:
    try:
        step()
    except Exception as exc:
        log.warning("tracing step failed, ignored: %s", type(exc).__name__)


@dataclass
class _Open:
    """The question being answered in this context, and the stage it has reached."""

    root: Node
    stage: Node | None = None

    def enter(self, name: str) -> None:
        self.leave()
        self.stage = self.root.child(name)

    def leave(self, error: str | None = None) -> None:
        stage, self.stage = self.stage, None
        if stage is not None:
            stage.end(error)

    def end(self, error: str | None) -> None:
        try:
            self.leave(error)
        finally:
            self.root.end(error)


_open: ContextVar[_Open | None] = ContextVar("papertrail_open_trace", default=None)


def enter_stage(name: str) -> None:
    """The open question has reached a stage. Does nothing when no question is being traced."""
    current = _open.get()
    if current is not None:
        _safely(lambda: current.enter(name))


@dataclass(frozen=True)
class QuestionTrace:
    """What the caller adds to the question once it is answered."""

    current: _Open | None = None
    capture_text: bool = False

    def finish(self, answer: str, facts: Mapping[str, Fact]) -> None:
        current = self.current
        if current is not None:
            _safely(lambda: current.root.update(facts, answer if self.capture_text else None))


class Tracing:
    """``client=None`` is tracing switched off: every method still works and does nothing.

    It is also a ``CallRecorder``: tee it after the recorders the answer depends on.
    """

    def __init__(
        self,
        client: LangfuseClient | None = None,
        *,
        capture_text: bool = False,
        wait_s: float = 0.0,
    ) -> None:
        self._client, self._capture_text, self._wait_s = client, capture_text, wait_s

    @property
    def on(self) -> bool:
        return self._client is not None

    @contextmanager
    def question(
        self, question: str, *, request_id: str, system: str, source: Source
    ) -> Iterator[QuestionTrace]:
        facts = {"request_id": request_id, "system": system, "source": source}
        current = self._start(question if self._capture_text else None, facts)
        if current is None:
            yield QuestionTrace()
            return
        token = _open.set(current)
        error: str | None = None
        try:
            yield QuestionTrace(current, self._capture_text)
        except asyncio.CancelledError:
            error = "cancelled"
            raise
        except BaseException as exc:
            error = type(exc).__name__  # the name only: a message can hold anything
            raise
        finally:
            _open.reset(token)
            _safely(lambda: current.end(error))

    def _start(self, text: str | None, facts: Mapping[str, Fact]) -> _Open | None:
        if self._client is None:
            return None
        try:
            return _Open(self._client.root("question", facts, text))
        except Exception as exc:
            log.warning("question not traced: %s", type(exc).__name__)
            return None

    def record(self, call: CallRecord) -> None:
        """Calls made outside a traced question (ingestion, the eval judge) are not traced."""
        current = _open.get()
        if current is not None:
            _safely(lambda: (current.stage or current.root).call(call))

    def close(self) -> None:
        """Send what is queued, for at most ``wait_s``. Blocks; whatever is left is dropped."""
        client, self._client = self._client, None
        if client is None:
            return
        worker = threading.Thread(
            target=lambda: _safely(client.shutdown), name="tracing-close", daemon=True
        )
        worker.start()
        worker.join(self._wait_s)
        if worker.is_alive():
            log.warning("Langfuse did not answer within %ss: unsent traces dropped", self._wait_s)


OFF = Tracing()


def tracing_from_settings(s: Settings, *, exporter: SpanExporter | None = None) -> Tracing:
    """Tracing with both keys set, ``OFF`` otherwise. ``exporter`` replaces the network in tests."""
    if not (s.langfuse_public_key and s.langfuse_secret_key):
        if s.langfuse_public_key or s.langfuse_secret_key:
            log.warning("tracing is off: only one of the two Langfuse keys is set")
        return OFF
    try:
        from papertrail.observability.langfuse_client import LangfuseClient  # over 1 s to import

        client = LangfuseClient(s, exporter)
    except Exception as exc:
        log.warning("tracing is off: Langfuse did not start: %s", type(exc).__name__)
        return OFF
    return Tracing(client, capture_text=s.langfuse_capture_text, wait_s=s.langfuse_shutdown_wait_s)
