"""The pair ledger: every adjudicated pair, in the graph, so no pair is ever asked twice.

One canonical ``(lo:Claim)-[:ADJUDICATED]->(hi:Claim)`` edge per unordered pair (lower
``content_hash`` first; corrections #8 and #9). It carries the verdict, NEITHER included, and a
``status``:

- ``adjudicated``: final. The pair is skipped on every later run.
- ``adjudication_failed``: the call failed or returned an unusable answer. It is **retried**
  on the next run, never silently counted as NEITHER (the Lore fail-open pattern).

A SUPPORTS, CONTRADICTS or DISPUTES verdict also writes the typed edge, in the same canonical
direction and the same transaction. Typed edges are queried undirected. The ledger lives in the
graph, so it travels with the snapshot. Retrieval must never traverse ADJUDICATED (Phase 4).

After each write, the stored pairs are read back in a separate session (a successful call is
not a persisted write).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from neo4j import AsyncDriver, AsyncManagedTransaction

from papertrail.domain.failures import PaperTrailError
from papertrail.domain.relations import Relation, canonical_pair

ADJUDICATED = "adjudicated"
FAILED = "adjudication_failed"
TYPED = {
    Relation.SUPPORTS: "SUPPORTS",
    Relation.CONTRADICTS: "CONTRADICTS",
    Relation.DISPUTES: "DISPUTES",
}


class LedgerWriteError(PaperTrailError):
    """The ledger does not hold what was just written."""


@dataclass(frozen=True)
class PairRecord:
    """One pair's outcome. ``relation`` and ``rationale`` are None for a failed pair."""

    anchor_hash: str
    candidate_hash: str
    status: str
    relation: Relation | None
    rationale: str | None
    cosine: float
    adjudicated_by: str | None
    prompt_version: str


_DONE = """
MATCH (:Claim)-[r:ADJUDICATED {status: $done}]->(:Claim)
RETURN startNode(r).content_hash AS lo, endNode(r).content_hash AS hi
"""

_LEDGER = """
UNWIND $rows AS row
MATCH (lo:Claim {content_hash: row.lo}), (hi:Claim {content_hash: row.hi})
MERGE (lo)-[r:ADJUDICATED]->(hi)
SET r.status = row.status, r.relation = row.relation, r.rationale = row.rationale,
    r.cosine = row.cosine, r.adjudicated_by = row.adjudicated_by,
    r.prompt_version = row.prompt_version, r.anchor = row.anchor
"""
# Relationship types cannot be parameters, so each typed edge has its own fixed statement.
_TYPED = {
    name: f"""
UNWIND $rows AS row
MATCH (lo:Claim {{content_hash: row.lo}}), (hi:Claim {{content_hash: row.hi}})
MERGE (lo)-[r:{name}]->(hi)
SET r.rationale = row.rationale, r.cosine = row.cosine,
    r.adjudicated_by = row.adjudicated_by, r.prompt_version = row.prompt_version
"""
    for name in TYPED.values()
}
_VERIFY = """
UNWIND $pairs AS pair
OPTIONAL MATCH (:Claim {content_hash: pair[0]})-[r:ADJUDICATED]->(:Claim {content_hash: pair[1]})
RETURN count(r) AS found, count(DISTINCT pair) AS expected
"""


def _row(rec: PairRecord) -> dict[str, object]:
    lo, hi = canonical_pair(rec.anchor_hash, rec.candidate_hash)
    return {
        "lo": lo,
        "hi": hi,
        "status": rec.status,
        "relation": rec.relation.value if rec.relation else None,
        "rationale": rec.rationale,
        "cosine": rec.cosine,
        "adjudicated_by": rec.adjudicated_by,
        "prompt_version": rec.prompt_version,
        "anchor": rec.anchor_hash,
    }


class PairLedger:
    def __init__(self, driver: AsyncDriver, database: str) -> None:
        self._driver = driver
        self._database = database

    async def done_pairs(self) -> set[tuple[str, str]]:
        """Pairs with a final verdict. Failed pairs are not included: they are retried."""
        async with self._driver.session(database=self._database) as session:
            result = await session.run(_DONE, done=ADJUDICATED)
            return {(r["lo"], r["hi"]) async for r in result}

    async def record(self, records: Sequence[PairRecord]) -> None:
        if not records:
            return
        rows = [_row(r) for r in records]
        typed = {
            name: [row for row, rec in zip(rows, records, strict=True) if rec.relation is rel]
            for rel, name in TYPED.items()
        }

        async def write(tx: AsyncManagedTransaction) -> None:
            await tx.run(_LEDGER, rows=rows)
            for name, subset in typed.items():
                if subset:
                    await tx.run(_TYPED[name], rows=subset)

        async with self._driver.session(database=self._database) as session:
            await session.execute_write(write)
        pairs = sorted({(str(r["lo"]), str(r["hi"])) for r in rows})
        async with self._driver.session(database=self._database) as session:
            result = await session.run(_VERIFY, pairs=[list(p) for p in pairs])
            check = await result.single()
        if check is None or check["found"] != len(pairs):
            found = None if check is None else check["found"]
            raise LedgerWriteError(f"ledger holds {found} of {len(pairs)} pairs just written")
