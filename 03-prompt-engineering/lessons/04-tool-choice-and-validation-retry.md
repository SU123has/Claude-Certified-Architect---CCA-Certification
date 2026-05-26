# Lesson 2.4 — `tool_choice` Modes and Validation-Retry Loops

> **Time:** ~30 min · **Covers:** sub-lessons 2.7 + 2.8 of the module README.
>
> Lesson 2.3 taught you the _shape_ (tool + schema). This lesson teaches
> you the _control flow_: when to force, when to let the model choose,
> and how to recover when the output still doesn't validate.

---

## 1. The four `tool_choice` modes

When you pass `tools=[...]` to a Claude request, you can also pass a
`tool_choice` argument that controls _whether and which_ tool the model
is allowed to call.

| `tool_choice`                                | Meaning                                                | When to use                                                                                        |
| -------------------------------------------- | ------------------------------------------------------ | -------------------------------------------------------------------------------------------------- |
| _(omitted)_ or `{"type": "auto"}`            | Model decides whether & which tool to call.            | General-purpose agents.                                                                            |
| `{"type": "any"}`                            | Model **must** call **some** tool (of any registered). | "Use _one_ of these tools" workflows.                                                              |
| `{"type": "tool", "name": "record_invoice"}` | Model **must** call exactly this tool.                 | Structured-output extraction.                                                                      |
| `{"type": "none"}`                           | Model **must not** call any tool — text only.          | When you want forced prose; mid-loop you may toggle to this for the _final_ user-visible response. |

### 1.1 The decision rule

> **If you need guaranteed structured output, force the specific tool.**
> If the model is an _agent_ picking among several capabilities, use
> `auto` (default).

Concrete examples:

- Batch JSON extraction pipeline → `{"type": "tool", "name": "..."}`.
- Customer-support agent that may search docs or look up an order →
  `auto`.
- "End the conversation with a friendly natural-language reply" — turn
  _tool_choice_ to `"none"` for that final call so the model can't
  re-invoke a tool.
- "The model must do _something_ — search, escalate, or summarize" →
  `"any"`.

### 1.2 What forcing actually does

When you force a tool, the model **always** returns a `ToolUseBlock` with
input that the API has constrained to the schema. The `stop_reason` will
be `"tool_use"`. The model is _not_ asked "should I call a tool?"; it
proceeds straight to "what arguments?".

This eliminates a whole class of bugs at the cost of a small bit of
flexibility — almost always the right trade for extraction tasks.

---

## 2. The validation-retry loop

Even with forced tool use, the _contents_ may still be wrong:

- Required field missing (e.g., model returned `null`).
- Constraint violated (`quantity` is `-1`).
- A `"other"`-enum case used when the value is actually known (lazy
  extraction).
- Total doesn't match the sum of line items (semantic, not schema).

The recipe is the same as for any other unreliable subsystem: **retry,
but with strictly more information than last time.**

### 2.1 The pattern

```
1. Call the model with the tool forced.
2. Parse + validate the returned `tool_use.input`.
3. If valid → done.
4. If invalid:
   a. Format the validation errors as a tool_result message.
   b. Append it to the conversation.
   c. Call the model again (tool still forced).
5. Bound retries (e.g., max 2).
6. After bound, escalate (raise / route to human).
```

The crucial detail is **step 4a**: you don't just retry; you give the
model the _specific errors_. This turns a stateless retry into a guided
correction.

### 2.2 Reference implementation

```python
from pydantic import BaseModel, ValidationError

class Invoice(BaseModel): ...  # as in Lesson 2.3

def extract_invoice(client, raw_text, *, max_retries=2):
    messages = [{"role": "user", "content": raw_text}]
    for attempt in range(max_retries + 1):
        msg = client.messages.create(
            model="claude-sonnet-4-5", max_tokens=2000, temperature=0.0,
            system="Extract invoice fields. Call record_invoice once.",
            tools=[record_invoice_tool],
            tool_choice={"type": "tool", "name": "record_invoice"},
            messages=messages,
        )
        if msg.stop_reason != "tool_use" or not msg.tool_uses:
            raise RuntimeError(f"Expected tool_use; got {msg.stop_reason}")
        (call,) = msg.tool_uses
        try:
            return Invoice.model_validate(call.input)
        except ValidationError as e:
            if attempt == max_retries:
                raise
            # Append assistant turn (the tool_use) + a corrective tool_result.
            messages.append({"role": "assistant", "content": msg.content})
            messages.append({
                "role": "user",
                "content": [{
                    "type": "tool_result",
                    "tool_use_id": call.id,
                    "is_error": True,
                    "content": (
                        "Validation failed. Fix these and call the tool again:\n"
                        + e.json(indent=2)
                    ),
                }],
            })
    raise RuntimeError("unreachable")
```

Things to notice:

- **`tool_result` with `is_error: true`** is the canonical way to feed
  errors back. Module 03 covers tools in depth; for now, treat this as a
  templated correction message.
