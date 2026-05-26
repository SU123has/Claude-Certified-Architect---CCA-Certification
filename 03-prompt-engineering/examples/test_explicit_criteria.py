"""Tests for example 01 — explicit-criteria grader."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

ec = importlib.import_module("01_explicit_criteria")  # type: ignore[assignment]


def test_word_count_passes_in_range() -> None:
    c = ec.word_count_between(3, 5)
    assert c("one two three four").passed
    assert not c("only two").passed
    assert not c("one two three four five six").passed


def test_exactly_n_bullets_counts_only_lines_starting_with_dash() -> None:
    c = ec.exactly_n_bullets(3)
    text = "intro\n- a\n- b\nnot a bullet -\n- c\n"
    assert c(text).passed
    assert not ec.exactly_n_bullets(2)(text).passed


def test_no_emoji_fails_on_emoji() -> None:
    assert ec.no_emoji()("clean text").passed
    assert not ec.no_emoji()("woo 🎉 done").passed


def test_no_first_person_fails_on_i_we_our() -> None:
    fp = ec.no_first_person()
    assert fp("The report shows growth.").passed
    assert not fp("I think the report shows growth.").passed
    assert not fp("Our revenue grew.").passed


def test_grade_aggregates_and_reports_score() -> None:
    out = (
        "Revenue rose twelve percent year over year driven by enterprise renewals.\n"
        "Three risk factors stand out from Section 1A of the 10-K filed today:\n"
        "- Supply-chain exposure to a single Asian semiconductor vendor.\n"
        "- Pending litigation in the EU over data-residency obligations.\n"
        "- Customer concentration: top three accounts contributed forty one percent of revenue.\n"
        "Forward guidance reaffirmed prior outlook of eight to ten percent growth for the year. "
        "No emoji and no first person are used in this summary block."
    )
    report = ec.grade(out, ec.EARNINGS_SUMMARY_CRITERIA)
    assert report.passed, [(r.name, r.detail) for r in report.failures()]
    assert report.score == 1.0


def test_grade_failures_lists_only_failed() -> None:
    bad = "Yay! 🎉 I think it was great."
    report = ec.grade(bad, ec.EARNINGS_SUMMARY_CRITERIA)
    assert not report.passed
    failed_names = {r.name for r in report.failures()}
    assert "no_emoji" in failed_names
    assert "no_first_person" in failed_names
