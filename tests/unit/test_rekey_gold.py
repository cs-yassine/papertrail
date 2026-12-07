"""Re-key proposals: exact, reworded-above-threshold, and no-match cases.

Would fail to catch: whether the threshold suits real re-extractions (unknowable until one
happens; the dry run prints every similarity so it can be judged then).
"""

from __future__ import annotations

from scripts.rekey_gold import EmbeddedClaim, propose_rekey


def _c(arxiv_id: str, h: str, *v: float) -> EmbeddedClaim:
    return EmbeddedClaim(arxiv_id=arxiv_id, content_hash=h, embedding=list(v))


def test_unchanged_text_maps_to_itself() -> None:
    (p,) = propose_rekey([_c("A", "h1", 1, 0)], [_c("A", "h1", 1, 0)], 0.9)
    assert (p.new_hash, p.similarity) == ("h1", 1.0)


def test_reworded_claim_above_threshold_maps_to_the_closest() -> None:
    new = [_c("A", "far", 0, 1), _c("A", "close", 0.99, 0.14)]
    (p,) = propose_rekey([_c("A", "old", 1, 0)], new, 0.9)
    assert p.new_hash == "close"
    assert p.similarity is not None and p.similarity > 0.9


def test_below_threshold_needs_hand_repair() -> None:
    (p,) = propose_rekey([_c("A", "old", 1, 0)], [_c("A", "new", 0, 1)], 0.9)
    assert p.new_hash is None
    assert p.similarity == 0.0


def test_matches_never_cross_papers() -> None:
    (p,) = propose_rekey([_c("A", "old", 1, 0)], [_c("B", "same-vector", 1, 0)], 0.9)
    assert (p.new_hash, p.similarity) == (None, None)
