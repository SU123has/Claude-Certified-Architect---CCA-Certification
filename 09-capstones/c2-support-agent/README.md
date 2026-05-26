# Capstone 2 — Customer Support Resolution Agent

**Exam scenario:** #1 (Customer Support Resolution Agent).
**Stack:** Python 3.14 · `FakeClaudeClient` · pytest. Zero
network, zero API key required.

---

## Problem

A direct-to-consumer brand runs a tier-1 support inbox. ~70% of
incoming tickets fall into a handful of patterns:

- "Where's my order?" — status lookup.
- "I want to refund X." — refund within policy ($200 auto-cap).
- "Item arrived damaged." — refund OR replacement OR escalate.
- "Update my address" — out of scope; route to humans.

A human resolves ~25 tickets/day; the team needs ~3× that. The
mission is an agent that **resolves the easy cases end-to-end
inside policy** and **routes the rest to humans with a clean
hand-off** — never silently fails, never exceeds its refund
authority, never echoes PII.

---

## Non-goals

- Multi-turn conversation memory across sessions (one ticket =
  one session here).
- Generative tone-matching (we use a deterministic templated
  email rather than free-form generation).
- Real CRM integration — we mock the back-end with in-memory
  stores.

---

## Architecture

```mermaid
flowchart LR
    user[User ticket] --> agent[Agent loop · max 6 iter]
    agent <--> llm[Claude · tool_use]
    agent --> caps[CapabilityRegistry<br/>amount cap · allowlist]
    caps -- allowed --> tools[Tool handlers]
    caps -- denied / over-cap --> esc[Escalate queue]
    tools --> store[(Customer / Order store)]
    agent --> audit[(Audit log · cost + decisions)]
    agent --> resp[Final response<br/>to user]
```

The agent is bounded by **four budgets**: iterations, tokens,
USD cost, and wall-clock. Any breach short-circuits with an
escalation record — never a partial action.

---

## Tools the agent has

| Tool                | Capability                                           | Approval         |
| ------------------- | ---------------------------------------------------- | ---------------- |
| `lookup_customer`   | Get customer profile by id                           | none             |
| `search_orders`     | Recent orders for a customer                         | none             |
| `issue_refund`      | Refund a specific order, capped at $200 auto-approve | over cap → human |
| `escalate_to_human` | Stop the agent, route ticket to human with reason    | none             |

**Hard limits.** `issue_refund > $1,000` is blocked even with
approval — agent must escalate. `issue_refund > $200` requires
human approval (deferred to the queue).

---

## Design decisions

1. **Capability-scoped tools.** Each tool is narrow. There is no
   `execute_sql` or `update_customer(field, value)` — the
   blast radius is bounded by _what the LLM can call_, not by
   prompt-only restrictions. See [cs13-stride-and-capability-
   security.md](../../11-cs-system-design/lessons/cs13-eval-otel-stride-queueing/03-stride-and-capability-security.md).
2. **PostToolUse hook (capability check).** Every `tool_use` block
   from the model is routed through
   [`SessionCapabilities.post_tool_use_hook`](src/capabilities.py)
   _after_ the block is observed and _before_ the handler runs.
   This is the **PostToolUse hook**: it gates execution
   (allowed / needs_approval / denied) so over-cap calls become
   queued escalations, not errors. `authorize` is kept as a
   back-compat alias.
3. **Immutable case-facts block.** When the caller has structured
   case data, it is passed as a
   [`CaseFacts`](src/agent.py) dataclass to `SupportAgent.run()`.
   The block is rendered deterministically (sorted keys, stable
   labels) and prepended to the FIRST user message, so the
   specifics (name, account_id, order_id, amounts) cannot be
   silently lost to progressive summarization later in the loop.
4. **Bounded loop.** `max_iterations=6`. After that, force-
   escalate. Anti-pattern guarded: no NL "are we done?"
   inspection.
5. **Budgets at session level.** Tokens, cost USD, wall-clock,
   iterations — independent budgets, any one trips → escalate.
6. **Audit-first.** Every tool decision, every model call, every
   cost increment is appended to the audit log before the next
   turn. If the process dies, we have everything up to the
   last appended event.
7. **No PII in logs.** Customer email/phone are redacted in the
   audit log; only the customer_id is recorded.
8. **Deterministic email.** When the agent decides "send email",
   the actual prose is a server-side template; the agent picks
   `template_name` + `variables` (whitelisted), it does **not**
   write free-form copy. Defense against tone-shift and
   injection-via-output.

---

## Layout

```
c2-support-agent/
  README.md
  diagram.md
  conftest.py
  .env.example
  src/
    __init__.py
    schemas.py      ← tool schemas (Anthropic shape)
    capabilities.py ← per-session capability registry
    policy.py       ← refund tier rules
    tools.py        ← back-end stubs + tool handlers
    audit.py        ← session audit log
    agent.py        ← the bounded agentic loop
  tests/
    test_capabilities.py
    test_policy.py
    test_tools.py
    test_agent.py
  evals/
    golden.py
    test_eval.py
  prompts/
    support_agent_v1.md
```

---

## Running it

```powershell
.\.venv\Scripts\python.exe -m pytest 09-capstones/c2-support-agent
```

---

## Exam-domain mapping

| Domain                       | Where                                                  |
| ---------------------------- | ------------------------------------------------------ |
| **D1 Agentic architecture**  | bounded loop, stop_reason handling                     |
| **D2 Tool design**           | narrow tool schemas, structured errors                 |
| **D4 Prompt engineering**    | forced tool-first behaviour, system prompt + policy    |
| **D5 Context & reliability** | budgets, audit log, escalation as graceful degradation |
| **(M07 cross-cutting)**      | capability security, cost ledger, golden eval gate     |

---

## Postmortem-style notes

1. **The model wants to be helpful in plain English.** Without
   "you MUST act via tools," it occasionally narrates what it
   _would_ do instead of doing it. Solution: instruction + an
   explicit `escalate_to_human` tool so "I can't" is itself a
   structured action.
2. **Refund-cap escalation must not feel like an error.** When
   the LLM tries to refund $850, the tool_result we return is
   _"Action queued for human approval, reference #..."_ — not an
   error — so the model continues a sensible conversation with
   the user instead of retrying.
3. **`max_iterations` saves you from yourself.** During the
   build I had a prompt that occasionally looped `lookup_customer`
   → `search_orders` → `lookup_customer`… The iteration cap
   surfaced the bug immediately.
4. **Audit log is the receipt.** When a customer disputes "the
   bot promised me a refund," the trace points to exactly
   which session, which tool call, which payload, which
   approval status.
