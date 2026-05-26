# Lesson 4.3 — Multi-Agent Topology: Hub-and-Spoke vs Flat

> **Time:** ~30 min · **Covers:** sub-lessons 4.5 + 4.6.
>
> One agent is easy. Many agents share context, share state, share
> failure modes. **Topology choice** is the single biggest architectural
> decision in agentic systems.

---

## 1. The two canonical topologies

### 1.1 Hub-and-spoke (coordinator pattern)

```
              ┌──────────────┐
   User ─────▶│ Coordinator  │   (always Sonnet/Opus; the "smart" one)
              └──┬───┬───┬───┘
                 │   │   │
        ┌────────▼┐ ┌▼────┐ ┌▼────────┐
        │Researcher│ │Coder│ │Reviewer │   subagents (often Haiku)
        └──────────┘ └─────┘ └─────────┘
```

One coordinator holds the conversation, decomposes the task, dispatches
subagents (typically as **tool calls** to a `dispatch_subagent` tool or
the built-in `Task` tool in Claude Code), aggregates results, and
responds.

**When to use:**

- Tasks decompose into N independent sub-problems.
- Subagents need narrow tool rosters (Module 03 L3.3 — ≤5 tools each).
- You want **context isolation**: each subagent has its own conversation,
  its own tokens, its own failure budget.

### 1.2 Flat / peer-to-peer

```
   User ───▶  Agent A  ◀──▶  Agent B  ◀──▶  Agent C
```

All agents share state, see each other's messages, can speak to each
other.

**When to use:** rarely. There are narrow cases (debate-style
ensembles, certain consensus protocols) but for production workflows
**hub-and-spoke wins on every axis that matters**: token cost, context
contamination, debuggability, failure containment.

> **Exam rule of thumb.** When a question lists "flat multi-agent" as an
> option without strong justification, it's usually the wrong answer.

---

## 2. Why hub-and-spoke wins (the case)

### 2.1 Context isolation

Each subagent gets _only_ the context it needs. The coordinator's full
conversation, the user's PII, prior tool results — none of that leaks
into a subagent unless the coordinator explicitly puts it in the
subagent's system prompt + initial user message.

**Token impact:** if you flatten 5 agents at 8k context each, you've
got 40k tokens of cross-talk every turn. Hub-and-spoke keeps each at
its actual working set.

### 2.2 Failure containment

Sub-agent crashes don't take down the coordinator. The coordinator
sees an error envelope (same shape as a tool error — by design) and
decides whether to retry, fall back to a different subagent, or
surface to the user.

> **CS adjacency — bulkhead pattern.** Ship bulkheads stop water from
> flooding the whole hull when one compartment is breached. The
> coordinator-subagent boundary is the same idea: a subagent's blast
> radius is bounded.

### 2.3 Cost optimization

The coordinator runs on Sonnet/Opus (planning is hard). Subagents
can run on **Haiku** (research, summarization, classification —
cheaper, faster). A 5x reduction on the leaf tokens is common.

### 2.4 Debuggability

Each subagent's session is _self-contained_. Replay one without
replaying the whole tree. Bisecting a failing pipeline is tractable.

### 2.5 Parallelism

Subagents are independent → run in parallel. We'll see this in L4.4.
Wall-clock for a 5-subagent fan-out can be ~`max(subagent_latency)`
instead of `sum`.

---

## 3. The coordinator's loop

The coordinator's agent loop is **just an agent loop with a
`dispatch_subagent` tool**. Conceptually:

```python
tools = [
    {"name": "dispatch_subagent",
     "description": "Spawn a subagent with the given goal and tools.",
     "input_schema": {...}},
    *coordinator_native_tools,  # search, ask_user, etc.
]
```

When the model calls `dispatch_subagent({"goal": "...", "subagent": "researcher"})`:

```python
def handle_dispatch_subagent(args):
    sub = make_subagent(args["subagent"])    # narrow tool roster
    try:
        result = sub.run(args["goal"], deadline=remaining_budget())
        return {"isError": False, "data": {"summary": result}}
    except AgentError as e:
        return error_envelope(e)              # same shape as any tool failure
```

From the coordinator's POV, a subagent **is** a tool. That's the
elegant move: the same error/retry machinery from M03 L3.2 + L4.2
already covers subagent failure.

> In Claude Code, the **`Task` tool** is exactly this — a built-in
> "dispatch a subagent" tool. The architectural pattern is the
> protocol; `Task` is one host's implementation.

---

## 4. What a subagent receives — and what it doesn't

A subagent **receives**:

- A focused **system prompt** describing its role and constraints.
- A **goal string** (the coordinator's distilled instruction).
- **References / pointers** the coordinator chose to include (e.g.,
  file IDs to read, URLs to fetch).
- Its own narrow **tool roster** (≤5 tools).

A subagent **does NOT receive**:

- The coordinator's full conversation history.
- The user's prior messages verbatim (unless explicitly relevant).
- Other subagents' transcripts (parallel subagents are siblings, not
  conversants).

The coordinator is responsible for **packing context** at dispatch
time. Don't dump everything — pack the minimum the subagent needs to
succeed. (Module 06 covers context curation in depth.)

---

