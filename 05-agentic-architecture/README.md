# Module 04 — Agentic Architecture & Orchestration

**Exam domain:** 1 (**~25%**, largest weight). **Quizzes:** Q6, Q7, Q8.
**CS/SWE companion:** CS6, CS7, CS8.

## Why this module

This is the biggest exam slice. You will master the agentic loop, multi-agent
orchestration, hooks for deterministic enforcement, sessions, and task
decomposition. Each topic doubles as a distributed-systems lesson.

## Lessons

| #    | Title                                              | Real-world hook                                   | CS/SWE Adjacency                                                    |
| ---- | -------------------------------------------------- | ------------------------------------------------- | ------------------------------------------------------------------- |
| 4.0  | Workflow patterns vs agents (Anthropic taxonomy)   | When to escalate from one call → workflow → agent | Control-flow architectures; DAG vs reactive loop; HTN planning      |
| 4.1  | Agentic loop lifecycle & `stop_reason`             | Loop exits cleanly vs runaway                     | State machines; explicit termination signals                        |
| 4.2  | Anti-patterns: NL termination, arbitrary caps      | Postmortem: $40k wasted on a hung agent           | Liveness vs safety properties                                       |
| 4.3  | Minimal agentic loop (against `FakeClaudeClient`)  | Code-search agent                                 | Event loop; reactor pattern                                         |
| 4.4  | Errors & retries inside the loop                   | Network blip mid-tool-call                        | Exponential backoff with jitter; circuit breakers; idempotency keys |
| 4.5  | Hub-and-spoke vs flat                              | Why peers bleed context                           | Leader/follower vs P2P; coordinator pattern                         |
| 4.6  | Coordinator + subagents via `Task`                 | Research coordinator dispatches investigators     | Fan-out / fan-in; map-reduce mental model                           |
| 4.7  | Parallel subagents, `fork_session`                 | Branching exploration without polluting parent    | Copy-on-write; immutability                                         |
| 4.8  | Task decomposition: chained vs adaptive            | Static pipeline vs dynamic plan                   | DAG planning; HTN planning                                          |
| 4.9  | Subagent context isolation                         | Avoiding cross-contamination                      | Bulkhead pattern; process isolation                                 |
| 4.10 | `PostToolUse` hooks                                | Refund cap, PII redaction, audit logging          | Aspect-oriented programming; middleware                             |
| 4.11 | Programmatic enforcement vs prompt guidance        | Compliance: deterministic only                    | Policy-as-code (OPA-style); reference monitor                       |
| 4.12 | Sessions: `--resume`, `fork_session`, named, stale | Long-running investigations                       | Session affinity; event sourcing; checkpointing                     |

## CS/SWE Companion (CS6 · CS7 · CS8)

Backoff & jitter, circuit breakers, idempotency, sagas; fan-out / fan-in,
map-reduce, actor model, leader/follower; AOP, policy-as-code, event sourcing,
session affinity.

## Quizzes

- **Q6** after L4.4 — agentic loops & in-loop reliability
- **Q7** after L4.9 — multi-agent orchestration
- **Q8** after L4.12 — hooks, workflows, sessions

## Capstone milestone

**Capstone 2 — Customer Support Resolution Agent** spans this module.

## Source & further reading

This module's taxonomy of workflows vs agents and the five named patterns
(prompt chaining, routing, parallelization, orchestrator-workers,
evaluator-optimizer) is drawn from **Anthropic — "Building Effective Agents"**
(Dec 2024): <https://www.anthropic.com/research/building-effective-agents>.
See [Lesson 4.0](./lessons/00-workflow-patterns.md) for the full mapping.

Anthropic's three design principles, which every lesson in this module
re-applies:

- **Simplicity** — start with the simplest tier (single LLM call). Escalate
  to a workflow only when it demonstrably helps. Reach for an agent only when
  the task cannot be pre-scripted.
- **Transparency** — make the model's planning and intermediate steps
  inspectable. `stop_reason`, structured tool errors, audit logs, and named
  sessions are all transparency mechanisms.
- **ACI (Agent-Computer Interface) discipline** — invest in tool design as
  carefully as HCI: clear names, closed schemas, examples in descriptions,
  poka-yoke parameter shapes (see
  [Module 03 L3.1 §12](../04-tools-and-mcp/lessons/01-tool-design-principles.md#12-aci--agent-computer-interface)).
