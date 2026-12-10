"""Print the results table from committed results files: `make eval-report LABELS="a b"`.

Every number comes from a results file (CLAUDE.md rule 1). The first label is the reference;
other columns show their delta against it. A metric a file lacks prints as "-".
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from papertrail.config import get_settings

ROWS = (
    ("items", "items"),
    ("excluded", "excluded (judge)"),
    ("hit_at_5", "hit@5"),
    ("citation_precision", "citation precision"),
    ("citation_recall", "citation recall"),
    ("correctness", "correctness (judge)"),
    ("correct_refusal_rate", "correct refusal"),
    ("false_answer_rate", "false answer"),
    ("false_refusal_rate", "false refusal"),
    ("cites_both_sides", "cites both sides"),
    ("conflict_surfaced", "conflict surfaced"),
    ("conflict_false_alarm_rate", "conflict false alarm"),
    ("latency_p50_s", "latency p50 (s)"),
    ("latency_p95_s", "latency p95 (s)"),
    ("llm_calls_per_query", "LLM calls / query"),
    ("list_cost_per_query_usd", "list-price-equivalent $ / query"),
)


def _fmt(v: Any) -> str:
    if v is None:
        return "-"
    if isinstance(v, int):
        return str(v)
    return f"{v:.3f}"


def table(results: Sequence[Mapping[str, Any]], part: str = "overall") -> str:
    labels = [r["label"] for r in results]
    head = ["metric", *labels, *(f"Δ {lbl}" for lbl in labels[1:])]
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for key, name in ROWS:
        vals = [r["summary"].get(part, {}).get(key) for r in results]
        deltas = [
            _fmt(v - vals[0])
            if isinstance(v, int | float) and isinstance(vals[0], int | float)
            else "-"
            for v in vals[1:]
        ]
        lines.append("| " + " | ".join([name, *map(_fmt, vals), *deltas]) + " |")
    judges = sorted({r["judge_model"] for r in results})
    lines.append(f"\nslice: {part} · judge: {', '.join(judges)} · cost is list-price equivalent")
    return "\n".join(lines)


def load(label: str, results_dir: Path) -> dict[str, Any]:
    path = Path(label) if label.endswith(".json") else results_dir / f"{label}.json"
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data


def cli() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("labels", nargs="+", help="labels in evals/results/, or paths to .json")
    p.add_argument("--slice", default="overall")
    args = p.parse_args()
    results_dir = get_settings().eval_results_dir
    print(table([load(lbl, results_dir) for lbl in args.labels], args.slice))


if __name__ == "__main__":
    cli()
