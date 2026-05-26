"""Tests for example 03 — plan executor."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

ex = importlib.import_module("03_plan_executor")

from lib.anthropic_client import FakeClaudeClient, ScriptedResponse, ToolUseBlock  # noqa: E402


def _propose(steps, **extra):
    client = FakeClaudeClient(
        script=[
            ScriptedResponse(
                content=[
                    ToolUseBlock(
                        id="t1",
                        name="submit_plan",
                        input={"steps": steps, **extra},
                    )
                ]
            )
        ]
    )
    return ex.propose_plan(client=client, system="sys", goal="goal")


# --- Phase 1 --------------------------------------------------------------- #


def test_propose_plan_returns_structured_plan() -> None:
    plan = _propose(
        [
            {"action": "create", "path": "app/a.py", "rationale": "new"},
            {"action": "modify", "path": "app/b.py", "rationale": "update"},
        ],
        risks=["touches public API"],
        uncertainties=["should we deprecate B?"],
    )
    assert len(plan.steps) == 2
    assert plan.steps[0].action is ex.Action.CREATE
    assert plan.steps[1].path == "app/b.py"
    assert plan.risks == ["touches public API"]
    assert plan.uncertainties == ["should we deprecate B?"]


def test_propose_plan_raises_on_non_tool_response() -> None:
    client = FakeClaudeClient(script=[ScriptedResponse(text="I dunno")])
    with pytest.raises(ex.PlanModeError, match="tool_use"):
        ex.propose_plan(client=client, system="sys", goal="g")


def test_propose_plan_raises_when_submit_plan_not_called() -> None:
    client = FakeClaudeClient(
        script=[
            ScriptedResponse(
                content=[ToolUseBlock(id="t1", name="other_tool", input={})]
            )
        ]
    )
    with pytest.raises(ex.PlanModeError, match="submit_plan"):
        ex.propose_plan(client=client, system="sys", goal="g")


# --- Phase 2 --------------------------------------------------------------- #


def test_execute_plan_refuses_without_approval() -> None:
    plan = ex.Plan(steps=[ex.Step(ex.Action.CREATE, "a", "r")])
    called = {"n": 0}

    def exec_step(step):
        called["n"] += 1
        return True, "ok"

    result = ex.execute_plan(
        plan,
        approval=ex.Approval(approved=False, reason="user rejected"),
        executor=exec_step,
    )
    assert result.approved is False
    assert result.aborted_reason == "user rejected"
    assert called["n"] == 0  # executor never ran


def test_execute_plan_applies_each_step() -> None:
    plan = ex.Plan(steps=[
        ex.Step(ex.Action.CREATE, "a", "r"),
        ex.Step(ex.Action.MODIFY, "b", "r"),
        ex.Step(ex.Action.DELETE, "c", "r"),
    ])
    seen: list[str] = []

    def exec_step(step):
        seen.append(f"{step.action.value}:{step.path}")
        return True, ""

    result = ex.execute_plan(plan, approval=ex.Approval(approved=True), executor=exec_step)
    assert result.all_ok
    assert seen == ["create:a", "modify:b", "delete:c"]


def test_execute_plan_uses_edited_plan_when_provided() -> None:
    proposed = ex.Plan(steps=[ex.Step(ex.Action.CREATE, "a", "r")])
    edited = ex.Plan(steps=[
        ex.Step(ex.Action.CREATE, "a", "r"),
        ex.Step(ex.Action.MODIFY, "b", "r"),  # user added a step
    ])
    seen: list[str] = []
    result = ex.execute_plan(
        proposed,
        approval=ex.Approval(approved=True, edited_plan=edited),
        executor=lambda s: (seen.append(s.path) or (True, "")),
    )
    assert result.all_ok
    assert seen == ["a", "b"]


def test_execute_plan_stops_on_first_failure() -> None:
    plan = ex.Plan(steps=[
        ex.Step(ex.Action.CREATE, "a", "r"),
        ex.Step(ex.Action.CREATE, "b", "r"),
        ex.Step(ex.Action.CREATE, "c", "r"),
    ])
    called: list[str] = []

    def exec_step(step):
        called.append(step.path)
        return (step.path != "b"), ("fail" if step.path == "b" else "ok")

    result = ex.execute_plan(plan, approval=ex.Approval(approved=True), executor=exec_step)
    assert called == ["a", "b"]
    assert result.all_ok is False
    assert result.aborted_reason is not None
    assert "b" in result.aborted_reason


def test_execute_plan_continues_when_stop_on_failure_false() -> None:
    plan = ex.Plan(steps=[
        ex.Step(ex.Action.CREATE, "a", "r"),
        ex.Step(ex.Action.CREATE, "b", "r"),
    ])
    called: list[str] = []

    def exec_step(step):
        called.append(step.path)
        return False, "fail"

    result = ex.execute_plan(
        plan, approval=ex.Approval(approved=True), executor=exec_step,
        stop_on_first_failure=False,
    )
    assert called == ["a", "b"]  # both executed
    assert result.all_ok is False
    assert all(not e.ok for e in result.events)
