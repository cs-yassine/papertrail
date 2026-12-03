"""The guarded call: every LLM request in PaperTrail goes through ``GuardedChatModel``.

Pipeline for one call (plan Part B2):

    budget scope check → cache lookup → budget.reserve → ratelimit.acquire → provider
      → headers → classify (ok / empty / reasoning-exhausted) → cache.store → budget.commit
      → record

Bounds, all from config: at most ``llm_max_attempts`` provider attempts per call (5xx and
network errors back off; a 429 waits only if its ``retry-after`` is short, otherwise
``QuotaExhaustedError`` with no retry spent), and at most **one** ``max_tokens`` escalation when
a reasoning model returns empty content with ``finish_reason="length"`` — never a retry with
the same parameters, which would fail the same way.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Any

from langchain_core.language_models import LanguageModelInput
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, convert_to_messages
from langchain_core.prompt_values import PromptValue
from langchain_core.runnables import Runnable, RunnableConfig

from papertrail.config import Settings
from papertrail.domain.budget import Usage
from papertrail.domain.failures import (
    EmptyCompletionError,
    QuotaExhaustedError,
    ReasoningBudgetExhaustedError,
    RetriableLLMError,
)
from papertrail.domain.tasks import Task
from papertrail.llm.budget import current_budget
from papertrail.llm.cache import CachedResponse, LLMCache, cache_key
from papertrail.llm.callbacks import CallRecord, CallRecorder, list_price_usd
from papertrail.llm.clock import Clock
from papertrail.llm.ratelimit import RateLimiter
from papertrail.llm.spec import ModelSpec, RateLimitedError, RawCompletion, Transport
from papertrail.llm.tokens import estimate_input_tokens

FINISH_LENGTH = "length"


@dataclass
class LLMRuntime:
    """Everything a guarded call needs. Built once per process; tests build one with fakes."""

    settings: Settings
    transport: Transport
    cache: LLMCache
    limiter: RateLimiter
    recorder: CallRecorder
    clock: Clock


def _to_messages(value: LanguageModelInput) -> list[BaseMessage]:
    if isinstance(value, str):
        return [HumanMessage(value)]
    if isinstance(value, PromptValue):
        return value.to_messages()
    return convert_to_messages(value)


class GuardedChatModel(Runnable[LanguageModelInput, AIMessage]):
    """One task on one model, with every guard applied. Async-only."""

    def __init__(self, task: Task, spec: ModelSpec, runtime: LLMRuntime) -> None:
        self.task = task
        self.spec = spec
        self.runtime = runtime

    def invoke(
        self, input: LanguageModelInput, config: RunnableConfig | None = None, **kwargs: Any
    ) -> AIMessage:
        raise TypeError("GuardedChatModel is async-only; use ainvoke()")

    async def ainvoke(
        self, input: LanguageModelInput, config: RunnableConfig | None = None, **kwargs: Any
    ) -> AIMessage:
        metadata = (config or {}).get("metadata") or {}
        prompt_version = str(metadata.get("prompt_version", ""))
        return await self._guarded_call(_to_messages(input), prompt_version, self.spec, True)

    async def _guarded_call(
        self,
        messages: Sequence[BaseMessage],
        prompt_version: str,
        spec: ModelSpec,
        may_escalate: bool,
    ) -> AIMessage:
        rt = self.runtime
        ledger = current_budget()  # fail closed even on a cache hit
        key = cache_key(spec, messages, prompt_version)
        hit = rt.cache.get(key)
        if hit is not None:
            self._record(hit.served_by, hit.usage, 0.0, prompt_version, cached=True)
            return self._message(hit.content, hit.finish_reason, hit.served_by, hit.usage, True)

        est_input = estimate_input_tokens(messages, rt.settings.llm_chars_per_token)
        reservation = await ledger.reserve(est_input, spec.max_tokens)
        started = rt.clock.now()
        try:
            raw = await self._call_with_retries(spec, messages, est_input)
        except BaseException:
            await ledger.release(reservation)
            raise
        cost, _ = list_price_usd(raw.served_by, raw.usage, rt.settings.llm_list_prices_per_mtok)
        await ledger.commit(reservation, raw.usage, cost)  # tokens were spent even if empty
        # Recorded before classifying: an empty reply still spent (mostly reasoning) tokens,
        # and the escalation or the error below must not hide that call from the call log.
        self._record(raw.served_by, raw.usage, rt.clock.now() - started, prompt_version, False)

        if not raw.content.strip():
            if raw.finish_reason == FINISH_LENGTH:
                bigger = min(
                    int(spec.max_tokens * rt.settings.llm_reasoning_escalation_factor),
                    rt.settings.llm_max_tokens_ceiling,
                )
                if may_escalate and bigger > spec.max_tokens:
                    escalated = replace(spec, max_tokens=bigger)
                    return await self._guarded_call(messages, prompt_version, escalated, False)
                raise ReasoningBudgetExhaustedError(spec.model, raw.finish_reason)
            raise EmptyCompletionError(spec.model, raw.finish_reason)

        rt.cache.put(
            key,
            CachedResponse(
                content=raw.content,
                finish_reason=raw.finish_reason,
                served_by=raw.served_by,
                usage=raw.usage,
            ),
        )
        return self._message(raw.content, raw.finish_reason, raw.served_by, raw.usage, False)

    async def _call_with_retries(
        self, spec: ModelSpec, messages: Sequence[BaseMessage], est_input: int
    ) -> RawCompletion:
        rt = self.runtime
        attempts = rt.settings.llm_max_attempts
        for attempt in range(1, attempts + 1):
            ticket = await rt.limiter.acquire(spec.key, est_input + spec.max_tokens)
            try:
                raw = await rt.transport.complete(spec, messages)
            except RateLimitedError as exc:
                rt.limiter.record(ticket, 0)
                rt.limiter.observe_headers(spec.key, exc.headers)
                wait = rt.limiter.on_429(spec.key, exc.retry_after_s)  # raises if too long
                if attempt == attempts:
                    reason = f"still 429 after {attempts} attempts"
                    raise QuotaExhaustedError(spec.model, reason) from exc
                await rt.clock.sleep(wait)
                continue
            except RetriableLLMError:
                rt.limiter.record(ticket, 0)
                if attempt == attempts:
                    raise
                await rt.clock.sleep(rt.settings.llm_retry_backoff_s * 2 ** (attempt - 1))
                continue
            rt.limiter.record(ticket, raw.usage.input_tokens + raw.usage.output_tokens)
            rt.limiter.observe_headers(spec.key, raw.headers)
            return raw
        raise AssertionError("unreachable: llm_max_attempts >= 1 is validated in config")

    def _record(
        self, served_by: str, usage: Usage, latency_s: float, prompt_version: str, cached: bool
    ) -> None:
        cost, priced = list_price_usd(
            served_by, usage, self.runtime.settings.llm_list_prices_per_mtok
        )
        self.runtime.recorder.record(
            CallRecord(
                task=self.task,
                requested_model=self.spec.model,
                served_by=served_by,
                usage=usage,
                latency_s=latency_s,
                list_cost_usd=0.0 if cached else cost,
                priced=priced,
                cached=cached,
                prompt_version=prompt_version,
            )
        )

    @staticmethod
    def _message(
        content: str, finish_reason: str | None, served_by: str, usage: Usage, cached: bool
    ) -> AIMessage:
        return AIMessage(
            content=content,
            response_metadata={
                "served_by": served_by,
                "finish_reason": finish_reason,
                "cached": cached,
            },
            usage_metadata={
                "input_tokens": usage.input_tokens,
                "output_tokens": usage.output_tokens,
                "total_tokens": usage.input_tokens + usage.output_tokens,
            },
        )
