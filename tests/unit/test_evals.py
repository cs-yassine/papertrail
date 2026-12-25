"""Every eval metric on hand-built inputs, the dataset rules, and the judge's exclusion paths.

Would fail to catch: whether the live judge grades sensibly (that is the judge model's job;
the results file records which model and prompt version did it).
"""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from papertrail.config import Settings
from papertrail.domain.evals import (
    ClaimMeta,
    GoldItem,
    JudgeOutcome,
    JudgeVerdict,
    SystemAnswer,
    deterministic_correctness,
    is_conflicted,
    score_item,
    summarize,
    validate_dataset,
)
from papertrail.domain.failures import CacheMissError, QuotaExhaustedError
from papertrail.evals import run as run_module
from papertrail.evals.judge import judge_answer, judge_budget
from papertrail.evals.report import table
from papertrail.evals.run import (
    Progress,
    evaluate,
    git_commit,
    load_dataset,
    results_document,
    retrieval_config,
    run_key,
)
from papertrail.llm.cache import CacheMode
from tests.unit.llm.fakes import JUDGE, SMALL, FakeTransport, Reply, make_runtime, make_settings

POS = {"t": ("yes", "no")}
META = {
    "y1": ClaimMeta("p1", "t", "yes"),
    "n1": ClaimMeta("p2", "t", "no"),
    "z1": ClaimMeta("p3", "t", "neutral"),
    "u1": ClaimMeta("p4", "t", None),
}
REPO = Path(__file__).resolve().parents[2]


def _item(slice_: str = "direct", **kw: Any) -> GoldItem:
    base: dict[str, Any] = {
        "id": f"i-{slice_}",
        "slice": slice_,
        "question": "q?",
        "author": "owner",
    }
    if slice_ == "conflict":
        base |= {"topic": "t", "sides": {"yes": ("y1",), "no": ("n1",)}, "key_points": ("k",)}
    elif slice_ != "unanswerable":
        base |= {"gold_claims": ("g1", "g2"), "key_points": ("k",)}
    return GoldItem(**(base | kw))


def _ans(**kw: Any) -> SystemAnswer:
    base: dict[str, Any] = {
        "retrieved": (),
        "answer": "a",
        "cited": (),
        "refused": False,
        "llm_calls": 1,
        "list_cost_usd": 0.001,
    }
    return SystemAnswer(**(base | kw))


def _score(item: GoldItem, ans: SystemAnswer, score: float | None = 1.0) -> Any:
    return score_item(item, ans, latency_s=1.0, meta=META, positions=POS, judge=JudgeOutcome(score))


def test_hit_at_5_reads_only_the_first_five_retrieved() -> None:
    assert _score(_item(), _ans(retrieved=("a", "b", "c", "d", "g2"))).hit_at_5 is True
    assert _score(_item(), _ans(retrieved=("a", "b", "c", "d", "e", "g1"))).hit_at_5 is False
    assert _score(_item("unanswerable"), _ans(retrieved=("g1",))).hit_at_5 is None


def test_citation_precision_and_recall_on_content_hashes() -> None:
    s = _score(_item(), _ans(cited=("g1", "x")))
    assert (s.citation_precision, s.citation_recall) == (0.5, 0.5)
    refused = _score(_item(), _ans(refused=True))
    assert (refused.citation_precision, refused.citation_recall) == (None, 0.0)


def test_refusal_rates_by_answerability() -> None:
    ok = _score(_item("unanswerable"), _ans(refused=True))
    bad = _score(_item("unanswerable"), _ans(refused=False))
    wrong = _score(_item(), _ans(refused=True))
    assert (ok.correct_refusal, ok.false_answer, ok.false_refusal) == (True, False, None)
    assert (bad.correct_refusal, bad.false_answer) == (False, True)
    assert (wrong.false_refusal, wrong.correct_refusal) == (True, None)


def test_is_conflicted_needs_both_positions_and_ignores_neutral_and_unlabelled() -> None:
    assert is_conflicted(["y1", "n1"], META, POS)
    assert not is_conflicted(["y1", "z1", "u1"], META, POS)
    assert not is_conflicted(["y1", "missing"], META, POS)


