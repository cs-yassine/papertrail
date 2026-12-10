"""The D8 blind relabel: fresh pairs, the owner's labels, the adjudicator's labels, agreement.

    uv run python -m scripts.relabel_pairs sample      # 12 pairs -> sheet + key (no LLM)
    uv run python -m scripts.relabel_pairs adjudicate  # the current adjudicator prompt (live)
    uv run python -m scripts.relabel_pairs score       # owner vs model, against the bar
    uv run python -m scripts.relabel_pairs --round 2 sample  # new files; earlier pairs excluded

The protocol and the bar (≥ 10 of 12 on three classes) are in `docs/labelling-guide.md`; the
owner set them before any pair was labelled.

- **sample** draws pairs from the current candidate lists (`candidates.select_candidates`,
  the live link settings) between the papers of each contested pair in the manifest (the
  ``anchor`` papers sharing a ``pair_key``). Each contested pair gets the same share, so one
  topic cannot fill the sheet. A pair is excluded if both its texts closely match the two
  sides of a spot-check row (word containment ≥ ``RELABEL_SEEN_OVERLAP``), because the owner has
  seen those, and re-extraction rewords claims slightly, so exact matching misses them.
  The sheet shows no cosine, label or rationale.
- **adjudicate** asks the current prompt one pair per call, through the guarded LLM path. It
  writes the verdicts to ``var/`` (gitignored), never to the graph or the ledger, so the owner
  cannot see them before labelling.
- **score** reads the owner's labels from the sheet and prints the agreement.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import re
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

from neo4j import AsyncGraphDatabase

from papertrail.config import get_settings
from papertrail.domain.hashing import normalize_claim_text
from papertrail.domain.relations import DISAGREEMENTS, Relation, canonical_pair
from papertrail.ingestion.candidates import Candidate, CandidateStore, LinkClaim, select_candidates

MANIFEST = Path("data/corpus_manifest.jsonl")
SPOT_CHECK = Path("docs/reviews/spike_spot_check.md")
GUIDE = Path("docs/labelling-guide.md")


@dataclass(frozen=True)
class RoundFiles:
    sheet: Path
    key: Path
    model: Path


def round_files(n: int) -> RoundFiles:
    """Round 1 kept its original names; later rounds get an ``_r<n>`` suffix."""
    suffix = "" if n == 1 else f"_r{n}"
    return RoundFiles(
        Path(f"docs/reviews/relabel_blind{suffix}.md"),
        Path(f"docs/reviews/relabel_pairs{suffix}.json"),
        Path(f"var/relabel_model{suffix}.json"),
    )


def earlier_round_pairs(n: int) -> list[tuple[str, str]]:
    """Text pairs of every earlier round's sheet: the owner has seen and labelled them."""
    out: list[tuple[str, str]] = []
    for r in range(1, n):
        for raw in json.loads(round_files(r).key.read_text(encoding="utf-8")):
            out.append((str(raw["lo"]["text"]), str(raw["hi"]["text"])))
    return out


LABELS = {r.value for r in Relation}


@dataclass(frozen=True)
class Pair:
    pair_key: str
    lo: LinkClaim
    hi: LinkClaim
    cosine: float


def contested_papers(manifest_lines: Sequence[str]) -> dict[str, frozenset[str]]:
    """pair_key -> the anchor papers that share it (the contested pairs of the corpus)."""
    groups: dict[str, set[str]] = {}
    for line in manifest_lines:
        if not line.strip():
            continue
        entry = json.loads(line)
        if entry.get("anchor") and entry.get("pair_key"):
            groups.setdefault(str(entry["pair_key"]), set()).add(str(entry["arxiv_id"]))
    return {k: frozenset(v) for k, v in groups.items() if len(v) == 2}


def seen_text_pairs(sheet: str) -> list[tuple[str, str]]:
    """The two claim texts of each spot-check row (`id` text | `id` text)."""
    row = re.compile(r"^\| \d+ \| `[^`]+` (.*?) \| `[^`]+` (.*?) \|", re.M)
    return [(a, b) for a, b in row.findall(sheet)]


def guide_examples(md: str) -> list[dict[str, str]]:
    """The guide's worked-examples table: claim texts, label and reason, references resolved.

    Rows read ``| n | `id` text | `id` text | **label** | why | ok |``. A text written as
    "(as above)" or "(as in 6)" is the full text given elsewhere for the same claim ID.
    """
    row = re.compile(
        r"^\| \d \| `([^`]+)` (.*?) \| `([^`]+)` (.*?) \| \*\*(\w+)\*\* \| (.*?) \| ok \|$", re.M
    )
    rows = row.findall(md)
    full = {
        i: t
        for ida, ta, idb, tb, _, _ in rows
        for i, t in ((ida, ta), (idb, tb))
        if not t.startswith("(")
    }
    return [
        {"a": full[ida], "b": full[idb], "label": label, "why": why}
        for ida, _, idb, _, label, why in rows
    ]


