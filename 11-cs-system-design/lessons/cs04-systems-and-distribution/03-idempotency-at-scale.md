# CS4.3 — Idempotency at Scale

> **Companion to:** Module 03 Lessons 3.2 and 3.5.
>
> Whenever a tool has side effects _and_ may be retried (by a network
> retrier, a queue, or a model), it must be **idempotent on retries**.
> Otherwise you double-charge customers, double-create orders, send the
> same email twice. This is one of those topics where a few crisp
> mental models pay off forever.

---

## 1. Idempotent ≠ pure

- **Pure** = no side effect.
- **Idempotent** = side effect happens **at most once** for a given
  _request identity_; subsequent calls with the same identity yield the
  same response without re-performing the effect.

`GET /thing` is _pure_. `PUT /thing/x with body {…}` should be _idempotent_:
overwriting twice is the same end state. `POST /charge` is _neither_ by
default — that's why you bolt on an **idempotency key**.

## 2. The idempotency-key pattern (Stripe-style)

A widely-copied protocol:

1. Client generates a UUID (or other unique key) per _intent_: not per
   network attempt.
2. Client sends `Idempotency-Key: <uuid>` (header) or `idempotency_key`
   field.
3. Server stores `(key → outcome)` after the first successful or
   permanent-failure response.
4. On any retry with the same key:
   - If a prior **success** is stored, return it verbatim. Don't re-run.
   - If a prior **permanent failure** is stored, return it verbatim.
   - If a prior **in-flight** marker is stored (request still
     processing), return `409` or wait briefly.
   - If the **body differs** from the original, return `422 conflict` —
     same key, different payload is a bug.
5. Key retention: at least 24 hours; longer for higher-stakes operations.

### 2.1 What goes in "outcome"?

Whatever the original response was: status code, headers, body. The
goal is **byte-for-byte replay** so the client cannot distinguish a
retry from the original.

### 2.2 In-flight handling

The trickiest case. Two concurrent calls with the same key:

- **Pessimistic**: row-lock on insert; the second blocks until the first
  finishes; both return the same response.
- **Optimistic**: insert the key with state `pending`; second call sees
  `pending` and returns `409` immediately; client should poll or wait.

Stripe uses optimistic + a "wait briefly" tier. The implementation
detail matters less than picking one and documenting it.

## 3. Exactly-once vs at-least-once vs at-most-once

Terminology that the exam loves to test:

- **At-most-once**: send and forget; retries off. The effect happens 0
  or 1 times. Suitable for non-critical logs.
- **At-least-once**: retry until ack. The effect happens 1+ times.
  _Most queues are at-least-once._ Suitable for idempotent consumers.
- **Exactly-once**: the effect happens exactly 1 time. Achievable only
  by combining at-least-once delivery with idempotent processing,
  i.e., the idempotency-key pattern.

> **"Exactly-once" is a _property of the system_, not the delivery
> mechanism.** Kafka/SQS deliver at-least-once; _you_ make the consumer
> idempotent.

## 4. Dedupe windows

You can't keep idempotency keys forever — the table grows linearly.
Choose a **dedupe window**:

- Stripe: 24h.
- Email senders: ~1–7d.
- Financial settlement: months (with archival).

Outside the window, a retry with the same key will be treated as a new
intent. That's why the _client_ must also implement an upper bound on
retries — never retry forever.

## 5. Idempotency in LLM tools

Back to MCP land. Three concrete consequences:

1. Any tool that creates / modifies state needs an `idempotency_key`
   field in its input schema. Pass-through to the upstream service when
   possible; otherwise enforce server-side.
2. The model is _not_ a reliable key generator. Generate the key in the
   harness, hand it to the model in context for that turn, or hide it
   entirely.
3. Failures must preserve idempotency semantics:
   - `409 Conflict` (different body for same key) → envelope
     `errorCategory: "conflict"`, **not retryable**, message tells the
     model the key was reused with new args.
   - `429 Rate Limit` on retry → envelope `errorCategory: "rate_limited"`;
     _the same key_ should be used on the next retry.

## 6. Schema sketch

A canonical idempotency-aware create:

```jsonc
{
  "name": "create_invoice",
  "input_schema": {
    "type": "object",
    "additionalProperties": false,
    "properties": {
      "customer_id": { "type": "string", "pattern": "^cus_[A-Za-z0-9]+$" },
      "amount_minor": { "type": "integer", "minimum": 1, "maximum": 100000000 },
      "currency": { "type": "string", "enum": ["USD", "EUR", "GBP", "INR"] },
      "idempotency_key": {
        "type": "string",
        "description": "UUIDv4. Must be unique per logical create attempt.",
        "minLength": 32,
        "maxLength": 64,
      },
    },
    "required": ["customer_id", "amount_minor", "currency", "idempotency_key"],
  },
}
```

Server-side handling:

```python
def create_invoice(args):
    key = args["idempotency_key"]
    if (prior := store.get(key)) is not None:
        if prior.request_body == args:
            return prior.response   # replay
        raise ConflictError("idempotency key reused with different body")
    response = _do_create(args)
    store.set(key, args, response, ttl_hours=24)
    return response
```

## 7. Take-aways

- **Idempotent on retries** is the bare minimum for any side-effecting
  tool.
- Use a **client-generated idempotency key** per intent (not per attempt).
- Persist `(key → outcome)` with a documented retention window.
- Exactly-once = at-least-once delivery + idempotent consumer.
- In LLM-driven systems, **the harness generates and tracks keys**;
  the model is not a reliable retrier.
- Same key + different body = `conflict`, never silently re-do.
