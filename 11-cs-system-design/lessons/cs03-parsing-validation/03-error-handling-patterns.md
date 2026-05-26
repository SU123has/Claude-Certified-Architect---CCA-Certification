# CS3.3 — Error-Handling Patterns: Result Types, Retries, Circuit Breakers

> Paired with Module 02 L2.4. ~20 minutes.

---

## 1. Three styles of error handling

| Style            | Mechanism                    | When it's right                                            |
| ---------------- | ---------------------------- | ---------------------------------------------------------- |
| **Exceptions**   | `raise` / `try/except`       | Truly exceptional cases.                                   |
| **Result types** | `Result[Ok, Err]` / `Either` | Expected failure modes (validation, parsing, "not found"). |
| **Sentinels**    | `None`, `-1`, `""`           | Cheap; loses information; avoid for new code.              |

Python defaults to exceptions. That's fine for _unexpected_ failures. For
**expected** failures — validation, "user not found," "the LLM returned
invalid JSON" — explicit result types are clearer, faster, and easier to
test.

### 1.1 Result type sketch

```python
from dataclasses import dataclass
from typing import Generic, TypeVar, Union

T = TypeVar("T"); E = TypeVar("E")

@dataclass(frozen=True)
class Ok(Generic[T]):
    value: T

@dataclass(frozen=True)
class Err(Generic[E]):
    error: E

Result = Union[Ok[T], Err[E]]

def parse_amount(s: str) -> Result[float, str]:
    try:
        return Ok(float(s.replace(",", "")))
    except ValueError as e:
        return Err(f"invalid amount: {s!r} ({e})")
```

Callers `match` on the result:

```python
match parse_amount(x):
    case Ok(v):   handle(v)
    case Err(msg): log(msg); raise BadInput(msg)
```

Why this matters in LLM apps: validation, retries, and reviewer verdicts
are **expected** outcomes that you branch on. Encoding them in the type
system makes branches explicit and testable.

> **Anti-pattern.** `try: ...; except Exception: pass` to "make the test
> pass." Code that swallows exceptions hides real bugs. If you don't know
> what to do on failure, _propagate_, don't swallow.

---

## 2. Retry policies

A clean retry has four knobs:

1. **What to retry.** _Transient_ errors only: HTTP 429/5xx, network
   timeouts, validation errors with feedback. **Never retry** permission
   errors, 4xx-other, or schema violations without changing the input.
2. **Max attempts.** Bound. Always.
3. **Backoff.** Exponential with **jitter** to avoid thundering herd.
4. **Termination.** What to do _after_ the bound: escalate, fall back,
   raise.

```python
import random, time

def retry(fn, *, max_attempts=4, base=0.5, max_delay=8.0,
          retry_on=(TimeoutError,)):
    for i in range(max_attempts):
        try:
            return fn()
        except retry_on as e:
            if i == max_attempts - 1:
                raise
            delay = min(max_delay, base * 2 ** i)
            time.sleep(delay + random.uniform(0, delay / 2))   # jitter
```

Don't conflate **transport retry** (network) with **validation retry**
(LLM output wrong). They're two different layers (Module 02 L2.4 §5).

---

## 3. The thundering-herd problem

If 10,000 clients retry simultaneously after an outage, they recreate the
outage. **Jitter** spreads them out:

- Full jitter: `delay = random.uniform(0, exponential_max)`.
- Equal jitter: `delay = exp_max/2 + random.uniform(0, exp_max/2)`.

Tested AWS recommendation: full jitter. It's the default in good clients.

---

## 4. Circuit breakers

After N consecutive failures to a dependency, **stop calling it** for a
cooldown. Otherwise you keep generating slow failures and contribute to
the outage.

State machine:

```
CLOSED ──errors_over_threshold──▶ OPEN
  ▲                                 │
  │                                 │ cooldown elapsed
  │                                 ▼
  └──one_success──────────────── HALF_OPEN
                                    ▲
                                    │ test request
```

- **CLOSED** — normal traffic.
- **OPEN** — all calls fail fast (no real attempt).
- **HALF_OPEN** — let a single test request through; if it succeeds,
  close; if not, re-open.

For LLM apps: Anthropic occasionally rate-limits or has incidents. A
breaker around your LLM client (or the specific tool calls) prevents a
local outage from turning into your-system-wide hammering.

### 4.1 When _not_ to use a breaker

- For _user-initiated_ requests where instant failure is worse than
  delayed failure.
- Inside a workflow where the next step depends on the result; better to
  fail-fast at the API boundary and surface the error.

---

## 5. Idempotency keys (revisited)

Module 02 L2.4 introduced these. The full pattern:

1. Client generates an idempotency key per _logical_ operation
   (`uuid4()`, often).
2. Server stores `(key → result)` for some TTL.
3. Retries with the same key return the original result without
   re-executing.

Critical for _side-effecting_ tools (charge, send email). Without it,
retries multiply the side effect.

Idempotency + retry + breaker together give you a clean recipe for
"safe to retry under arbitrary failure modes."

---

## 6. Composing the patterns

```
[ User request ]
      │
      ▼
[ Idempotency middleware ]  ← look up by Idempotency-Key
      │
      ▼
[ Validation ]              ← return early on bad input
      │
      ▼
[ Circuit breaker ]
      │
      ▼
[ Retry w/ backoff ]
      │
      ▼
[ LLM call ]                ← internally: validation-retry loop
      │
      ▼
[ Result type ]
      │
      ▼
[ Caller branches: Ok / Err ]
```

Each layer has one job. Each is independently testable. Each can be
disabled in dev for ergonomic debugging. This is the "boring middleware
stack" you should aim for around any LLM dependency.

---

## 7. Mini-exercise

Classify each failure mode and assign a handling strategy:

| Failure                                      | Strategy                                                |
| -------------------------------------------- | ------------------------------------------------------- |
| HTTP 429 from Anthropic                      | retry + backoff                                         |
| Schema validation fails on tool input        | validation-retry w/ feedback                            |
| Tool call to a 3rd-party returns 500         | retry + circuit breaker                                 |
| User supplied a malformed JSON file          | return `Err`; no retry                                  |
| Sum-of-line-items ≠ total_amount             | bounded retry; then escalate                            |
| Anthropic returns `stop_reason="max_tokens"` | retry with `max_tokens × 2` (bounded)                   |
| Auth token expired (401)                     | refresh token; **no** retry of the LLM call before that |

---

## 8. Resources

- "Exponential Backoff And Jitter" — AWS Architecture Blog.
- Michael Nygard, _Release It!_ — circuit breakers, bulkheads, timeouts.
- Stripe API docs on idempotency keys (production-grade reference).

End of CS3 block. **Take CS-Quiz A** (foundations + DbC + parsing).

Next CS block → `cs04-systems-and-distribution/` (paired with Module 03+04).
