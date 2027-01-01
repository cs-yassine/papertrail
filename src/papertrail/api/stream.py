"""``/ask`` as server-sent events: ``status``* then exactly one ``answer`` or ``error``, last.

A status carries a stage name and nothing else, and the answer is built from the finished
result, so a draft the critique may still reject has no way onto the wire (correction #5).

The work runs in its own task and hands events over on a queue: the budget scope is a
contextvar, and one opened inside a generator would leak into whoever consumes it. When the
client goes away the task is cancelled, so an abandoned question stops spending quota.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable

from fastapi.sse import KEEPALIVE_COMMENT, format_sse_event
from pydantic import BaseModel

from papertrail.answer.answerers import OnStage
from papertrail.api.schemas import AskResponse, ErrorBody, StatusUpdate

EVENT_STREAM = "text/event-stream"


def _event(name: str, body: BaseModel) -> bytes:
    return format_sse_event(event=name, data_str=body.model_dump_json())


async def answer_events(
    work: Callable[[OnStage], Awaitable[AskResponse]],
    failed: Callable[[Exception], ErrorBody],
    gone: Callable[[], Awaitable[bool]],
    tick_s: float,
) -> AsyncIterator[bytes]:
    """``failed`` turns an exception into what the reader may see. ``gone``: client left."""
    queue: asyncio.Queue[bytes | None] = asyncio.Queue()  # None: nothing follows

    async def run() -> None:
        try:
            done = await work(
                lambda stage: queue.put_nowait(_event("status", StatusUpdate(stage=stage)))
            )
            queue.put_nowait(_event("answer", done))
        except Exception as exc:
            queue.put_nowait(_event("error", failed(exc)))
        finally:
            queue.put_nowait(None)

    task = asyncio.create_task(run())
    try:
        while True:
            try:
                item = await asyncio.wait_for(queue.get(), tick_s)
            except TimeoutError:
                if await gone():
                    return
                yield KEEPALIVE_COMMENT
                continue
            if item is None:
                return
            yield item
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
