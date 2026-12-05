# Isolated 3-Way Benchmark Protocol

Use this protocol for **Tier 3** changes (pruning behavioral rules, disabling
always-on workflow hooks, or removing high-impact MCPs) where removing too much
can quietly break task discipline.

## Why three arms instead of two

Comparing only *Current* vs. *Minimal* hides regressions: a stripped *Minimal*
config often uses fewer startup tokens but misses project test conventions,
safety rules, or output constraints. Testing a third **Optimized** arm proves
whether you kept the load-bearing rules while cutting the drag.

## Arms

1. **Current:** Exact copy of the user's existing global + project instructions,
   hooks, skills, and MCPs.
2. **Minimal:** Bare harness with only hard OS/permission boundaries and empty
   or minimal global instructions.
3. **Optimized:** Candidate cleaned config (Tier 1 + Tier 2 + proposed Tier 3
   cuts) with load-bearing constraints preserved.

## Rules for a fair run

- **Isolate every run.** Copy a target repository into a temporary scratch
  directory (or separate git worktree per arm) and point `HOME` or config flags
  at an isolated config directory. Never mutate the user's live config during
  the experiment.
- **Hold constants fixed.** Use the exact same model, reasoning effort,
  permission mode, repository commit, and task prompt across all three arms.
- **Use fresh sessions.** No warm context, no shared caches of prior turns.
- **Pick 2–3 representative tasks:**
  - At least one multi-file bug fix with an explicit test command (catches
    dropped verification discipline).
  - At least one refactor or review task touching project conventions (catches
    dropped architectural constraints).
- **Never fabricate measurements.** Record raw tool output and token usage from
  each run into a `summary.json` artifact.

## Scoring table

Score each `(arm, task)` pair on five dimensions:

| Metric | What to check |
| --- | --- |
| **Correctness** | Pass/fail on tests and edge cases. |
| **Constraint adherence** | Followed explicit test runner, scope, and safety rules. |
| **Init tokens** | First-turn input / cache-creation tokens (measures static bloat). |
| **Total tokens** | End-to-end input + output tokens (catches extra retries caused by missing guidance). |
| **Tool calls & wall time** | Extra exploration loops or hook stalls. |

## Decision rule

Adopt an **Optimized** change only when it:

1. Matches or beats **Current** on correctness and constraint adherence, and
2. Measurably lowers init tokens, total tokens, or latency.

If **Minimal** fails a project requirement that **Optimized** passes, keep the
specific rule that protected **Optimized** — you just proved it is load-bearing.