def overlap(a: str, b: str) -> float:
    """Share of the shorter text's words found in the longer one (overlap coefficient).

    Containment, not Jaccard: re-extraction often adds a clause ("Perhaps surprisingly, we
    find that ..."), which drags Jaccard down while the reader still recognises the claim.
    """
    wa, wb = _words(a), _words(b)
    return len(wa & wb) / min(len(wa), len(wb)) if wa and wb else 0.0


def _words(text: str) -> set[str]:
    """Word tokens split on any non-word character (claims use non-breaking hyphens)."""
    return set(re.findall(r"\w+", normalize_claim_text(text)))


def was_seen(a: str, b: str, seen: Sequence[tuple[str, str]], min_overlap: float) -> bool:
    """Both texts closely match the two sides of one seen pair, in either order."""
    return any(
        (overlap(a, x) >= min_overlap and overlap(b, y) >= min_overlap)
        or (overlap(a, y) >= min_overlap and overlap(b, x) >= min_overlap)
        for x, y in seen
    )


def draw(pool: dict[str, list[Pair]], n: int, seed: int) -> list[Pair]:
    """As equal a share per contested pair as the pools allow, then shuffled.

    Seats go round-robin, largest pool first, skipping exhausted pools, so a short topic's
    shortfall goes to the others. Fewer than ``n`` only if all pools together are short.
    """
    rng = random.Random(seed)
    keys = sorted(pool)
    share = dict.fromkeys(keys, 0)
    order = sorted(keys, key=lambda k: -len(pool[k]))
    for _ in range(min(n, sum(len(v) for v in pool.values()))):  # bounded by n seats
        k = min((k for k in order if share[k] < len(pool[k])), key=lambda k: share[k])
        share[k] += 1
    picked = [p for k in keys for p in rng.sample(pool[k], share[k])]
    rng.shuffle(picked)
    return picked


def collapse(label: str) -> str:
    """The three classes the bar is scored on: disagree, supports, neither."""
    return "disagree" if Relation(label) in DISAGREEMENTS else label


def owner_labels(sheet: str) -> dict[int, str]:
    """Row number -> the owner's label from the last column, normalized; blanks skipped."""
    out: dict[int, str] = {}
    for num, label in re.findall(r"^\| (\d+) \|.*\|\s*([A-Za-z]*)\s*\|\s*$", sheet, re.M):
        if label:
            if label.lower() not in LABELS:
                raise ValueError(f"row {num}: {label!r} is not one of {sorted(LABELS)}")
            out[int(num)] = label.lower()
    return out


def agreement(owner: dict[int, str], model: dict[int, str]) -> tuple[int, int, int]:
    """(rows compared, agreement on three classes, agreement on all four labels)."""
    rows = sorted(owner.keys() & model.keys())
    three = sum(collapse(owner[i]) == collapse(model[i]) for i in rows)
    four = sum(owner[i] == model[i] for i in rows)
    return len(rows), three, four


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def render_sheet(pairs: Sequence[Pair], seed: int) -> str:
    lines = [
        "# Blind relabel (D8): label each pair with the guide",
        "",
        f"{len(pairs)} pairs you have not seen, sampled with seed {seed} from the candidate lists "
        "between the contested papers. Label each one with `docs/labelling-guide.md` only: "
        "contradicts, disputes, supports or neither. No other label is shown anywhere until "
        "you finish. The bar (owner, 2026-12-08): at least 10 of 12 agree with the adjudicator "
        "on three classes (disagree = contradicts or disputes, supports, neither).",
        "",
        "| # | claim A (paper) | claim B (paper) | your label |",
        "|---|---|---|---|",
    ]
    for i, p in enumerate(pairs, 1):
        lines.append(
            f"| {i} | {_cell(p.lo.text)} ({p.lo.arxiv_id}) | "
            f"{_cell(p.hi.text)} ({p.hi.arxiv_id}) | |"
        )
    return "\n".join(lines) + "\n"


