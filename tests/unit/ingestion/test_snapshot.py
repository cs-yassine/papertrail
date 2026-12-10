"""Snapshot format guards (pure; the round trip itself is an integration test).

Would fail to catch: Neo4j-side import behaviour (tests/integration/test_linking.py).
"""

from __future__ import annotations

from pathlib import Path
from typing import cast

import pytest
from neo4j import AsyncDriver

from papertrail.ingestion.snapshot import (
    SnapshotMismatchError,
    counts_of,
    import_records,
    read_jsonl,
    write_jsonl,
)

META = {"kind": "meta", "version": 1, "counts": {}}
NO_DRIVER = cast(AsyncDriver, object())  # validation must reject before touching it


@pytest.mark.parametrize(
    "record",
    [
        {"kind": "node", "label": "Evil`) DETACH DELETE n //", "key": "x", "props": {}},
        {
            "kind": "rel",
            "type": "DROP",
            "start": ["Claim", "a"],
            "end": ["Claim", "b"],
            "props": {},
        },
        {
            "kind": "rel",
            "type": "ABOUT",
            "start": ["Paper", "a"],
            "end": ["Claim", "b"],
            "props": {},
        },
    ],
)
async def test_unknown_labels_types_and_ends_are_rejected_before_any_query(
    record: dict[str, object],
) -> None:
    with pytest.raises(SnapshotMismatchError):
        await import_records(NO_DRIVER, "neo4j", [META, record], 384)


def test_jsonl_round_trip_and_version_check(tmp_path: Path) -> None:
    node = {
        "kind": "node",
        "label": "Claim",
        "key": "h",
        "props": {"text": "é \N{NON-BREAKING HYPHEN}"},
    }
    path = tmp_path / "s.jsonl"
    write_jsonl([META, node], path)
    assert read_jsonl(path) == [META, node]
    assert counts_of([META, node]) == {"Claim": 1}
    path.write_text('{"kind": "meta", "version": 99}\n', encoding="utf-8")
    with pytest.raises(SnapshotMismatchError):
        read_jsonl(path)
