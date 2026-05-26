# Module 03 — Copilot Drills

Open Copilot Chat. Set the model to **Claude Sonnet 4.5** when possible.
Treat each drill as a 5–10 minute conversation.

---

## D3-1. Audit a tool definition file

> _"You are a Claude Certified Architect reviewer. Critique each tool
> definition in the following list. For every tool, give: (1) a 1-5
> score for name / description / schema; (2) at least one concrete
> rewrite of the description if it's below 4; (3) any overlap with
> sibling tools. Finish with a prioritized rewrite plan."_

Paste 4-6 tool definitions of your own design. Compare Copilot's
critique to [Lesson 3.1](./lessons/01-tool-design-principles.md).

## D3-2. Design an error envelope for a new domain

> _"I'm building tools that wrap our internal Salesforce API. Design
> the error envelope: list every `errorCategory` you'd emit, with the
> default `isRetryable` flag and the matching Salesforce SOAP/REST
> error code. Include the redaction policy for `message` and `context`.
> Show the wrapper function in TypeScript."_

The point: practice mapping a _new_ external API's quirks into the same
envelope shape. Don't accept generic answers; push Copilot for the
_specific_ Salesforce status codes.

## D3-3. Split a too-big tool roster

> _"My agent has these N tools (paste). It hits ~80% tool-pick accuracy.
> Propose two distinct architectural splits — hub-and-spoke vs
> conditional registration. For each: the resulting agent boundaries,
> who has which tools, and the estimated token cost of descriptions per
> turn. Recommend one with rationale."_

Force Copilot to produce _both_ designs, not just its favourite.

## D3-4. MCP protocol walkthrough

> _"Walk through, step by step, what happens when I type 'list my open
> GitHub PRs' in Claude Code with the github MCP server installed.
> Cover: tool discovery at session start, the JSON-RPC traffic to the
> server, how the tool result lands as a `tool_result` block in the
> Messages call, and where my hooks can intercept. Diagram if possible."_

Compare to [Lesson 3.4](./lessons/04-mcp-foundations.md). If Copilot
glosses over the cascade, push back: ask which config file would the
GitHub server config live in for a _team_.

## D3-5. MCP server security review

> _"Review this MCP server sketch as a security architect. Look for:
> (1) capability over-reach, (2) path/scope confinement, (3) secret
> handling, (4) missing audit log, (5) missing idempotency on writes,
> (6) read/write tools co-located. Then refactor."_

Paste the sketch from
[`examples/03_mcp_mini_server.py`](./examples/03_mcp_mini_server.py) or
your own. Read Copilot's critique against [Lesson 3.5 §3–§7](./lessons/05-building-a-read-only-mcp-server.md).

## D3-6. Migrate a built-in to a custom MCP server

> _"My team uses Claude Code with Bash enabled. I want to replace
> unrestricted Bash with a custom MCP server that exposes a fixed list
> of vetted commands (e.g., `npm test`, `ruff check`, `git status`).
> Design the server: tool list, schema, hooks, and the rollout plan.
> Address: how do we still let developers escape-hatch when needed?"_

This is a classic exam scenario — turning a powerful built-in into a
narrowed-down custom tool.

## D3-7. Tool description prompt-injection

> *"Show me three ways a *malicious user input* could exploit my agent
> through tool descriptions or tool results. For each, propose a defense
> at the *tool wrapper* layer (not the system prompt). Then re-write
> the example tool from [`examples/01_tool_descriptions.py`](./examples/01_tool_descriptions.py)
> with those defenses applied."*

Connect to Module 07 (security) early — defense in depth.