async def _pool(seen: Sequence[tuple[str, str]]) -> dict[str, list[Pair]]:
    s = get_settings()
    contested = contested_papers(MANIFEST.read_text(encoding="utf-8").splitlines())
    partner = {a: k for k, papers in contested.items() for a in papers}
    driver = AsyncGraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
    pool: dict[str, dict[tuple[str, str], Pair]] = {k: {} for k in contested}
    try:
        store = CandidateStore(driver, s.neo4j_database)
        for anchor in await store.active_anchors():
            key = partner.get(anchor.arxiv_id)
            if key is None:
                continue
            neighbours = await store.neighbours(
                anchor.content_hash, s.link_candidates_k * s.link_overfetch
            )
            for cand in select_candidates(
                anchor, neighbours, k=s.link_candidates_k, min_sim=s.link_min_sim, ledgered=()
            ):
                if cand.claim.arxiv_id not in contested[key]:
                    continue
                if was_seen(anchor.text, cand.claim.text, seen, s.relabel_seen_overlap):
                    continue
                lo_hash, _ = canonical_pair(anchor.content_hash, cand.claim.content_hash)
                first = lo_hash == anchor.content_hash
                lo, hi = (anchor, cand.claim) if first else (cand.claim, anchor)
                pool[key][(lo.content_hash, hi.content_hash)] = Pair(key, lo, hi, cand.cosine)
    finally:
        await driver.close()
    return {k: sorted(v.values(), key=_order) for k, v in pool.items()}


def _order(p: Pair) -> tuple[str, str]:
    return p.lo.content_hash, p.hi.content_hash


async def sample(n: int, seed: int, rnd: int) -> None:
    f = round_files(rnd)
    examples = [(e["a"], e["b"]) for e in guide_examples(GUIDE.read_text(encoding="utf-8"))]
    seen = (
        seen_text_pairs(SPOT_CHECK.read_text(encoding="utf-8"))
        + examples
        + earlier_round_pairs(rnd)
    )
    pool = await _pool(seen)
    for k, pairs in sorted(pool.items()):
        print(f"  {k}: {len(pairs)} candidate pairs available")
    pairs = draw(pool, n, seed)
    if len(pairs) < n:
        print(f"  only {len(pairs)} pairs available; the bar was set for {n}: tell the owner")
    f.sheet.write_text(render_sheet(pairs, seed), encoding="utf-8")
    f.key.write_text(json.dumps([asdict(p) for p in pairs], indent=1) + "\n", encoding="utf-8")
    print(f"wrote {f.sheet} and {f.key} ({len(pairs)} pairs)")


async def adjudicate(rnd: int) -> None:
    from scripts.link import llm_adjudicator  # only this subcommand needs the LLM path

    s = get_settings()
    adj = llm_adjudicator(s)
    out: dict[str, dict[str, str | None]] = {}
    f = round_files(rnd)
    for i, raw in enumerate(json.loads(f.key.read_text(encoding="utf-8")), 1):
        lo, hi = LinkClaim(**raw["lo"]), LinkClaim(**raw["hi"])
        result = await adj(lo, [Candidate(hi, float(raw["cosine"]))])
        rec = result.records[0]
        out[str(i)] = {
            "relation": rec.relation.value if rec.relation else None,
            "rationale": rec.rationale,
            "served_by": rec.adjudicated_by,
        }
    f.model.parent.mkdir(exist_ok=True)
    f.model.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    failed = [k for k, v in out.items() if v["relation"] is None]
    served = sorted({str(v["served_by"]) for v in out.values()})
    print(f"wrote {f.model}: {len(out)} pairs, {len(failed)} failed, served by {served}")


def score(rnd: int) -> None:
    f = round_files(rnd)
    owner = owner_labels(f.sheet.read_text(encoding="utf-8"))
    raw = json.loads(f.model.read_text(encoding="utf-8"))
    model = {int(k): str(v["relation"]) for k, v in raw.items() if v["relation"]}
    total = len(raw)
    compared, three, four = agreement(owner, model)
    for i in sorted(owner.keys() | model.keys()):
        o, m = owner.get(i), model.get(i)
        same = o is not None and m is not None and collapse(o) == collapse(m)
        flag = "" if same else "  <- differs"
        print(f"  {i:>2}: owner {o or '-':<12} model {m or '-':<12}{flag}")
    print(f"compared {compared} of {total}; three classes {three}/{total}; four {four}/{total}")
    s = get_settings()
    passed = total == s.relabel_pairs and three >= s.relabel_min_agreement
    bar = f"{s.relabel_min_agreement} of {s.relabel_pairs}"
    print(f"PASS (bar {bar})" if passed else f"BELOW THE BAR {bar} or incomplete: ask the owner")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--round", type=int, default=1, dest="rnd", help="relabel round")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("sample")
    p.add_argument("--n", type=int, default=None, help="default: RELABEL_PAIRS")
    p.add_argument("--seed", type=int, default=0)
    sub.add_parser("adjudicate")
    sub.add_parser("score")
    args = parser.parse_args()
    if args.cmd == "sample":
        asyncio.run(sample(args.n or get_settings().relabel_pairs, args.seed, args.rnd))
    elif args.cmd == "adjudicate":
        asyncio.run(adjudicate(args.rnd))
    else:
        score(args.rnd)


if __name__ == "__main__":
    main()
