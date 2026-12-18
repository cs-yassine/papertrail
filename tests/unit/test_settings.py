"""Guards the contract between ``.env`` files and ``papertrail.config.Settings``.

Phase 0 shipped green while the only local ``.env`` could not be loaded:
nothing called ``get_settings()`` yet, so nothing noticed. These tests make
that drift fail in ``make test`` instead of at the first Phase 1 call:

- ``.env.example`` and ``Settings`` list exactly the same keys;
- the example, with only the required keys filled in, is a loadable config;
- a missing model name and an unknown key both still fail loudly;
- a rejected value is never echoed in the error (it may be an API key);
- the developer's own ``.env``, when present, loads. CI has no ``.env``, so
  that one test skips there; the other tests cover the contract in CI.

Every test passes ``_env_file`` explicitly and clears the matching process
environment variables, so results do not depend on the caller's shell.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from pydantic import ValidationError

from papertrail.config import PINNED_TASKS, Settings
from papertrail.domain.tasks import Task

REPO_ROOT = Path(__file__).resolve().parents[2]
ENV_EXAMPLE = REPO_ROOT / ".env.example"
LOCAL_ENV = REPO_ROOT / ".env"

_KEY_LINE = re.compile(r"^([A-Z][A-Z0-9_]*)=(.*)$")

# Dummy values for the fields that have no default. Not real credentials, and
# deliberately not shaped like any provider's key (no "gsk_" / "AIza" prefix),
# so secret scanners never flag these fixtures as leaked credentials.
REQUIRED_DUMMIES = {
    "GROQ_API_KEY": "dummy-groq-key",
    "MODEL_LARGE": "dummy/large",
    "MODEL_SMALL": "dummy/small",
    "MODEL_JUDGE": "dummy/judge",
    "MODEL_FALLBACK": "dummy/fallback",
    "EMBEDDING_MODEL": "dummy/embedder",
    "NEO4J_URI": "bolt://localhost:7687",
    "NEO4J_USER": "neo4j",
    "NEO4J_PASSWORD": "dummy-password",
}


def _env_keys(path: Path) -> list[str]:
    keys = []
    for line in path.read_text(encoding="utf-8").splitlines():
        match = _KEY_LINE.match(line.strip())
        if match:
            keys.append(match.group(1))
    return keys


def _settings_keys() -> set[str]:
    return {name.upper() for name in Settings.model_fields}


def _required_keys() -> set[str]:
    return {name.upper() for name, field in Settings.model_fields.items() if field.is_required()}


def _filled_example(tmp_path: Path, overrides: dict[str, str | None]) -> Path:
    """Copy .env.example, setting the given keys (``None`` drops the line)."""
    out = []
    for line in ENV_EXAMPLE.read_text(encoding="utf-8").splitlines():
        match = _KEY_LINE.match(line.strip())
        if match and match.group(1) in overrides:
            value = overrides[match.group(1)]
            if value is None:
                continue
            line = f"{match.group(1)}={value}"
        out.append(line)
    path = tmp_path / ".env"
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    return path


@pytest.fixture(autouse=True)
def _clean_process_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in _settings_keys() | {"GOOGLE_API_KEY"}:
        monkeypatch.delenv(key, raising=False)


def test_env_example_lists_exactly_the_settings_fields() -> None:
    keys = _env_keys(ENV_EXAMPLE)
    assert len(keys) == len(set(keys)), "duplicate key in .env.example"
    assert set(keys) == _settings_keys()


def test_required_dummies_cover_every_required_field() -> None:
    # If a new required field is added, this fails until the dummies (and
    # therefore the tests below) know about it.
    assert set(REQUIRED_DUMMIES) == _required_keys()


def test_example_with_required_keys_filled_loads(tmp_path: Path) -> None:
    env_file = _filled_example(tmp_path, dict(REQUIRED_DUMMIES))

    settings = Settings(_env_file=env_file)

    assert settings.model_large == "dummy/large"
    # Blank optional lines fall back to code defaults instead of failing.
    assert settings.embedding_dim == Settings.model_fields["embedding_dim"].default
    assert settings.langfuse_host is None


def test_blank_model_name_fails_as_missing(tmp_path: Path) -> None:
    env_file = _filled_example(tmp_path, {**REQUIRED_DUMMIES, "MODEL_LARGE": ""})

    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=env_file)

    errors = exc_info.value.errors()
    assert [(e["type"], e["loc"]) for e in errors] == [("missing", ("model_large",))]


def test_unknown_key_fails_without_echoing_its_value(tmp_path: Path) -> None:
    secret = "dummy-value-that-must-never-appear-in-an-error"
    env_file = _filled_example(tmp_path, dict(REQUIRED_DUMMIES))
    with env_file.open("a", encoding="utf-8") as fh:
        fh.write(f"GOOGLE_API_KEY={secret}\n")

    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=env_file)

    errors = exc_info.value.errors()
    assert [(e["type"], e["loc"]) for e in errors] == [("extra_forbidden", ("google_api_key",))]
    assert secret not in str(exc_info.value)


def test_defaults_cover_every_task_and_never_let_pinned_tasks_fall_back(tmp_path: Path) -> None:
    settings = Settings(_env_file=_filled_example(tmp_path, dict(REQUIRED_DUMMIES)))

    assert set(settings.llm_max_tokens) == set(Task)
    assert set(settings.llm_reasoning_effort) == set(Task)
    assert not settings.llm_fallback_tasks & PINNED_TASKS


@pytest.mark.parametrize(
    ("key", "value", "message"),
    [
        ("LLM_FALLBACK_TASKS", '["adjudicate", "extraction"]', "pinned tasks cannot fall back"),
        ("LLM_MAX_TOKENS", '{"extraction": 2000}', "missing tasks"),
        ("LLM_REASONING_EFFORT", '{"extraction": "extreme"}', "literal_error"),
    ],
)
def test_bad_llm_task_config_fails_loudly(
    tmp_path: Path, key: str, value: str, message: str
) -> None:
    env_file = _filled_example(tmp_path, {**REQUIRED_DUMMIES, key: value})

    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=env_file)

    errors = exc_info.value.errors()
    assert any(message in e["msg"] or message == e["type"] for e in errors), errors


@pytest.mark.skipif(not LOCAL_ENV.exists(), reason="no local .env (expected in CI)")
def test_local_env_loads() -> None:
    try:
        Settings(_env_file=LOCAL_ENV)
    except ValidationError as exc:
        # Report field names and error types only, never values.
        problems = ", ".join(f"{'.'.join(map(str, e['loc']))}: {e['type']}" for e in exc.errors())
        pytest.fail(f".env does not match Settings ({problems}); compare with .env.example")


def test_claim_relations_are_off_by_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # ADR-0017: relation linking is a deliberate opt-in. The example's blank line must not
    # turn it on, and the code default must be off.
    monkeypatch.delenv("LINK_CLAIM_RELATIONS", raising=False)
    settings = Settings(_env_file=_filled_example(tmp_path, dict(REQUIRED_DUMMIES)))
    assert settings.link_claim_relations is False
    assert Settings.model_fields["link_claim_relations"].default is False


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"RETRIEVAL_LEG_K": "4", "RETRIEVAL_DIRECT_MAX": "9"}, "cannot exceed 2 x"),
        ({"RETRIEVAL_DIRECT_MAX": "0"}, "must be > 0"),
        ({"RETRIEVAL_LEG_K": "0"}, "must be > 0"),
    ],
)
def test_retrieval_cut_must_fit_the_two_legs(
    tmp_path: Path, overrides: dict[str, str], message: str
) -> None:
    # ADR-0020: the fused cut takes at most what the two legs fetched.
    env_file = _filled_example(tmp_path, {**REQUIRED_DUMMIES, **overrides})
    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=env_file)
    assert any(message in e["msg"] for e in exc_info.value.errors())
