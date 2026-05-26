# Scenario 2 — Code Generation with Claude Code

**Capstone:** [C3](../../09-capstones/c3-codegen-workflow/)
**Domains tested:** D3 (CLAUDE.md, plan mode, skills) · D4 (explicit criteria, TDD)

## Architecture

```mermaid
flowchart TD
    Task[Coding task] --> Classify{Complexity classifier}
    Classify -->|multi-file<br/>architectural| Planner[Planner stage<br/>plan mode]
    Classify -->|simple<br/>single-file| Direct[Direct execution]

    Planner --> Tester1[Tester<br/>write failing test]
    Tester1 --> Implementer1[Implementer<br/>make test pass]
    Implementer1 --> Reviewer1[Reviewer]
    Reviewer1 -->|approve| Done[Done]
    Reviewer1 -->|revise w/ feedback| Implementer1

    Direct --> Implementer2[Implementer]
    Implementer2 --> Tester2[Tester]
    Tester2 --> Reviewer2[Reviewer]
    Reviewer2 -->|approve| Done
    Reviewer2 -->|revise| Implementer2

    Standards[(.claude/CLAUDE.md<br/>team standards<br/>version-controlled)] -.-> Planner
    Standards -.-> Implementer1
    Standards -.-> Implementer2
```

## Key architectural decisions

| Decision | ✅ Correct | ❌ Anti-pattern |
|---|---|---|
| Team coding standards | `.claude/CLAUDE.md` (project, version-controlled) | `~/.claude/CLAUDE.md` (user-scope, personal) |
| Mode selection | Plan for multi-file architectural; direct for simple fixes | Always plan mode (or never plan mode) |
| Complex refactor isolation | Skill with `context: fork` + `allowed-tools` | Slash command in main session |
| Refinement loop | TDD: failing test → implement → verify → refine | "Make it better" with no measurable criteria |
| Reviewer criteria | Explicit: "address every feedback item" | Vague: "polish the code" |
