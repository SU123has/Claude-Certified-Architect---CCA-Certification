# Module 04 — Cheatsheet

Reach-for-it-during-the-exam reference. One page, dense.

---

## Agentic loop skeleton

```
loop:
  msg = client.messages.create(... messages=messages)
  if msg.stop_reason == "end_turn":      return msg.text
  if msg.stop_reason == "tool_use":      append assistant; exec tools; append tool_results; continue
  if msg.stop_reason == "max_tokens":    increase budget / compact, retry once
  if msg.stop_reason == "refusal":       raise; surface
  else:                                   raise UnexpectedStopReason
  if step > max_steps:                    raise StepBudgetExceeded
  if elapsed > deadline:                  raise DeadlineExceeded
```

**Always:** branch on `stop_reason` enum, never text. Always have
**step budget AND wall-clock deadline**. Inherit, don't reset, for
subagents.

---

## Anti-patterns

- NL termination (`"DONE" in text`)
- Arbitrary high `max_steps=1000`
- Letting the model count retries
- Ignoring `refusal` or unknown stop_reason
- Mutating earlier `tool_use`/`tool_result` blocks
- No per-tool timeout
- No audit trail

---

## Retry policy

```
delay(n) = uniform(0, min(cap, base * 2^n))      # full jitter
retry if isError and category in RETRYABLE and attempt < max_attempts
RETRYABLE = {rate_limited, upstream_unavailable, timeout, internal_error}
NON-RETRYABLE = {invalid_input, not_found, permission_denied, conflict, validation_failed}
```

Idempotency key generated at wrapper boundary; **reused across
retries**; never seen by the model.

---

## Circuit breaker FSM

```
Closed  --(failures ≥ threshold in window)-->  Open
Open    --(cooldown elapsed)-->                 Half-Open
HalfOpen --(probe success)-->                   Closed
HalfOpen --(probe failure)-->                   Open
```

Open returns `{errorCategory: upstream_unavailable, isRetryable: false, context: {breaker_state: "open"}}`.

Thresholds (defaults): 5 failures / 30s window, 30-60s cooldown,
1 half-open probe.

---

## Topology decision

| Use…          | When                                                             |
| ------------- | ---------------------------------------------------------------- |
| Single agent  | Task fits one context; no parallelism gain                       |
| Hub-and-spoke | Decomposes into N independent subtasks (default for multi-agent) |
| Flat / P2P    | Rarely — debate/ensemble only; usually wrong                     |

Coordinator = strongest model (Sonnet/Opus). Subagents = cheapest
that passes evals (often Haiku). ≤5 tools per subagent.

---

## Fan-out / fan-in

- **Parallel** with bounded concurrency (semaphore).
- **Deadline propagation:** subagent gets parent's _remaining_.
- **Cancellation:** stop the rest when N-of-M succeed.
- **Fan-in:** structured, compact `SubagentResult`. Merge **results**, not messages.
- **Failure semantics:** all-or-nothing OR best-effort (pick deliberately).

---

## `fork_session`

Copy-on-write conversation snapshot. Branch to explore; merge
**results**, never messages. Cost-bound each fork.

---

## Decomposition modes

- **Chained / static DAG:** predictable; debuggable; cheapest.
- **Adaptive / dynamic:** model plans; powerful; risky; needs evals.
- **Hybrid (skeleton + infill):** the production default.

---

## Hooks (the law)

| Event                   | Use for                      |
| ----------------------- | ---------------------------- |
| `PreToolUse`            | Block, clamp args, audit     |
| `PostToolUse`           | Redact result, modify, audit |
| `UserPromptSubmit`      | PII scrub, injection strip   |
| `SessionStart`          | Inject context/policy        |
| `Stop` / `SubagentStop` | Final audit                  |

Decision shape: `{decision: allow | block | modify, reason?, args?, result?, text?}`.

Reference monitor → **always invoked, tamper-proof, verifiable**.

**Prompt = recommendation. Hook = law.** Anything financial, security,
compliance, privacy → hook (or deeper).

Policy placement strength (weak → strong):
prompt < tool-wrapper < hook < MCP server < org policy. Stack layers.

---

## Sessions

- Ops: **create / get / append / fork / list / archive**.
- Snapshot pinning: `{model, tools_hash, system_prompt_hash}`. Compare on resume → drift?
- Staleness: `now - last_touched > budget` → inject "stale resumed" note + refresh data.
- Storage: **immutable append-only**; per-turn checkpoint for high-stakes; WORM for compliance.
- Sessions are first-class for: pricing, SLO, eval (replay).

---

## Failure-mode quick-ref

| Symptom                      | Likely cause                        | Fix layer               |
| ---------------------------- | ----------------------------------- | ----------------------- |
| Loop runs forever            | NL termination / no step cap        | harness                 |
| Retry storm during outage    | No breaker                          | breaker                 |
| Duplicate writes             | Idempotency key not preserved       | wrapper                 |
| Coordinator slow & expensive | Serial subagent execution           | coordinator             |
| Subagent leaked PII to model | Missing PostToolUse redact          | hook                    |
| Refund > $500 went through   | Policy in prompt only               | hook + org              |
| Resumed session drifted      | No staleness check / no version pin | session store           |
| Bills spike for one customer | Adaptive plan with no budget        | coordinator + cost gate |

---

## Numbers worth memorizing

- Subagent depth ≤ 2 levels usually
- Subagent tool roster ≤ 5 tools
- Step budget: 5-30 per loop typical
- Breaker: 5 failures / 30s window / 30-60s cooldown
- Retry: 3 attempts, base 0.5s, cap 30s, full jitter
- Session checkpoint: every turn (high-stakes), every N seconds (otherwise)
- Stale threshold: 1-4h chat / 24-48h investigation / days for projects

---

CS adjacencies you should recall on demand: reactor pattern,
liveness vs safety, exponential backoff with jitter, circuit breakers,
idempotency, leader/follower vs P2P, bulkhead pattern, map-reduce,
copy-on-write, HTN planning, AOP / middleware, reference monitors,
policy-as-code, event sourcing, WORM storage, session affinity.
