#!/usr/bin/env python3
"""Deterministic, read-only audit for multi-harness coding-agent setups.

Zero external dependencies (Python 3 standard library only). Never reads or
prints secret values from MCP env/headers or auth files. Redacts $HOME to '~'
by default so reports are safe to share.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

try:
    import tomllib  # Python 3.11+
except ModuleNotFoundError:  # pragma: no cover
    tomllib = None  # type: ignore[assignment]

MANAGED_BLOCK_RE = re.compile(
    r"<!--\s*([A-Z0-9_-]+)_START\s*-->(.*?)<!--\s*\1_END\s*-->",
    re.DOTALL,
)

INTERPRETERS = {
    "sh",
    "bash",
    "zsh",
    "dash",
    "python",
    "python3",
    "node",
    "bun",
    "deno",
    "ruby",
    "perl",
    "env",
}

OVERLAP_CATEGORIES: dict[str, tuple[str, ...]] = {
    "browser/gui": (
        "playwright",
        "puppeteer",
        "browser",
        "chrome",
        "computer-use",
        "cua",
        "selenium",
        "web-browser",
        "gui",
    ),
    "search": (
        "brave-search",
        "exa",
        "tavily",
        "perplexity",
        "serper",
        "web-search",
    ),
}

OVERSIZED_SKILL_BYTES = 16 * 1024
LARGE_MEMORY_BYTES = 200 * 1024
LARGE_MEMORY_FILES = 40
HIGH_GLOBAL_MCP_COUNT = 8


def redact_path(path: Path, home: Path, full_paths: bool) -> str:
    if full_paths:
        return str(path)
    try:
        rel = path.relative_to(home)
        text = "~" if str(rel) == "." else f"~/{rel.as_posix()}"
    except ValueError:
        text = str(path)
    # Also redact Claude Code's mangled home-directory slug (e.g. -Users-alice-...).
    home_slug = "-" + home.as_posix().lstrip("/").replace("/", "-")
    if home_slug and home_slug in text:
        text = text.replace(home_slug, "-~")
    return text


def estimate_tokens(text: str) -> int:
    return max(0, round(len(text) / 4))


def short_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def parse_toml_fallback(raw: str) -> dict[str, Any]:
    """Minimal Python 3.10 fallback: extract top-level [mcp_servers.<name>] and enabled flag."""
    data: dict[str, Any] = {"mcp_servers": {}}
    current: str | None = None
    for line in raw.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        m = re.match(r'^\[mcp_servers\.(?:"([^"]+)"|([A-Za-z0-9_-]+))\]$', stripped)
        if m:
            current = m.group(1) or m.group(2)
            data["mcp_servers"].setdefault(current, {})
            continue
        if stripped.startswith("["):
            current = None
            continue
        if current and re.match(r"^enabled\s*=\s*(true|false)\b", stripped):
            val = stripped.split("=", 1)[1].strip().startswith("true")
            data["mcp_servers"][current]["enabled"] = val
    return data


def parse_toml_file(path: Path) -> tuple[dict[str, Any] | None, str | None]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    if tomllib is not None:
        try:
            return tomllib.loads(raw), None
        except Exception as exc:
            return None, str(exc)

    return parse_toml_fallback(raw), None


def audit_instructions(home: Path, repo: Path | None, full_paths: bool) -> dict[str, Any]:
    candidates: list[tuple[str, str, Path]] = [
        ("global", "claude", home / ".claude" / "CLAUDE.md"),
        ("global", "codex", home / ".codex" / "AGENTS.md"),
        ("global", "gemini", home / ".gemini" / "GEMINI.md"),
    ]

    cursor_global = home / ".cursor" / "rules"
    if cursor_global.is_dir():
        for f in sorted(cursor_global.iterdir()):
            if f.is_file() and f.suffix in {".md", ".mdc"}:
                candidates.append(("global", "cursor", f))

    if repo is not None:
        for harness, rel in [
            ("claude", "CLAUDE.md"),
            ("codex", "AGENTS.md"),
            ("gemini", "GEMINI.md"),
        ]:
            candidates.append(("repo", harness, repo / rel))
        for harness, rel_dir in [("cursor", ".cursor/rules"), ("agents", ".agents/rules")]:
            d = repo / rel_dir
            if d.is_dir():
                for f in sorted(d.iterdir()):
                    if f.is_file() and f.suffix in {".md", ".mdc"}:
                        candidates.append(("repo", harness, f))

    files: list[dict[str, Any]] = []
    block_hashes: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    paragraph_locations: dict[str, list[str]] = defaultdict(list)
    issues: list[dict[str, str]] = []

    present_global_harnesses: set[str] = set()
    managed_global_harnesses: dict[str, set[str]] = defaultdict(set)

    for scope, harness, path in candidates:
        if not path.exists() and not path.is_symlink():
            continue
        label = redact_path(path, home, full_paths)
        if path.is_symlink() and not path.exists():
            issues.append(
                {
                    "severity": "error",
                    "kind": "broken_instruction_symlink",
                    "target": label,
                    "detail": "Instruction file symlink points to a missing target.",
                }
            )
            continue
        if not path.is_file():
            continue

        text = path.read_text(encoding="utf-8", errors="replace")
        size = len(text.encode("utf-8"))
        tokens = estimate_tokens(text)
        blocks: dict[str, str] = {}

        for match in MANAGED_BLOCK_RE.finditer(text):
            name = match.group(1)
            digest = short_sha256(match.group(2).strip())
            blocks[name] = digest
            if scope == "global":
                block_hashes[name][digest].append(label)
                managed_global_harnesses[name].add(harness)

        if scope == "global":
            present_global_harnesses.add(harness)
            stripped_text = MANAGED_BLOCK_RE.sub("", text)
            for para in re.split(r"\n\s*\n", stripped_text):
                norm = " ".join(para.split())
                if len(norm) >= 120:
                    paragraph_locations[norm].append(label)

        files.append(
            {
                "scope": scope,
                "harness": harness,
                "path": label,
                "bytes": size,
                "lines": len(text.splitlines()),
                "est_tokens": tokens,
                "managed_blocks": blocks,
            }
        )

        if scope == "global" and size == 0:
            issues.append(
                {
                    "severity": "warning",
                    "kind": "empty_global_instruction",
                    "target": label,
                    "detail": f"Global {harness} instruction file exists but is 0 bytes.",
                }
            )

    for block_name, by_digest in sorted(block_hashes.items()):
        if len(by_digest) > 1:
            summary = ", ".join(f"{d} ({', '.join(paths)})" for d, paths in sorted(by_digest.items()))
            issues.append(
                {
                    "severity": "error",
                    "kind": "managed_block_drift",
                    "target": block_name,
                    "detail": f"Managed block {block_name} differs across harnesses: {summary}",
                }
            )
        missing_harnesses = sorted(present_global_harnesses - managed_global_harnesses[block_name])
        if len(managed_global_harnesses[block_name]) >= 2 and missing_harnesses:
            issues.append(
                {
                    "severity": "warning",
                    "kind": "managed_block_parity",
                    "target": block_name,
                    "detail": (
                        f"Managed block {block_name} is present in "
                        f"{', '.join(sorted(managed_global_harnesses[block_name]))} "
                        f"but missing from: {', '.join(missing_harnesses)}."
                    ),
                }
            )

    duplicate_paragraphs = 0
    for norm, locs in paragraph_locations.items():
        unique_locs = sorted(set(locs))
        if len(unique_locs) > 1:
            duplicate_paragraphs += 1
            snippet = norm[:90] + ("..." if len(norm) > 90 else "")
            issues.append(
                {
                    "severity": "warning",
                    "kind": "duplicate_global_paragraph",
                    "target": ", ".join(unique_locs),
                    "detail": f'Unmanaged paragraph duplicated across files: "{snippet}"',
                }
            )

    global_tokens = sum(f["est_tokens"] for f in files if f["scope"] == "global")
    repo_tokens = sum(f["est_tokens"] for f in files if f["scope"] == "repo")

    return {
        "files": files,
        "global_est_tokens": global_tokens,
        "repo_est_tokens": repo_tokens,
        "duplicate_paragraphs": duplicate_paragraphs,
        "issues": issues,
    }


def extract_command_targets(command: str, home: Path) -> list[tuple[Path, bool]]:
    """Return list of (path, must_be_executable) referenced by a shell hook command."""
    targets: list[tuple[Path, bool]] = []
    # Split simple shell chains while keeping quoted paths intact.
    for segment in re.split(r"\s*(?:&&|\|\||;)\s*", command):
        segment = segment.strip()
        if not segment:
            continue
        try:
            tokens = shlex.split(segment)
        except ValueError:
            tokens = segment.split()
        if not tokens:
            continue

        # Skip leading VAR=val env assignments.
        idx = 0
        while idx < len(tokens) and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", tokens[idx]):
            idx += 1
        if idx >= len(tokens):
            continue

        first = tokens[idx]
        first_name = os.path.basename(first)

        def _resolve_candidate(tok: str) -> Path | None:
            if not tok or tok.startswith("-"):
                return None
            expanded = tok.replace("$HOME", str(home)).replace("${HOME}", str(home))
            if expanded.startswith("~/"):
                return home / expanded[2:]
            if expanded.startswith("/"):
                return Path(expanded)
            return None

        if first_name in INTERPRETERS:
            # Look for the first script path argument after interpreter flags.
            for tok in tokens[idx + 1 :]:
                if tok in {"-c", "-e", "-m"}:
                    # Inline code or module name, not a script file path.
                    break
                if tok.startswith("-"):
                    continue
                cand = _resolve_candidate(tok)
                if cand is not None:
                    targets.append((cand, False))
                break
        else:
            cand = _resolve_candidate(first)
            if cand is not None:
                targets.append((cand, True))

    return targets


def iter_hook_commands(obj: Any, event_hint: str = "") -> list[tuple[str, str]]:
    """Recursively find hook command strings inside Claude/Codex/Gemini hook configs."""
    found: list[tuple[str, str]] = []
    if isinstance(obj, dict):
        if isinstance(obj.get("command"), str):
            found.append((event_hint or "hook", obj["command"]))
        for k, v in obj.items():
            if k == "command":
                continue
            next_event = k if k in {
                "PreToolUse",
                "PostToolUse",
                "SessionStart",
                "SessionEnd",
                "Stop",
                "SubagentStop",
                "PreInvocation",
                "PostInvocation",
                "UserPromptSubmit",
                "Notification",
            } else event_hint
            found.extend(iter_hook_commands(v, next_event))
    elif isinstance(obj, list):
        for item in obj:
            found.extend(iter_hook_commands(item, event_hint))
    return found


def audit_hooks(home: Path, repo: Path | None, full_paths: bool) -> dict[str, Any]:
    hook_files: list[tuple[str, Path]] = [
        ("claude", home / ".claude" / "settings.json"),
        ("codex", home / ".codex" / "hooks.json"),
        ("gemini", home / ".gemini" / "config" / "hooks.json"),
    ]
    if repo is not None:
        hook_files.extend(
            [
                ("claude-repo", repo / ".claude" / "settings.json"),
                ("claude-repo-local", repo / ".claude" / "settings.local.json"),
                ("agents-repo", repo / ".agents" / "hooks.json"),
            ]
        )

    hooks_found: list[dict[str, Any]] = []
    issues: list[dict[str, str]] = []

    for harness, path in hook_files:
        if not path.exists():
            continue
        label = redact_path(path, home, full_paths)
        try:
            data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        except json.JSONDecodeError as exc:
            issues.append(
                {
                    "severity": "error",
                    "kind": "invalid_json",
                    "target": label,
                    "detail": f"Could not parse JSON: {exc}",
                }
            )
            continue

        root = data.get("hooks", data) if isinstance(data, dict) else data
        if harness.startswith("claude") and "hooks" not in data:
            continue

        for event, cmd in iter_hook_commands(root):
            targets = extract_command_targets(cmd, home)
            status = "ok"
            checked: list[str] = []
            for target_path, must_exec in targets:
                t_label = redact_path(target_path, home, full_paths)
                checked.append(t_label)
                if target_path.is_symlink() and not target_path.exists():
                    status = "broken_symlink"
                    issues.append(
                        {
                            "severity": "error",
                            "kind": "dead_hook_target",
                            "target": f"{label} ({event})",
                            "detail": f"Hook references broken symlink: {t_label}",
                        }
                    )
                elif not target_path.exists():
                    status = "missing_target"
                    issues.append(
                        {
                            "severity": "error",
                            "kind": "dead_hook_target",
                            "target": f"{label} ({event})",
                            "detail": f"Hook references missing script/binary: {t_label}",
                        }
                    )
                elif must_exec and not os.access(target_path, os.X_OK):
                    status = "not_executable"
                    issues.append(
                        {
                            "severity": "error",
                            "kind": "hook_not_executable",
                            "target": f"{label} ({event})",
                            "detail": f"Hook target is not executable: {t_label}",
                        }
                    )

            hooks_found.append(
                {
                    "harness": harness,
                    "source": label,
                    "event": event,
                    "targets": checked,
                    "status": status,
                }
            )

    return {
        "count": len(hooks_found),
        "entries": hooks_found,
        "issues": issues,
    }


def _record_mcp_dict(
    servers: list[dict[str, Any]],
    mapping: Any,
    harness: str,
    scope: str,
    source: str,
) -> None:
    if not isinstance(mapping, dict):
        return
    for name, cfg in sorted(mapping.items()):
        if not isinstance(cfg, dict):
            continue
        # Respect both Codex `enabled = false` and JSON `disabled = true`.
        enabled = True
        if cfg.get("enabled") is False or cfg.get("disabled") is True:
            enabled = False
        servers.append(
            {
                "name": str(name),
                "harness": harness,
                "scope": scope,
                "source": source,
                "enabled": enabled,
            }
        )


def audit_mcp(home: Path, repo: Path | None, full_paths: bool) -> dict[str, Any]:
    servers: list[dict[str, Any]] = []
    issues: list[dict[str, str]] = []

    json_sources: list[tuple[str, str, Path]] = [
        ("global", "claude", home / ".claude.json"),
        ("global", "claude", home / ".claude" / "settings.json"),
        ("global", "gemini", home / ".gemini" / "config" / "mcp_config.json"),
        ("global", "cursor", home / ".cursor" / "mcp.json"),
    ]
    if repo is not None:
        json_sources.extend(
            [
                ("repo", "claude", repo / ".mcp.json"),
                ("repo", "cursor", repo / ".cursor" / "mcp.json"),
            ]
        )

    for scope, harness, path in json_sources:
        if not path.exists():
            continue
        label = redact_path(path, home, full_paths)
        try:
            data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        except json.JSONDecodeError as exc:
            issues.append(
                {
                    "severity": "error",
                    "kind": "invalid_json",
                    "target": label,
                    "detail": f"Could not parse MCP config JSON: {exc}",
                }
            )
            continue
        if isinstance(data, dict):
            _record_mcp_dict(servers, data.get("mcpServers"), harness, scope, label)

    codex_toml = home / ".codex" / "config.toml"
    if codex_toml.exists():
        label = redact_path(codex_toml, home, full_paths)
        data, err = parse_toml_file(codex_toml)
        if err:
            issues.append(
                {
                    "severity": "error",
                    "kind": "invalid_toml",
                    "target": label,
                    "detail": f"Could not parse Codex TOML: {err}",
                }
            )
        elif isinstance(data, dict):
            _record_mcp_dict(servers, data.get("mcp_servers"), "codex", "global", label)

    by_harness_enabled: dict[str, list[str]] = defaultdict(list)
    for s in servers:
        if s["scope"] == "global" and s["enabled"]:
            by_harness_enabled[s["harness"]].append(s["name"])

    for harness, names in sorted(by_harness_enabled.items()):
        if len(names) >= HIGH_GLOBAL_MCP_COUNT:
            issues.append(
                {
                    "severity": "warning",
                    "kind": "high_global_mcp_count",
                    "target": harness,
                    "detail": (
                        f"{len(names)} global MCP servers enabled in {harness} "
                        f"({', '.join(sorted(names))}). Move niche or single-project servers "
                        "to project .mcp.json or launcher profiles."
                    ),
                }
            )
        for category, keywords in OVERLAP_CATEGORIES.items():
            matched = [n for n in names if any(kw in n.lower() for kw in keywords)]
            if len(matched) >= 2:
                issues.append(
                    {
                        "severity": "warning",
                        "kind": "overlapping_mcp_category",
                        "target": f"{harness}:{category}",
                        "detail": (
                            f"Multiple {category} MCP servers enabled globally in {harness}: "
                            f"{', '.join(sorted(matched))}."
                        ),
                    }
                )

    return {
        "servers": servers,
        "enabled_global_by_harness": {k: len(v) for k, v in sorted(by_harness_enabled.items())},
        "issues": issues,
    }


def audit_skills(home: Path, repo: Path | None, full_paths: bool) -> dict[str, Any]:
    roots: list[tuple[str, str, Path]] = [
        ("global", "claude", home / ".claude" / "skills"),
        ("global", "codex", home / ".codex" / "skills"),
        ("global", "gemini", home / ".gemini" / "config" / "skills"),
        ("global", "cursor", home / ".cursor" / "skills"),
        ("global", "agents-shared", home / ".agents" / "skills"),
    ]
    if repo is not None:
        roots.extend(
            [
                ("repo", "agents-repo", repo / ".agents" / "skills"),
                ("repo", "claude-repo", repo / ".claude" / "skills"),
            ]
        )

    mounts: list[dict[str, Any]] = []
    issues: list[dict[str, str]] = []
    by_name_hashes: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    by_harness_skills: dict[str, dict[str, str]] = defaultdict(dict)

    for scope, harness, root in roots:
        if not root.exists():
            continue
        if not root.is_dir():
            continue
        for entry in sorted(root.iterdir()):
            if entry.name.startswith("."):
                continue
            label = redact_path(entry, home, full_paths)
            if entry.is_symlink() and not entry.exists():
                issues.append(
                    {
                        "severity": "error",
                        "kind": "broken_skill_symlink",
                        "target": label,
                        "detail": "Skill symlink points to a missing directory.",
                    }
                )
                continue
            if not entry.is_dir():
                continue
            skill_md = entry / "SKILL.md"
            if not skill_md.is_file():
                issues.append(
                    {
                        "severity": "warning",
                        "kind": "missing_skill_md",
                        "target": label,
                        "detail": "Mounted skill directory has no SKILL.md.",
                    }
                )
                continue

            text = skill_md.read_text(encoding="utf-8", errors="replace")
            size = len(text.encode("utf-8"))
            digest = short_sha256(text)
            mounts.append(
                {
                    "scope": scope,
                    "harness": harness,
                    "name": entry.name,
                    "path": label,
                    "bytes": size,
                    "est_tokens": estimate_tokens(text),
                    "sha256": digest,
                }
            )
            by_name_hashes[entry.name][digest].append(label)
            if scope == "global" and harness != "agents-shared":
                by_harness_skills[harness][entry.name] = text

            if size > OVERSIZED_SKILL_BYTES:
                issues.append(
                    {
                        "severity": "warning",
                        "kind": "oversized_skill",
                        "target": label,
                        "detail": (
                            f"SKILL.md is {size:,} bytes (~{estimate_tokens(text):,} tokens). "
                            "Move reference material into references/ for progressive loading."
                        ),
                    }
                )

    # Detect divergent duplicate skill contents with the same name.
    for name, digests in sorted(by_name_hashes.items()):
        if len(digests) > 1:
            summary = ", ".join(f"{d} ({', '.join(paths)})" for d, paths in sorted(digests.items()))
            issues.append(
                {
                    "severity": "warning",
                    "kind": "divergent_duplicate_skill",
                    "target": name,
                    "detail": f"Skill '{name}' has different SKILL.md versions mounted: {summary}",
                }
            )

    # Detect hub skills whose sub-skills are also mounted top-level in the same harness.
    for harness, skills_map in sorted(by_harness_skills.items()):
        names = set(skills_map.keys())
        for hub_name, text in sorted(skills_map.items()):
            redundant = [
                sub
                for sub in sorted(names - {hub_name})
                if f"{sub}/SKILL.md" in text or f"skills/{sub}" in text
            ]
            if redundant:
                issues.append(
                    {
                        "severity": "warning",
                        "kind": "hub_subskill_double_mount",
                        "target": f"{harness}:{hub_name}",
                        "detail": (
                            f"Hub skill '{hub_name}' already routes to sub-skills that are also "
                            f"mounted top-level in {harness}: {', '.join(redundant)}."
                        ),
                    }
                )

    return {
        "mount_count": len(mounts),
        "mounts": mounts,
        "issues": issues,
    }


def audit_memories(home: Path, full_paths: bool) -> dict[str, Any]:
    dirs: list[Path] = []
    claude_projects = home / ".claude" / "projects"
    if claude_projects.is_dir():
        for project in sorted(claude_projects.iterdir()):
            mem = project / "memory"
            if mem.is_dir():
                dirs.append(mem)

    codex_dir = home / ".codex"
    if codex_dir.is_dir():
        for entry in sorted(codex_dir.iterdir()):
            if entry.is_dir() and entry.name.startswith("memories"):
                dirs.append(entry)

    findings: list[dict[str, Any]] = []
    issues: list[dict[str, str]] = []
    for d in dirs:
        files = [p for p in d.rglob("*") if p.is_file()]
        total_bytes = sum(p.stat().st_size for p in files)
        label = redact_path(d, home, full_paths)
        findings.append(
            {
                "path": label,
                "files": len(files),
                "bytes": total_bytes,
            }
        )
        if total_bytes >= LARGE_MEMORY_BYTES or len(files) >= LARGE_MEMORY_FILES:
            issues.append(
                {
                    "severity": "warning",
                    "kind": "memory_bloat",
                    "target": label,
                    "detail": (
                        f"Memory store has {len(files)} files ({total_bytes / 1024:.1f} KB). "
                        "Review for retired tools and stale paths."
                    ),
                }
            )

    return {
        "stores": findings,
        "issues": issues,
    }


def run_audit(home: Path, repo: Path | None, full_paths: bool = False) -> dict[str, Any]:
    inst = audit_instructions(home, repo, full_paths)
    hooks = audit_hooks(home, repo, full_paths)
    mcp = audit_mcp(home, repo, full_paths)
    skills = audit_skills(home, repo, full_paths)
    memories = audit_memories(home, full_paths)

    all_issues = (
        inst["issues"]
        + hooks["issues"]
        + mcp["issues"]
        + skills["issues"]
        + memories["issues"]
    )
    errors = [i for i in all_issues if i["severity"] == "error"]
    warnings = [i for i in all_issues if i["severity"] == "warning"]

    return {
        "summary": {
            "errors": len(errors),
            "warnings": len(warnings),
            "global_instruction_est_tokens": inst["global_est_tokens"],
            "repo_instruction_est_tokens": inst["repo_est_tokens"],
            "hook_entries": hooks["count"],
            "enabled_global_mcp_by_harness": mcp["enabled_global_by_harness"],
            "skill_mounts": skills["mount_count"],
            "memory_stores": len(memories["stores"]),
        },
        "instructions": inst,
        "hooks": hooks,
        "mcp": mcp,
        "skills": skills,
        "memories": memories,
        "issues": all_issues,
    }


def render_markdown(report: dict[str, Any]) -> str:
    s = report["summary"]
    lines: list[str] = [
        "# Agent Hygiene Audit",
        "",
        "## Summary",
        "",
        f"- **Errors:** {s['errors']}",
        f"- **Warnings:** {s['warnings']}",
        f"- **Global instructions:** ~{s['global_instruction_est_tokens']:,} est. tokens",
        f"- **Repo instructions:** ~{s['repo_instruction_est_tokens']:,} est. tokens",
        f"- **Hook entries:** {s['hook_entries']}",
        f"- **Enabled global MCPs:** {s['enabled_global_mcp_by_harness'] or 'none'}",
        f"- **Skill mounts:** {s['skill_mounts']}",
        f"- **Memory stores:** {s['memory_stores']}",
        "",
    ]

    issues = report["issues"]
    if issues:
        lines.extend(["## Findings", "", "| Severity | Kind | Target | Detail |", "| --- | --- | --- | --- |"])
        for i in issues:
            detail = i["detail"].replace("|", "\\|")
            lines.append(f"| `{i['severity']}` | `{i['kind']}` | `{i['target']}` | {detail} |")
        lines.append("")
    else:
        lines.extend(["## Findings", "", "No errors or warnings detected.", ""])

    if report["instructions"]["files"]:
        lines.extend(
            [
                "## Instruction Files",
                "",
                "| Scope | Harness | Path | Bytes | Est. Tokens | Managed Blocks |",
                "| --- | --- | --- | ---: | ---: | --- |",
            ]
        )
        for f in report["instructions"]["files"]:
            blocks = ", ".join(f"{k}:{v}" for k, v in sorted(f["managed_blocks"].items())) or "-"
            lines.append(
                f"| {f['scope']} | {f['harness']} | `{f['path']}` | "
                f"{f['bytes']:,} | {f['est_tokens']:,} | {blocks} |"
            )
        lines.append("")

    non_empty_memories = sorted(
        (m for m in report["memories"]["stores"] if m["files"] > 0),
        key=lambda m: m["bytes"],
        reverse=True,
    )
    empty_memories = len(report["memories"]["stores"]) - len(non_empty_memories)
    if non_empty_memories:
        lines.extend(["## Memory Stores", "", "| Path | Files | Size (KB) |", "| --- | ---: | ---: |"])
        for m in non_empty_memories:
            lines.append(f"| `{m['path']}` | {m['files']} | {m['bytes'] / 1024:.1f} |")
        if empty_memories:
            lines.append("")
            lines.append(f"_{empty_memories} empty memory directories omitted._")
        lines.append("")

    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Read-only drift and context-bloat audit for coding-agent setups."
    )
    parser.add_argument(
        "--home",
        type=Path,
        default=Path.home(),
        help="Home directory to scan (default: current $HOME).",
    )
    parser.add_argument(
        "--repo",
        type=Path,
        default=None,
        help="Optional repository root to include project-scoped rules/hooks/MCPs/skills.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output machine-readable JSON instead of Markdown.",
    )
    parser.add_argument(
        "--markdown",
        action="store_true",
        help="Output Markdown report (default).",
    )
    parser.add_argument(
        "--full-paths",
        action="store_true",
        help="Print full filesystem paths instead of redacting $HOME to '~'.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit with code 1 if any error-severity defect is found.",
    )

    args = parser.parse_args(argv)
    home = args.home.expanduser().resolve()
    repo = args.repo.expanduser().resolve() if args.repo else None

    report = run_audit(home=home, repo=repo, full_paths=args.full_paths)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(render_markdown(report))

    if args.strict and report["summary"]["errors"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
