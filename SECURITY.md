# Security Policy

## Threat model

`agent-hygiene` inspects local coding-agent configuration files that often sit
beside API keys, OAuth tokens, and personal workspace paths. The tool enforces
four hard guarantees:

1. **Read-only audit:** `skills/agent-hygiene/scripts/audit.py` never writes to
   disk and makes zero network requests.
2. **Secret isolation:** MCP server `env`, `headers`, URLs, and auth blocks are
   ignored and never serialized into Markdown or JSON output.
3. **Default path redaction:** `$HOME` and Claude Code project directory slugs
   (`-Users-<name>-...`) are redacted to `~` / `-~` unless `--full-paths` is
   explicitly passed.
4. **Private backups:** `skills/agent-hygiene/scripts/backup.py` writes backup
   directories at mode `0700` and backup files/manifests at mode `0600`,
   verifying SHA256 checksums before restoring.

## Reporting a vulnerability

If you find a secret-leakage bug, path traversal issue, or backup/restore flaw,
please open a [GitHub Security Advisory](https://github.com/vibecodooor/agent-hygiene/security/advisories/new)
rather than posting exploit details in a public issue.
