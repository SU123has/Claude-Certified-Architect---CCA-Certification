"""Tests for the orchestrator state machine."""

from __future__ import annotations

import json

import pytest

from lib.anthropic_client import FakeClaudeClient, ScriptedResponse, TextBlock

from workflow import (
    CodegenWorkflow,
    WorkflowBudgets,
    default_complexity_classifier,
)


# ----------------------------------------------------------------- factories #


def _resp(payload: dict) -> ScriptedResponse:
    return ScriptedResponse(content=[TextBlock(text=json.dumps(payload))], stop_reason="end_turn")


def _plan(steps=None) -> dict:
    return {
        "summary": "add greet feature",
        "steps": steps or [{"step_id": "S1", "title": "add greet", "files": ["src/g.py"]}],
        "risks": [],
    }


def _patch(content="def greet():\n    return 'hi'\n") -> dict:
    return {
        "step_id": "S1",
        "summary": "add greet",
        "changes": [{"path": "src/g.py", "kind": "create", "content": content}],
    }


def _approve() -> dict:
    return {"verdict": "approved", "rationale": "looks good", "feedback": []}


def _revise(items=("rename function",)) -> dict:
    return {"verdict": "revise", "rationale": "naming", "feedback": list(items)}


def _tests() -> dict:
    return {
        "framework": "pytest",
        "coverage_target": 0.85,
        "cases": [{"name": "test_greet", "file": "tests/test_g.py", "body": "def test_greet():\n    assert True\n"}],
    }


# ----------------------------------------------------- happy path (PLAN) --- #


def test_happy_path_completes_without_revisions() -> None:
    # PLAN mode order: planner → tester → implementer → reviewer
    client = FakeClaudeClient(script=[
        _resp(_plan()),
        _resp(_tests()),
        _resp(_patch()),
        _resp(_approve()),
    ])
    wf = CodegenWorkflow(client=client)
    result = wf.run("Refactor and design a greet() function.", mode="plan")

    assert result.outcome == "completed"
    assert result.mode == "plan"
    assert result.stage_order == ("planner", "tester", "implementer", "reviewer")
    assert result.revisions_used == 0
    assert result.plan is not None
    assert result.patch is not None
    assert result.verdict.verdict == "approved"
    assert result.test_report is not None
    assert result.test_report.framework == "pytest"

    # Cost was attributed per role.
    assert set(result.audit.cost_by_role) == {"planner", "implementer", "reviewer", "tester"}


def test_one_revision_then_approved() -> None:
    # PLAN mode: planner, tester, implementer, reviewer(revise),
    #            implementer, reviewer(approve). Tester runs once.
    client = FakeClaudeClient(script=[
        _resp(_plan()),
        _resp(_tests()),
        _resp(_patch()),
        _resp(_revise(("use snake_case",))),
        _resp(_patch(content="def greet_user():\n    return 'hi'\n")),
        _resp(_approve()),
    ])
    wf = CodegenWorkflow(client=client)
    result = wf.run("Refactor greet().", mode="plan")
    assert result.outcome == "completed"
    assert result.revisions_used == 1
    rounds = result.audit.filter("revision_round")
    assert len(rounds) == 1
    assert "use snake_case" in rounds[0].payload["feedback"]


def test_revision_budget_exceeded() -> None:
    # max_revision_rounds=1, reviewer rejects twice → outcome=revision_budget_exceeded.
    # PLAN order: planner, tester, implementer, reviewer(revise),
    #             implementer, reviewer(revise) → exceeded.
    client = FakeClaudeClient(script=[
        _resp(_plan()),
        _resp(_tests()),
        _resp(_patch()),
        _resp(_revise()),
        _resp(_patch()),
        _resp(_revise()),
    ])
    wf = CodegenWorkflow(client=client, budgets=WorkflowBudgets(max_revision_rounds=1))
    result = wf.run("Refactor greet().", mode="plan")
    assert result.outcome == "revision_budget_exceeded"
    assert result.revisions_used == 1
    # In the TDD ordering the test_report is captured *before* the loop, so it
    # is available even when the loop fails to converge.
    assert result.test_report is not None


# ----------------------------------------------------------- failure modes - #


