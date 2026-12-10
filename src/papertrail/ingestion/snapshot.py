"""Graph snapshot: export the graph (or a set of papers) to JSONL, and import it elsewhere.

The local Docker Neo4j is the source of truth (plan decision (a)5). A snapshot is how the
graph reaches another database: a fresh container now, Aura at deployment (Phase 11), and a
small CI fixture graph later (correction #14).

Format: one JSON object per line.
- First line: ``{"kind": "meta", "version": 1, "counts": {...}}``.
- Then nodes: ``{"kind": "node", "label", "key", "props"}``.
- Then relationships: ``{"kind": "rel", "type", "start", "end", "props"}``. ``start`` and
  ``end`` are ``[label, key]``.

Nodes are keyed by their unique property: Paper.arxiv_id, Claim.content_hash, Concept.name.

Export, given ``papers``: those papers, their claims (any status), the concepts those claims
are ABOUT, and only the claim-to-claim edges with both ends inside the set.

Import MERGEs on the keys and replaces properties, so it is idempotent. Counts are then read
back and compared with the meta line.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Collection, Iterable, Iterator
from pathlib import Path
from typing import Any

from neo4j import AsyncDriver

from papertrail.domain.failures import PaperTrailError
from papertrail.ingestion.concept_linker import CONCEPT_CONSTRAINT
from papertrail.ingestion.schema import ensure_schema

FORMAT_VERSION = 1
KEYS = {"Paper": "arxiv_id", "Claim": "content_hash", "Concept": "name"}
CLAIM_EDGES = ("ADJUDICATED", "SUPPORTS", "CONTRADICTS", "DISPUTES")
REL_ENDS = {
    "HAS_CLAIM": ("Paper", "Claim"),
    "ABOUT": ("Claim", "Concept"),
    **{t: ("Claim", "Claim") for t in CLAIM_EDGES},
}
BATCH = 500  # rows per UNWIND


class SnapshotMismatchError(PaperTrailError):
    """The target graph does not hold what the snapshot says it should."""


_PAPERS = """
MATCH (p:Paper) WHERE $all OR p.arxiv_id IN $ids
RETURN p.arxiv_id AS k, properties(p) AS props
"""
_CLAIMS = """
MATCH (p:Paper)-[:HAS_CLAIM]->(c:Claim) WHERE $all OR p.arxiv_id IN $ids
RETURN p.arxiv_id AS paper, c.content_hash AS k, properties(c) AS props
"""
_CONCEPTS = """
MATCH (p:Paper)-[:HAS_CLAIM]->(c:Claim)-[:ABOUT]->(k:Concept) WHERE $all OR p.arxiv_id IN $ids
RETURN c.content_hash AS claim, k.name AS k, properties(k) AS props
"""
_CLAIM_EDGES = """
MATCH (a:Claim)-[r]->(b:Claim)
WHERE type(r) IN $types AND a.content_hash IN $hashes AND b.content_hash IN $hashes
RETURN type(r) AS type, a.content_hash AS s, b.content_hash AS e, properties(r) AS props
"""


async def _rows(
    driver: AsyncDriver, database: str, query: str, **params: Any
) -> list[dict[str, Any]]:
    async with driver.session(database=database) as session:
        result = await session.run(query, **params)
        return [r.data() async for r in result]


async def export_records(
    driver: AsyncDriver, database: str, papers: Collection[str] | None = None
) -> list[dict[str, Any]]:
    """All snapshot records, meta first, in a stable order."""
    scope = {"all": papers is None, "ids": sorted(papers or [])}
    nodes: list[dict[str, Any]] = []
    rels: list[dict[str, Any]] = []
    for r in await _rows(driver, database, _PAPERS, **scope):
        nodes.append({"kind": "node", "label": "Paper", "key": r["k"], "props": r["props"]})
    claim_rows = await _rows(driver, database, _CLAIMS, **scope)
    hashes = sorted({r["k"] for r in claim_rows})
    seen_claims: set[str] = set()
    for r in claim_rows:
        if r["k"] not in seen_claims:
            seen_claims.add(r["k"])
            nodes.append({"kind": "node", "label": "Claim", "key": r["k"], "props": r["props"]})
        rels.append(_rel("HAS_CLAIM", ("Paper", r["paper"]), ("Claim", r["k"]), {}))
    seen_concepts: set[str] = set()
    for r in await _rows(driver, database, _CONCEPTS, **scope):
        if r["k"] not in seen_concepts:
            seen_concepts.add(r["k"])
            nodes.append({"kind": "node", "label": "Concept", "key": r["k"], "props": r["props"]})
        rels.append(_rel("ABOUT", ("Claim", r["claim"]), ("Concept", r["k"]), {}))
    for r in await _rows(driver, database, _CLAIM_EDGES, types=list(CLAIM_EDGES), hashes=hashes):
        rels.append(_rel(r["type"], ("Claim", r["s"]), ("Claim", r["e"]), r["props"]))
    nodes.sort(key=lambda n: (n["label"], n["key"]))
    rels = sorted({json.dumps(r, sort_keys=True): r for r in rels}.values(), key=_rel_order)
    meta = {"kind": "meta", "version": FORMAT_VERSION, "counts": counts_of([*nodes, *rels])}
    return [meta, *nodes, *rels]


def _rel(
    t: str, start: tuple[str, str], end: tuple[str, str], props: dict[str, Any]
) -> dict[str, Any]:
    return {"kind": "rel", "type": t, "start": list(start), "end": list(end), "props": props}


def _rel_order(r: dict[str, Any]) -> tuple[str, str, str]:
    return (r["type"], r["start"][1], r["end"][1])


def counts_of(records: Iterable[dict[str, Any]]) -> dict[str, int]:
    c: Counter[str] = Counter()
    for r in records:
        if r["kind"] == "node":
            c[r["label"]] += 1
        elif r["kind"] == "rel":
            c[r["type"]] += 1
    return dict(sorted(c.items()))


def write_jsonl(records: Iterable[dict[str, Any]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n")


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    if (
        not records
        or records[0].get("kind") != "meta"
        or records[0].get("version") != FORMAT_VERSION
    ):
        raise SnapshotMismatchError(f"{path}: not a version-{FORMAT_VERSION} graph snapshot")
    return records


def _batches(items: list[dict[str, Any]]) -> Iterator[list[dict[str, Any]]]:
    for i in range(0, len(items), BATCH):
        yield items[i : i + BATCH]


async def import_records(
    driver: AsyncDriver, database: str, records: list[dict[str, Any]], embedding_dim: int
) -> None:
    """MERGE every node and relationship, then check the counts against the meta line."""
    meta, body = records[0], records[1:]
    nodes = [r for r in body if r["kind"] == "node"]
    rels = [r for r in body if r["kind"] == "rel"]
    # Labels and types are formatted into Cypher, so only known ones are accepted.
    bad = {n["label"] for n in nodes} - set(KEYS)
    bad |= {r["type"] for r in rels} - set(REL_ENDS)
    bad |= {
        f"{r['type']}:{r['start'][0]}->{r['end'][0]}"
        for r in rels
        if r["type"] in REL_ENDS and (r["start"][0], r["end"][0]) != REL_ENDS[r["type"]]
    }
    if bad:
        raise SnapshotMismatchError(f"unknown labels or relationship types: {sorted(bad)}")
    await ensure_schema(driver, database, embedding_dim)
    async with driver.session(database=database) as session:
        await session.run(CONCEPT_CONSTRAINT)
    async with driver.session(database=database) as session:
        for label, key in KEYS.items():
            rows = [{"key": n["key"], "props": n["props"]} for n in nodes if n["label"] == label]
            for batch in _batches(rows):
                await session.run(
                    f"UNWIND $rows AS row MERGE (n:{label} {{{key}: row.key}}) SET n = row.props",
                    rows=batch,
                )
        for rtype in sorted({r["type"] for r in rels}):
            s_label, e_label = REL_ENDS[rtype]
            rows = [
                {"s": r["start"][1], "e": r["end"][1], "props": r["props"]}
                for r in rels
                if r["type"] == rtype
            ]
            for batch in _batches(rows):
                await session.run(
                    f"UNWIND $rows AS row "
                    f"MATCH (a:{s_label} {{{KEYS[s_label]}: row.s}}), "
                    f"(b:{e_label} {{{KEYS[e_label]}: row.e}}) "
                    f"MERGE (a)-[r:{rtype}]->(b) SET r = row.props",
                    rows=batch,
                )
    papers = sorted(n["key"] for n in nodes if n["label"] == "Paper")
    got = counts_of(await export_records(driver, database, papers))
    if got != meta["counts"]:
        raise SnapshotMismatchError(f"imported counts {got} != snapshot counts {meta['counts']}")
