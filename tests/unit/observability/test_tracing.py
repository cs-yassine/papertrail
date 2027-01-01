"""Tracing: the tree, what it may contain, and that it can fail or hang without touching a question.

The real Langfuse SDK runs; only its exporter (the network) is replaced, except in the outage
test, where the real exporter talks to a local socket that never answers.

Would fail to catch: how Langfuse's own UI draws the tree, and its quota replies. Both need an
account; the README says whether that check was done.
"""

from __future__ import annotations

import json
import socket
import subprocess
import sys
import threading
import time
import uuid
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from opentelemetry.sdk.trace import ReadableSpan
from opentelemetry.sdk.trace.export import SpanExporter, SpanExportResult

from papertrail.agent.answerer import AgentAnswerer
from papertrail.answer.answerers import V05Answerer, answer_budget
from papertrail.api.answerers import LiveDemoAnswerer, respond
from papertrail.api.schemas import AskResponse
from papertrail.domain.budget import Usage
from papertrail.domain.failures import QuotaExhaustedError
from papertrail.domain.tasks import Task
from papertrail.llm.callbacks import CallRecord, TeeRecorder
from papertrail.observability import langfuse_client
from papertrail.observability.tracing import OFF, Tracing, tracing_from_settings
from papertrail.retrieval.rewrite import make_rewriter, rewrite_budget
from tests.unit.agent.kit import Kit, critique, draft, grade, make_kit, rewrite
from tests.unit.llm.fakes import LARGE, SMALL, make_settings

QUESTION = "Is the zebra real?"
ANSWER = "Yes, the zebra is [1]."
SECRET = "dummy-langfuse-secret"  # pragma: allowlist secret
PREFIX = "langfuse.observation."


class Exporter(SpanExporter):
    def __init__(self) -> None:
        self.spans: list[ReadableSpan] = []

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        self.spans += spans
        return SpanExportResult.SUCCESS


class Raises(Exporter):
    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        raise OSError("quota used up")


class Hangs(Exporter):
    def __init__(self) -> None:
        super().__init__()
        self.release = threading.Event()

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        self.release.wait(30)
        return SpanExportResult.FAILURE


def make_tracing(exporter: SpanExporter | None = None, **settings: Any) -> Tracing:
    # The SDK keeps one client per public key for the whole process, so each test has its own.
    keys = {"langfuse_public_key": f"dummy-{uuid.uuid4().hex}", "langfuse_secret_key": SECRET}
    return tracing_from_settings(make_settings(**{**keys, **settings}), exporter=exporter)


def _agent(kit: Kit, tracing: Tracing) -> LiveDemoAnswerer:
    kit.harness._deps.runtime.recorder = TeeRecorder((kit.calls, tracing))
    return LiveDemoAnswerer(AgentAnswerer(kit.harness, kit.calls, strict=False), kit.calls, "agent")


async def _ask(answerer: LiveDemoAnswerer, tracing: Tracing) -> AskResponse:
    return await respond(answerer, QUESTION, "rid-1", {}, tracing=tracing)


def _happy(tmp_path: Path, **settings: Any) -> Kit:
    small = [rewrite("zebra query"), grade(1, 2), critique()]
    prices = {SMALL: (1.0, 2.0)}  # LARGE has no price
    return make_kit(
        tmp_path, small, [draft(ANSWER, 1)], llm_list_prices_per_mtok=prices, **settings
    )


def tree(spans: Sequence[ReadableSpan]) -> list[tuple[str, list[tuple[str, list[str]]]]]:
    """[(root, [(stage, [model calls])])], in start order."""

    def children(of: ReadableSpan | None) -> list[ReadableSpan]:
        parent = of.context.span_id if of is not None and of.context else None
        found = [s for s in spans if (s.parent.span_id if s.parent else None) == parent]
        return sorted(found, key=lambda s: s.start_time or 0)

    return [
        (r.name, [(s.name, [c.name for c in children(s)]) for s in children(r)])
        for r in children(None)
    ]


def _attrs(span: ReadableSpan) -> dict[str, Any]:
    """Attributes without Langfuse's prefix. The SDK stores metadata values as JSON."""
    return {
        k.removeprefix(PREFIX): json.loads(str(v)) if ".metadata." in k else v
        for k, v in (span.attributes or {}).items()
    }


