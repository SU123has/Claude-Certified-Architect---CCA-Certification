# Lesson 3.4 — MCP Foundations: Protocol, Config Cascade, Built-ins

> **Time:** ~40 min · **Covers:** sub-lessons 3.5 + 3.6 + 3.7.
>
> The Model Context Protocol (MCP) is how Claude (especially Claude Code)
> talks to **tools that live outside the API request**. Once you grok
> it, the rest of the ecosystem (`.mcp.json`, server registries, custom
> servers) falls out naturally.

---

## 1. What MCP is

**MCP** (Model Context Protocol) is an open protocol, published by
Anthropic, for connecting an LLM "host" (e.g., Claude Code, Claude
Desktop) to a **server** that exposes one or more **tools**,
**resources**, or **prompts**. Servers run as separate processes; the
host launches and talks to them over JSON-RPC (typically via stdio, or
SSE for remote ones).

Mental model: **MCP is to LLMs what LSP is to code editors.**

- LSP (Language Server Protocol): an editor talks to a per-language
  server (Pyright, rust-analyzer, …) over a standardized JSON-RPC
  protocol. Adding "Rust support" to VS Code is a matter of installing
  one server; the editor's UI didn't change.
- MCP: an LLM host talks to per-domain servers (GitHub, Jira,
  filesystem, S3, your-internal-API) over a standardized protocol.
  Adding "GitHub" is installing the GitHub MCP server in your config.

> **CS adjacency — plugin architectures.** Stable host + swappable
> servers + versioned protocol. The economic value is decoupling: vendors
> ship servers, hosts ship orchestration, users compose freely.

---

## 2. The three MCP primitives

| Primitive    | What it is                                                      | Example                                  |
| ------------ | --------------------------------------------------------------- | ---------------------------------------- |
| **Tool**     | An action the model can invoke (function call).                 | `github.create_issue`, `fs.read_file`    |
| **Resource** | A piece of read-only context the host can pull in.              | `file:///etc/hosts`, `notion://page/...` |
| **Prompt**   | A reusable, parameterizable prompt template the server defines. | `"PR review for {repo}"`                 |

For the CCA exam, **tools are the workhorse**; understand resources at
a conceptual level; prompts are nice-to-have.

### 2.1 Tools (the focus)

A server advertises a list of tools. Each has a JSON-Schema input,
exactly like the in-API `tools=[…]` you've seen. The host (Claude Code,
etc.) merges the server's tools into the model's `tools` array on each
Messages call. From the model's point of view it's **just another tool**.

### 2.2 Resources

A resource is a URI-addressable read-only blob: file content, a wiki
page, the output of a database query. The host decides which resources
to surface (often via UI), and pulls them into context. The model can
_reference_ them but doesn't invoke them like tools.

### 2.3 Prompts

Server-published prompt templates the host can present in a slash-menu
or palette. Cleaner version of "best practice" prompts shared across a
team.

---

## 3. The protocol shape (JSON-RPC, briefly)

MCP is **JSON-RPC 2.0** over stdio or SSE. The host sends a request;
the server replies; both can also send notifications.

```jsonc
// Host → Server: list available tools
{"jsonrpc":"2.0","id":1,"method":"tools/list"}

// Server → Host: response
{"jsonrpc":"2.0","id":1,"result":{
  "tools":[
    {"name":"create_issue","description":"...","inputSchema":{...}},
    {"name":"comment_pr","description":"...","inputSchema":{...}}
  ]}}

// Host → Server: invoke
{"jsonrpc":"2.0","id":2,"method":"tools/call",
 "params":{"name":"create_issue","arguments":{...}}}

// Server → Host: result (or error envelope)
{"jsonrpc":"2.0","id":2,"result":{
  "isError":false,"content":[{"type":"text","text":"#1234 created"}]}}
```

Three things to internalize:

- **stdio** is the default transport for _local_ servers (the host
  spawns the process; talks over pipes). Simple; fast; no network
  surface.
- **SSE / HTTP** is used for _remote_ servers (a hosted MCP, e.g., a
  team-wide service).
- The protocol is **versioned**; capabilities are negotiated at
  handshake. Old hosts + new servers (and vice-versa) gracefully
  degrade.

