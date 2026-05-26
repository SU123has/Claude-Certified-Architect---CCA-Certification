# Lesson 3.3 — Tool Distribution: Focused Agents Over Swiss-Army Knives

> **Time:** ~25 min · **Covers:** sub-lesson 3.4.
>
> A model is a _tool selector_. Make selection easy.

---

## 1. The "≤ 4–5 tools per agent" heuristic

Empirically (and consistently across teams), a Claude agent's accuracy at
**picking the right tool** degrades as the number of registered tools
grows. The published rule of thumb:

> **Keep each agent's toolset to ≤ 4–5 tools.** Above that, split the
> agent.

This isn't an absolute. Some workflows justify 10. But the _default_
should be small. The exam will frame this as "the right architectural
decision is to split."

### Why it degrades

- Every additional tool adds tokens to the system context (descriptions
  are part of the prompt every turn).
- The model's effective task becomes "classify the user's intent into N
  buckets _and_ fill arguments." Variance grows with N.
- Overlapping descriptions make the boundary fuzzy (L3.1 §7).
- Cost grows linearly (more tokens) without quality benefit past ~5.

---

## 2. Splitting strategies

Three useful splits, in increasing structural commitment:

### 2.1 Hub-and-spoke (multi-agent)

One **coordinator** sees a small set of high-level tools (`research`,
`analyze`, `summarize`). Each of those is itself an agent (Module 04)
with its own ≤ 5-tool roster.

Example:

```
                  ┌─────────────┐
   User ─────────▶│ Coordinator │── tools: [research, analyze, draft_email]
                  └─────┬───────┘
                        │
                ┌───────┴────────┐
                │                │
        ┌───────▼─────┐  ┌───────▼──────┐
        │  Research   │  │   Analyze    │
        │  subagent   │  │   subagent   │
        │  (Haiku)    │  │  (Sonnet)    │
        └─────────────┘  └──────────────┘
         tools: search,    tools: compute_,
                fetch,            chart_,
                quote             rank_
```

Each box now has a small, focused tool roster.

### 2.2 Mode-selector tool

When splits would be expensive, encode the choice as a `kind` field on a
single tool (L3.1 §7). One tool with a discriminated union ≈ N tools, but
fewer items in the selection space. Trade-off: harder to evolve later.

### 2.3 Conditional registration

Register tools _per turn_ based on conversation state:

```python
def tools_for_turn(state):
    base = [search_kb, ask_user]
    if state.has_account:
        base += [get_orders, request_refund]
    if state.is_admin:
        base += [delete_user]
    return base
```

The model never sees `delete_user` until the user has authenticated as
admin. Two wins: smaller selection space AND **capability-based security**
(L3.5 + CS5).

---

## 3. Cognitive-load analogy

Think of the model as a junior dev reading API docs. Give them a service
with 4 endpoints? Fine. 40? They'll guess. 400? They'll ship a bug.

This is the same load-management argument that powers **Single
Responsibility Principle** (SRP) at the class level: small, focused units
are easier to wield correctly.

> **CS adjacency — Miller's number (7 ± 2).** Working memory caps at
> ~7 items. The 4–5 rule is conservative; many teams report best results
> at 3–4 per agent. The model isn't a human, but the underlying
> "selection from a small candidate set" generalizes.

---

## 4. Tool ordering & description hygiene

When you DO register multiple tools, ordering and naming matter:

- **List the most common tools first.** The order influences position
  bias (Module 02 L2.5).
- **Use parallel descriptions.** If three tools share a domain, write
  their descriptions in the same structural style — easier to compare.
- **Make distinctions explicit.** "Use `search_invoices` for fuzzy text
  match; use `get_invoice` when you have the exact ID."

---

## 5. The "delete" tool and the explicit-confirm pattern

Destructive tools deserve special treatment:

- **Name them dramatically.** `delete_user_irreversibly` is fine.
- **Don't expose them without a confirmation step**:

