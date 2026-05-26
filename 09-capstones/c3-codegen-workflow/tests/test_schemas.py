"""Tests for the structured handoff schemas."""

from __future__ import annotations

from schemas import (
    validate_patch,
    validate_plan,
    validate_test_report,
    validate_verdict,
)


# ----------------------------- plan --------------------------------------- #


def test_validate_plan_minimal_ok() -> None:
    plan, err = validate_plan({
        "summary": "add greet",
        "steps": [{"title": "add greet fn", "files": ["src/g.py"]}],
    })
    assert err is None
    assert plan is not None
    assert plan.steps[0].step_id == "S1"   # auto-generated


def test_validate_plan_rejects_empty_steps() -> None:
    _, err = validate_plan({"summary": "x", "steps": []})
    assert err is not None


def test_validate_plan_rejects_missing_title() -> None:
    _, err = validate_plan({"summary": "x", "steps": [{"files": ["a"]}]})
    assert err is not None


def test_validate_plan_rejects_non_string_files() -> None:
    _, err = validate_plan({"summary": "x", "steps": [{"title": "t", "files": [1, 2]}]})
    assert err is not None


# ----------------------------- patch -------------------------------------- #


def _good_patch() -> dict:
    return {
        "step_id": "S1",
        "summary": "add greet",
        "changes": [{"path": "src/g.py", "kind": "create", "content": "x = 1\n"}],
    }


def test_validate_patch_ok() -> None:
    p, err = validate_patch(_good_patch())
    assert err is None and p is not None and p.changes[0].path == "src/g.py"


def test_validate_patch_rejects_path_traversal() -> None:
    raw = _good_patch()
    raw["changes"][0]["path"] = "../etc/passwd"
    _, err = validate_patch(raw)
    assert err is not None and "repo-relative" in err


def test_validate_patch_rejects_absolute_path() -> None:
    raw = _good_patch()
    raw["changes"][0]["path"] = "/etc/passwd"
    _, err = validate_patch(raw)
    assert err is not None


def test_validate_patch_rejects_bad_kind() -> None:
    raw = _good_patch()
    raw["changes"][0]["kind"] = "patch"
    _, err = validate_patch(raw)
    assert err is not None


def test_validate_patch_rejects_oversize_file() -> None:
    raw = _good_patch()
    raw["changes"][0]["content"] = "x" * 50_000
    _, err = validate_patch(raw, max_bytes_per_file=10_000)
    assert err is not None and "max_bytes_per_file" in err


def test_validate_patch_rejects_too_many_files() -> None:
    raw = _good_patch()
    raw["changes"] = [
        {"path": f"src/g{i}.py", "kind": "create", "content": ""}
        for i in range(11)
    ]
    _, err = validate_patch(raw, max_files=5)
    assert err is not None


def test_validate_patch_delete_requires_empty_content() -> None:
    raw = _good_patch()
    raw["changes"][0]["kind"] = "delete"
    raw["changes"][0]["content"] = "still here"
    _, err = validate_patch(raw)
    assert err is not None


# ----------------------------- verdict ------------------------------------ #


def test_validate_verdict_approved_ok() -> None:
    v, err = validate_verdict({"verdict": "approved", "rationale": "lgtm"})
    assert err is None and v.verdict == "approved"


def test_validate_verdict_revise_requires_feedback() -> None:
    _, err = validate_verdict({"verdict": "revise", "rationale": "no", "feedback": []})
    assert err is not None


def test_validate_verdict_unknown_verdict() -> None:
    _, err = validate_verdict({"verdict": "maybe", "rationale": "x"})
    assert err is not None


# ----------------------------- test report -------------------------------- #


def test_validate_test_report_ok() -> None:
    r, err = validate_test_report({
        "framework": "pytest",
        "coverage_target": 0.8,
        "cases": [{"name": "t", "file": "tests/t.py", "body": "def t(): pass"}],
    })
    assert err is None and r.framework == "pytest"


def test_validate_test_report_coverage_out_of_range() -> None:
    _, err = validate_test_report({
        "framework": "pytest",
        "coverage_target": 1.5,
        "cases": [{"name": "t", "file": "tests/t.py", "body": ""}],
    })
    assert err is not None
