# Lesson 1.1 — Transformers in 30 Minutes (just enough)

> **Objective:** Build a _mental model_ of how Claude generates text so that
> every later architectural decision (prompt design, context window, tool
> use, agentic loops) feels obvious. We will _not_ train a model; we will
> understand the contract it satisfies.

---

## 🔑 Opening scenario (predict before reading)

> _"My team's Claude-powered summarizer gives different outputs on
> identical inputs across runs. The PM wants 'consistent behavior'. What
> single API parameter most likely fixes 80% of the variance, and why?"_

(Hold your answer. We'll come back to it.)

---

## 1. Why a transformer matters to an architect

You will never need to derive softmax from scratch on the exam. You **will**
need to reason about:

- Why context length matters and what it costs.
- Why the model is **stateless across requests**.
- Why the same input can produce different outputs.
- Why "remembering" is your responsibility, not Claude's.

A transformer is a _pure function_:

```
output_tokens = f(input_tokens, weights, sampling_params)
```

Same inputs + same weights + same sampling = same output. **There is no
hidden memory between API calls.** This is the single most important fact
for system design. Everything you call "memory" (sessions, conversations,
RAG) is _you_ feeding tokens back into `f`.

> **CS adjacency — pure functions.** A pure function has no side effects and
> always returns the same value for the same arguments. Transformers (at
> inference time, with `temperature=0`) are pure. This is why we can build
> deterministic test doubles like `FakeClaudeClient`. It is also why "I asked
> Claude to remember my name" is meaningless without you passing the prior
> messages on the next call.

---

## 2. The bare minimum mental model

1. **Tokenize** the input — convert text into integer IDs from a vocabulary
   (~100k entries for Claude's tokenizer family). One token ≈ 3.5–4 English
   characters.
2. **Embed** each token into a vector (a few thousand dimensions).
3. **Attend.** Each token "looks at" every prior token and weights how much
   of each to absorb. This is the famous _attention_ operation. The result
   is a contextualized vector per position.
4. **Stack** dozens of attention + feed-forward layers.
5. **Project** the final vector at the last position into a probability
   distribution over the vocabulary (logits → softmax).
6. **Sample** one token from that distribution (more in Lesson 1.3).
7. **Append** that token to the input and repeat from step 1 until a stop
   signal (`end_turn`, `stop_sequence`, `max_tokens`, etc.).

That's it. The Messages API hides all of it behind `messages.create(...)`,
but the architecture-critical consequences fall out of these seven steps.

---

## 3. Three architectural consequences (memorize)

### 3.1 Stateless inference → you ship the state

Each API call is independent. To build a "conversation":

```
turn 1: client.messages.create(messages=[user_1])
turn 2: client.messages.create(messages=[user_1, assistant_1, user_2])
turn 3: client.messages.create(messages=[user_1, asst_1, user_2, asst_2, user_3])
```

The full history is replayed every time. Your application owns the message
log. This is why **context management** is a whole exam domain (Domain 5):
you can't just keep growing the list forever.

### 3.2 Attention is O(n²) in sequence length

Each token attends to every other token. Doubling the prompt length
~quadruples the attention compute. Practical effects:

- Long prompts cost more _and_ respond slower.
- Past a model's max context window, you must summarize, chunk, or
  retrieve — never silently truncate.
- Putting critical information in the _middle_ of a huge prompt risks the
  ["lost-in-the-middle"](https://arxiv.org/abs/2307.03172) failure mode
  covered in Module 06.

> **CS adjacency — Big-O of sequence length.** Even with attention
> optimizations (Flash-Attention, sliding windows), the _cost model_ you
> reason about as an architect is "input tokens × something close to
> linear-to-quadratic". When estimating bills, assume linear-in-input,
> linear-in-output, and you'll be close enough for capacity planning.

### 3.3 Sampling makes output non-deterministic

After the model produces logits, the API samples a token. If
`temperature > 0`, two identical calls can produce different outputs. This
is fixable (Lesson 1.3), but it must be a _deliberate_ choice — never a
surprise to your compliance team.

---

## 4. The "memory" myth, illustrated

A real production bug postmortem:

> **Symptom:** A customer service agent forgot the customer's name halfway
> through a 30-minute chat.
> **Root cause:** Engineers stored each user turn and called
> `messages.create` with only the _latest_ message each time. The model
> never saw prior context. They assumed Claude "remembered" because earlier
> turns _seemed_ coherent — but those were lucky guesses based on phrasing.
> **Fix:** Maintain a `messages` list per session; pass the whole list (or
> a compacted variant — Module 06) on every call.

This bug recurs in some form in every team's first agent. It comes
straight from the stateless-pure-function property.

---

## 5. Where Claude differs from "any other LLM"

You'll likely see exam questions phrased model-agnostically. But the Claude
specifics that matter early:

| Property                                | Claude (today)                                   | Why it matters                                            |
| --------------------------------------- | ------------------------------------------------ | --------------------------------------------------------- |
| Context window                          | 200K+ tokens (sometimes 1M for special variants) | Enables long documents in-prompt; still finite            |
| Native **system** parameter             | Separate top-level `system` arg, not a message   | Cleaner role separation; harder to override via injection |
| Native `tool_use` blocks                | First-class structured output via tools          | Foundation of Domain 4                                    |
| Family of sizes (Opus / Sonnet / Haiku) | Trade-off cost vs quality                        | Lesson 1.4                                                |
| `stop_reason` field                     | Explicit termination signal                      | Foundation of Domain 1                                    |

The `stop_reason` field deserves emphasis: it is _the_ deterministic loop
signal Anthropic gives you. Every exam question about "when does the agent
stop?" comes back to it. Memorize the values: `end_turn`, `tool_use`,
`max_tokens`, `stop_sequence`.

---

## 6. Back to the opening question

> _"…single API parameter most likely fixes 80% of the variance…"_

**Answer:** `temperature=0`. With temperature at zero, the model picks the
single highest-probability token at each step — deterministic up to library
nondeterminism (covered in Lesson 1.3). It does **not** make Claude
"correct"; it makes it _reproducible_. Compliance teams love reproducibility.

This is also the canonical CCA distractor: a wrong answer might say "set
`top_p=1.0`" — that just _allows_ the full distribution and changes
nothing.

---

## 7. Mini-exercise

Without running code, predict:

1. Two identical calls with `temperature=0.7` — same output? **No.**
2. Two identical calls with `temperature=0.0` — same output? **Effectively
   yes** (modulo library/hardware nondeterminism).
3. A call with 100k tokens in vs 1k tokens in — same latency? **No, 100k is
   roughly proportionally slower and more expensive.**
4. Identical prompts in two different sessions — does Claude remember the
   first? **No. Sessions are _your_ abstraction over the stateless API.**

If you got all four, you have the right mental model. Move to Lesson 1.2.

---

## 8. Copilot drill

Open Copilot Chat (Claude selected), paste:

```
You are a Claude API educator. In 6 bullet points, explain to a senior
backend engineer why Claude's Messages API is stateless and what that
forces them to design on their side. Use a real-world bug example.
```

Compare the answer to Section 4 above. Note any extra insight Copilot
surfaces and add it to `notes-from-me.md`.

---

## 9. Anti-patterns this lesson kills

- "Claude remembers users across sessions" → no.
- "If I send only the last turn, Claude infers history" → no; it guesses.
- "Higher temperature means smarter" → no; it means more random.
- "More context tokens is always better" → no; cost, latency, and
  lost-in-the-middle bite you.

---

## 10. Glossary additions

Add to `01-meta/glossary.md` if you wrote your own definitions:

- **Stateless inference**
- **Token**
- **Attention (informal)**
- **`stop_reason`** (deepened in Lesson 1.5 / Module 04)

Next → [Lesson 1.2: Tokens, context windows, cost math](./02-tokens-context-cost.md)
