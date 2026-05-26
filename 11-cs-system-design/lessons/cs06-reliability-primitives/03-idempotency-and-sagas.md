# CS6.3 — Idempotency and exactly-once illusions

The TL;DR you'll re-discover the hard way if you don't already know
it:

> **"Exactly-once" delivery does not exist on the wire. You get "at
> least once" with idempotency, or "at most once" with possible
> loss. Pick one. Then make it look exactly-once at the application
> layer."**
> — paraphrased from Tyler Treat, _You Cannot Have Exactly-Once
> Delivery_

## The two generals

Two parties communicating over a lossy channel cannot agree on a
single coordinated action without acknowledgements; acknowledgements
can be lost too. Proven impossible (Akkoyunlu et al., 1975). All real
systems work around this by:

1. **Retrying** until acknowledged (at-least-once), AND
2. **Deduplicating** at the receiver (idempotency keys), THUS
3. **Looking** exactly-once to the application.

## Idempotency in HTTP semantics

Per RFC 9110:

- **Safe methods:** GET, HEAD, OPTIONS, TRACE — no side effects.
  Trivially idempotent.
- **Idempotent methods:** PUT, DELETE — repeating them yields the
  same final state as doing them once.
- **Non-idempotent:** POST, PATCH — may create or change state on
  each call. Need an idempotency key.

A `POST /refunds` is unsafe to retry blindly. A `POST /refunds` with
`Idempotency-Key: <uuid>` is safe to retry; the server returns the
same response for that key.

## Idempotency key lifecycle

```
1. Caller generates UUID v4 BEFORE first send.
2. Caller persists (key, request) locally (so it survives a crash).
3. Caller sends; on timeout / 5xx → retry with SAME key.
4. Server, on receive:
   a. Look up key in dedup store.
   b. If exists with same request hash: return cached response.
   c. If exists with different request: return 409 Conflict.
   d. If absent: process, store (key, hash, response), return.
5. Server retains keys for a TTL (e.g., 24h) then expires.
```

Notes:

- **Key has to come from the caller**, not the server. Server can't
  dedupe a request it never saw.
- **Hash the canonical request body** to detect "key reuse with
  different payload" — symptom of a buggy caller.
- **Store response, not just `processed: true`** so retries return
  the same data (idempotent in the API-shape sense, not just in
  side-effects).
- **TTL** must be longer than any reasonable retry horizon. 24h is
  industry standard for payments / commerce.

## Idempotency in the agent

In an agentic loop, **the wrapper generates and persists the key**;
the model never sees it. Specifically:

```
on first attempt:
    key = uuid4()
    persist(tool_use_id, key)            # so crash-recovery reuses it
    args["idempotency_key"] = key
    send to upstream

on retry (same tool_use_id):
    key = lookup(tool_use_id)            # SAME key
    args["idempotency_key"] = key
    send to upstream
```

Why not let the model do this? Because:

- Models forget keys across compactions.
- Models can't reliably uphold "same key on retry" invariants.
- Keys are infra plumbing, not reasoning content.

## Bonus: idempotency for _reads_

Reads are naturally idempotent. The interesting case is **caching**:
a deterministic, side-effect-free read can be memoized at the wrapper
layer. Use sparingly — staleness is a real cost.

## Anti-patterns

- **Using a primary key as idempotency key.** PK can collide
  legitimately; idempotency key must be globally unique to the
  _operation attempt_.
- **Server-generated idempotency keys.** Defeats the point — the
  server didn't see the lost request.
- **No TTL on dedup store.** Storage grows forever; OOM at the worst
  time.
- **Retrying with a fresh key.** Now you have two operations.

## Connection to sagas

A saga step's `do` and `undo` actions should each be **independently
idempotent**. If `cancel_flight` is called twice (e.g., recovering
from a compensation crash), the second call should observe "already
cancelled" and succeed without doing extra work.

## Further reading

- Stripe Docs, _Idempotency_
- Tyler Treat, _You Cannot Have Exactly-Once Delivery_
- Pat Helland, _Idempotence Is Not a Medical Condition_ (CIDR 2012)
- RFC 9110 (HTTP semantics), §9.2.2