def test_conflict_surfaced_reports_both_halves() -> None:
    both = _score(_item("conflict"), _ans(cited=("y1", "n1")))
    one = _score(_item("conflict"), _ans(cited=("y1", "z1")))
    assert (both.cites_both_sides, both.is_conflicted, both.conflict_surfaced) == (True,) * 3
    assert (one.cites_both_sides, one.conflict_surfaced) == (False, False)
    assert both.conflict_false_alarm is None


def test_conflict_false_alarm_on_non_conflict_items() -> None:
    assert _score(_item(), _ans(cited=("y1", "n1"))).conflict_false_alarm is True
    assert _score(_item(), _ans(cited=("y1",))).conflict_false_alarm is False


def test_refusals_are_scored_without_a_judge() -> None:
    assert deterministic_correctness(_item("unanswerable"), _ans(refused=True)) == 1.0
    assert deterministic_correctness(_item("unanswerable"), _ans()) == 0.0
    assert deterministic_correctness(_item(), _ans(refused=True)) == 0.0
    assert deterministic_correctness(_item(), _ans()) is None


def test_summary_counts_exclusions_and_never_scores_them() -> None:
    kept = _score(_item(), _ans(cited=("g1",)), 1.0)
    dropped = score_item(
        _item(),
        _ans(),
        latency_s=3.0,
        meta=META,
        positions=POS,
        judge=JudgeOutcome(None, excluded="judge_failed: StructuredParseError"),
    )
    row = summarize([kept, dropped])
    assert (row["items"], row["excluded"], row["correctness"]) == (2, 1, 1.0)
    assert row["llm_calls_per_query"] == 1.0  # operational metrics cover every item
    unpriced = _score(_item(), _ans(priced=False))
    assert summarize([kept, unpriced])["list_cost_per_query_usd"] is None


def test_item_shape_rules() -> None:
    with pytest.raises(ValidationError):
        GoldItem(id="x", slice="direct", question="q", author="owner", key_points=("k",))
    with pytest.raises(ValidationError):
        _item("conflict", sides={"yes": ("y1",)})
    with pytest.raises(ValidationError):
        _item("unanswerable", gold_claims=("g1",))
    with pytest.raises(ValidationError):
        JudgeVerdict(score=0.7, rationale="r")


def test_dataset_validation_enforces_the_mix_and_the_stratified_smoke_slice() -> None:
    problems = validate_dataset([_item(), _item()])
    assert "duplicate id i-direct" in problems
    assert any(p.startswith("slice conflict: 0 items") for p in problems)
    assert any("smoke slice has 0 unanswerable" in p for p in problems)
    assert validate_dataset([_item()], frozen_counts=False) == []


def test_dev_fixture_loads_and_has_no_conflict_items() -> None:
    items = load_dataset(REPO / "evals/dev_dataset.jsonl")
    assert items and all(i.author == "claude" and i.smoke for i in items)
    assert not [i for i in items if i.slice == "conflict"]
    assert validate_dataset(items, frozen_counts=False) == []


def _budget() -> Any:
    return judge_budget(6000, 6000, 2, 1.0)


async def test_judge_scores_and_names_the_judge_model(tmp_path: Path) -> None:
    transport = FakeTransport({JUDGE: [Reply('{"score": 0.5, "rationale": "partial"}')]})
    runtime, calls, _ = make_runtime(tmp_path, transport)
    out = await judge_answer(_item(), "ans", runtime=runtime, calls=calls, budget=_budget())
    assert (out.score, out.excluded, out.judge_model) == (0.5, None, JUDGE)
    system, human = transport.calls[0][1][0], transport.calls[0][1][-1]
    assert "ans" in human.text and "ans" not in system.text.split("JSON Schema")[0]


async def test_judge_failure_is_excluded_not_zero(tmp_path: Path) -> None:
    transport = FakeTransport({JUDGE: [Reply('{"score": 0.7, "rationale": "x"}')] * 2})
    runtime, calls, _ = make_runtime(tmp_path, transport)
    out = await judge_answer(_item(), "ans", runtime=runtime, calls=calls, budget=_budget())
    assert out.score is None
    assert out.excluded == "judge_failed: StructuredParseError"


