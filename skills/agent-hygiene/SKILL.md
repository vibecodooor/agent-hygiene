---
name: agent-hygiene
description: >-
  Audit and clean up context bloat, config drift, dead hooks, duplicate skills,
  and global MCP sprawl across coding-agent harnesses (Claude Code, Codex,
  Cursor, Gemini CLI / Antigravity, and project instruction files). Use only
  when explicitly asked to audit, declutter, sync, or benchmark an agent setup.
  Never install as an always-on session hook.
---

# Agent Hygiene

Long-running coding-agent setups accumulate defensive rules, skills, memories,
hooks, and MCP servers until they slow sessions down, contradict each other, or
drift apart across harnesses.

This skill runs a deterministic, read-only audit first, separates real defects
from judgment trade-offs, backs up every file before edits (`0600`), and uses
isolated 3-way benchmarking before risky cuts.

## Hard rules

1. **On-demand only.** Never wire this skill into a `SessionStart` or
   always-on hook. An anti-bloat tool must not add permanent context tax.
2. **Measure before editing.** Run `scripts/audit.py` first. Do not guess token
   counts, hook health, or duplicate mounts.
3. **Never touch secrets.** Do not print, copy, or summarize values from `env`,
   `headers`, API keys, tokens, or auth files.
4. **Diff before deleting guards.** Before removing a seemingly duplicate hook
   or permission rule, read both implementations side by side and verify every
   edge case is covered.
5. **Reversible edits only.** Back up every target file with `scripts/backup.py`
   before modifying anything, and print the exact rollback command afterward.
6. **Get approval before applying.** Present findings in tiers and wait for user
   confirmation before changing live harness configs.

## Workflow

### Phase 1: Deterministic read-only audit

Run the bundled audit script (Python 3 standard library, zero network calls):

```sh
python3 scripts/audit.py --repo "$(pwd)" --markdown
```

Add `--json` when you want structured output for follow-up comparison. By
default, the script redacts `$HOME` to `~` and never outputs secret values.

Inspect every section of the report:

- **Instruction footprint & parity:** sizes and estimated tokens across
  `CLAUDE.md`, `AGENTS.md`, `GEMINI.md`, `.cursor/rules/*`, and repo files;
  managed-block checksum mismatches (`<!-- NAME_START -->` ... `<!-- NAME_END -->`);
  duplicate blocks across layers.
- **Hooks:** lifecycle hooks whose target script or binary is missing, non-executable,
  or broken, plus hooks firing on every tool call or session start.
- **MCP servers:** globally enabled servers, unauthenticated/pending connectors,
  single-project servers mounted globally, and overlapping tool categories (for
  example, multiple browser or GUI automation stacks loaded at once).
- **Skills & plugins:** broken symlinks, duplicate mounts (sub-skills mounted
  alongside their parent hub), oversized `SKILL.md` files, and always-on plugin
  hooks that inject large playbooks into trivial sessions.
- **Memories:** oversized memory files or directories holding stale tool paths
  and retired workflows.

For details on each failure mode, read [drift-taxonomy.md](references/drift-taxonomy.md).

### Phase 2: Challenge every layer

Classify each finding into **Keep**, **Move on-demand**, or **Cut**:

- **Keep (load-bearing):** deterministic OS/harness deny rules, workspace
  isolation contracts, real safety boundaries, short pointer lines to canonical
  docs.
- **Move on-demand:** niche domain runbooks copied into global instructions,
  single-project MCP servers (move to project `.mcp.json` or launcher profiles),
  sub-skills already routed by a hub skill, always-on workflow plugins that work
  better as explicit slash commands.
- **Cut:** dead hooks pointing at deleted scripts, broken symlinks, rules
  written for bugs that have already been fixed ("the fix for a fixed bug is the
  fix, not a rule about the fix"), expired migration/promo notes, and direct
  contradictions.

### Phase 3: Present tiered cleanup plan

Group recommendations into three clear tiers before changing any file:

1. **Tier 1 — Clear defects (no benchmark needed):** dead hooks, broken
   symlinks, syntax errors, expired clauses, missing safety parity across
   harnesses.
2. **Tier 2 — Low-risk context cuts:** collapsing duplicate sub-skill mounts
   behind their hub, scoping niche global MCPs to projects/profiles, extracting
   large static blocks into pointer-linked reference files.
3. **Tier 3 — Judgment trade-offs (benchmark first):** removing always-on
   workflow hooks, aggressively pruning behavioral rules, or stripping project
   guidance.

Wait for the user to approve which tiers (or individual items) to apply.

If Tier 3 changes are in scope, follow
[benchmark-protocol.md](references/benchmark-protocol.md) to run an isolated
3-way A/B check (*Current* vs. *Minimal* vs. *Optimized*) before touching the
live setup. *Minimal* often drops load-bearing workflow constraints; verify
task correctness alongside token reduction.

### Phase 4: Reversible apply & verify

1. **Snapshot all target files** with `0700`/`0600` permissions:

   ```sh
   python3 scripts/backup.py backup --dest /tmp/agent-hygiene-backup-$(date +%Y%m%d-%H%M%S) \
     ~/.claude/CLAUDE.md ~/.codex/AGENTS.md ~/.gemini/GEMINI.md
   ```

   (Prefer a local workspace backup directory outside `/tmp` if your machine
   keeps backups in a dedicated folder.)

2. **Apply only the approved edits.** Keep edits surgical; do not rewrite
   unrelated user sections or touch managed policy blocks outside their
   canonical source.

3. **Validate syntax and health:**
   - Parse every edited JSON and TOML config file.
   - Re-run `python3 scripts/audit.py --repo "$(pwd)" --markdown` and report
     exact before/after metrics (instruction bytes/tokens, active hooks, global
     MCP count, skill count, remaining warnings).
   - Run a lightweight single-turn smoke check in each modified harness if
     available.

4. **Report rollback command:**

   ```sh
   python3 scripts/backup.py restore <backup-dir>/manifest.json
   ```
