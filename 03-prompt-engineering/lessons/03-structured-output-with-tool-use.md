# Lesson 2.3 — Structured Output via `tool_use` and JSON Schema Design

> **Time:** ~40 min · **Covers:** sub-lessons 2.5 + 2.6 of the module README.
>
> By the end you'll know why `tool_use` is the _correct_ answer to "give me
> JSON" in production, and you'll have a vocabulary for designing schemas
> that survive contact with real, messy data.

---

## 1. The "please return JSON" trap

The classical bad pattern:

```python
prompt = "Extract invoice fields. Reply ONLY in JSON. Do not include any text outside the JSON."
msg = client.messages.create(messages=[{"role": "user", "content": prompt + raw_text}])
data = json.loads(msg.text)   # 💥 sometimes
```

Why it breaks, even with Claude:

- The model occasionally prefixes "Here's the JSON:" or adds trailing
  prose ("…hope that helps!").
- It might emit _invalid_ JSON: trailing commas, unquoted keys, Python-style
  `True`, comments.
- The output may be partially truncated by `max_tokens` — leaving you with
  a half-object that _almost_ parses.
- Even when valid, the _schema_ may be wrong: missing required keys, extra
  keys, wrong types (`"42"` vs `42`).

You **can** mitigate with prompt techniques and prefill (L2.1 §6). But in
production, the model exposes a _better_ primitive: **tools**.

---

## 2. `tool_use` as a structured-output primitive

A tool definition is, at heart, a **JSON Schema**. When you register a tool
and tell the model "you may call this", the model returns a `ToolUseBlock`
whose `.input` field is constrained to that schema.

Even if you have _no real tool to execute_, you can use this mechanism
purely as a schema-enforcement trick. We call this pattern the
**virtual-tool extractor**.

### 2.1 Minimal example

```python
INVOICE_SCHEMA = {
    "type": "object",
    "properties": {
        "invoice_number": {"type": "string"},
        "issued_date":    {"type": "string", "format": "date"},
        "total_amount":   {"type": "number", "minimum": 0},
        "currency":       {"type": "string", "enum": ["USD", "EUR", "GBP", "INR", "other"]},
        "line_items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "description": {"type": "string"},
                    "quantity":    {"type": "integer", "minimum": 1},
                    "unit_price":  {"type": "number", "minimum": 0},
                },
                "required": ["description", "quantity", "unit_price"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["invoice_number", "total_amount", "currency", "line_items"],
    "additionalProperties": False,
}

msg = client.messages.create(
    model="claude-sonnet-4-5",
    max_tokens=2000,
    temperature=0.0,
    system="You are an invoice extractor. Use the record_invoice tool exactly once.",
    tools=[{
        "name": "record_invoice",
        "description": "Record the structured fields of an invoice.",
        "input_schema": INVOICE_SCHEMA,
    }],
    tool_choice={"type": "tool", "name": "record_invoice"},  # FORCE the tool
    messages=[{"role": "user", "content": raw_invoice_text}],
)

(tool_call,) = msg.tool_uses          # exactly one
invoice = tool_call.input             # already a dict; schema-shaped
```

What this buys you:

- **Guaranteed JSON.** No prose to strip; `tool_call.input` is a dict.
- **Schema enforcement** at the API layer (the model is constrained).
- **`tool_choice` forcing** (L2.4) eliminates the "what if the model
  decided not to call the tool?" branch.

> The exam tests this pattern explicitly. If a question says "guarantee
> JSON output," the **correct answer** is _forced tool_use with a JSON
> Schema_, not "tell the model to output JSON."

---

## 3. JSON Schema essentials

You don't need to memorize the whole JSON Schema spec, but you should
fluently read and write these constructs.

### 3.1 Core keywords

| Keyword                 | Meaning                                      |
| ----------------------- | -------------------------------------------- | -------- | --------- | --------- | -------- | ------- | ------- |
| `type`                  | `"string"                                    | "number" | "integer" | "boolean" | "object" | "array" | "null"` |
| `properties`            | (object) field definitions                   |
| `required`              | (object) which fields must be present        |
| `additionalProperties`  | (object) `false` = closed; `true` = open     |
| `items`                 | (array) schema for elements                  |
| `enum`                  | exact allowed values                         |
| `oneOf` / `anyOf`       | union types                                  |
| `format`                | semantic hint (`"date"`, `"email"`, `"uri"`) |
| `minimum`/`maximum`     | numeric bounds                               |
| `minLength`/`maxLength` | string bounds                                |
| `pattern`               | regex constraint on a string                 |

