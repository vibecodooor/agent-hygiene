# Contributing

Contributions are welcome — especially detectors for additional coding-agent
harnesses, edge-case fixes for hook/config parsing, and improved benchmark
rubrics.

## Design principles

1. **Zero external dependencies.** Everything under `skills/agent-hygiene/scripts/`
   uses the Python 3.10+ standard library only.
2. **Read-only audits.** `audit.py` must never modify files or make network calls.
3. **Never surface secrets or PII.** Never read or print MCP `env`, `headers`,
   tokens, auth files, or unredacted `$HOME` paths by default.
4. **On-demand only.** Never turn `agent-hygiene` into a `SessionStart` or
   always-on hook.

## Running tests

```sh
python3 -m py_compile skills/agent-hygiene/scripts/audit.py skills/agent-hygiene/scripts/backup.py tests/test_agent_hygiene.py
python3 -m unittest discover -s tests -v
```

Every new detector or parser fix should include a synthetic fixture test in
`tests/test_agent_hygiene.py` — including a check that secret values and home
directory names are redacted.

## Pull requests

- Keep PRs focused on one harness, detector, or bug fix.
- Verify CI passes across Python 3.10, 3.12, and 3.13.
- Do not commit personal paths, usernames, or private config dumps.
