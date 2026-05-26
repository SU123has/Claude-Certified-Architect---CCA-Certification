"""Example 04 — Prompt caching mechanics (Lesson 1.2 §6).

A runnable, pure-Python simulator of Anthropic's prompt-cache behaviour.
**No LLM calls** — this is cost arithmetic and cache-key semantics, the same
way :mod:`02_token_cost_estimator` is. The point is to make the published
formulas (1.25× write, 0.1× read, 4-block max, prefix-invariance) executable
so you can poke at them.

Usage from the workspace root::

    python -m examples.04_prompt_caching

The script prints a side-by-side ledger for a RAG-style workload (one big
system prompt + tools + per-request user query) with and without caching, so
you can see *when caching wins* and *when it doesn't*.

CS adjacency
------------

Prompt caching is **memoisation** of attention KV-state, keyed by a *byte-
equal* prefix. The semantics map cleanly onto familiar systems:

- **HTTP ``ETag`` / ``If-None-Match``** — byte-equal key, hit short-circuits
  expensive work, miss pays full cost.
- **CDN edge caches** — first request to a region warms the cache (write
  cost); subsequent hits inside TTL pay only read cost.
- **GCC ``__builtin_expect`` / branch predictors** — they all assume that
  *near-future requests look like recent past requests*. Cache wins when
  that assumption holds; losses when it doesn't.

The break-even arithmetic (``W = c·N + r·N`` vs ``W = N``) is exercised by
:func:`break_even_hits` below.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable


# --------------------------------------------------------------------------- #
# Pricing model — illustrative, mirrors Anthropic's published multipliers.    #
# --------------------------------------------------------------------------- #


# Per Anthropic's pricing page (Dec 2024 / Sonnet 4.x family):
#   cache write ≈ 1.25 × base input rate (paid once per cache_control block
#                                          that misses)
#   cache read  ≈ 0.10 × base input rate (paid on every cache hit)
CACHE_WRITE_MULTIPLIER = 1.25
CACHE_READ_MULTIPLIER = 0.10

# Minimum block size that the API will actually cache. Varies by model;
# we use the Sonnet figure as a default for the simulator.
MIN_CACHEABLE_TOKENS = 1024

# Maximum number of ``cache_control`` markers per request.
MAX_CACHE_BLOCKS = 4


# --------------------------------------------------------------------------- #
# Domain model                                                                #
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Block:
    """A single content block. ``cache_control`` marks it as a cache anchor."""

    text: str
    cache_control: bool = False

    @property
    def tokens(self) -> int:
        # ~4 chars / token — same heuristic the rest of this module uses.
        return max(1, len(self.text) // 4)


@dataclass(frozen=True)
class Request:
    """An ordered sequence of blocks — the cacheable prefix is anything up
    to and including the last block flagged ``cache_control=True``."""

    blocks: tuple[Block, ...]

    @property
    def cache_markers(self) -> int:
        return sum(1 for b in self.blocks if b.cache_control)

    def cacheable_prefix_tokens(self) -> int:
        """Total tokens up to and including the last cache_control marker."""
        out = 0
        last_marker = -1
        for i, b in enumerate(self.blocks):
            if b.cache_control:
                last_marker = i
        if last_marker < 0:
            return 0
        for b in self.blocks[: last_marker + 1]:
            out += b.tokens
        return out

    def tail_tokens(self) -> int:
        """Tokens AFTER the last cache_control marker (always uncached)."""
        if self.cache_markers == 0:
            return sum(b.tokens for b in self.blocks)
        out = 0
        last_marker = -1
        for i, b in enumerate(self.blocks):
            if b.cache_control:
                last_marker = i
        for b in self.blocks[last_marker + 1 :]:
            out += b.tokens
        return out

    def prefix_key(self) -> str:
        """Byte-exact cache key — concatenation of prefix block texts.

        This is the part the exam tests: change a single character in any
        prefix block (timestamps, ordering, whitespace) and the key changes,
        forcing a fresh cache write.
        """
        out: list[str] = []
        for b in self.blocks:
            out.append(b.text)
            if b.cache_control:
                # The key stops at the last cache_control marker.
                pass
        # We hash the prefix up to and including the last marker.
        last_marker = -1
        for i, b in enumerate(self.blocks):
            if b.cache_control:
                last_marker = i
        if last_marker < 0:
            return ""
        return "|".join(b.text for b in self.blocks[: last_marker + 1])


# --------------------------------------------------------------------------- #
# Validation — the same constraints the API enforces.                          #
# --------------------------------------------------------------------------- #


class CacheConfigError(ValueError):
    """Raised when a Request violates the cache_control rules."""


def validate(request: Request) -> None:
    """Mirror the API's pre-flight checks. Fail loudly on programmer error."""
    if request.cache_markers > MAX_CACHE_BLOCKS:
        raise CacheConfigError(
            f"{request.cache_markers} cache_control blocks exceeds max {MAX_CACHE_BLOCKS}"
        )
    # Anthropic also requires that the cacheable prefix be at least
    # ``MIN_CACHEABLE_TOKENS`` for the cache to actually materialise.
    if 0 < request.cacheable_prefix_tokens() < MIN_CACHEABLE_TOKENS:
        raise CacheConfigError(
            f"cacheable prefix {request.cacheable_prefix_tokens()} tokens "
            f"is below min {MIN_CACHEABLE_TOKENS} — cache will not materialise"
        )


