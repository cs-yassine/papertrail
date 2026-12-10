"""Writes one paper and its claims to Neo4j, then proves the write happened.

One transaction per paper:

1. MERGE the Paper and stamp it ``stage='written'`` at the current prompt version.
2. MERGE every claim on ``content_hash``, set ``status='active'`` and the current prompt
   version, and MERGE ``HAS_CLAIM``. A claim re-extracted with unchanged text has the same hash,
   so it is the *same* node: it stays active under the new version.
3. Mark ``superseded`` only this paper's claims whose prompt version is **not** the current one
   (keyed on version, not on run order). Nothing is ever deleted (ADR-0004).
4. Re-count inside the transaction; a mismatch raises, and the whole paper rolls back.

After commit, the counts are read again in a **separate** session (Lore lesson: a successful
call is not a persisted write). The paper's stage is set in the same transaction as its
claims, so a paper is either fully written or not written at all.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from neo4j import AsyncDriver, AsyncManagedTransaction

from papertrail.domain.failures import PaperTrailError
from papertrail.domain.models import Claim, ClaimStatus, ParsedPaper

STAGE_WRITTEN = "written"


class WriteVerificationError(PaperTrailError):
    """The graph does not hold what was just written."""


class EmbeddingDimensionError(PaperTrailError):
    """An embedding's size does not match the configured dimension (likely a model mix-up)."""


@dataclass(frozen=True)
class PaperCounts:
    claims: int  # all claim nodes of the paper, any status
    active: int  # active claims at the current prompt version
    has_claim: int
    misowned: int = 0  # edges from another paper into this paper's claims; must be 0

    def consistent_with(self, expected_active: int) -> bool:
        return (
            self.active == expected_active and self.has_claim == self.claims and self.misowned == 0
        )


@dataclass(frozen=True)
class GraphCounts:
    papers: int
    claims: int
    active_claims: int
    has_claim: int


_WRITE = """
MATCH (p:Paper {arxiv_id: $paper.arxiv_id})
UNWIND $claims AS c
MERGE (cl:Claim {content_hash: c.content_hash})
SET cl += c, cl.status = $active, cl.extraction_prompt_version = $version
MERGE (p)-[:HAS_CLAIM]->(cl)
"""
# Runs first, and also when this extraction produced no claims at all.
_STAMP = """
MERGE (p:Paper {arxiv_id: $paper.arxiv_id})
SET p += $paper, p.stage = $stage, p.extraction_prompt_version = $version
"""
_SUPERSEDE = """
MATCH (:Paper {arxiv_id: $arxiv_id})-[:HAS_CLAIM]->(cl:Claim)
WHERE cl.extraction_prompt_version <> $version
SET cl.status = $superseded
RETURN count(cl) AS superseded
"""
# Claims are counted by their own arxiv_id property and edges separately, so a claim node
# written without its HAS_CLAIM edge (or an edge to a foreign claim) shows up as a mismatch.
_PAPER_COUNTS = """
CALL () {
  MATCH (cl:Claim {arxiv_id: $arxiv_id})
  RETURN count(cl) AS claims,
         count(CASE WHEN cl.status = $active AND cl.extraction_prompt_version = $version
                    THEN 1 END) AS active
}
CALL () {
  MATCH (:Paper {arxiv_id: $arxiv_id})-[r:HAS_CLAIM]->(:Claim)
  RETURN count(r) AS has_claim
}
CALL () {
  MATCH (q:Paper)-[:HAS_CLAIM]->(:Claim {arxiv_id: $arxiv_id})
  WHERE q.arxiv_id <> $arxiv_id
  RETURN count(q) AS misowned
}
RETURN claims, active, has_claim, misowned
"""
_GRAPH_COUNTS = """
CALL () { MATCH (p:Paper) RETURN count(p) AS papers }
CALL () { MATCH (c:Claim) RETURN count(c) AS claims }
CALL () { MATCH (c:Claim {status: $active}) RETURN count(c) AS active_claims }
CALL () { MATCH ()-[r:HAS_CLAIM]->() RETURN count(r) AS has_claim }
RETURN papers, claims, active_claims, has_claim
"""


