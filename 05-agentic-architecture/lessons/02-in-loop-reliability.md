# Lesson 4.2 — In-Loop Reliability: Retries, Backoff, Circuit Breakers, Idempotency

> **Time:** ~35 min · **Covers:** sub-lesson 4.4.
>
> Tools fail. Networks blip. APIs rate-limit. Your agent's reliability
> equals the reliability of its weakest tool minus your retry hygiene.
> This lesson is the retry hygiene.

---

## 1. The reliability stack

Four layers, from the most-local to the most-global, each catching
different failure shapes:

| Layer                          | Catches                         | Module   |
| ------------------------------ | ------------------------------- | -------- |
| Schema validation              | invalid input / shape errors    | M03 L3.1 |
| Tool wrapper (envelope)        | typed errors with retry hints   | M03 L3.2 |
| **Retry policy (this lesson)** | transient failures, rate limits | L4.2     |
| **Circuit breaker**            | persistent upstream outages     | L4.2     |
| Agent loop step cap            | runaway behavior                | L4.1     |

You want **all four**. None of them subsumes the others. (Schema
catches "syntactically wrong"; envelope catches "this specific call
failed for _that_ reason"; retry handles "try the same thing again
later"; circuit breaker handles "stop trying altogether for a while";
step cap handles "the model decided to keep going forever".)

---

## 2. Exponential backoff with jitter — the canonical pattern

The textbook formula:

$$
\text{delay}_n = \min(\text{cap},\ \text{base} \cdot 2^{n}) \times U(0.5,\ 1.5)
$$

Where:

- `base` = initial delay (e.g., 0.5s).
- `n` = retry attempt index (0-based).
- `cap` = ceiling so worst-case is bounded (e.g., 30s).
- `U(0.5, 1.5)` = uniform jitter; prevents thundering-herd.

Concrete example (`base=0.5`, `cap=30`):

| attempt | raw delay | with jitter (typical) |
| ------- | --------- | --------------------- |
| 0       | 0.5       | 0.25 – 0.75           |
| 1       | 1.0       | 0.5 – 1.5             |
| 2       | 2.0       | 1.0 – 3.0             |
| 3       | 4.0       | 2.0 – 6.0             |
| 4       | 8.0       | 4.0 – 12.0            |
| 5       | 16.0      | 8.0 – 24.0            |
| 6+      | 30.0      | 15.0 – 30.0 (capped)  |

### 2.1 Three jitter strategies

- **Full jitter:** `delay = U(0, raw)`. Most random; fastest dispersal;
  occasionally too fast.
- **Equal jitter:** `delay = raw/2 + U(0, raw/2)`. Conservative.
- **Decorrelated jitter:** `delay = U(base, prev*3)` capped. Used by
  AWS SDK.

Default to **full jitter** unless you have a specific reason.

> **CS adjacency — thundering herd.** If 1,000 clients all back off
> exactly 2s after the same outage, they all hit the recovering server
> at t=2s. Jitter spreads them; the server recovers gracefully. This
> is _load-shedding by randomization_.

---

## 3. What to retry vs what to give up on

From Module 03 L3.2's taxonomy:

| Category               | Retry?            | Notes                              |
| ---------------------- | ----------------- | ---------------------------------- |
| `invalid_input`        | **NO**            | Same input → same error            |
| `not_found`            | **NO**            | Entity won't appear                |
| `permission_denied`    | **NO**            | Auth must change                   |
| `conflict`             | **NO**            | State conflict; semantic           |
| `validation_failed`    | **NO**            |                                    |
| `rate_limited`         | **YES**           | Use `retryAfterSeconds` if present |
| `upstream_unavailable` | **YES**           | Exponential backoff                |
| `timeout`              | **YES**           | But shrink the request first       |
| `internal_error`       | **YES (limited)** | Cap to 1-2 retries; then escalate  |

**Never** retry non-retryable errors. That's the most common bug.

---

## 4. Two retry locations — and which to prefer

You can retry in two places:

### 4.1 Inside the tool wrapper

```python
def search_with_retries(args):
    for attempt in range(3):
        result = upstream_search(args)
        if result.ok or not result.retryable:
            return result
        sleep(delay(attempt))
    return result
```

**Pros:** model never sees the transient error; faster recovery.
**Cons:** model gets _no signal_ to adapt; if 3 retries fail, it's a
hard failure with no chance to change strategy.

### 4.2 Inside the agent loop

The model sees the error envelope, decides to retry. Harness counts
retries.

**Pros:** model can adapt (try different args). Higher-level recovery.
**Cons:** more turns; more cost.

### 4.3 The pragmatic split

- **Retry at the wrapper** for _trivial_ transients: a single network
  blip, one 429. Bound to 1-2 attempts with short delays.
- **Surface to the loop** for anything that requires a strategy
  change or for systemic outages (your wrapper retries failed; the
  loop sees an unrecoverable envelope and the model can decide to try
  a different tool, ask the user, or give up).

Most production tools do _both_.

---

## 5. Circuit breakers

When an upstream is _down_, retrying is harmful: you waste latency on
calls you know will fail and you delay your own caller's failure
notification.

**Pattern (Hystrix-style):** a per-tool finite state machine.

```mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: failure_count ≥ threshold (in window)
    Open --> HalfOpen: cooldown elapsed
    HalfOpen --> Closed: probe succeeded
    HalfOpen --> Open: probe failed
```

States:

- **Closed** — normal; calls pass through; failures counted in a
  rolling window.