```python
{"name": "request_delete_user",
 "description": "Step 1: produces a confirmation token. Use this BEFORE delete_user."}

{"name": "delete_user",
 "description": "Step 2: requires a confirmation_token from request_delete_user.",
 "input_schema": {"properties": {
     "user_id": {"type": "string"},
     "confirmation_token": {"type": "string", "minLength": 32}
 }, "required": ["user_id", "confirmation_token"]}}
```

The model can't _invent_ a valid token; the two-step pattern means a
single hallucination doesn't equal a wipe. This is the same idea as
"sudo" requiring a password each time, or AWS S3 versioning + delete
markers.

> Sometimes the _right_ answer is: don't expose deletion to the LLM at
> all. Have it call `mark_for_deletion`; a human reviews; an out-of-band
> job actually deletes.

---

## 6. Read vs write split

A useful default split: separate **read** and **write** tools into
different agents (or different conditional-registration paths). Most
exam scenarios about safety and ergonomics resolve in favor of "the
read agent never has the write tools registered."

```
Read agent  (Haiku):  search_*, get_*, list_*       → cheap, parallelizable
Write agent (Sonnet): create_*, update_*, delete_*   → expensive, gated
```

Side benefits:

- Read agent runs many in parallel (Module 04).
- Write agent has the audit trail; reads don't pollute logs.
- Authorization is per-agent: the read agent doesn't even _receive_ a
  write-capable token.

---

## 7. Cost & latency of having too many tools

Concrete numbers (toy pricing, illustrative):

- 10 tool descriptions × ~80 tokens each = 800 input tokens _per turn_.
- A 20-turn conversation = 16k tokens of tool descriptions, paid every
  turn (without prompt caching).
- For 1M calls/month: ~16B tokens of pure tool descriptions.
- On Sonnet ($3/M in), that's ~$48k/month spent on _descriptions you
  could have cached or omitted_.

Mitigation: prompt-cache the system + tool descriptions when they're
stable; remove unused tools entirely. (Prompt caching is covered in
Module 06.)

---

## 8. When to keep one agent with more tools

The 4–5 rule yields when:

- Evals show no degradation past N.
- The tools are _similar_ (e.g., 8 similar read tools all in `search_*`).
- The selection is heavily-cued by the system prompt (e.g., a strict
  routing table).
- You've prompt-cached the descriptions (cost concern goes away).

Always validate with **measured evals**, not vibes.

---

## 9. Mini-exercise

For each agent, propose a split (or keep). Answers in
[`../exercises/README.md`](../exercises/README.md#e33).

1. A customer-support agent currently has 9 tools: `search_kb`,
   `get_order`, `list_orders`, `request_refund`, `cancel_order`,
   `escalate_to_human`, `send_email`, `log_complaint`, `get_account`.
2. A data-analyst agent: `run_sql`, `chart_data`, `summarize_table`,
   `export_csv`. (4 tools.)
3. A coding agent: `read_file`, `write_file`, `edit_file`, `bash`,
   `grep`, `glob`, `web_search`, `git_status`, `git_commit`,
   `git_push`, `run_tests`.
4. An ops bot: `restart_service`, `scale_replicas`, `tail_logs`,
   `dump_metrics`, `page_oncall`, `disable_endpoint`.

---

## 10. Copilot drill

> _"My agent has these N tools (paste). Propose at least two distinct
> split strategies: hub-and-spoke vs conditional registration. For each,
> show the resulting tool rosters per role. Recommend one with rationale.
> Estimate the per-call token cost of the descriptions in each option."_

---

## 11. Key takeaways

- Default: **≤ 4–5 tools per agent**. Above that, split.
- Splits: **hub-and-spoke**, **mode-selector**, **conditional
  registration**.
- Separate **read** and **write** tools by default.
- Destructive tools → two-step confirmation pattern or out-of-band review.
- Validate "more tools, same accuracy" claims with evals; don't trust
  vibes.
- Tool descriptions cost tokens _every turn_. Prompt-cache or prune.

Next → [Lesson 3.4 — MCP foundations: protocol, config cascade, built-ins](./04-mcp-foundations.md)
