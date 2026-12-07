"""Embedding cache: nothing is embedded twice, and models never share vectors.

Would fail to catch: the real bge model's output (the writer's dimension check guards that).
"""

from __future__ import annotations

from pathlib import Path

from langchain_core.embeddings import Embeddings

from papertrail.retrieval.embedder import CachedEmbedder


class CountingEmbeddings(Embeddings):
    def __init__(self, value: float) -> None:
        self.value = value
        self.seen: list[str] = []

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        self.seen.extend(texts)
        return [[self.value, float(len(t))] for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]


def test_second_call_is_served_from_disk(tmp_path: Path) -> None:
    inner = CountingEmbeddings(1.0)
    first = CachedEmbedder(inner, "model-a", tmp_path).embed(["alpha", "beta"])
    again = CachedEmbedder(inner, "model-a", tmp_path)
    assert again.embed(["beta", "alpha", "gamma"]) == [first[1], first[0], [1.0, 5.0]]
    assert inner.seen == ["alpha", "beta", "gamma"]
    assert again.computed == 1


def test_a_different_model_never_reads_another_models_vectors(tmp_path: Path) -> None:
    CachedEmbedder(CountingEmbeddings(1.0), "model-a", tmp_path).embed(["alpha"])
    other = CountingEmbeddings(2.0)
    assert CachedEmbedder(other, "model-b", tmp_path).embed(["alpha"]) == [[2.0, 5.0]]
    assert other.seen == ["alpha"]
