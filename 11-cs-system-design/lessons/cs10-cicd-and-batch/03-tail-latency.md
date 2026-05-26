# CS10.3 — Tail-latency engineering

> _"The tail at scale is not the tail at small."_
> — Jeff Dean & Luiz Barroso, _The Tail at Scale_, CACM 2013.

The single most important paper for anyone running interactive
systems at scale. Read it. Then read it again. Everything below
is application.

## Why p50 lies

A service with 1ms median latency and 100ms p99 sounds fine. Then
you make 100 requests in parallel (a fan-out call, common in any
microservice or agent system). The probability _all_ of them
finish in ≤ p99 is `(0.99)^100 ≈ 37%`. Most user requests will
experience **at least one straggler at p99 or worse** → user-
perceived latency = p99, not p50.

For 1000-call fan-outs (a typical search query), you need
**three-nines or four-nines tail** to keep the user-perceived
latency anywhere close to median.

> _Tail-latency engineering is what separates "fast prototype" from
> "fast at scale."_

## Why tails get long

1. **Resource sharing.** GC pauses, scheduler quanta, lock
   contention, CPU steal in cloud VMs.
2. **Background activity.** Compaction, snapshots, log rotation,
   monitoring agents, OS noise.
3. **Queueing.** Anywhere requests wait → exponential tail under
   load (M/M/1 queues have heavy tails near capacity).
4. **Heterogeneous hardware.** Older shards, cold caches, hot
   neighbors.
5. **Garbage data.** A pathological input (e.g. 10MB query) that
   takes 1000× the typical time.

You can't eliminate these. You can **route around them**.

## Techniques

### 1. Hedged requests

Send a request. After p95 elapses without response, send a _second_
to a different replica. Take whichever returns first; cancel the
other.

- Reduces tail dramatically.
- Costs only the small fraction of requests that exceed p95.
- Implementation: middleware library; thread-it-into the timeout
  - retry policy.

### 2. Tied requests

Send to two replicas _immediately_; whichever starts first wins; the
other is canceled.

- Even better tail; ~2× cost on the hot path.
- Use for the very highest-latency-sensitive operations.

### 3. Request reissue with backoff

Already covered in M04 L4.2. The CCA exam test of "rate-limit + 503
→ exponential backoff" is the _write_ side; this is the _read_ side.

### 4. Adaptive load shedding

When utilization > threshold (say 80%), start rejecting low-
priority work (`429 Try Later`). Better to refuse some than to
collapse everything.

### 5. Decompose long requests

If a single request can take 10s, decompose into smaller pieces
each ≤ 1s. Pipeline the user response so they see _something_ in
≤1s.

This is exactly the **SSE streaming** pattern (M02 L2.4): don't
make the user wait for the full message; emit deltas.

### 6. Separate hot and cold paths

Hot path: in-memory, no I/O, optimized.
Cold path: dispatched to a backend, may be slow.

Most requests hit hot. The 1% that go cold don't poison the rest.

### 7. Bound everything

Per-request timeouts, per-step deadlines, per-tool budgets. A
request that exceeds its budget is killed and reported, not
allowed to occupy a worker forever.

## Tail latency in Claude systems

### Sync API

- p50 latency = ~hundreds of ms for short responses.
- p99 = several seconds, occasionally much worse (long output,
  rate-limit retries, server-side queueing).
- For interactive features, **always stream** — perceived latency
  is "time to first token", not "time to last".

### Tool-use loops

Each turn has its own tail. A 5-turn loop's p99 ≈ 5 × turn-p99.
**Cap the loop** with `--max-turns` to bound worst-case.

### Subagents (M04 L4.5)

Fan-out → max-of-N latency. If each subagent has p99 = 3s, then
N=10 fan-out has user-perceived p99 ≈ "max of 10 samples from
single-task distribution" — typically 4–5× the median. This is
**why you must bound subagent deadlines** and proceed with partial
results on timeout (M04 L4.5).

### Batches API

Inverted: latency is bounded by **24h SLA**, not p99. **You're
trading p99 for cost** (50% off). Use when the trade fits.

## Anti-patterns

1. **Reporting only p50.** Every status update from your AI system
   should include p99 and p999. If yours doesn't, you don't know
   what your users feel.
2. **Synchronous fan-out without hedging.** Costly latency
   amplification.
3. **Tool calls inside a loop without timeouts.** One stuck tool
   → loop hangs forever.
4. **Caching only the success path.** When the slow path _is_ the
   tail, you must cache that too — that's the whole point of
   prompt caching.
5. **Optimizing the wrong percentile.** "We made p50 10% faster!"
   Yes, and your users still see p99. Optimize p99.

## A discipline, not a feature

Tail-latency engineering is a habit:

- Every dashboard shows p50, p90, p99, p999.
- Every API has a documented p99 SLO.
- Every critical path has a timeout + retry policy.
- Every fan-out has a bound on N and a per-leg deadline.
- Every loop has a step budget.
- Every rate-limit response triggers backoff, not panic.
- Every long operation streams partial output.

If you internalize this, you stop being surprised by "it works in
dev, slow in prod."

## Key takeaways

- **Tail latency dominates user-perceived latency under fan-out.**
- Read Dean & Barroso, _The Tail at Scale_.
- Techniques: **hedge**, tied requests, backoff, load shedding,
  decomposition, hot/cold paths, hard bounds everywhere.
- For Claude: **stream**, cap `--max-turns`, deadline subagents,
  pick Batches for embarrassingly parallel non-interactive work.
- Always look at p99 and p999, never just p50.
