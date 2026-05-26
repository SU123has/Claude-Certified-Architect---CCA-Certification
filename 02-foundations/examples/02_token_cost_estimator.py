"""Example 02 — Token & cost estimator (Lesson 1.2).

A small CLI-style tool that estimates per-call and monthly cost across
Opus / Sonnet / Haiku given a workload description. We use it on Lesson
1.2's opening scenario (1M PDFs/month).

This module has no LLM calls — it's pure cost arithmetic. Why? Because
you'll often run capacity planning *before* you have a working prompt.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from lib.anthropic_client import PRICING, approx_count_tokens, estimate_cost_usd


@dataclass(frozen=True)
class Workload:
    name: str
    calls_per_month: int
    avg_input_chars: int
    avg_output_chars: int

    @property
    def input_tokens(self) -> int:
        return approx_count_tokens("x" * self.avg_input_chars)

    @property
    def output_tokens(self) -> int:
        return approx_count_tokens("x" * self.avg_output_chars)


def monthly_cost(workload: Workload, model: str) -> float:
    """Estimated total USD/month for `workload` on `model`."""
    per_call = estimate_cost_usd(model, workload.input_tokens, workload.output_tokens)
    return per_call * workload.calls_per_month


def compare_models(workload: Workload, models: Iterable[str] | None = None) -> dict[str, float]:
    """Return {model_name: monthly_cost_usd} for the given models."""
    if models is None:
        models = list(PRICING.keys())
    return {m: monthly_cost(workload, m) for m in models}


def main() -> None:
    # Lesson 1.2's opening scenario:
    #   1,000,000 PDFs/month, ~5,000 words in (~28,000 chars), ~200 words out (~1,200 chars)
    workload = Workload(
        name="1M PDF summaries / month",
        calls_per_month=1_000_000,
        avg_input_chars=28_000,
        avg_output_chars=1_200,
    )
    costs = compare_models(workload)

    print(f"Workload : {workload.name}")
    print(f"~input   : {workload.input_tokens:,} tokens/call")
    print(f"~output  : {workload.output_tokens:,} tokens/call")
    print()
    print(f"{'Model':<22} {'Monthly USD':>14}")
    print("-" * 38)
    for model, total in sorted(costs.items(), key=lambda kv: kv[1]):
        print(f"{model:<22} ${total:>12,.2f}")


if __name__ == "__main__":
    main()
