<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/banner-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="assets/banner-light.svg" />
    <img alt="agent-hygiene — Audit context bloat, config drift, dead hooks and MCP sprawl across coding agents" src="assets/banner-dark.svg" width="100%" />
  </picture>

  <p>
    <a href="https://github.com/vibecodooor/agent-hygiene/actions/workflows/test.yml">
      <img alt="Tests" src="https://github.com/vibecodooor/agent-hygiene/actions/workflows/test.yml/badge.svg" />
    </a>
    <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-3776ab?logo=python&logoColor=white" />
    <img alt="Zero Dependencies" src="https://img.shields.io/badge/dependencies-zero-10b981" />
    <img alt="Agent Skills Compatible" src="https://img.shields.io/badge/agent_skills-compatible-7c3aed" />
    <a href="LICENSE">
      <img alt="MIT License" src="https://img.shields.io/badge/license-MIT-blue" />
    </a>
  </p>

  <p>
    <strong>Stop paying a hidden context tax on every coding session.</strong><br />
    On-demand skill and zero-dependency CLI to find config drift, dead hooks, duplicate skill mounts, and global MCP sprawl across Claude Code, Codex, Cursor, and Gemini CLI / Antigravity.
  </p>

  <p>
    <a href="#quick-start">Quick Start</a> ·
    <a href="#what-it-catches">What It Catches</a> ·
    <a href="#how-it-works">How It Works</a> ·
    <a href="#supported-harnesses">Supported Harnesses</a> ·
    <a href="#cli-reference">CLI Reference</a> ·
    <a href="#safety--privacy">Safety</a>
  </p>
</div>

<p align="center">
  <img alt="Sample terminal output of agent-hygiene audit.py" src="assets/sample-audit.svg" width="100%" />
</p>

---

## Why this exists

Long-running coding-agent setups accumulate scar tissue: rules written for bugs fixed months ago, single-project MCP servers left global, sub-skills mounted twice beside their parent hub, dead hook scripts firing on every tool call, and policy files that silently drift between Claude Code, Codex, Cursor, and Gemini.

Blindly deleting `CLAUDE.md` is not the answer — stripping load-bearing guardrails breaks verification discipline just as badly as bloat. **`agent-hygiene`** separates real defects from judgment calls, backs up every file with `0600` permissions before touching anything, and pairs risky cuts with an isolated 3-way A/B benchmark protocol.

| Naive cleanup | `agent-hygiene` |
| --- | --- |
| Guesses what is bloating startup context | Measures instruction bytes/tokens, hooks, MCPs, skills, and memories deterministically |
| Deletes rules blindly and breaks workflows | Splits findings into Tier 1 (defects), Tier 2 (low-risk cuts), and Tier 3 (benchmark first) |
| Drops "duplicate" safety hooks without reading them | Requires diffing both guards before removing either |
| Installs another always-on hook | Strictly on-demand — zero permanent context overhead |
| Mutates live configs without a safety net | Creates `0700`/`0600` SHA256-verified backups with one-command restore |

---

## Quick Start

### 1. Install as an Agent Skill (recommended)

Works with Claude Code, Codex, Cursor, Antigravity, and OpenCode:

```sh
npx skills add vibecodooor/agent-hygiene
```

Or install manually by symlinking `skills/agent-hygiene` into your harness skills directory (`~/.claude/skills/`, `~/.codex/skills/`, `~/.gemini/config/skills/`, or `~/.agents/skills/`):

```sh
git clone https://github.com/vibecodooor/agent-hygiene.git
ln -s "$PWD/agent-hygiene/skills/agent-hygiene" ~/.agents/skills/agent-hygiene
```

Invoke it explicitly whenever your setup starts feeling heavy or drifted:

```text
/agent-hygiene
```

### 2. Run the standalone CLI (zero installs, Python 3.10+ stdlib)

```sh
python3 skills/agent-hygiene/scripts/audit.py --repo "$(pwd)"
```

---

## How It Works

