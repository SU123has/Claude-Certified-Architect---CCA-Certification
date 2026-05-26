# C3 — Code Generation Team Workflow — Architecture

```mermaid
flowchart TD
    U[Feature request<br/>+ repo context]
    U --> P[PLAN<br/>Planner · opus-4<br/>structured Plan]
    P -->|Plan.steps[]| I[IMPLEMENT<br/>Implementer · sonnet-4-5<br/>FileChange[]]
    I --> R[REVIEW<br/>Reviewer · sonnet-4-5<br/>verdict + feedback]
    R -->|approved| T[TEST<br/>Tester · haiku-4<br/>TestReport]
    R -->|revise<br/>round &lt;= MAX| I
    R -->|revise<br/>round &gt; MAX| F[FAILED<br/>revision_budget_exceeded]
    T --> D[DONE<br/>WorkflowResult]

    subgraph guards
      G1[schemas.validate_plan]
      G2[schemas.validate_patch]
      G3[schemas.validate_verdict]
      G4[schemas.validate_test_report]
      G5[workflow.budgets · cost + tokens + wall-clock]
    end

    P -.-> G1
    I -.-> G2
    R -.-> G3
    T -.-> G4
    P -.-> G5
    I -.-> G5
    R -.-> G5
    T -.-> G5
```

## Key invariants

- **Single source of truth per stage.** Each role's output is the only
  data the next role sees — no shared mutable state.
- **Bounded revision loop.** `revisions_used <= MAX_REVISION_ROUNDS`.
- **Append-only audit.** Every role call is logged with role, model,
  tokens, cost, and parsed outcome.
- **No real I/O.** The workflow returns proposed changes; a host
  applies them.
