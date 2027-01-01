"""The MCP tools through a real MCP client, in process, on a fake graph.

Would fail to catch: Cypher errors (tests/integration/test_retrieval.py, test_mcp_server.py) and
how a given desktop client starts the process.
"""

from __future__ import annotations

import asyncio
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from mcp import Client
from mcp.types import CallToolResult, TextContent
from neo4j.exceptions import ServiceUnavailable

from papertrail.mcp_server.tools import NOTICE
from tests.unit.mcp_server.kit import PAPER_ID, FakePapers, make_server

ROOT = Path(__file__).resolve().parents[3]


class GraphDown(ServiceUnavailable):
    """The driver's own constructors are untyped."""

    def __init__(self, message: str) -> None:
        Exception.__init__(self, message)


async def _call(tool: str, args: dict[str, Any], **kw: Any) -> CallToolResult:
    async with Client(make_server(**kw)) as client:
        return await client.call_tool(tool, args)


def _ok(result: CallToolResult) -> dict[str, Any]:
    assert not result.is_error
    assert result.structured_content is not None
    return dict(result.structured_content)


def _error(result: CallToolResult) -> dict[str, str]:
    assert result.is_error
    assert result.structured_content is not None
    (block,) = result.content
    assert isinstance(block, TextContent)
    assert json.loads(block.text) == result.structured_content  # a text-only client sees it too
    error: dict[str, str] = result.structured_content["error"]
    assert set(error) == {"kind", "message"}
    return error


async def test_exactly_three_tools_all_marked_read_only() -> None:
    async with Client(make_server()) as client:
        tools = (await client.list_tools()).tools
    assert [t.name for t in tools] == ["search_claims", "get_paper", "find_positions"]
    for t in tools:
        assert t.annotations is not None
        assert t.annotations.read_only_hint is True
        assert t.annotations.destructive_hint is False
    assert "Is it real?" in (tools[2].description or "")  # the topics are listed


async def test_search_returns_claims_with_their_paper_and_how_they_were_found() -> None:
    body = _ok(await _call("search_claims", {"query": " is it real "}))
    assert body["notice"] == NOTICE
    assert [(c["claim_id"], c["found_by"]) for c in body["claims"]] == [
        ("a", "direct"),
        ("b", "direct"),
        ("x", "stance"),
    ]
    assert body["claims"][0]["arxiv_id"] == "p-a"
    assert body["claims"][2]["paper_position"] == "an_artifact"


async def test_positions_have_both_sides_and_say_who_curated_them() -> None:
    body = _ok(await _call("find_positions", {"topic": "t"}, mcp_position_max_papers=2))
    assert "author" in body["curation"]
    real, artifact = body["sides"]
    assert (real["position"], artifact["position"]) == ("real", "an_artifact")
    assert (real["papers_total"], len(real["papers"])) == (3, 2)  # capped, and it says so
    assert [c["claim_id"] for c in artifact["top_claims"]] == ["x"]
    assert body["neutral_papers"] == 1


async def test_a_long_paper_is_capped_and_reports_its_total() -> None:
    args = {"arxiv_id": PAPER_ID}
    body = _ok(await _call("get_paper", args, papers=FakePapers(claims=9), mcp_paper_max_claims=4))
    assert (body["claims_total"], len(body["claims"])) == (9, 4)


@pytest.mark.parametrize(
    ("tool", "args", "kind"),
    [
        ("search_claims", {"query": "  "}, "invalid_request"),
        ("search_claims", {"query": "x" * 11}, "invalid_request"),
        ("search_claims", {}, "invalid_request"),
        ("search_claims", {"query": {"a": 1}}, "invalid_request"),
        ("get_paper", {"arxiv_id": "2206.07682v2' OR 1=1"}, "invalid_request"),
        ("get_paper", {"arxiv_id": "2206.07682v3"}, "not_found"),
        ("find_positions", {"topic": "unknown"}, "not_found"),
        ("no_such_tool", {}, "not_found"),
    ],
)
async def test_bad_calls_get_a_structured_error(tool: str, args: dict[str, Any], kind: str) -> None:
    assert _error(await _call(tool, args, mcp_max_query_chars=10))["kind"] == kind


@pytest.mark.parametrize(
    ("error", "kind"),
    [
        (GraphDown("cannot reach bolt://db.internal:7687"), "graph_unavailable"),
        (RuntimeError("secret detail in module.py line 3"), "internal"),
    ],
)
async def test_a_failure_inside_never_shows_its_cause(error: Exception, kind: str) -> None:
    papers = FakePapers(error)
    got = _error(await _call("get_paper", {"arxiv_id": PAPER_ID}, papers=papers))
    assert papers.asked == [PAPER_ID]
    assert got["kind"] == kind
    for leak in ("Traceback", "db.internal", "secret detail", "module.py"):
        assert leak not in got["message"]


async def test_the_retriever_loads_once_and_only_when_needed() -> None:
    loads: list[str] = []
    async with Client(make_server(loads=loads)) as client:
        await client.call_tool("get_paper", {"arxiv_id": PAPER_ID})
        assert loads == []
        await asyncio.gather(
            *(client.call_tool("search_claims", {"query": f"q{i}"}) for i in range(3))
        )
    assert loads == ["loaded"]


def test_stdout_carries_only_protocol_messages() -> None:
    """The fake paper source prints on every lookup."""
    hello = {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "test", "version": "0"},
    }
    messages = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": hello},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": "get_paper", "arguments": {"arxiv_id": PAPER_ID}},
        },
    ]
    proc = subprocess.Popen(
        [sys.executable, "-m", "tests.unit.mcp_server.kit"],
        cwd=ROOT,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    )
    assert proc.stdin is not None and proc.stdout is not None
    try:
        for m in messages:
            proc.stdin.write(json.dumps(m) + "\n")
        proc.stdin.flush()
        lines = [proc.stdout.readline(), proc.stdout.readline()]
        rest, stderr = proc.communicate(timeout=30)  # closes stdin, which stops the server
    finally:
        proc.kill()
    replies = [json.loads(line) for line in [*lines, *rest.splitlines()]]
    assert [r["id"] for r in replies] == [1, 2]
    assert replies[1]["result"]["structuredContent"]["claims_total"] == 3
    assert "a library that prints" in stderr
