"""Example 02 — Retry policy + circuit breaker (Lesson 4.2).

Demonstrates:

- `RetryPolicy` with category-aware retryability and exponential
  backoff + full jitter.
- `CircuitBreaker` finite state machine (Closed → Open → Half-Open).
- `ReliableTool` that composes the wrapper from M03 with retry +
  breaker, returning the canonical error envelope on every failure
  mode.

Tests stub out `time.sleep` and `random.uniform` so they're hermetic
and fast.
"""

from __future__ import annotations

import random
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Literal


# --------------------------------------------------------------------------- #
# RetryPolicy                                                                  #
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int = 3
    base_delay: float = 0.5
    cap: float = 30.0
    retryable_categories: frozenset[str] = frozenset(
        {"rate_limited", "upstream_unavailable", "timeout", "internal_error"}
    )

    def delay(self, attempt: int) -> float:
        """Full-jitter exponential backoff."""
        raw = min(self.cap, self.base_delay * (2 ** attempt))
        return random.uniform(0.0, raw)

    def should_retry(self, envelope: dict[str, Any], attempt: int) -> bool:
        if not envelope.get("isError"):
            return False
        if attempt + 1 >= self.max_attempts:
            return False
        cat = envelope.get("errorCategory")
        if cat not in self.retryable_categories:
            return False
        # Honor explicit non-retryable flag on the envelope.
        return bool(envelope.get("isRetryable", True))


# --------------------------------------------------------------------------- #
# CircuitBreaker                                                               #
# --------------------------------------------------------------------------- #


BreakerState = Literal["closed", "open", "half_open"]


@dataclass
class CircuitBreaker:
    failure_threshold: int = 5
    window_seconds: float = 30.0
    cooldown_seconds: float = 30.0

    _state: BreakerState = "closed"
    _failures: list[float] = field(default_factory=list)  # timestamps
    _opened_at: float | None = None
    _now: Callable[[], float] = field(default=time.monotonic)

    @property
    def state(self) -> BreakerState:
        # Lazy transition Open → Half-Open when cooldown elapses.
        if self._state == "open" and self._opened_at is not None:
            if self._now() - self._opened_at >= self.cooldown_seconds:
                self._state = "half_open"
        return self._state

    def allow(self) -> bool:
        return self.state in ("closed", "half_open")

    def record_success(self) -> None:
        # Any success closes the breaker (in particular, the half-open probe).
        self._state = "closed"
        self._failures.clear()
        self._opened_at = None

    def record_failure(self) -> None:
        now = self._now()
        if self._state == "half_open":
            # Probe failed → re-open.
            self._state = "open"
            self._opened_at = now
            return
        # Closed: count, possibly trip.
        self._failures.append(now)
        cutoff = now - self.window_seconds
        self._failures = [t for t in self._failures if t >= cutoff]
        if len(self._failures) >= self.failure_threshold:
            self._state = "open"
            self._opened_at = now


# --------------------------------------------------------------------------- #
# ReliableTool: composes RetryPolicy + CircuitBreaker around an impl.          #
# --------------------------------------------------------------------------- #


def make_breaker_envelope(name: str, remaining: float) -> dict[str, Any]:
    return {
        "isError": True,
        "errorCategory": "upstream_unavailable",
        "isRetryable": False,  # local cooldown — don't retry now
        "message": (
            f"Circuit breaker open for {name!r}; cooldown {remaining:.1f}s remaining."
        ),
        "context": {"breaker_state": "open"},
    }


@dataclass
class ReliableTool:
    name: str
    impl: Callable[[dict[str, Any]], dict[str, Any]]
    policy: RetryPolicy = field(default_factory=RetryPolicy)
    breaker: CircuitBreaker = field(default_factory=CircuitBreaker)
    sleep: Callable[[float], None] = field(default=time.sleep)

    def __call__(self, args: dict[str, Any]) -> dict[str, Any]:
        if not self.breaker.allow():
            remaining = (
                (self.breaker._opened_at or 0.0)
                + self.breaker.cooldown_seconds
                - self.breaker._now()
            )
            return make_breaker_envelope(self.name, max(0.0, remaining))

        last_envelope: dict[str, Any] = {}
        for attempt in range(self.policy.max_attempts):
            envelope = self.impl(args)
            if not envelope.get("isError"):
                self.breaker.record_success()
                return envelope
            self.breaker.record_failure()
            if not self.breaker.allow():
                # The latest failure tripped the breaker. Return the breaker
                # envelope rather than the underlying retryable error — caller
                # should not re-attempt immediately.
                remaining = self.breaker.cooldown_seconds
                return make_breaker_envelope(self.name, remaining)
            if not self.policy.should_retry(envelope, attempt):
                return envelope
            self.sleep(self.policy.delay(attempt))
            last_envelope = envelope
        return last_envelope


# --------------------------------------------------------------------------- #
# Demo                                                                         #
# --------------------------------------------------------------------------- #


def main() -> None:
    counter = {"n": 0}

    def flaky(args):
        counter["n"] += 1
        if counter["n"] < 3:
            return {"isError": True, "errorCategory": "rate_limited", "isRetryable": True,
                    "message": "slow down"}
        return {"isError": False, "data": "ok"}

    tool = ReliableTool(name="flaky", impl=flaky,
                       policy=RetryPolicy(max_attempts=5, base_delay=0.01),
                       sleep=lambda s: None)
    print(tool({}))


if __name__ == "__main__":
    main()
