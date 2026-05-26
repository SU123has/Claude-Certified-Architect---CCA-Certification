# Lesson 4.1 — The Agentic Loop: Lifecycle, `stop_reason`, and the Minimal Implementation

> **Time:** ~40 min · **Covers:** sub-lessons 4.1 + 4.2 + 4.3.
>
> An "agent" sounds magical. It isn't. It's a `while` loop around the
> Messages API plus an executor for tool calls. The magic is in _when
> you decide to stop looping_. Most production agent bugs are exit-
> condition bugs.

---

## 1. The agentic loop in 12 lines

```python
def run_agent(client, system, tools, handlers, user, max_steps=10):
    messages = [{"role": "user", "content": user}]
    for _ in range(max_steps):
        msg = client.messages.create(
            model="claude-sonnet-4-5", max_tokens=1024,
            system=system, tools=tools,
            tool_choice={"type": "auto"}, messages=messages)
        if msg.stop_reason == "end_turn":
            return msg.text
        if msg.stop_reason == "tool_use":
            messages.append({"role": "assistant", "content": msg.content})
            messages.append({"role": "user", "content": [
                exec_tool(handlers, tu) for tu in msg.tool_uses]})
            continue
        raise AgentError(f"unexpected stop_reason {msg.stop_reason!r}")
    raise AgentError("step budget exhausted")
```

That is, _literally,_ what an agent is. Everything else in this module
is hardening, decomposition, and observability on top of this skeleton.

> You already built a version of this in Module 03's
> [`02_error_envelope_and_agent_loop.py`](../../04-tools-and-mcp/examples/02_error_envelope_and_agent_loop.py).
> This lesson is the formal treatment.

---

## 2. The lifecycle as a state machine

Six states, one external event ("model response arrives"):

```mermaid
stateDiagram-v2
    [*] --> WaitingForModel
    WaitingForModel --> InspectingResponse: response arrived
    InspectingResponse --> ExecutingTools: stop_reason="tool_use"
    InspectingResponse --> Returning: stop_reason="end_turn"
    InspectingResponse --> Failing: stop_reason in {max_tokens, refusal, …}
    ExecutingTools --> WaitingForModel: tool_results appended
    Returning --> [*]
    Failing --> [*]
```

Two things to internalize:

- **The transition out of `InspectingResponse` is driven entirely by
  `stop_reason`.** Not by parsing the model's prose. Not by regex. Not
  by "did the model say 'I'm done'?" — that's an anti-pattern (§4).
- **The loop has at least one external bound** (`max_steps`) so liveness
  can never depend on the model deciding to stop.

> **CS adjacency — liveness vs safety.** A loop has a _safety property_
> ("never call a forbidden tool") and a _liveness property_ ("eventually
> terminates"). The model can violate both. The harness must guarantee
> liveness _unconditionally_; safety is a layered defense.

---

## 3. `stop_reason` exhaustively

| Value           | Meaning                                      | Loop action                                                 |
| --------------- | -------------------------------------------- | ----------------------------------------------------------- |
| `end_turn`      | model is done; final answer in text blocks   | return `msg.text` to caller                                 |
| `tool_use`      | model wants one or more tool calls           | execute, append tool_results, continue                      |
| `max_tokens`    | output truncated mid-response                | either give it more budget and retry, or surface as failure |
| `stop_sequence` | a configured `stop_sequences` string was hit | usually return; you set this on purpose                     |
| `pause_turn`    | extended-thinking / interleaved mode pause   | resume per docs; not in scope here                          |
| `refusal`       | safety classifier blocked                    | surface; do not retry blindly                               |

Two patterns from the table:

- **Always switch on the enum.** Never branch on text content for
  control flow.
- **`max_tokens` is recoverable, `refusal` is not.** Treat the former
  as a programming bug (give more budget); treat the latter as a
  policy event (log, surface, stop).

---

## 4. Anti-patterns (the postmortem catalog)

These are the failure modes that show up in real outages and on the
exam.

### 4.1 Natural-language termination

```python
# DON'T:
if "i'm done" in msg.text.lower() or "thank you" in msg.text.lower():
    return msg.text
```

The model's wording is non-deterministic. One day it says "I'm done";
the next day "Hope that helps!"; the next day it doesn't say either
because the user prompt was in French. Use `stop_reason`. Always.

### 4.2 Arbitrary high step caps "just to be safe"

```python
# DON'T:
for _ in range(1000): ...
```

A real postmortem: a coordinator agent dispatched subagents in a loop;
the spec change made one tool unreliable; the model retried; the
harness allowed 1000 steps; one user's session burned $40k in tokens
before the cap fired. Pick a cap that _makes sense for the workflow_
(typically 5-30), and surface a typed exception when it fires.

### 4.3 Letting the model decide retries

Module 03 covered this; the principle restated: **the harness counts
retries, not the model.** Bound retries _per tool_ and _globally per
loop_.

### 4.4 Ignoring unfamiliar `stop_reason`

If your switch doesn't handle a value, the loop should **fail loudly**,
not silently `continue`. A silent continue can turn a refusal into an
infinite loop.

### 4.5 Mutating `messages` in place where the model can see it

Don't strip earlier `tool_use`/`tool_result` blocks "to save tokens"
without thought. The model uses those to reason about progress. If you
need to compact, use **summarization passes** (Module 06), not raw
deletion.

### 4.6 No timeout on tool execution

A 60s hung HTTP request inside `exec_tool` blocks the whole loop. Wrap
each tool call in a hard timeout; convert timeouts to `timeout`
envelopes (Module 03 L3.2).

### 4.7 No audit trail

If you can't replay what happened in a failing session, you can't fix
it. Every loop should log: each model call's `(model, input_tokens,
output_tokens, stop_reason, tool_uses)`, each tool call's
`(name, args_hash, outcome_category, latency)`.

---

## 5. Step budgets vs deadlines

Two different bounds, both useful:

- **Step budget** (`max_steps`): caps how many model turns. Protects
  against pathological loops where each step is small but there are
  many.
- **Deadline** (`now() + duration`): caps wall-clock. Protects against
  slow tools or slow models.

A robust loop checks **both** on each iteration:

```python
deadline = time.monotonic() + 60.0
for step in range(max_steps):
    if time.monotonic() > deadline:
        raise AgentTimeout(...)
    ...
