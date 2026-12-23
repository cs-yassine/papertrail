"""Task → guarded model, with a same-provider fallback only where config allows it (ADR-0014).

Routing follows CLAUDE.md's table; model *names* come only from config. The fallback fires on
quota exhaustion, empty completions and exhausted transient errors — never on budget, cache or
scope errors, which a different model cannot fix.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from langchain_core.language_models import LanguageModelInput
from langchain_core.messages import AIMessage
from langchain_core.runnables import Runnable

from papertrail.config import Settings, get_settings
from papertrail.domain.failures import EmptyCompletionError, QuotaExhaustedError, RetriableLLMError
from papertrail.domain.tasks import Task
from papertrail.llm.cache import CacheMode, LLMCache
from papertrail.llm.callbacks import LoggingRecorder
from papertrail.llm.client import GuardedChatModel, LLMRuntime
from papertrail.llm.clock import SystemClock
from papertrail.llm.groq_transport import GroqTransport
from papertrail.llm.ratelimit import Limits, RateLimiter
from papertrail.llm.spec import ModelSpec

Role = Literal["large", "small", "judge"]

ROUTES: dict[Task, Role] = {
    Task.REWRITE: "small",
    Task.PLAN: "small",
    Task.GRADE: "small",
    Task.ADJUDICATE: "small",
    Task.EXTRACTION: "large",
    Task.SYNTHESIZE: "large",
    Task.CRITIQUE: "small",  # overridden by config.critique_model_role (ADR-0023)
    Task.EVAL_JUDGE: "judge",
    Task.GOLD_DRAFT: "small",
}

FALLBACK_ON = (QuotaExhaustedError, EmptyCompletionError, RetriableLLMError)


def model_for(task: Task, settings: Settings) -> str:
    role = settings.critique_model_role if task is Task.CRITIQUE else ROUTES[task]
    return {
        "large": settings.model_large,
        "small": settings.model_small,
        "judge": settings.model_judge,
    }[role]


def spec_for(task: Task, model: str, settings: Settings) -> ModelSpec:
    return ModelSpec(
        model=model,
        max_tokens=settings.llm_max_tokens[task],
        reasoning_effort=settings.llm_reasoning_effort[task],
        temperature=settings.llm_temperature,
    )


def get_model(
    task: Task, runtime: LLMRuntime | None = None
) -> Runnable[LanguageModelInput, AIMessage]:
    rt = runtime or default_runtime()
    s = rt.settings
    primary = GuardedChatModel(task, spec_for(task, model_for(task, s), s), rt)
    if task not in s.llm_fallback_tasks:
        return primary
    fallback = GuardedChatModel(task, spec_for(task, s.model_fallback, s), rt)
    return primary.with_fallbacks([fallback], exceptions_to_handle=FALLBACK_ON)


@lru_cache
def default_runtime() -> LLMRuntime:
    """The process-wide runtime: real Groq transport, on-disk cache and limiter."""
    s = get_settings()
    clock = SystemClock()
    return LLMRuntime(
        settings=s,
        transport=GroqTransport(s.groq_api_key),
        cache=LLMCache(s.llm_cache_path, CacheMode(s.llm_cache_mode)),
        limiter=RateLimiter(
            s.ratelimit_store_path,
            Limits(
                rpm=s.ratelimit_rpm, rpd=s.ratelimit_rpd, tpm=s.ratelimit_tpm, tpd=s.ratelimit_tpd
            ),
            clock,
            s.ratelimit_max_inline_wait_s,
        ),
        recorder=LoggingRecorder(),
        clock=clock,
    )