def test_planner_parse_failure() -> None:
    client = FakeClaudeClient(script=[
        ScriptedResponse(content=[TextBlock(text="I cannot do JSON today.")], stop_reason="end_turn"),
    ])
    wf = CodegenWorkflow(client=client)
    result = wf.run("Refactor greet().", mode="plan")
    assert result.outcome == "parse_failed"
    assert "planner" in (result.failure_reason or "")


def test_implementer_validation_failure_path_traversal() -> None:
    bad_patch = {
        "step_id": "S1",
        "summary": "x",
        "changes": [{"path": "../etc/passwd", "kind": "create", "content": "x"}],
    }
    client = FakeClaudeClient(script=[
        _resp(_plan()),
        _resp(_tests()),
        _resp(bad_patch),
    ])
    wf = CodegenWorkflow(client=client)
    result = wf.run("Refactor greet().", mode="plan")
    assert result.outcome == "validation_failed"
    assert "implementer" in (result.failure_reason or "")


def test_reviewer_returns_unknown_verdict_fails_validation() -> None:
    client = FakeClaudeClient(script=[
        _resp(_plan()),
        _resp(_tests()),
        _resp(_patch()),
        _resp({"verdict": "looks-fine", "rationale": "x"}),
    ])
    wf = CodegenWorkflow(client=client)
    result = wf.run("Refactor greet().", mode="plan")
    assert result.outcome == "validation_failed"
    assert "reviewer" in (result.failure_reason or "")


def test_audit_records_each_role_call() -> None:
    client = FakeClaudeClient(script=[
        _resp(_plan()), _resp(_tests()), _resp(_patch()), _resp(_approve()),
    ])
    wf = CodegenWorkflow(client=client)
    result = wf.run("Refactor greet().", mode="plan")
    role_calls = result.audit.filter("role_call")
    # New PLAN-mode ordering: planner, tester, implementer, reviewer.
    assert [e.role for e in role_calls] == ["planner", "tester", "implementer", "reviewer"]
    assert result.audit.filter("final")[-1].payload["outcome"] == "completed"
    assert result.audit.filter("final")[-1].payload["mode"] == "plan"


def test_per_role_models_are_used() -> None:
    """Each role hits its configured model (PLAN-mode ordering)."""
    client = FakeClaudeClient(script=[
        _resp(_plan()), _resp(_tests()), _resp(_patch()), _resp(_approve()),
    ])
    wf = CodegenWorkflow(client=client)
    wf.run("Refactor greet().", mode="plan")
    models_used = [call["model"] for call in client.calls]
    # planner(opus) → tester(haiku) → implementer(sonnet) → reviewer(sonnet)
    assert models_used[0] == "claude-opus-4"
    assert models_used[1] == "claude-haiku-4"
    assert models_used[2] == "claude-sonnet-4-5"
    assert models_used[3] == "claude-sonnet-4-5"


# ---------------------------------------------------- DIRECT mode (Gap B) -- #


def test_direct_mode_skips_planner_stage() -> None:
    """DIRECT mode: implementer → tester → reviewer. No planner call."""
    client = FakeClaudeClient(script=[
        _resp(_patch()),
        _resp(_tests()),
        _resp(_approve()),
    ])
    wf = CodegenWorkflow(client=client)
    result = wf.run("Fix typo in greet().", mode="direct")

    assert result.outcome == "completed"
    assert result.mode == "direct"
    assert result.stage_order == ("implementer", "tester", "reviewer")
    assert result.plan is None
    assert result.patch is not None
    assert result.test_report is not None
    role_calls = result.audit.filter("role_call")
    assert [e.role for e in role_calls] == ["implementer", "tester", "reviewer"]
    assert "planner" not in result.audit.cost_by_role


def test_direct_mode_revision_loop_reimplements_without_retesting() -> None:
    """DIRECT mode revision: implementer → tester → reviewer(revise)
    → implementer → reviewer(approve). Tester is one-shot."""
    client = FakeClaudeClient(script=[
        _resp(_patch()),
        _resp(_tests()),
        _resp(_revise(("rename",))),
        _resp(_patch(content="def greet_user():\n    return 'hi'\n")),
        _resp(_approve()),
    ])
    wf = CodegenWorkflow(client=client)
    result = wf.run("Fix typo in greet().", mode="direct")
    assert result.outcome == "completed"
    assert result.revisions_used == 1
    role_calls = [e.role for e in result.audit.filter("role_call")]
    assert role_calls == ["implementer", "tester", "reviewer", "implementer", "reviewer"]


