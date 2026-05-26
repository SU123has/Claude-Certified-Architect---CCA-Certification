# Lesson 6.2 — Escalation policy & error propagation

**Sub-lessons folded in:** 6.3 (escalation: complexity & policy gaps,
NOT sentiment), 6.4 (error propagation: structured vs generic).

> **Scenario (predict before reading).** Two support tickets arrive
> at your Claude-powered triage agent.
>
> - **Ticket A.** "I'M SO ANGRY!!! Where is my refund?!!" — angry
>   tone, but the customer's order is in your DB, the refund policy
>   is unambiguous, the refund is one API call away.
> - **Ticket B.** "Hi, quick question: I'm an LLC owned by a trust;
>   we're closing the trust next month. Does my B2B subscription
>   transfer to the successor entity, or do we need a new account?"
>   — calm tone, but no policy doc, no precedent, multi-step
>   reasoning required.
>
> Which should escalate to a human? _Answer at the bottom._

---

## 1. Sentiment is not a signal for escalation

The classic anti-pattern in LLM-powered triage is **escalating on
sentiment**. It feels right ("angry customer → human") but it's
expensive and wrong. Sentiment is correlated with _frustration_, not
with _whether the agent can solve the problem_. The two are
independent dimensions:

| Sentiment | Solvable by agent? | Right action             |
| --------- | ------------------ | ------------------------ |
| Calm      | Yes                | Agent handles            |
| Angry     | Yes                | Agent handles (politely) |
| Calm      | No                 | **Escalate**             |
| Angry     | No                 | **Escalate**             |

Escalation should be driven by **whether the agent can confidently
resolve**, not by emotional tone. Tone may _modulate_ the agent's
language ("acknowledge frustration, then resolve") but does not
_change the routing decision_.

## 2. The right escalation triggers

Escalation is a **resource-allocation problem**. Human time is
expensive; agent time is cheap. Spend human time on the cases that
_require_ it. The triggers fall into three buckets:

### a) Complexity beyond the agent's competence

- Multi-step reasoning across multiple data sources where each
  step has uncertainty (compound error → low confidence).
- Edge cases that don't match any known scenario in the training
  data or prompt.
- Long-horizon legal / contractual / financial implications
  beyond what a help-desk style answer can address.

### b) Policy gaps

- The relevant policy doc doesn't cover the situation.
- The policy covers it but the customer's situation has a wrinkle
  the policy didn't anticipate.
- Multiple policies _conflict_ and there's no documented
  resolution.

### c) High-stakes irreversibility

- Actions over a monetary threshold (e.g. refund > $X).
- Account closure, data deletion, security-relevant actions.
- Anything regulator-visible (privacy requests, PHI / PCI, etc.).

### What is **not** a trigger

- Tone / sentiment (covered above).
- Customer's stated VIP status (let your CRM, not the prompt, route
  on tier).
- Vague unease. Either you have a trigger or you don't.

## 3. Confidence-based escalation, done right

Two ways to extract a confidence signal from Claude:

### a) Structured tool output with explicit confidence

Force the model to **emit a structured verdict** via a tool:

```python
TRIAGE_TOOL = {
    "name": "triage_ticket",
    "description": "Classify the ticket and decide routing.",
    "input_schema": {
        "type": "object",
        "additionalProperties": False,
        "required": ["category", "confidence", "rationale", "action"],
        "properties": {
            "category": {"type": "string", "enum": [...]},
            "confidence": {
                "type": "string",
                "enum": ["high", "medium", "low"],
            },
            "rationale": {"type": "string", "maxLength": 500},
            "action": {
                "type": "string",
                "enum": ["handle", "escalate_l1", "escalate_l2"],
            },
            "escalation_reason": {"type": "string", "maxLength": 300},
        },
    },
}
```

Then the **deterministic policy** layer turns the structured output
into the routing decision:

```python
if verdict.confidence == "high" and verdict.action == "handle":
    return AGENT_HANDLES
if verdict.action.startswith("escalate"):
    return HUMAN(verdict.action)
if verdict.confidence in {"medium", "low"}:
    return HUMAN("l1")
```

**Don't** let the model say "I'm 87% sure" in free text. Numeric
self-reports are not calibrated. Enums (`high`/`medium`/`low`) are
forced-choice, and you can re-tune their meanings as you collect
data.

### b) Multi-sample agreement

Run the same prompt N=3 times at non-zero temperature. If all 3
agree → high confidence. If 2/1 split → medium. If 3 different →
escalate.

Costs 3× tokens but gives you a _real_ confidence signal grounded
in sampling variance. Use this for the highest-stakes routing.

## 4. Error propagation: structured vs generic

Now the other half of the lesson. When a subagent or tool fails,
**how** it fails determines whether the coordinator can recover.

