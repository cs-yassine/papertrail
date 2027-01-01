"""Sweep the relevance gate on its dev set (`make tune-thresholds`).

    uv run python -m scripts.tune_thresholds              # gate settings, then the writer prompt
    uv run python -m scripts.tune_thresholds --critique   # critique on, both revision prompts

Runs the real agent, critique off, on ``evals/dev_gate.jsonl`` once per gate setting, plus a
similarity cut that needs no model. Refusals happen before the critique, so switching it off
changes none of them. The writer runs on MODEL_SMALL: MODEL_LARGE is kept for eval rows, so
these counts do not predict a gold row's scores.

A ``grade-v2`` cut stops as soon as the rule can no longer pick it. If the writer causes enough
false refusals under the gate the rule picks, ``agent-synth-v2`` is then tried with that gate.

Refuses to run if a dev question is a gold question. Replies are cached: after a quota stop, run
it again and it resumes. The rule is in ``docs/preregistration/dev-gate-tuning.md``. Every number
printed comes from this run, and the evidence goes to ``docs/reviews/dev_gate_sweep.json``.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import uuid
from collections.abc import Callable, Sequence
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any

from neo4j import AsyncGraphDatabase

from papertrail import catalog
from papertrail.agent.harness import AgentHarness
from papertrail.agent.nodes.deps import AgentDeps
from papertrail.agent.repo import SqliteQueryRepo
from papertrail.config import Settings, get_settings
from papertrail.domain.failures import QuotaExhaustedError
from papertrail.evals.dev_gate import DevGateItem, GateLabel, problems
from papertrail.evals.run import eval_runtime
from papertrail.evals.tune_gate import (
    Outcome,
    RefusedBy,
    Tally,
    card_quality,
    group_of,
    ruled_out,
    select,
    similarity_cuts,
    tally,
)
from papertrail.llm.router import default_runtime
from papertrail.retrieval.hybrid import HybridGraphRetriever, retriever_from_settings
from papertrail.review.gate_cards import load_cards
from papertrail.review.labels import REVIEWS_DIR, LabelStore
from scripts.draft_dev_gate import read_jsonl

OUT = REVIEWS_DIR / "dev_gate_sweep.json"
CRITIQUE_OUT = REVIEWS_DIR / "dev_gate_critique.json"
REVISE_PROMPTS = ("revise-v1", "revise-v2")
LABELS = LabelStore(REVIEWS_DIR / "dev_gate_labels_claude.csv", key="item_id", value="label")
CURRENT = "grade-v1"
GATE_OFF = "gate off"  # always run in full: it shows what the gate protects against
WRITER = "agent-synth-v2"
# Closest to today first: that order breaks ties in the rule.
SETTINGS: dict[str, dict[str, Any]] = {
    CURRENT: {"gate_prompt": "grade-v1"},
    GATE_OFF: {"agent_gate": False},
    "grade-v2 >= 2": {"gate_prompt": "grade-v2", "gate_min_score": 2},
    "grade-v2 >= 1": {"gate_prompt": "grade-v2", "gate_min_score": 1},
    "grade-v2 >= 3": {"gate_prompt": "grade-v2", "gate_min_score": 3},
}


def dev_settings(s: Settings, **changes: Any) -> Settings:
    """Eval behaviour without the critique, on the small model, logging away from the demo's."""
    fixed: dict[str, Any] = {
        "agent_critique": False,
        "model_large": s.model_small,
        "sqlite_path": Path("var/tune_log.sqlite"),
        "checkpoint_path": Path("var/tune_checkpoints.sqlite"),
    }
    return s.model_copy(update=fixed | changes)


async def run_setting(
    items: Sequence[DevGateItem],
    s: Settings,
    retriever: HybridGraphRetriever,
    stop: Callable[[list[Outcome]], bool],
) -> tuple[list[Outcome], list[dict[str, Any]]]:
    base, calls = eval_runtime(default_runtime())
    deps = AgentDeps(replace(base, settings=s), retriever, catalog.load_topics(s.topics_path))
    harness = AgentHarness(
        deps, SqliteQueryRepo(s.sqlite_path), deadline_s=s.eval_agent_deadline_s, strict=True
    )
    outcomes, details = [], []
    for item in items:
        start = len(calls.calls)
        got = await harness.run(item.question, uuid.uuid4().hex)
        if got.failure:
            raise SystemExit(f"{item.id} failed: {got.failure}. Nothing was scored.")
        st, made = got.state, calls.calls[start:]
        if any(c.served_by != s.model_small for c in made):
            raise SystemExit("a call left MODEL_SMALL: the sweep must not spend other models")
        refused = st.confidence == "refused"
        by: RefusedBy | None = None
        if refused:
            by = "gate" if st.draft is None else "writer"
        outcomes.append(Outcome(item.id, by, len(made)))
        kept = set(st.relevant)
        details.append(
            {
                "item_id": item.id,
                "refused_by": by,
                "calls": len(made),
                "relevant": [c.content_hash for c in st.cards if c.n in kept],
                "expanded": st.expansions_used > 0,
                "confidence": st.confidence,
                "answer": st.answer,
                "revisions": st.revisions_used,
                "reasons": list(st.reasons),
                "degraded": st.degraded,
            }
        )
        if stop(outcomes):
            break
    return outcomes, details


