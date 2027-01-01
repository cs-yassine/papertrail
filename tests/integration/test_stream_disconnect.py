"""A reader who closes the page stops the question, over a real socket and the real server.

In-process clients cannot show this: they have no connection to close.
"""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
import uvicorn

from papertrail.api.answerers import Answered
from papertrail.api.app import create_app
from tests.unit.api.test_app import POSITIONS, FakePapers
from tests.unit.llm.fakes import make_settings


class _Hangs:
    kind: Any = "v05"

    def __init__(self) -> None:
        self.cancelled = asyncio.Event()

    async def ask(self, question: str, *, request_id: str, on_stage: Any = None) -> Answered:
        on_stage("retrieve")
        try:
            await asyncio.sleep(60)
        except asyncio.CancelledError:
            self.cancelled.set()
            raise
        raise AssertionError("not cancelled")


async def test_status_arrives_at_once_and_a_closed_connection_cancels_the_work() -> None:
    answerer = _Hangs()
    app = create_app(make_settings(api_stream_tick_s=0.1), answerer, FakePapers(), POSITIONS)
    server = uvicorn.Server(uvicorn.Config(app, port=0, log_level="warning"))
    serving = asyncio.create_task(server.serve())
    try:
        async with asyncio.timeout(10):
            while not server.started:
                await asyncio.sleep(0.01)
            port = server.servers[0].sockets[0].getsockname()[1]
            async with (
                httpx.AsyncClient() as client,
                client.stream(
                    "POST",
                    f"http://127.0.0.1:{port}/ask",
                    json={"question": "q"},
                    headers={"Accept": "text/event-stream"},
                ) as response,
            ):
                # Sent while the work is still running: nothing on the way buffers the stream.
                assert await anext(response.aiter_lines()) == "event: status"
                assert not answerer.cancelled.is_set()
            await answerer.cancelled.wait()
    finally:
        server.should_exit = True
        await serving
