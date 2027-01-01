"""Demo API over the fixture answerer and a fake paper source: no network, no graph, no LLM.

Would fail to catch: the live V05Answerer's behaviour on the real graph (the v05 eval row and
the manual browser check cover it) and slowapi behind a proxy (not deployed in v0.5).
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from papertrail import catalog
from papertrail.agent.answerer import AgentAnswerer
from papertrail.answer.answerers import AnswerResult, V05Answerer
from papertrail.api.answerers import (
    Answered,
    AnswerFailed,
    FakeDemoAnswerer,
    LiveDemoAnswerer,
)
from papertrail.api.app import create_app
from papertrail.api.schemas import PaperClaim, PaperResponse
from papertrail.domain.answer import Card
from papertrail.domain.budget import Usage
from papertrail.domain.evals import SystemAnswer
from papertrail.domain.failures import QuotaExhaustedError
from papertrail.domain.tasks import Task
from papertrail.llm.callbacks import CallRecord, ListRecorder
from tests.unit.agent.kit import critique, draft, grade, make_kit, rewrite
from tests.unit.llm.fakes import make_settings

FIXTURE = Path("tests/fixtures/demo_answers.json")
POSITIONS = {t: d.positions for t, d in catalog.load_topics(Path("data/topics.yaml")).items()}
EMERGENCE = "Are emergent abilities in LLMs real?"
RAG = "Does retrieval still help with long context windows?"
COT = "Does chain-of-thought reflect how the model actually reasons?"
OOD = "What is the best recipe for sourdough bread?"


class FakePapers:
    async def paper(self, arxiv_id: str) -> PaperResponse | None:
        if arxiv_id != "2206.07682v2":
            return None
        claim = PaperClaim(claim_id="h", text="t", section="abstract", kind="finding")
        return PaperResponse(
            arxiv_id=arxiv_id,
            title="Emergent Abilities",
            year="2022",
            topic="emergent_abilities",
            stance="real",
            claims=[claim],
        )


class Raising:
    kind = "fake"

    def __init__(self, exc: Exception) -> None:
        self.exc = exc

    async def ask(self, question: str, **kw: Any) -> Answered:
        raise self.exc


def _app(answerer: Any = None, **settings: Any) -> FastAPI:
    return create_app(
        make_settings(**settings), answerer or FakeDemoAnswerer(FIXTURE), FakePapers(), POSITIONS
    )


@pytest.fixture
async def client() -> AsyncIterator[httpx.AsyncClient]:
    async with httpx.AsyncClient(transport=httpx.ASGITransport(_app()), base_url="http://t") as c:
        yield c


async def _ask(c: httpx.AsyncClient, q: str) -> httpx.Response:
    return await c.post("/ask", json={"question": q})


async def test_health_says_answers_are_fixtures(client: httpx.AsyncClient) -> None:
    r = await client.get("/health")
    assert r.json() == {
        "status": "ok",
        "answerer": "fake",
        "engines": ["fake"],
        "fixture_answers": True,
    }


@pytest.mark.parametrize("question", [EMERGENCE, RAG])
async def test_a_two_sided_answer_is_conflicted_by_stance(
    client: httpx.AsyncClient, question: str
) -> None:
    body = (await _ask(client, question)).json()
    assert (body["confidence"], body["is_conflicted"], body["answerer"]) == (
        "grounded",
        True,
        "fake",
    )
    topic = body["citations"][0]["topic"]
    assert {c["stance"] for c in body["citations"]} == set(body["positions"][topic])
    assert (body["llm_calls"], body["cost_list_price_usd"]) == (0, 0.0)
    for c in body["citations"]:
        assert f"[{c['n']}]" in body["answer"]


async def test_one_sided_and_hedged_answers_are_not_conflicted(client: httpx.AsyncClient) -> None:
    cot = (await _ask(client, COT)).json()
    assert (cot["confidence"], cot["is_conflicted"]) == ("grounded", False)
    hedged = (
        await _ask(client, "does instruction tuning change how models use in-context examples")
    ).json()
    assert (hedged["confidence"], len(hedged["citations"])) == ("hedged", 1)


async def test_a_refusal_is_a_normal_answer_not_an_error(client: httpx.AsyncClient) -> None:
    for q in (OOD, "an unknown question"):
        r = await _ask(client, q)
        assert r.status_code == 200
        assert (r.json()["confidence"], r.json()["citations"]) == ("refused", [])


async def test_errors_are_structured_and_carry_the_request_id(client: httpx.AsyncClient) -> None:
    r = await _ask(client, "x" * 501)
    err = r.json()["error"]
    assert (r.status_code, err["kind"]) == (422, "question_too_long")
    assert err["request_id"] == r.headers["X-Request-ID"]
    r = await client.post("/ask", json={"nope": 1})
    assert (r.status_code, r.json()["error"]["kind"]) == (422, "invalid_request")
    r = await _ask(client, "   ")
    assert r.json()["error"]["kind"] == "invalid_request"


@pytest.mark.parametrize(
    ("exc", "status", "kind"),
    [
        (QuotaExhaustedError("secret-model", "tpd"), 503, "quota_exhausted"),
        (AnswerFailed("StructuredParseError"), 503, "answer_failed"),
        (RuntimeError("secret internal detail at line 42"), 500, "internal"),
    ],
)
async def test_failures_never_leak_internals(exc: Exception, status: int, kind: str) -> None:
    transport = httpx.ASGITransport(_app(Raising(exc)), raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
        r = await _ask(c, "q")
    assert (r.status_code, r.json()["error"]["kind"]) == (status, kind)
    assert "secret" not in r.text and "Traceback" not in r.text


async def test_ask_is_rate_limited() -> None:
    app = _app(api_ask_rate_limit="2/minute")
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://t") as c:
        codes = [(await _ask(c, OOD)).status_code for _ in range(3)]
    assert codes == [200, 200, 429]


async def test_cors_allows_only_the_ui_origin(client: httpx.AsyncClient) -> None:
    def pre(origin: str) -> dict[str, str]:
        return {"Origin": origin, "Access-Control-Request-Method": "POST"}

    ok = await client.options("/ask", headers=pre("http://localhost:5173"))
    bad = await client.options("/ask", headers=pre("http://evil.example"))
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert "access-control-allow-origin" not in bad.headers


async def test_papers_found_and_not_found(client: httpx.AsyncClient) -> None:
    assert (await client.get("/papers/2206.07682v2")).json()["stance"] == "real"
    r = await client.get("/papers/0000.00000")
    assert (r.status_code, r.json()["error"]["kind"]) == (404, "not_found")


def test_fixtures_are_marked_dev_only_and_cover_every_state() -> None:
    import json

    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert "Never screenshot" in data["note"]
    assert {a["confidence"] for a in data["answers"]} == {"grounded", "hedged", "refused"}
    assert any(a.get("degraded") for a in data["answers"])


def _record() -> CallRecord:
    return CallRecord(
        Task.SYNTHESIZE,
        "m",
        "m",
        Usage(input_tokens=1, output_tokens=1),
        0.1,
        0.0,
        False,
        False,
        "v",
    )


class _ScriptedV05(V05Answerer):
    def __init__(self, result: AnswerResult, calls: ListRecorder) -> None:
        self.result, self.calls = result, calls

    async def run(self, question: str, **kw: Any) -> AnswerResult:
        self.calls.calls.append(_record())
        return self.result


def _result(**answer: Any) -> AnswerResult:
    card = Card(
        3, "h3", "Claim three.", "P", "2024", "a1", "abstract", "emergent_abilities", "real"
    )
    fields: dict[str, Any] = {
        "retrieved": ("h3",),
        "answer": "Yes [3].",
        "cited": ("h3",),
        "refused": False,
        "llm_calls": 1,
        "list_cost_usd": 0.0,
        "priced": False,
        "confidence": "grounded",
        **answer,
    }
    return AnswerResult("q", (card,), SystemAnswer(**fields))


async def test_live_answerer_maps_cited_cards_and_empties_its_recorder() -> None:
    calls = ListRecorder()
    live = LiveDemoAnswerer(_ScriptedV05(_result(), calls), calls)
    got = await live.ask("q", request_id="r")
    assert [(c.n, c.claim_id, c.stance) for c in got.citations] == [(3, "h3", "real")]
    assert (got.cost_list_price_usd, got.llm_calls) == (None, 1)  # unpriced: no fake $0
    assert calls.calls == []


async def test_live_answerer_turns_a_failed_synthesis_into_an_error() -> None:
    calls = ListRecorder()
    failed = _result(answer="", cited=(), confidence=None, error="EmptyCompletionError")
    with pytest.raises(AnswerFailed):
        await LiveDemoAnswerer(_ScriptedV05(failed, calls), calls).ask("q", request_id="r")
    assert calls.calls == []


async def test_the_agent_serves_behind_the_same_response(tmp_path: Path) -> None:
    small = [rewrite(), grade(1, 2), critique()]
    kit = make_kit(tmp_path, small, [draft("A and B [1, 2].", 1, 2)])
    agent = AgentAnswerer(kit.harness, kit.calls, strict=False)
    app = _app(LiveDemoAnswerer(agent, kit.calls, kind="agent"))
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://t") as c:
        assert (await c.get("/health")).json()["answerer"] == "agent"
        body = (await _ask(c, "Is it real?")).json()
    assert (body["answer"], body["confidence"]) == ("A and B [1, 2].", "grounded")
    assert (body["answerer"], body["llm_calls"]) == ("agent", 4)
    assert [x["claim_id"] for x in body["citations"]] == ["a", "b"]
