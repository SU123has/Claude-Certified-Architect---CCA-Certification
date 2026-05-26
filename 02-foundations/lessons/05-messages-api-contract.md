# Lesson 1.5 — The Messages API Contract (Mocked)

> **Objective:** Internalize the _contract_ of Claude's Messages API by
> programming against our `FakeClaudeClient`. By the end of this lesson
> you'll be able to read any exam scenario and instantly map it to
> request/response shapes, `stop_reason` semantics, and where retries
> belong.

---

## 🔑 Opening scenario

> _"Your service makes a single Claude call. It returns with
> `stop_reason == "max_tokens"` and 'half a JSON object' in `content`. Your
> downstream parser explodes. Whose bug is this, and what are the **two**
> places you can fix it?"_

---

## 1. The request

A canonical Anthropic Messages call:

```python
msg = client.messages.create(
    model="claude-sonnet-4-5",
    max_tokens=1024,
    system="You are an invoice extractor.",
    messages=[
        {"role": "user", "content": "Here is the document: <text>"},
    ],
    temperature=0.0,
    stop_sequences=["</END>"],
    tools=[ ... ],          # optional; covered in Module 03
    tool_choice={"type": "auto"},  # optional
)
```

Key contractual notes:

- `system` is a **top-level argument**, not a message. This is intentional:
  it cleanly separates _operator_ instructions from _user_ input — and is
  the foundation of prompt-injection defenses (Module 07).
- `messages` is an alternating `user` / `assistant` history. The newest
  user turn is at the end. **You ship the state** (Lesson 1.1).
- `max_tokens` is the **output** ceiling. There is no separate
  "max_input_tokens" — it's bounded by the model's context window.

> **SWE adjacency — design by contract.** Pre-conditions: `messages` is
> non-empty, alternates roles correctly, total tokens fit in the context
> window. Post-conditions: response has a valid `stop_reason`, `usage` is
> populated. Invariant: identical inputs (with `T=0`) yield identical
> outputs.

---

## 2. The response

The response is a single `Message` object:

```python
msg.id            # "msg_abc123..."
msg.role          # "assistant"
msg.model         # "claude-sonnet-4-5-..."
msg.content       # list of TextBlock | ToolUseBlock
msg.stop_reason   # "end_turn" | "tool_use" | "max_tokens" | "stop_sequence"
msg.stop_sequence # which stop string fired (or None)
msg.usage.input_tokens
msg.usage.output_tokens
```

Things to memorize:

- **`content` is a list**, even if there's only one text block. This is
  because tool use mixes `TextBlock` ("Let me check that…") with
  `ToolUseBlock` ({"name": "search", "input": {...}}) in a single response.
- **`stop_reason` is your loop signal.** The exam returns to this dozens
  of times. The exhaustive list:
  - `end_turn` — model is done (the natural terminus).
  - `tool_use` — model wants you to invoke a tool and reply.
  - `max_tokens` — output hit your ceiling; the answer is truncated.
  - `stop_sequence` — model emitted one of your `stop_sequences`.

> **Memorize:** Loop termination is decided by `stop_reason`, not by
> parsing the text. This is anti-pattern #1 of the exam.

---

## 3. The agentic-loop skeleton (foreshadowing Module 04)

Just the shape — no real code yet:

```
def run_agent(client, tools, messages, max_iters=25):
    for _ in range(max_iters):           # safety net, not primary stop
        msg = client.messages.create(messages=messages, tools=tools, ...)
        if msg.stop_reason == "end_turn":
            return msg
        if msg.stop_reason == "tool_use":
            tool_results = invoke_each_tool(msg.tool_uses)
            messages.append({"role": "assistant", "content": msg.content})
            messages.append({"role": "user", "content": tool_results})
            continue
        if msg.stop_reason == "max_tokens":
            # production decision: retry with larger max_tokens? truncate? escalate?
            raise TruncatedOutputError(...)
        if msg.stop_reason == "stop_sequence":
            return msg
    raise RuntimeError("Hit max_iters safety net")
```

Three lessons fall out of this skeleton:

1. **`max_iters`** is a **safety net**, not the primary stop. The primary
   stop is `stop_reason == "end_turn"`. Conflating the two is exam
   anti-pattern #2.
2. **You append the assistant's `content` verbatim** to `messages` so the
   next iteration knows what's already been said and the tool result is
   attributed correctly.
3. **`max_tokens` is a real outcome**, not a rare bug. Plan for it.

---

## 4. Solving the opening scenario

> _"Returns `stop_reason == "max_tokens"`, partial JSON, parser explodes…"_

**Two fixes (you should know both):**

1. **Caller side (immediate):** raise `max_tokens`, or detect this and
   retry with a higher limit. Have a structured-output validator (Module
   02 L2.8) catch malformed JSON and request a clean reattempt.
2. **Producer side (durable):** ask the model for **smaller** units (e.g.,
   one line item at a time), or use **tool_use** (Module 02 L2.5) so the
   schema is enforced and the model is steered toward compact output.

Even better — and the exam's preferred answer — is **combine** them:
schema-bounded outputs _and_ defensive validation. Belt and suspenders.

---

## 5. Working code (against `FakeClaudeClient`)

