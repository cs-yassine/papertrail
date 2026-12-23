# Incidents and known traps

> One entry per lesson learned in production, per CLAUDE.md's "Known traps" list.
> Newest first. Each entry: what happened, why, what changed as a result.

## 2026-12-23: the locked checkpointer had never worked, and its test was green

**What happened.** The first real write through `AsyncSqliteSaver` crashed: the locked
`langgraph-checkpoint-sqlite` 2.0.10 calls `is_alive()` on a connection object from which the
locked `aiosqlite` 0.22.1 had removed it. With a shim it ran, but the state it read back was
incomplete.

**Why it was missed.** The Phase 0 smoke test checked that the saver's methods existed. It never
opened a file, so it stayed green for the whole time the pair was broken.

**What changed.** The package moved to `>=3.1,<3.2` (ADR-0006), and the test now writes a
checkpoint, closes the file, reopens it and compares the state. Same lesson as "a 200 does not
prove a database write": check the persisted state, not that the call exists.
