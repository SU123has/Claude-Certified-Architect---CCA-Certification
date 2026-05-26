# Lesson 1.2 — Tokens, Context Windows, and Cost Math

> **Objective:** Be able to estimate the monthly bill, latency, and risk
> profile of any Claude-based system _on a napkin_. Cost intuition is the
> dividing line between hobbyists and architects.

---

## 🔑 Opening scenario

> _"Your team plans to summarize **1,000,000 PDFs/month**, average ~10
> pages each (~5,000 words). The summaries are ~200 words. Estimate the
> monthly cost on Sonnet vs Haiku. Which would you ship first and why?"_

Try to answer before reading. Don't reach for a calculator — the point is
to get within ±30% in 60 seconds.

---

## 1. What is a token, really?

A token is one entry in the model's vocabulary. For English text on
Claude's tokenizer family:

- **~4 characters per token** (rule of thumb)
- **~0.75 tokens per word**

So:

- _"hello"_ → ~1 token
- _"unbelievably"_ → ~3–4 tokens (compound words split)
- 1,000 English words → ~1,300 tokens
- 1 page of text (~500 words) → ~650 tokens

> **CS adjacency — tokenization algorithms.** Modern tokenizers use
> Byte-Pair Encoding (BPE) or WordPiece. They merge frequent character
> pairs into single tokens. Rare/long words split into several pieces;
> common words become single tokens. This is why "the" is 1 token and
> "antidisestablishmentarianism" is many. We cover the algorithm in
> [11-cs-system-design/lessons/cs01-foundations/01-tokenization.md](../../11-cs-system-design/lessons/cs01-foundations/01-tokenization.md).

**Architect's mental model:** divide character count by 4 to get tokens.
That's it. Reach for an exact tokenizer only when sizing very-near-the-limit
prompts.

---

## 2. The context window

The **context window** is the maximum total tokens (input + output) a
single API call can use. For modern Claude models this is typically:

- 200,000 tokens for standard variants
- up to 1,000,000 tokens for special long-context variants

200K tokens ≈ **~150,000 words** ≈ **~500 pages** of text. A lot, but not
infinite — and the cost scales with what you put in.

**Two failure modes to know:**

1. **Hard overflow** — you exceed `max_context_tokens`. The API rejects the
   request. Easy to detect.
2. **Soft degradation** — you fit within the window but performance drops
   (the "lost in the middle" effect). Hard to detect; the model still
   responds confidently. This is Module 06 material; for now just know it
   exists.

---

## 3. Pricing model (illustrative)

Pricing is _per million tokens_, and **output is more expensive than
input** (often ~5×). The toy numbers we use in this curriculum (in
`01-meta/lib/anthropic_client.py`):

| Model      | $/M input | $/M output |
| ---------- | --------- | ---------- |
| Opus 4     | 15.00     | 75.00      |
| Sonnet 4.5 | 3.00      | 15.00      |
| Haiku 4    | 0.80      | 4.00       |

> ⚠️ **Always confirm at <https://www.anthropic.com/pricing>** before quoting
> real numbers. The _ratios_ are stable enough to learn the mental model.

---

## 4. The 60-second cost estimator

For **one call**:

```
cost = (input_tokens / 1e6) × P_in
     + (output_tokens / 1e6) × P_out
```

For **a batch of N calls**: multiply by N.

For **scaling intuition**, remember:

- Output costs ~5× input ⇒ a 1k-token answer often costs more than the
  10k-token prompt that elicited it.
- Haiku ≈ 4× cheaper than Sonnet on input, ≈ 4× cheaper on output.
- Opus ≈ 5× Sonnet on input, ≈ 5× Sonnet on output.

> **SWE adjacency — 12-Factor "telemetry".** A 12-factor app exposes its
> cost as a metric, same as latency. From day 1, every LLM call in your
> systems should emit `input_tokens`, `output_tokens`, `model`, and an
> approximate USD value into your observability pipeline (Module 07
> teaches this with OpenTelemetry).

---

## 5. Solving the opening scenario

1,000,000 PDFs × ~5,000 words × (1 token / 0.75 words) ≈ **6,667 tokens
per doc input**. Round to 7,000.

