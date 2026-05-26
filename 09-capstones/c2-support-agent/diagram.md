# C2 Architecture

```mermaid
flowchart TB
    subgraph session[One ticket = one session]
        u[User ticket]
    end

    subgraph loop[Agent loop · iter ≤ 6]
        call[client.messages.create<br/>tools = [lookup, search, refund, escalate]]
        sr{stop_reason}
        tu[For each tool_use block]
        cap{Capability<br/>allowed?}
        deny[tool_result: not authorized<br/>or queue for human]
        exec[Execute handler<br/>append tool_result]
    end

    subgraph budgets[Budgets · independent]
        b1[iterations ≤ 6]
        b2[tokens ≤ 40k]
        b3[cost ≤ $0.30]
        b4[wall-clock ≤ 60s]
    end

    u --> call
    call --> sr
    sr -- end_turn --> done[Final response → user]
    sr -- tool_use --> tu
    tu --> cap
    cap -- yes --> exec
    cap -- no --> deny
    exec --> call
    deny --> call

    loop -. tokens, cost, iter .-> budgets
    budgets -. trip .-> esc[Escalate · stop loop]
```

Key invariants:

1. **No tool runs without a capability decision.** The decision
   is logged whether allowed, queued, or denied.
2. **Stop conditions are explicit.** `end_turn` · `escalate_to_human`
   called · budget tripped · max_iterations reached.
3. **Audit log is append-only**, indexed by `session_id`,
   readable even if the process dies mid-loop.
