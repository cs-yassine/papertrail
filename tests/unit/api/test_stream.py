"""``/ask`` over SSE: event order, and that a rejected draft never reaches the wire.

The agent here is the real one on a scripted transport (tests/unit/agent/kit.py). Would fail to
catch: how a real server notices a closed socket (tests/integration/test_stream_disconnect.py).
"""

from __future__ import annotations

import asyncio
import json
import sqlite3
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from papertrail.agent.answerer import AgentAnswerer
from papertrail.agent.repo import SqliteQueryRepo
from papertrail.agent.rules import DEGRADED_BANNER
from papertrail.answer.answerers import V05Answerer
from papertrail.api.answerers import (
    Answered,
    AnswerFailed,
    FakeDemoAnswerer,
    LiveDemoAnswerer,
    LoggedAnswerer,
)
from papertrail.api.app import create_app
from papertrail.api.schemas import AskResponse, ErrorBody, ErrorDetail
from papertrail.api.stream import answer_events
from papertrail.domain.failures import QuotaExhaustedError
from papertrail.retrieval.rewrite import make_rewriter, rewrite_budget
from tests.unit.agent.kit import TOPIC, Kit, critique, draft, grade, make_kit, rewrite, row
from tests.unit.api.test_app import FIXTURE, OOD, POSITIONS, FakePapers
from tests.unit.llm.fakes import LARGE, Reply, make_settings, roomy_budget

SSE = {"Accept": "text/event-stream"}
Events = list[tuple[str, dict[str, Any]]]


def _app(answerer: Any, *opt_in: Any, **settings: Any) -> FastAPI:
    return create_app(make_settings(**settings), answerer, FakePapers(), POSITIONS, opt_in=opt_in)


async def _post(app: FastAPI, body: dict[str, Any], headers: dict[str, str]) -> httpx.Response:
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://t") as c:
        return await c.post("/ask", json=body, headers=headers)


def _events(raw: str) -> Events:
    out: Events = []
    for block in raw.split("\n\n"):
        fields = dict(line.split(": ", 1) for line in block.splitlines() if line[:1] != ":")
        if fields:
            out.append((fields["event"], json.loads(fields["data"])))
    return out


async def _stream(app: FastAPI, question: str = "Is it real?", **body: Any) -> tuple[Events, str]:
    r = await _post(app, {"question": question, **body}, SSE)
    assert (r.status_code, r.headers["content-type"].split(";")[0]) == (200, "text/event-stream")
    return _events(r.text), r.text


def _stages(events: Events) -> list[str]:
    """Every event but the last must be a status."""
    assert [name for name, _ in events[:-1]] == ["status"] * (len(events) - 1)
    return [data["stage"] for _, data in events[:-1]]


def _agent(kit: Kit) -> LiveDemoAnswerer:
    return LiveDemoAnswerer(AgentAnswerer(kit.harness, kit.calls, strict=False), kit.calls, "agent")


def _v05(kit: Kit) -> LiveDemoAnswerer:
    """The real one-call answerer behind the log, on the kit's store and transport."""
    deps = kit.harness._deps
    s = deps.settings
    rewriter = make_rewriter(deps.runtime, rewrite_budget(s), s.rewrite_max_chars)
    retriever = deps.retriever.model_copy(update={"rewrite": rewriter})
    v05 = V05Answerer(
        retriever, {"t": TOPIC}, runtime=deps.runtime, calls=kit.calls, budget=roomy_budget()
    )
    positions = {"t": TOPIC.positions}
    logged = LoggedAnswerer(v05, SqliteQueryRepo(kit.log_path), kit.calls, positions)
    return LiveDemoAnswerer(logged, kit.calls)


def _log(kit: Kit, table: str = "query_log") -> list[dict[str, Any]]:
    with sqlite3.connect(kit.log_path) as db:
        db.row_factory = sqlite3.Row
        return [dict(r) for r in db.execute(f"SELECT * FROM {table}")]


async def test_the_agent_streams_its_stages_then_the_answer(tmp_path: Path) -> None:
    kit = make_kit(tmp_path, [rewrite(), grade(1, 2), critique()], [draft("A and B [1, 2].", 1, 2)])
    events, _ = await _stream(_app(_agent(kit)))
    assert _stages(events) == ["rewrite", "retrieve", "grade", "synthesize", "critique"]
    name, body = events[-1]
    assert (name, body["answer"], body["answerer"]) == ("answer", "A and B [1, 2].", "agent")
    assert (body["degraded"], body["llm_calls"]) == (False, 4)
    assert _log(kit)[0]["request_id"] == body["request_id"]


