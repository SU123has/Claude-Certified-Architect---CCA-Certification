# Scenario 4 — Developer Productivity with Claude

**Capstone:** [C6](../../09-capstones/c6-dev-productivity/)
**Domains tested:** D2 (tool distribution, built-in tools, MCP config) heavy

## Architecture

```mermaid
flowchart TD
    Task[Dev task<br/>+ intent] --> Lead[DeveloperLead<br/>0 tools]
    Lead -->|intent=search| Search[Search subagent<br/>3 tools]
    Lead -->|intent=edit| Edit[Edit subagent<br/>3 tools]
    Lead -->|intent=exec| Exec[Exec subagent<br/>1 tool]

    Search --> Grep[Grep]
    Search --> Glob[Glob]
    Search --> Read1[Read]

    Edit --> Read2[Read]
    Edit --> EditT[Edit]
    Edit --> Write[Write]

    Exec --> Bash[Bash<br/>whitelisted commands]

    Bash -.->|cat/grep/ls/find| Reject[wrong_tool error<br/>suggest: Read/Grep/Glob]
    Write -.->|existing file no ack| Reject

    MCP[(.mcp.json<br/>$VAR substitution)] -.-> Lead
    MCP -.->|hardcoded secret| MCPReject[mcp_invalid]
```

## Key architectural decisions

| Decision | ✅ Correct | ❌ Anti-pattern |
|---|---|---|
| Agent has 18 tools, picks wrong one | Distribute to 4–5 per agent across specialised subagents | Make descriptions longer / switch to bigger model |
| Reading a config file | `Read` tool (purpose-built) | `Bash("cat config.json")` |
| Project MCP config | `.mcp.json` with `${ENV_VAR}` for secrets, version-controlled | `~/.claude.json` (personal); or hardcoded keys |
| Modifying one line | `Edit(file, old_str, new_str)` — preserves untouched bytes | `Write` (replaces entire file → loses content) |
| Tool descriptions | Concrete: inputs, units, edge cases, examples | Vague: "gets some data" |

## The 6 canonical built-in tools

| Tool | Purpose | Anti-pattern alternative |
|---|---|---|
| Read | Read file contents | `Bash("cat …")` |
| Write | Replace entire file (requires ack) | `Bash("echo > …")` |
| Edit | Targeted in-file substitution | `Write` of full file for one-line change |
| Bash | Run a process (whitelist) | Using Bash for file I/O |
| Grep | Content search | `Bash("grep …")` |
| Glob | Filename pattern search | `Bash("find …")` / `Bash("ls …")` |
