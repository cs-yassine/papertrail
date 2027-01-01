"""The only module that imports Langfuse. ``tracing`` loads it when both keys are set: importing it
takes over a second, which nobody should pay with tracing off.
"""

from __future__ import annotations

import time
from collections.abc import Mapping
from dataclasses import dataclass

from langfuse import Langfuse, LangfuseGeneration, LangfuseOtelSpanAttributes, LangfuseSpan
from opentelemetry.context import Context
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SpanExporter
from opentelemetry.trace import Span, set_span_in_context

from papertrail.config import Settings
from papertrail.llm.callbacks import CallRecord

NS = 1_000_000_000


class LangfuseClient:
    def __init__(self, s: Settings, exporter: SpanExporter | None = None) -> None:
        """``exporter`` replaces the network in tests."""
        # A provider of our own: spans from other libraries never reach Langfuse through it, and
        # ours never reach theirs. ``Tracing.close`` shuts it down, so it adds no wait at exit.
        provider = TracerProvider(
            resource=Resource.create({LangfuseOtelSpanAttributes.ENVIRONMENT: "papertrail"}),
            shutdown_on_exit=False,
        )
        self.langfuse = Langfuse(
            public_key=s.langfuse_public_key,
            secret_key=s.langfuse_secret_key,
            base_url=s.langfuse_host,
            timeout=s.langfuse_timeout_s,
            tracer_provider=provider,
            should_export_span=lambda span: True,
            span_exporter=exporter,
        )
        self._otel = provider.get_tracer("papertrail")

    def span(self, name: str, parent: Span | None, start_ns: int | None = None) -> Span:
        # An explicit context either way: a span some library left open is never our parent.
        context = Context() if parent is None else set_span_in_context(parent, Context())
        return self._otel.start_span(name, context=context, start_time=start_ns)

    def root(self, name: str, metadata: Mapping[str, object], text: str | None) -> Node:
        span = self.span(name, None)
        observation = LangfuseSpan(
            otel_span=span, langfuse_client=self.langfuse, input=text, metadata=dict(metadata)
        )
        return Node(self, span, observation)

    def shutdown(self) -> None:
        """Send what is queued. Blocks, with no limit of its own."""
        self.langfuse.shutdown()


@dataclass
class Node:
    """One open span of the tree."""

    client: LangfuseClient
    span: Span
    observation: LangfuseSpan

    def child(self, name: str) -> Node:
        span = self.client.span(name, self.span)
        observation = LangfuseSpan(otel_span=span, langfuse_client=self.client.langfuse)
        return Node(self.client, span, observation)

    def call(self, call: CallRecord) -> None:
        """A finished model call. The record arrives at its end, so its start is worked out."""
        end = time.time_ns()
        LangfuseGeneration(
            otel_span=self.client.span(call.task.value, self.span, end - int(call.latency_s * NS)),
            langfuse_client=self.client.langfuse,
            model=call.served_by,
            usage_details={"input": call.usage.input_tokens, "output": call.usage.output_tokens},
            # Unpriced is left out, never sent as $0.
            cost_details={"total": call.list_cost_usd} if call.priced else None,
            metadata={
                "prompt_version": call.prompt_version,
                "requested_model": call.requested_model,
                "reasoning_tokens": call.usage.reasoning_tokens,  # already part of output
                "latency_s": round(call.latency_s, 3),
                "cached": call.cached,
                "priced": call.priced,
                "cost_is": "list-price equivalent, real spend is $0",
            },
        ).end(end_time=end)

    def update(self, metadata: Mapping[str, object], text: str | None) -> None:
        self.observation.update(output=text, metadata=dict(metadata))

    def end(self, error: str | None = None) -> None:
        if error is not None:
            self.observation.update(level="ERROR", status_message=error)
        self.observation.end()
