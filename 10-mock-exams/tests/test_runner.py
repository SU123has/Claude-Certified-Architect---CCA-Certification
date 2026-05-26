"""Tests for stats + scoring + runner I/O layer (independent of bank content)."""

from __future__ import annotations

from schema import Domain, Question
from runner import format_report, run_mock, scripted_prompter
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


# --- MockResult math ----------------------------------------------------- #


def test_mock_result_top_line_math() -> None:
    r = MockResult(mock_name="t")
    r.answers = [
        Answer("q1", "A", True, 5.0),
        Answer("q2", "B", False, 10.0),
        Answer("q3", None, False, 0.0),
        Answer("q4", "A", True, 20.0),
    ]
    assert r.total == 4
    assert r.correct == 2
    assert r.skipped == 1
    assert r.overall_pct == 50.0
    assert r.passed is False  # 50% < 80%


def test_mock_result_pass_at_80() -> None:
    r = MockResult(mock_name="t")
    r.answers = [Answer(f"q{i}", "A", True, 1.0) for i in range(8)] + [
        Answer(f"q{i+8}", "B", False, 1.0) for i in range(2)
    ]
    assert r.overall_pct == 80.0
    assert r.passed is True


def test_by_domain_breakdown() -> None:
    questions = [
        _q("q1", Domain.AGENTIC),
        _q("q2", Domain.AGENTIC),
        _q("q3", Domain.TOOLS_MCP),
    ]
    r = MockResult(mock_name="t")
    r.answers = [
        Answer("q1", "A", True, 1.0),
        Answer("q2", "B", False, 1.0),
        Answer("q3", "A", True, 1.0),
    ]
    by = r.by_domain(questions)
    assert by[Domain.AGENTIC] == (1, 2, 50.0)
    assert by[Domain.TOOLS_MCP] == (1, 1, 100.0)
    assert by[Domain.CONTEXT] == (0, 0, 0.0)


def test_weakest_domain_picks_lowest_accuracy() -> None:
    questions = [
        _q("q1", Domain.AGENTIC),
        _q("q2", Domain.PROMPTING),
        _q("q3", Domain.PROMPTING),
    ]
    r = MockResult(mock_name="t")
    r.answers = [
        Answer("q1", "A", True, 1.0),
        Answer("q2", "B", False, 1.0),
        Answer("q3", "C", False, 1.0),
    ]
    assert r.weakest_domain(questions) == Domain.PROMPTING


def test_weakest_domain_empty_when_no_answers() -> None:
    assert MockResult(mock_name="t").weakest_domain([]) is None


def test_slow_questions_threshold() -> None:
    r = MockResult(mock_name="t")
    r.answers = [
        Answer("q1", "A", True, 30.0),
        Answer("q2", "A", True, 91.0),
        Answer("q3", "A", True, 200.0),
    ]
    slow = r.slow_questions([], threshold_seconds=90.0)
    assert slow == ["q2", "q3"]


# --- run_mock with scripted prompter ------------------------------------- #


def test_run_mock_with_scripted_prompter_scores_correctly() -> None:
    questions = [
        _q("q1", Domain.AGENTIC, correct="A"),
        _q("q2", Domain.TOOLS_MCP, correct="B"),
        _q("q3", Domain.CONTEXT, correct="C"),
    ]
    script = {"q1": "A", "q2": "A", "q3": None}  # 1 right, 1 wrong, 1 skipped
    prompter = scripted_prompter(script)
    result = run_mock(questions, prompter, mock_name="t")
    assert result.total == 3
    assert result.correct == 1
    assert result.skipped == 1
    assert not result.passed


def test_run_mock_timed_mode_skips_remaining_after_budget() -> None:
    questions = [_q(f"q{i}", Domain.AGENTIC, correct="A") for i in range(5)]
    # The scripted clock advances 0.5s per call (2 calls per question).
    prompter = scripted_prompter({q.id: "A" for q in questions}, seconds_per_question=1.0)
    result = run_mock(questions, prompter, mock_name="t", timed_seconds=1)
    # First question(s) may answer before budget; later ones must be skipped.
    assert any(a.chosen is None for a in result.answers)


def test_format_report_includes_score_and_breakdown() -> None:
    questions = [_q("q1", Domain.AGENTIC, correct="A")]
    r = MockResult(mock_name="t")
    r.answers = [Answer("q1", "A", True, 5.0)]
    report = format_report(r, questions)
    assert "1/1" in report
    assert "100.0%" in report
    assert "AGENTIC" in report


def test_format_report_lists_wrong_answers() -> None:
    questions = [
        _q("q1", Domain.AGENTIC, correct="A"),
        _q("q2", Domain.AGENTIC, correct="A"),
    ]
    r = MockResult(mock_name="t")
    r.answers = [
        Answer("q1", "A", True, 5.0),
        Answer("q2", "B", False, 5.0),
    ]
    report = format_report(r, questions)
    assert "review wrong answers" in report
    assert "q2" in report
