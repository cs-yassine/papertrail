# ADR-0025: Three read-only MCP tools without a model call, and tracing that sends metadata only

**Status:** accepted (owner's decisions, 2027-01-01)
**Date:** 2027-01-01
**Phase:** P10

## Context
The spec asks for an MCP server with `search_claims`, `get_paper` and `find_contradictions`, and for
Langfuse spans everywhere. ADR-0017 removed the contradictions. The model quota is 100 requests a day per
model, shared with the evals. Langfuse is an outside service, so a trace leaves the machine.

## Decision
**MCP server** (`python -m papertrail.mcp_server`, stdio, on the official `mcp` SDK):
- `find_positions(topic)` replaces `find_contradictions`. It returns the two sides the author curated, and
  says so. Its "top claims" are the ones closest to the topic's question, not the strongest.
- `search_claims` searches the words it is given. Query rewriting (ADR-0021) is off here: it would spend
  one request per search, and the calling model can phrase a technical query itself.
- No tool calls a language model or writes to the graph. Inputs and outputs are capped in `config.py`.
- Every failure is `{"error": {"kind", "message"}}`. The cause is logged to stderr, never sent.

**Tracing** (`observability/`, Langfuse Cloud's free plan, which asks for no card):
- Off unless both keys are set, and then Langfuse is not even imported.
- A trace is question → stages → model calls, for the demo and for eval questions. It is built from the
  stage events and `CallRecord`s that already existed.
- It carries names, models, tokens, timings, list-price-equivalent cost, prompt versions and the request
  ID. `LANGFUSE_CAPTURE_TEXT=true` adds the question and the final answer. Prompts, claim text and error
  messages are never sent.
- Spans are exported by a background thread. Errors are logged and ignored. Shutdown waits at most
  `LANGFUSE_SHUTDOWN_WAIT_S`, then drops what is left.

## Consequences
- MCP search is v0.5's retrieval, not v0.5.1's, so it can miss what the demo finds for a question in
  everyday words. No eval row covers it. Nothing judges relevance either: that is left to the caller.
- The MCP server still needs a complete `.env`, because the settings require a Groq key it never uses.
- The first search is slow, because it loads the embedding model. Each new query leaves one file in the
  local embedding cache.
- With metadata only, a trace shows where time and tokens went but not what was asked. The request ID finds
  the question in the local `query_log`; for an eval it is the gold item's ID.
- Ingestion and the eval judge are not traced.
- An outage loses traces. They are for debugging, and no reported number comes from them.
- Two new dependencies, `mcp` and `langfuse`, lock 18 packages. `opentelemetry-sdk` is one of these, and is
  listed on its own because our code imports it.
