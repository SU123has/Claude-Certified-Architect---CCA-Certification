# CS1.2 — Big-O Recap (for the LLM Architect)

> Everyone "knows" Big-O. This recap focuses on the four results you must
> reason about when sizing LLM systems. ~15 minutes.

---

## 1. The four shapes you'll meet

| Notation | Name        | Examples in our world                                      |
| -------- | ----------- | ---------------------------------------------------------- |
| O(1)     | constant    | Hash lookup; reading `stop_reason`                         |
| O(log n) | logarithmic | Vector index nearest-neighbour with HNSW                   |
| O(n)     | linear      | Iterating a list of `n` tool results; computing input cost |
| O(n²)    | quadratic   | Naïve attention across `n` tokens                          |

For _capacity planning_, even crude Big-O reasoning beats no reasoning.

---

## 2. The attention quadratic

Why is attention O(n²)?

In self-attention, every token computes a similarity score against every
other token. For `n` tokens, that's `n × n = n²` pairs. The output of
attention is then a weighted sum.

This means doubling the context length **quadruples** the raw attention
compute. Modern Claude almost certainly uses optimizations (Flash-Attention,
sparse / sliding-window patterns), but at the level you reason about for
capacity:

> **Long inputs cost more & take longer. Period.**

A practical rule of thumb when planning:

- Total compute ≈ a small constant × input_tokens + larger constant × output_tokens.
- Output tokens dominate **latency** (token-by-token generation).
- Input tokens dominate **cost** _unless_ output is large or the model is
  expensive.

---

## 3. Big-O of common patterns we'll build

- **Agentic loop with `k` tool steps** over `n`-token state: roughly O(k · n) calls,
  but the _state_ grows each turn, so the total work is O(k · max_state²) at
  the worst, often much less with summarization.
- **Multi-agent fan-out** of `s` subagents: O(s) parallel calls; you pay
  for each, but wall time collapses to ~max(per-call) instead of sum.
- **Naive vector search** over `m` documents: O(m) per query. With HNSW:
  ~O(log m). For `m` in the millions, that's the difference between 5s
  and 5ms.
- **Prompt caching**: turns repeated 10k-token prefix from O(prefix) cost
  per call into O(1) (after first call). Doesn't change latency much but
  cuts cost dramatically.

---

## 4. Why architects care about average vs worst case

The exam (and reality) loves tail-latency questions:

- "p50 is 1s, p95 is 20s. Why?"
- Likely: some inputs are much longer than average; some calls retry; some
  hit `max_tokens` and re-run. The _worst-case path_ through your system
  is what your p99 latency is.

Big-O tells you the _shape_; production data tells you the _constants_.
You need both. A 200K-token call with `O(n²)` attention is _theoretically_
the same shape as a 1K-token call but it's 40,000× more pair-work — a
constant that absolutely shows up in your bill.

---

## 5. Mini-exercise (mental math)

For each, name the dominant cost driver:

1. Summarize 1,000 PDFs with ~5,000 input tokens each.
2. Build a chatbot whose history grows to ~80K tokens by call 20.
3. A coordinator running 50 Haiku subagents in parallel for one user query.
4. A RAG system retrieving the top-5 chunks from 10M vector entries.

Answers:

1. Input tokens × calls; this is a linear cost in calls.
2. Quadratic-ish over conversation length; revisit context strategy
   (Module 06).
3. Wall-time bounded by slowest subagent; total cost = sum of 50 cheap
   calls + 1 coordinator call.
4. Retrieval is O(log m) with HNSW; the LLM call is the constant
   afterwards. Don't pay LLM prices for what an index can solve.

---

## 6. Resources

- Bentley & McIlroy, _Engineering a Sort Function_ — taste of how big-O
  meets constants in real systems.
- "Understanding the Performance of LLMs" — many blog posts; pick one that
  discusses attention complexity & FlashAttention.

Next CS lesson → [`CS1.3 — Floating-point & numerical stability`](./03-floating-point.md)