async def test_replay_only_miss_tells_you_to_re_record(tmp_path: Path) -> None:
    runtime, calls, _ = make_runtime(tmp_path, FakeTransport({}), cache_mode=CacheMode.REPLAY_ONLY)
    with pytest.raises(CacheMissError, match="re-record locally"):
        await judge_answer(_item(), "ans", runtime=runtime, calls=calls, budget=_budget())


class _Sys:
    name = "fake"
    prompt_version = "none"

    def __init__(self, answer: SystemAnswer) -> None:
        self._answer = answer

    async def answer(self, question: str) -> SystemAnswer:
        return self._answer


async def test_an_item_answered_by_the_judge_model_is_excluded() -> None:
    judged: list[str] = []

    async def judge(item: GoldItem, ans: str) -> JudgeOutcome:
        judged.append(item.id)
        return JudgeOutcome(1.0, judge_model=JUDGE)

    async def meta(hashes: Any) -> dict[str, ClaimMeta]:
        return {}

    rows = await evaluate(
        [_item(), _item("unanswerable")],
        _Sys(_ans(served_by=(SMALL, JUDGE))),
        judge=judge,
        judge_model=JUDGE,
        meta_lookup=meta,
        positions=POS,
    )
    assert [s.excluded for s, _ in rows] == ["judge_is_generator", "judge_is_generator"]
    assert judged == []


def test_report_prints_deltas_against_the_first_label() -> None:
    def res(label: str, hit: float) -> dict[str, Any]:
        return {"label": label, "judge_model": JUDGE, "summary": {"overall": {"hit_at_5": hit}}}

    out = table([res("baseline", 0.5), res("v0.5", 0.75)])
    assert "| hit@5 | 0.500 | 0.750 | 0.250 |" in out
    assert "list-price equivalent" in out


# --- results provenance: the commit a results file records ---


def _git(repo: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    )
    return done.stdout.strip()


def test_git_commit_reads_head_of_the_given_repo(tmp_path: Path) -> None:
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "commit", "-q", "--allow-empty", "-m", "x")
    assert git_commit(tmp_path) == _git(tmp_path, "rev-parse", "HEAD")


def test_git_commit_failure_is_reported_not_silent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    assert git_commit(tmp_path) is None
    assert "git_commit not recorded" in capsys.readouterr().err


def test_results_document_records_the_commit_it_is_given(tmp_path: Path) -> None:
    dataset = tmp_path / "d.jsonl"
    dataset.write_text("{}\n", encoding="utf-8")
    doc = results_document(
        label="l",
        system="s",
        slice_name="smoke",
        dataset=dataset,
        judge_model="j",
        rows=[],
        commit="abc123",
    )
    assert doc["git_commit"] == "abc123"


def test_results_document_records_the_retrieval_config(tmp_path: Path) -> None:
    # ADR-0020: a row's retrieval settings are provenance, read from the file, not memory.
    dataset = tmp_path / "d.jsonl"
    dataset.write_text("{}\n", encoding="utf-8")
    s = Settings.model_construct(
        retrieval_leg_k=8,
        retrieval_direct_max=14,
        rrf_k=60,
        retrieval_concept_max=3,
        retrieval_stance_max=3,
        retrieval_max_docs=18,
        retrieval_rewrite="add",
        baseline_k=8,
    )
    v05 = retrieval_config("v05", s)
    doc = results_document(
        label="l",
        system="v05",
        slice_name="smoke",
        dataset=dataset,
        judge_model="j",
        rows=[],
        retrieval=v05,
    )
    assert doc["retrieval"] == {
        "leg_k": 8,
        "direct_max": 14,
        "rrf_k": 60,
        "concept_max": 3,
        "stance_max": 3,
        "max_docs": 18,
        "rewrite": "add",
        "rewrite_prompt_version": "rewrite-v1",
    }
    off = Settings.model_construct(**{**s.__dict__, "retrieval_rewrite": "off"})
    assert retrieval_config("v05", off)["rewrite_prompt_version"] == "none"
    assert retrieval_config("baseline", s) == {"vector_k": 8}  # the frozen baseline's only knob


