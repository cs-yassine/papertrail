"""Set owner-labelled stances on existing ``(:Paper)`` nodes (ADR-0017). No LLM, idempotent."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from neo4j import AsyncDriver

from papertrail.domain.models import ManifestEntry

_APPLY = """
UNWIND $rows AS row
MATCH (p:Paper {arxiv_id: row.arxiv_id})
WITH p, row, (p.stance IS NULL OR p.stance <> row.stance
              OR p.stance_source IS NULL OR p.stance_source <> row.source) AS changed
SET p.stance = row.stance, p.stance_source = row.source
RETURN count(p) AS matched, sum(CASE WHEN changed THEN 1 ELSE 0 END) AS changed
"""


@dataclass(frozen=True)
class StanceResult:
    matched: int  # labelled manifest papers found in the graph
    changed: int  # of those, papers whose stance or source was different before


async def apply_stances(
    driver: AsyncDriver, database: str, entries: Sequence[ManifestEntry]
) -> StanceResult:
    rows = [
        {"arxiv_id": e.arxiv_id, "stance": e.stance, "source": e.stance_source}
        for e in entries
        if e.stance is not None
    ]
    async with driver.session(database=database) as session:
        record = await (await session.run(_APPLY, rows=rows)).single(strict=True)
    return StanceResult(record["matched"], record["changed"])