> **CS adjacency — JSON-RPC vs gRPC vs REST.** JSON-RPC is the
> simplest of the three; it's the right protocol for a _plug-in_
> ecosystem where many small servers come and go. gRPC would be
> overkill; REST is too verbose for tool-call payloads. See
> [`../11-cs-system-design/lessons/cs04-systems-and-distribution/01-rest-vs-rpc-vs-graphql.md`](../../11-cs-system-design/lessons/cs04-systems-and-distribution/01-rest-vs-rpc-vs-graphql.md).

---

## 4. Configuration cascade

The host (e.g., Claude Code) reads MCP configuration from multiple
files, in a documented precedence order. Conceptually:

```
1. Built-ins                        (always available; can be disabled)
2. ~/.claude.json    (user-global)  — your personal preferences
3. .mcp.json         (project)      — checked into the repo
4. CLI / runtime flags                — one-off overrides
```

Higher-numbered layers **override** lower ones (CLI > project > user >
built-ins). The cascade is just like:

- `git config --system` → `--global` → `--local` (closer scope wins).
- `~/.bashrc` → `./venv` activation.
- CSS specificity.

### 4.1 Project (`.mcp.json`) — team rules

Checked into the repo. Defines servers everyone on the team should have.
Should be **deterministic** (no machine-specific paths; use env vars).

```jsonc
{
  "mcpServers": {
    "github": {
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-github"],
      "env": { "GITHUB_TOKEN": "${env:GITHUB_TOKEN}" },
    },
    "fs-readonly": {
      "command": "npx",
      "args": [
        "-y",
        "@modelcontextprotocol/server-filesystem",
        "${workspaceFolder}/docs",
      ],
    },
  },
}
```

### 4.2 User (`~/.claude.json`) — personal additions

```jsonc
{
  "mcpServers": {
    "notion": {
      "command": "node",
      "args": ["/Users/me/.local/share/mcp/notion/server.js"],
      "env": { "NOTION_TOKEN": "${env:NOTION_TOKEN}" },
    },
  },
}
```

Personal tools, machine-specific paths. **Never** check secrets in.

### 4.3 Built-ins (described below) — always there

`Read`, `Write`, `Edit`, `Bash`, `Grep`, `Glob`, and a handful more.
Disabled selectively (`"disabledTools": ["Bash"]`) when you want a
read-only session.

> **Exam pattern.** Questions about "where does this rule belong?" map
> to the cascade: team-shared → project; user-specific → user;
> override-just-now → CLI.

---

## 5. The built-in tools (Claude Code)

A typical Claude Code session ships with:

| Tool    | Purpose                                            | Big-O / cost notes                                |
| ------- | -------------------------------------------------- | ------------------------------------------------- |
| `Read`  | Read a file (path) into context                    | O(file size); careful with huge files             |
| `Write` | Create/overwrite a file                            | O(size); destructive                              |
| `Edit`  | Apply a precise string edit to a file              | O(file size) — but avoids re-uploading whole file |
| `Bash`  | Execute a shell command                            | O(command); high-risk; sandbox-controlled         |
| `Grep`  | Regex search across files; uses ripgrep            | O(total bytes) — but ripgrep is fast              |
| `Glob`  | File-name pattern match                            | O(directory entries)                              |
| (more)  | `WebFetch`, `WebSearch`, `Task`, `TodoWrite`, etc. | varies                                            |

### 5.1 Read vs Grep — the "Big-O of code search"

A common architect question: _to find where `X` is used, should the
agent `Read` each file or `Grep` the directory?_

- `Grep` is O(total bytes), but uses **ripgrep** (or equivalent),
  which is so fast it dominates for any non-trivial repo.
- `Read` then process each file = O(files × file_size) with **massive**
  token-cost overhead — the _agent_ now has to scan content that grep
  already filtered out.

Rule of thumb:

> **Use `Grep` to locate candidates. Use `Read` (or `Edit`) on the
> specific files that matched.** Almost never `Read` an entire repo.

This is **indexed/streaming search vs sequential read**, the same
trade-off in any system. Ripgrep is your free index.

### 5.2 `Edit` vs `Write`

