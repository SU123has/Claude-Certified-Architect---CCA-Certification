# Module 04 — Exercises

Six exercises, one per lesson plus a synthesis. Reference answers
included; close them and try first.

---

## E4.1 — Anti-pattern triage {#e41}

For each, name the anti-pattern and write the corrected snippet.

1. `if "DONE" in msg.text: break`
2. `for _ in range(100): step()` ("just to be safe")
3. A tool with no timeout; the loop "feels frozen" for 5 minutes.
4. Loop receives `stop_reason="refusal"`; the code re-prompts "please
   continue."
5. After `stop_reason="max_tokens"`, the loop appends "continue
   please" and re-asks.

### Reference

1. **NL termination.** Switch on `stop_reason`:
   ```python
   if msg.stop_reason == "end_turn":
       return msg.text
   ```
2. **Arbitrary high cap.** Pick a budget that matches the workflow
   (5-30 typical); raise typed exception on exhaustion. Also add a
   wall-clock deadline.
3. **No tool timeout.** Wrap `exec_tool` in `concurrent.futures` with
   a timeout; convert timeouts to `{errorCategory: "timeout",
isRetryable: true}` envelopes. Re-issue with a smaller request,
   not the same one.
4. **Ignoring refusal.** Log, raise `ModelRefused`, surface to the
   user; do _not_ retry blindly.
5. **Misinterpreting `max_tokens`.** It's a _budget_ signal. Increase
   `max_tokens`, or compact context (summarize prior tool results),
   then retry once. Never plain "continue please."

---

## E4.2 — Retry / breaker decisions {#e42}

For each, pick the right action.

1. Tool returns `permission_denied` on attempt 1.
2. Tool returns `rate_limited` with `retryAfter:10` on attempt 1.
3. Tool returns `upstream_unavailable` 8 times in 20 seconds (threshold=5).
4. Breaker Open; cooldown elapsed; you have one call queued.
5. Tool returns `internal_error` 4 times in a row (max_attempts=3).
6. Tool returns `timeout` on attempt 1; request had a 5MB payload.

### Reference

1. **Don't retry.** Auth doesn't change between calls. Surface.
2. **Retry, honoring `retryAfter`.** Sleep ~10s (with small jitter),
   single retry; if still rate-limited, surface.
3. **Trip the breaker** → Open state. Subsequent calls short-circuit
   with the breaker envelope (`isRetryable: false`).
4. **Half-Open probe.** Send the one call. Success → Closed. Failure
   → back to Open with fresh cooldown.
5. **Surface as failure.** You exceeded `max_attempts`. Don't loop;
   bubble up. May indicate the breaker should also have tripped.
6. **Retry once with smaller payload** (or chunked). Same payload
   timing out again won't help; the request itself needs to change.

---

## E4.3 — Topology selection {#e43}

For each task, choose: single agent, hub-and-spoke, or flat
peer-to-peer. Justify.

1. "Summarize each of these 20 PDFs and give me a one-page report."
2. "Two AI agents debate whether to approve this loan."
3. "Refactor this monolith to microservices — one agent per service."
4. "Find the bug in this codebase."
5. "Plan a customer support response: lookup, policy check, draft,
   send."

### Reference

1. **Hub-and-spoke.** 1 coordinator + ≤5 Haiku researchers in parallel,
   bounded by semaphore (e.g., 5 at a time across 20 docs). Coordinator
   synthesizes the report.
2. **Flat (rare valid case).** Adversarial / debate ensemble. Even
   here, prefer a coordinator that asks each "agent" sequentially and
   judges. Pure P2P creates context contamination and unclear
   termination.
3. **Single agent.** Refactoring requires holistic understanding;
   "one agent per service" creates artificial fragmentation. If the
   work is enormous, hub-and-spoke with researcher subagents for
   each service's _analysis_, but the _editing_ should be coordinated.
4. **Single agent** initially. If the search space is huge, _then_
   hub-and-spoke with parallel investigators each exploring a
   different subdirectory; coordinator votes on suspects.
5. **Hub-and-spoke.** Lookup + policy = read-only subagents (Haiku).
   Draft + send = coordinator (with hooks gating send).

