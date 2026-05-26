# CS11.1 — Caches, working sets, eviction

> _"There are only two hard things in computer science: cache
> invalidation, and naming things."_ — Phil Karlton.

Every LLM context window is a cache. Whatever you put in it
displaces something else. Understanding cache theory — working
sets, eviction policies, hit-rate curves — is how you reason about
context budgets without hand-waving.

## The memory hierarchy you've been ignoring

```
register      ~1   cycle
L1            ~4   cycles
L2            ~12  cycles
L3            ~40  cycles
DRAM          ~200 cycles
NVMe SSD      ~50,000 cycles
Network       ~10,000,000 cycles
Human review  ~10,000,000,000 cycles
```

Each level is 3-100× slower than the one above. Each level is 3-
100× larger. **All caching is the management of this asymmetry.**

For an LLM:

```
Model "in the moment"       ~1 token (current generation)
Attention to context        all tokens (but unevenly weighted)
Prompt cache (server-side)  ~minutes; stable prefix
Retrieved-into-context      ~current turn only
Vector DB                   external; fetched on demand
Source database             external; primary source of truth
```

The prompt is the L1 cache. Retrieval is the DRAM. Vector DBs are
the SSD. The source DB is the disk. **Lost-in-the-middle is your
L1 cache not being content-addressable.**

## Working set

The **working set** $W(t, \tau)$ of a process is the set of pages
it accessed in the time window $[t-\tau, t]$. Denning (1968)
showed that _performance collapses when the cache is smaller than
the working set_, and is roughly insensitive to cache size once
the working set fits.

For an agent: the working set is the set of files / facts / past
decisions the next action depends on. If that exceeds the context
window, you thrash — every retrieval evicts something you'll need
soon. Symptoms:

- The agent re-asks the user the same clarifying question.
- The agent re-reads the same file repeatedly.
- The agent contradicts a decision from earlier in the session.

The fix is **not** "bigger context window." The fix is to **shrink
the working set**: scratchpad (out-of-context durable memory),
out-of-scope file (high-signal denial list), case-facts block
(curated working set).

## Eviction policies

Three classics, each useful as a mental model for prompt design:

### LRU — Least Recently Used

Evict whatever hasn't been touched the longest. **Optimal when
access patterns have temporal locality** (used-recently → likely-
used-again).

This is what "conversation history truncation by recency" assumes.
It works for chitchat. It fails for **decisions made early**,
which are accessed _implicitly_ by every later turn but not
explicitly. LRU evicts them; the agent forgets.

### LFU — Least Frequently Used

Evict whatever was touched the fewest times. **Optimal under
zipfian access**: a few items are accessed constantly, the long
tail is one-off.

LFU is what the "case-facts block" approximates: high-frequency-
of-implicit-access items (customer ID, order number, the central
constraint) get a permanent slot.

### ARC — Adaptive Replacement Cache

(Megiddo & Modha, IBM 2003.) Two LRU lists — one for recently
accessed once, one for accessed twice+ — with an adaptive ghost
list tracking what was evicted. Self-tunes between recency-bias
and frequency-bias.

ARC is the _aspirational_ model for "what your context manager
should be doing": dynamically promoting items that get re-
referenced, demoting one-off retrievals, remembering what was
evicted so it can be quickly re-fetched on next reference.

## Hit-rate curves and Amdahl

For any cache, the **hit-rate curve** plots hit-rate vs cache
size. It's concave (diminishing returns) but the _knee_ matters.

Expected latency:

$$
\mathbb{E}[L] = h \cdot L_{hit} + (1 - h) \cdot L_{miss}
$$

A 1ms-hit / 1000ms-miss cache at 99% hit rate has expected latency
≈ 11ms. At 90%, ≈ 101ms. **Tail latency is dominated by miss
rate, not hit cost.** This is the same shape as agent reliability:
one rare 1000-token-tool-output blow-up dominates your average
performance.

## Map to context engineering

| Cache concept       | Prompt-engineering analogue                     |
| ------------------- | ----------------------------------------------- |
| Cache line / page   | Token chunk                                     |
| Working set         | Operational facts needed to act next            |
| LRU                 | Recency-biased history truncation               |
| LFU                 | Pinned case-facts block                         |
| ARC                 | Adaptive promotion of re-referenced retrievals  |
| Cache thrashing     | Agent re-asks / contradicts itself              |
| Prefetching         | Loading scratchpad files at session start       |
| Cache invalidation  | Re-fetching after the underlying source changes |
| Write-through cache | `decisions.md` updated on every decision        |
| Write-back cache    | `/compact` summarizing then flushing            |

Most of "context engineering" is **applied cache theory** with a
new vocabulary.

## What to memorize

- Working-set theorem: a cache only helps if it fits the working set.
- LRU is good for temporal locality; LFU for skewed access; ARC adaptively blends.
- Hit-rate × miss-cost dominates expected latency.
- Lost-in-the-middle = L1 cache without content-addressing.
- Context window growth is _not_ a cure for thrashing — shrinking the working set is.

## Reading

- Denning, P. (1968). _The Working Set Model for Program Behavior._
- Megiddo & Modha (2003). _ARC: A Self-Tuning, Low Overhead Replacement Cache._
- Liu et al. (2023). _Lost in the Middle: How Language Models Use Long Contexts._
