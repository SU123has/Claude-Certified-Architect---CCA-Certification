# CS7 — Multi-agent orchestration patterns

**Maps to Module 04 lessons 4.3, 4.4.**

This companion track maps your hub-and-spoke coordinator to the
canonical distributed-systems patterns: fan-out / fan-in, map-reduce,
the actor model, leader/follower, and bulkhead isolation.

## 1. Fan-out / fan-in

The simplest concurrent decomposition:

```
        ┌── work_1 ──┐
input ──┼── work_2 ──┼── reduce → output
        └── work_3 ──┘
```

- **Fan-out:** split N tasks across N workers (or fewer, with a
  semaphore).
- **Fan-in:** wait for all (or "first K", or "any one") and aggregate.

Vocabulary:

- **`Promise.all`** — fan-in: wait for _every_ worker; one failure
  rejects the whole.
- **`Promise.allSettled`** — fan-in: wait for every worker; collect
  successes AND failures (best-effort).
- **`Promise.race`** — fan-in: first one wins; cancel the rest.
- **`Promise.any`** — fan-in: first _success_ wins; collect failures
  if all fail.
- **`asyncio.as_completed`** — Python equivalent of streaming results
  as they arrive.

The coordinator in Module 04 uses `ThreadPoolExecutor` + collect
all-futures. That's effectively `allSettled` — best-effort fan-in.

**Bounded concurrency** is the right default. Unbounded fan-out is a
mistake (you'll hit rate limits, memory caps, or upstream capacity).
Semaphore size = `min(max_workers, upstream_concurrency_budget)`.

## 2. Map-reduce

Google's 2004 paper (Dean & Ghemawat) generalized fan-out / fan-in
into a programming model:

```
map(input)         → list of (key, value)
shuffle by key
reduce(key, values) → output
```

Why it matters for agents: **research / extraction / summarization
tasks fit map-reduce cleanly.**

```
map:     subagent_i reads doc_i, extracts {topic, fact}
shuffle: group by topic
reduce:  coordinator synthesizes per-topic summary
```

The coordinator is the reducer. Each subagent is a mapper. The
shuffle is just dict-of-list construction in Python.

Map-reduce vs ad-hoc fan-out:

- **Map-reduce** has a clean shape with a determinate reduce step.
- **Ad-hoc fan-out** has subagents returning heterogeneous results;
  coordinator does case-by-case synthesis.

Pick map-reduce when subtasks are homogeneous (same shape, different
data). Pick ad-hoc when subtasks are heterogeneous (different
specialties).

## 3. Actor model (Hewitt et al., 1973)

An _actor_ is a primitive that:

- Has its own private state.
- Communicates only via async messages.
- Processes one message at a time (no shared memory races).
- Can create more actors.

Erlang's "Let it crash" philosophy + supervision trees are the
flagship implementation. Akka (JVM), Orleans (.NET) followed.

Mapping to agents:

| Actor concept | Agent equivalent                         |
| ------------- | ---------------------------------------- |
| Actor         | A subagent                               |
| Mailbox       | The subagent's `messages` list           |
| Message       | A `goal` dispatched by the coordinator   |
| Supervision   | The coordinator catching subagent errors |
| Private state | Subagent's own context & tool roster     |

The coordinator is a _supervisor actor_. When a subagent dies (errors
out), the supervisor decides: restart, escalate, ignore? This is
_directly_ the failure-handling decision in `Coordinator.aggregate`.

## 4. Leader / follower (vs flat P2P)

**Leader-based** systems (Raft, ZooKeeper, agent hub-and-spoke):

- One node serializes decisions.
- Followers are clients of the leader.
- Simple, debuggable, scales to thousands of followers.
- Single point of failure for _availability_ (mitigated by leader
  election).

**Flat / P2P** systems (Bitcoin, BitTorrent, agent peer-to-peer):

- No designated coordinator.
- Each node decides; consensus emerges from gossip / voting.
- Resilient (no SPOF) but **complex**, hard to debug, weaker
  consistency guarantees.

Why "hub-and-spoke" wins for agents:

- Agent failures are common (refusals, loops, hallucinations);
  central supervision catches them.
- Token cost compounds in P2P (each pair-wise message multiplies).
- Termination is murky in P2P; the coordinator simply checks "all
  subagents returned."
- Debugging a P2P trace is a nightmare; the coordinator log is
  linear and replayable.

There are P2P agent designs in research papers (debate, jury,
swarms). They are _not_ the default; they require deliberate
justification.

## 5. Bulkhead pattern

Ship hulls are divided into watertight compartments. One breach
doesn't sink the ship. Same principle in software (Nygard, _Release
It!_):

- **Per-tenant thread pools** — one customer can't exhaust workers
  for everyone else.
- **Per-tool circuit breakers** — flaky tool A doesn't disable tool B.
- **Per-subagent context** — one subagent's failure (or PII leak)
  doesn't contaminate the others.

In Module 04 you implemented bulkheads by giving each subagent its
own `client`, `messages`, and tool roster. That's the right shape.

## 6. The "no shared mutable state across siblings" rule

The single most important multi-agent invariant. Violations cause:

- Race conditions on shared caches.
- PII leaking from one subagent's context into another's results.
- Non-deterministic test behavior.
- Compliance failures ("agent B saw data it shouldn't have").

If two subagents need to share data, the _coordinator_ mediates:
collect result A → pass to subagent B's goal. Direct sibling-to-sibling
communication is an anti-pattern.

## 7. Choosing concurrency primitives in Python

| Primitive               | When to use                                                |
| ----------------------- | ---------------------------------------------------------- |
| `ThreadPoolExecutor`    | I/O-bound (Anthropic API, network) and code is sync.       |
| `asyncio.gather`        | I/O-bound and code is fully async.                         |
| `ProcessPoolExecutor`   | CPU-bound (rare for agents; useful for local CPU work).    |
| Manual `threading.Lock` | Almost never. If you need it, you've shared state — don't. |

The example 03 in Module 04 uses `ThreadPoolExecutor` because
`FakeClaudeClient` is sync. In production async code, switch to
`asyncio` patterns — the _concepts_ port directly.

## Further reading

- Dean & Ghemawat, _MapReduce: Simplified Data Processing on Large Clusters_ (OSDI 2004)
- Hewitt, _Actor Model of Computation_ (Carl Hewitt's papers, 1973+)
- Joe Armstrong, _Making reliable distributed systems in the presence of software errors_ (Erlang PhD thesis)
- Diego Ongaro, _In Search of an Understandable Consensus Algorithm_ (Raft paper)
- Michael Nygard, _Release It!_ — Bulkhead, Fail Fast
