# ADR-0024: The live app runs locally, its log stays in SQLite, and `/ask` streams

**Status:** accepted (owner's decisions, 2027-01-01)
**Date:** 2027-01-01
**Phase:** P9

## Context
`query_log` is a SQLite file, which a scale-to-zero host loses, so where it lives depends on where the
app runs. The spec assumed Cloud Run, but that needs a billing account, and this project stays on free
tiers for good. The free model quota is 100 requests a day per model, shared with the evals. A v0.5.1
question takes 1 request on each of two models and an agent question about 3 on the small one, so a
public demo would stop after at most 100 questions a day. `/ask` also said nothing until the answer was
ready.

## Decision
- **No hosted live app.** It runs from a clone, as in the quickstart. Phase 11 may add a static page that
  replays recorded real answers, labelled as recorded. It would need no server and no log.
- **`query_log` stays in SQLite**, on a disk that persists. The `QueryRepo` protocol stays, so another
  store is one class if this changes.
- **v0.5.1 questions are logged too**, under the rules of ADR-0022. Eval runs of it are not.
- **Both engines are served; v0.5.1 is the default.** The agent missed its bar (ADR-0023), so it answers
  only when a question asks for it, and the UI says it scored lower. `DEMO_ANSWERER` sets the default.
- **`POST /ask` streams when the client accepts `text/event-stream`**, and returns JSON otherwise:
  `status` events, then exactly one `answer` or `error`, last. Bad requests are refused before a stream
  opens.
- **The answer is sent whole, after the critique has passed.** A status carries a stage name and nothing
  else. The spec's `token` events are left out: the text is finished by then, so typing it out would
  only look like work.

## Consequences
- Nobody can try the live system without cloning it. That is the cost of zero cost.
- No request can show a draft the critique rejected. The UI does show that a draft was rewritten.
- A reader who leaves cancels the question within `API_STREAM_TICK_S`, so it stops spending quota. Its
  log row stays at `started`: such a row means abandoned or crashed, not failed.
- Questions run one at a time across both engines, because they share one call recorder. A waiting
  question shows as queued.
- v0.5.1 has no deadline of its own. It can still wait for the rate limiter, and the UI shows the seconds.
- Correction #13 and the deployment section of `CLAUDE.md` are updated to match.
