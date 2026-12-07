"""Application settings. Every threshold lives here; no magic numbers elsewhere."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from papertrail.domain.tasks import Task

ReasoningEffort = Literal["none", "default", "low", "medium", "high"]

# Tasks that must never fall back to another model (CLAUDE.md, model routing):
# EXTRACTION waits out quota so the corpus is extracted by one model; EVAL_JUDGE
# is pinned so eval runs stay comparable and the judge never becomes a generator.
PINNED_TASKS: frozenset[Task] = frozenset({Task.EXTRACTION, Task.EVAL_JUDGE})


_DEFAULT_REASONING_EFFORT: ReasoningEffort = "low"


def _every_task[V](value: V) -> dict[Task, V]:
    return dict.fromkeys(Task, value)


class Settings(BaseSettings):
    """Typed, env-driven configuration.

    Model identities (``model_*``) and the provider key have no default: an
    unset value fails at startup via pydantic's validation, rather than
    silently falling back to a hardcoded model name (CLAUDE.md rule 9 — no
    model name is ever hardcoded). Numeric thresholds may default, since the
    rule is specifically about model identities drifting unnoticed, not about
    every field requiring an explicit value.

    ``env_ignore_empty``: a ``KEY=`` line (as copied from ``.env.example``)
    counts as unset, so optional fields fall back to their defaults while
    required ones still fail as *missing*, not as an unparseable "".

    ``hide_input_in_errors``: a validation error must never echo the value it
    rejected — that value may be an API key (CLAUDE.md, security posture).

    ``extra="forbid"`` stays: a stale or misspelled key fails loudly instead of
    being silently ignored.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="forbid",
        env_ignore_empty=True,
        hide_input_in_errors=True,
    )

    # --- Provider (Groq-only; see docs/costs.md) ---
    groq_api_key: str

    # --- Model routing — no defaults anywhere; real IDs in docs/costs.md ---
    model_large: str
    model_small: str
    model_judge: str
    model_fallback: str

    # --- Embeddings ---
    embedding_model: str
    embedding_dim: int = 384

    # --- Neo4j ---
    neo4j_uri: str
    neo4j_user: str
    neo4j_password: str
    neo4j_database: str = "neo4j"

    # --- Local storage ---
    sqlite_path: Path = Path("var/papertrail.sqlite")
    checkpoint_path: Path = Path("var/checkpoints.sqlite")

    # --- Ingestion (P2) ---
    ingest_manifest_path: Path = Path("data/corpus_manifest.jsonl")
    ingest_raw_dir: Path = Path("var/raw")  # fetched pages; gitignored, never committed
    ingest_embed_cache_dir: Path = Path("var/embed_cache")
    arxiv_min_interval_s: float = 3.0  # arXiv API terms: at least 3 s between requests
    ingest_http_timeout_s: float = 30.0
    ingest_min_html_chars: int = 2_000  # a shorter 200 is an error or redirect page, not a paper
    # Sections longer than this are split, not truncated. The spike capped at 6000 chars,
    # which kept one extraction call well inside the 8K TPM window.
    ingest_section_chunk_chars: int = Field(default=6_000, gt=0)
    ingest_max_chunks_per_section: int = Field(default=4, ge=1)  # beyond it: counted as dropped
    ingest_min_section_chars: int = 200  # shorter "sections" are headings or stubs, not text
    # Per-paper budget: abstract + up to 4 chunks each of introduction and conclusion is 9
    # calls; each may need one repair. Output reserves max_tokens per call (ADR-0010).
    ingest_paper_max_input_tokens: int = 60_000
    ingest_paper_max_output_tokens: int = 48_000
    ingest_paper_max_llm_calls: int = 20
    ingest_paper_max_cost_usd: float = 1.0  # list-price equivalent; real spend is $0
    # scripts/rekey_gold.py: a superseded claim maps to its most similar new claim at or
    # above this cosine; below it the gold item needs hand repair.
    rekey_min_similarity: float = 0.90
    # Pre-registered in docs/costs.md (P3a bars): scripts/ingest.py flags a mean below this.
    extract_v2_min_claims_per_paper: float = 10.0
    # scripts/concepts_check.py, pre-registered in docs/costs.md before it ran: concepts
    # suppress claims if mean claims/paper with them < this ratio x without them.
    concepts_check_papers: int = 5
    concepts_check_min_ratio: float = 0.85

    # --- Retrieval ---
    retrieval_k: int = 8
    retrieval_overfetch: int = 4
    rrf_k: int = 60
    expand_enabled: bool = True
    expand_max_hops: int = 1
    expand_min_score: float = 0.60
    gate_min_relevant: int = 2
    prefilter_min_score: float = 0.50

    # --- Agent bounds ---
    max_steps: int = 8
    max_revisions: int = 1
    max_expansions: int = 1

    # --- Budget envelope ---
    # PROVISIONAL: sized for non-reasoning models. Phase 1's live audit
    # (`make audit-budgets`) re-derives the whole envelope against the routed
    # reasoning models' token overhead — do not treat these as final until it has run.
    budget_max_input_tokens: int = 14_000
    budget_max_output_tokens: int = 1_800  # PROVISIONAL — see docstring above
    budget_max_llm_calls: int = 8
    budget_max_cost_usd: float = 0.01
    budget_deadline_s: int = 30

    # --- LLM calls, per task (JSON objects in .env, keyed by Task value) ---
    # PROVISIONAL until `make audit-budgets` measures them: the Phase 0.5 spike
    # saw zero empty completions for EXTRACTION at 2000 / "low" (max 598 used);
    # the other tasks are unmeasured and are audited when their prompts exist.
    llm_max_tokens: dict[Task, int] = Field(default_factory=lambda: _every_task(2_000))
    llm_reasoning_effort: dict[Task, ReasoningEffort] = Field(
        default_factory=lambda: _every_task(_DEFAULT_REASONING_EFFORT)
    )
    # Tasks allowed to fall back to MODEL_FALLBACK (ADR-0014). Never a PINNED_TASK.
    llm_fallback_tasks: frozenset[Task] = frozenset({Task.ADJUDICATE})
    # Empty output with finish_reason="length": one escalation of max_tokens by
    # this factor, capped by the ceiling, then ReasoningBudgetExhaustedError.
    llm_reasoning_escalation_factor: float = 2.0
    llm_max_tokens_ceiling: int = 8_000  # one call can't exceed the 8K TPM window anyway
    llm_max_attempts: int = Field(default=3, ge=1)  # 5xx/network + short 429 waits, combined
    llm_retry_backoff_s: float = 2.0  # 5xx/network only; doubles per attempt
    llm_temperature: float = 0.0
    # Cheap input-token estimate for budget/limiter admission; reconciled with
    # the real usage afterwards, and overshoots are logged. 4.0 under-estimated 23 of 41 calls
    # in the P1 audit, by up to 13.6% (docs/costs.md); 3.5 errs on the high side.
    llm_chars_per_token: float = 3.5
    # `make audit-budgets` recommends max_tokens = p95(output incl. reasoning) x this.
    llm_audit_safety_factor: float = 2.0
    llm_cache_mode: Literal["read_write", "replay_only", "off"] = "read_write"
    llm_cache_path: Path = Path("var/llm_cache.sqlite")
    # List price per million tokens, [input, output], keyed by model ID. Used only
    # for the list-price-equivalent cost column (correction #12); real spend is $0.
    # Values and the date they were read live in docs/costs.md.
    llm_list_prices_per_mtok: dict[str, tuple[float, float]] = Field(default_factory=dict)

    # --- Rate limits, per model (each model is its own bucket) ---
    # Groq console, Settings -> Limits, read 2026-12-03; identical for all three
    # routed models (docs/costs.md). Response headers override these at runtime.
    ratelimit_rpm: int = 30
    ratelimit_rpd: int = 1_000
    ratelimit_tpm: int = 8_000
    ratelimit_tpd: int = 200_000
    # A 429 whose retry-after is at most this is waited out inline; anything
    # longer raises QuotaExhaustedError without spending a retry.
    ratelimit_max_inline_wait_s: float = 90.0
    ratelimit_store_path: Path = Path("var/ratelimit.sqlite")

    # --- Observability — optional, never load-bearing ---
    langfuse_public_key: str | None = None
    langfuse_secret_key: str | None = None
    langfuse_host: str | None = None

    # --- Eval ---
    eval_smoke_size: int = 10

    @field_validator("llm_max_tokens", "llm_reasoning_effort")
    @classmethod
    def _covers_every_task(cls, value: dict[Task, object]) -> dict[Task, object]:
        missing = set(Task) - set(value)
        if missing:
            raise ValueError(f"missing tasks: {sorted(t.value for t in missing)}")
        return value

    @field_validator("llm_fallback_tasks")
    @classmethod
    def _pinned_tasks_never_fall_back(cls, value: frozenset[Task]) -> frozenset[Task]:
        pinned = value & PINNED_TASKS
        if pinned:
            raise ValueError(f"pinned tasks cannot fall back: {sorted(t.value for t in pinned)}")
        return value


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide cached Settings instance.

    Required fields are populated from the environment / ``.env``, not from
    this call site; the pydantic mypy plugin (see pyproject.toml) teaches
    mypy that ``Settings()`` is valid despite the fields having no
    constructor defaults.
    """
    return Settings()
