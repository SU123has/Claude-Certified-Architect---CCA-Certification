# Scenario 5 — Claude Code for CI/CD

**Capstone:** [C4](../../09-capstones/c4-cicd-review/)
**Domains tested:** D3 (`-p` flag, batch API, session isolation) · D4 (structured output schemas)

## Architecture

```mermaid
flowchart TD
    PR[Pull request] --> Trigger{Trigger}
    Trigger -->|on push / PR| Sync[Synchronous review<br/>messages.create<br/>-p --output-format json]
    Trigger -->|nightly cron| Batch[Message Batches API<br/>50% cost · 24h SLA]

    Sync --> Triage[Triage stage<br/>Haiku · risk score]
    Triage --> LintRev[Lint Reviewer<br/>Sonnet · separate session]
    LintRev --> SecScan{Risk ≥ medium?}
    SecScan -->|yes| Security[Security scan<br/>Sonnet · separate session]
    SecScan -->|no| Gate
    Security --> Gate[Gate decision<br/>Opus · structured schema]

    Batch -.->|fan-in| BatchReport[BatchAuditReport<br/>cost_saved · per-PR reports]

    Gate --> Verdict{Approve / Block / Comment}
```

## Key architectural decisions

| Decision | ✅ Correct | ❌ Anti-pattern |
|---|---|---|
| Run Claude in CI | `-p` non-interactive + `--output-format json` for structured results | Interactive mode or piping commands via stdin |
| Review generated code | SEPARATE session for the reviewer (fresh context) | Same-session self-review (carries generator bias) |
| Nightly audit | Message Batches API (50% cheaper, 24h fine for non-urgent) | Synchronous (2× cost, no benefit for non-urgent) |
| Enforce review output shape | `--json-schema` / structured output validators | Regex parsing of free-text output |
| Multi-pass review | Generator → reviewer with schema enforcement | Single-pass and hope |