- **Open** — fail-fast; every call short-circuits to an error envelope
  _immediately_. Cooldown timer running.
- **Half-Open** — let _one_ call through. If it succeeds → Closed
  again. If it fails → back to Open with a fresh cooldown.

### 5.1 Threshold + cooldown numbers

Typical values:

- Threshold: **5 failures in 30 seconds** OR **>50% failure rate over
  20 calls**.
- Cooldown: **30-60 seconds** for non-critical; **5-15 minutes** for
  expensive APIs.
- Half-open probe: 1 call (not a flood).

### 5.2 Returning the envelope on Open

When the breaker is Open and the tool is called, _don't_ call the
upstream. Return immediately:

```jsonc
{
  "isError": true,
  "errorCategory": "upstream_unavailable",
  "isRetryable": false, // local cooldown active
  "message": "Circuit breaker open for upstream X; cooldown 24s remaining.",
  "context": { "breaker_state": "open" },
}
```

Note: `isRetryable` becomes **false** while the breaker is open. The
model shouldn't keep banging on the door. Surface to the user instead.

---

## 6. Idempotency keys in the retry path

(Recap from
[CS4.3](../../11-cs-system-design/lessons/cs04-systems-and-distribution/03-idempotency-at-scale.md).)

When you retry a side-effecting tool, **reuse the original idempotency
key**. The pattern:

```python
def create_invoice_call(args):
    args = {**args, "idempotency_key": args.get("idempotency_key") or new_uuid()}
    for attempt in range(3):
        result = upstream.create(args)
        if result.ok or not result.retryable:
            return result
        sleep(delay(attempt))
    return result
```

The key is _generated at the wrapper boundary_, persisted with the
intent, and reused for every retry. The model never sees it.

---

## 7. Putting it together: the well-formed retry policy

```python
@dataclass
class RetryPolicy:
    max_attempts: int = 3
    base_delay: float = 0.5
    cap: float = 30.0
    retryable_categories: frozenset[str] = frozenset({
        "rate_limited", "upstream_unavailable", "timeout", "internal_error"
    })

    def delay(self, attempt: int) -> float:
        raw = min(self.cap, self.base_delay * (2 ** attempt))
        return random.uniform(0, raw)         # full jitter

    def should_retry(self, envelope, attempt) -> bool:
        return (envelope.get("isError")
                and envelope.get("errorCategory") in self.retryable_categories
                and envelope.get("isRetryable", True)
                and attempt < self.max_attempts)
```

Combine with a `CircuitBreaker` per tool. The wrapper consults both.

We'll implement and test this in
[`examples/02_retry_and_circuit_breaker.py`](../examples/02_retry_and_circuit_breaker.py).

---

## 8. Observability: what to log per retry

Every retry attempt should emit a structured event:

```jsonc
{
  "tool": "search_invoices",
  "attempt": 2,
  "delay_seconds": 1.34,
  "previous_error_category": "rate_limited",
  "circuit_breaker_state": "closed",
  "request_id": "req_abc",
}
```

Metric counters worth maintaining:

- `tool.<name>.calls{outcome=success|<category>}`
- `tool.<name>.retries`
- `tool.<name>.breaker_state_seconds{state=closed|open|half_open}`
- `agent.steps_per_run` (histogram)

If retries are spiking, you'll see it long before users complain.

---

## 9. Failure modes worth memorizing

- **Retrying non-retryable errors.** Burns tokens and time, fixes
  nothing.
- **No jitter.** Thundering herd; correlated retries hammer recovering
  services.
- **Unbounded retries.** A "retry until success" pattern is an outage
  amplifier.
- **Same idempotency key not preserved.** Duplicate side effects.
- **Circuit breaker without half-open probe.** Stays Open forever
  even after recovery.
- **Retry policy in the system prompt.** "If the tool fails, please
  try again." The model is not a reliable retrier.

---

## 10. Mini-exercise

For each, choose the correct retry/breaker action:
[`../exercises/README.md`](../exercises/README.md#e42).

1. Tool returns `permission_denied` on attempt 1.
2. Tool returns `rate_limited` with `retryAfter:10` on attempt 1.
3. Tool has returned `upstream_unavailable` 8 times in 20 seconds.
4. Circuit breaker is Open; cooldown elapsed; you have one call queued.
5. Tool returns `internal_error` 4 times in a row.
6. Tool returns `timeout` on attempt 1; the request had a huge payload.

---

## 11. Copilot drill

> _"Design a retry policy and circuit breaker for an LLM tool that
> wraps OpenAI's API (yes, we're calling another LLM as a tool).
> Specify: which categories are retryable, jitter strategy, breaker
> thresholds + cooldown, and how you preserve idempotency for
> long-running streaming requests. Provide the Python class."_

---

## 12. Key takeaways

- Retry policy = exponential backoff + **full jitter** + category-
  aware retryability.
- **Never retry** `invalid_input`, `not_found`, `permission_denied`,
  `conflict`, `validation_failed`.
- **Circuit breakers** stop calls _during_ known outages: Closed → Open
  → Half-Open. The breaker's envelope says `isRetryable: false`.
- Idempotency key generated and persisted at the wrapper; reused
  across retries.
- Both the wrapper _and_ the agent loop participate in retries;
  wrapper for trivial transients, loop for strategy changes.

→ Take **[Quiz Q6](../quiz.md#quiz-q6--agentic-loop--in-loop-reliability)** now.

Next → [Lesson 4.3 — Multi-agent topology: hub-and-spoke vs flat](./03-multi-agent-topology.md)
