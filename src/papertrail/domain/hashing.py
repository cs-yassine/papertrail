"""Claim identity: ``content_hash = sha256(arxiv_id + normalized text)`` (correction #1, ADR-0003).

The paper ID is part of the hash on purpose: two papers making the same claim must stay two
nodes, or provenance breaks. Normalisation only removes differences that never change meaning
(Unicode form, case, whitespace, trailing punctuation). Rewordings get different hashes; that
is intended, and is what ``scripts/rekey_gold.py`` exists for.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata

_WHITESPACE = re.compile(r"\s+")
_TRAILING_PUNCT = ".;:,!"
_SEPARATOR = "\x1f"  # cannot occur in an arXiv ID, so (id, text) pairs never collide


def normalize_claim_text(text: str) -> str:
    normalized = unicodedata.normalize("NFKC", text).casefold()
    return _WHITESPACE.sub(" ", normalized).strip().rstrip(_TRAILING_PUNCT).rstrip()


def claim_content_hash(arxiv_id: str, text: str) -> str:
    payload = f"{arxiv_id}{_SEPARATOR}{normalize_claim_text(text)}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
