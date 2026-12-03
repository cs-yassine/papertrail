"""The cache key covers every output-changing input; modes behave as documented."""

from __future__ import annotations

import dataclasses
from pathlib import Path
from typing import Any

import pytest
from langchain_core.messages import HumanMessage, SystemMessage

from papertrail.domain.budget import Usage
from papertrail.domain.failures import CacheMissError
from papertrail.llm.cache import CachedResponse, CacheMode, LLMCache, cache_key
from papertrail.llm.spec import ModelSpec

SPEC = ModelSpec(model="m", max_tokens=100, reasoning_effort="low", temperature=0.0)
MESSAGES = [SystemMessage("sys"), HumanMessage("hi")]
RESPONSE = CachedResponse(
    content="x", finish_reason="stop", served_by="m", usage=Usage(input_tokens=1, output_tokens=1)
)


def _changed(value: Any) -> Any:
    if isinstance(value, bool):
        return not value
    if isinstance(value, int | float):
        return value + 1
    return f"{value}-other"


@pytest.mark.parametrize("field", [f.name for f in dataclasses.fields(ModelSpec)])
def test_every_model_spec_field_changes_the_key(field: str) -> None:
    # If a new field is added to ModelSpec, it is covered here automatically.
    other = dataclasses.replace(SPEC, **{field: _changed(getattr(SPEC, field))})
    assert cache_key(other, MESSAGES, "v1") != cache_key(SPEC, MESSAGES, "v1")


def test_messages_role_and_prompt_version_change_the_key() -> None:
    base = cache_key(SPEC, MESSAGES, "v1")
    assert cache_key(SPEC, [SystemMessage("sys"), HumanMessage("hi!")], "v1") != base
    assert cache_key(SPEC, [HumanMessage("sys"), HumanMessage("hi")], "v1") != base
    assert cache_key(SPEC, MESSAGES, "v2") != base


def test_read_write_round_trip(tmp_path: Path) -> None:
    cache = LLMCache(tmp_path / "c.sqlite", CacheMode.READ_WRITE)
    assert cache.get("k") is None
    cache.put("k", RESPONSE)
    assert cache.get("k") == RESPONSE


def test_replay_only_reads_recordings_and_fails_on_a_miss(tmp_path: Path) -> None:
    LLMCache(tmp_path / "c.sqlite", CacheMode.READ_WRITE).put("k", RESPONSE)
    replay = LLMCache(tmp_path / "c.sqlite", CacheMode.REPLAY_ONLY)

    assert replay.get("k") == RESPONSE
    with pytest.raises(CacheMissError, match="re-record locally"):
        replay.get("missing")
    replay.put("new", RESPONSE)  # replay never writes
    with pytest.raises(CacheMissError):
        replay.get("new")


def test_off_never_reads_or_writes(tmp_path: Path) -> None:
    cache = LLMCache(tmp_path / "c.sqlite", CacheMode.OFF)
    cache.put("k", RESPONSE)
    assert cache.get("k") is None
    assert not (tmp_path / "c.sqlite").exists()
