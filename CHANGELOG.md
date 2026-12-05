# Changelog

All notable changes to `agent-hygiene` are documented here.

## [0.1.0] - 2026-12-05

### Added
- On-demand `agent-hygiene` skill (`skills/agent-hygiene/SKILL.md`) compatible
  with `npx skills add` and Claude Code, Codex, Cursor, and Gemini / Antigravity.
- Zero-dependency read-only audit CLI (`scripts/audit.py`) checking:
  - Instruction token footprint, managed-block SHA drift, cross-harness parity,
    and duplicate global paragraphs.
  - Dead hook targets, broken symlinks, non-executable hook scripts, and invalid JSON.
  - Global MCP count, overlapping categories (`browser/gui`, `search`), and
    Python 3.10 TOML fallback parsing (ignoring nested subtables).
  - Broken skill symlinks, missing/oversized `SKILL.md`, divergent duplicate
    skills across harnesses, and hub + sub-skill double mounts.
  - Oversized memory stores with automatic `$HOME` and Claude project-slug redaction.
- `0700`/`0600` SHA256-verified backup and one-command restore helper (`scripts/backup.py`).
- Reference guides: `drift-taxonomy.md` (8 drift classes) and
  `benchmark-protocol.md` (isolated 3-way A/B benchmark).
- Stdlib `unittest` suite with GitHub Actions matrix (Python 3.10, 3.12, 3.13).