### 3.2 `required` vs optional

The default is **optional**. Mark a key `required` if and only if your
**business logic** breaks without it. Two failure modes to avoid:

- **Over-requiring.** "All 14 invoice fields are required." → the model
  hallucinates values when source data is missing.
- **Under-requiring.** Only `invoice_number` is required. → downstream
  code crashes when `total_amount` is absent in 30% of records.

The discipline: `required` = "must exist for downstream code to be sound."

### 3.3 Closed vs open objects

```jsonc
"additionalProperties": false   // CLOSED: extra keys rejected
"additionalProperties": true    // OPEN: extra keys allowed
```

Default to **closed** for extraction schemas. Open schemas allow the model
to invent fields, which is exactly what you're trying to prevent.

Exception: schemas for _tool results_ you pass back to the model — those
can be open, because the model's reading them, not writing them.

### 3.4 Enums and the "other" escape hatch

Enums are the schema's way of saying "one of these exact values." Real data
is messier than your enum. The pattern:

```json
{
  "currency": {
    "type": "string",
    "enum": ["USD", "EUR", "GBP", "INR", "other"]
  }
}
```

Then also include a free-text `currency_raw` field:

```json
{
  "currency": { "enum": ["USD", "EUR", "GBP", "INR", "other"] },
  "currency_raw": {
    "type": "string",
    "description": "Original string as it appeared."
  }
}
```

The model now has a _legal_ way to admit "I don't recognize this currency"
without hallucinating `"USD"` to satisfy the enum. Downstream code can
inspect `currency_raw` to triage.

> **CS adjacency — algebraic data types (sum types).** `enum` is a closed
> sum. Adding `"other"` is the closest you get to an _open_ sum in JSON
> Schema. Real type systems handle this elegantly; JSON Schema doesn't, so
> you encode it manually.

### 3.5 Discriminated unions (`oneOf` + tag)

When a field can be one of several shapes, **discriminate** with an
explicit tag:

```json
{
  "type": "object",
  "oneOf": [
    {
      "properties": {
        "kind": { "const": "card" },
        "card_last4": { "type": "string", "pattern": "^[0-9]{4}$" }
      },
      "required": ["kind", "card_last4"]
    },
    {
      "properties": {
        "kind": { "const": "bank" },
        "iban": { "type": "string" }
      },
      "required": ["kind", "iban"]
    }
  ]
}
```

The `kind` field is the discriminator. Without it, validators (and humans
reading the output) have to guess which arm of the union applies. With it,
parsing is a 1-line `match`.

---

## 4. Description fields are not decoration — they are _prompt_

Every `description` you put inside a JSON Schema is shown to the model. Use
this to:

- Explain units. `"description": "Total amount in the smallest currency unit (e.g., cents)."`
- Disambiguate. `"description": "Use ISO-3166-1 alpha-2 (e.g., 'US', 'GB')."`
- Anchor uncertain values. `"description": "If not stated, use null. Do NOT guess."`

A field with a clear `description` typically extracts 10–20 points more
accurately than the same field with `"description": "the date"`.

---

## 5. The shape of a good extraction schema

A _real-world_ invoice schema, lightly opinionated:

```jsonc
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "invoice_number": {
      "type": "string",
      "description": "Exact invoice number string. Preserve leading zeros.",
    },
    "issued_date": {
      "type": ["string", "null"],
      "format": "date",
      "description": "ISO 8601 date (YYYY-MM-DD). Null if not stated.",
    },
    "due_date": { "type": ["string", "null"], "format": "date" },

    "currency": {
      "type": "string",
      "enum": ["USD", "EUR", "GBP", "INR", "other"],
    },
    "currency_raw": { "type": "string" },

    "total_amount": {
      "type": "number",
      "minimum": 0,
      "description": "Pre-tax + tax total. In the same currency as `currency_raw`.",
    },

    "line_items": {
      "type": "array",
      "items": {
        /* … */
      },
    },

    "confidence": {
      "type": "number",
      "minimum": 0,
      "maximum": 1,
      "description": "Self-reported extraction confidence (0..1).",
    },
    "extraction_notes": {
      "type": "string",
      "description": "Any ambiguity or guesses you made; empty if none.",
    },
  },
  "required": [
    "invoice_number",
    "currency",
    "currency_raw",
    "total_amount",
    "line_items",
    "confidence",
  ],
}
```

Notice the production-grade touches:

- `null` is an _allowed_ type for genuinely-optional dates → no hallucination.
- `currency` + `currency_raw` → enum closure with escape hatch.
- `confidence` lets you route low-confidence extractions to human review.
- `extraction_notes` is a "show your work" field — invaluable for debugging.

---

## 6. Where to put the schema fields

You have three places to teach the model your contract:

1. **`system` prompt** — overall role & policy ("Use the `record_invoice`
   tool. Do not omit fields.").
2. **Tool `description`** — task-level summary.
3. **Field `description`** — units, formats, edge cases (most under-used!).

Put each piece of guidance in the **most local** place where it's
relevant. Don't restate field-level rules in the system prompt — when
they drift apart (they will), the field-level wins because it's right next
to the field.

---

## 7. Error semantics in the schema

Pattern: include an explicit `error` arm in the union so the model has a
_legal_ way to say "I can't extract this."

```json
{
  "oneOf": [
    {
      "properties": {
        "status": { "const": "ok" },
        "data": { "$ref": "#/$defs/Invoice" }
      },
      "required": ["status", "data"]
    },
    {
      "properties": {
        "status": { "const": "error" },
        "error_reason": { "type": "string" }
      },
      "required": ["status", "error_reason"]
    }
  ]
}
```

Without this, faced with garbage input the model will fabricate a
fully-populated `Invoice` because that's the only legal output. Give it a
legal "refusal" output and it will take it ~9 times out of 10.

> **Robustness principle.** "Be conservative in what you produce; liberal
> in what you accept." Your schema is the producer-contract — be strict
> on the model side; relaxed on the consumer side. More in
> [`../11-cs-system-design/lessons/cs03-parsing-validation/02-robustness-principle.md`](../../11-cs-system-design/lessons/cs03-parsing-validation/02-robustness-principle.md).

---

## 8. Validating the output (defense in depth)

Even with `tool_use`, **validate the parsed dict locally**. The model can
omit non-required fields, return `null` where you'd prefer an empty list,
etc. Use a library:

- **`jsonschema`** — direct JSON Schema validation.
- **`pydantic`** — define a Python model; get parsing + validation +
  helpful errors for free. (Recommended for our exercises.)

```python
from pydantic import BaseModel, Field

class LineItem(BaseModel):
    description: str
    quantity: int = Field(ge=1)
    unit_price: float = Field(ge=0)

class Invoice(BaseModel):
    invoice_number: str
    total_amount: float = Field(ge=0)
    currency: str
    line_items: list[LineItem]

invoice = Invoice.model_validate(tool_call.input)
```

If validation fails, you have two strategies:

- **Fail fast.** Raise; let the caller decide. Right for batch pipelines.
- **Retry with feedback.** Pass the validation error back to the model and
  let it correct itself. Right for interactive flows. (Lesson 2.4.)

---

## 9. Mini-exercise

Design schemas for these scenarios. Reference answers in
[`../exercises/README.md`](../exercises/README.md#e23).

1. A medical-report classifier: must categorize one of ten conditions
   _and_ report uncertainty (low/medium/high). Allow "unsure".
2. A meeting-minute summarizer: extracts list of decisions and a list of
   action items, each with optional assignee and due date.
3. A toxicity moderator: returns boolean _and_ a category from
   `{harassment, hate, self_harm, sexual, violence, other_safe, other_unsafe}`.
4. A trade-confirmation parser: must handle both **stock** (ticker,
   shares) and **option** (ticker, expiry, strike, call/put) records.

---

## 10. Copilot drill

> _"Here's a JSON Schema for invoice extraction. Critique it for: closed/
> open objects, hallucination risk, enum-escape-hatch, error semantics,
> and field descriptions. Then rewrite it. [paste your schema]"_

---

## 11. Key takeaways

- For guaranteed JSON, use **`tool_use` with a JSON Schema**, optionally
  forced via `tool_choice`. Do **not** rely on "please reply in JSON."
- Default to **closed objects** (`additionalProperties: false`).
- Enums should usually include `"other"` plus a `*_raw` text field.
- Use **discriminated unions** (`oneOf` + a `kind` const) for variant data.
- `description` fields are _prompts to the model_ — use them aggressively.
- Always include a **legal failure shape** (`{"status": "error", ...}`).
- Validate locally with `pydantic` or `jsonschema`. Belt + braces.

Next → [Lesson 2.4 — `tool_choice` modes and validation-retry loops](./04-tool-choice-and-validation-retry.md)