# --------------------------------------------------------------------------- #
# Simulator                                                                    #
# --------------------------------------------------------------------------- #


@dataclass
class CacheStats:
    writes: int = 0
    hits: int = 0
    uncached_input_tokens: int = 0
    cached_read_tokens: int = 0
    cached_write_tokens: int = 0

    @property
    def cost_units(self) -> float:
        """Total cost in *base-input-token equivalents*.

        - cached writes pay ``CACHE_WRITE_MULTIPLIER × tokens``
        - cached reads pay ``CACHE_READ_MULTIPLIER × tokens``
        - uncached input pays ``1.0 × tokens``
        """
        return (
            self.uncached_input_tokens
            + CACHE_WRITE_MULTIPLIER * self.cached_write_tokens
            + CACHE_READ_MULTIPLIER * self.cached_read_tokens
        )


@dataclass
class CacheSimulator:
    """Tiny in-process cache. Keyed by ``Request.prefix_key()``."""

    _live_keys: set[str] = field(default_factory=set)

    def process(self, request: Request) -> CacheStats:
        """Charge one request through the cache and return per-request stats."""
        validate(request)
        stats = CacheStats()
        if request.cache_markers == 0:
            # No caching path — pay base rate on every token.
            stats.uncached_input_tokens = sum(b.tokens for b in request.blocks)
            return stats
        prefix_tokens = request.cacheable_prefix_tokens()
        tail_tokens = request.tail_tokens()
        key = request.prefix_key()
        if key in self._live_keys:
            # Cache HIT — pay 0.1× on the prefix, 1× on the tail.
            stats.hits = 1
            stats.cached_read_tokens = prefix_tokens
            stats.uncached_input_tokens = tail_tokens
        else:
            # Cache MISS — pay 1.25× on the prefix (writes it), 1× on tail.
            stats.writes = 1
            stats.cached_write_tokens = prefix_tokens
            stats.uncached_input_tokens = tail_tokens
            self._live_keys.add(key)
        return stats


# --------------------------------------------------------------------------- #
# Workload helpers                                                             #
# --------------------------------------------------------------------------- #


def simulate(requests: Iterable[Request]) -> tuple[list[CacheStats], CacheStats]:
    """Run ``requests`` through a fresh simulator. Return per-request stats
    and a totals roll-up."""
    sim = CacheSimulator()
    per_request: list[CacheStats] = []
    totals = CacheStats()
    for r in requests:
        s = sim.process(r)
        per_request.append(s)
        totals.writes += s.writes
        totals.hits += s.hits
        totals.uncached_input_tokens += s.uncached_input_tokens
        totals.cached_read_tokens += s.cached_read_tokens
        totals.cached_write_tokens += s.cached_write_tokens
    return per_request, totals


def break_even_hits(prefix_tokens: int) -> float:
    """How many hits before caching pays for the write?

    The break-even point ``N*`` satisfies:

        prefix_tokens × 1.0 × N*   ==   prefix_tokens × (W + R × N*)

    where ``W = CACHE_WRITE_MULTIPLIER`` and ``R = CACHE_READ_MULTIPLIER``.
    Solving for N*::

        N* = W / (1 - R)
           = 1.25 / 0.9
           ≈ 1.389

    So caching wins once you have ≥ 2 hits on the prefix inside the TTL —
    independent of prefix size (it cancels). The role of ``prefix_tokens``
    here is just to make this a function someone might call with units in
    mind; the answer is the same number.
    """
    return CACHE_WRITE_MULTIPLIER / (1.0 - CACHE_READ_MULTIPLIER)


# --------------------------------------------------------------------------- #
# CLI demo                                                                     #
# --------------------------------------------------------------------------- #


def _build_demo_workload(n_queries: int = 100) -> list[Request]:
    """RAG-style: 10k-token policy doc + tools, repeated per request."""
    policy_doc = Block(text="POLICY " * (10_000), cache_control=True)
    return [
        Request(blocks=(policy_doc, Block(text=f"Q{i}: " + "x" * 200)))
        for i in range(n_queries)
    ]


def _build_no_cache_workload(n_queries: int = 100) -> list[Request]:
    """Same workload but without cache_control markers — baseline."""
    policy_doc_text = "POLICY " * (10_000)
    return [
        Request(blocks=(Block(text=policy_doc_text), Block(text=f"Q{i}: " + "x" * 200)))
        for i in range(n_queries)
    ]


def main() -> int:  # pragma: no cover
    cached = _build_demo_workload(100)
    uncached = _build_no_cache_workload(100)
    _, t_cached = simulate(cached)
    _, t_uncached = simulate(uncached)
    print("== prompt caching ledger (100 queries, 10k-token shared prefix) ==")
    print(f"  no caching     : {t_uncached.cost_units:>12,.0f} base-input-token units")
    print(f"  with cache_ctl : {t_cached.cost_units:>12,.0f} base-input-token units")
    saved = t_uncached.cost_units - t_cached.cost_units
    pct = 100.0 * saved / t_uncached.cost_units if t_uncached.cost_units else 0.0
    print(f"  savings        : {saved:>12,.0f}  ({pct:.1f}%)")
    print(f"  cache hits     : {t_cached.hits} / cache writes : {t_cached.writes}")
    print(f"  break-even hits: ~{break_even_hits(0):.2f}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
