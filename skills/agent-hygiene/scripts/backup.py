#!/usr/bin/env python3
"""Reversible 0600 backup and restore helper for agent config hygiene edits.

Zero external dependencies (Python 3 standard library only). Preserves regular
files and symlinks with a SHA256 manifest so every edit can be rolled back with
one command.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def make_backup(files: list[Path], dest: Path) -> Path:
    dest = dest.expanduser().resolve()
    dest.mkdir(parents=True, exist_ok=True)
    os.chmod(dest, 0o700)

    entries: list[dict[str, Any]] = []
    for idx, raw_path in enumerate(files):
        src = raw_path.expanduser()
        if not src.is_absolute():
            src = (Path.cwd() / src).resolve()
        else:
            # Keep symlink itself rather than resolving through it.
            src = Path(os.path.normpath(str(src)))

        if src.is_symlink():
            target = os.readlink(src)
            entries.append(
                {
                    "original": str(src),
                    "kind": "symlink",
                    "symlink_target": target,
                }
            )
            continue

        if not src.exists():
            entries.append(
                {
                    "original": str(src),
                    "kind": "absent",
                }
            )
            continue

        if not src.is_file():
            raise ValueError(f"Only files and symlinks can be backed up: {src}")

        stored_name = f"{idx:03d}_{src.name}"
        stored_path = dest / "files" / stored_name
        stored_path.parent.mkdir(parents=True, exist_ok=True)
        os.chmod(stored_path.parent, 0o700)

        shutil.copy2(src, stored_path)
        os.chmod(stored_path, 0o600)

        entries.append(
            {
                "original": str(src),
                "kind": "file",
                "stored": str(stored_path.relative_to(dest)),
                "sha256": sha256_file(stored_path),
                "mode": oct(src.stat().st_mode & 0o777),
            }
        )

    manifest = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "entries": entries,
    }
    manifest_path = dest / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    os.chmod(manifest_path, 0o600)
    return manifest_path


def restore_backup(manifest_path: Path) -> list[str]:
    manifest_path = manifest_path.expanduser().resolve()
    dest = manifest_path.parent
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    restored: list[str] = []

    for entry in manifest.get("entries", []):
        orig = Path(entry["original"])
        kind = entry["kind"]

        if kind == "absent":
            if orig.is_symlink() or orig.is_file():
                orig.unlink()
            restored.append(f"removed (was absent): {orig}")
            continue

        orig.parent.mkdir(parents=True, exist_ok=True)

        if kind == "symlink":
            if orig.is_symlink() or orig.is_file():
                orig.unlink()
            os.symlink(entry["symlink_target"], orig)
            restored.append(f"restored symlink: {orig} -> {entry['symlink_target']}")
            continue

        if kind == "file":
            stored = dest / entry["stored"]
            actual_sha = sha256_file(stored)
            if actual_sha != entry["sha256"]:
                raise RuntimeError(f"Backup checksum mismatch for {stored}")
            if orig.is_symlink():
                orig.unlink()
            shutil.copy2(stored, orig)
            if "mode" in entry:
                os.chmod(orig, int(entry["mode"], 8))
            restored.append(f"restored file: {orig}")

    return restored


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="0600 backup & restore for agent configs.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_bak = sub.add_parser("backup", help="Snapshot files and symlinks before editing.")
    p_bak.add_argument("--dest", type=Path, required=True, help="Backup destination directory.")
    p_bak.add_argument("files", nargs="+", type=Path, help="Files or symlinks to back up.")

    p_res = sub.add_parser("restore", help="Restore files from a backup manifest.json.")
    p_res.add_argument("manifest", type=Path, help="Path to manifest.json.")

    args = parser.parse_args(argv)
    if args.cmd == "backup":
        manifest = make_backup(args.files, args.dest)
        print(f"Backup written: {manifest}")
        print(f"Rollback: python3 {Path(__file__).name} restore {manifest}")
        return 0

    if args.cmd == "restore":
        actions = restore_backup(args.manifest)
        for line in actions:
            print(line)
        return 0

    return 2


if __name__ == "__main__":
    sys.exit(main())