Summary ~200 words × 1.33 → ~270 tokens. Round to 300.

**Sonnet (per doc):**

```
input  = 7,000 / 1e6  ×  $3.00  ≈ $0.021
output =   300 / 1e6  × $15.00  ≈ $0.0045
≈ $0.0255 / doc
```

× 1,000,000 docs/month → **~$25,500/month** on Sonnet.

**Haiku (per doc):**

```
input  = 7,000 / 1e6  × $0.80  ≈ $0.0056
output =   300 / 1e6  × $4.00  ≈ $0.0012
≈ $0.0068 / doc
```

× 1,000,000 docs/month → **~$6,800/month** on Haiku.

**Which to ship first?**

- Pilot **Haiku** for the bulk path, but **eval on a labeled sample first**
  (Module 07). If Haiku's accuracy clears your quality bar (e.g., ROUGE/F1
  vs reference summaries), you save ~$19k/month.
- Use Sonnet only as a fallback for docs Haiku flagged low-confidence, or
  as a reviewer in a multi-pass pipeline.
- This pattern — "cheap-first, expensive-on-demand" — is _exam-relevant_
  (Domain 5: escalation patterns; Module 07: cost engineering).

**Note the architectural moves:**

- Don't pick a model by gut feel — pick it by evaluation results.
- Don't pay for Opus when Haiku passes the bar.
- Pay for Sonnet/Opus _selectively_ on edge cases (cascading models).

This is the canonical "model routing" pattern (Module 07 L7.4).

---

## 6. Hidden cost: prompt caching

Anthropic supports **prompt caching** — if a large prefix of your prompt
repeats across calls (e.g., a 50-page policy doc you append to every
customer query), you can mark it cacheable. Cached input is usually
**~10× cheaper** than uncached input, with a small write-cost on first hit.

Practical pattern (Module 07 covers details):

```
[ cached: 50-page policy doc ]
[ uncached: today's customer question ]
```

This single feature can cut your bill by 70%+ on RAG-style systems. **Exam
distractor to avoid:** "use caching → no longer need RAG." False — caching
reduces _cost_; RAG controls _what's in the prompt at all_.

### 6.1 Mechanics you must know

The exam will probe the following details — they map 1:1 to Anthropic's API:

- **`cache_control` blocks** — you annotate up to **4 content blocks** with
  `{"type": "ephemeral"}` to designate cache boundaries. Each marked block
  ends a _cacheable prefix_. The system reads the longest cached prefix that
  matches and pays only for new tokens after the cache point.
- **Pricing math** — **cache write ≈ 1.25× base input price** (one-time, on
  miss), **cache read ≈ 0.1× base input price** (every hit). Break-even is
  ~2 hits. Beyond ~10 hits the savings dominate any RAG re-indexing cost.
- **TTL** — default cache lifetime is **~5 minutes** of inactivity (refreshed
  on each hit); extended TTL (~1 hour) is available on supported models at a
  higher write multiplier. Cache is per-organization, per-model, per-prefix.
- **Prefix invariance is mandatory.** The cache is keyed by the _byte-exact_
  serialised prefix. One extra space, one re-ordered system field, one
  changed timestamp, and you get a miss. Caches don't fuzzy-match.
- **Cacheable content** — system prompt, tools array, user/assistant message
  blocks. Any of these can be the cache anchor; pick the _largest stable_
  block (usually system prompt + tools).
- **Minimum block size** varies by model (typically 1,024 tokens for Sonnet,
  2,048 for Opus). Tiny prefixes don't cache; you'll see a write cost with
  no read benefit.

```
                    Cache hit (savings = ~90%)
                              │
  ┌───────────────────────────┴────────────────────────┐
  │  cacheable_prefix (system + tools + few-shot)      │  ← cache_control marker
  └────────────────────────────────────────────────────┘
  ┌────────────────────────────────────────────────────┐
  │  per-request tail (user query)                     │  ← always uncached
  └────────────────────────────────────────────────────┘
```

### 6.2 Anti-patterns

- **Interleaving variable content inside the cached prefix.** Inserting
  `"current_time": "..."` at the top of the system prompt invalidates the
  cache every call. Move volatile fields to the tail.
