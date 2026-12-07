# ADR-0003: A claim's identity is sha256(arxiv_id + normalised text)

**Status:** accepted
**Date:** 2026-12-07
**Phase:** P2

## Context
Re-running ingestion must not duplicate claims, so claims need a stable identity that does not
depend on a database-generated ID. The spec hashed the claim text alone, which merges the same
sentence from two papers into one node and breaks provenance (correction #1). Gold items need a
key that survives re-ingestion (correction #9).

## Decision
`content_hash = sha256(arxiv_id + "\x1f" + normalize(text))`. `normalize` applies NFKC,
casefold, whitespace collapse and trailing-punctuation stripping only. `content_hash` is unique
in Neo4j, claims are MERGEd on it, and gold items are keyed by it. `arxiv_id` keeps its
version suffix (e.g. `v2`).

## Consequences
- Idempotent writes: the same extraction written twice leaves identical counts (integration-tested).
- The same claim in two papers stays two nodes.
- Any rewording, including a re-extraction that phrases a claim slightly differently, gets a
  new hash. `scripts/rekey_gold.py` exists for that case (ADR-0013).
- A new arXiv version of a paper is a different paper to the graph.
