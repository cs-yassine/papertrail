"""Compare the owner's blind labels with Claude Code's on the sample (`make dev-gate-agreement`).

Prints nothing about Claude's labels until the owner has labelled the whole sample. The bars are
``dev_gate_min_kappa`` and ``dev_gate_min_same_answer`` in config. No LLM call.
"""

from __future__ import annotations

from papertrail.config import get_settings
from papertrail.evals.dev_gate import GateLabel, agreement, owner_sample
from papertrail.review.gate_cards import load_cards
from papertrail.review.labels import REVIEWS_DIR, LabelStore

OWNER = LabelStore(REVIEWS_DIR / "dev_gate_labels.csv", key="item_id", value="label")
CLAUDE = LabelStore(REVIEWS_DIR / "dev_gate_labels_claude.csv", key="item_id", value="label")


def _labels(store: LabelStore) -> dict[str, GateLabel]:
    return {k: GateLabel.decode(row["label"]) for k, row in store.latest().items()}


def main() -> None:
    s = get_settings()
    sample = owner_sample(load_cards().values(), s.dev_gate_owner_sample)
    owner = _labels(OWNER)
    missing = sum(c.item_id not in owner for c in sample)
    if missing or not sample:
        print(f"{missing} of {len(sample)} sample questions still to label: make workbench")
        return
    claude = _labels(CLAUDE)
    got = agreement(sample, owner, claude)
    kappa = "undefined" if got.kappa is None else f"{got.kappa:.2f}"
    print(
        f"cards: {got.same_card}/{got.cards} the same, kappa {kappa} (bar {s.dev_gate_min_kappa})"
    )
    print(
        f"answered or not: {got.same_answer}/{got.questions} the same "
        f"(bar {s.dev_gate_min_same_answer})"
    )
    ok = got.holds(s.dev_gate_min_kappa, s.dev_gate_min_same_answer)
    print("MET: Claude's labels may be used" if ok else "NOT MET: the owner labels the rest")
    for c in sample:
        o, m = owner[c.item_id], claude[c.item_id]
        differ = [
            k for k in c.cards if (k.content_hash in o.relevant) != (k.content_hash in m.relevant)
        ]
        if differ or o.answers != m.answers:
            print(f"\n{c.question}\n  owner {o.answers}, Claude {m.answers}")
            for k in differ:
                who = "owner" if k.content_hash in o.relevant else "Claude"
                print(f"  only {who}: {k.text[:110]}")


if __name__ == "__main__":
    main()
