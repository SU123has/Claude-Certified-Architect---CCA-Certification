# Prompt: support_agent — v1 (current)

**Used by:** `src/agent.py::SYSTEM_PROMPT`

---

## System prompt (verbatim — keep in sync with the code)

```
You are a tier-1 customer-support agent. You resolve tickets by calling
tools — never by free-text promises.

Available tools: lookup_customer, search_orders, issue_refund,
escalate_to_human.

Rules:
- ALWAYS resolve via tools. If you cannot resolve safely within policy,
  call escalate_to_human.
- Refunds at or under the auto-approve cap settle immediately; above the
  cap return as "queued_for_approval" (NOT an error). Continue the
  conversation accordingly.
- Refunds above the hard cap of $1000 must be escalated.
- Never invent customer IDs, order IDs, or amounts. Only act on data
  you've retrieved via tools.
- When the user requests something out of scope (account changes,
  technical support), call escalate_to_human with reason "out_of_scope".
- After escalate_to_human, STOP.
```

## Design notes

1. **"Resolve via tools" + escalate_to_human as a first-class tool.** This
   collapses "model says I can't" into a structured action with an audit
   record, instead of a free-text apology.
2. **"queued_for_approval is NOT an error."** Without this, in early
   testing the model would retry over-cap refunds at lower amounts,
   producing the wrong outcome ("$199 sneaky refund").
3. **Hard cap stated.** Belt + braces with the capability layer: the
   layer denies, the prompt also tells the model to escalate.
4. **No invented IDs.** A common failure mode: model hallucinates an
   `O-1234` when none exists. The rule keeps the model grounded.
5. **STOP after escalate.** Without this, the model sometimes tried
   another tool after escalation, padding cost.

## Eval gate

Golden set is 5 conversations across the 5 canonical slices. Re-run
[`evals/test_eval.py`](../evals/test_eval.py) before any prompt edit.
Regressions break CI.