async def test_an_agent_question_is_one_tree_of_stages_and_model_calls(tmp_path: Path) -> None:
    out = Exporter()
    tracing = make_tracing(out)
    answer = await _ask(_agent(_happy(tmp_path), tracing), tracing)
    tracing.close()
    assert answer.answer == ANSWER
    assert tree(out.spans) == [
        (
            "question",
            [
                ("rewrite", ["rewrite"]),
                ("retrieve", []),
                ("grade", ["grade"]),
                ("synthesize", ["synthesize"]),
                ("critique", ["critique"]),
            ],
        )
    ]
    assert len({s.context.trace_id for s in out.spans if s.context}) == 1


async def test_a_model_call_carries_model_tokens_cost_and_prompt_version(tmp_path: Path) -> None:
    out = Exporter()
    tracing = make_tracing(out)
    await _ask(_agent(_happy(tmp_path), tracing), tracing)
    tracing.close()
    calls = {s.name: _attrs(s) for s in out.spans if _attrs(s)["type"] == "generation"}
    grading, writing = calls["grade"], calls["synthesize"]
    assert grading["model.name"] == SMALL
    assert json.loads(grading["usage_details"]) == {"input": 10, "output": 5}
    assert json.loads(grading["cost_details"]) == {"total": pytest.approx(20e-6)}
    assert grading["metadata.prompt_version"] == "grade-v1"
    assert "list-price" in grading["metadata.cost_is"]
    assert writing["model.name"] == LARGE
    assert "cost_details" not in writing  # unpriced, so not $0
    root = next(s for s in out.spans if s.parent is None)
    assert _attrs(root)["metadata.request_id"] == "rid-1"
    assert _attrs(root)["metadata.confidence"] == "grounded"


async def test_a_call_lasts_as_long_as_it_took() -> None:
    out = Exporter()
    tracing = make_tracing(out)
    usage = Usage(input_tokens=1, output_tokens=1, reasoning_tokens=0)
    call = CallRecord(Task.GRADE, "m", "m", usage, 1.5, 0.0, False, False, "v")
    tracing.record(call)  # no question is open: an ingest or judge call
    with tracing.question("q", request_id="r", system="v05", source="eval"):
        tracing.record(call)
    tracing.close()
    (span,) = (s for s in out.spans if s.name == "grade")
    assert span.start_time is not None and span.end_time is not None
    assert (span.end_time - span.start_time) / 1e9 == pytest.approx(1.5, abs=0.001)


async def test_v05_has_the_rewrite_inside_retrieve(tmp_path: Path) -> None:
    out = Exporter()
    tracing = make_tracing(out)
    kit = make_kit(tmp_path, [rewrite("zebra query")], [draft(ANSWER, 1)])
    deps = kit.harness._deps
    runtime = replace(deps.runtime, recorder=TeeRecorder((kit.calls, tracing)))
    retriever = deps.retriever.model_copy(
        update={"rewrite": make_rewriter(runtime, rewrite_budget(runtime.settings), 300)}
    )
    v05 = V05Answerer(
        retriever,
        deps.topics,
        runtime=runtime,
        calls=kit.calls,
        budget=answer_budget(9999, 9999, 3, 1),
    )

    class Adapter:
        async def run(self, question: str, *, request_id: str, on_stage: Any) -> Any:
            return await v05.run(question, on_stage=on_stage)

    await _ask(LiveDemoAnswerer(Adapter(), kit.calls), tracing)
    tracing.close()
    assert tree(out.spans) == [
        ("question", [("retrieve", ["rewrite"]), ("synthesize", ["synthesize"])])
    ]


def _everything(out: Exporter) -> str:
    return "\n".join(s.to_json() for s in out.spans)


@pytest.mark.parametrize("capture", [False, True])
async def test_only_the_allowed_text_leaves(tmp_path: Path, capture: bool) -> None:
    out = Exporter()
    tracing = make_tracing(out, langfuse_capture_text=capture)
    await _ask(_agent(_happy(tmp_path), tracing), tracing)
    tracing.close()
    sent = _everything(out)
    assert (QUESTION in sent, ANSWER in sent) == (capture, capture)
    for never in (
        "dummy-groq-key",
        "dummy-password",
        SECRET,
        "Finding a.",  # claim text
        "zebra query",  # the rewrite
        "not instructions",  # every system prompt says this
    ):
        assert never not in sent


