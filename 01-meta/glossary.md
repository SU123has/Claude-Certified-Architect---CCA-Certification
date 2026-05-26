# Glossary — Claude Certified Architect

Living document. Add terms as you encounter them.

| Term                               | Definition                                                                                                                                                                           |
| ---------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **Agentic loop**                   | The iterative cycle of `model → tool_use → tool_result → model → …` that ends when `stop_reason == "end_turn"`.                                                                      |
| **`stop_reason`**                  | Field in Anthropic API response indicating _why_ the model stopped. Values include `end_turn`, `tool_use`, `max_tokens`, `stop_sequence`. The canonical signal for loop termination. |
| **MCP**                            | Model Context Protocol — open standard for connecting LLMs to external tools/data sources.                                                                                           |
| **`.mcp.json`**                    | Project-scoped MCP server config (committed to repo).                                                                                                                                |
| **`~/.claude.json`**               | User-scoped MCP server config (personal).                                                                                                                                            |
| **CLAUDE.md**                      | Markdown instruction file Claude Code reads automatically. Has user/project/directory hierarchy.                                                                                     |
| **Slash command**                  | Reusable prompt template in `.claude/commands/`.                                                                                                                                     |
| **Skill**                          | Composable capability with `SKILL.md` frontmatter (`context: fork`, `allowed-tools`, `argument-hint`) in `.claude/skills/`.                                                          |
| **Hook**                           | Programmatic interceptor (e.g., `PostToolUse`) for _deterministic_ enforcement of business rules.                                                                                    |
| **`Task` tool**                    | Built-in tool used by a coordinator to spawn a subagent.                                                                                                                             |
| **`fork_session`**                 | Branch a session for parallel exploration without polluting the parent.                                                                                                              |
| **Plan mode**                      | Claude Code mode where Claude proposes a plan before executing — safer for risky changes.                                                                                            |
| **`-p` flag**                      | Non-interactive Claude Code execution, used in CI/CD.                                                                                                                                |
| **Message Batches API**            | Asynchronous batch endpoint, 50% cheaper, up to 24h SLA.                                                                                                                             |
| **`tool_use` (structured output)** | Forcing JSON-schema-compliant output by defining a tool the model must call.                                                                                                         |
| **`tool_choice`**                  | `"auto"` / `"any"` / `{"type":"tool","name":...}` — controls model's tool selection.                                                                                                 |
| **Validation-retry loop**          | If output fails schema validation, append the specific error and retry.                                                                                                              |
| **Multi-pass review**              | Per-file local pass + cross-file integration pass to avoid context-bias self-review.                                                                                                 |
| **"Lost in the middle"**           | Model attention degradation for info buried in the middle of long contexts.                                                                                                          |
| **`/compact`**                     | Claude Code command to compress conversation history.                                                                                                                                |
| **Provenance**                     | Mapping claims to their sources; distinguishes well-established vs contested facts.                                                                                                  |
| **Hub-and-spoke**                  | Coordinator + multiple isolated subagents; preferred over flat multi-agent for context isolation.                                                                                    |
| **Prompt caching**                 | Reuses prefix tokens to reduce cost & latency for repeated context.                                                                                                                  |
