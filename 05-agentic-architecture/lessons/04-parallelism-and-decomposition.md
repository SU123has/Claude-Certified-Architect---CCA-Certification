# Lesson 4.4 — Parallel Subagents, `fork_session`, Decomposition, and Isolation

> **Time:** ~35 min · **Covers:** sub-lessons 4.7 + 4.8 + 4.9.
>
> The coordinator pattern is the structure; _parallel execution_,
> _session forking_, and _task decomposition_ are the techniques that
> make it actually work at scale.

---

## 1. Parallel subagent execution

If subagents are independent (they don't depend on each other's
outputs), run them **concurrently**. Wall-clock collapses from
`sum(latencies)` to `max(latencies)`.

```python
async def coordinator_step(goals: list[str]) -> list[str]:
    async def one(goal):
        return await dispatch_subagent(goal)
    return await asyncio.gather(*(one(g) for g in goals))
```

The math: 5 subagents × 8s each. Serial = 40s. Parallel = 8s. For a
user-facing latency budget of 15s, the difference is "works" vs
"timeout."

### 1.1 Bounded concurrency

You can't fire infinite subagents in parallel:

- API rate limits (the host's API key throughput).
- Cost shock if the LLM dispatches 50 subagents on a planning bug.
- Downstream tools may have their own concurrency limits.

Use a **semaphore**:

```python
sem = asyncio.Semaphore(5)
async def one(goal):
    async with sem:
        return await dispatch_subagent(goal)
```

The cap should be configurable per coordinator (default 3-5). The
coordinator's _plan_ may include "100 subagents"; your harness throttles.

### 1.2 Cancellation on partial success

If you only need 3-of-5 results to answer, cancel the others when you
have enough:

```python
tasks = [asyncio.create_task(one(g)) for g in goals]
results = []
for done in asyncio.as_completed(tasks):
    results.append(await done)
    if enough(results):
        for t in tasks:
            t.cancel()
        break
```

This is **speculative execution** in distributed-systems terms — and
it's a meaningful cost-saver when paired with a "first 3 of 5" policy.

---

## 2. `fork_session` — copy-on-write conversations

A common pattern: from the middle of a long conversation, you want to
explore a hypothesis without polluting the parent. The naive approach
(continue in-place, then "undo") is impossible; LLM conversation state
isn't actually reversible.

**Solution:** snapshot the parent's `messages` list and run a new loop
against the copy. Claude Code's `fork_session` (or your hand-rolled
equivalent) does exactly this.

```python
def fork_session(parent: AgentLoop) -> AgentLoop:
    return AgentLoop(
        client=parent.client,
        tools_spec=parent.tools_spec,
        tool_handlers=parent.tool_handlers,
        system=parent.system,
        messages=copy.deepcopy(parent.messages),
        parent_id=parent.session_id,
    )
```

Two use cases:

- **Exploratory branches:** "What if the user is asking about Q1
  instead of Q2?" Fork, try it; if useful, surface to parent.
- **Parallel hypotheses:** spawn N forks each pursuing a different
  interpretation; keep the best.

> **CS adjacency — copy-on-write.** Filesystems (ZFS/btrfs), version
> control (git branches), virtual memory (`fork()` in Unix) all use
> copy-on-write to make branching cheap. Each fork shares state until
> someone writes; then the writer gets a private copy. Same pattern,
> different domain.

### 2.1 Forking is not free

You're paying _real money_ for the forked conversation's tokens. Each
fork is a separate full Messages call (or many). Cost-budget per fork.

### 2.2 Merging forks back

This is the hard part. Two approaches:

- **Discard the fork** when done; just take its _answer_ (a single
  string or structured result) back to the parent as a tool result.
  This is the common, clean choice.
- **Cherry-pick messages** from the fork into the parent. Almost
  always a mistake — message ordering, tool_use_id pairing, etc., get
  broken. Avoid.

Practical rule: **fork to explore; merge results, not messages.**

---

## 3. Task decomposition: chained vs adaptive

Two ways to break a complex task into pieces.

### 3.1 Chained (static pipeline)

A fixed DAG, planned up front:

```
[fetch_docs] → [extract_facts] → [draft_summary] → [review] → [polish]
```

Each step's input is the previous step's output. Implementation:

- Each step is a tool call OR a subagent dispatch.
- The coordinator's "plan" is just executing the DAG in order.
- The model isn't deciding the structure; you are.

**Use when:**

- The task structure is _predictable_ (it always looks like this).
- You want maximum determinism, easiest debugging.
- Cost matters and you don't need adaptive replanning.

Most production agents are _mostly_ chained, with small adaptive
moments inside steps.

### 3.2 Adaptive (dynamic planning)

The model decides the next step based on what it's learned so far.

```
[ask: what's the goal?] → [plan: step 1] → [execute] → [reflect]
   → [decide: continue / replan / done]  ──┘
```

Implementation:

- The coordinator's tool roster includes both _action_ tools and
  _planning_ tools (`make_plan`, `revise_plan`, `mark_step_complete`).
- The loop is open-ended; the model emits next-step decisions until
  it self-terminates (or budget runs out).

**Use when:**

- The task shape varies wildly (open-ended research).
- The model must _react_ to surprises (a search returned nothing →
  pivot strategy).

The trade-off: power vs predictability. Adaptive plans can produce
brilliant results AND can produce expensive nonsense. Strong eval
suites are non-negotiable here.

### 3.3 Hybrid: skeleton + adaptive infill

The pragmatic middle: a _fixed_ high-level plan with _adaptive_ per-step
execution.

```
Step 1: gather context        ← skeleton step (always run)
        ↳ (model decides which 3 of 8 docs to fetch)
Step 2: draft answer          ← skeleton step
        ↳ (model writes, may call tools mid-draft)
Step 3: self-review           ← skeleton step
        ↳ (model identifies issues; possibly loops back to step 2)
```