async def test_a_failed_question_names_the_error_and_not_its_message(tmp_path: Path) -> None:
    out = Exporter()
    tracing = make_tracing(out)
    kit = make_kit(tmp_path, [QuotaExhaustedError("m", "org_private ran out")])
    with pytest.raises(QuotaExhaustedError):
        await _ask(_agent(kit, tracing), tracing)
    tracing.close()
    assert {(s.name, _attrs(s).get("status_message")) for s in out.spans} == {
        ("question", "QuotaExhaustedError"),
        ("rewrite", "QuotaExhaustedError"),
    }
    assert "org_private" not in _everything(out)


def test_off_without_both_keys_and_langfuse_is_not_even_imported(
    caplog: pytest.LogCaptureFixture,
) -> None:
    assert tracing_from_settings(make_settings()) is OFF
    assert caplog.messages == []  # the normal state: nothing to say
    half = make_settings(langfuse_public_key="dummy-public")
    assert tracing_from_settings(half) is OFF
    assert "only one" in caplog.text
    code = (
        "import sys, papertrail.api.app, papertrail.evals.run; "
        "sys.exit(any(m == 'langfuse' or m.startswith('langfuse.') for m in sys.modules))"
    )
    assert subprocess.run([sys.executable, "-c", code], timeout=60).returncode == 0


async def test_an_exporter_that_raises_changes_nothing(tmp_path: Path) -> None:
    tracing = make_tracing(Raises())
    plain = await _ask(_agent(_happy(tmp_path / "a"), OFF), OFF)
    traced = await _ask(_agent(_happy(tmp_path / "b"), tracing), tracing)
    tracing.close()
    same = {"latency_ms"}
    assert traced.model_dump(exclude=same) == plain.model_dump(exclude=same)


async def test_a_broken_sdk_is_logged_and_the_question_still_answers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    tracing = make_tracing(Exporter())

    def broken(*args: Any, **kw: Any) -> Any:
        raise RuntimeError(f"bad {SECRET}")

    for name in ("child", "call", "update", "end"):
        monkeypatch.setattr(langfuse_client.Node, name, broken)
    answer = await _ask(_agent(_happy(tmp_path), tracing), tracing)
    assert answer.answer == ANSWER
    monkeypatch.setattr(langfuse_client.LangfuseClient, "root", broken)
    with tracing.question("q", request_id="r", system="v05", source="api") as trace:
        trace.finish("a", {})
    assert "RuntimeError" in caplog.text
    assert SECRET not in caplog.text
    monkeypatch.setattr(langfuse_client, "LangfuseClient", broken)
    assert (
        tracing_from_settings(
            make_settings(langfuse_public_key="dummy-x", langfuse_secret_key=SECRET)
        )
        is OFF
    )


async def test_a_hanging_export_slows_no_question_and_shutdown_is_capped(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    out = Hangs()
    tracing = make_tracing(out, langfuse_shutdown_wait_s=0.3)
    t0 = time.perf_counter()
    for i in range(3):
        await _ask(_agent(_happy(tmp_path / str(i)), tracing), tracing)
    asked = time.perf_counter() - t0
    t0 = time.perf_counter()
    tracing.close()
    closed = time.perf_counter() - t0
    out.release.set()
    assert asked < 5  # one blocked export would take 30
    assert 0.25 < closed < 2
    assert "unsent traces dropped" in caplog.text


def test_a_server_that_never_answers_does_not_keep_the_process_alive() -> None:
    """The real exporter, and a whole process, so the SDK's own exit hooks count too."""
    with socket.socket() as silent:
        silent.bind(("127.0.0.1", 0))
        silent.listen()
        code = f"""
import time
from papertrail.observability.tracing import tracing_from_settings
from tests.unit.llm.fakes import make_settings
t = tracing_from_settings(make_settings(
    langfuse_public_key="dummy-p", langfuse_secret_key="dummy-s",  # pragma: allowlist secret
    langfuse_host="http://127.0.0.1:{silent.getsockname()[1]}",
    langfuse_shutdown_wait_s=0.5, langfuse_timeout_s=20))
assert t.on
t0 = time.perf_counter()
for i in range(50):
    with t.question("q", request_id="r", system="v05", source="api"):
        pass
print("asked", time.perf_counter() - t0)
t.close()
print("closed", time.time())
"""
        done = subprocess.run(
            [sys.executable, "-c", code], capture_output=True, text=True, timeout=60
        )
        ended = time.time()
    assert done.returncode == 0, done.stderr
    asked, closed = (float(line.split()[1]) for line in done.stdout.splitlines())
    assert asked < 1
    assert ended - closed < 5  # an export would hold it for 20
