# Module 03 — Cheatsheet

## Verb prefixes (tool naming)

| Verb        | Meaning                                   |
| ----------- | ----------------------------------------- |
| `get_X`     | retrieve one X by primary key             |
| `list_X`    | retrieve many; paginated                  |
| `search_X`  | free-text / fuzzy; results not exhaustive |
| `create_X`  | side effect; needs idempotency key        |
| `update_X`  | side effect; mutate one                   |
| `delete_X`  | side effect; usually two-step             |
| `compute_X` | pure computation; no I/O                  |

## Tool-description scaffold (~50–120 words)

> What it does. **Use this when** … . **Do NOT use this for** … . **Returns** …

## Input-schema defaults

- Top-level `type: object`, `additionalProperties: false`.
- Every property has `description`.
- Strings: `minLength` / `maxLength` (or `enum`).
- Integers: `minimum` / `maximum`.
- Arrays: `maxItems`.
- ISO 8601 for dates; explicit currency + minor-unit for amounts.

## Error envelope

```jsonc
{
  "isError": true,
  "errorCategory": "rate_limited",
  "isRetryable": true,
  "retryAfterSeconds": 5,
  "message": "...",
  "context": { "request_id": "uuid" },
}
```

| Category               | `isRetryable` default  |
| ---------------------- | ---------------------- |
| `invalid_input`        | false                  |
| `not_found`            | false                  |
| `permission_denied`    | false                  |
| `rate_limited`         | true (use Retry-After) |
| `upstream_unavailable` | true                   |
| `timeout`              | true                   |
| `conflict`             | false                  |
| `validation_failed`    | false                  |
| `internal_error`       | true (bounded)         |

HTTP → category: 400→invalid_input · 401/403→permission_denied ·
404→not_found · 409→conflict · 422→validation_failed · 429→rate_limited ·
5xx/timeout/network→upstream_unavailable / timeout.

## Agent tool roster

- **≤ 4-5 tools per agent.** Above → split.
- **Read vs write** in different agents.
- **Destructive tools** → two-step confirmation token.
- Order tools: most-common first; describe boundaries explicitly.

## MCP — the protocol

- JSON-RPC 2.0 over **stdio** (local) or **SSE/HTTP** (remote).
- Methods: `initialize` → `tools/list` → `tools/call` → `shutdown`.
- Primitives: **tools** (focus), **resources**, **prompts**.
- Versioned handshake; capability negotiation.

## MCP config cascade (precedence low → high)

1. Built-ins (Read, Write, Edit, Bash, Grep, Glob, …)
2. `~/.claude.json` (user-global)
3. `.mcp.json` (project; team-shared, repo-tracked)
4. CLI / runtime flag (one-off override)

## Built-in tool quick guide

| Built-in | Use it for                                  | Avoid for                |
| -------- | ------------------------------------------- | ------------------------ |
| `Grep`   | locating candidates across a repo (ripgrep) | tiny, known-path lookups |
| `Read`   | reading specific files grep matched         | wholesale repo scans     |
| `Edit`   | precise in-place modifications              | new files                |
| `Write`  | creating new files                          | modifying existing       |
| `Bash`   | scripting; gated capability                 | unrestricted execution   |
| `Glob`   | pattern-matching file names                 | content search           |

## Custom MCP-server security checklist

- [ ] Whitelist tools; start read-only.
- [ ] `os.path.realpath` + `startswith(root)` path confinement.
- [ ] Secrets via env vars; rotate; never log. **No hardcoded keys, tokens, or
      DB URLs in the server file** — fails review on sight (OWASP A02 + A07).
- [ ] Same error envelope as in-API tools.
- [ ] Audit log every `tools/call` (request_id, tool, args-hash, outcome).
- [ ] Metrics: success / category counters; latency histograms.
- [ ] Pin server version in `.mcp.json`.
- [ ] Document scope + threat model in the server's README.

> **Anti-pattern callout —** Hardcoded secrets in an MCP server source file is
> the single most common security finding in code review. Fix: `os.environ[...]`
>
> - fail-fast on missing env var. Rotate keys on suspected leak.

## Frameworks vs build from scratch

When do you reach for LangChain / LangGraph / CrewAI / AutoGen vs write the
agentic loop yourself against the raw SDK?

| Use a framework when…                                 | Build from scratch when…                             |
| ----------------------------------------------------- | ---------------------------------------------------- |
| Prototyping; speed-to-first-demo dominates.           | Production system with non-trivial SLA / cost gates. |
| Pattern matches a built-in (ReAct, plan-and-execute). | Custom control flow (hooks, budgets, hub-spoke).     |
| Team unfamiliar with `stop_reason` / tool-use loop.   | Team needs deterministic enforcement & full trace.   |
| Glue code dominates over agent logic.                 | Token cost / latency tail / observability matter.    |
| You don't need to inspect every prompt sent.          | You must audit / cache / redact prompts.             |

**Anthropic's recommendation (Dec 2024):** start by calling the API directly
with a tight loop; reach for a framework only when you've outgrown the
hand-rolled version. Frameworks add layers of abstraction that obscure what
the model actually sees — and what the model sees is what you debug.

> **CS adjacency —** Classic _build vs buy_: frameworks are libraries with
> opinionated control flow. Pay the abstraction tax only when its shape
> matches your problem shape.

## Patterns to remember

- **Mode-selector tool**: one tool with `kind` enum > 5 separate tools.
- **Conditional registration**: surface `delete_*` only when caller is admin.
- **Two-step destructive**: `request_delete_x` → `delete_x(token)`.
- **Idempotency keys**: `(key → outcome)` for ≥ 24h; same outcome on dup.
- **Grep-then-Edit**: never `Read` the whole repo.
