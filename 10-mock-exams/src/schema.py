"""
Schema for mock-exam questions.

Each `Question` is the atomic unit of a mock.  Three mocks of 50 questions each
share one question bank with disjoint slices; tests enforce no overlap.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum
from typing import Mapping, Sequence


class Domain(IntEnum):
    AGENTIC = 1        # ~25%
    TOOLS_MCP = 2      # ~20%
    CLAUDE_CODE = 3    # ~20%
    PROMPTING = 4      # ~20%
    CONTEXT = 5        # ~15%


# Per-mock target counts.  These are calibrated to the published domain
# weights (25/20/20/20/15) summing to 50.
DOMAIN_TARGETS: Mapping[Domain, int] = {
    Domain.AGENTIC: 13,
    Domain.TOOLS_MCP: 10,
    Domain.CLAUDE_CODE: 10,
    Domain.PROMPTING: 10,
    Domain.CONTEXT: 7,
}

# Tolerance: each domain's per-mock count must be within ±1 of target.
DOMAIN_TOLERANCE: int = 1

VALID_OPTION_KEYS: tuple[str, ...] = ("A", "B", "C", "D")


@dataclass(frozen=True)
class Question:
    id: str                              # globally unique, e.g. "m1-d1-q03"
    domain: Domain
    stem: str                            # the question text
    options: Mapping[str, str]           # {"A": "...", "B": "...", ...}
    correct: str                         # one of VALID_OPTION_KEYS
    explanation: str                     # why correct is correct (and why others aren't)
    scenario: int | None = None          # 1..6 if this question is scenario-anchored
    anti_pattern_ref: int | None = None  # 1..18 if it pivots on one of the 18 anti-patterns


def validate_question(q: Question) -> tuple[bool, str | None]:
    """Structural validation.  Semantic validation (anti-pattern refs in range)
    is enforced separately in tests/test_bank.py."""

    if not q.id or not isinstance(q.id, str):
        return False, "bad_id"
    if not isinstance(q.domain, Domain):
        return False, "bad_domain"
    if not q.stem or not q.stem.strip():
        return False, "empty_stem"
    if set(q.options.keys()) != set(VALID_OPTION_KEYS):
        return False, "options_must_be_A_B_C_D"
    for key, text in q.options.items():
        if not isinstance(text, str) or not text.strip():
            return False, f"empty_option_{key}"
    if q.correct not in VALID_OPTION_KEYS:
        return False, "correct_not_in_keys"
    if not q.explanation or not q.explanation.strip():
        return False, "empty_explanation"
    if q.scenario is not None and not (1 <= q.scenario <= 6):
        return False, "scenario_out_of_range"
    if q.anti_pattern_ref is not None and not (1 <= q.anti_pattern_ref <= 18):
        return False, "anti_pattern_ref_out_of_range"
    return True, None


def assert_mock_shape(mock_name: str, questions: Sequence[Question]) -> list[str]:
    """Return a list of human-readable problems with the mock (empty == clean)."""

    problems: list[str] = []
    if len(questions) != 50:
        problems.append(f"{mock_name}: expected 50 questions, got {len(questions)}")
    ids = [q.id for q in questions]
    if len(set(ids)) != len(ids):
        problems.append(f"{mock_name}: duplicate question ids")
    for q in questions:
        ok, reason = validate_question(q)
        if not ok:
            problems.append(f"{mock_name}/{q.id}: {reason}")
    counts: dict[Domain, int] = {d: 0 for d in Domain}
    for q in questions:
        counts[q.domain] += 1
    for d, target in DOMAIN_TARGETS.items():
        got = counts[d]
        if abs(got - target) > DOMAIN_TOLERANCE:
            problems.append(
                f"{mock_name}: domain {d.name} count {got} outside target {target}±{DOMAIN_TOLERANCE}"
            )
    return problems
