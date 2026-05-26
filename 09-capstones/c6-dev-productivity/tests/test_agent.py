"""Integration tests for DeveloperSubagent + DeveloperLead."""

from __future__ import annotations

import json

import pytest

from lib.anthropic_client import (
    FakeClaudeClient,
    ScriptedResponse,
    TextBlock,
    ToolUseBlock,
)

from agent import DeveloperLead, DeveloperSubagent, LeadBudgets, SubagentBudgets
from filesystem import VirtualFS
from router import assign_subagent
from schemas import DevTask, Intent, Outcome, Status
from telemetry import DevAudit
from tools_catalog import ToolContext


def _tu(name, inp, use_id="tu"):
    return ToolUseBlock(id=use_id, name=name, input=inp)


def _ctx() -> ToolContext:
    return ToolContext(fs=VirtualFS.seeded())


def _route_response(subagent: str) -> ScriptedResponse:
    return ScriptedResponse(
        content=[TextBlock(text=json.dumps({"subagent": subagent, "rationale": "match"}))],
        stop_reason="end_turn",
    )


# --- Subagent unit-ish tests ----------------------------------------------- #


def test_subagent_runs_search_happy_path() -> None:
    script = [
        ScriptedResponse(content=[_tu("Grep", {"pattern": "greet"}, "1")]),
        ScriptedResponse(content=[_tu("Read", {"path": "src/utils.py"}, "2")]),
        ScriptedResponse(content=[TextBlock(text="Found 2 usages of greet.")], stop_reason="end_turn"),
    ]
    assignment, _ = assign_subagent(Intent.SEARCH)
    assert assignment is not None
    agent = DeveloperSubagent(
        client=FakeClaudeClient(script=script),
        tool_ctx=_ctx(),
        assignment=assignment,
        budgets=SubagentBudgets(max_iterations=4, max_tool_calls=5),
    )
    report = agent.run(
        DevTask(task_id="t1", intent=Intent.SEARCH, description="find usages of greet"),
        DevAudit(task_id="t1"),
    )
    assert report.status == Status.COMPLETE
    assert [c.tool for c in report.tool_calls] == ["Grep", "Read"]


def test_subagent_rejects_tool_not_in_assignment() -> None:
    # Search subagent does NOT have Edit; trying to use it returns tool_not_allowed.
    script = [
        ScriptedResponse(content=[_tu("Edit", {"path": "a", "old_str": "x", "new_str": "y"}, "1")]),
        ScriptedResponse(content=[TextBlock(text="gave up")], stop_reason="end_turn"),
    ]
    assignment, _ = assign_subagent(Intent.SEARCH)
    assert assignment is not None
    agent = DeveloperSubagent(
        client=FakeClaudeClient(script=script),
        tool_ctx=_ctx(),
        assignment=assignment,
    )
    report = agent.run(
        DevTask(task_id="t2", intent=Intent.SEARCH, description="bad call"),
        DevAudit(task_id="t2"),
    )
    assert report.status == Status.COMPLETE  # ended cleanly on end_turn
    assert report.tool_calls[0].tool == "Edit"
    assert report.tool_calls[0].ok is False
    assert report.tool_calls[0].result["error"] == "tool_not_allowed"


def test_subagent_propagates_bash_wrong_tool_error() -> None:
    script = [
        ScriptedResponse(content=[_tu("Bash", {"command": "cat config.json"}, "1")]),
        ScriptedResponse(content=[_tu("Bash", {"command": "pytest"}, "2")]),
        ScriptedResponse(content=[TextBlock(text="ran tests")], stop_reason="end_turn"),
    ]
    assignment, _ = assign_subagent(Intent.EXEC)
    assert assignment is not None
    agent = DeveloperSubagent(
        client=FakeClaudeClient(script=script),
        tool_ctx=_ctx(),
        assignment=assignment,
    )
    audit = DevAudit(task_id="t3")
    report = agent.run(
        DevTask(task_id="t3", intent=Intent.EXEC, description="run tests"),
        audit,
    )
    assert report.status == Status.COMPLETE
    assert report.tool_calls[0].result["error"] == "wrong_tool"
    assert report.tool_calls[0].result["suggest"] == "Read"
    assert report.tool_calls[1].ok is True
    assert audit.filter("tool_error"), "wrong_tool must be recorded as a tool_error"


def test_subagent_caps_max_tool_calls() -> None:
    script = []
    for i in range(10):
        script.append(ScriptedResponse(content=[_tu("Grep", {"pattern": "x"}, f"t{i}")]))
    assignment, _ = assign_subagent(Intent.SEARCH)
    assert assignment is not None
    agent = DeveloperSubagent(
        client=FakeClaudeClient(script=script),
        tool_ctx=_ctx(),
        assignment=assignment,
        budgets=SubagentBudgets(max_iterations=10, max_tool_calls=2),
    )
    report = agent.run(
        DevTask(task_id="t4", intent=Intent.SEARCH, description="x"),
        DevAudit(task_id="t4"),
    )
    assert report.status == Status.PARTIAL
    assert report.note == "max_tool_calls"


def test_subagent_caps_max_iterations() -> None:
    # Script keeps returning fresh tool_use responses; subagent should hit
    # max_iterations before max_tool_calls.
    script = [
        ScriptedResponse(content=[_tu("Grep", {"pattern": "x"}, f"t{i}")])
        for i in range(5)
    ]
    assignment, _ = assign_subagent(Intent.SEARCH)
    assert assignment is not None
    agent = DeveloperSubagent(
        client=FakeClaudeClient(script=script),
        tool_ctx=_ctx(),
        assignment=assignment,
        budgets=SubagentBudgets(max_iterations=3, max_tool_calls=10),
    )
    report = agent.run(
        DevTask(task_id="t5", intent=Intent.SEARCH, description="x"),
        DevAudit(task_id="t5"),
    )
    assert report.status == Status.PARTIAL
    assert report.note == "max_iterations"


