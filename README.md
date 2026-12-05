# agent-hygiene

On-demand skill and read-only CLI for auditing context bloat, cross-harness
config drift, dead hooks, duplicate skill mounts, and global MCP sprawl across
Claude Code, Codex, Cursor, and Gemini CLI / Antigravity.

Zero external dependencies (Python 3 standard library). Read-only by default.
Never installs as an always-on session hook.

## Install

### Using the Skills CLI (Claude Code, Codex, Cursor, Antigravity, OpenCode)

```sh
npx skills add vibecodooor/agent-hygiene
```

### Manual install

Clone and copy or symlink `skills/agent-hygiene` into your harness skills
folder (`~/.claude/skills/`, `~/.codex/skills/`, `~/.gemini/config/skills/`, or
`~/.agents/skills/`):

```sh
git clone https://github.com/vibecodooor/agent-hygiene.git
ln -s "$PWD/agent-hygiene/skills/agent-hygiene" ~/.agents/skills/agent-hygiene
```

Then invoke it explicitly when you want an audit (for example `/agent-hygiene`
or *"run agent-hygiene on my setup"*).

## Direct CLI usage

You can run the audit script directly without loading the skill:

```sh
# Markdown report (redacts $HOME to '~' by default)
python3 skills/agent-hygiene/scripts/audit.py --repo "$(pwd)"

# Machine-readable JSON
python3 skills/agent-hygiene/scripts/audit.py --repo "$(pwd)" --json

# Exit 1 if any error-severity defect is found (useful in CI or cron checks)
python3 skills/agent-hygiene/scripts/audit.py --repo "$(pwd)" --strict
```

Before applying edits, snapshot target files with `0700`/`0600` permissions and
SHA256 verification:

```sh
python3 skills/agent-hygiene/scripts/backup.py backup \
  --dest ~/.local/share/agent-hygiene-backups/$(date +%Y%m%d-%H%M%S) \
  ~/.claude/CLAUDE.md ~/.codex/AGENTS.md ~/.gemini/GEMINI.md

# Roll back any time
python3 skills/agent-hygiene/scripts/backup.py restore <backup-dir>/manifest.json
```

## What it checks

| Layer | Concrete defects & drift caught |
| --- | --- |
| **Instructions** | Token/byte footprint across `CLAUDE.md`, `AGENTS.md`, `GEMINI.md`, `.cursor/rules/*`, and repo files; mismatched managed-block hashes (`<!-- BLOCK_START -->` ... `<!-- BLOCK_END -->`); missing parity across harnesses; empty global files; duplicate paragraphs. |
| **Hooks** | `PreToolUse`, `PostToolUse`, `SessionStart`, and `Stop` commands pointing at missing scripts, broken symlinks, or non-executable targets; invalid JSON. |
| **MCP servers** | Global MCP count and tool-schema tax across Claude, Codex, Cursor, and Gemini; overlapping server categories (e.g., multiple browser/GUI automation servers enabled globally). |
| **Skills** | Broken symlinks, missing `SKILL.md`, oversized `SKILL.md` files (> 16 KB), divergent copies of the same skill name across harnesses, and hub + sub-skill double mounts. |
| **Memories** | Oversized memory directories (> 200 KB or >= 40 files) prone to stale tool references. |

## Safety & privacy

- **Read-only audit:** `audit.py` never writes files and makes zero network
  calls.
- **No secret exposure:** MCP `env`, `headers`, URLs, and auth values are never
  read into the report; only server names, source paths, and enabled flags are
  recorded.
- **Path redaction:** `$HOME` is replaced with `~` in output unless
  `--full-paths` is passed.
- **No blind cuts:** The skill separates clear defects (Tier 1) and low-risk
  cuts (Tier 2) from behavioral trade-offs (Tier 3), and includes an
  [isolated 3-way A/B benchmark protocol](skills/agent-hygiene/references/benchmark-protocol.md)
  (*Current* vs. *Minimal* vs. *Optimized*) so load-bearing guardrails are
  verified before removal.

## Repository layout

```text
skills/agent-hygiene/
  SKILL.md                          # On-demand skill instructions
  scripts/
    audit.py                        # Read-only multi-harness drift & bloat audit
    backup.py                       # 0600 backup & one-command restore helper
  references/
    drift-taxonomy.md               # Eight recurring drift classes and fixes
    benchmark-protocol.md           # Isolated 3-way A/B benchmark guide
tests/
  test_agent_hygiene.py             # Stdlib unittest suite
```

## Tests

```sh
python3 -m unittest discover -s tests -v
```

## License

[MIT](LICENSE)
