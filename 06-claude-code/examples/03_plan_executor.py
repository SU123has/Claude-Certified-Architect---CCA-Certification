"""Example 03 — Plan executor (Lesson 5.3).

A two-phase commit harness modeled after Claude Code's plan mode:

- Phase 1 (`propose_plan`): the model emits a `Plan` (list of `Step`s)
  using a structured tool call. No side effects.
- Phase 2 (`execute_plan`): the harness *requires explicit approval*
  and then runs each step, recording an audit trail.

If the user rejects the plan or edits it, phase 2 sees the *approved*
version (which may differ from the proposed one).

This is identical in shape to terraform plan / apply, git rebase -i,
or any 2PC pattern. The agent is the participant; the user is the
coordinator.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable

from lib.anthropic_client import LLMPort, Message


class Action(str, Enum):
    CREATE = "create"
    MODIFY = "modify"
    DELETE = "delete"


@dataclass
class Step:
    action: Action
    path: str
    rationale: str


@dataclass
class Plan:
    steps: list[Step]
    risks: list[str] = field(default_factory=list)
    uncertainties: list[str] = field(default_factory=list)


class PlanRejected(RuntimeError):
    pass


class PlanModeError(RuntimeError):
    pass


# --------------------------------------------------------------------------- #
# Schema for the "submit_plan" tool                                            #
# --------------------------------------------------------------------------- #


SUBMIT_PLAN_SCHEMA: dict[str, Any] = {
    "name": "submit_plan",
    "description": (
        "Submit a structured plan for review. Do NOT use to execute "
        "anything; this tool only records the proposal."
    ),
    "input_schema": {
        "type": "object",
        "additionalProperties": False,
        "required": ["steps"],
        "properties": {
            "steps": {
                "type": "array",
                "minItems": 1,
                "maxItems": 50,
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["action", "path", "rationale"],
                    "properties": {
                        "action": {"type": "string", "enum": ["create", "modify", "delete"]},
                        "path": {"type": "string", "minLength": 1, "maxLength": 256},
                        "rationale": {"type": "string", "minLength": 1, "maxLength": 500},
                    },
                },
            },
            "risks": {
                "type": "array",
                "maxItems": 20,
                "items": {"type": "string", "maxLength": 500},
            },
            "uncertainties": {
                "type": "array",
                "maxItems": 20,
                "items": {"type": "string", "maxLength": 500},
            },
        },
    },
}


# --------------------------------------------------------------------------- #
# Phase 1: propose                                                              #
# --------------------------------------------------------------------------- #


def propose_plan(
    *,
    client: LLMPort,
    system: str,
    goal: str,
    model: str = "claude-sonnet-4-5",
) -> Plan:
    """Ask the model for a plan. Force the `submit_plan` tool call."""
    msg: Message = client.messages.create(
        model=model,
        max_tokens=2048,
        temperature=0.0,
        system=system,
        tools=[SUBMIT_PLAN_SCHEMA],
        tool_choice={"type": "tool", "name": "submit_plan"},
        messages=[{"role": "user", "content": goal}],
    )
    if msg.stop_reason != "tool_use":
        raise PlanModeError(
            f"expected tool_use, got stop_reason={msg.stop_reason!r}"
        )
    tool_uses = msg.tool_uses
    submit = next((tu for tu in tool_uses if tu.name == "submit_plan"), None)
    if submit is None:
        raise PlanModeError("submit_plan tool was not invoked")
    return _plan_from_input(submit.input)


def _plan_from_input(data: dict[str, Any]) -> Plan:
    steps = [
        Step(action=Action(s["action"]), path=s["path"], rationale=s["rationale"])
        for s in data["steps"]
    ]
    return Plan(
        steps=steps,
        risks=list(data.get("risks", [])),
        uncertainties=list(data.get("uncertainties", [])),
    )


# --------------------------------------------------------------------------- #
# Phase 2: execute                                                              #
# --------------------------------------------------------------------------- #


# Decision shape returned by the user / reviewer.
@dataclass
class Approval:
    approved: bool
    edited_plan: Plan | None = None
    reason: str | None = None


@dataclass
class ExecutionEvent:
    step: Step
    ok: bool
    detail: str = ""


@dataclass
class ExecutionResult:
    approved: bool
    events: list[ExecutionEvent] = field(default_factory=list)
    aborted_reason: str | None = None

    @property
    def all_ok(self) -> bool:
        return self.approved and all(e.ok for e in self.events)


# Executor: a callable that performs a single step. Returns (ok, detail).
Executor = Callable[[Step], tuple[bool, str]]


def execute_plan(
    plan: Plan,
    *,
    approval: Approval,
    executor: Executor,
    stop_on_first_failure: bool = True,
) -> ExecutionResult:
    """Apply an approved plan. Refuses to act without approval."""
    if not approval.approved:
        return ExecutionResult(approved=False, aborted_reason=approval.reason or "rejected")
    effective = approval.edited_plan or plan
    result = ExecutionResult(approved=True)
    for step in effective.steps:
        ok, detail = executor(step)
        result.events.append(ExecutionEvent(step=step, ok=ok, detail=detail))
        if not ok and stop_on_first_failure:
            result.aborted_reason = f"step failed: {step.path} — {detail}"
            return result
    return result


# --------------------------------------------------------------------------- #
# Demo                                                                         #
# --------------------------------------------------------------------------- #


def main() -> None:
    from lib.anthropic_client import FakeClaudeClient, ScriptedResponse, ToolUseBlock

    client = FakeClaudeClient(
        script=[
            ScriptedResponse(
                content=[
                    ToolUseBlock(
                        id="t1",
                        name="submit_plan",
                        input={
                            "steps": [
                                {"action": "create", "path": "app/x.py", "rationale": "scaffold"},
                                {"action": "modify", "path": "tests/test_x.py", "rationale": "add coverage"},
                            ],
                            "risks": ["breaks callers of legacyX"],
                        },
                    )
                ]
            )
        ]
    )
    plan = propose_plan(client=client, system="You are a planner.", goal="Add module X.")
    print(json.dumps([(s.action, s.path) for s in plan.steps], default=str))

    def fake_executor(step: Step) -> tuple[bool, str]:
        return True, f"applied {step.action} to {step.path}"

    result = execute_plan(plan, approval=Approval(approved=True), executor=fake_executor)
    print(result.all_ok, len(result.events))


if __name__ == "__main__":
    main()
