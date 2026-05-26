from __future__ import annotations

import pytest

from lib.anthropic_client import FakeClaudeClient

from agent import DeveloperLead
from evals.golden import GOLDEN
from filesystem import VirtualFS
from schemas import DevTask, Intent
from tools_catalog import ToolContext


@pytest.mark.parametrize("case", GOLDEN, ids=[g.id for g in GOLDEN])
def test_golden_case(case) -> None:
    ctx = ToolContext(fs=VirtualFS.seeded())
    lead = DeveloperLead(
        client=FakeClaudeClient(script=case.script),
        tool_ctx=ctx,
    )
    task = DevTask(
        task_id=case.id,
        intent=Intent(case.intent),
        description=case.description,
    )
    report, audit = lead.run(task)

    assert report.outcome.value == case.expected_outcome, (
        f"{case.id}: outcome={report.outcome.value} expected={case.expected_outcome}"
    )
    assert report.subagent == case.expected_subagent, (
        f"{case.id}: subagent={report.subagent} expected={case.expected_subagent}"
    )

    if case.expected_tools:
        actual_tools = tuple(c.tool for c in report.tool_calls)
        assert actual_tools == case.expected_tools, (
            f"{case.id}: tools={actual_tools} expected={case.expected_tools}"
        )

    if case.expected_errors:
        actual_errors = tuple(
            c.result.get("error")
            for c in report.tool_calls
            if not c.ok
        )
        for err in case.expected_errors:
            assert err in actual_errors, (
                f"{case.id}: expected error '{err}' in {actual_errors}"
            )


def test_golden_slices_complete() -> None:
    slices = {g.slice for g in GOLDEN}
    assert {"search", "edit", "exec", "error"} <= slices


def test_golden_floor_size() -> None:
    assert len(GOLDEN) >= 5
