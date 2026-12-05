# Drift Taxonomy

Eight drift classes that recur in multi-harness coding-agent setups, how they
show up, and what to do about each.

## 1. Dead or noisy hooks

- **Symptoms:** `PreToolUse`, `PostToolUse`, `SessionStart`, or `Stop` entries
  pointing at deleted scripts, broken symlinks, or moved binaries. Missing
  fallback scripts can fail closed (prompting on every tool call) or spam logs.
- **Fix:** Remove dead hook entries after checking that no active workflow
  depends on them. For active safety hooks, inspect the script contents before
  deduplicating so extra guard cases are not dropped.

## 2. Cross-harness policy drift

- **Symptoms:** `CLAUDE.md`, `AGENTS.md`, `GEMINI.md`, and `.cursor/rules/*`
  carry different versions of the same workspace or safety rules. One harness
  enforces worktree isolation or destructive-command guards while another has an
  empty or stale file.
- **Fix:** Keep one canonical policy file and sync managed blocks
  (`<!-- BLOCK_START -->` ... `<!-- BLOCK_END -->`) with a checksum or install
  script. Audit mismatched block hashes across harnesses.

## 3. Scar-tissue rules and expired clauses

- **Symptoms:** Paragraphs warning against a bug that was fixed months ago,
  expired promo/billing workarounds, or contradictory instructions stacked from
  multiple sessions.
- **Fix:** Delete rules whose underlying bug no longer exists. Keep only active
  constraints the model cannot infer from the codebase or tool schemas.

## 4. Static domain lore in global prompts

- **Symptoms:** Project-specific deployment procedures, rare admin runbooks, or
  formatting manuals pasted verbatim into global instruction files, paying token
  tax on every unrelated turn.
- **Fix:** Extract the block into a dedicated reference file or on-demand skill
  and leave a one-line pointer where needed.

## 5. Global MCP and tool-schema tax

- **Symptoms:** Ten or more MCP servers loaded globally (single-project
  databases, niche SaaS connectors, unauthenticated `needs-auth` servers, or
  multiple overlapping browser/GUI automation servers). Every connected server's
  tool schemas consume startup context on every turn.
- **Fix:** Keep only daily cross-project essentials global. Move project-scoped
  servers to repo `.mcp.json` or dedicated launcher profiles, and disable
  unauthenticated or overlapping stacks.

## 6. Skill sprawl and double mounting

- **Symptoms:** A hub skill plus all of its sub-skills mounted top-level at the
  same time, broken symlinks in `~/.claude/skills` or `~/.codex/skills`, stale
  `skills.disabled` lists, or oversized `SKILL.md` files.
- **Fix:** Mount the hub skill only and let it route to sub-skills on demand.
  Remove broken symlinks and prune unused mounts into a reversible archive
  directory rather than deleting skill sources.

## 7. Always-on workflow plugin hooks

- **Symptoms:** A plugin registers a `SessionStart` hook injecting forceful
  prompts (`<EXTREMELY_IMPORTANT>`) that push the agent to load multi-file
  playbooks on trivial edits, often forcing extra override rules in global
  instructions to restrain its autonomy.
- **Fix:** Switch the plugin to explicit on-demand invocation (slash command)
  and verify the effect with a 3-way A/B benchmark if unsure.

## 8. Memory and repo-doc bloat

- **Symptoms:** Hundreds of kilobytes in `MEMORY.md` or per-project memory
  folders referencing deleted paths, retired tools, or superseded workflows.
- **Fix:** Archive stale memory files, update pointers to living docs, and keep
  memory entries short and verifiable against the current filesystem.