```mermaid
flowchart LR
    A["1. Read-Only Audit<br/>audit.py --repo ."] --> B["2. Tiered Triage<br/>Tier 1 Defects · Tier 2 Cuts · Tier 3 Trade-offs"]
    B --> C{"Tier 3 risky cuts?"}
    C -- Yes --> D["3a. 3-Way A/B Benchmark<br/>Current vs Minimal vs Optimized"]
    C -- No --> E["3b. Approval Gate"]
    D --> E
    E --> F["4. 0600 Backup → Apply → Re-Audit<br/>backup.py + before/after diff"]
```

1. **Deterministic read-only audit:** Collect real counts, hashes, broken targets, and token estimates across all detected harnesses.
2. **Challenge every layer:** Classify each item into **Keep** (load-bearing), **Move on-demand** (project scope or hub pointer), or **Cut** (dead/expired/contradictory).
3. **Approval & benchmark gate:** Fix clear defects (Tier 1) and low-risk bloat (Tier 2) only after explicit approval. Prove Tier 3 cuts with an isolated 3-way A/B run ([benchmark-protocol.md](skills/agent-hygiene/references/benchmark-protocol.md)).
4. **Reversible apply:** Snapshot every target file via `backup.py` (`0600`), apply surgical edits, validate JSON/TOML, re-run `audit.py`, and print the rollback command.

---

## What It Catches

| Layer | Defect / Drift Codes | Why it matters |
| --- | --- | --- |
| **Instructions** | `managed_block_drift`, `managed_block_parity`, `empty_global_instruction`, `duplicate_global_paragraph`, `broken_instruction_symlink` | Catches mismatched `<!-- BLOCK_START -->` hashes across harnesses, missing guardrails in one agent, and copy-pasted global prompt bloat. |
| **Hooks** | `dead_hook_target`, `hook_not_executable`, `invalid_json` | Finds `PreToolUse`, `PostToolUse`, `SessionStart`, and `Stop` hooks pointing at deleted scripts or broken symlinks. |
| **MCP Servers** | `high_global_mcp_count`, `overlapping_mcp_category`, `invalid_toml` | Surfaces global tool-schema tax and overlapping browser/GUI or search stacks loaded into every coding turn. |
| **Skills** | `broken_skill_symlink`, `missing_skill_md`, `oversized_skill`, `divergent_duplicate_skill`, `hub_subskill_double_mount` | Flags broken mounts, > 16 KB `SKILL.md` files, diverged copies of the same skill across harnesses, and sub-skills double-mounted beside a hub. |
| **Memories** | `memory_bloat` | Flags memory stores over 200 KB or 40 files where stale tool paths and retired workflows accumulate. |

See [drift-taxonomy.md](skills/agent-hygiene/references/drift-taxonomy.md) for the full 8-class breakdown.

---

## Supported Harnesses

| Harness | Instructions | Hooks | MCP Configs | Skills | Memories |
| --- | --- | --- | --- | --- | --- |
| **Claude Code** | `~/.claude/CLAUDE.md`, `CLAUDE.md` | `~/.claude/settings.json`, `.claude/settings*.json` | `~/.claude.json`, `~/.claude/settings.json`, `.mcp.json` | `~/.claude/skills`, `.claude/skills` | `~/.claude/projects/*/memory` |
| **Codex** | `~/.codex/AGENTS.md`, `AGENTS.md` | `~/.codex/hooks.json` | `~/.codex/config.toml` | `~/.codex/skills` | `~/.codex/memories*` |
| **Gemini / Antigravity** | `~/.gemini/GEMINI.md`, `GEMINI.md` | `~/.gemini/config/hooks.json` | `~/.gemini/config/mcp_config.json` | `~/.gemini/config/skills` | — |
| **Cursor** | `~/.cursor/rules/*`, `.cursor/rules/*` | — | `~/.cursor/mcp.json`, `.cursor/mcp.json` | `~/.cursor/skills` | — |
| **Shared / Repo** | `.agents/rules/*` | `.agents/hooks.json` | — | `~/.agents/skills`, `.agents/skills` | — |

