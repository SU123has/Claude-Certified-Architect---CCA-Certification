"""Tests for the prompt-caching simulator (Lesson 1.2 §6 example).

These assert on the *mechanics* the exam tests:

- 4-block max on ``cache_control`` markers
- prefix invariance (byte-equal key, miss otherwise)
- write multiplier 1.25× / read multiplier 0.1×
- break-even at ~2 hits
- caching loses when prefix never repeats (single-shot workload)
"""

from __future__ import annotations

import importlib

import pytest


cache = importlib.import_module("examples.04_prompt_caching")


def _block(text: str, *, cache_control: bool = False) -> "cache.Block":
    return cache.Block(text=text, cache_control=cache_control)


# --------------------------------------------------------------------------- #
# Validation                                                                   #
# --------------------------------------------------------------------------- #


def test_more_than_four_cache_blocks_rejected() -> None:
    blocks = tuple(_block("x" * 5_000, cache_control=True) for _ in range(5))
    req = cache.Request(blocks=blocks)
    with pytest.raises(cache.CacheConfigError):
        cache.validate(req)


def test_prefix_below_min_size_rejected() -> None:
    # 200 chars ≈ 50 tokens, far below the 1024-token minimum.
    req = cache.Request(blocks=(_block("tiny", cache_control=True), _block("user q")))
    with pytest.raises(cache.CacheConfigError):
        cache.validate(req)


# --------------------------------------------------------------------------- #
# Hit / miss arithmetic                                                        #
# --------------------------------------------------------------------------- #


def test_first_call_is_a_write_subsequent_calls_are_reads() -> None:
    big = _block("POLICY " * 10_000, cache_control=True)
    requests = [
        cache.Request(blocks=(big, _block(f"q{i}")))
        for i in range(5)
    ]
    per, totals = cache.simulate(requests)
    assert totals.writes == 1, "only the first call writes; the rest hit"
    assert totals.hits == 4
    # The write itself shows up as cached_write_tokens, NOT uncached.
    assert per[0].cached_write_tokens > 0
    for s in per[1:]:
        assert s.cached_read_tokens > 0
        assert s.cached_write_tokens == 0


def test_prefix_change_invalidates_cache() -> None:
    """Add a single character to the prefix → fresh write, no hits."""
    a = _block("POLICY " * 10_000, cache_control=True)
    b = _block("POLICY " * 10_000 + "!", cache_control=True)  # 1-char diff
    per, totals = cache.simulate([
        cache.Request(blocks=(a, _block("q"))),
        cache.Request(blocks=(b, _block("q"))),
    ])
    assert totals.writes == 2
    assert totals.hits == 0


def test_no_cache_marker_charges_full_rate() -> None:
    big_text = "POLICY " * 10_000
    per, totals = cache.simulate([
        cache.Request(blocks=(_block(big_text), _block("q1"))),
        cache.Request(blocks=(_block(big_text), _block("q2"))),
    ])
    assert totals.writes == 0
    assert totals.hits == 0
    assert totals.cached_read_tokens == 0
    # Both prefix copies billed at full rate.
    assert totals.uncached_input_tokens > 2 * 10_000


# --------------------------------------------------------------------------- #
# Cost math                                                                    #
# --------------------------------------------------------------------------- #


def test_cache_wins_above_breakeven_loses_below() -> None:
    big = _block("POLICY " * 10_000, cache_control=True)
    n_hot = 100
    cached_reqs = [cache.Request(blocks=(big, _block(f"q{i}"))) for i in range(n_hot)]
    uncached_reqs = [
        cache.Request(blocks=(_block("POLICY " * 10_000), _block(f"q{i}")))
        for i in range(n_hot)
    ]
    _, t_cached = cache.simulate(cached_reqs)
    _, t_uncached = cache.simulate(uncached_reqs)
    assert t_cached.cost_units < t_uncached.cost_units, "cache should win on hot workload"

    # Single-shot workload: every prefix is unique → caching loses.
    one_shot = [
        cache.Request(blocks=(
            _block(f"PREFIX-{i}-" + "x" * 50_000, cache_control=True),
            _block("q"),
        ))
        for i in range(20)
    ]
    one_shot_uncached = [
        cache.Request(blocks=(
            _block(f"PREFIX-{i}-" + "x" * 50_000),
            _block("q"),
        ))
        for i in range(20)
    ]
    _, t_oneshot_c = cache.simulate(one_shot)
    _, t_oneshot_u = cache.simulate(one_shot_uncached)
    assert t_oneshot_c.cost_units > t_oneshot_u.cost_units, (
        "single-shot workload pays the write multiplier with no hits to amortise it"
    )


def test_breakeven_is_approximately_one_point_four_hits() -> None:
    """The published math: W=1.25, R=0.1 → break-even ≈ 1.39 hits."""
    n = cache.break_even_hits(prefix_tokens=10_000)
    assert 1.3 < n < 1.5
