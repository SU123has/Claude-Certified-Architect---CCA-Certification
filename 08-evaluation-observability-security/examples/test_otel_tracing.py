"""Tests for example 02 — OTel-style tracing."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

ex = importlib.import_module("02_otel_tracing")


def _ticker(values):
    """Return a callable that yields the next value each call.
    After values are exhausted, repeats the last value (so nested
    spans don't crash when the test underprovisions timestamps)."""
    state = {"i": 0, "last": values[-1] if values else 0.0}
    def fn():
        i = state["i"]
        if i < len(values):
            state["i"] = i + 1
            state["last"] = values[i]
            return values[i]
        return state["last"]
    return fn


def test_single_span_records_duration() -> None:
    t = ex.Tracer(now=_ticker([0.0, 1.5]))
    with t.start_span("root"):
        pass
    root = t.finish_trace()
    assert root.name == "root"
    assert root.status == "ok"
    assert root.duration_ms == pytest.approx(1500.0)
    assert root.parent_span_id is None


def test_nested_spans_build_tree() -> None:
    t = ex.Tracer(now=_ticker([0, 1, 2, 3, 4]))
    with t.start_span("agent.request") as root:
        with t.start_span("llm.call", model="sonnet"):
            pass
        with t.start_span("tool.invocation", tool_name="search"):
            pass
    root = t.finish_trace()
    assert len(root.children) == 2
    names = [c.name for c in root.children]
    assert names == ["llm.call", "tool.invocation"]
    # Parent linkage.
    assert all(c.parent_span_id == root.span_id for c in root.children)
    # Trace id is shared.
    assert all(c.trace_id == root.trace_id for c in root.children)


def test_exception_marks_span_error_and_propagates() -> None:
    t = ex.Tracer(now=_ticker([0, 1, 2]))
    with pytest.raises(RuntimeError):
        with t.start_span("agent.request"):
            with t.start_span("tool.invocation", tool_name="boom"):
                raise RuntimeError("kaboom")
    root = t.finish_trace()
    # Both spans should be marked error
    assert root.status == "error"
    child = root.children[0]
    assert child.status == "error"
    assert child.attributes["error.type"] == "RuntimeError"
    assert any(e.name == "exception" for e in child.events)


def test_span_attributes_and_events() -> None:
    t = ex.Tracer(now=_ticker([0, 0.5]))
    with t.start_span("llm.call", model="haiku") as s:
        s.set_attribute("input_tokens", 100)
        s.event("first_token", elapsed_ms=200)
    root = t.finish_trace()
    assert root.attributes["model"] == "haiku"
    assert root.attributes["input_tokens"] == 100
    assert root.events[0].name == "first_token"


def test_aggregate_token_usage_sums_only_llm_calls() -> None:
    t = ex.Tracer(now=_ticker([0, 1, 2, 3, 4, 5, 6]))
    with t.start_span("agent.request"):
        with t.start_span("llm.call") as a:
            a.set_attribute("input_tokens", 100)
            a.set_attribute("output_tokens", 50)
            a.set_attribute("cost_usd", 0.001)
        with t.start_span("tool.invocation", tool_name="search"):
            pass
        with t.start_span("llm.call") as b:
            b.set_attribute("input_tokens", 200)
            b.set_attribute("output_tokens", 30)
            b.set_attribute("cache_read_tokens", 80)
            b.set_attribute("cost_usd", 0.002)
    root = t.finish_trace()
    agg = ex.aggregate_token_usage(root)
    assert agg.llm_call_count == 2
    assert agg.input_tokens == 300
    assert agg.output_tokens == 80
    assert agg.cache_read_tokens == 80
    assert agg.cost_usd == pytest.approx(0.003)


def test_find_spans_by_name() -> None:
    t = ex.Tracer(now=_ticker([0, 1, 2, 3]))
    with t.start_span("agent.request"):
        with t.start_span("llm.call"):
            pass
        with t.start_span("llm.call"):
            pass
    root = t.finish_trace()
    assert len(ex.find_spans_by_name(root, "llm.call")) == 2


# --- Tail-based sampling -------------------------------------------------- #


def _trace(*, with_error: bool = False, latency_ms: float = 100.0,
           cost: float = 0.001, attrs: dict | None = None) -> ex.Span:
    t = ex.Tracer(now=_ticker([0.0, latency_ms / 1000.0]))
    if with_error:
        with pytest.raises(RuntimeError):
            with t.start_span("agent.request", **(attrs or {})):
                raise RuntimeError("boom")
    else:
        with t.start_span("agent.request", **(attrs or {})):
            with t.start_span("llm.call") as s:
                s.set_attribute("cost_usd", cost)
    return t.finish_trace()


def test_sampling_keeps_errors() -> None:
    # NB: errors propagate, so build via the helper
    root = _trace(with_error=True)
    policy = ex.SamplingPolicy(random_rate=0.0)
    keep, reason = ex.should_keep_trace(root, policy, random_value=0.99)
    assert keep is True
    assert "error" in reason


def test_sampling_keeps_slow_traces() -> None:
    root = _trace(latency_ms=5000)
    policy = ex.SamplingPolicy(random_rate=0.0, keep_if_latency_ms_over=2000)
    keep, reason = ex.should_keep_trace(root, policy, random_value=0.99)
    assert keep is True
    assert "latency" in reason


def test_sampling_keeps_expensive_traces() -> None:
    root = _trace(cost=1.50)
    policy = ex.SamplingPolicy(random_rate=0.0, keep_if_cost_over=0.50,
                                keep_if_latency_ms_over=None)
    keep, reason = ex.should_keep_trace(root, policy, random_value=0.99)
    assert keep is True
    assert "cost" in reason


def test_sampling_drops_routine_traces() -> None:
    root = _trace(latency_ms=50, cost=0.0001)
    policy = ex.SamplingPolicy(random_rate=0.0, keep_if_latency_ms_over=2000,
                                keep_if_cost_over=0.50)
    keep, reason = ex.should_keep_trace(root, policy, random_value=0.99)
    assert keep is False
    assert reason == "drop"


def test_sampling_random_threshold() -> None:
    root = _trace()
    policy = ex.SamplingPolicy(random_rate=0.01, keep_if_latency_ms_over=2000,
                                keep_if_cost_over=0.50)
    # random_value=0.005 < 0.01 → keep
    keep, reason = ex.should_keep_trace(root, policy, random_value=0.005)
    assert keep is True
    assert reason == "random"
    # random_value=0.5 > 0.01 → drop
    keep, reason = ex.should_keep_trace(root, policy, random_value=0.5)
    assert keep is False


def test_sampling_keeps_by_attribute() -> None:
    root = _trace(attrs={"tenant_id": "VIP"})
    policy = ex.SamplingPolicy(
        random_rate=0.0,
        keep_if_latency_ms_over=None,
        keep_if_cost_over=None,
        keep_if_attribute_equals={"tenant_id": "VIP"},
    )
    keep, reason = ex.should_keep_trace(root, policy, random_value=0.99)
    assert keep is True
    assert "tenant_id" in reason