## 5. The fan-out / fan-in shape

Most coordinator workflows look like map-reduce:

```
                       ┌──── Researcher A ─┐
                       │                    │
Coordinator ──fan out──┼──── Researcher B ─┼──fan in──> aggregate ─> answer
                       │                    │
                       └──── Researcher C ─┘
```

- **Fan-out:** coordinator dispatches N subagents (often in parallel).
- **Map step:** each subagent does its piece independently.
- **Fan-in:** coordinator collects results; synthesizes.

This is the **MapReduce** mental model applied to agents. The
coordinator is the _reducer_. Each subagent's output should be a
_small structured summary_ the coordinator can synthesize, not a
verbose transcript.

### 5.1 Aggregation choices

- **Concatenate** summaries (cheap; loses structure).
- **Structured merge** via a tool that takes a list and emits a
  combined object (Module 02 L2.3 — structured output).
- **Vote / consensus** for the same query asked of multiple subagents
  (rare; expensive; useful for high-stakes facts).

### 5.2 Failure semantics

What if 1 of 5 subagents fails? Two policies:

- **All-or-nothing.** Any subagent failure → fail the coordinator's
  step. Simple; cheap; appropriate when subagents are essential.
- **Best-effort.** Failed subagents become null entries; the
  coordinator decides whether the remaining results are sufficient.
  More resilient; needs the coordinator to be told about the missing
  piece so it doesn't hallucinate.

Architect choice; the exam tests that you can pick the right one and
justify it.

---

## 6. When N=1 is enough

Don't reach for multi-agent reflexively. The cost is real:

- Each subagent boots its own context (system prompt, tool descriptions).
- Coordination adds latency.
- Debugging is more complex.

**Stay single-agent when:**

- The task fits in one model's context and tool budget.
- There's no useful parallelism.
- The cost of coordination > the cost of just doing it serially.

A useful heuristic: **start with one agent; split when (and only when)
evals show a specific subtask is failing that splitting would fix.**

---

## 7. Coordinator model choice

A common pattern:

- **Coordinator:** the strongest model you can afford (Sonnet 4.5 /
  Opus 4.5). It does planning, decomposition, synthesis.
- **Subagents:** the cheapest model that _measurably succeeds_ on its
  narrow task. Haiku 4 is often enough for "summarize this doc",
  "extract these fields", "classify into N buckets".

**Don't** make the coordinator Haiku just to save money. Coordination
mistakes propagate; you'll pay 10× downstream.

---

## 8. The "leader vs follower" analogy

Distributed systems use _leader/follower_ topologies for the same
reasons we use coordinator/subagent:

| Distributed system       | Agent system                      |
| ------------------------ | --------------------------------- |
| Single leader writes     | Coordinator decides               |
| Followers read-replica   | Subagents read-only               |
| Leader fails → election  | Coordinator fails → user reprompt |
| Followers shed read load | Subagents shed planning load      |

The lesson from databases applies: **one decision-maker, many helpers**
is the topology that scales without coordination overhead. Multi-master
(P2P) topologies exist but are _much_ harder to reason about — same in
distributed DBs, same in agents.

---

## 9. Anti-patterns

- **Subagent calling subagent calling subagent.** Depth > 2 levels is
  almost always a smell. Re-flatten via a coordinator that holds the
  plan.
- **Subagent with full conversation history.** Defeats the purpose;
  pay tokens for nothing.
- **Coordinator with all of the subagents' tools.** Defeats the
  point of splitting; coordinator should have _dispatch_ tools, not
  _every_ tool.
- **No structured return from subagents.** Free-text subagent outputs
  make aggregation a nightmare; require structured summaries.
- **Sharing memory between sibling subagents at runtime.** They should
  finish, then the coordinator merges. Mid-flight sharing destroys
  isolation.

---

## 10. Mini-exercise

For each scenario, recommend topology + justify:
[`../exercises/README.md`](../exercises/README.md#e43).

1. "Summarize each of these 20 PDFs and give me a one-page report."
2. "Two AI agents debate whether to approve this loan."
3. "Refactor this monolith to microservices — one agent per service."
4. "Find the bug in this codebase." (the model and you don't know
   where it is)
5. "Plan a customer support response: look up history, check policy,
   draft email, send."

---

## 11. Copilot drill

> _"My coordinator has 4 subagents (paste their tool rosters). One
> subagent's accuracy is dropping. Walk me through how to isolate which
> subagent is failing without touching the others. What logs do I need;
> what's the minimal repro; how do I run that one subagent in
> isolation?"_

---

## 12. Key takeaways

- **Hub-and-spoke** is the default; flat is rarely justified.
- A subagent is _literally_ a tool call from the coordinator's POV —
  same error envelope, same retry machinery.
- The coordinator runs on the **strongest** model; subagents on the
  **cheapest** that succeeds at evals.
- Pack subagent context **minimally**; never the coordinator's full
  history.
- Map-reduce mental model: fan-out, map, fan-in. Pick all-or-nothing
  or best-effort failure semantics deliberately.
- Don't multi-agent reflexively — split only when evals justify.

Next → [Lesson 4.4 — Parallelism, `fork_session`, decomposition, isolation](./04-parallelism-and-decomposition.md)
