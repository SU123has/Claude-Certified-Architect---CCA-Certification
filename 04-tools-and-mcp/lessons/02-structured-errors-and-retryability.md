# Lesson 3.2 — Structured Error Responses & Retryability

> **Time:** ~30 min · **Covers:** sub-lesson 3.3.
>
> Tools fail. What the _model_ sees when they fail is just as important
> as what it sees when they succeed. This lesson codifies the envelope.

---

## 1. The Messages-API mechanism: `tool_result` with `is_error`

When a tool fails, you return the result block with `is_error: true`:

```python
{
  "role": "user",
  "content": [{
    "type": "tool_result",
    "tool_use_id": "<the id Claude emitted>",
    "is_error": True,
    "content": "<error description, structured or string>"
  }]
}
```

The model sees this and _decides_: try again with different arguments,
escalate, or stop. Crucially:

- **Always set `is_error: true`** on failures. Don't silently return
  empty/null on errors.
- **Include actionable content.** The model will use whatever you put
  there to decide next steps.
- **Pair `tool_use_id` with the original call.** Mis-pairing breaks the
  agent's mental model.

---

## 2. A structured error envelope

Don't return `"something went wrong"`. Return a **typed envelope** the
model can reason about:

```jsonc
{
  "isError": true,
  "errorCategory": "rate_limited",
  "isRetryable": true,
  "retryAfterSeconds": 5,
  "message": "Upstream search index is rate-limited. Retry shortly.",
  "context": {
    "endpoint": "search_invoices",
    "request_id": "req_abc123",
  },
}
```

Fields:

| Field               | Type    | Purpose                                                   |
| ------------------- | ------- | --------------------------------------------------------- |
| `isError`           | bool    | Always `true` here (matches `is_error` in `tool_result`). |
| `errorCategory`     | enum    | Discriminator (see §3).                                   |
| `isRetryable`       | bool    | "Should the model retry this call?"                       |
| `retryAfterSeconds` | int?    | Backoff hint (when retryable).                            |
| `message`           | string  | One-sentence human/model-readable cause.                  |
| `context`           | object? | Optional debug info (request IDs, validated arguments).   |

> The model's behavior changes on the _flags_ (`isRetryable`,
> `retryAfterSeconds`). The flags are the contract; everything else is
> commentary.

---

## 3. A canonical error taxonomy

A small enum that covers most real cases:

```python
ErrorCategory = Literal[
    "invalid_input",        # caller's fault: schema/semantic violation
    "not_found",            # entity doesn't exist
    "permission_denied",    # auth/scope insufficient
    "rate_limited",         # too many calls; retryable later
    "upstream_unavailable", # downstream service down; usually retryable
    "timeout",              # the call timed out; retryable
    "conflict",             # state conflict (already exists, version skew)
    "validation_failed",    # data the tool produced violated invariants
    "internal_error",       # uncategorized bug in the tool itself
]
```

Each category maps to a default `isRetryable`:

| Category               | `isRetryable` (default)         |
| ---------------------- | ------------------------------- |
| `invalid_input`        | **false** (fix the call first)  |
| `not_found`            | **false**                       |
| `permission_denied`    | **false** (don't loop on auth)  |
| `rate_limited`         | true (with `retryAfterSeconds`) |
| `upstream_unavailable` | true                            |
| `timeout`              | true                            |
| `conflict`             | depends; usually false          |
| `validation_failed`    | depends; document per tool      |
| `internal_error`       | true once, then escalate        |

> **CS adjacency — error taxonomies.** This is the same idea behind gRPC's
> `Status` codes (16 of them) and HTTP's status families (4xx/5xx). The
> goal is _machine-actionable_ errors: the _consumer_ (here, the model)
> can decide what to do without parsing prose. See
> [`../11-cs-system-design/lessons/cs04-systems-and-distribution/02-error-taxonomies.md`](../../11-cs-system-design/lessons/cs04-systems-and-distribution/02-error-taxonomies.md).

---

## 4. Mapping HTTP / SDK errors → envelope

When your tool wraps an external API, **translate at the boundary**:

| HTTP                  | Envelope `errorCategory`            |
| --------------------- | ----------------------------------- |
| 400                   | `invalid_input`                     |
| 401                   | `permission_denied`                 |
| 403                   | `permission_denied`                 |
| 404                   | `not_found`                         |
| 409                   | `conflict`                          |
| 422                   | `validation_failed`                 |
| 429                   | `rate_limited` (+ `retryAfter`)     |
| 5xx, timeout, network | `upstream_unavailable` or `timeout` |

The model _never_ sees `"HTTP 429"`. It sees `errorCategory: "rate_limited"`.
This decouples it from any particular protocol. Six months later when
you swap REST for gRPC, the model's behavior doesn't change.

---

## 5. What the model should do — and how to encode it

A well-designed agent loop reads `isRetryable`:

```python
def handle_tool_result(loop, tool_use_id, result_json):
    loop.append_tool_result(tool_use_id, result_json)
    if not result_json.get("isError"):
        return                                  # normal flow
    # Decide based on the envelope:
    if result_json["isRetryable"] and loop.attempts(tool_use_id) < MAX_TOOL_ATTEMPTS:
        loop.continue_()                        # let the model try again
        return
    # Non-retryable, OR exhausted retries: tell the model to stop trying.
    loop.append_user_text(
        "The previous tool call cannot be retried. "
        "Either change strategy or finalize your answer."
    )
```

Two things to notice:

- **The model isn't trusted to count retries.** The harness does. Bound
  retries per tool_use_id (and globally).
- On _non-retryable_ errors, you push an explicit user-channel hint so
  the model doesn't burn turns thrashing.

---

## 6. Hiding vs surfacing context

What goes into `message` and `context` is a security/UX trade-off:

- **Surface enough** for the model to choose a different strategy
  ("Filter `to_date` was after `from_date`; swap them and retry.").
- **Hide secrets**: API keys, internal hostnames, stack traces, PII.
- Log the redacted info under `context.request_id` and keep the full
  detail in your own observability stack.

> **Exam framing.** A common bad answer is "return the full stack trace
> in `message` so the model can debug." That's a data-leakage and
> prompt-injection risk (the stack can contain user-controlled strings).
> Sanitize.

---

## 7. Tool-side input validation = client-side `invalid_input`

Even though Claude's API validates `input_schema` for you, validate again
on your server. Why:

- The schema enforces _types_, not _semantics_: "from_date <= to_date"
  is your job.
- Your tool may be called by _non-LLM_ clients in the future. They will
  send wrong input; you need the same envelope path for them.

Pattern:

```python
def tool_search_invoices(input):
    try:
        args = SearchArgs.model_validate(input)
        if args.from_date and args.to_date and args.from_date > args.to_date:
            return error("invalid_input", "from_date > to_date", retryable=False)
    except ValidationError as e:
        return error("invalid_input", str(e), retryable=False)
    # ... actual call
```

`invalid_input` is **not retryable**. The model must fix its args; an
identical retry will fail identically.

---

## 8. Idempotency + errors

For tools with side effects (Module 02 L2.4), the error envelope must
**preserve idempotency-key semantics**:

- If the request was previously successful and the model retries with
  the same key → return the original success.
- If the request was previously _failed_ and the model retries → re-run
  _only if_ the failure was retryable; otherwise return the original
  failure envelope.

The tool tells the model "this is a deterministic retry; I will not
double-charge you" by returning the same `request_id` from the original
context.

---

## 9. Code outline — the tool wrapper pattern

```python
def make_tool(impl, name):
    def wrapped(input):
        request_id = str(uuid.uuid4())
        try:
            return {"isError": False, "data": impl(input)}
        except RateLimited as e:
            return _err("rate_limited", str(e), retryable=True,
                        retry_after=e.retry_after, request_id=request_id)
        except UpstreamDown:
            return _err("upstream_unavailable", "Upstream service down.",
                        retryable=True, request_id=request_id)
        except PermissionError as e:
            return _err("permission_denied", str(e), retryable=False,
                        request_id=request_id)
        except ValidationError as e:
            return _err("validation_failed", str(e), retryable=False,
                        request_id=request_id)
        except Exception:
            log.exception("tool %s failed", name)
            return _err("internal_error",
                        "Internal error; see request_id.",
                        retryable=False, request_id=request_id)
    return wrapped
```

This is the **anti-corruption layer** at the tool boundary: anything
that happens _inside_ is mapped to the envelope outside.

---

## 10. Mini-exercise

Classify the failure mode and assign `(errorCategory, isRetryable)`.
Answers in [`../exercises/README.md`](../exercises/README.md#e32).

1. The model passed `limit=10_000_000`.
2. The upstream search index returns 503.
3. The user's API token was revoked.
4. An invoice for `INV-9999` does not exist.
5. Claude calls `create_order` twice with the same idempotency key; second
   call sees the order already exists with **different** line items.
6. The tool's internal database query took 60s and was killed.

---

## 11. Copilot drill

> _"Design a structured error envelope for a tool that wraps Stripe's
> API. Show: the enum, the default retryability per category, the HTTP→
> category mapping, and how to redact secrets in `message`. Then write
> the Python wrapper."_

---

## 12. Key takeaways

- Tool failures use `tool_result` with `is_error=true` **plus** a
  structured envelope.
- Envelope = `errorCategory` + `isRetryable` + `retryAfterSeconds` +
  `message` + `context` (with redacted secrets).
- Categories form a small enum (~9 entries); each has a default
  retryability.
- Map external errors (HTTP / SDK) to the envelope at the boundary.
- Bound retries in the _harness_, not in the model.
- Sanitize messages; log full detail under `request_id`.

Next → [Lesson 3.3 — Tool distribution and focused agents](./03-tool-distribution.md)