async def test_a_rejected_draft_is_never_sent(tmp_path: Path) -> None:
    bad, worse = "Unsupported zebra claim [1].", "Unsupported walrus claim [1]."
    small = [rewrite(), grade(1, 2), critique("ungrounded", "zebra is not in claim 1"), critique()]
    kit = make_kit(tmp_path / "1", small, [draft(bad, 1), draft("Sound [1].", 1)])
    events, raw = await _stream(_app(_agent(kit)))
    assert _stages(events)[-3:] == ["critique", "revise", "critique"]
    assert events[-1][1]["answer"] == "Sound [1]."
    assert "zebra" not in raw

    small = [rewrite(), grade(1, 2), critique("ungrounded", "x"), critique("ungrounded", "y")]
    kit = make_kit(tmp_path / "2", small, [draft(bad, 1), draft(worse, 1)])
    events, raw = await _stream(_app(_agent(kit)))
    body = events[-1][1]
    assert _stages(events)[-1] == "degrade"
    assert body["degraded"] and body["answer"].startswith(DEGRADED_BANNER)
    assert "zebra" not in raw and "walrus" not in raw


async def test_v05_streams_two_stages_and_logs_the_answer(tmp_path: Path) -> None:
    sides = [row("a", "real"), row("b", "an_artifact")]
    kit = make_kit(tmp_path, [rewrite("tq")], [draft("Both [1] [2].", 1, 2)], direct=sides)
    events, _ = await _stream(_app(_v05(kit)))
    assert _stages(events) == ["retrieve", "synthesize"]
    body = events[-1][1]
    assert (body["answer"], body["answerer"], body["llm_calls"]) == ("Both [1] [2].", "v05", 2)
    [logged] = _log(kit)
    assert logged["request_id"] == body["request_id"]
    assert (logged["question"], logged["status"]) == ("Is it real?", "answered")
    assert (logged["cited_claim_ids"], logged["is_conflicted"]) == ('["a", "b"]', 1)
    assert (logged["llm_calls"], logged["input_tokens"], logged["output_tokens"]) == (2, 20, 10)


async def test_v05_refusals_and_failures_are_logged_too(tmp_path: Path) -> None:
    refusal = draft("Not covered.", confidence="refused")
    kit = make_kit(tmp_path / "1", [rewrite("tq")], [refusal])
    events, _ = await _stream(_app(_v05(kit)), "Which phone?")
    assert (events[-1][0], events[-1][1]["confidence"]) == ("answer", "refused")
    [unanswered] = _log(kit, "unanswered_queries")
    assert (unanswered["question"], unanswered["reason"]) == ("Which phone?", "synthesis")
    assert unanswered["rewritten_question"] == "tq"

    kit = make_kit(tmp_path / "2", [rewrite()], [Reply(content="no"), Reply(content="no")])
    events, _ = await _stream(_app(_v05(kit)))
    assert (events[-1][0], events[-1][1]["error"]["kind"]) == ("error", "answer_failed")
    assert (_log(kit)[0]["status"], _log(kit)[0]["failure"]) == ("failed", "StructuredParseError")

    kit = make_kit(tmp_path / "3", [rewrite()], [QuotaExhaustedError(LARGE, "RPD")])
    events, _ = await _stream(_app(_v05(kit)))
    assert events[-1][1]["error"]["kind"] == "quota_exhausted"
    assert _log(kit)[0]["failure"] == "QuotaExhaustedError"


async def test_a_log_that_cannot_open_spends_nothing_and_one_that_breaks_later_costs_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def broken(*args: Any) -> None:
        raise sqlite3.OperationalError("disk I/O error")

    with monkeypatch.context() as m:
        m.setattr(SqliteQueryRepo, "start", broken)
        kit = make_kit(tmp_path / "1", [rewrite()], [draft("A [1].", 1)])
        events, raw = await _stream(_app(_v05(kit)))
        assert (events[-1][1]["error"]["kind"], kit.transport.calls) == ("internal", [])
        assert "disk" not in raw
    monkeypatch.setattr(SqliteQueryRepo, "finish", broken)
    kit = make_kit(tmp_path / "2", [rewrite()], [draft("A [1].", 1)])
    events, _ = await _stream(_app(_v05(kit)))
    assert events[-1][1]["answer"] == "A [1]."


class _Breaks:
    """Enters one stage, then fails."""

    kind = "v05"

    def __init__(self, exc: Exception) -> None:
        self.exc = exc

    async def ask(self, question: str, *, request_id: str, on_stage: Any) -> Answered:
        on_stage("retrieve")
        raise self.exc