---

## CLI Reference

### Audit (`scripts/audit.py`)

```sh
# Markdown report (default; redacts $HOME and Claude project slugs to '~')
python3 skills/agent-hygiene/scripts/audit.py --repo "$(pwd)"

# Machine-readable JSON
python3 skills/agent-hygiene/scripts/audit.py --repo "$(pwd)" --json

# Fail with exit code 1 if any error-severity defect exists
python3 skills/agent-hygiene/scripts/audit.py --repo "$(pwd)" --strict

# Keep full filesystem paths instead of redacting $HOME
python3 skills/agent-hygiene/scripts/audit.py --repo "$(pwd)" --full-paths
```

### Backup & Restore (`scripts/backup.py`)

```sh
# Snapshot files and symlinks (0700 dir, 0600 files + SHA256 manifest)
python3 skills/agent-hygiene/scripts/backup.py backup \
  --dest ~/.local/share/agent-hygiene-backups/$(date +%Y%m%d-%H%M%S) \
  ~/.claude/CLAUDE.md ~/.codex/AGENTS.md ~/.gemini/GEMINI.md

# One-command deterministic rollback
python3 skills/agent-hygiene/scripts/backup.py restore <backup-dir>/manifest.json
```

<details>
<summary><strong>CI check example (enforce zero hook/policy drift in a dotfiles or team repo)</strong></summary>

```yaml
- name: Check agent config hygiene
  run: python3 skills/agent-hygiene/scripts/audit.py --repo . --strict
```

</details>

<details>
<summary><strong>Sample JSON output structure</strong></summary>

```json
{
  "summary": {
    "errors": 2,
    "warnings": 4,
    "global_instruction_est_tokens": 9420,
    "repo_instruction_est_tokens": 410,
    "hook_entries": 3,
    "enabled_global_mcp_by_harness": {
      "claude": 9,
      "codex": 11,
      "gemini": 1
    },
    "skill_mounts": 28,
    "memory_stores": 4
  },
  "issues": [
    {
      "severity": "error",
      "kind": "dead_hook_target",
      "target": "~/.gemini/config/hooks.json (PreToolUse)",
      "detail": "Hook references missing script/binary: ~/bin/old-hook.sh"
    }
  ]
}
```

</details>

---

## Safety & Privacy

- **Strictly read-only audit:** `audit.py` makes zero filesystem writes and zero network calls.
- **Zero secret leakage:** MCP `env`, `headers`, URLs, and auth fields are never read into output; only server names, source paths, and enabled flags are reported.
- **Safe to share:** `$HOME` and Claude's `-Users-<name>-...` project slugs are automatically redacted to `~` / `-~` unless `--full-paths` is passed.
- **Reversible edits:** `backup.py` writes `0700` directories and `0600` files with SHA256 verification before restore.

See [SECURITY.md](SECURITY.md) for the full threat model.

---

## Repository Layout

```text
agent-hygiene/
├── skills/agent-hygiene/
│   ├── SKILL.md                          # On-demand skill instructions
│   ├── scripts/
│   │   ├── audit.py                      # Read-only multi-harness drift & bloat audit
│   │   └── backup.py                     # 0600 backup & one-command restore helper
│   └── references/
│       ├── drift-taxonomy.md             # Eight recurring drift classes and fixes
│       └── benchmark-protocol.md         # Isolated 3-way A/B benchmark guide
├── tests/
│   └── test_agent_hygiene.py             # Stdlib unittest suite (Python 3.10+)
├── assets/                               # Light/dark banner & terminal preview SVGs
├── CHANGELOG.md
├── CONTRIBUTING.md
├── SECURITY.md
└── LICENSE
```

## Development & Tests

```sh
python3 -m unittest discover -s tests -v
```

Contributions welcome — especially detectors for additional coding-agent harnesses. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE)
