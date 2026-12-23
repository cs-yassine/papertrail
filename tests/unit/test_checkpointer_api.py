"""Writes and reads a checkpoint through the installed AsyncSqliteSaver and aiosqlite.

The first version of this test only checked that the methods existed, so it stayed green while
the locked pair of versions crashed on first use (found in P7). It now does real I/O.
"""

from __future__ import annotations

from pathlib import Path
from typing import TypedDict

from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.graph import END, START, StateGraph


class _S(TypedDict):
    n: int


async def _inc(state: _S) -> _S:
    return {"n": state["n"] + 1}


async def test_a_checkpoint_survives_closing_the_file(tmp_path: Path) -> None:
    path = str(tmp_path / "c.sqlite")
    g = StateGraph(_S)
    g.add_node("inc", _inc)
    g.add_edge(START, "inc")
    g.add_edge("inc", END)
    async with AsyncSqliteSaver.from_conn_string(path) as saver:
        await g.compile(checkpointer=saver).ainvoke({"n": 1}, {"configurable": {"thread_id": "t"}})
    async with AsyncSqliteSaver.from_conn_string(path) as saver:
        saved = await saver.aget_tuple({"configurable": {"thread_id": "t"}})
    assert saved is not None and saved.checkpoint["channel_values"]["n"] == 2
