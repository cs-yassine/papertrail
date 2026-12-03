"""The real ChatGroq + groq SDK path, with HTTP answered by ``httpx.MockTransport`` (no network).

This is what the scripted fake cannot check: that Groq's actual response shape yields reasoning
tokens, that rate-limit headers reach the limiter through the injected client, and that 429 /
5xx are translated at this boundary (with the SDK's own retries switched off).
"""

from __future__ import annotations

import json
from collections.abc import Callable

import httpx
import pytest
from langchain_core.messages import HumanMessage

from papertrail.domain.failures import RetriableLLMError
from papertrail.llm.groq_transport import GroqTransport
from papertrail.llm.spec import ModelSpec, RateLimitedError

SPEC = ModelSpec(model="fake-small", max_tokens=300, reasoning_effort="low", temperature=0.0)

OK_BODY = {
    "id": "chatcmpl-test",
    "object": "chat.completion",
    "created": 0,
    "model": "fake-small",
    "choices": [
        {"index": 0, "message": {"role": "assistant", "content": "ok"}, "finish_reason": "stop"}
    ],
    "usage": {
        "prompt_tokens": 78,
        "completion_tokens": 18,
        "total_tokens": 96,
        "completion_tokens_details": {"reasoning_tokens": 8},
    },
}
RATE_HEADERS = {
    "x-ratelimit-limit-tokens": "8000",
    "x-ratelimit-remaining-tokens": "7795",
    "x-ratelimit-reset-tokens": "1.537s",
}


def _transport(
    handler: Callable[[httpx.Request], httpx.Response],
) -> tuple[GroqTransport, list[httpx.Request]]:
    seen: list[httpx.Request] = []

    def record(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return handler(request)

    return GroqTransport("dummy-groq-key", http_transport=httpx.MockTransport(record)), seen


async def test_success_reports_reasoning_tokens_and_rate_headers() -> None:
    transport, seen = _transport(lambda _: httpx.Response(200, json=OK_BODY, headers=RATE_HEADERS))

    raw = await transport.complete(SPEC, [HumanMessage("hi")])

    assert raw.content == "ok"
    assert raw.finish_reason == "stop"
    assert (raw.usage.input_tokens, raw.usage.output_tokens, raw.usage.reasoning_tokens) == (
        78,
        18,
        8,
    )
    assert raw.headers["x-ratelimit-remaining-tokens"] == "7795"
    sent = json.loads(seen[0].content)
    assert sent["reasoning_effort"] == "low"
    assert sent["max_tokens"] == 300 or sent.get("max_completion_tokens") == 300


async def test_429_becomes_rate_limited_with_retry_after_and_no_sdk_retry() -> None:
    transport, seen = _transport(
        lambda _: httpx.Response(
            429, json={"error": {"message": "slow down"}}, headers={"retry-after": "2"}
        )
    )

    with pytest.raises(RateLimitedError) as exc:
        await transport.complete(SPEC, [HumanMessage("hi")])

    assert exc.value.retry_after_s == 2.0
    assert len(seen) == 1  # the SDK did not retry behind our back


async def test_5xx_becomes_retriable() -> None:
    transport, seen = _transport(lambda _: httpx.Response(503, json={"error": {"message": "busy"}}))

    with pytest.raises(RetriableLLMError):
        await transport.complete(SPEC, [HumanMessage("hi")])

    assert len(seen) == 1


async def test_4xx_other_than_429_is_not_retriable() -> None:
    transport, _ = _transport(lambda _: httpx.Response(400, json={"error": {"message": "bad"}}))

    with pytest.raises(Exception) as exc:
        await transport.complete(SPEC, [HumanMessage("hi")])

    assert not isinstance(exc.value, RetriableLLMError | RateLimitedError)
