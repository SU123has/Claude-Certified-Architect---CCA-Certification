# Module 03 Exercises — Reference Answers

These mirror the mini-exercises at the bottom of each lesson. Try first; peek
second.

---

## E3.1 — Tool description audit {#e31}

(From [Lesson 3.1 §9](../lessons/01-tool-design-principles.md#9-mini-exercise).)

1. `{"name":"db","description":"queries the db",...}`
   - **Name** is non-descriptive; no verb prefix; bypasses any naming
     convention. Rewrite: `run_sql_readonly` (if SQL) or split into
     `search_invoices` / `get_invoice` per intent.
   - **Description** is too short, gives no scope, doesn't state what _not_
     to use it for, and doesn't describe return shape.
   - **Schema** unknown but presumably accepts free SQL → injection risk.
     Prefer high-level intents.

2. `send_email` (no idempotency key, no max recipients)
   - **Side-effecting tool without idempotency key** — duplicate calls send
     duplicate mail. Add `idempotency_key` (required) and
     `recipients: {type: array, maxItems: 5}`.
   - **Two-step pattern** preferred: `draft_email` → `send_email`.

3. `compute` with `params: object, additionalProperties: true`
   - **Kitchen-sink arg.** The model will fill it with anything. Replace
     with explicit fields per computation, OR split into multiple `compute_*`
     tools.

4. `resolve_date(phrase: string)`
   - Doing relative-date resolution as a tool is fine **if** scoped: limit
     `phrase` to a documented vocabulary (`enum`: "today", "yesterday",
     "last_week", …) **or** accept any phrase but require the model to pass
     the resolution back as ISO 8601 before any downstream tool uses it.
   - Don't let downstream tools accept fuzzy dates; normalize at the boundary.

---

## E3.2 — Failure-mode classification {#e32}

(From [Lesson 3.2 §10](../lessons/02-structured-errors-and-retryability.md#10-mini-exercise).)

| #   | Scenario                                        | Category               | isRetryable |
| --- | ----------------------------------------------- | ---------------------- | ----------- |
| 1   | `limit=10_000_000`                              | `invalid_input`        | false       |
| 2   | Upstream search returns 503                     | `upstream_unavailable` | true        |
| 3   | User's API token revoked                        | `permission_denied`    | false       |
| 4   | Invoice `INV-9999` doesn't exist                | `not_found`            | false       |
| 5   | Duplicate idempotency key, different line items | `conflict`             | false       |
| 6   | DB query took 60s and was killed                | `timeout`              | true        |

Rationales:

- **1** is a schema/bound violation — retry with the _same_ args fails identically.
- **5** indicates the caller is reusing a key but with new payload; this is a
  semantic conflict, not a transient one. Return the original outcome's
  `request_id` in `context` to help debugging.
- **6** is retryable but the next attempt should likely shrink the query
  (`message` should suggest "narrow the query"). The harness retries; the
  model adapts.

---

## E3.3 — Agent splitting {#e33}

(From [Lesson 3.3 §9](../lessons/03-tool-distribution.md#9-mini-exercise).)

1. **Customer support, 9 tools.** Split:
   - **Read agent (Haiku):** `search_kb`, `get_order`, `list_orders`,
     `get_account`.
   - **Action agent (Sonnet, gated by user identity):** `request_refund`,
     `cancel_order`, `send_email`, `log_complaint`.
   - **Always available:** `escalate_to_human`.
   - Use hub-and-spoke with a coordinator.

2. **Data-analyst, 4 tools.** Keep together. 4 is fine.

3. **Coding agent, 11 tools.** Split into:
   - **Read/search:** `read_file`, `grep`, `glob`, `web_search`, `git_status`.
   - **Edit:** `edit_file`, `write_file` (note: bias toward `edit_file`).
   - **Execute:** `bash`, `run_tests`.
   - **Publish:** `git_commit`, `git_push` (two-step; `push` requires recent
     successful tests).

4. **Ops bot, 6 tools.** Split read vs write:
   - **Read:** `tail_logs`, `dump_metrics`.
   - **Mitigate:** `restart_service`, `scale_replicas`, `disable_endpoint`
     (each requires a confirmation token).
   - **Page:** `page_oncall` (always available, idempotent on the page ID).

---

## E3.4 — Configuration cascade {#e34}

(From [Lesson 3.4 §9](../lessons/04-mcp-foundations.md#9-mini-exercise).)

| #   | Rule                                          | Layer                                                                                  |
| --- | --------------------------------------------- | -------------------------------------------------------------------------------------- |
| 1   | Always enable GitHub server for this repo     | `.mcp.json` (project)                                                                  |
| 2   | Disable `Bash` by default; enable per session | `~/.claude.json` (user) — or per-session CLI flag                                      |
| 3   | Personal Notion token everywhere              | `~/.claude.json` (user)                                                                |
| 4   | One-off Profiler server for one run           | CLI flag                                                                               |
| 5   | Default `Edit` to require diff preview        | `.mcp.json` or user (team-wide → project; personal → user). Implementation via a hook. |

Reasoning: **team-shared** lives in the repo (so reviewers see the change);
**personal** lives in user-global; **one-shot** lives on the CLI.

---

## E3.5 — Wiki MCP server design {#e35}

(From [Lesson 3.5 §10](../lessons/05-building-a-read-only-mcp-server.md#10-mini-exercise).)

A solid answer looks like this. (Variations are fine if rationale is sound.)

**Tools (5 read-only):**

1. `wiki_search` — full-text search across configured wiki spaces. Returns
   page summaries (title, space, last-modified, snippet). Max 20 results.
2. `wiki_get_page` — fetch one page by ID; returns markdown body + metadata.
3. `wiki_list_recent_changes` — feed of recent edits, paginated. Useful for
   "what did the team change this week" agents.
4. `wiki_get_attachments` — list attachments on a page; metadata only (no
   binary bytes via this tool).
5. `wiki_resolve_link` — resolve a `[[wiki-link]]` to a page ID.

(Notice: no `wiki_edit_page`. Writes go to a _separate_ server gated by
auth.)

**Env vars:** `WIKI_API_TOKEN` (rotated), `WIKI_API_BASE_URL`.

**Scoping:** `WIKI_ALLOWED_SPACES=ENG,DOCS` — server refuses page IDs from
spaces not in this whitelist. Path confinement equivalent.

**Error envelope:** see [Lesson 3.2](../lessons/02-structured-errors-and-retryability.md#3-a-canonical-error-taxonomy)
taxonomy verbatim, plus:

- `invalid_input` (false) — bad page ID format, unknown space.
- `not_found` (false) — page doesn't exist.
- `permission_denied` (false) — space not in `WIKI_ALLOWED_SPACES`.
- `rate_limited` (true, `retryAfter` from `Retry-After` header).
- `upstream_unavailable` (true).
- `timeout` (true).

**Host hooks:**

1. **Pre-call audit hook** — log every `wiki_*` call with caller identity
   (the human user behind Claude Code), tool name, args-hash. Required for
   SOC2.
2. **Response-redaction hook** — strip page bodies that match a regex for
   credentials/PII before they reach the model context. Defense-in-depth.
