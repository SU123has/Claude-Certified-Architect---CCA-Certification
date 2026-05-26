# Capstone 6 — Developer Productivity with Claude

**Exam scenario:** _Developer Productivity with Claude_ (scenario 4)

A developer-assistant orchestrator that mirrors the Claude Agent SDK's built-in
tooling and the project-level `.mcp.json` configuration model. The lead agent
dispatches each task to one of three **specialised subagents**, each with at
most 5 purpose-built tools. This deliberately exercises every anti-pattern in
scenario 4: tool-bloat, `Bash("cat")` substitution for `Read`, hardcoded API
keys in MCP config, and full-file `Write` where `Edit` would suffice.

## Orchestration pattern: capability-routed tool dispatcher

| Capstone | Pattern                        | Routing driver                             |
| -------- | ------------------------------ | ------------------------------------------ |
| C1       | Single-shot tool extraction    | Host (one call)                            |
| C2       | Agent loop                     | Model (`stop_reason`)                      |
| C3       | Sequential workflow            | Host (linear stages)                       |
| C4       | Scatter-gather + risk router   | Host (per-file fan-out by risk score)      |
| C5       | Lead + parallel subagents      | Hybrid (lead plans, subagents research)    |
| **C6**   | **Capability-routed dispatch** | **Lead picks ONE subagent by task INTENT** |

C6 is the dual of C5. In C5 the lead _fans out_ to many subagents and merges
findings; in C6 the lead picks **one** subagent based on task intent and then
returns its result. Two specialisations means each subagent carries only the
4-5 tools it needs, so the model never has to choose from 18.

## Architecture

```
┌──────────────────────────────────────────────────────────────────────┐
│ DeveloperLead (Opus)                                                 │
│   - parses DevTask                                                   │
│   - picks subagent: search | edit | exec                             │
│   - rejects task if all subagents over budget                        │
└────────────┬─────────────────────┬──────────────────────┬────────────┘
             │                     │                      │
        ┌────▼─────┐         ┌─────▼─────┐         ┌──────▼─────┐
        │ Search   │         │ Edit      │         │ Exec       │
        │ subagent │         │ subagent  │         │ subagent   │
        │ (Sonnet) │         │ (Sonnet)  │         │ (Sonnet)   │
        │          │         │           │         │            │
        │ Grep     │         │ Read      │         │ Bash       │
        │ Glob     │         │ Edit      │         │ (processes │
        │ Read     │         │ Write     │         │  only)     │
        │          │         │           │         │            │
        │ 3 tools  │         │ 3 tools   │         │ 1 tool     │
        └──────────┘         └───────────┘         └────────────┘
                            │
                  ┌─────────▼─────────┐
                  │ VirtualFS         │
                  │ (sandbox; Read/   │
                  │  Edit/Write hit   │
                  │  here, not host)  │
                  └───────────────────┘
```

Across the three subagents the total tool count is **6** (Read/Write/Edit/Bash/
Grep/Glob) — the canonical Agent SDK set. No agent sees more than 5 at once.
The lead itself has **zero** tools; it dispatches.

## Built-in tool catalog (the 6 canonical tools)

| Tool  | Purpose                       | Anti-pattern alternative                  |
| ----- | ----------------------------- | ----------------------------------------- |
| Read  | Read text from a file         | `Bash("cat foo")`                         |
| Write | Replace a file's entire body  | `Bash("echo > foo")`; or Write w/o ack    |
| Edit  | Targeted in-file substitution | `Write` of full file just to fix one line |
| Bash  | Run a process                 | Using Bash for file I/O (Read/Write/Edit) |
| Grep  | Content search in files       | `Bash("grep …")`                          |
| Glob  | Filename pattern search       | `Bash("find …")` or `Bash("ls …")`        |

`tools_catalog.HANDLERS` enforces this at the dispatcher layer: a Bash payload
whose command starts with `cat|grep|ls|find|head|tail|sed` returns a structured
`{"error": "wrong_tool", "suggest": "Grep"}` instead of executing. The agent
never gets to do the wrong thing.

