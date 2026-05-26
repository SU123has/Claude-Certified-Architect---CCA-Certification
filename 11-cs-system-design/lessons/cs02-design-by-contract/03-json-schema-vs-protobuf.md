# CS2.3 — Schema Languages: JSON Schema vs Protobuf vs Avro

> Where it slots in: paired with Module 02 L2.3 (JSON Schema design). ~15 min.

---

## 1. The three contenders

| Language                        | Format      | Schema-aware?                  | Backward-compat            | Typical home                        |
| ------------------------------- | ----------- | ------------------------------ | -------------------------- | ----------------------------------- |
| **JSON Schema**                 | JSON        | Yes (via schema doc)           | Manual                     | Web APIs, OpenAI/Claude tool inputs |
| **Protocol Buffers (Protobuf)** | binary      | Yes (via `.proto`)             | Strong rules (tag numbers) | gRPC, internal services             |
| **Apache Avro**                 | binary/JSON | Yes (schema travels with data) | Strong rules (named types) | Kafka, big-data pipelines           |

All three answer the same question: _what does the data look like, and
how do producers/consumers agree across versions?_

---

## 2. JSON Schema — what we use with Claude

You've seen the basics (Module 02 L2.3). Strengths:

- Human-readable.
- The schema is itself JSON; transmissible over any JSON channel.
- Composable: `$ref`, `oneOf`, `allOf`, `$defs`.
- Wide tooling: validators in every language; `pydantic` round-trips.

Weaknesses:

- No first-class versioning. You roll your own (`schemaVersion`).
- Backward-compatibility rules are _cultural_, not enforced by the format.
- Large schemas become unwieldy quickly.

Best for: tool-input contracts to Claude (that's the whole module 02
story), public REST APIs, OpenAPI-style documentation.

---

## 3. Protobuf

`person.proto`:

```protobuf
syntax = "proto3";

message Person {
  string name      = 1;     // tag numbers are part of the contract
  int32  age       = 2;
  repeated string emails = 3;
}
```

Strengths:

- Binary; small, fast.
- **Tag numbers** create stable backward compatibility: never reuse a
  number; new optional fields are safe to add.
- Code-gen across many languages; gRPC is built on it.

Weaknesses:

- Opaque to humans without the `.proto`.
- The "default zero values" make `present vs absent` ambiguous unless
  you use `optional` wrappers.

Best for: high-volume internal services; gRPC; mobile clients (size
matters).

---

## 4. Avro

Avro schemas (also JSON-shaped) accompany every message in the data
stream:

```json
{
  "type": "record",
  "name": "Person",
  "fields": [
    { "name": "name", "type": "string" },
    { "name": "age", "type": "int" },
    { "name": "emails", "type": { "type": "array", "items": "string" } }
  ]
}
```

Strengths:

- Schema-with-data: a consumer can deserialize records by reading the
  embedded (or registry-pointed) schema.
- Strong evolution rules: writer schema vs reader schema; defaults make
  fields optional.
- First-class in Kafka (via Confluent Schema Registry).

Weaknesses:

- Requires a schema registry for many real workloads.
- Less popular outside data-engineering.

Best for: Kafka topics, big-data pipelines, anywhere schema evolution
is a daily concern.

---

## 5. Schema evolution — the real test

The thing that distinguishes a good schema choice is _what happens at
version 7_.

| Change                 | JSON Schema      | Protobuf                               | Avro                     |
| ---------------------- | ---------------- | -------------------------------------- | ------------------------ |
| Add **optional** field | safe (default)   | safe                                   | safe (w/ default)        |
| Add **required** field | breaks old data  | unsafe                                 | needs default to be safe |
| Rename field           | breaks both      | unsafe (use new tag)                   | unsafe (use alias)       |
| Remove field           | breaks consumers | safe (don't reuse tag)                 | safe (with policy)       |
| Change type            | breaks           | unsafe (sometimes safe within numeric) | unsafe                   |

For Claude tool schemas, you're usually shipping in lockstep with the
client — schema changes happen one version at a time. The risks are
_data files in storage_ and _consumers reading old logs_. Treat your
extraction schemas like an API: deprecate, never break.

> **Producer/consumer hygiene.** Producers should be conservative; consumers
> should be liberal (the Robustness Principle, CS3.2). Translated:
> producers write current-version data only; consumers should tolerate
> _old_ and _future_ versions where possible.

---

## 6. Tying back to Module 02

When you design a `record_invoice`-style tool schema:

- Treat it as a **versioned API**. Add a `schema_version` field.
- Keep older client versions working by _only adding optional fields_.
- If you must break, ship a new tool name (`record_invoice_v2`) — never
  reuse `record_invoice` with incompatible semantics.

For internal LLM pipelines that pass data between services, **Protobuf**
or **Avro** beats JSON Schema for size and evolution safety; but for the
LLM-call boundary itself, **JSON Schema is the right (and only) choice**.

---

## 7. Mini-exercise

You've shipped:

```jsonc
{
  "type": "object",
  "properties": {
    "amount": { "type": "number" },
    "currency": { "enum": ["USD", "EUR"] },
  },
  "required": ["amount", "currency"],
}
```

…and now you need to add `tax_amount` and support `INR`. Design the
_safe_ change set across:

(a) the schema, (b) the writer, (c) the reader. Hints:

- `tax_amount` must be optional with a default of `0.0` if you can't
  guarantee writers send it.
- Adding `INR` to the enum is safe **for writers** (they may now use it)
  but readers must tolerate it. Update readers first.
- Bump `schema_version: 2`. Readers branch on version where behavior
  differs.

---

## 8. Resources

- Martin Kleppmann, _Designing Data-Intensive Applications_ — Chapter 4
  is the definitive treatment.
- Protobuf docs: _language guide proto3_.
- Avro spec at `avro.apache.org`.

End of CS2 block. **Take CS-Quiz A** after CS3 ("Parsing & Validation").

Next CS block → [`cs03-parsing-validation/`](../cs03-parsing-validation/) (paired with Module 02 L2.4/2.5 and Module 03).