Always prefer `Edit` for modifications to existing files:

- `Write` overwrites; one wrong character = lost work.
- `Edit` requires an exact `old_str` → `new_str` pair; failure to match
  is a typed error the model can recover from.
- `Edit` uses far fewer tokens (only the diff travels in/out).

`Write` is for _new_ files. That's it.

### 5.3 `Bash` — the dangerous one

Sandboxed by the host: Claude Code restricts paths, blocks destructive
patterns, or requires confirmation. Architecturally:

- Treat `Bash` as a _capability_ you grant carefully (Module 03 L3.5).
- Disable for sessions that don't need it.
- Audit-log every invocation.

---

## 6. Hooks (briefly)

Claude Code supports **hooks** — your scripts that run at specific
lifecycle points (before tool call, after tool call, on session start,
etc.). They're how you enforce policy _outside_ the model:

- "Block any `Bash` command containing `rm -rf` unless a `--confirm`
  flag is also given."
- "Format Python files with `ruff` after every `Edit`."
- "Log every tool call to an audit trail."

This is policy-as-code, parallel to but independent of the system prompt.
Hooks belong to Module 05 (Claude Code) in depth; for now know they
exist and are the canonical _deterministic_ policy layer.

---

## 7. Configuring an MCP server — checklist

Before adding a server to `.mcp.json`:

- [ ] Read the server's published tool list and descriptions.
- [ ] Decide which tools you actually want (whitelist or `disabledTools`).
- [ ] Identify side-effecting tools; require confirmation hooks for them.
- [ ] Confirm secrets come from env vars, never from the config file.
- [ ] If remote, confirm transport (SSE/HTTPS) and authentication.
- [ ] Run the server in an isolated path: only the dirs/scopes it needs.
- [ ] Update the repo's README to explain what it grants.

---

## 8. Security implications (preview)

Adding an MCP server is adding **capabilities** to the LLM. The threat
model: a prompt-injected user request could cause the model to call
_any_ registered tool. Defenses:

- **Least-privilege scopes.** `fs-readonly` server only sees `docs/`,
  not `/`.
- **Per-tool authorization hooks.** Bash + risky operations require
  human confirmation.
- **Audit logs.** Every tool call is logged with input/output.

We treat these in depth in Lesson 3.5 and Module 07 (security).

> **CS adjacency — capability-based security.** Each tool is a
> _capability_ held by the model. Don't add a capability unless the
> model _needs_ it for the current task. See
> [`../11-cs-system-design/lessons/cs05-capabilities-and-sandboxing/01-capability-based-security.md`](../../11-cs-system-design/lessons/cs05-capabilities-and-sandboxing/01-capability-based-security.md).

---

## 9. Mini-exercise

Decide which configuration layer each rule belongs in. Answers in
[`../exercises/README.md`](../exercises/README.md#e34).

1. "Always have the GitHub server enabled when working on this repo."
2. "Disable `Bash` by default; I'll enable per-session if needed."
3. "Use my personal Notion token to enable the Notion server everywhere."
4. "For this one debugging run, also enable the experimental `Profiler`
   server."
5. "Default `Edit` to require diff preview before applying."

---

## 10. Copilot drill

> _"Walk me through what happens, step-by-step, when I type a prompt in
> Claude Code and the agent decides to call a tool registered by the
> `github` MCP server. Cover: tool discovery, host→server JSON-RPC
> calls, the message envelope sent back to Claude, and where my hooks
> can intercept. Diagram if possible."_

---

## 11. Key takeaways

- MCP is JSON-RPC over stdio/SSE; **host ↔ server** like LSP for editors.
- Three primitives: **tools** (focus), **resources**, **prompts**.
- Config **cascade**: built-ins ← `~/.claude.json` ← `.mcp.json` ← CLI.
- Team rules → `.mcp.json`; personal → user file; temporary → CLI.
- Built-ins: prefer `Grep` then `Edit` over `Read`+`Write`.
- `Bash` is a capability — treat it like sudo.
- Adding a server = adding capabilities; use scopes + hooks + audit logs.

Next → [Lesson 3.5 — Building a custom (read-only) MCP server](./05-building-a-read-only-mcp-server.md)
