"""Pure budget arithmetic for one request (or one paper, or one anchor claim).

No I/O and no locking: ``llm/budget.py`` owns the concurrency-safe ledger and calls into this.
``Budget`` is immutable; ``add`` returns a new value.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class Usage(BaseModel):
    """Tokens one call actually used.

    ``output_tokens`` *includes* reasoning tokens (that is how Groq and LangChain report it);
    ``reasoning_tokens`` is the breakdown, kept separately because it is the part that
    silently eats a reasoning model's output budget.
    """

    model_config = ConfigDict(frozen=True)

    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    reasoning_tokens: int = Field(default=0, ge=0)


class Budget(BaseModel):
    """Limits plus what has been spent against them."""

    model_config = ConfigDict(frozen=True)

    max_input_tokens: int = Field(gt=0)
    max_output_tokens: int = Field(gt=0)
    max_llm_calls: int = Field(gt=0)
    max_cost_usd: float = Field(gt=0)

    used_input_tokens: int = 0
    used_output_tokens: int = 0
    used_reasoning_tokens: int = 0
    llm_calls: int = 0
    cost_usd: float = 0.0

    def would_exceed(
        self,
        est_input: int,
        max_output: int,
        *,
        reserved_input: int = 0,
        reserved_output: int = 0,
        reserved_calls: int = 0,
    ) -> str | None:
        """Return why one more call of this size would break the envelope, or ``None``.

        The output side is checked against the call's ``max_output`` (its worst case), not an
        estimate: a reasoning model may use all of it. ``reserved_*`` are calls already admitted
        but not yet committed, so concurrent calls cannot each squeeze under the same limit.
        """
        calls = self.llm_calls + reserved_calls + 1
        if calls > self.max_llm_calls:
            return f"llm_calls would reach {calls} > {self.max_llm_calls}"
        input_total = self.used_input_tokens + reserved_input + est_input
        if input_total > self.max_input_tokens:
            return f"input tokens would reach {input_total} > {self.max_input_tokens}"
        output_total = self.used_output_tokens + reserved_output + max_output
        if output_total > self.max_output_tokens:
            return f"output tokens could reach {output_total} > {self.max_output_tokens}"
        if self.cost_usd >= self.max_cost_usd:
            return f"list-price cost {self.cost_usd:.6f} already >= {self.max_cost_usd}"
        return None

    def add(self, usage: Usage, list_cost_usd: float) -> Budget:
        """Record one completed call."""
        return self.model_copy(
            update={
                "used_input_tokens": self.used_input_tokens + usage.input_tokens,
                "used_output_tokens": self.used_output_tokens + usage.output_tokens,
                "used_reasoning_tokens": self.used_reasoning_tokens + usage.reasoning_tokens,
                "llm_calls": self.llm_calls + 1,
                "cost_usd": self.cost_usd + list_cost_usd,
            }
        )
