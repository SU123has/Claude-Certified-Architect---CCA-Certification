"""Tests for the deterministic aggregator."""

from __future__ import annotations

from aggregator import aggregate
from schemas import Finding


def _f(path, line, severity, category, message) -> Finding:
    return Finding(path, line, severity, category, message)


def test_aggregate_dedupes_identical_findings() -> None:
    a = _f("src/x.py", 10, "warning", "style", "long line")
    b = _f("src/x.py", 10, "warning", "style", "long line")
    out = aggregate([[a], [b]])
    assert len(out) == 1


def test_aggregate_dedupes_case_insensitive_message() -> None:
    a = _f("src/x.py", 1, "warning", "style", "Long Line")
    b = _f("src/x.py", 1, "warning", "style", "long line")
    assert len(aggregate([[a, b]])) == 1


def test_aggregate_sorts_by_severity_then_path_then_line() -> None:
    findings = [
        _f("z.py", 5, "warning", "style", "z"),
        _f("a.py", 99, "blocker", "security", "blocker a"),
        _f("a.py", 1, "error", "bug", "err a"),
        _f("a.py", 1, "info", "style", "info"),
    ]
    out = aggregate([findings])
    severities = [f.severity for f in out]
    assert severities == ["blocker", "error", "warning", "info"]
    # Among same severity, sorted by path.
    assert out[2].file_path == "z.py"


def test_aggregate_empty_returns_empty() -> None:
    assert aggregate([]) == ()
    assert aggregate([[]]) == ()