async def test_a_resumed_run_keeps_finished_items_and_answers_only_the_rest(
    tmp_path: Path,
) -> None:
    class Quota(_Sys):
        asked: list[str]

        def __init__(self, stop_at: int) -> None:
            super().__init__(_ans())
            self.asked, self.stop_at = [], stop_at

        async def answer(self, question: str) -> SystemAnswer:
            if len(self.asked) == self.stop_at:
                raise QuotaExhaustedError("m", "RPD")
            self.asked.append(question)
            return self._answer

    async def judge(item: GoldItem, ans: str) -> JudgeOutcome:
        return JudgeOutcome(1.0)

    async def meta(hashes: Any) -> dict[str, ClaimMeta]:
        return {}

    async def run(system: Quota) -> Any:
        items = [_item(id=f"i{n}", question=f"q{n}") for n in range(3)]
        return await evaluate(
            items,
            system,
            judge=judge,
            judge_model=JUDGE,
            meta_lookup=meta,
            positions=POS,
            progress=Progress(tmp_path / "row.partial.jsonl", "key"),
        )

    with pytest.raises(QuotaExhaustedError):
        await run(Quota(stop_at=2))
    first = Progress(tmp_path / "row.partial.jsonl", "key").done
    second = Quota(stop_at=9)
    rows = await run(second)
    assert second.asked == ["q2"]
    assert [s.item_id for s, _ in rows] == ["i0", "i1", "i2"]
    assert rows[0] == first["i0"]  # the latency measured the first time, not a replay's
    with pytest.raises(SystemExit, match="other code, data or settings"):
        Progress(tmp_path / "row.partial.jsonl", "another key")


@pytest.mark.parametrize("slice_name", ["full", "smoke"])
async def test_a_quota_stop_exits_with_what_was_saved_and_how_to_resume(
    slice_name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class StopsAtTheSecond(_Sys):
        asked = 0

        async def answer(self, question: str) -> SystemAnswer:
            self.asked += 1
            if self.asked == 2:
                raise QuotaExhaustedError("small-model", "RPD 100 reached")
            return self._answer

    async def no_meta(*_: Any) -> dict[str, ClaimMeta]:
        return {}

    runtime, _, _ = make_runtime(tmp_path, FakeTransport({}))
    system = StopsAtTheSecond(_ans(error="failed"))  # a failed answer needs no judge call
    monkeypatch.setattr(run_module, "default_runtime", lambda: runtime)
    monkeypatch.setattr(run_module, "build_system", lambda *_: system)
    monkeypatch.setattr(run_module, "graph_meta", no_meta)
    data = REPO / "evals/dev_dataset.jsonl"
    items = [i for i in load_dataset(data) if slice_name == "full" or i.smoke]
    s = make_settings(eval_progress_dir=tmp_path, eval_results_dir=tmp_path / "results")
    args = argparse.Namespace(
        system="stub", label="row", slice=slice_name, dataset=data, out=None, dev=True
    )
    with pytest.raises(SystemExit) as stop:
        await run_module.main(args, s)
    message = str(stop.value)  # a string code: Python prints it and exits with status 1
    assert "small-model: RPD 100 reached" in message
    if slice_name == "full":
        assert f"1 of {len(items)} items saved" in message
        assert "same command again" in message
        assert len((tmp_path / "row.partial.jsonl").read_text(encoding="utf-8").splitlines()) == 2
    else:
        assert "Nothing saved" in message
    assert not (tmp_path / "results").exists()


def test_the_run_key_changes_with_data_commit_and_settings(tmp_path: Path) -> None:
    data = tmp_path / "d.jsonl"
    data.write_text("a", encoding="utf-8")
    base = run_key(data, "c1", {"x": 1})
    assert base == run_key(data, "c1", {"x": 1})
    assert len({base, run_key(data, "c2", {"x": 1}), run_key(data, "c1", {"x": 2})}) == 3
    data.write_text("b", encoding="utf-8")
    assert run_key(data, "c1", {"x": 1}) != base