Open and run [`02-foundations/examples/01_hello_claude.py`](../examples/01_hello_claude.py).
It demonstrates:

- Calling `messages.create(...)`.
- Inspecting `stop_reason`, `usage`, `content`.
- Handling each `stop_reason` value explicitly.
- A retry-on-`max_tokens` policy.

And the matching test [`02-foundations/examples/test_hello_claude.py`](../examples/test_hello_claude.py)
shows the **same pattern under test**, with no API key and no flakiness.

---

## 6. Why we mock the client

This is exam-relevant _and_ a senior-engineer-level lesson.

**Bad shape (tight coupling):**

```python
# in your business logic file
import anthropic
client = anthropic.Anthropic()    # global, side-effecting, untestable
msg = client.messages.create(...)
```

**Good shape (port/adapter):**

```python
# business logic depends only on the *port* (a Protocol)
def summarize(client: LLMPort, text: str) -> str:
    msg = client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=512,
        temperature=0.0,
        messages=[{"role": "user", "content": text}],
    )
    return msg.text

# tests inject a FakeClaudeClient
def test_summarize_returns_text():
    fake = FakeClaudeClient(script=[ScriptedResponse(text="ok")])
    assert summarize(fake, "long input") == "ok"
```

This is **hexagonal architecture** in five lines. It is also the _exact_
way real teams test LLM apps — they don't burn API budget on every test
run. We get the same payoff for free.

> **CS adjacency — hexagonal architecture.** Sometimes called Ports & Adapters
> (Alistair Cockburn, 2005). Your application defines abstract _ports_ (what
> it needs); concrete _adapters_ satisfy them. Swap adapters to change
> infrastructure without touching domain logic. Our `LLMPort` protocol is
> the port; `FakeClaudeClient` is the test-time adapter; a future
> `AnthropicSDKAdapter` would be the production one.

---

## 7. Retry & timeout philosophy

Three classes of failure to design for:

1. **Transient network / 5xx** → exponential backoff with jitter
   (CS6.1). The `tenacity` library is your friend.
2. **`max_tokens` truncation** → retry with larger `max_tokens` _or_
   redesign the prompt to fit. Don't loop forever; bound retries.
3. **`tool_use`** → not a failure. Invoke the tool and continue the loop.

We'll wire this up properly in Module 04. For now, recognize that **the
client returning `stop_reason == "tool_use"` is not an error** — it's the
agent contract.

---

## 8. Mini-exercise

Without running code:

1. Your agent loop sees `stop_reason == "max_tokens"` — should it retry?
   What changes between attempts?
2. Why is `messages` alternating `user`/`assistant` strictly required?
   What happens if you append two `user` messages in a row?
3. Where do you put the _cacheable_ part of a prompt — `system`, the first
   `user` message, or the most recent `user` message? Why?
4. Why is `system` a top-level argument rather than a `{"role":"system"}`
   message?

(Reference answers in [`exercises/README.md`](../exercises/README.md).)

---

## 9. Copilot drill

Paste into Copilot Chat:

```
Act as a Claude Messages-API expert reviewing my code. Critique this
snippet for production-readiness; focus on stop_reason handling, retry
policy, structured output, and testability. Suggest concrete changes.

------
import anthropic
client = anthropic.Anthropic()

def extract_invoice(text):
    r = client.messages.create(
        model="claude-3-5-sonnet-latest",
        max_tokens=1024,
        temperature=0.9,
        messages=[{"role":"user","content": "Extract JSON from: " + text}],
    )
    import json
    return json.loads(r.content[0].text)
------
```

Then compare to the issues we've already raised: temperature should be 0,
no `stop_reason` handling, no schema/tool-use, fragile `content[0].text`
indexing, no error handling on `json.loads`, no dependency injection.

---

## 10. Module-01 exit drill

At this point you should be able to whiteboard:

```
                ┌──────────────────────────┐
caller code ──> │ LLMPort (.messages.create)│ ──> FakeClaudeClient (tests)
                │                          │ ──> AnthropicSDKAdapter (prod)
                └──────────────────────────┘
                          │
                          ▼
                    Message { role, content[], stop_reason, usage }
                            │
        ┌───────────────────┼────────────────────┐
        ▼                   ▼                    ▼
    end_turn            tool_use            max_tokens / stop_sequence
   (return)         (invoke tool, loop)    (retry / shrink / escalate)
```

If you can re-draw that diagram from memory, take **Quiz Q1**
([`02-foundations/quiz.md`](../quiz.md)).

---

## 11. Anti-patterns this lesson kills

- "Parse the text to detect 'I'm done' for loop termination." → Use
  `stop_reason`.
- "Cap iterations at 3 as the main stop signal." → `max_iters` is a safety
  net.
- "Catch a generic `Exception` and retry blindly." → Distinguish
  transient (retry) from semantic (validate / escalate).
- "Inline `anthropic.Anthropic()` everywhere." → Inject the client
  through a port.

---

## 12. Glossary additions

**Messages API, `system` parameter, `messages`, `stop_reason`, `usage`,
`max_tokens`, hexagonal architecture, port/adapter, dependency injection.**

Now → run the working examples in `examples/`, then take
[Quiz Q1](../quiz.md).
