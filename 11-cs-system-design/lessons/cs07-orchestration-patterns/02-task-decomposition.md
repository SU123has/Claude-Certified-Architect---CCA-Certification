# CS7.2 — Task decomposition: chained vs adaptive (HTN, DAG)

**Maps to Module 04 lesson 4.4.**

You faced a planning choice in Module 04: chained (static DAG) or
adaptive (model plans dynamically). This is a 70-year-old field
(automated planning); knowing the named patterns lets you defend
choices on the exam.

## 1. Static DAG planning

The simplest model: tasks form a directed acyclic graph; execute in
topological order; parallelize independent nodes.

```
        ┌─ tool_b ─┐
tool_a ─┤          ├─ tool_d
        └─ tool_c ─┘
```

Pros:

- **Determinism.** Same input → same plan → same trace.
- **Debuggability.** A linear ordering you can reason about.
- **Cheap.** No planning round-trip with the model.
- **Validatable.** You can statically check tool capabilities, types.

Cons:

- **Rigid.** Doesn't adapt to information learned mid-execution.
- **Brittle.** Plan fails if a node's behavior diverges.

When to use: workflows whose shape is known at design time.
Example: "Look up customer → check policy → draft response → send."

## 2. HTN — Hierarchical Task Network planning

Nau, Cao, et al. (1999): formalism where:

- High-level tasks decompose into sub-tasks via _methods_.
- Each method has preconditions and effects.
- Planner recursively decomposes until reaching primitive
  (executable) actions.

Maps neatly to agents:

- High-level goal: "Resolve this support ticket."
- Methods: "If billing issue, do { check_history, apply_refund }; if
  product issue, do { search_kb, draft_response }; …"
- Primitives: individual tool calls.

A coordinator implementing HTN is essentially a router-of-methods.
The model picks the method; the coordinator enforces decomposition.

## 3. Dynamic / adaptive planning

The model is the planner. It emits a plan as a sequence of
tool_uses, observes results, re-plans.

Pros:

- **Flexible.** Handles novel scenarios without code changes.
- **Powerful.** Can synthesize across capabilities the designer
  didn't anticipate.

Cons:

- **Non-deterministic.** Two runs of the same task can take different
  paths.
- **Expensive.** Each planning step is a model call.
- **Hard to test.** No fixed plan to compare against.
- **Risky.** Plans can be wrong in surprising ways.

When to use: tasks whose shape varies per input _and_ whose stakes
allow non-determinism. Coding assistants, open-ended research.

## 4. Hybrid: skeleton + infill

The production default. The architect provides a high-level
**skeleton** (a DAG of phases or steps); the model **fills in** the
details inside each step.

```
PHASE 1: gather  — model picks which tools to call within "gather"
PHASE 2: analyze — model synthesizes from gathered material
PHASE 3: act     — model proposes actions; coordinator approves
```

Why this wins:

- Liveness guaranteed at the phase boundaries (phase budgets).
- Flexibility preserved within each phase.
- Postmortems are tractable (phase logs).
- Evals can target each phase independently.

## 5. The 5 decomposition questions

For any task, answer these before writing code:

1. **Granularity.** Is each subtask big enough to justify a subagent
   call (cost) but small enough to fit in a context?
2. **Independence.** Can subtasks run in parallel, or do they have
   data dependencies?
3. **Determinism budget.** Can the task tolerate non-deterministic
   plans?
4. **Failure shape.** What's the fan-in semantics — all-or-nothing
   or best-effort?
5. **Stopping condition.** Who decides "done"? The DAG? A budget?
   The model?

A vague answer to any of these → you don't have a design yet.

## 6. Anti-patterns

- **Letting the model re-decompose every turn.** Cost explodes,
  determinism dies. Decompose once, then execute.
- **"Sub-subagents" 3+ deep.** Almost always wrong. Two levels max.
- **Identical subagents in parallel for identical work.** That's not
  decomposition; it's wasted spend.
- **Manual "if/elif/elif" forever.** If your coordinator has 20
  if-clauses, you've reinvented HTN badly. Use real decomposition.

## 7. The exam framing

CCA scenarios often present "a workflow does X then Y then Z; which
architecture?" The correct answer is almost always:

- **Static DAG** if the workflow is named in the question.
- **Hub-and-spoke + skeleton/infill** if the workflow is described
  loosely with variation per input.
- **Single agent** if the workflow fits a single context.

Pure adaptive planning is rarely the right exam answer; pure flat
P2P essentially never is.

## Further reading

- Erol, Hendler, Nau, _HTN Planning: Complexity and Expressivity_ (1994)
- _Anthropic Building Effective AI Agents_ blog post (2024 → 2025) —
  patterns: prompt chaining, routing, parallelization, orchestrator-
  workers, evaluator-optimizer.
- _Wei et al., Chain-of-Thought Prompting_ (NeurIPS 2022) — the
  origin of explicit decomposition in modern LLMs.
