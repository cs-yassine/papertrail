"""The one place PaperTrail talks to Groq.

Wraps ``ChatGroq`` with the SDK's own retries disabled (retries are the client's job, so
they can be counted and bounded), and an injected ``httpx`` client whose response hook
captures ``x-ratelimit-*`` / ``retry-after`` headers for the rate limiter. The hook writes
into a per-call ``ContextVar`` sink, so concurrent calls never mix up each other's headers.

Errors are translated at this boundary: 429 → ``RateLimitedError``; 5xx, network and timeout
→ ``RetriableLLMError``; anything else (400, 401, ...) propagates unchanged, because
retrying it cannot help.
"""

from __future__ import annotations

from collections.abc import Sequence
from contextvars import ContextVar

import groq
import httpx
from langchain_core.messages import BaseMessage
from langchain_groq import ChatGroq
from pydantic import SecretStr

from papertrail.domain.budget import Usage
from papertrail.domain.failures import RetriableLLMError
from papertrail.llm.ratelimit import parse_duration_s
from papertrail.llm.spec import ModelSpec, RateLimitedError, RawCompletion

_CAPTURED_PREFIXES = ("x-ratelimit-", "retry-after")
_SERVER_ERROR = 500

_header_sink: ContextVar[dict[str, str] | None] = ContextVar("groq_headers", default=None)


def _rate_headers(headers: httpx.Headers) -> dict[str, str]:
    return {k.lower(): v for k, v in headers.items() if k.lower().startswith(_CAPTURED_PREFIXES)}


async def _capture_headers(response: httpx.Response) -> None:
    sink = _header_sink.get()
    if sink is not None:
        sink.update(_rate_headers(response.headers))


class GroqTransport:
    def __init__(
        self, api_key: str, http_transport: httpx.AsyncBaseTransport | None = None
    ) -> None:
        self._api_key = SecretStr(api_key)
        self._http = httpx.AsyncClient(
            transport=http_transport, event_hooks={"response": [_capture_headers]}
        )
        self._models: dict[ModelSpec, ChatGroq] = {}

    def _chat(self, spec: ModelSpec) -> ChatGroq:
        if spec not in self._models:
            self._models[spec] = ChatGroq(
                model_name=spec.model,
                api_key=self._api_key,
                http_async_client=self._http,
                max_tokens=spec.max_tokens,
                reasoning_effort=spec.reasoning_effort,
                temperature=spec.temperature,
                max_retries=0,
            )
        return self._models[spec]

    async def complete(self, spec: ModelSpec, messages: Sequence[BaseMessage]) -> RawCompletion:
        sink: dict[str, str] = {}
        token = _header_sink.set(sink)
        try:
            message = await self._chat(spec).ainvoke(list(messages))
        except groq.RateLimitError as exc:
            headers = _rate_headers(exc.response.headers)
            raise RateLimitedError(parse_duration_s(headers.get("retry-after")), headers) from exc
        except groq.APIStatusError as exc:
            if exc.status_code >= _SERVER_ERROR:
                raise RetriableLLMError(f"Groq {exc.status_code} for {spec.model}") from exc
            raise
        except groq.APIConnectionError as exc:  # includes APITimeoutError
            raise RetriableLLMError(f"Groq connection error for {spec.model}") from exc
        finally:
            _header_sink.reset(token)

        meta = message.usage_metadata
        usage = Usage(input_tokens=0, output_tokens=0)
        if meta is not None:
            details = meta.get("output_token_details")
            usage = Usage(
                input_tokens=meta["input_tokens"],
                output_tokens=meta["output_tokens"],
                reasoning_tokens=(details.get("reasoning") or 0) if details else 0,
            )
        return RawCompletion(
            content=message.text,
            finish_reason=message.response_metadata.get("finish_reason"),
            usage=usage,
            served_by=str(message.response_metadata.get("model_name") or spec.model),
            headers=sink,
        )

    async def aclose(self) -> None:
        await self._http.aclose()
