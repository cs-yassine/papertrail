"""Neo4j constraints and indexes. Idempotent: every statement is ``IF NOT EXISTS``.

- ``Paper.arxiv_id`` and ``Claim.content_hash`` are unique (a claim's identity is its hash,
  ADR-0003).
- ``claim_embedding``: cosine vector index over claim embeddings (ADR-0002). P3's candidate
  search and P4's retrieval read it.
- ``claim_text``: fulltext index for the hybrid retriever's keyword arm (P4).
"""

from __future__ import annotations

from neo4j import AsyncDriver

VECTOR_INDEX = "claim_embedding"
FULLTEXT_INDEX = "claim_text"


def schema_statements(embedding_dim: int) -> list[str]:
    if embedding_dim <= 0:
        raise ValueError(f"embedding_dim must be positive, got {embedding_dim}")
    return [
        "CREATE CONSTRAINT paper_arxiv_id IF NOT EXISTS FOR (p:Paper) REQUIRE p.arxiv_id IS UNIQUE",
        "CREATE CONSTRAINT claim_content_hash IF NOT EXISTS "
        "FOR (c:Claim) REQUIRE c.content_hash IS UNIQUE",
        # Index options take no parameters; embedding_dim is a validated int.
        f"CREATE VECTOR INDEX {VECTOR_INDEX} IF NOT EXISTS FOR (c:Claim) ON (c.embedding) "
        f"OPTIONS {{indexConfig: {{`vector.dimensions`: {int(embedding_dim)}, "
        "`vector.similarity_function`: 'cosine'}}",
        f"CREATE FULLTEXT INDEX {FULLTEXT_INDEX} IF NOT EXISTS FOR (c:Claim) ON EACH [c.text]",
    ]


async def ensure_schema(driver: AsyncDriver, database: str, embedding_dim: int) -> None:
    async with driver.session(database=database) as session:
        for statement in schema_statements(embedding_dim):
            await session.run(statement)
