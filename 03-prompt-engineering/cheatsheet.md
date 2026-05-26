# Module 02 — Cheatsheet (1 page)

## The three channels

| Channel     | Holds                                                  | Controlled by |
| ----------- | ------------------------------------------------------ | ------------- |
| `system`    | role · capability · policy · contract · style · safety | operator      |
| `user`      | end-user data, retrieved docs (delimited!)             | end-user      |
| `assistant` | model output (or your prefill)                         | model         |

> Trust flows **system → assistant → user**, never up.
> Never f-string-interpolate user text into operator instructions.

## Good system prompt sections

```
1. ROLE   2. CAPABILITY   3. POLICY
4. CONTRACT   5. STYLE   6. SAFETY
```

## Adjectives → criteria

- "Concise" → word count.
- "Professional" → no contractions + no emoji + no first person.
- "Accurate" → source spans + confidence + refusal path.
- "Friendly" → greet by name + ≤ 1 exclamation point.

If you can't write the test, the model can't satisfy the rule.

## Few-shot

- 2–4 examples.
- Include the **typical**, **edge**, **correctly empty**, and a **negative
  (wrong → right)** case.
- Exact output format; no paraphrasing.
- Diversity > volume.

## Structured output — the canonical pattern

```python
client.messages.create(
    tools=[{"name":"record_X","description":"...","input_schema": SCHEMA}],
    tool_choice={"type":"tool","name":"record_X"},   # force it
    temperature=0.0,
    ...
)
(call,) = msg.tool_uses
data = MyPydanticModel.model_validate(call.input)
```

## `tool_choice` table

| Value                        | Effect                |
| ---------------------------- | --------------------- |
| omitted / `{"type":"auto"}`  | model decides         |
| `{"type":"any"}`             | must call _some_ tool |
| `{"type":"tool","name":"X"}` | must call X           |
| `{"type":"none"}`            | text only             |

## JSON Schema essentials

- `additionalProperties: false` — closed object.
- `required` — only what business logic needs.
- `enum` + `"other"` + `*_raw` — escape hatch.
- `oneOf` + `const` discriminator — variant types.
- `description` fields are _prompt content_ — use them.
- Always include a legal failure shape: `{"status":"error","reason":"..."}`.

## Validation-retry loop

```
call → parse → validate
       │
       ├─ ok → return
       └─ fail → append tool_result(is_error=true, errors) → retry (bounded)
```

Separate **validation retry** (with feedback) from **transport retry**
(backoff + jitter). Side-effecting tools must be **idempotent**.

## Multi-pass review

- **Drafter + reviewer** — separate sessions.
- Reviewer **may not rewrite**; only grade via structured output.
- Bound refinement loops (1–2 passes typically).
- LLM-as-judge biases: position · verbosity · self-preference · anchoring.
- Mitigate by: structured output + permutation/randomisation + diverse models.

## Anti-patterns this module kills

1. F-string interpolation of user input into operator instructions.
2. "Reply ONLY in JSON" as the JSON guarantee.
3. Adjectives instead of acceptance criteria.
4. Same-session "self-review" (drafter reviews itself).
5. Unbounded validation retries.
6. Side-effecting tools without idempotency keys.
7. Enums without an `"other"` escape hatch.
