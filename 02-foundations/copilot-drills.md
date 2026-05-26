# Module 01 — Copilot Chat Drills

> These give you exposure to the _real_ Claude model via GitHub Copilot
> Chat. Select **Claude Sonnet 4.5** (or latest) in the model picker
> (`Ctrl+Alt+I` → model dropdown) before pasting.

For each drill: predict what a good answer looks like, paste, compare,
and write deltas in `notes-from-me.md`.

---

## D1 — Stateless inference, explained

```
Act as a senior Claude educator. In 6 bullet points, explain to a senior
backend engineer why Claude's Messages API is stateless and what that
forces them to design on their side. Include one real-world bug example.
```

What to look for:

- A clean statement: "no hidden memory across calls."
- A bug example matching Lesson 1.1 §4.
- A pointer to context management as a downstream concern.

---

## D2 — Cost capacity planning

```
You are a Claude cost-architecture consultant. I will describe a
workload; give me an estimated monthly bill on Opus, Sonnet, and Haiku,
your recommended routing strategy, and the assumptions you used.

Workload: 250,000 customer-support transcripts/day, ~3,000 input tokens
each, ~400 output tokens, 95% are simple FAQ, 5% require policy
reasoning. Latency budget: p95 < 8 seconds. Compliance requires
reproducible answers for the 5% policy cases.
```

What to look for:

- Explicit "reproducible → temperature=0" call-out.
- Cascading model recommendation (Haiku for the 95%, Sonnet/Opus for the
  5% policy bucket).
- Mention of prompt caching for repeated policy context.

---

## D3 — Sampling-parameter recommendations

```
Recommend temperature, top_p, max_tokens, and stop_sequences for each
system. Be specific and explain trade-offs.

A: Classify customer tickets into 12 categories. 500k/day.
B: Draft outreach emails; brand voice matters.
C: Extract line items from invoices into JSON.
D: Chess-move suggester for a creative game variant.
```

What to look for:

- A, C → `T=0`.
- B → moderate temperature (0.3–0.7).
- D → higher temperature for variety.
- Reasonable `stop_sequences` for structured outputs in C.

---

## D4 — Critique a bad code snippet

Use the exact prompt from Lesson 1.5 §9. Confirm Copilot flags:

- `temperature=0.9` on structured extraction.
- No `stop_reason` handling.
- Fragile `content[0].text` indexing.
- No JSON-schema enforcement.
- No dependency injection / no tests.

---

## D5 — Hex-arch reasoning

```
Critique this code for testability. Propose a refactor using the
"ports and adapters" / hexagonal architecture pattern. Show how a fake
LLM client makes unit tests deterministic and free.

[paste your version of summarize() that does NOT inject the client]
```

What to look for:

- A `Protocol` definition (port) for the LLM dependency.
- Injection through function arg or constructor.
- A fake/stub implementation for tests.

---

## D6 — Mock-exam warmup

```
You are a Claude Certified Architect exam coach. Ask me ONE
scenario-style question on agentic loop termination, with four options
and rationales for each. After I answer, score me and explain.
```

Take the question seriously. Score yourself, then log mistakes in
`01-meta/error-log.md`.

---

## Logging your drills

For each drill you complete, add a line to `notes-from-me.md`:

```
- 2026-05-26 · D2 · Copilot suggested splitting the 5% policy bucket into
  two streams by topic; hadn't thought of that. Added to my mental model.
```

This is your study journal — keep it terse.