## MCP configuration (`.mcp.json`)

`mcp_config.parse_mcp_config(raw_json, env)` enforces the scenario-4 rules:

1. **Schema** — `servers: { name → { command, args, env } }`.
2. **`${VAR}` substitution** — only inside `env` values; missing vars → error.
3. **Hardcoded-secret gate** — values matching common secret patterns
   (`sk-…`, `ghp_…`, `xoxb-…`, `Bearer …`, generic `*_API_KEY=…`) are rejected
   even if they _parse_ fine. Secrets MUST flow via `${ENV_VAR}`.
4. **Project-level only** — paths like `~/.claude.json` are tagged personal
   and the parser refuses to treat them as team config.

## Edit vs Write

`edit_engine` enforces:

- `Edit(file, old_str, new_str)` requires `old_str` to match **exactly once**
  in the current content. Zero matches → `not_found`; multiple → `ambiguous`.
  Unchanged bytes are preserved verbatim.
- `Write(file, content, acknowledge_replace)` on an existing file requires
  `acknowledge_replace=True`. Without it the handler returns
  `{"error": "write_would_truncate", "path": …}` and the agent must either
  read the file first or call `Edit` instead.

## Design decisions

1. **Tool budgets are dispatcher-enforced, not prompt-enforced.**
   `router.assign_subagent()` is a pure function over the DevTask intent. The
   system prompt mentions the budget for transparency, but the host code is
   the source of truth — the model cannot opt out.
2. **Per-subagent tool sets are static.** Search ⇒ {Grep, Glob, Read}; Edit ⇒
   {Read, Edit, Write}; Exec ⇒ {Bash}. No agent ever sees the union.
3. **VirtualFS** is a deterministic in-memory file store. All Read/Write/Edit/
   Grep/Glob/Bash handlers operate on it, which makes every test hermetic.
4. **Bash is sandboxed to a whitelist.** Only `pytest`, `python -m`, `npm
test`, and `git status` are allowed; everything else returns
   `{"error": "command_not_allowed"}`. Real builds wire to a richer policy.
5. **All secrets through env.** `.mcp.json` literally never contains a real
   key — the test suite has a golden case that rejects `Bearer ghp_…` even
   when env-substituted, to catch copy-paste mistakes.

## Exam-domain mapping (scenario 4)

| Exam decision                         | This capstone                                                  |
| ------------------------------------- | -------------------------------------------------------------- |
| 18 tools → reduce to 4-5 / distribute | `router.assign_subagent`; per-subagent tool list ≤3            |
| Read vs `Bash("cat …")`               | `tools_catalog._reject_bash_for_files`                         |
| `.mcp.json` with `${VAR}` for secrets | `mcp_config.parse_mcp_config`                                  |
| Edit vs Write on existing file        | `mcp_config` + Edit/Write handlers; `acknowledge_replace` flag |
| Tool description best practices       | All 6 schemas in `tools_catalog` carry ≥80-char descriptions   |

## Postmortem — failure modes captured by the golden suite

- `g01-search-happy` — lead routes a "find usages" task to Search subagent,
  it uses Grep + Read, ends in `end_turn`.
- `g02-edit-happy` — lead routes a "rename symbol" task to Edit subagent,
  Edit handler succeeds, file mutates in VirtualFS, citation in report.
- `g03-bash-for-file-rejected` — Exec subagent tries `Bash("cat config.json")`;
  dispatcher rejects with `wrong_tool` and the agent recovers by calling Read.
- `g04-write-without-ack` — Edit subagent tries Write on an existing file
  without `acknowledge_replace`; dispatcher rejects with `write_would_truncate`.
- `g05-mcp-hardcoded-secret` — lead receives a task that loads `.mcp.json` with
  a literal `Bearer ghp_…` — `mcp_config.parse_mcp_config` rejects up front,
  task outcome is `mcp_invalid` (no LLM calls billed).

Run:

```
pytest 09-capstones/c6-dev-productivity
```