def _paper_props(paper: ParsedPaper) -> dict[str, Any]:
    m = paper.meta
    return {
        "arxiv_id": m.arxiv_id,
        "title": m.title,
        "abstract": m.abstract,
        "published": m.published,
        "authors": list(m.authors),
        "topic": m.topic,
        "anchor": m.anchor,
        "pair_key": m.pair_key,
        "stance": m.stance,
        "stance_source": m.stance_source,
        "section_source": paper.source,
        "dropped_chunks": sum(paper.dropped_chunks.values()),
    }


def _claim_props(claim: Claim, embedding: Sequence[float]) -> dict[str, Any]:
    return {
        "content_hash": claim.content_hash,
        "arxiv_id": claim.arxiv_id,
        "text": claim.text,
        "kind": claim.kind,
        "concepts": list(claim.concepts),
        "section": claim.section,
        "extracted_by": claim.extracted_by,
        "embedding": list(embedding),
    }


async def _paper_counts(tx: AsyncManagedTransaction, arxiv_id: str, version: str) -> PaperCounts:
    result = await tx.run(
        _PAPER_COUNTS, arxiv_id=arxiv_id, version=version, active=ClaimStatus.ACTIVE.value
    )
    record = await result.single(strict=True)
    return PaperCounts(record["claims"], record["active"], record["has_claim"], record["misowned"])


class GraphWriter:
    def __init__(self, driver: AsyncDriver, database: str, embedding_dim: int) -> None:
        self.driver = driver
        self.database = database
        self.embedding_dim = embedding_dim

    async def write_paper(
        self,
        paper: ParsedPaper,
        claims: Sequence[Claim],
        embeddings: Sequence[Sequence[float]],
        prompt_version: str,
    ) -> PaperCounts:
        if len(claims) != len(embeddings):
            raise ValueError(f"{len(claims)} claims but {len(embeddings)} embeddings")
        for claim, emb in zip(claims, embeddings, strict=True):
            if len(emb) != self.embedding_dim:
                raise EmbeddingDimensionError(
                    f"{claim.content_hash[:12]}: {len(emb)} dims, expected {self.embedding_dim}"
                )
            if claim.extraction_prompt_version != prompt_version:
                raise ValueError(
                    f"claim from {claim.extraction_prompt_version}, writing as {prompt_version}"
                )
        arxiv_id = paper.meta.arxiv_id
        params: dict[str, Any] = {
            "paper": _paper_props(paper),
            "stage": STAGE_WRITTEN,
            "version": prompt_version,
            "active": ClaimStatus.ACTIVE.value,
            "claims": [_claim_props(c, e) for c, e in zip(claims, embeddings, strict=True)],
        }

        async def work(tx: AsyncManagedTransaction) -> None:
            await tx.run(_STAMP, **params)
            if claims:
                await tx.run(_WRITE, **params)
            await tx.run(
                _SUPERSEDE,
                arxiv_id=arxiv_id,
                version=prompt_version,
                superseded=ClaimStatus.SUPERSEDED.value,
            )
            counts = await _paper_counts(tx, arxiv_id, prompt_version)
            if not counts.consistent_with(len(claims)):
                raise WriteVerificationError(
                    f"{arxiv_id}: in-transaction counts {counts}, expected {len(claims)} active"
                )

        async with self.driver.session(database=self.database) as session:
            await session.execute_write(work)

        persisted = await self.paper_counts(arxiv_id, prompt_version)
        if not persisted.consistent_with(len(claims)):
            raise WriteVerificationError(
                f"{arxiv_id}: after commit {persisted}, expected {len(claims)} active"
            )
        return persisted

    async def paper_counts(self, arxiv_id: str, prompt_version: str) -> PaperCounts:
        async with self.driver.session(database=self.database) as session:
            return await session.execute_read(_paper_counts, arxiv_id, prompt_version)

    async def written_version(self, arxiv_id: str) -> str | None:
        """The prompt version this paper was fully written at, or None if never written."""
        async with self.driver.session(database=self.database) as session:
            result = await session.run(
                "MATCH (p:Paper {arxiv_id: $id}) WHERE p.stage = $stage "
                "RETURN p.extraction_prompt_version AS v",
                id=arxiv_id,
                stage=STAGE_WRITTEN,
            )
            record = await result.single()
            return None if record is None else str(record["v"])

    async def graph_counts(self) -> GraphCounts:
        async with self.driver.session(database=self.database) as session:
            result = await session.run(_GRAPH_COUNTS, active=ClaimStatus.ACTIVE.value)
            r = await result.single(strict=True)
            return GraphCounts(r["papers"], r["claims"], r["active_claims"], r["has_claim"])
