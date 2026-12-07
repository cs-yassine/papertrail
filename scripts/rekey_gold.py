"""Dry-run re-keying: map superseded claims to their closest new claim (ADR-0013).

Gold items are keyed by ``content_hash`` (correction #9). If the extraction prompt changes,
claims are re-extracted under new hashes and the old ones are superseded, so every gold item
pointing at an old hash would silently break. This proposes, per paper, the most similar
*active* claim for each *superseded* one, by embedding cosine. A match below
``REKEY_MIN_SIMILARITY`` gets ``new_hash=None``: that gold item needs hand repair.

It **never writes**. No gold set exists until P5, which extends this to rewrite
``evals/dataset.jsonl`` from the proposals.

    uv run python scripts/rekey_gold.py     # prints proposals for the local graph
"""

from __future__ import annotations

import asyncio
import math
from collections.abc import Sequence

from neo4j import AsyncGraphDatabase
from pydantic import BaseModel

from papertrail.config import get_settings


class EmbeddedClaim(BaseModel):
    arxiv_id: str
    content_hash: str
    embedding: list[float]


class RekeyProposal(BaseModel):
    arxiv_id: str
    old_hash: str
    new_hash: str | None
    similarity: float | None


def cosine(a: Sequence[float], b: Sequence[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return dot / norm if norm else 0.0


def propose_rekey(
    old: Sequence[EmbeddedClaim], new: Sequence[EmbeddedClaim], min_similarity: float
) -> list[RekeyProposal]:
    """One proposal per old claim. Matches never cross papers."""
    proposals: list[RekeyProposal] = []
    for o in old:
        same_paper = [n for n in new if n.arxiv_id == o.arxiv_id]
        if o.content_hash in {n.content_hash for n in same_paper}:  # unchanged text, same node
            proposals.append(
                RekeyProposal(
                    arxiv_id=o.arxiv_id,
                    old_hash=o.content_hash,
                    new_hash=o.content_hash,
                    similarity=1.0,
                )
            )
            continue
        scored = [(cosine(o.embedding, n.embedding), n.content_hash) for n in same_paper]
        best = max(scored, default=None)
        if best is None or best[0] < min_similarity:
            proposals.append(
                RekeyProposal(
                    arxiv_id=o.arxiv_id,
                    old_hash=o.content_hash,
                    new_hash=None,
                    similarity=None if best is None else best[0],
                )
            )
        else:
            proposals.append(
                RekeyProposal(
                    arxiv_id=o.arxiv_id,
                    old_hash=o.content_hash,
                    new_hash=best[1],
                    similarity=best[0],
                )
            )
    return proposals


_CLAIMS = """
MATCH (c:Claim {status: $status})
RETURN c.arxiv_id AS arxiv_id, c.content_hash AS content_hash, c.embedding AS embedding
"""


async def main() -> None:
    s = get_settings()
    driver = AsyncGraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
    try:
        async with driver.session(database=s.neo4j_database) as session:
            claims: dict[str, list[EmbeddedClaim]] = {}
            for status in ("superseded", "active"):
                result = await session.run(_CLAIMS, status=status)
                claims[status] = [EmbeddedClaim(**r.data()) async for r in result]
    finally:
        await driver.close()
    proposals = propose_rekey(claims["superseded"], claims["active"], s.rekey_min_similarity)
    unmatched = [p for p in proposals if p.new_hash is None]
    for p in proposals:
        sim = "-" if p.similarity is None else f"{p.similarity:.3f}"
        print(f"{p.arxiv_id:<16} {p.old_hash[:12]} -> {(p.new_hash or 'NONE')[:12]:<12} {sim}")
    print(
        f"\n{len(proposals)} superseded claims, {len(unmatched)} need hand repair "
        f"(threshold {s.rekey_min_similarity}). Dry run: nothing was written."
    )


if __name__ == "__main__":
    asyncio.run(main())