```

In multi-agent systems (L4.3-L4.4), inherit the _parent's_ remaining
budget for subagents; don't reset.

---

## 6. The "happy path" plus three failure paths

Walk through the four cases concretely. Assume tools=[`search`], user
asks for invoices for Acme.

### 6.1 Happy: one tool call → answer

1. Step 1: `tool_use(search, {query:"Acme"})`.
2. Harness executes; appends `tool_result(success)`.
3. Step 2: `end_turn`, text "Found INV-1 from Acme for $100."
4. Loop returns. 2 steps consumed.

### 6.2 Recoverable failure: rate-limited tool

1. Step 1: `tool_use(search, …)`.
2. Tool returns envelope `{rate_limited, retryable, retryAfter:2}`.
3. Step 2: model retries → success.
4. Step 3: `end_turn`. 3 steps.

### 6.3 Permanent failure: invalid input

1. Step 1: `tool_use(search, {query:""})`.
2. Tool returns `{invalid_input, not retryable}`.
3. Step 2: model fixes args → success.
4. Step 3: `end_turn`. 3 steps.

### 6.4 Pathological: refusal

1. Step 1: model returns `stop_reason=refusal`.
2. Loop logs, raises `AgentRefused`.
3. Loop ends with no answer. 1 step.

These four shapes cover ~90% of production traces.

---

## 7. The reactor / event-loop analogy

The agentic loop is structurally identical to an OS event loop:

| OS reactor                  | Agent loop              |
| --------------------------- | ----------------------- |
| `select()` for fd readiness | wait for model response |
| Dispatch handler per fd     | dispatch per `tool_use` |
| Handler enqueues responses  | append `tool_result`    |
| Loop terminates on `EOF`    | terminate on `end_turn` |

This is why the patterns from systems programming (deadlines,
backpressure, bulkheads) transfer cleanly. We'll use them throughout
the module.

> **CS adjacency — reactor pattern.** See Douglas Schmidt's POSA2.
> The "Reactor" lets a single thread service many concurrent event
> sources. Our agent is a single-threaded reactor that services one
> source (the model) and N tool sinks. Mapping it to actual concurrent
> subagents is L4.3-L4.4.

---

## 8. The runtime cost picture

A single loop turn costs:

- One Messages API call (input tokens + output tokens).
- N tool executions (their compute / external calls).
- Latency = `max(model_call, sum(tool_latencies))` roughly — model
  call is serial; tool calls are parallel within the turn.

For a 5-step happy path with a 3s model latency and ~1s tool latency,
total wall-clock ≈ 20s. That's why we'll obsess about parallelism (in
L4.3) and prompt caching (Module 06).

---

## 9. Code → `examples/01_agent_state_machine.py`

The example for this lesson:

- An `AgentState` enum + explicit transitions.
- A `run()` that drives the loop, switching on `stop_reason`.
- A step budget AND a deadline.
- A _trace_ the loop builds for every run — replayable, inspectable.

You'll find tests covering: happy path, tool-use loop, refusal, step
budget exhaustion, deadline exceeded, unknown stop_reason.

---

## 10. Mini-exercise

For each scenario, identify the anti-pattern and fix:
[`../exercises/README.md`](../exercises/README.md#e41).

1. An agent's loop reads `if "DONE" in msg.text: break`. Works most days.
2. A coordinator's `max_steps=100` "to be safe." Bill spiked 20× one week.
3. A tool hangs for 5 minutes on a slow VPN; the loop "feels frozen."
4. Loop ignores `stop_reason="refusal"` and re-prompts: "please continue."
5. After a `max_tokens`, the loop appends `"continue please"` and re-asks.

---

## 11. Copilot drill

> *"Here is my agent loop in pseudocode (paste). Identify every place
> the loop's *liveness* depends on the model's behaviour, and rewrite
> so liveness depends only on harness-controlled invariants. Use a
> state-machine diagram if helpful."*

---

## 12. Key takeaways

- An agent = `while` loop + `stop_reason` switch + tool executor.
- **Branch on `stop_reason` enum**, never on text content.
- Always: step budget **AND** deadline. Inherit, don't reset, for
  subagents.
- The four "shapes" of a session: happy, recoverable failure,
  permanent failure, refusal — handle all four.
- Audit-log every iteration; replays are how you fix bugs.
- It's a reactor; standard concurrency wisdom applies.

Next → [Lesson 4.2 — In-loop reliability: retries, backoff, circuit breakers](./02-in-loop-reliability.md)