# ---------------------------- complexity classifier (Gap B) heuristics --- #


@pytest.mark.parametrize("feature", [
    "Refactor the auth subsystem",
    "Migrate from sqlite to postgres",
    "Redesign the message bus architecture",
    "Design a new caching layer",
])
def test_default_classifier_picks_plan_for_architectural_keywords(feature: str) -> None:
    assert default_complexity_classifier(feature, None) == "plan"


def test_default_classifier_picks_plan_for_multi_file_tasks() -> None:
    assert default_complexity_classifier("Add a small helper", files_touched=3) == "plan"
    assert default_complexity_classifier("Add a small helper", files_touched=2) == "plan"


def test_default_classifier_picks_direct_for_simple_single_file() -> None:
    assert default_complexity_classifier("Fix typo in greet()", None) == "direct"
    assert default_complexity_classifier("Add a small helper", files_touched=1) == "direct"
    assert default_complexity_classifier("Add a small helper", files_touched=0) == "direct"


def test_classifier_is_injectable_and_routes_workflow() -> None:
    """A custom classifier overrides the default; the workflow dispatches
    on its return value."""
    client = FakeClaudeClient(script=[
        _resp(_patch()),
        _resp(_tests()),
        _resp(_approve()),
    ])
    wf = CodegenWorkflow(
        client=client,
        classifier=lambda feature, files: "direct",   # force DIRECT
    )
    # Feature description *would* normally trigger PLAN, but the injected
    # classifier overrides it.
    result = wf.run("Refactor the architecture")
    assert result.mode == "direct"
    assert result.stage_order == ("implementer", "tester", "reviewer")


def test_explicit_mode_overrides_classifier() -> None:
    """The `mode=` kwarg on .run() wins over the classifier."""
    client = FakeClaudeClient(script=[
        _resp(_plan()), _resp(_tests()), _resp(_patch()), _resp(_approve()),
    ])
    wf = CodegenWorkflow(
        client=client,
        classifier=lambda feature, files: "direct",
    )
    result = wf.run("Anything", mode="plan")
    assert result.mode == "plan"


# ---------------------------------------- TDD: tester before implementer - #


def test_plan_mode_runs_tester_before_implementer() -> None:
    """Gap D: failing test FIRST in PLAN mode."""
    client = FakeClaudeClient(script=[
        _resp(_plan()), _resp(_tests()), _resp(_patch()), _resp(_approve()),
    ])
    wf = CodegenWorkflow(client=client)
    result = wf.run("Refactor greet().", mode="plan")
    role_calls = [e.role for e in result.audit.filter("role_call")]
    tester_idx = role_calls.index("tester")
    impl_idx = role_calls.index("implementer")
    reviewer_idx = role_calls.index("reviewer")
    assert tester_idx < impl_idx < reviewer_idx, (
        f"expected tester→implementer→reviewer ordering, got {role_calls}"
    )


def test_stage_order_field_is_populated() -> None:
    """Gap D: WorkflowResult.stage_order reflects the ordering used."""
    plan_client = FakeClaudeClient(script=[
        _resp(_plan()), _resp(_tests()), _resp(_patch()), _resp(_approve()),
    ])
    direct_client = FakeClaudeClient(script=[
        _resp(_patch()), _resp(_tests()), _resp(_approve()),
    ])
    plan_result = CodegenWorkflow(client=plan_client).run("x", mode="plan")
    direct_result = CodegenWorkflow(client=direct_client).run("x", mode="direct")

    assert plan_result.stage_order == ("planner", "tester", "implementer", "reviewer")
    assert direct_result.stage_order == ("implementer", "tester", "reviewer")
    # And echoed into the final audit event:
    assert plan_result.audit.filter("final")[-1].payload["stage_order"] == list(plan_result.stage_order)
    assert direct_result.audit.filter("final")[-1].payload["stage_order"] == list(direct_result.stage_order)


def test_mode_selected_event_is_recorded() -> None:
    client = FakeClaudeClient(script=[
        _resp(_patch()), _resp(_tests()), _resp(_approve()),
    ])
    wf = CodegenWorkflow(client=client)
    result = wf.run("Fix typo", mode="direct")
    sel = result.audit.filter("mode_selected")
    assert len(sel) == 1
    assert sel[0].payload["mode"] == "direct"
    assert sel[0].payload["explicit"] is True
