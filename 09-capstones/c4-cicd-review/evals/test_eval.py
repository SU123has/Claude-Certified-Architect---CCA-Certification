"""Eval gate: run the pipeline against golden PRs."""

from __future__ import annotations

import pytest

from lib.anthropic_client import FakeClaudeClient

from evals.golden import GOLDEN
from pipeline import PipelineConfig, ReviewPipeline


@pytest.mark.parametrize("g", GOLDEN, ids=[g.id for g in GOLDEN])
def test_golden_pr(g) -> None:
    client = FakeClaudeClient(script=list(g.script))
    cfg = PipelineConfig(max_files_per_pr=3)   # small cap to exercise g05
    report, _ = ReviewPipeline(client=client, config=cfg).run(g.pr)
    assert report.outcome == g.expected_outcome, (
        f"{g.id}: outcome {report.outcome!r} != expected (reason: {report.failure_reason})"
    )
    if g.expected_verdict is None:
        assert report.gate is None
    else:
        assert report.gate is not None
        assert report.gate.verdict == g.expected_verdict
    assert len(report.findings) == g.expected_finding_count


def test_golden_slices_complete() -> None:
    expected = {
        "clean_approve",
        "style_request_changes",
        "security_block",
        "mixed_routes",
        "oversize_rejected",
    }
    assert expected <= {g.slice for g in GOLDEN}


def test_golden_floor_size() -> None:
    assert len(GOLDEN) >= 5
