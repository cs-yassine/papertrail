"""The question log: written before any LLM call, completed afterwards, and checked both times.

It is also the only source of conversation history (correction #3). SQLite for now, behind a
protocol: where it lives in production is Phase 9's decision (correction #13), because a
scale-to-zero host loses local files.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import aiosqlite

from papertrail.agent.state import Turn
from papertrail.domain.failures import PersistenceError

_SCHEMA = """
CREATE TABLE IF NOT EXISTS query_log (
  request_id TEXT PRIMARY KEY, session_id TEXT NOT NULL, question TEXT NOT NULL,
  status TEXT NOT NULL, answer TEXT, cited_claim_ids TEXT, confidence TEXT,
  is_conflicted INTEGER, degraded INTEGER, failure TEXT, llm_calls INTEGER,
  input_tokens INTEGER, output_tokens INTEGER, list_cost_usd REAL, latency_ms INTEGER,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX IF NOT EXISTS query_log_session ON query_log (session_id);
CREATE TABLE IF NOT EXISTS unanswered_queries (
  request_id TEXT PRIMARY KEY, question TEXT NOT NULL, rewritten_question TEXT,
  reason TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
"""


@dataclass(frozen=True)
class Outcome:
    """What one finished question leaves in the log."""

    status: str  # answered | refused | degraded | failed
    answer: str | None = None
    cited: tuple[str, ...] = ()
    confidence: str | None = None
    is_conflicted: bool = False
    degraded: bool = False
    failure: str | None = None
    llm_calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    list_cost_usd: float = 0.0
    latency_ms: int = 0
    rewritten_question: str | None = None
    refusal_reason: str | None = None  # set when refused: which node refused


class QueryRepo(Protocol):
    async def start(self, request_id: str, session_id: str, question: str) -> None: ...
    async def recent_turns(self, session_id: str, n: int) -> tuple[Turn, ...]: ...
    async def finish(self, request_id: str, outcome: Outcome) -> None: ...


class SqliteQueryRepo:
    """One short connection per operation, so there is nothing to open or close elsewhere."""

    def __init__(self, path: Path) -> None:
        self._path = path

    async def start(self, request_id: str, session_id: str, question: str) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        async with aiosqlite.connect(self._path) as db:
            await db.executescript(_SCHEMA)
            await db.execute(
                "INSERT INTO query_log (request_id, session_id, question, status) "
                "VALUES (?, ?, ?, 'started')",
                (request_id, session_id, question),
            )
            await db.commit()

    async def recent_turns(self, session_id: str, n: int) -> tuple[Turn, ...]:
        """The last ``n`` completed turns, oldest first. Failed or running ones are left out."""
        async with (
            aiosqlite.connect(self._path) as db,
            db.execute(
                "SELECT question, answer FROM query_log WHERE session_id = ? "
                "AND status IN ('answered', 'refused', 'degraded') ORDER BY rowid DESC LIMIT ?",
                (session_id, n),
            ) as rows,
        ):
            return tuple(
                Turn(question=q, answer=a) for q, a in reversed(list(await rows.fetchall()))
            )

    async def finish(self, request_id: str, o: Outcome) -> None:
        async with aiosqlite.connect(self._path) as db:
            done = await db.execute(
                "UPDATE query_log SET status = ?, answer = ?, cited_claim_ids = ?, "
                "confidence = ?, is_conflicted = ?, degraded = ?, failure = ?, llm_calls = ?, "
                "input_tokens = ?, output_tokens = ?, list_cost_usd = ?, latency_ms = ? "
                "WHERE request_id = ?",
                (
                    o.status,
                    o.answer,
                    json.dumps(o.cited),
                    o.confidence,
                    o.is_conflicted,
                    o.degraded,
                    o.failure,
                    o.llm_calls,
                    o.input_tokens,
                    o.output_tokens,
                    o.list_cost_usd,
                    o.latency_ms,
                    request_id,
                ),
            )
            if done.rowcount != 1:
                raise PersistenceError(f"query_log has no row for request {request_id}")
            if o.refusal_reason is not None:
                await db.execute(
                    "INSERT INTO unanswered_queries (request_id, question, rewritten_question, "
                    "reason) SELECT request_id, question, ?, ? FROM query_log "
                    "WHERE request_id = ?",
                    (o.rewritten_question, o.refusal_reason, request_id),
                )
            await db.commit()
