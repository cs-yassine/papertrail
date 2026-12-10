"""Read-only graph queries for the workbench. Every session is opened in READ access mode."""

from __future__ import annotations

from typing import Any

from neo4j import READ_ACCESS, Driver

_OVERVIEW = """
MATCH (p:Paper)
OPTIONAL MATCH (p)-[:HAS_CLAIM]->(c:Claim {status: 'active'})
RETURN p.arxiv_id AS arxiv_id, p.title AS title, p.topic AS topic, p.stance AS stance,
       p.section_source AS section_source, count(c) AS active_claims
ORDER BY topic, arxiv_id
"""
_CLAIMS = """
MATCH (p:Paper {arxiv_id: $arxiv_id})-[:HAS_CLAIM]->(c:Claim)
RETURN c.content_hash AS content_hash, c.section AS section, c.kind AS kind, c.text AS text,
       c.status AS status, c.extraction_prompt_version AS prompt_version,
       c.concepts AS concepts
ORDER BY c.status, c.section, c.text
"""


def _rows(driver: Driver, database: str, query: str, **params: Any) -> list[dict[str, Any]]:
    with driver.session(database=database, default_access_mode=READ_ACCESS) as session:
        return [record.data() for record in session.run(query, **params)]


def paper_overview(driver: Driver, database: str) -> list[dict[str, Any]]:
    """One row per paper: id, title, topic, stance, section source, active claim count."""
    return _rows(driver, database, _OVERVIEW)


def paper_claims(driver: Driver, database: str, arxiv_id: str) -> list[dict[str, Any]]:
    """All of a paper's claims (active and superseded) with section, status and concepts."""
    return _rows(driver, database, _CLAIMS, arxiv_id=arxiv_id)
