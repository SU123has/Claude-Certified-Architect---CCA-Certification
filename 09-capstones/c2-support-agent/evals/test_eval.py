"""Eval gate: run the agent against the golden conversations."""

from __future__ import annotations

import pytest

from lib.anthropic_client import FakeClaudeClient

from agent import SupportAgent
from capabilities import default_session
from evals.golden import GOLDEN
from tools import Backend, ToolContext


@pytest.mark.parametrize("g", GOLDEN, ids=[g.id for g in GOLDEN])
def test_golden_session(g) -> None:
    client = FakeClaudeClient(script=list(g.script))
    backend = Backend().seed()
    ctx = ToolContext(backend=backend, auto_approve_cap=200, hard_cap=1000)
    agent = SupportAgent(
        client=client,
        capabilities=default_session(g.customer_id),
        tool_context=ctx,
    )
    result = agent.run(g.user_message, session_id=g.id)
    assert result.outcome == g.expected_outcome, (
        f"{g.id}: outcome {result.outcome!r} != expected {g.expected_outcome!r}"
    )
    assert len(backend.refunds) == g.expected_refunds, f"{g.id}: refunds"
    assert len(backend.approval_queue) == g.expected_approvals, f"{g.id}: approvals"
    assert len(backend.escalations) == g.expected_escalations, f"{g.id}: escalations"


def test_golden_set_slices_complete() -> None:
    slices = {g.slice for g in GOLDEN}
    expected = {
        "status_lookup",
        "refund_immediate",
        "refund_queued",
        "escalate",
        "hard_cap_escalate",
    }
    assert expected <= slices


def test_golden_set_minimum_size() -> None:
    # Any new prompt-rev must clear this floor.
    assert len(GOLDEN) >= 5
