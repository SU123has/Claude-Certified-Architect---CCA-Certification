# Module 01 — Cheatsheet (1 page)

Review the **week before** the exam.

## Mental model

- Claude is a **pure function**: `output = f(input_tokens, weights, sampling_params)`.
- **Stateless across calls.** You ship the conversation state.
- Attention is ~O(n²) in sequence length → long prompts cost more & are slower.

## Request shape

```python
client.messages.create(
    model="claude-sonnet-4-5",
    max_tokens=...,             # OUTPUT ceiling
    system="...",               # top-level, NOT a message
    messages=[                  # strict user/assistant alternation
        {"role": "user", "content": "..."},
    ],
    temperature=0.0,            # ALWAYS 0 for structured/production
    top_p=1.0,                  # leave alone unless you have a reason
    stop_sequences=["</END>"],  # deterministic truncation
    tools=[...],                # Module 03
    tool_choice={"type": "auto"},
)
```

## Response shape

```
msg.role           = "assistant"
msg.content        = [TextBlock | ToolUseBlock, ...]
msg.stop_reason    ∈ {"end_turn", "tool_use", "max_tokens", "stop_sequence"}
msg.stop_sequence  = the matched string, or None
msg.usage.input_tokens / output_tokens
```

## The four `stop_reason` values

| Value           | Meaning                        | Loop action                      |
| --------------- | ------------------------------ | -------------------------------- |
| `end_turn`      | Model is done                  | return                           |
| `tool_use`      | Model wants a tool invoked     | invoke, append, continue         |
| `max_tokens`    | Output ceiling hit             | retry larger / shrink / escalate |
| `stop_sequence` | A `stop_sequences` entry fired | usually return; verify content   |

## Cost math (toy prices)

| Model      | $/M in | $/M out |
| ---------- | ------ | ------- |
| Opus       | 15.00  | 75.00   |
| Sonnet 4.5 | 3.00   | 15.00   |
| Haiku 4    | 0.80   | 4.00    |

- 1 token ≈ 4 chars (English).
- Output is ~5× input cost.
- **Cascading models** (Haiku → Sonnet → Opus on demand) usually wins.
- **Prompt caching** ≈ 10× cheaper input for repeated prefixes.

## Sampling rules of thumb

| Use case                                        | T       |
| ----------------------------------------------- | ------- |
| Structured / classification / extraction / code | 0.0     |
| User-facing chat where tone matters             | 0.2–0.5 |
| Brainstorming / creative drafts                 | 0.7–1.0 |

> If you need "reproducible", say `T=0` and pin the model version.

## Model selection cheat

| Workload trait                                       | Pick   |
| ---------------------------------------------------- | ------ |
| Volume + simple schema + tight latency               | Haiku  |
| Default production workhorse                         | Sonnet |
| Hard reasoning, multi-doc synthesis, hub coordinator | Opus   |
| Subagent in hub-and-spoke                            | Haiku  |

## SWE/CS lenses (exam-relevant)

- **Hexagonal architecture / port-adapter** → makes LLM apps testable; we
  use `LLMPort` + `FakeClaudeClient`.
- **Pure functions** → enable caching; `T=0` is what makes the cache key
  meaningful.
- **Design by contract** → `system` = operator instructions,
  `messages` = user/assistant turns, `stop_reason` = the contract.
- **Big-O of attention** → why long prompts cost & slow.

## Anti-patterns this module kills

1. Parse text to decide loop end → use `stop_reason`.
2. Iteration cap as primary stop → safety net only.
3. "Bigger model = safer" → right-size by eval.
4. Inline `anthropic.Anthropic()` globally → inject through a port.
5. `temperature=0.9` on structured output → use 0.
6. "Claude remembers users" → no; you ship state.
