"""Tests for the mock-exam question bank.

These tests are the source of truth for what 'a valid mock' means.  The bank
must import cleanly, every Question must pass structural validation, the
domain mix must match the published exam weights, and answer letters must be
balanced enough that pattern-gaming is impossible.
"""

from __future__ import annotations

from collections import Counter

import pytest

import bank
from schema import (
    DOMAIN_TARGETS,
    DOMAIN_TOLERANCE,
    Domain,
    VALID_OPTION_KEYS,
    assert_mock_shape,
    validate_question,
)


ALL_MOCKS = (("mock-1", bank.MOCK_1), ("mock-2", bank.MOCK_2), ("mock-3", bank.MOCK_3))


# --- Structural invariants ------------------------------------------------- #


@pytest.mark.parametrize("name,questions", ALL_MOCKS)
def test_mock_passes_shape_check(name: str, questions) -> None:
    problems = assert_mock_shape(name, questions)
    assert problems == [], "\n".join(problems)


@pytest.mark.parametrize("name,questions", ALL_MOCKS)
def test_mock_has_exactly_50_questions(name: str, questions) -> None:
    assert len(questions) == 50, f"{name}: got {len(questions)}"


@pytest.mark.parametrize("name,questions", ALL_MOCKS)
def test_mock_domain_distribution_matches_weights(name: str, questions) -> None:
    counts: dict[Domain, int] = {d: 0 for d in Domain}
    for q in questions:
        counts[q.domain] += 1
    for d, target in DOMAIN_TARGETS.items():
        got = counts[d]
        assert abs(got - target) <= DOMAIN_TOLERANCE, (
            f"{name}: D{d.value} {d.name} got {got}, target {target}±{DOMAIN_TOLERANCE}"
        )


# --- Global invariants across all 150 -------------------------------------- #


def test_global_id_uniqueness() -> None:
    ids = [q.id for q in bank.ALL_QUESTIONS]
    dups = [qid for qid, n in Counter(ids).items() if n > 1]
    assert dups == [], f"duplicate question ids: {dups}"


def test_global_stem_uniqueness() -> None:
    stems = [q.stem.strip() for q in bank.ALL_QUESTIONS]
    dups = [s for s, n in Counter(stems).items() if n > 1]
    assert dups == [], f"duplicate stems (first 80 chars): {[s[:80] for s in dups]}"


def test_all_questions_are_structurally_valid() -> None:
    bad: list[str] = []
    for q in bank.ALL_QUESTIONS:
        ok, reason = validate_question(q)
        if not ok:
            bad.append(f"{q.id}: {reason}")
    assert not bad, "\n".join(bad)


def test_total_question_count_is_150() -> None:
    assert len(bank.ALL_QUESTIONS) == 150


def test_correct_letter_distribution_is_balanced() -> None:
    """Guards against trivially pattern-gaming the exam by always picking C."""

    counts = Counter(q.correct for q in bank.ALL_QUESTIONS)
    for key in VALID_OPTION_KEYS:
        n = counts.get(key, 0)
        assert 30 <= n <= 45, f"answer letter {key} appeared {n} times (need 30–45)"


def test_explanations_are_substantive() -> None:
    short = [q.id for q in bank.ALL_QUESTIONS if len(q.explanation.strip()) < 40]
    assert not short, f"explanations too short on: {short}"


def test_anti_pattern_refs_in_range() -> None:
    bad = [
        q.id
        for q in bank.ALL_QUESTIONS
        if q.anti_pattern_ref is not None and not (1 <= q.anti_pattern_ref <= 18)
    ]
    assert not bad, f"anti_pattern_ref out of range on: {bad}"


def test_scenario_refs_in_range() -> None:
    bad = [
        q.id
        for q in bank.ALL_QUESTIONS
        if q.scenario is not None and not (1 <= q.scenario <= 6)
    ]
    assert not bad, f"scenario out of range on: {bad}"


def test_every_anti_pattern_is_referenced_at_least_once() -> None:
    """The 18 canonical anti-patterns must each be tested somewhere in the bank."""

    seen = {q.anti_pattern_ref for q in bank.ALL_QUESTIONS if q.anti_pattern_ref is not None}
    missing = sorted(set(range(1, 19)) - seen)
    assert not missing, f"anti-patterns never tested: {missing}"


def test_every_scenario_is_referenced_at_least_once() -> None:
    seen = {q.scenario for q in bank.ALL_QUESTIONS if q.scenario is not None}
    missing = sorted(set(range(1, 7)) - seen)
    assert not missing, f"scenarios never tested: {missing}"


def test_options_text_is_distinct_within_a_question() -> None:
    """No two options A/B/C/D within the same question may share text."""

    bad: list[str] = []
    for q in bank.ALL_QUESTIONS:
        texts = [q.options[k].strip().lower() for k in VALID_OPTION_KEYS]
        if len(set(texts)) != 4:
            bad.append(q.id)
    assert not bad, f"questions with duplicate option text: {bad}"


# --- Mock-character invariants -------------------------------------------- #


def test_mock_2_is_anti_pattern_emphasis() -> None:
    """Mock 2 should hit anti-patterns on (almost) every question."""

    refs = [q.anti_pattern_ref for q in bank.MOCK_2]
    populated = sum(1 for r in refs if r is not None)
    assert populated >= 45, f"mock 2 has only {populated}/50 anti-pattern refs"


def test_mock_3_is_scenario_emphasis() -> None:
    """Mock 3 should anchor (almost) every question to a scenario."""

    refs = [q.scenario for q in bank.MOCK_3]
    populated = sum(1 for r in refs if r is not None)
    assert populated >= 45, f"mock 3 has only {populated}/50 scenario refs"
