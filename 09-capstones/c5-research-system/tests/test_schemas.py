"""Tests for the structured schemas."""

from __future__ import annotations

from schemas import validate_plan, validate_report


def test_validate_plan_ok() -> None:
    plan, err = validate_plan({
        "question": "what is X?",
        "sub_questions": [{"id": "Q1", "question": "define X"}],
    })
    assert err is None and plan.sub_questions[0].id == "Q1"


def test_validate_plan_autogenerates_id() -> None:
    plan, err = validate_plan({
        "question": "what is X?",
        "sub_questions": [{"question": "define X"}, {"question": "history"}],
    })
    assert err is None
    assert plan.sub_questions[0].id == "Q1"
    assert plan.sub_questions[1].id == "Q2"


def test_validate_plan_rejects_duplicate_ids() -> None:
    _, err = validate_plan({
        "question": "q",
        "sub_questions": [{"id": "Q1", "question": "a"}, {"id": "Q1", "question": "b"}],
    })
    assert err is not None and "duplicate" in err


def test_validate_plan_rejects_empty_subquestions() -> None:
    _, err = validate_plan({"question": "q", "sub_questions": []})
    assert err is not None


def test_validate_plan_caps_subquestions() -> None:
    sqs = [{"id": f"Q{i}", "question": "x"} for i in range(6)]
    _, err = validate_plan({"question": "q", "sub_questions": sqs}, max_sub_questions=5)
    assert err is not None and "exceeds" in err


def test_validate_report_ok() -> None:
    d, err = validate_report({
        "question": "q", "summary": "s",
        "sections": [{"heading": "h", "body": "b", "citations": ["https://x"]}],
    })
    assert err is None and d.sections[0].citations == ("https://x",)


def test_validate_report_empty_sections_rejected() -> None:
    _, err = validate_report({"question": "q", "summary": "s", "sections": []})
    assert err is not None


def test_validate_report_section_requires_body() -> None:
    _, err = validate_report({
        "question": "q", "summary": "s",
        "sections": [{"heading": "h", "body": "", "citations": []}],
    })
    assert err is not None