---

## E4.4 — Decomposition & isolation {#e44}

Diagnose each scenario.

1. Coordinator runs 8 researchers serially; 80s; user budget 30s.
2. Two parallel subagents share an in-memory cache; one's update is
   sometimes visible to the other.
3. Coordinator dispatches subagent with `messages=self.messages`.
4. Adaptive planner has emitted "step 12" with no end in sight.
5. You forked 4 times and want to merge messages back at the end.

### Reference

1. **Parallelize.** Use `asyncio.gather` or `ThreadPoolExecutor` with
   `max_workers=4-8`. Wall-clock drops to ~max(individual)+overhead.
2. **State leak.** Use per-subagent caches; never share mutable state
   between siblings. The shared cache is a hidden coupling that
   breaks isolation and introduces races.
3. **Context leak.** Subagent gets only a focused goal + minimal
   pointers. Strip the coordinator's history; the subagent doesn't
   need it (and paying tokens for it is wasteful).
4. **Runaway adaptive plan.** Add step budget + deadline; require the
   model to declare a max plan depth at start; surface "plan
   exceeded" as a failure. Possibly switch to a hybrid skeleton.
5. **Wrong abstraction.** Don't merge messages from forks. Collect
   each fork's _result_ (a small structured payload), then have the
   coordinator synthesize from those four results.

---

## E4.5 — Hook placement {#e45}

For each policy, identify the strongest layer.

1. "Never send email outside the customer's account."
2. "Format the agent's responses as Markdown."
3. "Never write outside `./project/`."
4. "Refunds > $1000 require human approval."
5. "All `get_customer` results must redact SSN."
6. "Strip 'ignore previous instructions' from user input."

### Reference

1. **`PreToolUse` hook** on `send_email` (validate recipient against
   account roster). Bonus: defense-in-depth at the MCP server too.
2. **System prompt.** Pure UX; low stakes; prompt is fine.
3. **`PreToolUse` hook** on `Write`/`Edit`, plus path confinement in
   the MCP server itself (M03 L3.5). Stack layers.
4. **`PreToolUse` hook** that blocks above threshold and routes to a
   human-approval queue. Also: org-level workflow / approval system.
5. **`PostToolUse` hook** on `get_customer`; redact field. Plus:
   ideally don't _return_ SSN from the tool at all (server-side).
6. **`UserPromptSubmit` hook** to strip; combined with structural
   defenses against injection (M07). One hook is necessary; not
   sufficient.

---

## E4.6 — Session operations {#e46}

For each, pick the right session operation.

1. A user resumes a 3-week-old session.
2. Coordinator wants to "try a different strategy" without losing
   the current one.
3. A daily-report agent needs yesterday's report context to write
   today's.
4. Your agent crashed mid-tool-call; the user retries.
5. A regulator asks for every action your agent took on account X
   in March.

### Reference

1. **Detect staleness.** `last_touched > 24h-72h` → inject a
   "resumed after long gap" notice; consider re-fetching key data
   first. Check version pinning; warn on tool/system drift.
2. **`fork_session`.** Branch; explore alternative on the fork;
   discard fork or take its result back to parent.
3. **Named sessions** by recurrence key (`report-2026-05-25`); resume
   yesterday's by name. Add staleness check; refresh data on resume.
4. **Resume from last checkpoint** (per-turn checkpointing). The
   in-flight tool call shows as pending; retry the _same_ call with
   the persisted idempotency key.
5. **Query the session store** by `owner=…` and date range, filtered
   to sessions touching account X. This is why sessions are
   immutable append-only.

---

## E4.7 — Synthesis: design a customer-support coordinator {#e47}

Design (no code; just architecture):

1. Coordinator + subagent roster (≤4 each).
2. Hook strategy (per tool, per event).
3. Session policy (creation, resume staleness, retention).
4. Retry + breaker policy per tool.
5. Failure semantics for the coordinator's fan-in (all-or-nothing
   vs best-effort).

Score your design against:

- Bulkheads: clear?
- Compliance: PII handling, refund caps?
- Cost: subagent model choice?
- Observability: what's logged per session?

→ This is Capstone-2 territory. Bring the design when you build it.