### Generic failure (bad)

```python
def fetch_account(account_id: str) -> dict:
    try:
        return db.query(...)
    except Exception:
        return {}   # 💀
```

The coordinator now sees an empty dict and has _no way_ to tell
"account doesn't exist" from "the DB was down" from "we got a 429".
Recovery logic becomes guesswork.

### Structured failure (good)

```python
@dataclass
class Ok:
    value: dict

@dataclass
class Err:
    category: Literal["not_found", "transient", "permission_denied", "timeout"]
    message: str
    retryable: bool
    cause: Exception | None = None

Result = Ok | Err

def fetch_account(account_id: str) -> Result:
    try:
        row = db.query(...)
        return Ok(value=row) if row else Err(category="not_found", ..., retryable=False)
    except TransientDbError as e:
        return Err(category="transient", message=str(e), retryable=True, cause=e)
    except PermissionError as e:
        return Err(category="permission_denied", message=str(e), retryable=False, cause=e)
```

Now the coordinator can route:

- `not_found` → respond "we don't have a record of …", **don't retry**.
- `transient` → backoff + retry (M04 L4.2).
- `permission_denied` → **escalate to a human** (security path).
- `timeout` → retry once, then escalate.

This is the **Result / Either monad** (CS adjacency, CS11.3). Rust
got famous for forcing it; Haskell has had it forever; Go does a
shabby imitation with `(value, err)`. The principle is identical:
**make the failure path part of the type, not a side-channel.**

## 5. Composing error-typed results across a workflow

A multi-step workflow with structured errors composes cleanly:

```python
def handle_refund(ticket_id):
    acct = fetch_account(ticket["account_id"])
    if isinstance(acct, Err):
        return propagate(acct, step="fetch_account")

    order = fetch_order(acct.value, ticket["order_id"])
    if isinstance(order, Err):
        return propagate(order, step="fetch_order")

    eligible = check_refund_eligibility(order.value)
    if isinstance(eligible, Err):
        return propagate(eligible, step="eligibility")
    if not eligible.value:
        return Err("policy_excluded", ..., retryable=False)

    return issue_refund(order.value)
```

Each step contributes its own error category; the final response
carries the _first_ failure encountered, along with its step name.
The coordinator's routing table now has everything it needs.

## 6. Generic catch-Exception is a code smell

In Python, `except Exception:` (or worse, bare `except:`) tells
the coordinator nothing. Two refactors:

1. **Catch specifically**, mapping each upstream exception class
   to your `Err.category`.
2. **Re-raise structured**, never silently swallow. A swallowed
   exception is a debugging tax payable later.

The exam loves this. "The agent silently returned wrong data
because the tool's `except Exception:` returned `{}`" is one of the
most common cause-of-failure questions.

## 7. Mini-exercise

For each tool failure, decide: handle locally, retry, escalate, or
hand to human. Justify in one sentence.

1. `search_kb` returned 0 results.
2. `search_kb` raised `ConnectionTimeout`.
3. `lookup_customer` returned `Err("not_found")`.
4. `issue_refund` returned `Err("amount_exceeds_threshold")`.
5. `email_customer` returned `Err("permission_denied")`.

Compare with [exercises/README.md → E6.2](../exercises/README.md#e62).

## 8. Copilot drill

> _"Here is a Python function that calls 3 services and returns a
> dict (paste). Rewrite using a `Result = Ok | Err` discriminated
> union. Define an `Err` with `category`, `message`, `retryable`,
> `cause`. Map each upstream exception to an explicit category.
> Then write the coordinator wrapper that turns each category into
> a routing decision: handle, retry-with-backoff, escalate-to-
> human, fail-permanently."_

## 9. Scenario answer

- **Ticket A** (angry, simple): **handle**. Acknowledge frustration,
  process the refund via API, confirm. Sentiment ≠ complexity.
- **Ticket B** (calm, novel): **escalate**. Policy gap (entity
  transfer across trust dissolution is not in docs), legal
  ramifications, multi-step reasoning. Calm tone is irrelevant.

The triage agent's confidence signal — emitted via the
`triage_ticket` tool — should be `low` for B (with
`escalation_reason: "policy gap: entity transfer not covered"`) and
`high` for A (with `action: "handle"`).

## 10. Key takeaways

- **Sentiment is not an escalation trigger.** Complexity, policy
  gaps, and high-stakes irreversibility are.
- Force the model to emit **structured confidence** via a tool;
  apply the routing rule in deterministic code.
- For the most sensitive routes, use **multi-sample agreement**.
- **Errors must be typed** (`Result = Ok | Err`). Catch-Exception-
  return-empty-dict is a footgun.
- The coordinator routes on `Err.category`, not on string-matching
  exception messages.