- **Caching tiny prefixes.** A 200-token system prompt cached on Sonnet
  writes but never reads — net loss.
- **Caching when traffic is single-shot.** If each prompt is unique
  (one-off batch processing), caching adds cost. Use the Batches API
  instead (see [Lesson 2.6](./06-message-batches-api.md)).
- **Counting cache writes as "free" optimisation.** Cache writes cost more
  than uncached input. If you re-warm constantly (TTL expiry under bursty
  traffic), break-even slides further out.

> **CS adjacency —** Prompt caching is **memoisation** with prefix-tree
> lookup: the API stores key-value attention state for a known prefix, just
> as a memo table stores `f(x)` for repeated `x`. Latency wins parallel CDN
> edge caching — the second request short-circuits the expensive compute.
> Prefix-invariance is the same constraint that makes HTTP `ETag` caching
> work: byte-equal key or miss.

> **Exam rule of thumb —** Cache wins when **prefix is large + stable + hot**
> (≥ ~1k tokens, ≥ 2 hits inside TTL). Otherwise it's neutral or negative.

---

## 7. Latency math

Latency depends on output length and model size:

- Output tokens dominate latency (model generates token-by-token).
- Larger models (Opus) are slower per token than Haiku.
- Input is processed in parallel (much faster), but very long inputs still
  add tens of seconds for ingestion.

For p95 sizing, assume:

| Model  | ~tokens/sec (output) |
| ------ | -------------------- |
| Haiku  | high (~150+)         |
| Sonnet | medium (~80–100)     |
| Opus   | lower (~40–60)       |

These are illustrative; check real benchmarks. Long answers and Opus
combined create **tail-latency** problems (Module 07 / CS10.4).

---

## 8. Working with the curriculum's helpers

```python
from lib.anthropic_client import approx_count_tokens, estimate_cost_usd

# How many tokens is this prompt?
print(approx_count_tokens("Summarize this document in 200 words."))  # ~10

# What does 1M docs cost on Sonnet vs Haiku?
print(estimate_cost_usd("claude-sonnet-4-5", 7000, 300))   # ~0.0255
print(estimate_cost_usd("claude-haiku-4",    7000, 300))   # ~0.0068
```

Run the worked example in [`02-foundations/examples/02_token_cost_estimator.py`](../examples/02_token_cost_estimator.py).

---

## 9. Mini-exercise

Without running code:

1. Your prompt is 12,000 tokens, output is 500. Sonnet vs Haiku per call?
2. You run this 100,000×/day. Monthly cost on each?
3. The 12,000-token prompt is the same 10,000-token reference doc + 2,000
   tokens of user query each time. How much could caching save?
4. The PM asks: "Can we just use Opus for everything to be safe?" — give a
   one-sentence architect answer.

(Reference answers at the bottom of [`02-foundations/exercises/README.md`](../exercises/README.md).)

---

## 10. Copilot drill

Paste into Copilot Chat (Claude selected):

```
Act as a senior LLM architect. I will give you a workload description.
Estimate monthly cost on Opus, Sonnet, and Haiku, and recommend a routing
strategy. Be explicit about your assumptions.

Workload: 250,000 customer-support transcripts/day, ~3,000 input tokens
each, ~400 output tokens, 95% are simple FAQ, 5% require policy reasoning.
Latency budget: p95 < 8 seconds. Compliance requires reproducible answers
for the 5% policy cases.
```

Compare with your own estimate. Note where it surfaced something you missed.

---

## 11. Anti-patterns this lesson kills

- "Just use Opus for everything; it's safest." → wasteful, and slower.
- "Caching = free." → there's a small write-cost on first hit; design
  prompts so the _cacheable prefix_ doesn't change.
- "Output and input cost the same." → no; output is ~5× input.
- "Tokens ≈ words." → tokens ≈ 0.75 words for English; languages with rich
  morphology (Finnish, Tamil) can be much higher.

---

## 12. Glossary additions

- **Context window**, **token**, **prompt caching**, **model routing**,
  **tail latency**

Next → [Lesson 1.3: Sampling — temperature, top_p, stop sequences](./03-sampling.md)
