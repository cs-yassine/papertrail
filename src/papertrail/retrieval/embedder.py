"""Local claim embeddings (bge-small on CPU, free), cached on disk.

The cache key is sha256(model name + text), so a re-run embeds nothing it has embedded
before, and switching models can never return another model's vectors. The cache lives under
``var/`` (gitignored). bge embeddings are L2-normalised, so cosine and dot product agree.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from pathlib import Path

from langchain_core.embeddings import Embeddings


class CachedEmbedder:
    """Wraps any LangChain ``Embeddings`` with a one-file-per-vector disk cache."""

    def __init__(self, inner: Embeddings, model_name: str, cache_dir: Path) -> None:
        self.inner = inner
        self.model_name = model_name
        self.cache_dir = cache_dir
        self.computed = 0  # vectors actually computed (not served from the cache)

    def _path(self, text: str) -> Path:
        digest = hashlib.sha256(f"{self.model_name}\x1f{text}".encode()).hexdigest()
        return self.cache_dir / digest[:2] / f"{digest}.json"

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        paths = [self._path(t) for t in texts]
        missing = [i for i, p in enumerate(paths) if not p.exists()]
        if missing:
            vectors = self.inner.embed_documents([texts[i] for i in missing])
            for i, vector in zip(missing, vectors, strict=True):
                paths[i].parent.mkdir(parents=True, exist_ok=True)
                paths[i].write_text(json.dumps(vector), encoding="utf-8")
            self.computed += len(missing)
        return [json.loads(p.read_text(encoding="utf-8")) for p in paths]


def local_embedder(model_name: str, cache_dir: Path) -> CachedEmbedder:
    """The production embedder. Imported lazily: loading torch costs seconds."""
    from langchain_huggingface import HuggingFaceEmbeddings

    inner = HuggingFaceEmbeddings(
        model_name=model_name, encode_kwargs={"normalize_embeddings": True}
    )
    return CachedEmbedder(inner, model_name, cache_dir)
