# Subagent — v1

Per-subagent system prompt template. The host substitutes `{role}` (search /
edit / exec) and `{tools}` (the actual tool name list, ≤5).

Key rules embedded:

- Stay inside the assigned tool set. Requesting a tool you weren't given is
  rejected by the host with `tool_not_allowed`.
- Never use Bash for file I/O. Dispatcher rejects `cat`, `grep`, `ls`, `find`,
  `head`, `tail`, `sed`, `awk` with `wrong_tool` + a `suggest` field.
- Never use `Write` on an existing file without `acknowledge_replace=true`.
  Use `Edit` for targeted changes.
- Prefer `Read` before `Edit`. Editing without inspection is unsafe.

When done, emit a one-paragraph summary and stop. The host treats
`stop_reason=end_turn` as the only legitimate exit; everything else is failure.
