# CS6 — Reliability primitives (backoff, breakers, idempotency, sagas)

**Maps to Module 04 lessons 4.1, 4.2 (in-loop reliability).**

The retry policy and circuit breaker you just built are stock
distributed-systems plumbing. This companion track gives you the
academic & operational provenance, so you can defend the choices on
the exam and in a postmortem.

## 1. Why naive retries break the world

A 1990s anecdote (the "AWS Black Friday 2002" story, widely retold):
service slows down → callers retry → each caller now generates 3×
the load → service slows more → more retries → cascading collapse.
Marc Brooker's "Timeouts, retries and backoff" (AWS Builders' Library)
formalizes the failure mode: **retries amplify load precisely when the
system can least handle it.**

The minimal mitigations:

1. **Exponential backoff** — delay between attempts doubles each time.
2. **Jitter** — randomize the delay to _decorrelate_ clients.
3. **Bounded attempts** — surface failure to the caller eventually.
4. **Caller-context budgets** — total time/cost, not just attempt count.

## 2. Jitter — three variants

```
delay_n = base * 2^n                  # exponential, no jitter (BAD: synchronized retries)
delay_n = base * 2^n + uniform(0,b)   # additive jitter (OK)
delay_n = uniform(0, base * 2^n)      # full jitter (BEST, common default)
delay_n = uniform(base, base * 2^n)   # equal jitter (variant of full)
```

Marc Brooker's blog ("Exponential Backoff And Jitter", 2015) empirically
shows **full jitter gives the lowest 99th-percentile completion time
and the lowest server load** under simulated retry storms. **Use full
jitter** unless you have a reason not to.

## 3. Circuit breaker

The pattern is from Michael Nygard's _Release It!_ (2007). Three states:

- **Closed.** All calls flow; failures counted within a rolling
  window.
- **Open.** All calls short-circuit with a fast failure. Cooldown
  timer running.
- **Half-Open.** Cooldown elapsed; admit a single probe. Probe
  succeeds → Closed; probe fails → Open with fresh cooldown.

Why it exists: **isolate** the rest of the system from a slow / failing
upstream. Naive retries during an outage are worse than fast failure.

Thresholds: typical defaults 5 failures / 30s / 30-60s cooldown.
Tune per-tool. **Don't share** one breaker across unrelated upstreams.

Half-Open is the genius bit: you find out the upstream is recovered
_without_ re-creating the storm. Compare to "exponential backoff at
each caller independently" which is worse (uncoordinated, slower to
converge).

## 4. Idempotency keys

A network blip mid-request: did the server see it? You don't know.
Naive retry → duplicate write. Fix: **idempotency key**, generated
once at the caller, sent with every retry. Server stores keys for ~24h;
duplicate key = return cached result without re-applying.

Implementation:

- Caller generates UUID v4 at the **first** call attempt.
- Persist alongside the request _before_ sending (so retries after a
  process crash also reuse it).
- Server stores `(key, request_hash, response)` for a TTL.
- Server returns `409 Conflict` if same key, different request.

Stripe's docs are the canonical reference; the RFC draft
("draft-ietf-httpapi-idempotency-key") is approaching standard.

## 5. Sagas: compensation when atomicity is impossible

Multi-step workflow that can't be a single transaction (different
services, no distributed XA). Each step has a **compensating action**:

```
book_flight        ↔  cancel_flight
charge_card        ↔  refund_card
reserve_hotel      ↔  release_hotel
```

If step 5 fails, run compensations 4 → 3 → 2 → 1 in reverse.
Two flavors:

- **Choreography** — each service publishes events; others react.
  Loosely coupled; hard to debug.
- **Orchestration** — a saga coordinator owns the state machine.
  Easier to understand; matches the agent-coordinator pattern.

Sagas are the natural shape of agentic workflows that touch multiple
external systems. The **coordinator IS the orchestrator**; tool
results are events; failures fire compensations.

## 6. Operational rules of thumb

- **Never retry without backoff.**
- **Never retry without a budget** (attempts, total time, cost).
- **Never retry non-retryable categories** (4xx auth, validation,
  not-found).
- **Always pair retry with idempotency for writes.**
- **Always pair retry with a breaker** so the storm self-limits.
- **Bound concurrency upstream** (semaphore at caller).
- **Observability:** count retries, breaker transitions, idempotency
  cache hits.

## 7. Connect to the agentic loop

| Reliability primitive | Where it lives in the agent                  |
| --------------------- | -------------------------------------------- |
| Backoff + jitter      | `RetryPolicy` in tool wrapper                |
| Circuit breaker       | `CircuitBreaker` per upstream                |
| Idempotency key       | Generated in `ReliableTool`; reused on retry |
| Saga                  | The coordinator + compensating tools         |
| Bounded concurrency   | Coordinator's executor semaphore             |

You don't have to invent these. You **must** recognize them on the
exam — they show up disguised in scenario questions.

## Further reading

- Marc Brooker, _Exponential Backoff And Jitter_ (AWS Builder's Library)
- Michael Nygard, _Release It!_ — chapters on Circuit Breaker, Bulkhead
- Pat Helland, _Life Beyond Distributed Transactions_ (sagas, idempotency)
- Tyler Treat, _You Cannot Have Exactly-Once Delivery_ — why idempotency is the answer
