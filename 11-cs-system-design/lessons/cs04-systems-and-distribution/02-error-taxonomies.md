# CS4.2 — Error Taxonomies in Distributed Systems

> **Companion to:** Module 03 [Lesson 3.2](../../../04-tools-and-mcp/lessons/02-structured-errors-and-retryability.md).
>
> The error envelope from Lesson 3.2 isn't novel — it's a special case
> of a very well-trodden pattern: **typed, machine-readable errors at
> service boundaries**. Knowing the lineage helps you design good ones
> reflexively.

---

## 1. What "good" errors do

Three things, in order of importance:

1. **Tell the caller whether to retry.** This is _the_ decision the
   error must encode unambiguously. Everything else is colour.
2. **Tell the caller whose fault it is.** Caller's fault → fix the call.
   Callee's fault → wait or escalate. (4xx vs 5xx, in HTTP parlance.)
3. **Help humans debug** — request IDs, structured context, optional
   prose.

Errors that fail (1) cause infinite retry loops or premature give-ups.
Errors that fail (2) cause misdirected investigation.

## 2. The HTTP family — the original taxonomy

Five classes by leading digit:

| Class | Meaning          | Retryable by default? |
| ----- | ---------------- | --------------------- |
| 1xx   | informational    | n/a                   |
| 2xx   | success          | no need               |
| 3xx   | redirection      | follow                |
| 4xx   | **client error** | **NO** — fix the call |
| 5xx   | **server error** | **YES, with backoff** |

That single split (client vs server) covers ~80% of the design space.
Everything else is refinement.

### 2.1 Common 4xx and what they mean precisely

- **400 Bad Request** — the request is syntactically malformed.
- **401 Unauthorized** — no/invalid credentials.
- **403 Forbidden** — credentials valid, but caller can't do this.
- **404 Not Found** — resource doesn't exist (or you can't see it).
- **409 Conflict** — state conflict (already exists; version skew).
- **410 Gone** — resource intentionally deleted (vs 404's "unknown").
- **422 Unprocessable Entity** — syntax valid, semantics wrong.
- **429 Too Many Requests** — rate-limited; check `Retry-After`.

### 2.2 Common 5xx

- **500 Internal Server Error** — uncategorized server bug.
- **502 Bad Gateway** — upstream returned junk.
- **503 Service Unavailable** — temporary; retry-friendly.
- **504 Gateway Timeout** — upstream too slow.

> **CS adjacency — the "Postel" tension.** HTTP's status codes are
> intentionally coarse so any tool can route on them without parsing a
> body. That makes them great for _transport_ but insufficient for
> _application semantics_ (e.g., "the user lacks an unverified email"
> needs a body code, not 403 alone).

## 3. gRPC — Google's narrower, sharper taxonomy

gRPC ships **16 status codes**. They're a useful read because they
_replace_ HTTP's ambiguity:

| Code                  | Meaning (paraphrased)                               | Retryable       |
| --------------------- | --------------------------------------------------- | --------------- |
| `OK`                  | success                                             | n/a             |
| `CANCELLED`           | caller cancelled                                    | no              |
| `UNKNOWN`             | uncategorized                                       | maybe           |
| `INVALID_ARGUMENT`    | bad input                                           | no              |
| `DEADLINE_EXCEEDED`   | timeout                                             | yes             |
| `NOT_FOUND`           | entity missing                                      | no              |
| `ALREADY_EXISTS`      | dup create                                          | no              |
| `PERMISSION_DENIED`   | not allowed                                         | no              |
| `RESOURCE_EXHAUSTED`  | rate / quota                                        | yes             |
| `FAILED_PRECONDITION` | state wrong (e.g., empty bucket on delete)          | no              |
| `ABORTED`             | concurrency conflict; client should retry whole txn | yes (whole txn) |
| `OUT_OF_RANGE`        | seek past end                                       | no              |
| `UNIMPLEMENTED`       | method not supported                                | no              |
| `INTERNAL`            | server invariant broken                             | maybe           |
| `UNAVAILABLE`         | service down/transient                              | yes             |
| `DATA_LOSS`           | unrecoverable                                       | no              |
| `UNAUTHENTICATED`     | no/invalid creds                                    | no              |

Map this onto the MCP tool envelope from Lesson 3.2:

| gRPC                                    | MCP `errorCategory`    |
| --------------------------------------- | ---------------------- |
| `INVALID_ARGUMENT`                      | `invalid_input`        |
| `NOT_FOUND`                             | `not_found`            |
| `ALREADY_EXISTS` / `ABORTED`            | `conflict`             |
| `PERMISSION_DENIED` / `UNAUTHENTICATED` | `permission_denied`    |
| `RESOURCE_EXHAUSTED`                    | `rate_limited`         |
| `UNAVAILABLE`                           | `upstream_unavailable` |
| `DEADLINE_EXCEEDED`                     | `timeout`              |
| `FAILED_PRECONDITION` / `OUT_OF_RANGE`  | `validation_failed`    |
| `INTERNAL` / `UNKNOWN` / `DATA_LOSS`    | `internal_error`       |

The MCP enum is gRPC's idea, narrowed to the categories that matter for
an LLM client.

## 4. Bodies of `details`: structured error payloads

HTTP gives you a status code and a body. The industry has converged on
**RFC 7807 Problem Details for HTTP APIs**:

```jsonc
{
  "type": "https://example.com/probs/rate-limit",
  "title": "Rate limit exceeded",
  "status": 429,
  "detail": "100 requests/minute exceeded.",
  "instance": "/orders/abc",
  "retry_after": 5,
}
```

The fields `type`, `title`, `status`, `detail`, `instance` are the RFC.
Anything else is application-specific. The MCP envelope is essentially
Problem Details adapted for LLM consumption.

## 5. Retry policy _in the wild_

A canonical retry strategy across all these taxonomies:

1. If the error is _non-retryable_ (4xx-ish), **don't retry**. Surface.
2. If the error is _retryable_, retry with **exponential backoff +
   jitter**:
   - delay = `min(cap, base * 2^attempt)`
   - then multiply by `uniform(0.5, 1.5)`.
3. After N attempts, surface as a _capped_ error to the layer above
   (often switching category from `rate_limited` to `upstream_unavailable`
   or `internal_error`).
4. Each retry should carry **the same idempotency key** if any.

The model is a fragile retrier; the harness should own (1)-(4) and only
_tell_ the model when it's exhausted budget. This is why the agent loop
in
[`examples/02_error_envelope_and_agent_loop.py`](../../../04-tools-and-mcp/examples/02_error_envelope_and_agent_loop.py)
caps retries server-side.

## 6. Anti-patterns to avoid

- **Returning HTTP 200 with `{"error": "..."}`.** Now every caller has
  to parse the body to know. Don't do this.
- **Reusing the same status for many causes.** "500 — invalid input"
  is a lie; it tells the caller to retry when they should fix.
- **Putting secrets / PII in error messages.** Stack traces frequently
  include arguments; arguments frequently include PII.
- **Inconsistent error shape across endpoints.** Pick one envelope per
  service and stick to it.
- **No request_id.** With distributed systems you need a trace handle.
  Every error must carry one.

## 7. Take-aways

- The minimum a typed error must answer: **retry? whose fault?**
- HTTP gives you broad classes; gRPC narrows; Problem Details (RFC 7807)
  is the canonical body shape.
- MCP's `errorCategory` enum is gRPC-shaped, LLM-flavoured.
- Retries belong in the _harness/wrapper_, not the application's brain
  (and definitely not the LLM).
- Always carry a `request_id`; always sanitize messages.
