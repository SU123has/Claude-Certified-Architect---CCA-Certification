# CS13.4 — Queueing theory & Little's Law for agents

> Companion to M07-L7.4. The single most useful piece of CS
> theory for capacity planning is Little's Law. It's deceptively
> simple, applies _everywhere_ (cars on a freeway, customers in
> a checkout line, requests in your agent service), and the exam
> will ask you to use it.

LLM agents have peculiar capacity properties: long-tailed
service times, expensive backend (Anthropic API has rate
limits), and concurrency limits in your own infrastructure. To
plan capacity well, you need a small amount of queueing theory.

---

## 1. The setup

Picture a service: requests arrive at average rate **λ**
(requests / second), each takes average time **W** (seconds) to
process. The number of requests in the system _at any moment_
(being processed + waiting in queue) is **L**.

Little's Law:

$$
L = \lambda W
$$

It's astonishingly general. It holds for _any_ stable system in
steady state, regardless of the distribution of arrivals or
service times. **You almost never need to know the
distribution** to apply it.

### Why it matters

- Want to know how many concurrent requests your service must
  handle? **L = λW.**
- Want to know how long the queue grows when latency doubles?
  **L doubles.**
- Want to know what concurrency limit you need to keep
  utilization < 0.7? **n ≥ L / 0.7.**

That's most of capacity planning.

### Tiny worked example

Your agent service averages **λ = 8 requests/sec** with mean
**W = 1.5 seconds** per request.

$$
L = 8 \times 1.5 = 12
$$

You need infrastructure that handles **12 concurrent requests**
on average. To keep utilization at 70% (rule of thumb for
predictable latency), you need:

$$
n \geq \lceil 12 / 0.7 \rceil = 18
$$

Eighteen concurrent slots. If you've configured 10, you're
**unstable** — utilization > 1, queue grows without bound, p99
latency explodes.

---

## 2. Utilization and the hockey stick

Define **utilization** ρ = L / n where n is concurrency limit
(or equivalently, ρ = λ / μ where μ is service rate per slot).

For an M/M/1 queue (Poisson arrivals, exponential service), the
expected wait time grows as:

$$
W_q = \frac{\rho}{1 - \rho} \cdot \frac{1}{\mu}
$$

Plotting wait time against ρ:

| ρ    | Multiplier on service time |
| ---- | -------------------------- |
| 0.5  | 1×                         |
| 0.7  | 2.3×                       |
| 0.8  | 4×                         |
| 0.9  | 9×                         |
| 0.95 | 19×                        |
| 0.99 | 99×                        |

That's the famous **hockey stick.** Above ρ ≈ 0.7-0.8, latency
goes nonlinear. Real systems have more variance than M/M/1, so
the practical breakpoint comes even earlier.

> **Heuristic:** keep target utilization ≤ 0.7. Above that, you're
> trading dollars (capacity) for milliseconds (latency) at an
> increasingly bad exchange rate.

---

## 3. Coefficients of variation: why LLM service times are special

Little's Law itself doesn't care about variance. But the
_latency under load_ does, deeply.

The Kingman approximation (for G/G/1):

$$
W_q \approx \frac{\rho}{1 - \rho} \cdot \frac{C_a^2 + C_s^2}{2} \cdot \frac{1}{\mu}
$$

where $C_a$ and $C_s$ are the **coefficients of variation** of
inter-arrival and service times respectively.

For LLM agents, $C_s$ is _huge_. A typical session is fine in 2
seconds; a heavy tool-using session might take 30. So $C_s$
might be 1.5 or higher, vs. 1.0 for the M/M/1 assumption.

**Implication:** the hockey stick starts even earlier than the
M/M/1 plot suggests. You should plan for target utilization
**≤ 0.5** for LLM agent workloads with high service-time
variance.

---

## 4. Tail latency at fan-out

When the agent fans out to N parallel tool calls, the response
time is **max(W₁, W₂, ..., W_N)**, not mean(W).

If each call has p99 = 3 seconds and you fan out to 10 in
parallel, the _new_ p99 is roughly the **p99.9 of the
individual call** — because at least one of the 10 hits the
slow tail. Realistically:

- 1 call: p99 = 3s.
- 10 calls parallel: p99 ≈ 5-7s (approximate, distribution-
  dependent).
- 100 calls parallel: p99 ≈ 10-15s.

This is **the tail at scale** (Dean & Barroso, _The Tail at
Scale_, CACM 2013) — landmark paper for understanding why
fan-out kills you.

