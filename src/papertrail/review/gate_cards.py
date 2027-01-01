"""The cards the owner labels for the gate's dev set. Written by `make dev-gate CARDS=1`."""

from __future__ import annotations

from pathlib import Path

from papertrail.evals.dev_gate import CardSet
from papertrail.review.labels import REVIEWS_DIR

CARDS = REVIEWS_DIR / "dev_gate_cards.jsonl"


def load_cards(path: Path = CARDS) -> dict[str, CardSet]:
    if not path.exists():
        return {}
    lines = path.read_text(encoding="utf-8").splitlines()
    sets = [CardSet.model_validate_json(line) for line in lines if line]
    return {s.item_id: s for s in sets}
