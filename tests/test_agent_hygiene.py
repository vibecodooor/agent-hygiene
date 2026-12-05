#!/usr/bin/env python3
"""Unit tests for agent-hygiene audit and backup helpers."""

from __future__ import annotations

import contextlib
import io
import json
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "skills" / "agent-hygiene" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import audit  # noqa: E402
import backup  # noqa: E402


class AuditTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.home = self.root / "home"
        self.repo = self.root / "repo"
        self.home.mkdir()
        self.repo.mkdir()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _write(self, path: Path, content: str) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def test_managed_block_drift_and_parity(self) -> None:
        self._write(
            self.home / ".claude" / "CLAUDE.md",
            "<!-- POLICY_START -->\nRule v1\n<!-- POLICY_END -->\n",
        )
        self._write(
            self.home / ".codex" / "AGENTS.md",
            "<!-- POLICY_START -->\nRule v2\n<!-- POLICY_END -->\n",
        )
        self._write(self.home / ".gemini" / "GEMINI.md", "")

        report = audit.run_audit(self.home, self.repo)
        kinds = {i["kind"] for i in report["issues"]}
        self.assertIn("managed_block_drift", kinds)
        self.assertIn("managed_block_parity", kinds)
        self.assertIn("empty_global_instruction", kinds)
        self.assertGreaterEqual(report["summary"]["errors"], 1)

    def test_dead_and_valid_hooks(self) -> None:
        good_script = self._write(self.home / "bin" / "guard.sh", "#!/bin/sh\nexit 0\n")
        os.chmod(good_script, 0o755)

        self._write(
            self.home / ".gemini" / "config" / "hooks.json",
            json.dumps(
                {
                    "PreToolUse": [
                        {"command": f"{self.home}/bin/missing-hook.sh"},
                        {"command": f"bash {good_script}"},
                    ]
                }
            ),
        )

        report = audit.run_audit(self.home, self.repo)
        dead = [i for i in report["issues"] if i["kind"] == "dead_hook_target"]
        self.assertEqual(len(dead), 1)
        self.assertIn("~/bin/missing-hook.sh", dead[0]["detail"])
        self.assertEqual(report["hooks"]["count"], 2)

    def test_mcp_overlap_and_secret_redaction(self) -> None:
        secret_token = "sk-live-super-secret-value-99999"
        self._write(
            self.home / ".claude.json",
            json.dumps(
                {
                    "mcpServers": {
                        "playwright": {"command": "npx", "env": {"API_KEY": secret_token}},
                        "chrome-devtools": {"command": "npx", "headers": {"Authorization": secret_token}},
                        "disabled-one": {"command": "npx", "disabled": True},
                    }
                }
            ),
        )
        self._write(
            self.home / ".codex" / "config.toml",
            (
                "[mcp_servers.playwright]\n"
                'command = "npx"\n'
                "[mcp_servers.playwright.env]\n"
                f'TOKEN = "{secret_token}"\n'
                "[mcp_servers.off_server]\n"
                "enabled = false\n"
            ),
        )

        report = audit.run_audit(self.home, self.repo)
        serialized = json.dumps(report) + "\n" + audit.render_markdown(report)
        self.assertNotIn(secret_token, serialized)
        self.assertNotIn(str(self.home), serialized)

        self.assertEqual(report["mcp"]["enabled_global_by_harness"], {"claude": 2, "codex": 1})
        overlaps = [i for i in report["issues"] if i["kind"] == "overlapping_mcp_category"]
        self.assertEqual(len(overlaps), 1)
        self.assertEqual(overlaps[0]["target"], "claude:browser/gui")

    def test_skill_broken_symlink_divergent_and_hub_double_mount(self) -> None:
        # Broken symlink
        claude_skills = self.home / ".claude" / "skills"
        claude_skills.mkdir(parents=True)
        os.symlink(self.home / "does-not-exist", claude_skills / "ghost-skill")

        # Hub + sub-skill mounted simultaneously in Claude
        self._write(
            claude_skills / "design-hub" / "SKILL.md",
            "---\nname: design-hub\n---\nRoutes to skills/sub-layout and sub-motion/SKILL.md.\n",
        )
        self._write(claude_skills / "sub-layout" / "SKILL.md", "---\nname: sub-layout\n---\n")

        # Divergent version of sub-layout in Codex
        self._write(
            self.home / ".codex" / "skills" / "sub-layout" / "SKILL.md",
            "---\nname: sub-layout\n---\nOlder diverged copy\n",
        )

        report = audit.run_audit(self.home, self.repo)
        kinds = {i["kind"] for i in report["issues"]}
        self.assertIn("broken_skill_symlink", kinds)
        self.assertIn("hub_subskill_double_mount", kinds)
        self.assertIn("divergent_duplicate_skill", kinds)

    def test_memory_bloat_detection(self) -> None:
        mem_dir = self.home / ".codex" / "memories"
        self._write(mem_dir / "MEMORY.md", "x" * (210 * 1024))

        report = audit.run_audit(self.home, self.repo)
        kinds = {i["kind"] for i in report["issues"]}
        self.assertIn("memory_bloat", kinds)

    def test_strict_exit_code(self) -> None:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(audit.main(["--home", str(self.home), "--strict", "--json"]), 0)
        self._write(
            self.home / ".codex" / "hooks.json",
            json.dumps({"PreToolUse": [{"command": f"{self.home}/missing.sh"}]}),
        )
        with contextlib.redirect_stdout(buf):
            self.assertEqual(audit.main(["--home", str(self.home), "--strict", "--json"]), 1)

    def test_toml_fallback_ignores_subtables(self) -> None:
        raw = (
            "[mcp_servers.playwright]\n"
            'command = "npx"\n'
            "[mcp_servers.playwright.env]\n"
            'TOKEN = "secret"\n'
            '[mcp_servers."my.dotted"]\n'
            "enabled = true\n"
            "[mcp_servers.disabled_srv]\n"
            "enabled = false\n"
        )
        parsed = audit.parse_toml_fallback(raw)
        self.assertEqual(
            set(parsed["mcp_servers"].keys()),
            {"playwright", "my.dotted", "disabled_srv"},
        )
        self.assertIs(parsed["mcp_servers"]["disabled_srv"]["enabled"], False)

    def test_claude_project_slug_redaction(self) -> None:
        slug = "-" + self.home.as_posix().lstrip("/").replace("/", "-") + "-myproj"
        mem = self.home / ".claude" / "projects" / slug / "memory" / "notes.md"
        self._write(mem, "remember this\n")
        report = audit.run_audit(self.home, self.repo)
        md = audit.render_markdown(report)
        self.assertNotIn(self.home.name, md)
        self.assertIn("-~-myproj/memory", md)


class BackupTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_backup_permissions_and_full_restore(self) -> None:
        cfg = self.root / "CLAUDE.md"
        cfg.write_text("original policy\n", encoding="utf-8")

        target = self.root / "real_skill"
        target.mkdir()
        link = self.root / "skill_link"
        os.symlink(target, link)

        absent = self.root / "created_later.txt"
        dest = self.root / "backup"

        manifest_path = backup.make_backup([cfg, link, absent], dest)

        # Verify 0700 dir and 0600 manifest/stored files.
        self.assertEqual(stat.S_IMODE(dest.stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(manifest_path.stat().st_mode), 0o600)
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        stored_file = dest / manifest["entries"][0]["stored"]
        self.assertEqual(stat.S_IMODE(stored_file.stat().st_mode), 0o600)

        # Mutate everything after backup.
        cfg.write_text("edited policy\n", encoding="utf-8")
        link.unlink()
        absent.write_text("temporary file\n", encoding="utf-8")

        # Restore and assert exact state.
        backup.restore_backup(manifest_path)
        self.assertEqual(cfg.read_text(encoding="utf-8"), "original policy\n")
        self.assertTrue(link.is_symlink())
        self.assertEqual(os.readlink(link), str(target))
        self.assertFalse(absent.exists())


if __name__ == "__main__":
    unittest.main()
