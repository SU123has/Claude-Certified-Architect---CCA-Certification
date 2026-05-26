# Module 03 — Tool Use & MCP Integration

**Exam domain:** 2 (~20%). **Quizzes:** Q4, Q5. **CS/SWE companion:** CS4, CS5.

## Why this module

A Claude agent is only as good as its tools. Domain 2 tests _how_ you describe
tools, distribute them, surface errors, and integrate via the Model Context
Protocol. This is also where exam scenarios meet real distributed-systems
design: API contracts, error taxonomies, capability-based security.

## Lessons

| #   | Title                                                                  | Real-world hook                                     | CS/SWE Adjacency                                   |
| --- | ---------------------------------------------------------------------- | --------------------------------------------------- | -------------------------------------------------- |
| 3.1 | Tool design principles & description best practices                    | Why "search_db" is a bad name                       | API design; naming; least-astonishment             |
| 3.2 | Input formats, examples, edge cases                                    | Handling "last quarter" vs ISO dates                | Robustness principle; canonical forms              |
| 3.3 | Structured error responses (`isError`, `errorCategory`, `isRetryable`) | Retryable HTTP wrapper                              | Error taxonomies; gRPC status codes                |
| 3.4 | Tool distribution — ≤4–5 tools per agent                               | Splitting "swiss-army" agent into focused subagents | Single Responsibility; cognitive load on selectors |
| 3.5 | MCP — what & why                                                       | Connecting Claude to Jira / GitHub / S3             | Plugin architectures; LSP analogy                  |
| 3.6 | `.mcp.json` (project) vs `~/.claude.json` (user)                       | Team rules vs personal preferences                  | Configuration cascades; precedence rules           |
| 3.7 | Built-in tools: Read, Write, Edit, Bash, Grep, Glob                    | Grep vs Read for code search                        | Indexed vs sequential search; Big-O of grep        |
| 3.8 | Building a custom MCP server (read-only)                               | Exposing an internal API to Claude Code             | JSON-RPC; capability-based security; sandboxing    |

## CS/SWE Companion (CS4 · CS5)

REST vs RPC vs GraphQL, idempotency, error taxonomies, JSON-RPC/gRPC/SSE,
capability-based security, sandboxing, plugin architectures.

## Copilot Drills

Paste real MCP server configs into Copilot Chat and ask Claude to (a) critique
your tool descriptions, (b) propose a structured error schema. Compare with
the reference critique in `copilot-drills.md`.

## Quizzes

- **Q4** after L3.4 — tool design & errors.
- **Q5** after L3.8 — MCP & built-ins.
