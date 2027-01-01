# PaperTrail — Phase 0 scaffold.
#
# Explicit SHELL: GNU Make on Windows sometimes defaults to cmd.exe, which
# breaks the POSIX recipe syntax below. Forcing bash makes recipes behave
# identically under Git Bash (Windows) and CI (ubuntu-latest).
SHELL := bash
.SHELLFLAGS := -eu -o pipefail -c

NEO4J_TEST_USER := neo4j
NEO4J_TEST_PASSWORD := localtestpass123
NEO4J_TEST_URI := bolt://localhost:7687

.PHONY: dev check test test-int \
        ingest eval-smoke eval-full run-api run-ui demo audit-budgets snapshot-graph \
        link project-linking apply-stances search eval-report workbench draft-gold draft-dev-paraphrase dev-retrieval \
        audit-synthesis audit-agent ui-check draft-dev-gate dev-gate dev-gate-agreement tune-thresholds

## --- Implemented (Phase 0) ---

dev:
	uv sync --all-groups
	uv run pre-commit install

check:
	uv run ruff check src tests scripts
	uv run ruff format --check src tests scripts
	uv run mypy

test:
	uv run pytest tests/unit -q

test-int:
	docker compose up -d neo4j
	@echo "Waiting for Neo4j to become healthy..."
	@i=0; \
	cid="$$(docker compose ps -q neo4j)"; \
	until [ "$$(docker inspect -f '{{.State.Health.Status}}' "$$cid" 2>/dev/null)" = "healthy" ]; do \
		i=$$((i + 1)); \
		if [ "$$i" -ge 60 ]; then \
			echo "Neo4j did not become healthy in time" >&2; \
			exit 1; \
		fi; \
		sleep 2; \
	done
	NEO4J_URI=$(NEO4J_TEST_URI) NEO4J_USER=$(NEO4J_TEST_USER) NEO4J_PASSWORD=$(NEO4J_TEST_PASSWORD) \
		uv run pytest tests/integration -q

## --- Implemented (Phase 1) ---

# Live Groq calls (free tier, cached: a re-run spends nothing). Output goes to docs/costs.md.
audit-budgets:
	uv run python scripts/audit_token_budgets.py

## --- Implemented (Phase 2) ---

# Ingest the first N manifest papers into local Neo4j. Live Groq calls (free tier), all cached:
# a re-run makes no LLM call and no HTTP request. Stops cleanly on quota; re-run to resume.
N ?= 30
ingest:
	docker compose up -d neo4j
	uv run python scripts/ingest.py --limit $(N)

## --- Implemented (Phase 3) ---

# Concepts + SUPPORTS/CONTRADICTS. Live Groq calls (free tier), cached; every run recomputes
# candidates for all claims and the ledger skips finished pairs, so re-running resumes.
LIMIT ?=
# Debug view of hybrid retrieval (no LLM): make search Q="does RAG still help?"
search:
	uv run python scripts/search.py "$(Q)"

link:
	docker compose up -d neo4j
	uv run python -m scripts.link $(if $(LIMIT),--limit $(LIMIT),)

# The linking-cost checkpoint. SAMPLE=1 runs the live token sample (LINK_SAMPLE_SIZE calls);
# otherwise pass TPC=<tokens per call> from an earlier sample. Writes nothing to config.
project-linking:
	uv run python -m scripts.project_linking $(if $(SAMPLE),--sample,--tokens-per-call $(TPC))

# Set owner-labelled stances from the manifest on ingested papers (no LLM; ADR-0017).
apply-stances:
	uv run python -m scripts.apply_stances

# Local review workbench (dev only; read-only graph, writes docs/reviews/*.csv).
workbench:
	uv run streamlit run scripts/workbench.py

# Live SYNTHESIZE token audit on both answerers (non-gold questions; cached).
audit-synthesis:
	uv run python -m scripts.audit_synthesis

# Live token audit of every agent prompt; prints the budget envelope (non-gold questions; cached).
audit-agent:
	uv run python -m scripts.audit_agent

# Draft direct/multi_hop gold items on MODEL_SMALL for owner review (live, cached).
draft-gold:
	uv run python -m scripts.draft_gold $(if $(LIMIT),--limit $(LIMIT),)

# Dev paraphrase drafts (tuning-only set, never gold): 20b, cached. DRY=1 prints seeds only.
draft-dev-paraphrase:
	uv run python -m scripts.draft_dev_paraphrase $(if $(DRY),--dry-run,)

# Direct and multi_hop drafts for the gate's dev set (never gold): 20b, cached. DRY=1 as above.
draft-dev-gate:
	uv run python -m scripts.draft_dev_gate $(if $(DRY),--dry-run,)

# Assemble evals/dev_gate.jsonl from the review sheets. CARDS=1 also fetches the cards to label.
dev-gate:
	uv run python -m scripts.dev_gate $(if $(CARDS),--cards,)

# The owner's blind sample against Claude Code's labels, with the bars set in config. No LLM.
dev-gate-agreement:
	uv run python -m scripts.dev_gate_agreement

# Sweep the gate on evals/dev_gate.jsonl, writer on MODEL_SMALL. Dev only, cached, resumable.
tune-thresholds:
	uv run python -m scripts.tune_thresholds $(if $(CRITIQUE),--critique,)

# Retrieval sweep on the dev paraphrase set (ADR-0020). 0 LLM calls; needs the local graph.
dev-retrieval:
	uv run python -m scripts.dev_retrieval $(if $(REWRITE),--rewrite,)

# Export the local graph to var/snapshots/ (gitignored). Aura push is Phase 11.
snapshot-graph:
	uv run python -m scripts.snapshot_graph

## --- Not yet implemented (fail loudly, don't pretend to succeed) ---


# Eval runs (docs/evaluation.md). eval-smoke runs the gold set's smoke slice and writes to
# var/evals/ (not reported); eval-full writes evals/results/<LABEL>.json (committed).
SYSTEM ?= stub
eval-smoke:
	uv run python -m papertrail.evals.run --system $(SYSTEM) --label smoke-$(SYSTEM) \
		--slice smoke --out var/evals/smoke-$(SYSTEM).json
	uv run python -m papertrail.evals.report var/evals/smoke-$(SYSTEM).json

eval-full:
	uv run python -m papertrail.evals.run --system $(SYSTEM) --label $(LABEL) --slice full

eval-report:
	uv run python -m papertrail.evals.report $(LABELS)

# Demo (ADR-0024): both engines, v0.5.1 by default. DEMO_ANSWERER=fake serves dev fixtures: never screenshot it.
run-api:
	uv run uvicorn --factory papertrail.api.app:app_from_settings --port 8000

run-ui:
	cd ui && (test -d node_modules || npm ci) && npm run dev

demo:
	"$(MAKE)" -j2 run-api run-ui

ui-check:
	cd ui && (test -d node_modules || npm ci) && npm run lint && npm test && npm run build

