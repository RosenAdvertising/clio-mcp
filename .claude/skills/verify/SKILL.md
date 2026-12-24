---
name: verify
description: Build this MCP server, run it over stdio, and try to break it like a real client would.
---

Use a clean, disposable checkout and a fresh shell without credentials or `.env` files. Never deploy, print secrets, use client data or contact vendors. Never run setup, verification or live smoke scripts.

1. Build it: `uv sync --locked --all-extras`. Stop on any build, isolation or test failure and give the error.
   - Block outbound traffic except loopback. In the same shell: `T=$(mktemp -d "${TMPDIR:-/tmp}/v.XXXXXX") && export HOME="$T" PYTHON_KEYRING_BACKEND=keyring.backends.null.Keyring HTTPS_PROXY=http://127.0.0.1:9 HTTP_PROXY=http://127.0.0.1:9 NO_PROXY=127.0.0.1,localhost CLIO_MCP_USE_KEYRING=0 CLIO_MCP_HOST=127.0.0.1 CLIO_MCP_TRANSPORT=stdio && unset CLIO_MCP_HOME CLIO_MCP_FILES_DIR CLIO_MCP_TOKEN_KEY CLIO_CLIENT_ID CLIO_CLIENT_SECRET && unset https_proxy http_proxy no_proxy all_proxy ALL_PROXY`
   - Test: `uv run --no-sync pytest -q --ignore-glob='tests/*smoke_test.py'`. Keep only uppercase proxy variables so tests can override them.
2. Run it and try to break it like a human would:
   - Start `.venv/bin/clio-mcp` over stdio. Send newline-delimited JSON-RPC `initialize`, `notifications/initialized`, `tools/list`, `prompts/list` and `resources/list`. Keep stdin open for replies. Require a nonempty tool list.
   - In the background run `CLIO_MCP_TRANSPORT=streamable-http PORT=8792 .venv/bin/clio-mcp`. After startup, `curl --noproxy '*' -sS -o /dev/null -w '%{http_code}\n' -H 'Host: evil.example' -H 'Content-Type: application/json' -d '{}' http://127.0.0.1:8792/mcp` must return 421. Stop it with `kill`; exit 143 is expected.
   - Try `get_matter` without credentials, then restart with a fake token: `mkdir -p -m 700 "$HOME/.clio-mcp" && (umask 077; echo '{"access_token":"fake","expires_at":4102444800}' > "$HOME/.clio-mcp/tokens.json")`
   - Try an unknown tool, then `get_matter` and changed tools with missing, extra or wrong-type arguments, 100,000 characters, `../../x` and duplicate requests. Stub all writes.
   - Restart with an empty `chmod 555` home. It must start, list tools and report missing credentials without a traceback.
   - Flag errors that hide the fault, leak input, secrets or tracebacks, or let invalid data reach the dead proxy. Stop only your processes and discard your temporary copy.
3. Say what you ran and what it showed: the exact commands, redacted output, failures and what you did not check.

If a command here is wrong, fix this file in the same PR.
