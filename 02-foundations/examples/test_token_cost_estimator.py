"""Tests for example 02 — token & cost estimator."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

est = importlib.import_module("02_token_cost_estimator")  # type: ignore[assignment]


def test_haiku_is_cheaper_than_sonnet_for_the_same_workload() -> None:
    w = est.Workload(
        name="test",
        calls_per_month=1000,
        avg_input_chars=4000,
        avg_output_chars=400,
    )
    costs = est.compare_models(w)
    assert costs["claude-haiku-4"] < costs["claude-sonnet-4-5"] < costs["claude-opus-4"]


def test_monthly_cost_scales_linearly_with_call_count() -> None:
    w_small = est.Workload(name="s", calls_per_month=100, avg_input_chars=4000, avg_output_chars=400)
    w_big = est.Workload(name="b", calls_per_month=10_000, avg_input_chars=4000, avg_output_chars=400)
    assert (
        est.monthly_cost(w_big, "claude-sonnet-4-5")
        == 100 * est.monthly_cost(w_small, "claude-sonnet-4-5")
    )


def test_token_counts_use_4_chars_per_token_heuristic() -> None:
    w = est.Workload(name="x", calls_per_month=1, avg_input_chars=4000, avg_output_chars=400)
    assert w.input_tokens == 1000
    assert w.output_tokens == 100
