"""The failure hierarchy every layer raises and catches.

One root (``PaperTrailError``) so callers can tell PaperTrail's own, typed failures from
library bugs. The LLM-related errors are defined here, not in ``llm/``, because the harness,
ingestion and evals all need to catch them without importing infra.
"""

from __future__ import annotations

from datetime import datetime


class PaperTrailError(Exception):
    """Root of every error PaperTrail raises on purpose."""


class RetriableLLMError(PaperTrailError):
    """A transient provider failure (5xx, network) that may succeed if retried."""


class QuotaExhaustedError(PaperTrailError):
    """A rate-limit bucket is empty for longer than it is worth waiting inline.

    Raised instead of retrying, so no attempt is spent hammering a 429.
    """

    def __init__(self, model: str, reason: str, resets_at: datetime | None = None) -> None:
        self.model = model
        self.reason = reason
        self.resets_at = resets_at
        when = f"; resets at {resets_at.isoformat()}" if resets_at else ""
        super().__init__(f"quota exhausted for {model}: {reason}{when}")


class EmptyCompletionError(PaperTrailError):
    """The model returned no content. Never treated as a valid, empty answer."""

    def __init__(self, model: str, finish_reason: str | None) -> None:
        self.model = model
        self.finish_reason = finish_reason
        super().__init__(f"empty completion from {model} (finish_reason={finish_reason!r})")


class ReasoningBudgetExhaustedError(EmptyCompletionError):
    """Empty content with ``finish_reason == "length"``: reasoning ate the output budget.

    A sizing bug, not a transient error. Retrying with the same parameters fails the same way.
    """


class StructuredParseError(PaperTrailError):
    """The output could not be parsed into the target schema, even after the repair attempt."""


class BudgetExceeded(PaperTrailError):
    """The call would push a request over its envelope. Raised *before* the call is made."""


class BudgetScopeMissingError(PaperTrailError):
    """An LLM call was attempted with no budget scope open. There is no unbudgeted mode."""


class AgentBoundError(PaperTrailError):
    """The agent hit one of its own bounds. The run stops and degrades; it never loops on."""


class DeadlineExceeded(AgentBoundError):
    """The question's wall-clock deadline passed, before or during a node."""


class StepCapExceeded(AgentBoundError):
    """More graph nodes ran than ``max_steps`` allows."""


class NoProgressError(AgentBoundError):
    """A node was entered twice with the same evidence and draft."""


class PersistenceError(PaperTrailError):
    """A write the harness relies on did not change the row it should have."""


class CacheMissError(PaperTrailError):
    """Replay-only mode and the response is not recorded. Re-record locally; CI has no keys."""
