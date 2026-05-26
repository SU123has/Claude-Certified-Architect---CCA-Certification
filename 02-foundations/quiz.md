# Quiz Q1 — LLM & Claude Foundations

> 10 scenario-style multiple-choice questions. Aim for **≥ 9/10**.
> Treat it like the real exam: read the _scenario_, eliminate
> anti-patterns, then choose.
>
> Take it once _closed-book_. Then check the answer key. Wrong answers
> go to `01-meta/error-log.md` with a _why_.

---

## Q1.1

You're shipping a Claude-based JSON extractor. After one week, your
evaluation suite shows that ~12% of outputs _vary_ run-to-run on identical
inputs, breaking your downstream parser cache. Which single change is most
likely to fix ≥ 80% of the variance?

A. Set `top_p = 1.0`.
B. Set `temperature = 0.0`.
C. Add a `system` prompt that says "Be deterministic."
D. Pin a specific Claude model version (e.g., `claude-sonnet-4-5-20251022`).

---

## Q1.2

Your customer-support assistant "forgets" the user's name mid-conversation.
Engineers confirm each `messages.create` call passes **only the latest user
turn** to the API. Why does the assistant occasionally _appear_ to remember?

A. The Anthropic API caches recent conversations server-side per user.
B. Claude infers context probabilistically from phrasing — coincidence.
C. The `system` parameter retains state across calls.
D. The `stop_reason` field carries hidden conversation context.

---

## Q1.3

You receive `stop_reason == "max_tokens"` and partial JSON. Which is the
**most production-grade** response?

A. Wrap the parser in `try/except` and swallow the error.
B. Retry indefinitely until the model finishes.
C. Either raise a typed error or retry with larger `max_tokens` and a
schema-enforcing tool definition; bound retries.
D. Lower `temperature` and try again.

---

## Q1.4

For a hub-and-spoke research agent with one coordinator and 20
parallel investigator subagents (each reads one page and extracts ≤ 5
facts), which model assignment is most cost-effective _and_ exam-aligned?

A. Opus coordinator, Opus subagents.
B. Sonnet coordinator, Sonnet subagents.
C. Sonnet/Opus coordinator, Haiku subagents.
D. Haiku coordinator, Sonnet subagents.

---

## Q1.5

Your workload: 1M PDF summaries/month, ~7,000 input tokens, ~300 output
tokens per call. Using the curriculum's toy prices (Sonnet: $3/$15 per M
in/out; Haiku: $0.80/$4), what's the approximate monthly cost difference
between Sonnet and Haiku?

A. ~$5,000
B. ~$10,000
C. ~$19,000
D. ~$50,000

---

## Q1.6

Which statement about `stop_sequences` is **true**?

A. The API stops generating _and_ includes the stop string in the output.
B. The API stops generating; `stop_reason` becomes `"stop_sequence"`; the
stop string is excluded from `content`.
C. `stop_sequences` is a probabilistic hint; the model may ignore it.
D. `stop_sequences` and `max_tokens` are mutually exclusive.

---

## Q1.7

A junior dev wraps `anthropic.Anthropic()` as a module-level global inside
`billing/invoice_extractor.py`. Tests are slow, flaky, and burn API budget.
What's the **first** refactor an architect should recommend?

A. Move the global to a singleton with lazy init.
B. Add caching to the HTTP client.
C. Inject the client through a `Protocol` and use a `FakeClaudeClient` in tests (ports/adapters).
D. Switch to a smaller model in tests.

---

## Q1.8

Which of the following is _NOT_ a valid `stop_reason` value?

A. `end_turn`
B. `tool_use`
C. `done`
D. `stop_sequence`

---

## Q1.9

Your team plans to summarize the **same 50-page policy document** as part
of every customer-support call (~10k tokens of policy + ~500 tokens of
the user's specific question). Which technique most directly cuts cost?

A. Switch to Opus for "better reasoning."
B. Lower `temperature` to 0.
C. Use **prompt caching** with the policy doc as the cacheable prefix and
the user's question as the uncached suffix.
D. Increase `max_tokens` so the summary doesn't truncate.

---

## Q1.10

You write the agent skeleton below. A reviewer flags it as containing the
**most common exam anti-pattern**. Which one?

```python
for _ in range(3):
    msg = client.messages.create(messages=history, tools=tools, ...)
    if "I'm done" in msg.text.lower():
        break
    if msg.tool_uses:
        handle(msg.tool_uses)
        history.append(...)
```

A. The agent uses tools at all (should use prompt chaining instead).
B. The loop uses an iteration cap _and_ parses natural language for
termination; should use `stop_reason` instead.
C. The agent doesn't call `messages.create` enough times.
D. `tools` should be loaded inside the loop, not outside.

---

# Answer Key & Rationale

> Cover the answers below until you've finished. **No peeking.**

<details>
<summary>Show answers</summary>

| #    | Answer | Why (and what the distractors test)                                                                                                                                                                                                           |
| ---- | ------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1.1  | **B**  | `T=0` collapses sampling to argmax → deterministic. (D is _also_ good practice but pinning the version alone doesn't stop within-version sampling variance. C is "prompt-based enforcement of a probabilistic property" — exam anti-pattern.) |
| 1.2  | **B**  | Stateless inference + lucky phrasing. (A, C, D are exam distractors all describing nonexistent state mechanisms.)                                                                                                                             |
| 1.3  | **C**  | Typed error / bounded retry with schema. (A swallows real bugs; B is unbounded retry — runaway cost; D doesn't address truncation.)                                                                                                           |
| 1.4  | **C**  | Smart coordinator, cheap-and-many subagents — the canonical multi-agent pattern.                                                                                                                                                              |
| 1.5  | **C**  | Sonnet ≈ $25.5k/month; Haiku ≈ $6.8k/month → ~$18.7k delta.                                                                                                                                                                                   |
| 1.6  | **B**  | The stop sequence terminates and is excluded; `stop_reason="stop_sequence"`. (D is false — they coexist; C is false — it's deterministic.)                                                                                                    |
| 1.7  | **C**  | Hexagonal / port-adapter is _the_ architectural fix; A & B address symptoms; D doesn't fix testability.                                                                                                                                       |
| 1.8  | **C**  | The four valid values are `end_turn`, `tool_use`, `max_tokens`, `stop_sequence`.                                                                                                                                                              |
| 1.9  | **C**  | Prompt caching directly targets the repeated 10k-token prefix. (A increases cost; B doesn't reduce tokens; D may even _increase_ output.)                                                                                                     |
| 1.10 | **B**  | Anti-pattern #1+#2 combined: NL parsing for termination + arbitrary iteration cap as primary stop. Should use `stop_reason == "end_turn"`.                                                                                                    |

</details>

---

## Reflection (write in `notes-from-me.md`)

- Which question surprised you? Why?
- Which anti-pattern would you _not_ have flagged a month ago?
- Pick one wrong answer and write a 2-sentence "if I see this on the
  exam, I will…" mnemonic.

When you score ≥ 9/10 here, you're ready for Module 02.
