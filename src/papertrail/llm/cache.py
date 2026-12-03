"""Record/replay cache for LLM responses, so nothing is ever paid for twice.

The key covers every input that can change the output: the full ``ModelSpec`` (model,
max_tokens, reasoning_effort, temperature, provider), the messages and the prompt version.
Only successful, non-empty responses are stored.

Modes (correction #14):
- ``read_write``: dev and ingestion.
- ``replay_only``: CI. A miss raises ``CacheMissError`` instead of calling the provider —
  CI never holds a live key.
- ``off``: never read, never write.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import sqlite3
from collections.abc import Sequence
from enum import StrEnum
from pathlib import Path

from langchain_core.messages import BaseMessage
from pydantic import BaseModel

from papertrail.domain.budget import Usage
from papertrail.domain.failures import CacheMissError
from papertrail.llm.spec import ModelSpec


class CacheMode(StrEnum):
    READ_WRITE = "read_write"
    REPLAY_ONLY = "replay_only"
    OFF = "off"


class CachedResponse(BaseModel):
    content: str
    finish_reason: str | None
    served_by: str
    usage: Usage


def cache_key(spec: ModelSpec, messages: Sequence[BaseMessage], prompt_version: str) -> str:
    payload = {
        "spec": dataclasses.asdict(spec),
        "messages": [[m.type, m.text] for m in messages],
        "prompt_version": prompt_version,
    }
    blob = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


class LLMCache:
    """SQLite-backed response store."""

    def __init__(self, path: Path, mode: CacheMode) -> None:
        self.mode = mode
        self._conn: sqlite3.Connection | None = None
        if mode is not CacheMode.OFF:
            path.parent.mkdir(parents=True, exist_ok=True)
            self._conn = sqlite3.connect(path, check_same_thread=False)
            self._conn.execute(
                "CREATE TABLE IF NOT EXISTS responses (key TEXT PRIMARY KEY, payload TEXT NOT NULL)"
            )
            self._conn.commit()

    def get(self, key: str) -> CachedResponse | None:
        """Return the recorded response, ``None`` on a miss, or raise on a replay-only miss."""
        if self._conn is None:
            return None
        row = self._conn.execute("SELECT payload FROM responses WHERE key = ?", (key,)).fetchone()
        if row is not None:
            return CachedResponse.model_validate_json(row[0])
        if self.mode is CacheMode.REPLAY_ONLY:
            raise CacheMissError(
                f"no recorded response for key {key[:12]}… in replay-only mode; re-record locally"
            )
        return None

    def put(self, key: str, response: CachedResponse) -> None:
        if self._conn is None or self.mode is not CacheMode.READ_WRITE:
            return
        self._conn.execute(
            "INSERT OR REPLACE INTO responses (key, payload) VALUES (?, ?)",
            (key, response.model_dump_json()),
        )
        self._conn.commit()
