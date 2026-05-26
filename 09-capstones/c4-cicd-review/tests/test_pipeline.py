"""Tests for the review pipeline orchestrator."""

from __future__ import annotations

import json

import pytest

from lib.anthropic_client import FakeClaudeClient, ScriptedResponse, TextBlock

from pipeline import PipelineConfig, ReviewPipeline, StageConfig
from schemas import FileDiff, PullRequest


# ------------------------------------------------------------- helpers ---- #


def _resp(payload: dict) -> ScriptedResponse:
    return ScriptedResponse(content=[TextBlock(text=json.dumps(payload))], stop_reason="end_turn")


def _triage(path, risk="low", language="python"):
    return _resp({"path": path, "language": language, "risk": risk, "reasons": []})


def _review(findings=()):
    return _resp({"findings": list(findings)})


def _security(findings=()):
    return _resp({"findings": list(findings)})


def _gate(verdict="approve", blockers=()):
    return _resp({"verdict": verdict, "rationale": "ok", "blockers": list(blockers)})


def _pr(files):
    return PullRequest("PR-1", "Add stuff", tuple(files))


def _file(path="src/x.py", content="x = 1\n", kind="added"):
    return FileDiff(path=path, kind=kind, content=content)


# ---------------------------------------------------------- happy paths --- #


def test_clean_pr_approves() -> None:
    files = [_file("src/a.py"), _file("README.md", content="# hi", kind="modified")]
    script = [
        _triage("src/a.py", "low"),
        _triage("README.md", "low"),
        _review(),
        _review(),
        # No security calls — both files are low risk.
        _gate("approve"),
    ]
    client = FakeClaudeClient(script=script)
    report, audit = ReviewPipeline(client=client).run(_pr(files))

    assert report.outcome == "completed"
    assert report.gate.verdict == "approve"
    assert report.findings == ()
    # Security stage was skipped for both files.
    assert len(audit.filter("routing_skip")) == 2
    assert "security" not in audit.cost_by_stage


def test_security_only_runs_on_risky_files() -> None:
    files = [_file("src/auth.py"), _file("README.md", content="# hi", kind="modified")]
    sec_finding = {
        "line": 12, "severity": "blocker", "category": "security",
        "message": "hard-coded api key", "suggestion": "use env var",
    }
    script = [
        _triage("src/auth.py", "critical"),
        _triage("README.md", "low"),
        _review(),
        _review(),
        _security([sec_finding]),    # only critical file scanned
        _gate("block", blockers=["hard-coded api key"]),
    ]
    client = FakeClaudeClient(script=script)
    report, audit = ReviewPipeline(client=client).run(_pr(files))

    assert report.outcome == "completed"
    assert report.gate.verdict == "block"
    assert len(report.findings) == 1
    assert report.findings[0].category == "security"
    # README.md was skipped at security stage.
    skips = audit.filter("routing_skip")
    assert any(e.payload["path"] == "README.md" for e in skips)


def test_lint_warnings_request_changes() -> None:
    files = [_file("src/x.py")]
    warning = {"line": 5, "severity": "error", "category": "bug", "message": "off-by-one"}
    script = [
        _triage("src/x.py", "medium"),
        _review([warning]),
        # medium < high floor → no security call.
        _gate("request_changes"),
    ]
    client = FakeClaudeClient(script=script)
    report, _ = ReviewPipeline(client=client).run(_pr(files))
    assert report.gate.verdict == "request_changes"
    assert report.findings[0].severity == "error"


# ------------------------------------------------------------ negatives --- #


def test_rejects_oversize_pr_before_any_call() -> None:
    files = [_file(path=f"src/x{i}.py") for i in range(5)]
    client = FakeClaudeClient(script=[])
    cfg = PipelineConfig(max_files_per_pr=3)
    report, audit = ReviewPipeline(client=client, config=cfg).run(_pr(files))
    assert report.outcome == "rejected_input"
    assert "exceeds" in (report.failure_reason or "")
    # No model calls.
    assert audit.total_cost_usd == 0.0


def test_security_stage_must_return_security_category() -> None:
    files = [_file("src/auth.py")]
    bad = {"line": 1, "severity": "warning", "category": "style", "message": "x"}
    script = [
        _triage("src/auth.py", "critical"),
        _review(),
        _security([bad]),    # returns non-security finding -> validation_failed
    ]
    client = FakeClaudeClient(script=script)
    report, _ = ReviewPipeline(client=client).run(_pr(files))
    assert report.outcome == "validation_failed"
    assert "non-security" in (report.failure_reason or "")


def test_parse_failure_at_triage_short_circuits() -> None:
    files = [_file("src/x.py")]
    client = FakeClaudeClient(script=[
        ScriptedResponse(content=[TextBlock(text="not json")], stop_reason="end_turn"),
    ])
    report, _ = ReviewPipeline(client=client).run(_pr(files))
    assert report.outcome == "parse_failed"
    assert "triage" in (report.failure_reason or "")


def test_gate_block_without_blockers_is_validation_failure() -> None:
    files = [_file("src/x.py")]
    script = [
        _triage("src/x.py", "low"),
        _review(),
        _resp({"verdict": "block", "rationale": "x", "blockers": []}),
    ]
    client = FakeClaudeClient(script=script)
    report, _ = ReviewPipeline(client=client).run(_pr(files))
    assert report.outcome == "validation_failed"
    assert "gate" in (report.failure_reason or "")


# --------------------------------------------------------- determinism ---- #


def test_per_stage_model_used() -> None:
    files = [_file("src/auth.py")]
    sec_finding = {"line": 1, "severity": "warning", "category": "security", "message": "x"}
    script = [
        _triage("src/auth.py", "critical"),
        _review(),
        _security([sec_finding]),
        _gate("request_changes"),
    ]
    client = FakeClaudeClient(script=script)
    ReviewPipeline(client=client).run(_pr(files))
    models = [c["model"] for c in client.calls]
    assert models == ["claude-haiku-4", "claude-sonnet-4-5", "claude-sonnet-4-5", "claude-opus-4"]


def test_findings_sorted_deterministically() -> None:
    files = [_file("src/a.py"), _file("src/b.py")]
    f_a = {"line": 10, "severity": "warning", "category": "style", "message": "a finding"}
    f_b = {"line": 5, "severity": "error", "category": "bug", "message": "b finding"}
    script = [
        _triage("src/a.py", "low"),
        _triage("src/b.py", "low"),
        _review([f_a]),
        _review([f_b]),
        _gate("request_changes"),
    ]
    client = FakeClaudeClient(script=script)
    report, _ = ReviewPipeline(client=client).run(_pr(files))
    # error should sort before warning despite path order
    assert [f.severity for f in report.findings] == ["error", "warning"]
