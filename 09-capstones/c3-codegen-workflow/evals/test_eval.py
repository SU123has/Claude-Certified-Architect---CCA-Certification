"""Eval gate: run the orchestrator against golden workflows."""

from __future__ import annotations

import pytest

from lib.anthropic_client import FakeClaudeClient

from evals.golden import GOLDEN
from workflow import CodegenWorkflow


@pytest.mark.parametrize("g", GOLDEN, ids=[g.id for g in GOLDEN])
def test_golden_workflow(g) -> None:
    client = FakeClaudeClient(script=list(g.script))
    wf = CodegenWorkflow(client=client)
    result = wf.run(g.feature, workflow_id=g.id, mode="plan")
    assert result.outcome == g.expected_outcome, (
        f"{g.id}: outcome {result.outcome!r} != expected {g.expected_outcome!r} "
        f"(reason: {result.failure_reason})"
    )
    assert result.revisions_used == g.expected_revisions


def test_golden_slices_complete() -> None:
    expected = {
        "happy_path",
        "one_revision",
        "two_revisions",
        "revision_budget_exceeded",
        "validation_failed",
    }
    assert expected <= {g.slice for g in GOLDEN}


def test_golden_floor_size() -> None:
    assert len(GOLDEN) >= 5
