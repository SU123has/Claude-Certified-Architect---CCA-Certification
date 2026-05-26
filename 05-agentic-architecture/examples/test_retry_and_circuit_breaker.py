"""Tests for example 02 — retry policy + circuit breaker."""

from __future__ import annotations

import importlib
import random
import sys
from pathlib import Path

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

ex = importlib.import_module("02_retry_and_circuit_breaker")


# --- RetryPolicy ----------------------------------------------------------- #


def test_delay_is_capped() -> None:
    p = ex.RetryPolicy(base_delay=1.0, cap=4.0)
    # Many samples; max should not exceed cap.
    for attempt in range(10):
        for _ in range(20):
            d = p.delay(attempt)
            assert 0.0 <= d <= 4.0


def test_delay_grows_geometrically_until_cap(monkeypatch) -> None:
    monkeypatch.setattr(random, "uniform", lambda a, b: b)  # always max
    p = ex.RetryPolicy(base_delay=0.5, cap=30.0)
    assert p.delay(0) == 0.5
    assert p.delay(1) == 1.0
    assert p.delay(2) == 2.0
    assert p.delay(7) == 30.0  # capped


def test_should_retry_for_retryable_category() -> None:
    p = ex.RetryPolicy(max_attempts=3)
    env = {"isError": True, "errorCategory": "rate_limited", "isRetryable": True}
    assert p.should_retry(env, 0) is True
    assert p.should_retry(env, 1) is True
    assert p.should_retry(env, 2) is False  # last attempt; no more retries


def test_should_not_retry_invalid_input() -> None:
    p = ex.RetryPolicy()
    env = {"isError": True, "errorCategory": "invalid_input", "isRetryable": False}
    assert p.should_retry(env, 0) is False


def test_should_not_retry_explicitly_non_retryable_flag() -> None:
    p = ex.RetryPolicy()
    env = {"isError": True, "errorCategory": "rate_limited", "isRetryable": False}
    assert p.should_retry(env, 0) is False


def test_success_envelope_not_retried() -> None:
    p = ex.RetryPolicy()
    assert p.should_retry({"isError": False, "data": 1}, 0) is False


# --- CircuitBreaker -------------------------------------------------------- #


class FakeClock:
    """Settable monotonic clock for breaker tests."""

    def __init__(self, start: float = 0.0) -> None:
        self.t = start

    def __call__(self) -> float:
        return self.t

    def advance(self, dt: float) -> None:
        self.t += dt


def test_breaker_trips_after_threshold_failures() -> None:
    clock = FakeClock()
    b = ex.CircuitBreaker(failure_threshold=3, window_seconds=30.0, _now=clock)
    assert b.state == "closed"
    b.record_failure()
    b.record_failure()
    assert b.state == "closed"
    b.record_failure()
    assert b.state == "open"
    assert b.allow() is False


def test_breaker_window_evicts_old_failures_before_tripping() -> None:
    clock = FakeClock()
    b = ex.CircuitBreaker(failure_threshold=3, window_seconds=30.0, _now=clock)
    b.record_failure()  # t=0
    clock.advance(40.0)
    b.record_failure()  # t=40 (first one is evicted)
    b.record_failure()  # t=40
    assert b.state == "closed", "old failure should have been evicted from window"


def test_breaker_open_then_half_open_after_cooldown() -> None:
    clock = FakeClock()
    b = ex.CircuitBreaker(failure_threshold=2, cooldown_seconds=30.0, _now=clock)
    b.record_failure()
    b.record_failure()
    assert b.state == "open"
    clock.advance(31.0)
    assert b.state == "half_open"
    assert b.allow() is True


def test_breaker_half_open_probe_success_closes() -> None:
    clock = FakeClock()
    b = ex.CircuitBreaker(failure_threshold=2, cooldown_seconds=30.0, _now=clock)
    b.record_failure()
    b.record_failure()
    clock.advance(31.0)
    _ = b.state  # transition to half_open
    b.record_success()
    assert b.state == "closed"


def test_breaker_half_open_probe_failure_reopens() -> None:
    clock = FakeClock()
    b = ex.CircuitBreaker(failure_threshold=2, cooldown_seconds=30.0, _now=clock)
    b.record_failure()
    b.record_failure()
    clock.advance(31.0)
    _ = b.state  # → half_open
    b.record_failure()  # probe failed
    assert b.state == "open"


# --- ReliableTool ---------------------------------------------------------- #


def test_reliable_tool_retries_then_succeeds() -> None:
    n = {"i": 0}

    def impl(_):
        n["i"] += 1
        if n["i"] < 3:
            return {"isError": True, "errorCategory": "rate_limited", "isRetryable": True}
        return {"isError": False, "data": "ok"}

    t = ex.ReliableTool(name="x", impl=impl,
                       policy=ex.RetryPolicy(max_attempts=5, base_delay=0.0),
                       sleep=lambda s: None)
    out = t({})
    assert out == {"isError": False, "data": "ok"}
    assert n["i"] == 3


def test_reliable_tool_does_not_retry_non_retryable() -> None:
    n = {"i": 0}

    def impl(_):
        n["i"] += 1
        return {"isError": True, "errorCategory": "invalid_input", "isRetryable": False}

    t = ex.ReliableTool(name="x", impl=impl,
                       policy=ex.RetryPolicy(max_attempts=5, base_delay=0.0),
                       sleep=lambda s: None)
    out = t({})
    assert n["i"] == 1
    assert out["errorCategory"] == "invalid_input"


def test_reliable_tool_returns_breaker_envelope_when_open() -> None:
    def impl(_):
        return {"isError": True, "errorCategory": "upstream_unavailable", "isRetryable": True}

    breaker = ex.CircuitBreaker(failure_threshold=2, cooldown_seconds=60.0)
    t = ex.ReliableTool(
        name="x", impl=impl,
        policy=ex.RetryPolicy(max_attempts=3, base_delay=0.0),
        breaker=breaker,
        sleep=lambda s: None,
    )
    # First call: 3 attempts, all upstream_unavailable; breaker trips
    # mid-stream and returns the breaker envelope.
    out1 = t({})
    assert breaker.state == "open"
    assert out1["errorCategory"] == "upstream_unavailable"
    # Second call: breaker is Open → short-circuit immediately.
    out2 = t({})
    assert out2["context"]["breaker_state"] == "open"
    assert out2["isRetryable"] is False


def test_reliable_tool_recovers_after_cooldown() -> None:
    clock = FakeClock()
    breaker = ex.CircuitBreaker(failure_threshold=2, cooldown_seconds=30.0, _now=clock)

    state = {"fail": True}

    def impl(_):
        if state["fail"]:
            return {"isError": True, "errorCategory": "upstream_unavailable", "isRetryable": True}
        return {"isError": False, "data": "recovered"}

    t = ex.ReliableTool(name="x", impl=impl,
                       policy=ex.RetryPolicy(max_attempts=2, base_delay=0.0),
                       breaker=breaker, sleep=lambda s: None)
    t({})  # trips breaker
    assert breaker.state == "open"
    state["fail"] = False
    clock.advance(31.0)  # cooldown elapsed
    out = t({})
    assert out["data"] == "recovered"
    assert breaker.state == "closed"
