"""Tests for the schema + scoring layer (independent of the bank content)."""

from __future__ import annotations

import pytest

from schema import (
    DOMAIN_TARGETS,
    Domain,
    Question,
    VALID_OPTION_KEYS,
    assert_mock_shape,
    validate_question,
)


def _q(
    qid: str = "test-q1",
    domain: Domain = Domain.AGENTIC,
    correct: str = "A",
    options: dict[str, str] | None = None,
    stem: str = "stem?",
    explanation: str = "x" * 50,
    scenario: int | None = None,
    anti_pattern_ref: int | None = None,
) -> Question:
    return Question(
        id=qid,
        domain=domain,
        stem=stem,
        options=options or {"A": "a", "B": "b", "C": "c", "D": "d"},
        correct=correct,
        explanation=explanation,
        scenario=scenario,
        anti_pattern_ref=anti_pattern_ref,
    )


# --- validate_question --------------------------------------------------- #


def test_validate_happy_path() -> None:
    ok, reason = validate_question(_q())
    assert ok and reason is None


def test_validate_rejects_missing_option_key() -> None:
    ok, reason = validate_question(_q(options={"A": "a", "B": "b", "C": "c", "E": "e"}))
    assert not ok
    assert reason == "options_must_be_A_B_C_D"


def test_validate_rejects_empty_option_text() -> None:
    ok, reason = validate_question(_q(options={"A": "a", "B": "  ", "C": "c", "D": "d"}))
    assert not ok
    assert reason == "empty_option_B"


def test_validate_rejects_correct_not_in_keys() -> None:
    ok, reason = validate_question(_q(correct="E"))
    assert not ok
    assert reason == "correct_not_in_keys"


def test_validate_rejects_empty_explanation() -> None:
    ok, reason = validate_question(_q(explanation="  "))
    assert not ok
    assert reason == "empty_explanation"


def test_validate_rejects_scenario_out_of_range() -> None:
    ok, reason = validate_question(_q(scenario=7))
    assert not ok and reason == "scenario_out_of_range"


def test_validate_rejects_anti_pattern_out_of_range() -> None:
    ok, reason = validate_question(_q(anti_pattern_ref=0))
    assert not ok and reason == "anti_pattern_ref_out_of_range"


# --- assert_mock_shape --------------------------------------------------- #


def _balanced_set() -> list[Question]:
    """A 50-question bag exactly hitting DOMAIN_TARGETS."""

    out: list[Question] = []
    n = 0
    for domain, target in DOMAIN_TARGETS.items():
        for _ in range(target):
            n += 1
            out.append(_q(qid=f"s-{n}", domain=domain))
    return out


def test_assert_mock_shape_clean_on_balanced_set() -> None:
    assert assert_mock_shape("t", _balanced_set()) == []


def test_assert_mock_shape_flags_wrong_count() -> None:
    problems = assert_mock_shape("t", _balanced_set()[:-1])
    assert any("expected 50" in p for p in problems)


def test_assert_mock_shape_flags_duplicate_ids() -> None:
    qs = _balanced_set()
    dup = _q(qid=qs[0].id, domain=Domain.CONTEXT)  # same id as first
    qs = qs[:-1] + [dup]
    problems = assert_mock_shape("t", qs)
    assert any("duplicate" in p for p in problems)


def test_assert_mock_shape_flags_domain_imbalance() -> None:
    # Swap a CONTEXT question for an AGENTIC one -> AGENTIC = 14 (out of ±1).
    qs = _balanced_set()
    swapped: list[Question] = []
    swap_done = False
    extra_count = 0
    for q in qs:
        if not swap_done and q.domain == Domain.CONTEXT:
            extra_count += 1
            swapped.append(_q(qid=f"swap-{extra_count}", domain=Domain.AGENTIC))
            # Add another AGENTIC to push it 2 over.
            extra_count += 1
            swapped.append(_q(qid=f"swap-{extra_count}", domain=Domain.AGENTIC))
            swap_done = True
        else:
            swapped.append(q)
    # Trim back to 50 if we grew.
    swapped = swapped[:50]
    problems = assert_mock_shape("t", swapped)
    assert any("AGENTIC" in p for p in problems) or any("CONTEXT" in p for p in problems)


# --- Domain enum & constants --------------------------------------------- #


def test_domain_targets_sum_to_50() -> None:
    assert sum(DOMAIN_TARGETS.values()) == 50


def test_valid_option_keys_are_abcd() -> None:
    assert VALID_OPTION_KEYS == ("A", "B", "C", "D")