- The conversation grows linearly per retry; pass `max_tokens` carefully.
- We **keep the tool forced** during retries.
- Bound (`max_retries=2`) prevents runaway cost on persistently-bad input.

### 2.3 The semantic-check level

Schema validation catches _shape_ errors. Many real bugs are _semantic_:

- Sum of line items ≠ `total_amount`.
- `due_date` is before `issued_date`.
- A discount is greater than 100%.

Add a **post-validation invariant check** in your own code (not in the
schema), and feed _those_ errors back to the model the same way:

```python
def invariants(invoice: Invoice) -> list[str]:
    errs = []
    s = sum(li.quantity * li.unit_price for li in invoice.line_items)
    if abs(s - invoice.total_amount) > 0.01:
        errs.append(f"Sum of line items ({s:.2f}) != total_amount ({invoice.total_amount:.2f}).")
    return errs
```

This is **Design-by-Contract** applied to LLM output. The model is your
unreliable function; you check its post-conditions.

---

## 3. When to retry vs when to fail

| Situation                                    | Action                                            |
| -------------------------------------------- | ------------------------------------------------- |
| Missing required field                       | Retry.                                            |
| Constraint violation (`< 0` amount)          | Retry.                                            |
| Semantic invariant violation (sum mismatch)  | Retry once; then human-review.                    |
| `stop_reason == "max_tokens"`                | Retry with larger `max_tokens` _or_ shrink input. |
| Persistently bad after N retries             | Stop; raise; log.                                 |
| Input itself is garbage (empty / wrong type) | Don't call the model at all.                      |

> **Anti-pattern.** Unbounded retry is a runaway-cost incident. Always
> bound. The exam will give you scenarios where "retry up to N=2 with
> error feedback" is the right answer; "keep retrying until it works"
> never is.

---

## 4. Idempotency: retries must be safe

A retry pattern is only sound if retrying doesn't _change_ anything in
the outside world. The shape of safe retries:

- ✅ Re-calling a pure LLM extraction.
- ✅ Re-running a read-only tool (search, lookup).
- ❌ Re-running a _side-effecting_ tool (charge a card, send an email).

For side-effecting tools, the architect's job is to make the tool itself
**idempotent**: include a client-side `idempotency_key`, and the tool's
real implementation checks "have I seen this key?" before acting. The
LLM's retry then becomes safe by construction.

> **CS adjacency — distributed-systems idempotency.** The same problem
> as "exactly-once" message delivery. The standard fix — idempotency keys
>
> - deduplication — applies unchanged to LLM-driven workflows.

---

## 5. Backoff (or: when _not_ to retry instantly)

For _validation_ errors, immediate retry is fine — they're deterministic.
For _transport_ errors (rate limits, 5xx), use exponential backoff with
jitter:

```python
import random, time
def with_backoff(fn, *, max_attempts=4):
    for i in range(max_attempts):
        try:
            return fn()
        except RateLimitError:
            if i == max_attempts - 1:
                raise
            time.sleep((2 ** i) + random.random())  # jitter
```

Two distinct retry layers:

1. **Transport retry** — around the HTTP call. Bound, backoff, jitter.
2. **Validation retry** — around the _output_. Bound, with error feedback.

Don't conflate them in the same loop; the failure semantics are different.

---

## 6. Code outline — putting it together

```python
def extract_with_retries(client, raw_text):
    return with_backoff(
        lambda: extract_invoice(client, raw_text, max_retries=2)
    )
```

Two stacked decorators capture: _(a) the API call is flaky_; _(b) the
model is fallible_. Each is bounded; each has its own backoff/feedback
strategy. This is the same pattern used in (good) microservices code.

---

## 7. Mini-exercise

For each, name the correct `tool_choice` and retry strategy. Answers in
[`../exercises/README.md`](../exercises/README.md#e24).

1. Nightly batch: 50k receipts → schema-shaped JSON.
2. Live chat agent that may search docs or call a refund API.
3. The _final user-visible_ turn of a multi-turn workflow (must be prose).
4. A "router" model that must pick one of `triage`, `escalate`, `archive`
   tools every time.

---

## 8. Copilot drill

> _"Critique this retry loop. Look for: unbounded retries, no
> idempotency, validation+transport errors mixed, no error feedback to
> the model, no observability. Then rewrite it._ [paste your code]"

Use Copilot to generate a tabular comparison of `tool_choice` modes;
sanity-check against §1.

---

## 9. Key takeaways

- **`tool_choice = {"type": "tool", "name": "..."}`** = guaranteed
  structured output.
- **`auto`** for agents; **`any`** when _some_ tool must be called;
  **`none`** when forcing prose.
- Validation-retry loop = parse → validate → feed errors back as a
  `tool_result` with `is_error: true` → retry with cap.
- Separate **transport** retries (with backoff+jitter) from **validation**
  retries (with error feedback).
- Make side-effecting tools **idempotent**; retries are only safe if the
  world is safe.
- Bound everything. Unbounded retry is a production-incident smell.

Next → [Lesson 2.5 — Multi-pass review and judge patterns](./05-multi-pass-review.md)
