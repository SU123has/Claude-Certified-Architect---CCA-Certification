"""Tests for example 04 — cost router & latency model."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

ex = importlib.import_module("04_cost_router")


# --- Model router --------------------------------------------------------- #


def _router() -> ex.ModelRouter:
    return ex.ModelRouter(
        accuracy={
            ("classify", "claude-haiku-4"): 0.94,
            ("classify", "claude-sonnet-4-5"): 0.96,
            ("classify", "claude-opus-4"): 0.97,
            ("synthesize", "claude-haiku-4"): 0.78,
            ("synthesize", "claude-sonnet-4-5"): 0.91,
            ("synthesize", "claude-opus-4"): 0.94,
        },
        avg_input_tokens={"classify": 800, "synthesize": 4000},
        avg_output_tokens={"classify": 50, "synthesize": 500},
    )


def test_router_picks_cheapest_meeting_threshold() -> None:
    r = _router().route("classify", min_accuracy=0.90)
    assert r.chosen_model == "claude-haiku-4"
    assert r.expected_accuracy >= 0.90


def test_router_picks_sonnet_when_haiku_too_weak() -> None:
    r = _router().route("synthesize", min_accuracy=0.90)
    assert r.chosen_model == "claude-sonnet-4-5"


def test_router_picks_opus_when_only_opus_qualifies() -> None:
    r = _router().route("synthesize", min_accuracy=0.93)
    assert r.chosen_model == "claude-opus-4"


def test_router_falls_back_when_threshold_unreachable() -> None:
    r = _router().route("synthesize", min_accuracy=0.999)
    assert r.chosen_model == "claude-opus-4"
    assert "no model meets" in r.reason


def test_router_raises_on_unknown_task() -> None:
    with pytest.raises(ValueError):
        _router().route("compile_kernel", min_accuracy=0.9)


def test_router_expected_cost_ordering() -> None:
    rtr = _router()
    haiku = rtr.route("classify", min_accuracy=0.0)   # cheapest
    sonnet = rtr.route("synthesize", min_accuracy=0.85)
    # haiku for classify should be cheaper per kcalls than sonnet for synth
    assert haiku.expected_cost_per_kcalls < sonnet.expected_cost_per_kcalls


# --- Prompt cache --------------------------------------------------------- #


def test_cache_first_call_pays_write_premium() -> None:
    c = ex.PromptCache(ttl_seconds=300)
    stats = c.call(
        model="claude-sonnet-4-5",
        prefix_key="agent_v1_system",
        prefix_tokens=2000,
        new_input_tokens=200,
        output_tokens=100,
        now=1000.0,
    )
    assert stats.cache_read_tokens == 0
    assert stats.cache_write_tokens == 2000
    assert stats.cost_usd > 0


def test_cache_second_call_hits_and_costs_less() -> None:
    c = ex.PromptCache(ttl_seconds=300)
    first = c.call(
        model="claude-sonnet-4-5",
        prefix_key="k",
        prefix_tokens=2000,
        new_input_tokens=200,
        output_tokens=100,
        now=1000.0,
    )
    second = c.call(
        model="claude-sonnet-4-5",
        prefix_key="k",
        prefix_tokens=2000,
        new_input_tokens=200,
        output_tokens=100,
        now=1010.0,
    )
    assert second.cache_read_tokens == 2000
    assert second.cache_write_tokens == 0
    assert second.cost_usd < first.cost_usd


def test_cache_expires_after_ttl() -> None:
    c = ex.PromptCache(ttl_seconds=60)
    c.call(model="claude-sonnet-4-5", prefix_key="k", prefix_tokens=1000,
           new_input_tokens=100, output_tokens=50, now=0.0)
    later = c.call(model="claude-sonnet-4-5", prefix_key="k", prefix_tokens=1000,
                    new_input_tokens=100, output_tokens=50, now=120.0)
    # TTL exceeded → another write, not a read
    assert later.cache_read_tokens == 0
    assert later.cache_write_tokens == 1000


def test_cache_no_prefix_acts_as_normal_call() -> None:
    c = ex.PromptCache()
    stats = c.call(model="claude-haiku-4", prefix_key=None, prefix_tokens=0,
                    new_input_tokens=500, output_tokens=100, now=0.0)
    assert stats.cache_read_tokens == 0
    assert stats.cache_write_tokens == 0
    assert stats.cost_usd > 0


# --- Little's Law -------------------------------------------------------- #


def test_littles_law_stable_system() -> None:
    r = ex.littles_law_capacity(arrival_rate_per_sec=5.0,
                                 avg_latency_sec=2.0,
                                 concurrency_limit=20)
    assert r.expected_in_flight == pytest.approx(10.0)
    assert r.utilization == pytest.approx(0.5)
    assert r.stable
    assert r.headroom_pct == pytest.approx(50.0)


def test_littles_law_at_capacity_is_unstable() -> None:
    r = ex.littles_law_capacity(arrival_rate_per_sec=10.0,
                                 avg_latency_sec=2.0,
                                 concurrency_limit=15)
    # L = 20 > 15 ⇒ unstable
    assert r.expected_in_flight == pytest.approx(20.0)
    assert r.utilization > 1.0
    assert not r.stable
    assert r.headroom_pct == 0.0


def test_littles_law_rejects_bad_inputs() -> None:
    with pytest.raises(ValueError):
        ex.littles_law_capacity(arrival_rate_per_sec=-1, avg_latency_sec=1,
                                 concurrency_limit=10)
    with pytest.raises(ValueError):
        ex.littles_law_capacity(arrival_rate_per_sec=1, avg_latency_sec=1,
                                 concurrency_limit=0)


def test_required_concurrency_ceiling() -> None:
    # λ=5, W=2 ⇒ L=10. Target utilization 0.5 ⇒ need 20.
    n = ex.required_concurrency(arrival_rate_per_sec=5, avg_latency_sec=2,
                                 target_utilization=0.5)
    assert n == 20


def test_required_concurrency_rounds_up() -> None:
    # L=10, target 0.7 ⇒ raw = 10/0.7 ≈ 14.29 ⇒ 15
    n = ex.required_concurrency(arrival_rate_per_sec=5, avg_latency_sec=2,
                                 target_utilization=0.7)
    assert n == 15


def test_required_concurrency_minimum_one() -> None:
    n = ex.required_concurrency(arrival_rate_per_sec=0.001,
                                 avg_latency_sec=0.001,
                                 target_utilization=0.5)
    assert n >= 1
