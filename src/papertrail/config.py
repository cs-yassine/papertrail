"""Application settings. Every threshold lives here; no magic numbers elsewhere."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator, model_validator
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
    topics_path: Path = Path("data/topics.yaml")  # contested topics + positions (ADR-0017)
    stance_min_per_position: int = 4  # 3b acceptance: papers per position per topic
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
    # --- Relation linking (P3; docs/plan-p0-p3.md, ADR-0011; D4 values set by the owner) ---
    # ADR-0017: claim-to-claim relations are off in v0.5. The adjudicator failed three
    # pre-registered blind relabel rounds (19/35 agreement with the owner), so `make link`
    # writes concepts only unless this is set true deliberately.
    link_claim_relations: bool = False
    link_candidates_k: int = 5  # candidates per anchor, after filtering
    link_min_sim: float = 0.70  # raw cosine; below the spike's lowest real contradiction
    link_overfetch: int = 10  # vector hits fetched per kept candidate (superseded, same paper)
    link_min_sim_step: float = 0.02  # lever L2 step
    link_min_sim_ceiling: float = 0.783  # lever L2 never goes above: spike's lowest real pair
    link_frac_floor: float = 0.8  # pessimistic floor on anchors-with-candidates
    link_max_projected_days: float = 3.0  # D4: levers fire above this
    link_quota_utilisation: float = 0.8  # D4: share of each daily bucket linking may use
    link_l1_candidates_k: int = 3  # lever L1
    link_l3_corpus: int = 60  # lever L3
    link_max_failure_rate: float = 0.05  # failed pairs / attempted pairs; above it, abort
    link_failure_check_after: int = 20  # calls before the running failure rate is enforced
    link_fallback_warn_share: float = 0.10  # report flags verdicts served by the fallback model
    link_call_max_input_tokens: int = 12_000  # per anchor call, repairs and fallback included
    link_call_max_output_tokens: int = 8_000
    link_call_max_llm_calls: int = 4
    link_call_max_cost_usd: float = 0.10  # list-price equivalent; real spend is $0
    corpus_target_papers: int = 100  # v0.5 corpus (CLAUDE.md: start with 100)
    link_sample_size: int = 20  # live adjudications that measure tokens per call
    link_sample_seed: int = 0
    # Lever L1 re-projection: in+out tokens per anchor at k=3 over k=5, measured in the P1
    # audit (656 / 880, docs/costs.md). Only used to project L1, never to link.
    link_l1_token_ratio: float = 0.745
    # D8 blind relabel (docs/labelling-guide.md), set by the owner before any pair was labelled.
    relabel_pairs: int = 12
    relabel_min_agreement: int = 10  # three-class agreement, owner vs the adjudicator
    relabel_seen_overlap: float = 0.6  # word containment that marks a pair as already seen
    # scripts/concepts_check.py, pre-registered in docs/costs.md before it ran: concepts
    # suppress claims if mean claims/paper with them < this ratio x without them.
    concepts_check_papers: int = 5
    concepts_check_min_ratio: float = 0.85

    # --- Retrieval ---
    # Each leg (vector, fulltext) fetches leg_k hits; RRF fuses them and keeps direct_max
    # (ADR-0020). Before v05.1 both were one setting, retrieval_k = 8.
    retrieval_leg_k: int = 8
    retrieval_direct_max: int = 8
    # ADR-0021: one REWRITE call (MODEL_SMALL, no fallback) restates the question in paper
    # vocabulary. off = v0.5; replace = search with the rewrite; add = fuse both.
    # "add" selected by the pre-registered dev rule (make dev-retrieval REWRITE=1, ADR-0021).
    retrieval_rewrite: Literal["off", "replace", "add"] = "add"
    rewrite_max_chars: int = 300  # the rewrite is a search string, not prose
    # One rewrite call plus its repair.
    rewrite_max_input_tokens: int = 4_000
    rewrite_max_output_tokens: int = 6_000
    rewrite_max_llm_calls: int = 2
    rewrite_max_cost_usd: float = 0.01
    retrieval_overfetch: int = 4
    rrf_k: int = 60
    expand_enabled: bool = True
    expand_max_hops: int = 1
    expand_min_score: float = 0.60
    gate_min_relevant: int = 2
    prefilter_min_score: float = 0.50
    # P4 expansion (ADR-0018): no claim-relation edges in v0.5, so expansion is by shared
    # concept (other papers) and by opposite paper stance on the same contested topic.
    retrieval_concept_max: int = 3  # concept-expanded claims added per query
    retrieval_stance_max: int = 3  # opposite-stance claims added per query (pinned)
    retrieval_max_docs: int = 12  # documents returned; stance claims are never cut

    # --- Agent bounds ---
    # The longest legal path is 10 nodes (tests/unit/agent/test_rules.py walks them all).
    max_steps: int = Field(default=10, ge=1)
    max_revisions: int = Field(default=1, ge=0)
    max_expansions: int = Field(default=1, ge=0)
    agent_gate: bool = True  # off: every retrieved card counts as relevant (an ablation row)
    # grade-v1 returns the relevant cards; grade-v2 scores each card 0-3 and keeps those at or
    # above gate_min_score. Changing either is a new eval row (ADR-0007).
    gate_prompt: Literal["grade-v1", "grade-v2"] = "grade-v1"
    gate_min_score: int = Field(default=2, ge=1, le=3)
    # agent-synth-v2 answers from one claim, or the part the claims cover. A new eval row.
    agent_writer_prompt: Literal["agent-synth-v1", "agent-synth-v2"] = "agent-synth-v1"
    # revise-v2 may only remove or soften what the critique rejected. A new eval row.
    agent_revise_prompt: Literal["revise-v1", "revise-v2"] = "revise-v1"
    agent_critique: bool = True  # off: the first draft is the answer (an ablation row)
    agent_expand_max: int = 6  # concept neighbours added by the one expansion
    agent_degraded_cards: int = 3  # claim cards shown verbatim by a degraded answer
    agent_history_turns: int = 4  # earlier turns of the session the rewrite may read
    agent_history_answer_chars: int = 400  # each earlier answer is cut to this
    # ADR-0023: agent-v1 runs the critic on MODEL_SMALL, so it is not the model that wrote the
    # draft and it spends no MODEL_LARGE requests. Changing it is a new eval row.
    critique_model_role: Literal["small", "large"] = "small"

    # --- Agent budget envelope, per question (derivation: docs/costs.md, "Agent envelope") ---
    budget_max_input_tokens: int = 16_000
    budget_max_output_tokens: int = 10_000
    budget_max_llm_calls: int = 10
    budget_max_cost_usd: float = 0.02  # list-price equivalent; real spend is $0
    budget_deadline_s: float = 30.0  # serving: wall clock per question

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
    # Groq console, Settings -> Limits, read 2026-12-23; identical for all three
    # routed models (docs/costs.md). Response headers override these at runtime.
    ratelimit_rpm: int = 10
    ratelimit_rpd: int = 100
    ratelimit_tpm: int = 8_000
    ratelimit_tpd: int = 200_000
    # A 429 whose retry-after is at most this is waited out inline; anything
    # longer raises QuotaExhaustedError without spending a retry.
    ratelimit_max_inline_wait_s: float = 90.0
    ratelimit_store_path: Path = Path("var/ratelimit.sqlite")

    # --- Observability — optional, never load-bearing ---
    langfuse_public_key: str | None = None
    langfuse_secret_key: str | None = None
    langfuse_host: str | None = None  # None: Langfuse Cloud, EU region
    # false: traces carry names, models, tokens, timings and cost. true: also the question and the
    # final answer. Prompts and claim text are never sent (ADR-0025).
    langfuse_capture_text: bool = False
    # One export, retries included. Exports run in the background; only shutdown can wait for one.
    langfuse_timeout_s: int = Field(default=3, ge=1)
    langfuse_shutdown_wait_s: float = Field(default=5.0, ge=0)  # then unsent traces are dropped

    # --- Eval ---
    eval_smoke_size: int = 10
    # Eval runs queue on the free tier's TPM limit for up to a minute per call. The serving
    # deadline would turn that queueing into degraded answers, so eval has its own (ADR-0022).
    eval_agent_deadline_s: float = 600.0
    eval_dataset_path: Path = Path("evals/dataset.jsonl")
    eval_results_dir: Path = Path("evals/results")  # committed: every reported number's source
    eval_progress_dir: Path = Path("var/evals")  # finished items of an interrupted full run
    # One judge call per item, plus its repair; list-price equivalent, real spend is $0.
    eval_judge_max_input_tokens: int = 6_000
    eval_judge_max_output_tokens: int = 6_000
    eval_judge_max_llm_calls: int = 2
    eval_judge_max_cost_usd: float = 0.05
    # Gold drafts (correction #10: the LLM drafts direct and multi_hop only). Drafted 1.5x the
    # dataset counts (12 direct, 8 multi_hop) so the owner can reject a third and still fill
    # the slices: per topic, 6 direct and 4 multi_hop seeds.
    gold_draft_direct_per_topic: int = 6
    gold_draft_multi_hop_per_topic: int = 4
    gold_draft_seed: int = 1
    # multi_hop pairs must share a concept used by at most this many papers: a concept every
    # paper mentions ("large language models") links claims that have nothing to combine.
    gold_draft_max_concept_papers: int = 5
    # One draft call plus its repair.
    gold_draft_max_input_tokens: int = 6_000
    gold_draft_max_output_tokens: int = 6_000
    gold_draft_max_llm_calls: int = 2
    gold_draft_max_cost_usd: float = 0.05
    # Dev paraphrase drafts (tuning-only set, never gold; same call budget as gold drafts).
    # 5 per topic = 15 seeds, so the owner can reject a third and keep about 10.
    dev_draft_per_topic: int = 5
    dev_draft_seed: int = 2
    # Dev gate drafts (tuning-only): 6 direct and 12 multi_hop, so the owner can reject about
    # half and keep 4 and 6.
    dev_gate_direct_per_topic: int = 2
    dev_gate_multi_hop_per_topic: int = 4
    dev_gate_seed: int = 3
    dev_gate_path: Path = Path("evals/dev_gate.jsonl")
    # The owner labels this many questions blind; Claude Code labels all of them. Claude's labels
    # are used only if both bars hold on the sample. Set before the owner labelled anything.
    dev_gate_owner_sample: int = 12
    dev_gate_min_kappa: float = 0.6  # per card: relevant or not
    dev_gate_min_same_answer: int = 10  # questions: "no" against "yes" or "partly"
    # Adopt a tuned setting only if it saves this many dev false refusals (dev-gate-tuning.md).
    dev_gate_min_gain: int = 2
    # make dev-retrieval (ADR-0020): the sweep grid, the tuning-only dev set and the conflict
    # guard questions (the 3 non-gold topic questions of the 20b live smoke).
    dev_paraphrase_path: Path = Path("evals/dev_paraphrase.jsonl")
    dev_guard_path: Path = Path("evals/dev_conflict_guard.jsonl")
    dev_sweep_leg_k: list[int] = Field(default_factory=lambda: [8, 12, 16])
    dev_sweep_direct_max: list[int] = Field(default_factory=lambda: [8, 10, 12, 14])
    dev_sweep_max_docs: list[int] = Field(default_factory=lambda: [12, 14, 16, 18])
    # ADR-0021 adopt bar, pre-registered: rewriting must get gold into context for this many dev
    # items (today 1/11), with the conflict guard and the wiring fixture intact.
    dev_rewrite_min_found: int = 3

    # --- Answerers (P6) ---
    baseline_k: int = 8  # naive RAG: vector top-k, nothing else
    # Envelope for one synthesis call plus its repair and one reasoning escalation. Measured
    # 2026-12-13 (docs/costs.md): p95 1,166 in / 292 out per call, so this is headroom.
    answer_max_input_tokens: int = 12_000
    answer_max_output_tokens: int = 12_000
    answer_max_llm_calls: int = 3
    answer_max_cost_usd: float = 0.05

    # --- Demo API (ADR-0024) ---
    # fake serves hand-written fixtures for UI development and tests only: never screenshot it.
    demo_answerer: Literal["fake", "v05", "agent"] = "v05"  # the default engine (ADR-0024)
    demo_fake_fixture: Path = Path("tests/fixtures/demo_answers.json")
    demo_fake_stage_s: float = 0.6  # how long each pretend stage lasts, so the UI can be seen
    api_max_question_chars: int = 500
    api_cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])
    api_ask_rate_limit: str = "10/minute"  # slowapi syntax, per client address
    # An idle stream sends a keep-alive and checks that the client is still there this often, so
    # an abandoned question stops spending quota at most this long after the client leaves.
    api_stream_tick_s: float = Field(default=2.0, gt=0)

    # --- MCP server (ADR-0025): caps on what one tool call may ask for and return ---
    mcp_max_query_chars: int = Field(default=500, ge=1)
    mcp_paper_max_claims: int = Field(default=40, ge=1)  # the longest paper today has 32
    mcp_position_max_papers: int = Field(default=20, ge=1)  # per side
    mcp_position_claims: int = Field(default=5, ge=1)  # per side, closest to the topic's question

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

    @model_validator(mode="after")
    def _retrieval_cut_fits_the_legs(self) -> Settings:
        legs = (self.retrieval_leg_k, self.retrieval_direct_max, self.retrieval_max_docs)
        if min(legs) <= 0:
            raise ValueError("retrieval leg_k, direct_max and max_docs must be > 0")
        if self.retrieval_direct_max > 2 * self.retrieval_leg_k:
            raise ValueError(
                "retrieval_direct_max cannot exceed 2 x retrieval_leg_k (two legs to fuse)"
            )
        return self


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide cached Settings instance.

    Required fields are populated from the environment / ``.env``, not from
    this call site; the pydantic mypy plugin (see pyproject.toml) teaches
    mypy that ``Settings()`` is valid despite the fields having no
    constructor defaults.
    """
    return Settings()
