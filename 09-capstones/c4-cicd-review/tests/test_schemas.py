"""Tests for the structured schemas."""

from __future__ import annotations

from schemas import (
    FileDiff,
    Finding,
    PullRequest,
    validate_findings,
    validate_gate,
    validate_pr,
    validate_triage,
)


def _diff(path="src/x.py", kind="added", content="x = 1\n") -> FileDiff:
    return FileDiff(path=path, kind=kind, content=content)


# ----------------------------- PR ---------------------------------- #


def test_validate_pr_ok() -> None:
    pr = PullRequest("PR-1", "title", (_diff(),))
    assert validate_pr(pr) is None


def test_validate_pr_empty_files() -> None:
    pr = PullRequest("PR-1", "title", ())
    assert "non-empty" in (validate_pr(pr) or "")


def test_validate_pr_path_traversal() -> None:
    pr = PullRequest("PR-1", "title", (_diff(path="../etc/passwd"),))
    assert "repo-relative" in (validate_pr(pr) or "")


def test_validate_pr_duplicate_paths() -> None:
    pr = PullRequest("PR-1", "title", (_diff(), _diff()))
    assert "duplicate" in (validate_pr(pr) or "")


def test_validate_pr_deleted_must_be_empty() -> None:
    pr = PullRequest("PR-1", "title", (_diff(kind="deleted", content="still here"),))
    assert "must have empty content" in (validate_pr(pr) or "")


def test_validate_pr_too_many_files() -> None:
    files = tuple(_diff(path=f"src/x{i}.py") for i in range(5))
    pr = PullRequest("PR-1", "title", files)
    assert "exceeds" in (validate_pr(pr, max_files=3) or "")


# ---------------------------- triage ------------------------------- #


def test_validate_triage_ok() -> None:
    t, err = validate_triage({"path": "a", "language": "python", "risk": "high"})
    assert err is None and t.risk == "high"


def test_validate_triage_bad_risk() -> None:
    _, err = validate_triage({"path": "a", "language": "python", "risk": "spicy"})
    assert err is not None


# --------------------------- findings ------------------------------ #


def test_validate_findings_ok_with_empty_list() -> None:
    ff, err = validate_findings({"findings": []}, file_path="src/x.py")
    assert err is None and ff.findings == ()


def test_validate_findings_attaches_file_path() -> None:
    ff, err = validate_findings({"findings": [{
        "line": 12, "severity": "warning", "category": "style", "message": "long line",
    }]}, file_path="src/x.py")
    assert err is None and ff.findings[0].file_path == "src/x.py"


def test_validate_findings_bad_severity() -> None:
    _, err = validate_findings({"findings": [{
        "line": 1, "severity": "spicy", "category": "style", "message": "no",
    }]}, file_path="src/x.py")
    assert err is not None


def test_finding_dedupe_key_normalizes_case() -> None:
    a = Finding("src/x.py", 1, "warning", "style", "Long line")
    b = Finding("src/x.py", 1, "warning", "style", "long line")
    assert a.dedupe_key() == b.dedupe_key()


# ---------------------------- gate --------------------------------- #


def test_validate_gate_approve() -> None:
    g, err = validate_gate({"verdict": "approve", "rationale": "lgtm"})
    assert err is None and g.verdict == "approve"


def test_validate_gate_block_requires_blockers() -> None:
    _, err = validate_gate({"verdict": "block", "rationale": "no", "blockers": []})
    assert err is not None and "blockers required" in err


def test_validate_gate_unknown_verdict() -> None:
    _, err = validate_gate({"verdict": "maybe", "rationale": "x"})
    assert err is not None
