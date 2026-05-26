"""Example 04 — Cost router & latency model (Lesson 7.4).

Three production-flavored utilities:

- `ModelRouter` — pick the cheapest model whose accuracy on a given
  task tier meets a threshold. Reads from a per-(task, model)
  accuracy table and a price table.
- `PromptCache` — toy in-memory model of Anthropic's prompt-cache
  behavior (TTL + cache_read / cache_write account separation).
- `LittlesLawCapacity` — compute capacity headroom under arrival
  rate λ and service time W.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Callable, Iterable, Literal

from lib.anthropic_client import PRICING, ModelPricing, estimate_cost_usd


# --------------------------------------------------------------------------- #
# Model routing                                                                #
# --------------------------------------------------------------------------- #


TaskTier = str   # e.g., "classify", "extract", "synthesize"


@dataclass(frozen=True)
class RoutingDecision:
    task: TaskTier
    chosen_model: str
    reason: str
    expected_accuracy: float
    expected_cost_per_kcalls: float       # per 1000 calls


class ModelRouter:
    """Cheapest model whose accuracy ≥ threshold for a given task.

    Accuracy table: { (task, model) -> accuracy }. The router never
    *upgrades* below the minimum threshold; if no model meets it,
    it picks the best-accuracy model and flags `meets_threshold=False`.
    """

    def __init__(
        self,
        *,
        accuracy: dict[tuple[TaskTier, str], float],
        pricing: dict[str, ModelPricing] | None = None,
        avg_input_tokens: dict[TaskTier, int] | None = None,
        avg_output_tokens: dict[TaskTier, int] | None = None,
    ) -> None:
        self._acc = dict(accuracy)
        self._pricing = pricing or PRICING
        self._avg_in = avg_input_tokens or {}
        self._avg_out = avg_output_tokens or {}

    def _est_cost_per_kcalls(self, task: TaskTier, model: str) -> float:
        in_tok = self._avg_in.get(task, 1000)
        out_tok = self._avg_out.get(task, 200)
        per_call = estimate_cost_usd(model, in_tok, out_tok)
        return per_call * 1000

    def route(
        self,
        task: TaskTier,
        *,
        min_accuracy: float,
    ) -> RoutingDecision:
        # Models available for this task.
        candidates = [
            (m, a) for (t, m), a in self._acc.items() if t == task and m in self._pricing
        ]
        if not candidates:
            raise ValueError(f"no models known for task {task!r}")

        # Sort by cost ascending.
        candidates.sort(key=lambda x: self._est_cost_per_kcalls(task, x[0]))

        for model, acc in candidates:
            if acc >= min_accuracy:
                return RoutingDecision(
                    task=task,
                    chosen_model=model,
                    reason=f"cheapest model meeting accuracy ≥ {min_accuracy}",
                    expected_accuracy=acc,
                    expected_cost_per_kcalls=self._est_cost_per_kcalls(task, model),
                )

        # Fallback: best accuracy regardless of threshold.
        best_model, best_acc = max(candidates, key=lambda x: x[1])
        return RoutingDecision(
            task=task,
            chosen_model=best_model,
            reason=f"no model meets accuracy ≥ {min_accuracy}; using best available",
            expected_accuracy=best_acc,
            expected_cost_per_kcalls=self._est_cost_per_kcalls(task, best_model),
        )


# --------------------------------------------------------------------------- #
# Prompt cache (toy model of Anthropic's cache)                                #
# --------------------------------------------------------------------------- #


@dataclass
class CacheStats:
    input_tokens: int          # non-cached input tokens
    cache_read_tokens: int     # tokens served from cache
    cache_write_tokens: int    # tokens written to cache (new entry)
    cost_usd: float


@dataclass
class PromptCache:
    """Toy in-memory cache of stable prefixes by hash.

    For each `call`, we charge:
      - `input_tokens` at full price for the non-prefix portion.
      - `cache_read_tokens` at 10% of input price if the prefix is hot.
      - `cache_write_tokens` at 25% premium on first write (some
        providers charge a write multiplier; we use 1.25× as an
        illustrative number).
      - `output_tokens` at full price.

    TTL: cache entries expire after `ttl_seconds`.
    """
    ttl_seconds: float = 300.0
    _store: dict[str, tuple[float, int]] = field(default_factory=dict)
    write_multiplier: float = 1.25
    read_multiplier: float = 0.10

    def call(
        self,
        *,
        model: str,
        prefix_key: str | None,
        prefix_tokens: int,
        new_input_tokens: int,
        output_tokens: int,
        now: float | None = None,
    ) -> CacheStats:
        now = now if now is not None else time.time()
        pricing = PRICING[model]
        cost = 0.0
        cache_read = 0
        cache_write = 0

        if prefix_key is None or prefix_tokens == 0:
            # No prefix, just pay normally.
            cost += new_input_tokens / 1_000_000 * pricing.input_per_mtok
        else:
            entry = self._store.get(prefix_key)
            hot = entry is not None and (now - entry[0]) <= self.ttl_seconds
            if hot:
                cache_read = prefix_tokens
                cost += cache_read / 1_000_000 * pricing.input_per_mtok * self.read_multiplier
            else:
                cache_write = prefix_tokens
                cost += cache_write / 1_000_000 * pricing.input_per_mtok * self.write_multiplier
                self._store[prefix_key] = (now, prefix_tokens)
            # Non-cached portion always full price.
            cost += new_input_tokens / 1_000_000 * pricing.input_per_mtok

        cost += output_tokens / 1_000_000 * pricing.output_per_mtok
        return CacheStats(
            input_tokens=new_input_tokens,
            cache_read_tokens=cache_read,
            cache_write_tokens=cache_write,
            cost_usd=cost,
        )


# --------------------------------------------------------------------------- #
# Little's Law                                                                  #
# --------------------------------------------------------------------------- #


@dataclass
class CapacityReport:
    arrival_rate_per_sec: float
    avg_latency_sec: float
    expected_in_flight: float    # L = λ W
    concurrency_limit: int
    utilization: float           # L / concurrency_limit
    stable: bool                 # utilization < 1
    headroom_pct: float          # (1 - utilization) * 100


def littles_law_capacity(
    *,
    arrival_rate_per_sec: float,
    avg_latency_sec: float,
    concurrency_limit: int,
) -> CapacityReport:
    """Apply L = λW and report capacity utilization.

    If utilization ≥ 1, the system is unstable (queue grows
    without bound); callers should drop, shed, or scale.
    """
    if arrival_rate_per_sec < 0 or avg_latency_sec < 0:
        raise ValueError("rates and latencies must be non-negative")
    if concurrency_limit <= 0:
        raise ValueError("concurrency_limit must be positive")
    L = arrival_rate_per_sec * avg_latency_sec
    util = L / concurrency_limit
    return CapacityReport(
        arrival_rate_per_sec=arrival_rate_per_sec,
        avg_latency_sec=avg_latency_sec,
        expected_in_flight=L,
        concurrency_limit=concurrency_limit,
        utilization=util,
        stable=util < 1.0,
        headroom_pct=max(0.0, (1.0 - util) * 100.0),
    )


def required_concurrency(
    *,
    arrival_rate_per_sec: float,
    avg_latency_sec: float,
    target_utilization: float = 0.7,
) -> int:
    """Smallest concurrency limit that keeps utilization ≤ target."""
    if target_utilization <= 0 or target_utilization >= 1:
        raise ValueError("target_utilization must be in (0, 1)")
    L = arrival_rate_per_sec * avg_latency_sec
    raw = L / target_utilization
    # Round up to next integer (ceiling without importing math).
    n = int(raw)
    if raw > n:
        n += 1
    return max(n, 1)
