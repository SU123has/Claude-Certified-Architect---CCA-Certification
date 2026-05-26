# Lesson 3.1 — Tool Design: Naming, Descriptions, and Input Contracts

> **Time:** ~30 min · **Covers:** sub-lessons 3.1 + 3.2 of the module README.
>
> A tool is an _API endpoint the model calls_. Like every API endpoint,
> it is judged on whether its **name**, **description**, and **input
> schema** make the right thing easy and the wrong thing hard. This
> lesson is the API-design lens, applied to LLM tools.

---

## 1. Why tool design matters more than you think

For Claude (or any function-calling LLM), the tool description **is** the
prompt the model reads to decide:

1. **Should I call any tool?** (vs. answering from parametric knowledge)
2. **Which tool?** (when several are registered)
3. **What arguments to pass?**

Every word you write inside `name`, `description`, and the schema's
`description` fields shapes those three decisions. A vague tool steals
calls from a precise one; an over-broad tool steals calls from itself
(model picks it then can't fill the arguments).

> **Rule:** "If you can't describe the tool to the model in 2 sentences,
> you've designed too big a tool."

---

## 2. Anatomy of a tool definition

```python
{
  "name": "search_invoices",
  "description": (
      "Search the invoice index by free-text query and optional "
      "date range. Returns up to 20 invoice summaries. Use ONLY for "
      "invoices issued by ACME Retail; for other entities, refuse."
  ),
  "input_schema": {
      "type": "object",
      "additionalProperties": False,
      "properties": {
          "query": {
              "type": "string",
              "description": (
                  "Free-text search; supports keywords, vendor names, "
                  "and order IDs. NOT a SQL fragment."
              ),
              "minLength": 1, "maxLength": 200,
          },
          "from_date": {
              "type": ["string", "null"], "format": "date",
              "description": "ISO 8601 (YYYY-MM-DD); null means no lower bound.",
          },
          "to_date":   {"type": ["string", "null"], "format": "date"},
          "limit":     {"type": "integer", "minimum": 1, "maximum": 20, "default": 5},
      },
      "required": ["query"],
  },
}
```

Notice every component is doing work:

- **Name.** A verb, a clear object, snake_case.
- **Description.** Capability + scope + one negative ("for other entities,
  refuse").
- **Field descriptions.** Units, formats, what's _not_ allowed.
- **Schema bounds.** Real `minLength` / `maxLength` / `maximum`.

---

## 3. Naming rules

A good tool name is:

| Property             | Bad               | Good                                           |
| -------------------- | ----------------- | ---------------------------------------------- |
| **Verbs**            | `invoices`        | `search_invoices`                              |
| **Specific**         | `search_db`       | `search_invoices`                              |
| **Consistent**       | mix of styles     | snake_case for all                             |
| **Singular subject** | `customer_orders` | `get_order_by_id` / `list_orders_for_customer` |
| **No abbreviations** | `gsi`             | `get_supplier_invoice`                         |

> **CS adjacency — principle of least astonishment.** Tools are read by a
> model that has seen millions of function names. Names that match the
> shape of typical API conventions get correctly invoked far more often.
> "Cute" names get skipped.

### 3.1 Verb conventions worth standardizing

| Verb prefix | Meaning                                          |
| ----------- | ------------------------------------------------ |
| `get_X`     | retrieve one X by a primary key; deterministic   |
| `list_X`    | retrieve many; pagination expected               |
| `search_X`  | free-text or fuzzy match; results not exhaustive |
| `create_X`  | side effect: create one; needs idempotency key   |
| `update_X`  | side effect: mutate one                          |
| `delete_X`  | side effect: irreversible                        |
| `compute_X` | pure computation; no I/O; no side effect         |

Stick to these and the model rarely confuses tools.

---

## 4. The description as miniature prompt

A tool description should answer, in order:

1. **What it does** (one sentence).
2. **When to use it** (one sentence).
3. **When NOT to use it** (one sentence).
4. **What it returns** (one sentence).

Example, rewritten:

> ❌ "Searches the invoice DB."
>
> ✅ "Searches invoices in the ACME Retail index by free-text query,
> optionally filtered by date range. Use this for invoice lookups by
> vendor, order ID, or fuzzy text. Do NOT use for billing-account
> queries (use `get_billing_account` instead). Returns up to 20 invoice
> summaries with id, date, total, currency."

Length budget: **~50–120 words**. Longer is fine when the "do not use"
cases are subtle. Shorter is rarely enough for a non-trivial tool.

---

## 5. Robust input contracts

The exam (and reality) tests these distinctions hard:

### 5.1 Canonical forms

If a tool accepts dates, **require ISO 8601**. If it accepts amounts,
**specify currency and unit** (`unit: "minor"` for cents). If it accepts
identifiers, give an example pattern.

Why: the model is generative. Given freedom, it will sometimes emit
"last quarter" or "$1,000 USD" as a single string. Your schema forecloses
that:

```jsonc
"from_date": { "type": "string", "format": "date",
               "description": "ISO 8601 (YYYY-MM-DD). Resolve relative
                               expressions like 'last quarter' to a
                               concrete date *before* calling this tool." }
```

> **CS adjacency — robustness principle.** Be strict in what your tools
> _accept_; be tolerant of model variation by parsing & normalizing in
> your wrapper, _before_ the schema validator sees it. See
> [`../11-cs-system-design/lessons/cs03-parsing-validation/02-robustness-principle.md`](../../11-cs-system-design/lessons/cs03-parsing-validation/02-robustness-principle.md).

### 5.2 Enums beat free strings

If `status ∈ {open, closed, pending}`, write the enum. Don't accept
"OPEN" / "Open" / "in progress" and try to map them server-side. The
schema enforces uppercase/lowercase; the model adapts.

### 5.3 Bound everything

`maxLength` on strings. `maximum` on integers. `maxItems` on arrays.
This isn't pedantry; it directly limits the failure modes:

- A model that emits a 10MB query string is a tail-latency event.
- A model that asks for `limit=10_000_000` is a denial-of-service.

Hard bounds at the schema layer cost nothing and stop both.

### 5.4 Defaults

Provide `default` for optional fields. Two benefits:

- The model sees the conventional value and uses it absent reason.
- Your server code can rely on the value being set after validation.

### 5.5 No "kitchen sink" arguments

Don't expose a `params: object` blob with `additionalProperties: true`.
The model will fill it with whatever it wants. **Closed objects with
explicit fields.** If you have 50 knobs, you have 50 tools, not one.

---

## 6. Examples — when and how

Put examples in the description, in the _exact_ call shape the model will
produce:

```text
Examples:

  search_invoices({"query": "Acme widget", "limit": 5})
  search_invoices({"query": "INV-0042"})
  search_invoices({"query": "shipping", "from_date": "2026-01-01",
                   "to_date": "2026-03-31"})
```

Three examples cover the typical case, the ID-lookup case, and the
date-bounded case. The model now has _concrete_ patterns to imitate.

This is the same idea as L2.2's few-shot prompting, applied at tool level.

---

## 7. The "two tools that overlap" failure mode

If you register `search_invoices` and `search_orders` and they accept
similar queries, the model will sometimes pick the wrong one. Diagnose:

- The descriptions don't make the _distinction_ explicit.
- The schemas accept overlapping shapes.

Fix:

- In both descriptions, say what each tool does AND what the _other_
  tool does (mutual exclusion).
- If overlap is essential, **consolidate**: one tool with a `kind` enum.

```python
{"name": "search",
 "description": "Search invoices OR orders. Use kind='invoice' to search
                 invoices; kind='order' to search orders.",
 "input_schema": {
     "type": "object",
     "properties": {
         "kind": {"enum": ["invoice", "order"]},
         "query": {"type": "string"}
     },
     "required": ["kind", "query"]}}
```

---

## 8. Code — a tiny "tool description linter"

Production teams build a CI check that _lints_ tool descriptions before
release. It encodes the rules above. Example checks:

- `name` ∈ snake_case; uses an approved verb prefix.
- `description` length ≥ 80 chars; contains a sentence starting with
  "Use this" and a sentence starting with "Do NOT" or "Not for".
- `input_schema.additionalProperties` is `False`.
- Every property has a `description`.
- All string types have a `maxLength` unless explicitly waived.

We'll build this in [`examples/01_tool_descriptions.py`](../examples/01_tool_descriptions.py).

---

## 9. Mini-exercise

Audit these tool definitions. Identify at least one problem per tool;
reference answers in [`../exercises/README.md`](../exercises/README.md#e31).

1. `{"name":"db","description":"queries the db","input_schema":{...}}`
2. `{"name":"send_email","description":"sends an email to the user",...}`
   (no idempotency key; no max recipients).
3. `{"name":"compute","description":"runs computations","input_schema":
{"properties":{"params":{"type":"object","additionalProperties":true}}}}`
4. `{"name":"resolve_date","description":"resolves dates like
'yesterday'","input_schema":{"properties":{"phrase":{"type":"string"}}}}`

---

## 10. Copilot drill

Use Copilot Chat with Claude Sonnet 4.5:

> _"Critique the tool definitions in this file as a Claude Certified
> Architect. For each: rate the name, description, and schema on a
> 1-5 scale. Identify overlap with sibling tools. Propose rewrites."_

Paste a set of tools you've written (or invent 4 for your domain).

---

## 11. Key takeaways

- A tool description is **prompt text** the model reads to decide.
- Use **verb prefixes** (`get_`, `list_`, `search_`, `create_`, …).
- Descriptions answer: _what it does_, _when to use_, _when NOT to use_,
  _what it returns_.
- **Enums + bounded fields + closed objects** — strict producer-side.
- **Examples inside descriptions** dramatically improve call accuracy.
- Two overlapping tools → either disambiguate in description or merge
  with a `kind` field.

---

## 12. ACI — Agent-Computer Interface

> **Source:** Anthropic, _Building Effective Agents_ (Dec 2024).
> Tool design is **Agent-Computer Interface** design — and deserves the same
> rigor as Human-Computer Interface design has had for decades.

### 12.1 The HCI parallel

Just as HCI asks "how does a human perceive this affordance?", ACI asks
**"how does the model perceive this tool?"** The artefacts are the same:
names, descriptions, parameter shapes, error messages, return formats.
The user is a probabilistic next-token predictor; the design discipline is
the same.

> **CS adjacency —** This is the **Principle of Least Astonishment** (POLA)
> applied to LLMs. A surprised user clicks the wrong button; a surprised model
> calls the wrong tool with the wrong arguments.

### 12.2 Think like the model

Before you ship a tool, **read your own description as if you were the model**
seeing it for the first time, with no other context:

- Is the **right call obvious** from the description alone?
- Are the **parameter names self-documenting**? (`since: ISO-8601 date` vs
  `since: str`.)
- Are **bad inputs visibly bad**? (`limit: int` vs `limit: int  # 1–100`.)
- Does the **return shape** match what the model needs to make the _next_
  decision, or did you serialize an internal struct?

If you have to look up a wiki page to call your own tool, the model will too —
and the model has no wiki.

### 12.3 Poka-yoke — make wrong calls hard

Borrowed from Toyota manufacturing: **mistake-proofing**. A tool is poka-yoke
when the parameter shape makes most invalid calls _impossible to express_:

- **Closed enums** beat free-text categories. `status: "open" | "closed"`
  cannot be misspelled as `"Open"` or `"OPEN"`.
- **Required fields** beat optional fields with implicit defaults. If
  `customer_id` is required, the model can't forget it.
- **No `additionalProperties: true`** — close your objects so the model can't
  stuff in fields you'll silently drop.
- **Disjoint types over overloaded ones.** `get_user_by_id` + `search_users`
  beat `get_user(id?, query?)` with mutually-exclusive optionals.

> **CS adjacency —** This is **defensive API design**: make the type system
> enforce invariants so runtime validation has less to catch. Pre-conditions
> belong in the schema, not in the docstring.

### 12.4 The workbench iteration loop

ACI work is **iterative**, not one-shot. Anthropic's recommended workflow:

1. **Build the tool.** First pass — write description, schema, handler.
2. **Run a model on real tasks** that use it. Don't just unit-test the handler.
3. **Watch the failures.** Did it pick the wrong tool? Pass bad arguments?
   Hallucinate a parameter that doesn't exist?
4. **Diagnose the description, not the model.** 90% of "the model is dumb"
   bugs are actually "my description was ambiguous".
5. **Edit. Re-run. Iterate.** Treat the description as code.

> **CS adjacency —** **TDD for tools**: red (model fails to use the tool
> correctly) → green (rewrite description until model succeeds) → refactor
> (tighten schema, prune unused fields). The model is your acceptance test
> harness.

### 12.5 Tool-format choices matter

The _form_ you choose changes the failure surface:

| Format          | Strength                              | Weakness                                   |
| --------------- | ------------------------------------- | ------------------------------------------ |
| **JSON args**   | Strict, machine-checkable, idiomatic. | Brittle to escaping in nested strings.     |
| **XML args**    | Robust to embedded code/markup.       | Verbose; less standard tooling.            |
| **Diff format** | Tight for code edits (line-anchored). | Easy to mis-align hunks; hard to validate. |
| **Path string** | Compact for filesystem operations.    | Easy to confuse relative vs absolute.      |

**Rule:** Pick the format with the **fewest escaping rules** for the data
that will flow through it. A code-edit tool that takes a diff has one
escaping problem; a tool that takes a JSON-encoded string of code has two.

### 12.6 The ACI checklist

Before declaring a tool "production-ready":

1. **Name** — verb prefix (`get_`, `list_`, `search_`, `create_`, `delete_`).
2. **Description ≥ 3 sections** — what / when to use / when NOT / returns.
3. **Examples in description** — concrete call shapes, not just types.
4. **Closed schema** — `additionalProperties: false`; required fields explicit.
5. **Enums where possible** — never let the model invent category strings.
6. **Bounded numerics** — `minimum`/`maximum`/`maxLength` documented.
7. **Self-describing returns** — fields named for the model's next decision.
8. **Structured errors** — `{ ok, errorCategory, isRetryable, message }`
   (see [Lesson 3.2](./02-structured-errors-and-retryability.md)).
9. **Idempotency** — for destructive or stateful tools, accept an
   idempotency key.
10. **Tested with a model in the loop** — not just `pytest` on the handler.

> **Exam rule of thumb —** If the question describes "the model keeps picking
> the wrong tool" or "the model invents fields", the answer is **fix the
> ACI** (description / schema / examples), not "add more system-prompt rules".

> **CS adjacency —** ACI completes the symmetry that started in
> [Lesson 4.0 — Workflow patterns](../../05-agentic-architecture/lessons/00-workflow-patterns.md):
> _workflow patterns_ are the **structure** of agentic systems;
> _ACI_ is the **interface** through which the model perceives them.
> You need both.

---

Next → [Lesson 3.2 — Structured error responses & retryability](./02-structured-errors-and-retryability.md)