async def critique_run() -> None:
    """Today's agent with the critique on, once per revision prompt."""
    s = get_settings()
    items = [DevGateItem.model_validate(i) for i in read_jsonl(s.dev_gate_path)]
    if found := problems(items, [g["question"] for g in read_jsonl(s.eval_dataset_path)]):
        raise SystemExit(f"dev set not usable: {found}")
    driver = AsyncGraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
    try:
        retriever = retriever_from_settings(s, driver, default_runtime())
        runs = {}
        for version in REVISE_PROMPTS:
            on = dev_settings(s, agent_critique=True, agent_revise_prompt=version)
            _, runs[version] = await run_setting(items, on, retriever, lambda so_far: False)
    except QuotaExhaustedError as exc:
        print(f"Quota stop: {exc}. Resume: make tune-thresholds CRITIQUE=1")
        return
    finally:
        await driver.close()
    CRITIQUE_OUT.write_text(
        json.dumps({"model": s.model_small, "runs": runs}, indent=1, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    for version, details in runs.items():
        answered = [d for d in details if d["refused_by"] is None]
        degraded = [d["item_id"] for d in answered if d["degraded"]]
        print(
            f"{version}: {len(answered)} answered, {sum(d['revisions'] > 0 for d in answered)} "
            f"revised, {len(degraded)} degraded {degraded}"
        )
    print(f"wrote {CRITIQUE_OUT}")


async def main() -> None:
    s = get_settings()
    items = [DevGateItem.model_validate(i) for i in read_jsonl(s.dev_gate_path)]
    if found := problems(items, [g["question"] for g in read_jsonl(s.eval_dataset_path)]):
        raise SystemExit(f"dev set not usable: {found}")
    labels = {k: GateLabel.decode(r["label"]) for k, r in LABELS.latest().items()}
    groups = {i.id: group_of(i, labels[i.id]) for i in items}
    cards = load_cards()
    sizes = {g: sum(v == g for v in groups.values()) for g in ("answer", "refuse", "no_evidence")}
    print(f"dev questions: {sizes}")

    driver = AsyncGraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
    tallies: list[Tally] = []
    report: dict[str, Any] = {}
    failed: set[str] = set()
    try:
        retriever = retriever_from_settings(s, driver, default_runtime())
        top = {}
        for i in items:
            # As deep as the retriever looks: inactive claims are filtered out after the search.
            hits = await retriever.store.vector(retriever.embed(i.question), retriever.leg_k)
            top[i.id] = hits[0].score
        cuts = similarity_cuts(top, groups)
        for group in ("answer", "refuse"):
            scores = [top[i] for i, g in groups.items() if g == group]
            print(f"top similarity, {group}: {min(scores):.3f} to {max(scores):.3f}")
        best = min((c for c in cuts if c.false_answers == 0), key=lambda c: c.false_refusals)
        print(f"best cut with no false answer: {best}")

        async def measure(name: str, changes: dict[str, Any], in_full: bool) -> None:
            def stop(so_far: list[Outcome]) -> bool:
                return not in_full and ruled_out(so_far, groups, tallies[0], s.dev_gate_min_gain)

            # Today's false refusals first, so a setting that cannot win stops early.
            order = sorted(items, key=lambda i: i.id not in failed)
            changed = dev_settings(s, **changes)
            outcomes, details = await run_setting(order, changed, retriever, stop)
            if len(outcomes) < len(items):
                report[name] = {"ruled_out_after": len(outcomes), "items": details}
                last = details[-1]
                print(f"{name:14} ruled out after {len(outcomes)} questions: {last['item_id']}")
                return
            t = tally(name, outcomes, groups)
            kept = {d["item_id"]: frozenset(d["relevant"]) for d in details}
            quality = card_quality(cards.values(), kept, labels)
            tallies.append(t)
            report[name] = {"tally": asdict(t), "cards": asdict(quality), "items": details}
            if name == CURRENT:
                failed.update(
                    o.item_id for o in outcomes if o.refused_by and groups[o.item_id] == "answer"
                )
            print(
                f"{name:14} false answers {t.false_answers}, false refusals {t.false_refusals} "
                f"(gate {t.gate_refusals}, writer {t.writer_refusals}), requests {t.calls}, "
                f"answered without evidence {t.answered_without_evidence} | "
                f"cards kept {quality.kept}, right {quality.kept_relevant} of {quality.relevant}"
            )

        try:
            for name, changes in SETTINGS.items():
                await measure(name, changes, in_full=name in (CURRENT, GATE_OFF))
            gate = select(tallies, CURRENT, s.dev_gate_min_gain)
            print(f"\nrule selects the gate: {gate}")
            chosen = gate
            base = next(t for t in tallies if t.setting == gate)
            if base.writer_refusals >= s.dev_gate_min_gain:
                name = f"{gate} + {WRITER}"
                await measure(name, SETTINGS[gate] | {"agent_writer_prompt": WRITER}, in_full=True)
                chosen = select([base, tallies[-1]], gate, s.dev_gate_min_gain)
            print(f"rule selects: {chosen}")
        except QuotaExhaustedError as exc:
            print(f"\nQuota stop: {exc}. Resume: make tune-thresholds")
            return
    finally:
        await driver.close()
    OUT.write_text(
        json.dumps(
            {
                "model": s.model_small,
                "groups": groups,
                "top_similarity": top,
                "similarity_cuts": [asdict(c) for c in cuts],
                "settings": report,
                "selected_gate": gate,
                "selected": chosen,
            },
            indent=1,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"wrote {OUT}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--critique", action="store_true", help="try both revision prompts")
    asyncio.run(critique_run() if parser.parse_args().critique else main())
