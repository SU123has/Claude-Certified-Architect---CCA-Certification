"""Tests for runner UX flags: --save-session / --resume / --review-wrong-only
/ --auto-quiz weakest-domain.

These are behaviour tests: build a prior session, point the new flags at it,
assert the right subset of questions appears next.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from runner import (
    filter_auto_quiz_domain,
    filter_resume,
    filter_review_wrong_only,
    main,
)
from schema import Domain, Question
from stats import Answer, MockResult


def _q(qid: str, domain: Domain, correct: str = "A") -> Question:
    return Question(
        id=qid,
        domain=domain,
        stem=f"stem for {qid}?",
        options={"A": "alpha", "B": "beta", "C": "gamma", "D": "delta"},
        correct=correct,
        explanation="because " + "x" * 50,
    )


# --------------------------------------------------------------------------- #
# Persistence round-trip                                                       #
# --------------------------------------------------------------------------- #


def test_mock_result_to_dict_round_trip() -> None:
    r = MockResult(mock_name="mock-1")
    r.answers = [
        Answer("m1-d1-q01", "A", True, 5.0),
        Answer("m1-d1-q02", "B", False, 10.0),
        Answer("m1-d1-q03", None, False, 0.0),
    ]
    payload = r.to_dict()
    assert payload["schema_version"] == 1
    assert payload["mock_name"] == "mock-1"
    restored = MockResult.from_dict(payload)
    assert restored.mock_name == r.mock_name
    assert restored.total == r.total
    assert restored.correct == r.correct
    assert restored.wrong_question_ids() == ["m1-d1-q02"]


def test_from_dict_rejects_unknown_schema_version() -> None:
    with pytest.raises(ValueError, match="schema_version"):
        MockResult.from_dict({"schema_version": 99, "mock_name": "x", "answers": []})


# --------------------------------------------------------------------------- #
# Filter helpers                                                               #
# --------------------------------------------------------------------------- #


def _sample_questions() -> list[Question]:
    return [
        _q("q1", Domain.AGENTIC),
        _q("q2", Domain.AGENTIC),
        _q("q3", Domain.TOOLS_MCP),
        _q("q4", Domain.TOOLS_MCP),
        _q("q5", Domain.PROMPTING),
    ]


def _prior(wrong: list[str], skipped: list[str], correct: list[str]) -> MockResult:
    r = MockResult(mock_name="t")
    for qid in correct:
        r.answers.append(Answer(qid, "A", True, 1.0))
    for qid in wrong:
        r.answers.append(Answer(qid, "B", False, 1.0))
    for qid in skipped:
        r.answers.append(Answer(qid, None, False, 0.0))
    return r


def test_filter_review_wrong_only() -> None:
    questions = _sample_questions()
    prior = _prior(wrong=["q2", "q3"], skipped=["q4"], correct=["q1", "q5"])
    out = filter_review_wrong_only(questions, prior)
    assert [q.id for q in out] == ["q2", "q3"]


def test_filter_resume_drops_already_seen() -> None:
    questions = _sample_questions()
    prior = _prior(wrong=["q2"], skipped=["q3"], correct=["q1"])
    out = filter_resume(questions, prior)
    assert [q.id for q in out] == ["q4", "q5"]


def test_filter_auto_quiz_domain_keeps_only_that_domain() -> None:
    questions = _sample_questions()
    prior = _prior(wrong=["q3"], skipped=[], correct=["q1", "q2"])
    out = filter_auto_quiz_domain(questions, prior, Domain.TOOLS_MCP)
    assert [q.id for q in out] == ["q3", "q4"]


# --------------------------------------------------------------------------- #
# CLI integration via main(argv=...) — exercises real argparse + filter wiring #
# --------------------------------------------------------------------------- #


def _write_prior(tmp_path: Path, name: str, wrong: list[str]) -> Path:
    r = MockResult(mock_name=name)
    for qid in wrong:
        r.answers.append(Answer(qid, "B", False, 1.0))
    path = tmp_path / "prior.json"
    path.write_text(json.dumps(r.to_dict()), encoding="utf-8")
    return path


def test_cli_review_wrong_only_runs_only_wrong_questions(tmp_path: Path, capsys) -> None:
    # Mock 1 q01-q03 exist; mark q01 wrong, then re-run --review-wrong-only.
    prior = _write_prior(tmp_path, "mock-1", wrong=["m1-d1-q01"])
    # Script answers correctly this time.
    script_path = tmp_path / "script.json"
    script_path.write_text(json.dumps({"m1-d1-q01": "A"}), encoding="utf-8")  # any letter
    save = tmp_path / "after.json"
    rc = main([
        "--mock", "1",
        "--review-wrong-only", str(prior),
        "--script", str(script_path),
        "--save-session", str(save),
    ])
    # Run completes; only 1 question was attempted (or none, if id missing).
    assert rc in (0, 1)
    after = MockResult.from_dict(json.loads(save.read_text(encoding="utf-8")))
    assert after.total == 1, f"expected exactly one question, got {after.total}"
    assert after.answers[0].question_id == "m1-d1-q01"


def test_cli_resume_skips_already_attempted(tmp_path: Path) -> None:
    # Pretend the user already attempted 5 questions of mock 1.
    prior = MockResult(mock_name="mock-1")
    from bank import MOCK_1
    seen_ids = [q.id for q in MOCK_1[:5]]
    for qid in seen_ids:
        prior.answers.append(Answer(qid, "A", True, 1.0))
    prior_path = tmp_path / "prior.json"
    prior_path.write_text(json.dumps(prior.to_dict()), encoding="utf-8")

    # Script with no entries means every remaining question will be skipped,
    # but the runner will still iterate them, which is what we want to assert.
    script_path = tmp_path / "script.json"
    script_path.write_text("{}", encoding="utf-8")
    save = tmp_path / "after.json"
    main([
        "--mock", "1",
        "--resume", str(prior_path),
        "--script", str(script_path),
        "--save-session", str(save),
    ])
    after = MockResult.from_dict(json.loads(save.read_text(encoding="utf-8")))
    # The 5 already-attempted questions must NOT appear in the new run.
    after_ids = {a.question_id for a in after.answers}
    assert after_ids.isdisjoint(seen_ids)
    # Remaining count is the total mock size minus 5.
    assert after.total == len(MOCK_1) - 5


def test_cli_mock_mismatch_errors(tmp_path: Path) -> None:
    """A session saved for mock-1 must not be loaded against --mock 2."""
    prior = _write_prior(tmp_path, "mock-1", wrong=["m1-d1-q01"])
    rc = main([
        "--mock", "2",
        "--resume", str(prior),
        "--script", str(tmp_path / "_nope.json"),  # never read
    ])
    assert rc == 2


def test_cli_auto_quiz_requires_prior_session(tmp_path: Path) -> None:
    rc = main([
        "--mock", "1",
        "--auto-quiz", "weakest-domain",
    ])
    assert rc == 2


def test_cli_resume_and_review_wrong_only_mutually_exclusive(tmp_path: Path) -> None:
    prior = _write_prior(tmp_path, "mock-1", wrong=["m1-d1-q01"])
    rc = main([
        "--mock", "1",
        "--resume", str(prior),
        "--review-wrong-only", str(prior),
    ])
    assert rc == 2
