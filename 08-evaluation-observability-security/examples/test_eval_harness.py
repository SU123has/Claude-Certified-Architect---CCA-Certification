"""Tests for example 01 — eval harness."""

from __future__ import annotations

import importlib
import math
import sys
from pathlib import Path

import pytest

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

ex = importlib.import_module("01_eval_harness")

from lib.anthropic_client import FakeClaudeClient  # noqa: E402


# --- Runner & aggregation -------------------------------------------------- #


def test_run_eval_calls_predictor_and_scorer() -> None:
    dataset = [
        ex.GoldenExample("g1", {"q": "what is 2+2?"}, "4"),
        ex.GoldenExample("g2", {"q": "what is 1+1?"}, "2"),
    ]
    results = ex.run_eval(
        dataset,
        predictor=lambda inp: "4" if "2+2" in inp["q"] else "wrong",
        scorer=ex.exact_match,
    )
    assert [r.passed for r in results] == [True, False]
    summary = ex.summarize(results)
    assert summary.n == 2
    assert summary.pass_count == 1
    assert summary.pass_rate == 0.5


def test_summary_by_slice() -> None:
    dataset = [
        ex.GoldenExample("a", {"x": 1}, 1, slice="easy"),
        ex.GoldenExample("b", {"x": 2}, 2, slice="easy"),
        ex.GoldenExample("c", {"x": 99}, 3, slice="hard"),
    ]
    results = ex.run_eval(dataset, lambda i: i["x"], ex.exact_match)
    summary = ex.summarize(results)
    assert sorted(summary.by_slice.keys()) == ["easy", "hard"]
    assert summary.by_slice["easy"].pass_rate == 1.0
    assert summary.by_slice["hard"].pass_rate == 0.0


# --- Deterministic scorers ------------------------------------------------- #


def test_exact_match() -> None:
    assert ex.exact_match("foo", "foo").passed is True
    assert ex.exact_match("foo", "FOO").passed is False


def test_contains_all_partial_credit() -> None:
    out = ex.contains_all("Acme acquired Beta in Q3 for $4.2B", ["Acme", "Beta", "Q3"])
    assert out.passed is True
    assert out.score == 1.0

    out = ex.contains_all("Acme acquired someone", ["Acme", "Beta", "Q3"])
    assert out.passed is False
    assert 0.0 < out.score < 1.0
    assert "Beta" in out.rationale


# --- LLM-as-judge ---------------------------------------------------------- #


def test_llm_judge_structured_call() -> None:
    client = FakeClaudeClient(
        script=[ex.make_judge_response(faithfulness=4, completeness=3, tone=5, verdict="pass")]
    )
    v = ex.llm_judge(
        client=client,
        judge_model="claude-sonnet-4-5",
        rubric_system="be strict",
        question="why is sky blue?",
        candidate="Rayleigh scattering.",
    )
    assert v.faithfulness == 4
    assert v.completeness == 3
    assert v.verdict == "pass"
    assert abs(v.mean_score - 4.0) < 1e-9


def test_llm_judge_raises_when_not_tool_use() -> None:
    from lib.anthropic_client import ScriptedResponse
    client = FakeClaudeClient(script=[ScriptedResponse(text="I refuse")])
    with pytest.raises(RuntimeError):
        ex.llm_judge(
            client=client,
            judge_model="x",
            rubric_system="s",
            question="q",
            candidate="c",
        )


# --- Cohen's kappa --------------------------------------------------------- #


def test_kappa_perfect_agreement() -> None:
    assert ex.cohens_kappa(["a", "b", "a", "b"], ["a", "b", "a", "b"]) == 1.0


def test_kappa_no_better_than_chance() -> None:
    # 50/50 random matching, equal marginals.
    a = ["pass"] * 50 + ["fail"] * 50
    b = ["pass"] * 25 + ["fail"] * 25 + ["pass"] * 25 + ["fail"] * 25
    k = ex.cohens_kappa(a, b)
    assert abs(k) < 0.1


def test_kappa_substantial_threshold() -> None:
    a = ["pass"] * 80 + ["fail"] * 20
    b = ["pass"] * 75 + ["fail"] * 5 + ["pass"] * 5 + ["fail"] * 15
    k = ex.cohens_kappa(a, b)
    assert k > 0.4
    assert ex.kappa_quality(k) in {"moderate", "substantial"}


def test_kappa_quality_buckets() -> None:
    assert ex.kappa_quality(0.1) == "slight"
    assert ex.kappa_quality(0.3) == "fair"
    assert ex.kappa_quality(0.5) == "moderate"
    assert ex.kappa_quality(0.7) == "substantial"
    assert ex.kappa_quality(0.9) == "almost_perfect"


def test_kappa_rejects_mismatched_lengths() -> None:
    with pytest.raises(ValueError):
        ex.cohens_kappa(["a"], ["a", "b"])


# --- McNemar --------------------------------------------------------------- #


def test_mcnemar_no_disagreements_is_tie() -> None:
    r = ex.mcnemar_paired([True, True, False], [True, True, False])
    assert r.b == 0 and r.c == 0
    assert r.direction == "tie"
    assert not r.significant_at_05


def test_mcnemar_small_sample_not_significant() -> None:
    # 3 disagreements, all in v2's favor → tiny n → not significant.
    v1 = [True, False, False, True, True]
    v2 = [False, True, False, True, True]
    r = ex.mcnemar_paired(v1, v2)
    assert r.b == 1
    assert r.c == 1
    # b+c=2 → chi² (with continuity correction) = (|0|-1)^2/2 = 0.5
    assert r.chi_square < 3.84
    assert not r.significant_at_05


def test_mcnemar_large_difference_significant() -> None:
    # 30 disagreements heavily favoring v2: b=2, c=28 → chi² ≈ (28-2-1)^2/30 ≈ 21.6
    v1 = [True] * 2 + [False] * 28 + [True] * 70
    v2 = [False] * 2 + [True] * 28 + [True] * 70
    r = ex.mcnemar_paired(v1, v2)
    assert r.b == 2
    assert r.c == 28
    assert r.chi_square > 3.84
    assert r.significant_at_05
    assert r.direction == "v2_better"


def test_mcnemar_rejects_mismatched_lengths() -> None:
    with pytest.raises(ValueError):
        ex.mcnemar_paired([True], [True, False])