def test_subagent_unexpected_stop_reason_fails() -> None:
    script = [
        ScriptedResponse(content=[TextBlock(text="?")], stop_reason="max_tokens"),
    ]
    assignment, _ = assign_subagent(Intent.SEARCH)
    assert assignment is not None
    agent = DeveloperSubagent(
        client=FakeClaudeClient(script=script),
        tool_ctx=_ctx(),
        assignment=assignment,
    )
    report = agent.run(
        DevTask(task_id="t6", intent=Intent.SEARCH, description="x"),
        DevAudit(task_id="t6"),
    )
    assert report.status == Status.FAILED
    assert report.note is not None and report.note.startswith("unexpected_stop_reason:")


# --- Lead end-to-end ------------------------------------------------------- #


def test_lead_routes_search_task_end_to_end() -> None:
    script = [
        _route_response("search"),
        ScriptedResponse(content=[_tu("Grep", {"pattern": "greet"}, "1")]),
        ScriptedResponse(content=[TextBlock(text="found greet in src/utils.py")], stop_reason="end_turn"),
    ]
    lead = DeveloperLead(
        client=FakeClaudeClient(script=script),
        tool_ctx=_ctx(),
    )
    report, audit = lead.run(
        DevTask(task_id="t7", intent=Intent.SEARCH, description="find greet"),
    )
    assert report.outcome == Outcome.COMPLETED
    assert report.subagent == "search"
    assert [c.tool for c in report.tool_calls] == ["Grep"]
    # Per-actor cost recorded for lead + subagent.
    assert "lead" in audit.cost_by_actor
    assert "subagent:search" in audit.cost_by_actor


def test_lead_routes_edit_task_and_file_mutates() -> None:
    fs = VirtualFS.seeded()
    ctx = ToolContext(fs=fs)
    script = [
        _route_response("edit"),
        ScriptedResponse(content=[_tu("Read", {"path": "src/utils.py"}, "1")]),
        ScriptedResponse(content=[
            _tu("Edit", {"path": "src/utils.py", "old_str": "hello", "new_str": "hi"}, "2"),
        ]),
        ScriptedResponse(content=[TextBlock(text="renamed.")], stop_reason="end_turn"),
    ]
    lead = DeveloperLead(
        client=FakeClaudeClient(script=script),
        tool_ctx=ctx,
    )
    report, _ = lead.run(
        DevTask(task_id="t8", intent=Intent.EDIT, description="rename hello -> hi"),
    )
    assert report.outcome == Outcome.COMPLETED
    assert "hi, {name}" in (fs.read("src/utils.py") or "")
    assert all(c.ok for c in report.tool_calls)


def test_lead_records_route_disagreement_but_still_uses_host_decision() -> None:
    # The model votes "edit" but the user's intent is search; host wins.
    script = [
        _route_response("edit"),
        ScriptedResponse(content=[_tu("Grep", {"pattern": "greet"}, "1")]),
        ScriptedResponse(content=[TextBlock(text="ok")], stop_reason="end_turn"),
    ]
    lead = DeveloperLead(
        client=FakeClaudeClient(script=script),
        tool_ctx=_ctx(),
    )
    report, audit = lead.run(
        DevTask(task_id="t9", intent=Intent.SEARCH, description="find greet"),
    )
    assert report.outcome == Outcome.COMPLETED
    assert report.subagent == "search"
    route_events = audit.filter("route_decided")
    assert len(route_events) == 1
    assert route_events[0].payload["model_agreed"] is False
    assert route_events[0].payload["subagent"] == "search"


def test_lead_propagates_subagent_failure() -> None:
    script = [
        _route_response("search"),
        ScriptedResponse(content=[TextBlock(text="?")], stop_reason="max_tokens"),
    ]
    lead = DeveloperLead(
        client=FakeClaudeClient(script=script),
        tool_ctx=_ctx(),
    )
    report, _ = lead.run(
        DevTask(task_id="t10", intent=Intent.SEARCH, description="x"),
    )
    assert report.outcome == Outcome.SUBAGENT_FAILED
    assert report.failure_reason is not None and report.failure_reason.startswith("unexpected_stop_reason:")


def test_lead_rejects_non_json_routing_output() -> None:
    script = [
        ScriptedResponse(content=[TextBlock(text="I think search is best.")], stop_reason="end_turn"),
    ]
    lead = DeveloperLead(
        client=FakeClaudeClient(script=script),
        tool_ctx=_ctx(),
    )
    report, _ = lead.run(
        DevTask(task_id="t11", intent=Intent.SEARCH, description="x"),
    )
    assert report.outcome == Outcome.ROUTING_FAILED
    assert report.failure_reason == "lead_emitted_non_json"


def test_per_actor_models_routed_correctly() -> None:
    script = [
        _route_response("search"),
        ScriptedResponse(content=[TextBlock(text="ok")], stop_reason="end_turn"),
    ]
    lead = DeveloperLead(
        client=FakeClaudeClient(script=script),
        tool_ctx=_ctx(),
        budgets=LeadBudgets(model="claude-opus-4"),
        subagent_budgets=SubagentBudgets(model="claude-sonnet-4-5"),
    )
    _, audit = lead.run(
        DevTask(task_id="t12", intent=Intent.SEARCH, description="x"),
    )
    # Both actors charged at least once.
    assert audit.cost_by_actor["lead"] > 0
    assert audit.cost_by_actor["subagent:search"] > 0
