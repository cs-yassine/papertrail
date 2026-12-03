---
description: Write the next ADR in docs/adr/ from the template
argument-hint: "<short decision title>"
---

Write an Architecture Decision Record for: **$ARGUMENTS**

1. Read `docs/adr/template.md` and list `docs/adr/`. The new number is the highest existing
   `NNNN` + 1, zero-padded to 4 digits. If the plan (`docs/plan-p0-p3.md`) already reserves a
   number for this decision, use that number instead and say so.
2. Create `docs/adr/NNNN-<kebab-case-title>.md` following the template exactly:
   Status (`proposed` unless the user has already approved the decision), today's date, the
   current phase, then Context, Decision, Consequences.
3. Keep it to about 10 lines of body. Context says what forced the decision; Decision says what we
   do; Consequences gives the honest cost and what it rules out, not only the benefit.
4. Any number in it (token counts, latencies, limits, scores) must come from a run, a console
   reading or a file you can point at, and the ADR names that source. Otherwise leave the number
   out and say it is unmeasured.
5. If this decision supersedes an earlier ADR, set that ADR's Status to
   `superseded by ADR-NNNN` in the same change.
6. Architectural decisions need the user's approval before they are implemented (CLAUDE.md
   rule 10): if it has not been given, end by asking for it.
