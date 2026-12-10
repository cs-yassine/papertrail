"""Read-only paper lookup for GET /papers/{arxiv_id}: the paper and its active claims."""

from __future__ import annotations

from typing import Protocol

from neo4j import READ_ACCESS, AsyncDriver

from papertrail.api.schemas import PaperClaim, PaperResponse

_PAPER = """
MATCH (p:Paper {arxiv_id: $arxiv_id})
OPTIONAL MATCH (p)-[:HAS_CLAIM]->(c:Claim {status: 'active'})
WITH p, c ORDER BY c.section, c.content_hash
RETURN p.arxiv_id AS arxiv_id, p.title AS title, substring(p.published, 0, 4) AS year,
       p.topic AS topic, p.stance AS stance,
       [x IN collect(c) | {claim_id: x.content_hash, text: x.text, section: x.section,
                           kind: x.kind}] AS claims
"""


class PaperSource(Protocol):
    async def paper(self, arxiv_id: str) -> PaperResponse | None: ...


class GraphPapers:
    def __init__(self, driver: AsyncDriver, database: str) -> None:
        self._driver, self._database = driver, database

    async def paper(self, arxiv_id: str) -> PaperResponse | None:
        async with self._driver.session(
            database=self._database, default_access_mode=READ_ACCESS
        ) as session:
            record = await (await session.run(_PAPER, arxiv_id=arxiv_id)).single()
        if record is None:
            return None
        row = record.data()
        return PaperResponse(
            arxiv_id=row["arxiv_id"],
            title=row["title"] or row["arxiv_id"],
            year=row["year"] or "",
            topic=row["topic"],
            stance=row["stance"],
            claims=[PaperClaim(**c) for c in row["claims"]],
        )
