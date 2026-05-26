# Module 04 — Copilot drills

Practice formulating architecture-level prompts. Quality of prompt =
quality of answer; that's the lesson.

---

### D4-1 · State-machine audit

> _"Here's my agent loop pseudocode (paste). Identify every place
> liveness depends on the model's behavior, and rewrite so liveness
> depends only on harness-controlled invariants. Produce a state-
> machine diagram (Mermaid) and tag each transition with the
> condition. Keep my exception types but rename anything implying
> liveness comes from the model."_

---

### D4-2 · Retry policy review

> _"Review this retry policy (paste class). Score it on: jitter
> strategy, retryable-category list, max attempts, integration with
> idempotency, breaker coupling, and observability. For each weak
> point, write the smallest patch that addresses it. Then give me a
> property-based test that would have caught one of the bugs."_

---

### D4-3 · Coordinator parallelization

> _"Refactor this serial coordinator (paste) into a parallel one with:
> bounded concurrency (semaphore=5), cancellation when 3-of-5
> subagents succeed, deadline propagation to each subagent, and
> structured fan-in via a `SubagentResult` dataclass. Use
> `asyncio.gather` and `asyncio.as_completed`. Provide a test that
> asserts wall-clock < `max(subagent_latency) + 0.5s` overhead."_

---

### D4-4 · Subagent isolation audit

> _"My coordinator dispatches subagents like (paste call). Audit for
> isolation: context leak, shared state, missing deadline propagation,
> tool roster too broad, return shape too loose. Rewrite the call
> site to fix all five categories. Include a `dispatch_subagent`
> wrapper that enforces these invariants."_

---

### D4-5 · Hook strategy table

> _"For a customer-support agent with tools [search_kb, get_customer,
> > request_refund, send_email, escalate_to_human], produce a hook
> table: tool × event × hook script + rationale. Then write the
> `request_refund` PreToolUse hook (TypeScript) with: clamp at $500,
> block above $5,000, log every decision, and surface the clamp via
> a `reason` so the model knows."_

---

### D4-6 · Session schema design

> _"Design the SQL DDL for a multi-tenant agent platform session
> store. Tables: sessions, messages, forks, tool_audit, version_pins,
> retention_policy, legal_holds. Include: indexes for common access
> patterns (list by owner, find by name, replay by id), retention
> sweep query, and a 'detect stale on resume' query."_

---

### D4-7 · Failure-mode brainstorm

> _"For an agentic system with 1 coordinator + 5 subagents, list every
> failure mode that could lead to: (a) wrong answer, (b) infinite
> loop, (c) cost runaway, (d) PII leak, (e) compliance violation.
> For each, identify the layer (prompt / wrapper / hook / breaker /
> session) that should catch it. Sort by severity × likelihood."_

---

### D4-8 · Postmortem from a trace

> _"Here is an agent trace (paste 20-step trace). Reconstruct what
> went wrong, in what order, and at which layer the failure should
> have been caught. Then write a regression test (pytest) that would
> reproduce the bug against a `FakeClaudeClient` scripted to mimic
> this trace."_

Run these against Claude and against Copilot. Compare. Where the
answers differ, _that's_ where your knowledge is shaky.
