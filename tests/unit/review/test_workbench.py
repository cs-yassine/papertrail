"""The workbench saves every answer, resumes, stays blind, and never calls an LLM or ingests."""

from __future__ import annotations

import ast
import builtins
import io
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from papertrail.review.labels import LabelPathError, LabelStore
from papertrail.review.sources import read_abstract

REPO = Path(__file__).resolve().parents[3]
WORKBENCH_FILES = [REPO / "scripts/workbench.py", *(REPO / "src/papertrail/review").glob("*.py")]


def _store(tmp_path: Path) -> LabelStore:
    return LabelStore(tmp_path / "reviews" / "stances.csv", key="arxiv_id", value="stance")


def test_labelling_three_papers_writes_three_rows_and_resumes(tmp_path: Path) -> None:
    store = _store(tmp_path)
    ids = ["a", "b", "c", "d"]
    t = datetime(2026, 12, 10, tzinfo=UTC)
    for k, v in [("a", "real"), ("b", "neutral"), ("c", "unsure")]:
        store.save(k, v, note=" why ", now=t)
    lines = store.path.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "arxiv_id,stance,note,labelled_at"
    assert len(lines) == 4
    assert store.latest()["a"] == {
        "arxiv_id": "a",
        "stance": "real",
        "note": "why",
        "labelled_at": t.isoformat(),
    }
    # A fresh store on the same file (a restart) resumes at the first paper still to do;
    # "unsure" counts as not done.
    restarted = _store(tmp_path)
    assert restarted.next_unlabelled(ids, skip=frozenset({"unsure"})) == 2
    restarted.save("c", "real")
    assert restarted.next_unlabelled(ids, skip=frozenset({"unsure"})) == 3
    assert restarted.latest()["c"]["stance"] == "real"  # the latest row wins


def test_labels_are_written_only_under_a_reviews_dir_as_csv(tmp_path: Path) -> None:
    with pytest.raises(LabelPathError):
        LabelStore(tmp_path / "var" / "stances.csv", key="k", value="v")
    with pytest.raises(LabelPathError):
        LabelStore(tmp_path / "reviews" / "stances.json", key="k", value="v")


def test_abstract_comes_from_the_cache_or_is_absent(tmp_path: Path) -> None:
    assert read_abstract(tmp_path, "2001.00001v1") is None
    atom = tmp_path / "atom" / "2001.00001v1"
    atom.parent.mkdir(parents=True)
    atom.write_text(
        '<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Widgets\n are</title>'
        "<summary>We study\n widgets.</summary><published>2020-01-02T00:00:00Z</published>"
        "</entry></feed>",
        encoding="utf-8",
    )
    got = read_abstract(tmp_path, "2001.00001v1")
    assert got is not None
    assert (got.title, got.abstract, got.year) == ("Widgets are", "We study widgets.", "2020")


def test_the_workbench_code_never_names_a_proposal_file() -> None:
    for path in WORKBENCH_FILES:
        assert "proposal" not in path.read_text(encoding="utf-8").lower(), path


def test_the_workbench_imports_nothing_from_llm_or_ingestion() -> None:
    for path in WORKBENCH_FILES:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = (
                [a.name for a in node.names]
                if isinstance(node, ast.Import)
                else [node.module or ""]
                if isinstance(node, ast.ImportFrom)
                else []
            )
            for name in names:
                assert not name.startswith(("papertrail.llm", "papertrail.ingestion")), (
                    path,
                    name,
                )


def test_loading_labels_and_abstracts_never_opens_a_proposal_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    opened: list[str] = []
    real_open = builtins.open

    def spy(file: Any, *args: Any, **kwargs: Any) -> Any:
        opened.append(str(file))
        return real_open(file, *args, **kwargs)

    (tmp_path / "var").mkdir()
    (tmp_path / "var" / "stance_proposals.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(builtins, "open", spy)
    monkeypatch.setattr(io, "open", spy)  # pathlib opens through io.open
    store = _store(tmp_path)
    store.save("a", "real")
    store.latest()
    store.next_unlabelled(["a", "b"])
    read_abstract(tmp_path, "a")
    assert opened  # the spy saw the label file, so it is wired in
    assert not [p for p in opened if "proposal" in p]