Most "good" agentic systems live here. Skeleton = predictability;
infill = adaptability.

> **CS adjacency — HTN planning.** Hierarchical Task Networks
> decompose abstract tasks into concrete steps via "methods" that
> match patterns in the world state. Modern agentic decomposition is
> HTN-flavored.

---

## 4. Subagent context isolation — the failure modes

Sub-agents must not see what they don't need. Common leaks:

### 4.1 The "just include everything" leak

```python
# DON'T:
sub.run(goal=user_text, history=coordinator.messages)
```

Now the subagent sees the user's name, prior tool outputs, every PII
fragment the coordinator handled. Tokens spike; privacy risk spikes;
the subagent's own task accuracy drops (more context ≠ better).

### 4.2 The "shared logger" leak

If the coordinator and subagents share a `logger` instance and the
subagent logs args verbatim, you've cross-contaminated logs even if
context was clean.

### 4.3 The "shared tool state" leak

Two subagents using the _same_ in-memory tool (e.g., a stateful
mock) can see each other's calls. Use **per-subagent tool instances**.

### 4.4 The "thread-locals leak"

Web frameworks sometimes use thread-locals for request context. If
your subagent runs in the same thread as the coordinator, those
thread-locals are shared. Either use explicit per-call context or
spawn subagents in their own task/thread.

---

## 5. The bulkhead pattern (formally)

A bulkhead isolates failures and resource contention to a region.
Apply to subagents:

| Bulkhead dimension | How to enforce per subagent                    |
| ------------------ | ---------------------------------------------- |
| Context (tokens)   | Fresh `messages` list; minimal initial context |
| Tools              | Per-subagent `tool_handlers` dict              |
| State              | Per-subagent in-memory caches                  |
| Time budget        | Per-subagent deadline (≤ parent's remaining)   |
| Cost budget        | Per-subagent token cap                         |
| Concurrency        | Per-subagent semaphore slot                    |

If one subagent goes haywire, the others are protected by the
boundary. The coordinator's job is to _notice_ the failed bulkhead
(via the error envelope) and choose a recovery strategy.

---

## 6. Worked example: a research coordinator

Task: _"Compare the privacy policies of three SaaS vendors and
recommend the most compliant for healthcare data."_

Plan (skeleton + adaptive):

```
Coordinator (Sonnet 4.5)
  ├─ fan-out 3 researchers (Haiku 4):
  │   each fetches and summarizes one vendor's policy → structured
  │   output: {vendor, hipaa_compliant: bool, key_clauses: list[str]}
  │   (parallel; 5s wall-clock instead of 15s)
  ├─ fan-in: collect 3 structured summaries
  ├─ Reviewer subagent (Sonnet 4.5):
  │   compare summaries against a HIPAA checklist tool;
  │   output: {ranking, rationale}
  └─ Coordinator: format final response to user
```

Bulkheads everywhere:

- Each researcher has _only_ `fetch_url` + `summarize_doc`. No
  ranking tools.
- Reviewer has _only_ the HIPAA checklist + final formatter. No
  fetching.
- Total token budget: coordinator 8k, each researcher 4k, reviewer 6k.
- Total time budget: 30s with 25s deadline propagated to subagents.

This is the kind of design exam questions reward.

---

## 7. Anti-patterns specific to parallelism

- **Forgetting to bound concurrency.** Five subagents is fine; fifty is
  rate-limit suicide.
- **Awaiting in sequence what could be in parallel.** Easy mistake in
  Python; profile your coordinator's loop.
- **Sharing mutable state across siblings.** Race conditions creep in.
- **No deadline propagation.** A subagent runs 30s; coordinator's user
  budget was 15s. Architect explicitly inherits remaining time.
- **No structured returns.** Subagents must return _small structured
  payloads_, not multi-paragraph prose. Tool-use forced-schema is the
  cleanest way.

---

## 8. Mini-exercise

For each, identify the decomposition pattern and isolation issue:
[`../exercises/README.md`](../exercises/README.md#e44).

1. Coordinator runs 8 researchers serially; total time 80s; user
   budget 30s.
2. Two parallel subagents share an in-memory cache; one's update is
   sometimes visible to the other.
3. Coordinator dispatches subagent with `messages=self.messages` (the
   whole conversation).
4. Adaptive planner has emitted "step 12" with no end in sight; you
   haven't seen this much progress.
5. You need to compare 4 strategies; you fork the session 4 times and
   try to merge the message lists back together at the end.

---

## 9. Copilot drill

> _"Refactor this serial coordinator (paste) into a parallel one with
> bounded concurrency, cancellation when 3-of-5 succeed, deadline
> propagation, and per-subagent structured return. Use `asyncio`. Then
> write a test that asserts wall-clock < `max(subagent_latency) +
overhead`."_

---

## 10. Take **[Quiz Q7](../quiz.md#quiz-q7--multi-agent-orchestration)** now.

## 11. Key takeaways

- Run independent subagents in **parallel**; cap with a semaphore.
- **`fork_session` = copy-on-write** for conversations. Fork to
  explore; merge _results_, never messages.
- Decomposition: chained (static DAG), adaptive (model plans), or
  hybrid (skeleton + infill). Most production agents are hybrid.
- Subagent isolation: separate context, tools, state, deadlines,
  budgets, concurrency slots. **Bulkheads.**
- Subagents return **structured, compact** outputs the coordinator
  can synthesize.
- Speculative execution (cancel-on-N-success) is a real cost win for
  high-fan-out coordinators.

Next → [Lesson 4.5 — Hooks & programmatic enforcement](./05-hooks-and-enforcement.md)