@pytest.mark.parametrize(
    ("exc", "kind"),
    [
        (QuotaExhaustedError("secret-model", "tpd"), "quota_exhausted"),
        (AnswerFailed("secret"), "answer_failed"),
        (RuntimeError("secret internal detail at line 42"), "internal"),
    ],
)
async def test_a_failure_midway_is_one_structured_error(exc: Exception, kind: str) -> None:
    r = await _post(_app(_Breaks(exc)), {"question": "q"}, SSE)
    events = _events(r.text)
    assert _stages(events) == ["retrieve"]
    name, body = events[-1]
    assert (name, body["error"]["kind"]) == ("error", kind)
    assert body["error"]["request_id"] == r.headers["X-Request-ID"]
    assert "secret" not in r.text and "Traceback" not in r.text


async def test_bad_requests_are_refused_before_a_stream_opens() -> None:
    app = _app(
        FakeDemoAnswerer(FIXTURE), api_ask_rate_limit="3/minute"
    )  # a malformed body is not counted
    got = []
    for body in (
        {"question": "x" * 501},
        {"question": " "},
        {"question": "q", "engine": "agent"},
        {"question": "q", "engine": "gpt"},
        {"question": "q"},
    ):
        r = await _post(app, body, SSE)
        assert r.headers["content-type"] == "application/json"
        got.append((r.status_code, r.json()["error"]["kind"]))
    assert got == [
        (422, "question_too_long"),
        (422, "invalid_request"),
        (422, "engine_unavailable"),
        (422, "invalid_request"),
        (429, "rate_limited"),
    ]


async def test_the_agent_answers_only_when_asked_for(tmp_path: Path) -> None:
    v05 = make_kit(tmp_path / "1", [rewrite()], [draft("One call [1].", 1)])
    small = [rewrite(), grade(1, 2), critique()]
    agent = make_kit(tmp_path / "2", small, [draft("Checked [1].", 1)])
    app = _app(_v05(v05), _agent(agent))
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://t") as c:
        health = (await c.get("/health")).json()
    assert (health["answerer"], health["engines"]) == ("v05", ["v05", "agent"])
    assert (await _stream(app))[0][-1][1]["answer"] == "One call [1]."
    assert agent.transport.calls == []
    assert (await _stream(app, engine="agent"))[0][-1][1]["answer"] == "Checked [1]."


async def test_a_refusal_streams_as_an_answer() -> None:
    events, _ = await _stream(_app(FakeDemoAnswerer(FIXTURE)), OOD)
    assert (events[-1][0], events[-1][1]["confidence"]) == ("answer", "refused")


async def test_overlapping_questions_queue_and_keep_their_own_events(tmp_path: Path) -> None:
    small = [rewrite(), grade(1, 2), critique()]
    kit = make_kit(tmp_path, [*small, rewrite()], [draft("Agent [1].", 1), draft("V05 [2].", 2)])
    lock = asyncio.Lock()
    agent = AgentAnswerer(kit.harness, kit.calls, strict=False)
    first = LiveDemoAnswerer(agent, kit.calls, "agent", lock)
    second = _v05(kit)
    second._lock = lock
    app = _app(second, first)
    (a, _), (b, _) = await asyncio.gather(_stream(app, engine="agent"), _stream(app))
    assert (a[-1][1]["answer"], a[-1][1]["llm_calls"]) == ("Agent [1].", 4)
    assert (b[-1][1]["answer"], b[-1][1]["llm_calls"]) == ("V05 [2].", 2)
    assert "queued" not in _stages(a)
    assert _stages(b) == ["queued", "retrieve", "synthesize"]


async def test_a_departed_client_stops_the_work_and_idle_streams_stay_alive() -> None:
    lock, left, cancelled = asyncio.Lock(), False, []

    async def work(on_stage: Any) -> AskResponse:
        async with lock:
            on_stage("retrieve")
            try:
                await asyncio.sleep(30)
            except asyncio.CancelledError:
                cancelled.append(True)
                raise
        raise AssertionError("not cancelled")

    async def gone() -> bool:
        return left

    def failed(exc: Exception) -> ErrorBody:
        return ErrorBody(error=ErrorDetail(kind="k", message="m", request_id="r"))

    events = answer_events(work, failed, gone, 0.1)
    assert (await anext(events)).startswith(b"event: status")
    assert (await anext(events)).startswith(b":")
    left = True
    assert [e async for e in events] == []
    assert cancelled == [True] and not lock.locked()
