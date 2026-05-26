"""Example 01 — Explicit-criteria grader (Lesson 2.2).

We don't actually need a model to teach this; the lesson is about
turning *adjectives* into *measurable criteria*. So this example is
a pure-Python grader that returns a structured score for any output
against a documented contract.

In production, you'd use this grader as part of an evaluation harness
(Module 07). It's also a useful "guardrail" — run the grader *after*
the LLM call and reject any output that fails hard criteria.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable


@dataclass(frozen=True)
class CriterionResult:
    name: str
    passed: bool
    detail: str = ""


@dataclass(frozen=True)
class Criterion:
    """A named, gradable property of model output.

    `check(text) -> (passed, detail)`. We use a callable here so each
    criterion can encode arbitrary logic (regex, length, JSON parse, etc.)
    while keeping the *list of criteria* declarative.
    """

    name: str
    check: Callable[[str], tuple[bool, str]]

    def __call__(self, text: str) -> CriterionResult:
        passed, detail = self.check(text)
        return CriterionResult(name=self.name, passed=passed, detail=detail)


# --------------------------------------------------------------------------- #
# Reusable criterion factories.                                                #
# --------------------------------------------------------------------------- #


def word_count_between(lo: int, hi: int) -> Criterion:
    def check(text: str) -> tuple[bool, str]:
        n = len(text.split())
        return lo <= n <= hi, f"{n} words (allowed {lo}-{hi})"

    return Criterion(name=f"word_count_{lo}_{hi}", check=check)


def exactly_n_bullets(n: int, marker: str = "-") -> Criterion:
    def check(text: str) -> tuple[bool, str]:
        bullets = [ln for ln in text.splitlines() if ln.lstrip().startswith(marker)]
        return len(bullets) == n, f"{len(bullets)} bullets (expected {n})"

    return Criterion(name=f"exactly_{n}_bullets", check=check)


def no_emoji() -> Criterion:
    pattern = re.compile(r"[\U00010000-\U0010ffff]")

    def check(text: str) -> tuple[bool, str]:
        hit = pattern.search(text)
        return (hit is None), ("found emoji" if hit else "none")

    return Criterion(name="no_emoji", check=check)


def no_first_person() -> Criterion:
    pattern = re.compile(r"\b(I|me|my|we|our|us)\b", re.IGNORECASE)

    def check(text: str) -> tuple[bool, str]:
        m = pattern.search(text)
        return (m is None), (f"found {m.group(0)!r}" if m else "none")

    return Criterion(name="no_first_person", check=check)


def must_contain(substring: str) -> Criterion:
    def check(text: str) -> tuple[bool, str]:
        return (substring in text), (f"contains {substring!r}" if substring in text else f"missing {substring!r}")

    return Criterion(name=f"contains_{substring}", check=check)


# --------------------------------------------------------------------------- #
# Grader runner.                                                               #
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class GradeReport:
    results: list[CriterionResult] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return all(r.passed for r in self.results)

    @property
    def score(self) -> float:
        """Fraction of criteria passed (0..1)."""
        if not self.results:
            return 1.0
        return sum(r.passed for r in self.results) / len(self.results)

    def failures(self) -> list[CriterionResult]:
        return [r for r in self.results if not r.passed]


def grade(text: str, criteria: list[Criterion]) -> GradeReport:
    return GradeReport(results=[c(text) for c in criteria])


# --------------------------------------------------------------------------- #
# Example: the earnings-summary contract from Lesson 2.2.                      #
# --------------------------------------------------------------------------- #


EARNINGS_SUMMARY_CRITERIA: list[Criterion] = [
    word_count_between(80, 150),
    exactly_n_bullets(3),
    no_emoji(),
    no_first_person(),
]


def main() -> None:
    vague_output = "We had a great quarter! 🎉 Revenue up. Risks include stuff. I think we're good."
    explicit_output = (
        "Revenue rose 12% year-over-year, driven by enterprise renewals.\n"
        "Three risk factors stand out from Section 1A of the 10-K filed today:\n"
        "- Supply-chain exposure to a single Asian semiconductor vendor.\n"
        "- Pending litigation in the EU over data-residency obligations.\n"
        "- Customer concentration: top three accounts contributed 41% of revenue.\n"
        "Forward guidance reaffirmed prior outlook of 8 to 10 percent growth for the year. "
        "No emoji, no first person; figure prefixed by section reference."
    )

    print("--- vague output ---")
    r = grade(vague_output, EARNINGS_SUMMARY_CRITERIA)
    print(f"score = {r.score:.0%}")
    for cr in r.results:
        print(f"  [{'PASS' if cr.passed else 'FAIL'}] {cr.name}: {cr.detail}")

    print("\n--- explicit output ---")
    r = grade(explicit_output, EARNINGS_SUMMARY_CRITERIA)
    print(f"score = {r.score:.0%}")
    for cr in r.results:
        print(f"  [{'PASS' if cr.passed else 'FAIL'}] {cr.name}: {cr.detail}")


if __name__ == "__main__":
    main()
