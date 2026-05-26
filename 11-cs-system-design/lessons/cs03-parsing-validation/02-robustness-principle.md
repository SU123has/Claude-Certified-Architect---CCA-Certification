# CS3.2 — The Robustness Principle (Postel's Law)

> _"Be conservative in what you do, be liberal in what you accept."_ — Jon Postel.
>
> Paired with Module 02 L2.3 + L2.4. ~10 minutes.

---

## 1. The principle

Postel's robustness principle says:

- **Producers** should emit _strictly conforming_ output.
- **Consumers** should accept _anything that can be unambiguously
  understood_, even if it's a little off-spec.

It comes from networking (TCP/IP). It's why the internet works at all
despite 50 years of vendors implementing specs differently.

It also has critics: being too liberal on the consumer side accumulates
inconsistencies forever, and "anything that can be unambiguously
understood" is more subjective than it sounds. The modern read:
**be strict on the boundary you control; be defensive on the boundary
you don't.**

---

## 2. Applied to LLM apps

You control:

- The **system prompt** you ship.
- The **tool input schema** you publish to the model.
- The **validation** you do on responses.

You _don't_ control:

- The model's _exact_ output bytes, even with forced `tool_use`.
- Tool _results_ coming back from third-party services.
- User input.

So:

- **On the schema side, be strict.** `additionalProperties: false`, hard
  types, narrow enums (with `"other"` as the safety valve, not as a
  shrug).
- **On the consumer side, be defensive.** Treat _every_ incoming field
  as possibly-missing, possibly-wrong, possibly-extra.

This is exactly the inverse of how unwary teams build LLM apps. They
make the schema loose (because "the model occasionally adds fields") and
then trust the result (because "we asked for JSON"). Both halves wrong.

---

## 3. Where the principle bites in our examples

Look at
[`02_json_extractor.py`](../../../03-prompt-engineering/examples/02_json_extractor.py):

- The **schema** has `additionalProperties: false` and `required: [...]`
  — strict producer.
- `Invoice.model_validate(...)` will _reject_ extra fields **but**
  pydantic's `ConfigDict(extra='ignore')` would silently drop them.
  Choose the policy explicitly.
- We also include `"other"` in the currency enum and a `currency_raw`
  field — strict closed enum, escape hatch for the messy real world.

Look at
[`03_validation_retry_and_review.py`](../../../03-prompt-engineering/examples/03_validation_retry_and_review.py):

- The retry loop is _liberal on consumption_: it doesn't assume the
  first call works. It accepts a failure, gives feedback, tries again.
- But once parsing succeeds, downstream code uses the typed `Invoice` —
  no further string-stripping or coercion.

---

## 4. Concrete tactics

### 4.1 Forbid extra fields _on input_ if you own the producer

If the producer is your own service or the LLM (you wrote the prompt),
**reject unexpected fields**. Surprises mean bugs. `additionalProperties:
false` + `extra='forbid'`.

### 4.2 Tolerate but log on output you don't control

When _consuming_ a third-party API (e.g., a tool result from MCP, Module
03), tolerate extra fields — but log them. They are either:

- New fields you didn't update for (action: pin a version + add support).
- Vendor accidentally leaked internal state (action: file a bug).
- Garbage from a man-in-the-middle (action: alert).

### 4.3 Normalize at the boundary

If a date might come in as `"2026-05-01"`, `"05/01/2026"`, or
`"May 1, 2026"`, normalize the moment it enters your code. Downstream
never sees variation. This is the "anti-corruption layer" pattern from
DDD.

### 4.4 Versioning over leniency

When the schema changes, **add a new field with a default** rather than
_making the consumer flexible enough to handle two formats_. Leniency
compounds; versioning isolates.

---

## 5. The cost of being too liberal

The modern critique (e.g., Eric Allman's "The Robustness Principle
Reconsidered," 2011): permissive consumers train sloppy producers, and
the spec drifts. HTTP/1.x is full of "this works in Chrome but not
Firefox" because some browser was too liberal.

For LLM apps the asymmetry helps: the model is more _creative_ than
sloppy, and we have a near-zero-cost feedback loop (retry with errors).
So the right balance is **strict schema + targeted leniency in the
consumer for the _one or two_ fields you genuinely can't pin down**.

---

## 6. Mini-exercise

Classify each as "strict" or "lenient" and decide where you'd apply it
in your invoice extractor:

| Decision                                     | strict / lenient | Where           |
| -------------------------------------------- | ---------------- | --------------- |
| Reject extra fields                          | strict           | producer schema |
| Accept `null` _or_ missing for `issued_date` | lenient          | consumer code   |
| Reject `total_amount < 0`                    | strict           | producer schema |
| Normalize date format on consumption         | lenient (-ish)   | consumer code   |
| `additionalProperties: true` on tool_result  | lenient          | consumer code   |
| Require `confidence` field                   | strict           | producer schema |

---

## 7. Resources

- RFC 793 (TCP), §2.10 — the original wording.
- Eric Allman, _The Robustness Principle Reconsidered_ (ACM Queue 2011).
- Anti-corruption layer pattern in _Domain-Driven Design_ (Evans).

Next CS lesson → [CS3.3 — Error-handling patterns: result types, retries,
circuit breakers](./03-error-handling-patterns.md)