**Mitigations:**

- **Hedged requests.** Send the same request twice with a small
  delay; take whichever returns first. Trades cost for latency.
- **Tied requests.** Send to two servers; cancel one when the
  other starts processing.
- **Adaptive timeouts.** Cancel and retry tail calls; budget
  total time at the orchestrator.
- **Reduce variance.** Cap individual tool runtimes; cache; warm
  pools.

For LLM agents specifically: parallelize independent tool calls
**but** wrap each in a per-call wall-clock budget. If one tool
is slow, don't let it block the synthesis.

---

## 5. Backpressure: when arrivals exceed capacity

If λ > μ (arrivals faster than service), the queue grows
unbounded. No system has infinite memory. Choices:

| Strategy              | When to use                                             |
| --------------------- | ------------------------------------------------------- |
| Buffer + queue        | Bursty traffic, short bursts; bounded queue (e.g., 100) |
| **Shed load**         | Reject requests early; return 503                       |
| Tiered/priority queue | Cheap requests buffer; expensive requests shed first    |
| Auto-scale            | Long-term growth; not for sub-second bursts             |

For LLM agents, you have an additional source of upstream
rate-limiting: **Anthropic's rate limits.** Even if your service
is over-provisioned, the Anthropic API will rate-limit you.
Apply backpressure at _your_ boundary so the user sees a 503
instead of a 60-second hang followed by a 429.

---

## 6. The Erlang-C formula (for the curious)

For dimensioning call-center–style services (M/M/c queue, c
servers), Erlang-C gives the probability of waiting:

$$
C(c, \rho c) = \frac{\frac{(\rho c)^c}{c!} \cdot \frac{1}{1 - \rho}}{\sum_{k=0}^{c-1} \frac{(\rho c)^k}{k!} + \frac{(\rho c)^c}{c!} \cdot \frac{1}{1 - \rho}}
$$

You will not derive this in the exam. But know it exists, and
that capacity calculators implement it. Little's Law + the
target-utilization heuristic gets you 80% of the way.

---

## 7. Practical capacity-planning recipe

For your agent service:

1. **Measure λ** at peak (requests/sec). Multiply mean by ~1.5 for
   safety on bursty traffic.
2. **Measure W** at production. Use p99, not mean, for safety.
   For LLM agents, expect long tail.
3. **Compute L = λW.** This is your concurrent-request count at
   peak.
4. **Set concurrency limit n ≥ L / target_utilization.** Use
   target = 0.5 for variable LLM workloads, 0.7 for more
   uniform.
5. **Test the hockey stick.** Load-test up to ρ = 0.9. Observe
   when p99 latency goes nonlinear. That's your real ceiling.
6. **Add backpressure** at n. 503 anything beyond.
7. **Alert on utilization > 0.6.** Alarms at 0.6 give you
   headroom to scale before the hockey stick.

---

## Worked example: full capacity calculation

Service: customer-support agent.

- Peak λ = 25 rps (Friday afternoon).
- W p50 = 1.2s, p99 = 4.5s. Use 4.5s for safety: W = 4.5s.
- L = 25 × 4.5 = 112.5.

Target utilization for variable LLM workloads: 0.5.

- Required concurrency: n ≥ ⌈112.5 / 0.5⌉ = 225.

If your pod has 25 worker slots, you need **9 pods running at
peak.** Plus a baseline of ~30% over for safety: **12 pods.**

Now, what about Anthropic? If your contracted limit is 100k
input tokens/sec, and each session uses ~60k tokens over 4.5s,
your steady-state token rate is 25 × 60k / 4.5 ≈ 333k tokens/sec.
**You're over by 3×.** You either need higher rate limits or
prompt caching to reduce per-session input tokens.

That's the kind of dual-budget analysis (compute concurrency +
provider rate) the exam will ask you to walk.

---

## Key takeaways

1. **L = λW** in steady state, regardless of distribution.
2. Target utilization ≤ **0.7** generally; ≤ **0.5** for
   high-variance LLM workloads.
3. The hockey stick: latency goes nonlinear above ρ ≈ 0.7-0.8.
4. **Tail-at-scale**: max(N parallel calls) is dominated by the
   slow tail; mitigate with hedged requests + per-call budgets.
5. **Shed load** at boundaries; don't queue indefinitely.
6. For LLM agents, **dual budget**: your concurrency + Anthropic
   rate limits.

→ This is the math behind every "how many pods?" decision.
