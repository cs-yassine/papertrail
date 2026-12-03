---
description: Run the smoke eval and report the delta from the real output only
argument-hint: "[--label <name>]"
---

Run the smoke eval and report what it printed. CLAUDE.md rule 1 applies in full:
**a number that did not come from this run's output is never written anywhere.**

1. Run `make eval-smoke $ARGUMENTS` and wait for it to finish. Do not run `make eval-full`
   unless the user asked for it — it spends free-tier quota for a day.
2. If the command fails (including "not yet implemented"), say so, paste the last lines of the
   output, and stop. Do not substitute an estimate, an earlier run, or a "should be about" figure.
3. If it succeeds, report:
   - the exact command you ran;
   - the table it printed, pasted verbatim (not retyped);
   - the delta against the committed baseline (`evals/results/baseline.json`) per metric and per
     slice, computed only from those two files;
   - any items the run **excluded** (judge failures, generator = judge, fallback fired mid-eval),
     with their count. Excluded items are never scored as 0 and never silently dropped.
4. Call out regressions first. A null or negative result is reported as plainly as a win.
5. Remember the free-tier rule: never run a live eval right before a demo.
