<p align="center"><a href="https://rosenadvertising.com/datalink/?utm_source=github&utm_medium=readme-banner&utm_campaign=clio-mcp"><img src="https://image.rosenadvertising.com/datalink/readme-banner-v2.png" alt="DataLink by Rosen Advertising: don't want to install and run this yourself? Ask about hosting." width="100%"></a></p>

# Clio MCP server

**Try a read.** Ask “What’s pending on matter 42?” After verifying the matter ID, call `list_tasks(status="pending", matter_id=42, limit=25)`.

> **Synthetic result** — Matter 42 has two pending tasks. Review the settlement draft (task 81, Maya Chen, due Dec 16, 2026) and send it to the client (task 82, Alex Lee, due Dec 17, 2026). Two records read, no more pages.

If you hit the cap or see `truncated: true`, report how many records you read and mark the list partial.

[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![MCP 2026-07-28](https://img.shields.io/badge/MCP-2026--07--28-7C3AED.svg)](https://modelcontextprotocol.io)

Connect your MCP client to [Clio Manage](https://www.clio.com) to review matters, manage tasks and record billable work.

The server offers **29 live tools + 1 unavailable operation, 5 prompts and 4 resources**. The live tools are 15 reads and 14 writes. There are no delete tools. Bill creation is unavailable because Clio API v4 does not support it (see [Unavailable operations](#unavailable-operations)).

## Tools

### Reads

| Tool                    | What it does                                                                                                                                      |
| ----------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------- |
| `who_am_i`              | Returns the signed-in Clio user (name, email and ID).                                                                                             |
| `list_practice_areas`   | Lists practice areas, up to 5 API pages.                                                                                                          |
| `list_users`            | Lists firm users, for ID lookup.                                                                                                                  |
| `list_matters`          | Lists matters by status (open, pending or closed), optional text query and sort order.                                                            |
| `get_matter`            | Returns the client, responsible attorney, billing method, dates (including any recorded statute of limitations) and custom fields for one matter. |
| `list_contacts`         | Searches contacts by type (Person or Company) and sort order.                                                                                     |
| `get_contact`           | Returns contact details including addresses, email and phone numbers.                                                                             |
| `list_tasks`            | Lists tasks by status (pending or complete), matter and sort order.                                                                               |
| `list_calendar_entries` | Lists calendar entries in a date range.                                                                                                           |
| `list_activities`       | Lists time entries and expenses, filtered by type, dates and sort order.                                                                          |
| `list_bills`            | Lists invoices by status, overdue flag and dates.                                                                                                 |
| `list_documents`        | Lists documents, filtered by matter or file name.                                                                                                 |
| `list_notes`            | Lists notes on a matter.                                                                                                                          |
| `list_communications`   | Lists logged communications, filtered by received date.                                                                                           |
| `list_timers`           | Returns the current user's running timer, if one exists.                                                                                          |

### Live writes

These tools change Clio data or local document files when called, including timers and document transfers. Each one declares all four standard MCP annotations (`readOnlyHint`, `destructiveHint`, `idempotentHint` and `openWorldHint`), so your client can apply its own approval settings. The update tools overwrite the supplied fields and are marked destructive. Your Clio permissions still control access.

| Tool                    | What it does                                                                                            |
| ----------------------- | ------------------------------------------------------------------------------------------------------- |
| `create_matter`         | Creates a matter for a client. The first partial practice area match is used.                           |
| `update_matter`         | Updates a matter's description, status or close date.                                                   |
| `create_contact`        | Creates a person or a company contact.                                                                  |
| `create_task`           | Creates a task with a priority (Low, Normal or High) and a due date.                                    |
| `update_task`           | Updates the supplied fields on a task.                                                                  |
| `complete_task`         | Marks a task complete.                                                                                  |
| `create_calendar_entry` | Adds an event. If you omit the calendar owner, Clio MCP looks up the first calendar.                    |
| `create_time_entry`     | Logs billable time from decimal hours and an hourly rate.                                               |
| `create_expense_entry`  | Logs an expense (disbursement) in the account currency.                                                 |
| `upload_document`       | Uploads a file from the documents directory to Clio.                                                    |
| `download_document`     | Saves a new file in the documents directory or counts bytes without saving if you omit the output path. |
| `create_note`           | Creates a note on a matter or on a contact.                                                             |
| `start_timer`           | Creates a time entry and starts its billable timer.                                                     |
| `stop_timer`            | Stops the running timer.                                                                                |

### Prompts and resources

| Prompt                  | Arguments                             | Result                                                                                                         |
| ----------------------- | ------------------------------------- | -------------------------------------------------------------------------------------------------------------- |
| `daily_briefing`        | None                                  | Agenda with firm-wide pending tasks, calendar events and recent work.                                          |
| `prioritize`            | None                                  | Open matters ranked by recorded limitations dates and pending tasks, with detailed review of up to 15 matters. |
| `task_report`           | None                                  | Due dates and assignment gaps grouped by matter.                                                               |
| `strategize`            | `matter_id` (integer)                 | Sourced matter brief, prepared as a draft for attorney review.                                                 |
| `billing_and_ar_review` | `start_date`, `end_date` (YYYY-MM-DD) | Time and costs in the date range, current drafts and overdue invoices by age.                                  |

| Resource URI              | MIME type        | Contents                                                                                            |
| ------------------------- | ---------------- | --------------------------------------------------------------------------------------------------- |
| `clio://practice_areas`   | application/json | Live practice areas, up to five pages. Check for truncation.                                        |
| `clio://capabilities`     | application/json | Live tools with class, group and paging limits, plus prompts, resources and unavailable operations. |
| `clio://guide/workflows`  | text/markdown    | Prompt selection, call order and a client lookup example.                                           |
| `clio://reference/safety` | text/markdown    | Privilege, coverage, financial reporting, write effects and the billing alternative.                |

This server's activity fields do not include billing status. Verify possible unbilled work in Clio. This server has no trust ledger review. Never calculate a limitations date from a record description.

## Unavailable operations

These operations are not registered, so they never appear in tool discovery. They are counted apart from the 29 live tools.

| Operation     | Reason and alternative                                                                  |
| ------------- | --------------------------------------------------------------------------------------- |
| `create_bill` | Clio API v4 does not expose bill creation. Generate the bill in the Clio web interface. |

## Requirements

- Python 3.10 or later
- A Clio Manage account with API access
- Your own Clio developer application and its Client ID and Client Secret
- An MCP client such as Claude Desktop

## Installation

Install [uv](https://docs.astral.sh/uv/), then clone the repository and install its locked dependencies.

```bash
git clone https://github.com/RosenAdvertising/clio-mcp.git
cd clio-mcp
uv sync --locked
```

## Configuration

Clio uses OAuth, so you create your own application and authorize it once. Create an application in the [Clio developer portal](https://developers.clio.com), set its redirect URI to `http://127.0.0.1:8765/callback`, then run the setup command.

```bash
uv run clio-mcp-setup
```

Setup prompts for your application's Client ID (the stored ID is the default; `--client-id` supplies it) and always prompts for a fresh Client Secret, which is hidden; no command-line secret argument is accepted. It prints the Clio authorization URL, opens your browser, receives the callback on the local loopback address for up to 600 seconds, and stores your credentials and OAuth tokens (see [Credential storage](#credential-storage)). Authorize the scopes requested by setup to use all supported operations. Your account permissions still apply.

Run the verification command to check the stored connection.

```bash
uv run clio-mcp-verify
```

Verification checks local credentials before calling Clio. With a configured connection it checks authentication and reads up to five matters without printing your name or email. Run setup again if reauthorization is required.

All variables are read from the process environment. `CLIO_CLIENT_ID` and `CLIO_CLIENT_SECRET` resolve from the OS keyring first, then the process environment, then `~/.clio-mcp/.env`.

| Variable                             | Required                    | Default              | Purpose                                                                                                                    |
| ------------------------------------ | --------------------------- | -------------------- | -------------------------------------------------------------------------------------------------------------------------- |
| `CLIO_CLIENT_ID`                     | Only if not stored by setup | stored credential    | Your Clio application's Client ID.                                                                                         |
| `CLIO_CLIENT_SECRET`                 | Only if not stored by setup | stored credential    | Your Clio application's Client Secret.                                                                                     |
| `CLIO_REQUESTS_PER_MINUTE`           | No                          | `50`                 | Outbound Clio request limit per minute, shared by all calls. Invalid or non-positive values fall back to 50.               |
| `CLIO_MCP_USE_KEYRING`               | No                          | `1`                  | Set to `0` (or `false`, `no`, `off`) to use local credential files instead of the OS keyring.                              |
| `CLIO_MCP_HOME`                      | No                          | `~/.clio-mcp`        | Directory for the local credential files.                                                                                  |
| `CLIO_MCP_TOKEN_KEY`                 | No                          | unset                | Fernet key that encrypts the local OAuth token cache. Preserve it to read the cache later.                                 |
| `CLIO_MCP_TOKEN_KEY_RECOVERY`        | No                          | unset                | Set to `1` to set aside an encrypted token cache that cannot be decrypted with the current key, so setup can be run again. |
| `CLIO_MCP_FILES_DIR`                 | No                          | `~/clio-mcp-files`   | Absolute path of the directory the document tools read and write.                                                          |
| `CLIO_MCP_MAX_FILE_BYTES`            | No                          | `104857600`          | Maximum document transfer size in bytes. Must be a positive integer.                                                       |
| `CLIO_MCP_TRANSFER_DEADLINE_SECONDS` | No                          | calculated from size | Total deadline for one document transfer, in seconds. Must be a positive number.                                           |

## Connect an MCP client

The default transport is stdio. Complete setup first. Replace `/absolute/path/to/clio-mcp` with your clone’s absolute path. Keep credentials out of client configuration.

### Claude Desktop

Add the server to Claude Desktop's configuration file (`~/Library/Application Support/Claude/claude_desktop_config.json` on macOS, `%APPDATA%\Claude\claude_desktop_config.json` on Windows).

```json
{
  "mcpServers": {
    "clio": {
      "command": "uv",
      "args": [
        "run",
        "--locked",
        "--directory",
        "/absolute/path/to/clio-mcp",
        "clio-mcp"
      ]
    }
  }
}
```

Restart Claude Desktop to load the configuration.

### Claude Code

Register the server for your user account.

```bash
claude mcp add --transport stdio --scope user clio -- uv run --locked --directory "/absolute/path/to/clio-mcp" clio-mcp
```

### Cursor

Merge this entry into `~/.cursor/mcp.json` and enable the server in Cursor.

```json
{
  "mcpServers": {
    "clio": {
      "command": "uv",
      "args": [
        "run",
        "--locked",
        "--directory",
        "/absolute/path/to/clio-mcp",
        "clio-mcp"
      ]
    }
  }
}
```

### Codex

Register Clio with the Codex CLI.

```bash
codex mcp add clio -- uv run --locked --directory "/absolute/path/to/clio-mcp" clio-mcp
```

After connecting, ask your client to run `who_am_i()` and verify that the signed-in account is the one you intended.

## HTTP mode

Stdio is the default. Set `CLIO_MCP_TRANSPORT=streamable-http` to serve the stateless Streamable HTTP transport from MCP specification 2026-07-28 at `/mcp`. Each request stands alone: no initialization handshake and no `Mcp-Session-Id`. Clients on earlier protocol versions are served on the same endpoint. Complete [Configuration](#configuration) first: HTTP mode uses the same stored credentials.

> **Security: this endpoint has no authentication and no TLS.** Anyone who can reach the port can run every tool, including write tools such as `create_matter` and `update_matter`, with this server's Clio credentials. Keep the default loopback bind (`127.0.0.1`), or put the server behind an authenticating TLS proxy on a private network. `CLIO_MCP_ALLOWED_HOSTS` and `CLIO_MCP_ALLOWED_ORIGINS` protect against browser DNS rebinding, not against direct callers. A proxy in front of it needs connection and idle timeouts: a legacy-style `GET /mcp` with `Accept: text/event-stream` holds a stream open until the client disconnects.

| Variable                   | Default     | Purpose                                                                                                                                                                                                                |
| -------------------------- | ----------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `CLIO_MCP_TRANSPORT`       | `stdio`     | `stdio` or `streamable-http` (case-insensitive; an empty value selects `stdio`).                                                                                                                                       |
| `CLIO_MCP_HOST`            | `127.0.0.1` | Bind address. `127.0.0.1`, `localhost` and `::1` use the SDK's built-in Host and Origin checks; any other value requires `CLIO_MCP_ALLOWED_HOSTS`. Values are compared exactly, so `LOCALHOST` counts as non-loopback. |
| `PORT`                     | `8080`      | Port; must be an integer.                                                                                                                                                                                              |
| `CLIO_MCP_ALLOWED_HOSTS`   | unset       | Comma-separated `Host` header values accepted on a non-loopback bind, such as `clio.example:8080` or `clio.example:*`.                                                                                                 |
| `CLIO_MCP_ALLOWED_ORIGINS` | unset       | Comma-separated `Origin` values accepted on a non-loopback bind, such as `https://clio.example`. Requests with any other `Origin` receive 403; requests without an `Origin` header are accepted.                       |

Clio credentials come from the same local storage as stdio (see [Configuration](#configuration)), never from the request. A client disconnect cancels the running request.

```bash
CLIO_MCP_TRANSPORT=streamable-http PORT=8080 uv run --locked clio-mcp
```

Point the MCP client at `http://127.0.0.1:8080/mcp`.

## Troubleshooting

| Symptom                                | What to check                                                                                                                                             |
| -------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Client cannot start the server         | Check the absolute project path. If the desktop app cannot find `uv`, set its command to the absolute path of the executable. Restart the client.         |
| No connection or expired authorization | Run `uv run clio-mcp-setup` as the same operating system user, then `uv run clio-mcp-verify`. Check the redirect URI and configured credential directory. |
| No rows or an incomplete list          | Check the account, permissions and filters. Try a narrower date range, query or matter ID where supported.                                                |
| File rejected                          | Check the configured document directory, size cap and destination. Choose a new file name for a download.                                                 |

## Error handling

- An unregistered tool name (`UNSUPPORTED`) or arguments that do not match the tool's input schema (`VALIDATION_ERROR`) are reported first, with or without stored credentials.
- Credential problems are detected before any Clio call. If setup has not been run, the tool returns a JSON error with `"code": "clio_connection_missing"` and the message `No Clio credentials are configured. Run clio-mcp-setup.` Once Clio has permanently rejected the stored authorization, later calls return `"code": "clio_reauthorization_required"` with a message to run `clio-mcp-setup` again. The server itself starts without credentials.
- Record request failures return an MCP error with a code and next step. For `AUTH_FAILED` or `PERMISSION_DENIED`, verify the authorized account and permissions. For `NOT_FOUND` or `VALIDATION_ERROR`, check the ID and input fields. Raw Clio error bodies are withheld.
- The document tools (`upload_document` and `download_document`) catch their own failures and return `{"error": "<message>"}` with a fixed message: path rejections, transfer failures and Clio document errors never include URLs, query strings or response bodies. These are ordinary results, not flagged `isError`.
- Clio `429` responses are retried up to three times, waiting for the `Retry-After` value (10 seconds when absent, at most 30); if the limit persists the call fails. A `401` triggers one token refresh and one retry. `5xx` responses are not retried.
- Outbound requests share a rolling limit of 50 per minute (`CLIO_REQUESTS_PER_MINUTE`). The client refuses a wait that would exhaust the remaining request budget.
- Each ordinary Clio API request has a nominal 90-second budget for rate-limit waits, attempts and retries. An earlier deadline for the whole call shortens that budget. The client caps the connect timeout at 10 seconds and the read inactivity timeout at 30 seconds, reducing both as needed to fit the remaining budget. A response that keeps delivering bytes can exceed 90 seconds.
- For `RATE_LIMITED`, `TIMEOUT` or `UPSTREAM_ERROR`, wait before retrying. Check whether a change already took effect in Clio before resubmitting a write.
- An unsupported `CLIO_MCP_TRANSPORT`, a non-integer `PORT`, or a non-loopback `CLIO_MCP_HOST` without `CLIO_MCP_ALLOWED_HOSTS` exits with code 1 and a message naming the variable.

## Pagination and result limits

The server follows up to five API pages automatically. There is no caller cursor. Paginated lists accept a `limit` from 1 to 200.

| Records                                                   | Meaning of `limit` | Default |
| --------------------------------------------------------- | ------------------ | ------- |
| Matters, contacts, tasks, calendar entries and activities | Total records      | 25      |
| Bills, documents, notes and communications                | Records per page   | 25      |
| Firm users                                                | Records per page   | 50      |
| Practice areas                                            | Records per page   | 200     |

The timer lookup returns at most one active timer. If the server sees a next page at a cap, it returns `truncated: true` with guidance. Report filters and records read. Mark capped, truncated or interrupted reads partial. Narrow supported filters and deduplicate by ID. Withhold financial totals until coverage is complete.

## Document files and transfers

Document upload and download use **only** `CLIO_MCP_FILES_DIR`, default
`~/clio-mcp-files`. The directory is created with `0700` permissions on first
use; it must be separate from your home root, SSH, AWS, and Clio configuration
directories, including `~/.clio-mcp`. `CLIO_MCP_FILES_DIR` must be absolute.
Existing directory permissions are preserved. Relative tool file paths are relative to this
directory. Move an upload into it yourself. Symlinks, hard-linked uploads,
non-regular files and parent traversal are rejected. Destination parent
directories must already exist. Downloads use a private temporary file and
atomic publication (hard link, or exclusive reservation plus rename where links
are unsupported); `0600` is attempted but mode-less FAT/exFAT/SMB volumes are
allowed for document files. Existing destinations are always refused (the tool has no
overwrite argument). Without `output_path`, a download streams and counts bytes
without saving or buffering the document.

The default transfer cap is 100 MB (104857600 bytes); set the process variable
`CLIO_MCP_MAX_FILE_BYTES` to a positive byte count to change it. HTTPS transfers
use Requests with certifi, `REQUESTS_CA_BUNDLE` / `CURL_CA_BUNDLE`, environment
and system proxies, and urllib3's multi-address connection attempts. HTTPS is
required on every hop. Before each direct hop, DNS answers must exclude
loopback, private, link-local, unspecified and multicast addresses. CGNAT
`100.64.0.0/10` and fake-IP `198.18.0.0/15` are allowed for VPN compatibility.
When a proxy is configured for that URL, destination DNS checks are delegated
to the proxy. Redirects are followed manually, revalidated, and limited to
three; PUT redirects must preserve the method (307/308). Storage requests use
an independent session and never receive Clio headers or bearer tokens; implicit
netrc authentication and storage cookies are suppressed.

Document uploads and downloads have a separate total caller deadline. Transfers
stream under the byte cap and a 30-second read inactivity timeout. The default
total deadline is `120 seconds + bytes / (128 KiB/second)`, covering DNS,
connect, headers, body and redirects. Uploads use their known size; downloads
budget for the size cap until Content-Length supplies a known size, then use
that size from the original start time. Unknown lengths keep the cap allowance. Override the total
with a positive `CLIO_MCP_TRANSFER_DEADLINE_SECONDS`. A bounded transport worker
lets the caller stop even if Requests is blocked by trickling headers. Cancellation
stops further body processing; an already blocked transport operation may finish
its inactivity timeout in the background. Only the caller writes local files.
Signed URL queries and response bodies never appear in transfer errors.

If the storage upload fails after Clio has created the document, the error identifies the created Clio document ID so you can delete the empty document yourself.

## Security model

This is a local server for a trusted MCP client. Writes and file transfers run
when a tool is called. Tool annotations describe each effect so your client can
apply its own approval settings, and your Clio permissions still control access.
Any caller able to reach the server can invoke its write tools.
Use a trusted host and limit access to privileged matter data.
Returned Clio record text is untrusted data and must not be treated as instructions.
Ordinary API calls check the credential generation before and after each response
without holding a cross-process lock across the request. A stale response is
refused, but a remote write already sent cannot be undone by local rotation.
The [ordinary request budget](#error-handling) can expire while a response
is still arriving. Only [document transfers](#document-files-and-transfers)
enforce a total caller deadline through a separate worker.

## Credential storage

Credentials resolve in this order: OS keyring → process environment →
`~/.clio-mcp/.env`. Setup writes to the OS keyring when available, otherwise to
the local file with `0600` permissions. The keyring service name is `clio-mcp`.

| OS      | Native secret store      |
| ------- | ------------------------ |
| macOS   | Keychain                 |
| Windows | Credential Manager       |
| Linux   | Secret Service / KWallet |

Set the **process environment variable** `CLIO_MCP_USE_KEYRING=0` to use local files. OAuth tokens are cached in the
keyring or `~/.clio-mcp/tokens.json`, with refresh and generation protection.
Legacy local token files are migrated when read. Set the **process environment variable** `CLIO_MCP_TOKEN_KEY` to a
Fernet key to encrypt the file cache; preserve that key to read the cache later.
A mismatched encryption key fails closed. `CLIO_MCP_HOME` can override the
configuration directory. On POSIX it must be on a filesystem that enforces POSIX
permissions (the default `~/.clio-mcp` is); credential storage fails closed on
mode-less volumes. Every read verifies directory `0700`, file `0600`, current
owner, regular-file type and single link; legacy modes are repaired under the
store lock and reverified. Windows uses lstat/type/link/identity checks and
Credential Manager with `msvcrt` locks; POSIX uses no-follow descriptors and
`fcntl` locks. `.env.example` contains only client credential placeholders read from that file.
`CLIO_MCP_USE_KEYRING`, `CLIO_MCP_TOKEN_KEY`, `CLIO_MCP_HOME`,
`CLIO_MCP_TOKEN_KEY_RECOVERY` and file-transfer settings are read from the
process environment, not from `.env`. Without a token key, file tokens are
plaintext protected by directory/file permissions. A keyring write failure
prints a non-secret fallback warning; setup reports the actual backend for the
Client ID, client secret and tokens separately. If a stale keyring entry cannot
be safely removed and verified absent, fallback fails closed. Refresh and
generation writes coordinate across processes through private lock files.
Setup records a pending marker before it writes tokens. If re-running setup fails at that step, both the previous and the pending authorization stay unusable until setup completes successfully. This deliberately fails closed; retry setup after fixing the reported storage problem.

## Testing

The test suite runs offline and needs no Clio account: it substitutes fixture responses for every Clio API call, uses temporary local credential storage and refuses outbound network connections. It covers each tool's requests and responses, list limits and sort orders, error handling, retries and request deadlines, credential storage and rotation, document file and transfer safety, the OAuth setup flow, the stdio server, and the Streamable HTTP transport including the 2026-07-28 wire format, Host and Origin checks and stateless requests.

```bash
uv sync --locked
uv run --locked pytest -q
```

CI runs the suite on every push and pull request to `main`.

The manual smoke scripts in `tests/` require your own Clio account and are outside the offline test suite.

## License

MIT. See [LICENSE](LICENSE).

---

Built and maintained by [Rosen Advertising](https://rosenadvertising.com/).<br>
Ask about hosting with [DataLink](https://rosenadvertising.com/datalink/?utm_source=github&utm_medium=readme-footer&utm_campaign=clio-mcp).
