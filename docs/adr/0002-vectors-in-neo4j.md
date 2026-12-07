# ADR-0002: Claim embeddings live in Neo4j, next to the graph

**Status:** accepted
**Date:** 2026-12-07
**Phase:** P2

## Context
Retrieval fuses vector search, fulltext search and 1-hop graph expansion, and P3's candidate
generation needs nearest neighbours across papers. A separate vector database would add a
second store to keep in sync, and the free options add an account or a running service.

## Decision
Each claim's bge-small embedding (384 dims, L2-normalised, computed locally on CPU) is stored as
`Claim.embedding`, with a cosine vector index `claim_embedding` and a fulltext index
`claim_text`. Embeddings are computed at write time and cached on disk under `var/`.

## Consequences
- One store, one transaction per paper: a claim and its vector are written or rolled back together.
- AuraDB's vector index post-filters (correction #11), so `status='active'` filtering needs
  overfetch. That is verified on Aura in P4, not assumed.
- Changing the embedding model means re-embedding every claim and rebuilding the index. The
  writer refuses vectors of the wrong dimension, so a model mix-up fails loudly.
