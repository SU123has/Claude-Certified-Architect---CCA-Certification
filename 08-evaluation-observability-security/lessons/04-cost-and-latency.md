# Lesson 7.4 — Cost & latency: caching, batching, routing, queueing

> **Scenario (predict before reading).** Your agent's monthly bill
> is $42,000 on claude-opus-4. Latency p95 is 18 seconds and users
> are complaining. A naive read says "use a cheaper model" — but
> the simple swap to Sonnet drops accuracy from 92% to 78% on your
> golden set. How do you cut cost ~70% AND latency ~50% without
> sacrificing accuracy? _Answer at the bottom._

---

## 1. Cost has three dimensions — pick which one you're optimizing

Cost in an LLM system is the product of three factors:

$$
\text{Cost} = \text{tokens-per-call} \times \text{calls-per-task} \times \text{price-per-token}
$$

Each has its own lever:

| Factor          | Lever                                              |
| --------------- | -------------------------------------------------- |
| Tokens per call | Prompt caching, retrieval relevance, output budget |
| Calls per task  | Better planning, fewer agent loops, caching        |
| Price per token | Model routing, batch API, off-peak (where avail.)  |

Most teams optimize the wrong factor first. The cheapest savings
are usually in **calls per task** (eliminate redundant tool
loops) and **price per token** (Haiku for the work Sonnet doesn't
need to do). Per-call token reduction is real but smaller.

## 2. Prompt caching (the biggest single lever)

Anthropic's prompt cache lets you mark a stable prefix as cached.
Subsequent requests with the same prefix pay ~10% of the read
cost for that prefix.

```
system prompt + tool definitions + few-shot examples + case facts
^------------- CACHED ------------------------^   ^- per-turn -^
```

Implications:

- **The prefix must be byte-identical** to hit. Even a timestamp
  in the system prompt breaks caching.
- **Order matters.** Put stable content (system prompt, tools,
  examples) **at the top**; volatile content (user turn, dynamic
  retrieval) **at the bottom**.
- **TTL is short** (minutes). Useful for hot conversations and
  batch jobs; not for once-an-hour calls.

Typical wins: 50-80% cost reduction on the cacheable portion;
30-50% on total cost when prompts are dominated by stable prefix
(common for tool-heavy agents).

This is also why M06's position policy matters for cost, not just
attention: keeping the prefix stable is a _cache-locality_
optimization.

## 3. The Anthropic Batch API

For non-interactive workloads (overnight evals, bulk doc processing,
nightly summarization):

- Submit a batch of up to N requests.
- Process within 24h SLA.
- **~50% off the per-token rate.**

Use for:

- Eval-set runs.
- Bulk extraction over a backlog.
- Periodic re-summarization.

Don't use for anything user-facing or anything that needs <1h
turnaround.

## 4. Model routing — Haiku-as-subagent

Not every step needs the smartest model. A common architecture:

```
                     ┌── Haiku ── classify intent ─┐
user request ── Sonnet ┤                              ├── Sonnet ── final answer
                     └── Haiku ── extract entities ─┘
                     └── Haiku ── retrieve ───────────┘
```

The pattern: **Sonnet (or Opus) for planning and synthesis,
Haiku for sub-tasks where its accuracy is "good enough."**

Selecting the right model per step requires:

1. **Per-step accuracy measurement.** Run your golden set through
   Haiku for each candidate step. Where Haiku ≥ 95% of Sonnet's
   accuracy, use Haiku.
2. **Cost-quality frontier.** Plot accuracy vs cost for each model
   at each step. Pick the rightmost dominant point.
3. **Don't downgrade the synthesizer.** The final-answer step is
   where errors are most visible; keep your best model there
   unless you've explicitly measured no loss.

Indicative pricing (illustrative, confirm at anthropic.com):

| Model      | $/MTok input | $/MTok output |
| ---------- | ------------ | ------------- |
| Opus 4     | 15           | 75            |
| Sonnet 4.5 | 3            | 15            |
| Haiku 4    | 0.80         | 4             |

Sonnet is ~5× cheaper than Opus, Haiku is ~4× cheaper than Sonnet.
The cumulative architecture savings can be ~10-20× if applied
right.

## 5. Latency: the math you can't dodge

Two things dominate agent latency:

- **Sequential model calls** (latency is additive across the
  agent loop).
- **Tool call tails** (one slow tool blocks the whole step).

The arithmetic:

| Optimization                       | Typical impact on p95     |
| ---------------------------------- | ------------------------- |
| Use Haiku for sub-steps            | 2-4× faster per call      |
| Parallel tool calls (when safe)    | Up to N× on tool stage    |
| Prompt cache hit                   | 10-30% faster first token |
| Streaming                          | TTFB drops dramatically   |
| Smaller output budget              | Linear in output tokens   |
| Eliminate one agent-loop iteration | One model call's worth    |

**Streaming** is the cheapest UX win you're not using: same
total time, but the user sees output starting immediately.
Perceived latency improves dramatically.

**Parallel tool calls.** Claude can request multiple tool calls
in one turn. The runtime can execute them concurrently when the
calls are independent (no read-after-write). When applicable,
this collapses the tool stage from sum-of-tools to
max-of-tools.

## 6. Queueing theory: Little's Law

For any stable queue (more arriving than serving = unstable;
that's not "slow," that's "broken"):

$$
L = \lambda W
$$

Where:

- $L$ = average number of items in the system
- $\lambda$ = arrival rate (items/sec)
- $W$ = average time in system (sec)

For an agent:

- $\lambda$ = requests per second.
- $W$ = average end-to-end latency (sec).
- $L$ = average concurrent in-flight requests.

If $\lambda = 5/\text{sec}$ and $W = 2\text{s}$, then $L = 10$ —
you need capacity for ten concurrent agent runs to keep up.

Operationally:

- Need to know your `concurrency_limit` upstream (Anthropic rate
  limits, your own infrastructure).
- If $\lambda$ rises (more users) or $W$ rises (slower model /
  bigger context), $L$ rises proportionally. **Capacity
  planning is multiplicative.**
- The instability boundary is $L < \text{concurrency\_limit}$.
  Cross it and queue depth grows without bound — tail latency
  explodes (the classic M/M/1 hockey stick).

## 7. The Pareto frontier of accuracy / cost / latency

Every optimization is a point on a 3-D Pareto surface
(accuracy, cost, latency). Some moves are **dominated** — they
strictly improve one axis without hurting the others (prompt
caching, parallel safe tools, streaming UX). Take those for free.
Others are **trade-offs** (smaller model, smaller output budget,
tighter context); measure before shipping.

The discipline:

1. **Measure before optimizing.** Eval baseline + cost dashboard.
2. **Take free wins first.** Caching, parallel tools, streaming.
3. **Then trade-offs with measurement.** Each trade-off must be
   gated by eval-set comparison + statistical test (Lesson 7.1).
4. **Re-measure after.** Optimizations rot. Run the loop weekly.

## 8. Budgets per call: the hard cap

Every agent should have:

- **Token budget** per turn (M06 budget table; reject calls that
  exceed without explicit override).
- **Cost budget** per session (hard cap; surface in UI).
- **Iteration budget** per agent loop (max-iterations stops).
- **Wall-clock budget** per request (timeout + graceful
  degradation).

Without these, your worst-case cost and latency are unbounded.
The very first time a user file or a runaway loop blows through
your $/session budget, you'll wish these were there.

---

> **Mini-exercise (do before reading on).** [exercises/README.md](../exercises/README.md#e74) — model-routing design for a research agent.

> **Copilot drill.** Paste a usage breakdown (sessions, avg tokens
> in/out, model distribution, p95 latency) and ask Copilot: _"I
> want to cut cost 50% and latency 30% without accuracy regression.
> Identify the top three optimizations in priority order, with
> expected impact and the eval you'd run to verify. Be specific
> about cache vs routing vs batch vs parallelism."_

> **Scenario answer.** Cut ~70% cost + ~50% latency without
> accuracy loss:
> (1) **Prompt caching** on system + tools + few-shot — typically
> 40-60% of the input bill;
> (2) **Haiku for classification + entity extraction** sub-steps
> (Sonnet stays as synthesizer) — 60-80% on those calls;
> (3) **Parallel tool calls** for independent lookups — cuts tool
> stage from sum-of-latencies to max-of-latency;
> (4) **Streaming** for perceived latency win;
> (5) **Eval-gate every change.** If accuracy holds on the golden
> set with p>0.05 (McNemar), ship.

## Key takeaways

- Cost = tokens × calls × price; pick the right factor.
- Prompt caching is the highest-value single optimization for
  tool-heavy agents.
- Batch API is ~50% off for ≤24h SLA workloads.
- Model routing (Haiku-as-subagent) compounds to ~10-20× savings.
- Streaming and parallel tools are usually free wins.
- Little's Law: $L = \lambda W$. Capacity planning is
  multiplicative, instability is a cliff.
- Budgets per turn, session, iteration, wall-clock — non-negotiable.
- Every optimization gets eval-gated; "feels faster" is not enough.
