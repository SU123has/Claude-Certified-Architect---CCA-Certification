# Scenario 1 — Customer Support Resolution Agent

**Capstone:** [C2](../../09-capstones/c2-support-agent/)
**Domains tested:** D1 (loop control, hooks) · D2 (structured errors) · D5 (case facts, escalation)

## Architecture

```mermaid
flowchart TD
    User[User inquiry] --> CaseFacts[[Immutable case-facts block<br/>name • account_id • order_id • amounts]]
    CaseFacts --> Loop{Agent loop}
    Loop -->|stop_reason=tool_use| Tool[Tool call]
    Tool --> Hook[PostToolUse hook<br/>refund cap • blast radius]
    Hook -->|allow| Exec[Execute handler]
    Hook -->|deny| Escalate[Escalate to human]
    Exec -->|structured result<br/>or structured error| Loop
    Loop -->|stop_reason=end_turn| Resolve[Resolved]
    Loop -->|policy_gap • capability_limit<br/>user_requested • threshold| Escalate
```

## Key architectural decisions

| Decision | ✅ Correct | ❌ Anti-pattern |
|---|---|---|
| Loop termination | Check `stop_reason` (`tool_use` continues, `end_turn` stops) | Parsing assistant text for "done" / "complete" |
| Refund cap enforcement | `PostToolUse` hook intercepts tool calls programmatically | "Never refund > $500" in system prompt |
| Escalation triggers | Explicit user request, policy gap, capability limit, threshold | Sentiment-based ("customer sounds angry") |
| Customer details | Immutable case-facts block at top of context | Progressive summarization after N turns |
| Tool errors | Typed: `customer_not_found`, `policy_exceeded`, `no_matches` | Generic `"Operation failed"` |
