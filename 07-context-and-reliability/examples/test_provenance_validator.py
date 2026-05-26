"""Tests for example 05 — provenance validator."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

ex = importlib.import_module("05_provenance_validator")


# --- Quote validation ------------------------------------------------------ #


def test_quote_exact_match() -> None:
    assert ex.validate_supporting_quote(
        "Total revenue in the third quarter was $4.2 billion.",
        "Foo bar. Total revenue in the third quarter was $4.2 billion. Baz.",
    )


def test_quote_case_and_whitespace_insensitive() -> None:
    assert ex.validate_supporting_quote(
        "TOTAL  REVENUE was $4.2 billion",
        "Earlier: total revenue was $4.2 billion in Q3.",
    )


def test_quote_not_in_source() -> None:
    assert not ex.validate_supporting_quote(
        "Acme acquired Beta Corp",
        "Some unrelated text about quarterly earnings.",
    )


def test_quote_fuzzy_near_match() -> None:
    # Slight wording difference; should still match at a lenient threshold.
    assert ex.validate_supporting_quote(
        "Revenue rose 12 percent year over year",
        "Earlier note: revenue rose 12 percent year over year in the quarter.",
        min_similarity=0.7,
    )


# --- Numeric disagreement -------------------------------------------------- #


def test_quotes_disagree_on_numbers() -> None:
    assert ex.quotes_disagree([
        "Operating margin was 22%",
        "Operating margin was 21%",
    ])


def test_quotes_agree_on_numbers() -> None:
    assert not ex.quotes_disagree([
        "Operating margin was 22%",
        "Operating margin: 22% in Q3",
    ])


def test_quotes_disagree_requires_two() -> None:
    assert not ex.quotes_disagree(["only one quote with 22%"])


# --- Classification -------------------------------------------------------- #


def _sources():
    return [
        ex.Source(
            id="s1",
            title="Acme 10-Q",
            text="Total revenue in the third quarter was $4.2 billion. Operating margin was 22%.",
        ),
        ex.Source(
            id="s2",
            title="Reuters",
            text="Acme reported $4.2 billion in Q3 revenue. Operating margin was 22%.",
        ),
        ex.Source(
            id="s3",
            title="MarketWatch",
            text="Acme: Q3 revenue $4.2B; operating margin 21%.",
        ),
    ]


def test_classify_well_established_with_two_supports() -> None:
    claim = ex.ClaimInput(
        text="Acme Q3 revenue was $4.2B",
        supports=[
            ex.SupportRef("s1", "Total revenue in the third quarter was $4.2 billion."),
            ex.SupportRef("s2", "Acme reported $4.2 billion in Q3 revenue."),
        ],
    )
    src_map = {s.id: s for s in _sources()}
    v = ex.classify_claim(claim, src_map)
    assert v.status == "well_established"
    assert sorted(v.valid_sources) == ["s1", "s2"]
    assert v.invalid_sources == []


def test_classify_contested_when_numbers_disagree() -> None:
    claim = ex.ClaimInput(
        text="Acme operating margin in Q3",
        supports=[
            ex.SupportRef("s1", "Operating margin was 22%"),
            ex.SupportRef("s3", "operating margin 21%"),
        ],
    )
    src_map = {s.id: s for s in _sources()}
    v = ex.classify_claim(claim, src_map)
    assert v.status == "contested"
    assert "21" in v.reason or "22" in v.reason


def test_classify_model_inference_when_no_quote_matches() -> None:
    claim = ex.ClaimInput(
        text="Acme is preparing for an acquisition",
        supports=[ex.SupportRef("s1", "is preparing for an acquisition")],
    )
    src_map = {s.id: s for s in _sources()}
    v = ex.classify_claim(claim, src_map)
    assert v.status == "model_inference"
    assert v.valid_sources == []
    assert "s1" in v.invalid_sources


def test_classify_unknown_source_marked_invalid() -> None:
    claim = ex.ClaimInput(
        text="Some claim",
        supports=[ex.SupportRef("s-fake", "anything")],
    )
    src_map = {s.id: s for s in _sources()}
    v = ex.classify_claim(claim, src_map)
    assert "s-fake" in v.invalid_sources
    assert v.status == "model_inference"


def test_classify_single_source_treated_as_weak() -> None:
    claim = ex.ClaimInput(
        text="Acme Q3 revenue was $4.2B",
        supports=[ex.SupportRef("s1", "Total revenue in the third quarter was $4.2 billion.")],
    )
    src_map = {s.id: s for s in _sources()}
    v = ex.classify_claim(claim, src_map)
    assert v.status == "model_inference"
    assert v.valid_sources == ["s1"]
    assert "one source" in v.reason


# --- End-to-end ------------------------------------------------------------ #


def test_validate_answer_aggregates_report() -> None:
    sources = _sources()
    claims = [
        ex.ClaimInput(
            text="Q3 revenue was $4.2B",
            supports=[
                ex.SupportRef("s1", "Total revenue in the third quarter was $4.2 billion."),
                ex.SupportRef("s2", "Acme reported $4.2 billion in Q3 revenue."),
            ],
        ),
        ex.ClaimInput(
            text="Operating margin",
            supports=[
                ex.SupportRef("s1", "Operating margin was 22%"),
                ex.SupportRef("s3", "operating margin 21%"),
            ],
        ),
        ex.ClaimInput(
            text="Preparing for acquisition",
            supports=[ex.SupportRef("s1", "is preparing for an acquisition")],
        ),
        ex.ClaimInput(
            text="Bogus citation",
            supports=[ex.SupportRef("s-not-here", "whatever")],
        ),
    ]
    report = ex.validate_answer(claims, sources)
    statuses = [c.status for c in report.claims]
    assert statuses == [
        "well_established",
        "contested",
        "model_inference",
        "model_inference",
    ]
    assert len(report.contested_claims) == 1
    assert len(report.unsupported_claims) == 2
    assert report.invalid_citation_count >= 2  # bogus + the inference's fake quote
